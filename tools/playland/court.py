"""Carousel Court in the middle, and the food terrace and Top Dog south of it."""

import math
import random

import numpy as np
from shapely.geometry import Point, Polygon

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(2)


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


def terrace():
    """Lunch, left on the food terrace."""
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


def build():
    carousel()
    terrace()
    shop((7.5, 16.5), "TOP DOG", "#ffd84d", RED, 5.4)
    hot_dog((6.8, 7.1, 15.6), 6.6, .15)
