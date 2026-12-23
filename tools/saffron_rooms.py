"""What stands inside Saffron's rooms: a painted dado, shelves and benches
along the walls, beds and desks upstairs, the cinema's screen, the garage's
workbench. Everything keeps clear of the doors and of the lines the lanes
take; what is deep enough to bump into collides. No dependencies.
"""

from __future__ import annotations

import math
import random

import saffron_facades as F
import saffron_layout as L
import saffron_masonry as S
from slamcity_layout import clip, deco, light, place, prop, solid

PI = math.pi
WALK, UPPER, T = S.WALK, L.UPPER, L.T
YAW = {"N": 0.0, "S": PI, "W": PI / 2, "E": -PI / 2}


class Run:
    """The foot of one inside wall: `a` along it in map metres (x for a north
    or south wall, z for an east or west one), `y` up from the floor, `d` out
    from it into the room."""

    def __init__(self, side, face, y=WALK, seed=0):
        self.side, self.face, self.y = side, face, y
        self.along_x = side in "NS"
        self.into = 1 if side in "NW" else -1
        self.yaw = YAW[side]
        self.rng = random.Random(f"{side}{face}{seed}")

    def rect(self, a0, a1, d0, d1):
        f0, f1 = sorted((self.face + self.into * d0, self.face + self.into * d1))
        a0, a1 = min(a0, a1), max(a0, a1)
        return (a0, a1, f0, f1) if self.along_x else (f0, f1, a0, a1)

    def at(self, a, d):
        f = self.face + self.into * d
        return (a, f) if self.along_x else (f, a)

    def box(self, a0, a1, y0, y1, d0, d1, look, **kw):
        x0, x1, z0, z1 = self.rect(a0, a1, d0, d1)
        kw.setdefault("bevel", 0.008)
        deco(x0, x1, self.y + y0, self.y + y1, z0, z1, look, **kw)

    def solid(self, a0, a1, y0, y1, d0, d1, look, surface="wood", **kw):
        x0, x1, z0, z1 = self.rect(a0, a1, d0, d1)
        kw.setdefault("bevel", 0.012)
        solid(x0, x1, self.y + y0, self.y + y1, z0, z1, look, surface, **kw)

    def clip(self, a0, a1, y0, y1, d0, d1, surface="wood"):
        x0, x1, z0, z1 = self.rect(a0, a1, d0, d1)
        clip(x0, x1, self.y + y0, self.y + y1, z0, z1, surface)

    def put(self, model, a, out=0.0, up=0.0, turn=0.0, **params):
        """A library piece `out` from the wall and `up` from the floor."""
        x, z = self.at(a, out)
        place(model, x, self.y + up, z, self.yaw + turn, **params)

    def prop(self, model, a, d, y=0.0, turn=0.0, scale=1.0):
        x, z = self.at(a, d)
        prop(model, x, self.y + y, z, self.yaw + turn, scale=scale)


# --- Paint ----------------------------------------------------------------------------------
def dado(rect, look, holes, y=WALK, h=1.15, line="tb_dark_h", skip=()):
    """The lower wall painted in oil, a thin line over it, round a room
    (x0, x1, z0, z1); `holes` are the openings by side: {side: [(a0, a1)]}."""
    x0, x1, z0, z1 = rect
    for side, face, a0, a1 in (("N", z0, x0, x1), ("S", z1, x0, x1), ("W", x0, z0, z1), ("E", x1, z0, z1)):
        if side in skip:
            continue
        out = 1 if side in "NW" else -1
        gaps = [(p - 0.02, q + 0.02) for p, q in holes.get(side, ())]
        S.band("x" if side in "NS" else "z", a0, a1, y, y + h, face, out, 0.008, look, gaps, 0.0)
        S.band("x" if side in "NS" else "z", a0, a1, y + h, y + h + 0.035, face, out, 0.012, line, gaps, 0.0)
        S.band("x" if side in "NS" else "z", a0, a1, y, y + 0.12, face, out, 0.016, line, gaps, 0.004)


# --- Furniture ------------------------------------------------------------------------------
def shelves(run, a0, a1, h=2.1, depth=0.36, wood="tb_grey", goods="spice", seed=0):
    """Shelves against a wall, stocked: `goods` as saf_shelving has them."""
    run.put("saf_shelving", (a0 + a1) / 2, depth / 2, w=round(a1 - a0, 2), d=depth, h=h, goods=goods, wood=wood, double=False, feet=False, lite=True, seed=seed)
    run.clip(a0, a1, 0.0, h, 0.0, depth)
    shelf_light(run, a0, a1, h)


def shelf_light(run, a0, a1, h):
    """The light off the room's floor and walls that gets in among the goods,
    which the baker leaves black."""
    n = max(1, round((a1 - a0) / 1.8))
    for k in range(n):
        x, z = run.at(a0 + (a1 - a0) * (k + 0.5) / n, 1.3)
        light(x, run.y + h * 0.5, z, 0.5, (1.0, 0.85, 0.66), 2.6)


def turned(look, x, y, z, profile, sides=9):
    """A turned shape: (radius, height) from the top down."""
    sheet = S.Sheet(look, None, detail=True, smooth=True)
    ring = [(math.cos(2 * PI * i / sides), math.sin(2 * PI * i / sides)) for i in range(sides)]
    for (r0, h0), (r1, h1) in zip(profile, profile[1:]):
        for (cx, cz), (dx, dz) in zip(ring, ring[1:] + ring[:1]):
            n = ((h0 - h1) * (cx + dx) / 2, r1 - r0, (h0 - h1) * (cz + dz) / 2)
            sheet.face([(x + r0 * cx, y + h0, z + r0 * cz), (x + r0 * dx, y + h0, z + r0 * dz), (x + r1 * dx, y + h1, z + r1 * dz),
                        (x + r1 * cx, y + h1, z + r1 * cz)], n)
    sheet.emit()


def bench(run, a0, a1, cushion=None, wood="tb_dark", depth=0.6):
    """A built-in bench, its back against the wall: cushioned, or bare boards."""
    if cushion:
        run.put("saf_divan", (a0 + a1) / 2, depth / 2, w=round(a1 - a0, 2), d=depth, look=cushion, wood=wood, seed=int(abs(a0 * 3)) % 50)
        run.clip(a0, a1, 0.0, 0.52, 0.0, depth)
        return
    for k in range(3):
        d = 0.04 + k * 0.16
        run.box(a0, a1, 0.41, 0.45, d, d + 0.145, wood + "_h")
    n = max(2, round((a1 - a0) / 1.1) + 1)
    for k in range(n):
        a = a0 + 0.12 + (a1 - a0 - 0.24) * k / (n - 1)
        run.box(a - 0.03, a + 0.03, 0.0, 0.41, 0.08, 0.13, "st_iron")
        run.box(a - 0.03, a + 0.03, 0.0, 0.41, 0.4, 0.45, "st_iron")
        run.box(a - 0.025, a + 0.025, 0.36, 0.41, 0.06, 0.48, "st_iron")
    run.clip(a0, a1, 0.0, 0.45, 0.0, 0.52)


def desk(run, a, d, w=1.5, deep=0.8, look="st_green", inward=False, seed=0):
    """An office desk with its typewriter; the clerk sits by the wall, or on
    the room's side of it with `inward`."""
    run.put("saf_office_desk", a, d, turn=PI if inward else 0.0, w=w, d=deep, look=look, seed=seed)
    run.clip(a - w / 2, a + w / 2, 0.0, 0.76, d - deep / 2, d + deep / 2)


def settle(x0, x1, z0, z1, cushion=None, wood="tb_dark", y=WALK):
    """Two benches back to back, a waist-high board between them: something to
    crouch behind in the middle of a room."""
    along_x = x1 - x0 > z1 - z0
    m = (z0 + z1) / 2 if along_x else (x0 + x1) / 2
    a0, a1 = (x0, x1) if along_x else (z0, z1)
    depth = ((z1 - z0) if along_x else (x1 - x0)) / 2 - 0.04
    for side, face in (("N", m + 0.04), ("S", m - 0.04)) if along_x else (("W", m + 0.04), ("E", m - 0.04)):
        bench(Run(side, face, y), a0 + 0.04, a1 - 0.04, cushion, wood, depth)
    back = Run("N" if along_x else "W", m - 0.04, y)
    back.solid(a0, a1, 0.0, 1.0, 0.0, 0.08, wood)
    back.box(a0 - 0.02, a1 + 0.02, 1.0, 1.05, -0.03, 0.11, wood + "_h")


def cafe(x, y, z, seed=0, chairs=False, game=True):
    """A round tea table and what people sat on round it."""
    place("saf_cafe_table", x, y, z, seed * 1.3, seed=seed, chairs=chairs, game=game)
    clip(x - 0.32, x + 0.32, y, y + 0.76, z - 0.32, z + 0.32, "wood")


def chair(run, a, d, turn=0.0, fallen=False, style="wood"):
    run.put("saf_chair", a, d, turn=turn, style=style, fallen=fallen, seed=int(abs(a * 5 + d * 3)) % 60)


def bed(run, a, w=1.0, length=2.0, cover="cl_blue", seed=0, state="slept", style="iron"):
    run.put("saf_bed", a, length / 2 + 0.05, w=w, length=length, style=style, state=state, cover=cover, seed=seed)
    run.clip(a - w / 2, a + w / 2, 0.0, 0.58, 0.02, length + 0.05)


def wardrobe(run, a, w=1.3, h=2.0, wood="tb_walnut", state="ajar", seed=0):
    run.put("saf_wardrobe", a, 0.29, w=w, h=h, wood=wood, state=state, seed=seed)
    run.clip(a - w / 2, a + w / 2, 0.0, h, 0.0, 0.58)


def dresser(run, a, w=1.05, h=0.92, look="tb_walnut", mirror=False, open_at=1, seed=0):
    run.put("saf_dresser", a, 0.25, w=w, h=h, look=look, mirror=mirror, open_at=open_at, seed=seed)
    run.clip(a - w / 2, a + w / 2, 0.0, h, 0.0, 0.5)


def files(run, a, count=2, look="st_green", rifled=True, seed=0):
    """Steel filing cabinets, 0.47 m each, gone through in a hurry."""
    run.put("saf_filing_cabinet", a, 0.33, count=count, look=look, rifled=rifled, seed=seed)
    run.clip(a - count * 0.24, a + count * 0.24, 0.0, 1.32, 0.0, 0.64, "metal")


def basin(run, a, seed=0):
    run.put("saf_washbasin", a, 0.0, seed=seed)
    run.clip(a - 0.28, a + 0.28, 0.0, 0.85, 0.0, 0.42, "concrete")


def rug(x0, x1, z0, z1, y, look="cl_red", border="cl_saffron", seed=0):
    """A knotted carpet on a floor, picked by its main colour."""
    pick = {"cl_red": 0, "cl_blue": 1, "cl_saffron": 2, "cl_teal": 3, "cl_sand": 4, "cl_plum": 5}[look]
    place("saf_floor_rug", (x0 + x1) / 2, y, (z0 + z1) / 2, 0.03 * (seed % 3 - 1), w=round(x1 - x0, 2), d=round(z1 - z0, 2), rug=pick, seed=int(x0 * 7) % 97)


PICTURE = {"gl_teal": "poster_travel", "gl_saffron": "poster_film2", "gl_blue": "poster_film1", "card": "board_notices", "paper": "poster_notice",
           "cl_red": "poster_cola", "cl_teal": "poster_concert", "cl_saffron": "poster_film2", "cl_plum": "poster_film1", "cl_blue": "poster_travel"}


def frame(run, a, y, w=0.6, h=0.45, look="paper", wood="tb_dark"):
    """A framed picture on a wall; `h` for a tall one sets its size."""
    name = PICTURE.get(look, look)
    size = w if name == "board_notices" else min(w, h * 0.75, 1.0) if h > w else w * 0.62
    x, z = run.at(a, 0.0)
    place("saf_framed", x, run.y + y, z, run.yaw, name=name, w=round(size, 2), wood=wood, seed=int(abs(a * 9)) % 99)


def fan(x, z, ceil, seed=0, drop=0.42):
    place("saf_ceiling_fan", x, ceil, z, 0.0, drop=drop, light=seed % 4 == 1, seed=seed)


def lived_in(rect, y, n, seed, keep=()):
    """What people dropped on the way out: papers, a bag, bottles, along the
    foot of the walls and thin in the middle. Flat, so nobody trips on it."""
    x0, x1, z0, z1 = rect
    place("saf_litter", (x0 + x1) / 2, y, (z0 + z1) / 2, 0.0, w=round(x1 - x0 - 0.8, 1), d=round(z1 - z0 - 0.8, 1), count=n, seed=seed)


def radio(run, a, look="book_red", seed=0):
    """A radio on a shelf, and where its sound comes from."""
    run.put("saf_shelf_radio", a, 0.0, 1.62, look=look, seed=seed)
    x, z = run.at(a, 0.1)
    L.RADIOS.append((x, run.y + 1.7, z))


def pipes(run, a, top, seed=0, foot=1.2):
    """A light switch, or a fuse box: conduit down a wall from the ceiling."""
    x, z = run.at(a, 0.0)
    from slamcity_layout import tube
    x1, z1 = run.at(a, 0.014)
    tube([(x1, run.y + foot, z1), (x1, run.y + top, z1)], 0.011, "galv", sides=5, detail=True)
    run.box(a - 0.045, a + 0.045, foot - 0.07, foot + 0.05, 0.0, 0.035, "plastic_white", detail=True, bevel=0.006)
    if seed % 2:
        run.box(a + 0.12, a + 0.42, foot + 0.35, foot + 0.8, 0.0, 0.09, "st_grey", detail=True, bevel=0.01)
        run.box(a + 0.14, a + 0.40, foot + 0.37, foot + 0.78, 0.09, 0.1, "st_white", detail=True, bevel=0.0)


def curtain(run, a0, a1, y0, y1, look="velvet_red", depth=0.16, folds=0.17):
    """A hanging curtain, in folds."""
    n = max(4, round((a1 - a0) / folds) * 4)
    sheet = S.Sheet(look, None, smooth=True)
    pts = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        d = 0.04 + depth * (0.5 + 0.5 * math.sin(2 * PI * (a - a0) / folds)) * (0.8 + 0.2 * math.sin(a * 3.1))
        pts.append((a, d))
    for (a, d), (b, e) in zip(pts, pts[1:]):
        (x0, z0), (x1, z1) = run.at(a, d), run.at(b, e)
        n3 = (0.0, 0.0, run.into) if run.along_x else (run.into, 0.0, 0.0)
        sheet.face([(x0, run.y + y0, z0), (x1, run.y + y0, z1), (x1, run.y + y1, z1), (x0, run.y + y1, z0)], n3)
    sheet.emit()


def stub(axis, a0, a1, face, y0, y1, look, seed=0, holes=(), out=1):
    """A thin inside wall that stops in the room: its free end shows."""
    return S.wall(axis, a0, a1, y0, y1, face, out, look, 0.16, list(holes), back=True, damage=0.12, seed=seed, rough=0.0,
                  caps=(True, True), top=False, indoor=True)


# --- The rooms -----------------------------------------------------------------------------
def spans(b, side, y=WALK):
    """The openings of a building's side, as (a0, a1), that reach the dado."""
    return [(h.a0, h.a1) for h in b.open.get(side, ()) if h.y0 < y + 1.1 and h.y1 > y + 0.3]


def by_name():
    return {b.key: b for b in F.BUILDINGS}


def hotel(b):
    x0, x1, z0, z1 = L.HOTEL
    a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
    hall = (a, c, d, -16.0)
    lounge = (a, c, -15.7, e)
    dado(hall, "pl_blue", {"N": spans(b, "N"), "W": spans(b, "W"), "E": [], "S": [(-28.5, -26.0)]}, skip="E")
    dado(lounge, "pl_blue", {"S": spans(b, "S"), "W": spans(b, "W"), "E": spans(b, "E"), "N": [(-28.5, -26.0)]})
    n, w, s, east = Run("N", d), Run("W", a), Run("S", e), Run("E", c)
    bench(n, -34.4, -31.2, "cushion_teal")
    frame(n, -32.8, 1.75, 0.9, 0.6, "gl_teal")
    frame(n, -25.0, 1.8, 0.7, 0.9, "card")
    n.put("saf_rug_stack", -33.9, 1.2, seed=1)
    rug(-32.2, -28.8, -21.6, -18.4, WALK, "cl_red", "cl_saffron", 0)
    settle(-31.2, -29.8, -21.2, -18.9, "cushion_teal", "tb_walnut")
    place("saf_luggage", -25.3, WALK, -19.4, 0.4, count=6, w=1.3, cart=True, seed=12)
    clip(-26.0, -24.6, WALK, 0.6, -19.9, -18.9)
    chair(w, -17.0, 0.7, 0.3)
    chair(w, -18.4, 1.6, -0.4, fallen=True)
    # The lounge: a bench down the west wall, tables, a carpet.
    bench(w, -14.6, -11.2, "cushion_red")
    bench(w, -8.4, -5.0, "cushion_red")
    cafe(-33.2, WALK, -12.9, 6, chairs=True)
    cafe(-33.2, WALK, -6.7, 7, chairs=True, game=False)
    rug(-31.4, -28.4, -13.8, -9.6, WALK, "cl_blue", "cl_white", 1)
    frame(w, -12.9, 1.8, 1.1, 0.7, "gl_saffron")
    frame(w, -6.7, 1.8, 0.8, 0.8, "gl_blue")
    dresser(east, -8.4, 1.3, 0.95, mirror=True, seed=1)
    dresser(east, -14.2, 1.05, seed=2, open_at=0)
    n2 = Run("N", -15.7)
    wardrobe(n2, -22.4, 1.5, 2.1)
    # Upstairs: two bedrooms a side, cut off by thin walls, and the landing.
    up = UPPER
    dado((a, c, -15.7, e), "pl_blue", {"S": [(-28.6, -26.9), (-24.6, -22.9)], "N": [(-32.7, -31.0), (-26.7, -24.9)], "W": [], "E": []}, up)
    dado((a, c, d, -16.0), "pl_terracotta", {"S": [(-32.7, -31.0), (-26.7, -24.9)], "W": [], "N": [], "E": []}, up, skip="E")
    stub("z", -15.7, -9.4, -29.3, up, 7.05, "pl_mint", 1)
    stub("z", -15.7, -9.4, -24.0, up, 7.05, "pl_mint", 2, out=-1)
    stub("z", d, -21.4, -29.2, up, 7.05, "pl_mint", 3)
    wu, eu, nu = Run("W", a, up), Run("E", c, up), Run("N", d, up)
    bed(wu, -13.9, 1.0, cover="cl_blue", seed=1)
    bed(wu, -7.0, 1.1, cover="cl_red", seed=2)
    wardrobe(wu, -11.9, 1.2, seed=1)
    basin(wu, -8.4, 1)
    wu.put("saf_bedside", -13.0, 0.22, seed=1)
    wu.put("saf_bedside", -6.1, 0.22, seed=2)
    bed(eu, -13.6, 1.3, cover="cl_green", seed=3)
    wardrobe(eu, -10.2, 1.2, state="empty", seed=2)
    eu.put("saf_bedside", -12.6, 0.22, seed=3)
    basin(eu, -8.7, 2)
    dresser(eu, -7.0, 1.05, mirror=True, seed=3)
    desk(eu, -5.3, 0.45, 1.1, 0.6, "tb_walnut", inward=True, seed=3)
    bed(nu, -33.6, 1.3, cover="cl_plum", seed=4)
    dresser(nu, -31.7, 0.8, 0.8, seed=5)
    wardrobe(wu, -18.0, 1.3, state="closed", seed=3)
    basin(wu, -21.0, 3)
    bed(nu, -25.8, 1.1, cover="cl_saffron", seed=5)
    chair(nu, -28.3, 2.4, 0.9, fallen=True)
    # Either side of the thin wall between the rooms: a washed-out double, a
    # desk with its mirror, a trunk half packed.
    ws, es = Run("E", -29.5, up), Run("W", -29.3, up)
    bed(ws, -13.4, 1.3, cover="cl_teal", seed=6, state="stripped")
    ws.put("saf_bedside", -12.4, 0.22, seed=7)
    dresser(ws, -10.6, 1.15, mirror=True, seed=8, open_at=2)
    cafe(-32.2, up, -9.6, 9, chairs=True)
    rug(-33.4, -30.6, -10.8, -8.0, up, "cl_teal", "cl_sand", 2)
    bed(es, -14.4, 1.2, cover="cl_red", seed=9)
    dresser(es, -12.6, 1.05, mirror=True, seed=10, open_at=0)
    wardrobe(es, -10.4, 1.2, seed=11)
    place("saf_luggage", -31.4, up, -15.0, 1.1, count=2, w=0.8, seed=16)
    nu.put("saf_bedside", -26.6, 0.22, seed=4)
    rug(-33.0, -30.6, -21.0, -17.6, up, "cl_red", "cl_sand", 1)
    rug(-28.6, -25.0, -13.0, -10.4, up, "cl_saffron", "cl_red", 0)
    place("saf_tea_corner", -26.6, up, -7.6, 0.6, seed=4)
    # Fans, papers, pictures: people packed in a hurry.
    fan(-28.4, -10.4, up - 0.3, 1)
    fan(-28.4, -20.6, up - 0.3, 2)
    fan(-31.8, -9.6, 7.0, 3)
    fan(-26.6, -9.8, 7.0, 4)
    lived_in(hall, WALK, 16, 41)
    lived_in(lounge, WALK, 16, 42)
    lived_in((a, c, -15.7, e), up, 18, 43)
    lived_in((a, c - 1.8, d, -16.0), up, 8, 44)
    place("saf_luggage", -32.9, WALK, -22.4, 0.5, count=5, w=1.4, seed=14)
    place("saf_luggage", -26.7, up, -6.0, 2.2, count=3, w=1.0, seed=15)
    for run, p in ((n, -29.9), (s, -26.2), (w, -9.0), (nu, -29.6), (wu, -5.4)):
        pipes(run, p, 3.4 if run.y < 1 else 3.1, int(abs(p)))
    n.put("saf_pots", -30.6, 0.35, count=2, w=0.7, seed=31)
    east.put("saf_pots", -4.9, 0.4, count=3, w=0.8, seed=32)
    n2.put("saf_wall_clock", -25.3, 0.0, 2.35)
    frame(n2, -30.4, 1.95, 0.9, 1.3, "gl_teal", "brass_old")
    frame(wu, -9.9 - 2.8, 1.7, 0.4, 0.6, "gl_saffron")
    frame(eu, -11.9, 1.7, 0.4, 0.6, "cl_teal")
    frame(nu, -26.0, 1.8, 0.5, 0.7, "gl_blue")
    eu.put("saf_hanging_rugs", -15.0, 0.02, seed=9, w=1.2, count=1)


def spice(b):
    x0, x1, z0, z1 = L.SPICE
    n = Run("N", z0 + T + 0.2)
    shelves(n, -12.0, -6.4, 2.3, 0.4, "tb_bare", "spice", 1)
    shelves(n, 1.0, 3.4, 2.3, 0.4, "tb_bare", "spice", 2)
    s = Run("S", z1 - T)
    s.put("saf_spice_sacks", -9.4, 0.5, seed=5, count=4, cols=4)
    s.clip(-10.5, -8.3, 0.0, 0.62, 0.0, 0.8)
    s.put("saf_baskets", 0.9, 0.55, seed=3, count=4)
    s.clip(0.4, 1.9, 0.0, 0.5, 0.1, 1.0)
    s.put("saf_fruit_crates", 7.6, 0.55, seed=6, stacks=3)
    s.clip(6.5, 8.7, 0.0, 0.8, 0.05, 1.05)
    w = Run("W", 0.3)
    w.put("saf_hanging_rugs", -30.2, 0.02, seed=3, w=2.4, count=2)
    e = Run("E", 0.0)
    shelves(e, -31.8, -29.2, 2.2, 0.36, "tb_bare", "spice", 4)
    fan(-3.0, -28.6, 3.95, 5)
    lived_in((x0 + T, x1, z0 + T, z1 - T), WALK, 18, 45)
    n.put("saf_wall_clock", -4.9, 0.0, 2.7)
    frame(n, -1.6, 1.75, 0.6, 0.85, "cl_red")
    frame(w, -28.0, 1.8, 0.5, 0.7, "paper")
    pipes(n, -5.6, 3.6, 1)
    pipes(s, 2.4, 3.6, 2)


def tailors(b):
    n, s = Run("N", L.TAILORS[2] + T), Run("S", -12.5)
    shelves(n, -8.7, -6.4, 2.3, 0.42, "tb_bare", "cloth", 1)
    shelves(n, -3.4, 4.4, 2.3, 0.42, "tb_bare", "cloth", 2)
    shelves(s, -8.6, -4.4, 2.2, 0.42, "tb_bare", "cloth", 3)
    s.put("saf_hanging_rugs", 3.0, 0.0, seed=8)
    for k, a in enumerate((6.2, 8.0)):
        s.put("saf_sewing_table", a, 0.36, seed=k)
        s.clip(a - 0.55, a + 0.55, 0.0, 0.76, 0.05, 0.65)
    fan(-1.0, -15.4, 3.85, 6)
    fan(7.0, -15.6, 3.85, 7)
    lived_in((L.TAILORS[0] + T, 10.0, L.TAILORS[2] + T, -12.7), WALK, 20, 46)
    frame(s, -1.4, 1.8, 0.55, 0.8, "cl_plum")
    frame(s, 0.6, 1.75, 0.55, 0.8, "gl_teal")
    s.put("saf_wall_clock", -0.4, 0.0, 2.6)
    radio(s, -0.4, "book_red", 1)
    pipes(s, -3.6, 3.5, 3)
    pipes(n, 5.2, 3.5, 4)


def cinema(b):
    x0, x1, z0, z1 = L.CINEMA
    a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
    n, w, s, east = Run("N", d), Run("W", a), Run("S", e), Run("E", c)
    dado((a, c, d, e), "pl_terracotta", {q: spans(b, q) for q in "NSWE"}, h=1.3)
    # The screen, torn, between red curtains; the wall behind it black.
    m0, m1 = 24.2, 33.2
    n.put("saf_cinema_screen", (m0 + m1) / 2, 0.0, 1.3)
    n.solid(m0 - 1.7, m1 + 1.3, 0.0, 0.42, 0.0, 1.5, "tb_dark_h")
    for k in range(9):
        p = m0 - 1.6 + k * 1.45
        n.box(p, p + 0.05, 0.02, 0.4, 1.5, 1.53, "tb_walnut")
    # Pilasters and sound boards down the walls, a frieze over them.
    for run, spots in ((east, (-20.4, -17.4)), (w, (-21.2, -18.0)), (s, (19.4, 22.8, 26.2, 29.6))):
        for p in spots:
            run.box(p - 0.2, p + 0.2, 1.33, 6.4, 0.0, 0.1, "pl_terracotta", bevel=0.02)
            run.box(p - 0.28, p + 0.28, 5.5, 5.75, 0.0, 0.16, "stone_rose", bevel=0.03)
            run.put("saf_wall_lamp", p, 0.1, 2.7, kind="fan")
    for run, p0, p1 in ((s, a, c), (w, d + 2.0, e), (east, d + 2.0, e)):
        run.box(p0, p1, 6.0, 6.25, 0.0, 0.09, "stone_rose", bevel=0.02)
    # The projection room's ports.
    for p in (24.3, 25.3, 27.9):
        s.box(p - 0.24, p + 0.24, 4.3, 4.75, 0.0, 0.05, "tb_dark", bevel=0.01)
        s.box(p - 0.17, p + 0.17, 4.37, 4.68, 0.05, 0.056, "v_dark", bevel=0.0)
    # The aisle's carpet, and what people left.
    deco(18.9, 20.2, WALK + 0.002, WALK + 0.014, -22.4, -16.0, "carpet_red", bevel=0.0, faces="top")
    deco(18.9, 33.6, WALK + 0.003, WALK + 0.015, -18.4, -17.0, "carpet_red", bevel=0.0, faces="top")
    east.prop("ladder", -26.0, 0.3)
    lived_in((a, c, d + 2.0, e), WALK, 34, 47)
    for p in (24.6, 28.0, 30.7):
        frame(s, p, 2.35, 0.9, 1.3, ("gl_blue", "gl_saffron", "cl_teal")[int(p) % 3], "brass_old")


def foyer(b):
    x0, x1, z0, z1 = L.FOYER
    a, c = x0 + T, x1 - T
    dado((a, c, z0 + 0.2, z1 - T), "pl_blue", {"N": [(31.4, 33.9)], "W": spans(b, "W"), "S": spans(b, "S"), "E": []})
    n, east, s = Run("N", z0 + 0.2), Run("E", c), Run("S", z1 - T)
    bench(east, -12.8, -9.6, "velvet_red")
    bench(east, -7.6, -5.0, "velvet_red")
    for p in (22.0, 24.0, 26.0, 28.0, 30.0):
        frame(n, p, 1.85, 1.1, 1.55, ("card", "cl_red", "cl_teal", "cl_saffron", "card")[int(p / 2) % 5], "brass_old")
    for p in (-11.2, -6.3):
        frame(east, p, 1.9, 1.1, 1.5, "cl_plum" if p < -8 else "cl_blue", "brass_old")
    # A snack bar by the hall's door.
    n.put("saf_snack_bar", 28.5, 1.6, w=3.6, d=0.7)
    n.clip(26.7, 30.3, 0.0, 1.0, 1.25, 1.95)
    fan(24.0, -9.6, 4.3, 8, 0.7)
    fan(30.0, -9.0, 4.3, 9, 0.7)
    lived_in((a, c, z0 + 0.2, z1 - T), WALK, 22, 48)
    n.put("saf_pots", 21.0, 0.4, count=3, w=0.8, seed=33)
    s.put("saf_pots", 33.4, 0.4, count=3, w=0.8, seed=34)
    pipes(s, 31.6, 4.2, 5)


def garage(b):
    x0, x1, z0, z1 = L.GARAGE
    a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
    dado((a, c, d, e), "pl_blue", {q: spans(b, q) for q in "NSWE"}, y=WALK, line="tb_deepblue_h")
    s, east, n, w = Run("S", e), Run("E", c), Run("N", d), Run("W", a)
    # The bench under the lamps: vice, tins, a pegboard of tools.
    s.put("saf_workbench", -28.7, 0.36, w=4.4)
    s.clip(-30.9, -26.5, 0.0, 0.9, 0.0, 0.72)
    s.put("saf_tool_wall", -29.4, 0.0, 1.15, w=2.8)
    s.prop("tool_chest", -25.6, 0.35)
    s.clip(-26.0, -25.2, 0.0, 0.65, 0.0, 0.6, "metal")
    # Tyres, drums, a bonnet against the wall.
    tyres(-20.95, 12.2, 5)
    tyres(-20.95, 12.95, 3)
    tyres(-21.35, 12.55, 4)
    east.prop("barrel_blue", 5.2, 0.45)
    east.prop("barrel_red", 5.85, 0.5)
    east.prop("barrel_steel", 5.5, 1.1)
    east.clip(4.85, 6.2, 0.0, 0.9, 0.1, 1.45, "metal")
    w.put("saf_tyre_rack", 6.4, 0.32, w=2.2, lite=True)
    w.clip(5.3, 7.5, 0.0, 2.0, 0.0, 0.62, "metal")
    w.prop("compressor", 12.9, 0.75, turn=PI / 2)
    w.clip(12.2, 13.6, 0.0, 1.1, 0.1, 1.3, "metal")
    n.put("saf_shelving", -22.9, 0.2, w=2.2, d=0.38, h=1.9, goods="files", wood="tb_grey", double=False, feet=False, lite=True, seed=9)
    n.clip(-24.0, -21.8, 0.0, 1.9, 0.0, 0.4)
    # An engine on the crane, between the two doors: something to go round.
    place("saf_engine_hoist", -23.0, WALK, 7.3, 0.0, seed=2)
    clip(-23.48, -22.52, WALK, WALK + 0.16, 6.51, 8.2, "metal")
    clip(-23.15, -22.85, WALK, WALK + 1.55, 6.5, 6.8, "metal")
    clip(-23.3, -22.7, WALK, WALK + 1.08, 7.4, 8.0, "metal")
    tyres(-24.0, 6.7, 4)
    tyres(-24.1, 7.36, 3)
    lived_in((a, c, d, e), WALK, 18, 49)
    frame(n, -21.0, 1.8, 0.55, 0.8, "cl_red", "st_iron")
    frame(n, -30.4, 1.8, 0.55, 0.8, "gl_teal", "st_iron")
    s.put("saf_wall_clock", -26.2, 0.0, 2.6)
    radio(s, -26.2, "tb_turquoise", 2)
    for run, p in ((s, -24.6), (n, -29.4), (east, 7.4)):
        pipes(run, p, 3.8, int(abs(p)))


def tyres(x, z, n, rad=0.31):
    """A stack of worn tyres."""
    for k in range(n):
        dx, dz = 0.03 * math.sin(k * 2.1 + x), 0.03 * math.cos(k * 1.7 + z)
        ring(x + dx, WALK + k * 0.19, z + dz, rad, 0.19)
    clip(x - rad, x + rad, WALK, WALK + n * 0.19, z - rad, z + rad, "dirt")


def ring(x, y, z, rad, h, look="v_tyre", sides=14):
    sheet = S.Sheet(look, None, smooth=True)
    pro = ((rad * 0.58, h * 0.9), (rad * 0.86, h), (rad, h * 0.78), (rad, h * 0.22), (rad * 0.86, 0.0), (rad * 0.58, h * 0.1), (rad * 0.58, h * 0.9))
    for (r0, h0), (r1, h1) in zip(pro, pro[1:]):
        for i in range(sides):
            p, q = 2 * PI * i / sides, 2 * PI * (i + 1) / sides
            cx, cz = math.cos((p + q) / 2), math.sin((p + q) / 2)
            m = (h0 - h1, r1 - r0)
            sheet.face([(x + r0 * math.cos(p), y + h0, z + r0 * math.sin(p)), (x + r0 * math.cos(q), y + h0, z + r0 * math.sin(q)),
                        (x + r1 * math.cos(q), y + h1, z + r1 * math.sin(q)), (x + r1 * math.cos(p), y + h1, z + r1 * math.sin(p))],
                       (m[0] * cx, m[1], m[0] * cz))
    sheet.emit()


def date_store(b):
    from saffron_dressing import crate
    x0, x1, z0, z1 = L.STORE
    n, s, east, w = Run("N", z0 + T), Run("S", z1 - T), Run("E", x1 - T), Run("W", x0 + T)
    n.put("saf_flour_sacks", -28.4, 0.65, seed=2)
    n.clip(-29.2, -27.6, 0.0, 0.8, 0.05, 1.2)
    n.put("saf_flour_sacks", -20.2, 0.65, seed=3)
    n.clip(-21.0, -19.4, 0.0, 0.8, 0.05, 1.2)
    n.put("saf_baskets", -26.0, 0.6, seed=7)
    s.put("saf_fruit_crates", -25.2, 0.6, seed=8, stacks=4, high=4)
    s.clip(-26.4, -24.0, 0.0, 1.0, 0.05, 1.1)
    s.put("saf_spice_sacks", -19.0, 0.55, seed=9, count=8, cols=4, look="sack_pale")
    s.clip(-20.1, -17.9, 0.0, 0.62, 0.0, 1.05)
    for k in range(3):
        crate(w.at(0, 0.62)[0], WALK, 20.0 + k * 1.02, 1.0, 0.98, 0.9, ("tb_pale", "tb_bare", "tb_grey")[k], k)
    crate(w.at(0, 0.6)[0], WALK + 0.9, 20.5, 0.9, 0.92, 0.8, "tb_pale", 7)
    w.clip(19.5, 22.6, 0.0, 0.9, 0.1, 1.12)
    w.clip(20.05, 20.95, 0.9, 1.7, 0.1, 1.05)
    east.put("saf_handcart", 16.4, 0.9, load="sacks", seed=4, turn=PI / 2)
    east.clip(15.3, 17.4, 0.0, 0.9, 0.2, 1.5)
    # Strings of dates hung to dry from the joists.
    rng = random.Random(8)
    for k in range(16):
        x, z = -30.5 + (k % 8) * 1.75, 16.6 + 4.6 * (k // 8) + rng.uniform(-0.3, 0.3)
        for q in range(4):
            top = WALK + rng.uniform(2.75, 2.95)
            px, pz = x + rng.uniform(-0.09, 0.09), z + rng.uniform(-0.09, 0.09)
            turned("date_brown" if q % 2 else "date_gold", px, top - 0.62, pz, ((0.006, 0.62), (0.012, 0.42), (0.05, 0.36), (0.034, 0.30), (0.062, 0.24), (0.04, 0.18),
                                                                              (0.056, 0.12), (0.03, 0.06), (0.012, 0.0)), 7)
    lived_in((x0 + T, x1 - T, z0 + T, z1 - T), WALK, 20, 50)
    n.put("saf_wall_paint", -26.4, 0.0, 2.1, name="stencil_flour", w=1.3)
    pipes(n, -24.4, 3.4, 7)
    w.put("saf_folded_trestle", 17.6, 0.3, seed=3)
    east.put("saf_pottery", 22.6, 0.5, seed=11, w=1.0)


def tea_house(b):
    x0, x1, z0, z1 = L.TEA
    a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
    dado((a, c, d, e), "pl_indigo", {q: spans(b, q) for q in "NSWE"})
    n, w, s, east = Run("N", d), Run("W", a), Run("S", e), Run("E", c)
    bench(n, -11.4, -5.0, "cushion_red")
    bench(w, 24.2, 28.2, "cushion_teal")
    bench(s, -11.0, -5.6, "cushion_red")
    bench(east, 21.9, 25.4, "cushion_teal")
    for x, z, seed in ((-9.6, 18.0, 1), (-6.4, 18.1, 2), (-10.2, 26.0, 3), (-7.4, 26.8, 4), (0.1, 23.6, 5)):
        cafe(x, WALK, z, seed, chairs=seed == 5)
    rug(-11.0, -8.6, 24.4, 27.6, WALK, "cl_red", "cl_saffron", 1)
    rug(-10.8, -5.2, 17.2, 19.0, WALK, "cl_plum", "cl_sand", 0)
    for run, p, look in ((n, -9.8, "gl_saffron"), (n, -7.0, "card"), (w, 26.0, "gl_teal"), (s, -8.4, "card"), (east, 23.6, "gl_blue")):
        frame(run, p, 1.75, 0.9, 0.6, look)
    fan(-8.0, 22.4, 3.75, 10)
    fan(-2.0, 21.0, 3.75, 11)
    fan(-2.4, 26.6, 3.75, 12)
    lived_in((a, c, d, e), WALK, 26, 51)
    rug(-1.6, 1.4, 22.8, 24.4, WALK, "cl_teal", "cl_sand", 2)
    n.put("saf_wall_clock", -8.4, 0.0, 2.5)
    radio(n, -8.4, "tb_pale", 3)
    frame(n, -5.6, 1.8, 0.5, 0.7, "cl_plum")
    frame(s, -10.2, 1.8, 0.5, 0.75, "cl_teal")
    frame(w, 27.6, 1.8, 0.5, 0.75, "cl_red")
    for run, p in ((n, -4.4), (w, 23.2), (s, -4.9)):
        pipes(run, p, 3.5, int(abs(p)))


def bakery(b):
    x0, x1, z0, z1 = L.BAKERY
    n, s, east, w = Run("N", z0 + T), Run("S", z1 - T), Run("E", x1 - T), Run("W", x0 + 0.2)
    dado((x0 + 0.2, x1 - T, z0 + T, z1 - T), "pl_mint", {"N": spans(b, "N"), "E": spans(b, "E"), "S": spans(b, "S"), "W": [(18.8, 21.2)]})
    shelves(east, 15.8, 19.8, 2.0, 0.42, "tb_bare", "bread", 1)
    shelves(s, 9.0, 13.4, 2.0, 0.42, "tb_bare", "bread", 2)
    w.put("saf_flour_sacks", 17.0, 0.7, seed=5)
    w.clip(16.2, 17.8, 0.0, 0.8, 0.05, 1.2)
    w.put("saf_flour_sacks", 23.4, 0.7, seed=6)
    w.clip(22.6, 24.2, 0.0, 0.8, 0.05, 1.2)
    n.put("saf_dough_table", 12.6, 0.62, w=2.0)
    n.clip(11.6, 13.6, 0.0, 0.86, 0.2, 1.05)
    # The counter in front of the dough table, and a pallet of flour just in.
    place("saf_shop_counter", 12.1, WALK, 19.1, 0.0, w=2.2, d=0.7, kind="bread", wood="tb_green", seed=7)
    clip(11.0, 13.2, WALK, 1.13, 18.75, 19.45)
    pallet = Run("N", 19.3)
    for d in (0.05, 0.52, 1.0):
        pallet.box(4.75, 6.25, 0.0, 0.1, d, d + 0.12, "tb_bare_h")
    pallet.box(4.7, 6.3, 0.1, 0.13, 0.0, 1.2, "tb_grey_h")
    pallet.put("saf_flour_sacks", 5.5, 0.6, 0.13, seed=11)
    pallet.clip(4.75, 6.25, 0.0, 0.93, 0.05, 1.15)
    s.put("saf_bread_rack", 7.6, 0.42, seed=1)
    s.clip(7.2, 8.0, 0.0, 1.75, 0.1, 0.75, "metal")
    fan(8.6, 18.0, 3.65, 13)
    lived_in((x0 + 0.2, x1 - T, z0 + T, z1 - T), WALK, 16, 52)
    # The oven's back and sides: tiled to the height of a sack, a shelf, prices.
    for run, a0, a1 in ((Run("N", 22.4), 7.0, 9.6), (Run("E", 7.0), 20.8, 22.4), (Run("W", 9.6), 20.8, 22.4)):
        run.box(a0, a1, 0.08, 1.12, 0.0, 0.02, "zellige", bevel=0.004)
        run.box(a0 - 0.02, a1 + 0.02, 1.12, 1.18, 0.0, 0.05, "tb_walnut_h")
        run.box(a0 - 0.02, a1 + 0.02, 0.0, 0.1, 0.0, 0.05, "stone_worn")
    back = Run("N", 22.4)
    frame(back, 7.75, 1.62, 0.5, 0.72, "cl_red")
    back.put("saf_framed", 8.9, 0.0, 1.62, name="plate_menu", w=0.8, seed=6)
    s.put("saf_framed", 8.5, 0.0, 1.9, name="plate_menu", w=0.6, seed=4)
    n.put("saf_wall_clock", 12.3, 0.0, 2.5)
    frame(w, 21.8, 1.8, 0.5, 0.75, "cl_red")
    pipes(s, 7.6, 3.4, 8)
    pipes(n, 11.6, 3.4, 9)


def police(b):
    from saffron_dressing import crate
    x0, x1, z0, z1 = L.POLICE
    a, c, d, e = x0 + T, x1 - T, z0 + T, z1 - T
    dado((a, c, d, 16.0), "pl_blue", {"N": spans(b, "N"), "W": spans(b, "W"), "E": [], "S": [(23.6, 26.0)]})
    dado((a, c, 16.3, e), "pl_blue", {"N": [(23.6, 26.0)], "W": [], "E": spans(b, "E"), "S": spans(b, "S")}, skip="W")
    n, w, east, s = Run("N", d), Run("W", a), Run("E", c), Run("S", e)
    bench(east, 5.2, 9.4, wood="tb_grey")
    bench(w, 6.6, 9.6, wood="tb_grey")
    settle(29.4, 30.6, 10.8, 13.2, None, "tb_grey")
    settle(23.3, 26.1, 5.8, 6.9, None, "tb_grey")
    place("saf_shelving", 32.35, WALK, 7.5, PI / 2, w=2.0, d=0.7, h=1.05, goods="files", wood="tb_grey", double=True, feet=False, lite=True, seed=13)
    clip(32.0, 32.7, WALK, WALK + 1.05, 6.5, 8.5)
    # What was seized last, by the desk.
    for k, x in enumerate((23.9, 25.0)):
        crate(x, WALK, 13.1, 1.06, 1.0, 0.98, ("tb_bare", "tb_green")[k], k)
    clip(23.35, 25.55, WALK, WALK + 0.98, 12.6, 13.6)
    mid = Run("S", 16.0)
    files(mid, 28.0, 3, seed=1)
    files(mid, 31.6, 2, "st_grey", seed=2)
    desk(east, 12.4, 1.35, 1.6, seed=1)
    chair(east, 14.6, 1.8, 1.2, fallen=True, style="office")
    mid.put("saf_notice_board", 28.0, 0.0, 1.95)
    # The cells: a barred cage in the south room's east corner, its gate open.
    cage((31.2, c, 16.3, 19.0), gate=(31.2, 17.0, 18.1))
    nn = Run("N", 16.3)
    nn.put("saf_cell_bunk", 33.4, 0.38, seed=1)
    nn.clip(32.4, 34.4, 0.0, 0.45, 0.0, 0.74)
    bench(s, 30.2, 34.2, wood="tb_grey")
    files(s, 23.0, 3, "st_grey", seed=3)
    # Upstairs: the office over the street and the mess behind it.
    up = UPPER
    dado((a, c, d, 16.0), "pl_blue", {"N": [(22.3, 24.0), (26.4, 28.1)], "S": [(24.9, 26.7), (31.2, 32.9)], "W": [], "E": []}, up)
    dado((a, c, 16.3, e), "pl_terracotta", {"N": [(24.9, 26.7), (31.2, 32.9)], "S": [], "W": [], "E": []}, up, skip="W")
    stub("z", 10.0, 16.0, 29.4, up, 6.9, "pl_grey", 5)
    stub("z", 18.8, e, 28.6, up, 6.9, "pl_mint", 6)
    eu, wu, su, mu, nu = Run("E", c, up), Run("W", a, up), Run("S", e, up), Run("S", 16.0, up), Run("N", d, up)
    desk(eu, 12.6, 1.45, 1.6, seed=2)
    desk(eu, 6.6, 0.55, 1.5, 0.7, "st_grey", inward=True, seed=3)
    files(wu, 13.0, 3, seed=4)
    files(wu, 14.8, 2, "st_grey", seed=5)
    desk(mu, 22.4, 1.45, 1.6, look="tb_walnut", seed=4)
    # Two clerks' desks face to face under the fan, the duty table by the
    # window, files along the partition.
    pair = Run("W", 24.9, up)
    desk(pair, 10.2, 0.0, 1.5, 0.8, seed=5)
    desk(pair, 10.2, 0.84, 1.5, 0.8, "st_grey", inward=True, seed=6)
    # A screen between them: nobody finds room to stand on the desks.
    pair.solid(9.45, 10.95, 0.72, 1.22, 0.39, 0.45, "st_grey", "metal")
    place("saf_shelving", 28.6, up, 7.6, 0.0, w=2.0, d=0.7, h=1.05, goods="files", wood="tb_grey", double=True, feet=False, lite=True, seed=12)
    clip(27.6, 29.6, up, up + 1.05, 7.25, 7.95)
    st = Run("E", 29.3, up)
    files(st, 14.6, 3, seed=7)
    st.put("saf_notice_board", 12.2, 0.0, 1.85, w=2.2, h=1.1)
    st.put("saf_shelving", 11.0 + 1.2, 0.0 + 0.19, w=2.0, d=0.36, h=1.05, goods="files", wood="tb_grey", double=False, feet=False, lite=True, seed=8)
    st.clip(11.2, 13.2, 0.0, 1.05, 0.0, 0.38)
    wt = Run("W", 29.5, up)
    files(wt, 11.6, 2, "st_grey", seed=9)
    wt.put("saf_shelving", 14.0, 0.19, w=2.2, d=0.36, h=2.0, goods="files", wood="tb_grey", double=False, feet=False, lite=True, seed=10)
    wt.clip(12.9, 15.1, 0.0, 2.0, 0.0, 0.38)
    rug(31.0, 33.0, 10.6, 13.6, up, "cl_blue", "cl_sand", 3)
    frame(mu, 22.4, 1.75, 1.8, 1.1, "card")
    frame(eu, 14.4, 1.8, 1.2, 0.8, "paper")
    for k, p in enumerate((30.2, 33.6)):
        bed(su, p, 0.9, cover=("cl_grey", "cl_green")[k], state="cot", seed=20 + k)
    su.put("saf_bedside", 31.9, 0.22, wood="tb_green", seed=6)
    bed(eu, 17.6, 0.9, cover="cl_grey", state="cot", seed=22)
    cafe(25.8, up, su.at(0, 1.5)[1], 8, chairs=True)
    wardrobe(Run("N", 16.3, up), 23.4, 1.2, wood="tb_green", seed=6)
    fan(27.0, 10.4, UPPER - 0.3, 14)
    fan(24.6, 10.6, 6.85, 15)
    fan(32.0, 9.4, 6.85, 16)
    lived_in((a, c, d, 16.0), WALK, 22, 53)
    lived_in((a, 31.0, 16.3, e), WALK, 10, 54)
    lived_in((a, c, d, 16.0), up, 26, 55)
    lived_in((a, c, 16.3, e), up, 12, 56)
    mid.put("saf_wall_clock", 30.2, 0.0, 2.6)
    for run, p, look in ((n, 25.4, "paper"), (east, 10.6, "paper"), (w, 13.4, "vote"), (eu, 9.4, "board_notices"), (wu, 9.4, "board_notices"),
                         (nu, 25.1, "paper"), (su, 28.0, "cl_red"), (mu, 28.4, "paper")):
        frame(run, p, 1.8, *((1.5, 1.0) if look == "board_notices" else (0.5, 0.72)), "poster_vote" if look == "vote" else look, "tb_grey")
    for run, p in ((n, 28.4), (w, 12.6), (mid, 22.8), (eu, 9.0), (wu, 11.8), (su, 23.6)):
        pipes(run, p, 3.4 if run.y < 1 else 2.9, int(p))


def cage(rect, gate):
    """Bars from floor to ceiling on the two open sides of a corner, the
    gate in the west one standing open."""
    x0, x1, z0, z1 = rect
    top = UPPER - 0.28
    _gx, g0, g1 = gate
    place("saf_cell_bars", x0, WALK, (z0 + z1) / 2, -PI / 2, w=round(z1 - z0, 2), h=round(top - WALK, 2), gate=round(g1 - g0, 2),
          gate_at=round((g0 + g1) / 2 - (z0 + z1) / 2, 2), open=1.5, seed=1)
    place("saf_cell_bars", (x0 + x1) / 2, WALK, z1, 0.0, w=round(x1 - x0, 2), h=round(top - WALK, 2), gate=0.9, gate_at=0.6, open=0.0, seed=2)
    for ax, az, bx, bz in ((x0, z0, x0, g0), (x0, g1, x0, z1), (x0, z1, x1, z1)):
        clip(ax - 0.03, bx + 0.03, WALK, top, az - 0.03, bz + 0.03, "metal", sight=False)


def build():
    b = by_name()
    hotel(b["hotel"])
    spice(b["spice"])
    tailors(b["tailors"])
    cinema(b["cinema"])
    foyer(b["foyer"])
    garage(b["garage"])
    date_store(b["date store"])
    tea_house(b["tea house"])
    bakery(b["bakery"])
    police(b["police"])
