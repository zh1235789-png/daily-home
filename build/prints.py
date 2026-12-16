#!/usr/bin/env python3
"""3Dプリンターで作るものリスト（Obsidian）を読んで、デイリーホームの「🖨 今日の造形」用に渡す（2026-12-16〜）。

- 読むのは「## 先に作るP2Sのカスタマイズ」（group=custom）と「## 作るもの」（group=main）の
  一番左の `- [ ]` / `- [x]` の行と、その下の字下げした行だけ
- 子の行から拾うもの: フィラメント（素材と量）、印刷時間の目安、まだ決まっていないこと（未定・印刷前に・先に試すこと）、
  「〜を買ってから」（それまで刷れない）
- どれを勧めるかはページ側（純粋関数）が日付で決める。ここは材料を渡すだけ
"""
import re
from pathlib import Path

VAULT = Path.home() / "Library/Mobile Documents/iCloud~md~obsidian/Documents/Obsidian Vault"
PATH = VAULT / "07_Knowledge/3Dプリンターで作るものリスト.md"
GROUPS = {"先に作るP2Sのカスタマイズ": "custom", "作るもの": "main"}


def plain(s):
    """太字・wikilink の記号を外す"""
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    return s.replace("**", "").replace("~~", "").strip()


def short_name(s):
    """「プロジェクタースツール（…用。…）」→「プロジェクタースツール」"""
    return re.split(r"[（(]", s, 1)[0].strip() or s


def parse(md):
    items, group, cur = [], None, None
    for line in md.splitlines():
        h = re.match(r"^##\s+(.+?)\s*$", line)
        if h:
            group, cur = GROUPS.get(h.group(1)), None
            continue
        if group is None:
            continue
        top = re.match(r"^- \[( |x|X)\] (.+)$", line)
        if top:
            full = plain(top.group(2))
            cur = {"group": group, "name": short_name(full)[:60], "detail": full[:200],
                   "done": top.group(1) != " ", "material": None, "time": None, "time_est": False, "todo": [], "wait": None}
            items.append(cur)
            continue
        if cur is None:
            continue
        child = re.match(r"^  - (.+)$", line)  # 一段下の行だけ（孫は見ない）
        if not child:
            if line.strip() and not line.startswith(" "):
                cur = None
            continue
        t = plain(child.group(1))
        m = re.search(r"フィラメント:\s*([^（(。]+)", t)
        if m and not cur["material"]:
            cur["material"] = m.group(1).strip()[:60]
        m = re.search(r"印刷時間の目安[:：]?\s*([^（(。、]+)", t)
        if m and not cur["time"]:
            cur["time"] = m.group(1).strip()[:30]
            cur["time_est"] = "推定" in t
        m = re.match(r"(未定[^:：]*|印刷前に|先に試すこと)[:：]\s*(.+)", t)
        if m and m.group(2).strip():
            cur["todo"].append(m.group(2).strip()[:160])
        if "買ってから" in t and not cur["wait"]:
            cur["wait"] = t[:120]
    return items


def load(path=PATH):
    """読めなければ None（ページは欄を出さない）"""
    try:
        md = Path(path).read_text()
    except OSError:
        return None
    items = parse(md)
    return {"items": items} if items else None


if __name__ == "__main__":
    import json
    print(json.dumps(load(), ensure_ascii=False, indent=1))
