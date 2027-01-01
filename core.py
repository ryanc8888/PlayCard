"""Storage, session timing, date ranges, stats and export. No Windows or UI code."""
import csv, json, sqlite3
from datetime import datetime, timedelta
from pathlib import Path

MAX_GAP, MIN_SESSION = 30, 30  # seconds
APP_VERSION = "4.0.0"
PERIODS = ("Today", "Past 6 hours", "Past 24 hours", "This week", "This month", "Custom")
LIBRARIES = ("\\steamapps\\common\\", "\\epic games\\", "\\gog galaxy\\games\\",
             "\\riot games\\", "\\xboxgames\\")
SKIP_FOLDERS = {"launcher", "riot client", "steamworks shared", "steamvr", "wallpaper_engine", "directxredist"}
SKIP_EXE = ("crash", "setup", "redist", "install", "launcher", "anticheat", "webhelper", "unins")

def identify(exe, path, custom):
    """Return (key, name) if this program counts as a game, else None."""
    exe = exe.lower()
    if exe in custom:
        return custom[exe]
    if any(word in exe for word in SKIP_EXE):
        return None
    low = path.lower()
    if exe == "robloxplayerbeta.exe" and "\\roblox\\versions\\" in low:
        return "app:roblox", "Roblox"
    for marker in LIBRARIES:
        if marker in low:
            rest = path[low.index(marker) + len(marker):]
            folder, slash, _ = rest.partition("\\")
            if slash and folder.lower() not in SKIP_FOLDERS:
                return "folder:" + folder.lower(), folder
    return None

class DB:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.con = sqlite3.connect(str(path))
        self.con.executescript("""
            CREATE TABLE IF NOT EXISTS games(id INTEGER PRIMARY KEY, key TEXT UNIQUE,
                name TEXT NOT NULL, ignored INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY, game INTEGER NOT NULL,
                start REAL NOT NULL, end REAL NOT NULL, source TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT NOT NULL);""")

    def run(self, sql, *args):
        with self.con:  # commits, or rolls back on error
            return self.con.execute(sql, args)

    def rows(self, sql, *args):
        return self.run(sql, *args).fetchall()

    def close(self):
        self.con.close()

    def setting(self, key, default=None):
        found = self.rows("SELECT value FROM settings WHERE key=?", key)
        return found[0][0] if found else default

    def set_setting(self, key, value):
        self.run("INSERT INTO settings(key,value) VALUES(?,?) "
                 "ON CONFLICT(key) DO UPDATE SET value=excluded.value", key, str(value))

    def game(self, key, name):
        """(id, ignored) for a detected game. A user's rename is kept."""
        found = self.rows("SELECT id, ignored FROM games WHERE key=?", key)
        return found[0] if found else (self.run("INSERT INTO games(key,name) VALUES(?,?)", key, name).lastrowid, 0)

    def named(self, name):
        found = self.rows("SELECT id FROM games WHERE name=?", name)
        return found[0][0] if found else self.run("INSERT INTO games(name) VALUES(?)", name).lastrowid

    def add_program(self, exe, name):
        gid, _ = self.game("exe:" + exe.lower(), name)
        self.run("UPDATE games SET name=?, ignored=0 WHERE id=?", name, gid)

    def custom(self):
        return {k[4:]: (k, n) for k, n in self.rows("SELECT key, name FROM games WHERE key LIKE 'exe:%'")}

    def names(self):
        return [r[0] for r in self.rows("SELECT DISTINCT name FROM games ORDER BY name")]

    def rename(self, old, new):
        self.run("UPDATE games SET name=? WHERE name=?", new, old)

    def ignore(self, name):
        self.run("UPDATE games SET ignored=1 WHERE name=?", name)

    def add_session(self, name, start, end, source="manual"):
        return self.run("INSERT INTO sessions(game,start,end,source) VALUES(?,?,?,?)",
                        self.named(name), start, end, source).lastrowid

    def edit(self, sid, name, start, end):
        current = self.rows("SELECT g.name, g.id FROM sessions s JOIN games g ON g.id=s.game WHERE s.id=?", sid)[0]
        gid = current[1] if current[0] == name else self.named(name)
        self.run("UPDATE sessions SET game=?, start=?, end=?, source='edited' WHERE id=?", gid, start, end, sid)

    def delete(self, sid):
        self.run("DELETE FROM sessions WHERE id=?", sid)

    def sessions(self, a=0, b=1e12):
        return [dict(zip(("id", "name", "start", "end", "source"), r)) for r in self.rows(
            "SELECT s.id, g.name, s.start, s.end, s.source FROM sessions s JOIN games g ON g.id=s.game "
            "WHERE s.end>? AND s.start<? ORDER BY s.start", a, b)]

class Tracker:
    """Each heartbeat saves the end time, so a crash loses only a few seconds."""
    def __init__(self, db):
        self.db, self.active, self.last = db, {}, None

    def tick(self, found, wall, mono):
        if self.last:
            dw, dm = wall - self.last[0], mono - self.last[1]
            if not 0 <= dm <= MAX_GAP or abs(dw - dm) > MAX_GAP:
                self.close()  # sleep, freeze or clock change: end at the last heartbeat
        self.last = (wall, mono)
        for key in list(self.active):
            if key not in found:
                self.finish(key)
        for key, name in found.items():
            gid, ignored = self.db.game(key, name)
            if ignored:
                if key in self.active:
                    self.finish(key)
            elif key in self.active:
                self.db.run("UPDATE sessions SET end=? WHERE id=?", wall, self.active[key])
            else:
                self.active[key] = self.db.run(
                    "INSERT INTO sessions(game,start,end,source) VALUES(?,?,?,'auto')", gid, wall, wall).lastrowid

    def finish(self, key):
        self.db.run("DELETE FROM sessions WHERE id=? AND end-start<?", self.active.pop(key), MIN_SESSION)

    def close(self):
        for key in list(self.active):
            self.finish(key)

def period(name, now=None, first="", last=""):
    now = now or datetime.now()
    end = now.timestamp()
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if name.startswith("Past"):
        return end - int(name.split()[1]) * 3600, end
    if name == "Custom":
        a = datetime.strptime(first.strip(), "%Y-%m-%d")
        b = datetime.strptime(last.strip(), "%Y-%m-%d") + timedelta(1)  # last day included
        if b <= a:
            raise ValueError("The end date is before the start date.")
        return a.timestamp(), b.timestamp()
    a = {"Today": day, "This week": day - timedelta(now.weekday()), "This month": day.replace(day=1)}[name]
    return a.timestamp(), end

def stats(sessions, a, b):
    """Sessions are clipped to the period before anything is added up."""
    inside = [{**s, "start": max(s["start"], a), "end": min(s["end"], b)} for s in sessions]
    inside = [{**s, "seconds": s["end"] - s["start"]} for s in inside if s["end"] > s["start"]]
    games = {}
    for s in inside:
        games[s["name"]] = games.get(s["name"], 0) + s["seconds"]
    return {"total": sum(games.values()), "games": sorted(games.items(), key=lambda g: -g[1]),
            "sessions": inside, "longest": max(inside, key=lambda s: s["seconds"], default=None),
            "range_start": a, "range_end": b}

def duration(seconds):
    m = int(seconds // 60)
    return f"{m // 60}h {m % 60:02}m" if m >= 60 else f"{m}m" if m else "<1m"

def stamp(t):
    return datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M")

def export(db, path):
    """CSV or JSON, chosen by the file extension."""
    out = [{"game": s["name"], "start": datetime.fromtimestamp(s["start"]).astimezone().isoformat("T", "seconds"),
            "end": datetime.fromtimestamp(s["end"]).astimezone().isoformat("T", "seconds"),
            "seconds": round(s["end"] - s["start"]), "source": s["source"]} for s in db.sessions()]
    with open(path, "w", newline="", encoding="utf-8") as f:
        if str(path).lower().endswith(".json"):
            json.dump({"version": 1, "sessions": out}, f, indent=2)
        else:
            w = csv.DictWriter(f, ["game", "start", "end", "seconds", "source"])
            w.writeheader()
            for row in out:  # stop spreadsheets reading a name as a formula
                if row["game"].startswith(("=", "+", "-", "@")):
                    row = {**row, "game": "'" + row["game"]}
                w.writerow(row)

def import_json(db, path):
    """Restore sessions from a PlayCard JSON backup, skipping exact duplicates.
    Returns (imported_count, skipped_count)."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("sessions"), list):
        raise ValueError("This file is not a valid PlayCard JSON backup.")
    existing = {(s["name"], round(s["start"]), round(s["end"])) for s in db.sessions()}
    imported = skipped = 0
    for item in raw["sessions"]:
        if not isinstance(item, dict):
            skipped += 1
            continue
        name = str(item.get("game", "")).strip()
        try:
            start_dt = datetime.fromisoformat(str(item["start"]))
            end_dt = datetime.fromisoformat(str(item["end"]))
            start_ts, end_ts = start_dt.timestamp(), end_dt.timestamp()
        except (KeyError, ValueError, OSError):
            skipped += 1
            continue
        if not name or end_ts <= start_ts:
            skipped += 1
            continue
        key = (name, round(start_ts), round(end_ts))
        if key in existing:
            skipped += 1
            continue
        source = str(item.get("source", "manual")).strip() or "manual"
        db.add_session(name, start_ts, end_ts, source)
        existing.add(key)
        imported += 1
    return imported, skipped
