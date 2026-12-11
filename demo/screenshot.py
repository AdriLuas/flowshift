"""Take real UI screenshots with headless Chromium (server must be running).

Usage: python3 demo/screenshot.py [BASE_URL]
Writes demo/01-overview.png, demo/02-full-report.png, demo/03-brief.png.
Finds Chromium via $CHROME, PATH, or a Playwright browser cache.
Tip: warm the cache first (curl BASE/api/radar) so the page renders instantly.
"""
import glob
import os
import shutil
import subprocess
import sys

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8002"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "demo")


def find_chrome():
    cands = [os.environ.get("CHROME", ""), shutil.which("chromium") or "",
             shutil.which("chromium-browser") or "", shutil.which("google-chrome") or ""]
    cands += sorted(glob.glob(os.path.expanduser(
        "~/.cache/ms-playwright/chromium-*/chrome-linux64/chrome")))
    for c in cands:
        if c and os.path.exists(c):
            return c
    raise SystemExit("Chromium not found — set CHROME=/path/to/chrome")


def shot(chrome, size, name):
    subprocess.run([chrome, "--headless", "--no-sandbox", "--disable-gpu",
                    "--hide-scrollbars", f"--window-size={size}",
                    "--virtual-time-budget=20000",
                    f"--screenshot={os.path.join(OUT, name)}", BASE + "/"],
                   check=True, capture_output=True)
    print(name, "ok")


def main():
    chrome = find_chrome()
    os.makedirs(OUT, exist_ok=True)
    shot(chrome, "1280,900", "01-overview.png")
    shot(chrome, "1280,3800", "02-full-report.png")
    try:  # trim blank tail + extract the brief section as its own shot
        from PIL import Image
        im = Image.open(os.path.join(OUT, "02-full-report.png"))
        last = im.height
        px = im.convert("RGB")
        for y in range(px.height - 1, 0, -1):
            if any(abs(px.getpixel((x, y))[0] - 11) > 12 for x in range(0, px.width, 40)):
                last = min(px.height, y + 60)
                break
        im.crop((0, 0, im.width, last)).save(os.path.join(OUT, "02-full-report.png"))
        im.crop((0, max(0, last - 1150), im.width, max(0, last - 250))).save(
            os.path.join(OUT, "03-brief.png"))
        print("03-brief.png ok")
    except ImportError:
        print("PIL not available — skipping trim/03-brief.png")


if __name__ == "__main__":
    main()
