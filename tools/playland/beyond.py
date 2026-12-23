"""What the park stands in: lawns, trees, the lake, hills, and the rides past the fence."""

import math
import random

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(10)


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


def build():
    beyond()
    wheel()
    pirate_ship()
