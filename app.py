import os, sqlite3, sys, tempfile, time, traceback, tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import colorchooser, filedialog, font as tkfont, messagebox, simpledialog, ttk
from PIL import Image, ImageTk
import core, recap, winapi

SHOW = {"total": "Total time", "counts": "Game and session counts", "longest": "Longest session",
        "games": "Time per game", "chart": "Playtime chart", "sessions": "Session list"}
DEFAULT_COLORS = {"background": "#141a2e", "text": "#f4f6ff", "accent": "#7cc4ff"}
FONT_CHOICES = ("Segoe UI", "Arial", "Calibri", "Consolas", "Tahoma")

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
        self.font_family = self.db.setting("font_family", "Segoe UI")
        self.font_size = int(self.db.setting("font_size", "10"))
        self.theme = tk.StringVar(value=self.db.setting("theme", "Midnight"))
        self.chart_mode = tk.StringVar(value=self.db.setting("chart_mode", "Stacked"))
        self.colors = {key: self.db.setting("color_" + key, value)
                       for key, value in DEFAULT_COLORS.items()}
        root.title(f"PlayCard {core.APP_VERSION}")
        self.scale = root.winfo_fpixels("1i") / 96  # Windows display scaling
        width = min(int(1000 * self.scale), root.winfo_screenwidth() - 40)
        height = min(int(720 * self.scale), root.winfo_screenheight() - 80)
        root.geometry(f"{width}x{height}")
        root.minsize(min(int(680 * self.scale), width), min(int(460 * self.scale), height))
        self.pending, self.preview_data, self.preview_label = None, None, ""
        self.last_refresh = 0
        root.protocol("WM_DELETE_WINDOW", self.quit)
        root.report_callback_exception = lambda kind, error, trace: messagebox.showerror("PlayCard", str(error))
        header = ttk.Frame(root, padding=(16, 10))
        header.pack(side="top", fill="x")
        ttk.Label(header, text=f"PlayCard  {core.APP_VERSION}", style="Brand.TLabel").pack(side="left")
        ttk.Button(header, text="Appearance", command=self.appearance).pack(side="right")
        ttk.Label(header, text="Ctrl - / Ctrl + changes text size", style="Hint.TLabel").pack(
            side="right", padx=12)
        self.status = ttk.Label(root, padding=(12, 7))
        self.status.bind("<Configure>", lambda e: self.status.config(wraplength=max(200, e.width - 20)))
        self.status.pack(side="bottom", fill="x")
        book = ttk.Notebook(root)
        book.pack(fill="both", expand=True)
        recap_tab, history_tab = ttk.Frame(book, padding=12), ttk.Frame(book, padding=12)
        book.add(recap_tab, text="Recap")
        book.add(history_tab, text="History")
        self.build_recap(recap_tab)
        self.build_history(history_tab)
        self.apply_appearance(save=False)
        root.bind_all("<Control-plus>", lambda e: self.change_font(1))
        root.bind_all("<Control-equal>", lambda e: self.change_font(1))
        root.bind_all("<Control-minus>", lambda e: self.change_font(-1))
        self.refresh()
        self.tick()

    def build_recap(self, tab):
        left = ttk.Frame(tab)
        left.pack(side="left", fill="y", padx=(0, 12))
        buttons(left, ("Refresh", self.refresh), ("Save PNG", self.save_png), side="bottom")
        bg = ttk.Style().lookup("TFrame", "background")
        view = tk.Canvas(left, width=1, height=1, highlightthickness=0, bg=bg)
        self.control_canvas = view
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
        for label, var, values in (("Period", self.period, core.PERIODS), ("From (custom)", self.first, None),
                                   ("To (custom)", self.last, None),
                                   ("Theme", self.theme, list(recap.THEMES))):
            ttk.Label(side, text=label).pack(anchor="w")
            if values:
                box = ttk.Combobox(side, textvariable=var, values=values, state="readonly", width=30)
                if var is self.theme:
                    box.bind("<<ComboboxSelected>>", lambda e: self.theme_changed())
                else:
                    box.bind("<<ComboboxSelected>>", lambda e: self.refresh())
            else:
                box = ttk.Entry(side, textvariable=var, width=33)
                box.bind("<Return>", lambda e: self.refresh())
            box.pack(anchor="w", pady=(0, 6))
        self.show = {k: tk.BooleanVar(value=True) for k in SHOW}
        for key, label in SHOW.items():
            ttk.Checkbutton(side, text=label, variable=self.show[key], command=self.refresh).pack(anchor="w")
        ttk.Label(side, text="Chart style").pack(anchor="w", pady=(8, 0))
        mode = ttk.Combobox(side, textvariable=self.chart_mode, values=("Stacked", "Lines"),
                            state="readonly", width=28)
        mode.pack(anchor="w", pady=(0, 6))
        mode.bind("<<ComboboxSelected>>", lambda e: self.preference_changed())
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
        if not self.preview_data or width < 20 or height < 20:
            return
        # Render a small preview directly. Keeping a full-resolution poster in
        # memory just to display it wastes several megabytes while the app idles.
        palette = self.palette()
        small = recap.render(self.preview_data, self.preview_label, self.theme.get(),
                             {k for k, v in self.show.items() if v.get()}, palette,
                             self.chart_mode.get(), self.font_family, self.font_size / 10,
                             scale=0.56)
        small.thumbnail((max(1, width - 20), max(1, height - 20)), Image.LANCZOS)
        self.photo = ImageTk.PhotoImage(small)
        small.close()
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
        return recap.render(data, label, self.theme.get(),
                            {k for k, v in self.show.items() if v.get()}, self.palette(),
                            self.chart_mode.get(), self.font_family, self.font_size / 10)

    def refresh(self):
        try:
            a, b, data, label = self.current()
        except ValueError as error:
            self.summary.config(text=f"Use dates like 2026-12-31. {error}")
            return
        self.preview_data, self.preview_label = data, label
        self.schedule_preview()
        self.last_refresh = time.monotonic()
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
            now = time.monotonic()
            self.tracker.tick(found, time.time(), now)
            active = set(self.tracker.active.values())
            playing = [s["name"] for s in self.db.sessions() if s["id"] in active]
            self.status.config(text="Recording: " + ", ".join(playing) if playing else
                               "Watching for games. Keep PlayCard open (minimized is fine).")
            if active != self.seen or (active and now - self.last_refresh >= 60):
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
            image = self.image(data, label)
            try:
                image.save(path, "PNG")
            finally:
                image.close()
            self.status.config(text=f"Saved {path}")

    def palette(self):
        if self.theme.get() != "Custom":
            return recap.THEMES.get(self.theme.get(), recap.THEMES["Midnight"])
        bg, fg, accent = (self.colors[k] for k in ("background", "text", "accent"))
        return bg, self.mix(bg, fg, 0.12), fg, self.mix(fg, bg, 0.28), accent

    def theme_changed(self):
        if self.theme.get() != "Custom":
            bg, _panel, fg, _dim, accent = recap.THEMES[self.theme.get()]
            self.colors.update(background=bg, text=fg, accent=accent)
        self.preference_changed()

    def preference_changed(self):
        self.db.set_setting("theme", self.theme.get())
        self.db.set_setting("chart_mode", self.chart_mode.get())
        for key, value in self.colors.items():
            self.db.set_setting("color_" + key, value)
        self.apply_appearance(save=False)
        self.refresh()

    @staticmethod
    def mix(first, second, amount):
        a = tuple(int(first[i:i + 2], 16) for i in (1, 3, 5))
        b = tuple(int(second[i:i + 2], 16) for i in (1, 3, 5))
        return "#" + "".join(f"{round(x * (1 - amount) + y * amount):02x}" for x, y in zip(a, b))

    def apply_appearance(self, save=True):
        bg, panel, fg, dim, accent = self.palette()
        style = ttk.Style(self.root)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont",
                     "TkSmallCaptionFont", "TkIconFont", "TkTooltipFont", "TkFixedFont"):
            try:
                tkfont.nametofont(name).configure(family=self.font_family, size=self.font_size)
            except tk.TclError:
                pass
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("Hint.TLabel", background=bg, foreground=dim)
        style.configure("Brand.TLabel", background=bg, foreground=fg,
                        font=(self.font_family, self.font_size + 7, "bold"))
        style.configure("TButton", background=panel, foreground=fg, padding=(10, 6), borderwidth=0)
        style.map("TButton", background=[("active", accent), ("pressed", accent)],
                  foreground=[("active", bg), ("pressed", bg)])
        style.configure("TNotebook", background=bg, borderwidth=0)
        style.configure("TNotebook.Tab", background=panel, foreground=dim, padding=(14, 7))
        style.map("TNotebook.Tab", background=[("selected", bg)], foreground=[("selected", accent)])
        style.configure("TCheckbutton", background=bg, foreground=fg)
        style.map("TCheckbutton", background=[("active", bg)], foreground=[("active", accent)])
        style.configure("TEntry", fieldbackground=panel, foreground=fg)
        style.configure("TCombobox", fieldbackground=panel, foreground=fg, background=panel,
                        selectbackground=panel, selectforeground=fg)
        style.map("TCombobox", fieldbackground=[("readonly", panel), ("!disabled", panel)],
                  foreground=[("readonly", fg), ("!disabled", fg)],
                  selectbackground=[("readonly", panel)], selectforeground=[("readonly", fg)])
        style.configure("Treeview", background=panel, fieldbackground=panel, foreground=fg,
                        rowheight=max(24, tkfont.nametofont("TkDefaultFont").metrics("linespace") + 10))
        style.configure("Treeview.Heading", background=bg, foreground=dim)
        style.map("Treeview", background=[("selected", accent)], foreground=[("selected", bg)])
        self.root.configure(background=bg)
        self.status.configure(background=panel, foreground=dim)
        if hasattr(self, "preview"):
            self.preview.configure(background=bg)
        if hasattr(self, "control_canvas"):
            self.control_canvas.configure(background=bg)
        if hasattr(self, "summary"):
            self.summary.configure(background=bg, foreground=fg)
        if save:
            self.db.set_setting("font_family", self.font_family)
            self.db.set_setting("font_size", self.font_size)
            self.db.set_setting("theme", self.theme.get())
            self.db.set_setting("chart_mode", self.chart_mode.get())
            for key, value in self.colors.items():
                self.db.set_setting("color_" + key, value)
        if getattr(self, "preview_data", None):
            self.schedule_preview()

    def change_font(self, delta):
        self.font_size = max(8, min(20, self.font_size + delta))
        self.apply_appearance()
        return "break"

    def appearance(self):
        win = tk.Toplevel(self.root, padx=16, pady=14)
        win.title("Appearance")
        win.transient(self.root)
        win.columnconfigure(1, weight=1)
        family = tk.StringVar(value=self.font_family)
        size = tk.IntVar(value=self.font_size)
        ttk.Label(win, text="Font").grid(row=0, column=0, sticky="w", padx=(0, 12), pady=5)
        ttk.Combobox(win, textvariable=family, values=FONT_CHOICES, state="readonly").grid(
            row=0, column=1, sticky="ew", pady=5)
        ttk.Label(win, text="Text size (Ctrl + + / Ctrl + −)").grid(row=1, column=0, sticky="w",
                                                                    padx=(0, 12), pady=5)
        ttk.Spinbox(win, from_=8, to=20, textvariable=size, width=6).grid(row=1, column=1, sticky="w", pady=5)
        controls = ttk.Frame(win)
        controls.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 4))
        for key, title in (("background", "Background"), ("text", "Text"), ("accent", "Accent")):
            def pick(color_key=key):
                chosen = colorchooser.askcolor(self.colors[color_key], parent=win)[1]
                if chosen:
                    if self.theme.get() != "Custom":
                        old = self.palette()
                        self.colors.update(background=old[0], text=old[2], accent=old[4])
                    self.colors[color_key] = chosen
                    self.theme.set("Custom")
                    self.apply_appearance()
            ttk.Button(controls, text=title + " color", command=pick).pack(side="left", padx=(0, 6))

        def apply():
            self.font_family = family.get()
            try:
                self.font_size = max(8, min(20, int(size.get())))
            except (ValueError, tk.TclError):
                self.font_size = 10
            self.apply_appearance()
            self.refresh()
            win.destroy()
        ttk.Button(win, text="Apply", command=apply).grid(row=3, column=1, sticky="e", pady=(8, 0))

    def export(self, kind):
        path = filedialog.asksaveasfilename(defaultextension=kind, initialfile="playcard-history" + kind,
                                            filetypes=[(kind[1:].upper(), "*" + kind)])
        if path:
            core.export(self.db, path)
            self.status.config(text=f"Saved {path}")

    def quit(self):
        try:
            self.tracker.close()
        finally:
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
