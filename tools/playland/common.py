"""What every part of Playland shares: the plan's areas, the colours, and the pieces used all over.

Each part of the park is a module of this package that builds one place into `kit`; tools/build_playland.py
runs them all. Axes are the game's: x east, y up, z south, metres, the ground at y = 0."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import shapely
import shapely.affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

REPO = Path(__file__).resolve().parent.parent.parent
sys.path[:0] = [str(REPO / "tools"), str(REPO / "tools/map_blockout")]

import carve  # noqa: E402
import playland_2026_12 as plan  # noqa: E402
import prop_library  # noqa: E402
from playland.kit import UP, Frame, Kit, convex_parts, lettering, linear, polygons, shade  # noqa: E402, F401

FONT = REPO / "godot/assets/fonts/BarlowCondensed-ExtraBold.ttf"
RED, YELLOW, BLUE, TEAL, PINK, ORANGE, PURPLE, GREEN, CREAM, WHITE, NAVY, STEEL = (
    "#e4312f", "#ffc928", "#2c7be5", "#19b5a5", "#ff6fa3", "#ff8a2b", "#8a4fd3", "#4fb34a", "#f6e7c8", "#f7f5ef", "#22355c", "#9aa4ad")
UPPER = 3.2     # upper floors, balconies, the carousel's top deck
DECK = 3.0      # Comet's platform
ROCK = 2.2      # Flume Rock's lookout
RAIL = 1.1
kit = Kit()

# --- The plan's areas ------------------------------------------------------------------------------
# Its shapes, painted in order, as in blockout.py: what is ground, room, deck, and building.
area = {k: Polygon() for k in ("open", "room", "deck", "wall")}
for points, kind in carve.SHAPES:
    if kind in area:
        shape = Polygon(points).buffer(0)
        for other in area:
            area[other] = area[other].difference(shape)
        area[kind] = area[kind].union(shape)
walks = unary_union([area["open"], area["room"], area["deck"]]).buffer(0.02).buffer(-0.02)
outline = unary_union([Polygon(p.exterior) for p in polygons(walks.union(area["wall"]))]).simplify(0.12)

bumpers, arcade, station, workshop, gifts = (
    Frame(*b.at, b.yaw) for b in (plan.bumpers, plan.arcade, plan.station, plan.workshop, plan.gifts))
bumpers_box, arcade_box, station_box, workshop_box, gifts_box = (
    f.area(-b.half[0], b.half[0], -b.half[1], b.half[1])
    for f, b in ((bumpers, plan.bumpers), (arcade, plan.arcade), (station, plan.station), (workshop, plan.workshop), (gifts, plan.gifts)))
buildings = unary_union([bumpers_box, arcade_box, station_box, workshop_box, gifts_box])

# The small buildings nobody goes into: a frame square to each, and its half size (x, z).
kiosk = {name: Frame(x, z, yaw) for name, (x, z, _, _, yaw) in plan.KIOSKS.items()}
kiosk_half = {name: (hx, hz) for name, (_, _, hx, hz, _) in plan.KIOSKS.items()}
rock = Polygon(plan.ROCK)
stage = box(plan.STAGE[0] - plan.STAGE[2], plan.STAGE[1] - plan.STAGE[3], plan.STAGE[0] + plan.STAGE[2], plan.STAGE[1] + plan.STAGE[3])
carousel = Point(0, 0).buffer(7.2, 24)
swings = Point(*plan.SWINGS).buffer(3.4, 16)
hedges = [Polygon([(r * math.cos(math.radians(a + (b - a) * k / 8)), r * math.sin(math.radians(a + (b - a) * k / 8)))
                   for r, ks in ((13.2, range(9)), (12.2, range(8, -1, -1))) for k in ks]) for a, b in plan.HEDGES]
# Outside stairs, foot to head, as the plan draws them.
STAIRS = {"arcade_front": (arcade.at(-8.6, 0, -8.9), arcade.at(-2, 0, -8.9)), "arcade_midway": (arcade.at(10.4, 0, 13.2), arcade.at(10.4, 0, 7.5)),
          "comet_east": (station.at(14.5, 0, 1.5), station.at(9, 0, 1.5)), "comet_south": (station.at(-5.5, 0, 11.5), station.at(-5.5, 0, 6)),
          "comet_north": (station.at(3, 0, -11.5), station.at(3, 0, -6)),
          "carousel_east": ((14, 0, 1.6), (7.2, 0, 0.6)), "carousel_west": ((-9.2, 0, -10.4), (-5, 0, -5.2))}

# What stands on or over the ground and is not a building: no spawns there.
CLEAR = [rock, stage, carousel, swings, *hedges, arcade.area(-2, 11.8, -10.2, 7.5), station.area(-9, 9, -6, 6),
         *(LineString([(a[0], a[2]), (b[0], b[2])]).buffer(2.2, cap_style="flat") for a, b in STAIRS.values())]
clear = unary_union(CLEAR)
masses = [Polygon(kiosk[n].area(-hx, hx, -hz, hz)) for n, (hx, hz) in kiosk_half.items()]


bays: list = []                                               # nothing is built into the edge


def edge(side):
    """The park's outline on one side ("north" the lake, "south" the Midway, "west" and "east" the gates),
    as (a, b) pairs of (x, z) points."""
    ring = np.array(outline.exterior.simplify(0.3).coords)

    def of(m):
        return "west" if m[0] < -38.4 else "east" if m[0] > 38.4 else "north" if m[1] < 0 else "south"
    return [(a, b) for a, b in zip(ring, ring[1:]) if of((a + b) / 2) == side]


# --- Props --------------------------------------------------------------------------------------------
# What stands in the park from godot/assets/props (tools/prop_library.py): (area, prop, x, y, z, yaw, scale).
props: list[tuple] = []


lamps: list[tuple] = []


def lamp(area_name, at, colour="#ffe2b0", energy=2.0, reach=7.0):
    """A light at (x, y, z) that throws no shadow. Draw the fitting it comes from too."""
    lamps.append((area_name, *(float(v) for v in at), linear(colour), energy, reach))


def prop_box(name):
    """A library prop's bounds, ((x0, y0, z0), (x1, y1, z1)), or None while nobody has built it yet."""
    path = REPO / "godot" / prop_library.res_path(name).removeprefix("res://") if name in prop_library.PROPS else None
    if path is None or not path.exists():
        return None
    data = json.loads(path.read_text())
    used = [data["accessors"][p["attributes"]["POSITION"]] for m in data["meshes"] for p in m["primitives"]]
    return np.min([a["min"] for a in used], 0), np.max([a["max"] for a in used], 0)


def place(area_name, name, at, yaw=0.0, solid="auto", scale=1.0):
    """Stand a library prop at the world point `at` = (x, y, z), turned `yaw` degrees anticlockwise seen from
    above (0: its front faces +z, south). `solid` is the surface it stops bullets and bodies with ("wood",
    "metal", "concrete", "glass"), as its bounding box; None for no collision (give a shape of your own with
    kit.hull or kit.solid where a box is wrong); "auto" makes only what is over 0.5 m tall solid."""
    bounds = prop_box(name)
    if bounds is None:
        print(f"  {area_name}: no prop called {name} yet, left out")
        return
    x, y, z = (float(v) for v in at)
    props.append((area_name, name, x, y, z, yaw, scale))
    (x0, y0, z0), (x1, y1, z1) = np.array(bounds) * scale
    if solid == "auto":
        solid = "wood" if y1 - y0 > 0.5 and min(x1 - x0, z1 - z0) > 0.12 else None
    if solid:
        c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        kit.hull([(x + c * u + s * w, y + v, z - s * u + c * w) for u in (x0, x1) for v in (y0, y1) for w in (z0, z1)], solid)


# --- Pieces used all over -----------------------------------------------------------------------------
def sign(text, at, facing, height, colour=WHITE, board=RED, pad=0.3, lit=True):
    """Letters on a board; `facing` is the way it faces."""
    facing = np.array([facing[0], 0.0, facing[1]]) / math.hypot(*facing)
    right = np.cross(UP, facing)
    shape = lettering(text, height, FONT)
    x0, y0, x1, y1 = shape.bounds
    at = np.asarray(at, float)
    if board:
        back = box(x0 - pad, y0 - pad, x1 + pad, y1 + pad)
        kit.plate(back.buffer(0.12), at, right, UP, shade(board, 0.6), depth=0.12)
        kit.plate(back, at + facing * 0.02, right, UP, board)
    kit.plate(shape, at + facing * 0.05, right, UP, colour, "glow" if lit else "paint")


def rail(points, y, colour=WHITE, solid=True):
    """A railing along (x, z) points at floor height `y`. Shots pass it; bodies do not."""
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        a, b = np.array([ax, y, az]), np.array([bx, y, bz])
        length = np.linalg.norm(b - a)
        if length < 0.05:
            continue
        for h, r in ((RAIL, 0.035), (0.6, 0.022), (0.2, 0.022)):
            kit.tube(a + UP * h, b + UP * h, r, colour=colour, sides=6, caps=False)
        for k in range(max(1, round(length / 1.6)) + 1):
            p = a + (b - a) * k / max(1, round(length / 1.6))
            kit.tube(p, p + UP * RAIL, 0.03, colour=colour, sides=6)
        if solid:
            side = np.cross(UP, b - a) / length * 0.05
            kit.hull([p + s + h for p in (a, b) for s in (side, -side) for h in (0 * UP, UP * RAIL)], "body")


def stairs(foot, head, width, y0, y1, colour=CREAM, nose=YELLOW, rails=(1, 1), skirt=BLUE):
    """Steps from (x, z) `foot` to `head`, solid to the ground, walked on as one slope."""
    foot, head = np.array([foot[0], 0, foot[1]], float), np.array([head[0], 0, head[1]], float)
    run = head - foot
    length = np.linalg.norm(run)
    ahead, side = run / length, np.cross(UP, run / length) * width / 2
    count = max(2, round((y1 - y0) / 0.17))
    rise = (y1 - y0) / count
    for k in range(count):
        a, b, y = foot + run * k / count, foot + run * (k + 1) / count, y0 + rise * (k + 1)
        kit.quad(a - side + UP * (y - rise), a + side + UP * (y - rise), a + side + UP * y, a - side + UP * y, shade(colour, 0.8), "paving", -ahead)
        kit.quad(a - side + UP * y, a + side + UP * y, b + side + UP * y, b - side + UP * y, colour, "paving", UP)
        kit.quad(a - side + UP * (y + .004), a + side + UP * (y + .004), a + side + ahead * .06 + UP * (y + .004), a - side + ahead * .06 + UP * (y + .004), nose, "paint", UP)
        for s in (side, -side):
            kit.quad(a + s + UP * y0, b + s + UP * y0, b + s + UP * y, a + s + UP * y, skirt, "plaster", s)
    kit.quad(head - side + UP * y0, head + side + UP * y0, head + side + UP * y1, head - side + UP * y1, skirt, "plaster", ahead)
    kit.hull([p + s for s in (side, -side) for p in (foot + UP * y0, head + UP * y0, head + UP * y1)], "concrete")
    for s, wanted in zip((side, -side), rails):
        if not wanted:
            continue
        s = s * (1 - 0.1 / (width / 2))
        a, b = foot + s + UP * y0, head + s + UP * y1
        for h, r in ((RAIL, .035), (.6, .022)):
            kit.tube(a + UP * h, b + UP * h, r, colour=WHITE, sides=6)
        for k in range(5):
            p = a + (b - a) * k / 4
            kit.tube(p, p + UP * RAIL, .03, colour=WHITE, sides=6)
        t = s / np.linalg.norm(s) * 0.05
        kit.hull([p + q + h for p in (a, b) for q in (t, -t) for h in (0 * UP, UP * RAIL)], "body")


def wall(f, side, half, y0, y1, colour, openings=(), a=None, b=None, material="plaster", thick=0.4, surface="concrete", band=None):
    """One wall of a building, `openings` (centre, width, bottom, top) cut through it."""
    hx, hz = half
    long = hx if side in "ns" else hz
    a, b = -long if a is None else a, long if b is None else b

    def piece(u0, u1, v0, v1):
        if u1 - u0 < 0.02 or v1 - v0 < 0.02:
            return
        if side in "ns":
            z = -hz if side == "n" else hz - thick
            args = (u0, u1, v0, v1, z, z + thick)
        else:
            x = -hx if side == "w" else hx - thick
            args = (x, x + thick, v0, v1, u0, u1)
        kit.block(f, *args, colour, material, surface)

    cuts = sorted({a, b, *(min(b, max(a, c + s * w / 2)) for c, w, *_ in openings for s in (-1, 1))})
    for u0, u1 in zip(cuts, cuts[1:]):
        m, y = (u0 + u1) / 2, y0
        for c, w, v0, v1 in sorted((o for o in openings if abs(m - o[0]) < o[1] / 2), key=lambda o: o[2]):
            piece(u0, u1, y, v0)
            y = v1
        piece(u0, u1, y, y1)
    # Painted frames round the openings.
    for c, w, v0, v1 in openings:
        for u0, u1, h0, h1 in ((c - w / 2 - .14, c - w / 2, v0, v1 + .14), (c + w / 2, c + w / 2 + .14, v0, v1 + .14), (c - w / 2, c + w / 2, v1, v1 + .14)):
            if side in "ns":
                z = -hz if side == "n" else hz - thick
                kit.block(f, u0, u1, h0, h1, z - .06, z + thick + .06, band or WHITE)
            else:
                x = -hx if side == "w" else hx - thick
                kit.block(f, x - .06, x + thick + .06, h0, h1, u0, u1, band or WHITE)


def awning(f, x0, x1, y, z, reach, colours, drop=0.55):
    """A striped awning along a frame's x, coming out toward -z."""
    n = max(2, round(abs(x1 - x0) / 0.5))
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        c = colours[k % len(colours)]
        q = [f.at(a, y, z), f.at(b, y, z), f.at(b, y - drop, z - reach), f.at(a, y - drop, z - reach)]
        kit.quad(*q, c, "canvas", UP)
        kit.quad(*[v - UP * .02 for v in q], shade(c, .75), "canvas", -UP)
        kit.quad(q[3], q[2], q[2] - UP * .22, q[3] - UP * .22, c, "canvas", f.way(0, -1))
        kit.quad(q[3], q[2], q[2] - UP * .22, q[3] - UP * .22, c, "canvas", f.way(0, 1))


def edge_frame(a, b, inside):
    """A frame along the edge a-b with -z pointing to `inside`'s side; returns it and the length."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    if np.dot([d[1], -d[0]], np.asarray(inside) - (a + b) / 2) < 0:
        a, b, d = b, a, -d
    m = (a + b) / 2
    return Frame(m[0], m[1], math.atan2(d[1], d[0])), float(np.hypot(*d))


def checks(f, room, hx, hz, one, two, y=0.004, size=1.0):
    kit.flat(room, y, one, "paint")
    for i in range(int(2 * hx / size)):
        for j in range(int(2 * hz / size)):
            if (i + j) % 2:
                kit.flat(f.area(-hx + i * size, -hx + (i + 1) * size, -hz + j * size, -hz + (j + 1) * size), y + .003, two, "paint")


def mass_at(x, z):
    """The plan's building over (x, z): one nobody goes into."""
    return min(masses, key=lambda m: m.distance(Point(x, z)))


def shop(at, name, colour, trim, high):
    """A building nobody goes into, plain: walls, cornice, windows, awnings, and its name (or None)."""
    mass = mass_at(*at)
    kit.extrude(mass, 0, 0.55, shade(trim, 0.75), "plaster")
    kit.extrude(mass, 0.55, high, colour, "plaster", ("#b9b3a6", "paving"))
    for y0, y1, out in ((high - 0.75, high - 0.6, 0.07), (high - 0.15, high + 0.12, 0.12)):
        kit.extrude(mass.buffer(out, join_style="mitre"), y0, y1, trim, "paint", under=True)
    kit.solid(mass, 0, high + 0.1, "concrete")
    kit.solid(mass, high + 0.1, 12, "body")
    signed = 0
    ring = list(mass.exterior.simplify(0.25).coords)
    edges = sorted(zip(ring, ring[1:]), key=lambda e: -math.dist(*e))
    for a, b in edges:
        length = math.dist(a, b)
        m = (np.array(a) + b) / 2
        n = np.array([b[1] - a[1], a[0] - b[0]]) / length
        if length < 2.4 or not walks.union(clear).buffer(-0.2).contains(Point(m + n * 0.9)):
            continue
        f, _ = edge_frame(a, b, m + n)
        bays_ = max(1, round(length / 3.4))
        for k in range(bays_):
            x = -length / 2 + length * (k + .5) / bays_
            w = length / bays_ * 0.5 - 0.35
            kit.block(f, x - w - .09, x + w + .09, .8, 2.5, -.05, .02, trim)
            kit.block(f, x - w, x + w, .9, 2.4, -.07, .02, "#4f86ad", "glass")
            panes = max(2, round(w / .55))
            for j in range(1, panes):
                u = x - w + 2 * w * j / panes
                kit.block(f, u - .03, u + .03, .9, 2.4, -.1, 0, trim)
            kit.block(f, x - w, x + w, 1.98, 2.04, -.1, 0, trim)
        if length > 3:
            awning(f, -length / 2 + .15, length / 2 - .15, 3.05, -.01, 0.95, (trim, WHITE))
        if name and signed < 2 and length > 3.4:
            size = min(0.62, 0.62 * (length - 1.0) / (0.62 * 0.5 * len(name)))
            sign(name, f.at(0, high - 1.35, -0.16), f.way(0, -1)[[0, 2]], size, WHITE, shade(trim, .85) if trim not in (WHITE, CREAM) else NAVY, 0.16)
            signed += 1


def bunting(lines):
    """Strings of flags, each from one (x, z) to another."""
    for a, b in lines:
        a, b = np.array([a[0], 4.7, a[1]]), np.array([b[0], 4.7, b[1]])
        n = int(np.linalg.norm(b - a) / .55)
        p = [a + (b - a) * k / n - UP * 1.9 * (k / n) * (1 - k / n) for k in range(n + 1)]
        for k, (u, v) in enumerate(zip(p, p[1:])):
            kit.tube(u, v, .012, colour=WHITE, sides=4, caps=False)
            m = (u + v) / 2
            for s in (1, -1):
                kit.faces([u, v, m - UP * .42], [np.cross(UP, b - a) / np.linalg.norm(b - a) * s] * 3, (RED, YELLOW, BLUE, GREEN, PINK)[k % 5], "canvas")


def cart(at, yaw, name, colour):
    f = Frame(*at, yaw)
    kit.block(f, -.85, .85, .35, 1.05, -.42, .42, colour, "paint")
    kit.block(f, -.9, .9, 1.05, 1.1, -.47, .47, STEEL)
    kit.block(f, -.8, -.1, 1.1, 1.65, -.36, .36, "#cfe8f5", "glass")
    for x in (-.8, .8):
        kit.tube(f.at(x, 1.1, 0), f.at(x, 2.25, 0), .025, colour=WHITE, sides=6)
    kit.cone(f.at(0, 0, 0)[[0, 2]], 2.2, 2.7, 1.25, .05, (colour, WHITE), sides=12)
    for x in (-.5, .5):
        for z in (-.46, .46):
            kit.tube(f.at(x, .3, z - .03), f.at(x, .3, z + .03), .3, colour=YELLOW, sides=14)
    kit.solid(f.area(-.88, .88, -.47, .47), 0, 1.1, "metal")
    for s in (-1, 1):
        sign(name, f.at(0, .72, .45 * s), f.way(0, s)[[0, 2]], .27, WHITE, None, lit=False)


def bumper_car(f, x, z, yaw, colour, y=0.0, solid=True):
    c = Frame(*f.at(x, 0, z)[[0, 2]], math.atan2(f.s, f.c) + yaw, y)
    body = Polygon([(1.0 * math.copysign(abs(math.cos(t)) ** .7, math.cos(t)), .62 * math.copysign(abs(math.sin(t)) ** .7, math.sin(t))) for t in np.linspace(0, 2 * math.pi, 20, endpoint=False)])
    place = lambda g: shapely.affinity.affine_transform(g, [c.c, -c.s, c.s, c.c, c.origin[0], c.origin[2]])  # noqa: E731
    kit.extrude(place(body.buffer(.1)), y + .1, y + .34, "#26282c", "paint", under=True)
    kit.extrude(place(body), y + .34, y + .62, colour, "paint")
    kit.extrude(place(body.intersection(box(.15, -1, 2, 1)).buffer(-.05)), y + .62, y + .86, shade(colour, 1.15), "paint")
    kit.extrude(place(box(-.85, -.42, -.6, .42)), y + .62, y + 1.05, "#2b2b30", "paint")
    kit.ball(c.at(.98, .5, 0), (.13, .13, .13), "#fff3b0")
    if solid:
        kit.solid(place(body.buffer(.1).convex_hull), y, y + .95, "metal")
    return c


def teddy(at, size, colour, facing):
    side = np.cross(UP, facing)
    kit.ball(at + UP * .36 * size, np.array((.3, .36, .3)) * size, colour, sides=8, rings=5)
    kit.ball(at + UP * .84 * size, .25 * size, colour, sides=8, rings=5)
    kit.ball(at + UP * .8 * size + facing * .2 * size, .1 * size, CREAM, sides=6, rings=4)
    for s in (-1, 1):
        kit.ball(at + UP * 1.04 * size + side * .19 * size * s, .09 * size, colour, sides=6, rings=4)
