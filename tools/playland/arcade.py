"""The penny arcade, its clown, and its balcony."""

import math
import random

import numpy as np
import shapely
from shapely.geometry import LineString, Point, box

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(3)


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


def build():
    arcade_hall()
