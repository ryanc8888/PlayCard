import json, tempfile, unittest
from datetime import datetime
from pathlib import Path
import core

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.db = core.DB(self.folder / "t.db")

    def tearDown(self):
        self.db.close()

    def play(self, tracker, seconds, start=0, found={"k": "Game"}):
        for t in range(start, start + seconds + 1, 3):
            tracker.tick(found, 1000 + t, t)

    def lengths(self):
        return [s["end"] - s["start"] for s in self.db.sessions()]

    def test_sleep_splits_and_is_not_counted(self):
        t = core.Tracker(self.db)
        self.play(t, 60)
        self.play(t, 60, start=5000)
        self.assertEqual(self.lengths(), [60, 60])

    def test_crash_keeps_last_heartbeat_and_short_launch_is_dropped(self):
        self.play(core.Tracker(self.db), 90)  # never closed
        self.assertEqual(self.lengths(), [90])
        t = core.Tracker(self.db)
        self.play(t, 6, start=200, found={"x": "Blip"})
        t.tick({}, 1210, 210)
        self.assertEqual(self.lengths(), [90])

    def test_periods(self):
        now = datetime(2026, 12, 30, 15, 0)  # a Wednesday
        start = lambda name: datetime.fromtimestamp(core.period(name, now)[0])
        self.assertEqual(start("This week"), datetime(2026, 12, 28))
        self.assertEqual(start("This month"), datetime(2026, 12, 1))
        a, b = core.period("Past 6 hours", now)
        self.assertEqual(b - a, 21600)
        a, b = core.period("Custom", now, "2026-12-01", "2026-12-01")
        self.assertEqual(datetime.fromtimestamp(b), datetime(2026, 12, 2))
        with self.assertRaises(ValueError):
            core.period("Custom", now, "2026-12-02", "2026-12-01")

    def test_stats_clip_to_period(self):
        self.db.add_session("A", 0, 100)
        self.db.add_session("B", 150, 180)
        data = core.stats(self.db.sessions(), 50, 160)
        self.assertEqual((data["total"], len(data["sessions"]), data["longest"]["name"]), (60, 2, "A"))

    def test_detection_edit_and_export(self):
        path = "D:\\SteamLibrary\\steamapps\\common\\Hades\\x64\\Hades.exe"
        self.assertEqual(core.identify("Hades.exe", path, {}), ("folder:hades", "Hades"))
        self.assertIsNone(core.identify("chrome.exe", "C:\\Chrome\\chrome.exe", {}))
        # Use a realistic modern timestamp: Windows localtime conversion can
        # reject synthetic Unix-epoch values even though normal sessions work.
        start = datetime(2026, 12, 30, 12, 0).timestamp()
        sid = self.db.add_session("Old", start, start + 1000)
        self.db.edit(sid, "New", start, start + 600)
        core.export(self.db, self.folder / "h.json")
        saved = json.loads((self.folder / "h.json").read_text())["sessions"][0]
        self.assertEqual((saved["game"], saved["seconds"]), ("New", 600))
        self.assertEqual(saved["start"], datetime.fromtimestamp(start).astimezone().isoformat("T", "seconds"))

    def test_recap_png(self):
        import recap
        self.db.add_session("A very long game name " * 5, 0, 7200)
        image = recap.render(core.stats(self.db.sessions(), 0, 9000), "Today", "Paper",
                             {"total", "counts", "longest", "games", "sessions"})
        image.save(self.folder / "r.png")
        self.assertEqual(image.width, 1080)

    def test_recap_empty_sections(self):
        import recap
        self.db.add_session("Hades", 0, 1800)
        image = recap.render(core.stats(self.db.sessions(), 0, 3600), "Today", "Midnight", set())
        self.assertEqual(image.width, 1080)

    def test_import_json_roundtrip_and_dedupe(self):
        start = datetime(2026, 12, 30, 14, 0).timestamp()
        self.db.add_session("Balatro", start, start + 1800, "auto")
        backup = self.folder / "backup.json"
        core.export(self.db, backup)
        # Re-importing into the same DB skips the duplicate
        self.assertEqual(core.import_json(self.db, backup), (0, 1))
        # Importing into a fresh DB restores it
        fresh = core.DB(self.folder / "fresh.db")
        try:
            self.assertEqual(core.import_json(fresh, backup), (1, 0))
            restored = fresh.sessions()
            self.assertEqual((restored[0]["name"], round(restored[0]["end"] - restored[0]["start"])),
                             ("Balatro", 1800))
        finally:
            fresh.close()

    def test_import_json_rejects_invalid_and_skips_bad_entries(self):
        bad = self.folder / "bad.json"
        bad.write_text('{"nope": []}', encoding="utf-8")
        with self.assertRaises(ValueError):
            core.import_json(self.db, bad)
        partial = self.folder / "partial.json"
        partial.write_text(json.dumps({"version": 1, "sessions": [
            {"game": "", "start": "2026-12-30T10:00:00+00:00", "end": "2026-12-30T11:00:00+00:00"},
            {"game": "BadTime", "start": "not-a-date", "end": "2026-12-30T11:00:00+00:00"},
            {"game": "Hades", "start": "2026-12-30T12:00:00+00:00", "end": "2026-12-30T11:00:00+00:00"},
            {"game": "Hades", "start": "2026-12-30T10:00:00+00:00", "end": "2026-12-30T11:00:00+00:00"},
        ]}), encoding="utf-8")
        self.assertEqual(core.import_json(self.db, partial), (1, 3))

if __name__ == "__main__":
    unittest.main()
