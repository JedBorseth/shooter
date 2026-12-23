"""Painted, stencilled and printed harbour decals: ghost signs, stencils, paper
notices, posters and enamel safety signs. The wording is this game's own: its
harbour, its lanes and its pub. No real firm, brand or person is named.

Fonts are the game's Barlow Condensed (godot/assets/fonts) and open licensed
ones from the Google Fonts repository, cached in ~/.cache/shooter-fonts; only
their printed shapes end up in the textures.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from harbour_decals import Canvas, colour, download, finish, mix, over, runs, smooth
from PIL import Image, ImageDraw, ImageFont

REPO = Path(__file__).resolve().parent.parent
FONT_CACHE = Path.home() / ".cache/shooter-fonts"
GOOGLE = "https://raw.githubusercontent.com/google/fonts/main/"
FONTS = {
    "slab": "ofl/alfaslabone/AlfaSlabOne-Regular.ttf",
    "fat": "ofl/abrilfatface/AbrilFatface-Regular.ttf",
    "deco": "ofl/limelight/Limelight-Regular.ttf",
    "typed": "apache/specialelite/SpecialElite-Regular.ttf",
    "book": "ofl/oldstandardtt/OldStandard-Regular.ttf",
    "marker": "apache/permanentmarker/PermanentMarker-Regular.ttf",
    "stencil": "ofl/stardosstencil/StardosStencil-Bold.ttf",
    "sans": "BarlowCondensed-Bold.ttf",
    "heavy": "BarlowCondensed-ExtraBold.ttf",
    "light": "BarlowCondensed-Medium.ttf",
}


@lru_cache
def font_path(key: str) -> str:
    source = FONTS[key]
    if "/" not in source:
        return str(REPO / "godot/assets/fonts" / source)
    path = FONT_CACHE / source.rsplit("/", 1)[-1]
    if not path.exists():
        FONT_CACHE.mkdir(parents=True, exist_ok=True)
        path.write_bytes(download(GOOGLE + source))
    return str(path)


class Ink:
    """One colour's printing plate, drawn in metres from the canvas centre."""

    def __init__(self, c: Canvas):
        self.c = c
        self.image = Image.new("L", (c.shape[1], c.shape[0]), 0)
        self.pen = ImageDraw.Draw(self.image)

    def at(self, x, y):
        return ((x / self.c.w + 0.5) * self.c.shape[1], (y / self.c.h + 0.5) * self.c.shape[0])

    def text(self, words, font, y, height, x=0.0, width=None, anchor="m", squeeze=True, fill=255):
        """A line whose capitals are `height` metres tall and at most `width` wide."""
        c = self.c
        probe = ImageFont.truetype(font_path(font), 200)
        cap = probe.getbbox("H")
        px = max(6, round(height * c.ppm * 200 / (cap[3] - cap[1])))
        face = ImageFont.truetype(font_path(font), px)
        box = face.getbbox(words)
        top = face.getbbox("H")
        w, pad = box[2] - box[0], 8
        tile = Image.new("L", (w + 2 * pad, px * 2), 0)
        ImageDraw.Draw(tile).text((pad - box[0], pad - top[1]), words, 255, face)
        if width and w > width * c.ppm:
            if squeeze and w * 0.72 < width * c.ppm:
                tile = tile.resize((round(tile.width * width * c.ppm / w), tile.height), Image.LANCZOS)
            else:
                return self.text(words, font, y, height * width * c.ppm / w * 1.0, x, None, anchor)
            w = round(width * c.ppm)
        left, middle = self.at(x, y)
        left -= {"l": 0, "m": w / 2, "r": w}[anchor]
        spot = (round(left - pad), round(middle - height * c.ppm / 2 - pad))
        if fill == 255:
            self.image.paste(255, spot, tile)
        else:
            self.image.paste(fill, spot, tile)
        return self

    def box(self, x0, y0, x1, y1, line=None, radius=0.0, fill=255):
        a, b = self.at(x0, y0), self.at(x1, y1)
        r = radius * self.c.ppm
        if line:
            self.pen.rounded_rectangle((*a, *b), r, outline=fill, width=max(1, round(line * self.c.ppm)))
        else:
            self.pen.rounded_rectangle((*a, *b), r, fill=fill)
        return self

    def rule(self, y, x0, x1, thick):
        return self.box(x0, y - thick / 2, x1, y + thick / 2)

    def shape(self, points, fill=255):
        self.pen.polygon([self.at(*p) for p in points], fill=fill)
        return self

    def disc(self, x, y, r, line=None, fill=255):
        a, b = self.at(x - r, y - r), self.at(x + r, y + r)
        if line:
            self.pen.ellipse((*a, *b), outline=fill, width=max(1, round(line * self.c.ppm)))
        else:
            self.pen.ellipse((*a, *b), fill=fill)
        return self

    def line(self, points, thick, fill=255):
        self.pen.line([self.at(*p) for p in points], fill=fill, width=max(1, round(thick * self.c.ppm)), joint="curve")
        return self

    @property
    def plate(self) -> np.ndarray:
        return np.asarray(self.image, np.float32) / 255


# ---- Paint on walls ------------------------------------------------------------------

def weathered(c, keep=0.0, fine=0.006) -> np.ndarray:
    """How much old paint is left: flaked in patches, washed thin in streaks, rubbed off the grain."""
    patch = c.fbm(0.7, 0.02, 0.9)
    flake = c.fbm(0.09, fine, 0.4)
    wash = c.fbm(0.25, 0.01, 0.6, stretch=(0.5, 5))
    grain = c.fbm(0.012, 0.002, 0.1)
    return np.clip(smooth(-1.7, 0.7, 0.55 * patch + 0.70 * flake + 0.55 * wash + keep) * (0.86 + 0.12 * grain), 0, 1)


def ghost(c, plates, ground=None, ground_ink=(0.035, 0.040, 0.045), keep=0.75):
    """A hand painted wall sign gone to a ghost. The brick shows through all of it."""
    rgb = np.broadcast_to(colour(*ground_ink), (*c.shape, 3))
    alpha = np.zeros(c.shape, np.float32)
    if ground is not None:
        edge = c.warp(ground, 0.012, 0.3, 0.02)
        alpha = edge * weathered(c, keep - 0.1) * 0.52
    for plate, ink, strength in plates:
        soft = c.blur(c.warp(plate, 0.004, 0.2, 0.01), 0.003)
        rgb, alpha = over(rgb, alpha, colour(*ink), soft * weathered(c, keep) * strength)
    return finish(c, rgb, alpha * c.fade(0.03, 0.03, 0.03, 0.03, 0.0))


LEAD = (0.40, 0.375, 0.315)


def ghost_chandler(c):
    ground = Ink(c).box(-2.12, -0.70, 2.12, 0.70).plate
    ink = Ink(c)
    ink.text("TARNWICK & SONS", "slab", -0.38, 0.31, width=3.8)
    ink.rule(-0.10, -1.9, 1.9, 0.022)
    ink.text("SHIP CHANDLERS", "heavy", 0.13, 0.27, width=3.1, squeeze=False)
    ink.text("ROPE  ·  NETS  ·  CANVAS  ·  TAR", "sans", 0.48, 0.145, width=3.5)
    return ghost(c, [(ink.plate, LEAD, 0.60)], ground)


def ghost_cold_store(c):
    """Block letters straight onto the brick, with an older sign showing beneath."""
    old = Ink(c).text("ICE", "fat", 0.02, 0.98, x=-1.15).plate
    new = Ink(c)
    new.text("BREAKWATER", "heavy", -0.32, 0.40, width=3.9, squeeze=False)
    new.text("COLD STORE", "heavy", 0.28, 0.42, width=3.7, squeeze=False)
    return ghost(c, [(old, (0.055, 0.075, 0.095), 0.38), (new.plate, LEAD, 0.62)], keep=0.7)


def ghost_anchor(c):
    ground = Ink(c).box(-0.86, -1.10, 0.86, 1.10, radius=0.05).plate
    ink = Ink(c)
    ink.text("THE", "book", -0.92, 0.10)
    ink.text("ANCHOR", "fat", -0.66, 0.27, width=1.5)
    ink.disc(0, -0.30, 0.095, 0.035).box(-0.03, -0.21, 0.03, 0.42).box(-0.20, -0.14, 0.20, -0.085)
    turn = np.linspace(0.12, np.pi - 0.12, 40)
    ink.line([(0.36 * np.cos(t), 0.08 + 0.34 * np.sin(t)) for t in turn], 0.062)
    for side in (-1, 1):
        ink.shape([(side * 0.44, 0.17), (side * 0.27, 0.12), (side * 0.385, -0.03)])
    ink.text("FINE ALES & STOUT", "sans", 0.66, 0.125, width=1.5)
    ink.text("BEDS FOR SEAMEN", "sans", 0.89, 0.10, width=1.3)
    return ghost(c, [(ink.plate, (0.40, 0.33, 0.20), 0.60)], ground, (0.030, 0.050, 0.040), 0.8)


def stencil(c, lines, ink, spray=0.010, keep=1.15, strength=0.88):
    """Paint through a cut plate: crisp where the plate lay flat, fogged where it did
    not, thin in places, with a run or two."""
    plate = Ink(c)
    for words, y, height, width in lines:
        plate.text(words, "stencil", y, height, width=width)
    mask = plate.plate
    lifted = smooth(-0.4, 1.4, c.fbm(0.35, 0.05, 0.8))
    soft = mix(mask, np.clip(c.blur(mask, 0.004), 0, 1), lifted)
    fog = np.clip(c.blur(mask, spray * 1.6), 0, 1) * (0.10 + 0.22 * lifted) * (0.8 + 0.25 * c.fbm(0.008, 0.002, 0.0))
    load = np.clip(0.88 + 0.10 * c.fbm(0.3, 0.02, 0.7), 0, 1)
    # Paint runs from the lower edge of a letter where it went on thick.
    foot = np.zeros_like(mask)
    foot[:-3] = (mask[:-3] > 0.5) & (mask[3:] < 0.5)
    spots = np.argwhere(foot > 0)
    drips = np.zeros_like(mask)
    if len(spots):
        for row, col in spots[c.rng.choice(len(spots), 7)]:
            long = int(c.rng.uniform(0.015, 0.09) * c.ppm)
            cv2.line(drips, (int(col), int(row)), (int(col), int(row) + long), 0.8, max(1, int(0.0035 * c.ppm)), cv2.LINE_AA)
    alpha = np.maximum(soft * load, np.maximum(fog, drips * 0.8)) * mix(1.0, weathered(c, keep), 0.9)
    return finish(c, colour(*ink) * (1 + 0.06 * c.fbm(0.1, 0.004, 0.4))[..., None], alpha * strength * c.fade(0.02, 0.02, 0.02, 0.02, 0.0))


def stencil_bay(c):
    return stencil(c, [("BAY", -0.24, 0.17, 0.62), ("4", 0.15, 0.40, None)], (0.46, 0.44, 0.38))


def stencil_no_lights(c):
    return stencil(c, [("DANGER", -0.18, 0.15, 0.98), ("NO NAKED LIGHTS", 0.06, 0.115, 1.24), ("FUEL STORE", 0.25, 0.085, 0.8)], (0.170, 0.018, 0.014))


def stencil_keep_clear(c):
    return stencil(c, [("KEEP CLEAR", -0.13, 0.20, 1.60), ("LORRIES LOADING", 0.15, 0.115, 1.45)], (0.030, 0.031, 0.034), strength=0.80)


def stencil_shed(c):
    return stencil(c, [("SHED", -0.35, 0.16, 0.66), ("2", 0.02, 0.44, None), ("MAX LOAD 5 T", 0.41, 0.075, 0.68)], (0.45, 0.30, 0.055))


# ---- Paper --------------------------------------------------------------------------------

def torn(c, tears, rough=0.0016) -> tuple[np.ndarray, np.ndarray]:
    """Distance into a sheet (metres) that fills the canvas but for a margin, with
    pieces torn away: (nx, ny, d) keeps where nx*x + ny*y < d. The second field is
    the distance to the nearest tear."""
    edge = np.minimum(c.w / 2 - 0.022 - np.abs(c.x), c.h / 2 - 0.022 - np.abs(c.y)) + 0.0006 * c.fbm(0.05, 0.004, 0.6)
    rip = np.full(c.shape, 9.0, np.float32)
    for nx, ny, d in tears:
        size = np.hypot(nx, ny)
        line = (d - nx * c.x - ny * c.y) / size
        rip = np.minimum(rip, line + 0.016 * c.fbm(0.22, 0.02, 0.8) + rough * c.fbm(0.012, 0.002, 0.3))
    return np.minimum(edge, rip), rip


def sheet(c, plates, paper, tears=(), age=0.5, folds=(), curl=1.0, wet=0.5, pins=(), tape=()):
    """Printed paper pasted or pinned to a wall and left out in the weather."""
    into, rip = torn(c, tears)
    solid = smooth(-0.0008, 0.0008, into)
    fibre = c.fbm(0.006, 0.0012, 0.0)
    blotch = c.fbm(0.25, 0.01, 0.8)
    rgb = np.broadcast_to(colour(*paper), (*c.shape, 3)) * (1 + 0.025 * fibre + 0.05 * blotch)[..., None]
    fade = 0.95 - 0.14 * smooth(-1, 1.5, c.fbm(0.5, 0.05, 0.9))
    rub = smooth(2.3, 1.2, c.fbm(0.03, 0.0015, 0.2) + 0.5 * c.fbm(0.3, 0.02))
    for plate, ink in plates:
        rgb = mix(rgb, rgb * colour(*ink) / 0.55, np.clip(plate, 0, 1) * fade * (0.45 + 0.55 * rub))
    # Creases: paper is stiff, so it buckles in ridges, not hills.
    a, b = c.fbm(0.20, 0.012, 0.9), c.fbm(0.11, 0.008, 0.8, stretch=(1.5, 1))
    height = curl * (0.0011 * (1 - np.abs(np.tanh(a * 1.4))) + 0.0006 * (1 - np.abs(np.tanh(b * 1.6))))
    crease = np.zeros(c.shape, np.float32)
    for kind, at in folds:
        d = (c.x if kind == "v" else c.y) - at + 0.0007 * c.fbm(0.1, 0.01)
        height += 0.0011 * np.exp(-np.abs(d) / 0.010)
        crease = np.maximum(crease, np.exp(-(d / 0.0011) ** 2) * smooth(-1.2, 0.6, c.fbm(0.05, 0.003, 0.3)))
    rgb = mix(rgb, colour(0.42, 0.40, 0.34), crease * 0.45)
    # Age: browned at the edges, tide marks where rain got behind it, dirt from below.
    brown = np.clip(np.exp(-np.clip(into, 0, None) / 0.035) * 0.55 + 0.35 * smooth(0.2, 1.8, blotch), 0, 1) * age
    rgb = rgb * mix(np.ones(3, np.float32), colour(0.70, 0.52, 0.32), brown)
    stain = c.fbm(0.35, 0.012, 0.9, stretch=(1, 1.6))
    ring = np.exp(-((stain - 0.9) / 0.05) ** 2) + 0.35 * smooth(0.85, 1.2, stain)
    rgb = rgb * mix(np.ones(3, np.float32), colour(0.62, 0.47, 0.31), np.clip(ring, 0, 1) * wet)
    dirt = runs(c, [(x, 1, c.h) for x in c.rng.uniform(-c.w / 2, c.w / 2, 7)], 500, 0.5, 0.01)
    rgb = rgb * mix(np.ones(3, np.float32), colour(0.42, 0.38, 0.32), dirt * 0.35 * age)
    # A tear shows the paper's white core along one lip.
    lip = smooth(0.006, 0.001, rip + 0.0015 * c.fbm(0.02, 0.002, 0.3)) * solid
    rgb = mix(rgb, colour(0.48, 0.46, 0.40), lip * 0.8)
    for x, y in pins:
        d = np.hypot(c.x - x, c.y - y)
        rgb = mix(rgb, colour(0.16, 0.055, 0.020), np.exp(-(d / 0.007) ** 2) * 0.7)
        rgb = mix(rgb, colour(0.10, 0.10, 0.10), smooth(0.0042, 0.0034, d))
        height += 0.0016 * smooth(0.0046, 0.002, d)
    taped = np.zeros(c.shape, np.float32)
    for x, y, turn in tape:
        u = (c.x - x) * np.cos(turn) + (c.y - y) * np.sin(turn)
        v = -(c.x - x) * np.sin(turn) + (c.y - y) * np.cos(turn)
        taped = np.maximum(taped, smooth(0.0005, -0.0005, np.maximum(np.abs(u) - 0.030, np.abs(v) - 0.0095) + 0.0006 * c.fbm(0.006, 0.002, 0.0)))
    rgb = mix(rgb, colour(0.36, 0.27, 0.13) * (1 + 0.05 * fibre)[..., None], taped * 0.55)
    height = height * solid + 0.0009 * smooth(0, 0.0015, into)
    # Edges stand off the wall a little and hold a thin shade beneath.
    drop = max(1, round(0.004 * c.ppm))
    below = np.roll(solid, (drop, 0), (0, 1))
    below[:drop] = 0
    shade = np.clip(c.blur(below, 0.004) * 1.1, 0, 1) * (1 - solid)
    alpha = np.maximum(solid, taped * 0.75)
    out, alpha = over(np.broadcast_to(colour(0.030, 0.027, 0.023), (*c.shape, 3)), shade * 0.5, rgb, alpha)
    return finish(c, out, alpha * c.fade(0.004, 0.004, 0.004, 0.004, 0.0), height, 0.86, slope=0.7)


BLACK, RED, BLUE = (0.045, 0.043, 0.042), (0.36, 0.045, 0.030), (0.035, 0.075, 0.16)
CREAM, WHITE, BUFF, PINK = (0.355, 0.305, 0.215), (0.370, 0.350, 0.295), (0.320, 0.245, 0.130), (0.320, 0.215, 0.160)


def sea(ink, y, count, left, right, gap, thick, swell):
    """Rows of waves, for a woodcut sea."""
    for k in range(count):
        xs = np.linspace(left, right, 70)
        ink.line([(x, y + k * gap + swell * np.abs(np.sin(x * (34 - 3 * k) + k * 1.3))) for x in xs], thick * (1 + 0.35 * k))


def poster_dance(c):
    red, black = Ink(c), Ink(c)
    red.box(-0.225, -0.325, 0.225, -0.085)
    paper = Ink(c)
    paper.text("HARBOUR", "deco", -0.262, 0.054, width=0.40)
    paper.text("DANCE", "deco", -0.160, 0.088, width=0.40, squeeze=False)
    black.box(-0.236, -0.336, 0.236, 0.336, line=0.004)
    black.text("SATURDAY NIGHT", "slab", -0.040, 0.030, width=0.40)
    black.text("AT THE NET LOFT", "sans", 0.022, 0.036, width=0.40)
    red.text("THE SALT LANE SEVEN", "fat", 0.088, 0.026, width=0.41)
    black.text("AND THEIR ORCHESTRA", "light", 0.126, 0.016)
    black.rule(0.156, -0.16, 0.16, 0.002)
    black.text("DOORS 8 O'CLOCK", "sans", 0.188, 0.026)
    black.text("CARRIAGES AT MIDNIGHT", "light", 0.228, 0.017)
    red.text("ADMISSION 2/-", "slab", 0.282, 0.034, width=0.36)
    return sheet(c, [(np.clip(red.plate - paper.plate, 0, 1), RED), (black.plate, BLACK)], CREAM,
                 tears=[(1, -1.15, 0.365)], folds=[("h", 0.01)], wet=0.6, pins=[(-0.225, -0.325), (-0.225, 0.325), (0.225, 0.325)])


def poster_regatta(c):
    blue, red, black = Ink(c), Ink(c), Ink(c)
    blue.box(-0.27, -0.395, 0.27, 0.13)
    cut = Ink(c)
    cut.disc(0.13, -0.235, 0.062)
    for x, y, s in ((-0.10, 0.045, 1.0), (0.13, 0.015, 0.62), (0.02, -0.02, 0.36)):
        cut.shape([(x + 0.006 * s, y - 0.275 * s), (x + 0.115 * s, y - 0.03 * s), (x + 0.006 * s, y - 0.03 * s)])
        cut.shape([(x - 0.008 * s, y - 0.245 * s), (x - 0.095 * s, y - 0.03 * s), (x - 0.008 * s, y - 0.03 * s)])
        red.shape([(x - 0.10 * s, y - 0.018 * s), (x + 0.125 * s, y - 0.018 * s), (x + 0.085 * s, y + 0.022 * s), (x - 0.07 * s, y + 0.022 * s)])
    sea(cut, 0.062, 4, -0.27, 0.27, 0.018, 0.0026, -0.007)
    ink = np.clip(blue.plate - cut.plate - red.plate, 0, 1)
    black.text("BREAKWATER", "heavy", 0.185, 0.062, width=0.52)
    red.text("REGATTA", "slab", 0.265, 0.060, width=0.50)
    black.text("AUGUST BANK HOLIDAY  ·  FROM THE HARD", "sans", 0.328, 0.018, width=0.52)
    black.text("SAILING  ·  ROWING  ·  GREASY POLE  ·  TEAS", "light", 0.360, 0.015, width=0.52)
    return sheet(c, [(ink, BLUE), (red.plate, RED), (black.plate, BLACK)], WHITE,
                 tears=[(-1, 1.3, 0.485)], folds=[("h", -0.02), ("v", 0.0)], age=0.6, wet=0.75)


def notice_tides(c):
    black, red = Ink(c), Ink(c)
    black.text("HARBOUR OFFICE", "sans", -0.182, 0.013)
    black.text("TIDE TABLE", "slab", -0.150, 0.022, width=0.24)
    red.text("SEPTEMBER", "sans", -0.116, 0.015)
    black.rule(-0.099, -0.128, 0.128, 0.0012)
    for k, head in enumerate(("DAY", "HIGH", "FT", "LOW", "FT")):
        black.text(head, "sans", -0.090, 0.0065, x=-0.105 + k * 0.052)
    high, low = 134, 512
    for day in range(1, 23):
        y = -0.078 + day * 0.0113
        tall = 11.4 + 2.6 * np.cos(day / 14.7 * 2 * np.pi)
        cells = (f"{day}", f"{high // 60 % 24:02d}.{high % 60:02d}", f"{tall:.1f}", f"{low // 60 % 24:02d}.{low % 60:02d}", f"{14.4 - tall:.1f}")
        for k, words in enumerate(cells):
            black.text(words, "typed", y, 0.0060, x=-0.105 + k * 0.052)
        high, low = high + 50, low + 50
        if day % 7 == 0:
            black.rule(y + 0.0058, -0.128, 0.128, 0.0006)
    return sheet(c, [(black.plate, BLACK), (red.plate, RED)], WHITE, age=0.35, wet=0.35, folds=[("h", 0.0)],
                 pins=[(-0.115, -0.190), (0.115, -0.190), (0.0, 0.192)], tears=[(1.1, 1, 0.295)])


def notice_auction(c):
    black, red = Ink(c), Ink(c)
    black.box(-0.180, -0.268, 0.180, 0.268, line=0.0035)
    red.text("FISH", "slab", -0.202, 0.070, width=0.33)
    red.text("AUCTION", "slab", -0.112, 0.056, width=0.33)
    black.text("DAILY AT HALF PAST FIVE", "sans", -0.048, 0.021, width=0.33)
    black.rule(-0.024, -0.15, 0.15, 0.0025)
    for k, words in enumerate(("COD  ·  HAKE  ·  LING", "HERRING BY THE CRAN", "CRAB & LOBSTER IN SEASON")):
        black.text(words, "book", 0.010 + k * 0.034, 0.018, width=0.32)
    black.rule(0.104, -0.15, 0.15, 0.0025)
    black.text("BUYERS TO SIGN AT THE WEIGH OFFICE", "sans", 0.132, 0.014, width=0.33)
    black.text("CASH ON THE DAY", "slab", 0.172, 0.022, width=0.32)
    black.text("NO GUTTING ON MARKET LANE", "sans", 0.215, 0.018, width=0.32)
    black.text("BY ORDER, THE HARBOUR BOARD", "light", 0.246, 0.011)
    return sheet(c, [(black.plate, BLACK), (red.plate, RED)], BUFF, tears=[(-1.2, -1, 0.345), (1, 2.2, 0.60)], wet=0.8, age=0.7, curl=1.3)


def notice_evacuation(c):
    black, red = Ink(c), Ink(c)
    red.box(-0.190, -0.275, 0.190, -0.192)
    paper = Ink(c).text("PUBLIC NOTICE", "heavy", -0.233, 0.046, width=0.35)
    black.text("THE PORT IS CLOSED", "heavy", -0.150, 0.040, width=0.36)
    for k, words in enumerate(("All persons not engaged in the defence of", "the harbour are to leave by the freight gate", "before dark. Carry papers, water and warm",
                               "clothing. Leave boats, carts and livestock.", "", "The bridge at Smokehouse Row is not safe.", "Shelter from shellfire in the cold store.")):
        if words:
            black.text(words, "typed", -0.092 + k * 0.026, 0.0105, x=-0.178, width=0.36, anchor="l")
    red.rule(0.104, -0.178, 0.178, 0.003)
    black.text("DO NOT RETURN", "slab", 0.142, 0.034, width=0.35)
    black.text("UNTIL THE SIREN SOUNDS THE ALL CLEAR", "sans", 0.180, 0.016, width=0.355)
    black.text("BREAKWATER HARBOUR BOARD", "sans", 0.246, 0.014)
    red.disc(0.135, 0.222, 0.028, 0.0025).disc(0.135, 0.222, 0.021, 0.0012)
    return sheet(c, [(np.clip(red.plate - paper.plate, 0, 1), RED), (black.plate, BLACK)], WHITE, age=0.25, wet=0.35, curl=0.8,
                 tape=[(-0.186, -0.272, -0.8), (0.186, -0.272, 0.8), (-0.186, 0.272, 0.8)], folds=[("h", 0.0), ("v", 0.0)])


def notice_crew(c):
    pen = Ink(c)
    pen.text("DECKHAND", "marker", -0.098, 0.034, width=0.23)
    pen.text("WANTED", "marker", -0.048, 0.034, width=0.21)
    pen.text("trawler Morwenna Kay", "marker", 0.006, 0.015, width=0.23)
    pen.text("must swim. no drinkers", "marker", 0.040, 0.013, width=0.22)
    pen.text("ask at the ice plant", "marker", 0.074, 0.013, width=0.20)
    pen.line([(-0.09, 0.090), (0.02, 0.092), (0.09, 0.088)], 0.0022)
    return sheet(c, [(pen.plate, (0.05, 0.055, 0.12))], PINK, tears=[(1, 0.7, 0.155)], age=0.5, wet=0.6, curl=1.2, pins=[(0.0, -0.137)])


def poster_remnants(c):
    """Years of bills pasted over each other and ripped away: only corners and strips are left."""
    out = np.broadcast_to(colour(0.20, 0.18, 0.14), (*c.shape, 3)).copy()
    alpha = np.zeros(c.shape, np.float32)
    height = np.zeros(c.shape, np.float32)
    glue = smooth(-0.5, 1.2, c.fbm(0.3, 0.004, 0.6)) * smooth(0.0, 0.18, 0.46 - np.maximum(np.abs(c.x) * 0.92, np.abs(c.y) * 1.16) + 0.03 * c.fbm(0.2, 0.01))
    out, alpha = over(out, alpha, colour(0.27, 0.245, 0.19), glue * 0.30)
    bills = (
        (-0.24, -0.08, 0.42, 0.56, 0.03, BUFF, (("SMOKED", "slab", -0.19, 0.055), ("HERRING", "slab", -0.10, 0.055), ("FROM THE ROW", "sans", -0.02, 0.03), ("6d", "fat", 0.13, 0.13)), BLACK, 0.10),
        (0.24, -0.02, 0.46, 0.62, -0.02, CREAM, (("SALE", "heavy", -0.20, 0.13), ("OF BOATS", "heavy", -0.06, 0.075), ("& GEAR", "heavy", 0.05, 0.075), ("THE SLIPWAY", "sans", 0.17, 0.04)), BLUE, 0.25),
        (-0.02, 0.10, 0.50, 0.40, 0.05, WHITE, (("CONCERT", "deco", -0.10, 0.065), ("IN AID OF THE LIFEBOAT", "sans", -0.01, 0.028), ("FRIDAY", "slab", 0.09, 0.05)), RED, 0.35),
        (0.02, -0.24, 0.38, 0.30, -0.06, PINK, (("NOTICE", "slab", -0.05, 0.05), ("TO MARINERS", "sans", 0.03, 0.035)), BLACK, 0.45),
    )
    for x, y, w, h, turn, paper, lines, ink, bare in bills:
        plate = Ink(c)
        for words, font, at, tall in lines:
            plate.text(words, font, y + at, tall, x=x, width=w * 0.86)
        middle = tuple(float(v) for v in plate.at(x, y))
        spin = cv2.getRotationMatrix2D(middle, -np.degrees(turn), 1)
        printed = cv2.warpAffine(plate.plate, spin, (c.shape[1], c.shape[0]))
        u = (c.x - x) * np.cos(turn) + (c.y - y) * np.sin(turn)
        v = -(c.x - x) * np.sin(turn) + (c.y - y) * np.cos(turn)
        into = np.minimum(w / 2 - np.abs(u), h / 2 - np.abs(v))
        rip = 0.040 * (c.fbm(0.38, 0.02, 0.9, stretch=(0.8, 1.7)) - bare * 1.5 + 0.75) + 0.0016 * c.fbm(0.012, 0.002, 0.3)
        solid = smooth(-0.0007, 0.0007, np.minimum(into, rip))
        lip = smooth(0.010, 0.002, rip + 0.003 * c.fbm(0.03, 0.002, 0.3)) * solid
        body = np.broadcast_to(colour(*paper), (*c.shape, 3)) * (1 + 0.03 * c.fbm(0.006, 0.0015, 0.0) + 0.07 * c.fbm(0.2, 0.01, 0.8))[..., None]
        body = mix(body, body * colour(*ink) / 0.55, printed * 0.90 * smooth(2.0, 0.9, c.fbm(0.03, 0.0015, 0.3)))
        body = body * mix(np.ones(3, np.float32), colour(0.66, 0.50, 0.33), np.clip(0.4 + 0.3 * c.fbm(0.3, 0.02), 0, 0.9))
        body = mix(body, colour(0.45, 0.42, 0.36), lip * 0.8)
        shade = np.clip(c.blur(np.roll(solid, round(0.003 * c.ppm), 0), 0.003), 0, 1) * (1 - solid)
        out, alpha = over(out, alpha, colour(0.035, 0.030, 0.025), shade * 0.55 * np.maximum(alpha, 0.5))
        out, alpha = over(out, alpha, body, solid)
        ridge = 0.0010 * (1 - np.abs(np.tanh(c.fbm(0.16, 0.012, 0.9) * 1.4)))
        height = np.where(solid > 0.5, height + 0.0010 + ridge * 0.6, height)
    dirt = runs(c, [(x, 1, c.h) for x in c.rng.uniform(-0.45, 0.45, 12)], 1200, 0.5, 0.01)
    out = out * mix(np.ones(3, np.float32), colour(0.40, 0.36, 0.30), dirt * 0.4)
    return finish(c, out, alpha * c.fade(0.01, 0.01, 0.01, 0.01, 0.0), height, 0.88, slope=0.8)


# ---- Enamel signs ------------------------------------------------------------------------------

def enamel(c, ground, plates, screws, radius=0.018):
    """A vitreous enamel plate: chipped to rust at its edges and screws, streaked, sun-bleached."""
    half = (c.w / 2 - 0.022, c.h / 2 - 0.022)
    qx, qy = np.abs(c.x) - half[0] + radius, np.abs(c.y) - half[1] + radius
    d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - radius
    solid = smooth(0.0008, -0.0008, d)
    rgb = np.broadcast_to(colour(*ground), (*c.shape, 3))
    for plate, ink in plates:
        rgb = mix(rgb, colour(*ink), plate)
    chalk = smooth(-1.2, 1.6, c.fbm(0.3, 0.02, 0.8)) * 0.16
    rgb = mix(rgb, colour(0.36, 0.35, 0.32), chalk) * (1 + 0.03 * c.fbm(0.03, 0.003, 0.2))[..., None]
    at_screw = np.full(c.shape, 9.0, np.float32)
    for x, y in screws:
        at_screw = np.minimum(at_screw, np.hypot(c.x - x, c.y - y))
    weak = 1.35 * np.exp(-np.clip(-d, 0, None) / 0.008) + 1.9 * np.exp(-(at_screw / 0.013) ** 2)
    flaw = c.fbm(0.045, 0.002, 0.5)
    chip = smooth(1.45, 1.62, flaw * 0.62 + weak)
    halo = np.clip(c.blur(chip, 0.005) * 1.6, 0, 1)
    rust = mix(colour(0.17, 0.062, 0.022), colour(0.055, 0.022, 0.012), smooth(-0.5, 1.2, c.fbm(0.02, 0.002, 0.3)))
    rgb = mix(rgb, rgb * colour(0.72, 0.42, 0.22), halo * 0.75)
    weep = runs(c, [(x, 1, 0.8 * c.h) for x, _ in screws] + [(x, 0.4, 0.5 * c.h) for x in c.rng.uniform(-half[0], half[0], 6)], 900, 0.4, 0.004)
    rgb = rgb * mix(np.ones(3, np.float32), colour(0.62, 0.36, 0.19), weep * 0.75 * smooth(-half[1], -half[1] + 0.06, c.y))
    rgb = mix(rgb, rust, chip)
    head = smooth(0.0062, 0.0052, at_screw)
    rgb = mix(rgb, colour(0.13, 0.085, 0.060), head)
    height = 0.003 * smooth(0.0, 0.004, -d) - 0.0009 * chip + 0.002 * smooth(0.0066, 0.004, at_screw)
    drop = round(0.005 * c.ppm)
    below = np.zeros_like(solid)
    below[drop:] = solid[:-drop]
    shade = np.clip(c.blur(below, 0.005) * 1.1, 0, 1) * (1 - solid)
    out, alpha = over(np.broadcast_to(colour(0.025, 0.023, 0.020), (*c.shape, 3)), shade * 0.6, rgb, solid)
    rough = 0.34 + 0.12 * chalk / 0.16 + 0.5 * chip
    return finish(c, out, alpha * c.fade(0.003, 0.003, 0.003, 0.003, 0.0), height, np.clip(rough, 0, 0.95), slope=0.9)


ENAMEL_WHITE, ENAMEL_BLACK = (0.42, 0.41, 0.37), (0.030, 0.031, 0.034)


def corners(c, inset=0.045):
    return [(sx * (c.w / 2 - inset), sy * (c.h / 2 - inset)) for sx in (-1, 1) for sy in (-1, 1)]


def sign_deep_water(c):
    black, yellow = Ink(c), Ink(c)
    top, foot, wide = -0.235, 0.035, 0.158
    yellow.shape([(0, top), (wide, foot), (-wide, foot)])
    line = [(0, top), (wide, foot), (-wide, foot), (0, top), (wide, foot)]
    black.line(line, 0.017)
    # A figure going under.
    black.disc(0.012, -0.086, 0.0165)
    black.line([(0.0, -0.058), (-0.034, -0.096), (-0.044, -0.128)], 0.0125)
    black.line([(0.0, -0.058), (0.046, -0.062), (0.066, -0.092)], 0.0125)
    black.line([(0.0, -0.060), (-0.002, -0.026)], 0.021)
    for k in range(2):
        xs = np.linspace(-0.098 - 0.010 * k, 0.098 + 0.010 * k, 50)
        black.line([(x, -0.020 + k * 0.022 + 0.0048 * np.sin(x * 95)) for x in xs], 0.0085)
    black.text("DANGER", "heavy", 0.105, 0.052, width=0.36)
    black.text("DEEP WATER", "heavy", 0.176, 0.040, width=0.36)
    black.text("SWIMMING FORBIDDEN", "sans", 0.226, 0.020, width=0.34)
    return enamel(c, ENAMEL_WHITE, [(yellow.plate, (0.52, 0.315, 0.025)), (black.plate, ENAMEL_BLACK)], corners(c, 0.040))


def sign_hard_hats(c):
    blue, white = Ink(c), Ink(c)
    y = -0.045
    blue.disc(0, y, 0.108)
    white.shape([(-0.052, y - 0.012), (-0.047, y - 0.045), (-0.026, y - 0.066), (0.0, y - 0.072), (0.026, y - 0.066), (0.047, y - 0.045), (0.052, y - 0.012)])
    white.box(-0.068, y - 0.014, 0.068, y - 0.002, radius=0.005)
    white.box(-0.040, y + 0.004, 0.040, y + 0.030)
    white.disc(0, y + 0.030, 0.040)
    white.shape([(-0.074, y + 0.092), (-0.055, y + 0.070), (0.055, y + 0.070), (0.074, y + 0.092)])
    gap = Ink(c).box(-0.007, y - 0.066, 0.007, y - 0.018, radius=0.003).plate
    disc = blue.plate
    top = np.clip(white.plate - gap, 0, 1) * disc
    words = Ink(c)
    words.text("HARD HATS", "heavy", 0.106, 0.036, width=0.27)
    words.text("CRANE WORKING OVERHEAD", "sans", 0.148, 0.0165, width=0.27)
    return enamel(c, ENAMEL_WHITE, [(disc, (0.022, 0.082, 0.235)), (top, ENAMEL_WHITE), (words.plate, (0.022, 0.082, 0.235))], corners(c, 0.038))


def sign_no_mooring(c):
    red, black = Ink(c), Ink(c)
    x, r = -0.205, 0.092
    black.box(x - 0.022, -0.010, x + 0.022, 0.044).box(x - 0.038, -0.030, x + 0.038, -0.006, radius=0.008).box(x - 0.046, 0.040, x + 0.046, 0.052)
    black.line([(x - 0.070, 0.022), (x - 0.02, 0.012), (x + 0.022, 0.022), (x + 0.070, 0.004)], 0.008)
    red.disc(x, 0, r, 0.017)
    red.line([(x - r * 0.64, -r * 0.64), (x + r * 0.64, r * 0.64)], 0.015)
    black.text("NO MOORING", "heavy", -0.050, 0.056, x=0.090, width=0.40)
    black.text("BETWEEN THESE SIGNS", "sans", 0.016, 0.026, x=0.090, width=0.37)
    red.text("ICE PLANT BERTH", "sans", 0.064, 0.026, x=0.090, width=0.33)
    return enamel(c, ENAMEL_WHITE, [(black.plate, ENAMEL_BLACK), (red.plate, (0.30, 0.022, 0.018))], corners(c, 0.036))


# ---- Paint on the ground --------------------------------------------------------------------------

def road_paint(c, plate, ink, keep=0.2):
    """Road paint rubbed off the high stones, cracked, and worn through on the wheel lines."""
    stones = c.fbm(0.016, 0.003, 0.1)
    patches = c.fbm(0.6, 0.02, 0.8)
    crack = np.abs(c.fbm(0.35, 0.006, 0.7))
    left = smooth(-0.75, 0.55, 0.75 * stones + 0.85 * patches + keep) * smooth(0.012, 0.05, crack)
    body = c.warp(plate, 0.0025, 0.08, 0.004)
    dirt = 1 - 0.22 * smooth(-0.5, 1.5, c.fbm(0.25, 0.01, 0.7))
    return finish(c, colour(*ink) * dirt[..., None], body * left * 0.80 * c.fade(0.02, 0.02, 0.02, 0.02, 0.0), rough=0.72)


def marking_double_yellow(c):
    plate = Ink(c).box(-0.125, -1.95, -0.05, 1.95).box(0.05, -1.95, 0.125, 1.95).plate
    ends = smooth(0.0, 0.35, 1.97 - np.abs(c.y) + 0.10 * c.fbm(0.3, 0.02))
    return road_paint(c, plate * ends, (0.255, 0.150, 0.020), 0.0)


def marking_no_parking(c):
    ink = Ink(c)
    ink.text("KEEP", "heavy", -0.36, 0.52, x=0, width=1.7)
    ink.text("CLEAR", "heavy", 0.34, 0.52, x=0, width=2.0)
    return road_paint(c, ink.plate, (0.30, 0.29, 0.26), 0.05)


PRINTS = {
    "ghost_sign_chandler": ghost_chandler, "ghost_sign_cold_store": ghost_cold_store, "ghost_sign_anchor": ghost_anchor,
    "stencil_bay_4": stencil_bay, "stencil_no_lights": stencil_no_lights, "stencil_keep_clear": stencil_keep_clear,
    "stencil_shed_2": stencil_shed,
    "poster_dance": poster_dance, "poster_regatta": poster_regatta, "poster_remnants": poster_remnants,
    "notice_tides": notice_tides, "notice_auction": notice_auction, "notice_evacuation": notice_evacuation,
    "notice_crew": notice_crew,
    "sign_deep_water": sign_deep_water, "sign_hard_hats": sign_hard_hats, "sign_no_mooring": sign_no_mooring,
    "marking_double_yellow": marking_double_yellow, "marking_keep_clear": marking_no_parking,
}
