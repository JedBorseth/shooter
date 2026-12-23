"""The Anchor's two rooms: the bar, and Marlow's the ship chandler next door.

Both are a way through, so what stands in them stands against the walls or
round the counters; the clear floor runs from the hard to the street and from
the net yard to the shed yard. Small things on the tables, shelves and hooks are
dressed in the editor (dressing_anchor.tscn); every blocker is here.
"""

from __future__ import annotations

import math

from .harbour_office import carpet, dado, drawers, lathe, pegs, pendant, picture, pigeonholes, shutters
from .kit import Face, rubble
from .plan import PI, WALK, T, blocker, deco, tube

WOOD, OXBLOOD = "timber_tarred", "timber_oxblood"
CEILING = 3.4


# --- The bar ---------------------------------------------------------------------------
def settle(room, a0, a1, back=1.3):
    """A fixed bench with a panelled back, its seat worn pale in the middle."""
    room.solid(a0, a1, WALK, WALK + 0.42, 0.02, 0.5, OXBLOOD, "wood", bevel=0.01)
    room.box(a0 - 0.02, a1 + 0.02, WALK + 0.42, WALK + 0.47, 0.02, 0.54, WOOD, bevel=0.015, detail=False)
    room.box(a0, a1, WALK + 0.47, WALK + back, 0.02, 0.07, OXBLOOD, detail=False)
    room.box(a0 - 0.03, a1 + 0.03, WALK + back, WALK + back + 0.06, 0.0, 0.13, WOOD, bevel=0.015, detail=False)
    n = max(2, round((a1 - a0) / 0.62))
    for i in range(n):
        p, q = a0 + (a1 - a0) * i / n + 0.05, a0 + (a1 - a0) * (i + 1) / n - 0.05
        room.box(p, q, WALK + 0.58, WALK + back - 0.1, 0.07, 0.085, OXBLOOD, bevel=0.012)
        room.box(p, q, WALK + 0.1, WALK + 0.36, 0.5, 0.512, OXBLOOD, bevel=0.01)
    room.box(a0, a1, WALK + 0.47, WALK + 0.53, 0.1, 0.5, "rug_red", bevel=0.025, detail=False)
    for a in (a0, a1):
        room.box(a - 0.03, a + 0.03, WALK, WALK + 0.78, 0.02, 0.5, WOOD, bevel=0.015, detail=False)


def table(x, z, r=0.4, y=WALK):
    """A cast-iron pub table: three legs, a ring, a round top."""
    lathe(x, z, [(0.0, y + 0.745), (r - 0.012, y + 0.745), (r, y + 0.735), (r, y + 0.715), (r - 0.02, y + 0.705), (0.0, y + 0.705)],
          "timber_weathered", sides=20)
    for k in range(3):
        a = 2 * PI * k / 3 + x
        at = lambda d, h, a=a: (x + d * math.cos(a), y + h, z + d * math.sin(a))  # noqa: E731
        tube([at(0.30, 0.0), at(0.27, 0.05), at(0.17, 0.3), at(0.15, 0.5), at(0.26, 0.7)], 0.019, "paint_black", sides=7)
        tube([at(0.33, 0.012), at(0.27, 0.012)], 0.03, "paint_black", sides=7)
    lathe(x, z, [(0.155, y + 0.4), (0.175, y + 0.41), (0.155, y + 0.42)], "paint_black", sides=12)
    lathe(x, z, [(0.0, y + 0.22), (0.12, y + 0.22), (0.12, y + 0.235), (0.0, y + 0.235)], "paint_black", sides=12)
    blocker(x - r + 0.04, x + r - 0.04, y, y + 0.74, z - r + 0.04, z + r - 0.04, surface="wood")


def seat(x, z, h=0.47):
    """The collision of a chair or a stool dressed here."""
    blocker(x - 0.19, x + 0.19, WALK, WALK + h, z - 0.19, z + 0.19, surface="wood")


def piano(room, a0, a1):
    """The upright: lid down, a candle sconce lost, its top rings-marked."""
    y = WALK
    room.solid(a0, a1, y, y + 1.22, 0.04, 0.36, WOOD, "wood", bevel=0.012)
    room.box(a0 - 0.03, a1 + 0.03, y + 1.22, y + 1.26, 0.02, 0.4, WOOD, bevel=0.012, detail=False)
    room.solid(a0, a1, y + 0.58, y + 0.7, 0.36, 0.64, WOOD, "wood", bevel=0.012)
    room.box(a0 + 0.09, a1 - 0.09, y + 0.7, y + 0.722, 0.42, 0.62, "paint_cream", detail=False)
    n = 40
    for i in range(n):
        if i % 7 in (0, 1, 3, 4, 5):
            a = a0 + 0.09 + (a1 - a0 - 0.18) * (i + 0.95) / n
            room.box(a - 0.007, a + 0.007, y + 0.722, y + 0.734, 0.42, 0.53, "paint_black")
    for a in (a0 + 0.07, a1 - 0.07):
        room.box(a - 0.05, a + 0.05, y, y + 0.58, 0.36, 0.6, WOOD, bevel=0.012, detail=False)
    m = (a0 + a1) / 2
    for b in ((a0 + 0.1, m - 0.24), (m - 0.2, m + 0.2), (m + 0.24, a1 - 0.1)):
        room.box(b[0], b[1], y + 0.8, y + 1.14, 0.36, 0.374, OXBLOOD, bevel=0.012)
    room.box(a0 + 0.12, a1 - 0.12, y + 0.14, y + 0.52, 0.36, 0.372, WOOD, bevel=0.012)
    for s in (-0.09, 0.09):
        room.tube([(m + s, y + 0.05, 0.36), (m + s, y + 0.04, 0.46)], 0.016, "paint_yellow", sides=7)
    room.tube([(m - 0.52, y + 1.02, 0.37), (m - 0.52, y + 0.98, 0.45), (m - 0.52, y + 1.05, 0.5)], 0.01, "paint_yellow", sides=6)


def dartboard(room, a, y=1.88):
    """Round, in its scarred surround, with the slate beside it."""
    ring = lambda r, look, d: room.tube([(a, y, d), (a, y, d + 0.012)], r, look, sides=24)  # noqa: E731
    room.box(a - 0.42, a + 0.42, y - 0.42, y + 0.42, 0.0, 0.03, "timber_painted_green", bevel=0.012, detail=False)
    for r, look, d in ((0.225, "paint_black", 0.03), (0.172, "paint_cream", 0.034), (0.163, "paint_black", 0.036),
                       (0.108, "paint_red", 0.038), (0.099, "paint_cream", 0.040), (0.018, "paint_red", 0.043)):
        ring(r, look, d)
    for k in range(10):
        t = PI * (k + 0.5) / 10
        c, s = math.cos(t), math.sin(t)
        room.tube([(a - 0.17 * c, y - 0.17 * s, 0.053), (a + 0.17 * c, y + 0.17 * s, 0.053)], 0.0022, "steel_galv", sides=4)
    room.box(a + 0.55, a + 0.95, y - 0.35, y + 0.3, 0.0, 0.022, WOOD, bevel=0.008, detail=False)
    room.box(a + 0.58, a + 0.92, y - 0.32, y + 0.27, 0.022, 0.026, "paint_black")
    for k, line in enumerate(("HOME  AWAY", "301   301", "240   180", "141   160", "  90   101")):
        room.text(line, a + 0.75, y + 0.18 - k * 0.1, 0.027, 0.05, "paint_cream", depth=0.001)


def counter_dressings():
    """Over the bar: a glass rack on turned posts. On it: a slop tray and mats."""
    y = WALK + 1.1
    for x in (1.62, 6.38):
        tube([(x, y, 18.32), (x, y + 1.02, 18.32)], 0.032, WOOD, sides=9)
        lathe(x, 18.32, [(0.05, y), (0.05, y + 0.05), (0.034, y + 0.09), (0.045, y + 0.5), (0.034, y + 0.55)], WOOD, sides=10)
    deco(1.5, 6.5, y + 1.02, y + 1.07, 18.08, 18.56, WOOD, bevel=0.012)
    deco(1.5, 6.5, y + 1.07, y + 1.2, 18.52, 18.56, WOOD, bevel=0.01)
    deco(1.5, 6.5, y + 1.07, y + 1.2, 18.08, 18.12, WOOD, bevel=0.01)
    for i in range(17):
        if i in (4, 9, 10):
            continue
        x = 1.95 + i * 0.255
        lathe(x, 18.3, [(0.032, y + 1.02), (0.032, y + 1.012), (0.005, y + 1.005), (0.005, y + 0.95), (0.03, y + 0.93), (0.036, y + 0.86)],
              "glass_clear", sides=8)
    deco(3.2, 4.05, y, y + 0.012, 17.98, 18.2, "steel_galv")
    for x, z, t in ((2.2, 18.0, 0.2), (2.9, 17.95, -0.3), (4.7, 18.02, 0.1), (5.35, 17.94, 0.5)):
        lathe(x, z, [(0.0, y + 0.004), (0.05, y + 0.004), (0.05, y)], ("paint_red", "paint_navy", "paint_cream")[int(x * 7) % 3], sides=8, turn=t)


def grate():
    """The hearth: a basket of ash and half-burnt logs, irons, a fender."""
    z = 10.0 + T + 0.36
    deco(7.7, 8.5, WALK + 0.03, WALK + 0.1, z, z + 0.3, "crater_soil")
    for x in (7.72, 8.1, 8.48):
        tube([(x, WALK, z + 0.33), (x, WALK + 0.34, z + 0.33)], 0.013, "paint_black", sides=6)
    for y in (0.14, 0.24, 0.32):
        tube([(7.72, WALK + y, z + 0.33), (8.48, WALK + y, z + 0.33)], 0.009, "paint_black", sides=6)
    for a, b, r in (((7.8, 0.14, 0.08), (8.4, 0.17, 0.2), 0.06), ((7.86, 0.24, 0.24), (8.36, 0.22, 0.06), 0.05), ((8.0, 0.32, 0.1), (8.3, 0.3, 0.26), 0.042)):
        tube([(a[0], WALK + a[1], z + a[2]), (b[0], WALK + b[1], z + b[2])], r, "timber_tarred", sides=8)
    tube([(7.25, WALK + 0.1, z + 0.12), (7.25, WALK + 0.1, z + 0.6), (8.95, WALK + 0.1, z + 0.6), (8.95, WALK + 0.1, z + 0.12)], 0.016, "paint_yellow", sides=8)
    # A basket of split logs beside it.
    for k in range(9):
        i, j = k % 3, k // 3
        tube([(6.62 + i * 0.13, WALK + 0.09 + j * 0.115, z - 0.2), (6.64 + i * 0.13, WALK + 0.09 + j * 0.115, z + 0.2)], 0.06, "timber_weathered", sides=7)
    blocker(6.5, 7.0, WALK, WALK + 0.45, z - 0.3, z + 0.25, surface="wood")


def bar_room(b):
    n, s, e, w = (b.room[k] for k in "NSEW")
    west, south, east, north = -0.4, 23.65, 9.65, 10.35
    dado(n, west, 1.0, WALK, OXBLOOD, rail=WOOD, picture=2.72)
    dado(n, 1.0, 4.0, WALK, OXBLOOD, h=0.7, rail=WOOD)
    dado(n, 4.0, 7.0, WALK, OXBLOOD, rail=WOOD, picture=2.72)
    dado(n, 9.2, east, WALK, OXBLOOD, rail=WOOD)
    dado(s, west, east, WALK, OXBLOOD, cuts=[(0.5, 5.0), (5.4, 7.4)], rail=WOOD, picture=2.72)
    dado(e, north, south, WALK, OXBLOOD, h=0.96, cuts=[(12.9, 14.9)], rail=WOOD, picture=2.72)
    dado(w, north, south, WALK, OXBLOOD, cuts=[(13.3, 16.7)], rail=WOOD, picture=2.82)
    shutters(s, 7.75, 9.3, WALK + 0.95, 2.6, OXBLOOD)
    settle(e, 20.0, 23.3)
    settle(n, 4.45, 6.35)
    for x, z in ((8.45, 21.6), (5.4, 11.5), (2.3, 11.75), (8.6, 17.4)):
        table(x, z)
    for x, z in ((1.55, 11.75), (3.05, 11.9), (7.72, 21.5), (8.3, 16.65), (8.55, 18.15), (5.5, 12.3)):
        seat(x, z)
    for x in (2.0, 3.0, 4.9, 5.9):
        seat(x, 17.42, 0.62)
    piano(w, 10.75, 12.25)
    seat(0.72, 11.5)
    dartboard(w, 20.6)
    picture(w, 17.4, 18.5, 1.62, 2.3, "ship", seed=4, frame=WOOD)
    picture(e, 15.3, 16.5, 1.55, 2.25, "ship", seed=11, frame=WOOD)
    picture(n, 4.75, 5.95, 1.7, 2.4, "chart", seed=6, frame=WOOD)
    pegs(e, 11.0, 12.6, 1.95, 6, look=WOOD)
    carpet(6.55, 9.4, 11.35, 13.0, WALK, (0.16, 0.028, 0.022), (0.03, 0.035, 0.05), seed=3)
    counter_dressings()
    grate()
    for x, z, drop, energy in ((2.6, 18.2, 0.6, 1.5), (5.3, 18.2, 0.6, 1.5), (4.6, 12.3, 0.8, 1.35), (8.3, 21.0, 0.85, 1.3)):
        pendant(x, z, CEILING, drop=drop, energy=energy, shade="paint_green")


# --- The chandlery ----------------------------------------------------------------------
def rack(room, a0, a1, bays, levels, d=0.45, top=2.35, seed=0):
    """Deal shelving to the ceiling, each bay braced; the goods are dressed."""
    room.solid(a0, a1, WALK, WALK + top, 0.0, d, None, "wood")
    for i in range(bays + 1):
        a = a0 + (a1 - a0) * i / bays
        for t in (0.03, d - 0.03):
            room.box(a - 0.03, a + 0.03, WALK, WALK + top, t - 0.03, t + 0.03, "timber_weathered", bevel=0.006, detail=False)
    for j in range(levels):
        y = WALK + 0.12 + (top - 0.17) * j / (levels - 1)
        sag = 0.012 * math.sin(seed + j * 2.1)
        for k in range(3):
            t = 0.02 + (d - 0.02) * k / 3
            room.box(a0 - 0.02, a1 + 0.02, y + sag, y + 0.028 + sag, t, t + (d - 0.04) / 3 - 0.008, "timber_weathered", detail=False)


def reels(room, a0, a1):
    """Warp and wire on spindles between two trestles: pull off what you need."""
    y = WALK
    room.solid(a0, a1, y, y + 1.95, 0.05, 0.75, None, "wood")
    for a in (a0 + 0.05, a1 - 0.05):
        for t in (0.12, 0.7):
            room.box(a - 0.04, a + 0.04, y, y + 1.62, t - 0.04, t + 0.04, "timber_weathered", bevel=0.008, detail=False)
        for h in (0.42, 1.18):
            room.box(a - 0.03, a + 0.03, y + h - 0.05, y + h + 0.05, 0.08, 0.74, "timber_weathered", bevel=0.008, detail=False)
    looks = ("rope_tan", "fabric_blue", "steel_galv", "rope_tan", "rust_heavy")
    for j, (h, cuts) in enumerate(((0.42, (0.0, 0.42, 0.72, 1.0)), (1.18, (0.0, 0.3, 0.55, 1.0)))):
        room.tube([(a0, y + h, 0.41), (a1, y + h, 0.41)], 0.022, "steel_galv", sides=8)
        for i, (u0, u1) in enumerate(zip(cuts, cuts[1:])):
            p, q = a0 + 0.12 + (a1 - a0 - 0.24) * u0 + 0.015, a0 + 0.12 + (a1 - a0 - 0.24) * u1 - 0.015
            r = (0.3, 0.25, 0.2, 0.28, 0.23)[(i + j * 2) % 5]
            for a in (p, q - 0.024):
                room.tube([(a, y + h, 0.41), (a + 0.024, y + h, 0.41)], 0.33, "timber_weathered", sides=20)
            turns = max(3, round((q - p - 0.05) / 0.045))
            for k in range(turns):  # the coils, a ring a turn
                a = p + 0.045 + (q - p - 0.09) * (k + 0.5) / turns
                room.tube([(a - 0.02, y + h, 0.41), (a + 0.02, y + h, 0.41)], r - 0.008 * (k % 2), looks[(i + j * 3) % 5], sides=16)


def stand(x0, x1, z0, z1):
    """The display in the middle of the shop: two steps of planks on barrels."""
    blocker(x0, x1, WALK, WALK + 0.86, z0, z1, surface="wood")
    for y, inset in ((0.46, 0.0), (0.84, 0.28)):
        k = 5 if inset == 0.0 else 3
        for i in range(k):
            a = z0 + inset + (z1 - z0 - 2 * inset) * i / k
            deco(x0, x1, WALK + y, WALK + y + 0.032, a + 0.004, a + (z1 - z0 - 2 * inset) / k - 0.004, "timber_weathered", bevel=0.005)
    for x in (x0 + 0.1, (x0 + x1) / 2, x1 - 0.1):
        for z in (z0 + 0.06, z1 - 0.06):
            deco(x - 0.04, x + 0.04, WALK, WALK + 0.46, z - 0.04, z + 0.04, "timber_weathered", bevel=0.006)
        for z in (z0 + 0.34, z1 - 0.34):
            deco(x - 0.035, x + 0.035, WALK + 0.49, WALK + 0.84, z - 0.035, z + 0.035, "timber_weathered", bevel=0.006)
        deco(x - 0.03, x + 0.03, WALK + 0.3, WALK + 0.38, z0 + 0.06, z1 - 0.06, "timber_weathered", bevel=0.006)


def shop_counter(x0, x1, z0, z1):
    """Marlow's counter: a thick worn top over drawers of shackles and nails."""
    blocker(x0, x1, WALK, WALK + 0.98, z0, z1, surface="wood")
    deco(x0 + 0.03, x1 - 0.03, WALK + 0.08, WALK + 0.92, z0 + 0.05, z1 - 0.04, "timber_painted_navy")
    deco(x0 + 0.05, x1 - 0.05, WALK, WALK + 0.08, z0 + 0.08, z1 - 0.07, WOOD)
    deco(x0 - 0.04, x1 + 0.04, WALK + 0.92, WALK + 0.98, z0 - 0.05, z1 + 0.03, "timber_weathered", bevel=0.015)
    front = Face("x", z0 + 0.05, -1)
    drawers(front, x0 + 0.08, x1 - 0.08, WALK + 0.12, WALK + 0.88, 0.0, 7, 4, look="timber_painted_navy")
    # A brass yard measure let into the edge, and the string's iron on its spindle.
    deco(x0 + 0.6, x0 + 1.52, WALK + 0.9801, WALK + 0.983, z0 + 0.0, z0 + 0.03, "paint_yellow")
    lathe(x1 - 0.5, z0 + 0.35, [(0.075, WALK + 0.98), (0.075, WALK + 1.0), (0.015, WALK + 1.01), (0.015, WALK + 1.17), (0.0, WALK + 1.18)], "paint_black", sides=12)
    lathe(x1 - 0.5, z0 + 0.35, [(0.03, WALK + 1.02), (0.06, WALK + 1.05), (0.06, WALK + 1.1), (0.03, WALK + 1.13)], "rope_tan", sides=12)


def fallen_ceiling():
    """Under the hole the shell made upstairs: the ceiling down in the corner,
    its laths hanging, its plaster and the wall's bricks in a heap."""
    deco(-3.5, -1.12, CEILING - 0.012, CEILING - 0.004, 21.15, 23.62, "timber_tarred", faces=("y-",))
    for i in range(16):
        x = -3.45 + i * 0.15
        a = 21.2 + 0.35 * abs(math.sin(i * 1.7))
        b = 23.6 - 0.9 * abs(math.sin(i * 2.9 + 1))
        if i % 5 == 3:  # broken, hanging by its nail
            tube([(x, CEILING - 0.02, a), (x + 0.05, CEILING - 0.75, a + 0.35)], 0.011, "timber_weathered", sides=4)
            continue
        deco(x, x + 0.035, CEILING - 0.026, CEILING - 0.014, a, b, "timber_weathered", detail=True)
    rubble(-2.2, 22.65, 1.0, 0.42, seed=21, base=WALK, dust="crater_rubble")


def shop(b):
    n, s, e, w = (b.room[k] for k in "NSEW")
    for room, a0, a1, cuts in ((n, -9.65, -1.1, [(-3.9, -1.9)]), (s, -9.65, -1.1, []), (w, 10.35, 23.65, [(14.9, 16.9)]), (e, 10.35, 23.65, [(13.4, 16.6)])):
        for c0, c1 in _clear(a0, a1, cuts):
            room.box(c0, c1, WALK, WALK + 0.16, 0.0, 0.025, "timber_painted_navy", bevel=0.006, detail=False)
    shop_counter(-8.3, -4.5, 19.5, 20.2)
    # Behind it, the wall of pigeonholes over a run of deep drawers.
    s.solid(-9.3, -4.6, WALK, WALK + 0.86, 0.02, 0.45, "timber_painted_navy", "wood")
    drawers(s, -9.25, -4.65, WALK + 0.06, WALK + 0.82, 0.45, 9, 3, look="timber_painted_navy")
    s.box(-9.34, -4.56, WALK + 0.86, WALK + 0.9, 0.0, 0.5, "timber_weathered", bevel=0.01, detail=False)
    pigeonholes(s, -9.25, -4.65, WALK + 1.05, WALK + 2.5, 12, 5, d=0.3, seed=9, look="timber_painted_navy")
    rack(e, 17.3, 20.6, 3, 5, seed=2)
    reels(w, 11.1, 13.7)
    stand(-7.4, -4.9, 12.2, 13.2)
    pegs(n, -8.9, -4.6, 2.05, 9, look="timber_painted_navy")
    pegs(w, 17.4, 19.2, 2.0, 5, look="timber_painted_navy")
    fallen_ceiling()
    for x, z, drop, energy in ((-6.4, 18.6, 0.7, 1.6), (-3.2, 13.0, 0.7, 1.4), (-8.0, 14.4, 0.7, 1.4)):
        pendant(x, z, CEILING, drop=drop, energy=energy, shade="paint_navy")


def _clear(a0, a1, cuts):
    from .harbour_office import spans_of
    return spans_of(a0, a1, cuts)


def build(pub, chandler):
    bar_room(pub)
    shop(chandler)
