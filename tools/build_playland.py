#!/usr/bin/env python3
"""Build Playland: godot/assets/maps/playland/park.gltf, its materials, and godot/scenes/playland.tscn.

    uv run --with numpy --with shapely --with mapbox-earcut --with matplotlib tools/build_playland.py

The walks, buildings, and markers come from the approved plan,
tools/map_blockout/playland_2026_12.py; this stands them up. It is the plain version of the
map, to run round before it is dressed: real heights, stairs, cover, collision, colours, and
the big rides, but no baked light, props, or fine detail yet.
"""

from __future__ import annotations

import math
import random
import sys
from pathlib import Path

import numpy as np
import shapely
import shapely.affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

REPO = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(REPO / "tools"), str(REPO / "tools/map_blockout")]

import carve  # noqa: E402
import playland_2026_12 as plan  # noqa: E402
import playland.scene as scene  # noqa: E402
from playland.kit import UP, Frame, Kit, lettering, polygons, shade  # noqa: E402

FONT = REPO / "godot/assets/fonts/BarlowCondensed-ExtraBold.ttf"
RED, YELLOW, BLUE, TEAL, PINK, ORANGE, PURPLE, GREEN, CREAM, WHITE, NAVY, STEEL = (
    "#e4312f", "#ffc928", "#2c7be5", "#19b5a5", "#ff6fa3", "#ff8a2b", "#8a4fd3", "#4fb34a", "#f6e7c8", "#f7f5ef", "#22355c", "#9aa4ad")
UPPER = 3.2     # upper floors, balconies, the carousel's top deck
DECK = 3.0      # Comet's platform
ROCK = 2.2      # Flume Rock's lookout
RAIL = 1.1
WORLD = Frame()
kit = Kit()
rng = random.Random(7)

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

bumpers, arcade, station, workshop = (
    Frame(*b.at, b.yaw) for b in (plan.bumpers, plan.arcade, plan.station, plan.workshop))
bumpers_box, arcade_box, station_box, workshop_box = (
    f.area(-b.half[0], b.half[0], -b.half[1], b.half[1])
    for f, b in ((bumpers, plan.bumpers), (arcade, plan.arcade), (station, plan.station), (workshop, plan.workshop)))
buildings = unary_union([bumpers_box, arcade_box, station_box, workshop_box])

# What stands over or beside the walks and needs the ground under it clear of buildings.
CLEAR = [
    arcade.area(9.2, 12.5, -9.2, 15.2),        # the balcony and its stair
    arcade.area(-13.5, -9.4, -7.7, -0.3),      # the clown
    workshop.area(-15.8, 5.4, -10.3, -7.3),    # the gantry and its stair
    station.area(-16.6, -10.8, -6.6, -1.9),    # Comet's west stair, clear of the track
]
rock_path = LineString([(-11.4, -21.6), (-9.8, -15.5), (-5.6, -12.0), (-3.9, -6.9)])
rock = unary_union([rock_path.buffer(2.0, cap_style="flat"), Point(-8, -14.5).buffer(3.6)])
clear = unary_union([*CLEAR, rock.buffer(0.05)])

masses = outline.difference(walks).difference(buildings).difference(clear)
masses = [m.simplify(0.08) for p in polygons(masses.buffer(-0.15).buffer(0.15)) for m in polygons(p) if m.area > 1.5]
hull = outline.convex_hull
# What fills the dents in the park's outline: ride houses, but game stalls and a stage along the Midway.
bays = [b for b in polygons(hull.difference(outline.buffer(0.02))) if b.area > 9 and b.centroid.y < 24]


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


# --- Ground --------------------------------------------------------------------------------------------------
def ground():
    kit.hull([(x, y, z) for x in (-75, 75) for z in (-75, 75) for y in (-1.5, 0)], "concrete")
    court = Point(1, 1)
    zones = [
        (court.buffer(13.5), None),
        (box(-50, 19.5, 50, 40), "#d98760"),                    # the Midway: warm brick red
        (box(12.4, -5, 50, 19.5), "#8f979d"),                   # the staff's side: grey
        (box(-50, -40, 50, -19.5), "#c9a878"),                  # Lakeside: boardwalk
        (box(-50, -60, 50, 60), "#e0c08a"),                     # the rest: pale gold
    ]
    left = outline.difference(unary_union(masses).buffer(-0.1))
    for zone, colour in zones:
        here, left = left.intersection(zone), left.difference(zone)
        if colour is None:
            for k, (r0, r1, tint) in enumerate(((0, 7.4, CREAM), (7.4, 8.0, RED), (8.0, 10.2, "#ffd98a"), (10.2, 10.7, TEAL), (10.7, 14, "#f2b8a0"))):
                kit.flat(here.intersection(court.buffer(r1, 32).difference(court.buffer(r0, 32))), 0, tint, "paving")
            for k in range(12):                                 # a sunburst, to the points of the court
                t = math.radians(30 * k)
                ray = Polygon([(1 + r * math.cos(t + s), 1 + r * math.sin(t + s)) for r, s in ((8.1, -.09), (10.1, 0), (8.1, .09))])
                kit.flat(ray.intersection(here), 0.006, ORANGE, "paving")
        else:
            wood = colour == "#c9a878"
            kit.flat(here, 0, "#dcbc8c" if wood else colour, "planks" if wood else "asphalt" if colour == "#8f979d" else "paving")
    kit.flat(area["room"].intersection(bumpers_box), 0.004, "#59636e", "paint")
    checks(arcade, arcade_box, 9.5, 8.5, "#3b2a63", "#6c4fb0")
    kit.flat(workshop_box, 0.004, "#a8adb0", "paving")
    # A painted trail down Main Street and the Midway, as parks lay to lead people round.
    for name, tint in (("mid", YELLOW), ("south", PINK), ("north", BLUE)):
        line = LineString(plan.LANES[name]).buffer(0.09)
        kit.flat(line.intersection(area["open"]).difference(court.buffer(10.8)), 0.007, tint, "paint")


def checks(f, room, hx, hz, one, two, y=0.004, size=1.0):
    kit.flat(room, y, one, "paint")
    for i in range(int(2 * hx / size)):
        for j in range(int(2 * hz / size)):
            if (i + j) % 2:
                kit.flat(f.area(-hx + i * size, -hx + (i + 1) * size, -hz + j * size, -hz + (j + 1) * size), y + .003, two, "paint")


# --- The shops: every building nobody goes into ---------------------------------------------------------------------
SHOPS = [  # where, name, wall, trim, height
    ((-27, -0.5), "CANDY SHOP", "#ff9ec4", WHITE, 5.4), ((-32.5, -14.5), "TICKETS", "#3f9be0", YELLOW, 4.9),
    ((18.5, -3.2), "GIFT SHOP", "#ffb347", TEAL, 5.2), ((33, -3), "PHOTOS", "#5cc9b8", ORANGE, 5.0),
    ((-14.5, 24.5), "TEDDY PRIZES", "#f2645a", YELLOW, 5.0), ((7.5, 16.5), "TOP DOG", "#ffd84d", RED, 5.4),
    ((-1.5, -15), "LOG FLUME", "#8d6bd1", CREAM, 5.6),
]


def shops():
    spare = [("#7fc4e8", WHITE), ("#f7c65b", RED), ("#8fd19e", ORANGE), ("#f29bb8", BLUE)]
    for i, mass in enumerate(masses):
        known = min(SHOPS, key=lambda s: mass.distance(Point(s[0])))
        near = mass.distance(Point(known[0])) < 1.2 and mass.area > 18
        name, colour, trim, high = known[1:] if near else (None, *spare[i % 4], 4.8 + 0.2 * (i % 3))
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
            if near and signed < 2 and length > 3.4:
                size = min(0.62, 0.62 * (length - 1.0) / (0.62 * 0.5 * len(name)))
                sign(name, f.at(0, high - 1.35, -0.16), f.way(0, -1)[[0, 2]], size, WHITE, shade(trim, .85) if trim not in (WHITE, CREAM) else NAVY, 0.16)
                signed += 1


def hot_dog(at, length, turn):
    """The Top Dog: a hot dog the length of a car, on the shop's roof."""
    f = Frame(at[0], at[2], turn, at[1])
    r = length * .13
    for z in (-r * .75, r * .75):
        kit.tube(f.at(-length * .4, 0, z), f.at(length * .4, 0, z), r, colour="#e0a04e", sides=16)
        for x in (-length * .4, length * .4):
            kit.ball(f.at(x, 0, z), r, "#e0a04e", sides=16)
    kit.tube(f.at(-length * .47, r * .75, 0), f.at(length * .47, r * .75, 0), r * .8, colour="#b83a22", sides=16)
    for x in (-length * .47, length * .47):
        kit.ball(f.at(x, r * .75, 0), r * .8, "#b83a22", sides=16)
    p = [f.at(-length * .45 + length * .9 * k / 48, r * 1.52, math.sin(k * .8) * r * .42) for k in range(49)]
    for a, b in zip(p, p[1:]):
        kit.tube(a, b, r * .17, colour="#ffd21f", sides=8)
    for x in (-length * .25, length * .25):
        kit.tube(f.at(x, -r * 2.1, 0), f.at(x, -r * .5, 0), .12, colour=STEEL)


# --- Buildings people go into --------------------------------------------------------------------------------------------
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


def bumper_cars():
    hx, hz = plan.bumpers.half
    f, side = bumpers, "#17a5a0"
    for s, o in (("n", [(-3, 8, 0, 2.9)]), ("s", [(2.5, 7, 0, 2.9)]), ("w", [(1, 3.5, 0, 2.9)]), ("e", [])):
        wall(f, s, (hx, hz), 0, 3.6, side, o, band=YELLOW)
    roof = f.area(-hx - .7, hx + .7, -hz - .7, hz + .7)
    kit.extrude(roof, 3.6, 4.25, RED, "paint", (WHITE, "canvas"), "metal", under=True)
    for k in range(9):                                       # stripes over the roof, and bulbs along its edge
        x = -hx - .7 + (2 * hx + 1.4) * (k + .25) / 9
        kit.flat(f.area(x, x + .95, -hz - .7, hz + .7), 4.26, RED, "canvas")
    for s, z in ((-1, -hz - .74), (1, hz + .74)):
        for k in range(23):
            kit.ball(f.at(-hx + 2 * hx * k / 22, 3.92, z), .09, "#fff2b8", "glow", 6, 4)
    sign("BUMPER CARS", f.at(2.5, 4.9, hz + .5), f.way(0, 1)[[0, 2]], .85, WHITE, BLUE)
    sign("BUMPER CARS", f.at(-3, 4.9, -hz - .5), f.way(0, -1)[[0, 2]], .85, WHITE, BLUE)
    for k, (x, z) in enumerate(((-5.5, -3.4), (-1.5, 1.8), (3.2, -3.6), (5.6, 4.4), (-5.4, 3.8))):
        yaw = (.4, -.7, 2.6, .2, 1.1)[k]
        c = bumper_car(f, x, z, yaw, (RED, YELLOW, BLUE, PINK, GREEN)[k])
        kit.tube(c.at(-.7, .9, 0), c.at(-.7, 3.6, 0), .03, colour=STEEL, sides=6)


def cabinet(f, x, z, face, colour, y=0.0):
    """An arcade machine, its screen toward `face` (+1 or -1 along x)."""
    x0, x1 = sorted((x, x + .74 * face))
    kit.block(f, x0, x1, y, y + 1.0, z - .38, z + .38, colour)
    kit.block(f, x, x + .5 * face, y + 1.0, y + 2.05, z - .38, z + .38, colour)
    kit.block(f, x + .5 * face, x + .52 * face, y + 1.12, y + 1.66, z - .3, z + .3, rng.choice(("#58e0ff", "#ff7ad1", "#a4ff6b", "#ffe45c")), "glow")
    kit.block(f, x + .5 * face, x + .56 * face, y + 1.78, y + 2.02, z - .38, z + .38, YELLOW, "glow")


def arcade_hall():
    hx, hz = plan.arcade.half
    f, tint, high = arcade, "#8f5bd6", 6.6
    wall(f, "w", (hx, hz), 0, high, tint, [(-4, 3.4, 0, 2.7), (4.5, 3.0, 3.6, 5.4)])
    wall(f, "n", (hx, hz), 0, high, tint, [(.5, 3, 0, 2.7), (5.5, 3.2, 4.2, 5.9), (.5, 2.4, 4.2, 5.9)])
    wall(f, "e", (hx, hz), 0, high, tint, [(3, 3, 0, 2.7), (-3, 2.6, UPPER, 5.8), (3.4, 3.0, 4.2, 5.8)])
    wall(f, "s", (hx, hz), 0, high, tint, [(-6, 3, 0, 2.7), (4, 4, 4.2, 5.9)])
    kit.extrude(arcade_box.buffer(.18, join_style="mitre"), high, high + .5, YELLOW, "paint", ("#b9b3a6", "paving"), "concrete", under=True)
    # Upstairs, with the stairwell cut out of it and a rail over the hall.
    floor = f.area(-2.4, hx - .4, -hz + .4, hz - .4).difference(f.area(.5, 8.2, 5.9, hz - .4))
    kit.extrude(floor, UPPER - .22, UPPER, "#efe3ff", "plaster", ("#7b5bb8", "paint"), "wood", under=True)
    stairs(f.at(8.1, 0, 7)[[0, 2]], f.at(.5, 0, 7)[[0, 2]], 2.0, 0, UPPER, rails=(0, 1), skirt=PURPLE)
    line = lambda *p: [tuple(f.at(x, 0, z)[[0, 2]]) for x, z in p]  # noqa: E731
    rail(line((-2.35, -hz + .4), (-2.35, hz - .4)), UPPER)
    rail(line((.6, 5.85), (hx - .4, 5.85)), UPPER)
    # Machines back to back between the hall and the back room.
    for z0, z1 in ((-8, 1.5), (5, 8)):
        n = round((z1 - z0) / .8)
        for k in range(n):
            z = z0 + (z1 - z0) * (k + .5) / n
            cabinet(f, -2.7, z, 1, rng.choice((RED, BLUE, TEAL, ORANGE, PINK)))
            cabinet(f, -2.7, z, -1, rng.choice((RED, BLUE, TEAL, ORANGE, PINK)))
        kit.solid(f.area(-3.44, -1.96, z0, z1), 0, 2.05, "metal")
    kit.block(f, -9.1, -8.2, 0, 1.05, 1, 5, TEAL, surface="wood")      # the prize counter
    for k in range(6):
        teddy(f.at(-8.65, 1.05, 1.5 + .6 * k), .5, (PINK, "#b57a45", YELLOW, "#8bd0ff", "#b57a45", RED)[k], f.way(1, 0))
    # The balcony, outside, over the food terrace.
    slab = f.area(hx, 12.2, -hz, hz)
    kit.extrude(slab, UPPER - .22, UPPER, YELLOW, "paint", ("#e9cfa4", "planks"), "wood", under=True)
    for z in (-hz + .2, -3, 2, hz - .2):
        kit.tube(f.at(12.0, 0, z), f.at(12.0, UPPER - .2, z), .11, colour=WHITE)
        kit.solid(Point(*f.at(12.0, 0, z)[[0, 2]]).buffer(.13, 2), 0, UPPER - .2, "metal")
    stairs(f.at(10.9, 0, hz + 5.9)[[0, 2]], f.at(10.9, 0, hz)[[0, 2]], 2.3, 0, UPPER, skirt=PURPLE)
    middle = np.array([1.0, 1.0])
    start = f.at(11.0, 0, -hz)[[0, 2]]
    way = (middle - start) / np.linalg.norm(middle - start)
    reach = np.linalg.norm(middle - start) - 7.05
    bridge = LineString([start - way * 1.4, start + way * reach]).buffer(1.15, cap_style="flat").difference(slab).difference(arcade_box)
    kit.extrude(bridge, UPPER - .22, UPPER, RED, "paint", ("#e9cfa4", "planks"), "wood", under=True)
    side = np.array([-way[1], way[0]]) * 1.1
    for s in (side, -side):
        kit_line = LineString([start + s - way * 1.4, start + s + way * reach]).difference(slab.buffer(.02))
        if not kit_line.is_empty:
            rail([tuple(p) for p in kit_line.coords], UPPER)
    open_ = bridge.buffer(.25)
    for part in (LineString(line((12.15, hz - .02), (12.15, -hz))), LineString(line((12.15, -hz + .03), (hx, -hz + .03)))):
        kept = part.difference(open_)
        for g in getattr(kept, "geoms", [kept]):
            if g.length > .3:
                rail([tuple(p) for p in g.coords], UPPER)
    sign("ARCADE", f.at(5.4, 7.75, -hz + .3), f.way(0, -1)[[0, 2]], 1.1, YELLOW, PURPLE)
    sign("ARCADE", f.at(hx - .1, 7.75, 0), f.way(1, 0)[[0, 2]], 1.3, YELLOW, PURPLE)
    clown(f, -hx, -4)


def clown(f, x, z):
    """The arcade's way in from the gate: a laughing clown's mouth."""
    out, right = f.way(-1, 0), np.cross(UP, f.way(-1, 0))
    at = f.at(x - .02, 0, z)
    face = shapely.affinity.scale(Point(0, 3.35).buffer(1, 24), 3.05, 3.3).intersection(box(-4, 0, 4, 9))
    mouth = box(-1.7, -1, 1.7, 1.75).union(shapely.affinity.scale(Point(0, 1.75).buffer(1, 16), 1.7, .95))
    lips = shapely.affinity.scale(mouth, 1.0, 1.0).buffer(.42).intersection(box(-4, 0, 4, 9))
    front = at + out * .75
    kit.plate(face.difference(mouth), front, right, UP, "#fff1e2", "paint", .75)
    kit.plate(lips.difference(mouth), front + out * .12, right, UP, RED, "paint", .14)
    for k in range(7):
        t = -1.2 + .4 * k
        kit.plate(box(t - .17, 0, t + .17, .34), front + out * .14 + UP * (2.72 + .42 * math.sqrt(max(0, 1 - (t / 1.72) ** 2)) - .36), right, UP, WHITE)
    for s in (-1, 1):
        c = front + right * 1.15 * s + UP * 4.75
        kit.ball(c, (.62, .85, .62), "#58b7ff")
        kit.ball(c + out * .3 - UP * .08, (.44, .62, .44), WHITE)
        kit.ball(c + out * .64 - UP * .15 - right * .08 * s, .2, "#15161a")
        kit.ball(front + right * 1.95 * s + UP * 3.05, (.5, .42, .3), "#ff9db5")
        for dx, dy, r in ((3.0, 4.1, .85), (3.25, 5.0, .8), (2.75, 5.85, .75), (3.6, 4.55, .6)):
            kit.ball(at + right * dx * s + UP * dy + out * .3, r, ORANGE, sides=10, rings=6)
    kit.ball(front + UP * 3.72 + out * .35, .52, RED, sides=16, rings=9)
    tip = at + out * .35 + UP * 8.9
    kit.tube(at + out * .35 + UP * 6.45, tip, 1.05, .08, BLUE, sides=18)
    kit.ball(tip, .3, YELLOW)
    for part in convex_mouth(face, mouth):
        p = [front + right * u + UP * v - out * d for u, v in part for d in (0, .75)]
        kit.hull(p, "wood")


def convex_mouth(face, mouth):
    """The clown's face round its mouth, in convex pieces to collide with (off its narrow chin)."""
    from playland.kit import convex_parts
    solid = face.difference(box(-1.75, -1, 1.75, 2.68)).simplify(.1)
    return [list(q.exterior.coords)[:-1] for p in polygons(solid) for q in convex_parts(p)]


def teddy(at, size, colour, facing):
    side = np.cross(UP, facing)
    kit.ball(at + UP * .36 * size, np.array((.3, .36, .3)) * size, colour, sides=8, rings=5)
    kit.ball(at + UP * .84 * size, .25 * size, colour, sides=8, rings=5)
    kit.ball(at + UP * .8 * size + facing * .2 * size, .1 * size, CREAM, sides=6, rings=4)
    for s in (-1, 1):
        kit.ball(at + UP * 1.04 * size + side * .19 * size * s, .09 * size, colour, sides=6, rings=4)


def comet():
    """The coaster's way in: a platform you climb from every side."""
    hx, hz = plan.station.half
    f = station
    kit.extrude(station_box, 0, DECK, "#f05a3c", "plaster", ("#ffd98a", "paving"), "concrete")
    kit.extrude(station_box.buffer(.12, join_style="mitre"), DECK - .3, DECK - .02, YELLOW, "paint", under=True)
    kit.extrude(station_box.buffer(.06, join_style="mitre"), 0, .4, NAVY, "plaster")
    ways = {"w": (-4.2, 4.0, 5.6), "e": (-3, 4.0, 5.4), "n": (-4, 4.0, 5.4), "s": (5, 4.0, 9.0)}
    for side, (at, width, run) in ways.items():
        far = {"w": (-hx - run, at), "e": (hx + run, at), "n": (at, -hz - run), "s": (at, hz + run)}[side]
        near = {"w": (-hx, at), "e": (hx, at), "n": (at, -hz), "s": (at, hz)}[side]
        stairs(f.at(far[0], 0, far[1])[[0, 2]], f.at(near[0], 0, near[1])[[0, 2]], width, 0, DECK, skirt="#f05a3c")
    for side, (at, width, _) in ways.items():
        long = hx if side in "ns" else hz
        gaps = [(at - width / 2, at + width / 2)] + ([(-1.3, 1.3)] if side in "we" else [])
        cuts = [-long + .1, *sorted(v for g in gaps for v in g), long - .1]
        for a, b in zip(cuts[::2], cuts[1::2]):
            if b - a > .3:
                edge = hx - .1 if side == "e" else -hx + .1 if side == "w" else hz - .1 if side == "s" else -hz + .1
                p = [(edge, a), (edge, b)] if side in "we" else [(a, edge), (b, edge)]
                rail([tuple(f.at(x, 0, z)[[0, 2]]) for x, z in p], DECK)
        if side in "we":                                   # where the track leaves: a bar across, bodies stop, shots do not
            edge = hx if side == "e" else -hx
            kit.solid(f.area(edge - .05, edge + .05, -1.3, 1.3), DECK, DECK + 2.6, "body")
    # The train that never left: four cars, nose to tail.
    for k in range(4):
        x0 = -5.9 + 3.1 * k
        tint = (RED, YELLOW, RED, BLUE)[k]
        kit.block(f, x0, x0 + 2.9, DECK + .3, DECK + .95, -.85, .85, tint)
        for seat in (.35, 1.55):
            kit.block(f, x0 + seat, x0 + seat + .28, DECK + .95, DECK + 1.75, -.78, .78, "#25262b")
        if k == 0:
            kit.ball(f.at(x0, DECK + .65, 0), (.75, .4, .8), tint)
    kit.solid(f.area(-6.3, 6.4, -.9, .9), DECK, DECK + 1.72, "metal")
    # The flower bed under the track, where the queue used to turn.
    bed = f.area(-15.6, -hx, -1.9, 1.7)
    kit.extrude(bed, 0, .9, WHITE, "plaster", ("#6b4a30", "rock"), "concrete")
    for k in range(70):
        c = f.at(-15.4 + 4.2 * rng.random(), .9, -1.7 + 3.2 * rng.random())
        kit.ball(c + UP * .06, (.2, .16, .2), "#4f9447", "grass", 6, 4)
        kit.ball(c + UP * .25, .09, rng.choice((RED, YELLOW, PINK, WHITE, PURPLE)), sides=6, rings=4)
    # A roof over it on six posts.
    for x in (-7.5, 0, 7.5):
        for z in (-3.2, 3.2):
            kit.tube(f.at(x, DECK, z), f.at(x, DECK + 3.5, z), .13, colour=WHITE)
            kit.solid(Point(*f.at(x, 0, z)[[0, 2]]).buffer(.14, 2), DECK, DECK + 3.5, "metal")
    curve = [(3.9 * math.cos(math.pi * k / 10), 3.5 + 1.5 * math.sin(math.pi * k / 10)) for k in range(11)]
    for k, ((z0, y0), (z1, y1)) in enumerate(zip(curve, curve[1:])):
        for j in range(9):
            a, b = -8.4 + 16.8 * j / 9, -8.4 + 16.8 * (j + 1) / 9
            q = [f.at(a, DECK + y0, z0), f.at(b, DECK + y0, z0), f.at(b, DECK + y1, z1), f.at(a, DECK + y1, z1)]
            tint = (BLUE, WHITE)[j % 2]
            up = np.array([0, 1, 0]) * .5 + f.way(0, (z0 + z1) / 2) * .2
            kit.quad(*q, tint, "canvas", up)
            kit.quad(*[v - UP * .03 for v in q], shade(tint, .8), "canvas", -up)
    kit.solid(f.area(-8.4, 8.4, -3.9, 3.9), DECK + 3.6, DECK + 4.4, "metal")
    sign("COMET", f.at(-8.55, DECK + 4.3, 0), f.way(-1, 0)[[0, 2]], 1.5, YELLOW, BLUE)
    sign("COMET", f.at(-4.0, 1.55, hz + .08), f.way(0, 1)[[0, 2]], 1.2, YELLOW, NAVY)
    sign("RIDE ENTRANCE", f.at(5.6, 1.55, -hz - .08), f.way(0, -1)[[0, 2]], .8, WHITE, NAVY)


def bumper_workshop():
    hx, hz = plan.workshop.half
    f, tint, high = workshop, "#4a9ae8", 6.2
    wall(f, "w", (hx, hz), 0, high, tint, [(2, 5, 3.4, 4.9)], surface="metal")
    wall(f, "n", (hx, hz), 0, high, tint, [(-3, 4.5, 0, 2.75), (-7.6, 1.8, UPPER, 5.6)], surface="metal", band=ORANGE)
    wall(f, "e", (hx, hz), 0, high, tint, [(-3.5, 3.5, 0, 2.9), (3.5, 4, 3.4, 4.9)], surface="metal", band=ORANGE)
    wall(f, "s", (hx, hz), 0, high, tint, [(3, 3.5, 0, 2.9), (-4, 5, 3.4, 4.9)], surface="metal", band=ORANGE)
    kit.extrude(workshop_box.buffer(.2, join_style="mitre"), high, high + .45, ORANGE, "paint", ("#9aa4ad", "paint"), "metal", under=True)
    # A loft in the corner, and its door onto the gantry.
    loft = f.area(-hx + .4, -4.4, -hz + .4, -3.4)
    kit.extrude(loft, UPPER - .2, UPPER, ORANGE, "paint", ("#e9cfa4", "planks"), "wood", under=True)
    foot, head = f.at(-8.0, 0, 3.0)[[0, 2]], f.at(-8.0, 0, -3.4)[[0, 2]]
    stairs(foot, head, 2.0, 0, UPPER, rails=(1, 1), skirt=ORANGE)
    rail([tuple(f.at(x, 0, z)[[0, 2]]) for x, z in ((-7.0, -3.45), (-4.45, -3.45), (-4.45, -hz + .4))], UPPER)
    slab = f.area(-9.5, 5, -10.1, -hz)
    kit.extrude(slab, UPPER - .22, UPPER, ORANGE, "paint", ("#aab2b8", "paint"), "metal", under=True)
    stairs(f.at(-15.3, 0, -8.8)[[0, 2]], f.at(-9.5, 0, -8.8)[[0, 2]], 2.3, 0, UPPER, skirt=ORANGE)
    rail([tuple(f.at(x, 0, z)[[0, 2]]) for x, z in ((-9.5, -10.05), (4.95, -10.05), (4.95, -hz))], UPPER, YELLOW)
    for x in (-9.2, -5.8, 0, 4.7):
        kit.tube(f.at(x, 0, -9.95), f.at(x, UPPER - .2, -9.95), .1, colour=ORANGE)
        kit.solid(Point(*f.at(x, 0, -9.95)[[0, 2]]).buffer(.12, 2), 0, UPPER - .2, "metal")
    sign("BUMPER CAR WORKSHOP", f.at(1.2, 5.45, -hz - .1), f.way(0, -1)[[0, 2]], .62, WHITE, NAVY)
    # One car up on the lift, others in line for paint, and tins on the bench they come from.
    for x in (-2.6, 1.6):
        kit.block(f, x - .12, x + .12, 0, 2.3, 1.25, 1.5, YELLOW)
    kit.block(f, -3.0, 2.0, 1.15, 1.27, -.9, 1.25, STEEL)
    bumper_car(f, -1.4, .1, .1, TEAL, 1.27, False)
    bumper_car(f, .9, .1, -.1, "#c9c4b8", 1.27, False)
    kit.solid(f.area(-3.0, 2.0, -.9, 1.5), 1.1, 2.25, "metal")
    kit.solid(f.area(-2.75, -2.45, 1.25, 1.5), 0, 1.1, "metal")
    kit.solid(f.area(1.45, 1.75, 1.25, 1.5), 0, 1.1, "metal")
    for k, tint_ in enumerate(("#c9c4b8", PINK, "#c9c4b8")):
        bumper_car(f, -7.9 + 2.5 * k, 6.1, math.pi / 2, tint_)
    kit.block(f, 5.4, 9.0, 0, .95, 6.3, 7.0, "#b98a55", "planks", "wood")
    for k in range(9):
        c = f.at(5.7 + .36 * k, .95, 6.65)
        kit.tube(c, c + UP * .24, .1, colour=(RED, BLUE, YELLOW, PINK, GREEN)[k % 5], sides=10)


# --- The middle ----------------------------------------------------------------------------------------------------------------
def carousel():
    cx, cz = 1.0, 1.0
    ring = lambda r0, r1, n=32: Point(cx, cz).buffer(r1, n // 4).difference(Point(cx, cz).buffer(r0, n // 4) if r0 else Polygon())  # noqa: E731
    at = lambda r, a, y=0.0: np.array([cx + r * math.cos(a), y, cz + r * math.sin(a)])  # noqa: E731
    kit.extrude(ring(0, 7.2), 0, .1, RED, "paint", ("#e9cfa4", "planks"), "wood")
    # The drum: a stair winds up inside it, from the opening on the south side.
    inner, outer, a0, turn = 1.15, 3.2, math.radians(115), math.radians(205)
    kit.extrude(ring(0, inner, 24), 0, UPPER + 4.2, "#fff1c9", "paint", surface="metal")
    for k in range(12):
        a = 2 * math.pi * k / 12
        mirror = [at(inner + .02, a + s, y) for s, y in ((-.18, .5), (.18, .5), (.18, 2.7), (-.18, 2.7))]
        kit.quad(*mirror, "#cfe8f5", "glass", at(1, a) - (cx, 0, cz))
    steps = 19
    for k in range(steps):
        t0, t1 = a0 + turn * k / steps, a0 + turn * (k + 1) / steps
        y0, y = .1 + (UPPER - .1) * k / steps, .1 + (UPPER - .1) * (k + 1) / steps
        q = [at(r, t, y) for r, t in ((inner, t0), (outer - .1, t0), (outer - .1, t1), (inner, t1))]
        kit.quad(*q, CREAM, "paving", UP)
        kit.quad(at(inner, t0, y0), at(outer - .1, t0, y0), at(outer - .1, t0, y), at(inner, t0, y), YELLOW, "paint", at(1, t0 - 1.57) - (cx, 0, cz))
        kit.hull([at(r, t, h) for r in (inner, outer - .1) for t, top in ((t0, y0), (t1, y)) for h in (0, top)], "wood")
    tail = a0 + turn
    kit.quad(*[at(r, tail, y) for r, y in ((inner, 0), (outer, 0), (outer, UPPER), (inner, UPPER))], YELLOW, "paint", at(1, tail + 1.57) - (cx, 0, cz))
    n = 36
    for k in range(n):                                          # the drum's wall, open where the stair starts
        t0, t1 = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        into = ((t0 + t1) / 2 - (a0 - math.radians(72))) % (2 * math.pi)
        low = 2.45 if into < math.radians(80) else 0
        tint = (PINK, "#ffe9a8")[k // 3 % 2]
        for r, s in ((outer, 1), (outer - .1, -1)):
            kit.quad(at(r, t0, low), at(r, t1, low), at(r, t1, UPPER - .2), at(r, t0, UPPER - .2), tint, "paint", (at(1, (t0 + t1) / 2) - (cx, 0, cz)) * s)
        kit.hull([at(r, t, y) for r in (outer - .1, outer) for t in (t0, t1) for y in (low, UPPER - .2)], "wood")
    # The top deck, a rail round it, and one round the stairwell but where the stair comes up.
    deck = ring(outer - .1, 7.2)
    kit.extrude(deck, UPPER - .22, UPPER, RED, "paint", ("#e9cfa4", "planks"), "wood", under=True)
    f = arcade
    start = f.at(11.0, 0, -plan.arcade.half[1])[[0, 2]]
    bridge = math.atan2(start[1] - cz, start[0] - cx)
    away = lambda a, b: abs((a - b + math.pi) % (2 * math.pi) - math.pi)  # noqa: E731
    for r, count, skip, half in ((7.1, 40, bridge, 1.35 / 7.1), (outer + .02, 24, tail, .42)):
        for k in range(count):
            t0, t1 = 2 * math.pi * k / count, 2 * math.pi * (k + 1) / count
            if away((t0 + t1) / 2, skip) > half:
                rail([tuple(at(r, t)[[0, 2]]) for t in (t0, t1)], UPPER, YELLOW)
    posts = [math.radians(20 + 45 * k) for k in range(8)]
    for a in posts:
        for y0, y1 in ((.1, UPPER - .2), (UPPER, UPPER + 3.0)):
            kit.tube(at(6.95, a, y0), at(6.95, a, y1), .085, colour="#ffd24a", sides=8)
        kit.solid(Point(*at(6.95, a)[[0, 2]]).buffer(.1, 2), .1, UPPER + 3.0, "metal")
    # The canopy.
    kit.cone((cx, cz), UPPER + 3.0, UPPER + 5.6, 8.0, .5, (RED, WHITE), sides=32)
    for k in range(32):
        t0, t1 = 2 * math.pi * k / 32, 2 * math.pi * (k + 1) / 32
        for s in (1, -1):
            kit.quad(at(8, t0, UPPER + 3), at(8, t1, UPPER + 3), at(8, t1, UPPER + 2.35), at(8, t0, UPPER + 2.35), (YELLOW, BLUE)[k // 2 % 2], "paint", (at(1, t0) - (cx, 0, cz)) * s)
        kit.ball(at(8.05, t0, UPPER + 2.35), .1, "#fff2b8", "glow", 6, 4)
    kit.tube((cx, UPPER + 5.4, cz), (cx, UPPER + 7.4, cz), .06, colour="#ffd24a")
    kit.ball((cx, UPPER + 5.7, cz), .5, "#ffd24a")
    kit.quad((cx, UPPER + 7.4, cz), (cx + 1.5, UPPER + 7.1, cz + .3), (cx + 1.5, UPPER + 6.8, cz + .3), (cx, UPPER + 6.5, cz), RED, "canvas")
    kit.quad((cx, UPPER + 7.4, cz), (cx + 1.5, UPPER + 7.1, cz + .3), (cx + 1.5, UPPER + 6.8, cz + .3), (cx, UPPER + 6.5, cz), RED, "canvas", (0, 0, -1))
    coats = (WHITE, "#f3c98b", "#7d5236", "#3a3f4b", "#e8e0ff", "#d98a5a")
    for i, a in enumerate((20, 110, 200, 290)):
        for k in range(3):
            horse(at(6.15, math.radians(a + 8 + 16 * k), .1), math.radians(a + 8 + 16 * k) + math.pi / 2, coats[(3 * i + k) % 6], (RED, BLUE, TEAL, PURPLE, ORANGE)[(i + 2 * k) % 5], .12 * (k % 2))


def horse(at, yaw, coat, saddle, lift):
    f = Frame(at[0], at[2], yaw, at[1] + lift)
    turn = lambda pitch: np.column_stack([f.way(math.cos(pitch), 0) + UP * math.sin(pitch), np.array([0, math.cos(pitch), 0]) - f.way(math.sin(pitch), 0), f.way(0, 1)])  # noqa: E731
    dark = shade(coat, .55)
    kit.ball(f.at(0, .95, 0), (.62, .28, .23), coat, turn=turn(0))
    kit.ball(f.at(.38, 1.0, 0), (.26, .3, .22), coat, turn=turn(0))
    kit.tube(f.at(.42, 1.02, 0), f.at(.82, 1.58, 0), .2, .1, coat, sides=10)              # neck
    kit.ball(f.at(.84, 1.58, 0), (.15, .13, .1), coat, turn=turn(0))
    kit.tube(f.at(.86, 1.6, 0), f.at(1.12, 1.3, 0), .115, .07, coat, sides=8)              # face, down to the muzzle
    kit.ball(f.at(1.12, 1.3, 0), (.085, .075, .07), dark, sides=8, rings=5)
    for z in (-.065, .065):
        kit.tube(f.at(.8, 1.66, z), f.at(.8, 1.83, z * 1.3), .042, .005, coat, sides=6)    # ears
        kit.ball(f.at(.93, 1.57, z * 1.45), .024, "#15161a", sides=6, rings=4)
        kit.tube(f.at(.99, 1.54, z * 1.3), f.at(.66, 1.12, z * 2.6), .014, colour=saddle, sides=4)   # reins
    for k in range(6):                                                                      # mane, blowing back
        t = k / 5
        kit.ball(f.at(.76 - .36 * t, 1.68 - .5 * t, 0), (.17, .075, .05), dark, sides=7, rings=5, turn=turn(.25))
    kit.tube(f.at(-.58, 1.05, 0), f.at(-.86, .98, 0), .07, .09, dark, sides=7)
    kit.tube(f.at(-.86, .98, 0), f.at(-.98, .5, 0), .09, .02, dark, sides=7)
    kit.ball(f.at(-.04, 1.19, 0), (.27, .07, .235), saddle, turn=turn(0))
    kit.ball(f.at(-.27, 1.27, 0), (.06, .11, .17), saddle, turn=turn(0))
    kit.ball(f.at(.5, 1.0, 0), (.08, .2, .235), saddle, sides=10, turn=turn(.35))            # breast strap
    for x, knee, hoof in ((.42, (.78, .72), (.62, .4)), (.38, (.62, .6), (.72, .28)), (-.42, (-.52, .62), (-.82, .42)), (-.46, (-.62, .58), (-.6, .25))):
        z = .13 if hoof[1] > .35 else -.13
        kit.tube(f.at(x, .85, z), f.at(knee[0], knee[1], z), .08, .055, coat, sides=6)
        kit.tube(f.at(knee[0], knee[1], z), f.at(hoof[0], hoof[1], z), .055, .05, coat, sides=6)
    kit.tube(f.at(0, -lift, 0), f.at(0, 3.0 - lift - .1, 0), .03, colour="#ffd24a", sides=8)
    body = f.area(-.75, .95, -.25, .25)
    kit.solid(body, at[1] + .25, at[1] + 1.5, "wood")


def flume_rock():
    """The log flume's hill: a bank of rock from Lakeside, a lookout, and a bank down to the Court."""
    tints = ("#b98a63", "#a87a55", "#c79a70")
    centre = np.array([-8.0, -14.5])
    kit.extrude(Point(*centre).buffer(3.6, 5), 0, ROCK, tints[0], "rock", ("#d9b98c", "rock"), "concrete")
    ends = []
    for a, b in (((-11.6, -22.0), (-9.5, -17.0)), ((-3.6, -6.7), (-5.7, -12.2))):
        a, b = np.array(a), np.array(b)
        way = (b - a) / np.linalg.norm(b - a)
        side = np.array([-way[1], way[0]]) * 2.0
        top = b + way * .9
        p = [(*(a + side), 0), (*(a - side), 0), (*(b + side), ROCK), (*(b - side), ROCK), (*(top + side), ROCK), (*(top - side), ROCK)]
        p = [np.array([x, y, z]) for x, z, y in p]
        kit.quad(p[0], p[1], p[3], p[2], "#d9b98c", "rock", UP)
        kit.quad(p[2], p[3], p[5], p[4], "#d9b98c", "rock", UP)
        for i, j, k in ((0, 2, 4), (1, 3, 5)):
            foot = [v * (1, 0, 1) for v in (p[i], p[j], p[k])]
            out = (p[0] - p[1]) * (1 if i == 0 else -1)
            kit.quad(foot[0], foot[1], p[j], p[i], tints[1], "rock", out)
            kit.quad(foot[1], foot[2], p[k], p[j], tints[1], "rock", out)
        kit.hull([*p, *[v * (1, 0, 1) for v in p[2:]]], "concrete")
        ends.append((a, b, side))
    # Boulders along the banks' open sides, sunk into the ground.
    for a, b, side in ends:
        for s in (1, -1):
            for k in range(4):
                c = a + (b - a) * (k + .4) / 4 + side * s * 1.12
                if walks.difference(clear).buffer(-.1).contains(Point(*c)) and k == 0:
                    continue
                r = .55 + .14 * k
                kit.ball((c[0], .1 + .22 * k, c[1]), (r, r * 1.05, r * .9), rng.choice(tints), "rock", 7, 5)
    ring = [centre + 3.45 * np.array([math.cos(t), math.sin(t)]) for t in np.linspace(0, 2 * math.pi, 25)]
    banks = unary_union([LineString([a, b + (b - a) * .3]).buffer(2.0, cap_style="flat") for a, b, _ in ends])
    for p, q in zip(ring, ring[1:]):
        if not banks.contains(Point(*((p + q) / 2))):
            rail([tuple(p), tuple(q)], ROCK, "#8a5a34")
    # The flume itself: a trough on trestles from the shop's roof, over the lookout's shoulder to the lake.
    path = [(-1.0, 6.4, -13.0), (-3.0, 6.6, -18.0), (-3.5, 6.2, -24), (-3.8, 3.2, -31.5)]
    for a, b in zip(path, path[1:]):
        a, b = np.array(a), np.array(b)
        side = np.cross(UP, b - a)
        side = side / np.linalg.norm(side) * .8
        kit.quad(a - side, a + side, b + side, b - side, "#4db3d9", "paint", UP)
        kit.quad(a - side - UP * .15, a + side - UP * .15, b + side - UP * .15, b - side - UP * .15, "#8a5a34", "planks", -UP)
        for s in (side, -side):
            kit.quad(a + s - UP * .15, b + s - UP * .15, b + s + UP * .5, a + s + UP * .5, "#a86f3f", "planks", s)
            kit.quad(a + s - UP * .15, b + s - UP * .15, b + s + UP * .5, a + s + UP * .5, "#a86f3f", "planks", -s)


# --- Along the edges ----------------------------------------------------------------------------------------------------------------
def boundary():
    """Every side of the park ends at something: the lake's rail, game stalls, or the park's wall."""
    ring = outline.exterior
    pts = np.array(ring.coords)
    centre = np.array(outline.centroid.coords[0])
    for a, b in zip(pts, pts[1:]):                              # nobody leaves; shots may
        n = np.array([b[1] - a[1], a[0] - b[0]])
        n = n / (np.linalg.norm(n) or 1)
        if outline.contains(Point((a + b) / 2 + n * .05)):
            n = -n
        kit.hull([(p[0], y, p[1]) for p in (a, b, a + n * .3, b + n * .3) for y in (0, 12)], "body")
    stage = box(.2, 26, 15.8, 32.4)
    corners = np.array(ring.simplify(.35).coords)
    stall = 0
    names = ["RING TOSS", "DUCK HOOK", "BALLOON DARTS", "HIGH STRIKER", "POPCORN", "WATER RACE", "MILK BOTTLES", "HOOPS"]
    for a, b in zip(corners, corners[1:]):
        m, length = (a + b) / 2, math.dist(a, b)
        if length < .3 or stage.contains(Point(*m)) or any(b.distance(Point(*m)) < .4 for b in bays):
            continue
        inward = np.array([-(b - a)[1], (b - a)[0]]) / length
        if not outline.contains(Point(*(m + inward * .3))):
            inward = -inward
        f, _ = edge_frame(a, b, m + inward)
        if m[1] < -19.5:
            rail([tuple(a), tuple(b)], 0, WHITE, solid=False)
        elif m[1] > 20.5 and length > 3:
            count = max(1, round(length / 4.4))
            for k in range(count):
                x0, x1 = -length / 2 + length * k / count, -length / 2 + length * (k + 1) / count
                game_stall(f, x0 + .06, x1 - .06, names[stall % 8], (RED, BLUE, TEAL, ORANGE, PURPLE, PINK)[stall % 6])
                stall += 1
        else:
            count = max(1, round(length / 2.2))
            for k in range(count):
                x0, x1 = -length / 2 + length * k / count, -length / 2 + length * (k + 1) / count
                kit.block(f, x0, x1, 0, 3.4, 0, .25, ("#ff8fb3", "#ffd35c", "#6fc7ea", "#8ed08a")[k % 4], "plaster", "wood")
            kit.block(f, -length / 2 - .05, length / 2 + .05, 3.4, 3.6, -.08, .33, WHITE)
            kit.block(f, -length / 2, length / 2, 0, .35, -.05, .02, NAVY)
    bandstand()
    # The buildings in the bays between the walks.
    for i, bay in enumerate(sorted(bays, key=lambda p: -p.area)):
        c = np.array(bay.centroid.coords[0])
        lake = c[1] < -20
        colour, trim, high = (("#e9f1f7", BLUE, 4.6), ("#ff7f6a", YELLOW, 5.2), ("#5cc9b8", WHITE, 4.8), ("#f7c65b", RED, 4.8))[0 if lake else 1 + i % 3]
        kit.extrude(bay, 0, high, colour, "plaster", ("#b9b3a6", "paving"), "concrete")
        kit.extrude(bay.buffer(.1, join_style="mitre"), high - .2, high + .15, trim, "paint", under=True)
        kit.extrude(bay.buffer(.05, join_style="mitre"), 0, .5, shade(trim, .8), "plaster")
        ring_ = list(bay.exterior.simplify(.3).coords)
        a, b = max(zip(ring_, ring_[1:]), key=lambda e: math.dist(*e) if outline.distance(Point((np.array(e[0]) + e[1]) / 2)) < .4 else 0)
        f, length = edge_frame(a, b, centre)
        name = "DROP TOWER" if lake else "TOILETS"
        sign(name, f.at(0, 3.3, -.2), f.way(0, -1)[[0, 2]], .7, WHITE, trim if trim != WHITE else NAVY)


def bandstand():
    """A shell-backed stage on the Midway's far side, low enough to step onto."""
    kit.extrude(box(1.6, 26.9, 14.4, 31.6), 0, .42, BLUE, "paint", ("#e9cfa4", "planks"), "wood")
    for x0, x1 in ((.4, 1.6), (14.4, 15.6)):
        kit.extrude(box(x0, 26.3, x1, 32.3), 0, 4.4, YELLOW, "plaster", surface="concrete")
    n = 10
    for k in range(n):
        t0, t1 = math.pi * k / n, math.pi * (k + 1) / n
        for r, s, tint in ((6.5, -1, (RED, WHITE)[k % 2]), (6.7, 1, BLUE)):
            q = [(8 + r * math.cos(t), y, 31.6 + d) for t, y, d in ((t0, .4 + 5.4 * math.sin(t0), 0), (t1, .4 + 5.4 * math.sin(t1), 0), (t1, .4 + 5.4 * math.sin(t1), -3.2), (t0, .4 + 5.4 * math.sin(t0), -3.2))]
            m = (t0 + t1) / 2
            kit.quad(*q, tint, "paint", (math.cos(m) * s, math.sin(m) * s, 0))
        kit.quad((8, .4, 31.6), (8, .4, 31.6), *[(8 + 6.6 * math.cos(t), .4 + 5.4 * math.sin(t), 31.6) for t in (t0, t1)], (YELLOW, ORANGE)[k % 2], "paint", (0, 0, -1))
    kit.solid(box(1.6, 31.6, 14.4, 32.0), 0, 6, "wood")
    sign("PLAYLAND LIVE", (8, 6.1, 28.2), (0, -1), .8, YELLOW, NAVY)


def game_stall(f, x0, x1, name, colour):
    """A stall behind the edge: a counter, prizes on the back wall, an awning, a name."""
    deep = 2.4
    kit.block(f, x0, x1, 0, 1.0, 0, .45, colour, "paint", "wood")
    kit.block(f, x0, x1, 1.0, 1.07, -.06, .5, WHITE)
    kit.block(f, x0, x1, 0, 3.5, deep, deep + .15, shade(colour, .75), "plaster", "wood")
    for x in (x0, x1 - .12):
        kit.block(f, x, x + .12, 0, 3.5, .1, deep, WHITE, "plaster", "wood")
    kit.block(f, x0 - .05, x1 + .05, 3.4, 3.6, -.1, deep + .15, colour, "paint")
    awning(f, x0, x1, 3.35, -.1, .9, (colour, WHITE), .45)
    width = x1 - x0
    sign(name, f.at((x0 + x1) / 2, 4.05, -.05), f.way(0, -1)[[0, 2]], min(.5, .5 * (width - .6) / (.5 * .5 * len(name))), WHITE, colour, .14)
    for row in range(2):
        for k in range(int(width / .75)):
            at = f.at(x0 + .55 + .75 * k, 1.25 + .85 * row, deep - .28)
            if name in ("BALLOON DARTS", "WATER RACE"):
                kit.ball(at + UP * .3, .26, rng.choice((RED, YELLOW, BLUE, PINK, GREEN)), sides=8, rings=6)
            else:
                teddy(at, .62, rng.choice((PINK, "#b57a45", "#8bd0ff", YELLOW, WHITE)), f.way(0, -1))


def furniture():
    """What stands on the walks, each against an edge and there for a reason."""
    for z, tint in ((13.6, RED), (17.6, BLUE), (21.6, GREEN)):   # lunch, left on the terrace by Top Dog's hatch
        c = np.array([-.75, 0, z])
        kit.tube(c, c + UP * .74, .06, colour=STEEL)
        kit.tube(c + UP * .72, c + UP * .78, .62, colour=WHITE, sides=18)
        kit.tube(c + UP * .78, c + UP * 2.5, .03, colour=STEEL, sides=6)
        kit.cone((c[0], c[2]), 2.15, 2.75, 1.35, .05, (tint, WHITE), sides=12)
        kit.solid(Point(c[0], c[2]).buffer(.62, 2), 0, .78, "wood")
        for a in (.6, 2.7, 4.4):
            s = c + np.array([math.cos(a), 0, math.sin(a)]) * .95
            kit.tube(s, s + UP * .45, .19, .17, tint, sides=10)
        kit.ball(c + (.2, .86, .1), (.14, .06, .06), "#b83a22")
        kit.tube(c + (-.2, .78, .15), c + (-.2, .98, .15), .045, .055, RED, sides=8)
    cart((-14.2, 2.0), -.65, "POPCORN", RED)
    cart((15.2, 5.4), 2.75, "HOT DOGS", ORANGE)
    # The gate people came in by, and the staff's behind Red.
    for z in (-13.5, 1.5):
        kit.tube((-41.8, 0, z), (-41.8, 7.2, z), .35, colour=YELLOW, sides=14)
        kit.ball((-41.8, 7.4, z), .6, RED)
    sign("PLAYLAND", (-41.8, 5.6, -6.0), (1, 0), 2.1, YELLOW, RED, .5)
    sign("STAFF ONLY", (42.7, 4.3, 6.0), (-1, 0), .7, WHITE, NAVY)
    # Bunting over Main Street and the Midway.
    for a, b in (((-28, -5.2), (-20.5, -12.2)), ((-20.5, -1.5), (-14.5, -8.2)), ((-22, 27.5), (-19.5, 34)), ((-9.5, 27.6), (-8, 33.6)), ((19, 26.2), (21, 33)), ((-35, -30), (-28.5, -25))):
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


# --- Rides, near and far --------------------------------------------------------------------------------------------------------------
def coaster():
    """The Comet: out of the station's west end, up the lift over the lake, two loops, and home."""
    f = station
    hx = plan.station.half[0]
    y = DECK + .12
    P = [(f.at(hx, y, 0), UP), (f.at(0, y, 0), UP), (f.at(-hx, y, 0), UP), (f.at(-hx - 6, y + 1.2, 0), UP)]
    P += [(np.array(p, float), UP) for p in ((-5, 7.5, -20), (-14, 13, -33), (-26, 22, -45), (-39, 33, -57), (-47, 37, -66), (-50, 33, -76), (-44, 18, -84), (-33, 5, -86))]

    def loop(cx, cz, r, base, drift):
        for k in range(1, 12):
            t = 2 * math.pi * k / 12
            p = np.array([cx + r * math.sin(t) * .82, base + r * (1 - math.cos(t)), cz + drift * k / 12])
            P.append((p, np.array([-math.sin(t), math.cos(t), 0])))

    loop(-22, -86, 8.5, 3.5, 4)
    P.append((np.array([-10, 5, -81.0]), UP))
    loop(2, -80, 7, 3.5, 4)
    P.extend((np.array(p, float), np.array(u, float)) for p, u in (
        ((14, 6, -76), (0, 1, 0)), ((27, 18, -73), (0, 1, 0)), ((40, 24, -66), (-.2, 1, .2)), ((52, 14, -56), (-.5, 1, .3)), ((60, 5, -44), (-.8, 1, .3)),
        ((62, 9, -31), (-.5, 1, 0)), ((56, 8, -20), (-.7, 1, -.4)), ((46, 5, -16.5), (-.1, 1, 0))))
    P.append((f.at(hx + 5, y + .4, 0), UP))
    pos, ups = np.array([p for p, _ in P]), np.array([u / np.linalg.norm(u) for _, u in P])
    n, line = len(P), []
    for i in range(n):                                             # Catmull-Rom, all the way round
        a, b, c, d = (pos[(i + k) % n] for k in (-1, 0, 1, 2))
        ua, ub = ups[i], ups[(i + 1) % n]
        count = max(2, int(np.linalg.norm(c - b) / 1.1))
        for k in range(count):
            t = k / count
            line.append((.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3), ua * (1 - t) + ub * t))
    line.append(line[0])
    path = []
    for i, (p, u) in enumerate(line):
        along = line[(i + 1) % (len(line) - 1)][0] - line[i - 1 if i else -2][0]
        along = along / np.linalg.norm(along)
        right = np.cross(along, u)
        right = right / np.linalg.norm(right)
        path.append((p, right, np.cross(right, along)))
    for i in range(0, len(path) - 1, 12):
        piece = path[i:i + 13]
        kit.chunk = None if np.mean([q[0][2] for q in piece]) > -36 else "far_coaster"
        kit.sweep(piece, ((-.55, 0), (.55, 0)), .07, WHITE, sides=6)
        if not station_box.buffer(.3).contains(Point(*piece[len(piece) // 2][0][[0, 2]])):
            kit.sweep(piece, ((0, -.45),), .2, RED, sides=8)
        for p, r, u in piece[:-1]:
            for s in (-1, 1):
                kit.tube(p + r * .55 * s, p - u * .42, .05, colour=RED, sides=4, caps=False)
    for i in range(0, len(path) - 1, 9):
        p, _, u = path[i]
        spot = Point(p[0], p[2])
        if p[1] < 3 or u[1] < .5 or outline.buffer(.8).contains(spot):
            continue
        kit.chunk = None if p[2] > -36 else "far_coaster"
        top = p - u * .6
        kit.tube((p[0], -1.6, p[2]), top, .22, colour=WHITE, sides=8)
        if p[1] > 12:
            for s in (-1, 1):
                kit.tube((p[0] + 4 * s, -1.6, p[2] + 2.5), p - u * .6 - UP * 1.5, .14, colour=WHITE, sides=6)
    kit.chunk = None


def wheel():
    """The big wheel, past the Midway's end."""
    kit.chunk = "far_wheel"
    c, face = np.array([58.0, 19.5, 33.0]), np.array([-.86, 0, -.51])
    right = np.cross(UP, face)
    at = lambda r, a, d=0.0: c + (right * math.cos(a) + UP * math.sin(a)) * r + face * d  # noqa: E731
    for d in (-1, 1):
        for r in (16, 14.6, 7):
            for k in range(40):
                kit.tube(at(r, math.tau * k / 40, d), at(r, math.tau * (k + 1) / 40, d), .11, colour=WHITE, sides=5, caps=False)
        for k in range(20):
            kit.tube(at(.6, math.tau * k / 20, d), at(16, math.tau * k / 20, d), .07, colour=(RED, YELLOW, BLUE, TEAL)[k % 4], sides=5, caps=False)
        for s in (-1, 1):
            kit.tube(c + face * d * 2.2, np.array([c[0], -.2, c[2]]) + right * 8 * s + face * d * 3.4, .35, colour=BLUE, sides=8)
    kit.tube(c - face * 2.6, c + face * 2.6, .8, colour=YELLOW, sides=16)
    for k in range(20):
        a = math.tau * k / 20
        p = at(16, a)
        tint = (RED, YELLOW, BLUE, TEAL, PINK)[k % 5]
        kit.tube(p - UP * 2.2, p - UP * .95, .95, 1.0, tint, sides=10)
        kit.tube(p - UP * .3, p + UP * .15, 1.15, .2, WHITE, sides=10)
        for s in (-1, 1):
            kit.tube(p - UP * .95 + right * .8 * s, p - UP * .25 + right * .8 * s, .05, colour=WHITE, sides=4)
        kit.ball(at(16.15, a, 1.05), .16, "#fff2b8", "glow", 6, 4)
    kit.chunk = None


def drop_tower():
    kit.chunk = "far_tower"
    c = np.array([-3.0, 0, -31.8])
    for s, t in ((-1, -1), (-1, 1), (1, 1), (1, -1)):
        kit.tube(c + (s, 0, t), c + (s, 34, t), .16, colour=RED, sides=8)
    for k in range(17):
        y = 2 * k
        ring = [c + (s, y, t) for s, t in ((-1, -1), (-1, 1), (1, 1), (1, -1), (-1, -1))]
        for a, b in zip(ring, ring[1:]):
            kit.tube(a, b, .07, colour=WHITE, sides=4)
            kit.tube(a, b + UP * 2, .07, colour=WHITE, sides=4)
    ring = [c + (2.6 * math.cos(math.tau * k / 24), 22, 2.6 * math.sin(math.tau * k / 24)) for k in range(25)]
    for k, (a, b) in enumerate(zip(ring, ring[1:])):                  # stopped two thirds of the way up
        kit.tube(a, b, .3, colour=YELLOW, sides=8)
        if k % 2:
            kit.ball(a + UP * .7 + (a - c) * (1, 0, 1) * .12, (.32, .7, .32), (BLUE, PINK)[k // 2 % 2], sides=7, rings=5)
    kit.tube(c + UP * 34, c + UP * 34.6, 2.2, colour=YELLOW, sides=16)
    kit.tube(c + UP * 34.6, c + UP * 38, 1.4, .05, RED, sides=16)
    kit.ball(c + UP * 38.1, .35, "#fff2b8", "glow")
    kit.chunk = None


def swings():
    cx, cz = -32.5, 22.3
    c = np.array([cx, 0, cz])
    kit.extrude(Point(cx, cz).buffer(3.6, 6), 0, .95, TEAL, "paint", ("#e9cfa4", "planks"), "wood")
    for k in range(24):
        t = math.tau * k / 24
        p = c + np.array([math.cos(t), 0, math.sin(t)]) * 3.62
        kit.ball(p + UP * .55, .13, "#fff2b8", "glow", 6, 4)
    kit.tube(c + UP * .95, c + UP * 7.6, 1.5, 1.0, CREAM, sides=20)
    kit.solid(Point(cx, cz).buffer(1.5, 3), .95, 7.6, "wood")
    for k in range(10):
        t = math.tau * k / 10
        d = np.array([math.cos(t), 0, math.sin(t)])
        kit.ball(c + d * 1.32 + UP * 3.6, (.3, .75, .3), (RED, YELLOW, BLUE, PINK, ORANGE)[k % 5], sides=8, rings=6)
    kit.cone((cx, cz), 7.4, 9.4, 5.2, .3, (TEAL, WHITE, YELLOW, WHITE), sides=32)
    kit.tube(c + UP * 7.1, c + UP * 7.4, 5.2, colour=RED, sides=32)
    kit.ball(c + UP * 9.7, .5, "#ffd24a")
    for k in range(16):
        t = math.tau * k / 16
        d, s = np.array([math.cos(t), 0, math.sin(t)]), np.array([-math.sin(t), 0, math.cos(t)])
        top, seat = c + d * 4.6 + UP * 7.1, c + d * 4.6 + UP * 3.4
        for e in (-.25, .25):
            kit.tube(top + s * e, seat + s * e, .014, colour=STEEL, sides=4, caps=False)
        kit.tube(seat - s * .28, seat + s * .28, .16, colour=(RED, BLUE, YELLOW, GREEN)[k % 4], sides=8)


def pirate_ship():
    kit.chunk = "far_ship"
    f = Frame(-53, -7, math.pi / 2 - .15)
    pivot = f.at(0, 11, 0)
    for z in (-2.6, 2.6):
        for x in (-5.5, 5.5):
            kit.tube(f.at(x, -.2, z), f.at(0, 11, z), .3, colour=YELLOW, sides=8)
    kit.tube(f.at(0, 11, -3), f.at(0, 11, 3), .35, colour=RED)
    tilt = .32
    for k in range(14):
        a0, a1 = -.75 + 1.5 * k / 14 + tilt, -.75 + 1.5 * (k + 1) / 14 + tilt
        for r0, r1, tint in ((7.4, 8.6, "#8a4a26"), (8.6, 9.0, YELLOW)):
            q = [(math.sin(a) * r, 11 - math.cos(a) * r) for a, r in ((a0, r0), (a1, r0), (a1, r1), (a0, r1))]
            for s in (-1, 1):
                kit.quad(*[f.at(x, y, 1.5 * s) for x, y in q], tint, "paint", f.way(0, s))
            kit.quad(*[f.at(x, y, z) for (x, y), z in ((q[2], 1.5), (q[3], 1.5), (q[3], -1.5), (q[2], -1.5))], tint, "paint", -UP)
            kit.quad(*[f.at(x, y, z) for (x, y), z in ((q[0], 1.5), (q[1], 1.5), (q[1], -1.5), (q[0], -1.5))], "#c98a55", "paint", UP)
    for s in (-1, 1):
        a = .72 * s + tilt
        kit.tube(pivot, f.at(math.sin(a) * 7.4, 11 - math.cos(a) * 7.4, 0), .16, colour=WHITE)
    kit.chunk = None


def beyond():
    """What the park stands in: lawns and trees, the lake, and hills past it."""
    shore = [(-170, -26), (-44, -26), (-33, -36.2), (-15, -36.4), (-9, -35.6), (4, -35.6), (11, -34.2), (26, -34.2), (37, -29), (46, -25), (170, -25)]
    land = Polygon([*shore, (170, 170), (-170, 170)])
    kit.chunk = "far_land"
    kit.flat(land.difference(outline.buffer(-.1)), -.03, "#6fae4e", "grass")
    apron = outline.buffer(2.6).intersection(land).difference(outline.buffer(-.1))
    kit.flat(apron, -.012, "#d9c6a0", "paving")
    for (ax, az), (bx, bz) in zip(shore, shore[1:]):
        kit.quad((ax, -2, az), (bx, -2, bz), (bx, 0, bz), (ax, 0, az), "#c8b79a", "plaster", (0, 0, -1))
    kit.flat(box(-420, -420, 420, -24), -1.0, "#2f8fb8", "water")
    for k in range(46):
        a = -math.pi * (k + .5) / 46
        r = 190 + 30 * rng.random()
        kit.ball((math.cos(a) * r, -6, -40 + math.sin(a) * r * .8), (26 + 14 * rng.random(), 14 + 14 * rng.random(), 22), rng.choice(("#5b9a4d", "#6aa858", "#4f8d4b")), "grass", 10, 6)
    # Trees, thickest near the fence, none on a walk or a ride.
    taken = unary_union([outline.buffer(3.4), Point(58, 33).buffer(14), box(-60, -16, -44, 4), box(37, -26, 60, -13)])
    inland = land.difference(taken)
    planted = 0
    while planted < 210:
        t, r = rng.random() * math.tau, 38 + 62 * rng.random() ** 1.6
        p = Point(math.cos(t) * r * 1.12, math.sin(t) * r)
        if not inland.contains(p) or p.y < -20:
            continue
        kit.chunk = f"far_trees_{int(t / math.tau * 8)}"
        tree(p.x, p.y, .8 + .7 * rng.random())
        planted += 1
    kit.chunk = None


def tree(x, z, size):
    tint = rng.choice(("#5fa345", "#74b84e", "#4f9447", "#86bf55", "#e58fb0" if rng.random() < .35 else "#67ad4a"))
    c = np.array([x, -.05, z])
    kit.tube(c, c + UP * 2.6 * size, .17 * size, .11 * size, "#7a5636", "planks", sides=6)
    for dx, y, dz, r in ((0, 4.0, 0, 1.75), (.95, 3.3, .4, 1.25), (-.8, 3.45, -.5, 1.3), (.1, 5.1, -.1, 1.15)):
        kit.ball(c + np.array([dx, y, dz]) * size, (r * size, r * size * .85, r * size), shade(tint, .92 + .16 * rng.random()), "grass", 8, 5)


def main():
    for part in (ground, shops, bumper_cars, arcade_hall, comet, bumper_workshop, carousel, flume_rock, boundary, furniture,
                 coaster, wheel, drop_tower, swings, pirate_ship, beyond):
        part()
    hot_dog((6.8, 7.1, 15.6), 6.6, .15)
    out = REPO / "godot/assets/maps/playland/park.gltf"
    count = kit.write(out)
    scene.write_materials()
    scene.write(kit.colliders, plan, area["open"].intersection(outline.buffer(-0.7)).difference(unary_union([*masses, *CLEAR, Point(-32.5, 22.3).buffer(3.6)]).buffer(0.7)).difference(buildings.buffer(.7)))
    print(f"{out.relative_to(REPO)}: {count} triangles, {len(kit.meshes)} surfaces, {len(kit.colliders)} collision hulls")


if __name__ == "__main__":
    main()
