# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Draw the freight labels on Warehouse's carton and sheet stacks.

    uv run tools/warehouse_carton_labels.py

Writes godot/assets/props/warehouse_photo/textures/label_atlas_albedo.png: four
labels in a 2 x 2 atlas (each 512 px square, laid out like the photo pass's
single label_albedo.png so the stacks' label UVs fit any tile), chosen per
stack by `shaders/warehouse_carton.gdshader`:

0. the photo pass's own shipping label, kept as it was;
1. a mill's reel-and-board label: grade, flute and size in big type, a
   barcode, a lot number;
2. a pallet tag: a big pick number, a handwritten-looking count box ticked in
   marker, a QC stamp;
3. a label half torn away: the paper gone above a ragged line, the glue and
   paper fibres left on the board (alpha cut out, so the board shows).

All original, drawn from fixed seeds; the type is the repository's Barlow
Condensed (SIL Open Font License, see godot/assets/CREDITS.md). Every tile is
paper-white with a faint tooth, aged a little differently.
"""

from __future__ import annotations

import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TEX = ROOT / "godot/assets/props/warehouse_photo/textures"
FONTS = ROOT / "godot/assets/fonts"
S = 512


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / name), size)


def paper(rng: np.random.Generator, tone=(236, 236, 228)) -> Image.Image:
    base = np.ones((S, S, 3)) * np.array(tone, dtype=float)
    tooth = rng.normal(0, 3.0, (S, S, 1))
    blot = np.array(Image.fromarray((rng.random((16, 16)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC),
                    dtype=float)[..., None] / 255.0
    img = base + tooth - blot * 10
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")


def barcode(d: ImageDraw.ImageDraw, rng: random.Random, x0: int, y0: int, w: int, h: int) -> None:
    x = x0
    while x < x0 + w:
        bw = rng.choice([3, 3, 5, 7, 9])
        if rng.random() < 0.55:
            d.rectangle((x, y0, x + bw - 1, y0 + h), fill=(22, 22, 22, 255))
        x += bw + rng.choice([2, 3, 4])


def tile_shipping() -> Image.Image:
    return Image.open(TEX / "label_albedo.png").convert("RGBA").resize((S, S))


def tile_mill(seed=11) -> Image.Image:
    rng, nrng = random.Random(seed), np.random.default_rng(seed)
    img = paper(nrng, (238, 236, 226))
    d = ImageDraw.Draw(img)
    ink = (30, 30, 32, 255)
    d.rectangle((14, 14, S - 15, S - 15), outline=ink, width=4)
    d.text((34, 26), "KRAFT LINER", font=font("BarlowCondensed-ExtraBold.ttf", 64), fill=ink)
    d.line((30, 104, S - 30, 104), fill=ink, width=3)
    d.text((34, 112), "C-FLUTE  BC  1200 x 800", font=font("BarlowCondensed-Bold.ttf", 44), fill=ink)
    d.text((34, 166), "GSM 150/125/150", font=font("BarlowCondensed-SemiBold.ttf", 36), fill=ink)
    d.text((34, 206), "SHEETS 250", font=font("BarlowCondensed-SemiBold.ttf", 36), fill=ink)
    d.text((300, 182), "07", font=font("BarlowCondensed-ExtraBold.ttf", 96), fill=ink)
    barcode(d, rng, 34, 300, 300, 120)
    d.text((34, 430), "LOT 26-1147-08", font=font("BarlowCondensed-Medium.ttf", 32), fill=ink)
    return img


def tile_pallet(seed=23) -> Image.Image:
    rng, nrng = random.Random(seed), np.random.default_rng(seed)
    img = paper(nrng, (240, 230, 190))
    d = ImageDraw.Draw(img)
    ink = (28, 28, 30, 255)
    d.rectangle((0, 0, S, 92), fill=(28, 28, 30, 255))
    d.text((24, 8), "PICK", font=font("BarlowCondensed-ExtraBold.ttf", 72), fill=(240, 230, 190, 255))
    d.text((280, 8), "B-14", font=font("BarlowCondensed-ExtraBold.ttf", 72), fill=(240, 230, 190, 255))
    d.text((24, 110), "QTY", font=font("BarlowCondensed-Bold.ttf", 40), fill=ink)
    d.rectangle((110, 110, 300, 168), outline=ink, width=3)
    # Marker: a hand-drawn count, a tick and a circle (strokes, not type).
    marker = (24, 40, 110, 235)
    pts = [(130, 160), (150, 120), (160, 160), (175, 118), (190, 162), (206, 122), (222, 160), (238, 124), (254, 158)]
    d.line(pts, fill=marker, width=7, joint="curve")
    d.line([(330, 140), (348, 160), (392, 104)], fill=marker, width=9, joint="curve")
    d.text((24, 190), "DOCK 3   SHIFT B", font=font("BarlowCondensed-SemiBold.ttf", 38), fill=ink)
    barcode(d, rng, 24, 250, 460, 110)
    d.ellipse((330, 380, 490, 492), outline=(150, 30, 30, 230), width=6)
    d.text((352, 408), "QC", font=font("BarlowCondensed-ExtraBold.ttf", 58), fill=(150, 30, 30, 230))
    d.text((24, 400), "26 / 0114", font=font("BarlowCondensed-Medium.ttf", 44), fill=ink)
    return img


def tile_torn(seed=37) -> Image.Image:
    rng = np.random.default_rng(seed)
    img = tile_mill(seed + 1)
    a = np.array(img).astype(float)
    y = np.arange(S)[:, None]
    x = np.arange(S)[None, :]
    edge = 210 + 60 * np.sin(x / 70.0 + 1.2) + 25 * np.sin(x / 19.0) + rng.normal(0, 4, (1, S)).cumsum(axis=1) * 0.6
    gone = y < edge
    fibre = (np.abs(y - edge) < 6 + rng.random((S, S)) * 6) & gone
    # Above the tear: glue and fibre left on the board, mostly see-through.
    glue = gone & (rng.random((S, S)) < 0.25)
    a[gone, 3] = 0
    a[glue, :3] = [214, 200, 170]
    a[glue, 3] = 120
    a[fibre, :3] = [232, 228, 214]
    a[fibre, 3] = 255
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def age(img: Image.Image, seed: int, amount: float) -> Image.Image:
    rng = np.random.default_rng(seed)
    a = np.array(img).astype(float)
    stain = np.array(Image.fromarray((rng.random((8, 8)) * 255).astype(np.uint8)).resize((S, S), Image.BICUBIC),
                     dtype=float) / 255.0
    yellow = np.array([0.93, 0.86, 0.7])
    k = (amount * (0.5 + 0.5 * stain))[..., None]
    a[..., :3] = a[..., :3] * (1 - k + k * yellow)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6))


def main() -> None:
    tiles = [tile_shipping(), age(tile_mill(), 1, 0.25), age(tile_pallet(), 2, 0.15), age(tile_torn(), 3, 0.35)]
    atlas = Image.new("RGBA", (S * 2, S * 2))
    for i, t in enumerate(tiles):
        atlas.paste(t, ((i % 2) * S, (i // 2) * S))
    out = TEX / "label_atlas_albedo.png"
    atlas.save(out)
    print("wrote", out.relative_to(ROOT))


if __name__ == "__main__":
    main()
