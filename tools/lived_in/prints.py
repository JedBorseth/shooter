"""Pictures printed on the lived-in things: labels, pages, photographs, a
chart. All drawn here; the photographs are crops of CC0 Poly Haven panoramas.
Every name on them is this game's own. Fonts as in tools/harbour_prints.py
(only their printed shapes end up in the textures)."""

from __future__ import annotations

import os
import math
import random
import urllib.request
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

CACHE = Path.home() / ".cache/shooter-props"
OUT = CACHE / "lived_in_prints"
FONT_CACHE = Path.home() / ".cache/shooter-fonts"
GOOGLE = "https://raw.githubusercontent.com/google/fonts/main/"
FONTS = {
    "slab": "ofl/alfaslabone/AlfaSlabOne-Regular.ttf",
    "fat": "ofl/abrilfatface/AbrilFatface-Regular.ttf",
    "deco": "ofl/limelight/Limelight-Regular.ttf",
    "typed": "apache/specialelite/SpecialElite-Regular.ttf",
    "book": "ofl/oldstandardtt/OldStandard-Regular.ttf",
    "stencil": "ofl/stardosstencil/StardosStencil-Bold.ttf",
    "hand": "ofl/homemadeapple/HomemadeApple-Regular.ttf",
    "hand2": "ofl/reeniebeanie/ReenieBeanie.ttf",
}
PANORAMA = "https://dl.polyhaven.org/file/ph-assets/HDRIs/extra/Tonemapped%20JPG/{}.jpg"


def fetch(url, path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(url, headers={"User-Agent": "shooter-asset-pipeline"})
        with urllib.request.urlopen(request, timeout=300) as response:
            part = path.with_suffix(f".{os.getpid()}.part")  # two builds may want it at once
            part.write_bytes(response.read())
            part.replace(path)
    return path


@lru_cache
def font(key, size):
    source = FONTS[key]
    path = FONT_CACHE / source.rsplit("/", 1)[-1]
    if not path.exists() and key == "hand":
        source = source.replace("ofl/", "apache/")
    return ImageFont.truetype(str(fetch(GOOGLE + source, path)), size)


def words(image, at, text, key, size, fill, width=None, anchor="mm", angle=0):
    """Text centred on `at`, squeezed to `width`, turned by `angle` degrees."""
    face = font(key, size)
    box = face.getbbox(text)
    pad = size // 3
    tile = Image.new("L", (box[2] - box[0] + 2 * pad, box[3] - box[1] + 2 * pad), 0)
    ImageDraw.Draw(tile).text((pad - box[0], pad - box[1]), text, 255, face)
    if width:
        tile = tile.resize((int(width), tile.height), Image.LANCZOS)
    if angle:
        tile = tile.rotate(angle, expand=True, resample=Image.BICUBIC)
    x = at[0] - (tile.width // 2 if anchor[0] == "m" else 0)
    image.paste(Image.new("RGBA", tile.size, fill), (int(x), int(at[1] - tile.height // 2)), tile)


def rough(image, amount=14, seed=1, blots=0.0, tone=(255, 246, 224)):
    """Paper's own unevenness, and foxing."""
    rng = np.random.default_rng(seed)
    a = np.asarray(image).astype(np.float32)
    h, w = a.shape[:2]

    def cloud(n):
        small = Image.fromarray((rng.random((n, max(2, n * w // h))) * 255).astype(np.uint8))
        return np.asarray(small.resize((w, h), Image.BICUBIC)).astype(np.float32) / 255 - 0.5

    shade = 1 + amount / 255 * (1.2 * cloud(6) + 0.8 * cloud(30) + 0.7 * cloud(min(h, 250)))
    a[..., :3] *= shade[..., None] * np.array(tone, np.float32) / 255
    if blots:
        spot = np.clip((cloud(24) + 0.6 * cloud(80) - 0.33) * 5, 0, 1)[..., None] * blots
        a[..., :3] = a[..., :3] * (1 - spot) + np.array([150, 105, 60]) * spot
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), image.mode)


def ink_lines(pen, box, rng, gap, fill, key=None, width=1, words_=True):
    """Set text too small to read, as broken strokes."""
    x0, y0, x1, y1 = box
    y = y0
    while y < y1:
        x = x0 + (rng.random() < 0.15) * gap * 2
        end = x1 - (rng.random() < 0.15) * (x1 - x0) * rng.random() * 0.7
        while x < end:
            n = rng.uniform(1.0, 5.0) * gap * 0.62
            pen.line((x, y, min(x + n, end), y), fill=fill, width=max(1, int(gap * 0.42)))
            x += n + gap * 0.45
        y += gap


def photo(name, asset, yaw, pitch, fov, shape, seed, style="sepia"):
    pano = Image.open(fetch(PANORAMA.format(asset), CACHE / "panoramas" / f"{asset}.jpg")).convert("RGB")
    if pano.width > 8192:
        pano = pano.resize((8192, 4096), Image.LANCZOS)
    p = np.asarray(pano)
    w, h = shape
    f = 0.5 * w / math.tan(math.radians(fov) / 2)
    x, y = np.meshgrid(np.arange(w) - w / 2, np.arange(h) - h / 2)
    ph = math.radians(pitch)
    d = np.stack([x, -y * math.cos(ph) + f * math.sin(ph), f * math.cos(ph) + y * math.sin(ph)], -1)
    lon = np.arctan2(d[..., 0], d[..., 2]) + math.radians(yaw)
    lat = np.arctan2(d[..., 1], np.hypot(d[..., 0], d[..., 2]))
    px = ((lon / (2 * math.pi) + 0.5) % 1.0 * p.shape[1]).astype(int) % p.shape[1]
    py = np.clip((0.5 - lat / math.pi) * p.shape[0], 0, p.shape[0] - 1).astype(int)
    a = p[py, px].astype(np.float32) / 255
    grey = a @ np.array([0.5, 0.4, 0.1])
    lo, hi = np.percentile(grey, [2, 98])
    grey = np.clip((grey - lo) / (hi - lo), 0, 1) ** 1.05
    rng = np.random.default_rng(seed)
    grey = np.clip(grey * 0.84 + 0.07 + rng.normal(0, 0.03, grey.shape), 0, 1)
    edge = np.hypot(x / w, y / h)
    grey *= 1 - 0.5 * np.clip(edge - 0.35, 0, 1)
    if style == "sepia":
        out = np.stack([grey * 0.96 + 0.03, grey * 0.86 + 0.02, grey * 0.70 + 0.01], -1)
    elif style == "faded":
        out = a * 0.45 + 0.45 * grey[..., None] * np.array([1.0, 0.9, 0.78]) + 0.07
    else:
        out = np.repeat(grey[..., None], 3, -1) * np.array([0.97, 0.97, 0.93])
    image = Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
    mount = Image.new("RGB", (int(w * 1.22), int(h * 1.26)), (226, 218, 198))
    pen = ImageDraw.Draw(mount)
    at = ((mount.width - w) // 2, (mount.height - h) // 2 - int(h * 0.012))
    pen.rectangle((at[0] - 5, at[1] - 5, at[0] + w + 4, at[1] + h + 4), outline=(150, 138, 112), width=2)
    mount.paste(image, at)
    rough(mount, 14, seed, 0.25).convert("RGBA").save(OUT / f"{name}.png")


def label(name, title, sub, foot, paper, ink, accent, seed, shape=(420, 340), key="fat"):
    w, h = shape
    image = Image.new("RGBA", shape, (*paper, 255))
    pen = ImageDraw.Draw(image)
    pen.rectangle((10, 10, w - 11, h - 11), outline=(*accent, 255), width=5)
    pen.rectangle((20, 20, w - 21, h - 21), outline=(*ink, 255), width=2)
    words(image, (w / 2, h * 0.36), title, key, int(h * 0.2), (*ink, 255), width=w * 0.72)
    pen.line((w * 0.2, h * 0.53, w * 0.8, h * 0.53), fill=(*accent, 255), width=4)
    words(image, (w / 2, h * 0.65), sub, "slab", int(h * 0.09), (*accent, 255), width=w * 0.55)
    words(image, (w / 2, h * 0.82), foot, "book", int(h * 0.075), (*ink, 255), width=w * 0.6)
    image = rough(image, 40, seed, 0.6)
    a = np.asarray(image).copy()  # a torn, soaked edge
    rng = np.random.default_rng(seed)
    n = np.asarray(Image.fromarray((rng.random((14, 18)) * 255).astype(np.uint8)).resize(shape, Image.BICUBIC)).astype(float) / 255
    x, y = np.meshgrid(np.linspace(-1, 1, w), np.linspace(-1, 1, h))
    a[..., 3] = np.where(np.maximum(np.abs(x), np.abs(y)) + 0.16 * n > 1.08, 0, 255)
    Image.fromarray(a, "RGBA").save(OUT / f"{name}.png")


def fish_box():
    """The co-operative's mark for a box's side, in black."""
    image = Image.new("RGBA", (1400, 330), (0, 0, 0, 0))
    ink = (16, 17, 20, 255)
    words(image, (560, 110), "BREAKWATER FISH CO-OP", "slab", 100, ink, width=900)
    words(image, (560, 238), "RETURN EMPTY TO MARKET LANE", "stencil", 66, ink, width=880)
    pen = ImageDraw.Draw(image)
    pen.ellipse((1100, 40, 1340, 280), outline=ink, width=14)
    words(image, (1220, 160), "47", "slab", 110, ink)
    image.save(OUT / "fish_box.png")


def newspaper():
    w, h = 900, 1240
    rng = random.Random(3)
    image = Image.new("RGBA", (w, h), (214, 206, 184, 255))
    ink = (38, 35, 32, 255)
    pen = ImageDraw.Draw(image)
    words(image, (w / 2, 80), "The Breakwater Echo", "fat", 92, ink, width=780)
    pen.line((40, 140, w - 40, 140), fill=ink, width=3)
    words(image, (w / 2, 158), "HARBOUR EDITION   ·   THURSDAY   ·   THREEPENCE", "book", 21, ink, width=640)
    pen.line((40, 176, w - 40, 176), fill=ink, width=2)
    words(image, (w / 2, 236), "FLEET STAYS IN PORT", "slab", 78, ink, width=800)
    words(image, (w / 2, 312), "Guns heard beyond the Skerries for a third night", "book", 36, ink, width=780)
    picture = Image.open(OUT / "photo_masts.png").convert("L").crop((60, 60, 640, 420)).resize((520, 330))
    image.paste(Image.merge("RGB", [picture.point(lambda v, k=k: int(30 + v * k)) for k in (0.68, 0.66, 0.6)]), (40, 360))
    for x0, x1, y0 in ((40, 290, 715), (310, 560, 715), (580, 860, 360)):
        ink_lines(pen, (x0, y0, x1, h - 60), rng, 11, (84, 79, 72, 255))
    pen.rectangle((576, 608, 864, 672), fill=(212, 204, 182, 255))
    words(image, (720, 640), "ICE RATIONED", "slab", 36, ink, width=270)
    pen.line((570, 350, 570, h - 50), fill=(90, 84, 76, 255), width=1)
    rough(image, 26, 5, 0.25).save(OUT / "newspaper.png")


def ledger():
    """Two open pages of the harbour master's landings book."""
    w, h = 1200, 800
    rng = random.Random(9)
    image = Image.new("RGBA", (w, h), (206, 194, 164, 255))
    pen = ImageDraw.Draw(image)
    boats = ["Maren Skye", "Grey Gannet", "Two Brothers", "Isla May", "Solan", "Fair Morn", "Hesper", "Tern", "Annie Rule"]
    fish = ["cod", "ling", "haddock", "herring", "plaice", "crab", "nil"]
    for page in (0, 1):
        x0 = 36 + page * 600
        for k in range(26):
            y = 112 + k * 25
            pen.line((x0, y, x0 + 528, y), fill=(140, 158, 176, 255), width=1)
        for dx in (74, 296, 400, 470):
            pen.line((x0 + dx, 60, x0 + dx, 770), fill=(182, 96, 88, 255), width=2)
        words(image, (x0 + 264, 40), "LANDINGS" if page == 0 else "DUES", "book", 34, (70, 62, 52, 255))
        for k in range(26 if page == 0 else 11):
            y = 104 + k * 25
            tint = (40, 48, 86, 255) if rng.random() < 0.8 else (52, 50, 48, 255)
            words(image, (x0 + 8, y), f"{1 + (k + page * 26) // 2}.x", "hand2", 30, tint, anchor="lm")
            words(image, (x0 + 84, y), rng.choice(boats), "hand2", 34, tint, anchor="lm")
            words(image, (x0 + 306, y), rng.choice(fish), "hand2", 32, tint, anchor="lm")
            words(image, (x0 + 410, y), str(rng.randint(2, 60)), "hand2", 32, tint, anchor="lm")
    a = np.asarray(rough(image, 22, 4, 0.2)).astype(np.float32)
    fold = 1 - 0.42 * np.exp(-np.abs(np.arange(w) - w / 2) / 26)
    a[..., :3] *= fold[None, :, None]
    Image.fromarray(a.astype(np.uint8), "RGBA").save(OUT / "ledger.png")


def coat():
    """What is sewn on a coat's front: the placket, buttons, pocket flaps, hem."""
    image = Image.new("RGBA", (650, 1000), (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    seam, stitch = (0, 0, 0, 150), (0, 0, 0, 90)
    pen.line((360, 60, 366, 1000), fill=seam, width=7)
    pen.line((300, 70, 304, 1000), fill=stitch, width=3)
    for y in range(110, 800, 118):
        pen.ellipse((318, y, 344, y + 26), fill=(14, 13, 12, 255), outline=(70, 66, 58, 255), width=3)
    for x in (105, 425):
        pen.rectangle((x, 560, x + 125, 610), outline=seam, width=6)
        pen.line((x, 618, x + 125, 618), fill=(0, 0, 0, 110), width=10)
        pen.ellipse((x + 54, 584, x + 72, 602), fill=(14, 13, 12, 255))
    pen.line((0, 962, 650, 962), fill=stitch, width=4)
    pen.line((90, 190, 560, 190), fill=stitch, width=4)
    image.save(OUT / "coat.png")


def spines():
    """Eight book spines side by side: gilt bands and titles."""
    titles = ["TIDES", "PILOT", "KNOTS & NETS", "THE NORTH BANKS", "ALMANAC", "LLOYDEN", "SEA BIRDS", "HYMNS"]
    image = Image.new("RGBA", (8 * 128, 768), (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    for k, title in enumerate(titles):
        x = k * 128
        gilt = (196, 158, 84, 255) if k % 3 else (222, 214, 196, 255)
        for y in (60, 74, 210, 560, 690, 704) if k % 2 else (90, 640, 654):
            pen.line((x + 6, y, x + 122, y), fill=gilt, width=5)
        words(image, (x + 64, 385), title, "slab" if k % 2 else "book", 62, gilt, width=min(320, 60 * len(title)), angle=90)
    image.save(OUT / "spines.png")


def chart():
    """The harbour's approaches: soundings, contours, a compass rose."""
    w, h = 1400, 960
    rng = np.random.default_rng(12)
    y, x = np.mgrid[0:h, 0:w]
    ground = np.zeros((h, w))
    for k in range(26):
        f = 2 + k * 0.55
        a = rng.uniform(0, math.tau)
        ground += np.sin((x / w * math.cos(a) * 1.4 + y / h * math.sin(a)) * f * math.tau * 0.45 + rng.uniform(0, math.tau)) / f**1.15
    ground += (x / w - 0.62) * 2.6 - 0.5 * (y / h - 0.5)
    paper, sea, shoal, land = (np.array(c, float) for c in ((214, 206, 180), (206, 208, 190), (160, 190, 198), (204, 176, 112)))
    a = np.where((ground > 0.55)[..., None], land, np.where((ground > 0.15)[..., None], shoal, np.where((ground > -0.5)[..., None], sea, paper)))
    for level in (-1.2, -0.85, -0.5, 0.15, 0.55):
        edge = np.abs(ground - level) < (0.011 if level < 0.5 else 0.02)
        a[edge] = a[edge] * 0.45
    image = Image.fromarray(a.astype(np.uint8)).convert("RGBA")
    pen = ImageDraw.Draw(image)
    ink = (52, 48, 44, 255)
    pick = random.Random(4)
    for _ in range(330):
        px, py = pick.randrange(50, w - 50), pick.randrange(50, h - 50)
        if ground[py, px] < 0.5:
            words(image, (px, py), str(max(1, int(9 - ground[py, px] * 11 + pick.random() * 3))), "book", 17, ink)
    for k in range(1, 8):
        pen.line((k * w / 8, 24, k * w / 8, h - 24), fill=(120, 110, 96, 255), width=1)
        if k < 6:
            pen.line((24, k * h / 6, w - 24, k * h / 6), fill=(120, 110, 96, 255), width=1)
    cx, cy = 330, 640
    for r, step in ((150, 10), (118, 30)):
        pen.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(150, 70, 100, 255), width=3)
        for d in range(0, 360, step):
            c, sn = math.cos(math.radians(d)), math.sin(math.radians(d))
            pen.line((cx + c * r, cy + sn * r, cx + c * (r - 14), cy + sn * (r - 14)), fill=(150, 70, 100, 255), width=2)
    for d in range(0, 360, 45):
        c, sn = math.cos(math.radians(d)), math.sin(math.radians(d))
        r = 105 if d % 90 == 0 else 62
        pen.polygon([(cx + c * r, cy + sn * r), (cx - sn * 11, cy + c * 11), (cx + sn * 11, cy - c * 11)], fill=(150, 70, 100, 255))
    words(image, (430, 110), "BREAKWATER", "book", 74, ink, width=560)
    words(image, (430, 176), "AND APPROACHES", "book", 36, ink, width=380)
    words(image, (430, 218), "soundings in fathoms", "book", 24, ink)
    course = [(170, 900), (470, 760), (690, 560), (850, 500), (905, 420)]
    pen.line(course, fill=(44, 46, 70, 255), width=4)
    for px, py in course[1:-1]:
        pen.line((px - 12, py - 12, px + 12, py + 12), fill=(44, 46, 70, 255), width=4)
    words(image, (610, 680), "0410 mines?", "hand2", 48, (140, 30, 26, 255), angle=18)
    pen.ellipse((640, 505, 745, 610), outline=(140, 30, 26, 255), width=5)
    pen.rectangle((16, 16, w - 17, h - 17), outline=ink, width=5)
    pen.rectangle((26, 26, w - 27, h - 27), outline=ink, width=2)
    a = np.asarray(rough(image, 26, 9, 0.35)).astype(np.float32)
    for k in (1, 2, 3):  # folded once upon a time
        a[..., :3] *= (1 - 0.16 * np.exp(-np.abs(np.arange(w) - w * k / 4) / 3))[None, :, None]
    a[..., :3] *= (1 - 0.16 * np.exp(-np.abs(np.arange(h) - h / 2) / 3))[:, None, None]
    Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGBA").save(OUT / "chart.png")


def life_ring_board():
    image = Image.new("RGBA", (800, 1000), (0, 0, 0, 0))
    red = (128, 22, 18, 255)
    words(image, (400, 90), "LIFE BUOY", "slab", 100, red, width=620)
    words(image, (400, 905), "BREAKWATER HARBOUR BOARD", "book", 50, (28, 28, 30, 255), width=660)
    words(image, (400, 960), "MISUSE COSTS LIVES", "book", 34, red, width=420)
    image.save(OUT / "life_ring_board.png")


def chalk():
    """A darts scoreboard, half wiped."""
    image = Image.new("RGBA", (300, 640), (0, 0, 0, 0))
    pen = ImageDraw.Draw(image)
    white = (205, 203, 192, 235)
    pen.line((150, 40, 152, 600), fill=white, width=5)
    pen.line((20, 92, 280, 90), fill=white, width=5)
    for k, name in enumerate(("Ned", "Isla")):
        words(image, (78 + k * 146, 58), name, "hand2", 74, white)
        score = 301
        for row in range(6 - k):
            words(image, (78 + k * 146, 135 + row * 66), str(score), "hand2", 78, white)
            if row < 5 - k:
                pen.line((40 + k * 146, 150 + row * 66, 116 + k * 146, 120 + row * 66), fill=white, width=4)
            score -= (45, 60, 26, 81, 41, 19)[(row + k * 2) % 6]
    image.save(OUT / "chalk.png")


def cards():
    """Four faces and a back, side by side."""
    image = Image.new("RGBA", (5 * 180, 260), (222, 214, 192, 255))
    pen = ImageDraw.Draw(image)

    def pip(x, y, r, suit, fill):
        if suit == "d":
            pen.polygon([(x, y - r * 1.3), (x + r, y), (x, y + r * 1.3), (x - r, y)], fill=fill)
        elif suit == "h":
            pen.ellipse((x - r, y - r, x, y + r * 0.2), fill=fill)
            pen.ellipse((x, y - r, x + r, y + r * 0.2), fill=fill)
            pen.polygon([(x - r * 0.95, y - r * 0.1), (x + r * 0.95, y - r * 0.1), (x, y + r * 1.2)], fill=fill)
        else:
            pen.ellipse((x - r, y - r * 0.2, x, y + r), fill=fill)
            pen.ellipse((x, y - r * 0.2, x + r, y + r), fill=fill)
            if suit == "s":
                pen.polygon([(x - r * 0.95, y + r * 0.25), (x + r * 0.95, y + r * 0.25), (x, y - r * 1.2)], fill=fill)
            else:
                pen.ellipse((x - r * 0.55, y - r * 1.1, x + r * 0.55, y), fill=fill)
            pen.polygon([(x - r * 0.3, y + r * 1.4), (x + r * 0.3, y + r * 1.4), (x, y)], fill=fill)

    for k, (n, suit) in enumerate(((9, "h"), (7, "s"), (5, "d"), (8, "c"))):
        fill = (142, 26, 22, 255) if suit in "hd" else (26, 26, 28, 255)
        x0 = k * 180
        words(image, (x0 + 24, 28), str(n), "book", 38, fill)
        words(image, (x0 + 156, 232), str(n), "book", 38, fill, angle=180)
        spots = {5: [(0, 0), (1, 0), (0.5, 0.5), (0, 1), (1, 1)], 7: [(0, 0), (1, 0), (0, 0.5), (1, 0.5), (0, 1), (1, 1), (0.5, 0.25)],
                 8: [(0, 0), (1, 0), (0, 0.5), (1, 0.5), (0, 1), (1, 1), (0.5, 0.25), (0.5, 0.75)],
                 9: [(0, 0), (1, 0), (0, 0.33), (1, 0.33), (0, 0.67), (1, 0.67), (0, 1), (1, 1), (0.5, 0.5)]}[n]
        for u, v in spots:
            pip(x0 + 58 + u * 64, 54 + v * 152, 14, suit, fill)
    back = Image.new("RGBA", (152, 232), (38, 56, 92, 255))
    lines = ImageDraw.Draw(back)
    for k in range(-20, 20):
        lines.line((k * 16, 0, k * 16 + 232, 232), fill=(150, 158, 170, 255), width=2)
        lines.line((152 - k * 16, 0, -80 - k * 16, 232), fill=(150, 158, 170, 255), width=2)
    image.paste(back, (734, 14))
    rough(image, 34, 2, 0.35).save(OUT / "cards.png")


def wing():
    """A herring gull's folded wing, bill end left: scalloped grey coverts, a
    white trailing line, black primaries with their white mirrors."""
    w, h = 1100, 420
    image = Image.new("RGBA", (w, h), (128, 136, 144, 255))
    pen = ImageDraw.Draw(image)
    rng = random.Random(5)
    for row in range(15):  # from the tail end forward, each row over the last
        size = 74 - row * 3.2
        x0 = 770 - row * 54
        for k in range(int(h / size * 1.9) + 2):
            y = (k - 0.5) * size * 0.56 + (row % 2) * size * 0.28
            grey = int(126 + rng.uniform(-9, 9))
            box = (x0 - size, y - size * 0.4, x0 + size, y + size * 0.4)
            pen.ellipse(box, fill=(grey, grey + 8, grey + 15, 255), outline=(162, 168, 173, 255), width=2)
            pen.line((x0 - size * 0.4, y, x0 + size * 0.85, y), fill=(108, 115, 122, 255), width=1)
    for k in range(6):  # tertials, tipped white
        y = 40 + k * 62
        pen.ellipse((640, y - 34, 860, y + 34), fill=(130, 138, 146, 255), outline=(206, 208, 206, 255), width=5)
    for k in range(6):  # primaries
        y = 70 + k * 48
        pen.polygon([(780, y), (1010 + k * 12, y - 26), (1075 + k * 4, y + 6), (1010, y + 34), (790, y + 46)], fill=(22, 21, 22, 255), outline=(62, 60, 60, 255))
        pen.ellipse((1000 + k * 8, y - 10, 1052 + k * 8, y + 18), fill=(224, 223, 218, 255))
    a = np.asarray(image.filter(ImageFilter.GaussianBlur(1.0))).copy()
    Image.fromarray(a, "RGBA").save(OUT / "wing.png")


def write(only=None):
    OUT.mkdir(parents=True, exist_ok=True)
    jobs = {
        "photo_masts": lambda n: photo(n, "simons_town_harbour", 42, 3, 42, (560, 380), 1, "grey"),
        "photo_town": lambda n: photo(n, "simons_town_harbour", -82, 2, 38, (560, 380), 2),
        "photo_boats": lambda n: photo(n, "petit_port", -69, 2, 40, (380, 500), 3),
        "photo_shore": lambda n: photo(n, "aristea_wreck", -120, 0, 60, (560, 380), 4, "faded"),
        "photo_wall": lambda n: photo(n, "small_harbor_01", -80, -3, 55, (520, 380), 5),
        "label_stout": lambda n: label(n, "Black Skerry", "STOUT", "Tarnwick Brewery", (222, 206, 164), (40, 28, 22), (140, 38, 26), 1),
        "label_rum": lambda n: label(n, "Old Lugger", "NAVY RUM", "bottled at the quay", (206, 190, 150), (24, 34, 60), (24, 34, 60), 2),
        "label_gin": lambda n: label(n, "Saint Elm", "DRY GIN", "Salt Lane Distillers", (214, 218, 206), (28, 62, 46), (28, 62, 46), 3, key="deco"),
        "label_ale": lambda n: label(n, "Net Loft", "PALE ALE", "Tarnwick Brewery", (196, 150, 74), (56, 24, 14), (56, 24, 14), 4),
        "fish_box": lambda n: fish_box(),
        "newspaper": lambda n: newspaper(),
        "ledger": lambda n: ledger(),
        "chart": lambda n: chart(),
        "life_ring_board": lambda n: life_ring_board(),
        "chalk": lambda n: chalk(),
        "cards": lambda n: cards(),
        "wing": lambda n: wing(),
        "coat": lambda n: coat(),
        "spines": lambda n: spines(),
    }
    for name, job in jobs.items():
        if only and name not in only or not only and (OUT / f"{name}.png").exists():
            continue
        job(name)
