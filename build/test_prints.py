import unittest
from prints import parse, apply_sync, pid

MD = """# x
## 先に作るP2Sのカスタマイズ
- [x] プープシュート（背面）
  - フィラメント: PETG 黒系（PLAでも可）
## 作るもの
- [ ] 台（[[KH270V]]用）
  - **フィラメント: PETG 0.8〜1.2kg**。印刷時間の目安 28〜45時間
    - 孫の行 未定: 拾わない
  - 🛒 買う物:
    - [ ] ゴム脚6つ
    - [x] 滑り止めシート
  - 未定（要実測）: 高さ
  - **設計は Mac mini（M6）を買ってから**
## P2Sの道具（買う物）
- [ ] ノギス
## メモ
- [ ] これは読まない
"""

class T(unittest.TestCase):
    def test_parse(self):
        it, buys = parse(MD)
        self.assertEqual([i["name"] for i in it], ["プープシュート", "台"])
        self.assertTrue(it[0]["done"])
        self.assertEqual(it[0]["group"], "custom")
        self.assertEqual(it[0]["material"], "PETG 黒系")
        self.assertEqual(it[1]["material"], "PETG 0.8〜1.2kg")
        self.assertEqual(it[1]["time"], "28〜45時間")
        self.assertFalse(it[1]["time_est"])
        self.assertEqual(it[1]["todo"], ["高さ"])
        self.assertIn("買ってから", it[1]["wait"])
        self.assertEqual([(b["parent"], b["text"], b["done"]) for b in buys],
                         [("台", "ゴム脚6つ", False), ("台", "滑り止めシート", True), ("P2Sの道具（買う物）", "ノギス", False)])
        self.assertRegex(it[1]["id"], r"^[0-9a-f]{10}$")
        it2, _ = parse("## 作るもの\n- [ ] 箱\n  - 印刷時間の目安 30分〜1時間（推定・標準）\n")
        self.assertEqual(it2[0]["time"], "30分〜1時間")
        self.assertTrue(it2[0]["time_est"])

    def test_apply_sync(self):
        it, buys = parse(MD)
        tai, nogi, sheet = it[1]["id"], buys[2]["id"], buys[1]["id"]
        sync = {tai: [1, 50, "d"], nogi: [1, 51, "d"], sheet: [0, 52, "d"], "ffffffffff": [1, 53, "d"]}
        md2, applied, changed = apply_sync(MD, sync, {})
        self.assertIn("- [x] 台（[[KH270V]]用）", md2)
        self.assertIn("- [x] ノギス", md2)
        self.assertIn("    - [ ] 滑り止めシート", md2)
        self.assertEqual(sorted(changed), sorted([tai, nogi, sheet]))
        self.assertEqual(md2.count("\n"), MD.count("\n"))
        # 書き戻したあと Obsidian で手で戻しても、同じ issue では戻さない
        md3, applied2, changed2 = apply_sync(MD, sync, applied)
        self.assertEqual(changed2, [])
        self.assertEqual(md3, MD)
        # 新しい issue なら反映
        md4, _, ch = apply_sync(MD, {tai: [1, 60, "d"]}, applied)
        self.assertEqual(ch, [tai])

if __name__ == "__main__":
    unittest.main()
