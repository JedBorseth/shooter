"""The Midway: game stalls, the bandstand, Teddy Prizes, and the swings."""

import math
import random

import numpy as np
from shapely.geometry import Point, box

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(6)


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


def build():
    bandstand()
    swings()
    shop((-14.5, 24.5), "TEDDY PRIZES", "#f2645a", YELLOW, 5.0)
    shop((22, 24.5), None, "#f7c65b", RED, 5.0)
    shop((30, 25), None, "#8fd19e", ORANGE, 4.8)
    bunting([((-22, 27.5), (-19.5, 34)), ((-9.5, 27.6), (-8, 33.6)), ((19, 26.2), (21, 33))])
