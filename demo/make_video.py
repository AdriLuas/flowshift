"""Assemble the demo video (<=3 min) from real app screenshots.

Usage: python3 demo/make_video.py   (after demo/screenshot.py)
Output: demo/demo-video.mp4 (1280x720, H.264, silent slideshow with captions).
Captions describe the method, not specific numbers, so the video stays
accurate whenever the screenshots were taken.
"""
import glob
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
W, H = 1280, 720
FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


def font(size):
    for p in FONT_PATHS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                pass
    return ImageFont.load_default()


def wrap(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def card(title_lines, sub_lines, accent=(20, 241, 149)):
    img = Image.new("RGB", (W, H), (11, 14, 20))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 10], fill=accent)
    d.rectangle([0, H - 10, W, H], fill=accent)
    y = 210
    for line in title_lines:
        f = font(56)
        d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=(232, 236, 243))
        y += 74
    y += 20
    for line in sub_lines:
        f = font(28)
        d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=(147, 160, 181))
        y += 44
    return img


def caption(img, text):
    d = ImageDraw.Draw(img, "RGBA")
    f = font(30)
    lines = wrap(d, text, f, W - 80)
    bar_h = len(lines) * 42 + 28
    d.rectangle([0, H - bar_h, W, H], fill=(0, 0, 0, 185))
    y = H - bar_h + 14
    for line in lines:
        d.text((40, y), line, font=f, fill=(255, 255, 255))
        y += 42
    return img


def crop_frame(src, y0, out, cap):
    img = Image.open(src).convert("RGB")
    if img.width != W:
        img = img.resize((W, int(img.height * W / img.width)))
    y0 = max(0, min(y0, max(0, img.height - H)))
    img = img.crop((0, y0, W, min(y0 + H, img.height)))
    if img.height < H:
        pad = Image.new("RGB", (W, H), (11, 14, 20))
        pad.paste(img, (0, 0))
        img = pad
    caption(img, cap)
    img.save(out)


def main():
    tmp = os.path.join(HERE, "frames")
    os.makedirs(tmp, exist_ok=True)
    for f in glob.glob(os.path.join(tmp, "*.png")):
        os.remove(f)
    shots = []

    def add(img, secs, name):
        p = os.path.join(tmp, name)
        img.save(p)
        shots.append((p, secs))

    add(card(["FlowShift", "Where Solana Money Is Moving"],
             ["Long Tail Hackathon (CoinGecko API x Superteam Solana)",
              "Analytics, Data & Media track — live data, nothing invented"]),
        6, "00-title.png")

    full = os.path.join(HERE, "02-full-report.png")
    height = Image.open(full).height
    scenes = [
        (0, "One page answers: where is Solana money rotating right now?"),
        (int(height * 0.16), "12 narratives ranked by momentum score + share of 24h volume (attention)."),
        (int(height * 0.34), "Moves beyond +/-15% in 24h are flagged: usually a CoinGecko category reclassification, not momentum."),
        (int(height * 0.50), "Inside Solana: breadth, gainers and losers across the top ecosystem tokens (24h / 7d)."),
        (int(height * 0.66), "On-chain attention: trending Solana DEX pools — reserve, volume, buy share."),
        (int(height * 0.82), "The auto-written brief: every figure traces to its CoinGecko endpoint + timestamp. Downloadable as markdown."),
    ]
    for i, (y, cap) in enumerate(scenes):
        p = os.path.join(tmp, f"scene-{i}.png")
        crop_frame(full, y, p, cap)
        shots.append((p, 9))

    add(card(["Run it: python3 app.py", "http://localhost:8002"],
             ["Stdlib Python only — no installs, no API key required",
              "Not financial advice"]),
        6, "99-end.png")

    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for p, secs in shots:
            f.write(f"file '{p}'\nduration {secs}\n")
        f.write(f"file '{shots[-1][0]}'\n")
    out = os.path.join(HERE, "demo-video.mp4")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                    "-vf", "scale=1280:720,format=yuv420p", "-c:v", "libx264",
                    "-r", "30", "-pix_fmt", "yuv420p", out],
                   check=True, capture_output=True)
    print(f"demo-video.mp4 written ({sum(s for _, s in shots)}s, {len(shots)} shots)")


if __name__ == "__main__":
    main()
