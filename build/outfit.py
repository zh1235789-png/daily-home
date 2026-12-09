#!/usr/bin/env python3
"""デイリーホームの「👕 今日の服」欄のデータを作る。

コーデのルールは今日の服アプリ（~/outfit-coach/index.html）の関数をそのまま使う
（~/outfit-coach/tools/suggest.mjs を node で呼ぶ）。ここでは二重に書かない。

- 着た記録・洗った日は非公開 Gist の outfit-coach.json（アプリが同期で書く）から読む
- 飲み会の日（23時帰り）と用途は、朝の daily-home-refresh で Claude が予定を見て
  ~/.config/daily-home/outfit_note.json に書く（date / drink / mode / note）。
  無い日は予定の題名の言葉で推定する
- 18時以降に作るとき（夕方の更新）は明日の服にする

  python3 build/outfit.py          # 平文JSONを標準出力へ（Claude が朝に見る用）
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import datetime as dt
from pathlib import Path

HOME = Path.home()
SUGGEST = HOME / "outfit-coach/tools/suggest.mjs"
CONF = HOME / ".config/daily-home"
GIST_FILE = "outfit-coach.json"
JST = dt.timezone(dt.timedelta(hours=9))

DRINK_WORDS = re.compile(r"飲み会|飲み|会食|忘年会|新年会|懇親会|歓迎会|送別会|打ち上げ|食事|ディナー|dinner|二次会", re.I)
MODES = ("work", "holiday", "date")


def find(cmd, *extra):
    for c in (shutil.which(cmd), *extra):
        if c and Path(c).exists():
            return c
    return None


def target_date(now):
    """18時以降（夕方の更新）は明日の服"""
    d = now.date()
    return d + dt.timedelta(days=1) if now.hour >= 18 else d


def drink_from_calendar(events, iso):
    """その日の17時以降に飲み会・食事の予定があるか（題名の言葉で見る）"""
    for e in events or []:
        if not isinstance(e, dict) or e.get("date") != iso:
            continue
        t = str(e.get("time") or "")
        if not re.fullmatch(r"\d{1,2}:\d{2}", t) or int(t.split(":")[0]) < 17:
            continue
        if DRINK_WORDS.search(str(e.get("title") or "")):
            return True
    return False


def load_note(path, iso):
    """Claude が書いた outfit_note.json。日付が違えば使わない。"""
    try:
        n = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(n, dict) or n.get("date") != iso:
        return None
    out = {}
    if isinstance(n.get("drink"), bool):
        out["drink"] = n["drink"]
    if n.get("mode") in MODES:
        out["mode"] = n["mode"]
    if isinstance(n.get("note"), str) and n["note"].strip():
        out["note"] = n["note"].strip()[:300]
    return out


def fetch_state():
    """非公開 Gist の着た記録。取れなければ None（記録なしで提案する）"""
    gh = find("gh", "/opt/homebrew/bin/gh", "/usr/local/bin/gh")
    if not gh:
        return None
    try:
        gists = json.loads(subprocess.run([gh, "api", "/gists?per_page=100"], capture_output=True, text=True, timeout=20, check=True).stdout)
        g = next((x for x in gists if GIST_FILE in (x.get("files") or {})), None)
        if not g:
            return None
        full = json.loads(subprocess.run([gh, "api", "/gists/" + g["id"]], capture_output=True, text=True, timeout=20, check=True).stdout)
        f = full["files"][GIST_FILE]
        text = f.get("content") or ""
        if f.get("truncated"):
            text = subprocess.run([gh, "api", f["raw_url"]], capture_output=True, text=True, timeout=20, check=True).stdout
        s = json.loads(text)
        return s if isinstance(s, dict) and isinstance(s.get("log"), list) else None
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return None


def load_outfit(now=None, calendar=None, note_path=CONF / "outfit_note.json", state=None, fetch=True):
    """欄に出すデータ。作れなければ None（ページ側は欄を出さない）"""
    now = now or dt.datetime.now(JST)
    node = find("node", "/opt/homebrew/bin/node", "/usr/local/bin/node")
    if not node or not SUGGEST.exists():
        return None
    iso = target_date(now).isoformat()
    note = load_note(note_path, iso) or {}
    if calendar is None:
        try:
            calendar = json.loads((CONF / "calendar.json").read_text())
        except (OSError, ValueError):
            calendar = {}
    events = calendar.get("events") if isinstance(calendar, dict) else []
    drink = note.get("drink") if "drink" in note else drink_from_calendar(events, iso)
    if state is None and fetch:
        state = fetch_state()
    args = [node, str(SUGGEST), "--date", iso, "--n", "2"]
    if drink:
        args.append("--drink")
    mode = note.get("mode") or ("date" if drink else None)
    if mode:
        args += ["--mode", mode]
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tf:
        json.dump(state or {"log": [], "washed": {}}, tf)
    args += ["--state", tf.name]
    try:
        out = json.loads(subprocess.run(args, capture_output=True, text=True, timeout=30, check=True).stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    finally:
        Path(tf.name).unlink(missing_ok=True)
    if not isinstance(out.get("suggestions"), list):
        return None
    w = out.get("weather") or {}
    return {
        "date": iso,
        "mode": out.get("modeLabel"),
        "drink": bool(out.get("drink")),
        "weather": {k: w.get(k) for k in ("depH", "retH", "dep", "ret", "high", "rainMax", "rain", "windMax", "need")},
        "rainExcluded": out.get("rainExcluded") or [],
        "worn": out.get("worn"),
        "synced": state is not None,
        "suggestions": out["suggestions"],
        "note": note.get("note"),
    }


if __name__ == "__main__":
    print(json.dumps(load_outfit(), ensure_ascii=False, indent=1))
