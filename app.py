import os, sqlite3, sys, tempfile, time, traceback, tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, font as tkfont, messagebox, simpledialog, ttk
from PIL import Image, ImageTk
import core, recap, winapi

SHOW = {"total": "Total time", "counts": "Game and session counts", "longest": "Longest session",
        "games": "Time per game", "sessions": "Session list (shows when you played)"}

def buttons(parent, *items, side="top"):
    """A button bar that wraps onto more rows when the window is narrow."""
    bar = ttk.Frame(parent)
    bar.pack(side=side, fill="x", pady=4)
    made = [ttk.Button(bar, text=text, command=command) for text, command in items]

    def flow(event):
        widest = max(b.winfo_reqwidth() for b in made) + 6
        columns = max(1, event.width // widest)
        for i, b in enumerate(made):
            b.grid(row=i // columns, column=i % columns, sticky="ew", padx=(0, 6), pady=2)
    for i, b in enumerate(made):
        b.grid(row=0, column=i)
    bar.bind("<Configure>", flow)

class App:
    def __init__(self, root, folder):
        self.root, self.folder = root, folder
        self.db = core.DB(folder / "playcard.db")
        self.tracker, self.seen = core.Tracker(self.db), None
        root.title("PlayCard")
        self.scale = root.winfo_fpixels("1i") / 96  # Windows display scaling
        width = min(int(1000 * self.scale), root.winfo_screenwidth() - 40)
        height = min(int(720 * self.scale), root.winfo_screenheight() - 80)
        root.geometry(f"{width}x{height}")
        root.minsize(min(int(680 * self.scale), width), min(int(460 * self.scale), height))
        line = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        ttk.Style().configure("Treeview", rowheight=line + 8)
        self.picture, self.pending = None, None
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.report_callback_exception = lambda kind, error, trace: messagebox.showerror("PlayCard", str(error))
        self.status = ttk.Label(root, padding=8)
        self.status.bind("<Configure>", lambda e: self.status.config(wraplength=max(200, e.width - 20)))
        self.status.pack(side="bottom", fill="x")
        book = ttk.Notebook(root)
        book.pack(fill="both", expand=True)
        recap_tab, history_tab = ttk.Frame(book, padding=12), ttk.Frame(book, padding=12)
        book.add(recap_tab, text="Recap")
        book.add(history_tab, text="History")
        self.build_recap(recap_tab)
        self.build_history(history_tab)
        self.refresh()
        self.tick()

    def build_recap(self, tab):
        left = ttk.Frame(tab)
        left.pack(side="left", fill="y", padx=(0, 12))
        buttons(left, ("Refresh", self.refresh), ("Save PNG", self.save_png), side="bottom")
        bg = ttk.Style().lookup("TFrame", "background")
        view = tk.Canvas(left, width=1, height=1, highlightthickness=0, bg=bg)
        bar = ttk.Scrollbar(left, command=view.yview)
        bar.pack(side="right", fill="y")
        view.pack(side="left", fill="both", expand=True)
        side = ttk.Frame(view)
        view.create_window(0, 0, window=side, anchor="nw")
        side.bind("<Configure>", lambda e: view.config(width=e.width, scrollregion=(0, 0, e.width, e.height)))
        view.config(yscrollcommand=bar.set)

        def wheel(event):
            if str(event.widget).startswith(str(left)) and view.yview() != (0.0, 1.0):
                view.yview_scroll(-1 if event.delta > 0 else 1, "units")
        self.root.bind_all("<MouseWheel>", wheel, add="+")
        today = datetime.now().strftime("%Y-%m-%d")
        self.period = tk.StringVar(value="Today")
        self.first, self.last = tk.StringVar(value=today), tk.StringVar(value=today)
        self.theme = tk.StringVar(value="Midnight")
        for label, var, values in (("Period", self.period, core.PERIODS), ("From (custom)", self.first, None),
                                   ("To (custom)", self.last, None), ("Theme", self.theme, list(recap.THEMES))):
            ttk.Label(side, text=label).pack(anchor="w")
            if values:
                box = ttk.Combobox(side, textvariable=var, values=values, state="readonly", width=30)
                box.bind("<<ComboboxSelected>>", lambda e: self.refresh())
            else:
                box = ttk.Entry(side, textvariable=var, width=33)
                box.bind("<Return>", lambda e: self.refresh())
            box.pack(anchor="w", pady=(0, 6))
        self.show = {k: tk.BooleanVar(value=True) for k in SHOW}
        for key, label in SHOW.items():
            ttk.Checkbutton(side, text=label, variable=self.show[key], command=self.refresh).pack(anchor="w")
        self.summary = ttk.Label(side, justify="left", wraplength=int(230 * self.scale))
        self.summary.pack(anchor="w", pady=(8, 0))
        self.preview = tk.Canvas(tab, width=1, height=1, highlightthickness=0, bg=bg)
        self.preview.pack(side="left", fill="both", expand=True)
        self.preview.bind("<Configure>", lambda e: self.schedule_preview())

    def schedule_preview(self):
        if self.pending:
            self.root.after_cancel(self.pending)
        self.pending = self.root.after(80, self.draw_preview)

    def draw_preview(self):
        self.pending = None
        width, height = self.preview.winfo_width(), self.preview.winfo_height()
        if not self.picture or width < 20 or height < 20:
            return
        picture = self.picture.copy()
        picture.thumbnail((width, height), Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(picture)
        self.preview.delete("all")
        self.preview.create_image(width // 2, height // 2, image=self.photo)

    def build_history(self, tab):
        buttons(tab, ("Add session", self.add), ("Edit", self.edit), ("Delete", self.delete),
                ("Rename game", self.rename), ("Stop tracking game", self.ignore))
        buttons(tab, ("Add running game", self.add_running), ("Export CSV", lambda: self.export(".csv")),
                ("Back up JSON", lambda: self.export(".json")))
        self.only = tk.BooleanVar(value=False)
        ttk.Checkbutton(tab, text="Only the period chosen on Recap", variable=self.only,
                        command=self.refresh).pack(anchor="w")
        columns = ("Game", "Started", "Duration", "Source")
        self.tree = ttk.Treeview(tab, columns=columns, show="headings", height=5, selectmode="browse")
        for name, width in zip(columns, (320, 160, 100, 80)):
            self.tree.heading(name, text=name)
            self.tree.column(name, width=int(width * self.scale), minwidth=int(70 * self.scale),
                             stretch=name == "Game")
        scroll = ttk.Scrollbar(tab, command=self.tree.yview)
        self.tree.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)

    def current(self):
        a, b = core.period(self.period.get(), first=self.first.get(), last=self.last.get())
        data = core.stats(self.db.sessions(a, b), a, b)
        end = min(b - 1, time.time())
        first, last = (datetime.fromtimestamp(t).strftime("%d %b %Y") for t in (a, end))
        label = f"{self.period.get()}: {first}" + (f" to {last}" if last != first else "")
        if self.period.get().startswith("Past"):
            label = f"{self.period.get()}, up to {core.stamp(end)}"
        return a, b, data, label

    def image(self, data, label):
        return recap.render(data, label, self.theme.get(), {k for k, v in self.show.items() if v.get()})

    def refresh(self):
        try:
            a, b, data, label = self.current()
        except ValueError as error:
            self.summary.config(text=f"Use dates like 2026-12-31. {error}")
            return
        self.picture = self.image(data, label)
        self.schedule_preview()
        lines = [f"Total: {core.duration(data['total'])}",
                 f"Games: {len(data['games'])}   Sessions: {len(data['sessions'])}"]
        if data["longest"]:
            lines.append(f"Longest: {data['longest']['name']}, {core.duration(data['longest']['seconds'])}")
        lines += [f"  {name}: {core.duration(s)}" for name, s in data["games"][:10]]
        self.summary.config(text="\n".join(lines))
        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.shown = {str(s["id"]): s for s in self.db.sessions(*((a, b) if self.only.get() else ()))}
        for sid, s in reversed(self.shown.items()):
            self.tree.insert("", "end", iid=sid, values=(
                s["name"], core.stamp(s["start"]), core.duration(s["end"] - s["start"]), s["source"]))
        if selected and selected[0] in self.shown:
            self.tree.selection_set(selected[0])

    def tick(self):
        try:
            custom, found = self.db.custom(), {}
            for exe, path in winapi.windowed():
                game = core.identify(exe, path, custom)
                if game:
                    found[game[0]] = game[1]
            self.tracker.tick(found, time.time(), time.monotonic())
            active = set(self.tracker.active.values())
            playing = [s["name"] for s in self.db.sessions() if s["id"] in active]
            self.status.config(text="Recording: " + ", ".join(playing) if playing else
                               "Watching for games. Keep PlayCard open (minimized is fine).")
            if active != self.seen:
                self.seen = active
                self.refresh()
        except (OSError, sqlite3.Error) as error:
            self.status.config(text=f"Tracking problem, retrying: {error}")
        finally:
            self.root.after(3000, self.tick)

    def selected(self, editing=True):
        picked = self.tree.selection()
        if not picked:
            messagebox.showinfo("PlayCard", "Select a session first.")
        elif editing and int(picked[0]) in self.tracker.active.values():
            messagebox.showinfo("PlayCard", "That session is still recording. Close the game first.")
        else:
            return self.shown[picked[0]]

    def session_form(self, old=None):
        win = tk.Toplevel(self.root, padx=12, pady=12)
        win.title("Edit session" if old else "Add session")
        win.transient(self.root)
        win.grab_set()
        minutes = f"{(old['end'] - old['start']) / 60:.0f}" if old else "60"
        start = core.stamp(old["start"] if old else time.time() - 3600)
        initial = (old["name"] if old else "", start, minutes)
        fields = []
        win.columnconfigure(1, weight=1)
        for row, (label, value) in enumerate(zip(("Game", "Started (YYYY-MM-DD HH:MM)", "Minutes"), initial)):
            ttk.Label(win, text=label).grid(row=row, column=0, sticky="w")
            box = ttk.Combobox(win, values=self.db.names(), width=30) if row == 0 else ttk.Entry(win, width=33)
            box.insert(0, value)
            box.grid(row=row, column=1, sticky="ew", pady=3)
            fields.append(box)

        def save():
            name, when, length = (f.get().strip() for f in fields)
            try:
                # keep the exact seconds of fields the user didn't change
                begin = old["start"] if old and when == start else datetime.strptime(when, "%Y-%m-%d %H:%M").timestamp()
                seconds = old["end"] - old["start"] if old and length == minutes else float(length) * 60
                if not name or not 0 < seconds <= 7 * 86400 or begin + seconds > time.time() + 60:
                    raise ValueError
            except ValueError:
                return messagebox.showerror("PlayCard", "Enter a game, a past start time and minutes "
                                            "(up to 7 days).", parent=win)
            if old:
                self.db.edit(old["id"], name, begin, begin + seconds)
            else:
                self.db.add_session(name, begin, begin + seconds)
            win.destroy()
            self.refresh()
        ttk.Button(win, text="Save", command=save).grid(row=3, column=1, sticky="e")

    def add(self):
        self.session_form()

    def edit(self):
        old = self.selected()
        if old:
            self.session_form(old)

    def delete(self):
        s = self.selected()
        if s and messagebox.askyesno("Delete session", f"Delete this {s['name']} session? This can't be undone."):
            self.db.delete(s["id"])
            self.refresh()

    def rename(self):
        s = self.selected(editing=False)
        new = s and simpledialog.askstring("Rename game", "New name:", initialvalue=s["name"])
        if new and new.strip():
            self.db.rename(s["name"], new.strip())
            self.refresh()

    def ignore(self):
        s = self.selected(editing=False)
        if s and messagebox.askyesno("Stop tracking", f"Stop recording {s['name']}? Its history stays. "
                                     "Use 'Add running game' to track it again."):
            self.db.ignore(s["name"])

    def add_running(self):
        programs = sorted({exe for exe, path in winapi.windowed()})
        win = tk.Toplevel(self.root, padx=12, pady=12)
        win.title("Add running game")
        ttk.Label(win, text="Start the game first, then pick its program.").pack()
        box = tk.Listbox(win, width=45, height=15)
        box.insert("end", *programs)

        def add():
            if box.curselection():
                exe = box.get(box.curselection()[0])
                name = simpledialog.askstring("Name", "Game name:", initialvalue=exe[:-4], parent=win)
                if name and name.strip():
                    self.db.add_program(exe, name.strip())
                    win.destroy()
        ttk.Button(win, text="Track this program", command=add).pack(side="bottom", pady=6)
        box.pack(fill="both", expand=True)

    def save_png(self):
        try:
            data, label = self.current()[2:]
        except ValueError as error:
            return messagebox.showerror("PlayCard", str(error))
        path = filedialog.asksaveasfilename(defaultextension=".png", initialfile="playcard-recap.png",
                                            filetypes=[("PNG image", "*.png")])
        if path:
            self.image(data, label).save(path, "PNG")
            self.status.config(text=f"Saved {path}")

    def export(self, kind):
        path = filedialog.asksaveasfilename(defaultextension=kind, initialfile="playcard-history" + kind,
                                            filetypes=[(kind[1:].upper(), "*" + kind)])
        if path:
            core.export(self.db, path)
            self.status.config(text=f"Saved {path}")

    def quit(self):
        self.tracker.close()
        self.db.close()
        self.root.destroy()

def selftest():
    """Used by the build: open the real window in a temporary folder, resize it, then exit."""
    try:
        root = tk.Tk()
        app = App(root, Path(tempfile.mkdtemp()))
        errors = []
        root.report_callback_exception = lambda *error: errors.append(error)
        for size in ("800x500", "1400x900"):
            root.geometry(size)
            root.update()
            app.draw_preview()
        assert app.photo and not errors, errors
        app.quit()
        return 0
    except Exception:
        Path("selftest-error.txt").write_text(traceback.format_exc(), "utf-8")
        return 1

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        winapi.dpi_aware()
        sys.exit(selftest())
    winapi.dpi_aware()
    root = tk.Tk()
    if not winapi.single_instance():
        root.withdraw()
        messagebox.showinfo("PlayCard", "PlayCard is already running.")
    else:
        App(root, Path(os.environ["APPDATA"]) / "PlayCard")
        root.mainloop()
