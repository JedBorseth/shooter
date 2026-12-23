"""What a hundred years leave on a plain wall: painted adverts, tie plates,
bricked-up openings, string courses, conduit and wires. One function a wall;
the walls themselves are in the buildings' own modules.

All of it is seen, not touched. What stands off a wall by more than a brick is
over a player's head.
"""

from __future__ import annotations

import math

from .kit import Face
from .net_loft import cross_plate, patch, round_plate
from .plan import PI, STREET, streak, tube

BRICK, STONE, IRON = "brick_warehouse", "sandstone_trim", "steel_painted_dark"
DIRT = (0.2, 0.19, 0.17)


def advert(f, a0, a1, y0, y1, ground, lines, look="brick_painted", ink="paint_cream", seed=0, d=0.006, frayed=0.4):
    """A sign painted straight on the brick: its ground, a rule round it, and
    `lines` of (words, height up the board 0..1, letter size), the rain at its edges."""
    patch(f, a0, a1, y0, y1, d, look, ground, seed=seed, ragged=frayed, step=0.225, wear=0.55)
    e = 0.2
    for b in ((a0 + e, a1 - e, y0 + e, y0 + e + 0.03), (a0 + e, a1 - e, y1 - e - 0.03, y1 - e)):
        f.box(*b, d, d + 0.002, ink, detail=True)
    for words, up, size in lines:
        f.text(words, (a0 + a1) / 2, y0 + (y1 - y0) * up, d + 0.002, size, ink, depth=0.002)


def bricked(f, a0, a1, y0, y1, look=BRICK, colour=(1.9, 1.4, 1.1), seed=0, arch=True):
    """An opening closed up in brick that never matched, under its old arch."""
    patch(f, a0, a1, y0, y1, 0.004, look, colour, seed=seed, step=0.25, wear=0.35)
    for a in (a0, a1):  # the straight joint down each side
        f.box(a - 0.009, a + 0.009, y0, y1, -0.005, 0.007, "paint_black", detail=True)
    f.sill(a0, a1, y0, d=0.03)  # no more than a brick proud: men walk past it
    if arch:
        f.arch(a0, a1, y1)
    else:
        f.lintel(a0, a1, y1)


def wire(a, b, sag=0.3, r=0.009, n=8):
    tube([tuple(p + (q - p) * i / n - (sag * math.sin(PI * i / n) if k == 1 else 0.0) for k, (p, q) in enumerate(zip(a, b))) for i in range(n + 1)],
         r, "paint_black", sides=4, detail=False)


def insulators(f, a, y, n=2):
    """A bracket of porcelain insulators, where the line comes in."""
    f.box(a - 0.03, a + 0.03, y - 0.12, y + 0.22 * (n - 1) + 0.12, 0.0, 0.03, IRON)
    for k in range(n):
        q = y + 0.22 * k
        f.tube([(a, q, 0.02), (a, q, 0.16), (a, q + 0.07, 0.16)], 0.01, IRON, sides=5)
        f.hull([(a + r * math.cos(PI * i / 4), q + h, 0.16 + r * math.sin(PI * i / 4)) for r, h in ((0.035, 0.05), (0.045, 0.08), (0.02, 0.15)) for i in range(8)], "tiles_white")


def conduit(f, points, r=0.013, look="steel_galv"):
    """A pipe of wiring clipped along a wall: (a, y) points."""
    f.tube([(a, y, 0.03) for a, y in points], r, look, sides=6)
    for (a, y), (b, z) in zip(points, points[1:]):
        n = max(1, round(math.hypot(b - a, z - y) / 1.1))
        for i in range(n):
            t = (i + 0.5) / n
            p, q = a + (b - a) * t, y + (z - y) * t
            f.box(p - 0.03, p + 0.03, q - 0.03, q + 0.03, 0.0, 0.05, look)


def airbrick(f, a, y, look="kerb_stone"):
    f.box(a - 0.115, a + 0.115, y, y + 0.15, -0.005, 0.012, look)
    for i in range(3):
        for j in range(2):
            f.box(a - 0.08 + 0.06 * i, a - 0.045 + 0.06 * i, y + 0.03 + 0.055 * j, y + 0.06 + 0.055 * j, 0.012, 0.014, "paint_black")


def run(f, a, y, w, length, look=BRICK, color=DIRT, seed=0, k=0.5):
    """Dirt washed down from a ledge."""
    x, _, z = f.point(a, 0, 0)
    streak(x, y, z, f.yaw(), w, length, look, False, color=color, w=k, seed=seed, out=0.009)


# --- The Anchor and the chandler's -------------------------------------------------------
def anchor():
    south, east, north = Face("x", 24.0, 1), Face("z", 10.0, 1), Face("x", 10.0, -1)
    # The pub: a band at the bedroom floor, a corbelled one under the eaves.
    south.course(-0.75, 10.0, 3.62, 0.12, 0.06, STONE)
    east.course(10.0, 24.0, 3.62, 0.12, 0.06, STONE, cuts=((12.1, 13.1),))
    north.course(-0.75, 10.0, 3.62, 0.12, 0.06, STONE, cuts=((5.3, 5.5),))
    for f, a0, a1 in ((south, -0.6, 9.9), (north, -0.6, 9.9)):
        f.course(a0, a1, 6.12, 0.1, 0.07, STONE)
        n = round((a1 - a0) / 0.6)
        for i in range(n):
            a = a0 + (a1 - a0) * (i + 0.5) / n
            f.box(a - 0.055, a + 0.055, 5.97, 6.12, 0.0, 0.06, STONE)
    # Its brewer, painted across the gable for the ferry passengers.
    advert(east, 13.6, 20.4, 6.45, 8.35, (0.075, 0.115, 0.270), (("DUNMORE'S", 0.47, 0.98), ("HARBOUR  STOUT", 0.17, 0.5)), seed=31)
    for a in (11.6, 22.3):
        round_plate(east, a, 6.3)
    for a in (13.7, 19.2):
        cross_plate(east, a, 3.98 if a < 15 else 6.1)
    for a in (4.7, 9.2):
        cross_plate(north, a, 5.35)
    insulators(east, 22.9, 5.2)
    wire(east.point(22.9, 5.27, 0.16), (15.0, 5.6, 17.6), 0.45)
    wire(east.point(22.9, 5.49, 0.16), (15.0, 5.85, 17.6), 0.5)
    conduit(north, ((9.6, 6.0), (9.6, 3.2), (8.6, 3.2), (8.6, 2.6)))
    for a in (0.2, 5.9):
        airbrick(north, a, 0.45)
    # The chandler's: the plates that hold its floors, the coal hatch, wiring.
    west, back = Face("z", -10.0, -1), Face("x", 10.0, -1)
    for a in (10.9, 18.6, 23.2):
        round_plate(west, a, 4.05)
    bricked(west, 10.7, 11.7, 1.2, 2.4, seed=12)
    for a, y in ((-9.3, 5.2), (-1.5, 6.7)):
        cross_plate(back, a, y)
    front = Face("x", 24.0, 1)
    for a in (-9.2, -5.0):
        cross_plate(front, a, 6.75)
    for a in (-8.0, -5.8):
        run(front, a, 4.3, 0.6, 0.6, seed=round(-a))


# --- The fish market and the net loft ------------------------------------------------------
def market():
    east = Face("z", -15.0, 1)
    advert(east, -23.55, -19.05, 4.3, 6.15, (1.0, 0.84, 0.52), (("CRANMER'S", 0.49, 0.8), ("ROCK  SALT", 0.17, 0.5)), ink="timber_painted_red", seed=17)
    bricked(east, -15.9, -14.8, 4.6, 5.9, seed=22)
    for a, y in ((-25.1, 5.6), (-16.5, 7.5), (-10.6, 5.4)):
        cross_plate(east, a, y, r=0.28)
    run(east, -15.4, 4.5, 0.6, 1.3, seed=16)


def loft():
    west = Face("z", -33.0, -1)
    advert(west, 5.65, 9.55, 4.5, 6.35, (0.12, 0.38, 0.42), (("OILSKINS", 0.47, 0.84), ("SEABOOTS  &  GANSEYS", 0.18, 0.33)), seed=41)
    cross_plate(west, 0.35, 6.75)
    cross_plate(west, 12.0, 6.75)


# --- The far side of the street -----------------------------------------------------------
def street():
    # The corner house's blind side: tea, in letters a yard high.
    side = Face("z", -13.0, 1)
    advert(side, 29.1, 35.3, 5.55, 7.55, (0.62, 0.065, 0.045), (("LANTERN", 0.45, 1.1), ("TEA  IN  EVERY  PORT", 0.17, 0.42)), seed=8)
    for a in (28.9, 33.9):
        round_plate(side, a, 3.35, r=0.18)
    conduit(side, ((28.7, 5.3), (28.7, 2.75), (30.0, 2.75)))
    for a in (29.7, 34.4):
        airbrick(side, a, 0.55)
    # Wires over the street, house to house.
    n = Face("x", 26.0, -1)
    insulators(n, -13.35, 5.0)
    insulators(Face("x", 33.0, -1), 0.0, 5.9)
    wire((-13.35, 5.07, 25.84), (0.0, 5.97, 32.84), 0.7)
    wire((-13.35, 5.29, 25.84), (0.0, 6.19, 32.84), 0.75)
    # The net makers' and the captains' houses: a band, a plate, a line of vents.
    m = Face("x", 26.0, -1)
    m.course(-35.4, -30.2, 2.98, 0.1, 0.045, "render_grey")
    cross_plate(m, -33.35, 5.2, r=0.24)
    s = Face("x", 25.0, -1)
    s.course(27.0, 34.4, 3.3, 0.11, 0.05, STONE, cuts=((29.0, 32.4),))
    for a in (27.35, 34.0):
        round_plate(s, a, 3.55, r=0.16)


# --- The walls at the map's two ends ------------------------------------------------------
def west_end():
    f = Face("z", -41.0, 1)
    # Tait's: a painted dado, lamps on the sign, the office's wiring and flue.
    for a0, a1, seed in ((-7.6, -0.98, 51), (8.5, 10.6, 52)):
        patch(f, a0, a1, 0.0, 1.0, 0.004, "blockwork_painted", (0.020, 0.075, 0.170), seed=seed, step=0.25, wear=0.5)
        f.box(a0, a1, 1.0, 1.05, 0.0, 0.006, "paint_cream", detail=False)
    from .backdrop import bracket_lamp
    for a in (0.9, 3.75, 6.6):
        bracket_lamp(f, a, 5.98, reach=0.5)
    conduit(f, ((-7.2, 5.98), (6.6, 5.98)))
    conduit(f, ((-4.45, 5.98), (-4.45, 2.85)))
    f.course(-7.6, 10.6, 4.95, 0.1, 0.05, "concrete_wall")
    for a in (-6.9, -1.6):
        f.box(a - 0.18, a + 0.18, 3.3, 3.62, -0.01, 0.05, "steel_galv")
        for k in range(4):
            f.box(a - 0.15, a + 0.15, 3.33 + 0.07 * k, 3.36 + 0.07 * k, 0.05, 0.075, IRON)
    f.box(-3.1, -2.2, 3.2, 3.75, 0.0, 0.04, "paint_navy", detail=False)
    f.text("OFFICE", -2.65, 3.38, 0.042, 0.24, "paint_cream", depth=0.002)
    # The warehouse by the quay gate: two lights bricked up, its owner in white lead.
    for a, seed in ((-23.4, 61), (-20.6, 62)):
        bricked(f, a, a + 1.2, 1.3, 2.9, seed=seed, colour=(1.1, 0.92, 0.78) if seed == 61 else (0.8, 0.6, 0.5))
    f.text("BONDED  STORE", -21.4, 4.15, 0.004, 0.52, "paint_cream", depth=0.002)
    f.course(-24.2, -18.6, STREET, 0.5, 0.04, "kerb_stone")
    f.course(-24.2, -18.6, 3.55, 0.11, 0.05)
    for a in (-24.0, -18.8):
        f.pilaster(a, 0.4, 0.5, 5.4, 0.05, BRICK)
    for a in (-22.8, -20.0):
        round_plate(f, a, 5.0, r=0.17)
    # The low brick store by the south lane: a hatch shut for good, a coping.
    f.box(10.55, 14.65, 3.6, 3.72, -0.3, 0.08, "kerb_stone", bevel=0.02, detail=False)
    f.course(10.6, 14.6, STREET, 0.4, 0.04, "kerb_stone")
    bricked(f, 11.7, 13.1, 0.45, 2.3, seed=63)
    cross_plate(f, 14.0, 2.9, r=0.24)


def east_end():
    f = Face("z", 41.0, -1)
    # The concrete store by the freight gate: shutter-board lines, buttresses, its number.
    for y in (0.85, 1.7, 2.55):
        f.box(-18.6, -13.9, y, y + 0.025, -0.01, 0.012, "concrete_wall", detail=False)
    f.box(-18.6, -13.95, 3.4, 3.55, -0.4, 0.1, "kerb_stone", bevel=0.02, detail=False)
    f.text("No 7", -16.3, 1.95, 0.004, 0.7, "paint_navy", depth=0.002)
    conduit(f, ((-18.2, 3.3), (-18.2, 0.4)))
    run(f, -15.0, 3.35, 0.6, 2.2, "concrete_wall", seed=71)
    run(f, -17.4, 3.35, 0.4, 1.5, "concrete_wall", seed=72)
    # The end house on Smokehouse Row.
    cross_plate(f, 18.45, 5.75, r=0.2)
    f.course(18.2, 20.1, 3.25, 0.1, 0.045, "render_grey")


def build():
    for wall in (anchor, market, loft, street, west_end, east_end):
        wall()
