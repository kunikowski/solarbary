#!/usr/bin/env python3
"""Draw the launcher icon: dark disc, yellow Sun slightly off a white barycentre cross, two orbits."""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
SIZES = {"mdpi": 48, "hdpi": 72, "xhdpi": 96, "xxhdpi": 144, "xxxhdpi": 192}

def icon(n):
    k = 4
    N = n * k
    im = Image.new("RGBA", (N, N), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = N / 2
    d.ellipse([0, 0, N - 1, N - 1], fill=(11, 15, 26, 255))
    for r, col in [(0.40, (90, 120, 240)), (0.27, (217, 160, 102))]:
        d.ellipse([c - r * N, c - r * N, c + r * N, c + r * N], outline=col + (255,), width=max(2, N // 70))
    d.ellipse([c + 0.27 * N * 0.6 - N * 0.05, c - 0.27 * N * 0.8 - N * 0.05, c + 0.27 * N * 0.6 + N * 0.05, c - 0.27 * N * 0.8 + N * 0.05], fill=(217, 160, 102, 255))
    sx, sy, sr = c - N * 0.05, c + N * 0.04, N * 0.13
    d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=(255, 210, 63, 255))
    w, L = max(2, N // 40), N * 0.07
    d.line([c - L, c, c + L, c], fill=(255, 255, 255, 255), width=w)
    d.line([c, c - L, c, c + L], fill=(255, 255, 255, 255), width=w)
    return im.resize((n, n), Image.LANCZOS)

for dpi, n in SIZES.items():
    out = os.path.join(HERE, "app", "res", "mipmap-" + dpi)
    os.makedirs(out, exist_ok=True)
    icon(n).save(os.path.join(out, "ic_launcher.png"))
icon(512).save(os.path.join(HERE, "icon-512.png"))
print("icons written")
