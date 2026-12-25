"""LOOK at TikTok videos before one goes into the app: three pictures of each, on one sheet.

    python tools/look_at_videos.py sheet.png kenh,7228041160831372550 kenh2,7249441827210677510

25/12/2026: the videos of Khám phá → Tái chế had been picked by their titles, and the owner found a
toy gun behind "Tái chế ống cầu" and wool knitting behind a recycling idea. A title is not enough:
open the sheet and check that the thing is made from badminton stuff, and that the three steps in
recycle.py say what the video does. A video that plays here also plays for people without a TikTok
account; "không xem được" = only for people who are logged in, or gone: take another one.

Needs Chrome, Playwright and Pillow on this computer (none of them is on the server). About 8
seconds a video; keep it under 12 at a time.
"""

import io
import sys

SHOTS = (0.12, 0.5, 0.88)
PLAY = """async () => { const v = document.querySelector('video'); v.muted = true; try { await v.play() } catch (_) {}
  for (let i = 0; i < 30 && !(v.duration > 0); i++) await new Promise(r => setTimeout(r, 150)); return v.duration || 0 }"""
SEEK = """async (k) => { const v = document.querySelector('video'); v.currentTime = (v.duration || 1) * k;
  await new Promise(r => { v.onseeked = r; setTimeout(r, 2500) }); await new Promise(r => setTimeout(r, 250)) }"""


def main() -> int:
    from PIL import Image, ImageDraw
    from playwright.sync_api import sync_playwright

    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    out, rows = sys.argv[1], [a.split(",") for a in sys.argv[2:]]
    sheet = Image.new("RGB", (len(rows) * 200, len(SHOTS) * 356 + 14), "white")
    pen, lost = ImageDraw.Draw(sheet), 0
    with sync_playwright() as p:
        chrome = p.chromium.launch(channel="chrome", headless=True, args=["--mute-audio", "--autoplay-policy=no-user-gesture-required"])
        page = chrome.new_context(viewport={"width": 420, "height": 800}, locale="vi-VN").new_page()
        for i, (channel, video) in enumerate(rows):
            try:
                page.goto(f"https://www.tiktok.com/player/v1/{video}?autoplay=1&muted=1&description=1", wait_until="domcontentloaded", timeout=15000)
                page.wait_for_selector("video", state="attached", timeout=9000)
                page.wait_for_timeout(1200)
                seconds = page.evaluate(PLAY)
                words = page.evaluate("document.body.innerText.replace(/\\s+/g, ' ').slice(0, 200)")
                print(f"{i} {channel} {seconds:.0f}s | {words}")
                pen.text((i * 200 + 2, 0), f"{i} {channel[:20]} {seconds:.0f}s", fill="black")
                for j, k in enumerate(SHOTS):
                    page.evaluate(SEEK, k)
                    shot = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
                    shot.thumbnail((196, 350))
                    sheet.paste(shot, (i * 200, 14 + j * 356))
            except Exception as exc:
                lost += 1
                print(f"{i} {channel} {video} không xem được ({type(exc).__name__})")
        chrome.close()
    sheet.save(out)
    print("đã lưu", out)
    return 1 if lost else 0


if __name__ == "__main__":
    raise SystemExit(main())
