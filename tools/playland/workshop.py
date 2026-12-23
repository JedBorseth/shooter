"""The bumper car workshop, the Service Road, and the staff yard Red starts in."""

import math
import random

from shapely.geometry import Point

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(5)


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


def build():
    bumper_workshop()
    cart((15.2, 5.4), 2.75, "HOT DOGS", ORANGE)
    sign("STAFF ONLY", (42.7, 4.3, 6.0), (-1, 0), .7, WHITE, NAVY)
    shop((35.5, 18), None, "#7fc4e8", WHITE, 4.8)
