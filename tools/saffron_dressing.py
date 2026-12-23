"""What fills Saffron's shell: cover, goods, canvas, cables, sand, and signs.

tools/saffron_layout.py puts up the buildings and says where cover stands
(COVER: a rectangle and a height, with its collision already there unless it
is `open`); this gives each piece its shape from the model library
(tools/saffron_models.py). A name nobody has dressed yet shows as a plain
block, and `UNDRESSED` lists them. No dependencies.
"""

from __future__ import annotations

import math

import saffron_facades as F
import saffron_layout as L
import saffron_masonry as S
from slamcity_layout import clip, deco, place, solid

PI = math.pi
STREET, WALK = S.STREET, S.WALK
UNDRESSED: list[str] = []
DRESSED: set[str] = set()


def area(name):
    """(x0, x1, z0, z1, height, floor) of a piece of cover, marked as done."""
    DRESSED.add(name)
    (x0, x1, z0, z1), h, _surface, y = L.COVER[name]
    return x0, x1, z0, z1, h, y


def fit(name, model, long=True, yaw=0.0, **params):
    """Stands one model in the middle of a piece of cover, its own x along the
    piece's longer side."""
    x0, x1, z0, z1, _h, y = area(name)
    turn = PI / 2 if long and z1 - z0 > x1 - x0 else 0.0
    place(model, (x0 + x1) / 2, y, (z0 + z1) / 2, turn + yaw, **params)


# --- The souk ---------------------------------------------------------------------------
def stand(name, goods, colors, seed, sides=(1, 1)):
    """A big double-fronted stand: a plank wall down its middle and at its
    ends, and a stall on each long side. The walls stop sight; the counters
    are low cover you can shoot over from beside the stand."""
    x0, x1, z0, z1, h, y = area(name)
    along_x = x1 - x0 >= z1 - z0
    a0, a1, b0, b1 = (x0, x1, z0, z1) if along_x else (z0, z1, x0, x1)
    mid = (b0 + b1) / 2 if sides == (1, 1) else (b0 + 0.06 if sides[1] else b1 - 0.06)

    def block(p0, p1, q0, q1, y0, y1, look, **kw):
        if along_x:
            solid(p0, p1, y0, y1, q0, q1, look, "wood", **kw)
        else:
            solid(q0, q1, y0, y1, p0, p1, look, "wood", **kw)

    top = y + h
    block(a0 + 0.05, a1 - 0.05, mid - 0.05, mid + 0.05, y, top, "tb_grey", bevel=0.01)
    for a in (a0, a1 - 0.08):
        block(a, a + 0.08, b0 + 0.02, b1 - 0.02, y, top - 0.12, "tb_bare", bevel=0.01)
        # Battens, so it reads as boards nailed up.
        for yy in (y + 0.35, y + 1.45):
            for b in (0.0,):
                p = a - 0.03 if a == a0 else a + 0.08
                if along_x:
                    deco(p, p + 0.03, yy, yy + 0.1, b0 + 0.1, b1 - 0.1, "tb_grey_h", detail=True, bevel=0.005)
                else:
                    deco(b0 + 0.1, b1 - 0.1, yy, yy + 0.1, p, p + 0.03, "tb_grey_h", detail=True, bevel=0.005)
    goods = goods if isinstance(goods, tuple) else (goods, goods)
    colors = colors if isinstance(colors, tuple) else (colors, colors)
    for k, s in enumerate((-1, 1)):
        if not sides[k]:
            continue
        depth = (b1 - mid if s > 0 else mid - b0) - 0.05
        c = mid + s * (0.05 + depth / 2)
        m = (a0 + a1) / 2
        w = a1 - a0 - 0.22
        yaw = (0.0 if s > 0 else PI) if along_x else (PI / 2 if s > 0 else -PI / 2)
        x, z = (m, c) if along_x else (c, m)
        place("saf_stall", x, y, z, yaw, w=round(w, 2), d=round(depth, 2), goods=goods[k], colors=colors[k], seed=seed + k)
        q0, q1 = sorted((c - s * depth / 2, c + s * depth / 2))
        box = (a0 + 0.08, a1 - 0.08, y, y + 0.92, q0, q1) if along_x else (q0, q1, y, y + 0.92, a0 + 0.08, a1 - 0.08)
        clip(*box, "wood")
        # Nobody stands on a counter, under the canvas.
        S.invisible(box[0], box[1], y + 0.92, y + h, box[4], box[5])


def table(name, goods, colors, seed, face=1, behind="saf_spice_sacks", **params):
    """A single stall along a low piece of cover, stock heaped behind it."""
    x0, x1, z0, z1, _h, y = area(name)
    w, d = x1 - x0, z1 - z0
    place("saf_stall", (x0 + x1) / 2, y, (z0 + z1) / 2, 0.0 if face > 0 else PI, w=round(w - 0.1, 2), d=round(d, 2), goods=goods,
          colors=colors, seed=seed)
    place(behind, (x0 + x1) / 2, y, (z1 - 0.32) if face < 0 else (z0 + 0.32), 0.0 if face < 0 else PI, seed=seed, **params)


def souk():
    table("fruit stall a", "fruit", "green", 3, 1, "saf_fruit_crates", stacks=4, high=2, spill=False)
    table("fruit stall b", "fruit", "saffron", 7, -1, "saf_fruit_crates", stacks=4, high=2, spill=False)
    table("melon stall", "fruit", "red", 11, 1, "saf_fruit_crates", stacks=4, high=2, spill=False)
    table("spice table", "spice", "saffron", 13, 1, "saf_spice_sacks", count=5, cols=5)
    x0, x1, z0, z1, _h, y = area("corner stall")
    place("saf_stall", (x0 + x1) / 2, y, (z0 + z1) / 2, 0.0, w=1.9, d=1.3, goods="bread", colors="sand", seed=17)
    stand("rug stall", "cloth", ("red", "plum"), 21)
    stand("copper stall", "brass", ("teal", "saffron"), 31)
    stand("cloth stall", "cloth", ("blue", "rust"), 41)
    stand("lamp stall", "brass", ("saffron", "red"), 51)
    stand("pottery stall", "pottery", ("sand", "teal"), 61)
    stand("basket stall", ("bread", "fruit"), ("green", "saffron"), 71)
    # Canvas over the streets, gaps between: the sun comes through in bars.
    for x, y, z, length, width, colors, seed in (
            # The souk proper: the spice store's front to the tailors'.
            (-10.6, 4.15, -24.5, 7.0, 3.2, "saffron", 1), (-6.6, 4.3, -24.5, 7.0, 2.8, "red", 2), (-1.8, 4.1, -24.5, 7.0, 3.4, "sand", 3),
            (2.9, 4.25, -24.5, 7.0, 3.0, "teal", 4), (7.4, 4.1, -24.5, 7.0, 3.2, "saffron", 5),
            # The upper souk: the north houses to the hotel.
            (-33.2, 4.4, -31.5, 7.0, 2.8, "blue", 6), (-28.6, 4.2, -31.5, 7.0, 3.2, "saffron", 7), (-24.0, 4.45, -31.5, 7.0, 2.8, "rust", 8),
            # The lower souk: to the cinema's side wall.
            (19.4, 4.4, -31.7, 7.4, 2.8, "red", 9), (24.0, 4.2, -31.7, 7.4, 3.2, "sand", 10), (32.0, 4.5, -31.7, 7.4, 3.0, "green", 11)):
        place("saf_canvas_span", x, y, z, PI / 2, length=length, width=width, colors=colors, seed=seed, sag=0.5, tears=1 + seed % 2,
              patches=2)
    for x, y, z, length, width, seed in ((-14.5, 4.0, -17.6, 4.0, 3.6, 1), (15.0, 4.0, -17.2, 4.0, 3.4, 2)):
        place("saf_mat_span", x, y, z, 0.0, length=length, width=width, seed=seed)
    for x, y, z, yaw, length, kind, seed in (
            (0.6, 3.9, -24.5, PI / 2, 7.0, "lamps", 1), (-8.6, 3.8, -24.5, PI / 2, 7.0, "lamps", 2), (5.2, 3.7, -24.5, PI / 2, 7.0, "lamps", 3),
            (-26.2, 3.9, -31.5, PI / 2, 7.0, "lamps", 4), (21.7, 3.9, -31.7, PI / 2, 7.4, "lamps", 5), (28.2, 4.0, -31.7, PI / 2, 7.4, "bulbs", 6)):
        place("saf_lamp_string", x, y, z, yaw, length=length, count=6, kind=kind, seed=seed)
    # Along the walls between the doors: hung rugs, sacks, baskets, pots.
    for model, x, z, yaw, params in (
            ("saf_hanging_rugs", -9.8, -21.0, PI, {"seed": 1}), ("saf_hanging_rugs", 1.4, -21.0, PI, {"seed": 2}),
            ("saf_hanging_rugs", 6.6, -28.0, 0.0, {"seed": 3}), ("saf_hanging_rugs", -23.6, -28.0, PI, {"seed": 4, "w": 2.6}),
            ("saf_folded_trestle", 8.6, -21.0, PI, {"seed": 5}), ("saf_folded_trestle", 26.4, -28.0, PI, {"seed": 6}),
            ("saf_hanging_rugs", 12.2, -35.5, 0.0, {"seed": 7})):
        place(model, x, STREET, z, yaw, **params)
    for name, model, rect, h, yaw, params in (
            ("sacks", "saf_spice_sacks", (-11.9, -10.3, -28.0, -27.0), 0.7, 0.0, {"seed": 3}),
            ("pots", "saf_pottery", (0.2, 2.2, -28.0, -27.3), 0.55, 0.0, {"seed": 4}),
            ("baskets", "saf_baskets", (18.2, 20.0, -28.9, -28.0), 0.55, PI, {"seed": 5, "count": 5}),
            ("flour", "saf_flour_sacks", (24.0, 25.6, -29.1, -28.0), 0.8, PI, {"seed": 6}),
            ("crates", "saf_fruit_crates", (-31.0, -28.8, -35.0, -34.1), 0.75, 0.0, {"seed": 8, "stacks": 4})):
        x0, x1, z0, z1 = rect
        place(model, (x0 + x1) / 2, STREET, (z0 + z1) / 2, yaw, **params)
        clip(x0, x1, STREET, h, z0, z1, "wood")


def courtyard():
    place("saf_tea_corner", 8.6, STREET, 3.6, 0.4, seed=1)
    clip(8.2, 9.0, STREET, 0.5, 3.2, 4.0, "wood")
    for x, z, yaw, seed in ((-9.0, 6.6, 0.0, 11), (9.6, -6.6, PI / 2, 12)):
        place("saf_rug_stack", x, STREET, z, yaw, seed=seed)
        clip(x - 0.7, x + 0.7, STREET, 0.5, z - 0.6, z + 0.6, "wood")
    for x, z, seed in ((-5.6, 10.0, 21), (6.4, -10.8, 22)):
        place("saf_pottery", x, STREET, z, 0.0, seed=seed)
        clip(x - 0.8, x + 0.8, STREET, 0.5, z - 0.3, z + 0.3, "wood")
    for z, seed in ((-7.4, 31), (-0.9, 32), (5.0, 33)):
        place("saf_lamp_string", 0.0, 6.0, z, 0.0, length=14.0, count=11, sag=1.0, kind="lamps" if seed != 32 else "bulbs", seed=seed)


def trades():
    x0, x1, z0, z1, _h, y = area("tailor racks")
    for k in range(3):
        z = z0 + 1.0 + k * 2.1
        place("saf_clothes_rail", x0 + 0.5, y, z, PI / 2, w=1.9, seed=k)
        place("saf_clothes_rail", x1 - 0.5, y, z, -PI / 2, w=1.9, seed=k + 7)
    solid((x0 + x1) / 2 - 0.05, (x0 + x1) / 2 + 0.05, y, y + 2.2, z0, z1, "tb_grey", "wood", bevel=0.01)
    x0, x1, z0, z1, _h, y = area("pot racks")
    solid(x0, x1, y, y + 2.2, (z0 + z1) / 2 - 0.05, (z0 + z1) / 2 + 0.05, "tb_grey", "wood", bevel=0.01)
    for s, z in ((1, z1 - 0.55), (-1, z0 + 0.55)):
        place("saf_pottery", (x0 + x1) / 2, y, z, 0.0 if s > 0 else PI, seed=40 + s)
    fit("east cart", "saf_handcart", load="crates", seed=3)


# --- Masonry in the open: piers, the fountain, planters, kiln, oven -------------------------
def mass(rect, h, look, y=STREET, seed=1, base="stone_worn", cap="stone_pale", bays=(), damage=0.4, stones=None, patches=1, dado=None):
    """A free-standing block of masonry, its collision already there: four
    plastered faces with a plinth, a coping, worn corners, and what stands in
    `bays`: {side: [(offset from the middle, floor, model or "niche", w, h, params)]}."""
    x0, x1, z0, z1 = rect
    bays = dict(bays)
    for side, (axis, out) in F.SIDES.items():
        a0, a1 = (x0, x1) if axis == "x" else (z0, z1)
        face = {"N": z0, "S": z1, "W": x0, "E": x1}[side]
        ns = axis == "x"
        raw, stood = [], []
        for off, yy, model, w, hh, params in bays.get(side, ()):
            c = (a0 + a1) / 2 + off
            kind = params.get("kind", "flat")
            if model == "niche":
                raw.append(S.blind(c - w / 2, c + w / 2, y + yy, y + yy + hh, kind=kind, depth=0.22, back=params.get("back", "zellige")))
                stood.append(None)
            else:
                raw.append(F.raw(c, w, y + yy, hh, kind))
                stood.append((model, c, y + yy, {"w": w, "h": hh, "depth": 0.25, "look": look, **params}))
        wall = S.Wall(axis, a0, a1, y, y + h, face, out, look, 0.4, raw, seed=seed, damage=damage, rough=0.03, caps=(ns, ns), collide=False,
                      skin=(a0, a1) if ns else (a0 + S.CHAMFER, a1 - S.CHAMFER), top=False)
        wall.emit()
        for hole, item in zip(raw, stood):
            if item:
                F.stand(wall, item[0], item[1], item[2], **item[3])
            else:
                S.arch_trim(axis, hole, face, out, "stone_pale", 0.16, 0.035, pair="stone_rose", detail=True)
        gaps = [(q.a0 - 0.02, q.a1 + 0.02) for q in raw if q.y0 < y + 0.3]
        r = 0.05 * ns
        S.band(axis, a0, a1, y, y + 0.3, face, out, 0.05, base, gaps, 0.02, returns=(r, r))
        if dado:
            S.band(axis, a0, a1, y + 0.3, y + 1.1, face, out, 0.012, dado, [(q.a0 - 0.2, q.a1 + 0.2) for q in raw if q.y0 < y + 1.1], 0.004,
                   returns=(0.012 * ns, 0.012 * ns))
        S.band(axis, a0, a1, y + h - 0.14, y + h + 0.02, face, out, 0.07, cap, (), 0.025, returns=(0.07 * ns, 0.07 * ns))
        if not raw and patches and a1 - a0 > 1.6:
            place("saf_brick_patch", *wall.p((a0 + a1) / 2 + 0.2 * (seed % 3 - 1), y + h * 0.55), F.YAW[(axis, out)], w=min(1.3, a1 - a0 - 0.6),
                  h=0.7, look=look, seed=seed + ord(side))
    deco(x0 + 0.02, x1 - 0.02, y + h - 0.05, y + h + 0.03, z0 + 0.02, z1 - 0.02, cap, bevel=0.02)
    if stones:
        for x, z, yaw in ((x1, z1, 0.0), (x1, z0, PI / 2), (x0, z0, PI), (x0, z1, -PI / 2)):
            place("saf_corner_strip", x, y, z, yaw, h=round(h - 0.16, 2), look=look, stones=None if stones == "chipped" else stones,
                  seed=seed + int(x * 7 + z))


def piers():
    for name, look, seed, stones in (("depot pier n", "pl_mud", 1, "chipped"), ("depot pier s", "pl_grey", 2, "mixed"),
                                     ("school pier n", "pl_rose", 3, "chipped"), ("school pier s", "pl_sand", 4, "mixed"),
                                     ("crossing post", "pl_ochre", 5, "mixed"), ("road booth", "pl_grey", 6, "chipped")):
        x0, x1, z0, z1, h, y = area(name)
        mass((x0, x1, z0, z1), h, look, y, seed, stones=stones)
    x0, x1, z0, z1, h, y = area("generator hut")
    mass((x0, x1, z0, z1), h, "pl_grey", y, 7, stones="chipped", bays={
        "S": [(0.0, 0.0, "saf_door", 1.1, 2.1, {"style": "steel", "color": "st_green", "surround": "band", "seed": 7})],
        "E": [(0.0, 1.3, "saf_window", 0.8, 0.8, {"state": "none", "grille": "bars", "seed": 8})]})
    # The courtyard's garden walls: low planted corners, tiled.
    niche = {"kind": "horseshoe_pointed"}
    for a, b, seed in (("court nw", "court nw b", 11), ("court se", "court se b", 13)):
        for name in (a, b):
            x0, x1, z0, z1, h, y = area(name)
            long_z = z1 - z0 > x1 - x0
            sides = ("W", "E") if long_z else ("N", "S")
            bays = {q: [(o, 0.35, "niche", 1.0, 1.6, niche) for o in ((-1.0, 1.0) if z1 - z0 > 4.0 else (0.0,))] for q in sides}
            if name == b:
                bays = {}
            mass((x0, x1, z0, z1), h, "pl_terracotta", y, seed + (name == b), bays=bays, patches=0, dado="pl_blue" if name == b else None)


def fountain():
    """The square's fountain house: water taps in tiled niches under a small
    dome, where the town filled its jars."""
    x0, x1, z0, z1, h, y = area("fountain")
    niche = {"kind": "horseshoe_pointed"}
    mass((x0, x1, z0, z1), h, "pl_chalk", y, 21, patches=0, stones="ablaq",
         bays={q: [(0.0, 0.75, "niche", 1.7, 1.45, niche)] for q in "NSWE"})
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    for side, (axis, out) in F.SIDES.items():
        face = {"N": z0, "S": z1, "W": x0, "E": x1}[side]
        c = cx if axis == "x" else cz
        t0, t1 = sorted((face, face + out * 0.42))
        rect = (c - 1.0, c + 1.0, t0, t1) if axis == "x" else (t0, t1, c - 1.0, c + 1.0)
        solid(rect[0], rect[1], y, y + 0.55, rect[2], rect[3], "stone_pale", bevel=0.03, sight=False)
        i = 0.1
        deco(rect[0] + i, rect[1] - i, y + 0.551, y + 0.56, rect[2] + i, rect[3] - i, "stain_damp", detail=True)
        tap = (c, y + 1.15, face - out * 0.12) if axis == "x" else (face - out * 0.12, y + 1.15, c)
        deco(tap[0] - 0.02, tap[0] + 0.02, tap[1] - 0.05, tap[1] + 0.02, tap[2] - 0.02, tap[2] + 0.02, "brass_old", detail=True)
    place("saf_tiled_dome", cx, y + h, cz, rad=1.35, tall=1.5, drum=0.55, windows=False, seed=9)


def planter(name, look, seed):
    x0, x1, z0, z1, h, y = area(name)
    mass((x0, x1, z0, z1), h - 0.04, look, y, seed, patches=0, dado=None)
    deco(x0 + 0.22, x1 - 0.22, y + h - 0.03, y + h + 0.05, z0 + 0.22, z1 - 0.22, "dust_ground", bevel=0.05)


def kiln():
    """The potters' beehive kiln, and the bakery's oven."""
    x0, x1, z0, z1, h, y = area("kiln")
    mass((x0, x1, z0, z1), 1.25, "brick_burnt", y, 31, base="fieldstone", cap="stone_worn", patches=0,
         bays={"E": [(0.0, 0.1, "niche", 0.8, 0.85, {"kind": "round", "back": "v_dark"})]})
    r = min(x1 - x0, z1 - z0) / 2
    S.dome((x0 + x1) / 2, (z0 + z1) / 2, y + 1.25, r - 0.12, "brick_burnt", 0.95, drum=0.1, drum_look="brick_burnt", finial=False)
    x0, x1, z0, z1, h, y = area("oven")
    mass((x0, x1, z0, z1), h, "pl_chalk", y, 33, base="brick_burnt", cap="brick_burnt", patches=0, stones=None, bays={
        "N": [(0.0, 0.95, "niche", 1.0, 0.6, {"kind": "round", "back": "gl_ember"})],
        "S": [(0.0, 0.2, "niche", 1.2, 0.8, {"kind": "round", "back": "v_dark"})]})


def vats():
    x0, x1, z0, z1, h, y = area("dyers vats")
    mass((x0, x1, z0, z1), h - 0.06, "fieldstone", y, 35, cap="stone_worn", patches=0)
    n = 2
    for k, look in zip(range(n), ("sp_indigo", "sp_paprika")):
        z = z0 + (z1 - z0) * (k + 0.5) / n
        x = (x0 + x1) / 2
        ring = [(x + math.cos(2 * PI * i / 14) * 0.4, z + math.sin(2 * PI * i / 14) * 0.4) for i in range(14)]
        S.mesh(look, [(a, y + h - 0.02, b) for a, b in reversed(ring)], [tuple(range(14))])
        for (ax, az), (bx, bz) in zip(ring, ring[1:] + ring[:1]):
            pts = [(q * x + (1 - q) * px, yy, q * z + (1 - q) * pz) for px, pz in ((ax, az), (bx, bz)) for q in (0.0, -0.16) for yy in (y + h - 0.1, y + h + 0.03)]
            K_hull(pts, "stone_worn")


def K_hull(points, look, **kw):
    from slamcity_layout import PARTS
    PARTS.append({"kind": "hull", "look": look, "points": points, **kw})


def crate(x, y, z, w, d, h, look="tb_pale", seed=0):
    """A packing case: boards behind a frame, a brace across each face."""
    x0, x1, z0, z1 = x - w / 2, x + w / 2, z - d / 2, z + d / 2
    i, b = 0.025, 0.09
    deco(x0 + i, x1 - i, y + 0.02, y + h - 0.02, z0 + i, z1 - i, look, bevel=0.0)
    kw = {"bevel": 0.008}
    for px in (x0, x1 - b):
        for pz in (z0, z1 - b):
            deco(px, px + b, y, y + h, pz, pz + b, look, **kw)
    for yy in (y, y + h - b):
        for pz in (z0, z1 - b):
            deco(x0 + b, x1 - b, yy, yy + b, pz + 0.004, pz + b - 0.004, look + "_h", **kw)
        for px in (x0, x1 - b):
            deco(px + 0.004, px + b - 0.004, yy, yy + b, z0 + b, z1 - b, look + "_h", **kw)
    for s in (-1, 1):
        f = z + s * (d / 2 - i / 2)
        a0, a1 = (x0 + b, x1 - b) if (seed + s) % 2 else (x1 - b, x0 + b)
        K_hull([(a + q, yy, f + e) for a, yy in ((a0, y + b), (a1, y + h - b)) for q in (-0.06, 0.06) for e in (-0.012, 0.012)], look + "_h")


def cases(name, seed, looks=("tb_pale", "tb_bare", "tb_grey")):
    """A stack of packing cases that fills a piece of cover."""
    import random
    rng = random.Random(seed)
    x0, x1, z0, z1, h, y = area(name)
    rows = max(1, round(h / 1.05))
    hh = h / rows
    nx, nz = max(1, round((x1 - x0) / 1.05)), max(1, round((z1 - z0) / 1.05))
    w, d = (x1 - x0) / nx, (z1 - z0) / nz
    for k in range(rows):
        for i in range(nx):
            for j in range(nz):
                trim = 0.015 + 0.05 * rng.random() * (k > 0)
                crate(x0 + w * (i + 0.5), y + hh * k, z0 + d * (j + 0.5), w - trim * 2, d - trim * 2, hh - 0.004, rng.choice(looks), rng.randrange(9))


def kiosk(name, body, trim, awn, seed, fronts):
    """A timber kiosk: a panelled box, a serving hatch with its flap up on
    each of `fronts`, and a striped awning over it."""
    x0, x1, z0, z1, h, y = area(name)
    deco(x0 + 0.05, x1 - 0.05, y, y + h - 0.12, z0 + 0.05, z1 - 0.05, body, bevel=0.0)
    deco(x0 - 0.12, x1 + 0.12, y + h - 0.12, y + h, z0 - 0.12, z1 + 0.12, trim + "_h", bevel=0.02)
    deco(x0 - 0.02, x1 + 0.02, y, y + 0.16, z0 - 0.02, z1 + 0.02, trim + "_h", bevel=0.01)
    for side, (axis, out) in F.SIDES.items():
        a0, a1 = (x0, x1) if axis == "x" else (z0, z1)
        face = {"N": z0, "S": z1, "W": x0, "E": x1}[side] - out * 0.05
        wall = S.Wall(axis, a0, a1, y, y + h, face, out, body, 0.2)
        n = max(2, round((a1 - a0) / 0.75))
        for k in range(n + 1):
            a = a0 + 0.05 + (a1 - a0 - 0.1) * k / n
            wall.box(a - 0.05, a + 0.05, y + 0.16, y + h - 0.12, -0.035, 0.0, trim, bevel=0.006, sight=False)
        for yy in (y + 0.98, y + 2.0):
            wall.box(a0 + 0.05, a1 - 0.05, yy, yy + 0.08, -0.04, 0.0, trim + "_h", bevel=0.006, sight=False)
        if side in fronts:
            wall.box(a0 + 0.12, a1 - 0.12, y + 1.08, y + 1.98, -0.01, 0.0, "v_dark", sight=False)
            wall.box(a0 + 0.05, a1 - 0.05, y + 0.96, y + 1.02, -0.34, 0.0, trim + "_h", bevel=0.01, sight=False)
            S.awning(axis, a0 - 0.05, a1 + 0.05, y + h - 0.16, face + out * 0.04, out, 0.95, looks=awn, fall=0.42, seed=seed)


def street_pieces():
    planter("square planter", "pl_terracotta", 41)
    planter("cinema planter", "pl_chalk", 43)
    kiosk("newsstand", "tb_green", "tb_deepblue", ("cl_green", "cl_white"), 1, "WS")
    kiosk("tea kiosk", "tb_turquoise", "tb_white", ("cl_red", "cl_white"), 2, "WN")
    kiosk("poster kiosk", "tb_red", "tb_dark", ("cl_saffron", "cl_white"), 3, "EN")
    kiosk("guard booth", "tb_blue", "tb_white", ("cl_blue", "cl_white"), 4, "NW")
    kiosk("ticket kiosk", "tb_blue", "tb_white", ("cl_blue", "cl_sand"), 5, "WS")
    kiosk("ticket booth", "tb_red", "tb_yellow", ("cl_red", "cl_saffron"), 6, "S")
    for name, seed in (("lane crates", 1), ("lower crates", 2), ("pot crates", 3), ("cut crates", 4), ("date crates", 5), ("newsstand crate", 6),
                       ("guard crate", 7), ("cut shed", 8), ("date sacks", 9)):
        cases(name, seed)
    for name, goods, sides, seed in (("court ne", "spice", (1, 0), 81), ("court sw", "pottery", (0, 1), 83)):
        stand(name, goods, "sand", seed, sides)
    for name, look, seed in (("lane rubble", "pl_ochre", 1), ("road rubble", "pl_mud", 2)):
        x0, x1, z0, z1, h, y = area(name)
        cx, cz, w, d = (x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0
        if h > 2.0:
            place("saf_ruined_wall", cx, y, cz, PI / 2, length=round(d, 1), h=h + 0.3, low=1.7, t=0.6, look=look, seed=seed)
            for s in (-1, 1):
                place("saf_rubble_pile", cx + s * w * 0.27, y, cz, PI / 2, w=round(d, 1), d=w * 0.55, h=1.0, look=look, seed=seed + 2 + s)
        else:
            place("saf_rubble_pile", cx, y, cz, 0.0, w=w, d=d, h=h, look=look, seed=seed)


def sand():
    """Drifts against the feet of the walls that face open ground."""
    for b in F.BUILDINGS:
        if b.base > 0.1:
            continue
        for side, wall in b.walls.items():
            axis, out = F.SIDES[side]
            gaps = [(h.a0 - 0.25, h.a1 + 0.25) for h in wall.holes if h.y0 < 0.3] + [(h[0], h[1]) for h in wall.hidden]
            a0, a1 = b.span(side)
            import slamcity_layout as K
            spans = [(a0 + 0.1, a1 - 0.1)]
            for g in gaps:
                spans = K._subtract(spans, *g)
            for k, (s0, s1) in enumerate(spans):
                if s1 - s0 > 1.0 and (b.seed + k) % 3:
                    S.drift(axis, s0, s1, b.face(side), out, depth=0.35 + 0.12 * ((b.seed + k) % 4), height=0.08 + 0.03 * (k % 3),
                            seed=b.seed + k)


def blocks():
    """The cover nothing has been made for yet."""
    for name, ((x0, x1, z0, z1), h, surface, y) in L.COVER.items():
        if name not in DRESSED:
            UNDRESSED.append(name)
            look = {"metal": "st_blue", "concrete": "ashlar", "dirt": "sandbag"}.get(surface, "tb_bare")
            deco(x0, x1, y, y + h, z0, z1, look, bevel=0.03)


def build():
    souk()
    courtyard()
    trades()
    piers()
    fountain()
    kiln()
    vats()
    street_pieces()
    sand()
    blocks()
