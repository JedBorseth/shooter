"""The cold store: a 1970s insulated steel food store, the harbour's newest
building, its roof breached, with a loading platform on the freight quay.

Box-profile sheet on a blockwork plinth. The west wall, over the dock, carries
the condensers; the north has the roller doors; the east is painted block under
the sheet, for the lorries; the south corner is where one of them hit it.
Inside: the engine room and packing floor west, the cold hall east, and the
blast freezer behind it with its own dock and ramp.
"""

from __future__ import annotations

import math
import random

from . import finish
from .kit import Block, Face, rubble
from .plan import (
    COLD_STORE, COLLIDERS, DAMP, PARTS, PI, PLATFORM, RUST, STREET, T, WALK, WEED, Wall, band, blocker, clip, cyl, deco,
    lamp_light, light, louvres, place, roof, shaded, solid, stain, stair, streak, tube,
)

SHEET, PANEL, FOAM, ZINC, DARK = "cladding_sage", "soffit", "render_ochre", "steel_galv", "steel_painted_dark"
CEILING = 5.4
DADO = 1.4  # how high the walls inside are painted
HOLE = (24.0, 30.0, -16.5, -11.5)


def hull(points, look, detail=False):
    PARTS.append({"kind": "hull", "look": look, "points": points, **({"detail": True} if detail else {})})


def torn(block, side, a0, a1, y0, y1, seed=0, flap=None):
    """Sheets gone from the wall: the rails they hung on, and the foam behind
    them, yellowed and pecked away. `flap` (-1 or 1): the next sheet still
    hangs by one edge, curled out. The collision stays shut."""
    rng = random.Random(seed)
    face = block.face[side]
    block.walls[side].holes.append((a0, a1, y0, y1, False))
    face.box(a0, a1, y0, y1, -T, -T + 0.02, PANEL, detail=False)
    face.box(a0, a1, y0, y1, -T + 0.02, -0.24, ZINC, detail=False)
    n, m = max(1, round((a1 - a0) / 0.42)), max(1, round((y1 - y0) / 0.5))
    for i in range(n):
        for j in range(m):
            if rng.random() < 0.14:
                continue
            d = -0.075 - 0.13 * rng.random() ** 2.5
            face.box(a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n, y0 + (y1 - y0) * j / m,
                     y0 + (y1 - y0) * (j + 1) / m, -0.25, d, FOAM)
    y = y0 + 0.35
    while y < y1:
        face.box(a0, a1, y, y + 0.05, -0.08, -0.012, ZINC)
        face.box(a0, a1, y + 0.05, y + 0.062, -0.08, -0.05, ZINC)
        y += 1.05
    # The cut edges of the sheets round it, bent.
    for a, s in ((a0, 1), (a1, -1)):
        y = y0
        while y < y1 - 0.05:
            top = min(y1, y + rng.uniform(0.25, 0.7))
            w = rng.uniform(0.02, 0.16)
            out = rng.uniform(0.01, 0.09)
            face.hull([(a, y, -0.012), (a, top, -0.012), (a, y, 0.0), (a, top, 0.0), (a + s * w, y + 0.05, out),
                       (a + s * w * 0.6, top - 0.03, out), (a + s * w, y + 0.05, out + 0.008)], SHEET)
            y = top
    if flap:
        a, s, w = (a0, 1, 0.24) if flap > 0 else (a1, -1, 0.24)
        prev = (a, 0.0)
        for k in range(1, 5):
            t = k * 0.34
            nxt = (prev[0] + s * w * math.cos(t), prev[1] + w * math.sin(t))
            drop = 0.05 * k * k * 0.4
            face.hull([(p[0], y, p[1] + q) for p, dy in ((prev, drop * 0.7), (nxt, drop)) for y in (y0 + 0.12 - dy, y1 - 0.1 - dy)
                       for q in (0.0, 0.01)], SHEET, detail=False)
            prev = nxt


def flashings(block):
    """Plinth, drip, corners, eaves: the folded trims that finish a sheet building."""
    x0, x1, z0, z1 = COLD_STORE
    cuts = {"N": [(15.4, 18.0), (20.5, 30.0)], "W": [(-14.0, -11.5)], "S": [(24.5, 27.0), (32.9, 34.1)], "E": [(-20.5, -11.0), (-10.9, -8.4), (-5.1, -3.9)]}
    for side, face in block.face.items():
        a0, a1 = (x0, x1) if side in "NS" else (z0, z1)
        if side != "E":
            face.course(a0, a1, STREET, 0.95, 0.03, "blockwork_painted", cuts[side], bevel=0.0)
            face.course(a0, a1, 0.95, 0.035, 0.055, "paint_grey", cuts[side])
        face.course(a0 - 0.05, a1 + 0.05, 5.82, 0.2, 0.05, "paint_navy" if side == "W" else "paint_grey")
        for a, s in ((a0, 1), (a1, -1)):
            if side in "SE" and a == a1:
                continue  # the crushed corner has its own
            face.box(*sorted((a - s * 0.012, a + s * 0.2)), 0.0 if side == "E" else 0.99, 5.82, -0.01, 0.02, "paint_grey", detail=False)
    for x in (x0 - 0.05, x1 - T):
        deco(x, x + T + 0.05, 6.0, 6.05, z0, z1, "paint_grey")
    for z in (z0 - 0.05, z1 - T):
        deco(x0 - 0.05, x1 + 0.05, 6.0, 6.05, z, z + T + 0.05, "paint_grey")


def fan(face, a, y, d, r=0.36):
    """An axial fan in its ring, behind a wire guard."""
    ring = [(a + r * math.cos(t), y + r * math.sin(t)) for t in (2 * PI * i / 14 for i in range(15))]
    face.tube([(u, v, d + 0.02) for u, v in ring], 0.022, DARK, sides=5)
    face.box(a - r, a + r, y - r, y + r, d - 0.02, d + 0.004, "paint_black")
    for i in range(5):
        t = 2 * PI * i / 5 + a
        c, s = math.cos(t), math.sin(t)
        face.hull([(a + c * q - s * w, y + s * q + c * w, d + 0.012 + k) for q, w, k in
                   ((0.06, 0.05, 0.0), (0.06, -0.05, 0.03), (r * 0.92, 0.11, 0.0), (r * 0.92, -0.08, 0.04))], ZINC)
    face.box(a - 0.07, a + 0.07, y - 0.07, y + 0.07, d, d + 0.06, DARK)
    for q in (0.33, 0.66):
        face.tube([(a + (u - a) * q, y + (v - y) * q, d + 0.075) for u, v in ring[::2]], 0.005, ZINC, sides=4)
    for i in range(4):
        t = PI * i / 4
        c, s = math.cos(t) * r, math.sin(t) * r
        face.tube([(a - c, y - s, d + 0.075), (a + c, y + s, d + 0.075)], 0.005, ZINC, sides=4)


def condensers(block):
    """Three condensing units on a steel gantry over the yard, and their pipes."""
    f = block.face["W"]
    a0, a1, y = -10.1, -4.7, 3.5
    f.box(a0, a1, y - 0.14, y, 0.95, 1.05, "paint_blue", detail=False)
    f.box(a0, a1, y - 0.14, y, 0.02, 0.1, "paint_blue", detail=False)
    f.box(a0, a1, y - 0.02, y + 0.015, 0.05, 1.0, "grate", detail=False)
    for i in range(5):
        a = a0 + 0.06 + (a1 - a0 - 0.12) * i / 4
        f.box(a - 0.04, a + 0.04, y - 0.14, y, 0.0, 1.05, "paint_blue")
        f.hull([(a + q, yy, d) for q in (-0.03, 0.03) for yy, d in ((y - 0.95, 0.0), (y - 1.05, 0.0), (y - 0.14, 0.92), (y - 0.14, 1.02))], "paint_blue")
        f.box(a - 0.08, a + 0.08, y - 1.15, y - 0.85, 0.0, 0.015, "paint_blue")
    for k, (c0, c1, h, look) in enumerate(((-9.95, -8.35, 1.15, "paint_cream"), (-8.05, -6.75, 1.0, "paint_grey"), (-6.4, -4.85, 1.15, "paint_cream"))):
        yb = y + 0.1
        for c in (c0 + 0.12, c1 - 0.12):
            f.box(c - 0.05, c + 0.05, y, yb, 0.15, 0.95, DARK)
        f.box(c0, c1, yb, yb + h, 0.14, 0.92, look, bevel=0.015, detail=False)
        f.box(c0 - 0.02, c1 + 0.02, yb + h, yb + h + 0.05, 0.12, 0.96, look, bevel=0.01)
        n = 2 if c1 - c0 > 1.4 else 1
        for i in range(n):
            fan(f, c0 + (c1 - c0) * (i + 0.5) / n, yb + h / 2, 0.92, 0.35 if n == 2 else 0.42)
        for i in range(9):  # the coil at the end you see from the lane
            q = yb + 0.12 + i * (h - 0.24) / 8
            f.box(c1 - 0.001, c1 + 0.012, q, q + 0.02, 0.22, 0.84, ZINC)
        streak(*f.point((c0 + c1) / 2, y - 0.16, 0.0), f.yaw(), 0.5 + 0.2 * k, 1.8, SHEET, False, w=0.5, seed=k)
    for d, r, yy, look in ((0.1, 0.075, 4.95, "insulation"), (0.27, 0.05, 5.0, "paint_yellow")):
        f.tube([(-5.0, y + 0.8, d), (-5.0, yy, d), (-10.6, yy, d), (-10.6, yy, -0.1)], r, look, sides=10, detail=False)
        for a in (-9.1, -7.4, -5.7):
            f.tube([(a, yy, d), (a, y + 0.95, d), (a, y + 0.95, 0.3)], r * 0.7, look, sides=8)
            f.box(a + 0.3, a + 0.34, yy - r - 0.03, yy + r + 0.03, 0.0, d + r + 0.03, ZINC)
    for a in (a0, (a0 + a1) / 2, a1):
        f.tube([(a, y, 1.03), (a, y + 1.0, 1.03)], 0.02, ZINC, sides=5)
    # Its cat ladder stops short: the bottom length is chained up.
    for s in (-0.2, 0.2):
        f.tube([(-10.45 + s, 2.75, 0.2), (-10.45 + s, 4.6, 0.2)], 0.02, ZINC, sides=5)
    for i in range(6):
        f.tube([(-10.65, 2.85 + i * 0.3, 0.2), (-10.25, 2.85 + i * 0.3, 0.2)], 0.012, ZINC, sides=4)


def slab_door(face, a0, a1, y0, y1, rail, d=0.05, look="insulation"):
    """An insulated sliding door, run back along its rail (`rail`: a0, a1)."""
    face.box(a0, a1, y0 + 0.03, y1, d, d + 0.12, look, bevel=0.02, detail=False)
    for y in (y0 + 0.35, (y0 + y1) / 2, y1 - 0.3):
        face.box(a0 + 0.05, a1 - 0.05, y, y + 0.05, d + 0.12, d + 0.132, ZINC)
    face.box(a0 + 0.02, a1 - 0.02, y0 + 0.05, y0 + 0.34, d + 0.12, d + 0.128, ZINC)
    face.tube([(a0 + 0.2, y0 + 0.85, d + 0.13), (a0 + 0.2, y0 + 0.9, d + 0.2), (a0 + 0.2, y0 + 1.35, d + 0.2), (a0 + 0.2, y0 + 1.4, d + 0.13)], 0.014, DARK, sides=6)
    face.box(rail[0], rail[1], y1 + 0.08, y1 + 0.17, 0.0, d + 0.1, ZINC, detail=False)
    for a in (a0 + 0.3, a1 - 0.3):
        face.box(a - 0.05, a + 0.05, y1 - 0.12, y1 + 0.14, d + 0.1, d + 0.14, DARK)
        face.tube([(a, y1 + 0.17, d + 0.09), (a, y1 + 0.17, d + 0.15)], 0.055, DARK, sides=10)


def west(block):
    f = block.face["W"]
    # A blue band, half its sheets faded, and the name over the dock.
    for i in range(20):
        a = -24.0 + i
        f.box(a, a + 0.996, 5.02, 5.82, 0.0, 0.018 + 0.004 * (i % 2), "paint_blue" if i not in (4, 11) else "paint_teal", detail=False)
    f.text("COLD STORE", -7.0, 5.17, 0.022, 0.62, "paint_white", depth=0.012)
    f.text("BREAKWATER ICE CO.", -18.9, 5.2, 0.022, 0.5, "paint_white", depth=0.012)
    f.text("3", -21.9, 2.2, 0.006, 2.3, "paint_navy", depth=0.004)
    condensers(block)
    slab_door(f, -11.35, -8.85, WALK, 2.85, (-14.1, -8.7))
    torn(block, "W", -19.6, -17.9, 1.9, 4.4, seed=3, flap=-1)
    torn(block, "W", -6.1, -5.1, 1.35, 2.9, seed=8)
    # The engine room breathes here: louvres, a relief line, the drain.
    louvres("z", 13.98, 13.9, -17.0, -15.4, 3.0, 4.3, False, look="louvre_paint")
    f.box(-17.0, -15.4, 3.0, 4.3, 0.0, 0.01, "paint_black")
    for a, h in ((-22.9, 6.9), (-22.6, 6.5)):
        f.tube([(a, 1.2, -0.05), (a, 1.2, 0.12), (a, h, 0.12), (a, h + 0.12, 0.2), (a, h + 0.05, 0.3)], 0.045, "paint_yellow", sides=8)
        for y in (2.0, 3.6, 5.3):
            f.box(a - 0.07, a + 0.07, y, y + 0.03, 0.0, 0.17, ZINC)
    f.downpipe(-14.9, 0.0, 5.9, "paint_grey")
    f.downpipe(-4.35, 0.0, 5.9, "paint_grey")
    for a, w, l in ((-14.9, 0.3, 1.6), (-16.2, 1.2, 1.5), (-22.7, 0.4, 2.2)):
        streak(*f.point(a, 2.95, 0.0), f.yaw(), w, l, SHEET, False, w=0.55, seed=round(a))
    band((14.0, -24.0), (14.0, -14.1), f.yaw(), 0.0, 0.8, "blockwork_painted", False, WEED, 0.4, out=0.034)


def roller(face, a0, a1, y0, y1, number, dented=0.0):
    """A roller shutter down in its guides, under its box, with a number."""
    n = round((y1 - y0 - 0.3) / 0.11)
    for i in range(n):
        y = y0 + 0.02 + i * 0.11
        push = dented * math.exp(-((i - n * 0.3) ** 2) / 8.0)
        mid = (a0 + a1) / 2 + 0.2
        for b0, b1, p0, p1 in ((a0, mid, 0.0, push), (mid, a1, push, 0.0)):
            face.hull([(a, yy, d - p) for a, p in ((b0, p0), (b1, p1)) for yy, d in ((y, 0.155), (y + 0.018, 0.18), (y + 0.092, 0.18), (y + 0.108, 0.155))],
                      "paint_grey" if number != "2" else "paint_cream", detail=False)
    for a in (a0, a1):
        face.box(a - 0.06, a + 0.06, y0, y1, -0.01, 0.22, "paint_yellow", bevel=0.006)
        for k in range(4):
            face.box(a - 0.062, a + 0.062, y0 + 0.1 + k * 0.3, y0 + 0.25 + k * 0.3, -0.01, 0.222, "paint_black")
    face.box(a0 - 0.14, a1 + 0.14, y1 - 0.3, y1 + 0.16, -0.01, 0.42, "paint_grey", bevel=0.02, detail=False)
    face.text(number, (a0 + a1) / 2 - 0.45, y0 + 1.15, 0.183, 0.95, "paint_navy", depth=0.006)


def north(block):
    """The freight quay: two bays on the platform under a canopy."""
    f = block.face["N"]
    roller(f, 21.4, 24.4, PLATFORM, 3.95, "1")
    roller(f, 25.9, 28.9, PLATFORM, 3.95, "2", dented=0.14)
    solid(20.5, 30.0, STREET, PLATFORM, -26.6, -24.0, "concrete_wall", bevel=0.03)
    stair("x", -26.4, -24.2, 18.6, 20.5, STREET, PLATFORM, solid=True, fill="concrete_wall", surface="concrete",
          rails=(False, False), tread="kerb_stone", frame="concrete_wall")
    # Steel nosing, rubber bumpers, and a leveller plate let into the deck at each bay.
    deco(20.5, 30.02, PLATFORM - 0.12, PLATFORM + 0.006, -26.62, -26.55, "paint_yellow")
    deco(29.95, 30.02, PLATFORM - 0.12, PLATFORM + 0.006, -26.6, -24.0, "paint_yellow")
    for k in range(16):
        x = 20.6 + k * 0.6
        hull([(x + dx + s, y, z) for dx in (0.0, 0.22) for y, s in ((PLATFORM - 0.115, 0.0), (PLATFORM + 0.008, 0.12)) for z in (-26.624, -26.55)], "paint_black", True)
    for c in (22.9, 27.4):
        deco(c - 1.05, c + 1.05, PLATFORM, PLATFORM + 0.014, -26.5, -24.35, "tread_plate")
        deco(c - 1.05, c + 1.05, PLATFORM, PLATFORM + 0.03, -26.56, -26.46, DARK)
        for s in (-1, 1):
            deco(c + s * 1.07 - 0.04, c + s * 1.07 + 0.04, PLATFORM, PLATFORM + 0.01, -26.5, -24.35, "paint_yellow", detail=True)
            deco(c + s * 1.3 - 0.13, c + s * 1.3 + 0.13, 0.45, 1.0, -26.74, -26.6, "rubber", bevel=0.02)
            streak(c + s * 1.3, 0.45, -26.6, PI, 0.3, 0.42, "concrete_wall", False, RUST, 0.7, seed=round(c + s))
    band((20.5, -26.6), (30.0, -26.6), PI, 0.0, 0.5, "concrete_wall", False, WEED, 0.4)
    # The canopy, on raking brackets, one sheet lost and its gutter dropped at the end.
    for i, x in enumerate((20.6, 22.95, 25.3, 27.65, 29.9)):
        hull([(x + q, y, z) for q in (-0.05, 0.05) for y, z in ((4.62, -24.0), (4.82, -24.0), (4.42, -26.75), (4.56, -26.75))], "paint_blue")
        tube([(x, 4.46, -26.4), (x, 5.75, -24.0)], 0.022, "paint_blue", sides=6)
        if i < 4:
            for k in range(3):
                if (i, k) == (2, 1):
                    continue
                a, b = x + k * 2.35 / 3, x + (k + 1) * 2.35 / 3
                hull([(q, y, z) for q in (a, b + 0.04) for y, z in ((4.83, -23.98), (4.87, -23.98), (4.55, -26.95), (4.59, -26.95))], "roof_sheet")
    for z, y in ((-26.6, 4.6), (-25.3, 4.73)):
        deco(20.5, 30.0, y - 0.1, y, z - 0.04, z + 0.04, "paint_blue")
    tube([(20.4, 4.5, -27.0), (28.0, 4.44, -27.0), (30.1, 4.05, -27.02)], 0.07, "paint_grey", sides=8, detail=False)
    for x in (22.9, 27.4):
        place("batten", x, 4.52, -25.6, 0.0)
        light(x, 4.35, -25.6, 1.5, (1.0, 0.93, 0.82), 6.0, kind="spot", angle=62.0)
    # West of the platform: the staff door's own lamp, meters, a shut hatch.
    f.box(15.2, 18.2, 2.95, 3.02, 0.0, 0.75, "paint_blue", detail=False)
    f.box(18.5, 19.8, 1.75, 2.9, -0.01, 0.07, "paint_grey", bevel=0.01)
    f.box(18.56, 19.13, 1.81, 2.84, 0.07, 0.09, "paint_grey", bevel=0.01)
    f.box(19.17, 19.74, 1.81, 2.84, 0.07, 0.09, "paint_grey", bevel=0.01)
    for a in (19.08, 19.22):
        f.box(a - 0.012, a + 0.012, 2.2, 2.4, 0.09, 0.13, DARK)
    f.tube([(19.15, 2.9, 0.05), (19.15, 5.8, 0.05)], 0.03, ZINC, sides=6)
    torn(block, "N", 30.9, 32.4, 2.6, 5.3, seed=11, flap=1)
    f.downpipe(20.0, 0.0, 5.9, "paint_grey")
    f.downpipe(33.3, 0.0, 5.9, "paint_grey")
    f.text("FREEZER", 32.0, 2.1, 0.004, 0.2, "paint_navy", depth=0.003)
    for a, y, w, l in ((31.6, 2.55, 1.0, 1.5), (22.9, 5.8, 0.5, 0.9), (26.4, 5.8, 0.8, 0.85), (18.1, 5.8, 0.6, 2.2)):
        streak(*f.point(a, y, 0.0), f.yaw(), w, l, SHEET, False, w=0.5, seed=round(a))


def east(block):
    """The lorries' side: painted block under the sheet, and the plant house."""
    f = block.face["E"]
    f.course(-11.0, -5.05, STREET, 2.95, 0.035, "blockwork_painted", [(-10.9, -8.4)], bevel=0.0)
    f.course(-11.0, -5.05, 2.95, 0.04, 0.06, "paint_grey")
    f.course(-11.0, -5.05, 0.9, 0.12, 0.042, "paint_red", [(-11.0, -8.28)], bevel=0.0)
    f.text("3", -7.0, 1.35, 0.037, 1.25, "paint_red", depth=0.004)
    f.boarded_door(-6.3, -5.4, WALK, 2.2, d=0.035, look="paint_red", ledges=ZINC)
    f.lintel(-6.3, -5.4, 2.22, "concrete_wall", d=0.06)
    f.downpipe(-7.9, 0.0, 5.9, "paint_grey", d=0.13)
    louvres("z", 34.02, 34.1, -8.0, -6.2, 3.5, 4.5, False, look="louvre_paint")
    f.box(-8.0, -6.2, 3.5, 4.5, 0.0, 0.012, "paint_black")
    streak(*f.point(-7.1, 3.48, 0.0), f.yaw(), 1.4, 0.5, SHEET, False, w=0.5)
    # The bollard that did not stop the lorry.
    for z, lean in ((-7.95, 0.05),):
        solid(34.42, 34.62, STREET, 0.95, z - 0.1, z + 0.1, None, "metal")
        tube([(34.52, -0.05, z), (34.52 + lean, 0.92, z)], 0.09, "paint_yellow", sides=12, detail=False)
        tube([(34.52 + lean * 0.6, 0.55, z), (34.52 + lean * 0.8, 0.72, z)], 0.093, "paint_black", sides=12)
    # The plant house: a block lean-to with louvred doors, its fans on the roof.
    solid(34.0, 35.2, STREET, 4.6, -20.5, -11.0, "blockwork_painted")
    # Its concrete apron, cast in bays, carries on round to the quay.
    for z0, z1 in ((-24.02, -21.0), (-21.0, -17.7), (-17.7, -14.4), (-14.4, -11.0)):
        deco(34.0, 36.04, -0.05, 0.012, z0 + 0.008, z1 - 0.008, "quay_concrete", bevel=0.008)
    e, s, n = Face("z", 35.2, 1), Face("x", -11.0, 1), Face("x", -20.5, -1)
    hull([(x, y, z) for z in (-20.65, -10.85) for x, y in ((34.0, 5.0), (34.0, 5.06), (35.45, 4.62), (35.45, 4.68))], "roof_sheet_x")
    for z in (-20.5, -11.02):
        hull([(x, y, z + q) for q in (0.0, 0.02) for x, y in ((34.0, 4.58), (35.2, 4.58), (34.0, 5.0), (35.2, 4.66))], SHEET)
    e.gutter(-20.6, -10.9, 4.62, "paint_grey", d=0.12)
    e.downpipe(-11.5, 0.0, 4.6, "paint_grey")
    e.downpipe(-20.2, 0.0, 4.6, "paint_grey")
    for a0, a1 in ((-19.6, -17.8), (-14.0, -12.2)):
        e.box(a0 - 0.1, a1 + 0.1, STREET, 2.75, 0.0, 0.03, "paint_green", detail=False)
        louvres("z", 35.23, 35.29, a0, (a0 + a1) / 2 - 0.03, 0.2, 2.6, False, look="paint_green", posts=2.0, pitch=0.14)
        louvres("z", 35.23, 35.29, (a0 + a1) / 2 + 0.03, a1, 0.2, 2.6, False, look="paint_green", posts=2.0, pitch=0.14)
        e.lintel(a0, a1, 2.78, "concrete_wall", d=0.05)
        e.box(a0 - 0.2, a1 + 0.2, STREET, 0.12, 0.0, 0.5, "concrete_wall", bevel=0.02)
    e.text("AMMONIA", -15.2, 1.9, 0.004, 0.42, "paint_red", depth=0.003)
    for y in (3.35, 3.6):
        e.tube([(-19.9, y, 0.08), (-12.6, y, 0.08)], 0.045, "paint_yellow", sides=8, detail=False)
        for a in (-19.5, -17.2, -14.8):
            e.box(a - 0.02, a + 0.02, y - 0.07, y + 0.07, 0.0, 0.14, ZINC)
    band((35.2, -20.5), (35.2, -11.0), PI / 2, 0.0, 0.7, "blockwork_painted", False, WEED, 0.4, seed=4)
    s.box(34.2, 35.0, 0.9, 2.3, 0.0, 0.05, "paint_grey", bevel=0.01)
    s.box(34.25, 34.95, 0.95, 2.25, 0.05, 0.07, "paint_grey", bevel=0.01)
    n.box(34.2, 35.0, STREET, 2.2, 0.0, 0.05, "paint_green", bevel=0.01)


def crushed(block):
    """The south-east corner: a lorry cut it too fine. Sheets rucked, the
    stanchion bent, the plinth burst, its blocks on the road."""
    rng = random.Random(41)
    s, e = block.face["S"], block.face["E"]
    block.walls["S"].holes.append((32.95, 34.0, 0.35, 2.45, False))
    block.walls["E"].holes.append((-5.05, -4.35, 0.35, 2.45, False))
    # The foam squeezed inside the wall's own thickness, the room's skin whole.
    deco(32.9, 33.72, 0.3, 2.5, -4.34, -4.24, FOAM)
    deco(33.66, 33.76, 0.3, 2.5, -5.1, -4.28, FOAM)
    deco(32.9, 33.7, WALK, 2.5, -4.36, -4.34, PANEL)
    deco(33.64, 33.66, WALK, 2.5, -5.1, -4.34, PANEL)
    hull([(x, y, z) for y, q in ((0.0, 0.0), (2.6, 0.0)) for x, z in ((33.7, -4.3), (33.9, -4.3), (33.7, -4.12), (33.9, -4.12))], "rust_heavy")
    for f, a, s_, wide, bite in ((s, 34.0, -1, 1.05, 0.2), (e, -4.0, -1, 0.72, 0.13)):
        rows = [0.35 + 2.1 * i / 6 for i in range(7)]
        cols = 5
        grid = []
        pleat = [rng.uniform(-0.09, -0.03) if j % 2 == (wide > 1.0) else rng.uniform(0.04, 0.12) for j in range(cols)]
        for i, y in enumerate(rows):
            line = []
            for j in range(cols):
                u = j / (cols - 1)
                deep = -bite * (1 - u) ** 1.2 * math.sin(PI * min(1.0, (y - 0.1) / 2.2))
                if 0 < i < 6 and 0 < j < cols - 1:
                    # Pleats that wander up the sheet, not a pattern.
                    deep += pleat[j] * rng.uniform(0.3, 1.0) + rng.uniform(-0.03, 0.03)
                line.append((a + s_ * u * wide, y + (0.07 * rng.uniform(-1, 1) if 0 < i < 6 else 0.0), deep))
            grid.append(line)
        for i in range(6):
            for j in range(cols - 1):
                if (i, j) in ((3, 0), (2, 1)):
                    continue  # burst through to the foam
                q = [grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]]
                for tri in ((0, 1, 2), (0, 2, 3)):
                    f.hull([(q[k][0], q[k][1], q[k][2] - o) for k in tri for o in (0.0, 0.012)], SHEET, detail=False)
        for y, w, l in ((1.02, 0.012, 0.6), (1.16, 0.04, 0.45), (1.29, 0.01, 0.75)):
            tilt = rng.uniform(-0.07, 0.07)
            if wide < 1.0:
                l, y = l * 0.55, y - 0.16
            f.hull([(a - 0.2 - q * l, y + v + q * tilt, d) for q in (0.0, 1.0) for v in (0.0, w * (1 - 0.6 * q)) for d in (-0.05, 0.052 - 0.03 * q)], "paint_orange")
        f.course(*sorted((a, a - 1.1)), STREET, 0.32, 0.03, "blockwork_painted", bevel=0.0)
    # The corner flashing, torn off its rivets and hanging.
    for y0, y1, x, z in ((2.45, 3.5, 0.0, 0.0), (3.5, 5.82, 0.0, 0.0)):
        for f, a in ((s, 34.0), (e, -4.0)):
            f.box(a - 0.2, a + 0.012, y0, y1, -0.01, 0.02, "paint_grey", detail=False)
    hull([(33.9, 2.62, -4.0), (34.02, 2.62, -3.98), (33.99, 2.55, -4.1), (34.24, 1.5, -3.85), (34.24, 1.5, -3.7), (34.22, 1.5, -3.85), (34.03, 2.5, -4.02)], "paint_grey")
    hull([(34.24, 1.5, -3.85), (34.24, 1.5, -3.7), (34.2, 0.75, -3.78), (34.2, 0.75, -3.66), (34.18, 0.75, -3.78)], "paint_grey")
    rubble(34.15, -3.75, 0.55, 0.16, look="blockwork_painted", seed=6, collide=False, chunks=16)


def south(block):
    """Freight Lane: a strip of office glass, the lane door on its rail."""
    f = block.face["S"]
    for i, a in enumerate((17.9, 19.5, 21.1)):
        block.window("S", a, a + 1.35, 3.35, 4.3, pane="window_office" if i == 1 else "window_dark", frame="paint_navy", panes=(2, 1), trim="paint_grey", lintel=None)
        block.room["S"].box(a - 0.03, a + 1.38, 3.32, 4.33, -0.06, 0.003, PANEL)
    f.course(17.6, 22.75, 4.42, 0.09, 0.3, "paint_grey")
    slab_door(f, 27.15, 29.75, WALK, 2.85, (24.3, 29.95))
    f.box(24.2, 30.1, 3.2, 3.27, 0.0, 0.8, "paint_navy", detail=False)
    for a in (24.4, 27.1, 29.9):
        f.tube([(a, 3.22, 0.72), (a, 3.95, 0.02)], 0.018, ZINC, sides=5)
    f.text("DELIVERIES", 21.0, 2.2, 0.004, 0.42, "paint_navy", depth=0.004)
    torn(block, "S", 30.6, 31.9, 3.4, 5.4, seed=21)
    f.downpipe(23.6, 0.0, 5.9, "paint_grey")
    f.downpipe(14.6, 0.0, 5.9, "paint_grey")
    f.box(22.9, 23.3, 1.3, 1.9, 0.0, 0.18, "paint_grey", bevel=0.015)
    f.tube([(23.1, 1.9, 0.06), (23.1, 5.7, 0.06)], 0.025, ZINC, sides=6)
    for a, y, w, l in ((18.6, 3.3, 0.7, 1.6), (21.8, 3.3, 0.5, 1.1), (31.2, 3.35, 1.0, 1.8), (28.4, 5.8, 0.7, 1.6)):
        streak(*f.point(a, y, 0.0), f.yaw(), w, l, SHEET, False, w=0.55, seed=round(a))
    band((14.0, -4.0), (24.4, -4.0), 0.0, 0.0, 0.6, "blockwork_painted", False, WEED, 0.4, seed=2, out=0.034)


def roofscape():
    """What stands over the parapet: flues, cowls, a tank, the breach's torn lip."""
    for x, z, h, r in ((16.2, -21.4, 8.6, 0.17), (17.0, -21.4, 8.0, 0.13)):
        cyl(x, 5.6, h, z, r, ZINC, sides=14)
        cyl(x, h - 0.1, h + 0.05, z, r + 0.05, ZINC, sides=14)
        hull([(x + math.cos(t) * q, y, z + math.sin(t) * q) for t in (2 * PI * i / 10 for i in range(10)) for q, y in ((r + 0.12, h + 0.2), (0.03, h + 0.36))], ZINC)
    tube([(16.2, 8.1, -21.4), (14.2, 6.0, -23.0)], 0.01, ZINC, sides=4)
    tube([(17.0, 7.6, -21.4), (20.5, 5.7, -23.2)], 0.01, ZINC, sides=4)
    for x, z in ((20.4, -7.4), (32.0, -7.2)):
        deco(x - 0.55, x + 0.55, 5.6, 6.35, z - 0.55, z + 0.55, "paint_grey", bevel=0.02)
        cyl(x, 6.35, 6.75, z, 0.48, ZINC, sides=16)
        hull([(x + math.cos(t) * q, y, z + math.sin(t) * q) for t in (2 * PI * i / 14 for i in range(14)) for q, y in ((0.72, 6.9), (0.1, 7.15))], ZINC)
    deco(18.2, 21.2, 6.1, 7.3, -16.5, -14.4, "paint_cream", bevel=0.03)  # the header tank on its frame
    for x in (18.4, 21.0):
        for z in (-16.3, -14.6):
            deco(x - 0.06, x + 0.06, 5.6, 6.1, z - 0.06, z + 0.06, DARK)


def dado(face, a):
    """The wash-down paint on a wall's foot: green where the work was, blue in
    the halls."""
    return "paint_green" if face.point(a, 0.0, 0.0)[0] < 22.1 else "paint_blue"


MOULD, SCUFF = (0.10, 0.11, 0.07), (0.16, 0.15, 0.13)
AGED = ((0.40, 0.33, 0.20), (0.26, 0.30, 0.29), (0.36, 0.36, 0.30), (0.20, 0.26, 0.22))


def _out(face):
    """The way a wall faces, as a direction."""
    return (0, 0, face.out) if face.axis == "x" else (face.out, 0, 0)


def panels(face, a0, a1, cuts=(), y1=CEILING, rail=None):
    """A room's side of an insulated panel wall: joints, a painted foot, and a
    concrete kerb."""
    n = round((a1 - a0) / 1.2)
    rng = random.Random(round(face.plane * 10) + face.out)
    for i in range(n):
        p, q = a0 + (a1 - a0) * i / n + 0.012, a0 + (a1 - a0) * (i + 1) / n - 0.012
        parts = [(p, 22.0), (22.25, q)] if face.axis == "x" and p < 22.0 < q else [(p, q)]
        for c0, c1 in cuts:
            parts = [k for s0, s1 in parts for k in ((s0, min(s1, c0)), (max(s0, c1), s1)) if k[1] - k[0] > 0.02]
        for s0, s1 in parts:
            face.box(s0, s1, WALK + 0.2, DADO, 0.0, 0.01, dado(face, (s0 + s1) / 2), detail=False)
        # Above it the sheets have aged apart: some yellowed, some swapped for newer ones.
        over = [c1 - c0 for c0, c1 in cuts if c0 - 0.6 < (p + q) / 2 < c1 + 0.6]
        low = 2.86 if over and max(over) < 3.2 else DADO if not over else 0.0
        if low:  # and dirt has run down out of the joints
            tone, w = rng.choice(AGED), rng.choice((0.12, 0.3, 0.45, 0.6))
            rows, cols = (low, low + (0.5 if over else 1.1), 3.7, 4.7), (p, p + rng.uniform(0.06, 0.2), q - rng.uniform(0.06, 0.2), q)
            v = [face.point(a, y, 0.002) for y in rows for a in cols]
            runs = {(y, a): rng.uniform(0.1, 0.5) * (0.5 if y == low else 1.0) for y in rows for a in (p, q)}
            mix = [(*MOULD, max(w * 0.6, runs[y, a]), 1.0) if a in (p, q) else (*tone, w * (1.0 if y == low else 0.6), 1.0) for y in rows for a in cols]
            shaded(PANEL, v, [(4 * r + k, 4 * r + k + 1, 4 * r + k + 5, 4 * r + k + 4) for r in range(3) for k in range(3)], mix, _out(face), False)
        face.box(p, q, 4.62, 4.8, 0.0, 0.003, dado(face, (p + q) / 2), detail=False)
    for i in range(1, n):
        a = a0 + (a1 - a0) * i / n
        over = [c1 - c0 for c0, c1 in cuts if c0 - 0.1 < a < c1 + 0.1]
        if not over or max(over) < 3.2:  # over a door the joint starts at its head
            face.box(a - 0.012, a + 0.012, 2.85 if over else WALK, y1, 0.0, 0.007, DARK, detail=True)
    face.course(a0, a1, WALK, 0.2, 0.07, "concrete_wall", cuts, bevel=0.02)
    if rail:
        face.course(*rail, WALK + 0.75, 0.16, 0.05, ZINC, cuts, bevel=0.01)


def weather(face, a0, a1, cuts=(), seed=0):
    """Months without power: mould up from the kerb and down from the
    ceiling, dents where the trucks swung."""
    rng = random.Random(seed)
    spans = [(a0, a1)]
    for c0, c1 in cuts:
        spans = [q for s0, s1 in spans for q in ((s0, min(s1, c0 - 0.08)), (max(s0, c1 + 0.08), s1)) if q[1] - q[0] > 0.3]
    for k, (s0, s1) in enumerate(spans):
        p, q = face.point(s0, 0, 0), face.point(s1, 0, 0)
        band((p[0], p[2]), (q[0], q[2]), face.yaw(), WALK + 0.2, WALK + rng.uniform(0.65, 1.0), dado(face, (s0 + s1) / 2), False, MOULD, 0.42, fade=0.45, out=0.014, seed=seed + k)
        band((p[0], p[2]), (q[0], q[2]), face.yaw(), CEILING - 0.02, CEILING - 0.6, PANEL, False, MOULD, 0.34, fade=-0.4, out=0.003, seed=seed + k + 9)
        for _ in range(round((s1 - s0) / 3.0)):
            a, y = rng.uniform(s0 + 0.3, s1 - 0.9), WALK + rng.uniform(0.6, 1.1)
            face.hull([(a + u, y + v + u * 0.06, 0.016 + d) for u in (0.0, rng.uniform(0.2, 0.6)) for v in (0.0, 0.018) for d in (0.0, 0.002)], DARK)


def opened(face, a0, a1, y0, y1, seed):
    """A panel's skin torn down inside: the foam bare, the skin hanging in
    curled strips from the bottom of the tear."""
    rng = random.Random(seed)
    n = 11
    left = 0.0
    lo, hi = [], []
    for i in range(n + 1):
        u = i / n
        left = min(1.0, max(0.0, left + rng.uniform(-0.35, 0.4)))
        lo.append((a0 + (a1 - a0) * u, y0 + (y1 - y0) * (0.05 + 0.3 * left * (0.4 + u))))
        hi.append((a0 + (a1 - a0) * u, y1 - (y1 - y0) * (0.35 * (1 - u) ** 2 + rng.uniform(0.0, 0.07))))
    for i in range(n):
        d = 0.004 + 0.003 * rng.random()
        face.hull([(a, y, q) for a, y in (lo[i], lo[i + 1], hi[i], hi[i + 1]) for q in (0.0, d)], FOAM, detail=False)
    i = 0
    while i < n:
        k = min(n, i + rng.randint(1, 3))
        (pa, py), (qa, qy) = lo[i], lo[k]
        drop, out = rng.uniform(0.1, 0.38), rng.uniform(0.05, 0.16)
        m = (py + qy) / 2
        face.hull([(pa, py, 0.0), (qa, qy, 0.0), (pa, py, 0.012), (qa, qy, 0.012), (pa + 0.02, m - drop * 0.5, out), (qa - 0.02, m - drop * 0.5, out)], SHEET)
        face.hull([(pa + 0.02, m - drop * 0.5, out), (qa - 0.02, m - drop * 0.5, out), (pa + 0.02, m - drop * 0.5, out + 0.01), ((pa + qa) / 2, m - drop, out * 0.7), ((pa + qa) / 2 + 0.02, m - drop, out * 0.7 + 0.01)], PANEL)
        i = k


def curtain(face, a0, a1, y1, gone=(), seed=0):
    """A strip curtain on its rail: most of its strips tied back or torn off."""
    rng = random.Random(seed)
    face.box(a0, a1, y1 - 0.08, y1, 0.0, 0.05, ZINC)
    n = round((a1 - a0) / 0.18)
    for i in range(n):
        u = (i + 0.5) / n
        a = a0 + (a1 - a0) * u
        edge = min(u, 1 - u) * (a1 - a0)
        low = WALK + 0.1 if edge < 0.42 else y1 - rng.uniform(0.15, 0.6)
        if edge >= 0.42 and rng.random() < 0.35:
            continue
        lean = rng.uniform(-0.05, 0.05)
        face.hull([(a + s * 0.095 + (lean if y < y1 - 0.1 else 0.0), y, 0.02 + 0.012 * (i % 2) + q) for s in (-1, 1) for y in (low, y1 - 0.05) for q in (0.0, 0.004)], "glass_tint")


def carton_load(x, y, z, w, d, layers, look, seed, sag=0.0):
    """A pallet of frozen-food cartons, w along x by d along z."""
    rng = random.Random(seed)
    for k in range(3):
        deco(x - w / 2, x + w / 2, y, y + 0.09, z - d / 2 + k * (d - 0.1) / 2, z - d / 2 + k * (d - 0.1) / 2 + 0.1, "timber_weathered", detail=True)
    deco(x - w / 2, x + w / 2, y + 0.09, y + 0.12, z - d / 2, z + d / 2, "timber_weathered")
    nx, nz = max(1, round(w / 0.42)), max(1, round(d / 0.36))
    for k in range(layers):
        for i in range(nx):
            for j in range(nz):
                if k == layers - 1 and rng.random() < 0.3:
                    continue
                cx, cz = x - w / 2 + w * (i + 0.5) / nx, z - d / 2 + d * (j + 0.5) / nz
                hx, hz = w / nx / 2 - 0.006, d / nz / 2 - 0.006
                y0 = y + 0.12 + k * 0.245
                ox, oz = rng.uniform(-0.012, 0.012) + sag * k * 0.02, rng.uniform(-0.012, 0.012)
                deco(cx - hx + ox, cx + hx + ox, y0, y0 + 0.24, cz - hz + oz, cz + hz + oz, look)
                if seed % 5 < 2:
                    continue
                deco(cx - hx + ox - 0.002, cx + hx + ox + 0.002, y0 + 0.1, y0 + 0.14, cz - hz + oz - 0.002, cz + hz + oz + 0.002,
                     ("paint_blue", "paint_teal", "paint_red")[seed % 3], detail=True)


def racking(axis, wall, out, a0, a1, bays, levels, seed, empty=()):
    """Pallet racking along a wall (`axis` "z": the wall is x = wall), loads in
    all but the `empty` (bay, level) places. A player bumps into all of it."""
    rng = random.Random(seed)
    depth, step = 1.0, (a1 - a0) / bays
    x0, x1 = sorted((wall + out * 0.05, wall + out * (0.05 + depth)))
    top = levels[-1] + 1.35
    blocker(min(wall, x0), max(wall, x1), WALK, top, a0 - 0.05, a1 + 0.05)
    for i in range(bays + 1):
        a = a0 + step * i
        for x in (x0 + 0.04, x1 - 0.04):
            deco(x - 0.045, x + 0.045, WALK, top, a - 0.04, a + 0.04, "paint_blue")
            deco(x - 0.08, x + 0.08, WALK, WALK + 0.02, a - 0.08, a + 0.08, DARK, detail=True)
        y = WALK + 0.2
        k = 0
        while y < top - 0.7:
            p, q = (x0 + 0.05, x1 - 0.05) if k % 2 else (x1 - 0.05, x0 + 0.05)
            tube([(p, y, a), (q, y + 0.8, a)], 0.016, "paint_blue", sides=5)
            y, k = y + 0.8, k + 1
        deco(x0 if out < 0 else x1 - 0.12, x0 + 0.12 if out < 0 else x1, WALK, WALK + 0.45, a - 0.09, a + 0.09, "paint_yellow", bevel=0.01)
    for b in range(bays):
        for lv, y in enumerate((WALK, *levels)):
            if lv:
                for x in (x0 + 0.03, x1 - 0.03):
                    deco(x - 0.025, x + 0.025, y - 0.13, y, a0 + step * b + 0.04, a0 + step * (b + 1) - 0.04, "paint_orange")
            for h in range(2):
                if (b, lv, h) in empty or (b, lv) in empty:
                    continue
                c = a0 + step * (b + 0.27 + 0.46 * h)
                carton_load((x0 + x1) / 2, y, c, depth - 0.12, step * 0.43, rng.choice((3, 4, 4)), rng.choice(("paper_brown", "paper_brown", "goods_white")),
                            seed * 17 + b * 5 + lv * 3 + h, sag=rng.choice((0.0, 0.0, 0.6)))


def compressor(x, z, look):
    """An ammonia compressor on its plinth: motor, belt guard, a block with
    its heads in a vee, and the frosted suction rising off it. 1.9 m along z."""
    b = WALK + 0.22
    deco(x - 0.5, x + 0.5, b, b + 0.1, z - 0.9, z + 0.9, DARK)
    # Motor.
    tube([(x, b + 0.42, z - 0.85), (x, b + 0.42, z - 0.18)], 0.28, "paint_grey", sides=18, detail=False)
    for i in range(12):
        t = 2 * PI * i / 12
        tube([(x + 0.285 * math.cos(t), b + 0.42 + 0.285 * math.sin(t), z - 0.78), (x + 0.285 * math.cos(t), b + 0.42 + 0.285 * math.sin(t), z - 0.24)], 0.012, "paint_grey", sides=4)
    deco(x - 0.12, x + 0.12, b + 0.68, b + 0.82, z - 0.62, z - 0.38, "paint_grey", bevel=0.01)
    # Belt guard between motor and block.
    hull([(x + 0.36 * math.cos(t), b + 0.46 + 0.36 * math.sin(t), z + q) for t in (2 * PI * i / 16 for i in range(16)) for q in (-0.14, 0.04)], "paint_yellow")
    # Crankcase and heads.
    hull([(x + sx * w, y, zz) for zz in (z + 0.08, z + 0.82) for sx in (-1, 1) for y, w in ((b + 0.1, 0.3), (b + 0.5, 0.36), (b + 0.66, 0.2))], look)
    for sx in (-1, 1):
        for zz in (z + 0.27, z + 0.63):
            hull([(x + sx * (0.16 + 0.24 * q) + sx * w * 0.7, b + 0.55 + 0.3 * q - w * 0.6, zz + d) for q in (0.0, 1.0) for w in (-0.12, 0.12) for d in (-0.13, 0.13)], look)
            hull([(x + sx * (0.4 + 0.07 * q) + sx * w * 0.7, b + 0.85 + 0.08 * q - w * 0.6, zz + d) for q in (0.0, 1.0) for w in (-0.14, 0.14) for d in (-0.15, 0.15)], ZINC, True)
    tube([(x, b + 0.66, z + 0.45), (x, 2.7, z + 0.45), (x - 0.5, 3.1, z + 0.45), (x - 0.5, 4.1, z + 0.45)], 0.085, PANEL, sides=12, detail=False)
    tube([(x + 0.42, b + 0.9, z + 0.63), (x + 0.42, 3.4, z + 0.63), (x + 0.42, 4.3, z + 0.63)], 0.045, "paint_yellow", sides=8, detail=False)
    for y in (1.75, 2.35):
        cyl(x, y, y + 0.04, z + 0.45, 0.15, ZINC, sides=14, detail=True)
    tube([(x, 2.05, z + 0.45), (x + 0.22, 2.05, z + 0.45)], 0.02, DARK, sides=6)
    tube([(x + 0.22, 2.05 + 0.11 * math.cos(t), z + 0.45 + 0.11 * math.sin(t)) for t in (2 * PI * i / 10 for i in range(11))], 0.012, "paint_red", sides=5)


def engine_room(block):
    w = block.room["W"]
    solid(16.95, 18.45, WALK, WALK + 0.22, -21.0, -17.0, "concrete_wall", bevel=0.02, sight=False)
    for z in (-20.0, -18.0):  # each its motor and its block
        blocker(17.38, 18.02, WALK, WALK + 0.98, z - 0.9, z - 0.1)
        blocker(17.25, 18.15, WALK, WALK + 1.16, z - 0.1, z + 0.86)
    clip(16.95, 18.45, STREET, WALK + 0.22, -21.0, -17.0, "concrete", sight=False)
    compressor(17.7, -20.0, "paint_green")
    compressor(17.7, -18.0, "paint_teal")
    # The receiver on its wall brackets, and the headers over the machines.
    tube([(14.95, 3.3, -22.6), (14.95, 3.3, -19.2)], 0.36, "paint_yellow", sides=20, detail=False)
    for z in (-22.6, -19.2):
        s = -1 if z < -20 else 1
        hull([(14.95 + r * math.cos(t), 3.3 + r * math.sin(t), z + s * q) for r, q in ((0.36, 0.0), (0.24, 0.11)) for t in (2 * PI * i / 14 for i in range(14))], "paint_yellow")
    for z in (-22.0, -19.8):
        w.box(z - 0.05, z + 0.05, 2.75, 2.95, 0.0, 0.95, DARK)
        w.hull([(z + q, y, d) for q in (-0.04, 0.04) for y, d in ((2.2, 0.0), (2.3, 0.0), (2.78, 0.8), (2.78, 0.9))], DARK)
    w.text("NH3", -20.9, 3.2, 0.975, 0.28, "paint_black", depth=0.006)
    for x, y, r, look in ((17.2, 4.1, 0.12, PANEL), (18.12, 4.3, 0.07, "paint_yellow"), (18.55, 4.3, 0.045, "paint_red")):
        tube([(x, y, -23.6), (x, y, -14.6), (x - 0.6, y, -14.0), (14.4, y, -14.0)] if x < 17.5 else [(x, y, -23.6), (x, y, -16.8), (22.0, y, -16.8)], r, look, sides=12, detail=False)
        for z in (-22.6, -19.0, -17.2):
            tube([(x, y + r, z), (x, CEILING, z)], 0.008, ZINC, sides=4)
            deco(x - r - 0.03, x + r + 0.03, y - r - 0.03, y - r, z - 0.02, z + 0.02, ZINC, detail=True)
    tube([(14.95, 3.66, -20.2), (14.95, 4.3, -20.2), (18.12, 4.3, -20.2)], 0.05, "paint_yellow", sides=8, detail=False)
    tube([(14.95, 2.94, -21.4), (14.95, 0.4, -21.4), (14.42, 0.4, -21.4)], 0.035, "paint_yellow", sides=8, detail=False)
    # The board: switchgear against the partition, a gauge panel beside it.
    place("switch_panel", 21.66, WALK, -21.3, -PI / 2, length=2.4, look="paint_grey", seed=5)
    blocker(21.3, 22.0, WALK, WALK + 2.2, -22.5, -20.1)
    p = block.gauges
    p.box(-20.0, -18.9, 1.35, 2.35, 0.0, 0.06, "paint_navy", bevel=0.01)
    for i, a in enumerate((-19.75, -19.45, -19.15)):
        for j, y in enumerate((2.1, 1.7)):
            p.tube([(a, y, 0.06), (a, y, 0.1)], 0.115, DARK, sides=16)
            p.tube([(a, y, 0.1), (a, y, 0.104)], 0.098, PANEL, sides=16)
            t = 0.6 + i * 1.1 + j * 0.8
            p.tube([(a, y, 0.107), (a + 0.07 * math.cos(t), y + 0.07 * math.sin(t), 0.107)], 0.004, "paint_black", sides=4)
            p.tube([(a, y - 0.1, 0.03), (a, 1.2, 0.03)], 0.008, "brass", sides=4)
    place("cable_tray", 21.98, 3.6, -20.4, -PI / 2, length=5.0, drops=((-0.4, 1.3), (1.2, 1.3)))
    # Yellow line round the machines, oil under them, the gully between.
    for a, b in (((16.6, -21.4), (16.6, -16.6)), ((18.8, -21.4), (18.8, -16.6)), ((16.6, -16.6), (18.8, -16.6))):
        deco(min(a[0], b[0]) - 0.04, max(a[0], b[0]) + 0.04, WALK, WALK + 0.004, min(a[1], b[1]) - 0.04, max(a[1], b[1]) + 0.04, "paint_yellow", faces="top")
    stain(18.3, -18.6, 0.5, "floor_concrete_sealed", False, y=WALK, w=0.3)
    stain(16.8, -20.4, 0.4, "floor_concrete_sealed", False, y=WALK, w=0.3, seed=2)


def tub(x, y, z, look, lid=True, yaw=0.0):
    """An insulated fish tub, 1.2 x 0.95 x 0.58, on its runners."""
    c, s = math.cos(yaw), math.sin(yaw)

    def at(px, py, pz):
        return (x + px * c + pz * s, y + py, z - px * s + pz * c)
    hull([at(sx * hx, py, sz * hz) for sx in (-1, 1) for sz in (-1, 1) for py, hx, hz in ((0.1, 0.54, 0.42), (0.5, 0.585, 0.46))], look)
    hull([at(sx * 0.6, py, sz * 0.475) for sx in (-1, 1) for sz in (-1, 1) for py in (0.45, 0.52)], look)
    for px in (-0.4, 0.0, 0.4):
        hull([at(px + dx, py, sz * 0.4) for dx in (-0.08, 0.08) for sz in (-1, 1) for py in (0.0, 0.1)], look, True)
    hull([at(sx * 0.59, py, sz * 0.465) for sx in (-1, 1) for sz in (-1, 1) for py in (0.52, 0.575)], look if lid else ZINC, True)


def packing(block):
    """The packing floor: tubs waiting, a long steel table, scales."""
    blocker(17.65, 18.85, WALK, WALK + 1.2, -9.5, -7.5)
    looks = ("paint_cream", "paint_teal", "paint_cream", "paint_orange", "paint_grey", "paint_cream", "paint_teal", "paint_cream")
    for k in range(4):
        j, lv = k % 2, k // 2
        tub(18.25, WALK + lv * 0.59, -8.98 + j * 0.97, looks[k], yaw=(0.03, -0.04, 0.02, 0.0)[k % 4])
    # Against the west wall: sinks and a sorting table under a shelf.
    w = block.room["W"]
    blocker(14.35, 15.0, WALK, WALK + 0.92, -10.6, -5.2)
    for a0, a1 in ((-10.6, -8.4), (-7.2, -5.2)):
        w.box(a0, a1, WALK + 0.86, WALK + 0.92, 0.0, 0.64, "insulation", bevel=0.008, detail=False)
        w.box(a0, a1, WALK + 0.92, WALK + 1.2, 0.0, 0.03, "insulation", detail=False)
        w.box(a0 + 0.05, a1 - 0.05, WALK + 0.22, WALK + 0.25, 0.05, 0.6, "insulation")
        for a in (a0 + 0.06, a1 - 0.06):
            for d in (0.08, 0.58):
                w.tube([(a, WALK, d), (a, WALK + 0.88, d)], 0.022, ZINC, sides=8)
    w.box(-8.4, -7.2, WALK + 0.55, WALK + 0.92, 0.0, 0.64, "insulation", bevel=0.02, detail=False)
    w.box(-8.3, -7.3, WALK + 0.86, WALK + 0.925, 0.08, 0.56, "paint_black")
    w.tube([(-7.8, WALK + 1.25, 0.0), (-7.8, WALK + 1.35, 0.06), (-7.8, WALK + 1.35, 0.26), (-7.8, WALK + 1.22, 0.3)], 0.014, "brass", sides=6)
    w.tube([(-7.8, WALK + 1.3, 0.03), (-7.8, 4.9, 0.03)], 0.016, "brass", sides=6)
    w.box(-10.4, -5.4, 1.95, 1.98, 0.0, 0.28, "insulation", detail=False)
    for a in (-10.2, -8.7, -7.1, -5.6):
        w.box(a - 0.015, a + 0.015, 1.72, 1.95, 0.0, 0.26, ZINC)
    # A drain channel down the floor to the lane.
    deco(20.35, 20.6, WALK, WALK + 0.004, -14.5, -4.6, "paint_black", faces="top")
    for i in range(33):
        z = -14.45 + i * 0.3
        deco(20.36, 20.59, WALK + 0.003, WALK + 0.011, z, z + 0.21, "grate", detail=True)


def freezer(block):
    """Behind the hall: the bays' inside dock and its ramp, the plate freezer."""
    n = block.room["N"]
    for a0, a1 in ((22.45, 24.45), (25.9, 28.9)):
        for i in range(22):
            y = PLATFORM + i * 0.125
            n.box(a0, a1, y, y + 0.115, 0.0, 0.03, "paint_grey", detail=False)
        for a in (a0, a1):
            n.box(a - 0.05, a + 0.05, WALK, 3.95, 0.0, 0.08, "paint_yellow")
        n.box(a0 - 0.1, a1 + 0.1, 3.85, 4.3, 0.0, 0.42, "paint_grey", bevel=0.02)
        n.box(a0, a1, WALK, PLATFORM, 0.0, 0.05, "concrete_wall", detail=False)
        n.box(a0, a1, PLATFORM - 0.1, PLATFORM, 0.05, 0.07, "paint_yellow")
    z0, z1, xa, xb = -23.65, -21.5, 24.6, 26.8
    solid(22.25, xa, WALK, PLATFORM, z0, z1, "concrete_wall", bevel=0.02)
    prof = [(xa, PLATFORM), (xb, WALK), (xa, WALK)]
    COLLIDERS.append(("convex", "concrete", [(x, y, z) for z in (z0, z1) for x, y in prof]))
    hull([(x, y, z) for z in (z0, z1) for x, y in prof], "concrete_wall")
    ang = math.atan2(PLATFORM - WALK, xb - xa)
    for i in range(9):
        t = (i + 0.5) / 9
        x, y = xa + (xb - xa) * t, PLATFORM + (WALK - PLATFORM) * t
        hull([(x + q * math.cos(ang), y - q * math.sin(ang) + o, z) for q in (-0.03, 0.03) for o in (0.0, 0.012) for z in (z0 + 0.15, z1 - 0.15)], ZINC, True)
    deco(22.25, xa, PLATFORM - 0.1, PLATFORM + 0.008, z1 - 0.06, z1 + 0.012, "paint_yellow")
    hull([(x, y + o, z) for x, y in ((xa, PLATFORM), (xb, WALK)) for o in (-0.1, 0.01) for z in (z1 - 0.06, z1 + 0.012)], "paint_yellow")
    # The plate freezer: a steel cabinet, its plates and trays open to the room.
    x0, x1, za, zb = 29.4, 32.4, -23.65, -22.15
    blocker(x0, x1, WALK, WALK + 1.2, za, zb)
    deco(x0, x1, WALK, WALK + 0.16, za, zb, DARK)
    deco(x0, x1, WALK + 1.06, WALK + 1.2, za, zb, "insulation", bevel=0.015)
    deco(x0, x1, WALK + 0.16, WALK + 1.06, za, za + 0.06, "insulation")
    for x in (x0, x0 + 2.1, x1 - 0.06):
        deco(x, x + 0.06, WALK + 0.16, WALK + 1.06, za, zb, "insulation")
    deco(x0 + 2.16, x1 - 0.06, WALK + 0.16, WALK + 1.06, za, zb - 0.03, "insulation", bevel=0.01)
    deco(x0 + 0.06, x0 + 2.1, WALK + 0.16, WALK + 1.06, za + 0.06, za + 0.12, "paint_black")
    for i in range(8):
        y = WALK + 0.2 + i * 0.107
        deco(x0 + 0.08, x0 + 2.08, y, y + 0.028, za + 0.1, zb - 0.05, PANEL, detail=False)
        if i % 3 != 1:
            deco(x0 + 0.14 + 0.1 * (i % 2), x0 + 1.96, y + 0.028, y + 0.085, za + 0.2, zb - 0.1 - 0.05 * (i % 3), "goods_white", detail=True)
    deco(31.65, 32.15, WALK + 0.55, WALK + 0.95, zb - 0.03, zb + 0.06, "paint_grey", bevel=0.01)
    for i, look in enumerate(("paint_red", "paint_green", "paint_black")):
        tube([(31.76 + i * 0.13, WALK + 0.76, zb + 0.06), (31.76 + i * 0.13, WALK + 0.76, zb + 0.08)], 0.028, look, sides=10)
    for x in (29.7, 31.25):
        tube([(x, WALK + 1.2, -22.9), (x, WALK + 1.46, -22.9)], 0.055, ZINC, sides=12)
    tube([(29.55, WALK + 0.45, zb + 0.03), (31.4, WALK + 0.45, zb + 0.03)], 0.014, ZINC, sides=6)
    for x in (31.75, 32.0):
        tube([(x, WALK + 1.2, -22.95), (x, 3.4, -22.95), (x, 3.4, -23.6)], 0.05, PANEL, sides=10, detail=False)
    # The evaporator over it, iced up, its drip tray and icicles.
    for x0, x1 in ((23.0, 25.4), (30.2, 32.8)):
        deco(x0, x1, 4.35, 5.15, -18.7, -17.75, "insulation", bevel=0.02)
        deco(x0 + 0.05, x1 - 0.05, 4.26, 4.35, -18.8, -17.7, ZINC)
        for i in range(3):
            cx = x0 + (x1 - x0) * (i + 0.5) / 3
            tube([(cx, 4.75, -18.7), (cx, 4.75, -18.76)], 0.3, DARK, sides=16)
            tube([(cx, 4.75, -18.76), (cx, 4.75, -18.77)], 0.25, "paint_black", sides=16)
        for x in (x0 + 0.2, x1 - 0.2):
            tube([(x, 5.1, -18.2), (x, CEILING, -18.2)], 0.012, ZINC, sides=5)
        rng = random.Random(round(x0))
        for i in range(12):
            x, h = rng.uniform(x0 + 0.1, x1 - 0.1), rng.uniform(0.08, 0.34)
            hull([(x + q * math.cos(t), y, -18.76 + q * math.sin(t)) for q, y in ((0.022, 4.28), (0.002, 4.28 - h)) for t in (0.0, 2.1, 4.2)], PANEL, True)


def hall(block):
    racking("z", 33.65, -1, -20.9, -11.9, 4, (1.75, 3.3), 5, empty={(0, 2), (2, 1, 1), (3, 2), (1, 2, 0)})
    racking("z", 22.25, 1, -14.6, -8.7, 3, (1.75, 3.3), 9, empty={(1, 2), (2, 2, 1), (0, 1, 0)})
    # Floor drains, a painted aisle, wear where the trucks turned.
    for z in (-18.6, -9.6):
        deco(27.1, 27.5, WALK, WALK + 0.006, z - 0.2, z + 0.2, "grate", detail=True)
    for x in (24.0, 32.1):
        deco(x - 0.04, x + 0.04, WALK, WALK + 0.004, -11.2, -4.7, "paint_yellow", faces="top")


def breach():
    """The hole in the roof: purlins bent down through it, the ceiling's panels
    hanging, sheets curled up round the lip, and the wet floor under it."""
    x0, x1, z0, z1 = HOLE
    rng = random.Random(17)
    for i, z in enumerate((-15.6, -14.3, -13.0, -12.1)):
        sag = (0.25, 0.95, 1.35, 0.4)[i]
        n = 8
        cut = (1.01, 0.62, 1.01, 0.4)[i]  # two of them snapped
        pts = [(x0 - 0.05 + (x1 - x0 + 0.1) * k / n, 5.3 - sag * math.sin(PI * min(1.0, k / n)) ** 1.4 if cut > 1 else 5.3 - 1.4 * sag * (k / n / cut) ** 2.2) for k in range(n + 1) if k / n <= cut]
        for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
            twist = 0.05 * rng.uniform(-1, 1)
            hull([(x, y + dy, z + dz + twist * (dy > 0)) for x, y in ((xa, ya), (xb, yb)) for dy, dz in ((0.0, -0.01), (0.18, -0.01), (0.18, 0.0), (0.0, 0.0))], "rust_heavy")
            hull([(x, y + dy, z + dz) for x, y in ((xa, ya), (xb, yb)) for dy in (0.0, 0.012) for dz in (-0.07, 0.0)], "rust_heavy")
            hull([(x, y + dy, z + dz + twist) for x, y in ((xa, ya), (xb, yb)) for dy in (0.168, 0.18) for dz in (0.0, 0.07)], "rust_heavy")
    # Round the lip: panel ends of uneven length, the foam between their skins.
    for axis, fix, a0, a1, s in (("x", z0, x0, x1, 1), ("x", z1, x0, x1, -1), ("z", x0, z0, z1, 1), ("z", x1, z0, z1, -1)):
        a = a0
        while a < a1 - 0.05:
            b = min(a1, a + rng.uniform(0.35, 1.0))
            reach, dip = rng.uniform(0.05, 0.55), rng.uniform(0.0, 0.4)
            for lo, hi, look in ((5.38, 5.42, PANEL), (5.42, 5.58, FOAM), (5.6, 5.66, "roof_sheet")):
                r = reach * (1.0 if look == PANEL else 0.75 if look == FOAM else 1.25)
                d = dip * (1 if look != "roof_sheet" else -0.8)
                pts = []
                for q, t, dy in ((a, 0.0, 0.0), (b, 0.0, 0.0), (a + 0.04, r, d), (b - 0.05, r * rng.uniform(0.5, 1.0), d)):
                    for y in (lo, hi):
                        pts.append((q, y - dy, fix + s * t) if axis == "x" else (fix + s * t, y - dy, q))
                hull(pts, look)
            a = b
    # One long panel hangs by its edge into the room; cables with it.
    hull([(x, y, z + q) for x in (24.5, 25.65) for y, z in ((5.4, -16.4), (3.15, -15.3)) for q in (0.0, 0.12)], PANEL)
    hull([(x, y, z + q) for x in (24.52, 25.63) for y, z in ((5.4, -16.37), (3.1, -15.25)) for q in (0.02, 0.1)], FOAM)
    for x, z, low, dx in ((26.6, -16.3, 3.0, 0.3), (26.8, -16.3, 2.7, 0.1), (29.8, -13.6, 2.9, -0.5), (28.4, -11.6, 3.3, 0.2)):
        tube([(x, 5.4, z), (x + dx * 0.4, 4.4, z + 0.1), (x + dx, low + 0.3, z + 0.16), (x + dx * 1.3, low, z + 0.3)], 0.013, "paint_black", sides=5)
    place("batten", 28.9, 4.55, -11.2, 0.35, pitch=0.5)
    tube([(28.4, 5.4, -11.2), (28.4, 4.7, -11.1)], 0.006, ZINC, sides=4)
    # On the floor: what came down, low enough to walk over, and the pool.
    for x, z, w, l, yaw, lift, look in ((26.2, -13.2, 0.55, 1.2, 0.5, 0.16, PANEL), (28.3, -14.7, 0.5, 1.05, -0.8, 0.2, SHEET), (27.7, -12.6, 0.5, 0.8, 1.9, 0.12, PANEL)):
        c, s = math.cos(yaw), math.sin(yaw)
        # Snapped across: a jagged end, the skin short of the foam.
        teeth = [(-1.0, 1.0), (-0.45, rng.uniform(0.6, 0.8)), (0.1, rng.uniform(0.85, 1.1)), (0.55, rng.uniform(0.55, 0.75)), (1.0, rng.uniform(0.8, 1.0))]
        for lo, hi, lk, k in ((0.0, 0.02, SHEET, 0.97), (0.02, 0.085, FOAM, 1.0), (0.085, 0.1, look, 0.93)):
            for (ua, va), (ub, vb) in zip(teeth, teeth[1:]):
                hull([(x + u * w * c + v * l * s, WALK + lift * (v + 1) / 2 + y, z - u * w * s + v * l * c)
                      for u, v in ((ua, -1.0), (ub, -1.0), (ua, va * k), (ub, vb * k)) for y in (lo, hi)], lk, detail=False)
        g = 5  # silt and mould dried on it in patches
        top = [(x + u * w * c + v * l * s, WALK + lift * (v + 1) / 2 + 0.103, z - u * w * s + v * l * c)
               for v in (-1.0 + 1.42 * a / g for a in range(g + 1)) for u in (-1.0 + 2.0 * b / g for b in range(g + 1))]
        shaded(look, top, [(r * (g + 1) + q, r * (g + 1) + q + 1, (r + 1) * (g + 1) + q + 1, (r + 1) * (g + 1) + q) for r in range(g) for q in range(g)],
               [(*rng.choice((SCUFF, MOULD, DAMP)), rng.choice((0.12, 0.25, 0.3, 0.45, 0.6)), 1.0) for _ in top], (0.0, 1.0, 0.0), False)
    stain(27.0, -13.9, 2.6, "floor_concrete_sealed", False, y=WALK, color=DAMP, w=0.3, rough=0.25, seed=1)
    for x, z, r in ((25.2, -14.8, 0.5), (29.0, -12.9, 0.6), (27.4, -15.4, 0.4), (26.9, -12.0, 0.35)):
        stain(x, z, r, "floor_concrete_sealed", False, y=WALK, color=WEED, w=0.3, rough=1.0, seed=round(x))
    light(27.0, 5.9, -14.0, 3.2, (0.82, 0.9, 1.0), 9.0, kind="spot", angle=38.0, size=1.6)


def build():
    x0, x1, z0, z1 = COLD_STORE
    block = Block(x0, x1, z0, z1, 6.0, SHEET, inner=PANEL, inner_top=CEILING)
    for side, a0, a1, look in (("N", 15.4, 18.0, "paint_blue"), ("W", -14.0, -11.5, "paint_yellow"), ("S", 24.5, 27.0, "paint_navy"), ("E", -10.9, -8.4, "paint_red")):
        block.door(side, a0, a1, h=2.7 - WALK, frame=look)
    west(block)
    north(block)
    east(block)
    south(block)
    crushed(block)
    flashings(block)
    block.emit()
    roofscape()
    # Floor, ceiling and its panel joints.
    clip(x0 + T, x1 - T, STREET, WALK, z0 + T, z1 - T, "concrete", sight=False)
    # Green paint where the work was, blue in the hall, both gone under the trucks' wheels.
    finish.laid(x0 + T, 22.125, z0 + T, z1 - T, WALK, "floor_concrete_sealed", (0.09, 0.36, 0.20), (0.62, 0.68, 0.60), [
        [(16.7, z0 + T), (19.9, -21.0), (20.0, -17.0), (22.1, -17.0)], [(x0 + T, -12.75), (18.6, -12.4), (20.0, -17.0)], [(18.6, -12.4), (20.0, -8.0), (22.1, -6.9)]],
        blots=((18.3, -18.6, 0.8, (0.06, 0.06, 0.05), 0.7), (16.8, -20.4, 0.6, (0.06, 0.06, 0.05), 0.6), (20.5, -9.0, 0.8, (0.18, 0.24, 0.22), 0.5)), wide=0.85, wear=0.8, seed=13)
    finish.laid(22.125, x1 - T, z0 + T, z1 - T, WALK, "floor_concrete_sealed", (0.07, 0.21, 0.52), (0.58, 0.63, 0.68), [
        [(22.1, -17.0), (24.6, -15.4), (28.6, -13.6), (x1 - T, -9.65)], [(22.1, -6.9), (25.75, -7.2), (28.6, -13.6), (28.6, -20.0)], [(25.75, z1 - T), (25.75, -7.2)]],
        blots=((27.0, -13.9, 2.2, (0.16, 0.20, 0.20), 0.55), (30.9, -21.2, 1.0, (0.55, 0.62, 0.64), 0.4)), wide=1.0, wear=0.75, seed=14)
    # Black arcs where the trucks swung in from the lane.
    for cx, cz, r, t0, t1 in ((28.4, -9.0, 2.4, 1.8, 3.3), (28.4, -9.0, 1.5, 1.8, 3.3), (24.6, -16.2, 1.7, 0.1, 1.4), (24.6, -16.2, 2.5, 0.1, 1.4)):
        finish.strip([(cx + r * math.cos(t0 + (t1 - t0) * k / 10), cz + r * math.sin(t0 + (t1 - t0) * k / 10)) for k in range(11)], WALK + 0.003, 0.15, (0.10, 0.11, 0.12), "floor_concrete_sealed")
    roof(x0 + T, x1 - T, z0 + T, z1 - T, CEILING, False, look="roof_sheet", ceiling=PANEL, holes=(HOLE,))
    for i in range(1, 16):
        z = z0 + T + (z1 - z0 - 2 * T) * i / 16
        for a, b in ((x0 + T, HOLE[0]), (HOLE[1], x1 - T)) if HOLE[2] < z < HOLE[3] else ((x0 + T, x1 - T),):
            deco(a, b, CEILING - 0.026, CEILING - 0.018, z - 0.012, z + 0.012, DARK, detail=False, faces=("y-",))
    # The partitions, panelled both sides.
    doors = [(-18.5, -15.5), (-8.4, -5.4)]
    wall = Wall("z", z0 + T, z1 - T, WALK, CEILING, 22.0, 22.25, PANEL)
    for d in doors:
        wall.door(*d, 2.7, frame=False)
    wall.emit()
    Wall("x", 22.25, 27.0, WALK, CEILING, -17.6, -17.35, PANEL).emit()
    west_side, east_side = Face("z", 22.0, -1), Face("z", 22.25, 1)
    block.gauges = west_side
    for d0, d1 in doors:
        for f in (west_side, east_side):
            f.frame(d0, d1, WALK, 2.7, ZINC, w=0.07, d=0.07, back=0.05)
        curtain(east_side, d0 + 0.05, d1 - 0.05, 2.68, seed=round(d0))
    panels(west_side, z0 + T, z1 - T, doors, rail=(-15.4, -8.5))
    panels(east_side, z0 + T, z1 - T, doors)
    panels(Face("x", -17.6, -1), 22.25, 27.0)
    panels(Face("x", -17.35, 1), 22.25, 27.0, rail=(22.3, 26.9))
    deco(26.94, 27.05, WALK, 2.6, -17.64, -17.31, ZINC, bevel=0.01)
    r = block.room
    panels(r["N"], x0 + T, x1 - T, [(15.4, 18.0), (22.25, 29.0)])
    panels(r["S"], x0 + T, x1 - T, [(24.5, 27.0)], rail=(27.2, 33.6))
    panels(r["W"], z0 + T, z1 - T, [(-14.0, -11.5)])
    panels(r["E"], z0 + T, z1 - T, [(-10.9, -8.4)])
    south_of = Face("x", -17.35, 1)
    weather(west_side, z0 + T, z1 - T, [*doors, (-22.5, -18.6)], 1)
    weather(east_side, z0 + T, z1 - T, [*doors, (-23.65, -21.5)], 2)
    weather(south_of, 22.3, 26.9, (), 3)
    weather(Face("x", -17.6, -1), 22.3, 26.9, (), 4)
    weather(r["N"], x0 + T, x1 - T, [(15.4, 18.0), (22.0, 29.1)], 5)
    weather(r["S"], x0 + T, x1 - T, [(22.0, 22.25), (24.5, 27.0)], 6)
    weather(r["W"], z0 + T, z1 - T, [(-14.0, -11.5), (-10.6, -5.2)], 7)
    weather(r["E"], z0 + T, z1 - T, [(-10.9, -8.4)], 8)
    opened(south_of, 22.95, 24.1, 1.5, 3.6, 3)
    opened(r["S"], 29.2, 30.0, 0.9, 2.0, 5)
    opened(west_side, -12.9, -11.8, 2.2, 4.4, 8)
    engine_room(block)
    packing(block)
    freezer(block)
    hall(block)
    breach()
    # What stands on the floor in the dressing scene and a player would walk into.
    for x, z, hx, hz, y, h, surface in (
            (14.72, -22.9, 0.22, 0.36, WALK, 0.65, "metal"), (33.2, -4.75, 0.3, 0.3, WALK, 0.55, "wood"),
            (25.15, -24.42, 0.27, 0.2, PLATFORM, 0.3, "wood"), (20.85, -24.42, 0.3, 0.34, PLATFORM, 1.3, "metal"),
            (17.2, -4.68, 0.42, 0.28, WALK, 1.0, "wood")):
        blocker(x - hx, x + hx, y, y + h, z - hz, z + hz, surface=surface)
    for x, z in ((18.0, -19.0), (18.0, -9.0), (28.0, -21.0), (25.0, -8.0)):
        place("batten", x, CEILING - 0.02, z, PI / 2 if x < 20 else 0.0)
        lamp_light(x, 5.0, z, 2.2, 10.0, False)
    r["S"].text("SHUT THE DOOR", 30.4, 2.3, 0.004, 0.4, "paint_red", depth=0.004)
    # HALL 1 a truck driver can read from the far side, bay letters over the racks, a red main with its heads.
    west_side.box(-15.25, -13.15, 2.95, 3.75, 0.0, 0.012, "paint_navy", detail=False)
    west_side.text("HALL 1", -14.2, 3.14, 0.013, 0.5, "paint_white", depth=0.004)
    east_side.text("PACKING", -13.0, 3.2, 0.012, 0.6, "paint_green", depth=0.004)
    r["E"].text("HALL 1", -7.1, 3.3, 0.012, 0.75, "paint_blue", depth=0.004)
    for z in (-19.4, -8.4):
        tube([(22.4, 5.12, z), (33.55, 5.12, z)], 0.045, "paint_red", sides=8, detail=False)
        for k in range(4):
            tube([(23.9 + 2.7 * k, 5.1, z), (23.9 + 2.7 * k, 4.98, z)], 0.03, "brass", sides=6)
    tube([(33.5, 5.12, -19.4), (33.5, 5.12, -8.4)], 0.045, "paint_red", sides=8, detail=False)
    for z, letter in ((-19.7, "A"), (-15.3, "B")):
        finish.hung_sign(31.4, z, 3.9, 5.38, letter, "paint_yellow", "paint_black", along="x", size=0.5)
    south_of.text("FORK TRUCKS", 25.5, 2.7, 0.004, 0.32, "paint_navy", depth=0.004)
