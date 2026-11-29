#!/usr/bin/env python3
"""明日の3つ（2026-11-29〜）。毎晩20:30にリマインダー「明日の3つ」へ1件送る。

- 中身は毎夕18:50の daily-home-refresh（Claude）が ~/.config/daily-home/next3.json に書く
  {"updated": "...", "date": "明日 YYYY-MM-DD", "items": [{"text": "...", "why": "..."}]}（優先度順に3つ）
- next3.json が明日の分でなければ（夕方の回が失敗した等）、Claude を呼ばずに
  タスクハブとカレンダーから決まった順で選び直す（期限切れ → 明日が期限 → 明日の⏰予定 → 🔥今週の期限が近い順 → 明日の予定）
- 前の晩に送った「🌙 明日の3つ…」で残っているものだけ完了にしてから足す（リストが溜まらないように。手で足した項目は残す）
- refresh_listener.sh が20:30を過ぎたら1日1回呼ぶ。失敗したら非0で終わり、リスナーが30分後に再試行する

  next3.py            # 送る
  next3.py --dry-run  # 送る内容だけ表示
"""
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

CONF = Path.home() / ".config/daily-home"
PATH = CONF / "next3.json"
REMINDER_LIST = "明日の3つ"
WD = "月火水木金土日"


def load(path=PATH):
    """next3.json を読む。形が違えば None（build.py とページはこれで欄を出すか決める）"""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("items"), list) or not isinstance(data.get("date"), str):
        return None
    items = [{"text": str(x["text"]).strip(), "why": str(x.get("why") or "").strip()}
             for x in data["items"] if isinstance(x, dict) and str(x.get("text") or "").strip()][:3]
    return {"updated": data.get("updated"), "date": data["date"], "items": items} if items else None


def plain(s):
    import re
    s = re.sub(r"\*\*|~~", "", str(s or ""))
    s = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", s)
    s = re.sub(r"\[\[([^\]]+)\]\]", r"\1", s)
    return s.strip()


def fallback(hub, events, tomorrow):
    """Claude の選んだ分が無いときの3つ（純粋関数）。hub は build.parse_hub の結果、events は calendar.json の events"""
    t = tomorrow.isoformat()
    open_items = []
    for k in ("week", "dated"):
        for it in hub.get(k) or []:
            if not it.get("done"):
                open_items.append((k, it))
    picks, seen = [], set()

    def add(text, why):
        key = plain(text)[:40]
        if key and key not in seen and len(picks) < 3:
            seen.add(key)
            picks.append({"text": plain(text), "why": why})

    for _, it in sorted((x for x in open_items if x[1].get("due") and x[1]["due"] < t), key=lambda x: x[1]["due"]):
        add(it["text"], "期限切れ（" + it["due"][5:].replace("-", "/") + "）")
    for _, it in (x for x in open_items if x[1].get("due") == t):
        add(it["text"], "明日が期限")
    for e in events or []:
        if e.get("date") == t and str(e.get("title", "")).startswith("⏰"):
            add(e["title"].lstrip("⏰ ").strip(), "明日の締切（カレンダー）")
    for _, it in sorted((x for x in open_items if x[0] == "week"), key=lambda x: x[1].get("due") or "9999"):
        add(it["text"], "🔥今週" + ("・期限 " + it["due"][5:].replace("-", "/") if it.get("due") else ""))
    for e in events or []:
        if e.get("date") == t and not str(e.get("title", "")).startswith("⏰"):
            add(e["title"], "明日の予定" + (" " + e["time"] if e.get("time") else ""))
    return picks


def message(items, tomorrow):
    """リマインダーのタイトルと本文（純粋関数）"""
    title = "🌙 明日の3つ（%d/%d %s）" % (tomorrow.month, tomorrow.day, WD[tomorrow.weekday()])
    lines = ["%d. %s" % (i + 1, x["text"]) + ("（" + x["why"] + "）" if x.get("why") else "") for i, x in enumerate(items)]
    return title, "\n".join(lines) + "\n\nこのあと入浴 → 21時から夜のルーティン。"


def choose(today):
    tomorrow = today + dt.timedelta(days=1)
    n3 = load()
    if n3 and n3["date"] == tomorrow.isoformat():
        return n3["items"], "claude"
    import build
    hub = build.parse_hub(build.HUB.read_text(), today)
    try:
        events = json.loads((CONF / "calendar.json").read_text()).get("events") or []
    except (OSError, ValueError, AttributeError):
        events = []
    return fallback(hub, events, tomorrow), "fallback"


def send(title, body):
    script = '''
on run argv
  set ttl to item 1 of argv
  set bd to item 2 of argv
  set ln to item 3 of argv
  tell application "Reminders"
    if not (exists list ln) then make new list with properties {name:ln}
    -- 前の晩に送った分だけ完了にする（本人が手で足した項目は残す）
    set completed of (every reminder of list ln whose completed is false and name starts with "🌙 明日の3つ") to true
    make new reminder at end of list ln with properties {name:ttl, body:bd, remind me date:((current date) + 60)}
  end tell
end run'''
    subprocess.run(["osascript", "-", title, body, REMINDER_LIST], input=script, text=True,
                   capture_output=True, timeout=60, check=True)


def main():
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).date()
    items, src = choose(today)
    tomorrow = today + dt.timedelta(days=1)
    if not items:
        items = [{"text": "タスクハブの🔥今週を見て、明日やることを1つ決める", "why": "明日の期限・予定は見つからず"}]
    title, body = message(items, tomorrow)
    if "--dry-run" in sys.argv:
        print(src)
        print(title)
        print(body)
        return
    send(title, body)
    print("next3 sent (%s): %s" % (src, " / ".join(x["text"] for x in items)))


if __name__ == "__main__":
    main()
