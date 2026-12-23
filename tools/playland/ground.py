"""The ground: collision, and what each part of the park is paved with."""

import math
import random

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(1)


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


def build():
    ground()
