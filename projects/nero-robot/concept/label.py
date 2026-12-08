"""Add leader-line labels to an x-ray render from its .labels.json (written by xray.py).

    python label.py renders/nero-revC-xray_front.png
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
SKIP = ("knee joint", "ankle (", "wrist (")

def main(png):
    png = Path(png)
    labels = json.loads(png.with_suffix(".labels.json").read_text())
    im = Image.open(png).convert("RGB")
    W, H = im.size
    pad = int(W * (0.62 if W > H else 0.78))
    canvas = Image.new("RGB", (W + pad, H), (232, 233, 235))
    canvas.paste(im, (0, 0))
    dr = ImageDraw.Draw(canvas)
    fs = max(14, H // 70)
    f = ImageFont.truetype(FONT, fs)
    fb = ImageFont.truetype(FONT.replace("Sans.ttf", "Sans-Bold.ttf"), int(fs * 1.25))
    labels = [l for l in labels if 0 < l["x"] < 1 and 0 < l["y"] < 1 and not any(s in l["text"] for s in SKIP)]
    labels.sort(key=lambda l: l["y"])
    # spread the text rows so they never overlap
    gap = fs * 1.55
    ys = []
    for l in labels:
        y = l["y"] * H
        if ys and y < ys[-1] + gap:
            y = ys[-1] + gap
        ys.append(y)
    over = ys[-1] + gap - H if ys else 0
    if over > 0:
        ys = [y - over * (i + 1) / len(ys) for i, y in enumerate(ys)]
    tx = W + 30
    for l, y in zip(labels, ys):
        px, py = l["x"] * W, l["y"] * H
        dr.ellipse((px - 4, py - 4, px + 4, py + 4), fill=(200, 60, 30))
        dr.line((px, py, W + 10, y, tx - 6, y), fill=(200, 60, 30), width=2)
        dr.text((tx, y - fs * 0.6), l["text"], font=f, fill=(25, 27, 30))
    title = "NA-L actuator (ankle, hip roll) - cut-away, real CAD" if "cutaway" in png.stem else "NERO ROBOT rev C - actuators (real CAD)"
    dr.text((tx, 18), title, font=fb, fill=(25, 27, 30))
    dr.text((tx, H - fs * 2.2), "Noitavonne Manufacturing - NERO Design Studios", font=f, fill=(90, 92, 96))
    out = png.with_name(png.stem + "-labelled.png")
    canvas.save(out)
    print(out)

if __name__ == "__main__":
    for p in sys.argv[1:]:
        main(p)
