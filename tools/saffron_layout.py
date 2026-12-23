"""Saffron's layout: one description of the map that every generator reads.

- `tools/build_saffron_city.py` (Blender) turns `PARTS` and `PLACED` into the
  map's merged meshes (godot/assets/maps/saffron/city.gltf).
- `tools/build_saffron.py` writes godot/scenes/saffron.tscn: the collision in
  `COLLIDERS`, props, decals, effects, baked lights, and markers.
  `tools/saffron_checks.py` checks the layout (also in CI).

Saffron is a border market town on a dry riverbed, late in the afternoon, an
hour after it was evacuated. The plan is tools/map_blockout/saffron_2026_12.py
(see docs/map-design.md): 84 x 74 m, drawn for each side on its own, so
nothing here is mirrored: balance comes from walking times and sightlines.

- The souk, north: close range. Stalls under canvas in three streets that jog
  round the spice store.
- The caravanserai, middle: a courtyard round a well house, a gallery on its
  west and east sides, and six ways in.
- The river road, south: long range past wrecks on tarmac, over the crossing
  above the riverbed.

Blue comes in through the bus depot (west) and holds the hotel; Red comes in
through the school yard (east) and holds the police post. Both have two
storeys, a balcony over their main street, a stair, and a climb up from it.

x runs west (-) to east (+), z north (-) to south (+), y up. The shell is
here; what fills it is tools/saffron_dressing.py. No dependencies, so
Blender's Python can import it. Call `build()` once before reading the lists.
"""

from __future__ import annotations

import math

import saffron_facades as F
import saffron_masonry as S
from saffron_facades import Building
from saffron_masonry import door, slab, steps, wall, window
from slamcity_layout import (  # noqa: F401  (the generators read these lists from here)
    COLLIDERS, DECALS, EFFECTS, LIGHTS, PARTS, PLACED, PROPS, SIGHT, clip, deco, place, solid)

PI = math.pi
STREET, WALK, UPPER = S.STREET, S.WALK, 3.8
EYE = 1.6
T = S.THICK
BOUNDS = (-42.0, 42.0, -37.0, 37.0)
MOVE_CLIPS = S.CLIPS

# --- The plan ---------------------------------------------------------------------
DEPOT = (-41.0, -32.0, -6.0, 12.0)  # Blue's spawn
SCHOOL = (32.0, 41.0, -12.0, 6.0)  # Red's
HOTEL = (-35.0, -20.0, -28.0, -4.0)
POLICE = (20.0, 35.0, 4.0, 25.0)
COURT = (-11.0, 11.0, -12.0, 11.0)  # the caravanserai
TAILORS = (-12.5, 13.0, -21.0, -12.0)
SPICE = (-13.0, 10.0, -36.0, -28.0)
CINEMA = (17.0, 35.0, -28.0, -15.0)
FOYER = (20.0, 35.0, -15.0, -4.0)
GARAGE = (-32.0, -20.0, 4.0, 14.0)
STORE = (-32.0, -17.0, 14.0, 23.5)
TEA = (-12.0, 2.0, 16.0, 29.0)
BAKERY = (2.0, 15.0, 16.0, 25.0)
# Open ground: (name, rectangle, ground look, surface).
STREETS = {
    "depot": (DEPOT, "tarmac_dusty", "concrete"),
    "hotel lane": ((-41, -35, -28, -6), "dust_ground", "dirt"),
    "upper souk": ((-41, -13, -35, -28), "flags", "concrete"),
    "souk": ((-20, 13, -28, -21), "flags", "concrete"),
    "lower souk": ((10, 41, -35.5, -28), "flags", "concrete"),
    "school lane": ((35, 41, -28, -12), "dust_ground", "dirt"),
    "depot street": ((-32, -20, -4, 4), "tarmac_dusty", "concrete"),
    "square": ((-20, -11, -14, 13), "flags", "concrete"),
    "dyers alley": ((-16.5, -12.5, -22, -14), "flags_dark", "concrete"),
    "cinema street": ((11, 20, -15, 14), "tarmac_dusty", "concrete"),
    "school street": ((20, 32, -4, 4), "tarmac_dusty", "concrete"),
    "cinema alley": ((13, 17, -22, -14), "flags_dark", "concrete"),
    "school yard": (SCHOOL, "dust_ground", "dirt"),
    "depot ramp": ((-41, -35, 12, 26), "dust_ground", "dirt"),
    "river road west": ((-41, -11, 23.5, 30.5), "tarmac_dusty", "concrete"),
    "crossing": ((-16, 14, 29, 36), "tarmac_dusty", "concrete"),
    "river road east": ((9, 41, 25, 32), "tarmac_dusty", "concrete"),
    "school ramp": ((35, 41, 6, 25), "dust_ground", "dirt"),
    "potters lane": ((-20, 20, 11, 16), "dust_ground", "dirt"),
    "west cut": ((-17, -12, 13, 24), "dust_ground", "dirt"),
    "east cut": ((15, 20, 14, 26), "dust_ground", "dirt"),
    "bakery yard": ((2, 15, 25, 29.2), "dust_ground", "dirt"),
}

# Cover: name -> (rectangle, height, surface). The dressing puts something in
# every one of them; the greybox draws a block. Nothing between 1.35 and 1.62 m
# high: that hides a chest and shows only eyes (a head-glitch).
COVER: dict[str, tuple] = {}


def cover(name, x0, x1, z0, z1, h, surface="wood", y=STREET, solid=True):
    """`solid` False: the dressing brings the collision (a market stand has a
    wall down its middle and counters, not a block)."""
    COVER[name] = ((x0, x1, z0, z1), h, surface, y)
    if solid:
        clip(x0, x1, y, y + h, z0, z1, surface)


# --- Ground ------------------------------------------------------------------------
def ground():
    xs = sorted({v for r, *_ in STREETS.values() for v in r[:2]})
    zs = sorted({v for r, *_ in STREETS.values() for v in r[2:]})
    cells: dict[tuple, list] = {}
    for x0, x1 in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            x, z = (x0 + x1) / 2, (z0 + z1) / 2
            found = None
            for r, look, surface in STREETS.values():
                if r[0] < x < r[1] and r[2] < z < r[3]:
                    found = found or (look, surface)
            if found:
                cells.setdefault(found, []).append((x0, x1, z0, z1))
    for (look, surface), rects in cells.items():
        for r in _merge(rects):
            if look == "dust_ground":
                S.sheet_floor(*r, STREET, look, seed=17, step=2.0)
            else:
                S.sheet_floor(*r, STREET, look, seed=17, step=0.8, shade=blown(look))
            clip(r[0], r[1], STREET - 0.6, STREET, r[2], r[3], surface, sight=False)


def blown(look):
    """How much sand lies at a point of a paved street, 0 to 1: banked against
    walls and whatever stands in the road, drifting in from the dirt lanes,
    in streaks along the wind, and thin where wheels run."""
    solid_ = [(b.x0, b.x1, b.z0, b.z1) for b in F.BUILDINGS] + [r for r, _h, _s, y in COVER.values() if y < 0.1]
    dirt = [r for r, lk, _s in STREETS.values() if lk == "dust_ground"]
    road = look.startswith("tarmac")

    def away(p, rects, reach):
        d = reach
        for x0, x1, z0, z1 in rects:
            d = min(d, math.hypot(max(x0 - p[0], 0.0, p[0] - x1), max(z0 - p[2], 0.0, p[2] - z1)))
        return d

    def shade(p):
        near = math.exp(-away(p, solid_, 3.0) / 0.55)
        edge = math.exp(-away(p, dirt, 4.0) / 0.9)
        # Streaks lie along the south-west wind.
        u, v = p[0] * 0.62 + p[2] * 0.78, p[0] * 0.78 - p[2] * 0.62
        streak = S.noise(u * 0.16 + 3, v * 0.55, 71)
        s = (0.10 if road else 0.14) + 0.55 * max(0.0, streak - 0.55) * 2.0 + 0.5 * near * (0.5 + S.noise(p[0] * 0.7, p[2] * 0.7, 73)) + 0.75 * edge
        return s
    return shade


def _merge(rects):
    """Fewer, larger rectangles covering the same cells: runs along x, then z."""
    rows = {}
    for x0, x1, z0, z1 in sorted(rects, key=lambda r: (r[2], r[0])):
        row = rows.setdefault((z0, z1), [])
        if row and abs(row[-1][1] - x0) < 1e-6:
            row[-1][1] = x1
        else:
            row.append([x0, x1])
    out = []
    for (z0, z1), row in sorted(rows.items()):
        for x0, x1 in row:
            for r in out:
                if r[0] == x0 and r[1] == x1 and abs(r[3] - z0) < 1e-6:
                    r[3] = z1
                    break
            else:
                out.append([x0, x1, z0, z1])
    return [tuple(r) for r in out]


# --- Buildings -----------------------------------------------------------------------
def sill(axis, h, face, out, y=WALK, look="stone_worn", thick=T):
    """The worn stone step in a doorway through an outside wall."""
    t0, t1 = sorted((face + out * 0.06, face - out * thick))
    if axis == "x":
        solid(h.a0, h.a1, STREET - 0.2, y, t0, t1, look, bevel=0.03, sight=False)
    else:
        solid(t0, t1, STREET - 0.2, y, h.a0, h.a1, look, bevel=0.03, sight=False)


STONES = {"plain": None, "pale": None, "mixed": "stone", "ablaq": "stone_rose"}


def dress_openings(b, trims=True):
    """Stone round every real opening, and a step in every ground-floor door."""
    for side, holes in b.open.items():
        axis, out = F.SIDES[side]
        for h in holes:
            if h.y0 < 0.05 and "court" not in h.tag:
                sill(axis, h, b.face(side), out)
            if trims and "bare" not in h.tag:
                look = b.trim
                if h.y0 > 0.3 and not h.arch:
                    F.surround(b.walls[side], h, look)
                else:
                    S.arch_trim(axis, h, b.face(side), out, look, 0.26 if h.a1 - h.a0 > 1.6 else 0.2, 0.05, pair=STONES[b.stones])


def partition(axis, a0, a1, face, y0, y1, holes=(), look="pl_chalk", thick=0.3, seed=0, out=1):
    """An inside wall: plaster on both faces."""
    return wall(axis, a0, a1, y0, y1, face, out, look, thick, [h for h in holes], back=True, damage=0.18, seed=seed,
                rough=0.0, caps=(False, False), top=False, indoor=True)


def ceiling(x0, x1, z0, z1, y, roof_y, look="pl_chalk", beams="z", step=1.15, beam="tb_dark_h", seed=0, holes=()):
    """The underside of a flat roof: plaster between timber joists."""
    S.sheet_floor(x0, x1, z0, z1, y, look, holes, up=-1, seed=seed, step=2.6)
    clip(x0, x1, y, roof_y, z0, z1)
    joists(x0, x1, z0, z1, y, beams, step, beam, holes)


def joists(x0, x1, z0, z1, y, beams="z", step=1.15, beam="tb_dark_h", holes=(), size=(0.13, 0.17)):
    lo, hi = (x0, x1) if beams == "z" else (z0, z1)
    n = max(1, round((hi - lo) / step))
    for k in range(n):
        c = lo + (hi - lo) * (k + 0.5) / n
        w = size[0] / 2
        spans = [(z0, z1) if beams == "z" else (x0, x1)]
        for h in holes:
            a0, a1, b0, b1 = h if beams == "z" else (h[2], h[3], h[0], h[1])
            if a0 - w < c < a1 + w:
                import slamcity_layout as K
                spans = K._subtract(spans, b0 - 0.02, b1 + 0.02)
        for s0, s1 in spans:
            if s1 - s0 < 0.2:
                continue
            if beams == "z":
                deco(c - w, c + w, y - size[1], y + 0.01, s0, s1, beam, faces=("x-", "x+", "y-"), bevel=0.0)
            else:
                deco(s0, s1, y - size[1], y + 0.01, c - w, c + w, beam, faces=("z-", "z+", "y-"), bevel=0.0)


def balcony(side_z, out, x0, x1, gap, depth=1.3, y=UPPER, look="tb_dark"):
    """A timber balcony on stone brackets over a street, its rail open for
    `gap` (x0, x1) where you climb on from the roof beside it."""
    z0, z1 = sorted((side_z, side_z + out * depth))
    solid(x0, x1, y - 0.2, y, z0, z1, None, "wood")
    S.sheet_floor(x0, x1, z0, z1, y, "tb_grey_h", seed=3, sand=0.2, step=2.0)
    S.sheet_floor(x0, x1, z0, z1, y - 0.2, "tb_dark_h", up=-1, step=2.0)
    joists(x0, x1, z0, z1, y - 0.2, "z", 0.55, "tb_dark_h", size=(0.09, 0.12))
    e0, e1 = sorted((side_z + out * depth, side_z + out * (depth + 0.05)))
    deco(x0 - 0.05, x1 + 0.05, y - 0.26, y + 0.03, e0, e1, look + "_h", bevel=0.012)
    for a, b in ((x0 - 0.05, x0), (x1, x1 + 0.05)):
        deco(a, b, y - 0.26, y + 0.03, z0, z1, look + "_h", bevel=0.012)
    n = max(2, round((x1 - x0) / 1.9))
    for k in range(n + 1):
        x = x0 + 0.12 + (x1 - x0 - 0.24) * k / n
        for i, (d, dy) in enumerate(((0.95, 0.0), (0.66, 0.2), (0.34, 0.42))):  # stepped corbels
            a, b = sorted((side_z - out * 0.05, side_z + out * depth * d))
            deco(x - 0.09, x + 0.09, y - 0.26 - dy - 0.2, y - 0.26 - dy, a, b, "stone_pale", bevel=0.02)
    e = side_z + out * (depth - 0.06)
    runs = [[(x0 + 0.06, y, e), (gap[0], y, e)], [(gap[1], y, e), (x1 - 0.06, y, e)]]
    ends = [(x0 + 0.06, gap[0] > x0 + 0.1), (x1 - 0.06, gap[1] < x1 - 0.1)]
    for (a, b) in runs:
        if abs(b[0] - a[0]) > 0.15:
            S.iron_rail([a, b], collide=True)
    for x, want in ends:
        if want:
            S.iron_rail([(x, y, side_z), (x, y, e)], collide=True)


def hotel():
    x0, x1, z0, z1 = HOTEL
    up = UPPER
    b = Building(
        "hotel", *HOTEL, 8.3, "pl_rose", ceil=7.05, inner="pl_chalk", seed=11, wood="tb_turquoise", trim="stone_pale",
        dado="pl_terracotta", roof_y=7.4, bay=2.6, upper=("shutter", "ajar", "shutter"), ground=("grille", "shutter"),
        storeys=[up], shape="horseshoe_pointed", stones="ablaq", quoins="pale", vigas=False, crown="step", open={
            "N": [door(-29.2, -26.8, 2.7, 0.9), window(-27.9, -26.8, up + 0.95, up + 2.5, tag="up"),
                  window(-24.2, -22.9, up + 0.95, up + 2.5, tag="up")],
            "S": [door(-31.2, -28.8, 2.7, 0.9), window(-25.5, -22.4, 1.05, 2.5, tag="mantle"),
                  door(-28.6, -26.9, up + 2.5, 0.5, y0=up, tag="up"), door(-24.6, -22.9, up + 2.5, 0.5, y0=up, tag="up")],
            "W": [door(-24.2, -21.8, 2.7, 0.9), window(-20.4, -19.1, up + 0.95, up + 2.5, tag="up"),
                  window(-10.4, -9.1, up + 0.95, up + 2.5, tag="up")],
            "E": [door(-12.2, -9.8, 2.7, 0.9)]})
    a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
    hole = (c - 2.05, c, -25.0, -19.6)

    def inside():
        S.room_floor(a, c, d, e, "cement_tile", seed=11, sand=0.1)
        partition("x", a, c, -15.85, WALK, up - 0.25, [door(-28.5, -26, 2.7, 0.7, y0=WALK)], "pl_chalk", seed=12)
        slab(a, c, d, e, up, 0.25, "cement_tile_rose", "pl_chalk", [hole], seed=13, sand=0.1)
        joists(a, c, d, -16.15, up - 0.25, "x", 1.2, holes=[hole])
        joists(a, c, -15.85, e, up - 0.25, "x", 1.2)
        partition("x", a, c, -15.85, up, 7.05,
                  [door(-32.7, -31.0, up + 2.3, y0=up), door(-26.7, -24.9, up + 2.3, y0=up)], "pl_saffron", seed=14)
        ceiling(a, c, d, e, 7.05, 7.4, seed=15, beams="x")
        steps("z", c - 2.0, c, -18.0, -25.0, WALK, up, mass="pl_chalk")
        S.iron_rail([(c - 2.1, up, -25.0), (c - 2.1, up, -19.55), (c, up, -19.55)], collide=True)
    balcony(z1, 1, -29.4, -21.0, (-22.2, -21.0))
    return b, inside


def annex():
    Building("annex", -20, -16.5, -21, -14, 5.4, "pl_ochre", seed=23, wood="tb_blue", ground=("door", "grille", "vent"),
             upper=("vent",), bay=2.4, storeys=[], damage=0.5)


def tailors():
    x0, x1, z0, z1 = TAILORS
    b = Building(
        "tailors", x0, x1, z0, z1, 5.1, "pl_saffron", ceil=3.9, inner="pl_chalk", seed=31, wood="tb_deepblue",
        faces="NW", ground=("shop", "door", "shutter"), storeys=[], roof=False, bay=3.2, shape="pointed", stones="mixed", vigas=True,
        open={"N": [door(-6.2, -3.8, 2.8, 0.95), door(4.8, 7.2, 2.8, 0.95)],
              "W": [door(-18.2, -15.8, 2.7, 0.9)]})
    # The east end is cut back for cinema street: two short fronts and a step.
    east = Building("tailors east", 11.0, x1, z0, -14.0, 5.1, "pl_saffron", ceil=3.9, seed=33, wood="tb_deepblue",
                    faces="ES", ground=("shutter",), storeys=[], roof=False, bay=2.6,
                    open={"E": [door(-17.2, -14.8, 2.7, 0.9)]})

    def inside():
        a, c, d, e = -9.0, 9.0, z0 + T, -12.5
        S.sheet_floor(x0 + T, 11.0, z0 + T, z1, 4.25, "roof_earth", seed=31, sand=0.4)
        S.sheet_floor(11.0, x1 - T, z0 + T, -14.0 - T, 4.25, "roof_earth", seed=31, sand=0.4)
        S.room_floor(x0 + T, x1 - T, z0 + T, -14.5, "tb_grey_h", surface="wood", seed=31, sand=0.15)
        S.room_floor(x0 + T, 11.0, -14.5, e, "tb_grey_h", surface="wood", seed=31, sand=0.15)
        partition("z", d, e, a, WALK, 3.9, [door(-18.2, -15.8, 2.7, 0.9, y0=WALK)], seed=34)
        partition("z", d, e, c, WALK, 3.9, [door(-17.2, -14.8, 2.7, 0.9, y0=WALK)], seed=35, out=-1)
        ceiling(a, c, d, e, 3.9, 4.25, seed=36, beams="z")
        for x_0, x_1, zn, zs in ((x0 + T, a - 0.3, -18.0, -16.0), (c + 0.3, x1 - T, -17.2, -14.8)):
            # The covered ways in: masonry either side, a low vault over.
            clip(x_0, x_1, WALK, 4.25, d, zn - 0.25)
            clip(x_0, x_1, WALK, 4.25, zs + 0.25, e if x_0 < 0 else -14.5)
            wall("x", x_0, x_1, WALK, 3.0, zn - 0.25, 1, "pl_ochre", 0.2, caps=(False, False), top=False, collide=False, indoor=True, seed=37)
            wall("x", x_0, x_1, WALK, 3.0, zs + 0.25, -1, "pl_ochre", 0.2, caps=(False, False), top=False, collide=False, indoor=True, seed=38)
            ceiling(x_0, x_1, zn - 0.25, zs + 0.25, 3.0, 4.25, "pl_ochre", "x", 0.8, seed=39)
        clip(9.0, 11.0, WALK, 4.25, -14.5, e)
    return [b, east], inside


def clock_tower():
    """The town's clock, on the tailors' solid east end: seen from both spawns."""
    place("saf_clock_tower", 11.1, 1.4, -19.2, w=2.6, h=13.5, look="pl_sand", chunk="cn")
    # The town's one big dome roofs the merchants' hall: it sits on
    # the tailors' roof, north of the courtyard, on a plain square base.
    x, z, half = -1.4, -16.6, 2.75
    for axis, face, out in (("x", z + half, 1), ("x", z - half, -1), ("z", x + half, 1), ("z", x - half, -1)):
        c = x if axis == "x" else z
        ns = axis == "x"
        w = wall(axis, c - half + (0.0 if ns else 0.3), c + half - (0.0 if ns else 0.3), 4.2, 6.5, face, out, "pl_chalk", 0.3,
                 [F.raw(c, 1.0, 4.8, 1.2, "pointed")], seed=43, rough=0.0, damage=0.35, caps=(ns, ns), collide=False)
        F.stand(w, "saf_window", c, 4.8, w=1.0, h=1.2, kind="pointed", look="pl_chalk", state="none", grille="lattice", seed=44)
        S.band(axis, c - half, c + half, 6.32, 6.5, face, out, 0.08, "stone_pale", returns=(0.08 * ns, 0.08 * ns))
    S.sheet_floor(x - half, x + half, z - half, z + half, 6.5, "pl_chalk", seed=43, step=1.4)
    place("saf_tiled_dome", x, 6.48, z, rad=2.3, tall=2.9, drum=1.2, seed=5, chunk="cn")


def lining(axis, a0, a1, y0, y1, face, out, look, thick, bays, holes=(), seed=0, damage=0.25, dado=None):
    """A thin wall over a blank one, so doors, windows, and niches can stand in
    it: `bays` are (centre, floor, model or "niche", width, height, params)."""
    raw, stood = [], []
    for c, y, model, w, h, params in bays:
        kind = params.get("kind", "flat")
        if model == "niche":
            raw.append(S.blind(c - w / 2, c + w / 2, y, y + h, kind=kind, depth=thick - 0.03, back=params.get("back", "zellige")))
            stood.append(None)
        else:
            raw.append(F.raw(c, w, y, h, kind))
            stood.append((model, c, y, {"w": w, "h": h, "depth": thick, "look": look, **params}))
    w = wall(axis, a0, a1, y0, y1, face, out, look, thick, [*holes, *raw], seed=seed, rough=0.0, damage=damage,
             caps=(False, False), ends=(True, True))
    for hole, item in zip(raw, stood):
        if item:
            F.stand(w, item[0], item[1], item[2], **item[3])
        else:
            S.arch_trim(axis, hole, face, out, "stone_pale", 0.2, 0.035, pair="stone_rose", detail=True)
            if hole.y0 > y0 + 0.05:
                w.box(hole.a0 - 0.2, hole.a1 + 0.2, hole.y0 - 0.1, hole.y0, -0.06, 0.05, "stone_pale", sight=False, bevel=0.015)
    if dado:
        gaps = [(h.a0 - 0.22, h.a1 + 0.22) for h in w.holes if h.y0 < y0 + 1.1]
        S.band(axis, a0, a1, y0, y0 + 1.1, face, out, 0.012, dado, gaps, 0.004)
        S.band(axis, a0, a1, y0 + 1.1, y0 + 1.17, face, out, 0.03, "stone_pale", gaps, 0.01)
    return w


def portal(x, z, out, w, h):
    """The caravanserai's great gate, standing proud of its wall."""
    depth, half, inner = 0.8, 2.8, w / 2 + 0.55
    place("saf_gate_portal", x + out * depth, STREET, z, out * PI / 2, w=w, h=h, total_w=2 * half, total_h=7.25, depth=depth,
          wall=T, seed=int(x))
    for s in (-1, 1):
        a, b = sorted((z + s * inner, z + s * half))
        clip(min(x, x + out * depth), max(x, x + out * depth), STREET, 7.2, a, b)
    clip(min(x, x + out * depth), max(x, x + out * depth), h + 0.3, 7.2, z - inner, z + inner)


def court_linings():
    """What the courtyard's walls are made of: the merchants' doors under the
    galleries, windows over them, and tiled niches on the open sides."""
    up = UPPER
    arch = "horseshoe_pointed"

    def merchants(face, out, a0, a1, doors, windows, upper, holes, seed):
        lining("z", a0, a1, STREET, up - 0.3, face, out, "pl_ochre", 0.16,
               [(c, STREET, "saf_door", 1.2, 2.4, {"kind": arch, "style": ("studded", "plank", "panel")[k % 3], "stones": "ablaq",
                                                   "color": ("tb_turquoise", "tb_blue", "tb_walnut")[(k + seed) % 3], "seed": seed + k})
                for k, c in enumerate(doors)], holes[0], seed=seed, dado="pl_terracotta")
        lining("z", *upper, up, 6.95, face, out, "pl_saffron", 0.16,
               [(c, up, "saf_door", 1.1, 2.2, {"kind": "flat", "style": "panel", "surround": "timber",
                                               "color": ("tb_blue", "tb_turquoise")[k % 2], "seed": seed + 10 + k})
                for k, c in enumerate(windows[0])] +
               [(c, up + 0.95, "saf_window", 0.95, 1.3, {"kind": arch, "state": ("closed", "ajar")[k % 2], "color": "tb_turquoise",
                                                         "seed": seed + 20 + k}) for k, c in enumerate(windows[1])],
               holes[1], seed=seed + 1, dado="pl_blue")

    merchants(-10.34, 1, -11.5, 8.4, (-4.6, -1.6, 1.4, 7.2), ((-9.0, -3.4, 2.2), (-6.2, -0.6, 4.6)), (-11.5, 8.4),
              ([door(-9.5, -6.8, 3.4, kind=arch), door(2.8, 5.2, 2.8, kind=arch)],
               [window(6.6, 7.8, up + 1.0, up + 2.3, kind=arch)]), 501)
    merchants(10.34, -1, -9.3, 10.5, (-7.6, -1.6, 1.2, 9.6), ((-5.4, 0.6, 6.4), (-2.6, 3.4, 9.0)), (-9.3, 10.5),
              ([door(5.6, 8.3, 3.4, kind=arch), door(-5.7, -3.3, 2.8, kind=arch)],
               [window(-8.6, -7.4, up + 1.0, up + 2.3, kind=arch)]), 531)
    # North, beside the way through to the tailors; south, beside the gate.
    niche = {"kind": arch}
    lining("x", -6.9, 0.35, STREET, 7.2, -11.2, 1, "pl_ochre", 0.3,
           [(c, 0.55, "niche", 1.5, 2.5, niche) for c in (-5.6, -3.3, -1.0)] +
           [(c, up + 1.0, "saf_window", 1.0, 1.55, {"kind": arch, "stones": "ablaq", "color": "tb_walnut", "seed": 560 + k,
                                                    "state": ("closed", "open", "ajar")[k]}) for k, c in enumerate((-5.6, -3.3, -1.0))],
           seed=57)
    lining("x", 0.6, 6.9, STREET, 7.2, 10.2, -1, "pl_ochre", 0.3,
           [(c, 0.55, "niche", 1.5, 2.5, niche) for c in (2.0, 5.4)] +
           [(c, up + 1.0, "saf_window", 1.0, 1.55, {"kind": arch, "stones": "ablaq", "color": "tb_walnut", "seed": 570 + k,
                                                    "state": ("ajar", "closed")[k]}) for k, c in enumerate((2.0, 5.4))], seed=58)
    for a0, a1, z, out in ((-6.9, 0.35, -11.2, 1), (0.6, 6.9, 10.2, -1)):
        S.band("x", a0, a1, up - 0.16, up + 0.02, z, out, 0.1, "stone_pale", bevel=0.02)
        S.cornice("x", a0, a1, 6.9, z, out, "stone_pale")


def caravanserai():
    x0, x1, z0, z1 = COURT
    up = UPPER
    b = Building(
        "caravanserai", x0, x1, z0, z1, 7.7, "ashlar", ceil=7.7, inner="pl_ochre", seed=51, wood="tb_walnut", faces="WES",
        trim="stone_pale", ground=("grille", "vent", "none"), upper=("grille", "vent"), storeys=[up], roof=False, bay=2.9,
        damage=0.4, rough=0.14, shape="horseshoe_pointed", stones="ablaq", quoins="pale", vigas=False, under="fieldstone",
        surrounds=("stone",), open={
            "W": [door(-9.5, -6.8, 3.4, 1.5, tag="court gate bare"), door(2.8, 5.2, 2.8, 1.0, tag="court"),
                  window(6.6, 7.8, up + 1.0, up + 2.3, 0.45, tag="up")],
            "E": [door(5.6, 8.3, 3.4, 1.5, tag="court gate bare"), door(-5.7, -3.3, 2.8, 1.0, tag="court"),
                  window(-8.6, -7.4, up + 1.0, up + 2.3, 0.45, tag="up")],
            "S": [door(-3, 0, 3.4, 1.5, tag="court gate")]})

    def inside():
        # The wall shared with the tailors: a metre thick, one deep arch.
        gate = door(1.0, 3.6, 3.2, 1.2)
        north = wall("x", x0, x1, STREET, 7.7, -11.5, 1, "pl_ochre", 1.0, [gate], inner="pl_chalk", inner_span=(-9.0, 9.0),
                     inner_top=3.9, seed=52, damage=0.4, rough=0.14, back=True, caps=(False, False))
        north.gate = gate
        S.arch_trim("x", gate, -11.5, 1, "stone_pale", 0.26, 0.05, pair="stone_rose")
        sill("x", gate, -11.5, 1, thick=1.0)
        a, c, d, e = x0 + T, x1 - T, -11.5, z1 - T
        # Out to the outside faces, so the paving runs on through the gates.
        S.sheet_floor(x0, x1, d, z1, STREET, "flags_dark", seed=53, sand=0.3, step=2.0)
        clip(x0, x1, STREET - 0.6, STREET, d, z1, sight=False)

        for side in (-1, 1):
            inner = side * 7.0
            lo, hi = sorted((side * 10.5, inner))
            # The stair hole: west at the south end, east at the north end.
            hole = (lo + 1.3, hi, 8.5, e) if side < 0 else (lo, hi - 1.3, d, -9.4)
            slab(lo, hi, d, e, up, 0.3, "flags_dark", "pl_ochre", [hole], seed=54, sand=0.25)
            joists(lo, hi, d if side < 0 else -9.4, 8.5 if side < 0 else e, up - 0.3, "x", 0.9, "tb_dark_h")
            run = (d, 8.4) if side < 0 else (-9.3, e)
            n = 6
            w = (run[1] - run[0]) / n
            arches = [door(run[0] + w * k + 0.36, run[0] + w * (k + 1) - 0.36, 3.3, 1.3) for k in range(n)]
            arcade = wall("z", run[0], run[1], STREET, up, inner, -side, "ashlar", 0.45, arches, back=True, seed=55 + side,
                          damage=0.3, rough=0.0, caps=(False, False), ends=(True, True), top=False)
            arcade.arches = arches
            for h in arches:
                S.arch_trim("z", h, inner, -side, "stone_pale", 0.24, 0.035, pair="stone_rose")
            S.band("z", run[0], run[1], up - 0.16, up + 0.02, inner, -side, 0.1, "stone_pale", bevel=0.02)
            edge = inner + side * 0.12
            if side < 0:
                S.iron_rail([(edge, up, d), (edge, up, 8.5)], collide=True)
                S.iron_rail([(-9.2, up, 8.5), (edge, up, 8.5)], collide=True)
                steps("x", 8.6, e, -3.2, -9.2, STREET, up, mass="pl_ochre", rail=(-1,))
            else:
                S.iron_rail([(edge, up, -9.4), (edge, up, e)], collide=True)
                S.iron_rail([(edge, up, -9.4), (9.2, up, -9.4)], collide=True)
                steps("x", d, -9.5, 3.9, 9.2, STREET, up, mass="pl_ochre", rail=(1,))
            # A tiled lean-to over the gallery, on timber posts.
            for k in range(n + 1):
                z = min(max(run[0] + w * k, d + 0.1), e - 0.1)
                deco(edge - 0.08, edge + 0.08, up, 6.25, z - 0.08, z + 0.08, "tb_dark", bevel=0.02)
            gallery_roof(side, lo, hi, d, e)
        well_house()
        court_linings()
        portal(x0, -8.15, -1, 2.7, 3.4)
        portal(x1, 6.95, 1, 2.7, 3.4)
    return b, inside


def gallery_roof(side, lo, hi, z0, z1):
    wall_x, eave = (lo, hi + 0.55) if side < 0 else (hi, lo - 0.55)
    y0, y1 = 7.15, 6.2
    top = S.Sheet("roof_tile", None)
    under = S.Sheet("tb_bare", None)
    n = 9
    for k in range(n):
        a, b = z0 + (z1 - z0) * k / n, z0 + (z1 - z0) * (k + 1) / n
        top.face([(wall_x, y0, a), (eave, y1, a), (eave, y1, b), (wall_x, y0, b)], (0, 1, 0))
        under.face([(wall_x, y0 - 0.12, a), (eave, y1 - 0.12, a), (eave, y1 - 0.12, b), (wall_x, y0 - 0.12, b)], (0, -1, 0))
    top.face([(eave, y1, z0), (eave, y1 - 0.12, z0), (eave, y1 - 0.12, z1), (eave, y1, z1)], (-side, 0, 0), 1)
    top.emit()
    under.emit()
    pts = [(x, y, z) for z in (z0, z1) for x, y in ((wall_x, y0), (eave, y1), (eave, y1 - 0.12), (wall_x, y0 - 0.12))]
    COLLIDERS.append(("convex", "wood", pts))
    SIGHT.append((min(wall_x, eave), max(wall_x, eave), y1 - 0.12, y0, z0, z1))
    m = 14
    for k in range(m):  # rafters
        z = z0 + (z1 - z0) * (k + 0.5) / m
        PARTS.append({"kind": "hull", "look": "tb_dark_h", "points": [
            (x, y + dy, zz) for zz in (z - 0.05, z + 0.05) for x, y in ((wall_x, y0 - 0.12), (eave - side * 0.0, y1 - 0.12))
            for dy in (0.0, -0.11)]})
    beam = (hi - 0.2, hi) if side < 0 else (lo, lo + 0.2)
    deco(beam[0], beam[1], 6.22, 6.4, z0, z1, "tb_dark_h", bevel=0.015)


def well_house():
    """The well in the middle of the courtyard: four stone piers under a
    little tiled dome, and the round well head between them."""
    x0, x1, z0, z1 = -1.4, 1.4, -1.8, 1.0
    cx, cz = 0.0, -0.4
    for x in (x0, x1 - 0.55):
        for z in (z0, z1 - 0.55):
            solid(x, x + 0.55, STREET, 2.75, z, z + 0.55, "ashlar", bevel=0.03)
            deco(x - 0.05, x + 0.6, 2.1, 2.22, z - 0.05, z + 0.6, "stone_pale", bevel=0.02)
            deco(x - 0.06, x + 0.61, STREET, 0.3, z - 0.06, z + 0.61, "stone_worn", bevel=0.03)
    # Pierced stone screens between the piers: the middle blocks sight.
    clip(x0 + 0.2, x1 - 0.2, STREET, 2.75, z0 + 0.2, z1 - 0.2)
    solid(x0 - 0.12, x1 + 0.12, 2.75, 3.1, z0 - 0.12, z1 + 0.12, "stone_pale", bevel=0.04)
    S.dome(cx, cz, 3.1, 1.12, "gl_teal", 1.05, drum=0.35)


def spice():
    x0, x1, z0, z1 = SPICE
    b = Building(
        "spice", *SPICE, 5.4, "pl_terracotta", ceil=4.0, inner="pl_ochre", seed=61, wood="tb_green", faces="WES",
        ground=("shop", "door", "shutter"), storeys=[], bay=3.0, trim="stone_pale", shape="horseshoe_pointed", stones="ablaq", vigas=True,
        open={"W": [door(-33.2, -30.8, 2.7, 0.9)], "E": [door(-34.7, -32.3, 2.7, 0.9)],
              "S": [door(-7.2, -4.8, 2.7, 0.9), door(2.8, 5.2, 2.7, 0.9), window(-4, -1.5, 1.05, 2.5, tag="mantle")]})

    def inside():
        a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
        S.room_floor(a, c, d, e, "cement_tile", seed=61, sand=0.2)
        wall("x", a, c, WALK, 4.0, d, 1, "pl_ochre", 0.4, seed=62, caps=(False, False), top=False, indoor=True)
        partition("z", d, e, 0.15, WALK, 4.0, [door(-35.4, -33, 2.8, 1.0, y0=WALK)], "pl_ochre", seed=63)
        ceiling(a, c, d, e, 4.0, 4.55, seed=64, beams="z")
    return b, inside


def cinema():
    x0, x1, z0, z1 = CINEMA
    hall = Building(
        "cinema", *CINEMA, 10.2, "pl_chalk", ceil=6.6, inner="pl_rose", seed=71, wood="tb_red", trim="stone_rose", shape="flat", quoins=None, vigas=False,
        surrounds=("band",), ground=("vent", "none"), upper=("vent", "none", "none"), bay=3.4, dado="pl_terracotta", open={
            "N": [door(19.8, 22.2, 2.7)], "S": [door(31.4, 33.9, 2.8, tag="bare")], "W": [door(-25.2, -22.8, 2.7, tag="bare")],
            "E": [door(-24.2, -21.8, 2.7)]})
    fx0, fx1, fz0, fz1 = FOYER
    foyer = Building(
        "foyer", *FOYER, 8.2, "pl_chalk", ceil=4.4, roof_y=5.55, inner="pl_rose", seed=73, wood="tb_red", trim="stone_rose", faces="WES",
        ground=("shop", "none"), upper=(), storeys=[], bay=3.2, dado="pl_terracotta",
        open={"W": [door(-12.2, -9.8, 2.8)], "S": [door(25.5, 28, 2.8)]})
    lobby = Building("side entrance", 13, 17, -28, -22, 5.8, "pl_blue", ceil=3.0, inner="pl_blue", seed=75, wood="tb_blue",
                     faces="NWS", ground=("shutter", "door"), storeys=[], bay=2.6,
                     open={"W": [door(-25.2, -22.8, 2.7, 0.9)]})

    def inside():
        a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
        S.room_floor(a, c, d, e, "tb_dark_h", surface="wood", seed=71, sand=0.1)
        ceiling(a, c, d, e, 6.6, 9.3, "pl_grey", seed=72, beams="x", step=2.4)
        a, c, d, e = fx0 + T, fx1 - T, fz0, fz1 - T
        S.room_floor(a, c, d, e, "cement_tile_rose", seed=73, sand=0.15)
        wall("x", a, c, WALK, 4.4, d, 1, "pl_rose", 0.2, [door(31.4, 33.9, 2.8, y0=WALK)], seed=74, caps=(False, False), top=False, indoor=True)
        ceiling(a, c, d, e, 4.4, 5.5, seed=74, beams="z", step=1.6)
        # The way through from the souk.
        S.room_floor(13 + T, 17, -25.2, -22.8, "cement_tile", seed=75, sand=0.3)
        clip(13 + T, 17, WALK, 4.9, -28 + T, -25.2)
        clip(13 + T, 17, WALK, 4.9, -22.8, -22 - T)
        for z, out in ((-25.2, 1), (-22.8, -1)):
            wall("x", 13 + T, 17, WALK, 3.0, z, out, "pl_blue", 0.2, caps=(False, False), top=False, collide=False, indoor=True, seed=76)
        ceiling(13 + T, 17, -25.2, -22.8, 3.0, 4.9, "pl_blue", "x", 0.8, seed=77)
    return [hall, foyer, lobby], inside


def garage():
    b = Building(
        "garage", *GARAGE, 5.4, "pl_grey", ceil=4.1, inner="pl_chalk", seed=81, wood="tb_blue", ground=("grille", "vent"),
        storeys=[], bay=3.0, dado="pl_blue", damage=0.45, open={
            "N": [door(-28.4, -25, 3.1)], "E": [door(8.8, 11.2, 2.7)], "W": [door(8.8, 11.2, 2.7)],
            "S": [door(-24.2, -21.8, 2.7, tag="bare")]})
    x0, x1, z0, z1 = STORE
    s = Building(
        "date store", *STORE, 5.0, "pl_mud", ceil=3.8, inner="pl_mud", seed=83, wood="tb_green", ground=("grille", "vent", "door"),
        storeys=[], bay=3.1, damage=0.6, rough=0.14, open={
            "E": [door(19.3, 21.7, 2.7, 0.9)], "S": [door(-30, -27, 3.0), window(-23.2, -21.0, 1.05, 2.4, tag="mantle")],
            "N": [door(-24.2, -21.8, 2.7, tag="bare")]})
    Building("granary", -35, -32, 12, 23, 6.8, "pl_ochre", seed=85, wood="tb_bare", ground=("vent", "grille"),
             upper=("vent",), bay=2.8, storeys=[3.8], damage=0.55, rough=0.12)

    def inside():
        gx0, gx1, gz0, gz1 = GARAGE
        S.room_floor(gx0 + T, gx1 - T, gz0 + T, gz1 - T, "tarmac_dusty", seed=81, sand=0.2)
        ceiling(gx0 + T, gx1 - T, gz0 + T, gz1 - T, 4.1, 4.55, seed=82, beams="z", step=1.8)
        S.room_floor(x0 + T, x1 - T, z0 + T, z1 - T, "dust_ground", surface="dirt", seed=83, sand=0.5)
        ceiling(x0 + T, x1 - T, z0 + T, z1 - T, 3.8, 4.15, "pl_mud", seed=84, beams="z", step=0.95, beam="tb_bare_h")
    return [b, s], inside


def tea_and_bakery():
    x0, x1, z0, z1 = TEA
    tea = Building(
        "tea house", *TEA, 5.6, "pl_blue", ceil=3.8, inner="pl_chalk", seed=91, wood="tb_deepblue", trim="stone_pale",
        ground=("shutter", "door", "grille"), storeys=[], bay=2.9, dado="pl_indigo", shape="pointed", stones="pale", quoins=None,
        crown="wave", open={
            "N": [door(-3.2, -0.8, 2.7, 0.9)], "W": [door(20.8, 23.2, 2.7, 0.9)], "S": [door(-4.2, -1.8, 2.7, 0.9), window(-0.6, 1.2, 1.05, 2.4, tag="mantle")],
            "E": [door(18.8, 21.2, 2.7, 0.9, tag="bare"), window(26.2, 28.0, 1.05, 2.4, tag="mantle")]})
    bx0, bx1, bz0, bz1 = BAKERY
    bak = Building(
        "bakery", *BAKERY, 4.9, "pl_ochre", ceil=3.7, inner="pl_chalk", seed=93, wood="tb_turquoise", ground=("shutter", "shop"),
        storeys=[], bay=3.0, faces="NES", open={
            "N": [door(8.8, 11.2, 2.7, 0.9), window(4.2, 6.4, 1.05, 2.4, tag="mantle")], "E": [door(20.8, 23.2, 2.7, 0.9)],
            "S": [door(4.8, 7.2, 2.7, 0.9)]})

    def inside():
        S.room_floor(x0 + T, x1 - T, z0 + T, z1 - T, "cement_tile", seed=91, sand=0.15)
        ceiling(x0 + T, x1 - T, z0 + T, z1 - T, 3.8, 4.75, "pl_mint", seed=92, beams="z", step=1.2)
        S.room_floor(bx0, bx1 - T, bz0 + T, bz1 - T, "cement_tile_rose", seed=93, sand=0.15)
        wall("z", bz0 + T, bz1 - T, WALK, 3.7, bx0, 1, "pl_chalk", 0.2, [door(18.8, 21.2, 2.7, 0.9, y0=WALK)], seed=94,
             caps=(False, False), top=False, indoor=True)
        ceiling(bx0, bx1 - T, bz0 + T, bz1 - T, 3.7, 4.05, seed=95, beams="x", step=1.1)
    return [tea, bak], inside


def police():
    x0, x1, z0, z1 = POLICE
    up = UPPER
    b = Building(
        "police", *POLICE, 8.0, "pl_sand", ceil=6.9, inner="pl_chalk", seed=101, wood="tb_blue", trim="stone_pale",
        dado="pl_blue", roof_y=7.25, bay=2.7, ground=("grille",), upper=("grille", "shutter"), storeys=[up], shape="flat", stones="pale",
        quoins="pale", vigas=False, surrounds=("stone", "band"), open={
            "N": [door(28.8, 31.2, 2.7), window(22, 25.5, 1.05, 2.5, tag="mantle"),
                  door(22.3, 24.0, up + 2.4, y0=up, tag="up"), door(26.4, 28.1, up + 2.4, y0=up, tag="up")],
            "W": [door(9.8, 12.2, 2.7), window(7.2, 8.5, up + 0.95, up + 2.4, tag="up")],
            "S": [door(26.8, 29.2, 2.7), window(24.0, 25.4, up + 0.95, up + 2.4, tag="up"), window(30.6, 32.0, up + 0.95, up + 2.4, tag="up")],
            "E": [door(19.3, 21.7, 2.7), window(10.0, 11.3, up + 0.95, up + 2.4, tag="up")]})
    a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
    hole = (a, a + 2.05, 19.2, 23.2)

    def inside():
        S.room_floor(a, c, d, e, "cement_tile", seed=101, sand=0.15)
        partition("x", a, c, 16.15, WALK, up - 0.25, [door(23.6, 26, 2.7, y0=WALK)], "pl_grey", seed=102)
        slab(a, c, d, e, up, 0.25, "cement_tile", "pl_chalk", [hole], seed=103, sand=0.12)
        joists(a, c, d, 15.85, up - 0.25, "x", 1.3)
        joists(a, c, 16.15, e, up - 0.25, "x", 1.3, holes=[hole])
        partition("x", a, c, 16.15, up, 6.9, [door(24.9, 26.7, up + 2.3, y0=up), door(31.2, 32.9, up + 2.3, y0=up)],
                  "pl_mint", seed=104)
        ceiling(a, c, d, e, 6.9, 7.25, seed=105, beams="x")
        steps("z", a, a + 2.0, 17.5, 23.2, WALK, up, mass="pl_grey")
        S.iron_rail([(a, up, 19.15), (a + 2.1, up, 19.15), (a + 2.1, up, 23.2)], collide=True)
    balcony(z0, -1, 21.2, 29.0, (21.2, 22.3))
    return b, inside


# --- The edges ----------------------------------------------------------------------------
UPSTAIRS = ("shutter", "ajar", "oriel", "ajar", "balcony", "shutter")


def edges():
    """What closes the map: rows of houses north, west, and east, and the
    river wall south."""
    row = [  # x0, x1, top, look, wood, storeys
        (-46, -34, 8.6, "pl_sand", "tb_blue"), (-34, -27, 5.6, "pl_terracotta", "tb_turquoise"),
        (-27, -19.4, 9.2, "pl_ochre", "tb_green"), (-19.4, -13, 6.6, "pl_chalk", "tb_deepblue")]
    for k, (x0, x1, top, look, wood) in enumerate(row):
        Building(f"north {k}", x0, x1, -42, -35, top, look, seed=201 + k, wood=wood, faces="SEW", bay=3.0,
                 ground=("shop", "door", "shop", "board"), upper=UPSTAIRS, damage=0.4, dado=None if k % 2 else "pl_grey",
                 crown=("step", None, "wave", None)[k])
    row = [(10, 17.5, 7.6, "pl_ochre", "tb_red"), (17.5, 24, 5.4, "pl_rose", "tb_turquoise"),
           (24, 32.5, 8.8, "pl_sand", "tb_blue"), (32.5, 46, 6.2, "pl_mud", "tb_green")]
    for k, (x0, x1, top, look, wood) in enumerate(row):
        Building(f"north {k + 4}", x0, x1, -42, -35.5, top, look, seed=211 + k, wood=wood, faces="SEW", bay=3.0,
                 ground=("shop", "door", "board", "shop"), upper=UPSTAIRS, damage=0.4, crown=(None, "pierced", "step", None)[k])
    west = [(-35, -23, 7.0, "pl_ochre", "tb_red"), (-23, -9, 5.2, "pl_mud", "tb_bare"), (-9, 13, 6.4, "pl_grey", "tb_blue"),
            (13, 22, 8.4, "pl_rose", "tb_green"), (22, 36, 5.4, "pl_sand", "tb_turquoise")]
    for k, (z0, z1, top, look, wood) in enumerate(west):
        Building(f"west {k}", -47, -41, z0, z1, top, look, seed=221 + k, wood=wood, faces="ENS", bay=3.1,
                 ground=("board", "door", "grille", "shop"), upper=UPSTAIRS, damage=0.45, crown=("wave", None, "step", None, "crenel")[k])
    east = [(-35.5, -25, 7.4, "pl_rose", "tb_blue"), (-25, -14, 5.0, "pl_ochre", "tb_green"), (-14, 8, 8.6, "pl_chalk", "tb_turquoise"),
            (8, 19, 5.6, "pl_terracotta", "tb_deepblue"), (19, 36, 7.2, "pl_sand", "tb_red")]
    for k, (z0, z1, top, look, wood) in enumerate(east):
        Building(f"east {k}", 41, 47, z0, z1, top, look, seed=231 + k, wood=wood, faces="WNS", bay=3.1,
                 ground=("board", "grille", "door", "shop"), upper=UPSTAIRS, damage=0.4, crown=("step", None, "pierced", None, "wave")[k])
    # The boathouses stand on the river wall, either side of the crossing.
    Building("boathouse", -22, -16, 30.5, 36.5, 5.8, "pl_mud", seed=241, wood="tb_blue", faces="NWES", ground=("door", "grille"),
             storeys=[], damage=0.6)
    Building("pump house", 14, 20, 32, 38, 6.4, "pl_ochre", seed=243, wood="tb_green", faces="NWES", ground=("door", "grille"),
             storeys=[], damage=0.5)
    for x0, x1, z in ((-41, -22, 30.5), (-16, 14, 36.0), (20, 41, 32.0)):
        river_wall(x0, x1, z)


def river_wall(x0, x1, z):
    """The low wall along the river: you can see and shoot over it, and nobody
    climbs it."""
    wall("x", x0, x1, STREET, 0.95, z, -1, "fieldstone", 0.5, seed=int(x0) + 60, rough=0.05, damage=0.0, back=False, caps=(False, False))
    n = round((x1 - x0) / 1.1)
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        deco(a + 0.012, b - 0.012, 0.95, 1.07 + 0.015 * ((k * 7) % 3), z - 0.06, z + 0.56, "stone_worn", bevel=0.03)
    clip(x0, x1, 0.95, 1.08, z, z + 0.5)
    S.invisible(x0, x1, 1.0, 9.0, z + 0.05, z + 0.25)


# --- Cover -------------------------------------------------------------------------------
def covers():
    """Every solid and low piece of the plan (tools/map_blockout/saffron_2026_12.py)."""
    tall, low = 2.3, 1.05
    # The depot and the school yard.
    cover("coach", -40.6, -38, -4, 6, 3.1, "metal")
    cover("ticket kiosk", -36, -33.6, 8.5, 11.5, 2.7, "metal")
    cover("depot bags", -34.0, -32.8, -5.8, -4.3, low, "dirt")
    cover("depot pier n", -41, -37.8, -8, -6, 3.0, "concrete")
    cover("depot pier s", -38, -35, 12, 14, 3.0, "concrete")
    cover("school bus", 38, 40.6, -7, 1, 2.9, "metal")
    cover("generator hut", 35.0, 36.7, -11.6, -9, 2.6, "concrete")
    cover("school bags", 35.2, 36.6, 4.5, 6.4, low, "dirt")
    cover("school pier n", 35, 38.2, -14, -12, 3.0, "concrete")
    cover("school pier s", 35, 38.2, 6.4, 8.4, 3.0, "concrete")
    # The souk.
    cover("lane van", -38.4, -36, -19, -15, 2.4, "metal")
    cover("lane crates", -41, -39.2, -25.5, -23.5, 2.3)
    cover("fruit stall a", -33, -29.5, -32.6, -31, low)
    cover("fruit stall b", -26, -22.5, -31.6, -30, low)
    cover("corner stall", -34.6, -32.6, -35, -33.7, low)
    cover("rug stall", -19.5, -17, -35, -30.8, 2.5, solid=False)
    cover("copper stall", -15.5, -12.6, -28, -25, 2.5, solid=False)
    cover("cloth stall", -7, -4.4, -25, -22.6, 2.4, solid=False)
    cover("spice table", -1.5, 2, -24.6, -23, low)
    cover("lamp stall", 6.5, 9, -28, -25, 2.5, solid=False)
    cover("dyers vats", -16.5, -15.2, -21, -19, low, "concrete")
    cover("pottery stall", 14.6, 17, -33, -30.4, 2.4, solid=False)
    cover("melon stall", 20.5, 24, -31.4, -29.8, low)
    cover("basket stall", 28.5, 31, -35.5, -30.6, 2.4, solid=False)
    cover("lower crates", 33.4, 35.2, -31.6, -28, 2.3)
    cover("lane truck", 36.6, 38.8, -22.5, -18.5, 2.4, "metal")
    cover("lane rubble", 39.4, 41, -15.5, -13.5, low, "concrete")
    # Spice store, tailors.
    cover("spice racks w", -5.8, -2.4, -33.4, -31.6, 2.3, y=WALK, solid=False)
    cover("spice racks e", 3.8, 6.4, -35.5, -29.9, 2.3, y=WALK, solid=False)
    cover("tailor racks", -2, 0.4, -20.5, -14.3, 2.2, y=WALK)
    # Hotel.
    cover("hotel desk", -25, -22.4, -24, -22, 2.2, y=WALK, solid=False)
    cover("hotel lounge", -28, -25.5, -11, -9, 2.2, y=WALK, solid=False)
    # Depot street and the square.
    cover("taxi", -24.6, -20.6, 2.0, 3.9, 1.68, "metal")
    cover("newsstand", -21, -19, -4, -2.2, 2.5, "metal")
    cover("newsstand crate", -20.7, -19.5, -2.2, -1.2, 1.2)
    cover("fountain", -18, -14, -3, 0.8, 2.6, "concrete")
    cover("square planter", -19.6, -18, 6, 8.5, low, "concrete")
    cover("tea kiosk", -14.2, -11, 6, 8.6, 2.6, "metal")
    # Garage and date store.
    cover("garage car", -29.5, -25.5, 8, 10.5, 2.1, "metal", y=WALK)
    cover("date sacks", -27, -23, 17.5, 19.5, 2.2, "dirt", y=WALK)
    cover("date crates", -31, -29.6, 15, 17, low, y=WALK)
    # The courtyard.
    cover("court nw", -6.5, -5, -7.5, -3, 2.4, "concrete")
    cover("court nw b", -5, -3, -7.5, -6, 2.4, "concrete")
    cover("court se", 5, 6.5, 2, 6.5, 2.4, "concrete")
    cover("court se b", 3, 5, 5, 6.5, 2.4, "concrete")
    cover("court ne", 4.8, 6.3, -7.3, -4.4, 2.3, solid=False)
    cover("court sw", -6.3, -4.8, 3.2, 6.3, 2.3, solid=False)
    # Cinema street and Red's main.
    cover("overturned truck", 14, 17, -5.2, -1.6, 2.5, "metal")
    cover("cinema planter", 18, 19.6, -9, -6.5, low, "concrete")
    cover("poster kiosk", 11, 13.2, -9.6, -7, 2.6, "metal")
    cover("school van", 21.2, 25.2, -3.6, -1.5, 2.2, "metal")
    cover("guard booth", 19.4, 21.2, 2.4, 4, 2.5, "metal")
    cover("guard crate", 19.6, 20.8, 1.4, 2.4, 1.2)
    cover("alley bins", 15.6, 17, -19.5, -17.5, low, "metal", solid=False)
    # Cinema.
    cover("cinema seats w", 21, 24, -23, -21.4, 2.2, y=WALK, solid=False)
    cover("cinema seats e", 26, 29, -20.5, -18.9, 2.2, y=WALK, solid=False)
    cover("ticket booth", 22, 25, -9, -7, 2.4, y=WALK)
    # Police post.
    cover("police desk", 23, 28, 8.4, 10.2, 2.1, y=WALK, solid=False)
    cover("lockers", 22.4, 25, 20, 22, 2.1, "metal", y=WALK, solid=False)
    # The river road.
    cover("ramp bus", -41, -38.5, 16.5, 20.5, 2.5, "metal")
    cover("road rubble", -35.2, -32.6, 23, 27.4, 2.4, "concrete")
    cover("road lorry", -27.5, -21, 26.6, 29, 2.8, "metal")
    cover("road booth", -16.8, -14.6, 23.5, 26, 2.5, "concrete")
    cover("crossing truck", -9.5, -7, 29, 33, 2.5, "metal")
    cover("crossing bags", 0, 1.6, 29, 32, low, "dirt")
    cover("crossing post", 6, 8.6, 32.4, 36, 2.5, "concrete")
    cover("road car", 13.4, 15.8, 25, 28.4, 2.3, "metal")
    cover("road tanker", 19.5, 26, 27.6, 30, 2.8, "metal")
    cover("road barricade", 31.6, 34.2, 27, 32, 2.4, "metal")
    cover("ramp van", 36.6, 39.1, 13.5, 17.5, 2.4, "metal")
    # The back lanes.
    cover("kiln", -7, -4.6, 13.2, 16, 2.4, "concrete")
    cover("pot racks", 6, 8.4, 11, 13.6, 2.2)
    cover("pot crates", 12, 14, 14, 15.4, low)
    cover("cut crates", -13.6, -12, 18, 20, low)
    cover("cut shed", -17, -14.8, 13, 14.6, 2.4)
    cover("east cart", 15, 17, 17, 19, 2.2)
    cover("east bins", 18, 20, 22.6, 24.4, 2.2, "metal", solid=False)
    cover("tea counter", -8, -5, 20, 21.6, 2.1, y=WALK, solid=False)
    cover("oven", 7, 9.6, 20.8, 22.4, 2.3, "concrete", y=WALK)


def build():
    """Fill COLLIDERS, PARTS, PLACED, PROPS, SIGHT, DECALS, and LIGHTS (once)."""
    if COLLIDERS:
        return
    inside = []
    dressed = []
    for make in (hotel, tailors, caravanserai, spice, cinema, garage, tea_and_bakery, police):
        made, fill = make()
        dressed += made if isinstance(made, list) else [made]
        inside.append(fill)
    annex()
    clock_tower()
    edges()
    F.raise_all()
    for b in dressed:
        dress_openings(b)
    for fill in inside:
        fill()
    covers()
    ground()
    import saffron_dressing
    import saffron_ground
    import saffron_lights
    import saffron_marks
    import saffron_outside
    import saffron_rooms
    saffron_dressing.build()
    saffron_rooms.build()
    saffron_ground.build()
    saffron_lights.build()
    saffron_outside.build()
    saffron_marks.build()


# --- Markers ---------------------------------------------------------------------------
# Spawn areas (server: spawn_area::Director). Each point is (x, z, heading):
# the way the player faces, in degrees from east toward south. The first four
# of each side's first area are its start positions, a line abreast.
SPAWN_AREAS = {
    0: {
        "depot": [(-34.6, -1.0, 0), (-34.6, -3.2, 5), (-34.6, 1.2, -4), (-34.6, 3.4, -14), (-36.6, 0.1, 0), (-36.6, -2.2, 0),
                  (-36.6, 2.4, 0)],
        "hotel lane": [(-40.2, -29.6, 0), (-38.6, -29.4, 0), (-38.6, -31.0, 22), (-36.3, -26.2, -90), (-37.9, -26.0, -90),
                       (-40.2, -31.4, 0), (-36.3, -31.2, 30)],
        "depot ramp": [(-40.3, 21.9, 60), (-38.9, 22.2, 60), (-40.3, 23.6, 45), (-38.9, 24.0, 45), (-40.3, 25.4, 30),
                       (-38.9, 25.8, 40), (-40.3, 27.4, 15), (-38.8, 29.0, 0)],
    },
    1: {
        "school": [(37.3, -1.3, 180), (37.3, 0.8, 180), (37.3, -3.35, 180), (37.3, 2.85, 180), (35.6, 0.0, 180),
                   (35.6, -2.1, 180), (35.6, 2.1, 180)],
        "school lane": [(40.2, -29.4, 135), (40.2, -31.2, 195), (40.2, -33.6, 180), (38.6, -32.2, 185), (38.6, -34.4, 180),
                        (38.6, -30.2, 122), (40.2, -27.8, 100)],
        "school ramp": [(40.3, 22.4, 130), (38.8, 22.4, 130), (37.3, 22.8, 100), (40.3, 23.8, 140), (38.8, 23.95, 140),
                        (37.3, 24.4, 110), (40.3, 25.5, 170), (38.8, 26.2, 180)],
    },
}


def spawn_points(team=0):
    """Every spawn point of a team as (x, y, z) feet positions, starts first."""
    return [(x, STREET, z) for points in SPAWN_AREAS[team].values() for x, z, _ in points]


def spawn_marks(team=0):
    """(area, x, z, yaw) of every point: yaw in radians, 0 facing north (-Z)."""
    return [(area, x, z, -PI / 2 - math.radians(heading))
            for area, points in SPAWN_AREAS[team].items() for x, z, heading in points]


# Each team's flag, in its own spawn yard.
FLAGS = ((-34.5, 1.6), (35.0, -2.0))
# Lanes for bots, from Blue's spawn (west) to Red's (east).
BOT_LANES = [
    ("North", [(-36.4, -6.4), (-36.4, -13), (-35.6, -20), (-36.4, -27), (-28, -29.4), (-21, -29.2), (-17, -23.5), (-9.5, -23.8), (-3, -21.8),
               (4, -23.0), (11, -26), (18, -28.8), (26, -30.8), (33, -31.5), (36, -26), (35.8, -20), (37.6, -15.2), (39.4, -11)]),
    ("Middle", [(-33, 0), (-29, -1), (-22, -0.4), (-18.6, -5.5), (-12.5, -8.1), (-8.6, -8.1), (-3.0, -3.4), (2.6, -3.0),
                (3.4, 2.2), (8.6, 7.6), (12.4, 6.6), (18, 4.6), (22, 0.8), (28, 0.6), (34, -2)]),
    ("South", [(-34, 12), (-36, 15), (-36, 22), (-36.4, 26.5), (-31, 28.8), (-29, 25.4), (-20, 25.0), (-16, 28.0), (-10.8, 31), (-6, 31), (-2, 33.6), (3.6, 31),
               (10, 30.4), (17, 28), (18, 26), (27, 26.2), (30, 26), (35, 26), (36, 20), (37.4, 11), (39.6, 8), (39.0, 4)]),
]
# Practice targets for offline play (Red's half): name, position, yaw, weapon, extra.
TARGETS = [
    ("Courtyard", (4.0, STREET, -8.6), PI / 2, "m4", {}),
    ("Gallery", (8.6, UPPER, 0.0), PI / 2, "m40", {}),
    ("SchoolStreet", (22.4, STREET, -0.4), PI / 2, "ak47", {"crouching": "true"}),
    ("Balcony", (25.0, UPPER, 3.4), PI / 2, "m4", {}),
    ("Souk", (11.4, STREET, -24.0), PI / 2, "m870", {}),
    ("Cinema", (31.0, WALK, -24.0), PI / 2, "m4", {"crouching": "true"}),
    ("RiverRoad", (28.0, STREET, 28.0), PI / 2, "pdw9", {}),
    ("Bakery", (12.0, WALK, 18.6), PI / 2, "m1911", {}),
]
# Rooms with their own reverb: name, centre, size, room_size, damping, wet, predelay.
REVERB_ROOMS = [
    ("Hotel", (-27.5, 1.9, -16.0), (14.0, 3.4, 23.0), 0.42, 0.5, 0.22, 12.0),
    ("HotelUp", (-27.5, 5.5, -16.0), (14.0, 3.3, 23.0), 0.4, 0.6, 0.2, 12.0),
    ("Police", (27.5, 1.9, 14.5), (14.0, 3.4, 20.0), 0.42, 0.42, 0.24, 12.0),
    ("PoliceUp", (27.5, 5.4, 14.5), (14.0, 3.2, 20.0), 0.4, 0.5, 0.22, 12.0),
    ("Garage", (-26.0, 2.1, 9.0), (11.0, 4.0, 9.0), 0.5, 0.32, 0.28, 14.0),
    ("DateStore", (-24.5, 2.0, 18.7), (14.0, 3.7, 8.5), 0.4, 0.7, 0.2, 10.0),
    ("SpiceW", (-6.4, 2.1, -32.0), (12.4, 3.9, 7.0), 0.4, 0.65, 0.2, 10.0),
    ("SpiceE", (4.9, 2.1, -32.0), (9.2, 3.9, 7.0), 0.36, 0.65, 0.2, 10.0),
    ("Tailors", (0.0, 2.0, -16.5), (18.0, 3.8, 8.0), 0.4, 0.75, 0.18, 10.0),
    ("Cinema", (26.0, 3.4, -21.5), (17.0, 6.4, 12.0), 0.7, 0.4, 0.32, 22.0),
    ("Foyer", (27.5, 2.3, -9.7), (14.0, 4.2, 10.0), 0.5, 0.35, 0.28, 14.0),
    ("TeaHouse", (-5.0, 2.0, 22.5), (13.0, 3.6, 12.0), 0.4, 0.55, 0.22, 12.0),
    ("Bakery", (8.2, 2.0, 20.5), (12.4, 3.5, 8.0), 0.38, 0.45, 0.24, 11.0),
    ("Courtyard", (0.0, 3.6, -0.5), (21.0, 7.4, 22.0), 0.6, 0.25, 0.14, 24.0),
]
RADIOS = []
# The air in them, where it is not the plastered room's (docs/audio.md): tiled
# shops, and the courtyard, which is open to the sky.
_TILED = {"bed": '"town_tile"'}
AIR = {"SpiceW": _TILED, "SpiceE": _TILED, "TeaHouse": _TILED, "Bakery": _TILED, "Foyer": _TILED,
       "Courtyard": {"bed": '"town_courtyard"', "outdoor": "true"}}


def sound_points():
    """(kind, position) of what still sounds: a radio left on, cloth in the
    wind over the stalls, flies on the fruit and the bins."""
    points = [("radio", at) for at in RADIOS]
    for name, ((x0, x1, z0, z1), h, _surface, y) in COVER.items():
        at = ((x0 + x1) / 2, (z0 + z1) / 2)
        if name in ("rug stall", "cloth stall", "pottery stall", "basket stall", "tea kiosk", "ticket kiosk", "poster kiosk"):
            points.append(("awning", (at[0], y + h, at[1])))
        elif name in ("fruit stall a", "fruit stall b", "melon stall", "alley bins", "east bins"):
            points.append(("flies", (at[0], y + 1.0, at[1])))
    return points


# Search and Destroy's charge sites (server: map_charge_sites): the attackers
# (Blue) come from the west, the defenders (Red) from the east. Each: name,
# label, the plant zone's centre and size, and the marker crate's feet
# position and yaw: the only cover on the site itself.
CHARGE_SITES = [
    ("SiteA", "A", (20.0, 1.7, -24.6), (5.0, 3.6, 5.6), (20.4, WALK, -25.4), 0.0),
    ("SiteB", "B", (15.2, 1.6, 29.2), (7.0, 3.6, 5.4), (12.6, STREET, 29.6), 0.0),
]
CHARGE_CRATE = ((1.16, 0.89, 0.76), 0.445)
# Domination's flags (server: map_dom_points): name, letter, the circle's
# floor centre, and radius.
DOM_FLAGS = [
    ("FlagA", "A", (-24.0, STREET, -1.4), 3.2),
    ("FlagB", "B", (0.1, STREET, -4.4), 3.2),
    ("FlagC", "C", (26.0, STREET, 1.0), 3.2),
]
# Hardpoint zones in rotation order: name, HUD label, centre, size. The first
# is the courtyard, which both sides reach together; then the order swings
# from half to half, starting on Blue's. Of all the orders only this one and
# its reverse keep every move to 16 m and 3.9 to 9 s; with bots the reverse
# leaned to Red. The boxes reach 0.3 m under the floor.
HARDPOINTS = [
    ("P1_Courtyard", "Courtyard", (0.4, 1.4, -3.8), (8.8, 3.4, 8.2)),
    ("P2_SpiceStore", "Spice Store", (-9.4, 1.6, -32.0), (7.6, 3.4, 7.8)),
    ("P3_LowerSouk", "Lower Souk", (15.3, 1.6, -31.7), (6.8, 3.8, 7.4)),
    ("P4_Tailors", "Tailors", (-5.6, 1.6, -16.2), (6.6, 3.4, 8.0)),
    ("P5_Bakery", "Bakery", (8.4, 1.6, 20.4), (12.0, 3.4, 8.2)),
]
