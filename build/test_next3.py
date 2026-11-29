# python3 build/test_next3.py
import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from next3 import fallback, load, message

T = dt.date(2026, 12, 1)


class N(unittest.TestCase):
    def test_load(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "n.json"
            p.write_text(json.dumps({"date": "2026-12-01", "items": [{"text": " A ", "why": "w"}, {"text": ""}, {"text": "B"}, {"text": "C"}, {"text": "D"}]}))
            n = load(p)
            self.assertEqual([x["text"] for x in n["items"]], ["A", "B", "C"])
            p.write_text('{"date": "", "items": []}')
            self.assertIsNone(load(p))
            p.write_text("{broken")
            self.assertIsNone(load(p))
            self.assertIsNone(load(Path(d) / "none.json"))

    def test_fallback_order(self):
        hub = {"week": [{"text": "**週A**", "due": None, "done": False}, {"text": "済", "due": None, "done": True},
                        {"text": "週B", "due": "2026-12-03", "done": False}],
               "dated": [{"text": "切れ", "due": "2026-11-28", "done": False}, {"text": "明日期限", "due": "2026-12-01", "done": False}]}
        ev = [{"date": "2026-12-01", "time": "", "title": "⏰ 申込"}, {"date": "2026-12-01", "time": "9:00", "title": "会議"}]
        p = fallback(hub, ev, T)
        self.assertEqual([x["text"] for x in p], ["切れ", "明日期限", "申込"])
        p = fallback({"week": [{"text": "週A", "due": None, "done": False}]}, ev[1:], T)
        self.assertEqual([x["text"] for x in p], ["週A", "会議"])
        self.assertEqual(fallback({}, [], T), [])

    def test_message(self):
        title, body = message([{"text": "A", "why": "w"}, {"text": "B", "why": ""}], T)
        self.assertEqual(title, "🌙 明日の3つ（12/1 火）")
        self.assertTrue(body.startswith("1. A（w）\n2. B\n"))


if __name__ == "__main__":
    unittest.main()
