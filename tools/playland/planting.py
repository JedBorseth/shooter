"""Planting for every part of the park to use: `bed` (a kerbed bed of any shape), `beds` (the inside corners
of a walk, where nobody runs), `tree_bed`, `hedge`, `border` (in a lawn), and `plant` (flowers alone). The
plants are tools/build_park_plants.py's; the flowers come in the colours of SCHEMES."""

import math
import random

from shapely.geometry import LineString, Point

import park_plants  # noqa: F401  (adds them to the prop library)
from playland.common import *  # noqa: F403
from playland.common import kit, place, plan, prop_box, props  # noqa: F401

rng = random.Random(12)
STONE = "#e6d8bb"
HIGH = 0.32
SCHEMES = (("red", "yellow"), ("purple", "white"), ("pink", "white"), ("orange", "purple"), ("yellow", "pink"), ("white", "red"))

def beds(walk, keep=None):
    """Beds across the inside corners of a walkable area. `keep` is what none may stand in (routes,
    doors, spawns, objectives); without it, nothing is planted."""
    if keep is None:
        return
    corners = walk.difference(walk.buffer(-2.9).buffer(2.91, 10))
    count = 0
    for piece in sorted(polygons(corners.buffer(-.1).buffer(.1)), key=lambda p: (round(p.centroid.x), round(p.centroid.y))):
        piece = piece.simplify(.03)
        if not .65 < piece.area < 2.6 or piece.intersects(keep):
            continue
        bed(piece, SCHEMES[count % len(SCHEMES)], "topiary_cone" if piece.area > 1.2 and count % 2 else "topiary_ball" if piece.area > .95 else None)
        count += 1


def bed(piece, colours, centre=None):
    kit.extrude(piece.difference(piece.buffer(-.13, join_style="mitre")), 0, HIGH, STONE, "concrete")
    soil = piece.buffer(-.12, join_style="mitre")
    kit.flat(soil, HIGH - .07, "#5a4030", "soil")
    kit.solid(piece, 0, HIGH, "concrete")
    inside = piece.buffer(-.27)
    if inside.is_empty:
        return
    middle = piece.representative_point() if not inside.contains(piece.centroid) else piece.centroid
    if centre:
        place("Beds", centre, (middle.x, HIGH - .08, middle.y), rng.uniform(0, 360), None, rng.uniform(.8, .95))
    plant(inside, HIGH - .08, colours, middle.buffer(.42) if centre else None, .85)


def plant(shape, y, colours, avoid=None, size=1.0, step=.4):
    """Bedding in rows over a shape: one colour along its edge, the other within."""
    inner = shape.buffer(-.3)
    x0, z0, x1, z1 = shape.bounds
    for j in range(int((z1 - z0) / (step * .87)) + 1):
        for i in range(int((x1 - x0) / step) + 2):
            p = Point(x0 + (i + .5 * (j % 2)) * step + rng.uniform(-.04, .04), z0 + j * step * .87 + rng.uniform(-.04, .04))
            if shape.contains(p) and not (avoid and avoid.contains(p)):
                place("Beds", f"bedding_{colours[1 if inner.contains(p) else 0]}", (p.x, y, p.y), rng.uniform(0, 360), None, size * rng.uniform(.85, 1.1))


def hedge(points, y=0.0, solid=True):
    """A clipped hedge along (x, z) points, 0.8 m tall and 0.5 m deep."""
    for a, b in zip(points, points[1:]):
        line = LineString([a, b])
        count = max(1, round(line.length / 1.45))
        yaw = -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        for k in range(count):
            p = line.interpolate((k + .5) * line.length / count)
            place("Beds", "hedge_clipped", (p.x, y, p.y), yaw, None)
        if solid:
            kit.solid(line.buffer(.25, cap_style="flat"), y, y + .78, "body")


def tree_bed(x, z, name="park_tree_round", r=1.1, colours=("yellow", "red"), scale=1.0):
    """A tree in a round stone-kerbed bed, flowers at its foot: its trunk stops shots, its crown does not."""
    ring = Point(x, z).buffer(r, 5)
    kit.extrude(ring.difference(ring.buffer(-.14)), 0, HIGH, STONE, "concrete")
    kit.flat(ring.buffer(-.13), HIGH - .07, "#5a4030", "soil")
    kit.solid(ring, 0, HIGH, "concrete")
    kit.solid(Point(x, z).buffer(.16, 2), HIGH, 2.4 * scale, "wood")
    place("Beds", name, (x, HIGH - .1, z), rng.uniform(0, 360), None, scale)
    plant(ring.buffer(-.3), HIGH - .08, colours, Point(x, z).buffer(.24), .9)


def border(shape, colours, y=-.02, step=.5):
    """A flat bed in a lawn, with no kerb."""
    kit.flat(shape, y + .015, "#5a4030", "soil")
    plant(shape.buffer(-.2), y, colours, None, 1.0, step)
