"""Are the chosen TikTok videos (tiktok_videos.json + the "khi đau" tips in app.js) still there?

    python tools/check_tiktok_videos.py            everything, about 5 minutes
    python tools/check_tiktok_videos.py tree pot   only these drills / ideas

Opens each video's page once, one at a time, and says which ones TikTok answers "doesn't exist"
for, or which now belong to another channel. TikTok stops answering a machine that asks quickly
(25/12/2026: 16 of 89 with four at once), so it goes slowly and gives up after three odd pages
in a row. Run it by hand now and then (the server never does): a video that is gone is replaced
in the JSON, the other two of that drill keep working meanwhile.
"""

import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAUSE = 2.5  # seconds between two pages
AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0 Safari/537.36"


def wanted():
    videos = json.loads((ROOT / "tiktok_videos.json").read_text(encoding="utf-8"))["videos"]
    out = [(item, channel, video, label) for item, rows in videos.items() for channel, video, label in rows]
    app = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    out += [("khi-dau", channel, video, "") for channel, video in re.findall(r'bodyVideo\("([\w.]+)/video/(\d+)"\)', app)]
    return out


def look(row):
    item, channel, video, label = row
    try:
        req = urllib.request.Request(f"https://www.tiktok.com/@{channel}/video/{video}", headers={"User-Agent": AGENT, "Accept-Language": "vi"})
        page = urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "replace")
    except Exception as exc:  # a network error says nothing about the video
        return row, "không đọc được", type(exc).__name__
    status = re.search(r'"webapp.video-detail":\{.*?"statusCode":(\d+)', page)
    if not status:
        return row, "không đọc được", "trang lạ (TikTok có thể đang chặn máy)"
    if status.group(1) != "0":
        return row, "MẤT", status.group(1)
    owner = re.search(r'"uniqueId":"([^"]+)"', page)
    title = re.search(r'"desc":"((?:[^"\\\\]|\\\\.)*)"', page)
    text = json.loads(f'"{title.group(1)}"') if title else ""
    if owner and owner.group(1).lower() != channel.lower():
        return row, "ĐỔI KÊNH", owner.group(1)
    return row, "còn", text


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    only = set(sys.argv[1:])
    rows = [r for r in wanted() if not only or r[0] in only]
    alive = odd = 0
    gone = []
    for n, row in enumerate(rows):
        _, state, note = look(row)
        odd = odd + 1 if state == "không đọc được" else 0
        alive += state == "còn"
        if state != "còn":
            print(f"{state}: {row[0]} @{row[1]}/video/{row[2]} {row[3]} | {note[:90]}", flush=True)
        if state in ("MẤT", "ĐỔI KÊNH"):
            gone.append(row)
        if odd == 3:
            print("TikTok đang chặn máy này, thử lại sau vài giờ.")
            rows = rows[: n + 1]
            break
        time.sleep(PAUSE)
    print(f"Đã hỏi {len(rows)} video: {alive} còn, {len(gone)} mất.")
    return 1 if gone else 0


if __name__ == "__main__":
    raise SystemExit(main())
