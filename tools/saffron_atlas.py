# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11", "numpy>=2", "arabic-reshaper>=3", "python-bidi>=0.6"]
# ///
"""Draw Saffron's two picture atlases (run through tools/saffron_textures.py):

- textures/saffron/atlas.png: signs, posters, rugs, papers and stencils for
  the `decal` look, every one invented and every word an ordinary Arabic or
  French one a shop, station or office would use;
- textures/saffron/foliage.png: palm fronds, bougainvillea, olive, fig,
  grasses and pot plants for the `leaf` look;

and tools/saffron_atlas.json, the place of each picture in them as
[u0, v0, u1, v1, width / height]. Fonts (all SIL OFL 1.1, from Google Fonts)
are fetched to ~/.cache/shooter-textures/fonts; only their pictures ship.
"""

from __future__ import annotations

import json
import math
import random
import urllib.request
from pathlib import Path

import arabic_reshaper
import numpy as np
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "godot/assets/textures/saffron"
RECTS = REPO / "tools/saffron_atlas.json"
FONTS = Path.home() / ".cache/shooter-textures/fonts"
SOURCE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
FACES = {
    "kufi": "notokufiarabic/NotoKufiArabic%5Bwght%5D.ttf", "lalezar": "lalezar/Lalezar-Regular.ttf", "ruqaa": "amiri/Amiri-Bold.ttf",
    "changa": "changa/Changa%5Bwght%5D.ttf", "oswald": "oswald/Oswald%5Bwght%5D.ttf",
    "limelight": "limelight/Limelight-Regular.ttf", "lobster": "lobster/Lobster-Regular.ttf",
}
CREAM, INK, RED, TEAL, BLUE, GOLD, GREEN, BROWN = (236, 224, 196), (34, 30, 28), (164, 42, 28), (18, 112, 116), (24, 58, 118), (222, 156, 40), (36, 92, 58), (92, 56, 34)


def font(name: str, size: int, weight: int | None = None):
    path = FONTS / FACES[name].rsplit("/", 1)[1]
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(SOURCE + FACES[name], headers={"User-Agent": "shooter-asset-pipeline"})
        with urllib.request.urlopen(request, timeout=60) as response:
            path.write_bytes(response.read())
    face = ImageFont.truetype(str(path), size)
    if weight:
        face.set_variation_by_axes([weight])
    return face


# These faces have no separate glyph for a letter standing alone.
SHAPER = arabic_reshaper.ArabicReshaper({"use_unshaped_instead_of_isolated": True, "delete_harakat": False})


def is_arabic(text: str) -> bool:
    return any("؀" <= c <= "ۿ" for c in text)


def put(im, text, face, box, fill, weight=None, align="c", shadow=None, stroke=0, stroke_fill=None):
    """Text as large as fits in box (x0, y0, x1, y1), centred on its ink."""
    d = ImageDraw.Draw(im)
    if is_arabic(text):
        text = get_display(SHAPER.reshape(text))
    x0, y0, x1, y1 = box
    size = int((y1 - y0) * 2.4)
    while size > 6:
        f = font(face, size, weight)
        l, t, r, b = d.textbbox((0, 0), text, font=f, stroke_width=stroke)
        if r - l <= x1 - x0 and b - t <= y1 - y0:
            break
        size = int(size * 0.95) - 1
    x = {"c": (x0 + x1 - (r - l)) / 2, "l": x0, "r": x1 - (r - l)}[align] - l
    y = (y0 + y1 - (b - t)) / 2 - t
    if shadow:
        d.text((x + size * 0.045, y + size * 0.045), text, font=f, fill=shadow, stroke_width=stroke)
    d.text((x, y), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)


def cloudy(w, h, r, scale):
    """Smooth noise 0..1."""
    small = np.array([[r.random() for _ in range(max(2, int(w / scale) + 2))] for _ in range(max(2, int(h / scale) + 2))])
    return np.asarray(Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC), dtype=np.float32) / 255


def aged(im, r, dust=0.25, flake=0.25, bare=(150, 128, 100), rust=None, soft=False):
    """Sun, dust, and paint flaked to `bare` (or to nothing: None)."""
    w, h = im.size
    rgba = np.asarray(im.convert("RGBA"), dtype=np.float32)
    rgb, a = rgba[..., :3], rgba[..., 3]
    n1, n2, n3 = cloudy(w, h, r, 90), cloudy(w, h, r, 22), cloudy(w, h, r, 5)
    rgb = rgb * (0.86 + 0.22 * n1[..., None])
    grey = rgb.mean(2, keepdims=True)
    fade = (0.10 + 0.25 * n1)[..., None]
    rgb = rgb * (1 - fade) + (grey * 0.6 + np.array([206, 190, 160]) * 0.4) * fade
    y = np.linspace(0, 1, h)[:, None]
    k = np.clip(dust * (0.25 + 0.9 * n2 * n1 + 0.5 * y ** 3), 0, 0.8)[..., None]
    rgb = rgb * (1 - k) + np.array([190, 162, 118]) * k
    lost = np.clip((n2 * 0.55 + n3 * 0.45 + n1 * 0.25 - (0.98 - flake * 0.45)) * 9, 0, 1)
    if bare is None:
        a = a * (1 - lost)
    else:
        rgb = rgb * (1 - lost[..., None]) + np.array(rust if rust is not None else bare) * (0.8 + 0.3 * n3[..., None]) * lost[..., None]
    out = Image.fromarray(np.dstack([rgb, a]).clip(0, 255).astype(np.uint8), "RGBA")
    return out.filter(ImageFilter.GaussianBlur(0.6)) if soft else out


def faded(im, r, dust=0.1):
    """Lettering with no board, worn by sun and thin in patches. It never
    breaks: an Arabic word that loses a dot or a join is another word."""
    w, h = im.size
    rgba = np.array(aged(im, r, dust, 0.0), dtype=np.float32)
    thin = 0.55 * cloudy(w, h, r, 40) + 0.45 * cloudy(w, h, r, 6)
    rgba[..., 3] *= np.clip(1.12 - 0.62 * thin, 0.58, 1.0)
    return Image.fromarray(rgba.clip(0, 255).astype(np.uint8), "RGBA")


def board(w, h, ground, edge=None, inset=8):
    im = Image.new("RGBA", (w, h), (*ground, 255))
    if edge:
        ImageDraw.Draw(im).rectangle([inset, inset, w - inset - 1, h - inset - 1], outline=(*edge, 255), width=max(3, h // 40))
    return im


# --- Signs --------------------------------------------------------------------------------
def shop_sign(r, arabic, french, ground, ink, accent, face="lalezar", latin="oswald", swash=True, size=(768, 160)):
    """A long fascia board: Arabic large on the right, French on the left."""
    w, h = size
    im = board(w, h, ground, accent)
    pad = h * 0.16
    put(im, arabic, face, (w * 0.47, pad, w - pad * 1.4, h - pad), ink, shadow=tuple(int(c * 0.45) for c in ground))
    put(im, french, latin, (pad * 1.4, h * 0.27, w * 0.44, h * 0.73), accent, 600 if latin == "oswald" else None)
    if swash:
        d = ImageDraw.Draw(im)
        for s in (0.80, 0.84):
            d.line([(pad * 1.6, h * s), (w * 0.43, h * s)], fill=accent, width=3)
    return aged(im, r, 0.25, 0.1)


def wall_paint(r, arabic, french, ink, second, size=(768, 300), face="ruqaa", latin="lobster"):
    """Lettering painted straight on plaster: no board, and faded."""
    w, h = size
    im = Image.new("RGBA", (w, h), (*ink, 0))
    put(im, arabic, face, (20, 10, w - 20, h * 0.62), ink)
    put(im, french, latin, (60, h * 0.68, w - 60, h * 0.96), second)
    return faded(im, r, 0.2)


def plate(r, lines, ground, ink, size, face=("kufi", "oswald"), edge=True, rust=(120, 66, 34)):
    """An enamel or steel plate with stacked lines: [(text, share), ...]."""
    w, h = size
    im = board(w, h, ground, ink if edge else None, inset=max(4, h // 28))
    total = sum(s for _t, s in lines)
    y = h * 0.09
    for text, share in lines:
        dy = h * 0.82 * share / total
        put(im, text, face[0] if is_arabic(text) else face[1], (w * 0.08, y + dy * 0.10, w * 0.92, y + dy * 0.90), ink, 700)
        y += dy
    d = ImageDraw.Draw(im)
    for x, yy in ((0.03, 0.05), (0.97, 0.05), (0.03, 0.95), (0.97, 0.95)):
        d.ellipse([w * x - 5, h * yy - 5, w * x + 5, h * yy + 5], fill=(96, 70, 50, 255))
    return aged(im, r, 0.18, 0.12, rust=rust)


def round_sign(r, kind, size=256):
    im = Image.new("RGBA", (size * 2, size * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    s = size * 2
    if kind == "stop":
        q = s * 0.293
        d.polygon([(q, 4), (s - q, 4), (s - 4, q), (s - 4, s - q), (s - q, s - 4), (q, s - 4), (4, s - q), (4, q)], fill=(168, 30, 26, 255))
        q2, e = q * 1.05, 18
        d.line([(q2, e), (s - q2, e), (s - e, q2), (s - e, s - q2), (s - q2, s - e), (q2, s - e), (e, s - q2), (e, q2), (q2, e)], fill=(236, 230, 216, 255), width=12)
        put(im, "قف", "kufi", (s * 0.2, s * 0.16, s * 0.8, s * 0.56), (240, 234, 220), 800)
        put(im, "STOP", "oswald", (s * 0.2, s * 0.60, s * 0.8, s * 0.82), (240, 234, 220), 700)
    elif kind == "noparking":
        d.ellipse([4, 4, s - 4, s - 4], fill=(176, 34, 28, 255))
        d.ellipse([s * 0.11, s * 0.11, s * 0.89, s * 0.89], fill=(30, 70, 140, 255))
        d.line([(s * 0.22, s * 0.22), (s * 0.78, s * 0.78)], fill=(176, 34, 28, 255), width=int(s * 0.085))
    elif kind == "oneway":
        d.ellipse([4, 4, s - 4, s - 4], fill=(176, 34, 28, 255))
        d.rounded_rectangle([s * 0.18, s * 0.42, s * 0.82, s * 0.58], 14, fill=(240, 234, 220, 255))
    elif kind == "limit":
        d.ellipse([4, 4, s - 4, s - 4], fill=(176, 34, 28, 255))
        d.ellipse([s * 0.12, s * 0.12, s * 0.88, s * 0.88], fill=(240, 234, 220, 255))
        put(im, "40", "oswald", (s * 0.24, s * 0.28, s * 0.76, s * 0.72), INK, 700)
    elif kind == "clock":
        d.ellipse([4, 4, s - 4, s - 4], fill=(236, 228, 206, 255), outline=(60, 44, 32, 255), width=22)
        for k in range(12):
            a = math.tau * k / 12
            r0 = 0.36 if k % 3 else 0.33
            d.line([(s * (0.5 + math.sin(a) * r0), s * (0.5 - math.cos(a) * r0)), (s * (0.5 + math.sin(a) * 0.41), s * (0.5 - math.cos(a) * 0.41))], fill=INK, width=14 if k % 3 == 0 else 8)
    return aged(im.resize((size, size), Image.LANCZOS), r, 0.15, 0.12, rust=(120, 66, 34))


def vertical_sign(r, letters, ground, ink, size=(160, 896)):
    w, h = size
    im = board(w, h, ground, ink, inset=10)
    n = len(letters)
    for i, c in enumerate(letters):
        put(im, c, "limelight", (w * 0.2, h * (0.04 + 0.92 * i / n) + 6, w * 0.8, h * (0.04 + 0.92 * (i + 1) / n) - 6), ink)
    return aged(im, r, 0.16, 0.14, rust=(110, 60, 34))


# --- Posters and papers ----------------------------------------------------------------------
def sunburst(im, c, colours, n=24):
    d = ImageDraw.Draw(im)
    w, h = im.size
    far = math.hypot(w, h)
    for k in range(n):
        a0, a1 = math.tau * k / n, math.tau * (k + 1) / n
        d.polygon([c, (c[0] + math.cos(a0) * far, c[1] + math.sin(a0) * far), (c[0] + math.cos(a1) * far, c[1] + math.sin(a1) * far)], fill=(*colours[k % len(colours)], 255))


def dunes(im, r, top, colours):
    d = ImageDraw.Draw(im)
    w, h = im.size
    for i, c in enumerate(colours):
        y = top + (h - top) * i / len(colours)
        p, q = r.random() * 6, r.uniform(1.1, 2.2)
        pts = [(x, y + math.sin(x / w * math.pi * q + p) * h * 0.035) for x in range(0, w + 8, 8)]
        d.polygon(pts + [(w, h), (0, h)], fill=(*c, 255))


def poster(r, kind, size=(320, 448)):
    w, h = size
    im = Image.new("RGBA", size, (*CREAM, 255))
    d = ImageDraw.Draw(im)
    if kind == "film1":
        # "The Road to the Oasis": a lone lorry under a huge sun.
        im.paste((206, 84, 34, 255), [0, 0, w, h])
        d.ellipse([w * 0.18, h * 0.14, w * 0.82, h * 0.14 + w * 0.64], fill=(240, 176, 62, 255))
        dunes(im, r, h * 0.56, [(150, 52, 28), (104, 34, 28), (54, 24, 28)])
        d.rectangle([w * 0.42, h * 0.505, w * 0.60, h * 0.575], fill=(40, 20, 24, 255))
        d.polygon([(w * 0.60, h * 0.525), (w * 0.655, h * 0.53), (w * 0.67, h * 0.575), (w * 0.60, h * 0.575)], fill=(40, 20, 24, 255))
        for x in (0.46, 0.55, 0.635):
            d.ellipse([w * x - 8, h * 0.568 - 2, w * x + 8, h * 0.568 + 14], fill=(24, 14, 18, 255))
        put(im, "الطريق إلى الواحة", "lalezar", (18, h * 0.70, w - 18, h * 0.83), (246, 220, 160))
        put(im, "LA ROUTE DE L'OASIS", "oswald", (30, h * 0.86, w - 30, h * 0.93), (246, 220, 160), 500)
    elif kind == "film2":
        # "Night Train".
        im.paste((16, 38, 62, 255), [0, 0, w, h])
        d.ellipse([w * 0.58, h * 0.08, w * 0.84, h * 0.08 + w * 0.26], fill=(232, 222, 190, 255))
        for i in range(5):
            x0, y0 = w * (0.05 + 0.17 * i), h * (0.42 + 0.028 * i)
            d.polygon([(x0, y0), (x0 + w * 0.16, y0 + h * 0.026), (x0 + w * 0.16, y0 + h * 0.18 + h * 0.02 * i), (x0, y0 + h * 0.16 + h * 0.018 * i)], fill=(10, 20, 34, 255))
            d.rectangle([x0 + w * 0.03, y0 + h * 0.045, x0 + w * 0.12, y0 + h * 0.10], fill=(238, 180, 74, 255))
        d.polygon([(0, h * 0.62), (w, h * 0.72), (w, h * 0.74), (0, h * 0.635)], fill=(180, 60, 40, 255))
        put(im, "قطار الليل", "lalezar", (20, h * 0.74, w - 20, h * 0.88), (238, 180, 74))
        put(im, "LE TRAIN DE NUIT", "limelight", (34, h * 0.90, w - 34, h * 0.96), (232, 222, 190))
    elif kind == "concert":
        sunburst(im, (w / 2, h * 0.42), [(22, 112, 112), (232, 214, 172)], 28)
        d.ellipse([w * 0.24, h * 0.24, w * 0.76, h * 0.24 + w * 0.52], fill=(168, 44, 30, 255))
        # An oud.
        d.ellipse([w * 0.38, h * 0.36, w * 0.62, h * 0.56], fill=(214, 150, 66, 255))
        d.ellipse([w * 0.46, h * 0.44, w * 0.54, h * 0.50], fill=(60, 30, 22, 255))
        d.polygon([(w * 0.475, h * 0.38), (w * 0.525, h * 0.38), (w * 0.515, h * 0.25), (w * 0.485, h * 0.25)], fill=(60, 30, 22, 255))
        put(im, "حفلة موسيقية", "lalezar", (16, h * 0.70, w - 16, h * 0.83), (150, 36, 26), stroke=3, stroke_fill=CREAM)
        put(im, "SAMEDI 20H", "oswald", (40, h * 0.86, w - 40, h * 0.94), INK, 600)
    elif kind == "travel":
        im.paste((96, 176, 184, 255), [0, 0, w, h])
        dunes(im, r, h * 0.52, [(228, 172, 92), (214, 140, 64), (184, 98, 46)])
        for x, s in ((0.24, 1.0), (0.36, 0.75)):
            d.line([(w * x, h * 0.66), (w * (x + 0.015), h * (0.66 - 0.26 * s))], fill=(84, 52, 32, 255), width=8)
            for k in range(9):
                a = math.pi * (k / 8) * 1.2 - 0.3
                d.line([(w * (x + 0.015), h * (0.66 - 0.26 * s)), (w * (x + 0.015) + math.cos(a) * 48 * s, h * (0.66 - 0.26 * s) - math.sin(a) * 34 * s + 12)], fill=(28, 84, 58, 255), width=6)
        put(im, "حافلات الصحراء", "lalezar", (18, h * 0.05, w - 18, h * 0.19), (250, 240, 214), shadow=(30, 80, 90))
        put(im, "AUTOCARS DU DESERT", "oswald", (28, h * 0.88, w - 28, h * 0.95), (250, 240, 214), 600)
    elif kind == "cola":
        im.paste((176, 40, 28, 255), [0, 0, w, h])
        d.ellipse([w * 0.1, h * 0.16, w * 0.9, h * 0.16 + w * 0.8], fill=(236, 224, 196, 255))
        d.polygon([(w * 0.42, h * 0.60), (w * 0.58, h * 0.60), (w * 0.59, h * 0.36), (w * 0.53, h * 0.28), (w * 0.53, h * 0.20), (w * 0.47, h * 0.20), (w * 0.47, h * 0.28), (w * 0.41, h * 0.36)], fill=(220, 128, 28, 255))
        d.rectangle([w * 0.42, h * 0.40, w * 0.58, h * 0.49], fill=(250, 240, 214, 255))
        put(im, "عصير برتقال بارد", "lalezar", (18, h * 0.74, w - 18, h * 0.86), (250, 226, 150))
        put(im, "ORANGE GLACEE", "limelight", (34, h * 0.88, w - 34, h * 0.95), (250, 240, 214))
    elif kind == "notice":
        im.paste((234, 228, 210, 255), [0, 0, w, h])
        d.rectangle([14, 14, w - 14, h * 0.20], fill=(166, 34, 26, 255))
        put(im, "إعلان إخلاء", "kufi", (26, 20, w - 26, h * 0.19), (240, 234, 220), 800)
        put(im, "AVIS D'EVACUATION", "oswald", (26, h * 0.22, w - 26, h * 0.29), INK, 700)
        put(im, "على جميع السكان مغادرة البلدة فورا", "kufi", (24, h * 0.32, w - 24, h * 0.38), INK, 600)
        put(im, "التوجه إلى محطة الحافلات", "kufi", (24, h * 0.41, w - 24, h * 0.47), INK, 600)
        for i in range(9):
            y = h * (0.53 + 0.034 * i)
            d.line([(34, y), (w - 34 - r.random() * 70, y)], fill=(70, 66, 62, 255), width=3)
        d.ellipse([w * 0.62, h * 0.83, w * 0.80, h * 0.83 + w * 0.18], outline=(40, 60, 130, 255), width=5)
    elif kind == "vote":
        im.paste((230, 222, 200, 255), [0, 0, w, h])
        d.rectangle([0, 0, w, h * 0.12], fill=(34, 92, 58, 255))
        d.ellipse([w * 0.30, h * 0.18, w * 0.70, h * 0.18 + w * 0.46], fill=(150, 108, 78, 255))
        d.pieslice([w * 0.16, h * 0.44, w * 0.84, h * 0.86], 180, 360, fill=(44, 48, 60, 255))
        d.pieslice([w * 0.29, h * 0.165, w * 0.71, h * 0.42], 180, 360, fill=(36, 30, 28, 255))
        put(im, "معا من أجل البلدة", "lalezar", (18, h * 0.68, w - 18, h * 0.80), (150, 36, 26))
        put(im, "ENSEMBLE POUR LA VILLE", "oswald", (28, h * 0.84, w - 28, h * 0.91), INK, 600)
    elif kind == "tv":
        im.paste((238, 196, 64, 255), [0, 0, w, h])
        d.rounded_rectangle([w * 0.16, h * 0.22, w * 0.84, h * 0.54], 16, fill=(50, 40, 40, 255))
        d.rounded_rectangle([w * 0.21, h * 0.25, w * 0.66, h * 0.51], 10, fill=(120, 170, 176, 255))
        put(im, "إصلاح أجهزة التلفاز", "kufi", (18, h * 0.62, w - 18, h * 0.74), (34, 30, 28), 800)
        put(im, "REPARATION TV - RADIO", "oswald", (24, h * 0.78, w - 24, h * 0.85), (150, 36, 26), 700)
        put(im, "04 42 17", "oswald", (60, h * 0.88, w - 60, h * 0.95), INK, 700)
    im = aged(im, r, 0.16, 0.0)
    # Torn edges and corners.
    a = Image.new("L", size, 0)
    tear = [(x, 3 + r.random() * 4 + (r.random() < 0.12) * 12) for x in range(0, w + 1, 12)] + [(w - 3 - r.random() * 4 - (r.random() < 0.1) * 14, y) for y in range(12, h, 12)]
    tear += [(x, h - 3 - r.random() * 4 - (r.random() < 0.16) * 20) for x in range(w, -1, -12)] + [(3 + r.random() * 4 + (r.random() < 0.1) * 12, y) for y in range(h - 12, 0, -12)]
    ImageDraw.Draw(a).polygon(tear, fill=255)
    im.putalpha(a)
    # Creases.
    k = np.asarray(im, dtype=np.float32).copy()
    for _ in range(3):
        y = r.randrange(20, h - 20)
        k[y - 1:y + 1, :, :3] *= 1.14
        k[y + 1:y + 3, :, :3] *= 0.86
    return Image.fromarray(k.clip(0, 255).astype(np.uint8), "RGBA")


def newspaper(r, size=(256, 352)):
    w, h = size
    im = Image.new("RGBA", size, (216, 208, 186, 255))
    d = ImageDraw.Draw(im)
    put(im, r.choice(("أخبار اليوم", "صوت المدينة", "الجريدة")), "ruqaa", (14, 8, w - 14, h * 0.15), INK)
    d.line([(12, h * 0.165), (w - 12, h * 0.165)], fill=INK, width=3)
    put(im, r.choice(("المفاوضات مستمرة", "إغلاق الجسر القديم", "انقطاع الكهرباء")), "kufi", (14, h * 0.185, w - 14, h * 0.27), INK, 700)
    g = r.randrange(80, 130)
    d.rectangle([w * 0.44, h * 0.31, w - 14, h * 0.55], fill=(g, g, g - 6, 255))
    d.polygon([(w * 0.44, h * 0.55), (w * 0.6, h * 0.40), (w * 0.74, h * 0.49), (w - 14, h * 0.38), (w - 14, h * 0.55)], fill=(g - 40, g - 40, g - 44, 255))
    for col in range(3):
        x0 = 14 + (w - 28) * col / 3
        for i in range(34):
            y = h * 0.31 + i * h * 0.0195
            if col and y < h * 0.57:
                continue
            d.line([(x0, y), (x0 + (w - 28) / 3 - 10 - r.random() * 12, y)], fill=(98, 92, 84, 255), width=2)
    return aged(im, r, 0.12, 0.0)


# --- Rugs -------------------------------------------------------------------------------------
def rug(r, palette, medallion=True, size=(352, 560)):
    """A knotted rug: drawn knot by knot in one quarter and mirrored."""
    kw, kh = size[0] // 8, size[1] // 8
    ground, field, border, light, accent = palette
    q = np.zeros((kh, kw, 3), dtype=np.float32)
    seed_a, seed_b, seed_c = r.randrange(3, 7), r.randrange(4, 8), r.randrange(5, 9)
    for j in range(kh):
        for i in range(kw):
            e = min(i, j)
            if e < 2:
                c = border
            elif e < 3:
                c = light
            elif e < 9:
                t = (i if j < i else j)
                m = abs(((t + 1) % (seed_a * 2)) - seed_a) + abs(e - 6)
                c = accent if m < 2 else light if m == 3 else ground
            elif e < 10:
                c = light
            elif e < 12:
                c = border if (i + j) % 4 < 2 else accent
            else:
                x, y = kw - i, kh - j
                c = field
                if (i % seed_b == 0 and j % seed_c == 0) or (abs(i % seed_b - 1) + abs(j % seed_c - 1) == 1 and (i // seed_b + j // seed_c) % 2):
                    c = light if (i // seed_b) % 2 else accent
                if medallion:
                    d = x * 1.25 + y * 0.72
                    for lim, col in ((26, light), (24, border), (19, accent), (15, light), (13, ground), (7, accent), (3, light)):
                        if d + (2 if (x // 2 + y // 2) % 2 else 0) < lim:
                            c = col
                else:
                    for cy in (4, 18, 32):
                        d = x * 1.1 + abs(y - cy)
                        for lim, col in ((12, light), (10, border), (6, accent), (3, light)):
                            if d < lim:
                                c = col
            q[j, i] = c
    full = np.concatenate([q, q[:, ::-1]], 1)
    full = np.concatenate([full, full[::-1]], 0)
    n = np.array([[r.uniform(0.86, 1.10) for _ in range(full.shape[1])] for _ in range(full.shape[0])])
    band = np.array([r.uniform(0.92, 1.06) for _ in range(full.shape[0])])
    full = full * n[..., None] * band[:, None, None]
    im = Image.fromarray(full.clip(0, 255).astype(np.uint8)).resize((size[0], size[1] - 24), Image.BICUBIC)
    out = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    for x in range(2, size[0] - 2, 5):
        # Fringe.
        c = r.randrange(176, 220)
        for y0, y1 in ((14, 0), (size[1] - 14, size[1])):
            d.line([(x, y0), (x + r.uniform(-3, 3), y1)], fill=(c, c - 14, c - 44, 255), width=3)
    out.paste(im, (0, 12))
    a = np.asarray(out, dtype=np.float32).copy()
    wear = np.clip(cloudy(size[0], size[1], r, 80) * 1.3 - 0.5, 0, 1)[..., None] * 0.35
    a[..., :3] = a[..., :3] * (1 - wear) + np.array([168, 140, 104]) * wear
    return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def kilim(r, palette, size=(352, 560)):
    """A flat-woven rug: bands of stripes, combs and diamonds."""
    w, h = size[0] // 4, size[1] // 4
    a = np.zeros((h, w, 3), dtype=np.float32)
    y = 0
    while y < h:
        kind = r.choice(("plain", "plain", "diamond", "comb", "zig"))
        t = {"plain": r.randrange(2, 7), "diamond": 14, "comb": 6, "zig": 9}[kind]
        c1, c2 = r.sample(palette, 2)
        for j in range(y, min(h, y + t)):
            for i in range(w):
                k = j - y
                if kind == "diamond":
                    d = abs(i % 14 - 7) + abs(k - 7)
                    c = c1 if d < 4 else c2 if d < 6 else c1 if d > 8 else palette[0]
                elif kind == "comb":
                    c = c1 if k < 2 or (i // 3) % 2 else c2
                elif kind == "zig":
                    c = c1 if (k + abs(i % 16 - 8)) % 9 < 4 else c2
                else:
                    c = c1
                a[j, i] = c
        y += t
    n = np.array([[r.uniform(0.84, 1.1) for _ in range(w)] for _ in range(h)])
    im = Image.fromarray((a * n[..., None]).clip(0, 255).astype(np.uint8)).resize(size, Image.BICUBIC).convert("RGBA")
    return im


def stencil(r, text, ink, size, face="kufi", weight=800):
    im = Image.new("RGBA", size, (*ink, 0))
    put(im, text, face, (10, 8, size[0] - 10, size[1] - 8), ink, weight)
    return faded(im, r)


def scrawl(r, text, ink, size, face="ruqaa"):
    """Spray paint: soft edges, drips."""
    im = Image.new("RGBA", size, (*ink, 0))
    put(im, text, face, (24, 20, size[0] - 24, size[1] - 60), ink, stroke=3)
    d = ImageDraw.Draw(im)
    a = np.asarray(im)[..., 3]
    for _ in range(9):
        x = r.randrange(30, size[0] - 30)
        ys = np.nonzero(a[:, x])[0]
        if len(ys):
            d.line([(x, ys[-1] - 4), (x, min(size[1] - 4, ys[-1] + r.randrange(10, 60)))], fill=(*ink, 255), width=3)
    return faded(im.filter(ImageFilter.GaussianBlur(1.4)), r)


def tag_board(r):
    """A notice board's papers."""
    im = Image.new("RGBA", (512, 352), (118, 86, 54, 255))
    d = ImageDraw.Draw(im)
    for _ in range(900):
        x, y = r.randrange(512), r.randrange(352)
        d.point((x, y), fill=(90, 62, 38, 255))
    for k in range(15):
        w, h = r.choice(((86, 116), (70, 96), (96, 80), (60, 60)))
        x, y = int(12 + (k % 5) * 98 + r.uniform(-8, 14)), int(8 + (k // 5) * 108 + r.uniform(-4, 18))
        if r.random() < 0.12:
            continue
        c = r.choice(((230, 224, 206), (226, 214, 176), (206, 220, 214), (232, 206, 196)))
        p = Image.new("RGBA", (w, h), (*c, 255))
        pd = ImageDraw.Draw(p)
        if r.random() < 0.3:
            pd.rectangle([8, 8, w - 8, h * 0.5], fill=(104, 96, 88, 255))
        for k in range(int(h * 0.55), h - 8, 8):
            pd.line([(8, k), (w - 10 - r.random() * 20, k)], fill=(80, 76, 72, 255), width=2)
        p = p.rotate(r.uniform(-5, 5), expand=True, resample=Image.BICUBIC)
        im.alpha_composite(p, (x, min(y, 350 - p.height)))
        d.ellipse([x + w // 2 - 4, y + 4, x + w // 2 + 4, y + 12], fill=(170, 40, 30, 255))
    return aged(im, r, 0.1, 0.0)


def pictures() -> dict[str, Image.Image]:
    r = random.Random(97)
    p = {}
    sign = lambda name, *a, **k: p.__setitem__(name, shop_sign(r, *a, **k))  # noqa: E731
    sign("sign_spices", "توابل وأعشاب", "EPICES", (176, 62, 28), (246, 214, 132), (246, 214, 132))
    sign("sign_bakery", "مخبز الأمل", "BOULANGERIE", (232, 214, 168), (124, 50, 24), (124, 50, 24), "lalezar")
    sign("sign_cafe", "مقهى الواحة", "CAFE DE L'OASIS", (18, 100, 104), (244, 226, 176), (238, 178, 62), "ruqaa", "limelight")
    sign("sign_hotel", "فندق النخيل", "HOTEL DES PALMIERS", (28, 60, 112), (242, 230, 198), (232, 176, 72), "lalezar", "limelight")
    sign("sign_garage", "ورشة إصلاح السيارات", "GARAGE - MECANIQUE", (226, 170, 44), (36, 32, 30), (150, 34, 24), "kufi")
    sign("sign_pharmacy", "صيدلية", "PHARMACIE", (232, 230, 216), (24, 108, 66), (24, 108, 66), "kufi")
    sign("sign_grocer", "مواد غذائية", "ALIMENTATION GENERALE", (40, 104, 66), (244, 232, 196), (240, 190, 80))
    sign("sign_barber", "حلاق", "COIFFEUR", (228, 220, 200), (28, 62, 120), (168, 40, 30), "lalezar", "lobster")
    sign("sign_carpets", "سجاد ومفروشات", "TAPIS", (112, 26, 34), (238, 204, 128), (238, 204, 128), "ruqaa", "limelight")
    sign("sign_cloth", "أقمشة", "TISSUS", (222, 148, 48), (74, 24, 40), (74, 24, 40), "lalezar", "lobster")
    sign("sign_pottery", "فخار", "POTERIE", (222, 204, 168), (150, 64, 32), (24, 100, 104), "ruqaa")
    sign("sign_books", "مكتبة", "LIBRAIRIE", (36, 58, 48), (236, 222, 180), (236, 222, 180), "ruqaa", "limelight")
    sign("sign_phone", "هاتف عمومي", "TELEPHONE", (24, 74, 150), (244, 240, 226), (244, 240, 226), "kufi")
    sign("sign_repair", "إصلاح أحذية", "CORDONNIER", (196, 178, 140), (66, 40, 26), (150, 46, 28), "lalezar")
    sign("sign_station", "محطة الحافلات", "GARE ROUTIERE", (232, 224, 200), (24, 58, 110), (24, 58, 110), "kufi", size=(1024, 160))
    sign("sign_police", "الشرطة", "POLICE", (22, 48, 104), (244, 240, 228), (244, 240, 228), "kufi", swash=False)
    sign("sign_school", "المدرسة الابتدائية", "ECOLE PRIMAIRE", (232, 214, 160), (30, 84, 70), (30, 84, 70), "kufi")
    sign("sign_cinema", "سينما النجمة", "CINEMA L'ETOILE", (142, 26, 28), (248, 220, 140), (248, 220, 140), "lalezar", "limelight", size=(1024, 192))
    sign("sign_news", "جرائد ومجلات", "JOURNAUX", (222, 172, 52), (36, 30, 28), (150, 34, 24))
    sign("sign_ticket", "تذاكر", "BILLETS", (24, 104, 108), (246, 236, 204), (246, 236, 204), size=(512, 128))
    p["paint_cafe"] = wall_paint(r, "شاي ومشروبات باردة", "Thé - Boissons fraîches", (26, 78, 128), (160, 48, 32))
    p["paint_tyres"] = wall_paint(r, "إطارات وزيوت", "Pneus - Vidange", (150, 36, 28), (36, 34, 34), face="kufi", latin="oswald")
    p["paint_dates"] = wall_paint(r, "تمور وزيتون", "Dattes & Olives", (30, 92, 62), (140, 62, 28))
    p["paint_hotel"] = wall_paint(r, "غرف للإيجار", "Chambres à louer", (110, 40, 34), (30, 74, 110))
    white, blue, red = (232, 226, 208), (24, 58, 118), (164, 34, 26)
    p["plate_street1"] = plate(r, [("شارع السوق", 3), ("RUE DU SOUK", 2)], blue, white, (320, 160))
    p["plate_street2"] = plate(r, [("ساحة النافورة", 3), ("PLACE DE LA FONTAINE", 2)], blue, white, (320, 160))
    p["plate_street3"] = plate(r, [("زقاق الصباغين", 3), ("PASSAGE DES TEINTURIERS", 2)], blue, white, (320, 160))
    p["plate_street4"] = plate(r, [("طريق النهر", 3), ("ROUTE DE L'OUED", 2)], blue, white, (320, 160))
    p["plate_check"] = plate(r, [("نقطة تفتيش", 4), ("POINT DE CONTROLE", 2), ("خفف السرعة", 3), ("RALENTIR", 2)], white, red, (448, 320))
    p["plate_danger"] = plate(r, [("خطر", 4), ("DANGER", 2)], (224, 168, 40), INK, (256, 192))
    p["plate_volt"] = plate(r, [("كهرباء", 3), ("HAUTE TENSION", 2)], (224, 168, 40), INK, (192, 160))
    p["plate_noentry"] = plate(r, [("ممنوع الدخول", 3), ("ENTREE INTERDITE", 2)], white, red, (320, 192))
    p["plate_road1"] = plate(r, [("الميناء 42", 3), ("LE PORT 42", 2)], blue, white, (512, 192))
    p["plate_road2"] = plate(r, [("وسط المدينة", 3), ("CENTRE VILLE", 2)], white, INK, (512, 192))
    p["plate_reception"] = plate(r, [("استقبال", 3), ("RECEPTION", 2)], (92, 56, 34), GOLD, (256, 128))
    p["plate_menu"] = plate(r, [("شاي 5", 2), ("قهوة 8", 2), ("عصير 12", 2), ("خبز 3", 2), ("حليب 6", 2)], (30, 34, 32), (224, 220, 204), (224, 352), edge=False)
    p["plate_times"] = plate(r, [("مواعيد الحافلات", 3), ("HORAIRES", 2), ("07:15   الميناء", 2), ("09:40   الجسر", 2), ("13:20   السوق", 2), ("18:05   الميناء", 2)], white, blue, (320, 416))
    for k in ("stop", "noparking", "oneway", "limit", "clock"):
        p["round_" + k] = round_sign(r, k, 224)
    p["vert_cinema"] = vertical_sign(r, "CINEMA", (142, 26, 28), (248, 220, 140))
    p["vert_hotel"] = vertical_sign(r, "HOTEL", (22, 74, 96), (244, 228, 186))
    for k in ("film1", "film2", "concert", "travel", "cola", "notice", "vote", "tv"):
        p["poster_" + k] = poster(r, k)
    for i in range(3):
        p[f"paper_{i}"] = newspaper(r)
    p["marquee"] = plate(r, [("الليلة : قطار الليل", 3), ("CE SOIR 21H  LE TRAIN DE NUIT", 2)], (238, 232, 212), (28, 24, 24), (896, 224), edge=False)
    p["board_notices"] = tag_board(r)
    for i, (n, city) in enumerate((("4 1 7 2", "٤١٧٢"), ("8 0 3 5", "٨٠٣٥"), ("2 6 9 4", "٢٦٩٤"))):
        im = board(256, 64, (226, 220, 200) if i != 1 else (24, 24, 26), INK, 3)
        ink = INK if i != 1 else (226, 220, 200)
        put(im, n, "oswald", (14, 12, 132, 52), ink, 600)
        put(im, city, "kufi", (148, 12, 242, 52), ink, 700)
        p[f"number_{i}"] = aged(im, r, 0.2, 0.05)
    p["taxi"] = plate(r, [("تاكسي  TAXI", 1)], (238, 232, 212), INK, (256, 64), edge=False)
    p["coach_name"] = stencil(r, "حافلات الصحراء", (238, 224, 190), (640, 128), "lalezar", None)
    p["coach_latin"] = stencil(r, "AUTOCARS DU DESERT", (164, 44, 28), (640, 80), "oswald", 700)
    p["van_name"] = stencil(r, "مخبز الأمل", (150, 60, 26), (448, 128), "lalezar", None)
    p["police_door"] = stencil(r, "الشرطة  POLICE", (24, 48, 104), (512, 96))
    p["stencil_flour"] = stencil(r, "دقيق 50 كغ", (70, 52, 40), (256, 96))
    p["stencil_fragile"] = stencil(r, "FRAGILE", (60, 44, 34), (256, 80), "oswald", 700)
    p["stencil_exit"] = stencil(r, "خروج  SORTIE", (164, 34, 26), (384, 96))
    p["stencil_closed"] = stencil(r, "مغلق", (164, 34, 26), (256, 128))
    p["scrawl_a"] = scrawl(r, "ارجعوا سالمين", (28, 30, 36), (512, 224))
    p["scrawl_b"] = scrawl(r, "يحيا النجم", (150, 30, 24), (448, 256))
    p["scrawl_c"] = scrawl(r, "الأسود", (22, 74, 96), (512, 224))
    p["scrawl_arrow"] = scrawl(r, "الملجأ >>", (190, 34, 24), (448, 192), "kufi")
    reds = [(112, 24, 26), (146, 34, 28), (28, 34, 66), (222, 196, 142), (206, 132, 44)]
    blues = [(28, 44, 86), (34, 62, 112), (110, 26, 28), (226, 206, 160), (190, 72, 40)]
    golds = [(176, 104, 40), (196, 132, 58), (92, 32, 28), (232, 212, 164), (28, 88, 92)]
    teals = [(20, 78, 82), (26, 100, 102), (62, 28, 34), (228, 208, 160), (204, 120, 44)]
    creams = [(206, 186, 146), (222, 204, 164), (104, 52, 34), (60, 44, 42), (166, 64, 38)]
    for i, (pal, med) in enumerate(((reds, True), (blues, True), (golds, False), (teals, True), (creams, False), (reds[::-1][1:] + [reds[0]], False))):
        p[f"rug_{i}"] = rug(r, pal, med)
    p["rug_6"] = kilim(r, [(160, 44, 30), (224, 160, 54), (226, 208, 164), (26, 62, 96), (60, 34, 36)])
    p["rug_7"] = kilim(r, [(24, 96, 98), (226, 208, 164), (200, 96, 44), (52, 36, 46), (222, 164, 66)])
    return p


# --- Foliage --------------------------------------------------------------------------------------
def leaf_poly(d, x, y, angle, length, width, fill, curl=0.0, rib=None):
    """One pointed leaf from (x, y) along `angle` (0 right, 90 up)."""
    left, right = [], []
    n = 8
    a = math.radians(angle)
    px, py = x, y
    mid = [(px, py)]
    for i in range(1, n + 1):
        a += math.radians(curl) / n
        px += math.cos(a) * length / n
        py -= math.sin(a) * length / n
        mid.append((px, py))
    for i, (mx, my) in enumerate(mid):
        t = i / n
        w = width * math.sin(math.pi * min(1, t * 0.92 + 0.04)) ** 0.8 / 2
        b = a if i == n else math.atan2(-(mid[min(i + 1, n)][1] - my), mid[min(i + 1, n)][0] - mx)
        left.append((mx - math.sin(b) * w, my - math.cos(b) * w))
        right.append((mx + math.sin(b) * w, my + math.cos(b) * w))
    d.polygon(left + right[::-1], fill=(*fill, 255))
    if rib:
        d.line(mid, fill=(*rib, 255), width=max(1, int(width * 0.07)))


def shade(c, k):
    return tuple(int(min(255, max(0, v * k))) for v in c)


def palm_frond(r, dry=False, size=(360, 1000)):
    """A date palm's leaf, its stalk at the bottom centre: stiff leaflets in
    ranks up a bowed rib."""
    s = 2
    w, h = size[0] * s, size[1] * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    greens = [(92, 112, 62), (108, 126, 70), (76, 98, 56), (122, 134, 78)] if not dry else [(168, 134, 82), (150, 114, 66), (186, 154, 98), (132, 98, 58)]
    n = 58
    for layer in (0, 1):
        for i in range(n):
            t = 0.10 + 0.90 * i / n
            y = h * (0.985 - 0.93 * t)
            x = w / 2
            ln = w * 0.54 * math.sin(math.pi * min(1.0, 0.16 + t * 0.80)) ** 0.7 * r.uniform(0.86, 1.05)
            for side in (-1, 1):
                if (i + (side > 0)) % 2 != layer or (dry and r.random() < 0.22) or r.random() < 0.02:
                    continue
                lean = 24 + 40 * t + r.uniform(-7, 7)
                a = 90 - side * (90 - lean)
                c = shade(r.choice(greens), r.uniform(0.78, 1.15) * (0.80 if layer == 0 else 1.0))
                leaf_poly(d, x, y, a, ln, 15 * s * (1 - 0.3 * t), c, curl=-side * r.uniform(4, 16), rib=shade(c, 1.22))
        if layer == 0:
            d.line([(w / 2, h), (w / 2, h * 0.05)], fill=(*((146, 142, 84) if not dry else (158, 122, 70)), 255), width=7 * s)
    d.polygon([(w / 2 - 9 * s, h), (w / 2 + 9 * s, h), (w / 2 + 1.5 * s, h * 0.06), (w / 2 - 1.5 * s, h * 0.06)], fill=(*((168, 158, 96) if not dry else (172, 136, 82)), 255))
    leaf_poly(d, w / 2, h * 0.07, 90, h * 0.065, 12 * s, shade(greens[0], 1.1))
    return im.resize(size, Image.LANCZOS)


def spray(r, size, leaves, twig, count, length, width, flowers=None, density=1.0, droop=0.0):
    """A leafy branch end: twigs forking from the bottom centre, leaves on
    them, and flowers toward the tips."""
    s = 2
    w, h = size[0] * s, size[1] * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tips = []

    def grow(x, y, a, ln, depth):
        steps = 5
        for _ in range(steps):
            a += r.uniform(-9, 9) - droop * math.cos(math.radians(a)) * 6
            nx, ny = x + math.cos(math.radians(a)) * ln / steps, y - math.sin(math.radians(a)) * ln / steps
            d.line([(x, y), (nx, ny)], fill=(*twig, 255), width=max(2, int((4 - depth) * 1.6 * s)))
            x, y = nx, ny
            tips.append((x, y, a, depth))
            if depth < 3 and r.random() < 0.75:
                grow(x, y, a + r.choice((-1, 1)) * r.uniform(24, 58), ln * 0.62, depth + 1)
    for k in range(3):
        grow(w / 2 + (k - 1) * 8 * s, h * 0.985, 90 + (k - 1) * 26, h * 0.42, 0)
    # Leaves stand off the twigs a little, so the mass closes up.
    off = length * s * 0.9
    order = [(x + r.gauss(0, off), y + r.gauss(0, off * 0.8), a, k) for x, y, a, k in (r.choice(tips) for _ in range(int(count * density)))]
    order.sort(key=lambda t: t[1])
    for i, (x, y, a, depth) in enumerate(order):
        if not (w * 0.06 < x < w * 0.94 and h * 0.05 < y):
            continue
        light = 0.68 + 0.5 * i / len(order) * r.uniform(0.8, 1.2)
        ang = a + r.choice((-1, 1)) * r.uniform(20, 95)
        ln = length * s * r.uniform(0.7, 1.15)
        ex, ey = x + math.cos(math.radians(ang)) * ln, y - math.sin(math.radians(ang)) * ln
        if not (3 < ex < w - 3 and 3 < ey < h - 3):
            continue
        if flowers and depth >= 1 and r.random() < flowers[1]:
            c = shade(r.choice(flowers[0]), r.uniform(0.80, 1.18))
            for q in range(3):
                leaf_poly(d, x, y, ang + q * 120 + r.uniform(-15, 15), ln * 0.62, ln * 0.52, shade(c, 0.88 + 0.12 * q), rib=shade(c, 0.78))
            d.ellipse([x - 2 * s, y - 2 * s, x + 2 * s, y + 2 * s], fill=(238, 224, 170, 255))
        else:
            c = shade(r.choice(leaves), light)
            leaf_poly(d, x, y, ang, ln, width * s * r.uniform(0.8, 1.15), c, curl=r.uniform(-25, 25), rib=shade(c, 1.2))
    return im.resize(size, Image.LANCZOS)


def fig_leaves(r, size=(400, 400)):
    s = 2
    w, h = size[0] * s, size[1] * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(30):
        x, y = w * r.uniform(0.2, 0.8), h * r.uniform(0.22, 0.82)
        q = w * r.uniform(0.10, 0.155)
        a0 = r.uniform(0, 360)
        c = shade(r.choice([(82, 110, 52), (98, 126, 62), (70, 96, 48), (116, 136, 72)]), 0.68 + 0.5 * i / 30)
        d.line([(w / 2, h * 0.98), (x, y)], fill=(108, 92, 72, 255), width=3 * s)
        pts = []
        for k in range(40):
            t = k / 40
            lobes = 0.42 + 0.58 * abs(math.cos(math.pi * 2.5 * t)) ** 0.6
            a = math.radians(a0 + 360 * t)
            pts.append((x + math.cos(a) * q * lobes, y - math.sin(a) * q * lobes))
        d.polygon(pts, fill=(*c, 255))
        for k in range(5):
            a = math.radians(a0 + 72 * k)
            d.line([(x, y), (x + math.cos(a) * q * 0.85, y - math.sin(a) * q * 0.85)], fill=(*shade(c, 1.25), 255), width=2 * s)
    return im.resize(size, Image.LANCZOS)


def tuft(r, colours, size=(320, 256), blades=95, seed_heads=False, width=5.0):
    s = 2
    w, h = size[0] * s, size[1] * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i in range(blades):
        x = w / 2 + r.gauss(0, 0.07) * w
        a = 90 - (x - w / 2) / w * 210 + r.gauss(0, 17)
        a = min(168, max(12, a))
        ln = h * r.uniform(0.45, 0.93) * (0.55 + 0.45 * math.sin(math.radians(a)))
        c = shade(r.choice(colours), 0.66 + 0.5 * i / blades)
        curl = (-1 if a < 90 else 1) * r.uniform(5, 42)
        leaf_poly(d, x, h - 2, a, ln, width * s * r.uniform(0.7, 1.2), c, curl=curl)
        if seed_heads and r.random() < 0.22:
            b = math.radians(a + curl * 0.5)
            leaf_poly(d, x + math.cos(b) * ln * 0.86, h - 2 - math.sin(b) * ln * 0.86, a + curl * 0.8, h * 0.13, 11 * s, shade((196, 168, 112), r.uniform(0.85, 1.1)))
    return im.resize(size, Image.LANCZOS)


def blade(r, size=(96, 420)):
    """One agave or aloe leaf, thorns down both sides."""
    s = 2
    w, h = size[0] * s, size[1] * s
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for k in range(14):
        t = 0.06 + 0.8 * k / 14
        half = w * 0.40 * (1 - t ** 2.2)
        y = h * (1 - t)
        for side in (-1, 1):
            d.polygon([(w / 2 + side * half * 0.9, y + 9), (w / 2 + side * (half + 7 * s), y - 8), (w / 2 + side * half * 0.9, y - 9)], fill=(150, 98, 60, 255))
    for k in range(24):
        f = 1 - k / 24
        half = [(w / 2 + side * w * 0.40 * f * (1 - t ** 2.2), h * (1 - 0.985 * t)) for side in (-1, 1) for t in np.linspace(0, 1, 16)]
        pts = half[:16] + half[16:][::-1]
        d.polygon(pts, fill=(*shade((110, 140, 118), 0.80 + 0.40 * k / 24), 255))
    return im.resize(size, Image.LANCZOS)


def greens() -> dict[str, Image.Image]:
    r = random.Random(53)
    bush = [(74, 104, 50), (90, 120, 58), (62, 90, 46), (112, 132, 70)]
    magenta = [(196, 34, 110), (214, 58, 128), (170, 24, 92), (226, 92, 150)]
    coral = [(222, 92, 52), (232, 120, 72), (204, 70, 40)]
    olive = [(110, 122, 88), (134, 142, 108), (92, 106, 74), (158, 162, 130)]
    straw = [(186, 158, 100), (168, 138, 82), (204, 178, 122), (142, 118, 70)]
    g = {
        "palm_a": palm_frond(r), "palm_b": palm_frond(r), "palm_dry": palm_frond(r, dry=True),
        "boug_a": spray(r, (420, 420), bush, (98, 76, 54), 1250, 23, 18, (magenta, 0.70)),
        "boug_b": spray(r, (420, 420), bush, (98, 76, 54), 1250, 23, 18, (magenta, 0.34)),
        "boug_c": spray(r, (420, 420), bush, (98, 76, 54), 1150, 23, 18, (coral, 0.60)),
        "olive_a": spray(r, (420, 420), olive, (112, 98, 80), 1000, 32, 8.5),
        "olive_b": spray(r, (420, 420), olive, (112, 98, 80), 800, 32, 8.5),
        "fig": fig_leaves(r),
        "pot_a": spray(r, (320, 320), bush, (92, 86, 54), 620, 20, 17, ([(196, 34, 28), (216, 60, 42)], 0.22)),
        "pot_b": spray(r, (320, 320), [(92, 122, 66), (120, 146, 80), (74, 104, 58)], (92, 86, 54), 620, 26, 12),
        "grass_dry": tuft(r, straw, seed_heads=True), "grass_dry_b": tuft(r, straw, blades=60, width=4.0),
        "grass_green": tuft(r, [(104, 122, 62), (128, 138, 76), (158, 150, 90)]),
        "scrub": spray(r, (420, 320), [(136, 130, 88), (154, 142, 96), (112, 112, 72)], (120, 96, 70), 900, 12, 6),
        "twigs": spray(r, (320, 320), [(140, 112, 74)], (126, 98, 68), 60, 12, 5),
        "blade": blade(r),
        "vine": spray(r, (320, 420), bush, (92, 80, 54), 800, 24, 20, droop=0.0),
    }
    return g


# --- Packing -----------------------------------------------------------------------------------------
def pack(images, width, height, pad=6):
    """Skyline packing, biggest first: {name: (x, y)}."""
    place = {}
    step = 8
    sky = [0] * (width // step)
    for name in sorted(images, key=lambda n: (-images[n].height, -images[n].width, n)):
        w, h = images[name].size
        cells = math.ceil((w + 2 * pad) / step)
        best = min((max(sky[i:i + cells]), i) for i in range(len(sky) - cells + 1))
        y, i = best
        if y + h + 2 * pad > height:
            raise SystemExit(f"the atlas is full at {name}")
        sky[i:i + cells] = [y + h + 2 * pad] * cells
        place[name] = (i * step + pad, y + pad)
    print(f"  atlas {width} x {height}: filled to {max(sky)}")
    return place


def bleed(im, rounds=5):
    """Grows colour into the clear pixels round each shape, so mipmaps and
    filtering never fetch black."""
    base = im
    for k in range(rounds):
        soft = im.filter(ImageFilter.GaussianBlur(2 + 3 * k))
        a = np.asarray(soft, dtype=np.float32)
        premult = np.asarray(Image.merge("RGBA", [*(Image.fromarray((np.asarray(im)[..., c].astype(np.float32) * np.asarray(im)[..., 3] / 255).astype(np.uint8)) for c in range(3)), im.getchannel("A")]).filter(ImageFilter.GaussianBlur(2 + 3 * k)), dtype=np.float32)
        rgb = premult[..., :3] / np.maximum(premult[..., 3:4], 1.0) * 255
        src = np.asarray(im, dtype=np.float32)
        solid = src[..., 3:4] > 40
        known = premult[..., 3:4] > 2
        out = np.where(solid, src[..., :3], np.where(known, rgb, src[..., :3]))
        im = Image.fromarray(np.dstack([out, np.where(solid | known, 255, 0)]).clip(0, 255).astype(np.uint8), "RGBA")
        del a
    out = np.asarray(im).copy()
    seen = out[..., 3] > 0
    mean = out[seen][:, :3].mean(0)
    out[~seen, :3] = mean
    out[..., 3] = np.asarray(base.getchannel("A"))
    return Image.fromarray(out, "RGBA")


def build(only=None) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    rects = json.loads(RECTS.read_text()) if RECTS.exists() else {}
    for name, make, size in (("atlas", pictures, (4096, 2816)), ("foliage", greens, (2048, 2048))):
        if only and name not in only:
            continue
        print(name)
        images = make()
        place = pack(images, *size)
        sheet = Image.new("RGBA", size, (0, 0, 0, 0))
        table = {}
        for key, (x, y) in place.items():
            im = images[key]
            sheet.paste(im, (x, y))
            table[key] = [round((x + 0.5) / size[0], 5), round((y + 0.5) / size[1], 5), round((x + im.width - 0.5) / size[0], 5), round((y + im.height - 0.5) / size[1], 5), round(im.width / im.height, 4)]
        sheet = bleed(sheet)
        if name == "foliage":
            sheet = ImageEnhance.Color(sheet).enhance(0.95)
        sheet.save(OUT / f"{name}.png", optimize=True)
        rects[name] = table
    lines = [f'"{k}": {{\n' + ",\n".join(f'"{n}": {json.dumps(v)}' for n, v in t.items()) + "\n}" for k, t in rects.items()]
    RECTS.write_text("{\n" + ",\n".join(lines) + "\n}\n")
