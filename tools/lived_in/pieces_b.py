"""The second batch, indoors: the stove and lamps, office and pub furniture,
and what stands in corners."""

from __future__ import annotations

import math
import random

import bpy
import numpy as np

from lived_in import palette as p
from lived_in import shapes as s
from lived_in.looks import look
from lived_in.pieces_a import BLACKISH, TAU, _bottle, bead, model
from lived_in.strips import HEMP

def steel():
    return look("steel", None, (0.36, 0.36, 0.35), rough=0.36, metal=0.92, patchy=0.35, patch=0.05, spots=(0.11, 0.075, 0.045), spot=0.2, spot_wave=0.03, dirt=0.7)


def ring(centre, r, axis, n=12):
    """Points of a circle about `axis`."""
    out = []
    for a in np.linspace(0, TAU, n, endpoint=False):
        c, d = r * math.cos(a), r * math.sin(a)
        out.append(np.array(centre) + np.array({"x": (0, c, d), "y": (c, 0, d), "z": (c, d, 0)}[axis]))
    return np.array(out)


def rod(look_, a, b, d, sides=8, **more):
    return s.rope(look_, [a, b], d, sides, **more)


# Indoors: the stove, the lamp ---------------------------------------------------


def iron_stove():
    """A pot-bellied stove, its door ajar on dead ash, the pipe turning back to
    the wall 0.36 m behind it at 2.05 m."""
    iron, parts = p.iron(), []
    body = [(0.17, 0.16), (0.205, 0.165), (0.205, 0.19), (0.165, 0.20), (0.165, 0.30), (0.185, 0.33), (0.215, 0.42), (0.222, 0.50), (0.205, 0.59), (0.170, 0.655),
            (0.165, 0.665), (0.205, 0.670), (0.212, 0.685), (0.205, 0.700), (0, 0.700)]
    parts.append(s.turned(iron, body, 20))
    for z in (0.375, 0.47, 0.555):
        r = float(np.interp(z, [b[1] for b in body[:10]], [b[0] for b in body[:10]]))
        parts.append(s.rope(iron, ring((0, 0, z), r + 0.002, "z", 20), 0.012, 5, closed=True, weight=0.7))
    for k in range(3):
        a = math.radians(30 + 120 * k) + math.pi / 6
        c, d = math.cos(a), math.sin(a)
        leg = s.curve([(0.15 * c, 0.15 * d, 0.17), (0.215 * c, 0.215 * d, 0.13), (0.205 * c, 0.205 * d, 0.06), (0.245 * c, 0.245 * d, 0.0)], count=7)
        parts.append(s.rope(iron, leg, 0.04, 7, taper=[1.3, 1.25, 1.0, 0.8, 0.7, 0.8, 1.1]))
    # Fire door (ajar) and ash door.
    glow = look("ash", None, (0.10, 0.095, 0.09), rough=0.98, patchy=0.6, patch=0.02, spots=(0.02, 0.018, 0.017), spot=0.4, spot_wave=0.02)
    parts.append(s.box(glow, (0.17, 0.03, 0.115), (0, -0.196, 0.415), weight=0.7))
    frame = [(0.105, 0.0), (0.105, 0.15), (-0.105, 0.15), (-0.105, 0.0)]
    parts.append(s.rope(iron, [(x, -0.212, 0.395 + z) for x, z in frame], 0.022, 4, closed=True))
    door = [s.box(iron, (0.20, 0.016, 0.145), (0.10, 0, 0), bevel=0.004), s.turned(p.brass(), [(0.004, 0), (0.005, 0.02), (0.013, 0.028), (0.010, 0.042), (0, 0.045)], 8, (0.175, -0.008, 0.075), (90, 0, 0)),
            s.box(iron, (0.13, 0.01, 0.075), (0.10, -0.010, 0.035), bevel=0.003)]
    parts += [s.move(q, (-0.10, -0.226, 0.397), (0, 0, -38)) for q in door]
    parts.append(s.box(iron, (0.15, 0.05, 0.075), (0, -0.165, 0.215), bevel=0.004))
    parts.append(s.box(iron, (0.20, 0.10, 0.012), (0, -0.215, 0.195), bevel=0.003))
    for a in np.linspace(0, TAU, 2, endpoint=False):
        parts.append(s.turned(iron, [(0.062, 0.700), (0.062, 0.708), (0, 0.709)], 12, (0.095 * math.cos(a), 0.095 * math.sin(a) - 0.02, 0), weight=0.7))
    pipe = p.iron("stovepipe", (0.035, 0.034, 0.033), rust=0.32)
    path = np.array([(0, 0.075, 0.69), (0, 0.075, 1.25), (0, 0.075, 1.86), (0, 0.09, 1.96), (0, 0.13, 2.03), (0, 0.19, 2.05), (0, 0.365, 2.05)])
    parts.append(s.rope(pipe, path, 0.125, 14, weight=0.75, ends=False))
    for z in (0.71, 1.25, 1.84):
        parts.append(s.turned(pipe, [(0.0635, 0), (0.068, 0.004), (0.068, 0.028), (0.0635, 0.032)], 14, (0, 0.075, z), weight=0.7))
    parts.append(s.turned(pipe, [(0.065, 0), (0.105, 0.004), (0.110, 0.008), (0.065, 0.02)], 14, (0, 0.362, 2.05), (90, 0, 0), weight=0.7))
    # The hearth plate it stands on, and its poker.
    parts.append(s.box(iron, (0.62, 0.62, 0.012), (0, -0.05, 0), bevel=0.004, weight=0.7))
    parts.append(s.rope(iron, s.curve([(0.27, 0.10, 0.012), (0.235, 0.12, 0.36), (0.225, 0.12, 0.44), (0.25, 0.10, 0.50), (0.265, 0.11, 0.45)], count=9), 0.009, 5))
    return parts


def oil_lantern():
    """Stands, or hangs by its bail: the bail's top is 0.40 m over its base."""
    parts = [model("Lantern_01", ["Lantern_01"], 1900, height=0.40, weight=1.3)]
    lo, hi = s.bounds(parts)
    k = 0.40 / 0.29
    parts.append(s.turned(p.GLASS(), [(0.024 * k, 0.082 * k), (0.034 * k, 0.108 * k), (0.030 * k, 0.140 * k), (0.021 * k, 0.153 * k)], 14))
    return parts


def candle_bottle():
    """A stout bottle under years of candle wax."""
    wax = look("wax", None, (0.52, 0.46, 0.32), rough=0.42, patchy=0.15, patch=0.02, dirt=0.5, dirt_at=0.02)
    parts = _bottle("candle", 0.225, 0.040, 0.0155, 0.55, BLACKISH, "label_rum")
    parts.append(s.turned(wax, [(0.0125, 0.215), (0.0125, 0.292), (0.010, 0.296), (0.006, 0.291), (0, 0.290)], 10))
    parts.append(rod(p.rusty(), (0, 0, 0.289), (0.002, 0.001, 0.301), 0.0022, 4))
    rng = np.random.default_rng(4)
    outline = [(0.040, 0.0), (0.040, 0.124), (0.036, 0.142), (0.026, 0.160), (0.0165, 0.176), (0.0165, 0.21), (0.021, 0.212), (0.021, 0.226)]
    zs, rs = [q[1] for q in outline], [q[0] for q in outline]
    for k in range(15):
        a, reach = k * TAU / 15 + rng.uniform(-0.2, 0.2), rng.uniform(0.045, 0.17)
        path = [((float(np.interp(z, zs, rs)) - 0.0002) * math.cos(a), (float(np.interp(z, zs, rs)) - 0.0002) * math.sin(a), z) for z in np.linspace(0.228, 0.228 - reach, 8)]
        parts.append(s.rope(wax, path, float(rng.uniform(0.008, 0.0125)), 6, taper=[1.5, 1.3, 1.05, 0.85, 0.75, 0.8, 1.05, 0.65]))
        s.smooth(parts[-1], 85)
    parts.append(s.turned(wax, [(0.017, 0.206), (0.0235, 0.212), (0.0245, 0.222), (0.021, 0.231), (0.0125, 0.237)], 10))
    return parts


def ashtray():
    """A tin ashtray, four ends and a dead match in it."""
    parts = [s.turned(steel(), [(0, 0.002), (0.045, 0.0), (0.052, 0.004), (0.058, 0.022), (0.062, 0.023), (0.057, 0.021), (0.050, 0.006), (0, 0.005)], 18)]
    ash = look("ash", None, (0.10, 0.095, 0.09))
    white = look("cig", None, (0.5, 0.48, 0.42), rough=0.9, patchy=0.15)
    tan = look("filter", None, (0.36, 0.20, 0.09), rough=0.85, patchy=0.3, patch=0.005)
    parts.append(s.turned(ash, [(0.046, 0.0055), (0.020, 0.0105), (0, 0.011)], 14, squash=(1, 0.85)))
    rng = random.Random(3)
    for k in range(4):
        a = rng.uniform(0, TAU)
        c = np.array([0.022 * math.cos(a), 0.022 * math.sin(a), 0.014])
        d = np.array([math.cos(a * 2.3), math.sin(a * 2.3), rng.uniform(-0.15, 0.2)])
        parts += [rod(tan, c, c + d * 0.012, 0.0078, 7), rod(white, c + d * 0.012, c + d * 0.024, 0.0076, 7)]
    a, b = np.array([0.057, 0.012, 0.0265]), np.array([0.005, 0.004, 0.016])
    parts += [rod(tan, a, a + (b - a) * 0.35, 0.0078, 7), rod(white, a + (b - a) * 0.35, b, 0.0076, 7)]
    parts.append(rod(p.pine(), (-0.02, 0.03, 0.012), (0.015, 0.042, 0.02), 0.0022, 4))
    return parts


def cards_and_coins():
    """A hand dropped in the middle of a game: the pack, cards, small change."""
    rng = random.Random(11)
    face, copper = p.paper("cards"), look("copper", None, (0.20, 0.085, 0.035), rough=0.45, metal=0.85, patchy=0.4, patch=0.01)
    silver, parts = steel(), []

    def card(which, at, turn, lift=0.0):
        q = s.sheet(face, lambda u, v: ((u - 0.5) * 0.063, (v - 0.5) * 0.089, 0.0004 + 0.0022 * (2 * u - 1) ** 2), 2, 1, (0.063, 0.089), uv=None, weight=1.6, prn=True)
        for loop in q.data.uv_layers["prn"].data:
            loop.uv = ((loop.uv[0] + which) / 5, loop.uv[1])
        parts.append(s.move(q, (*at, lift), (0, 0, turn)))

    for k in range(5):  # a fan, face up
        card((0, 2, 1, 3, 0)[k], (-0.12 + k * 0.020, -0.06 + 0.005 * math.sin(k), ), 24 - k * 11, 0.0008 * k)
    for which, at, turn in ((1, (0.01, 0.055), 71), (4, (0.055, 0.02), -18), (2, (0.075, 0.07), 160), (4, (-0.10, 0.075), 48), (4, (-0.085, 0.085), 60)):
        card(which, at, turn, 0.0012 * rng.random() + 0.0006)
    pack = s.box(face, (0.063, 0.089, 0.012), (0.145, -0.03, 0), (0, 0, 9), weight=1.4)
    top = pack.data.uv_layers["prn"]
    for f in pack.data.polygons:
        if f.normal.z > 0.9:
            for li, uv in zip(f.loop_indices, ((0, 0), (1, 0), (1, 1), (0, 1))):
                top.data[li].uv = ((uv[0] + 4) / 5, uv[1])
    parts.append(pack)
    for k in range(9):
        at = (0.035 + rng.gauss(0, 0.028), -0.055 + rng.gauss(0, 0.018), 0.0035)
        parts.append(s.turned(copper if k % 3 else silver, [(0.0125, -0.001), (0.0125, 0.0008), (0.0120, 0.0011), (0, 0.0012)], 12, at, (0, 0, rng.uniform(0, 360))))
    for k in range(4):
        parts.append(s.turned(copper, [(0.0135, 0), (0.0135, 0.0018), (0, 0.002)], 12, (0.10 + rng.uniform(-0.002, 0.002), -0.075, 0.0002 + k * 0.002)))
    return parts


# The office ------------------------------------------------------------------------


def chart_table():
    """The harbour master's: 1.35 x 0.85 m, two flat drawers for charts, the
    approaches spread on it, weighed down, two rolls beside."""
    oak, parts = p.oak(), []
    W, D, H = 1.35, 0.85, 0.90
    parts.append(s.box(oak, (W, D, 0.03), (0, 0, H - 0.03), bevel=0.005, seg=2))
    for x in (-1, 1):
        for y in (-1, 1):
            parts.append(s.box(oak, (0.06, 0.06, H - 0.03), (x * (W / 2 - 0.06), y * (D / 2 - 0.06), 0), bevel=0.004, taper=0.72, weight=0.8))
        parts.append(s.box(oak, (0.022, D - 0.17, 0.16), (x * (W / 2 - 0.06), 0, H - 0.19), weight=0.7))
        parts.append(s.box(oak, (0.025, D - 0.17, 0.04), (x * (W / 2 - 0.058), 0, 0.14), bevel=0.003, weight=0.7))
    parts.append(s.box(oak, (W - 0.17, 0.022, 0.16), (0, D / 2 - 0.06, H - 0.19), weight=0.7))
    parts.append(s.box(oak, (W - 0.13, 0.025, 0.04), (0, 0, 0.14), bevel=0.003, weight=0.7))
    parts.append(s.box(oak, (W - 0.17, 0.03, 0.024), (0, -D / 2 + 0.058, H - 0.053), weight=0.6))
    for k in range(2):
        parts.append(s.box(oak, (W - 0.18, 0.024, 0.068), (0, -D / 2 + 0.055 - 0.05 * (k == 0), H - 0.118 - k * 0.076), bevel=0.003))
        for x in (-0.3, 0.3):
            y = -D / 2 + 0.040 - 0.05 * (k == 0)
            parts.append(s.turned(p.brass(), [(0.005, 0), (0.006, 0.012), (0.013, 0.018), (0.011, 0.026), (0, 0.028)], 8, (x, y + 0.002, H - 0.084 - k * 0.076), (90, 0, 0)))
    parts.append(s.box(oak, (W - 0.2, 0.42, 0.006), (0, -D / 2 + 0.225, H - 0.112), weight=0.5))

    def page(u, v):
        x, y = (u - 0.5) * 0.98, (v - 0.5) * 0.67
        curl = 0.045 * max(0, u - 0.86) ** 1.6 / 0.14**1.6 * (0.5 + 0.5 * v) + 0.02 * max(0, 0.08 - u) ** 1.5 / 0.08**1.5 * (1 - v)
        return x + 0.02, y - 0.02, H + 0.0045 + curl + 0.0010 * math.sin(u * 25)

    parts.append(s.move(s.sheet(p.paper("chart"), page, 14, 4, (0.98, 0.67), prn=True, weight=1.25, angle=60), turn=(0, 0, 3)))
    under = s.sheet(p.paper(), lambda u, v: ((u - 0.5) * 0.95 - 0.10, (v - 0.5) * 0.62 + 0.05, H + 0.0008), 1, 1, (0.95, 0.62), weight=0.6)
    parts.append(s.move(under, turn=(0, 0, -5)))
    paper = p.paper()
    for x, y, turn, r in ((-0.555, 0.02, 82, 0.024), (-0.61, 0.05, 79, 0.019)):
        roll = s.turned(paper, [(r * 0.6, 0.004), (r, 0), (r, 0.62), (r * 0.6, 0.616)], 10, (0, 0, -0.31), weight=0.7)
        parts.append(s.move(s.move(roll, turn=(0, 90, 0)), (x, y, H + r), (0, 0, turn)))
    # A parallel rule, brass dividers standing open, a lead weight.
    for k in range(2):
        parts.append(s.box(oak, (0.38, 0.034, 0.006), (0.16 + 0.015 * k, -0.10 + k * 0.048, H + 0.003), (0, 0, 24), bevel=0.0015))
    brass = p.brass()
    apex = np.array([-0.17, -0.17, H + 0.024])
    for dx, dy in ((0.065, -0.105), (0.115, -0.04)):
        parts.append(s.rope(brass, [apex, apex + np.array([dx, dy, -0.018])], 0.006, 5, taper=[1.3, 0.35]))
    parts.append(s.turned(brass, [(0.007, 0), (0.007, 0.012), (0, 0.013)], 8, apex - np.array([0, 0, 0.006])))
    parts.append(s.turned(p.iron(), [(0, 0), (0.032, 0), (0.034, 0.004), (0.030, 0.020), (0.012, 0.026), (0.012, 0.034), (0, 0.036)], 12, (-0.38, 0.20, H + 0.002)))
    return parts


def pigeonhole_rack():
    """Twenty pigeonholes on the wall, 1.0 x 0.72 x 0.26 m, most with something
    in them. Its foot is at the origin."""
    oak, parts = p.oak(), []
    W, H, D, t = 1.0, 0.72, 0.26, 0.014
    paper, rng = p.paper(), random.Random(15)
    parts.append(s.box(p.painted("back", (0.10, 0.085, 0.06)), (W - 0.02, 0.008, H - 0.02), (0, -0.004, 0.01), weight=0.7))
    for k in range(6):
        parts.append(s.box(oak, (t, D, H), (-W / 2 + t / 2 + k * (W - t) / 5, -D / 2, 0), bevel=0.002, grain="z", weight=0.75))
    for k in range(5):
        parts.append(s.box(oak, (W, D, t), (0, -D / 2 - 0.001, k * (H - t) / 4), bevel=0.002, weight=0.75))
    parts.append(s.box(oak, (W + 0.05, D + 0.03, 0.02), (0, -D / 2 - 0.012, H), bevel=0.005, seg=2))
    brown = look("envelope", None, (0.24, 0.145, 0.07), rough=0.9, patchy=0.15)
    blue = look("folder", None, (0.05, 0.075, 0.10), rough=0.85, patchy=0.2, worn=(0.2, 0.2, 0.18), wear=0.4)
    cw, ch = (W - t) / 5, (H - t) / 4
    for i in range(5):
        for j in range(4):
            x0, z0 = -W / 2 + t + (i + 0.5) * cw - t / 2, j * ch + t
            kind = rng.choice("sssreeb.")
            if kind == "s":
                z = z0
                for _ in range(rng.randint(1, 4)):
                    h = rng.uniform(0.006, 0.026)
                    parts.append(s.box(rng.choice([paper, paper, brown, blue]), (cw * rng.uniform(0.72, 0.88), 0.21, h), (x0 + rng.uniform(-0.008, 0.008), -0.125 - rng.uniform(0, 0.03), z), (0, 0, rng.uniform(-4, 4)), weight=0.6))
                    z += h
            elif kind == "r":
                for q in range(rng.randint(2, 4)):
                    r = rng.uniform(0.014, 0.02)
                    roll = s.turned(paper, [(r * 0.5, 0.01), (r, 0), (r, 0.24), (0, 0.24)], 8, weight=0.6)
                    parts.append(s.move(roll, (x0 + (q - 1) * 0.036, -0.275 + rng.uniform(-0.03, 0.01), z0 + r + (0.03 if q == 3 else 0)), (-90, 0, 0)))
            elif kind == "e":
                x = x0 - cw * 0.38
                for _ in range(rng.randint(3, 7)):
                    h, w = rng.uniform(0.09, 0.135), rng.uniform(0.004, 0.012)
                    parts.append(s.box(rng.choice([paper, brown, blue]), (w, 0.19, h), (x + w / 2, -0.12 - rng.uniform(0, 0.02), z0), (0, rng.uniform(0, 14), 0), weight=0.6))
                    x += w + 0.006
            elif kind == "b":
                parts.append(s.box(blue, (0.11, 0.16, 0.05), (x0, -0.14, z0), (0, 0, 8), bevel=0.002, weight=0.6))
    return parts


def filing_cabinet():
    """Four steel drawers, 1.32 m; the second pulled out, its files thumbed."""
    paint, parts = look("cabinet", "green_metal_rust", (0.058, 0.080, 0.062), chroma=0.12, size=0.7, rough=0.46, metal=0.0, spots=p.RUST, spot=0.13, spot_wave=0.05,
                        worn=(0.19, 0.18, 0.165), wear=0.4, wear_at=0.005, worn_metal=0.7, worn_rough=0.45), []
    W, D, H, back = 0.46, 0.62, 1.32, 0.31
    for x in (-1, 1):
        parts.append(s.box(paint, (0.012, D, H - 0.03), (x * (W / 2 - 0.006), 0, 0.03), bevel=0.002, weight=0.75))
    parts.append(s.box(paint, (W, D, 0.014), (0, 0, H - 0.014), bevel=0.004, seg=2, weight=0.8))
    parts.append(s.box(paint, (W - 0.02, 0.012, H - 0.04), (0, back - 0.008, 0.03), weight=0.4))
    parts.append(s.box(paint, (W - 0.03, D - 0.03, 0.04), (0, 0.01, 0), weight=0.5))
    dark = look("cabinet_dark", None, (0.012, 0.012, 0.012), rough=0.9, patchy=0.2)
    parts.append(s.box(dark, (W - 0.03, 0.01, H - 0.05), (0, -D / 2 + 0.03, 0.035), weight=0.3))
    brass, paper = p.brass(), p.paper()
    dh = (H - 0.065) / 4
    for k in range(4):
        z, out = 0.04 + k * dh, {2: 0.27, 0: 0.012}.get(k, 0.0)
        y = -D / 2 - 0.004 - out
        parts.append(s.box(paint, (W - 0.034, 0.018, dh - 0.010), (0, y, z), bevel=0.004, seg=2, weight=1.0))
        parts.append(s.box(brass, (0.085, 0.004, 0.032), (0, y - 0.010, z + dh * 0.66), bevel=0.001))
        parts.append(s.box(paper, (0.070, 0.0045, 0.020), (0, y - 0.0106, z + dh * 0.66 + 0.006)))
        grip = s.curve([(-0.055, y - 0.008, z + dh * 0.45), (-0.045, y - 0.032, z + dh * 0.43), (0.045, y - 0.032, z + dh * 0.43), (0.055, y - 0.008, z + dh * 0.45)], count=7)
        parts.append(s.rope(brass, grip, 0.012, 6, flat=0.7))
        if out > 0.1:
            for x in (-1, 1):
                parts.append(s.box(paint, (0.006, out, 0.14), (x * (W / 2 - 0.028), y + out / 2, z + 0.02), weight=0.7))
            parts.append(s.box(paint, (W - 0.06, out, 0.006), (0, y + out / 2, z + 0.015), weight=0.4))
            rng = random.Random(5)
            fold = look("manila", None, (0.34, 0.225, 0.10), rough=0.9, patchy=0.2, worn=(0.4, 0.3, 0.17), wear=0.4)
            q = y + 0.03
            while q < y + out - 0.012:
                h = rng.uniform(0.205, 0.225)
                lean = rng.uniform(4, 16)
                parts.append(s.box(fold, (W - 0.085, 0.0035, h), (rng.uniform(-0.004, 0.004), q, z + 0.022), (-lean, 0, 0), weight=0.7))
                if rng.random() < 0.7:
                    parts.append(s.box(paper, (0.055, 0.004, 0.018), (rng.uniform(-0.13, 0.13), q + (h - 0.002) * math.sin(math.radians(lean)), z + 0.022 + (h - 0.004) * math.cos(math.radians(lean))), (-lean, 0, 0)))
                q += rng.uniform(0.016, 0.034)
    return parts


# The pub ------------------------------------------------------------------------


def settle_bench():
    """A high-backed settle, 1.5 m: panelled back, shaped ends, a worn seat."""
    oak, parts = p.oak(), []
    W = 1.5
    for x in (-1, 1):
        outline = [(-0.25, 0), (0.19, 0), (0.215, 1.16), (0.16, 1.20), (0.08, 1.14), (0.05, 0.98), (0.03, 0.80), (-0.04, 0.70), (-0.16, 0.665), (-0.235, 0.655), (-0.255, 0.61), (-0.235, 0.565), (-0.225, 0.40), (-0.24, 0.10)]
        end = s.plate(oak, outline, 0.034, bevel=0.005, grain="y")
        s.move(end, turn=(90, 0, 90))
        parts.append(s.move(end, (x * (W / 2 - 0.017) - 0.017, 0, 0)))
    parts.append(s.box(oak, (W - 0.06, 0.40, 0.028), (0, -0.035, 0.42), bevel=0.007, seg=2, weight=1.1))
    parts.append(s.box(oak, (W - 0.065, 0.022, 0.36), (0, -0.19, 0.055), weight=0.8, bevel=0.002))
    for k in range(4):
        parts.append(s.box(oak, (0.28, 0.010, 0.22), ((k - 1.5) * 0.35, -0.205, 0.13), bevel=0.006, grain="z", weight=0.8))
    lean = 2.0
    back = [s.box(oak, (W - 0.065, 0.02, 0.70), (0, 0, 0), weight=0.9, bevel=0.002)]
    for z, h in ((0.0, 0.07), (0.30, 0.055), (0.62, 0.085)):
        back.append(s.box(oak, (W - 0.065, 0.03, h), (0, -0.014, z), bevel=0.004))
    for k in range(6):
        back.append(s.box(oak, (0.055, 0.028, 0.64), (-W / 2 + 0.065 + k * (W - 0.13) / 5, -0.012, 0.02), bevel=0.003, grain="z", weight=0.8))
    parts += [s.move(q, (0, 0.165, 0.45), (-lean, 0, 0)) for q in back]
    parts.append(s.box(oak, (W + 0.02, 0.07, 0.024), (0, 0.185, 1.155), bevel=0.007, seg=2))
    return parts


def pub_table():
    """A round pub table on a cast-iron pedestal: 0.75 m across, 0.72 m high."""
    iron, parts = p.iron(rust=0.2), []
    top = look("pub_top", "wood_table_worn", (0.105, 0.05, 0.022), size=0.9, turn=1.57, rough=0.34, worn=(0.25, 0.15, 0.075), wear=0.45, spots=(0.03, 0.014, 0.007), spot=0.25, spot_wave=0.06, spot_rough=0.5)
    circle = [(0.375 * math.cos(a), 0.375 * math.sin(a)) for a in np.linspace(0, TAU, 28, endpoint=False)]
    parts.append(s.plate(top, circle, 0.030, (0, 0, 0.69), bevel=0.006, weight=1.15))
    parts.append(s.turned(iron, [(0.055, 0.10), (0.060, 0.12), (0.042, 0.15), (0.034, 0.20), (0.030, 0.38), (0.043, 0.41), (0.043, 0.43), (0.030, 0.46), (0.030, 0.60), (0.045, 0.64), (0.11, 0.675), (0.16, 0.683), (0.16, 0.690)], 14))
    for k in range(3):
        a = k * TAU / 3 + 0.4
        c, d = math.cos(a), math.sin(a)
        leg = s.curve([(0.03 * c, 0.03 * d, 0.16), (0.12 * c, 0.12 * d, 0.155), (0.21 * c, 0.21 * d, 0.085), (0.27 * c, 0.27 * d, 0.02)], count=8)
        parts.append(s.rope(iron, leg, 0.055, 8, taper=[1.1, 1.05, 0.95, 0.85, 0.75, 0.7, 0.75, 0.9]))
        parts.append(s.turned(iron, [(0.0, 0.0), (0.030, 0.0), (0.034, 0.010), (0.022, 0.028), (0, 0.030)], 10, (0.275 * c, 0.275 * d, 0), weight=0.8))
        parts.append(s.rope(iron, ring((0.115 * c, 0.115 * d, 0.115), 0.022, "y", 8), 0.009, 5, closed=True))
    return parts


def cloth_table():
    """A square deal table under a checked cloth: 0.8 m, 0.75 m high."""
    pine, parts = p.pine(), []
    for x in (-1, 1):
        for y in (-1, 1):
            parts.append(s.box(pine, (0.052, 0.052, 0.72), (x * 0.33, y * 0.33, 0), bevel=0.004, taper=0.72, weight=0.7))
        parts.append(s.box(pine, (0.022, 0.61, 0.09), (x * 0.33, 0, 0.63), weight=0.4))
        parts.append(s.box(pine, (0.61, 0.022, 0.09), (0, x * 0.33, 0.63), weight=0.4))
    solid = s.box(pine, (0.78, 0.78, 0.028), (0, 0, 0.722), bevel=0.004)
    cloth = p.cloth("check", "gingham_check", (0.20, 0.19, 0.165), size=0.55, chroma=0.9, dirt=0.4, wrinkle=0.15)
    n = 44
    top = s.sheet(cloth, lambda u, v: ((u - 0.5) * 1.22, (v - 0.5) * 1.22, 0.764 + 0.002 * math.sin(u * 30) * math.sin(v * 27)), n, n, (1.22, 1.22))
    s.move(top, turn=(0, 0, 0))
    s.settle(top, 60, solid=[solid], bend=0.4, mass=0.3, stiff=15, self_gap=0.006, gap=0.005, air=3)
    s.cut(top, 1500, angle=80)
    s.move(top, turn=(0, 0, 0))
    bpy.data.objects.remove(solid, do_unlink=True)
    return parts + [top]


def dartboard_case():
    """A dartboard in its open cabinet, chalked scores on the doors, two darts
    still in. The bull is at the origin."""
    oak, parts = p.oak(), []
    board = model("dartboard", tris=700, weight=1.5)
    lo, hi = s.bounds([board])
    s.move(board, (0, -0.030 - hi[1], -(lo[2] + hi[2]) / 2))
    parts.append(board)
    lo, hi = s.bounds([board])
    felt = look("felt", "poly_wool_herringbone", (0.018, 0.045, 0.030), chroma=0.05, size=0.3, rough=1.0, soft=0)
    parts.append(s.box(felt, (0.56, 0.012, 0.56), (0, -0.006, -0.28), weight=0.5))
    for x in (-1, 1):
        parts.append(s.box(oak, (0.018, 0.085, 0.60), (x * 0.288, -0.0425, -0.30), bevel=0.003, grain="z"))
        parts.append(s.box(oak, (0.56, 0.085, 0.018), (0, -0.0425, x * 0.291 - 0.009), bevel=0.003))
    slate = look("slate", None, (0.018, 0.019, 0.020), rough=0.85, patchy=0.4, patch=0.05, prn="chalk", prn_wear=0.5, spots=(0.06, 0.06, 0.058), spot=0.35, spot_wave=0.06, spot_rough=0.9)
    for x, turn in ((-1, -14), (1, 21)):
        door = [s.box(oak, (0.29, 0.020, 0.60), (x * 0.145, 0, -0.30), bevel=0.003, grain="z"),
                s.box(slate, (0.23, 0.006, 0.53), (x * 0.145, -0.011, -0.265), prn="front" if x < 0 else None)]
        parts += [s.move(q, (x * 0.300, -0.075, 0), (0, 0, turn)) for q in door]
    brass, red = p.brass(), look("flight", None, (0.22, 0.02, 0.016), rough=0.7, patchy=0.2)
    front = lo[1]
    for x, z, a, b in ((0.05, 0.085, 6, -8), (-0.035, -0.02, -4, -12)):
        dart = [s.turned(brass, [(0.0012, 0), (0.0012, 0.025), (0.0036, 0.03), (0.0036, 0.075), (0.002, 0.08), (0.002, 0.115), (0, 0.115)], 7)]
        for k in range(2):
            dart.append(s.move(s.box(red, (0.034, 0.0006, 0.034), (0, 0, 0.10)), turn=(0, 0, 90 * k + 30)))
        parts += [s.move(q, (x, front + 0.012, z), (90 + b, 0, a)) for q in dart]
    return parts


def tea_urn():
    """A canteen urn, 0.52 m: a tap, two handles, limed up."""
    metal, parts = steel(), []
    parts.append(s.turned(metal, [(0, 0.045), (0.118, 0.045), (0.122, 0.052), (0.122, 0.40), (0.127, 0.405), (0.127, 0.415), (0.121, 0.418)], 22, weight=1.1))
    parts.append(s.turned(metal, [(0.123, 0.415), (0.118, 0.425), (0.08, 0.452), (0.03, 0.465), (0, 0.467)], 22))
    black = look("bakelite", None, (0.014, 0.012, 0.011), rough=0.35, patchy=0.2, worn=(0.05, 0.04, 0.035), wear=0.3)
    parts.append(s.turned(black, [(0.008, 0.463), (0.009, 0.478), (0.022, 0.486), (0.020, 0.500), (0, 0.505)], 12))
    for k in range(3):
        a = k * TAU / 3 + math.pi / 6
        parts.append(s.turned(black, [(0.014, 0), (0.016, 0.02), (0.012, 0.05)], 8, (0.095 * math.cos(a), 0.095 * math.sin(a), 0)))
    for x in (-1, 1):
        parts.append(s.rope(black, s.curve([(x * 0.120, 0, 0.36), (x * 0.158, 0, 0.355), (x * 0.158, 0, 0.29), (x * 0.120, 0, 0.285)], count=7), 0.016, 7))
    brass = p.brass()
    parts.append(rod(brass, (0, -0.118, 0.10), (0, -0.175, 0.10), 0.018, 8))
    parts.append(s.rope(brass, s.curve([(0, -0.168, 0.105), (0, -0.182, 0.092), (0, -0.184, 0.066)], count=5), 0.017, 8))
    parts.append(rod(brass, (0, -0.165, 0.10), (0, -0.165, 0.130), 0.012, 7))
    parts.append(rod(black, (-0.022, -0.165, 0.134), (0.022, -0.165, 0.134), 0.013, 7))
    parts.append(s.turned(p.GLASS(), [(0.006, 0.12), (0.006, 0.36)], 8, (0.055, -0.121, 0)))
    for z in (0.115, 0.36):
        parts.append(rod(brass, (0.055, -0.108, z), (0.055, -0.128, z), 0.017, 8))
    return parts


def curtains_pair():
    """Faded curtains on a brass rod for a window 1.5 m wide and 1.4 m high; the
    rod's middle is at the origin."""
    cloth = p.cloth("curtain", "floral_jacquard", (0.20, 0.085, 0.055), size=0.5, chroma=0.1, contrast=1.6, dirt=0.5, spots=(0.28, 0.17, 0.12), spot=0.3, spot_wave=0.25, spot_rough=0.95, wrinkle=0.2)
    brass, parts = p.brass(), []
    parts.append(rod(brass, (-0.83, -0.075, 0), (0.83, -0.075, 0), 0.018, 8))
    for x in (-1, 1):
        parts.append(bead(brass, 0.021, (x * 0.845, -0.075, 0), hole=0.3))
        parts.append(rod(brass, (x * 0.79, 0, 0), (x * 0.79, -0.075, 0), 0.011, 6))
        parts.append(s.turned(brass, [(0.024, 0), (0.024, 0.004), (0, 0.006)], 10, (x * 0.79, 0, 0), (90, 0, 0)))
    for x, wide, seed in ((-1, 0.48, 3), (1, 0.33, 8)):
        rng = np.random.default_rng(seed)
        q = rng.uniform(0, TAU, 6)

        def hang(u, v, x=x, wide=wide, q=q):
            flare = 1 + 0.16 * v
            edge = x * (0.79 - u * wide * flare)
            fold = math.sin(u * TAU * 7 + 0.5 * math.sin(v * 3 + q[0])) * (0.020 + 0.010 * v) + math.sin(u * TAU * 3 + q[1] + v) * 0.012 * v
            rings_ = 0.012 * abs(math.sin(u * TAU * 3.5)) * math.exp(-v * 12)
            return edge, min(-0.075 + fold, -0.012), 0.012 - rings_ - v * (1.42 + 0.012 * math.sin(u * TAU * 7 + 1))

        parts.append(s.sheet(cloth, hang, 48, 9, (1.0, 1.42), angle=80, weight=0.8))
    return parts


def coat_stand():
    """A bentwood stand 1.86 m high, a cap and a scarf left on it."""
    oak, parts = p.oak(), []
    parts.append(s.turned(oak, [(0.018, 0.10), (0.024, 0.16), (0.022, 0.9), (0.019, 1.70), (0.026, 1.72), (0.020, 1.77), (0.028, 1.80), (0.018, 1.845), (0, 1.86)], 12, weight=0.8))
    for k in range(4):
        a = k * TAU / 4 + 0.3
        c, d = math.cos(a), math.sin(a)
        foot = s.curve([(0.02 * c, 0.02 * d, 0.50), (0.085 * c, 0.085 * d, 0.36), (0.13 * c, 0.13 * d, 0.16), (0.24 * c, 0.24 * d, 0.02), (0.29 * c, 0.29 * d, 0.012)], count=10)
        parts.append(s.rope(oak, foot, 0.028, 7, weight=0.8))
        arm = s.curve([(0.018 * c, 0.018 * d, 1.50), (0.09 * c, 0.09 * d, 1.56), (0.17 * c, 0.17 * d, 1.66), (0.215 * c, 0.215 * d, 1.75), (0.19 * c, 0.19 * d, 1.79)], count=9)
        parts.append(s.rope(oak, arm, 0.022, 7, weight=0.8))
        low = s.curve([(0.018 * c, 0.018 * d, 1.45), (0.10 * c, 0.10 * d, 1.43), (0.135 * c, 0.135 * d, 1.48), (0.115 * c, 0.115 * d, 1.52)], count=7)
        parts.append(s.rope(oak, low, 0.018, 6, weight=0.8))
    parts.append(s.rope(oak, ring((0, 0, 0.27), 0.108, "z", 18), 0.018, 6, closed=True, weight=0.8))
    wool = p.cloth("cap", "poly_wool_herringbone", (0.052, 0.045, 0.036), size=0.16, dirt=0.4)
    a = 0.3 + TAU / 2 + TAU / 4
    at = (0.20 * math.cos(a), 0.20 * math.sin(a), 1.715)
    cap = [s.turned(wool, [(0.085, 0.0), (0.098, 0.006), (0.120, 0.034), (0.118, 0.056), (0.075, 0.074), (0.010, 0.080), (0.008, 0.086), (0, 0.087)], 18, squash=(0.95, 1.12), angle=70)]
    brim = [(0.082 * math.cos(q) * 0.95, 0.10 * math.sin(q) - 0.0) for q in np.linspace(math.pi, TAU, 10)] + [(0.075 * math.cos(q), -0.05 + 0.105 * math.sin(q)) for q in np.linspace(TAU, math.pi, 10)]
    cap.append(s.plate(wool, brim, 0.005, (0, -0.02, 0.004), (-9, 0, 0)))
    parts += [s.move(q, at, (18, -24, 40)) for q in cap]
    scarf = p.cloth("scarf", "knitted_fleece", (0.17, 0.028, 0.022), size=0.2, dirt=0.4)
    a = 0.3
    c, d = 0.118 * math.cos(a), 0.118 * math.sin(a)
    line = s.curve([(c - 0.035, d - 0.055, 0.86), (c - 0.030, d - 0.045, 1.2), (c - 0.012, d - 0.025, 1.45), (c, d, 1.505), (c + 0.012, d + 0.028, 1.45), (c + 0.02, d + 0.05, 1.2), (c + 0.028, d + 0.055, 1.02)], count=30)
    parts.append(s.rope(scarf, line, 0.085, 8, flat=0.32, taper=[1.15] * 9 + [0.9, 0.75, 0.65, 0.6, 0.55, 0.55, 0.6, 0.7, 0.8, 0.9] + [1.15] * 11, weight=0.8))
    return parts


# Corners --------------------------------------------------------------------------


def _mop(strands, spread=1.0):
    """A string mop, head down, its handle up z from the origin."""
    parts = [rod(p.pine(), (0, 0, 0.09), (0, 0, 1.36), 0.026, 8), s.turned(p.galvanised(), [(0.020, 0.085), (0.036, 0.09), (0.036, 0.125), (0.018, 0.17)], 10)]
    rng = np.random.default_rng(6)
    for k in range(strands):
        a = k * 2.39996
        r = 0.028 * math.sqrt((k + 0.5) / strands)
        out = r / 0.028 * rng.uniform(0.07, 0.13) * spread
        c, d = math.cos(a), math.sin(a)
        path = s.curve([(r * c, r * d, 0.11), ((r + out * 0.45) * c, (r + out * 0.45) * d, 0.06), ((r + out) * c, (r + out) * d, 0.010), ((r + out * 1.25) * c + 0.02 * d, (r + out * 1.25) * d, 0.007)], count=5)
        parts.append(s.rope(p.ROPE(), path, 0.017, 3, HEMP, tint=(0.9, 0.95, 1.0), ends=False))
    return parts


def broom_and_mop():
    """Leaning in a corner: the wall is behind them, the origin at its foot."""
    broom = model("wooden_broom", tris=1300, weight=0.9)
    lo, hi = s.bounds([broom])
    lean = math.degrees(math.asin(0.24 / (hi[2] - lo[2])))
    s.move(broom, turn=(-lean, 0, 4))
    lo, hi = s.bounds([broom])
    s.move(broom, (-0.20, -hi[1] - 0.003, -lo[2]))
    mop = _mop(46)
    for q in mop:
        s.move(q, turn=(-12, -5, 0))
    lo, hi = s.bounds(mop)
    parts = [broom] + [s.move(q, (0.24, -hi[1] - 0.003, -lo[2])) for q in mop]
    return parts


def bucket_mop():
    """A galvanised bucket of grey water, the mop standing in it."""
    zinc, parts = p.galvanised(), []
    parts.append(s.turned(zinc, [(0, 0.012), (0.098, 0.012), (0.100, 0.0), (0.103, 0.002), (0.143, 0.262), (0.149, 0.266), (0.149, 0.273), (0.141, 0.271), (0.118, 0.12)], 20, weight=1.0))
    water = look("slops", None, (0.045, 0.042, 0.034), rough=0.05, patchy=0.3, patch=0.05, dirt=0.3, soft=0.0)
    parts.append(s.turned(water, [(0.121, 0.135), (0, 0.135)], 20, weight=0.6))
    for z in (0.09, 0.19):
        r = 0.103 + 0.040 * z / 0.262
        parts.append(s.rope(zinc, ring((0, 0, z), r + 0.0008, "z", 20), 0.006, 4, closed=True, weight=0.6))
    for x in (-1, 1):
        parts.append(s.box(zinc, (0.006, 0.034, 0.05), (x * 0.146, 0, 0.225), bevel=0.0015))
    bail = s.curve([(-0.150, 0, 0.252), (-0.135, -0.09, 0.262), (-0.06, -0.165, 0.275), (0.06, -0.165, 0.275), (0.135, -0.09, 0.262), (0.150, 0, 0.252)], count=14)
    parts.append(s.rope(zinc, bail, 0.007, 5))
    parts.append(rod(p.pine(), bail[5], bail[8], 0.022, 8))
    parts += [s.move(q, (0.045, 0.02, 0.03), (-6, -11, 0)) for q in _mop(18, 0.3)]
    return parts


def coal_scuttle():
    """A helmet scuttle of coal with its shovel."""
    iron, parts = p.iron("scuttle", (0.030, 0.029, 0.029), rust=0.4), []

    def shell(u, v, inner=0.0):
        a = u * TAU
        z = v * 0.27
        front = max(0.0, -math.sin(a))
        r = 0.115 + 0.055 * v - inner
        lift = 0.13 * front**2 * v - 0.055 * max(0, math.sin(a)) * v
        return r * math.cos(a) * 0.95, r * math.sin(a) * (1 + 0.55 * front**1.5 * v), 0.035 + z + lift

    parts.append(s.sheet(iron, shell, 22, 5, (0.9, 0.30), wrap=False))
    inside = s.sheet(iron, lambda u, v: shell(1 - u, v, 0.004), 22, 3, (0.9, 0.30), weight=0.7)
    parts.append(inside)
    parts.append(s.rope(iron, np.array([shell(u, 1.0) for u in np.linspace(0, 1, 22, endpoint=False)]), 0.009, 5, closed=True))
    parts.append(s.turned(iron, [(0, 0.036), (0.112, 0.036), (0.095, 0.018), (0.110, 0.0), (0.116, 0.004)], 18))
    bail = s.curve([(-0.155, 0.01, 0.27), (-0.13, 0.03, 0.40), (0, 0.045, 0.46), (0.13, 0.03, 0.40), (0.155, 0.01, 0.27)], count=13)
    parts.append(s.rope(iron, bail, 0.010, 6))
    coal = look("coal", None, (0.012, 0.012, 0.013), rough=0.32, patchy=0.6, patch=0.015, worn=(0.045, 0.045, 0.048), wear=0.4, dirt=0.6, grime=(0.006, 0.006, 0.006))
    rng = random.Random(2)
    for k in range(26):
        a, r = k * 2.4, 0.118 * math.sqrt((k + 0.5) / 26)
        size = rng.uniform(0.034, 0.054)
        front = max(0, -math.sin(a))
        lump = s.box(coal, (size, size * 0.8, size * 0.75), (r * math.cos(a), r * math.sin(a) * (1 + 0.3 * front), 0.225 + 0.06 * (1 - r / 0.118) + 0.045 * front), tuple(rng.uniform(0, 360) for _ in range(3)), jitter=size * 0.2, weight=0.8)
        s.smooth(lump, 15)
        parts.append(lump)
    parts.append(rod(p.oak(), (0.055, 0.02, 0.33), (0.115, 0.13, 0.47), 0.020, 7))
    parts.append(rod(iron, (0.02, -0.045, 0.245), (0.058, 0.025, 0.336), 0.010, 6))
    return parts


def wellingtons():
    """One pair of boots, standing; the row uses it in other colours."""
    parts = [model("rubber_boots", ["rubber_boots_r", "rubber_boots_l"], 1500, weight=0.8)]
    lo, hi = s.bounds(parts)
    co = s.points(parts[0])
    left = co[:, 0] < 0  # bring the two together
    gap = float(co[~left][:, 0].min() - co[left][:, 0].max())
    co[left, 0] += (gap - 0.03) / 2
    co[~left, 0] -= (gap - 0.03) / 2
    s.set_points(parts[0], co)
    return parts


def fill(kit, want):
    """Adds the batch's pieces to `kit` (all, or those `want` names)."""
    for make in (iron_stove, oil_lantern, candle_bottle, ashtray, cards_and_coins, chart_table, pigeonhole_rack, filing_cabinet, settle_bench, pub_table, cloth_table,
                 dartboard_case, tea_urn, curtains_pair, coat_stand, broom_and_mop, bucket_mop, coal_scuttle):
        if want(make.__name__):
            random.seed(make.__name__)
            kit.piece(make.__name__, make())
    if want("wellingtons_row"):
        kit.piece("_wellingtons", wellingtons())
        kit.piece("wellingtons_row", (), [("_wellingtons", (-0.42, -0.02, 0), 4, (1, 1, 1)), ("_wellingtons", (-0.09, 0.01, 0), -7, (0.22, 0.17, 0.20)),
                                          ("_wellingtons", (0.26, 0.0, 0), 11, (0.62, 0.42, 0.40))])
