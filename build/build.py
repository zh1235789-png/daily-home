#!/usr/bin/env python3
"""デイリーホームのデータを作る。

Obsidian のタスクハブ・今日のOETノート・ルーティンの実行記録（Claude Routines）、
筋トレAIコーチの週の予定（ラン・筋トレ）、それと ~/.config/daily-home/ に置いた
calendar.json / gmail.json（Claude のスケジュールタスクが書く）をまとめて、
パスフレーズで暗号化した data.enc.json をリポジトリ直下に書き出す。

公開リポジトリなので、平文はリポジトリに一切置かない。
  python3 build/build.py            # 暗号化して data.enc.json を更新
  python3 build/build.py --plain    # 平文JSONを標準出力へ（確認用）
"""
import base64
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HOME = Path.home()
VAULT = HOME / "Library/Mobile Documents/iCloud~md~obsidian/Documents/Obsidian Vault"
HUB = VAULT / "03_Personal/03.1_Tasks/タスクハブ.md"
OET = VAULT / "📌 今日のOET学習.md"
ROUTINES = VAULT / "09_Projects/Claude Routines"
DAILY = VAULT / "04_Journal/04.1_Daily"
SCORES = VAULT / "04_Journal/04.2_Weekly/週の点数.md"
COACH = HOME / "workout-ai-coach/index.html"
CONF = HOME / ".config/daily-home"
REPO = Path(__file__).resolve().parent.parent
ITERATIONS = 200_000


# ---------- 共通 ----------

def item_id(*parts):
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:10]


def section(md, heading_prefix):
    """`## <prefix>` から次の `## ` まで（見出し行は除く）。"""
    m = re.search(rf"^## {re.escape(heading_prefix)}.*$", md, re.M)
    if not m:
        return ""
    rest = md[m.end():]
    n = re.search(r"^## ", rest, re.M)
    return rest[: n.start()] if n else rest


def links(text):
    """末尾の「→ [[ノート]]」を取り出し、本文から外す。"""
    notes = re.findall(r"\[\[([^\]|]+)(?:\|[^\]]+)?\]\]", text)
    if re.search(r"→\s*同上\s*$", text):
        notes = ["同上"]
    body = re.sub(r"\s*→\s*((\[\[[^\]]+\]\]\s*(/\s*)?)+|同上)\s*$", "", text).strip()
    return body, notes


def inherit(items):
    """「同上」のリンクは付けない。

    タスクハブの「同上」は行の並べ替えで指す先がずれていることがある
    （例：HIRAMATSUの行が直上のNVDAのノートを指していた）。間違ったノートへ
    飛ばすより、リンク無しのほうがよい。
    """
    for it in items:
        if it["notes"] == ["同上"]:
            it["notes"] = []
    return items


def is_struck(text):
    t = text.strip().strip("*").strip()
    return t.startswith("~~") and "~~" in t[2:]


def infer_date(y, m, d):
    try:
        x = dt.date(y, m, d)
    except ValueError:
        return None
    return x


DATE_RE = re.compile(r"(?:(\d{4})[/年])?(\d{1,2})/(\d{1,2})")


def parse_due(text, today):
    """期限の文字列から (start, due) を返す。日付が読めなければ (None, None)。

    例: "**10/15（木）**" → (None, 10/15)、"〜12/15" → (None, 12/15)、
        "12/1〜12/24" → (12/1, 12/24)、"2027/1/7" → (None, 2027/1/7)
    年が無ければ今年。半年以上前になるなら翌年とみなす。
    """
    plain = re.sub(r"~~.*?~~", "", text)
    found = []
    year = None
    for m in DATE_RE.finditer(plain):
        if m.group(1):
            year = int(m.group(1))
        y = year or today.year
        x = infer_date(y, int(m.group(2)), int(m.group(3)))
        if x is None:
            continue
        if not m.group(1) and year is None and (today - x).days > 183:
            x = x.replace(year=x.year + 1)
        found.append(x)
    if not found:
        return None, None
    if len(found) >= 2 and "〜" in plain:
        return found[0], found[-1]
    return None, found[0]


# ---------- タスクハブ ----------

def parse_checklist(block, area):
    """`- [ ]` の箇条書き。インデントされた子項目は親の children に入れる。"""
    items = []
    for line in block.splitlines():
        m = re.match(r"^(\s*)- \[( |x|X)\] (.+)$", line)
        if not m:
            continue
        indent, mark, text = len(m.group(1).expandtabs(4)), m.group(2), m.group(3).strip()
        body, notes = links(text)
        it = {"id": item_id(area, body), "text": body, "notes": notes,
              "done": mark.lower() == "x", "children": []}
        if indent > 0 and items:
            items[-1]["children"].append(it)
        else:
            items.append(it)
    return items


def parse_table(block):
    rows = []
    for line in block.splitlines():
        if not line.startswith("|") or re.match(r"^\|\s*-", line):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        rows.append(cells)
    return rows[1:] if rows else []  # 先頭は見出し


def parse_hub(md, today):
    week = parse_checklist(section(md, "🔥"), "week")
    for it in week:
        # 「〜10/11 両親に電話」のように本文に期限が書かれていれば拾う
        m = re.match(r"^\**\s*〜\s*(\d{1,2}/\d{1,2})", it["text"])
        it["due"] = parse_due(m.group(1), today)[1].isoformat() if m else None

    dated = []
    for cells in parse_table(section(md, "📅")):
        if len(cells) < 3:
            continue
        due_s, area, what = cells[0], cells[1], cells[2]
        detail = cells[3] if len(cells) > 3 else ""
        start, due = parse_due(due_s, today)
        notes = ["同上"] if detail.strip() == "同上" else re.findall(r"\[\[([^\]|]+)", detail)
        dated.append({
            "id": item_id("dated", due_s, what),
            "label": re.sub(r"\*\*|~~", "", due_s).strip(),
            "area": area,
            "text": what,
            "notes": notes,
            "done": is_struck(due_s) or is_struck(what),
            "start": start.isoformat() if start else None,
            "due": due.isoformat() if due else None,
            "asap": "早め" in due_s,
        })

    inherit(week)
    inherit(dated)
    return {
        "week": week,
        "dated": dated,
        "big": parse_checklist(section(md, "📌"), "big"),
        "someday": parse_checklist(section(md, "🗂"), "someday"),
    }


# ---------- 今日のOET ----------

def parse_oet_note(md):
    m = re.search(r"^date:\s*(\S+)", md, re.M)
    date = m.group(1) if m else None
    m = re.search(r"^# (.+)$", md, re.M)
    title = m.group(1).strip() if m else "今日のOET学習"
    menu = []
    for cells in parse_table(section(md, "✅ 今日のメニュー")):
        if len(cells) >= 4:
            menu.append({"id": item_id("oet", date or "", cells[2]), "prio": cells[0],
                         "skill": cells[1], "text": cells[2], "time": cells[3]})
    m = re.search(r"^## ✅ 今日のメニュー（(.+?)）", md, re.M)
    total = m.group(1) if m else ""
    # 冒頭の引用（今日の要点）
    lead = []
    top = md.split("## ✅ 今日のメニュー")[0]
    for line in top.splitlines():
        if line.startswith("> ") and not re.search(r"このノートは毎朝|毎朝\d{1,2}:\d{2}に入れ替わる", line):
            lead.append(line[2:].strip())
    record = parse_checklist(section(md, "📝 終わったら記録"), "oet-rec:" + (date or ""))
    return {"date": date, "title": title, "total": total, "lead": lead,
            "menu": menu, "record": record}


# ---------- 自動作業（ルーティンの実行記録） ----------

def _fm_value(fm, key):
    m = re.search(rf"^{key}:\s*(.*)$", fm, re.M)
    if not m:
        return ""
    v = m.group(1).strip()
    if v.startswith('"'):
        try:
            return json.loads(v)
        except ValueError:
            return v.strip('"')
    return v


def summary_lines(body, limit=3):
    """要約が無い古い記録用：本文から短い行を最大 limit 行拾う（見出し・表・空行は飛ばす）。"""
    out = []
    for line in body.splitlines():
        t = line.strip()
        if not t or t.startswith(("#", "|", "---", "```")):
            continue
        t = re.sub(r"^[-*]\s+", "", t)
        out.append(t[:80])
        if len(out) >= limit:
            break
    return out


def parse_routine_note(md, stem):
    """09_Projects/Claude Routines/YYYY-MM-DD_名前.md を1件分の dict にする。"""
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", md, re.S)
    fm, body = (m.group(1), m.group(2)) if m else ("", md)
    date = stem[:10]  # 選別に使うファイル名の日付と表示をそろえる（frontmatter の date は見ない）
    name = _fm_value(fm, "routine") or stem[11:]
    body = re.sub(r"^# .*$", "", body, count=1, flags=re.M)
    headline = _fm_value(fm, "headline")
    # 成果物ノートは「|」区切りで複数書ける（例: 医学ノート更新台帳|医学ノート更新_提案）
    outputs = [s.strip() for s in _fm_value(fm, "output").split("|") if s.strip()]
    return {
        "id": item_id("routine", stem),
        "date": date,
        "time": _fm_value(fm, "time"),
        "name": name,
        "headline": headline,
        "lines": [] if headline else summary_lines(body),
        "note": stem,
        "output": outputs[0] if outputs else "",
        "outputs": outputs,
    }


def parse_routines(folder, today, days=2):
    """今日と昨日（days 日分）の実行記録を新しい順に返す。"""
    since = (today - dt.timedelta(days=days - 1)).isoformat()
    items = []
    try:
        files = sorted(folder.glob("*.md"))
    except OSError:
        return items
    for p in files:
        stem = p.stem
        if not re.match(r"^\d{4}-\d{2}-\d{2}_", stem) or stem[:10] < since or stem[:10] > today.isoformat():
            continue
        try:
            items.append(parse_routine_note(p.read_text(encoding="utf-8"), stem))
        except OSError:
            continue
    items.sort(key=lambda x: (x["date"], x["time"]), reverse=True)
    return items


# ---------- 今週の抱負（日曜の振り返りがデイリーノートに書く） ----------

def parse_goals_note(md, stem):
    """デイリーノートの「## 🎯 来週の抱負（11/16〜11/22）」を取り出す。無ければ None。"""
    m = re.search(r"^## 🎯 来週の抱負（\s*(\d{1,2})/(\d{1,2})\s*〜\s*(\d{1,2})/(\d{1,2})\s*）", md, re.M)
    if not m:
        return None
    year, note_month = int(stem[:4]), int(stem[5:7])
    sm, sd, em, ed = (int(x) for x in m.groups())
    sy = year + (1 if sm < note_month else 0)  # 12/31（日）のノートに「1/1〜1/7」と書いた場合
    start = infer_date(sy, sm, sd)
    end = infer_date(sy + (1 if em < sm else 0), em, ed)
    if not start or not end:
        return None
    items = []
    for line in section(md, "🎯 来週の抱負").splitlines():
        top = re.match(r"^- \[( |x|X)\]\s+(.+)$", line)
        if top:
            text = top.group(2).strip()
            items.append({"id": "goal:" + item_id("goal", stem, text), "text": text,
                          "done": top.group(1) != " ", "why": "", "first": ""})
            continue
        sub = re.match(r"^\s+- (理由|最初の一歩[^：:]*)[：:]\s*(.*)$", line)
        if sub and items:
            items[-1]["why" if sub.group(1) == "理由" else "first"] = sub.group(2).strip()
    if not items:
        return None
    return {"note": stem, "start": start.isoformat(), "end": end.isoformat(),
            "label": f"{sm}/{sd}〜{em}/{ed}", "items": items}


def load_goals(folder, today):
    """いちばん新しい抱負のうち、まだ期間が終わっていないもの（来週分も含む）。"""
    try:
        files = sorted((p for p in folder.glob("*.md") if re.match(r"^\d{4}-\d{2}-\d{2}$", p.stem)), reverse=True)
    except OSError:
        return None
    for p in files[:21]:
        try:
            g = parse_goals_note(p.read_text(encoding="utf-8"), p.stem)
        except OSError:
            continue
        if g:
            return g if g["end"] >= today.isoformat() else None
    return None


def parse_scores(md, keep=8):
    """週の点数ノート（~/bin/week_score.py が書く表）から直近 keep 週分を古い順に。"""
    out = []
    for line in md.splitlines():
        if not line.startswith("| ") or line.startswith(("| 週", "|---")):
            continue
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cells) < 9:
            continue
        m = re.search(r"(\d{4}-\d{2}-\d{2})", cells[0])
        label = re.sub(r"<!--.*?-->", "", re.sub(r"^\[\[[^\]]*?\\\|(.+?)\]\]$", r"\1", cells[0])).strip()
        try:
            total, move, eng = (int(re.sub(r"\D", "", c)) for c in cells[1:4])
        except ValueError:
            continue
        daily = cells[8] if len(cells) >= 10 else "—"   # 毎日の英語の列（11/16〜）が無い古い表もそのまま読む
        goals = cells[-1]
        out.append({"week": m.group(1) if m else "", "label": label, "total": total, "move": move, "eng": eng,
                    "gym": cells[4], "cardio": cells[5], "kb": cells[6], "oet": cells[7],
                    "daily": "" if daily in ("—", "-") else daily,
                    "goals": "" if goals in ("—", "-") else goals})
    out.sort(key=lambda x: x["week"])
    return out[-keep:]


def load_scores(path):
    try:
        return parse_scores(path.read_text(encoding="utf-8"))
    except OSError:
        return []


# ---------- ラン・筋トレ（筋トレAIコーチの週の予定） ----------

def find_node():
    # launchd から呼ばれると PATH に Homebrew が無いことがある
    for c in (shutil.which("node"), "/opt/homebrew/bin/node", "/usr/local/bin/node"):
        if c and Path(c).exists():
            return c
    return None


def load_training(coach=COACH):
    """曜日ごとのラン・部位・種目。読めなければ None（ページ側はセクションを出さない）。"""
    node = find_node()
    if not node or not coach.exists():
        return None
    try:
        out = subprocess.run([node, str(REPO / "build/extract_training.mjs"), str(coach)],
                             capture_output=True, text=True, timeout=20, check=True).stdout
        data = json.loads(out)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(data.get("plan"), list) or not isinstance(data.get("menus"), dict):
        return None
    return data


# ---------- 花子の米国株（YouTube の要約） ----------

def load_youtube(path, keep=10):
    """youtube_fetch.py が取った字幕を Claude が要約した youtube.json。新しい順に keep 件。"""
    data = load_json(path, None)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return None
    items = [it for it in data["items"] if isinstance(it, dict) and it.get("id") and it.get("title")]
    items.sort(key=lambda x: (x.get("date") or "", x.get("id")), reverse=True)
    return {"updated": data.get("updated"), "items": items[:keep]}


# ---------- 株価の下落アラート ----------

def load_stocks(path):
    """stock_alert.py が書いた stocks.json。壊れていれば None（ページ側は欄を出さない）。"""
    data = load_json(path, None)
    if not isinstance(data, dict) or not isinstance(data.get("alerts"), list):
        return None
    alerts = [a for a in data["alerts"] if isinstance(a, dict) and a.get("ticker") and isinstance(a.get("dd"), (int, float))]
    vix = data.get("vix")
    vix = vix if isinstance(vix, dict) and isinstance(vix.get("last"), (int, float)) else None
    return {k: data.get(k) for k in ("updated", "asof", "watching", "failed", "rules")} | {"alerts": alerts, "vix": vix}


def load_picks(path):
    """Claude が下落銘柄から選んだ買い候補 picks.json。壊れていれば None。"""
    data = load_json(path, None)
    if not isinstance(data, dict) or not isinstance(data.get("picks"), list):
        return None
    picks = [p for p in data["picks"] if isinstance(p, dict) and p.get("ticker") and p.get("level") in ("buy", "watch", "avoid")]
    sources = [x for x in data.get("sources") or [] if isinstance(x, dict) and str(x.get("url", "")).startswith("https://")]
    return {"updated": data.get("updated"), "asof": data.get("asof"), "note": data.get("note"), "picks": picks, "sources": sources}


# ---------- セール情報（Google AI Pro など） ----------

SALE_STATUS = ("sale", "none", "unknown")


def load_sales(path):
    """daily-home-refresh（朝夕）が書く sale.json。壊れていれば None（ページ側は欄を出さない）。"""
    data = load_json(path, None)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return None
    items = []
    for it in data["items"]:
        if not isinstance(it, dict) or not it.get("name") or it.get("status") not in SALE_STATUS:
            continue
        it = dict(it)
        it["sources"] = [x for x in it.get("sources") or [] if isinstance(x, dict) and str(x.get("url", "")).startswith("https://")][:5]
        items.append(it)
    return {"updated": data.get("updated"), "items": items}


# ---------- 予約した講演会（医療サイト） ----------

WEBINAR_SITES = ("m3", "carenet", "nikkei", "medpeer", "hokuto")


def load_webinars(path):
    """毎朝の m3-daily-todo（医療サイトのポイント集め）が書く webinars.json。
    形: {"updated": "...", "items": [{"date": "YYYY-MM-DD", "start": "HH:MM", "end": "HH:MM",
          "site": "m3", "title": "...", "points": "最大200a", "new": true}]}
    壊れていれば None（ページ側は欄を出さない）。日付で絞るのはページ側。"""
    data = load_json(path, None)
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return None
    items = []
    for it in data["items"]:
        if not isinstance(it, dict) or not it.get("title"):
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(it.get("date", ""))):
            continue
        if it.get("site") not in WEBINAR_SITES:
            continue
        x = {k: str(it[k])[:200] for k in ("date", "start", "end", "site", "title", "points") if it.get(k) is not None}
        x["new"] = bool(it.get("new"))
        items.append(x)
    return {"updated": data.get("updated"), "items": items}


# ---------- 医療サイトのポイント（💰 ページ） ----------

MED_SITES = ("m3", "medpeer", "carenet", "nikkei", "plamed", "hokuto")


def _num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def _strs(xs, n=40, w=300):
    return [str(x)[:w] for x in (xs if isinstance(xs, list) else []) if isinstance(x, str) and x.strip()][:n]


def _month30(m):
    """直近30日に獲得した分（med_points.py export の month30）。形が違えば None。"""
    if not isinstance(m, dict) or _num(m.get("total")) is None:
        return None
    sites = m.get("sites") if isinstance(m.get("sites"), dict) else {}
    return {"from": str(m.get("from") or "")[:10], "first": str(m.get("first") or "")[:10], "total": _num(m["total"]),
            "sites": {k: {"yen": _num(v.get("yen")) or 0, "pt": _num(v.get("pt")) or 0}
                      for k, v in sites.items() if k in MED_SITES and isinstance(v, dict)}}


def load_medsites(points_path, log_path):
    """~/bin/med_points.py が書く medpoints.json（残高・日々の増分）と、
    朝のポイント集め・昼夜の講演会視聴のタスクが書く medsites_log.json（その日の作業の要約）。
    形（log）: {"date": "YYYY-MM-DD", "morning": {"time": "05:41", "summary": "...",
                 "sites": [{"site": "m3", "lines": ["..."]}]},
               "watch": [{"slot": "昼", "start": "12:30", "site": "m3", "title": "...", "result": "..."}]}
    どちらも無ければ None（ページ側は欄を出さない）。"""
    pts = load_json(points_path, None)
    log = load_json(log_path, None)
    out = {}
    if isinstance(pts, dict) and isinstance(pts.get("days"), list):
        days = []
        for d in pts["days"][-30:]:
            if not isinstance(d, dict) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d.get("date", ""))):
                continue
            sites = d.get("sites") if isinstance(d.get("sites"), dict) else {}
            days.append({"date": d["date"], "total": _num(d.get("total")) or 0,
                         "sites": {k: _num(sites.get(k)) for k in MED_SITES}})
        bal = []
        for b in pts.get("balances") if isinstance(pts.get("balances"), list) else []:
            if isinstance(b, dict) and b.get("site") in MED_SITES:
                x = {"site": b["site"], "name": str(b.get("name") or b["site"])[:40], "value": _num(b.get("value"))}
                for k in ("raw", "note"):
                    if b.get(k):
                        x[k] = str(b[k])[:120]
                for k in ("min", "points"):
                    if _num(b.get(k)) is not None:
                        x[k] = _num(b.get(k))
                bal.append(x)
        out["points"] = {"updated": pts.get("updated"), "last": str(pts.get("last", "")),
                         "yesterday": _num(pts.get("yesterday")), "week": _num(pts.get("week")),
                         "prev_week": _num(pts.get("prev_week")), "month": _num(pts.get("month")),
                         "days": days, "balances": bal, "month30": _month30(pts.get("month30")),
                         "m3_plat_remain": _num(pts.get("m3_plat_remain")),
                         "m3_rank": str(pts.get("m3_rank") or "")[:10],
                         "m3_value_platinum": _num(pts.get("m3_value_platinum")),
                         "rate_note": str(pts.get("rate_note") or "")[:300],
                         "rates": {k: _num(v) for k, v in (pts.get("rates") if isinstance(pts.get("rates"), dict) else {}).items()
                                   if isinstance(k, str) and _num(v) is not None},
                         "m3_platinum": pts.get("m3_platinum") if isinstance(pts.get("m3_platinum"), str) else None}
    if isinstance(log, dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(log.get("date", ""))):
        m = log.get("morning") if isinstance(log.get("morning"), dict) else None
        lg = {"date": log["date"]}
        if m:
            lg["morning"] = {"time": str(m.get("time", ""))[:5], "summary": str(m.get("summary", ""))[:200],
                             "sites": [{"site": x["site"], "lines": _strs(x.get("lines"))}
                                       for x in (m.get("sites") if isinstance(m.get("sites"), list) else [])
                                       if isinstance(x, dict) and x.get("site") in MED_SITES]}
        lg["watch"] = [{k: str(w[k])[:200] for k in ("slot", "start", "site", "title", "result") if w.get(k) is not None}
                       for w in (log.get("watch") if isinstance(log.get("watch"), list) else [])
                       if isinstance(w, dict) and w.get("title")][:20]
        out["log"] = lg
    return out or None


# ---------- 研究のデータ集め（ローカルのスクリプトが書く） ----------

def load_aqua(path):
    """ローカルのスクリプトが書く aqua.json（研究のデータ集めの進み具合。症例番号と件数、進捗ページのHTMLだけ）。
    形: {"updated": "...", "until": "YYYY-MM-DD", "workdays": [2, 3], "next": [29, 40], "lines": ["..."], "html": "<!DOCTYPE html>..."}
    壊れていれば None（ページ側は欄を出さない）。曜日・期限で出し分けるのはページ側。"""
    data = load_json(path, None)
    if not isinstance(data, dict) or not isinstance(data.get("next"), list):
        return None
    lst = lambda k: data.get(k) if isinstance(data.get(k), list) else []
    until = str(data.get("until", ""))
    html_ = data.get("html")
    return {
        "updated": data.get("updated"),
        "until": until if re.fullmatch(r"\d{4}-\d{2}-\d{2}", until) else None,
        "workdays": [d for d in lst("workdays") if isinstance(d, int) and 0 <= d <= 6] or [2, 3],
        "next": [n for n in data["next"] if isinstance(n, int)][:20],
        "lines": [str(x)[:200] for x in lst("lines") if isinstance(x, str)][:10],
        "html": html_ if isinstance(html_, str) and len(html_) < 300_000 else None,
    }


# ---------- 組み立て・暗号化 ----------

def mail_thread(url):
    """Gmail の viewUrl からスレッド番号（thread-f: の数字）を取り出す。無ければ空文字。"""
    m = re.search(r"thread-f:(\d+)", str(url or ""))
    return m.group(1) if m else ""


def mail_id(url):
    """メールの項目ID。公開の issue にはスレッド番号でなくこの ID だけを送る。"""
    t = mail_thread(url)
    return item_id("mail", t) if t else ""


def load_gmail(path):
    """Claude が書いた gmail.json に、完了送信用の id を足す。"""
    g = load_json(path, {"updated": None, "items": []})
    if not isinstance(g, dict) or not isinstance(g.get("items"), list):
        return {"updated": None, "items": []}
    for it in g["items"]:
        if isinstance(it, dict):
            mid = mail_id(it.get("url"))
            if mid:
                it["id"] = mid
    return g


def load_json(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def load_next3(path):
    from next3 import load
    return load(path)


def load_prints():
    """作るものリストを読む。先にページで付けた・外したチェック（同期で届いた分）をノートへ書き戻す"""
    from prints import load, sync_to_note
    try:
        sync_to_note(CONF / "checks_sync.json", CONF / "prints_applied.json")
    except Exception as e:  # 書き戻しに失敗しても公開は続ける
        print("作るものリストへの書き戻しに失敗:", e, file=sys.stderr)
    return load()


def load_sync(path):
    from sync_checks import published
    raw = load_json(path, {})
    return published(raw if isinstance(raw, dict) else {})


def build(today=None):
    now = dt.datetime.now(dt.timezone(dt.timedelta(hours=9)))
    today = today or now.date()
    data = {
        "generated": now.isoformat(timespec="minutes"),
        "hub": parse_hub(HUB.read_text(), today),
        "oet": parse_oet_note(OET.read_text()) if OET.exists() else None,
        "calendar": load_json(CONF / "calendar.json", {"updated": None, "events": []}),
        "gmail": load_gmail(CONF / "gmail.json"),
        "refresh": load_json(CONF / "status.json", None),
        "routines": parse_routines(ROUTINES, today),
        "goals": load_goals(DAILY, today),
        "scores": load_scores(SCORES),
        "training": load_training(),
        "youtube": load_youtube(CONF / "youtube.json"),
        "stocks": load_stocks(CONF / "stocks.json"),
        "picks": load_picks(CONF / "picks.json"),
        "sales": load_sales(CONF / "sale.json"),
        # 今日の予約講演会（毎朝5:30の m3-daily-todo が書く）
        "webinars": load_webinars(CONF / "webinars.json"),
        # 医療サイトのポイント（med_points.py と朝・昼夜のタスクが書く。2026-12-16〜）
        "medsites": load_medsites(CONF / "medpoints.json", CONF / "medsites_log.json"),
        # 明日の3つ（毎夕の daily-home-refresh が選ぶ。20:30に build/next3.py がリマインダーへ送る）
        "next3": load_next3(CONF / "next3.json"),
        # 研究のデータ集め（作業日は火水。ローカルのスクリプトが書く。2026-12-15〜）
        "aqua": load_aqua(CONF / "aqua.json"),
        # 今日の造形（Obsidian「3Dプリンターで作るものリスト」。2026-12-16〜）
        "prints": load_prints(),
        # 英語・OET・ラン筋トレ・抱負のチェック（端末間で揃える。build/sync_checks.py が書く）
        "sync": load_sync(CONF / "checks_sync.json"),
    }
    return data


def encrypt(obj, passphrase):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    salt, iv = os.urandom(16), os.urandom(12)
    key = PBKDF2HMAC(hashes.SHA256(), 32, salt, ITERATIONS).derive(passphrase.encode())
    ct = AESGCM(key).encrypt(iv, json.dumps(obj, ensure_ascii=False).encode(), None)
    b = lambda x: base64.b64encode(x).decode()
    return {"v": 1, "iter": ITERATIONS, "salt": b(salt), "iv": b(iv), "ct": b(ct)}


def guard_hit(text):
    """push 前の個人情報ゲート（~/scripts/pii_guard.py）の禁止語・名刺の氏名を含むか。ゲートが無ければ False"""
    try:
        sys.path.insert(0, str(HOME / "scripts"))
        import pii_guard
        t = pii_guard.norm(text)
        return any(w in t for _, w in pii_guard.load_words())
    except Exception:
        return False


def main():
    data = build()
    if "--plain" in sys.argv:
        print(json.dumps(data, ensure_ascii=False, indent=1))
        return
    passphrase = (CONF / "passphrase").read_text().strip()
    # 暗号文（base64）が偶然 push 前の個人情報ゲートの禁止語と同じ並びを含むと push が止まるので、
    # そのときは salt・iv を変えて暗号化し直す（2026-12-16：スタートガイドを載せてデータが倍になり起きた）
    for _ in range(8):
        enc = json.dumps(encrypt(data, passphrase))
        if not guard_hit(enc):
            break
    (REPO / "data.enc.json").write_text(enc)
    print("data.enc.json を更新しました", data["generated"])


if __name__ == "__main__":
    main()
