"""What is printed and painted on Playland's food carts and street furniture (street.py, street_b.py):
panels, menus, signs, and the park map, all drawn here with Pillow. Every name is this park's own.
Look at them without Blender:

    python3 tools/park_props/street_prints.py OUT_FOLDER
"""

from __future__ import annotations

import math
import random
import sys
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lived_in import prints as harbour  # noqa: E402

FONTS = Path(__file__).resolve().parents[2] / "godot/assets/fonts"
OURS = {"sans": "BarlowCondensed-Bold", "heavy": "BarlowCondensed-ExtraBold", "light": "BarlowCondensed-Medium", "book": "Barlow-SemiBold"}
RED, YELLOW, BLUE, TEAL, PINK = (222, 44, 42), (250, 190, 48), (42, 122, 226), (24, 180, 164), (248, 108, 162)
ORANGE, PURPLE, GREEN, CREAM, WHITE = (248, 140, 48), (140, 80, 208), (84, 178, 74), (252, 238, 208), (250, 249, 244)
NAVY, INK, GOLD, BROWN = (24, 40, 88), (32, 30, 38), (232, 184, 92), (150, 82, 40)
MINT, BLUSH, SKY, LAKE = (176, 230, 210), (255, 196, 212), (164, 218, 246), (92, 186, 226)


@lru_cache
def font(key, size):
    if key in OURS:
        return ImageFont.truetype(str(FONTS / f"{OURS[key]}.ttf"), size)
    return harbour.font(key, size)


def blank(w, h, fill=(0, 0, 0, 0)):
    return Image.new("RGBA", (int(w), int(h)), fill if len(fill) == 4 else (*fill, 255))


def text(image, at, words, key, tall, fill, wide=None, angle=0, edge=None, edge_by=0.0, drop=None, drop_by=0.07, anchor="m"):
    """Capitals `tall` pixels high centred on `at` (or starting there: anchor "l"; ending: "r"), no wider
    than `wide`, with an outline and a drop shadow."""
    size = int(tall / 0.7)
    face = font(key, size)
    x0, y0, x1, y1 = face.getbbox(words)
    line, off = int(tall * edge_by), int(tall * drop_by) if drop else 0
    pad = line + off + 4
    tile = blank(x1 - x0 + 2 * pad, y1 - y0 + 2 * pad)
    pen, spot = ImageDraw.Draw(tile), (pad - x0, pad - y0)
    if drop:
        pen.text((spot[0] + off, spot[1] + off), words, (*drop, 255), face, stroke_width=line, stroke_fill=(*drop, 255))
    if edge:
        pen.text(spot, words, (*edge, 255), face, stroke_width=line, stroke_fill=(*edge, 255))
    pen.text(spot, words, (*fill, 255), face)
    if wide and tile.width - 2 * pad > wide:
        tile = tile.resize((int(wide + 2 * pad * wide / (x1 - x0)), tile.height), Image.LANCZOS)
    width = tile.width
    if angle:
        tile = tile.rotate(angle, expand=True, resample=Image.BICUBIC)
    x = {"m": at[0] - tile.width / 2, "l": at[0] - pad, "r": at[0] - tile.width + pad}[anchor]
    image.alpha_composite(tile, (max(0, int(x)), max(0, int(at[1] - tile.height / 2))))
    return width - 2 * pad


def curved(image, centre, r, words, key, tall, fill, middle=90.0, spread=1.06, **more):
    """Letters round a circle, the text's middle at `middle` degrees; feet inwards over the top, outwards under it."""
    face, over = font(key, int(tall / 0.7)), math.sin(math.radians(middle)) >= 0
    widths = [face.getlength(c) * spread for c in words]
    turn = sum(widths) / r / 2 * (1 if over else -1)
    for c, w in zip(words, widths):
        half = w / r / 2 * (1 if over else -1)
        a = math.radians(middle) + turn - half
        turn -= 2 * half
        if c != " ":
            text(image, (centre[0] + r * math.cos(a), centre[1] - r * math.sin(a)), c, key, tall, fill, angle=math.degrees(a) + (-90 if over else 90), **more)


def rays(image, centre, n, colour, turn=0.0, reach=4000):
    pen = ImageDraw.Draw(image)
    for k in range(n):
        a, b = (2 * math.pi * (k + t) / n + turn for t in (0, 0.5))
        pen.polygon([centre, *((centre[0] + reach * math.cos(q), centre[1] + reach * math.sin(q)) for q in (a, b))], fill=(*colour, 255))


def star(pen, at, r, fill, points=5, inner=0.45, turn=-90, **more):
    pen.polygon([(at[0] + (r if k % 2 == 0 else r * inner) * math.cos(math.radians(turn) + math.pi * k / points),
                  at[1] + (r if k % 2 == 0 else r * inner) * math.sin(math.radians(turn) + math.pi * k / points)) for k in range(2 * points)], fill=fill, **more)


def stamp(image, tile, at, angle=0, scale=1.0):
    """Sets a drawn tile down centred on `at`."""
    if scale != 1:
        tile = tile.resize((max(1, int(tile.width * scale)), max(1, int(tile.height * scale))), Image.LANCZOS)
    if angle:
        tile = tile.rotate(angle, expand=True, resample=Image.BICUBIC)
    x, y = int(at[0] - tile.width / 2), int(at[1] - tile.height / 2)
    left, top = max(0, -x), max(0, -y)
    if left < tile.width and top < tile.height:
        image.alpha_composite(tile.crop((left, top, tile.width, tile.height)), (x + left, y + top))


def frame(image, inset, width, colour, radius=0):
    ImageDraw.Draw(image).rounded_rectangle((inset, inset, image.width - inset, image.height - inset), radius, outline=(*colour, 255), width=width)


# Small pictures, drawn big and set down small ------------------------------------------------------------
def capsule(pen, box, fill, line=None, width=0):
    pen.rounded_rectangle(box, (box[3] - box[1]) / 2, fill=fill, outline=line, width=width)


@lru_cache
def hot_dog(face=False, line=INK):
    """800 x 400: a frank in its bun, mustard on top, with a grin if asked."""
    t = blank(800, 400)
    p = ImageDraw.Draw(t)
    capsule(p, (70, 90, 730, 300), (*GOLD, 255), (*line, 255), 12)
    capsule(p, (14, 130, 786, 250), (206, 74, 44, 255), (*line, 255), 12)
    p.arc((60, 140, 740, 240), 200, 260, fill=(240, 130, 90, 255), width=12)
    wave = [(70 + k * 6, 178 + 26 * math.sin(k * 0.34)) for k in range(111)]
    p.line(wave, fill=(*line, 255), width=34, joint="curve")
    p.line(wave, fill=(*YELLOW, 255), width=20, joint="curve")
    p.rounded_rectangle((64, 222, 736, 350), 64, fill=(244, 200, 116, 255), outline=(*line, 255), width=12)
    p.arc((90, 236, 700, 340), 100, 170, fill=(252, 226, 164, 255), width=12)
    if face:
        for x in (330, 470):
            p.ellipse((x - 26, 236, x + 26, 292), fill=(*WHITE, 255), outline=(*line, 255), width=6)
            p.ellipse((x - 8, 252, x + 14, 284), fill=(*line, 255))
        p.chord((350, 270, 450, 338), 0, 180, fill=(150, 30, 40, 255), outline=(*line, 255), width=6)
    return t


@lru_cache
def cone(scoops=(BLUSH, MINT, CREAM), line=INK):
    """400 x 800: an ice cream with its scoops stacked, a cherry, and a drip."""
    t = blank(400, 800)
    p = ImageDraw.Draw(t)
    p.polygon([(92, 400), (308, 400), (200, 780)], fill=(230, 160, 84, 255), outline=(*line, 255), width=12)
    for k in range(-6, 12):
        for s in (1, -1):
            a = (92 + k * 40, 400)
            for q in range(0, 380, 4):
                x = a[0] + s * q * 0.45
                y = 400 + q
                if 100 + (y - 400) * 0.285 + 8 < x < 300 - (y - 400) * 0.285 - 8:
                    p.ellipse((x - 3, y - 3, x + 3, y + 3), fill=(176, 104, 46, 255))
    n = len(scoops)
    for k, colour in enumerate(scoops):
        y, r = 340 - k * 98, 124 - k * 18
        p.ellipse((200 - r, y - r, 200 + r, y + r), fill=(*colour, 255), outline=(*line, 255), width=12)
        if k == 0:
            for x, d in ((110, 40), (160, 66), (222, 36), (280, 58)):
                capsule_down = (x - 24, y + 60, x + 24, y + 80 + d)
                p.rounded_rectangle(capsule_down, 24, fill=(*colour, 255))
        p.arc((200 - r + 26, y - r + 26, 200 + r - 26, y + r - 26), 190, 250, fill=(*WHITE, 255), width=14)
    top = 340 - (n - 1) * 98 - (124 - (n - 1) * 18)
    p.ellipse((172, top - 40, 228, top + 16), fill=(*RED, 255), outline=(*line, 255), width=10)
    return t


@lru_cache
def pop_box(line=INK):
    """400 x 560: a striped box of popcorn."""
    t, rng = blank(400, 560), random.Random(4)
    p = ImageDraw.Draw(t)
    for _ in range(46):
        x, y, r = rng.uniform(70, 330), rng.uniform(60, 190), rng.uniform(24, 38)
        if y < 90 and abs(x - 200) > 90:
            continue
        p.ellipse((x - r, y - r, x + r, y + r), fill=(*(CREAM if rng.random() < 0.6 else (255, 224, 140)), 255), outline=(170, 120, 50, 255), width=5)
    for k in range(6):
        a, b = 50 + k * 50, 100 + k * 50
        low = lambda x: 200 + (x - 200) * 0.74  # noqa: E731
        p.polygon([(a, 180), (b, 180), (low(b), 540), (low(a), 540)], fill=(*(RED if k % 2 == 0 else WHITE), 255))
    p.polygon([(50, 180), (350, 180), (311, 540), (89, 540)], outline=(*line, 255), width=10)
    p.ellipse((120, 280, 280, 430), fill=(*YELLOW, 255), outline=(*line, 255), width=8)
    text(t, (200, 355), "POP!", "slab", 48, RED, wide=126)
    return t


@lru_cache
def soda(colour=TEAL, line=INK):
    """400 x 620: a paper cup with a lid and a bent straw."""
    t = blank(400, 620)
    p = ImageDraw.Draw(t)
    p.line([(210, 190), (236, 60), (320, 34)], fill=(*line, 255), width=34, joint="curve")
    p.line([(210, 190), (236, 60), (316, 36)], fill=(*RED, 255), width=18, joint="curve")
    p.polygon([(84, 200), (316, 200), (286, 596), (114, 596)], fill=(*colour, 255), outline=(*line, 255), width=12)
    p.rounded_rectangle((64, 160, 336, 212), 20, fill=(*WHITE, 255), outline=(*line, 255), width=12)
    star(p, (200, 390), 104, (*YELLOW, 255), 9, 0.68, outline=(*line, 255), width=6)
    text(t, (200, 390), "FIZZ", "slab", 46, RED, wide=120)
    return t


def bulbs(image, inset, gap, r, lit=(255, 236, 160)):
    """Painted bulbs round the edge."""
    p, w, h = ImageDraw.Draw(image), image.width - 2 * inset, image.height - 2 * inset
    nx, ny = max(1, round(w / gap)), max(1, round(h / gap))
    spots = [(inset + w * k / nx, y) for k in range(nx + 1) for y in (inset, inset + h)] + [(x, inset + h * k / ny) for k in range(1, ny) for x in (inset, inset + w)]
    for x, y in spots:
        p.ellipse((x - r, y - r, x + r, y + r), fill=(*lit, 255), outline=(150, 96, 30, 255), width=max(1, r // 5))


def logo(size=600, ground=PURPLE):
    """The park's badge: a coaster hill over its name."""
    t = blank(600, 600)
    p = ImageDraw.Draw(t)
    p.ellipse((6, 6, 594, 594), fill=(*YELLOW, 255))
    p.ellipse((30, 30, 570, 570), fill=(*ground, 255))
    face = blank(600, 600)
    rays(face, (300, 330), 18, tuple(min(255, int(c * 1.22 + 14)) for c in ground))
    mask = Image.new("L", (600, 600), 0)
    ImageDraw.Draw(mask).ellipse((30, 30, 570, 570), fill=255)
    t.paste(Image.alpha_composite(blank(600, 600, ground), face), (0, 0), mask)
    p = ImageDraw.Draw(t)
    hill = lambda x: 236 - 104 * math.sin((x - 80) / 440 * math.pi * 2.0) * (1.15 if x < 300 else 0.75)  # noqa: E731
    for x in range(96, 520, 34):
        p.line((x, hill(x), x, 300), fill=(*WHITE, 255), width=6)
    for off, colour, w in ((0, RED, 18), (16, WHITE, 6)):
        p.line([(x, hill(x) + off) for x in range(70, 532, 6)], fill=(*colour, 255), width=w, joint="curve")
    for k, x in enumerate((180, 216, 252)):
        slope = math.degrees(math.atan2(hill(x) - hill(x + 4), 4))
        car = blank(60, 60)
        ImageDraw.Draw(car).rounded_rectangle((12, 16, 48, 40), 8, fill=(*(YELLOW, TEAL, PINK)[k], 255), outline=(*INK, 255), width=4)
        stamp(t, car, (x, hill(x) - 14), slope)
    text(t, (300, 384), "PLAYLAND", "slab", 92, WHITE, wide=500, edge=NAVY, edge_by=0.14, drop=NAVY, drop_by=0.08)
    curved(t, (300, 300), 222, "HOLD ON TO YOUR HAT", "sans", 34, YELLOW, middle=-90)
    return t.resize((size, size), Image.LANCZOS)


# The food ----------------------------------------------------------------------------------------------------
def top_dog_front():
    im = blank(1800, 660, RED)
    rays(im, (900, 420), 28, (236, 74, 44))
    p = ImageDraw.Draw(im)
    p.rectangle((0, 560, 1800, 660), fill=(*YELLOW, 255))
    for k in range(37):
        if k % 2:
            p.rectangle((k * 50 - 50, 560, k * 50, 660), fill=(*CREAM, 255))
    p.rectangle((0, 548, 1800, 566), fill=(*NAVY, 255))
    text(im, (640, 210), "TOP DOG", "slab", 210, CREAM, wide=1040, angle=3, edge=NAVY, edge_by=0.1, drop=NAVY, drop_by=0.09)
    stamp(im, hot_dog(True), (1490, 250), 14, 0.74)
    text(im, (640, 440), "FOOT-LONG FRANKS  ·  GRILLED WHILE YOU SCREAM", "heavy", 58, YELLOW, wide=1130)
    return im


def top_dog_side():
    im = blank(800, 660, CREAM)
    p = ImageDraw.Draw(im)
    for k in range(0, 8, 2):
        p.rectangle((k * 100, 0, k * 100 + 100, 660), fill=(*RED, 255))
    p.ellipse((130, 60, 670, 600), fill=(*NAVY, 255))
    p.ellipse((154, 84, 646, 576), fill=(*YELLOW, 255))
    stamp(im, hot_dog(True), (400, 330), -12, 0.52)
    curved(im, (400, 330), 190, "TOP DOG", "slab", 62, RED, middle=90)
    curved(im, (400, 330), 196, "BEST IN SHOW 1962", "heavy", 44, NAVY, middle=-90)
    return im


def price_list(rows, title, ground, ink, accent, size=(520, 640), note=""):
    im = blank(*size, ground)
    w, h = size
    frame(im, 14, 6, accent, 18)
    text(im, (w / 2, 78), title, "slab", 58, accent, wide=w - 90)
    step = (h - 190) / len(rows)
    p = ImageDraw.Draw(im)
    for k, (name, price) in enumerate(rows):
        y = 164 + step * (k + 0.2)
        got = text(im, (46, y), name, "sans", 40, ink, wide=w - 210, anchor="l")
        text(im, (w - 46, y), price, "heavy", 40, accent, anchor="r")
        for x in range(int(60 + got), int(w - 60 - font('heavy', 57).getlength(price)), 16):
            p.ellipse((x, y + 10, x + 5, y + 15), fill=(*ink, 255))
    if note:
        text(im, (w / 2, h - 52), note, "hand2", 32, accent, wide=w - 80)
    return im


def popcorn_front():
    im = blank(1500, 720, RED)
    p = ImageDraw.Draw(im)
    rays(im, (750, 400), 32, (198, 30, 34))
    for inset, w in ((26, 14), (54, 5)):
        frame(im, inset, w, GOLD, 60)
    for sx in (0, 1):  # scrolls in the corners
        for sy in (0, 1):
            tile = blank(260, 200)
            q = ImageDraw.Draw(tile)
            q.arc((20, 20, 180, 180), 90, 400, fill=(*GOLD, 255), width=12)
            q.arc((60, 60, 140, 140), 0, 280, fill=(*GOLD, 255), width=9)
            q.arc((120, 10, 300, 100), 60, 190, fill=(*GOLD, 255), width=10)
            tile = tile.transpose(Image.FLIP_LEFT_RIGHT) if sx else tile
            tile = tile.transpose(Image.FLIP_TOP_BOTTOM) if sy else tile
            stamp(im, tile, (200 + sx * 1100, 165 + sy * 390))
    text(im, (750, 200), "KERNEL CRUNCH'S", "deco", 88, CREAM, wide=720)
    text(im, (750, 370), "POPCORN", "slab", 190, YELLOW, wide=1130, edge=NAVY, edge_by=0.08, drop=NAVY)
    text(im, (750, 550), "HOT  ·  BUTTERED  ·  LOUD", "heavy", 66, CREAM, wide=780)
    star(p, (330, 550), 34, (*GOLD, 255))
    star(p, (1170, 550), 34, (*GOLD, 255))
    return im


def popcorn_sign():
    im = blank(1400, 300, NAVY)
    bulbs(im, 30, 64, 13)
    text(im, (700, 150), "POPCORN", "deco", 150, YELLOW, wide=1160)
    return im


def popped():
    """Popcorn, packed."""
    im, rng = blank(1100, 700, (206, 142, 50)), random.Random(6)
    p = ImageDraw.Draw(im)
    for k in range(3600):
        x, y, tone = rng.uniform(-10, 1110), rng.uniform(-10, 710), rng.uniform(0.82, 1.0) * (0.72 + 0.28 * k / 3600)
        base = rng.choice(((255, 246, 216), (255, 238, 190), (252, 220, 140), (255, 250, 232)))
        for _ in range(4):
            a, b, r = x + rng.uniform(-9, 9), y + rng.uniform(-9, 9), rng.uniform(6, 10)
            p.ellipse((a - r, b - r + 2, a + r, b + r + 3), fill=(176, 116, 44, 255))
            p.ellipse((a - r, b - r, a + r, b + r), fill=tuple(int(c * tone) for c in base) + (255,))
        if rng.random() < 0.35:
            p.ellipse((x - 4, y - 3, x + 4, y + 3), fill=(196, 126, 40, 255))
    return im


def stripes(a=RED, b=WHITE, n=8, size=(512, 256), badge="POP!", ring=False):
    im = blank(*size, b)
    p, w = ImageDraw.Draw(im), size[0] / n
    for k in range(0, n, 2):
        p.rectangle((k * w, 0, k * w + w, size[1]), fill=(*a, 255))
    if badge:
        r = size[1] * 0.3
        for x in (size[0] / 4, size[0] * 3 / 4):
            p.ellipse((x - r, size[1] / 2 - r, x + r, size[1] / 2 + r), fill=(*YELLOW, 255), outline=(*INK, 255), width=4)
            text(im, (x, size[1] / 2), badge, "slab", r * 0.6, a, wide=1.6 * r)
    if ring:  # one badge in the middle
        x, y = size[0] / 2, size[1] * 0.48
        p.ellipse((x - 120, y - 120, x + 120, y + 120), fill=(*YELLOW, 255), outline=(*INK, 255), width=8)
        text(im, (x, y), "POP!", "slab", 76, a, wide=196)
    return im


def big_drip_front():
    im = blank(1800, 720, BLUSH)
    p = ImageDraw.Draw(im)
    for k in range(0, 37):
        if k % 2:
            p.rectangle((k * 50, 0, k * 50 + 50, 720), fill=(255, 212, 224, 255))
    rng, x = random.Random(11), 0
    while x < 1800:  # vanilla running down from the top
        w = rng.choice((64, 84, 110))
        d = rng.uniform(60, 190) if not 500 < x < 1300 else rng.uniform(40, 80)
        p.rounded_rectangle((x - 4, -60, x + w + 4, d), w / 2, fill=(*CREAM, 255))
        x += w
    p.rectangle((0, 0, 1800, 40), fill=(*CREAM, 255))
    text(im, (900, 290), "BIG DRIP", "slab", 220, WHITE, wide=1080, angle=-2, edge=(206, 52, 112), edge_by=0.11, drop=(20, 130, 120), drop_by=0.09)
    p.rounded_rectangle((420, 470, 1380, 590), 60, fill=(20, 150, 138, 255))
    text(im, (900, 530), "ICES, FLOATS & BRAIN FREEZE", "heavy", 66, CREAM, wide=860)
    stamp(im, cone((MINT, BLUSH, CREAM)), (210, 420), 12, 0.74)
    stamp(im, cone(((178, 120, 220), (255, 214, 96))), (1590, 440), -12, 0.74)
    return im


def big_drip_side():
    im = blank(760, 720, MINT)
    p, rng = ImageDraw.Draw(im), random.Random(5)
    for _ in range(150):  # sprinkles
        x, y, a, c = rng.uniform(0, 760), rng.uniform(0, 720), rng.uniform(0, math.pi), rng.choice((PINK, YELLOW, WHITE, PURPLE, ORANGE, BLUE))
        p.line((x, y, x + 24 * math.cos(a), y + 24 * math.sin(a)), fill=(*c, 255), width=9)
    p.ellipse((120, 100, 640, 620), fill=(*WHITE, 255), outline=(206, 52, 112, 255), width=16)
    stamp(im, cone(), (380, 350), 0, 0.56)
    return im


def fizz_wrap():
    """Round a paper cup, twice."""
    im = blank(1024, 420, TEAL)
    p = ImageDraw.Draw(im)
    rays(im, (512, 210), 40, (44, 200, 182))
    for x in (256, 768):
        star(p, (x, 200), 176, (*YELLOW, 255), 11, 0.72)
        text(im, (x, 190), "FIZZBANG", "slab", 64, RED, wide=290, angle=6, edge=WHITE, edge_by=0.12)
        text(im, (x, 258), "GOES OFF IN YOUR NOSE", "heavy", 24, NAVY, wide=210)
    p.rectangle((0, 384, 1024, 420), fill=(*RED, 255))
    return im


def liner():
    im = blank(800, 560, WHITE)
    p = ImageDraw.Draw(im)
    for i in range(16):
        for j in range(12):
            if (i + j) % 2:
                p.rectangle((i * 50, j * 50, i * 50 + 50, j * 50 + 50), fill=(*RED, 255))
    p.ellipse((80, 60, 330, 230), fill=(*CREAM, 255), outline=(*RED, 255), width=10)
    text(im, (205, 145), "TOP DOG", "slab", 42, RED, wide=190)
    return im


def menu():
    """The big wall menu, 0.9 x 1.2 m."""
    im = blank(1080, 1440, (30, 42, 66))
    p = ImageDraw.Draw(im)
    p.rectangle((0, 0, 1080, 250), fill=(*RED, 255))
    head = blank(1080, 250)
    rays(head, (540, 260), 30, (240, 84, 48))
    im.alpha_composite(head)
    for k in range(18):
        p.pieslice((k * 60, 220, k * 60 + 60, 280), 0, 180, fill=(*(CREAM if k % 2 else RED), 255))
    text(im, (400, 126), "TOP DOG", "slab", 124, CREAM, wide=640, edge=NAVY, edge_by=0.1, drop=NAVY)
    stamp(im, hot_dog(True), (900, 122), 10, 0.4)

    def part(x, y, wide, title, rows, colour):
        text(im, (x, y), title, "slab", 46, colour, anchor="l", wide=wide)
        for k, (name, price, about) in enumerate(rows):
            at = y + 74 + k * 88
            text(im, (x, at), name, "heavy", 37, WHITE, anchor="l", wide=wide - 130)
            text(im, (x + wide, at), price, "heavy", 39, YELLOW, anchor="r")
            text(im, (x, at + 39), about, "light", 23, (176, 196, 220), anchor="l", wide=wide - 60)

    part(56, 350, 560, "FRANKS", (("THE LITTLE DIPPER", "4.50", "one frank, one bun, no regrets"), ("THE BIG DIPPER", "6.50", "a foot long, onions both sides"),
                                  ("CHILLI COASTER", "7.50", "beef chilli, cheese, a signed waiver"), ("LOOP THE LOOP", "8.00", "two franks, one very long bun"),
                                  ("THE VEGGIE WHIP", "6.00", "carrot frank, slaw, smoked mayo")), ORANGE)
    part(56, 896, 560, "ON THE SIDE", (("CRINKLE FRIES", "3.50", "salt or vinegar or both"), ("CHEESE FRIES", "4.75", "it is mostly cheese"), ("ONION RINGS", "4.00", "five, stacked like the ring toss")), TEAL)
    part(690, 896, 334, "TO DRINK", (("FIZZBANG", "2.75", "cherry, lime or blue"), ("LEMONADE", "3.00", "squeezed out front"), ("COFFEE", "2.50", "for the grown-ups")), PINK)
    p.rounded_rectangle((690, 326, 1024, 836), 26, fill=(*YELLOW, 255))
    text(im, (857, 380), "RIDER'S LUNCH", "slab", 40, RED, wide=290)
    stamp(im, hot_dog(), (815, 500), 8, 0.27)
    stamp(im, soda(), (945, 560), -6, 0.36)
    stamp(im, pop_box(), (790, 636), 6, 0.28)
    text(im, (930, 725), "9.99", "slab", 74, NAVY, wide=170)
    text(im, (857, 800), "FRANK + FRIES + FIZZBANG", "heavy", 28, NAVY, wide=300)
    p.rectangle((0, 1290, 1080, 1440), fill=(*TEAL, 255))
    text(im, (540, 1344), "PLEASE EAT AFTER THE COMET, NOT BEFORE", "heavy", 48, WHITE, wide=980)
    text(im, (540, 1402), "Allergies? Tell the person in the paper hat.", "book", 26, CREAM, wide=720)
    return im


def fizz_machine():
    """The drinks machine's lit front, 0.66 x 1.45 m."""
    im = blank(900, 1900, TEAL)
    rays(im, (430, 860), 26, (54, 208, 190))
    p, rng = ImageDraw.Draw(im), random.Random(8)
    for _ in range(130):  # bubbles
        x, y = rng.uniform(0, 900), rng.uniform(380, 1900)
        r = rng.uniform(5, 26)
        p.ellipse((x - r, y - r, x + r, y + r), outline=(200, 250, 240, 255), width=5)
    star(p, (450, 880), 430, (*YELLOW, 255), 13, 0.74)
    star(p, (450, 880), 370, (*ORANGE, 255), 13, 0.74)
    can = blank(420, 760)
    q = ImageDraw.Draw(can)
    q.rounded_rectangle((20, 40, 400, 720), 60, fill=(*RED, 255), outline=(*INK, 255), width=14)
    q.rectangle((70, 90, 110, 670), fill=(244, 110, 96, 255))
    q.rounded_rectangle((50, 20, 370, 66), 22, fill=(206, 212, 218, 255), outline=(*INK, 255), width=10)
    q.rounded_rectangle((50, 694, 370, 740), 22, fill=(206, 212, 218, 255), outline=(*INK, 255), width=10)
    q.ellipse((170, 26, 260, 54), fill=(120, 126, 136, 255))
    star(q, (210, 380), 176, (*WHITE, 255), 11, 0.7)
    text(can, (210, 360), "FIZZ", "slab", 72, RED, wide=220)
    text(can, (210, 442), "BANG", "slab", 58, NAVY, wide=190)
    stamp(im, can, (450, 900), 12)
    text(im, (450, 210), "FIZZBANG", "slab", 170, WHITE, wide=800, angle=5, edge=RED, edge_by=0.15, drop=NAVY, drop_by=0.1)
    text(im, (450, 1500), "ICE COLD", "slab", 120, WHITE, wide=640, edge=NAVY, edge_by=0.1)
    text(im, (450, 1650), "GOES OFF IN YOUR NOSE", "heavy", 66, NAVY, wide=690)
    p.rounded_rectangle((190, 1720, 710, 1830), 54, fill=(*RED, 255))
    text(im, (450, 1776), "ANY CAN 2.75", "heavy", 62, WHITE, wide=440)
    return im


def fizz_side():
    im = blank(760, 1600, RED)
    p = ImageDraw.Draw(im)
    p.polygon([(0, 1180), (760, 760), (760, 1060), (0, 1480)], fill=(*YELLOW, 255))
    p.polygon([(0, 1500), (760, 1080), (760, 1180), (0, 1600)], fill=(*TEAL, 255))
    text(im, (380, 560), "FIZZBANG", "slab", 150, WHITE, wide=1000, angle=90, edge=NAVY, edge_by=0.08)
    return im


# The street ---------------------------------------------------------------------------------------------------
ARMS = (("COMET", RED, YELLOW), ("FLUME ROCK", BLUE, WHITE), ("CAROUSEL", PINK, WHITE), ("ARCADE", PURPLE, YELLOW), ("MIDWAY", ORANGE, NAVY), ("EXIT", GREEN, WHITE))


def arm(words, ground, ink):
    im = blank(900, 200, ground)
    p = ImageDraw.Draw(im)
    p.rectangle((0, 12, 900, 22), fill=(*ink, 255))
    p.rectangle((0, 178, 900, 188), fill=(*ink, 255))
    text(im, (450, 100), words, "slab", 96, ink, wide=620)
    return im


def banner(ground, spot, words):
    im = blank(420, 1050, ground)
    p = ImageDraw.Draw(im)
    for k in range(12):
        p.polygon([(k * 70 - 420, 1050), (k * 70 - 385, 1050), (k * 70 + 35, 630), (k * 70, 630)], fill=(*spot, 255))
    p.rectangle((0, 610, 420, 640), fill=(*WHITE, 255))
    stamp(im, logo(380, ground), (210, 236))
    for k, word in enumerate(words):
        text(im, (210, 486 + k * 66), word, "slab", 48, WHITE, wide=350)
    return im


def rail_plate():
    im = blank(900, 405, YELLOW)
    p = ImageDraw.Draw(im)
    for k in range(-6, 24):
        p.polygon([(k * 60, 405), (k * 60 + 30, 405), (k * 60 + 60, 335), (k * 60 + 30, 335)], fill=(*NAVY, 255))
    text(im, (450, 120), "NEARLY THERE!", "slab", 96, RED, wide=780)
    text(im, (450, 250), "(YOU ARE NOT NEARLY THERE)", "heavy", 50, NAVY, wide=740)
    return im


def bin_front(ground):
    im = blank(600, 700, ground)
    stamp(im, logo(470, PURPLE), (300, 250))
    text(im, (300, 548), "FEED ME", "slab", 96, WHITE, wide=540)
    text(im, (300, 648), "NOT YOUR BROTHER", "heavy", 50, YELLOW, wide=520)
    return im


def tickets_sign():
    im = blank(1300, 330, NAVY)
    bulbs(im, 30, 62, 13)
    text(im, (650, 165), "TICKETS", "slab", 150, YELLOW, wide=980, edge=RED, edge_by=0.09)
    return im


def tickets_prices():
    im = price_list((("ALL DAY", "32"), ("UNDER 1.2 M", "24"), ("AFTER FOUR", "18"), ("JUST LOOKING", "9"), ("GRANDPARENTS", "FREE")), "TODAY", CREAM, NAVY, RED, (520, 640), "ask about the rainbow band")
    return im


def booth_belt():
    """Round the foot of the ticket booth: one of its eight sides."""
    im = blank(700, 860, CREAM)
    p = ImageDraw.Draw(im)
    for k in range(0, 6, 2):
        p.rectangle((k * 700 / 6, 0, (k + 1) * 700 / 6, 860), fill=(*RED, 255))
    star(p, (350, 430), 210, (*NAVY, 255))
    star(p, (350, 430), 170, (*YELLOW, 255))
    return im


def plaque():
    im = blank(900, 260, (186, 146, 70))
    frame(im, 16, 6, (92, 62, 24), 20)
    text(im, (450, 90), "FOR GRAN, WHO RODE THE COMET", "sans", 52, (60, 38, 14), wide=800)
    text(im, (450, 170), "214 TIMES AND NEVER ONCE LET GO OF HER BAG", "sans", 40, (60, 38, 14), wide=800)
    return im


def photo_scene():
    """Stand behind it: the hot dog and the human cannonball, 1.5 x 1.85 m. The face holes are at
    PHOTO_HOLES, as shares of the board from its bottom left."""
    w, h = 1500, 1850
    im = blank(w, h, SKY)
    rays(im, (750, 900), 30, (188, 230, 250))
    p = ImageDraw.Draw(im)
    p.ellipse((-200, 1330, 1100, 2300), fill=(120, 200, 92, 255))
    p.ellipse((700, 1380, 1900, 2300), fill=(96, 184, 84, 255))
    for x in range(40, 1500, 60):  # the Comet behind
        y = 760 - 250 * math.sin(x / 1500 * math.pi * 3)
        p.line((x, y, x, 1430), fill=(240, 244, 250, 255), width=9)
    track = [(x, 760 - 250 * math.sin(x / 1500 * math.pi * 3)) for x in range(0, 1501, 8)]
    p.line(track, fill=(*RED, 255), width=30, joint="curve")
    p.rectangle((0, 0, w, 250), fill=(*PURPLE, 255))
    for k in range(25):
        p.pieslice((k * 60, 216, k * 60 + 60, 284), 0, 180, fill=(*(YELLOW if k % 2 else PURPLE), 255))
    text(im, (750, 122), "I SURVIVED PLAYLAND", "slab", 118, WHITE, wide=1380, edge=NAVY, edge_by=0.12, drop=NAVY)
    line = (*INK, 255)
    # The hot dog, standing: bun, frank, mustard, arms, and boots.
    for x in (330, 480):
        p.line((x, 1500, x, 1730), fill=line, width=62)
        p.line((x, 1500, x, 1730), fill=(*WHITE, 255), width=42)
        p.rounded_rectangle((x - 70, 1700, x + 46, 1780), 34, fill=(*RED, 255), outline=line, width=10)
    p.rounded_rectangle((190, 470, 620, 1560), 200, fill=(*GOLD, 255), outline=line, width=14)
    p.rounded_rectangle((268, 380, 542, 1620), 137, fill=(210, 78, 46, 255), outline=line, width=14)
    mustard = [(405 + 66 * math.sin(k * 0.34), 960 + k * 9) for k in range(60)]
    p.line(mustard, fill=line, width=46, joint="curve")
    p.line(mustard, fill=(*YELLOW, 255), width=30, joint="curve")
    for a, b, c in (((210, 1010), (90, 1150), (150, 1290)), ((600, 1010), (730, 920), (700, 780))):
        p.line([a, b, c], fill=line, width=58, joint="curve")
        p.line([a, b, c], fill=(*WHITE, 255), width=38, joint="curve")
        p.ellipse((c[0] - 50, c[1] - 50, c[0] + 50, c[1] + 50), fill=(*WHITE, 255), outline=line, width=10)
    # The human cannonball, coming out of her barrel.
    p.polygon([(860, 1420), (1330, 1330), (1420, 1700), (960, 1790)], fill=(*NAVY, 255), outline=line, width=14)
    p.ellipse((820, 1300, 1370, 1480), fill=(20, 24, 40, 255), outline=(*YELLOW, 255), width=24)
    for x, y in ((980, 1600), (1130, 1575), (1280, 1545)):
        star(p, (x, y), 58, (*YELLOW, 255))
    p.polygon([(930, 1130), (1240, 1130), (1290, 1400), (900, 1420)], fill=(*TEAL, 255), outline=line, width=14)
    star(p, (1085, 1260), 88, (*YELLOW, 255), outline=line, width=8)
    for a, b in (((945, 1160), (800, 960)), ((1225, 1160), (1400, 980))):
        p.line([a, b], fill=line, width=86)
        p.line([a, b], fill=(*TEAL, 255), width=62)
        p.ellipse((b[0] - 52, b[1] - 52, b[0] + 52, b[1] + 52), fill=(*WHITE, 255), outline=line, width=10)
    p.ellipse((900, 700, 1270, 1110), fill=(*RED, 255), outline=line, width=14)
    p.rounded_rectangle((900, 856, 1270, 896), 20, fill=(*WHITE, 255), outline=line, width=8)
    for x, y, r in ((840, 1470, 70), (900, 1530, 90), (1390, 1420, 76), (1330, 1480, 60)):
        p.ellipse((x - r, y - r, x + r, y + r), fill=(*WHITE, 255))
    for (u, v), r in zip(PHOTO_HOLES, (0.082, 0.082)):  # a painted rim round each face
        x, y = u * w, (1 - v) * h
        p.ellipse((x - r * w * 1.3, y - r * w * 1.5, x + r * w * 1.3, y + r * w * 1.5), fill=(*CREAM, 255), outline=line, width=10)
    return im


PHOTO_HOLES = ((0.27, 0.62), (0.723, 0.505))


# The map: the plan's own places, x east and z south in metres --------------------------------------------------
MAP_SIZE = (2400, 1600)


def park_map():
    w, h = MAP_SIZE
    im = blank(w, h, (142, 206, 112))
    p, rng = ImageDraw.Draw(im), random.Random(21)
    at = lambda x, z: (780 + (x + 44) * 17.2, 240 + (z + 46) * 14.7)  # noqa: E731
    for _ in range(420):  # mown grass
        x, y = rng.uniform(0, w), rng.uniform(200, h)
        p.arc((x, y, x + 26, y + 16), 200, 340, fill=(120, 188, 92, 255), width=4)
    # The lake along the north shore.
    shore = [(700, 200)] + [(x, 372 + 34 * math.sin(x / 130) + 20 * math.sin(x / 57)) for x in range(700, 2401, 20)] + [(2400, 200)]
    p.polygon(shore, fill=(*LAKE, 255))
    p.line(shore[1:-1], fill=(252, 236, 186, 255), width=20, joint="curve")
    for _ in range(60):
        x, y = rng.uniform(740, 2360), rng.uniform(226, 330)
        p.arc((x, y, x + 34, y + 18), 190, 350, fill=(210, 242, 252, 255), width=4)

    def walk(points, width):
        line = [at(*q) for q in points]
        fine = [tuple(c) for c in _smooth(line)]
        for grow, colour in ((12, (214, 176, 116)), (0, (252, 232, 190))):
            r = (width + grow) / 2
            for x, y in fine:
                p.ellipse((x - r, y - r, x + r, y + r), fill=(*colour, 255))

    def walks(grow, colour):
        for points, width in WALKS:
            r = (width * 14 + grow) / 2
            for x, y in _smooth([at(*q) for q in points]):
                p.ellipse((x - r, y - r * 0.86, x + r, y + r * 0.86), fill=(*colour, 255))

    walks(16, (208, 166, 104))
    walks(0, (253, 234, 194))
    line = (*INK, 255)

    def tree(x, z, s=1.0):
        a, b = at(x, z)
        p.rectangle((a - 4 * s, b, a + 4 * s, b + 22 * s), fill=(130, 84, 44, 255))
        for dx, dy, r in ((-14, -8, 18), (14, -8, 18), (0, -26, 22)):
            p.ellipse((a + (dx - r) * s, b + (dy - r) * s, a + (dx + r) * s, b + (dy + r) * s), fill=(58, 148, 74, 255), outline=(32, 100, 56, 255), width=3)

    def flag(x, y, colour, s=1.0):
        p.line((x, y, x, y - 40 * s), fill=line, width=4)
        p.polygon([(x, y - 40 * s), (x + 30 * s, y - 30 * s), (x, y - 20 * s)], fill=(*colour, 255), outline=line)

    def tent(x, z, wide, tall, a, b, sides=8):
        cx, cy = at(x, z)
        p.rectangle((cx - wide * 0.42, cy - tall * 0.42, cx + wide * 0.42, cy), fill=(*CREAM, 255), outline=line, width=4)
        for k in range(sides):
            u, v = cx - wide / 2 + wide * k / sides, cx - wide / 2 + wide * (k + 1) / sides
            p.polygon([(cx, cy - tall), (u, cy - tall * 0.4), (v, cy - tall * 0.4)], fill=(*(a if k % 2 == 0 else b), 255))
        p.line([(cx - wide / 2, cy - tall * 0.4), (cx, cy - tall), (cx + wide / 2, cy - tall * 0.4), (cx - wide / 2, cy - tall * 0.4)], fill=line, width=5, joint="curve")
        flag(cx, cy - tall, a)
        return cx, cy

    def house(x, z, wide, tall, wall, roof):
        cx, cy = at(x, z)
        p.rectangle((cx - wide / 2, cy - tall, cx + wide / 2, cy), fill=(*wall, 255), outline=line, width=5)
        p.polygon([(cx - wide / 2 - 14, cy - tall), (cx + wide / 2 + 14, cy - tall), (cx + wide / 2 - 20, cy - tall - 46), (cx - wide / 2 + 20, cy - tall - 46)], fill=(*roof, 255), outline=line, width=5)
        return cx, cy

    for x, z, s in ((-42, -27, 1.1), (-39, -30, .9), (-43, 9, 1.2), (-41, 14, 1), (-42, 33, 1.1), (-25, 3, .9), (-23, 5.5, 1), (13, 14, .9), (11, 19, .8), (34, 24, .9),
                    (42, 27, 1.2), (44, -14, 1), (45, -20, 1.2), (30, -6, .8), (-14, -27, .9), (9, -18, .8), (-34, 4, .9), (-6, 35, 1), (28, 36, 1.1), (15, 36, .9), (-20, 36, 1), (-37, -20, .8)):
        tree(x, z, s)

    # The Comet, over the north-east: white trestles and a red rail with one loop.
    hill = [(1220, 420), (1330, 330), (1440, 250), (1530, 330), (1600, 470), (1690, 430), (1770, 330), (1880, 300), (2010, 400), (2130, 470), (2230, 380), (2310, 330), (2350, 420), (2300, 560), (2160, 640), (1960, 660)]
    rail = _smooth(hill)
    for k, (x, y) in enumerate(rail[:: max(1, len(rail) // 60)]):
        foot = 560
        if y < foot - 30 and k < 48:
            p.line((x, y, x, foot), fill=(250, 250, 252, 255), width=7)
            p.line((x, foot, x + 26, max(y, foot - 90)), fill=(226, 232, 240, 255), width=4)
    p.ellipse((1650, 268, 1830, 458), outline=line, width=22)
    p.ellipse((1653, 271, 1827, 455), outline=(*RED, 255), width=14)
    p.line([tuple(q) for q in rail], fill=line, width=24, joint="curve")
    p.line([tuple(q) for q in rail], fill=(*RED, 255), width=15, joint="curve")
    for k, (x, y, a) in enumerate(((1366, 296, 40), (1402, 268, 36), (1440, 252, 5))):
        car = blank(70, 70)
        ImageDraw.Draw(car).rounded_rectangle((12, 18, 58, 46), 10, fill=(*(YELLOW, TEAL, PINK)[k], 255), outline=line, width=5)
        stamp(im, car, (x, y - 18), a)
    house(21, -9.5, 260, 66, WHITE, RED)
    # The drop tower, by the water.
    cx, cy = at(-3, -26)
    p.rectangle((cx - 16, cy - 230, cx + 16, cy), fill=(*WHITE, 255), outline=line, width=5)
    for k in range(6):
        p.line((cx - 16, cy - 36 * k - 36, cx + 16, cy - 36 * k - 10), fill=(*TEAL, 255), width=6)
    p.rounded_rectangle((cx - 40, cy - 176, cx + 40, cy - 142), 10, fill=(*YELLOW, 255), outline=line, width=5)
    star(p, (cx, cy - 238), 30, (*RED, 255), outline=line, width=4)
    # Flume Rock: a hill, and a log coming down it.
    cx, cy = at(-8, -11)
    p.polygon([(cx - 108, cy), (cx - 70, cy - 82), (cx - 22, cy - 128), (cx + 34, cy - 104), (cx + 72, cy - 44), (cx + 112, cy)], fill=(172, 132, 96, 255), outline=line, width=6)
    p.polygon([(cx - 22, cy - 128), (cx - 50, cy - 100), (cx - 20, cy - 90), (cx + 8, cy - 104), (cx + 34, cy - 104)], fill=(214, 180, 140, 255))
    p.polygon([(cx - 10, cy - 100), (cx + 22, cy - 100), (cx + 62, cy), (cx - 4, cy)], fill=(*LAKE, 255), outline=(230, 248, 255, 255), width=6)
    p.rounded_rectangle((cx + 4, cy - 66, cx + 44, cy - 34), 10, fill=(156, 92, 44, 255), outline=line, width=5)
    # Bumper cars.
    cx, cy = house(-21, -16, 200, 52, YELLOW, BLUE)
    for k, colour in enumerate((RED, GREEN, PINK)):
        x = cx - 60 + k * 60
        p.rounded_rectangle((x - 24, cy - 30, x + 24, cy - 8), 10, fill=(*colour, 255), outline=line, width=4)
        p.line((x + 12, cy - 30, x + 12, cy - 52), fill=line, width=3)
    # The carousel, in the middle of everything.
    cx, cy = tent(1, 5, 236, 190, PINK, WHITE, 10)
    for k, colour in enumerate((WHITE, BROWN, INK, GOLD)):
        x = cx - 72 + k * 48
        p.line((x, cy - 72, x, cy - 6), fill=(*GOLD, 255), width=5)
        p.ellipse((x - 19, cy - 44, x + 15, cy - 24), fill=(*colour, 255), outline=line, width=3)
        p.polygon([(x + 8, cy - 40), (x + 24, cy - 62), (x + 30, cy - 50), (x + 16, cy - 32)], fill=(*colour, 255), outline=line)
    # The arcade, with its clown.
    cx, cy = house(-17, 20, 250, 108, PURPLE, TEAL)
    text(im, (cx + 40, cy - 82), "ARCADE", "slab", 24, YELLOW, wide=140)
    for k in range(3):
        p.rectangle((cx - 14 + k * 46, cy - 52, cx + 16 + k * 46, cy - 16), fill=(255, 226, 120, 255), outline=line, width=4)
    fx, fy = cx - 98, cy - 62
    for dx, dy in ((-46, -14), (46, -14), (-40, 14), (40, 14)):
        p.ellipse((fx + dx - 24, fy + dy - 24, fx + dx + 24, fy + dy + 24), fill=(*ORANGE, 255), outline=line, width=4)
    p.ellipse((fx - 46, fy - 52, fx + 46, fy + 56), fill=(*WHITE, 255), outline=line, width=5)
    for dx in (-18, 18):
        p.ellipse((fx + dx - 11, fy - 28, fx + dx + 11, fy - 2), fill=(*SKY, 255), outline=line, width=3)
        p.ellipse((fx + dx - 4, fy - 18, fx + dx + 4, fy - 8), fill=line)
    p.chord((fx - 32, fy - 4, fx + 32, fy + 48), 0, 180, fill=(*RED, 255), outline=line, width=4)
    p.ellipse((fx - 12, fy - 8, fx + 12, fy + 16), fill=(*RED, 255), outline=line, width=3)
    # The bumper car workshop.
    cx, cy = house(24.5, 19, 220, 80, ORANGE, NAVY)
    p.rectangle((cx - 62, cy - 58, cx + 24, cy), fill=(92, 98, 112, 255), outline=line, width=5)
    p.rounded_rectangle((cx - 50, cy - 26, cx + 8, cy - 4), 9, fill=(*GREEN, 255), outline=line, width=4)
    star(p, (cx + 66, cy - 42), 28, (*YELLOW, 255), 8, 0.72, outline=line, width=4)
    p.ellipse((cx + 56, cy - 52, cx + 76, cy - 32), fill=(*ORANGE, 255), outline=line, width=3)
    # The swings.
    cx, cy = tent(-32.5, 21, 120, 160, TEAL, YELLOW, 6)
    for k in range(5):
        x = cx - 72 + k * 36
        p.line((cx - 50 + k * 25, cy - 66, x, cy - 24), fill=line, width=3)
        p.rounded_rectangle((x - 9, cy - 28, x + 9, cy - 12), 5, fill=(*RED, 255), outline=line, width=3)
    # The Midway's stalls, the bandstand, Top Dog.
    for x, a in ((-14, RED), (-8, BLUE), (21, PURPLE), (27, GREEN), (33, RED)):
        tent(x, 36, 84, 82, a, WHITE, 6)
    cx, cy = at(8, 36)
    p.pieslice((cx - 84, cy - 100, cx + 84, cy + 60), 180, 360, fill=(*NAVY, 255), outline=line, width=5)
    for k in range(5):
        star(p, (cx - 52 + k * 26, cy - 36 - 20 * math.sin(math.pi * (k + 0.5) / 5)), 10, (*YELLOW, 255))
    p.rectangle((cx - 84, cy - 20, cx + 84, cy), fill=(*RED, 255), outline=line, width=5)
    cx, cy = at(7, 18)
    stamp(im, hot_dog(True), (cx, cy - 20), 8, 0.19)
    # The gate.
    cx, cy = at(-42.5, -4)
    for x in (cx - 46, cx + 46):
        p.rectangle((x - 13, cy - 96, x + 13, cy), fill=(*RED, 255), outline=line, width=4)
        flag(x, cy - 96, YELLOW)
    p.pieslice((cx - 62, cy - 128, cx + 62, cy - 40), 180, 360, fill=(*YELLOW, 255), outline=line, width=5)

    def name(x, z, words, ground, n, dy=0):
        a, b = at(x, z)
        b += dy
        face = font("heavy", 40)
        half = face.getlength(words) / 2 + 40
        p.rounded_rectangle((a - half, b - 24, a + half, b + 24), 24, fill=(*ground, 255), outline=(*WHITE, 255), width=4)
        p.ellipse((a - half - 14, b - 29, a - half + 44, b + 29), fill=(*WHITE, 255), outline=(*ground, 255), width=6)
        text(im, (a - half + 15, b), str(n), "heavy", 29, ground)
        text(im, (a + 20, b), words, "heavy", 28, WHITE)

    for spot in PLACES:
        name(*spot)

    # The title, the key, and where you are.
    p.rectangle((0, 0, w, 200), fill=(*PURPLE, 255))
    top = blank(w, 200)
    rays(top, (1500, 230), 44, (156, 98, 220))
    im.alpha_composite(top)
    for k in range(40):
        p.pieslice((k * 60, 172, k * 60 + 60, 230), 0, 180, fill=(*(YELLOW if k % 2 else PURPLE), 255))
    text(im, (1560, 92), "FIND YOUR WAY TO THE FUN", "slab", 96, WHITE, wide=1480, edge=NAVY, edge_by=0.12, drop=NAVY)
    p.rectangle((0, 0, 660, h), fill=(*CREAM, 255))
    p.rectangle((660, 0, 676, h), fill=(*RED, 255))
    stamp(im, logo(470), (330, 262))
    for k, (_, _, words, ground, n, *_) in enumerate(PLACES):
        y = 560 + k * 58
        p.ellipse((52, y - 23, 98, y + 23), fill=(*ground, 255))
        text(im, (75, y), str(n), "heavy", 27, WHITE)
        text(im, (120, y), words, "heavy", 31, NAVY, anchor="l")
        text(im, (620, y), NOTES[n - 1], "light", 24, (120, 90, 80), anchor="r", wide=490 - font("heavy", 44).getlength(words) * 1.02)
    y = 560 + len(PLACES) * 58 + 26
    p.line((50, y - 34, 620, y - 34), fill=(*RED, 255), width=4)
    for k, line_ in enumerate(("HAIRNETS ON THE COMET. HATS IN THE BOX.", "LOST SOMEBODY? THEY ARE AT TOP DOG.", "THE FLUME IS WET. YES, REALLY.")):
        text(im, (50, y + 6 + k * 42), line_, "sans", 26, (150, 50, 60), anchor="l", wide=570)
    p.rounded_rectangle((50, 1392, 620, 1562), 26, fill=(*YELLOW, 255), outline=(*RED, 255), width=6)
    stamp(im, hot_dog(True), (170, 1478), 10, 0.26)
    text(im, (430, 1440), "HUNGRY? 9", "slab", 44, RED, wide=310)
    text(im, (430, 1508), "FOLLOW THE SMELL OF ONIONS", "heavy", 30, NAVY, wide=320)
    # Compass and "you are here".
    p.ellipse((2246, 1452, 2366, 1572), fill=(*WHITE, 255), outline=(*NAVY, 255), width=6)
    p.polygon([(2306, 1462), (2326, 1512), (2306, 1562), (2286, 1512)], fill=(*NAVY, 255))
    p.polygon([(2306, 1462), (2326, 1512), (2286, 1512)], fill=(*RED, 255))
    text(im, (2306, 1440), "N", "slab", 28, NAVY)
    a, b = at(-34.5, -9)
    p.polygon([(a - 26, b - 44), (a + 26, b - 44), (a, b)], fill=(*RED, 255), outline=(*WHITE, 255), width=4)
    p.ellipse((a - 32, b - 96, a + 32, b - 32), fill=(*RED, 255), outline=(*WHITE, 255), width=6)
    star(p, (a, b - 64), 20, (*WHITE, 255))
    for k, words in enumerate(("YOU ARE", "HERE")):
        text(im, (a - 4, b - 158 + 38 * k), words, "slab", 26, RED, edge=WHITE, edge_by=0.2)
    frame(im, 6, 12, NAVY)
    return im


WALKS = (([(-42, -14), (-37, -10), (-35, -2), (-40, 1)], 7), ([(-39, -13), (-38, -20), (-29.5, -30.5), (-19, -31.5), (-9, -23.5), (3, -22.5), (12, -29), (24, -29), (33, -23), (35.7, -14), (39, -3), (40, 14)], 4.4),
         ([(-35, -5), (-26, -10.5), (-16.5, -2.5), (-9, 0)], 4.6), ([(10, 7), (17, 2.5), (27, 2.3), (36, 9)], 4.4), ([(40.5, 14), (40, 20), (31.5, 29.5), (23, 30), (14, 25), (6, 25), (-5, 30.5), (-15, 31.3), (-27, 28)], 4.6),
         ([(-24, 28), (-36, 30), (-41, 22), (-35, 13), (-27, 13)], 3.6), ([(-29.7, 15), (-29, 9.5), (-39.5, 0)], 4), ([(-9, 1), (-6, 9), (2, 11.5), (9, 7), (10, -1), (4, -8), (-5, -6), (-9, 1)], 4.4),
         ([(5.2, -9), (2.6, -21)], 4.2), ([(-3.5, 10), (-3.5, 20), (-3, 29)], 5.5))
PLACES = ((24, -5, "THE COMET", RED, 1), (-3, -24, "DROP TOWER", TEAL, 2, 14), (-7, -8.6, "FLUME ROCK", BLUE, 3), (-21, -13.6, "BUMPER CARS", (206, 140, 10), 4), (1, 7.6, "CAROUSEL", (222, 70, 130), 5),
          (-17, 22.6, "ARCADE", PURPLE, 6), (25, 21.6, "WORKSHOP", (216, 104, 20), 7), (-32.5, 24.2, "SWINGS", (14, 140, 126), 8), (7, 20.4, "TOP DOG", RED, 9), (24, 39.4, "THE MIDWAY", NAVY, 10), (-42, -1.4, "GATE", (66, 146, 60), 11))
NOTES = ("up, then very down", "just down", "you will get wet", "no head-ons (ha)", "since 1911", "mind the clown", "staff & sparks", "hold your shoes", "franks & fries", "everyone wins*", "do come back")


def _smooth(points, step=5.0):
    """A line through the points, a dot every few pixels."""
    out, n = [], len(points)
    for i in range(n - 1):
        a, b, c, d = points[max(0, i - 1)], points[i], points[i + 1], points[min(n - 1, i + 2)]
        many = max(2, int(math.dist(b, c) / step))
        for k in range(many):
            t = k / many
            out.append(tuple(0.5 * (2 * b[q] + (c[q] - a[q]) * t + (2 * a[q] - 5 * b[q] + 4 * c[q] - d[q]) * t**2 + (3 * b[q] - a[q] - 3 * c[q] + d[q]) * t**3) for q in (0, 1)))
    return [*out, tuple(points[-1])]


FOOD = {
    "topdog_front": top_dog_front, "topdog_side": top_dog_side, "popcorn_front": popcorn_front, "popcorn_sign": popcorn_sign, "pop_stripes": stripes, "popped": popped, "pop_box_face": lambda: stripes(n=6, size=(360, 512), badge="", ring=True),
    "topdog_prices": lambda: price_list((("LITTLE DIPPER", "4.50"), ("BIG DIPPER", "6.50"), ("CHILLI COASTER", "7.50"), ("ONIONS", "FREE")), "FRANKS", NAVY, CREAM, YELLOW, note="yes, the onions are free"),
    "drip_prices": lambda: price_list((("ONE SCOOP", "3.00"), ("TWO SCOOPS", "4.50"), ("THE BIG DRIP", "7.00"), ("SPRINKLES", "0.50"), ("NAPKINS", "PLENTY")), "SCOOPS", CREAM, (110, 50, 80), (206, 52, 112), note="blue is a flavour"),
    "drip_front": big_drip_front, "drip_side": big_drip_side, "fizz_wrap": fizz_wrap, "tray_liner": liner, "menu": menu, "fizz_machine": fizz_machine, "fizz_side": fizz_side,
}
STREET = {
    **{f"arm_{k}": (lambda a=a: arm(*a)) for k, a in enumerate(ARMS)},
    "lamp_banner": lambda: banner(BLUE, YELLOW, ("PLAYLAND",)), "bin_red": lambda: bin_front(RED), "bin_blue": lambda: bin_front(BLUE), "tickets_sign": tickets_sign, "rail_plate": rail_plate,
    "tickets_prices": tickets_prices, "booth_belt": booth_belt, "plaque": plaque, "photo_scene": photo_scene, "park_map": park_map,
}


def write(folder, which):
    for name, draw in which.items():
        draw().save(Path(folder) / f"{name}.png")


if __name__ == "__main__":
    Path(sys.argv[1]).mkdir(parents=True, exist_ok=True)
    write(sys.argv[1], {**FOOD, **STREET})
