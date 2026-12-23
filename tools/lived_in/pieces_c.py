"""The third batch, out of doors: what lies on the quay and hangs from lines,
wheels, and the gulls."""

from __future__ import annotations

import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector

from lived_in import palette as p
from lived_in import shapes as s
from lived_in.looks import look
from lived_in.pieces_a import FLOAT, TAU, bead, bvh, chain, coil, draped, drop, fish_box
from lived_in.pieces_b import ring, rod
from lived_in.strips import HEMP, PLAIN

WHITE = (0.55, 0.54, 0.49)


# Stacked and leaning -----------------------------------------------------------------


def sack(seed, look_, tint=(1, 1, 1), l=0.78, w=0.46, h=0.20, tris=520):
    """A full hessian sack lying down, its mouth tied at +x, sagging."""
    rng = np.random.default_rng(seed)
    q = rng.uniform(0, TAU, (6, 2))
    f = rng.uniform(4, 12, (6, 2))
    n, m = 18, 14

    def skin(u, v):
        x = 2 * u - 1
        a = v * TAU
        end = (1 - abs(x) ** 3.2) ** 0.45 if x < 0 else (1 - abs(x) ** 2.4) ** 0.62
        end = max(end, 0.05 if x < 0 else 0.16)
        y, z = math.cos(a), math.sin(a)
        flat = 0.42 if z < 0 else 1.0
        lump = 1 + 0.045 * sum(math.sin(x * g[0] + a * round(g[1] / 4) + r[0]) for g, r in zip(f, q)) * end
        gather = 1 + 0.10 * max(0, x) ** 2 * math.sin(a * 6 + q[0][0])
        corner = 1 + 0.16 * abs(x) ** 6 * abs(y)
        return x * l / 2 * corner, y * w / 2 * end * lump * gather, z * h * 0.62 * end * lump * flat + h * 0.30 + 0.02 * x

    obj = s.sheet(look_, skin, n, m, (l * 1.2, w * 2.2), tint, angle=70, wrap=False)
    ear = s.curve([(l / 2 - 0.01, 0, h * 0.33), (l / 2 + 0.04, 0.01, h * 0.34), (l / 2 + 0.10, 0.02, h * 0.18)], count=5)
    tuft = s.rope(look_, ear, 0.085, 8, taper=[0.65, 0.62, 0.8, 1.15, 1.35], tint=tint, flat=0.7)
    tie = s.rope(p.ROPE(), [(l / 2 + 0.008, 0.034 * math.cos(a), h * 0.335 + 0.028 * math.sin(a)) for a in np.linspace(0, TAU, 8, endpoint=False)], 0.010, 5, HEMP, closed=True)
    return [obj, tuft, tie]


def sack_pile():
    """Six sacks of salt or meal stacked against something, one slumped off."""
    hemp = p.cloth("hessian", "hessian_380", (0.215, 0.145, 0.078), size=0.30, chroma=0.7, bump=1.4, dirt=0.8, wrinkle=0.45, spots=(0.10, 0.066, 0.036), spot=0.3, spot_wave=0.12)
    parts = []
    for k, (at, turn, seed) in enumerate((((-0.02, 0.22, 0.0), (0, 0, 2), 1), ((0.03, -0.24, 0.0), (0, 0, 184), 2), ((0.0, 0.23, 0.165), (0, 0, 176), 3),
                                          ((0.02, -0.20, 0.160), (3, 0, 8), 4), ((-0.03, 0.05, 0.325), (0, 2, 95), 5), ((0.52, -0.30, 0.045), (0, 28, -52), 6))):
        parts += [s.move(q, at, turn) for q in sack(seed, hemp)]
    lo, _ = s.bounds(parts)
    return [s.move(q, (0, 0, -lo[2] - 0.004)) for q in parts]


def oars_leaning():
    """Three oars and a broken one against a wall, 2.6 m; the wall is behind
    them, its foot at the origin."""
    wood, parts = look("oar", "stained_pine", (0.150, 0.082, 0.038), chroma=0.5, size=0.8, rough=0.45, worn=(0.23, 0.175, 0.115), wear=0.5, spots=(0.13, 0.11, 0.085), spot=0.3, spot_wave=0.12), []
    band = p.painted("oarband", (0.13, 0.022, 0.016), wear=0.5)
    leather = look("oarleather", "brown_leather", (0.06, 0.03, 0.015), chroma=0.5, size=0.3, rough=0.6, worn=(0.14, 0.08, 0.05), wear=0.4)
    rng = random.Random(9)
    for k, (x, long, roll, up) in enumerate(((-0.26, 2.6, 4, True), (-0.05, 2.62, -3, True), (0.17, 2.5, -7, False), (0.36, 1.35, 6, True))):
        shaft = long - 0.72 if up and k < 3 else long - 0.60
        own = [s.rope(wood, [(0, 0, 0.0), (0, 0, 0.13), (0, 0, 0.16), (0, 0, shaft * 0.6), (0, 0, shaft)], 0.046, 8, taper=[0.62, 0.66, 1.0, 1.0, 0.82], weight=0.8)]
        blade = []
        for z, w in ((0, 0.020), (0.10, 0.035), (0.30, 0.066), (0.62, 0.075), (0.70, 0.068), (0.72, 0.050)):
            blade.append((w, z))
        outline = blade + [(-w, z) for w, z in reversed(blade)]
        if k == 3:  # snapped at the blade
            outline = [(0.020, 0), (0.035, 0.10), (0.055, 0.22), (0.030, 0.19), (0.010, 0.26), (-0.012, 0.21), (-0.030, 0.30), (-0.060, 0.25), (-0.035, 0.10), (-0.020, 0)]
        q = s.plate(wood, outline, 0.015, (0, 0, 0), bevel=0.004, grain="y")
        own.append(s.move(s.move(q, turn=(90, 0, 0)), (0, 0.0075, shaft - 0.02)))
        own.append(rod(leather, (0, 0, shaft * 0.33), (0, 0, shaft * 0.33 + 0.26), 0.052, 8))
        own.append(rod(band, (0, 0, shaft * 0.86), (0, 0, shaft * 0.86 + 0.09), 0.043, 8))
        lean = 9 + rng.uniform(-1.5, 2)
        if not up:
            for q in own:
                s.move(s.move(q, turn=(180, 0, 0)), (0, 0, long - 0.02))
        for q in own:
            s.move(q, turn=(-lean, roll, 0))
        lo, hi = s.bounds(own)
        parts += [s.move(q, (x, -hi[1] - 0.004, -lo[2])) for q in own]
    return parts


def boat_hook():
    """A 2.4 m boat hook leaning by the door; the wall is behind it, its foot
    at the origin."""
    wood, iron = p.driftwood(), p.iron(rust=0.6)
    own = [rod(wood, (0, 0, 0), (0, 0, 2.16), 0.036, 8), s.rope(iron, [(0, 0, 2.08), (0, 0, 2.24), (0, 0, 2.40)], 0.040, 8, taper=[1.0, 0.75, 0.30]),
           s.rope(iron, s.curve([(0, 0, 2.22), (0.045, 0, 2.25), (0.085, 0, 2.21), (0.092, 0, 2.14), (0.075, 0, 2.10)], count=9), 0.022, 7, taper=[1, 1, 0.95, 0.9, 0.85, 0.8, 0.7, 0.5, 0.25]),
           rod(p.painted("white", WHITE, wear=0.55), (0, 0, 0.0), (0, 0, 0.62), 0.0375, 8)]
    for q in own:
        s.move(q, turn=(-9, 3, 0))
    lo, hi = s.bounds(own)
    return [s.move(q, (0, -hi[1] - 0.004, -lo[2])) for q in own]


# Hung out --------------------------------------------------------------------------


def fishing_floats_string():
    """Glass and cork floats in their nets on one rope, for a wall or a beam:
    the hook is at the origin, the bunch hangs 1.15 m."""
    parts, rng = [], random.Random(8)
    glass = {n: look(f"float_{n}", None, c, rough=0.07, patchy=0.35, patch=0.05, dirt=0.4, grime=(0.09, 0.085, 0.07), soft=0.0)
             for n, c in (("green", (0.010, 0.060, 0.040)), ("brown", (0.055, 0.020, 0.005)), ("blue", (0.012, 0.045, 0.075)))}
    parts.append(s.rope(p.rusty(), s.curve([(0, 0, 0.0), (0, -0.06, 0.0), (0, -0.095, 0.004), (0, -0.10, 0.04)], count=6), 0.011, 6))
    line = s.curve([(0, -0.085, 0.004), (0.004, -0.10, -0.25), (-0.006, -0.11, -0.65), (0, -0.10, -1.12)], count=12)
    parts.append(s.rope(p.ROPE(), line, 0.013, 6, HEMP))
    spots = [(-0.02, -0.22, 0.085, "green"), (0.085, -0.40, 0.062, "brown"), (-0.075, -0.47, 0.070, "blue"), (0.055, -0.63, 0.095, "green"), (-0.085, -0.76, 0.060, "green"), (0.045, -0.90, 0.075, "brown"), (-0.045, -1.03, 0.066, "blue")]
    for x, z, r, colour in spots:
        c = np.array([x, -r - 0.012 - 0.02 * (r < 0.07), z])
        parts.append(s.turned(glass[colour], [(0, -r)] + [(r * math.sin(a), -r * math.cos(a)) for a in np.linspace(0.3, math.pi - 0.3, 9)] + [(0, r)], 16, tuple(c), weight=0.9))
        # Its net: loops over the poles, twisted a little.
        for k in range(4):
            a0 = k * math.pi / 4
            loop = [c + 1.02 * r * np.array([math.sin(b) * math.cos(a0 + 0.35 * math.cos(b)), math.sin(b) * math.sin(a0 + 0.35 * math.cos(b)), math.cos(b)]) for b in np.linspace(0, TAU, 12, endpoint=False)]
            parts.append(s.rope(p.ROPE(), loop, 0.0055, 3, HEMP, closed=True))
        top = c + np.array([0, 0, r])
        i = int(np.argmin(np.abs(line[:, 2] - (z + r + 0.05))))
        parts.append(s.rope(p.ROPE(), s.curve([top, (top + line[i]) / 2 + np.array([0, -0.006, 0]), line[i]], count=4), 0.008, 4, HEMP))
    for k in range(3):
        parts.append(bead(FLOAT(), 0.036, (rng.uniform(-0.03, 0.03), -0.10, -1.14 - k * 0.055), (0.55, 0.30, 0.12), long=0.7, sides=9))
    parts.append(rod(p.ROPE(), (0, -0.10, -1.10), (0, -0.10, -1.32), 0.010, 5, strip=HEMP))
    return parts


def washing_line():
    """Five metres of washing, wet through: the ends are at (-2.5, 0) and (2.5,
    0) from the origin, the clothes fall about 1 m."""
    parts, rng = [], np.random.default_rng(3)
    line = lambda x: -0.17 * (1 - (x / 2.5) ** 2) - 0.012 * math.cos(x * 6)  # noqa: E731
    parts.append(s.rope(p.ROPE(), [(x, 0, line(x)) for x in np.linspace(-2.5, 2.5, 34)], 0.009, 5, PLAIN, tint=(0.75, 0.78, 0.74)))
    peg, wind = p.pine(), 0.10

    def piece(look_, x0, wide, long, flare=1.0, seed=0, n=12, m=10, pegs=(0.04, 0.96), at=0.0, tint=(1, 1, 1), sag=0.02, bias=0.0, folds=1.0):
        q = np.random.default_rng(seed).uniform(0, TAU, 6)

        def hang(u, v):
            x = x0 + (u - 0.5) * wide * (1 + (flare - 1) * v)
            between = math.sin(min(1, max(0, (u - pegs[0]) / max(1e-6, pegs[1] - pegs[0]))) * math.pi)
            z = line(x0 + (u - 0.5) * wide) - sag * between - v * long - at
            t = v + at
            y = wind * t**1.4 * (1 + 0.3 * math.sin(q[0] + x0)) + folds * (0.028 * math.sin(u * TAU * 1.6 + q[1] + t) + 0.018 * math.sin(u * TAU * 3.3 + q[2])) * min(1, 0.15 + t * 1.6)
            return x + bias * v + 0.01 * math.sin(v * 5 + q[3]), y, z

        parts.append(s.sheet(look_, hang, n, m, (wide * 1.05, long), tint, angle=80, weight=0.75))
        if at == 0:
            for u in pegs:
                x, y, z = hang(u, 0)
                parts.append(s.box(peg, (0.011, 0.012, 0.075), (x, 0, line(x) - 0.045), (0, rng.uniform(-6, 6), 0), bevel=0.002, weight=0.8))
        return hang

    sheet_ = p.cloth("sheet", "rough_linen", (0.40, 0.39, 0.35), size=0.5, chroma=0.1, dirt=0.15, wrinkle=0.3)
    shirt = p.cloth("shirt", "rough_linen", (0.13, 0.17, 0.215), size=0.3, chroma=0.3, dirt=0.2, wrinkle=0.35)
    denim = p.cloth("denim", "denim_fabric_05", (0.028, 0.042, 0.075), size=0.25, chroma=0.3, dirt=0.3, wrinkle=0.45)
    wool = p.cloth("gansey", "knitted_fleece", (0.016, 0.024, 0.045), size=0.18, chroma=0.2, dirt=0.3, wrinkle=0.3)
    red = p.cloth("scarf", "knitted_fleece", (0.17, 0.028, 0.022), size=0.2, dirt=0.4)
    piece(sheet_, -1.62, 1.15, 0.98, seed=1, n=18, m=12, pegs=(0.03, 0.97), sag=0.05)

    def garment(look_, x0, panels, pegs, seed, thick=0.022):
        """Clothes cut as one: every panel is four corners (x, fall) from its
        top left, clockwise, sharing edges with the next. All of it hangs in one
        set of folds, front and back, so nothing gaps."""
        q = np.random.default_rng(seed).uniform(0, TAU, 6)

        def hang(x, t, puff):
            blown = wind * t**1.4 + 0.024 * min(1, 0.2 + t * 1.6) * (math.sin(x * 15 + q[0] + t) + 0.55 * math.sin(x * 34 + q[1] - 2 * t)) + 0.006 * math.sin(t * 19 + q[2] + x * 9)
            nearest = min(abs(x - k) for k in pegs)
            return x0 + x + 0.008 * math.sin(t * 6 + q[3]), blown + puff, line(x0 + x) - t - 0.05 * min(nearest, 0.2) * max(0, 1 - t * 4)

        for a, b, c, d, n, m in panels:
            a, b, c, d = (np.array(k, float) for k in (a, b, c, d))
            for side in (-1, 1):
                def cloth(u, v, side=side, a=a, b=b, c=c, d=d):
                    u = 1 - u if side < 0 else u
                    x, t = (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v
                    return hang(x, t, side * thick * math.sin(u * math.pi) ** 0.6 * min(1, 0.15 + t * 5))
                size = (float(np.linalg.norm(b - a) + np.linalg.norm(c - d)) / 2, float(np.linalg.norm(d - a) + np.linalg.norm(c - b)) / 2)
                parts.append(s.sheet(look_, cloth, n, m, size, angle=80, weight=0.75))
        for x in pegs:
            parts.append(s.box(peg, (0.011, 0.012, 0.075), (x0 + x, 0, line(x0 + x) - 0.045), (0, rng.uniform(-6, 6), 0), bevel=0.002, weight=0.8))

    def top(look_, x0, half, long, sleeve, seed):
        """A shirt or a gansey by its shoulders."""
        body = [((-half, 0.03), (half, 0.03), (half + 0.012, 0.25), (-half - 0.012, 0.25), 10, 3), ((-half - 0.012, 0.25), (half + 0.012, 0.25), (half + 0.03, long), (-half - 0.03, long), 10, 6)]
        for k in (-1, 1):
            arm = [(k * half, 0.03), (k * (half + 0.012), 0.25), (k * (half + 0.055), sleeve), (k * (half + 0.155), sleeve - 0.025)]
            body.append((*(arm if k < 0 else (arm[1], arm[0], arm[3], arm[2])), 4, 7))
        garment(look_, x0, body, (-half * 0.85, half * 0.85), seed)

    top(shirt, -0.62, 0.215, 0.74, 0.60, 2)
    # Working trousers by the waist.
    garment(denim, 0.10, [((-0.20, 0), (0.20, 0), (0.235, 0.29), (-0.235, 0.29), 10, 4), ((-0.235, 0.29), (0, 0.29), (-0.025, 1.0), (-0.225, 0.99), 6, 8), ((0, 0.29), (0.235, 0.29), (0.235, 0.98), (0.04, 1.0), 6, 8)], (-0.17, 0.17), 6)
    # The gansey, heavy with water.
    top(wool, 0.82, 0.235, 0.66, 0.60, 12)
    for k, x in enumerate((1.36, 1.50, 1.68, 1.82)):
        piece(red if k < 2 else wool, x, 0.095, 0.30, 0.95, seed=20 + k, n=4, m=5, pegs=(0.5, 0.5), sag=0, folds=0.6)
    piece(sheet_, 2.16, 0.46, 0.62, seed=30, n=8, m=7, tint=(0.8, 0.62, 0.50))
    return parts


# On the quay ------------------------------------------------------------------------


def life_ring_board():
    """The harbour's life ring on its board, 0.8 x 1.0 m; the board's middle is
    at the origin."""
    board = look("signboard", "stained_pine", (0.50, 0.50, 0.46), chroma=0.0, contrast=0.35, size=0.9, rough=0.55, bump=0.7, prn="life_ring_board", prn_wear=0.25, worn=(0.24, 0.21, 0.17), wear=0.45,
                 wear_at=0.006, spots=(0.27, 0.235, 0.18), spot=0.12, spot_wave=0.05, dirt=0.7)
    parts = [s.box(board, (0.80, 0.022, 1.00), (0, -0.030, -0.5), bevel=0.003, prn="front", grain="z")]
    for z in (-0.34, 0.30):
        parts.append(s.box(p.driftwood(), (0.74, 0.02, 0.07), (0, -0.010, z), weight=0.6))
    parts.append(s.box(p.driftwood(), (0.86, 0.075, 0.03), (0, -0.045, 0.505), (8, 0, 0), bevel=0.004))
    ring_ = look("ring_white", None, (0.52, 0.50, 0.45), rough=0.55, patchy=0.15, worn=(0.3, 0.27, 0.22), wear=0.35, dirt=0.7, spots=(0.24, 0.21, 0.16), spot=0.2, spot_wave=0.06)
    red = look("ring_red", None, (0.36, 0.040, 0.016), rough=0.55, patchy=0.2, worn=(0.42, 0.13, 0.08), wear=0.35, dirt=0.6)
    c, R, d = np.array([0, -0.085, -0.02]), 0.305, 0.115
    for k in range(4):
        a0 = k * TAU / 4 + math.pi / 4
        for look_, a, b in ((red, a0 - 0.24, a0 + 0.24), (ring_, a0 + 0.24, a0 + TAU / 4 - 0.24)):
            n = 4 if look_ is red else 9
            path = [c + R * np.array([math.cos(q), 0, math.sin(q)]) for q in np.linspace(a, b, n)]
            parts.append(s.rope(look_, path, d * (1.02 if look_ is red else 1.0), 12, ends=False, flat=0.72))
        # The grab line, looped from band to band.
        a = np.linspace(a0, a0 + TAU / 4, 9)
        loop = [c + (R + 0.062 + 0.030 * math.sin((q - a0) * 2)) * np.array([math.cos(q), 0, math.sin(q)]) + np.array([0, 0, -0.022 * math.sin((q - a0) * 2)]) for q in a]
        parts.append(s.rope(p.ROPE(), loop, 0.010, 5, HEMP))
    iron = p.iron(rust=0.6)
    for x in (-0.09, 0.09):
        parts.append(s.rope(iron, s.curve([(x, -0.035, 0.205), (x, -0.13, 0.20), (x, -0.155, 0.22), (x, -0.150, 0.255)], count=7), 0.014, 6))
    hank = coil(5, 0.085, 0.075, 0.011, 0, 0.030, 4, wobble=0.004, steps=14)
    hank = np.stack([hank[:, 0] * 0.8, -0.05 - hank[:, 2], hank[:, 1] * 1.25], 1) + np.array([0.0, 0, -0.03])
    parts.append(s.rope(p.ROPE(), hank, 0.011, 5, PLAIN, tint=(0.80, 0.30, 0.05)))
    parts.append(rod(iron, (0, -0.035, 0.066), (0, -0.115, 0.074), 0.012, 6))
    return parts


def anchor_old():
    """An Admiralty anchor, 1.6 m, laid as they lie: on its stock and one
    fluke."""
    rust, own = p.rusty(), []
    own.append(s.rope(rust, [(0, 0, 0.0), (0, 0, 0.25), (0, 0, 0.8), (0, 0, 1.35), (0, 0, 1.60)], 0.095, 8, taper=[1.15, 1.0, 0.85, 0.78, 0.8], twist=0.0))
    arms = s.curve([(-0.52, 0, 0.42), (-0.40, 0, 0.17), (-0.20, 0, 0.03), (0, 0, -0.01), (0.20, 0, 0.03), (0.40, 0, 0.17), (0.52, 0, 0.42)], count=17)
    own.append(s.rope(rust, arms, 0.105, 8, taper=[0.35, 0.55, 0.68, 0.78, 0.86, 0.93, 1.0, 1.08, 1.12, 1.08, 1.0, 0.93, 0.86, 0.78, 0.68, 0.55, 0.35]))
    for side in (-1, 1):
        palm = s.plate(rust, [(0, 0.17), (0.085, 0.05), (0.095, -0.10), (0.05, -0.15), (-0.05, -0.15), (-0.095, -0.10), (-0.085, 0.05)], 0.022, bevel=0.005)
        s.move(palm, turn=(0, -90, 0))
        s.move(palm, turn=(90, 0, 0))
        s.move(palm, turn=(0, side * 27, 0))
        own.append(s.move(palm, (side * 0.415, 0, 0.29)))
    stock = s.rope(rust, [(0, -0.72, 1.40), (0, -0.70, 1.40), (0, 0, 1.40), (0, 0.62, 1.40), (0.03, 0.71, 1.40), (0.11, 0.735, 1.40)], 0.058, 8, taper=[0.8, 0.9, 1.15, 0.9, 0.85, 0.7])
    own.append(stock)
    for y in (-0.735, ):
        own.append(bead(rust, 0.048, (0, y, 1.40), hole=0.1, turn=(90, 0, 0)))
    own.append(s.move(s.rope(rust, ring((0, 0, 0.085), 0.095, "x", 14), 0.028, 7, closed=True), (0, 0, 1.575), (0, 48, 0)))
    return rest(own)


def rest(parts):
    """Lays `parts` on the ground as they would come to rest: on the face of
    their hull that holds their middle lowest."""
    points = np.concatenate([s.points(q) for q in parts])
    hull = bmesh.new()
    for co in points:
        hull.verts.new(co)
    found = bmesh.ops.convex_hull(hull, input=hull.verts)["geom"]
    middle = np.mean([s.points(q).mean(0) * len(q.data.vertices) for q in parts], 0) * len(parts) / len(points)
    best = None
    for face in found:
        if not isinstance(face, bmesh.types.BMFace) or face.calc_area() < 1e-4:
            continue
        a, b, c = (np.array(v.co) for v in face.verts)
        n = np.cross(b - a, c - a)
        n /= np.linalg.norm(n)
        high = float((middle - a) @ n)
        n, high = (-n, -high) if high < 0 else (n, high)  # n points in, up
        foot = middle - n * high
        sides = [float(np.cross(q - o, foot - o) @ n) for o, q in ((a, b), (b, c), (c, a))]
        if (min(sides) >= 0 or max(sides) <= 0) and (best is None or high < best[0]):
            best = (high, n)
    hull.free()
    up = Vector(best[1]).rotation_difference(Vector((0, 0, 1))).to_matrix()
    for q in parts:
        s.set_points(q, s.points(q) @ np.array(up).T)
    lo, hi = s.bounds(parts)
    return [s.move(q, (-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2] - 0.006)) for q in parts]


def chain_heap():
    """Stud-size mooring chain dumped in a heap, 0.9 m across."""
    rust, rng = p.rusty(), np.random.default_rng(17)
    wire, path = 0.034, []
    a = 0.0
    for r0, r1, z, n in ((0.31, 0.27, 0.0, 11), (0.17, 0.10, 0.005, 7), (0.24, 0.27, 0.060, 10), (0.20, 0.08, 0.075, 7), (0.16, 0.20, 0.125, 8), (0.09, 0.03, 0.150, 5)):
        for k in range(n):
            r = (r0 + (r1 - r0) * k / n) * rng.uniform(0.86, 1.14)
            path.append((r * math.cos(a) * 1.25, r * math.sin(a), 0.034 + z + 0.030 * rng.random()))
            a += TAU / n * 1.06
    tail = [(0.30, -0.32, 0.05), (0.50, -0.42, 0.034), (0.66, -0.30, 0.034), (0.74, -0.08, 0.034)]
    path = tail[::-1] + path
    links = chain(path, wire, rust, sides=4, segs=8, weight=0.45)
    out = []
    for q in links:
        c = s.points(q).mean(0)
        s.move(q, -c)
        s.move(q, c, tuple(rng.uniform(-14, 14, 3)))
        lo, _ = s.bounds([q])
        out.append(s.move(q, (0, 0, max(0.0, 0.002 - lo[2]))))
    return out


def tarp_over_pile():
    """A tarpaulin roped down over boxes, sagging, water lying in it: 2.3 x 1.6 x
    1.05 m."""
    tarp = look("tarp", "terlenka", (0.030, 0.052, 0.040), chroma=0.05, size=0.5, rough=0.30, bump=0.8, patchy=0.3, patch=0.35, worn=(0.10, 0.12, 0.10), wear=0.2, dirt=0.9, dirt_at=0.10,
                spots=(0.055, 0.066, 0.052), spot=0.3, spot_wave=0.22, spot_rough=0.55, soft=0.0, wrinkle=0.55)
    solid = [s.box(p.pine(), size, at, (0, 0, turn), bevel=0.02) for size, at, turn in (
        ((0.95, 0.75, 0.62), (-0.55, 0.05, 0), 3), ((0.75, 0.80, 0.95), (0.30, 0.10, 0), -5), ((0.5, 0.5, 0.42), (0.88, -0.18, 0), 14), ((0.45, 0.4, 0.28), (-0.45, 0.05, 0.62), 25), ((0.6, 0.35, 0.3), (-0.2, -0.48, 0), 4))]
    cloth = draped(tarp, solid, 3.9, 3.5, 72, 4, (1, 1, 1), 3200, slack=0.93, height=1.10, tile=1.0, bend=0.5, frames=70, mass=0.6)
    top = bvh([cloth])
    parts = [cloth]
    for a, b in (((-0.72, -1.25), (-0.60, 1.2)), ((0.34, -1.25), (0.42, 1.25))):
        run = []
        for t in np.linspace(0, 1, 44):
            x, y = a[0] + (b[0] - a[0]) * t + 0.02 * math.sin(t * 9), a[1] + (b[1] - a[1]) * t
            run.append((x, y, max(drop(top, x, y), 0.0) + 0.010))
        run = np.array(run)
        z = run[:, 2].copy()
        for _ in range(30):  # pulled tight: bridges the dips
            z[1:-1] = np.maximum(z[1:-1], (z[:-2] + z[2:]) / 2 - 0.004)
        run[:, 2] = z
        parts.append(s.rope(p.ROPE(), run, 0.014, 5, HEMP))
    for q in solid:
        bpy.data.objects.remove(q, do_unlink=True)
    stone = look("ballast", None, (0.085, 0.082, 0.075), rough=0.95, patchy=0.5, patch=0.03, worn=(0.13, 0.125, 0.115), wear=0.4)
    for x, y, r in ((-0.95, -0.95, 0.11), (0.95, -0.85, 0.13), (1.05, 0.75, 0.10)):
        rock = s.turned(stone, [(0, -r * 0.6), (r * 0.8, -r * 0.45), (r, 0), (r * 0.75, r * 0.5), (0, r * 0.62)], 8, (x, y, max(drop(top, x, y), 0) + r * 0.45), (12, -9, 40), squash=(1.25, 0.85))
        co = s.points(rock)
        s.set_points(rock, co + np.random.default_rng(int(r * 100)).normal(0, r * 0.06, co.shape))
        s.smooth(rock, 25)
        parts.append(rock)
    return parts


# Wheels ------------------------------------------------------------------------------


def _wheel(c, r, tyre, rim, spokes, hub, wire, lean=0.0):
    parts = [s.rope(tyre, ring(c, r - 0.018, "y", 32), 0.036, 6, closed=True, weight=0.7), s.rope(rim, ring(c, r - 0.040, "y", 32), 0.022, 4, closed=True, weight=0.6)]
    parts.append(rod(hub, np.array(c) + (0, -0.045, 0), np.array(c) + (0, 0.045, 0), 0.034, 8))
    for k in range(spokes):
        a = k * TAU / spokes
        b = a + (0.32 if k % 2 else -0.32)
        side = 0.032 if k % 4 < 2 else -0.032
        parts.append(rod(hub, np.array(c) + (0.018 * math.cos(b), side, 0.018 * math.sin(b)), np.array(c) + ((r - 0.045) * math.cos(a), 0, (r - 0.045) * math.sin(a)), wire, 3, ends=False, weight=0.5))
    return parts


def bicycle_leaning():
    """The postmistress's roadster, against a wall; the wall is behind it, its
    foot at the origin. 1.75 m long."""
    black = look("bike", "green_metal_rust", (0.016, 0.022, 0.020), chroma=0.1, size=0.5, rough=0.32, spots=p.RUST, spot=0.22, spot_wave=0.03, worn=(0.10, 0.055, 0.03), wear=0.35)
    metal, rubber_ = look("chrome", None, (0.33, 0.32, 0.30), rough=0.3, metal=0.9, patchy=0.3, patch=0.02, spots=p.RUST, spot=0.36, spot_wave=0.02), p.rubber()
    leather = look("saddle", "brown_leather", (0.055, 0.024, 0.011), chroma=0.5, size=0.3, rough=0.45, worn=(0.14, 0.075, 0.04), wear=0.5)
    r, rear, front = 0.345, (-0.56, 0, 0.345), (0.55, 0, 0.345)
    own = _wheel(rear, r, rubber_, metal, 20, metal, 0.0028) + _wheel(front, r, rubber_, metal, 20, metal, 0.0028)
    bb, seat, head, head2 = np.array([-0.10, 0, 0.29]), np.array([-0.27, 0, 0.80]), np.array([0.31, 0, 0.86]), np.array([0.345, 0, 0.70])
    tube = lambda a, b, d=0.028: own.append(rod(black, a, b, d, 8, weight=0.8))  # noqa: E731
    tube(bb, seat, 0.030), tube(seat + (0.01, 0, -0.03), head + (0.005, 0, -0.02)), tube(bb, head2 + (0, 0, 0.02), 0.031), tube(head + (-0.01, 0, 0.05), head2 + (0.008, 0, -0.04), 0.038)
    for side in (-1, 1):
        y = side * 0.055
        tube(bb + (0, side * 0.03, 0), np.array(rear) + (0, y, 0), 0.018), tube(seat + (0.012, side * 0.012, -0.05), np.array(rear) + (0, y, 0), 0.016)
        own.append(s.rope(black, s.curve([head2 + (0.01, side * 0.02, -0.04), (0.40, side * 0.045, 0.60), (0.47, side * 0.052, 0.44), (0.55, side * 0.055, 0.345)], count=8), 0.022, 7, taper=[1.1, 1.1, 1, 0.95, 0.9, 0.8, 0.7, 0.6]))
        # Handlebar, grip, crank and pedal.
        bar = s.curve([(0.285, 0, 0.955), (0.31, side * 0.09, 0.965), (0.29, side * 0.22, 0.985), (0.16, side * 0.285, 0.955), (0.06, side * 0.29, 0.945)], count=12)
        own.append(s.rope(metal, bar, 0.022, 7))
        own.append(rod(rubber_, bar[-1], bar[-3] + (bar[-1] - bar[-3]) * 0.1, 0.030, 8))
        end = bb + np.array([0.16 * side * 0.94, side * 0.075, -0.16 * side * 0.34])
        own.append(rod(metal, bb + (0, side * 0.06, 0), end, 0.018, 6))
        own.append(s.box(rubber_, (0.09, 0.085, 0.022), end + np.array([0, side * 0.055, -0.011]), bevel=0.003))
    own.append(rod(metal, head + (-0.01, 0, 0.03), (0.285, 0, 0.965), 0.024, 8))
    own.append(rod(metal, seat, seat + (-0.028, 0, 0.09), 0.024, 8))
    own.append(rod(metal, bb + (0, -0.065, 0), bb + (0, 0.065, 0), 0.040, 10))
    own.append(s.turned(metal, [(0.02, 0), (0.092, 0.001), (0.092, 0.004), (0.02, 0.005)], 22, bb + np.array([0, -0.045, 0]), (90, 0, 0)))
    # The chain case, mudguards, saddle, carrier and a lamp.
    case = [(-0.62, 0.30), (-0.56, 0.285), (-0.10, 0.20), (-0.02, 0.23), (0.005, 0.29), (-0.02, 0.36), (-0.10, 0.39), (-0.54, 0.40), (-0.61, 0.37)]
    own.append(s.move(s.move(s.plate(black, case, 0.022, bevel=0.004), turn=(90, 0, 0)), (0, -0.045, 0)))
    for c, a0, a1 in ((rear, 0.15, 3.0), (front, 0.55, 3.45)):
        n = 14
        own.append(s.sheet(black, lambda u, v, c=c, a0=a0, a1=a1: ((c[0] + (r + 0.022 - 0.010 * (2 * v - 1) ** 2) * math.cos(a0 + (a1 - a0) * u)), (v - 0.5) * 0.060, c[2] + (r + 0.022 - 0.010 * (2 * v - 1) ** 2) * math.sin(a0 + (a1 - a0) * u)), n, 2, (1.0, 0.06), weight=0.7))
        own.append(s.sheet(black, lambda u, v, c=c, a0=a0, a1=a1: ((c[0] + (r + 0.020 - 0.010 * (2 * v - 1) ** 2) * math.cos(a1 + (a0 - a1) * u)), (v - 0.5) * 0.058, c[2] + (r + 0.020 - 0.010 * (2 * v - 1) ** 2) * math.sin(a1 + (a0 - a1) * u)), n, 2, (1.0, 0.06), weight=0.5))
    outline = [(-0.13, -0.075), (-0.10, -0.105), (-0.04, -0.095), (0.04, -0.035), (0.13, -0.022), (0.145, 0), (0.13, 0.022), (0.04, 0.035), (-0.04, 0.095), (-0.10, 0.105), (-0.13, 0.075)]
    own.append(s.plate(leather, outline, 0.045, seat + np.array([-0.045, 0, 0.09]), (0, -3, 0), bevel=0.014, weight=1.1))
    for side in (-1, 1):
        own.append(rod(black, (-0.33, side * 0.055, 0.735), (-0.80, side * 0.055, 0.735), 0.010, 5))
        own.append(rod(black, (-0.74, side * 0.055, 0.735), (-0.57, side * 0.058, 0.36), 0.009, 5))
    for x in (-0.40, -0.53, -0.66, -0.80):
        own.append(rod(black, (x, -0.055, 0.735), (x, 0.055, 0.735), 0.009, 5))
    lamp = p.brass()
    own.append(s.turned(lamp, [(0, 0), (0.028, 0.002), (0.040, 0.05), (0.043, 0.055), (0.036, 0.052), (0, 0.045)], 12, (0.375, 0, 0.885), (0, 90, 0)))
    # A mail basket lashed on behind.
    wicker = look("wicker", "hessian_380", (0.17, 0.098, 0.045), chroma=0.5, size=0.12, rough=0.8, bump=2.5, dirt=0.9)
    own.append(s.box(wicker, (0.34, 0.28, 0.012), (-0.60, 0, 0.742)))
    for side in (-1, 1):
        own.append(s.box(wicker, (0.36, 0.014, 0.19), (-0.60, side * 0.143, 0.742), (-side * 5, 0, 0), bevel=0.003))
        own.append(s.box(wicker, (0.014, 0.28, 0.19), (-0.60 + side * 0.175, 0, 0.742), (0, side * 5, 0), bevel=0.003, grain="y"))
    rim = [(-0.60 + x * 0.195, y * 0.162, 0.932) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    own.append(s.rope(wicker, rim, 0.020, 6, closed=True))
    for q in own:
        s.move(q, turn=(-9, 0, 0))
    lo, hi = s.bounds(own)
    return [s.move(q, (0.0, -hi[1] - 0.004, -lo[2])) for q in own]


def handcart():
    """A two-wheeled quay barrow, tipped on its handles' props, 1.9 m long, with
    three fish boxes left on it."""
    wood = look("cartwood", "stained_pine", (0.105, 0.078, 0.052), chroma=0.5, contrast=1.4, size=0.7, rough=0.8, bump=1.4, worn=(0.20, 0.155, 0.105), wear=0.45, dirt=0.8)
    iron, parts = p.iron(rust=0.6), []
    deck = 0.52
    for k in range(6):
        parts.append(s.box(wood, (1.15, 0.108, 0.022), (random.uniform(-0.008, 0.008), -0.285 + k * 0.114, deck), bevel=0.003, weight=0.8))
    for side in (-1, 1):
        parts.append(s.box(wood, (1.90, 0.05, 0.065), (0.32, side * 0.25, deck - 0.065), bevel=0.006, weight=0.8))
        parts.append(rod(wood, (1.24, side * 0.25, deck - 0.034), (1.32, side * 0.25, deck - 0.034), 0.042, 8))
        parts.append(s.box(wood, (0.045, 0.045, deck - 0.06), (0.48, side * 0.25, 0), bevel=0.004, weight=0.7))
        # A wooden wheel with an iron tyre.
        c = (-0.20, side * 0.40, 0.30)
        parts.append(s.rope(iron, ring(c, 0.293, "y", 22), 0.020, 4, closed=True, weight=0.7))
        parts.append(s.rope(wood, ring(c, 0.262, "y", 22), 0.052, 4, closed=True, weight=0.7))
        parts.append(s.turned(wood, [(0.022, -0.075), (0.045, -0.07), (0.055, -0.02), (0.055, 0.02), (0.045, 0.07), (0.022, 0.075)], 10, c, (90, 0, 0)))
        parts.append(rod(iron, np.array(c) + (0, -0.09, 0), np.array(c) + (0, 0.09, 0), 0.030, 8))
        for k in range(8):
            a = k * TAU / 8 + 0.2
            parts.append(rod(wood, np.array(c) + (0.04 * math.cos(a), 0, 0.04 * math.sin(a)), np.array(c) + (0.25 * math.cos(a), 0, 0.25 * math.sin(a)), 0.032, 5, ends=False, weight=0.6))
        parts.append(s.box(iron, (0.05, 0.05, 0.16), (-0.20, side * 0.25, deck - 0.225), bevel=0.003, weight=0.7))
    parts.append(rod(iron, (-0.20, -0.4, 0.30), (-0.20, 0.4, 0.30), 0.034, 8))
    parts.append(s.box(wood, (0.05, 0.50, 0.05), (0.48, 0, 0.16), bevel=0.004, weight=0.7, grain="y"))
    parts.append(s.box(wood, (0.03, 0.62, 0.20), (-0.565, 0, deck + 0.02), (0, -8, 0), bevel=0.004, grain="y"))
    return parts


# Birds ----------------------------------------------------------------------------------


def _gull(sunk=0.0, turn_head=0.0):
    """A herring gull, 0.42 m high standing, facing -y. `sunk` metres down on its
    legs (settled on a post), its head turned by so many degrees."""
    white = look("gull_white", None, (0.60, 0.60, 0.585), rough=0.85, patchy=0.1, patch=0.02, dirt=0.25, grime=(0.22, 0.21, 0.19), soft=0.0, wrinkle=0.12)
    back = look("gull_wing", None, (0.165, 0.185, 0.205), rough=0.75, patchy=0.1, dirt=0.3, dirt_at=0.02, soft=0.0, prn="wing", prn_wear=0.0)
    black = look("gull_black", None, (0.012, 0.012, 0.012), rough=0.7, patchy=0.3)
    bill = look("gull_bill", None, (0.52, 0.32, 0.035), rough=0.4, patchy=0.15, patch=0.008, dirt=0.3, dirt_at=0.01)
    spot = look("gull_spot", None, (0.40, 0.035, 0.015), rough=0.4, patchy=0.1)
    pink = look("gull_leg", None, (0.40, 0.23, 0.19), rough=0.55, patchy=0.25, patch=0.01, dirt=0.5, dirt_at=0.01)
    eye = look("gull_eye", None, (0.50, 0.42, 0.12), rough=0.08, patchy=0.0, dirt=0.0)
    H, parts, flesh = 0.215 - sunk, [], []

    def loft(rings_, look_, sides=14, cap=True, weight=1.2):
        """Ovals (centre y, z, half width, half height) joined front to back."""
        def skin(u, v):
            t = v * (len(rings_) - 1)
            i = min(len(rings_) - 2, int(t))
            a = np.array(rings_[i]) + (np.array(rings_[i + 1]) - np.array(rings_[i])) * (t - i)
            q = u * TAU + math.pi / 2
            return a[2] * math.cos(q), a[0], a[1] + a[3] * math.sin(q)
        return s.sheet(look_, skin, sides, len(rings_) - 1, (0.35, 0.45), angle=80, weight=weight)

    # Breast to tail, tilted up at the breast.
    body = [(-0.128, 0.098, 0.004, 0.004), (-0.120, 0.094, 0.036, 0.040), (-0.098, 0.085, 0.056, 0.062), (-0.055, 0.072, 0.070, 0.074), (0.0, 0.060, 0.074, 0.074), (0.06, 0.052, 0.064, 0.060),
            (0.12, 0.050, 0.044, 0.040), (0.17, 0.050, 0.030, 0.020), (0.215, 0.049, 0.030, 0.007), (0.245, 0.046, 0.032, 0.0035), (0.247, 0.046, 0.002, 0.001)]
    flesh.append(loft([(y, z + H, w, h) for y, z, w, h in body], white))
    # Neck and head, turned as one.
    head = []
    neck = s.curve([(0, -0.050, 0.085), (0, -0.086, 0.130), (0, -0.108, 0.172), (0, -0.112, 0.205), (0, -0.118, 0.236)], count=8)
    r = [0.046, 0.054, 0.053, 0.047, 0.040, 0.034, 0.031, 0.030]
    head.append(s.rope(white, neck, 2.0, 12, taper=r))
    skull = [(-0.034, 0.004), (-0.031, 0.013), (-0.022, 0.024), (-0.008, 0.0315), (0.008, 0.032), (0.022, 0.026), (0.031, 0.015), (0.0345, 0.0)]
    head.append(s.turned(white, [(q[1], q[0]) for q in skull], 14, (0, -0.128, 0.247), (90, 0, 0), squash=(0.92, 1.0), weight=1.3))
    beak = s.curve([(0, -0.156, 0.246), (0, -0.182, 0.244), (0, -0.202, 0.240), (0, -0.212, 0.229)], count=7)
    head.append(s.rope(bill, beak, 0.021, 8, taper=[1.0, 0.92, 0.80, 0.72, 0.62, 0.45, 0.12], weight=1.6))
    head.append(s.rope(bill, [(0, -0.152, 0.237), (0, -0.182, 0.2345), (0, -0.201, 0.2335)], 0.013, 7, taper=[1.1, 0.95, 0.3], weight=1.6))
    head.append(bead(spot, 0.0042, (0, -0.190, 0.2325), sides=6, hole=0.1, weight=1.6))
    for side in (-1, 1):
        head.append(bead(eye, 0.0048, (side * 0.0265, -0.139, 0.2545), sides=8, hole=0.1, weight=1.6))
        head.append(bead(black, 0.0026, (side * 0.0300, -0.1405, 0.2545), sides=6, hole=0.1, weight=1.6))
    for q in head:
        s.move(q, (0, 0.105, 0))
        co = s.points(q)  # the turn comes on gradually up the neck
        a = np.radians(turn_head) * np.clip((co[:, 2] - 0.09) / 0.12, 0, 1)
        co[:, 0], co[:, 1] = co[:, 0] * np.cos(a) - co[:, 1] * np.sin(a), co[:, 0] * np.sin(a) + co[:, 1] * np.cos(a)
        s.set_points(q, co)
        s.move(q, (0, -0.105, H - (0.022 if sunk else 0)))
    flesh += head[:2]
    parts += head[2:]
    # The folded wings: a shell each side, black tips crossing over the tail.
    for side in (-1, 1):
        def wing(u, v, side=side):
            y = -0.095 + 0.385 * u
            along = min(1.0, u / 0.16) ** 0.55
            taper_ = 1.0 if u < 0.45 else max(0.03, 1 - ((u - 0.45) / 0.55) ** 1.5)
            top = 0.150 - 0.092 * u + 0.016 * math.sin(u * 3) - 0.034 * (1 - along)
            high = 0.086 * along * taper_
            q = (v - 0.03) * 1.55
            wide = (0.087 if u < 0.4 else 0.087 - 0.080 * ((u - 0.4) / 0.6) ** 1.25) * (0.52 + 0.48 * along)
            x = wide * math.sin(min(q, 1.5)) * 1.03 + 0.003
            z = top - high * (1 - math.cos(q)) * 1.02 - 0.004 * v
            return side * x, y, z + H + 0.004
        q = s.sheet(back, (lambda u, v: wing(1 - u, v)) if side > 0 else wing, 14, 5, (0.40, 0.14), angle=80, prn=True, weight=1.5)
        for loop in q.data.uv_layers["prn"].data:
            u, v = loop.uv
            loop.uv = (0.04 + 0.94 * (1 - u if side > 0 else u), 1 - 0.92 * v)
        parts.append(q)
        tip = [(0.17, 0.062, 0.017), (0.25, 0.057, 0.011), (0.305, 0.054, 0.003)]
        path = [(side * (0.024 - 0.10 * (y - 0.17)), y, z + H) for y, z, _ in tip]
        parts.append(s.rope(black, path, 2.0, 6, taper=[w for *_, w in tip], flat=0.35, weight=1.3))
    # Legs and webbed feet.
    for side in (-1, 1):
        x, stand = side * 0.026, 0.01
        flesh.append(s.rope(white, [(x, 0.012, H + 0.040), (x, 0.012, H + 0.010), (x, 0.014, H - 0.022)], 0.040, 8, taper=[1.1, 0.95, 0.35]))
        parts.append(s.rope(pink, [(x, 0.014, H - 0.008), (x * 1.05, 0.020, H * 0.52), (x * 1.08, stand, 0.008)], 0.0085, 6, taper=[1.1, 1.25, 1.0], weight=1.3))
        foot = [(0, 0.004), (0.026, -0.048), (0.012, -0.046), (0, -0.058), (-0.012, -0.046), (-0.026, -0.048)]
        parts.append(s.plate(pink, foot, 0.004, (x * 1.08, stand + 0.002, 0.0005), (0, 0, side * 9), weight=1.4))
        for k in (-1, 0, 1):
            parts.append(rod(pink, (x * 1.08, stand, 0.006), (x * 1.08 + k * 0.024 + side * 0.006, stand - 0.050 - 0.006 * (k == 0), 0.0035), 0.0055, 5, weight=1.2))
    skin = s.join(flesh)
    s.apply(skin, "REMESH", mode="VOXEL", voxel_size=0.0045)
    s.apply(skin, "SMOOTH", factor=0.5, iterations=14)
    s.box_uv(skin)
    s.finish(skin, white, (1, 1, 1), 1.6, smart=True, angle=180)
    return [s.cut(skin, 1000, angle=180)] + parts


def gull_standing():
    """A herring gull standing, looking a little to its left; 0.48 m high."""
    return _gull(turn_head=24)


def gull_perched():
    """The same bird settled low on a post or a ridge, head drawn in and turned
    over its shoulder."""
    return _gull(sunk=0.105, turn_head=-68)


def fill(kit, want):
    """Adds the batch's pieces to `kit` (all, or those `want` names)."""
    for make in (sack_pile, oars_leaning, boat_hook, fishing_floats_string, washing_line, life_ring_board, anchor_old, chain_heap, tarp_over_pile, bicycle_leaning,
                 gull_standing, gull_perched):
        if want(make.__name__):
            random.seed(make.__name__)
            kit.piece(make.__name__, make())
    if want("handcart"):
        random.seed("handcart")
        blue, orange, grey = (0.045, 0.15, 0.38), (0.72, 0.15, 0.02), (0.55, 0.57, 0.57)
        box = fish_box()
        for q in box:
            q["weight"] = q["weight"] * 0.65
        kit.piece("_cart_box", box)
        kit.piece("handcart", handcart(), [("_cart_box", (-0.10, 0.02, 0.543), 90.0 - 88, orange), ("_cart_box", (-0.08, 0.01, 0.741), 181, blue), ("_cart_box", (-0.12, -0.02, 0.939), (0, 4, 14), grey)])

