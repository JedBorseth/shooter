# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Paint the Testing Area's cardboard silhouette targets.

    uv run tools/range_target_texture.py

Writes `godot/assets/textures/range/paper_targets.png`: four variants side by
side (each 512 x 768 px over the target's 0.6 x 0.9 m face), the
practical-shooting pattern printed on tan cardboard: a torso with clipped
shoulders and a head, perforated zone lines (A in the head and the chest's
middle, C round it, D out to the edge) with their letters. Each variant has
been shot a different amount: holes (a dark core, a grey torn rim, the
cardboard's pale fibres showing round it), most in the chest, a few in the
head, and some patched over with tan and black pasters. tools/map_dressing.py
(`target_stand`) maps one variant onto each stand's face.

Seeded, so a rerun writes the same image.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "godot/assets/textures/range/paper_targets.png"
W, H = 512, 768
VARIANTS = 4
# Target space in metres: x -0.3..0.3, y 0.95..1.85 (tools/map_dressing.py).
X0, X1, Y0, Y1 = -0.3, 0.3, 0.95, 1.85


def px(x, y):
    return ((x - X0) / (X1 - X0) * W, (Y1 - y) / (Y1 - Y0) * H)


def outline(scale=1.0, cx=0.0, cy=1.3):
    """The torso (clipped shoulders) round (cx, cy), scaled."""
    pts = [(-0.3, 0.95), (0.3, 0.95), (0.3, 1.55), (0.22, 1.63), (-0.22, 1.63), (-0.3, 1.55)]
    return [px(cx + (x - cx) * scale, cy + (y - cy) * scale) for x, y in pts]


def dashed(draw, pts, fill, width=2, dash=9, gap=5):
    for a, b in zip(pts, pts[1:] + pts[:1]):
        ax, ay = a
        bx, by = b
        length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5
        t = 0.0
        while t < length:
            t1 = min(t + dash, length)
            draw.line([(ax + (bx - ax) * t / length, ay + (by - ay) * t / length),
                       (ax + (bx - ax) * t1 / length, ay + (by - ay) * t1 / length)], fill=fill, width=width)
            t += dash + gap


def variant(seed: int, shots: int) -> Image.Image:
    rng = np.random.default_rng(seed)
    # Cardboard: warm tan with fibre noise and a faint print mottle.
    base = np.array([176, 140, 96], dtype=np.float32)
    noise = rng.normal(0.0, 1.0, (H, W)).astype(np.float32)
    fib = np.asarray(Image.fromarray(((noise * 0.5 + 0.5).clip(0, 1) * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0 - 0.5
    mott = np.asarray(Image.fromarray(((rng.random((12, 8)) * 255).astype(np.uint8))).resize((W, H), Image.BICUBIC),
                      dtype=np.float32) / 255.0 - 0.5
    img = base[None, None, :] * (1.0 + 0.1 * fib[..., None] + 0.08 * mott[..., None])
    im = Image.fromarray(img.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    ink = (64, 48, 34)
    # Zone lines: D is the edge itself; C and A inside, perforated.
    dashed(d, outline(0.72, 0.0, 1.27), ink, 2)
    a_zone = [px(-0.075, 1.12), px(0.075, 1.12), px(0.075, 1.44), px(-0.075, 1.44)]
    dashed(d, a_zone, ink, 2)
    head = [px(0.1 * np.cos(t), 1.73 + 0.11 * np.sin(t)) for t in np.linspace(0, 2 * np.pi, 40, endpoint=False)]
    dashed(d, [px(-0.05, 1.7), px(0.05, 1.7), px(0.05, 1.77), px(-0.05, 1.77)], ink, 2)
    dashed(d, head, ink, 2, dash=6, gap=4)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    for text, (x, y) in (("A", (0.0, 1.38)), ("C", (0.0, 1.5)), ("D", (0.22, 1.3)), ("D", (-0.22, 1.3)),
                         ("A", (0.0, 1.735)), ("C", (0.0, 1.03))):
        cx, cy = px(x, y)
        d.text((cx, cy), text, fill=ink, font=font, anchor="mm")
    # Pasters over old holes: tan and black squares, 2 cm.
    for _ in range(int(shots * 0.6)):
        x, y = rng.normal(0.0, 0.08), rng.normal(1.3, 0.12)
        cx, cy = px(x, y)
        r = 7
        colour = (190, 158, 112) if rng.random() < 0.7 else (24, 22, 20)
        ang = rng.uniform(-0.3, 0.3)
        sq = [(cx + r * np.cos(ang + k * np.pi / 2) - r * np.sin(ang + k * np.pi / 2),
               cy + r * np.sin(ang + k * np.pi / 2) + r * np.cos(ang + k * np.pi / 2)) for k in range(4)]
        d.polygon(sq, fill=colour)
    # Fresh holes: a pale torn rim of fibres, a grey ring, a dark core.
    for k in range(shots):
        if k < shots * 0.12:
            x, y = rng.normal(0.0, 0.035), rng.normal(1.73, 0.04)
        else:
            x, y = rng.normal(0.0, 0.09), rng.normal(1.32, 0.14)
        if not (X0 < x < X1 and Y0 < y < Y1):
            continue
        cx, cy = px(x, y)
        r = rng.uniform(3.2, 4.4)
        d.ellipse([cx - r * 1.9, cy - r * 1.9, cx + r * 1.9, cy + r * 1.9], fill=(205, 176, 130))
        d.ellipse([cx - r * 1.3, cy - r * 1.3, cx + r * 1.3, cy + r * 1.3], fill=(92, 80, 66))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(12, 10, 9))
    return im


def main() -> int:
    atlas = Image.new("RGB", (W * VARIANTS, H))
    for k, shots in enumerate((14, 30, 22, 46)):
        atlas.paste(variant(100 + k, shots), (W * k, 0))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    atlas.save(OUT, optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)} ({atlas.size[0]} x {atlas.size[1]})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
