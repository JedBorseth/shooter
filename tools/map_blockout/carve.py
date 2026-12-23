"""Blockout vocabulary for map plans (see blockout.py).

A plan starts solid: streets, yards, and rooms are carved open, and cover
objects are set back into them. Every piece is authored once and, unless it
says `twin=False`, also placed as its twin for the other team: turned 180
degrees about the centre (x, z) -> (-x, -z) by default, or mirrored across
x = 0 when the plan sets `carve.SYMMETRY = "mirror"` before building.

x runs west (-) to east (+), z north (-) to south (+), metres. Rectangles are
(x0, x1, z0, z1).
"""

import math

SYMMETRY = "turn"  # "turn" (180 degrees about the centre) or "mirror" (across x = 0)

OPEN, WINDOW, SOLID, LOW, POLY = [], [], [], [], []
HIGH, STAIRS, LABELS, ROOMS = [], [], [], []
SHAPES = []  # (points, kind) in the order drawn, over everything above; never twinned


def twin_point(x, z):
    return (-x, -z) if SYMMETRY == "turn" else (-x, z)


def twin_rect(r):
    x0, x1, z0, z1 = r
    if SYMMETRY == "turn":
        return (-x1, -x0, -z1, -z0)
    return (-x1, -x0, z0, z1)


def _add(lst, r, twin=True):
    r = tuple(r)
    lst.append(r)
    if twin and twin_rect(r) != r:
        lst.append(twin_rect(r))


def street(*r, twin=True):
    """Open ground: a street, yard, alley, or plaza."""
    _add(OPEN, r, twin)


def room(x0, x1, z0, z1, twin=True):
    """An interior. It is carved 0.5 m inside its footprint, so a wall stays
    between it and the next room or street; cut doors through with door()."""
    _add(OPEN, (x0 + .5, x1 - .5, z0 + .5, z1 - .5), twin)
    ROOMS.append((x0, x1, z0, z1))
    if twin:
        ROOMS.append(twin_rect((x0, x1, z0, z1)))


def door(*r, twin=True):
    """An opening through a wall (carve a rectangle that spans the wall)."""
    _add(OPEN, r, twin)


def window(*r, twin=True):
    """Glass: blocks walking, not sight."""
    _add(WINDOW, r, twin)


def solid(*r, twin=True):
    """Blocks walking and sight (a van, a kiosk, a pier)."""
    _add(SOLID, r, twin)


def low(*r, twin=True):
    """Low cover: blocks walking, not standing sight (cars, stalls, barriers)."""
    _add(LOW, r, twin)


def turned(cx, cz, hx, hz, yaw, kind="solid", twin=True):
    """A box turned `yaw` radians about its centre (solid or low)."""
    c, s = math.cos(yaw), math.sin(yaw)
    pts = [(cx + c * dx - s * dz, cz + s * dx + c * dz) for dx, dz in ((-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz))]
    POLY.append((pts, kind))
    if twin and twin_point(cx, cz) != (cx, cz):
        POLY.append(([twin_point(x, z) for x, z in pts], kind))


def high(x0, x1, z0, z1, label="", twin=True):
    """High ground (an upper floor, a roof, a platform), drawn hatched."""
    HIGH.append(((x0, x1, z0, z1), label))
    if twin:
        HIGH.append((twin_rect((x0, x1, z0, z1)), label))


def stair(a, b, twin=True):
    """A stair drawn as an arrow from its foot `a` to its head `b`."""
    STAIRS.append((a, b))
    if twin:
        STAIRS.append((twin_point(*a), twin_point(*b)))


def label(x, z, text, twin_text=None, color="#1f2937", size=9.5):
    LABELS.append((x, z, text, color, size))
    if twin_text:
        tx, tz = twin_point(x, z)
        LABELS.append((tx, tz, twin_text, color, size))


def tank(cx, cz, r, kind="solid", sides=16, twin=True):
    """A round obstacle (a storage tank, a silo): a `sides`-gon of radius `r`."""
    pts = [(cx + r * math.cos(2 * math.pi * k / sides), cz + r * math.sin(2 * math.pi * k / sides))
           for k in range(sides)]
    POLY.append((pts, kind))
    if twin and twin_point(cx, cz) != (cx, cz):
        POLY.append(([twin_point(x, z) for x, z in pts], kind))


# Free shapes, for plans that curve or stand at an angle. They are painted in the
# order they are written, after every rectangle above, so a later one wins.


def shape(points, kind="open"):
    """A polygon of any form. `kind`: "open" ground, "wall" (a building's mass),
    "room" (an interior), "deck" (raised ground: walked on, and it hides what is
    behind it from anyone below), "glass", or "solid" or "low" cover."""
    SHAPES.append(([tuple(p) for p in points], kind))


def box(cx, cz, hx, hz, yaw=0.0, kind="solid"):
    """A shape: a rectangle turned `yaw` radians about its centre."""
    shape(_turn(cx, cz, yaw, [(-hx, -hz), (hx, -hz), (hx, hz), (-hx, hz)]), kind)


def disc(cx, cz, r, kind="solid", sides=28):
    """A shape: a circle."""
    shape([(cx + r * math.cos(2 * math.pi * k / sides), cz + r * math.sin(2 * math.pi * k / sides))
           for k in range(sides)], kind)


def arc(cx, cz, r0, r1, a0, a1, kind="solid", steps=10):
    """A shape: part of a ring, from angle `a0` to `a1` in degrees (0 is east, 90 south)."""
    turns = [math.radians(a0 + (a1 - a0) * k / steps) for k in range(steps + 1)]
    shape([(cx + r1 * math.cos(t), cz + r1 * math.sin(t)) for t in turns]
          + [(cx + r0 * math.cos(t), cz + r0 * math.sin(t)) for t in reversed(turns)], kind)


def path(points, width, kind="open"):
    """A shape for each leg of a walk `width` wide, with round joints."""
    for (ax, az), (bx, bz) in zip(points, points[1:]):
        length = math.hypot(bx - ax, bz - az)
        box((ax + bx) / 2, (az + bz) / 2, length / 2, width / 2, math.atan2(bz - az, bx - ax), kind)
    for x, z in points:
        disc(x, z, width / 2, kind, 20)


def _turn(cx, cz, yaw, points):
    c, s = math.cos(yaw), math.sin(yaw)
    return [(cx + c * x - s * z, cz + s * x + c * z) for x, z in points]


class Building:
    """An interior standing at an angle. Its own x and z run along its walls from its
    centre, so doors, partitions, and floors are written square to it."""

    def __init__(self, cx, cz, hx, hz, yaw=0.0, wall=0.5):
        self.at, self.half, self.yaw, self.wall = (cx, cz), (hx, hz), yaw, wall
        box(cx, cz, hx, hz, yaw, "wall")
        box(cx, cz, hx - wall, hz - wall, yaw, "room")

    def point(self, x, z):
        return _turn(*self.at, self.yaw, [(x, z)])[0]

    def put(self, x0, x1, z0, z1, kind="solid"):
        shape(_turn(*self.at, self.yaw, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]), kind)

    def door(self, side, at, width, out=0.4, kind="open"):
        """An opening `width` wide, centred `at` metres along the "n", "s", "e", or "w"
        wall, reaching `out` metres past it to meet the walk outside."""
        hx, hz = self.half
        a, b, reach = at - width / 2, at + width / 2, self.wall + 0.4
        if side in "ns":
            sign = -1 if side == "n" else 1
            z = sorted((sign * (hz - reach), sign * (hz + out)))
            self.put(a, b, *z, kind)
        else:
            sign = -1 if side == "w" else 1
            x = sorted((sign * (hx - reach), sign * (hx + out)))
            self.put(*x, a, b, kind)

    def stair(self, a, b):
        STAIRS.append((self.point(*a), self.point(*b)))

    def high(self, x0, x1, z0, z1, name=""):
        HIGH.append((_turn(*self.at, self.yaw, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]), name))
