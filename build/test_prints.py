import unittest
from prints import parse

MD = """# x
## 先に作るP2Sのカスタマイズ
- [x] プープシュート（背面）
  - フィラメント: PETG 黒系（PLAでも可）
## 作るもの
- [ ] 台（[[KH270V]]用）
  - **フィラメント: PETG 0.8〜1.2kg**。印刷時間の目安 28〜45時間
    - 孫の行 未定: 拾わない
  - 未定（要実測）: 高さ
  - **設計は Mac mini（M6）を買ってから**
## フィラメントの合計
- [ ] PETG 1kg巻 ×8
"""

class T(unittest.TestCase):
    def test_parse(self):
        it = parse(MD)
        self.assertEqual([i["name"] for i in it], ["プープシュート", "台"])
        self.assertTrue(it[0]["done"])
        self.assertEqual(it[0]["group"], "custom")
        self.assertEqual(it[0]["material"], "PETG 黒系")
        self.assertEqual(it[1]["material"], "PETG 0.8〜1.2kg")
        self.assertEqual(it[1]["time"], "28〜45時間")
        self.assertFalse(it[1]["time_est"])
        it2 = parse("## 作るもの\n- [ ] 箱\n  - 印刷時間の目安 30分〜1時間（推定・標準）\n")
        self.assertEqual(it2[0]["time"], "30分〜1時間")
        self.assertTrue(it2[0]["time_est"])
        self.assertEqual(it[1]["todo"], ["高さ"])
        self.assertIn("買ってから", it[1]["wait"])

if __name__ == "__main__":
    unittest.main()
