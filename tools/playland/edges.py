"""The edge of the park: what stops people leaving, and what they see there."""

import math
import random

import numpy as np
from shapely.geometry import Point, box

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

from playland.midway import game_stall

rng = random.Random(9)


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


def build():
    boundary()
