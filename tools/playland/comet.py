"""The Comet: its ride entrance you climb, the coaster over the lake, and the shops round it."""

import math
import random

import numpy as np
from shapely.geometry import Point

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(4)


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


def build():
    comet()
    coaster()
    shop((18.5, -3.2), "GIFT SHOP", "#ffb347", TEAL, 5.2)
    shop((33, -3), "PHOTOS", "#5cc9b8", ORANGE, 5.0)
    shop((12, -23), None, "#f29bb8", BLUE, 5.0)
    shop((23, -24), None, "#f29bb8", BLUE, 4.8)
