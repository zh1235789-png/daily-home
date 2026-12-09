import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

import outfit

JST = outfit.JST


class OutfitTest(unittest.TestCase):
    def test_target_date(self):
        self.assertEqual(outfit.target_date(dt.datetime(2026, 12, 9, 5, tzinfo=JST)).isoformat(), "2026-12-09")
        self.assertEqual(outfit.target_date(dt.datetime(2026, 12, 9, 18, 50, tzinfo=JST)).isoformat(), "2026-12-10")

    def test_drink_from_calendar(self):
        ev = [{"date": "2026-12-09", "time": "19:00", "title": "医局の忘年会"},
              {"date": "2026-12-10", "time": "12:00", "title": "食事"},
              {"date": "2026-12-11", "time": "", "title": "飲み会"}]
        self.assertTrue(outfit.drink_from_calendar(ev, "2026-12-09"))
        self.assertFalse(outfit.drink_from_calendar(ev, "2026-12-10"))  # 昼
        self.assertFalse(outfit.drink_from_calendar(ev, "2026-12-11"))  # 時刻なし
        self.assertFalse(outfit.drink_from_calendar(None, "2026-12-09"))

    def test_load_note(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "n.json"
            p.write_text(json.dumps({"date": "2026-12-09", "drink": True, "mode": "date", "note": "夜は冷える"}))
            self.assertEqual(outfit.load_note(p, "2026-12-09"), {"drink": True, "mode": "date", "note": "夜は冷える"})
            self.assertIsNone(outfit.load_note(p, "2026-12-10"))
            p.write_text(json.dumps({"date": "2026-12-09", "drink": "yes", "mode": "x"}))
            self.assertEqual(outfit.load_note(p, "2026-12-09"), {})
            p.write_text("{")
            self.assertIsNone(outfit.load_note(p, "2026-12-09"))


if __name__ == "__main__":
    unittest.main()
