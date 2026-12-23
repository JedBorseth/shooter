"""The boat shed: a boatbuilder's shed of tarred boards and patched sheet, far
older than the cold store across the lane.

Boarding on a granite footing, corrugated sheet above it in every state of
repair, a sagging roof on timber trusses. A larch hull stands on the stocks
toward the south-west with open floor all round her; the benches run under the
south windows, the timber lies along the north wall beneath the sail loft's
gallery, and the slip winch sits by the big doors.
"""

from __future__ import annotations

import math
import random

import harbour_boats as boats

from . import finish
from .kit import Block, Face
from .plan import (
    BOAT_SHED, COLLIDERS, GALLERY, K, PARTS, PI, SIGHT, STREET, T, WALK, WEED, band, blocker, clip, cyl, deco,
    lamp_light, light, louvres, oriented, place, shaded, solid, stain, stair, tube,
)

TAR, GREY, NEW = "timber_tarred", "timber_weathered", "pallet_wood"
RUSTY, ROOF, ZINC, IRON = "corrugated_rusty", "roof_sheet", "steel_galv", "steel_painted_dark"
GREEN, CREAM = "timber_painted_green", "timber_painted_cream"
BOARDS = 3.3  # the boarding's top
EAVE, RIDGE = 6.6, 9.3
MID = 10.5  # the ridge's z
TRUSSES = (18.2, 21.4, 24.6, 27.8, 31.0)
LAMP = (1.0, 0.78, 0.52)
BLEACHED = (0.98, 0.95, 0.90)  # the tar gone: the bare board under it


def hull(points, look, detail=False):
    PARTS.append({"kind": "hull", "look": look, "points": points, **({"detail": True} if detail else {})})


def stick(a, b, w, h, look, detail=False):
    from .hard import beam
    beam(a, b, w, h, look, detail)


def sag(x):
    """How far the ridge has settled at x."""
    return 0.34 * math.exp(-((x - 22.4) / 3.6) ** 2) + 0.12 * math.exp(-((x - 30.0) / 2.0) ** 2)


def roof_y(x, z, dy=0.0):
    t = min(1.0, abs(z - MID) / 7.5)
    return RIDGE - sag(x) * (1 - t * 0.85) - (RIDGE - EAVE) * t + dy


# --- Outside ---------------------------------------------------------------------------
WINDOWS = {
    "S": ((16.0, 18.5), (19.2, 21.7), (22.4, 24.9), (25.6, 28.1), (30.7, 33.2)),
    "N": ((18.6, 20.8), (24.6, 26.8), (28.6, 30.8)),
    "W": ((11.0, 13.2), (14.2, 16.4)),
    "E": ((4.4, 6.6), (8.0, 10.2)),
}
SILL = {"S": (4.25, 5.85), "N": (4.6, 5.8), "W": (4.0, 5.5), "E": (4.4, 5.9)}
DOORS = {"W": (5.0, 9.0), "N": (20.4, 23.4), "E": (13.2, 16.0), "S": (27.0, 30.0)}
LOFT = 5.9  # the gallery's edge
HULL = (22.9, 12.2, -0.12, 0.8)  # the boat on the stocks: centre x, z, turn, scale


def bleach(f, a0, a1, y0, y1, seed, w=0.95):
    """Tar washed off a board at a time: each has weathered to its own height."""
    rng = random.Random(seed)
    n = max(1, round((a1 - a0) / 0.24))
    verts, mix, faces = [], [], []
    drift = 0.5
    for i in range(n):
        drift = min(1.0, max(0.0, drift + rng.uniform(-0.3, 0.3)))
        k, top = w * (0.4 + 0.6 * drift) * rng.uniform(0.55, 1.0), y0 + (y1 - y0) * min(1.0, (0.55 + 0.5 * drift) * rng.uniform(0.75, 1.2))
        b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        o = len(verts)
        for y, ww in ((y0, k), (y0 + (top - y0) * 0.45, k * 0.75), (top, 0.0)):
            for b in (b0, b1):
                verts.append(f.point(b, y, 0.004))
                mix.append((*BLEACHED, ww, 1.1))
        faces += [(o, o + 1, o + 3, o + 2), (o + 2, o + 3, o + 5, o + 4)]
    normal = tuple(q - p for p, q in zip(f.point(a0, y0, 0.0), f.point(a0, y0, 1.0)))
    shaded(TAR, verts, faces, mix, normal, False)


def whitewash(r, a0, a1, cuts, seed):
    """Whitewashed matchboard to the rail inside, gone to bare wood in places."""
    rng = random.Random(seed)
    n = round((a1 - a0) / 0.29)
    for i in range(n):
        b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        if any(b1 > c0 - 0.1 and b0 < c1 + 0.1 for c0, c1 in cuts) or rng.random() < 0.07:
            continue
        look = CREAM if rng.random() < 0.04 else "timber_painted_white"
        r.box(b0 + 0.004, b1 - 0.004, WALK + 0.16, 2.9, 0.0, 0.011 + 0.003 * (i % 2), look, detail=False)


def boarding(block):
    """Tarred boards with cover strips, a few of them new or sprung; the sheet
    over them laid in lengths of whatever was to hand."""
    x0, x1, z0, z1 = BOAT_SHED
    rng = random.Random(12)
    for side, f in block.face.items():
        a0, a1 = (x0, x1) if side in "NS" else (z0, z1)
        d0, d1 = DOORS[side]
        f.course(a0, a1, STREET, 0.34, 0.05, "kerb_stone", [(d0, d1)], bevel=0.02)
        n = round((a1 - a0) / 0.24)
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            if d0 - 0.05 < a < d1 + 0.05:
                continue
            low = 0.34 + (rng.uniform(0.0, 0.12) if rng.random() < 0.2 else 0.0)
            f.box(a - 0.022, a + 0.022, low, BOARDS, 0.0, 0.022, TAR, detail=False)
            q = rng.random()
            if q < 0.24:  # a board replaced, or its foot rotted and patched
                top = BOARDS if q < 0.13 else rng.uniform(0.7, 1.9)
                if not d0 - 0.3 < a < d1 + 0.05:
                    f.box(a + 0.024, a + 0.216, 0.34, top, 0.0, 0.016, GREY, detail=False)
        f.course(a0 - 0.02, a1 + 0.02, BOARDS - 0.02, 0.09, 0.07, TAR, bevel=0.0)
        # Sheets in two tiers, the upper lapped over the lower.
        wins = [(w0, w1, *SILL[side]) for w0, w1 in WINDOWS[side]]
        cols = round((a1 - a0) / 0.86)
        for tier, (y0, y1) in enumerate(((BOARDS + 0.05, 4.98), (4.9, EAVE))):
            for i in range(cols):
                b0, b1 = a0 + (a1 - a0) * i / cols, a0 + (a1 - a0) * (i + 1) / cols
                look = rng.choice((RUSTY, RUSTY, RUSTY, ROOF, ROOF, "cladding_oxide" if side in "WS" else "cladding_sage"))
                d = 0.016 + 0.012 * tier + 0.007 * (i % 2)
                low = y0 - (rng.uniform(0.0, 0.09) if tier == 0 else 0.0)
                spans = [(low, y1)]
                for w0, w1, s0, s1 in wins:
                    if b0 < w1 + 0.05 and b1 > w0 - 0.05:
                        # Whole sheets are cut round a window's head and sill.
                        spans = [(p, q) for a, b in spans for p, q in ((a, min(b, s0 - 0.06)), (max(a, s1 + 0.06), b)) if q - p > 0.05]
                        for e0, e1 in ((b0, min(b1, w0 - 0.05)), (max(b0, w1 + 0.05), b1)):
                            if e1 - e0 > 0.03:
                                f.box(e0, e1, max(low, s0 - 0.06), min(y1, s1 + 0.06), 0.0, d, look, detail=False)
                for p, q in spans:
                    f.box(b0, b1 + 0.03, p, q, 0.0, d, look, detail=False)
        for a, s in ((a0, 1), (a1, -1)):
            f.box(*sorted((a - s * 0.04, a + s * 0.13)), 0.3, EAVE, -0.01, 0.055, TAR, detail=False)


def glazing(block):
    """Rows of small panes in timber frames: grimy daylight from inside."""
    rng = random.Random(5)
    for side, spans in WINDOWS.items():
        f, r = block.face[side], block.room[side]
        y0, y1 = SILL[side]
        for a0, a1 in spans:
            block.walls[side].holes.append((a0, a1, y0, y1, False))
            K.pane(a0, a1, y0, y1, f.plane - f.out * 0.13, f.axis, f.out, False, "window_dark")
            r.box(a0, a1, y0, y1, -0.2, -0.17, "led_board", detail=False)
            nx, ny = 6 if a1 - a0 > 2.3 else 5, 4
            for face, d0, d1 in ((f, -0.12, -0.05), (r, -0.16, -0.1)):
                for k in range(nx + 1):
                    a = a0 + (a1 - a0) * k / nx
                    w = 0.035 if k in (0, nx) else 0.028 if k == nx // 2 else 0.013
                    face.box(a - w, a + w, y0, y1, d0, d1, CREAM if side != "S" else "timber_painted_grey")
                for k in range(ny + 1):
                    y = y0 + (y1 - y0) * k / ny
                    w = 0.035 if k in (0, ny) else 0.013
                    face.box(a0, a1, y - w, y + w, d0, d1 - 0.004, CREAM if side != "S" else "timber_painted_grey")
            f.sill(a0, a1, y0 - 0.02, GREY, h=0.06, d=0.11, over=0.08)
            f.box(a0 - 0.1, a1 + 0.1, y1 + 0.02, y1 + 0.14, 0.0, 0.075, GREY, detail=False)
            r.sill(a0, a1, y0, GREY, h=0.05, d=0.1, over=0.05)
            for _ in range(rng.randint(2, 4)):  # panes mended with ply and tin
                k, j = rng.randrange(nx), rng.randrange(ny)
                p0, q0 = a0 + (a1 - a0) * k / nx, y0 + (y1 - y0) * j / ny
                look = rng.choice(("plywood", ZINC, TAR))
                f.box(p0 + 0.015, p0 + (a1 - a0) / nx - 0.015, q0 + 0.015, q0 + (y1 - y0) / ny - 0.015, -0.1, -0.085, look)
                look = rng.choice((look, look, "soffit"))
                r.box(p0 + 0.015, p0 + (a1 - a0) / nx - 0.015, q0 + 0.015, q0 + (y1 - y0) / ny - 0.015, -0.165, -0.15, look)
    block.face["S"].boards(25.6, 28.1, 4.25, 5.85, look=GREY, seed=4, d=0.05, gap=0.8)


def gables(block):
    """The two gable ends over the eaves: the west with the hoist door and the
    builder's name, the east sheeted, one sheet lifting."""
    rng = random.Random(77)
    for side, x, out in (("W", 15.0, -1), ("E", 34.0, 1)):
        n = 18
        for i in range(n):
            za, zb = 3.0 + 15.0 * i / n, 3.0 + 15.0 * (i + 1) / n
            look = rng.choice((RUSTY, RUSTY, ROOF)) if side == "E" else TAR
            hull([(x + out * d, y, z) for z in (za, zb) for d in (0.012 + 0.008 * (i % 2), -0.1)
                  for y in (EAVE - 0.04, max(EAVE, roof_y(x, z, -0.02)))], look)
            if side == "W":
                hull([(x + out * d, y, za + q) for q in (-0.022, 0.022) for d in (0.0, 0.04) for y in (EAVE, max(EAVE + 0.02, roof_y(x, za + q, -0.04)))], TAR)
            hull([(x - out * (T + 0.0), y, z) for z in (za, zb) for y in (EAVE - 0.02, max(EAVE, roof_y(x, z, -0.02)))]
                 + [(x - out * (T - 0.03), y, z) for z in (za, zb) for y in (EAVE - 0.02, max(EAVE, roof_y(x, z, -0.02)))], GREY)
        for s in (-1, 1):
            foot, top = (x + out * 0.2, roof_y(x, MID + s * 7.8, -0.2), MID + s * 7.8), (x + out * 0.2, roof_y(x, MID, 0.0), MID)
            stick(foot, top, 0.05, 0.26, CREAM if side == "W" else GREY)
        COLLIDERS.append(("convex", "wood", [(px, y, z) for px in (x, x - out * T) for y, z in ((EAVE, 3.0), (EAVE, 18.0), (RIDGE, MID))]))
    f = block.face["W"]
    # The hoist door in the gable, under its beam.
    f.boarded_door(9.7, 11.3, 6.75, 8.35, d=0.03, look=GREEN)
    f.frame(9.62, 11.38, 6.7, 8.42, CREAM, w=0.08, d=0.06, back=-0.02)
    stick((14.95, 8.72, MID), (13.7, 8.72, MID), 0.16, 0.2, TAR)
    tube([(13.85, 8.6, MID), (13.85, 7.5, MID)], 0.012, ZINC, sides=5)
    tube([(13.85, 7.5, MID), (13.85, 7.38, MID + 0.06), (13.85, 7.28, MID), (13.85, 7.34, MID - 0.06)], 0.014, IRON, sides=6)
    f.box(3.3, 7.9, 3.62, 4.22, 0.02, 0.07, "timber_painted_black", bevel=0.01, detail=False)
    f.text("HALLAM & DAUGHTERS", 5.6, 3.86, 0.072, 0.34, "paint_cream", depth=0.012)
    f.text("BOATBUILDERS   SPARS   SAILS", 5.6, 3.68, 0.072, 0.13, "paint_cream", depth=0.01)


def leaf(f, a0, a1, y0, y1, d, look, seed):
    """A big ledged and braced door leaf, hung on the face at `d`."""
    rng = random.Random(seed)
    n = round((a1 - a0) / 0.17)
    for i in range(n):
        b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        f.box(b0 + 0.003, b1 - 0.003, y0 + rng.uniform(0.0, 0.05), y1, d, d + 0.04 + 0.004 * (i % 2), look if rng.random() < 0.93 else GREY, detail=False)
    for y in (y0 + 0.3, (y0 + y1) / 2, y1 - 0.3):
        f.box(a0 + 0.02, a1 - 0.02, y - 0.08, y + 0.08, d + 0.044, d + 0.085, look, bevel=0.006, detail=False)
    lo, m, hi = y0 + 0.38, (y0 + y1) / 2, y1 - 0.38
    for p, q in ((lo, m - 0.08), (m + 0.08, hi)):
        f.hull([(a, y, dd) for a, y in ((a0 + 0.05, p), (a0 + 0.2, p), (a1 - 0.2, q), (a1 - 0.05, q)) for dd in (d + 0.044, d + 0.075)], look)


def doors(block):
    w, s, e, n = (block.face[k] for k in "WSEN")
    leaf(w, 3.02, 5.05, WALK + 0.02, 3.12, 0.1, GREEN, 1)
    leaf(w, 8.98, 11.0, WALK + 0.02, 3.12, 0.1, GREEN, 2)
    w.box(2.95, 11.15, 3.2, 3.3, 0.02, 0.2, IRON, detail=False)
    for a in (3.4, 4.7, 9.35, 10.65):
        w.box(a - 0.035, a + 0.035, 2.85, 3.3, 0.185, 0.21, IRON)
        w.tube([(a, 3.32, 0.09), (a, 3.32, 0.2)], 0.075, IRON, sides=12)
    # The lane door stands folded back; the street's doors slide east.
    leaf(n, 23.45, 26.4, WALK + 0.02, 2.95, 0.05, "timber_painted_red", 3)
    n.box(20.3, 26.5, 3.05, 3.13, 0.02, 0.14, IRON, detail=False)
    leaf(s, 30.05, 33.0, WALK + 0.02, 3.02, 0.08, GREEN, 4)
    s.box(26.9, 33.1, 3.1, 3.19, 0.02, 0.17, IRON, detail=False)
    s.text("KEEP CLEAR", 31.5, 1.75, 0.13, 0.34, "paint_cream", depth=0.004)
    leaf(e, 10.35, 13.15, WALK + 0.02, 2.95, 0.05, "timber_painted_navy", 5)
    e.box(10.25, 16.1, 3.05, 3.13, 0.02, 0.14, IRON, detail=False)
    e.box(13.0, 16.2, 3.2, 3.26, 0.0, 0.7, GREY, detail=False)


def sundries(block):
    """What hangs, drips and leans on the outside."""
    n, s, e, w = (block.face[k] for k in "NSEW")
    s.gutter(15.0, 26.4, EAVE - 0.05, IRON, d=0.2)
    s.tube([(26.4, EAVE - 0.08, 0.28), (29.2, EAVE - 0.55, 0.3)], 0.06, IRON, sides=8)
    n.gutter(15.0, 34.0, EAVE - 0.05, IRON, d=0.2)
    s.downpipe(15.35, 0.0, EAVE - 0.1, IRON, d=0.13)
    n.downpipe(33.6, 0.0, EAVE - 0.1, IRON, d=0.13)
    n.downpipe(19.6, 0.0, EAVE - 0.1, IRON, d=0.13)
    s.text("ALL WORK STOPS FOR THE TIDE", 21.0, 3.45, 0.055, 0.2, "paint_cream", depth=0.004)
    # Spars and a ladder on brackets along the south wall, under the windows.
    for y, a0, a1, r in ((2.5, 16.9, 23.7, 0.07), (2.72, 17.4, 22.6, 0.05), (2.32, 17.2, 24.3, 0.045)):
        s.tube([(a0, y, 0.2), ((a0 + a1) / 2, y - 0.015, 0.2), (a1, y, 0.2)], r, GREY, sides=10, detail=False)
    for a in (18.0, 20.4, 22.8):
        s.box(a - 0.03, a + 0.03, 2.15, 2.85, 0.0, 0.05, IRON)
        for y in (2.2, 2.42, 2.64):
            s.box(a - 0.02, a + 0.02, y, y + 0.03, 0.0, 0.32, IRON)
    e.boards(4.6, 6.4, 1.2, 2.6, look=GREY, seed=9, d=0.03, gap=0.2)
    for f, a, b in ((w, (15.0, 9.2), (15.0, 18.0)), (s, (15.0, 18.0), (26.9, 18.0)), (e, (34.0, 3.0), (34.0, 13.4)), (n, (23.5, 3.0), (34.0, 3.0))):
        # The tar bleached and washed off to grey wood, most where the rain splashes.
        u = 0 if f in (n, s) else 1
        bleach(f, *sorted((a[u], b[u])), 0.34, 3.0, round(a[0]) + 3)
        band(a, b, f.yaw(), 0.3, 0.75, TAR, False, WEED, 0.2, out=0.008, seed=round(a[0]) + 5)


def rooftop():
    """The roof, sheet by sheet over a ridge that has let go, with its glass."""
    rng = random.Random(3)
    x0, x1 = 14.75, 34.25
    n, rows = 15, (0.0, 0.36, 0.7, 1.06)
    glass = {(-1, 1, 2), (-1, 1, 5), (-1, 1, 9), (-1, 1, 12), (1, 1, 3), (1, 1, 6), (1, 1, 7), (1, 1, 11)}
    gone = {(1, 0, 9), (-1, 0, 6)}
    for s in (-1, 1):
        for i in range(n):
            xa, xb = x0 + (x1 - x0) * i / n, x0 + (x1 - x0) * (i + 1) / n
            for j in range(3):
                za, zb = MID + s * 7.5 * rows[j], MID + s * 7.5 * rows[j + 1]
                y = lambda x, t: RIDGE - sag(x) * (1 - t * 0.85) - (RIDGE - EAVE) * t  # noqa: E731
                q = [(x, y(x, t), z) for x in (xa, xb) for t, z in ((rows[j], za), (rows[j + 1], zb))]
                if (s, j, i) in gone:
                    # Sheets gone: the bent end of one still holds on at the lap.
                    hull([(xa + 0.1, q[0][1] + 0.03, za), (xb - 0.2, q[2][1] + 0.03, za), (xa + 0.1, q[0][1] - 0.1, za + s * 0.7),
                          (xb - 0.5, q[2][1] + 0.1, za + s * 0.5), (xa + 0.1, q[0][1] + 0.045, za)], RUSTY)
                    continue
                if (s, j, i) in glass:
                    hull([(x, yy + o, z) for x, yy, z in q for o in (0.02, 0.03)], "glass_tint")
                    for k in range(4):
                        x = xa + (xb - xa) * k / 3
                        stick((x, y(x, rows[j]) + 0.03, za), (x, y(x, rows[j + 1]) + 0.03, zb), 0.035, 0.05, GREY)
                    continue
                look = RUSTY if rng.random() < 0.4 else ROOF
                lift = 0.012 * (i % 2) + 0.02 * (2 - j) + rng.uniform(0.0, 0.012)
                hull([(x + (0.05 if k > 1 else 0.0), yy + lift + o, z) for k, (x, yy, z) in enumerate(q) for o in (0.0, 0.03)], look)
        # Collision under it, in four flats that follow the sag.
        for k in range(4):
            xa, xb = 15.0 + 19.0 * k / 4, 15.0 + 19.0 * (k + 1) / 4
            COLLIDERS.append(("convex", "metal", [(x, roof_y(x, z, o), z) for x in (xa, xb) for z in (MID, MID + s * 7.5) for o in (-0.12, 0.05)]))
        for t in (0.1, 0.34, 0.58, 0.82, 0.98):  # purlins
            for k in range(6):
                xa, xb = 15.2 + 18.6 * k / 6, 15.2 + 18.6 * (k + 1) / 6
                z = MID + s * 7.5 * t
                stick((xa, roof_y(xa, z, -0.075), z), (xb, roof_y(xb, z, -0.075), z), 0.08, 0.14, GREY)
    for k in range(10):  # ridge capping
        xa, xb = x0 + (x1 - x0) * k / 10, x0 + (x1 - x0) * (k + 1) / 10
        hull([(x, RIDGE - sag(x) + dy, MID + dz) for x in (xa, xb + 0.03) for dy, dz in ((0.13, 0.0), (0.1, -0.07), (0.1, 0.07), (-0.01, -0.26), (-0.01, 0.26))], RUSTY if k in (3, 7) else ZINC)
    # A louvred vent on the ridge, the stove's flue, a fish for the wind.
    for x in (26.2,):
        y = RIDGE - sag(x)
        deco(x - 0.7, x + 0.7, y - 0.2, y + 0.55, MID - 0.45, MID + 0.45, TAR)
        hull([(xx, yy, MID + z) for xx in (x - 0.85, x + 0.85) for yy, z in ((y + 0.55, -0.65), (y + 0.55, 0.65), (y + 0.95, 0.0))], ZINC)
        for s in (-1, 1):
            for k in range(4):
                deco(x - 0.62, x + 0.62, y + 0.08 + k * 0.11, y + 0.13 + k * 0.11, MID + s * 0.45 - 0.03, MID + s * 0.45 + 0.03, GREY, detail=True)
        tube([(x, y + 0.9, MID), (x, y + 1.7, MID)], 0.018, IRON, sides=6)
        hull([(x + a, y + 1.62 + b, MID + c) for a, b in ((-0.42, 0.0), (-0.1, 0.11), (0.12, 0.09), (0.3, 0.0), (0.12, -0.08), (-0.1, -0.1)) for c in (-0.008, 0.008)], "paint_yellow", True)
        hull([(x + a, y + 1.62 + b, MID + c) for a, b in ((0.26, 0.0), (0.44, 0.12), (0.4, 0.0), (0.44, -0.12)) for c in (-0.008, 0.008)], "paint_yellow", True)
    cyl(15.85, 2.3, 8.3, 17.15, 0.075, "rust_heavy", sides=12)
    hull([(15.85 + q * math.cos(t), y, 17.15 + q * math.sin(t)) for t in (2 * PI * i / 10 for i in range(10)) for q, y in ((0.2, 8.38), (0.02, 8.55))], "rust_heavy")


# --- Inside -----------------------------------------------------------------------------
def frame():
    """Trusses on their posts, the crane rails, and the hoist over the hull."""
    for k, x in enumerate(TRUSSES):
        y = EAVE - 0.3
        stick((x, y, 3.35), (x, y - 0.03 * (k == 1), 17.65), 0.17, 0.26, TAR)
        top = RIDGE - sag(x) - 0.22
        for s in (-1, 1):
            stick((x, y + 0.08, MID + s * 7.1), (x, top, MID), 0.16, 0.2, TAR)
            stick((x, y + 0.1, MID + s * 0.25), (x, (y + top) / 2 + 0.3, MID + s * 3.3), 0.12, 0.14, TAR)
            stick((x, y + 0.1, MID + s * 3.6), (x, (y + top) / 2 + 0.22, MID + s * 3.55), 0.1, 0.1, TAR)
            z = MID + s * 7.07
            over = s > 0 and DOORS["S"][0] < x < DOORS["S"][1]  # the one over the street door stands on its lintel
            foot = GALLERY if s < 0 else 3.12 if over else WALK
            deco(x - 0.1, x + 0.1, foot, y, z - 0.09, z + 0.09, TAR, bevel=0.012)
            if s > 0 and not over:
                clip(x - 0.1, x + 0.1, WALK, 2.6, z - 0.09, z + 0.09, "wood", sight=False)
            stick((x, y - 1.0, z - s * 0.05), (x, y - 0.1, z - s * 0.95), 0.12, 0.14, TAR)
            for q in (0.6, 2.6):
                deco(x - 0.092, x + 0.092, y - 0.14, y + 0.14, MID + s * q - 0.03, MID + s * q + 0.03, IRON, detail=True)
        stick((x, y, MID), (x, top + 0.1, MID), 0.15, 0.16, TAR)
        for z in (3.9, 17.1):  # bolts and straps
            deco(x - 0.095, x + 0.095, y - 0.15, y + 0.15, z - 0.035, z + 0.035, IRON, detail=True)
        tube([(x, y - 0.12, LOFT - 0.08), (x, GALLERY, LOFT - 0.08)], 0.016, IRON, sides=6)  # the gallery hangs from the ties
    # Crane rails either side, on brackets; the travelling beam with its chain block.
    for z in (5.95, 17.2):
        for y0, y1, w in ((5.4, 5.44, 0.09), (5.44, 5.66, 0.012), (5.66, 5.7, 0.09)):
            deco(15.4, 33.6, y0, y1, z - w, z + w, "paint_oxide")
        for x in TRUSSES:
            tube([(x, 5.7, z), (x, 6.2, z)], 0.02, IRON, sides=6)
    x = 23.2
    for y0, y1, w in ((5.74, 5.78, 0.1), (5.78, 6.06, 0.014), (6.06, 6.1, 0.1)):
        deco(x - w, x + w, y0, y1, 5.75, 17.4, "steel_painted_yellow")
    for z in (5.95, 17.2):
        deco(x - 0.45, x + 0.45, 5.7, 5.86, z - 0.12, z + 0.12, "steel_painted_yellow", bevel=0.01)
    z = HULL[1]
    deco(x - 0.16, x + 0.16, 5.3, 5.72, z - 0.2, z + 0.2, "paint_red", bevel=0.03)
    for dz in (-0.05, 0.05):
        tube([(x, 5.3, z + dz), (x, 3.75, z + dz)], 0.011, IRON, sides=5)
    tube([(x + 0.12, 5.35, z), (x + 0.14, 3.4, z + 0.1), (x + 0.16, 3.3, z + 0.12), (x + 0.12, 3.45, z + 0.16), (x + 0.1, 5.35, z + 0.08)], 0.006, IRON, sides=4)
    deco(x - 0.06, x + 0.06, 3.56, 3.78, z - 0.09, z + 0.09, "paint_red", bevel=0.02)
    tube([(x, 3.56, z), (x, 3.46, z + 0.07), (x, 3.36, z + 0.02), (x, 3.38, z - 0.06), (x, 3.45, z - 0.07)], 0.02, IRON, sides=6)
    text_y = 5.86
    Face("z", x + 0.014, 1).text("SWL 1 TON", 14.2, text_y, 0.0, 0.14, "paint_black", depth=0.003)


def gallery():
    """The sail loft: boards on joists, hung from the trusses, a timber rail."""
    solid(15.5, 33.65, GALLERY - 0.15, GALLERY, 3.35, LOFT, None, "wood")
    z, k = 3.35, 0
    while z < LOFT - 0.02:
        b = min(LOFT, z + 0.205)
        cut = 20.0 + 3.1 * (k % 4)
        # The boards' butts.
        deco(cut - 0.004, cut + 0.004, GALLERY - 0.001, GALLERY + 0.0025, z + 0.01, b - 0.01, TAR, detail=True, faces="top")
        z, k = b, k + 1
    deco(15.5, 33.65, GALLERY - 0.04, GALLERY - 0.03, 3.35, LOFT, GREY, faces=("y-",))
    finish.laid(15.5, 33.65, 3.35, LOFT, GALLERY, "floor_timber", (0.44, 0.31, 0.21), (1.0, 0.93, 0.82), [[(32.7, LOFT), (32.0, 4.8), (16.4, 4.7)]],
                blots=((26.8, 3.8, 0.7, (0.30, 0.05, 0.03), 0.5),), step=0.85, wide=0.8, seed=18)
    for i in range(20):
        x = 15.6 + i * 0.94
        deco(x - 0.035, x + 0.035, GALLERY - 0.18, GALLERY - 0.04, 3.35, LOFT - 0.04, TAR)
    deco(15.42, 33.65, GALLERY - 0.24, GALLERY + 0.03, LOFT - 0.04, LOFT + 0.03, TAR)
    deco(15.42, 15.49, GALLERY - 0.24, GALLERY + 0.03, 3.35, LOFT + 0.03, TAR)
    # The rail: collision as it was, timber to look at, one length renewed in rope.
    clip(15.46, 31.64, GALLERY, GALLERY + 1.05, LOFT - 0.04, LOFT + 0.04, "wood", sight=False)
    clip(15.46, 15.54, GALLERY, GALLERY + 1.05, 3.31, LOFT + 0.04, "wood", sight=False)
    posts = [15.5 + 16.1 * i / 10 for i in range(11)]
    for i, x in enumerate(posts):
        deco(x - 0.04, x + 0.04, GALLERY - 0.2, GALLERY + 1.07, LOFT - 0.04, LOFT + 0.04, GREY, bevel=0.006)
        if i == len(posts) - 1:
            break
        b = posts[i + 1]
        if i == 6:
            for h in (0.95, 0.5):
                tube([(x + (b - x) * t, GALLERY + h - 0.35 * t * (1 - t), LOFT) for t in (0.0, 0.25, 0.5, 0.75, 1.0)], 0.016, "rope_tan", sides=6)
            continue
        deco(x, b, GALLERY + 0.98, GALLERY + 1.05, LOFT - 0.05, LOFT + 0.05, GREY, bevel=0.008)
        deco(x, b, GALLERY + 0.5, GALLERY + 0.6, LOFT - 0.015, LOFT + 0.02, GREY if i != 3 else NEW)
    for h in (0.98, 0.5):
        deco(15.46, 15.54, GALLERY + h, GALLERY + h + 0.07, 3.35, LOFT, GREY)
    stair("z", 31.75, 33.6, 11.4, LOFT, WALK, GALLERY, rails=(False, False), tread=GREY, frame=TAR, surface="wood")
    for h, w in ((0.97, 0.05), (0.5, 0.035)):
        stick((31.7, WALK + h, 11.4), (31.7, GALLERY + h, LOFT), w, w * 1.7, GREY)
    for i in range(5):
        t = i / 4
        y, z = WALK + (GALLERY - WALK) * t, 11.4 - (11.4 - LOFT) * t
        deco(31.66, 31.74, y - 0.15, y + 1.0, z - 0.04, z + 0.04, GREY)
    # The handrail stops you, as it looks as if it would; shots and sight pass through.
    COLLIDERS.append(("convex", "wood", [(x, y + dy, z) for x in (31.66, 31.74) for y, z in ((WALK, 11.4), (GALLERY, LOFT)) for dy in (0.0, 1.02)]))
    # Rolled sails and masts on the wall over the loft, a jib hung out to dry.
    f = Face("x", 3.35, 1)
    for i, (a0, a1, y, r, look) in enumerate(((21.0, 24.1, 5.62, 0.1, "canvas_tan"), (21.3, 24.0, 5.95, 0.08, "fabric_white"), (21.1, 24.2, 5.3, 0.09, "canvas_tan"),
                                              (27.0, 28.5, 5.4, 0.09, "fabric_blue"))):
        f.tube([(a0, y, 0.2), ((a0 + a1) / 2, y + 0.01, 0.2), (a1, y, 0.2)], r, look, sides=10, detail=False)
        for t in (0.12, 0.35, 0.62, 0.88):
            a = a0 + (a1 - a0) * t
            f.tube([(a - 0.015, y, 0.2), (a + 0.015, y, 0.2)], r + 0.012, "rope_tan", sides=10)
        for a in (a0 + 0.4, a1 - 0.4):
            f.box(a - 0.02, a + 0.02, y - r - 0.04, y - r, 0.0, 0.32, IRON)
    jib = [(16.2, 6.0), (18.3, 4.35), (17.3, 4.2), (16.25, 4.25)]
    f.hull([(a, y, 0.06 + 0.05 * (k % 2) + q) for k, (a, y) in enumerate(jib) for q in (0.0, 0.012)], "canvas_tan", detail=False)
    f.tube([(16.2, 6.0, 0.08), (18.3, 4.35, 0.14)], 0.012, "rope_tan", sides=5)


def tool(f, a, y, kind):
    """A hand tool on the shadow board, its outline painted behind it."""
    d = 0.03

    def shape(pts, look, out=0.02, grow=0.0):
        ca, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        q = [(a + (u - ca) * (1 + grow) + ca, y + (v - cy) * (1 + grow) + cy) for u, v in pts]
        f.hull([(u, v, dd) for u, v in q for dd in ((d, d + out) if not grow else (d - 0.002, d + 0.001))], look)
    parts = {
        "saw": [([(0.0, 0.0), (0.0, 0.13), (0.52, 0.05), (0.52, 0.0)], ZINC, 0.012), ([(-0.13, -0.02), (-0.13, 0.12), (0.01, 0.14), (0.01, 0.0)], GREY, 0.028)],
        "hammer": [([(-0.014, -0.17), (0.014, -0.17), (0.014, 0.12), (-0.014, 0.12)], GREY, 0.028), ([(-0.07, 0.1), (0.05, 0.1), (0.05, 0.14), (-0.07, 0.135)], IRON, 0.036)],
        "mallet": [([(-0.015, -0.18), (0.015, -0.18), (0.015, 0.08), (-0.015, 0.08)], GREY, 0.03), ([(-0.09, 0.05), (0.09, 0.05), (0.08, 0.16), (-0.08, 0.16)], NEW, 0.07)],
        "chisel": [([(-0.012, -0.12), (0.012, -0.12), (0.009, 0.04), (-0.009, 0.04)], ZINC, 0.012), ([(-0.016, 0.04), (0.016, 0.04), (0.019, 0.15), (-0.019, 0.15)], "timber_painted_red", 0.032)],
        "adze": [([(-0.016, -0.32), (0.016, -0.32), (0.02, 0.2), (-0.02, 0.2)], GREY, 0.03), ([(-0.03, 0.17), (0.03, 0.17), (0.17, 0.09), (0.15, 0.2)], IRON, 0.05)],
        "square": [([(-0.02, 0.0), (0.02, 0.0), (0.02, 0.16), (-0.02, 0.16)], GREY, 0.02), ([(0.02, 0.12), (0.24, 0.12), (0.24, 0.155), (0.02, 0.155)], ZINC, 0.008)],
        "brace": [([(-0.012, -0.16), (0.012, -0.16), (0.012, -0.05), (-0.012, -0.05)], ZINC, 0.02), ([(0.0, -0.06), (0.09, -0.05), (0.09, 0.07), (0.075, 0.07), (0.07, -0.03)], ZINC, 0.018),
                  ([(-0.035, 0.09), (0.035, 0.09), (0.025, 0.14), (-0.025, 0.14)], GREY, 0.04), ([(-0.01, 0.05), (0.09, 0.05), (0.09, 0.07), (-0.01, 0.1)], ZINC, 0.018)],
        "gone": [([(-0.014, -0.17), (0.014, -0.17), (0.014, 0.12), (-0.014, 0.12)], None, 0), ([(-0.07, 0.1), (0.05, 0.1), (0.05, 0.14), (-0.07, 0.135)], None, 0)],
    }[kind]
    for pts, look, out in parts:
        shape(pts, "paint_navy", grow=0.16)
        if look:
            shape(pts, look, out)


def benches():
    """The long bench under the south windows: vices, a shadow board, planes,
    glue on its ring, the lamps that are still on."""
    x0, x1, z0, z1 = 20.0, 26.6, 16.9, 17.65
    top = WALK + 0.9
    blocker(x0, x1, WALK, top, z0, z1, surface="wood")
    for k, (a, b) in enumerate(((z0, z0 + 0.25), (z0 + 0.253, z0 + 0.5), (z0 + 0.503, z1))):
        deco(x0 - 0.05 * (k % 2), x1 + 0.03 * k, top - 0.075, top, a, b, GREY, bevel=0.008)
    deco(x0 + 0.05, x1 - 0.05, top - 0.3, top - 0.075, z0 + 0.03, z0 + 0.07, GREY)
    for x in (x0 + 0.15, 22.2, 24.3, x1 - 0.15):
        for z in (z0 + 0.1, z1 - 0.1):
            deco(x - 0.055, x + 0.055, WALK, top - 0.075, z - 0.055, z + 0.055, TAR)
    deco(x0 + 0.1, x1 - 0.1, WALK + 0.2, WALK + 0.235, z0 + 0.08, z1, GREY)
    for i in range(3):  # drawers
        x = 22.35 + i * 0.62
        deco(x, x + 0.58, top - 0.29, top - 0.09, z0 - 0.005, z0 + 0.04, "timber_painted_blue", bevel=0.006)
        tube([(x + 0.22, top - 0.19, z0 - 0.005), (x + 0.25, top - 0.19, z0 - 0.035), (x + 0.33, top - 0.19, z0 - 0.035), (x + 0.36, top - 0.19, z0 - 0.005)], 0.007, "brass", sides=5)
    # Offcuts on the shelf under it.
    rng = random.Random(4)
    for i in range(12):
        x, l = rng.uniform(x0 + 0.2, x1 - 1.6), rng.uniform(0.5, 1.4)
        z, y = rng.uniform(z0 + 0.15, z1 - 0.15), WALK + 0.235 + 0.035 * (i % 4)
        deco(x, x + l, y, y + 0.032, z - 0.05, z + 0.05, NEW if i % 3 else GREY)
    s = Face("x", 17.65, -1)
    for a0, a1, y0 in ((20.05, 21.24, 1.45), (21.6, 24.44, 1.32)):
        s.box(a0, a1, y0, 2.42, 0.0, 0.028, CREAM, detail=False)
        s.box(a0 - 0.05, a1 + 0.05, 2.42, 2.47, 0.0, 0.07, GREY, detail=False)
    row = [("saw", 20.4, 2.18), ("saw", 20.43, 1.92), ("saw", 20.41, 1.62), ("square", 24.08, 1.86), ("square", 24.05, 1.55), ("brace", 21.8, 1.56), ("hammer", 21.85, 2.13),
           ("hammer", 22.14, 2.16), ("gone", 22.45, 2.15), ("mallet", 22.75, 2.12), ("adze", 23.15, 2.02), ("adze", 23.5, 2.02), ("brace", 23.86, 2.18)]
    row += [("chisel", 22.2 + 0.12 * i, 1.6) for i in range(8) if i != 5]
    for kind, a, y in row:
        tool(s, a, y, kind)
    s.box(22.1, 23.15, 1.56, 1.585, 0.03, 0.07, GREY)
    s.box(24.8, 26.5, 1.75, 1.785, 0.0, 0.24, GREY, detail=False)
    s.box(24.8, 26.5, 2.15, 2.185, 0.0, 0.24, GREY, detail=False)
    for i in range(15):
        a, y = 24.88 + 0.112 * i, 1.785 if i % 3 else 2.185
        r, h = rng.uniform(0.035, 0.055), rng.uniform(0.09, 0.17)
        s.tube([(a, y, 0.13), (a, y + h, 0.13)], r, rng.choice((ZINC, "paint_red", "paint_cream", "paint_teal", "brass")), sides=10)
        if i % 2:
            s.tube([(a, y + h * 0.3, 0.13), (a, y + h * 0.7, 0.13)], r + 0.002, rng.choice(("paint_cream", "paint_navy", "paint_yellow")), sides=10)
    # On the bench: planes, a plank in hand, the glue pot, shavings.
    for x, z, yaw in ((21.2, 17.05, 0.2), (23.3, 17.25, -0.5), (24.9, 17.1, 0.1)):
        c, q = math.cos(yaw), math.sin(yaw)
        at = lambda u, y, v, x=x, z=z, c=c, q=q: (x + u * c + v * q, top + y, z - u * q + v * c)  # noqa: E731
        hull([at(u, y, v) for u in (-0.16, 0.16) for v in (-0.032, 0.032) for y in (0.0, 0.055)], GREY, True)
        hull([at(u, y, v) for u, y in ((-0.13, 0.05), (-0.09, 0.05), (-0.12, 0.14), (-0.08, 0.13)) for v in (-0.012, 0.012)], TAR, True)
        hull([at(u, y, v) for u, y in ((0.0, 0.05), (0.03, 0.05), (-0.04, 0.13), (-0.03, 0.13)) for v in (-0.024, 0.024)], IRON, True)
    deco(21.6, 24.7, top, top + 0.034, 17.36, 17.52, NEW)
    cyl(25.75, top, top + 0.05, 17.2, 0.1, IRON, sides=14)
    cyl(25.75, top + 0.05, top + 0.19, 17.2, 0.075, "brass", sides=14)
    tube([(25.75, top + 0.12, 17.2), (25.79, top + 0.33, 17.24)], 0.009, GREY, sides=5)
    for i in range(70):
        if i < 30:
            x, z, y = rng.uniform(20.2, 24.8), rng.uniform(16.95, 17.4), top + 0.004
        else:
            x, z, y = rng.gauss(22.8, 1.5), rng.gauss(16.6, 0.45), WALK + 0.003
            if z > 17.5:
                continue
        t, l, w = rng.uniform(0, PI), rng.uniform(0.03, 0.09), rng.uniform(0.008, 0.018)
        c, q = math.cos(t), math.sin(t)
        hull([(x + u * l * c + v * w * q, y + h, z - u * l * q + v * w * c) for u, h in ((-1, 0.0), (0, 0.022), (1, 0.004)) for v in (-1, 1)], NEW, True)
    for x in (21.6, 24.6):
        # Enamel shades on long rods from the wall plate.
        zl = 16.85
        tube([(x, 6.0, zl), (x, 3.0, zl)], 0.008, "paint_black", sides=5)
        hull([(x + r * math.cos(t), y, zl + r * math.sin(t)) for r, y in ((0.24, 2.76), (0.2, 2.82), (0.06, 2.96), (0.04, 3.06)) for t in (2 * PI * i / 16 for i in range(16))], "paint_green")
        cyl(x, 2.735, 2.757, zl, 0.21, "lamp_warm", sides=14)
        light(x, 2.68, zl, 2.6, LAMP, 5.5, kind="spot", angle=58.0, size=0.2)
        light(x, 2.5, zl, 0.35, LAMP, 4.0, shadow=False)


def timber():
    """Larch and oak on the rack under the loft."""
    rng = random.Random(15)
    # The rack on the north wall under the loft.
    f = Face("x", 3.35, 1)
    blocker(15.6, 19.7, WALK, 2.6, 3.35, 4.05, surface="wood")
    for a in (15.75, 17.0, 18.3, 19.55):
        f.box(a - 0.05, a + 0.05, WALK, 2.75, 0.0, 0.1, TAR, detail=False)
        for y in (0.55, 1.1, 1.65, 2.2):
            f.hull([(a + q, yy, d) for q in (-0.035, 0.035) for yy, d in ((y - 0.13, 0.05), (y, 0.05), (y - 0.04, 0.68), (y + 0.03, 0.68))], TAR, detail=False)
    for lv, y in enumerate((0.17, 0.58, 1.13, 1.68, 2.23)):
        for i in range(14 if lv else 9):
            l = rng.uniform(2.0, 3.9)
            a = rng.uniform(15.65, 19.65 - l)
            d = 0.12 + 0.11 * (i % 5)
            yy = y + 0.036 * (i // 5)
            f.box(a, a + l, yy, yy + 0.032, d, d + 0.1, rng.choice((NEW, GREY, GREY)), detail=False)


def steam_box():
    """The steam box on its trestles, a plank half in it, the boiler beside."""
    blocker(24.0, 29.4, WALK, WALK + 1.05, 3.35, 4.1, surface="wood")
    y = WALK + 0.6
    for x in (24.5, 26.2, 27.9):
        for z in (3.5, 3.98):
            stick((x - 0.16, WALK, z), (x, y, 3.74), 0.07, 0.05, GREY)
            stick((x + 0.16, WALK, z), (x, y, 3.74), 0.07, 0.05, GREY)
        deco(x - 0.05, x + 0.05, y - 0.08, y, 3.46, 4.02, GREY)
    for a, b, za, zb in ((y, y + 0.035, 3.53, 3.97), (y + 0.385, y + 0.42, 3.53, 3.97), (y, y + 0.42, 3.53, 3.565), (y, y + 0.42, 3.935, 3.97)):
        deco(24.2, 28.3, a, b, za, zb, GREY)
    for x in (24.4, 25.4, 26.4, 27.4, 28.2):
        deco(x - 0.03, x + 0.03, y - 0.03, y + 0.45, 3.5, 4.0, IRON)
    deco(24.2, 24.22, y + 0.03, y + 0.39, 3.56, 3.94, "paint_black")
    deco(23.75, 25.0, y + 0.12, y + 0.155, 3.66, 3.8, NEW)
    for i, z in enumerate((3.6, 3.7, 3.85)):  # rags stuffed round it
        hull([(24.16 + a, y + 0.1 + b + 0.1 * (i % 2), z + c) for a in (0.0, 0.07) for b in (0.0, 0.12) for c in (-0.05, 0.06)], "canvas_tan", True)
    # Boiler: a drum over a fire, a hose to the box.
    cyl(28.9, WALK + 0.38, WALK + 1.02, 3.75, 0.29, "rust_heavy", sides=18)
    for z in (3.55, 3.95):
        for x in (28.7, 29.1):
            deco(x - 0.03, x + 0.03, WALK, WALK + 0.38, z - 0.03, z + 0.03, IRON)
    deco(28.62, 29.18, WALK + 0.32, WALK + 0.38, 3.47, 4.03, IRON)
    deco(28.7, 29.1, WALK, WALK + 0.1, 3.55, 3.95, "paint_black")
    tube([(28.9, WALK + 1.02, 3.75), (28.9, WALK + 1.12, 3.75), (28.6, WALK + 1.12, 3.75), (28.3, y + 0.22, 3.75)], 0.035, "paint_black", sides=8, detail=False)


def winch():
    """The slip winch by the big doors, bolted down, its wire led out."""
    x0, x1, z0, z1 = 15.45, 16.55, 9.6, 11.4
    blocker(x0, x1, WALK, WALK + 1.1, z0, z1)
    deco(x0, x1, WALK, WALK + 0.14, z0, z1, "concrete_wall", bevel=0.02)
    b = WALK + 0.14
    for z in (9.75, 10.95):
        hull([(x, y, z + q) for q in (0.0, 0.07) for x, y in ((15.55, b), (16.45, b), (16.25, b + 0.78), (15.78, b + 0.78))], "paint_green")
    tube([(16.0, b + 0.5, 9.8), (16.0, b + 0.5, 10.97)], 0.17, "rust_heavy", sides=16, detail=False)
    for i in range(12):  # wire on the drum
        z = 9.92 + i * 0.075
        tube([(16.0, b + 0.5, z - 0.03), (16.0, b + 0.5, z + 0.03)], 0.2 + 0.012 * (i % 2), ZINC, sides=14)
    for z, r in ((9.86, 0.31), (10.9, 0.31), (11.06, 0.36)):
        tube([(16.0, b + 0.5, z - 0.015), (16.0, b + 0.5, z + 0.015)], r, "paint_green" if r < 0.35 else IRON, sides=20, detail=False)
    for i in range(20):  # the big wheel's teeth
        t = 2 * PI * i / 20
        c, s = math.cos(t), math.sin(t)
        hull([(16.0 + c * q - s * w, b + 0.5 + s * q + c * w, z) for q in (0.35, 0.39) for w in (-0.025, 0.025) for z in (11.035, 11.085)], IRON, True)
    tube([(16.36, b + 0.24, 11.03), (16.36, b + 0.24, 11.09)], 0.1, IRON, sides=12)
    deco(15.62, 16.1, b, b + 0.4, 11.05, 11.36, "paint_grey", bevel=0.03)
    tube([(16.36, b + 0.24, 11.1), (16.36, b + 0.24, 11.2), (16.36, b + 0.52, 11.2), (16.36, b + 0.52, 11.36)], 0.016, IRON, sides=6)
    tube([(16.18, b + 0.42, 10.1), (16.6, WALK + 0.03, 9.35), (16.2, WALK + 0.025, 9.15), (15.5, WALK + 0.02, 9.2)], 0.012, ZINC, sides=6)


def stove():
    """The stove in its corner."""
    # The stove, in the corner where the flue goes up, and its hearth.
    deco(15.4, 16.45, WALK, WALK + 0.05, 16.65, 17.62, "kerb_stone", bevel=0.01)
    blocker(15.5, 16.2, WALK, WALK + 1.0, 16.8, 17.5)
    cx, cz = 15.85, 17.15
    for r0, r1, y0, y1 in ((0.2, 0.27, 0.16, 0.34), (0.27, 0.27, 0.34, 0.62), (0.27, 0.19, 0.62, 0.82), (0.23, 0.23, 0.82, 0.86)):
        hull([(cx + r * math.cos(t), WALK + y, cz + r * math.sin(t)) for r, y in ((r0, y0), (r1, y1)) for t in (2 * PI * i / 16 for i in range(16))], IRON)
    for t in (0.6, 2.2, 3.8, 5.4):
        stick((cx + 0.15 * math.cos(t), WALK + 0.18, cz + 0.15 * math.sin(t)), (cx + 0.24 * math.cos(t), WALK + 0.05, cz + 0.24 * math.sin(t)), 0.04, 0.04, IRON)
    tube([(cx, WALK + 0.86, cz), (cx, 2.35, cz)], 0.075, "rust_heavy", sides=12, detail=False)
    deco(cx + 0.24, cx + 0.285, WALK + 0.36, WALK + 0.58, cz - 0.11, cz + 0.11, "rust_heavy", bevel=0.01)
    deco(cx + 0.283, cx + 0.29, WALK + 0.4, WALK + 0.42, cz - 0.08, cz + 0.08, "neon_orange", detail=True)
    deco(cx + 0.283, cx + 0.29, WALK + 0.46, WALK + 0.475, cz - 0.08, cz + 0.08, "neon_orange", detail=True)
    light(cx + 0.55, WALK + 0.45, cz - 0.15, 0.7, (1.0, 0.5, 0.2), 2.6, shadow=False)
    # Kettle.
    hull([(cx + 0.05 + r * math.cos(t), WALK + y, cz - 0.08 + r * math.sin(t)) for r, y in ((0.09, 0.86), (0.1, 0.92), (0.06, 1.0)) for t in (2 * PI * i / 12 for i in range(12))], "paint_cream", True)
    tube([(cx + 0.13, WALK + 0.92, cz - 0.08), (cx + 0.2, WALK + 1.0, cz - 0.08)], 0.014, "paint_cream", sides=6)
    tube([(cx - 0.02, WALK + 0.99, cz - 0.08), (cx, WALK + 1.09, cz - 0.08), (cx + 0.1, WALK + 1.09, cz - 0.08), (cx + 0.12, WALK + 0.99, cz - 0.08)], 0.008, IRON, sides=5)


def store(block):
    """The paint store in the south-east corner, and the name boards of boats
    that were launched here."""
    place("workshop_shelf", 31.9, WALK, 17.38, PI)
    blocker(30.65, 33.2, WALK, WALK + 2.0, 17.1, 17.65)
    r = block.room["W"]
    for i, (name, a, y, look, letters) in enumerate((("KITTIWAKE", 10.6, 2.6, "timber_painted_navy", "paint_cream"), ("MARY ELLEN", 13.0, 2.95, "timber_painted_red", "paint_cream"),
                                                    ("SEA THRIFT", 14.6, 2.45, GREEN, "paint_cream"))):
        w = 0.105 * len(name) + 0.2
        r.hull([(a + s * q, y + dy, d) for s in (-1, 1) for q, dy in ((w * 0.92, -0.13), (w, 0.0), (w * 0.92, 0.13)) for d in (0.02, 0.055)], look, detail=False)
        r.text(name, a, y - 0.075, 0.056, 0.22, letters, depth=0.008)
    e = block.room["E"]
    # More of them high on the boarding, the oldest the most faded, and the yard's own board.
    finish.board(r, 13.5, 3.95, "OSPREY", 0.36, "timber_painted_green", "sign_white", w=1.9)
    for room, name, a, y, look in ((block.room["E"], "GREY LADY", 6.0, 4.2, "timber_painted_navy"), (block.room["E"], "HALCYON", 9.4, 4.35, "timber_painted_red"),
                                   (block.room["E"], "PETREL", 15.2, 3.75, "paint_teal"), (r, "FULMAR", 6.4, 3.75, "paint_yellow")):
        finish.board(room, a, y, name, 0.34, look, "sign_white" if look != "paint_yellow" else "paint_black")
    e.box(16.3, 17.4, 2.3, 2.56, 0.0, 0.02, CREAM, bevel=0.005)
    e.text("NO NAKED LIGHTS", 16.85, 2.37, 0.021, 0.14, "paint_red", depth=0.003)
    # Moulds: the frames of boats past, hung in a nest on the east wall.
    for k in range(5):
        s = 1.0 - 0.13 * k
        pts = [(4.9 + s * 1.05 * math.sin(t), 2.7 - s * 1.45 * math.cos(t) ** 2 * (1 if math.cos(t) > 0 else 0), 0.03 + 0.03 * k) for t in (-PI / 2 + PI * i / 10 for i in range(11))]
        for p, q in zip(pts, pts[1:]):
            e.hull([(p[0], p[1] + o, p[2] + d) for o in (0.0, 0.07) for d in (0.0, 0.022)] + [(q[0], q[1] + o, q[2] + d) for o in (0.0, 0.07) for d in (0.0, 0.022)], NEW if k % 2 else GREY)
        e.box(4.9 - s * 1.05, 4.9 + s * 1.05, 2.7, 2.77, 0.03 + 0.03 * k, 0.05 + 0.03 * k, GREY)


def stocks():
    """The hull on her blocks, with the floor clear all round her."""
    cx, cz, yaw, k = HULL
    lines = boats.Lines(9.0, 1.36, 1.62, keel=0.395, sheer=0.3, transom=0.66, rake=0.36, rise=0.15)  # the model's own
    c, s = math.cos(yaw), math.sin(yaw)
    for us in ((0.0, 0.2, 0.42), (0.42, 0.6, 0.75), (0.75, 0.88, 1.0)):
        shell = [lines.at(u, v, side) for u in us for v in (0.0, 0.25, 0.55, 1.0) for side in (-1, 1)]
        COLLIDERS.append(("convex", "wood", [(cx + (a * c + d * s) * k, WALK + b * k, cz + (d * c - a * s) * k) for a, b, d in shell]))
    # Her plan stops a body all the way down (no crawling in under her); a shot
    # meets only the shell above and these keel blocks.
    plan = [lines.at(i / 6, v, side) for i in range(7) for v in (0.5, 0.8, 1.0) for side in (-1, 1)]
    COLLIDERS.append(("convex", "body", [(cx + (a * c + d * s) * k, y, cz + (d * c - a * s) * k) for a, _, d in plan for y in (WALK, WALK + 2.6 * k)]))
    oriented(cx - 0.6 * k * c, cz + 0.6 * k * s, 3.3 * k, 0.16, yaw, WALK, WALK + 0.395 * k, surface="wood")
    SIGHT.pop()
    SIGHT.append(("turned", cx - 0.6 * c, cz + 0.6 * s, 2.7, 0.95, yaw, WALK, WALK + 1.65))
    place("hull_in_build", cx, WALK, cz, yaw, scale=k)
    c, s = math.cos(yaw), math.sin(yaw)

    def at(u, y, v):
        return (cx + u * c + v * s, WALK + y, cz - u * s + v * c)
    # Shavings and dust where they plane her.
    rng = random.Random(61)
    for i in range(70):
        u, v = rng.uniform(-3.4, 2.4), 1.1 + abs(rng.gauss(0.0, 0.4)) if i % 4 else -1.2 - abs(rng.gauss(0.0, 0.3))
        x, y, z = at(u, 0.004, v)
        t, l, w = rng.uniform(0, PI), rng.uniform(0.03, 0.1), rng.uniform(0.008, 0.02)
        cc, ss = math.cos(t), math.sin(t)
        hull([(x + a * l * cc + b * w * ss, y + h, z - a * l * ss + b * w * cc) for a, h in ((-1, 0.0), (0, 0.025), (1, 0.004)) for b in (-1, 1)], NEW, True)
    for n, (u, v, r) in enumerate(((-1.6, 1.5, 0.9), (1.4, 1.4, 0.7), (-2.7, -1.4, 0.8))):
        x, _, z = at(u, 0, v)
        stain(x, z, r, "floor_timber", False, y=WALK, w=0.3, rough=1.2, seed=n)


def boards(x0, x1, z0, z1):
    """The floor: tarred at the walls, pale with dust round the hull, trodden
    from door to door, and the lofting floor painted black in the open."""
    clip(x0, x1, STREET, WALK, z0, z1, "wood", sight=False)
    cx, cz = HULL[0], HULL[1]
    finish.laid(x0, x1, z0, z1, WALK, "floor_timber", (0.42, 0.29, 0.19), (1.0, 0.93, 0.82), [
        [(x0, 7.0), (20.6, 7.4), (28.4, 8.0), (30.4, 12.0), (x1, 14.6)], [(21.9, z0), (21.6, 7.4)], [(30.4, 12.0), (28.6, z1)], [(20.6, 7.4), (18.4, 11.0), (18.6, 15.4), (28.6, 15.6)]],
        blots=((cx, cz, 3.2, (0.95, 0.74, 0.44), 0.6), (16.4, 10.4, 1.1, (0.07, 0.06, 0.05), 0.75), (32.0, 16.6, 0.9, (0.09, 0.20, 0.42), 0.6), (31.2, 15.9, 0.45, (0.55, 0.09, 0.05), 0.6),
               (28.9, 4.6, 0.9, (0.10, 0.08, 0.07), 0.6), (15.9, 16.6, 0.9, (0.08, 0.07, 0.06), 0.7)), wide=1.1, seed=11)
    # The lofting floor: a boat's body plan drawn full size, bow sections right, stern left, on black.
    a0, a1, b0, b1 = 24.4, 30.4, 6.3, 9.5
    finish.laid(a0, a1, b0, b1, WALK + 0.003, "floor_timber", (0.07, 0.07, 0.08), (0.46, 0.40, 0.33), [[(a0, 7.6), (28.4, 8.0), (30.4, 10.6)]], step=0.5, wide=0.55, wear=0.6, edge=-0.2, gloss=(0.8, 1.0), seed=12)
    mid, base, y = (a0 + a1) / 2, b1 - 0.35, WALK + 0.006
    white, red = (0.40, 0.39, 0.34), (0.30, 0.04, 0.025)
    for z in (base, base - 0.55, base - 1.1, base - 1.65, base - 2.2):
        finish.strip([(a0 + 0.3, z), (a1 - 0.3, z)], y, 0.02, red if z == base else white, "fabric_white")
    finish.strip([(mid, b0 + 0.2), (mid, b1 - 0.2)], y, 0.022, red, "fabric_white")
    for side in (-1, 1):
        for k in range(5):
            beam, rise, full = 2.45 - 0.42 * k, 0.12 * k, 0.42 + 0.17 * k
            line = [(mid + side * beam * math.sin(t) ** full, base - rise - (2.3 + 0.07 * k - rise) * (1 - math.cos(t))) for t in (PI / 2 * i / 12 for i in range(13))]
            finish.strip(line, y + 0.0005 * k, 0.03, white, "fabric_white")


def build():
    x0, x1, z0, z1 = BOAT_SHED
    block = Block(x0, x1, z0, z1, EAVE, TAR, inner=GREY, inner_top=EAVE)
    for side, (a0, a1) in DOORS.items():
        # The west door's head is low enough to stop the trawler's deck looking through to the street.
        block.door(side, a0, a1, h=(2.78 if side == "W" else 3.0) - WALK, frame=GREY)
    boarding(block)
    glazing(block)
    gables(block)
    doors(block)
    sundries(block)
    block.emit()
    rooftop()
    boards(x0 + T, x1 - T, z0 + T, z1 - T)
    for side, r in block.room.items():
        a0, a1 = (x0 + T, x1 - T) if side in "NS" else (z0 + T, z1 - T)
        r.course(a0, a1, WALK, 0.16, 0.05, TAR, [DOORS[side]], bevel=0.0)
        r.course(a0, a1, 3.0 if side in "EW" else 2.9, 0.12, 0.06, TAR, [DOORS[side]] if side in "NEWS" else (), bevel=0.0)
    for k, (side, a0, a1) in enumerate((("S", 15.35, 33.65), ("N", 15.35, 33.65), ("W", 3.35, 17.65), ("E", 3.35, 17.65))):
        whitewash(block.room[side], a0, a1, [DOORS[side]], k + 21)
    frame()
    gallery()
    benches()
    timber()
    steam_box()
    winch()
    stove()
    store(block)
    stocks()
    # What stands on the floor in the dressing scene and a player would walk into.
    for x, z, hx, hz, y, h, surface in (
            (15.8, 15.9, 0.36, 0.36, WALK, 0.92, "wood"), (16.75, 17.2, 0.32, 0.32, WALK, 0.8, "wood"), (15.7, 13.35, 0.22, 0.36, WALK, 0.65, "metal"),
            (33.2, 5.2, 0.36, 0.36, WALK, 0.92, "wood"), (30.45, 3.7, 0.45, 0.24, WALK, 0.64, "metal"), (31.35, 3.85, 0.3, 0.5, WALK, 0.5, "wood"),
            (25.6, 18.5, 0.36, 0.36, STREET, 1.05, "wood")):
        blocker(x - hx, x + hx, y, y + h, z - hz, z + hz, surface=surface)
    for x in (19.0, 25.0, 31.0):
        for z in (7.5, 14.5):
            tube([(x, 6.3, z), (x, 5.35, z)], 0.01, "paint_black", sides=5)
            hull([(x + r * math.cos(t), y, z + r * math.sin(t)) for r, y in ((0.27, 5.02), (0.22, 5.1), (0.07, 5.28), (0.05, 5.38)) for t in (2 * PI * i / 16 for i in range(16))], "paint_green")
            cyl(x, 5.0, 5.02, z, 0.23, "lamp_warm" if (x, z) != (31.0, 7.5) else "paint_black", sides=14)
            if (x, z) != (31.0, 7.5):  # one has gone
                lamp_light(x, 4.95, z, 2.6, 11.0, False)
