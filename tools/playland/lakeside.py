"""Lakeside: Flume Rock, the log flume, and the drop tower on its pier."""

import math
import random

import numpy as np
from shapely.geometry import LineString, Point
from shapely.ops import unary_union

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(8)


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


def drop_tower():
    kit.chunk = "far_tower"
    c = np.array([-39.0, -.5, -44.0])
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


def build():
    flume_rock()
    drop_tower()
    shop((-1.5, -15), "LOG FLUME", "#8d6bd1", CREAM, 5.6)
    shop((-12, -8), "LOG FLUME", "#f7c65b", RED, 5.0)
    shop((-29.5, -25), None, "#7fc4e8", WHITE, 4.8)
