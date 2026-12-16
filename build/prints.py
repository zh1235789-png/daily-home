#!/usr/bin/env python3
"""3Dプリンターで作るものリスト（Obsidian）を読んで、デイリーホームの「🖨 今日の造形」と「🖨 3Dプリンター」ページに渡す（2026-12-16〜）。

読むもの
- 「## 先に作るP2Sのカスタマイズ」（group=custom）と「## 作るもの」（group=main）の一番左の `- [ ]` / `- [x]` の行（作る物）と、
  その下の字下げした行。子の行から拾うのは フィラメント（素材と量）、印刷時間の目安、まだ決まっていないこと
  （未定・印刷前に・先に試すこと）、「〜を買ってから」（それまで刷れない）
- 作る物の下の「🛒 買う物:」に並ぶ `    - [ ]`（買う物。parent=作る物の名前）
- ほかの節（P2Sの道具・フィラメントの合計など）の一番左の `- [ ]`（買う物。parent=節の名前）

チェックの書き戻し（apply_sync）
- ページで付けた・外したチェックは、ほかのチェックと同じ同期（checks_sync.json {ID: [0/1, issue番号, 日付]}）で Mac に届く
- build.py がそのうち作るものリストの項目のIDで、まだ書き戻していない新しい issue のものだけをノートの [ ] / [x] に反映する
  （書き戻した issue 番号は prints_applied.json に残す。あとで Obsidian で手で直しても、古い同期で戻さない）
- ID は「種類・親・名前」の10桁ハッシュ（公開 issue に載るのはこの ID だけ）。名前を書き換えると別の物になるので、
  名前を変えた直後に送られた古いチェックは捨てられる（ノートが正）
"""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

VAULT = Path.home() / "Library/Mobile Documents/iCloud~md~obsidian/Documents/Obsidian Vault"
PATH = VAULT / "07_Knowledge/3Dプリンターで作るものリスト.md"
GUIDE = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/開発・ツール/3Dプリント/P2S Combo スタートガイド（修正版）.html"
GROUPS = {"先に作るP2Sのカスタマイズ": "custom", "作るもの": "main"}
SKIP = {"メモ"}  # 買う物として読まない節
GUIDE_MAX = 400_000


def pid(*parts):
    return hashlib.sha1("|".join(("print",) + parts).encode()).hexdigest()[:10]


def plain(s):
    """太字・wikilink の記号を外す"""
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    return s.replace("**", "").replace("~~", "").strip()


def short_name(s):
    """「プロジェクタースツール（…用。…）」→「プロジェクタースツール」"""
    return re.split(r"[（(]", s, 1)[0].strip() or s


def parse(md, with_lines=False):
    """作る物と買う物の一覧。with_lines=True なら (items, buys, {id: 行番号}) を返す"""
    items, buys, where = [], [], {}
    sect, group, cur, in_buy = None, None, None, False
    for no, line in enumerate(md.splitlines()):
        h = re.match(r"^##\s+(.+?)\s*$", line)
        if h:
            sect, cur, in_buy = h.group(1), None, False
            group = GROUPS.get(sect)
            continue
        if sect is None or sect in SKIP:
            continue
        top = re.match(r"^- \[( |x|X)\] (.+)$", line)
        if group is None:
            if top:  # 道具・フィラメントなどの買う物
                text = plain(top.group(2))
                b = {"id": pid("buy", sect, text), "parent": sect, "text": text[:120], "done": top.group(1) != " "}
                buys.append(b); where[b["id"]] = no
            continue
        if top:
            full = plain(top.group(2))
            name = short_name(full)[:60]
            cur = {"id": pid("make", group, name), "group": group, "name": name, "detail": full[:200],
                   "done": top.group(1) != " ", "material": None, "time": None, "time_est": False, "todo": [], "wait": None}
            items.append(cur); where[cur["id"]] = no
            in_buy = False
            continue
        if cur is None:
            continue
        sub = re.match(r"^    - \[( |x|X)\] (.+)$", line)
        if sub and in_buy:
            text = plain(sub.group(2))
            b = {"id": pid("buy", cur["name"], text), "parent": cur["name"], "text": text[:120], "done": sub.group(1) != " "}
            buys.append(b); where[b["id"]] = no
            continue
        child = re.match(r"^  - (.+)$", line)  # 一段下の行だけ（孫は見ない）
        if not child:
            if line.strip() and not line.startswith(" "):
                cur = None
            continue
        t = plain(child.group(1))
        in_buy = t.startswith("🛒")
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
    return (items, buys, where) if with_lines else (items, buys)


def apply_sync(md, sync, applied):
    """同期で届いたチェックのうち、まだ書き戻していないものをノートへ。(新しいmd, 新しいapplied, 変えたID) を返す"""
    _, _, where = parse(md, with_lines=True)
    lines = md.split("\n")
    applied = dict(applied)
    changed = []
    for cid, v in (sync or {}).items():
        if cid not in where or not isinstance(v, list) or len(v) < 2 or not isinstance(v[1], int):
            continue
        if v[1] <= applied.get(cid, 0):
            continue
        applied[cid] = v[1]
        no = where[cid]
        want = "x" if v[0] else " "
        new = re.sub(r"^(\s*- \[)[ xX](\])", lambda m: m.group(1) + want + m.group(2), lines[no], count=1)
        if new != lines[no]:
            lines[no] = new
            changed.append(cid)
    return "\n".join(lines), applied, changed


def write_atomic(path, text):
    fd, tmp = tempfile.mkstemp(dir=str(Path(path).parent), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, path)


def sync_to_note(sync_path, applied_path, path=PATH):
    """checks_sync.json の新しいチェックを作るものリストへ書き戻す。失敗しても公開は止めない"""
    try:
        sync = json.loads(Path(sync_path).read_text())
    except (OSError, ValueError):
        return []
    try:
        applied = json.loads(Path(applied_path).read_text())
        if not isinstance(applied, dict):
            applied = {}
    except (OSError, ValueError):
        applied = {}
    try:
        md = Path(path).read_text()
    except OSError:
        return []
    new_md, new_applied, changed = apply_sync(md, sync if isinstance(sync, dict) else {}, applied)
    if changed:
        write_atomic(path, new_md)
    if new_applied != applied:
        Path(applied_path).parent.mkdir(parents=True, exist_ok=True)
        write_atomic(applied_path, json.dumps(new_applied))
    return changed


def load_guide(path=GUIDE):
    try:
        html = Path(path).read_text()
    except OSError:
        return None
    return html if len(html) < GUIDE_MAX else None


def load(path=PATH, guide=GUIDE):
    """読めなければ None（ページは欄を出さない）"""
    try:
        md = Path(path).read_text()
    except OSError:
        return None
    items, buys = parse(md)
    if not items:
        return None
    return {"items": items, "buys": buys, "guide": load_guide(guide)}


if __name__ == "__main__":
    d = load()
    if d:
        d["guide"] = (len(d["guide"]) if d["guide"] else None)
    print(json.dumps(d, ensure_ascii=False, indent=1))
