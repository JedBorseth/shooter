"""What Saffron's streets hang on their walls and stand on their roofs: shop
signs, bills, air conditioners, meters, cables, tanks, dishes, washing, poles
and wires, plants, and the country past the map's edge.

Nothing here is cover: what a player can touch gets a small box, the rest is
out of reach. The pieces are models (tools/saffron_models.py, the street,
plants, and far families). Runs last, so it knows what each wall already
carries. No dependencies.
"""

from __future__ import annotations

import math
import random

import saffron_facades as F
import saffron_layout as L
import saffron_masonry as S
from slamcity_layout import clip, deco, place

PI = math.pi
STREET, WALK, UPPER = S.STREET, S.WALK, L.UPPER
BY_KEY: dict[str, F.Building] = {}
# Buildings whose roofs carry something else already.
BARE_ROOFS = {"tailors", "tailors east", "side entrance"}
# Trades for the shutters of the houses round the edge.
TRADES = ("grocer", "barber", "pharmacy", "repair", "books", "phone", "pottery", "news", "cloth", "carpets")


# --- Walls --------------------------------------------------------------------------------
def free(b, side, c, half, y0, y1, pad=0.12):
    """Whether a stretch of wall has nothing on it yet and faces the open."""
    wall = b.walls.get(side)
    if not wall:
        return False
    a0, a1 = b.span(side)
    if c - half < a0 + 0.25 or c + half > a1 - 0.25 or y1 > b.top - 0.15:
        return False
    for h in wall.holes:
        if h.a0 - h.swell - pad - 0.12 < c + half and c - half < h.a1 + h.swell + pad + 0.12 and h.y0 - pad - 0.1 < y1 and y0 < h.y1 + pad + 0.22:
            return False
    for p0, p1, q0, q1 in b.taken.get(side, ()):
        if p0 - pad < c + half and c - half < p1 + pad and q0 - pad < y1 and y0 < q1 + pad:
            return False
    return not any(h[0] - pad < c + half and c - half < h[1] + pad and h[3] > y0 for h in b.hidden(side))


def hang(b, side, c, half, y0, y1, model, y=None, d=0.0, **params):
    """Fixes a model to a wall and marks its place as taken."""
    on = b.walls[side]
    place(model, *on.p(c, y0 if y is None else y, d), F.YAW[(on.axis, on.out)], chunk=on.chunk, **params)
    b.taken.setdefault(side, []).append((c - half, c + half, y0, y1))


def sign(key, side, c, y, name, w, **params):
    b = BY_KEY[key]
    hang(b, side, c, w / 2 + 0.1, y, y + 0.8, "saf_shop_sign", name=name, w=w, seed=int(abs(c * 7)) % 99, **params)


def signs():
    sign("spice", "S", -0.6, 2.95, "spices", 3.0)
    sign("spice", "S", 7.4, 2.95, "grocer", 2.6)
    sign("tailors", "N", -0.5, 2.95, "carpets", 2.8)
    sign("tailors", "N", 9.0, 2.95, "cloth", 2.4)
    sign("tailors", "N", -9.0, 2.95, "cloth", 2.4, lamps=False)
    sign("hotel", "S", -30.7, 2.95, "hotel", 2.5)
    sign("police", "N", 31.6, 2.95, "police", 2.6)
    sign("bakery", "N", 5.3, 2.75, "bakery", 2.6)
    sign("tea house", "N", -5.4, 2.8, "cafe", 3.0)
    sign("tea house", "S", 0.3, 2.75, "cafe", 2.6, lamps=False)
    sign("garage", "N", -26.7, 3.4, "garage", 3.2)
    sign("west 2", "E", 3.0, 3.1, "station", 5.0)
    sign("east 2", "W", -3.0, 3.1, "school", 4.0)
    # The cinema: its canopy over the street door, and the star's name in
    # lights, high on the front where both main streets see it.
    foyer = BY_KEY["foyer"]
    hang(foyer, "W", -11.0, 2.7, 3.2, 4.2, "saf_marquee", w=5.0, d=1.6)
    hang(foyer, "W", -7.3, 0.5, 3.5, 8.0, "saf_vertical_sign", name="cinema", h=4.4)
    hotel = BY_KEY["hotel"]
    hang(hotel, "E", -6.0, 0.5, 3.9, 7.4, "saf_vertical_sign", name="hotel", h=3.4)
    # Names of trades over the shuttered shops round the edge.
    k = 0
    for b in F.BUILDINGS:
        for side, wall in b.walls.items():
            for h in wall.holes:
                if h in b.open.get(side, ()) or h.y0 > 0.05 or not 2.2 < h.a1 - h.a0 < 2.6 or abs(h.y1 - 2.6) > 0.01:
                    continue
                if free(b, side, h.mid, 1.2, 2.95, 3.5, -0.1):
                    hang(b, side, h.mid, 1.25, 2.95, 3.6, "saf_shop_sign", name=TRADES[k % len(TRADES)], w=2.3, lamps=k % 3 == 0, seed=k)
                k += 1
    # Street plates and pasted or painted words, each where it means something.
    for key, side, c, y, name, w in (
            ("spice", "S", 9.2, 2.1, "plate_street1", 0.5), ("tailors", "N", -11.9, 2.2, "plate_street1", 0.5),
            ("annex", "E", -15.0, 2.2, "plate_street3", 0.5), ("garage", "E", 12.6, 2.2, "plate_street2", 0.5),
            ("tea house", "S", -10.8, 2.2, "plate_street4", 0.5), ("bakery", "E", 24.2, 2.2, "plate_street4", 0.5)):
        b = BY_KEY[key]
        if free(b, side, c, w / 2, y - 0.2, y + 0.2, 0.0):
            hang(b, side, c, w / 2, y - 0.2, y + 0.2, "saf_wall_paint", y=y, name=name, w=w)
    for key, side, c, y, name, w in (
            ("garage", "E", 6.6, 1.9, "paint_tyres", 2.6), ("date store", "S", -19.2, 1.9, "paint_dates", 2.6),
            ("tea house", "W", 26.3, 1.9, "paint_cafe", 2.6), ("hotel", "W", -14.5, 1.9, "paint_hotel", 2.6)):
        b = BY_KEY[key]
        for shift in (0.0, 0.5, -0.5, 1.0, -1.0, 1.6, -1.6, 2.4, -2.4, 3.2, -3.2):
            if free(b, side, c + shift, w / 2, y - 0.6, y + 0.6):
                hang(b, side, c + shift, w / 2, y - 0.6, y + 0.6, "saf_wall_paint", y=y, name=name, w=w)
                break


# What a wall may carry: (model, half width, foot, head, how often per metre of
# wall, parameters). Heights are over the storey's floor, 0 or the first floor.
FIXTURES = (
    ("saf_laundry", 1.35, 5.3, 6.9, 0.05, {"length": 2.4, "count": 4, "wall": True}),
    ("saf_ac_unit", 0.55, 4.5, 5.3, 0.07, {}),
    ("saf_posters", 1.3, 0.85, 2.3, 0.09, {"w": 2.4}),
    ("saf_ac_unit", 0.55, 2.75, 3.5, 0.05, {}),
    ("saf_meters", 0.55, 1.15, 2.0, 0.03, {}),
    ("saf_wall_cables", 2.5, 2.85, 3.3, 0.05, {"length": 4.8}),
    ("saf_wall_cables", 2.5, 6.7, 7.1, 0.03, {"length": 4.8, "boxes": 1}),
    ("saf_wall_paint", 1.0, 1.3, 2.2, 0.03, {"w": 1.8}),
    ("saf_sat_dish", 0.55, 3.9, 4.9, 0.02, {"wall": True}),
    ("saf_sat_dish", 0.55, 5.6, 6.6, 0.02, {"wall": True}),
)


def drains():
    """A rainwater pipe near one end of every wall long enough to want one."""
    for b in F.BUILDINGS:
        if not b.roof or b.base > 0.1:
            continue
        rng = random.Random(b.seed * 90001)
        for side in b.walls:
            a0, a1 = b.span(side)
            if a1 - a0 < 3.5:
                continue
            ends = [a0 + 0.5, a1 - 0.5, a0 + 0.9, a1 - 0.9, a0 + 1.6, a1 - 1.6, (a0 + a1) / 2]
            if rng.random() < 0.5:
                ends[0], ends[1] = ends[1], ends[0]
            for c in ends:
                if free(b, side, c, 0.13, 0.0, b.roof_y - 0.2, -0.05):
                    hang(b, side, c, 0.13, 0.0, b.roof_y - 0.2, "saf_drainpipe", h=round(b.roof_y - 0.25, 2),
                         color=rng.choice(("galv", "st_ironrust", "st_grey", "tb_white")), shoe=rng.random() < 0.7, seed=rng.randrange(9999))
                    break


def fixtures():
    for b in F.BUILDINGS:
        rng = random.Random(b.seed * 31337)
        for side in b.walls:
            a0, a1 = b.span(side)
            for model, half, y0, y1, rate, params in FIXTURES:
                want = (a1 - a0) * rate
                want = int(want) + (rng.random() < want % 1.0)
                for _ in range(want * 8):
                    if want <= 0:
                        break
                    c = rng.uniform(a0 + 0.3 + half, max(a0 + 0.31 + half, a1 - 0.3 - half))
                    y = y0 + rng.uniform(-0.1, 0.15)
                    if not free(b, side, c, half, y, y + y1 - y0):
                        continue
                    extra, at = {"seed": rng.randrange(9999)}, y
                    if model == "saf_wall_paint":
                        extra["name"], at = rng.choice(("scrawl_a", "scrawl_b", "scrawl_c", "scrawl_arrow", "stencil_closed")), (y + y + y1 - y0) / 2
                    elif model == "saf_sat_dish":
                        at = y + 0.45
                    elif model == "saf_laundry":
                        at = y + 1.4
                    elif model == "saf_posters":
                        extra["count"] = rng.choice((2, 3, 4))
                    hang(b, side, c, half, y, y + y1 - y0, model, y=at, d=-0.5 if model == "saf_laundry" else 0.0, **params, **extra)
                    want -= 1


# --- Roofs --------------------------------------------------------------------------------
def roofs():
    """Tanks, dishes, and washing along the parapets, where the street sees them."""
    for b in F.BUILDINGS:
        if not b.roof or b.key in BARE_ROOFS:
            continue
        rng = random.Random(b.seed * 4241)
        y = b.roof_y
        x0, x1, z0, z1 = b.x0 + 1.4, b.x1 - 1.4, b.z0 + 1.4, b.z1 - 1.4
        if x1 - x0 < 0.4 or z1 - z0 < 0.4:
            continue
        spots = []

        def spot(size):
            for _ in range(20):
                # Near one of the faces the map sees, not in the middle.
                side = rng.choice(b.faces)
                u, v = rng.random(), rng.uniform(0.0, 1.2)
                x = {"W": x0 + v, "E": x1 - v}.get(side, x0 + (x1 - x0) * u)
                z = {"N": z0 + v, "S": z1 - v}.get(side, z0 + (z1 - z0) * u)
                x, z = min(max(x, x0), x1), min(max(z, z0), z1)
                if all(math.hypot(x - px, z - pz) > size + ps for px, pz, ps in spots):
                    spots.append((x, z, size))
                    return x, z
            return None

        area = (x1 - x0) * (z1 - z0)
        for model, size, chance, make in (
                ("saf_water_tank", 0.8, 0.8, lambda: {"kind": rng.choice(("plastic", "plastic", "steel"))}),
                ("saf_laundry", 2.3, 0.45 if min(x1 - x0, z1 - z0) > 2.5 else 0.0, lambda: {"poles": True, "length": 4.0}),
                ("saf_sat_dish", 0.6, 0.8, lambda: {}), ("saf_water_tank", 0.8, 0.5 if area > 60 else 0.0, lambda: {}),
                ("saf_sat_dish", 0.6, 0.6 if area > 40 else 0.0, lambda: {"rad": 0.6})):
            if rng.random() < chance:
                at = spot(size)
                if at:
                    yaw = PI + rng.uniform(-0.5, 0.5) if model == "saf_sat_dish" else rng.choice((0.0, PI / 2)) + rng.uniform(-0.15, 0.15)
                    place(model, at[0], y, at[1], yaw, seed=rng.randrange(9999), **make())


# --- Poles and wires -------------------------------------------------------------------------
def wire(a, b, count=4, sag=0.5, seed=0, tangle=0):
    (x0, y0, z0), (x1, y1, z1) = a, b
    if y1 > y0:
        x0, y0, z0, x1, y1, z1 = x1, y1, z1, x0, y0, z0
    d = math.hypot(x1 - x0, z1 - z0)
    place("saf_cable_run", x0, y0, z0, math.atan2(-(z1 - z0), x1 - x0), length=round(d, 2), drop=round(y0 - y1, 2), count=count, sag=sag,
          spread=0.7, tangle=tangle, seed=seed)


POLES = {  # name: (x, z, yaw, transformer)
    "depot": (-31.5, 3.55, 0.0, True), "square": (-11.5, 13.6, PI / 2, False), "cinema": (19.5, -14.4, PI / 2, False),
    "school": (31.5, -3.55, PI, True), "potters": (19.6, 14.4, 0.0, False), "river w": (-29.6, 30.0, PI, False),
    "river m": (-13.6, 29.6, PI, False), "river e": (30.6, 31.4, PI, True), "souk w": (-34.5, -28.4, PI / 2, False),
}


def poles():
    top = 7.15
    for k, (x, z, yaw, transformer) in enumerate(POLES.values()):
        place("saf_power_pole", x, STREET, z, yaw, h=7.5, transformer=transformer, lamp=k % 2 == 0, seed=k)
        clip(x - 0.13, x + 0.13, STREET, 7.2, z - 0.13, z + 0.13, "wood")
        deco(x - 0.2, x + 0.2, STREET, 0.05, z - 0.2, z + 0.2, "stone_worn", bevel=0.02)

    def at(name):
        x, z, *_ = POLES[name]
        return (x, top, z)
    for k, (a, b) in enumerate((
            (at("depot"), (-20.0, 7.5, -4.6)), (at("depot"), (-41.0, 6.0, 5.0)), ((-20.0, 7.0, -6.5), (-11.0, 7.0, -3.0)),
            (at("square"), (-20.0, 5.2, 9.0)), (at("square"), (-11.0, 7.2, 9.0)), (at("square"), at("river m")),
            (at("cinema"), (11.0, 7.2, -8.0)), (at("cinema"), (13.0, 5.0, -16.0)), (at("school"), (28.0, 7.5, 4.0)),
            (at("school"), (41.0, 7.0, -4.0)), (at("potters"), (11.0, 7.2, 8.5)), (at("potters"), (20.0, 7.6, 5.0)),
            (at("river w"), at("river m")), (at("river w"), (-41.0, 6.0, 27.0)), (at("river m"), (-2.0, 5.2, 29.0)),
            (at("river e"), (27.0, 7.5, 25.0)), (at("river e"), (41.0, 6.6, 28.0)), (at("souk w"), (-34.0, 7.8, -35.0)),
            (at("souk w"), (-41.0, 5.6, -24.0)), (at("river e"), (14.8, 4.6, 24.5)))):
        wire(a, b, count=3 + k % 3, sag=0.35 + 0.1 * (k % 4), seed=k, tangle=k % 3 == 0)


# --- Plants -----------------------------------------------------------------------------------
def palm(x, z, h, lean, yaw, seed, base=STREET, **params):
    place("saf_date_palm", x, base, z, yaw, h=h, lean=lean, seed=seed, **params)
    clip(x - 0.16, x + 0.16, base, h * 0.8, z - 0.16, z + 0.16, "wood")


def climbers():
    # Bougainvillea over the tops of walls.
    for key, side, c, w, h, color, trunk in (
            ("hotel", "W", -7.3, 2.6, 3.6, "pink", True), ("tea house", "S", -8.0, 3.0, 3.4, "pink", True),
            ("garage", "W", 6.4, 2.6, 3.4, "orange", True), ("police", "W", 14.4, 2.6, 3.2, "pink", True),
            ("caravanserai", "W", -2.2, 3.2, 4.4, "pink", True), ("caravanserai", "S", 5.4, 3.4, 4.0, "orange", True),
            ("police", "E", 7.0, 2.8, 3.4, "orange", True), ("west 2", "E", 9.6, 3.2, 4.2, "pink", True),
            ("bakery", "E", 18.6, 2.2, 3.4, "pink", True), ("east 1", "W", -16.4, 2.8, 3.8, "pink", True)):
        b = BY_KEY[key]
        for shift in (q * s / 3 for q in range(16) for s in (1, -1)):
            if free(b, side, c + shift, w / 2 - 0.5, 0.2, h - 0.3, -0.1):
                hang(b, side, c + shift, w / 2, 0.0, h, "saf_bougainvillea", y=0.0, w=w, h=h, drop=1.4, color=color, trunk=trunk, seed=int(abs(c) * 10))
                break


def plants():
    # Two palms stand over the courtyard's garden walls, two over the square
    # and cinema street, the rest where nobody walks.
    palm(-4.55, -5.55, 8.2, 0.5, 0.4, 1)
    palm(4.55, 4.55, 7.4, 0.6, 2.6, 2)
    palm(-18.8, 7.2, 6.4, 0.5, 1.2, 3, base=1.0)
    palm(18.8, -7.7, 5.8, 0.4, 3.9, 4, base=1.0)
    for x, z, h, yaw, seed in ((-40.2, 11.2, 7.6, 0.6, 5), (40.4, -11.2, 8.2, 2.2, 6), (40.4, 24.2, 7.0, 4.0, 7), (-40.4, 22.4, 6.2, 5.0, 8)):
        palm(x, z, h, 0.5, yaw, seed)
    # Outside the river wall, their crowns over it.
    for k, (x, z) in enumerate(((-37.5, 33.6), (-31.0, 35.0), (-24.8, 33.2), (25.0, 34.6), (32.5, 36.2), (38.6, 34.4))):
        place("saf_date_palm", x, -0.8, z, k * 1.3, h=6.0 + (k * 1.7) % 3.0, lean=0.4 + 0.2 * (k % 3), seed=20 + k)
    # Pots by doors; dry grass at the feet of walls and along the river.
    for k, (x, z, yaw) in enumerate((
            (-28.2, -3.7, 0.0), (-19.7, -13.0, PI / 2), (-4.4, 15.7, PI), (0.4, 15.7, PI), (-12.3, 24.0, -PI / 2), (12.2, 15.7, PI),
            (19.7, 8.4, -PI / 2), (31.9, 3.7, PI), (20.4, -3.7, 0.0), (-10.0, -11.8 + 0.3, 0.0), (9.9, 8.9, -PI / 2), (-1.4, -27.7, 0.0),
            (-7.6, -20.7 - 0.6, PI), (-35.3, -8.0, -PI / 2))):
        place("saf_pots", x, STREET, z, yaw, count=3 + k % 3, w=1.1 + 0.2 * (k % 3), seed=k)
    rng = random.Random(77)
    for b in F.BUILDINGS:
        for side in b.walls:
            axis, out = F.SIDES[side]
            a0, a1 = b.span(side)
            for _ in range(round((a1 - a0) / 5.0)):
                c = rng.uniform(a0 + 0.8, a1 - 0.8)
                if any(h.a0 - 0.9 < c < h.a1 + 0.9 and h.y0 < 0.4 for h in b.walls[side].holes) or any(h[0] - 0.8 < c < h[1] + 0.8 for h in b.hidden(side)):
                    continue
                d = b.face(side) + out * 0.28
                x, z = (c, d) if axis == "x" else (d, c)
                place("saf_grass", x, STREET, z, F.YAW[(axis, out)], w=rng.uniform(0.7, 1.6), d=0.4, count=rng.randint(3, 7),
                      kind=rng.choice(("dry", "dry", "scrub", "green")), seed=rng.randrange(9999))
    for x0, x1, z in ((-41, -22, 30.2), (-16, 14, 35.7), (20, 41, 31.7)):
        x = x0 + 1.5
        while x < x1 - 1.5:
            place("saf_grass", x, STREET, z, PI, w=1.6, d=0.45, count=7, kind="dry", seed=int(x * 3) % 97)
            x += rng.uniform(2.5, 4.5)


# --- Things left in the street -------------------------------------------------------------------
def street():
    for x, z, yaw, name, plate in ((-32.6, -4.9, PI / 2, "round_limit", "plate_road2"), (32.6, 4.9, -PI / 2, "round_stop", "plate_check"),
                                   (-19.4, 30.2, PI / 2, "round_oneway", "plate_road1"), (17.2, 31.4, -PI / 2, "plate_road1", None),
                                   (12.0, 13.6, PI, "round_noparking", None)):
        place("saf_road_sign", x, STREET, z, yaw, name=name, plate=plate, seed=int(abs(x)))
    for x, z, yaw, count, w in ((-36.8, 2.6, 0.3, 7, 1.8), (-24.2, -3.2, 0.1, 5, 1.4), (30.6, 2.9, 2.9, 6, 1.6), (36.4, -6.0, 1.4, 5, 1.4),
                                (-15.0, 27.6, 0.8, 5, 1.4), (12.4, 26.6, 2.2, 5, 1.3)):
        place("saf_luggage", x, STREET, z, yaw, count=count, w=w, seed=int(abs(x * 3)))
    for x, z, w, d in ((-36.5, 4, 5, 8), (-26, 0, 8, 5), (-15.5, 4, 6, 6), (-4, -24.6, 12, 4), (4, 3, 7, 9), (15, -10, 5, 7), (26, 0, 8, 5),
                       (36, -4, 5, 9), (-30, -31.5, 10, 4), (24, -31.5, 12, 4), (-24, 25, 12, 3), (24, 26.4, 12, 2.4), (-14.5, -17, 3, 7),
                       (6, 27, 8, 3), (15.5, 21, 3, 8)):
        place("saf_litter", x, STREET, z, 0.0, w=w, d=d, count=round(w * d / 2.4), seed=int(abs(x * 5 + z)))
    for x, z, yaw in ((-18.6, 3.6, PI / 2), (12.0, -13.2, PI / 2), (22.6, -3.55, 0.0)):
        place("saf_bench", x, STREET, z, yaw, seed=int(abs(z)))
        ns = abs(math.sin(yaw)) < 0.5
        clip(x - (0.85 if ns else 0.3), x + (0.85 if ns else 0.3), STREET, 0.48, z - (0.3 if ns else 0.85), z + (0.3 if ns else 0.85), "wood")
    place("saf_gas_bottles", -4.4, STREET, 29.35, 0.0, seed=3)
    place("saf_tyres", -31.4, STREET, 5.0 - 1.9, 0.0, count=4, seed=5)


# --- Past the edge -----------------------------------------------------------------------------------
def beyond():
    far = {"chunk": "far"}
    # The plain the town stands on, out to where the painted country begins,
    # so no strip of empty sky shows between the last house and the hills.
    for x0, x1, z0, z1 in ((-420, 420, -420, -37), (-420, -41.5, -37, 30), (41.5, 420, -37, 30), (-420, -95, 30, 90), (95, 420, 30, 90),
                           (-420, 420, 92, 420)):
        nx, nz = max(1, round((x1 - x0) / 60)), max(1, round((z1 - z0) / 60))
        for i in range(nx):
            for k in range(nz):
                deco(x0 + (x1 - x0) * i / nx, x0 + (x1 - x0) * (i + 1) / nx, -0.6, -0.35, z0 + (z1 - z0) * k / nz, z0 + (z1 - z0) * (k + 1) / nz,
                     "far_hill", bevel=0.0, faces="top", chunk="far")
    for x, z, yaw, w, d, rows, seed in (
            (-38, -60, 0.0, 46, 28, 3, 1), (6, -62, 0.0, 44, 30, 3, 2), (50, -58, 0.0, 44, 26, 3, 3), (-64, -22, PI / 2, 46, 26, 3, 4),
            (-64, 16, PI / 2, 32, 24, 2, 5), (64, -18, -PI / 2, 46, 26, 3, 6), (64, 20, -PI / 2, 32, 24, 2, 7)):
        place("saf_far_town", x, 0.0, z, yaw, w=float(w), d=float(d), rows=rows, rise=2.4, palms=3, seed=seed, **far)
    place("saf_far_minaret", -33.0, 2.0, -72.0, 0.2, h=26.0, seed=1, **far)
    place("saf_far_minaret", 74.0, 1.0, -34.0, 0.5, h=22.0, seed=2, **far)
    place("saf_wadi", 0.0, -0.06, 31.0, 0.0, length=190.0, w=62.0, seed=1, **far)
    place("saf_broken_bridge", -1.0, 0.0, 36.6, 0.0, seed=1, **far)
    # What the river road and the crossing stand on: stone down to the bed.
    for x0, x1, z0, z1 in ((-60, 60, 30.6, 31.2), (-22.3, 20.3, 30.6, 36.6), (20, 60, 31.0, 32.6)):
        deco(x0, x1, -5.0, -0.03, z0, z1, "fieldstone", bevel=0.0, faces=("x-", "x+", "z+"), chunk="far")


def build():
    BY_KEY.update({b.key: b for b in F.BUILDINGS})
    signs()
    climbers()
    drains()
    fixtures()
    roofs()
    poles()
    plants()
    street()
    beyond()
