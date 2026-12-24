"""The Comet: its ride entrance you climb, the coaster over the lake, and the shops round it.

The deck is built in the frame `station` (x along the track, the train facing -x; z toward the Service
Road). The shops' walls are built in a frame of their own from `face`: x to the right as you look at the
wall, z out of it toward you."""

import math
import random

import numpy as np
import shapely.affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from playland.common import *  # noqa: F403
from playland.common import kit, lamp, mass_at, outline, place, plan, prop_box, station, station_box  # noqa: F401

rng = random.Random(4)
HX, HZ = plan.station.half
BULB = "#fff2b8"
DARK = "#25262b"
SPINE = "#d3202a"
RAILS = "#eef1f4"
STEELWORK = "#f7f5ef"


# --- Small helpers ----------------------------------------------------------------------------------
class Tilt:
    """A frame turned any way: x right, y up, z back along `along`."""

    def __init__(self, origin, right, up):
        self.o, self.r, self.u = np.asarray(origin, float), np.asarray(right, float), np.asarray(up, float)
        self.b = np.cross(self.r, self.u)

    def at(self, x, y, z):
        return self.o + self.r * x + self.u * y + self.b * z


def face(a, b, out):
    """The frame of a wall from a to b, (x, z), and its length: x to the viewer's right, z toward them."""
    a, b, out = (np.asarray(v, float) for v in (a, b, out))
    m = (a + b) / 2
    return Frame(m[0], m[1], math.atan2(-out[0], out[1])), float(np.hypot(*(b - a)))


def flat_shape(f, shape, x, y, z, colour, material="paint", depth=0.0):
    """A flat shape on a wall, its origin at (x, y, z) of the wall's frame."""
    kit.plate(shape, f.at(x, y, z), f.at(1, 0, 0) - f.at(0, 0, 0), UP, colour, material, depth)


def words(f, text, x, y, z, height, colour=WHITE, material="paint", wide=None):
    """Lettering on a wall, no wider than `wide`."""
    shape = lettering(text, height, FONT)
    if wide and shape.bounds[2] - shape.bounds[0] > wide:
        k = wide / (shape.bounds[2] - shape.bounds[0])
        shape = shapely.affinity.scale(shape, k, k, origin=(0, 0))
    flat_shape(f, shape.simplify(height * .012), x, y, z, colour, material)


def star(r, inner=.45, turn=0.0, points=5):
    return Polygon([((r if k % 2 == 0 else r * inner) * math.sin(math.pi * k / points + turn), (r if k % 2 == 0 else r * inner) * math.cos(math.pi * k / points + turn))
                    for k in range(2 * points)])


def panel(w, h, r=.12):
    return box(-w / 2 + r, -h / 2 + r, w / 2 - r, h / 2 - r).buffer(r, 2)


def bulbs(f, shape, x, y, z, gap=.36, size=.05):
    """Lit bulbs round the edge of a shape on a wall."""
    ring = shape.exterior
    n = max(4, round(ring.length / gap))
    for k in range(n):
        p = ring.interpolate(k / n, normalized=True)
        kit.ball(f.at(x + p.x, y + p.y, z), size, BULB, "glow", 5, 3)


def big_sign(f, text, x, y, z, height, colour=YELLOW, board=NAVY, trim=RED, wide=None):
    """A sign in a deep case with a lit border."""
    shape = lettering(text, height, FONT)
    w = (wide or shape.bounds[2] - shape.bounds[0] + height * .7)
    outer, inner = panel(w, height * 1.62, height * .28), panel(w - height * .3, height * 1.36, height * .2)
    flat_shape(f, outer, x, y, z, trim, depth=.22)
    flat_shape(f, inner, x, y, z + .015, board)
    words(f, text, x, y, z + .05, height, colour, "glow", w - height * .5)
    words(f, text, x + height * .035, y - height * .035, z + .03, height, shade(colour, .45), "paint", w - height * .5)
    bulbs(f, panel(w - height * .15, height * 1.49, height * .24), x, y, z + .03, max(.26, height * .28), .03 + height * .02)


def boards_row(f, x0, x1, y0, y1, z, tints, step):
    n = max(1, round((x1 - x0) / step))
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        flat_shape(f, box(a, y0, b, y1), 0, 0, z, tints[k % len(tints)])


def prism(f, profile, x0, x1, colour, material="paint", surface=None):
    """A (z, y) outline carried across x0..x1 of a frame."""
    ring = [tuple(p) for p in profile]
    middle = np.mean([f.at((x0 + x1) / 2, y, z) for z, y in ring], 0)
    for (za, ya), (zb, yb) in zip(ring, ring[1:] + ring[:1]):
        q = [f.at(x0, ya, za), f.at(x1, ya, za), f.at(x1, yb, zb), f.at(x0, yb, zb)]
        kit.quad(*q, colour, material, sum(q) / 4 - middle)
    for x in (x0, x1):
        fan = [f.at(x, y, z) for z, y in ring]
        out = fan[0] - f.at((x0 + x1) - x, ring[0][1], ring[0][0])
        for p, q in zip(fan[1:], fan[2:]):
            n = np.cross(p - fan[0], q - fan[0])
            size = np.linalg.norm(n)
            if size > 1e-9:
                n = n / size * (1 if np.dot(n, out) > 0 else -1)
                kit.faces([fan[0], p, q], [n] * 3, colour, material)
    if surface:
        kit.hull([f.at(x, y, z) for x in (x0, x1) for z, y in ring], surface)


def spot(f, x, z):
    return tuple(f.at(x, 0, z)[[0, 2]])


# --- The train ------------------------------------------------------------------------------------------
def rough_car(f, tint, lead=False):
    """A coaster car: f's y = 0 is the rails, z runs back from the nose, x across."""
    front = -1.3 if lead else -1.08
    prism(f, [(front, .12), (1.08, .12), (1.08, .62), (.2, .74), (front + .45, .8), (front, .46)], -.68, .68, tint)
    kit.block(f, -.72, .72, .3, .4, front + .2, 1.0, YELLOW)
    if lead:
        prism(f, [(front - .3, .3), (front + .5, .14), (front + .5, .95), (front + .1, .72)], -.5, .5, tint)
        for s in (-1, 1):
            kit.ball(f.at(.34 * s, .52, front - .12), .1, BULB, "glow", 6, 4)
    for z in (-.45, .55):
        for x in (-.33, .33):
            prism(f, [(z + .28, .55), (z + .42, 1.55), (z + .3, 1.62), (z + .1, .6)], x - .27, x + .27, DARK)
            kit.tube(f.at(x - .19, 1.5, z + .22), f.at(x - .17, .95, z - .12), .045, colour=YELLOW, sides=5)
            kit.tube(f.at(x + .19, 1.5, z + .22), f.at(x + .17, .95, z - .12), .045, colour=YELLOW, sides=5)
    for z in (front + .5, .8):
        for s in (-1, 1):
            kit.tube(f.at(.42 * s, .07, z), f.at(.64 * s, .07, z), .12, colour=DARK, sides=8)


def train():
    """The train that never left: a lead car and four behind it, its nose to the west."""
    f, y = station, DECK + .12
    yaw = math.degrees(math.atan2(*f.way(-1, 0)[[0, 2]]))
    back, up = -f.way(-1, 0), UP
    right = np.cross(up, back)
    for k, x in enumerate((-4.9, -2.35, 0, 2.35, 4.7)):
        name, half = ("coaster_lead", 1.3) if k == 0 else ("coaster_car", 1.1)
        if prop_box(name):
            place("Comet", name, f.at(x, y, LINE), yaw, solid=None)
        else:
            rough_car(Tilt(f.at(x, y, LINE), right, up), (RED, YELLOW, RED, BLUE, RED)[k], k == 0)
        # The car's tub, then its two rows of seats: shots pass over the tub and between the rows.
        kit.solid(f.area(x - half, x + half, LINE - .72, LINE + .72), DECK, DECK + .92, "metal")
        for z in (-.5, .5):
            kit.solid(f.area(x + z - .12, x + z + .34, LINE - .66, LINE + .66), DECK + .92, DECK + 1.66, "metal")


# --- The deck ----------------------------------------------------------------------------------------------
WAYS = {"w": (-4.2, 4.0, 5.6), "e": (-3, 4.0, 5.4), "n": (-4, 4.0, 5.4), "s": (5, 4.0, 9.0)}


def under_deck():
    """What holds the deck up: a steel frame with rendered panels, and the machine room behind bars on the east side."""
    f = station
    cave = f.area(HX - 1.9, HX, -.6, 3.05)
    body = station_box.difference(cave.buffer(.01))
    kit.extrude(body, 0, DECK - .42, "#ef4f3a", "plaster", surface="concrete")
    kit.extrude(station_box, DECK - .42, DECK, NAVY, "paint", ("#d9d4c8", "paving"), "concrete", under=True)
    kit.extrude(station_box.buffer(.1, join_style="mitre"), DECK - .3, DECK - .06, YELLOW, "paint", under=True)
    kit.extrude(station_box.buffer(.06, join_style="mitre").difference(cave.buffer(.3)), 0, .42, NAVY, "concrete")
    # Columns down every side that shows.
    for x, z in ((HX, -HZ), (HX, -.75), (HX, 3.2), (8.9, -HZ), (-HX, -1.98), (-HX, 1.6), (-HX, -HZ)):
        kit.block(f, x - .16, x + .16, 0, DECK - .3, z - .16, z + .16, WHITE)
        kit.block(f, x - .24, x + .24, 0, .12, z - .24, z + .24, STEEL)
    # The machine room: a motor, its gearbox, the big drive wheel, and a cabinet with a lamp left on.
    room = f.area(HX - 1.88, HX - .02, -.58, 3.03)
    kit.flat(room, .01, "#5c6166", "concrete")
    for a, b in ((spot(f, HX - 1.88, -.6), spot(f, HX - 1.88, 3.05)),):
        kit.quad((a[0], 0, a[1]), (b[0], 0, b[1]), (b[0], DECK - .42, b[1]), (a[0], DECK - .42, a[1]), "#77828c", "brick", f.way(1, 0))
    kit.block(f, HX - 1.5, HX - .55, 0, .22, -.2, 2.0, "#e8b321")
    kit.tube(f.at(HX - 1.0, .62, -.15), f.at(HX - 1.0, .62, .75), .36, colour="#2f6fc4", sides=14)
    for k in range(5):
        kit.tube(f.at(HX - 1.0, .62, -.02 + .17 * k), f.at(HX - 1.0, .62, .02 + .17 * k), .4, colour="#24569a", sides=14)
    kit.block(f, HX - 1.42, HX - .6, .22, 1.05, .85, 1.35, STEEL)
    kit.tube(f.at(HX - 1.0, .8, 1.35), f.at(HX - 1.0, .8, 1.62), .09, colour=DARK, sides=8)
    kit.tube(f.at(HX - 1.0, 1.0, 1.62), f.at(HX - 1.0, 1.0, 1.84), .82, colour=RED, sides=18)
    kit.tube(f.at(HX - 1.0, 1.0, 1.6), f.at(HX - 1.0, 1.0, 1.86), .3, colour=YELLOW, sides=12)
    kit.block(f, HX - 1.86, HX - 1.4, .1, 2.0, 2.25, 2.95, "#c9ced2")
    kit.block(f, HX - 1.4, HX - 1.385, .3, 1.8, 2.32, 2.88, "#dfe3e6")
    for k, tint in enumerate((GREEN, YELLOW, RED)):
        kit.ball(f.at(HX - 1.37, 1.6, 2.45 + .14 * k), .035, tint, "glow", 5, 3)
    kit.tube(f.at(HX - 1.6, 2.38, -.5), f.at(HX - 1.6, 2.38, 2.95), .06, colour="#d8782a", sides=6)
    kit.block(f, HX - 1.1, HX - .98, 2.42, 2.5, .3, 2.0, "#fff6da", "glow")
    lamp("Comet", f.at(HX - .9, 2.2, 1.2), "#ffe9c0", 1.6, 4.5)
    kit.solid(f.area(HX - 1.6, HX - .5, -.3, 2.0), 0, 1.3, "metal")
    kit.hull([f.at(x, y, z) for x in (HX - 1.9, HX - 1.85) for y in (0, DECK - .42) for z in (-.6, 3.05)], "concrete")
    for k in range(18):
        z = -.55 + 3.55 * k / 17
        kit.tube(f.at(HX - .06, .08, z), f.at(HX - .06, DECK - .42, z), .018, colour=YELLOW, sides=5, caps=False)
    for y in (.1, 1.0, 1.9):
        kit.block(f, HX - .1, HX - .02, y, y + .06, -.6, 3.05, YELLOW)
    kit.hull([f.at(x, y, z) for x in (HX - .1, HX - .02) for y in (0, DECK - .42) for z in (-.6, 3.05)], "body")
    e = Frame(*spot(f, HX, 1.2), math.atan2(f.s, f.c) - math.pi / 2)
    flat_shape(e, panel(1.5, .56, .06), 0, 1.5, .0, YELLOW, depth=.03)
    words(e, "DANGER", 0, 1.6, .015, .2, DARK)
    words(e, "BIG WHEEL. SMALL FINGERS.", 0, 1.36, .015, .1, DARK, wide=1.36)
    # Its door, round the corner on the lake side, and the power for the lift.
    n = Frame(*spot(f, 9.95, -HZ), math.atan2(f.s, f.c) + math.pi)
    door(n, -.35, 1.05, 2.15, "#c9ced2", solid_leaf=True)
    words(n, "MACHINE ROOM", -.35, 1.72, .03, .1, NAVY, wide=.8)
    e2 = Frame(*spot(f, HX, -6.0), math.atan2(f.s, f.c) - math.pi / 2)
    kit.block(e2, -.5, .5, .55, 1.75, 0, .16, "#c9ced2")
    kit.block(e2, -.46, -.02, .6, 1.7, .16, .175, "#dfe3e6")
    kit.block(e2, .02, .46, .6, 1.7, .16, .175, "#dfe3e6")
    for s in (-.3, .3):
        kit.tube(e2.at(s, 1.75, .08), e2.at(s, DECK - .4, .08), .035, colour=STEEL, sides=6)
    flat_shape(e2, Polygon([(-.11, -.1), (.11, -.1), (0, .1)]), -.24, 1.35, .18, YELLOW)


def door(f, x, wide, high, colour, solid_leaf=False, y=0.0):
    """A door set in a wall's face: a frame, a step, a leaf with a pane, and a handle."""
    w = wide / 2
    kit.block(f, x - w - .1, x - w, y, y + high + .1, 0, .09, WHITE)
    kit.block(f, x + w, x + w + .1, y, y + high + .1, 0, .09, WHITE)
    kit.block(f, x - w, x + w, y + high, y + high + .1, 0, .09, WHITE)
    kit.block(f, x - w, x + w, y + .03, y + high, 0, .035, colour)
    kit.block(f, x - w - .05, x + w + .05, y, y + .035, 0, .22, STEEL, "concrete")
    if solid_leaf:
        for h in (.25, 1.15):
            kit.block(f, x - w + .12, x + w - .12, y + h, y + h + .72, .035, .05, shade(colour, .9))
    else:
        kit.quad(*[f.at(u, h, .04) for u, h in ((x - w + .14, y + .75), (x + w - .14, y + .75), (x + w - .14, y + high - .15), (x - w + .14, y + high - .15))], "#dff1fb", "window", f.way(0, 1))
        for h in (y + .7, y + high - .16):
            kit.block(f, x - w + .1, x + w - .1, h, h + .05, .035, .06, shade(colour, .8))
    kit.tube(f.at(x + w - .12, y + .95, .09), f.at(x + w - .12, y + 1.3, .09), .018, colour="#e9ecef", material="chrome", sides=6)


def deck_top():
    """The platform's floor: the track's bed, the lines you wait behind, row numbers, and a comet's tail to follow."""
    f, y = station, DECK
    kit.flat(f.area(-HX, HX, -1.12, 1.12), y + .004, "#4d5359", "concrete")
    for s in (-1, 1):
        kit.flat(f.area(-HX, HX, s * 1.12, s * 1.3), y + .005, YELLOW, "paint")
        for k in range(44):
            x = -HX + .5 * k
            kit.flat(f.area(x + .06, x + .32, s * 1.17, s * 1.25), y + .007, DARK, "paint")
        kit.flat(f.area(-HX, HX, s * 1.3, s * 1.75), y + .004, "#f2f0ea", "tiles")
    # The comet: a star at the west stair's head, its tail in stripes along the way to the gates.
    for k, tint in enumerate((RED, ORANGE, YELLOW, WHITE, TEAL, BLUE)):
        z = -5.45 + .42 * k
        end = 8.6 - 1.1 * abs(k - 2.5) - .7 * (k % 2)
        line = LineString([f.at(x, 0, z + .32 * math.sin((x + 9) * .33) * (1 - k / 9))[[0, 2]] for x in np.linspace(-8.6, end, 26)])
        kit.flat(line.buffer(.21, cap_style="flat"), y + .005 + .0006 * k, tint, "paint")
    at = lambda g, x, z: shapely.affinity.affine_transform(g, [f.c, -f.s, f.s, f.c, *spot(f, x, z)])  # noqa: E731
    kit.flat(at(star(1.62, .5, .3), -8.7, -4.35), y + .011, NAVY, "paint")
    kit.flat(at(star(1.42, .5, .3), -8.7, -4.35), y + .014, YELLOW, "paint")
    for k in range(8):                                                     # one gate a row
        x = gate_x(k)
        ring = Point(0, 0).buffer(.27, 4)
        kit.flat(at(ring, x, -1.85 - .28), y + .013, NAVY, "paint")
        kit.flat(at(shapely.affinity.scale(lettering(str(k + 1), .3, FONT).simplify(.004), 1, -1, origin=(0, 0)), x, -2.13), y + .016, WHITE, "paint")
    for k in range(3):                                                     # the way off, toward the shop's stair
        c = Polygon([(-.5, -.35), (0, .15), (.5, -.35), (.5, 0), (0, .5), (-.5, 0)])
        kit.flat(at(c, 5, 3.2 + .95 * k), y + .006, GREEN, "paint")
    kit.flat(at(shapely.affinity.scale(lettering("WAY OUT", .5, FONT).simplify(.006), 1, -1, origin=(0, 0)), 5, 2.3), y + .006, GREEN, "paint")
    # The track across the platform sits on low sleepers.
    for k in range(15):
        x = -HX + .75 + 1.46 * k
        kit.block(f, x - .09, x + .09, y, y + .06, -.72, .72, "#7b8288")


def gate_x(k):
    return (-5.4, -4.4, -2.85, -1.85, -.5, .5, 1.85, 2.85)[k] if k < 8 else 0


def gates():
    """Air gates along the loading side. The fourth was left open when everybody ran."""
    f, z = station, -1.52
    edges = [-6.2, *[(gate_x(k) + gate_x(k + 1)) / 2 for k in range(7)], 3.5, 4.7, 5.8]
    for x in edges:
        kit.block(f, x - .06, x + .06, DECK, DECK + 1.12, z - .08, z + .08, NAVY)
        kit.ball(f.at(x, DECK + 1.17, z), .06, GREEN if x > -2.4 else RED, "glow", 6, 4)
    for k, (a, b) in enumerate(zip(edges, edges[1:])):
        tint = (RED, YELLOW)[k % 2]
        if k == 3:
            for s, x in ((1, a), (-1, b)):                                 # both leaves swung in
                kit.block(f, x + .07 * s, x + .11 * s, DECK + .16, DECK + 1.0, z, z + .4, tint)
            continue
        kit.block(f, a + .07, b - .07, DECK + .16, DECK + 1.0, z - .025, z + .025, tint)
        kit.block(f, a + .07, b - .07, DECK + .96, DECK + 1.02, z - .04, z + .04, WHITE)
    kit.hull([f.at(x, h, w) for x in (edges[0], edges[3]) for h in (DECK, DECK + 1.1) for w in (z - .07, z + .07)], "body")
    kit.hull([f.at(x, h, w) for x in (edges[4], edges[-1]) for h in (DECK, DECK + 1.1) for w in (z - .07, z + .07)], "body")


def deck_rails():
    """Railings where the deck has an open edge; elsewhere the shops' walls stand against it."""
    f = station
    for x0, z0, x1, z1 in ((-HX + .1, -HZ + .1, -HX + .1, -6.25), (-HX + .1, -2.15, -HX + .1, -1.3), (-HX + .1, 1.3, -HX + .1, 1.85),
                           (HX - .1, -HZ + .1, HX - .1, -5.05), (HX - .1, -.95, HX - .1, -.9), (HX - .1, 1.3, HX - .1, 3.3), (7.7, -HZ + .1, HX - .1, -HZ + .1)):
        rail([spot(f, x0, z0), spot(f, x1, z1)], DECK)
    for x in (-HX + .1, HX - .1):                                          # a striped barrier where the track leaves
        for y in (.62, 1.0):
            for k in range(6):
                z = -1.25 + 2.5 * k / 6
                kit.block(f, x - .04, x + .04, DECK + y, DECK + y + .16, z, z + 2.5 / 6, (RED, WHITE)[k % 2])
        for z in (-1.28, 1.28):
            kit.block(f, x - .07, x + .07, DECK, DECK + 1.25, z - .07, z + .07, YELLOW)
        kit.hull([f.at(x + s, y, z) for s in (-.05, .05) for y in (DECK, DECK + 1.15) for z in (-1.3, 1.3)], "body")


# The roof is a comet: a round, lifted head to the west, and a tail of stripes that end where they like.
HEAD, NECK = -12.3, -7.4
STRIPES = ((RED, 9.4), (WHITE, 10.6), (BLUE, 8.7), (YELLOW, 11.0), (WHITE, 9.0), (RED, 10.3), (TEAL, 8.4))


def roof_half(x):
    return 5.0 * math.sqrt(max(0.0, 1 - ((NECK - x) / (NECK - HEAD)) ** 2)) if x < NECK else 5.0 - 1.3 * (x - NECK) / 18.4


def roof_at(x, v):
    """The roof's point at x and v (-1 its north edge, 1 its south): local x, y, z."""
    rise = 2.5 * ((2 - x) / 14.3) ** 2 if x < 2 else 1.0 * ((x - 2) / 9) ** 2
    w = roof_half(x)
    return x, DECK + 3.4 + rise + 1.0 * (1 - v * v) * (w / 5.0) ** .7, -.6 + v * w


def roof():
    f, n = station, len(STRIPES)
    p = lambda x, v, down=0.0: f.at(*(np.array(roof_at(x, v)) - (0, down, 0)))  # noqa: E731
    for k, (tint, end) in enumerate(STRIPES):
        v = [-1 + 2 * (k + j / 2) / n for j in range(3)]
        xs = [*(HEAD + .02 + (NECK - HEAD) * (1 - math.cos(math.pi / 2 * i / 7)) for i in range(7)), *np.linspace(NECK, end, 12)]
        for a, b in zip(xs, xs[1:]):
            for c, d in zip(v, v[1:]):
                kit.quad(p(a, c), p(b, c), p(b, d), p(a, d), tint, "paint", UP)
                kit.quad(p(a, c, .16), p(b, c, .16), p(b, d, .16), p(a, d, .16), "#f4f1e8", "boards", -UP)
        for c, d in zip(v, v[1:]):
            kit.quad(p(end, c), p(end, d), p(end, d, .16), p(end, c, .16), WHITE, "paint", f.way(1, 0))
        for side, other in ((v[0], k - 1), (v[-1], k + 1)):                # the tail's fingers have sides
            start = STRIPES[other][1] if 0 <= other < n else None
            if start is not None and start < end:
                kit.quad(p(start, side), p(end, side), p(end, side, .16), p(start, side, .16), WHITE, "paint", f.way(0, -1 if side == v[0] else 1))
    # A lit rim round the head and down both edges.
    for v in (-1, 1):
        xs = [*(HEAD + (NECK - HEAD) * (1 - math.cos(math.pi / 2 * i / 9)) for i in range(9)), *np.linspace(NECK, STRIPES[0 if v < 0 else -1][1], 13)]
        for a, b in zip(xs, xs[1:]):
            kit.tube(p(a, v, .08), p(b, v, .08), .13, colour=YELLOW, sides=7, caps=False)
            q = (p(a, v, .08) + p(b, v, .08)) / 2
            for t in (.25, .75):
                q = p(a, v, .08) * (1 - t) + p(b, v, .08) * t
                kit.ball(q + f.way(0, v) * .12 - UP * .05, .055, BULB, "glow", 5, 3)
    # Ribs under it, on three trees of steel that stand by the track, out of everybody's way.
    for x in (-9.6, -6.6, -3.6, -.6, 2.4, 5.4):
        for a, b in zip(np.linspace(-.97, .97, 9), np.linspace(-.97, .97, 9)[1:]):
            kit.tube(p(x, a, .24), p(x, b, .24), .075, colour=WHITE, sides=6, caps=False)
    for x in (-6.0, -.6, 4.9):
        foot, fork = f.at(x, DECK, 1.55), f.at(x, DECK + 2.5, 1.55)
        kit.tube(foot, foot + UP * .05, .26, colour=STEEL, sides=10)
        kit.tube(foot, fork, .15, .12, RED, sides=10)
        kit.solid(Point(*spot(f, x, 1.55)).buffer(.15, 2), DECK, DECK + 2.6, "metal")
        for dx, v in ((-2.2, .72), (2.2, .72), (-2.2, -.5), (2.2, -.5)):
            kit.tube(fork - UP * .12, p(x + dx, v, .28), .085, .06, RED, sides=7)
    xs = np.linspace(HEAD + .5, 9.5, 8)
    for a, b in zip(xs, xs[1:]):
        for c, d in zip((-1, -.5, 0, .5), (-.5, 0, .5, 1)):
            kit.hull([p(x, v, h) for x in (a, b) for v in (c, d) for h in (0, .3)], "metal")
    # Round lamps under the ribs.
    for k, (x, v) in enumerate(((-8.1, -.35), (-2.1, -.4), (3.9, -.4), (.9, .45))):
        q = p(x, v, .16)
        kit.tube(q, q - UP * .3, .02, colour=DARK, sides=5)
        kit.tube(q - UP * .42, q - UP * .3, .3, .1, NAVY, sides=12)
        kit.tube(q - UP * .44, q - UP * .42, .25, colour=BULB, material="glow", sides=12)
        lamp("Comet", q - UP * .7, "#ffe2b0", 2.2, 7.5)


def name_board():
    """COMET over the west stair, its star and tail above the letters, held off the roof's head."""
    f = station
    b = Frame(*spot(f, HEAD - .55, -1.6), math.atan2(f.s, f.c) + math.pi / 2)
    y = DECK + 5.0
    if np.dot(b.way(0, 1), f.way(-1, 0)) < 0:
        b = Frame(*spot(f, HEAD - .55, -1.6), math.atan2(f.s, f.c) - math.pi / 2)
    big_sign(b, "COMET", 0, y, 0, 1.75)
    for k, (tint, long) in enumerate(((RED, 3.6), (YELLOW, 4.3), (WHITE, 3.3), (TEAL, 3.9))):
        top = 1.62 + .24 * k
        tail = Polygon([(1.6, top), (1.6, top + .24), (1.6 - long, top + .3 + .32 * k), (1.6 - long + .3, top + .16 + .3 * k)])
        flat_shape(b, tail, 0, y, -.02 - .02 * k, tint, depth=.1)
    flat_shape(b, star(1.25, .5, .2), 2.0, y + 2.1, .06, RED, depth=.24)
    flat_shape(b, star(1.02, .5, .2), 2.0, y + 2.1, .08, YELLOW, "glow")
    bulbs(b, star(1.14, .5, .2), 2.0, y + 2.1, .1, .3, .05)
    for x in (-2.2, 0, 2.2):
        kit.tube(b.at(x, y - .8, -.2), b.at(x * .75, y + .1, -2.3), .07, colour=WHITE, sides=6)
        kit.tube(b.at(x, y + .8, -.2), b.at(x * .75, y + .35, -2.4), .07, colour=WHITE, sides=6)
    c = [b.at(x, y + h, z) for x in (-2.9, 2.9) for h in (-1.4, 1.4) for z in (-.22, 0)]
    kit.hull(c, "metal")


def arch(at_x, z, half, y, text, under, out):
    """A gateway over the foot of a stair."""
    f = station
    g = Frame(*spot(f, at_x, z), math.atan2(f.s, f.c) + (math.pi if out < 0 else 0))
    for s in (-1, 1):
        kit.tube(g.at(s * half, 0, 0), g.at(s * half, y + .75, 0), .11, colour=YELLOW, sides=10)
        kit.tube(g.at(s * half, 0, 0), g.at(s * half, .3, 0), .19, colour=NAVY, sides=10)
        kit.ball(g.at(s * half, y + .86, 0), .17, BULB, "glow", 8, 5)
        kit.solid(Point(*g.at(s * half, 0, 0)[[0, 2]]).buffer(.12, 2), 0, y, "metal")
    big_sign(g, text, 0, y, .13, .72, wide=2 * half - .5)
    kit.block(g, -half, half, y - .06, y + .06, -.16, -.08, YELLOW)
    flat_shape(g, panel(2 * half - .5, 1.1, .2), 0, y, -.13, NAVY)
    back = Frame(*g.at(0, 0, -.14)[[0, 2]], math.atan2(g.s, g.c) + math.pi)
    words(back, under, 0, y, .06, .42, WHITE, "glow", 2 * half - 1.1)
    flat_shape(back, panel(2 * half - .5, 1.1, .2), 0, y, .02, TEAL, depth=.05)
    return g


def booth():
    """The operator's booth in the corner by the gift shop: a panel of buttons, a stool, and a mug."""
    f = station
    x0, x1, z0, z1 = -10.75, -8.2, 4.45, 6.85
    kit.block(f, x0, x1, DECK, DECK + .95, z0, z1, "#f3efe4", "boards")
    kit.block(f, x0 - .03, x1 + .03, DECK, DECK + .16, z0 - .03, z1, NAVY)
    kit.block(f, x0 - .04, x1 + .04, DECK + .95, DECK + 1.02, z0 - .04, z1, RED)
    kit.block(f, x0, x1, DECK + 1.02, DECK + 2.35, z1 - .06, z1, "#e7ddc6", "boards")
    kit.block(f, x0, x0 + .06, DECK + 1.02, DECK + 2.35, z0, z1, "#e7ddc6", "boards")
    for x, z in ((x1, z0), (x0, z0), (x1, z1), (x1, z0 + 1.2), ((x0 + x1) / 2, z0)):
        kit.block(f, x - .05, x + .05, DECK + 1.02, DECK + 2.35, z - .05, z + .05, RED)
    up = [(x0, z0), (x1, z0)], [(x1, z0), (x1, z1)]
    for (a, b), out in zip(up, (f.way(0, -1), f.way(1, 0))):
        kit.quad(f.at(a[0], DECK + 1.02, a[1]), f.at(b[0], DECK + 1.02, b[1]), f.at(b[0], DECK + 2.35, b[1]), f.at(a[0], DECK + 2.35, a[1]), "#d5eefa", "glass", out)
    # The panel stands on the booth's own sill, so it reads through the glass.
    prism(f, [(z0 + .15, DECK + 1.02), (z0 + .85, DECK + 1.02), (z0 + .85, DECK + 1.42), (z0 + .15, DECK + 1.12)], x0 + .3, x1 - .3, "#9da7ae")
    slope = lambda x, t, h=.0: f.at(x, DECK + 1.12 + .3 * t + h, z0 + .15 + .7 * t)  # noqa: E731
    for k in range(18):
        tint = (GREEN, YELLOW, RED, BLUE, WHITE)[(k * 3) % 5]
        kit.ball(slope(x0 + .5 + .19 * (k % 9), .3 + .32 * (k // 9), .02), .04, tint, "glow" if k % 3 else "paint", 6, 3)
    kit.tube(slope(x1 - .5, .5), slope(x1 - .5, .5, .1), .11, .13, RED, sides=10)
    kit.block(f, x0 + .35, x0 + .95, DECK + 1.5, DECK + 1.95, z0 + 1.0, z0 + 1.05, DARK)
    kit.quad(*[f.at(x, y, z0 + .995) for x, y in ((x0 + .39, DECK + 1.54), (x0 + .91, DECK + 1.54), (x0 + .91, DECK + 1.91), (x0 + .39, DECK + 1.91))], "#7fd8ff", "glow", f.way(0, -1))
    kit.tube(f.at(x0 + 1.5, DECK + 1.02, z0 + 1.1), f.at(x0 + 1.5, DECK + 1.13, z0 + 1.1), .045, colour=TEAL, sides=8)
    # Its roof lifts to the front, like the big one.
    prism(f, [(z0 - .55, DECK + 2.68), (z1, DECK + 2.35), (z1, DECK + 2.47), (z0 - .55, DECK + 2.84)], x0 - .1, x1 + .25, YELLOW)
    prism(f, [(z0 - .57, DECK + 2.64), (z0 - .5, DECK + 2.64), (z0 - .5, DECK + 2.88), (z0 - .57, DECK + 2.88)], x0 - .12, x1 + .27, RED)
    g = Frame(*spot(f, (x0 + x1) / 2, z0 - .02), math.atan2(f.s, f.c) + math.pi)
    words(g, "RIDE CONTROL", 0, DECK + .56, .03, .26, NAVY, wide=2.1)
    e = Frame(*spot(f, x1, (z0 + z1) / 2), math.atan2(f.s, f.c) - math.pi / 2)
    door(e, -.35, .85, 1.0, RED, solid_leaf=False, y=DECK) if False else None
    words(e, "SMILE!", -.1, DECK + .62, .02, .24, RED)
    words(e, "IT'S ON CAMERA", -.1, DECK + .36, .02, .13, NAVY, wide=1.8)
    kit.solid(f.area(x0, x1, z0, z1), DECK, DECK + 1.02, "wood")
    kit.solid(f.area(x0, x1, z0, z1), DECK + 1.02, DECK + 2.6, "glass")
    lamp("Comet", f.at((x0 + x1) / 2, DECK + 2.1, z0 + 1.2), "#fff0cc", 1.0, 3.2)


def deck_things():
    f = station
    turn = math.atan2(f.s, f.c)
    south = Frame(*spot(f, 0, HZ), turn + math.pi)                         # the shop's wall behind the deck, seen from the deck
    # Lockers for hats and phones, one left open with a bag in it.
    for k in range(9):
        x = 5.2 - .5 * k                                                   # south's x runs west
        for j in range(2):
            y, tint = DECK + .1 + .88 * j, (BLUE, YELLOW, RED, TEAL)[(k * 2 + j) % 4]
            if (k, j) == (3, 1):
                kit.block(south, x - .24, x + .24, y, y + .86, .02, .04, DARK)
                kit.block(south, x - .28, x - .25, y + .02, y + .84, .5, .95, tint)
                kit.block(south, x - .17, x + .15, y + .02, y + .42, .1, .42, PINK, "canvas")
                continue
            kit.block(south, x - .235, x + .235, y, y + .86, .02, .5, tint)
            kit.block(south, x - .14, x + .14, y + .62, y + .72, .5, .512, WHITE)
            kit.block(south, x + .15, x + .18, y + .36, y + .48, .5, .53, "#e9ecef", "chrome")
    for a, b, y0, y1 in ((.95, 5.46, 0, .1), (.95, 5.46, 1.86, 1.95)):
        kit.block(south, a, b, DECK + y0, DECK + y1, .0, .54, NAVY)
    for x in (.95, 5.44):
        kit.block(south, x, x + .02, DECK, DECK + 1.9, 0, .52, NAVY)
    kit.block(south, .97, 5.44, DECK + .1, DECK + 1.86, .0, .02, NAVY)
    kit.solid(f.area(-5.46, -.95, HZ - .52, HZ), DECK, DECK + 1.95, "metal")
    # You must be this tall: a star with its arm out.
    h = Frame(*spot(f, -10.5, -6.62), turn - math.pi / 2)
    kit.tube(h.at(0, DECK, 0), h.at(0, DECK + 1.5, 0), .05, colour=NAVY, sides=8)
    flat_shape(h, panel(.62, 1.25, .1), 0, DECK + .72, .06, TEAL, depth=.05)
    flat_shape(h, star(.52, .55), 0, DECK + 1.72, .08, YELLOW, depth=.07)
    for s in (-.13, .13):
        kit.ball(h.at(s, DECK + 1.78, .09), (.05, .07, .03), DARK, sides=6, rings=4)
    kit.block(h, .2, 1.0, DECK + 1.2, DECK + 1.32, .0, .06, RED)
    words(h, "THIS TALL", .62, DECK + 1.26, .065, .075, WHITE)
    for k, line in enumerate(("YOU MUST", "BE AT LEAST", "120 CM", "NO TIPTOES")):
        words(h, line, 0, DECK + 1.05 - .24 * k, .065, .13 if k != 2 else .18, WHITE if k != 2 else YELLOW, wide=.54)
    # Ride rules on the wall by the lake stair, and a clock over them.
    n = Frame(*spot(f, -8.5, -HZ), turn)
    flat_shape(n, panel(2.7, 1.62, .1), 0, DECK + 1.25, .05, RED, depth=.05)
    flat_shape(n, panel(2.56, 1.48, .08), 0, DECK + 1.25, .06, CREAM)
    words(n, "RIDE RULES", 0, DECK + 1.78, .07, .22, RED)
    for k, line in enumerate(("1  HATS OFF. PHONES AWAY.", "2  ARMS UP IS FINE. SHOES OFF IS NOT.", "3  KEEP YOUR LUNCH TO YOURSELF.", "4  SCREAMING IS FREE.")):
        words(n, line, 0, DECK + 1.49 - .2 * k, .07, .115, NAVY, wide=2.3)
    # The queue's last bend, along the lake side, in rails you can see over.
    for k in range(3):
        x = 2.0 + 2.05 * k
        if prop_box("queue_rail"):
            place("Comet", "queue_rail", f.at(x + 1, DECK, -5.35), -math.degrees(turn), solid=None)
        else:
            rail([spot(f, x, -5.35), spot(f, x + 2, -5.35)], DECK, YELLOW, solid=False)
    kit.hull([f.at(x, y, z) for x in (2, 8.1) for y in (DECK, DECK + 1.05) for z in (-5.39, -5.31)], "body")
    w = Frame(*spot(f, 5, -HZ), turn)
    flat_shape(w, panel(3.4, 1.1, .1), 0, DECK + 1.15, .04, NAVY, depth=.04)
    words(w, "WAIT FROM HERE", -.3, DECK + 1.38, .05, .2, WHITE, wide=2.4)
    words(w, "15 MINUTES", -.3, DECK + 1.02, .05, .3, YELLOW, "glow", 2.4)
    flat_shape(w, star(.32, .5, .2), 1.32, DECK + 1.15, .05, YELLOW)
    # The queue's television, hung under the roof.
    t = Frame(*spot(f, 3.0, -3.7), turn + math.pi)
    top = roof_at(3.0, -.7)[1] - .15
    kit.tube(t.at(0, DECK + 3.0, -.04), t.at(0, top, -.04), .035, colour=DARK, sides=6)
    kit.block(t, -.75, .75, DECK + 2.62, DECK + 3.45, -.09, .0, DARK)
    flat_shape(t, panel(1.4, .72, .03), 0, DECK + 3.035, .005, "#1f6fd0", "glow")
    words(t, "RIDE STOPPED", 0, DECK + 3.17, .012, .17, WHITE, "glow", 1.2)
    words(t, "PLEASE LEAVE BY THE STAIRS", 0, DECK + 2.9, .012, .1, YELLOW, "glow", 1.25)
    # What people dropped.
    yaw = -math.degrees(turn)
    place("Comet", "teddy_pink", f.at(-1.2, DECK, -2.3), yaw + 130, solid=None)
    place("Comet", "pushchair", f.at(9.9, DECK, -6.3), yaw + 200)
    place("Comet", "fire_extinguisher", f.at(-7.85, DECK, 6.75), yaw + 180, solid=None)
    place("Comet", "park_bin_red", f.at(1.6, DECK, 6.6), yaw + 180)


def comet():
    """The coaster's way in: a platform you climb from every side."""
    f = station
    under_deck()
    for side, (at, width, run) in WAYS.items():
        far = {"w": (-HX - run, at), "e": (HX + run, at), "n": (at, -HZ - run), "s": (at, HZ + run)}[side]
        near = {"w": (-HX, at), "e": (HX, at), "n": (at, -HZ), "s": (at, HZ)}[side]
        stairs(spot(f, *far), spot(f, *near), width, 0, DECK, skirt="#ef4f3a")
    deck_top()
    gates()
    deck_rails()
    train()
    roof()
    name_board()
    booth()
    deck_things()
    arch(-4, -12.65, 2.2, 3.75, "COMET", "TO THE LAKE", -1)
    arch(5, 16.35, 2.25, 3.75, "COMET", "GIFT SHOP", 1)
    flower_bed()


def flower_bed():
    """The bed under the track, planted as a comet: a yellow head, and a tail of colours."""
    f = station
    bed = f.area(-15.6, -HX, -1.9, 1.7)
    kit.extrude(bed.difference(f.area(-15.4, -HX, -1.7, 1.5)), 0, .9, "#f0e2c0", "brick", (CREAM, "concrete"))
    kit.extrude(bed.buffer(.05, join_style="mitre").difference(f.area(-15.45, -HX + .1, -1.75, 1.55)), .82, .92, WHITE, "concrete", under=True)
    kit.solid(bed, 0, .9, "concrete")
    kit.flat(bed.buffer(-.15), .8, "#6b4a30", "soil")
    for k in range(120):
        x, z = -15.25 + 4.0 * rng.random(), -1.55 + 2.9 * rng.random()
        if math.hypot(x + 14, z) < .5:
            continue
        head = math.hypot(x + 14.6, z + .1) < .75
        tint = YELLOW if head else (RED, "#ff7a2f", WHITE, PINK, PURPLE)[min(4, int((z + 1.55) / .59))]
        c = f.at(x, .8, z)
        kit.ball(c + UP * .07, (.17, .13, .17), rng.choice(("#4f9447", "#5fa345", "#3f7f3c")), "grass", 5, 3)
        for _ in range(2):
            kit.ball(c + (.18 * (rng.random() - .5), .2 + .07 * rng.random(), .18 * (rng.random() - .5)), (.075, .045, .075), tint, "canvas", 5, 3)


# --- The coaster --------------------------------------------------------------------------------------------
SHORE = [(-170, -26), (-44, -26), (-33, -36.2), (-15, -36.4), (-9, -35.6), (4, -35.6), (11, -34.2), (26, -34.2), (37, -29), (46, -25), (170, -25)]
LINE = -2.5                       # the track runs behind the platform
KEEP = box(-10, -35, 2, -10)      # Flume Rock carries the track here
TOWER = Point(-39, -44).buffer(4.2)


def line_of_track():
    """The Comet's line, from the station's west end round and back: (point, right, up) every half metre or so."""
    f, y = station, DECK + .12
    P = [(f.at(HX, y + .12, LINE), None), (f.at(0, y, LINE), None), (f.at(-HX, y, LINE), None), (f.at(-HX - 6, y + 1.2, LINE), None)]
    P += [(p, None) for p in ((-5, 7.5, -20), (-14, 13, -33), (-26, 22, -45), (-36.5, 30.6, -55.5), (-41.5, 34.3, -61.5), (-44.6, 34.6, -68), (-43.6, 29, -74.5),
                              (-37.5, 18.5, -79.5), (-28.5, 8.6, -80.5), (-19, 4.5, -77.5))]

    def loop(cx, cz, r, base, d, drift):
        d = np.array([d[0], 0, d[1]]) / math.hypot(*d)
        side = np.cross(d, UP)
        for k in range(0, 13):
            t = 2 * math.pi * k / 12
            p = np.array([cx, base + r * (1 - math.cos(t)), cz]) + d * r * math.sin(t) * .84 + side * drift * k / 12
            P.append((p, -d * math.sin(t) + UP * math.cos(t)))

    loop(-8, -73.5, 9.5, 3.6, (.95, .31), 4.4)
    P.extend((p, None) for p in ((3, 5.6, -65.4), (11, 12.6, -62.5), (19, 5.8, -59.8)))
    loop(28.5, -57, 7.4, 4.0, (.97, .24), 3.8)
    P.extend((p, None) for p in ((38, 5.8, -50.2), (48, 10.4, -48), (57.5, 13.2, -43.5), (63.5, 14, -35.5), (63.2, 12.8, -27), (58.4, 10.6, -20.6), (51.3, 8.0, -17.6)))
    P.append((f.at(HX + 11.5, y + 3.2, LINE), None))
    P.append((f.at(HX + 5.5, y + 1.25, LINE), None))
    pos = np.array([p for p, _ in P], float)
    n, points, given = len(P), [], []
    for i in range(n):                                             # Catmull-Rom, all the way round
        a, b, c, d = (pos[(i + k) % n] for k in (-1, 0, 1, 2))
        ua, ub = P[i][1], P[(i + 1) % n][1]
        count = max(2, int(np.linalg.norm(c - b) / .5))
        for k in range(count):
            t = k / count
            points.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
            given.append(None if ua is None or ub is None else ua * (1 - t) + ub * t)
    points = np.array(points)
    # Even steps, then ironed: hard over the lake, hardly at all by the station and Flume Rock.
    along = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([points, points[:1]]), axis=0), axis=1))]
    total, count = along[-1], int(along[-1] / .55)
    s = np.linspace(0, total, count, endpoint=False)
    even = np.column_stack([np.interp(s, along, np.r_[points[:, k], points[0, k]]) for k in range(3)])
    twist = np.array([(0, 0, 0) if u is None else u for u in given], float)
    twist = np.column_stack([np.interp(s, along, np.r_[twist[:, k], twist[0, k]]) for k in range(3)])

    def iron(values, sigma):
        k = np.arange(-24, 25)
        w = np.exp(-.5 * (k / sigma) ** 2)
        return sum(np.roll(values, -j, axis=0) * v for j, v in zip(k, w / w.sum()))

    near = np.clip((-even[:, 2] - 30) / 8, 0, 1)
    near = np.maximum(near, np.clip((even[:, 0] - 42) / 6, 0, 1))[:, None]
    even = even * (1 - near) + iron(iron(even, 3.4), 2.0) * near
    ahead = np.roll(even, -1, 0) - np.roll(even, 1, 0)
    step = np.linalg.norm(ahead, axis=1, keepdims=True) / 2
    ahead /= np.linalg.norm(ahead, axis=1, keepdims=True)
    bend = iron((np.roll(ahead, -1, 0) - np.roll(ahead, 1, 0)) / (2 * step), 4)
    ups = []
    for p, a, b, u in zip(even, ahead, bend, twist):
        lean = np.array([b[0], 0, b[2]])
        level = np.array([a[0], 0, a[2]]) / (math.hypot(a[0], a[2]) or 1)
        lean = lean - level * np.dot(lean, level)
        speed = .8 if p[2] > -62 and p[0] < 8 else 2 * max(38 - p[1], 1)      # v squared over g; slow on the lift
        lean = lean * speed * .75
        size = np.linalg.norm(lean)
        ups.append(UP + lean * (min(size, 1.35) / size if size > 1e-6 else 0))
    mix = np.linalg.norm(twist, axis=1, keepdims=True)
    mix = np.clip(iron((mix > .4).astype(float), 5), 0, 1)
    ups = iron(np.array(ups) * (1 - mix) + twist * mix, 5)
    flat = np.array([1.0 if station_box.buffer(4).contains(Point(p[0], p[2])) else 0 for p in even])[:, None]
    ups = ups * (1 - flat) + UP * flat
    path = []
    for p, a, u in zip(even, ahead, ups):
        r = np.cross(a, u)
        r /= np.linalg.norm(r)
        path.append((p, r, np.cross(r, a)))
    return path


def beam(path, half, y0, y1, colour):
    """A square girder under the track, y0..y1 below it."""
    corners = [(-half, y1), (half, y1), (half, y0), (-half, y0)]
    normal = [(0, 1), (1, 0), (0, -1), (-1, 0)]
    pts, normals = [], []
    for (p, r, u), (q, s, v) in zip(path, path[1:]):
        for k in range(4):
            (x0, h0), (x1, h1) = corners[k], corners[(k + 1) % 4]
            A, B, C, D = p + r * x0 + u * h0, p + r * x1 + u * h1, q + s * x1 + v * h1, q + s * x0 + v * h0
            m, w = r * normal[k][0] + u * normal[k][1], s * normal[k][0] + v * normal[k][1]
            pts += [A, B, C, A, C, D]
            normals += [m, m, w, m, w, w]
    kit.faces(pts, normals, colour, "paint")


def shore_at(x):
    return np.interp(x, [p[0] for p in SHORE], [p[1] for p in SHORE])


def footing(x, z, r):
    """What a leg stands on: a pier in the lake, or a block in the lawn. Returns the height it starts from."""
    if z < shore_at(x) - .3:
        kit.tube((x, -2.0, z), (x, -.62, z), r * 2.1, colour="#cfc8ba", material="concrete", sides=10)
        kit.tube((x, -.66, z), (x, -.5, z), r * 2.3, colour=YELLOW, sides=10)
        kit.tube((x, -.5, z), (x, -.42, z), r * 1.6, colour=STEEL, sides=10)
        return -.45
    kit.tube((x, -.3, z), (x, .28, z), r * 2.3, r * 2.0, "#cfc8ba", "concrete", sides=8)
    kit.tube((x, .28, z), (x, .36, z), r * 1.6, colour=STEEL, sides=10)
    return .3


def leg(foot, top, r0, r1):
    """A tapered steel leg in lengths bolted together."""
    x, z = foot
    y = footing(x, z, r0)
    a, b = np.array([x, y, z]), np.asarray(top, float)
    length = np.linalg.norm(b - a)
    kit.tube(a, b, r0, r1, STEELWORK, sides=9, caps=False)
    for k in range(1, int(length / 8.5) + 1):
        c = a + (b - a) * k * 8.5 / length
        if length - k * 8.5 < 2:
            break
        r = r0 + (r1 - r0) * k * 8.5 / length
        way = (b - a) / length
        kit.tube(c - way * .07, c + way * .07, r * 1.45, colour=STEEL, sides=9)
    if outline.buffer(.4).contains(Point(x, z)):
        kit.hull([(x + r0 * i, h, z + r0 * j) for i in (-1, 1) for j in (-1, 1) for h in (0, 6)], "metal")


def coaster():
    """The Comet: out of the station's west end, through Flume Rock, up the lift, over the top, two loops, and home."""
    path = line_of_track()
    n = len(path)
    pos = np.array([p for p, _, _ in path])
    ring = [*path, path[0]]
    top = int(np.argmax(pos[:, 1]))
    x_of = lambda p: float(np.dot(p - station.origin, station.way(1, 0)))  # noqa: E731
    in_station = lambda p: station_box.buffer(.9).contains(Point(p[0], p[2]))  # noqa: E731
    for i in range(0, n, 24):
        piece = ring[i:i + 25]
        far = pos[(i + 12) % n][2] < -36 or pos[(i + 12) % n][0] > 46
        kit.chunk = f"far_coaster_{i // 144}" if far else None
        every = 2 if far else 1
        part = piece[::every] if (len(piece) - 1) % every == 0 else piece
        kit.sweep(part, ((-.5, 0), (.5, 0)), .065, RAILS, sides=5 if far else 7)
        open_air = [q for q in part if not in_station(q[0])]
        for a, b in zip(part, part[1:]):
            if not in_station(a[0]) or not in_station(b[0]):
                beam([a, b], .19, -.52 if not far else -.78, -.2 if not far else -.38, SPINE)
        for p, r, u in part[:-1:2 if far else 2]:
            if in_station(p) or not open_air:
                continue
            for s in (-1, 1):
                low = -.3 if not far else -.45
                kit.tube(p + r * .5 * s, p + r * .16 * s + u * low, .055, colour=SPINE, sides=4, caps=False)
            kit.tube(p - r * .5 - u * .03, p + r * .5 - u * .03, .04, colour=SPINE, sides=4, caps=False)
    # The lift: a chain in its trough, stairs up one side, and a handrail.
    lift = [q for q in path[:top] if q[0][2] < -30][:-4:3]
    kit.chunk = "far_coaster_lift"
    kit.sweep(lift, ((0, -.02),), .06, DARK, sides=4)
    for (p, r, u), (q, s, v) in zip(lift, lift[1:]):
        for side in (1, -1) if p[1] < 0 else (1,):
            level, level2 = np.cross(UP, np.cross(r, UP)), np.cross(UP, np.cross(s, UP))
            a, b = p + level * .78 * side - UP * .12, q + level2 * .78 * side - UP * .12
            c, d = a + level * .7 * side, b + level2 * .7 * side
            kit.quad(a, c, d, b, "#c3c9cd", "paint", UP)
            kit.quad(a - UP * .05, c - UP * .05, d - UP * .05, b - UP * .05, "#8b949a", "paint", -UP)
            for h in (.55, 1.05):
                kit.tube(c + UP * h, d + UP * h, .03, colour=YELLOW, sides=4, caps=False)
            kit.tube(c, c + UP * 1.05, .03, colour=YELLOW, sides=4, caps=False)
            kit.tube(c - UP * .04, p - u * .5, .045, colour=SPINE, sides=4, caps=False)
    # The train the lift was carrying, stopped short of the top.
    start = int(np.argmin(np.abs(pos[:top, 1] - 26.5)))
    kit.chunk = "far_coaster_train"
    for k in range(5):
        p, r, u = path[start - round(k * 2.42 / .55)]
        rough_car(Tilt(p, r, u), (RED, YELLOW, RED, BLUE, RED)[k], k == 0)
    # Brakes on the way home: fins between the rails.
    for i in range(n):
        p, r, u = path[i]
        if HX + 6.5 < x_of(p) < HX + 17 and abs(p[2] + 16.5) < 3 and i % 2 == 0:
            kit.chunk = None
            q = path[(i + 1) % n][0]
            for s in (-.13, .13):
                kit.quad(p + r * s - u * .1, q + r * s - u * .1, q + r * s + u * .1, p + r * s + u * .1, "#e9ecef", "chrome", r * s)
    supports(path, pos)
    kit.chunk = None


def supports(path, pos):
    n, last = len(path), -99.0
    busy = unary_union([outline.buffer(.9), TOWER, KEEP, *[b.buffer(.8) for b in bays]])
    fits = lambda x, z: not busy.contains(Point(x, z))  # noqa: E731

    def clear_of_track(a, b, own):
        """No leg goes through another stretch of the ride."""
        a, b = np.asarray(a, float), np.asarray(b, float)
        for t in np.linspace(0, .93, 14):
            q = a + (b - a) * t
            d = np.linalg.norm(pos - q, axis=1)
            d[np.minimum(np.abs(np.arange(n) - own), n - np.abs(np.arange(n) - own)) < 14] = 99
            if d.min() < 1.5:
                return False
        return True

    for i, (p, r, u) in enumerate(path):
        s = i * .55
        far = p[2] < -36 or p[0] > 46
        gap = 9.5 if p[1] > 12 else 8.0
        if s - last < gap or p[1] < 2.6 or station_box.buffer(1).contains(Point(p[0], p[2])):
            continue
        kit.chunk = f"far_supports_{i // 200}" if far else None
        level = np.array([r[0], 0, r[2]]) / (math.hypot(r[0], r[2]) or 1)
        under = p - u * (.78 if far else .5)
        if u[1] > .5 and fits(under[0], under[2]):
            tall = under[1]
            if tall > 15:                                                  # two legs, spread, with a tie between
                feet = [under + level * tall * .23 * k for k in (-1, 1)]
                if all(fits(q[0], q[2]) and clear_of_track((q[0], 0, q[2]), under, i) for q in feet):
                    for q in feet:
                        leg((q[0], q[2]), under, .34, .2)
                    for h in (.34, .67):
                        a, b = (q * (1, 0, 1) + (under - q * (1, 0, 1)) * h for q in feet)
                        kit.tube(a, b, .12, colour=STEELWORK, sides=7, caps=False)
                    last = s
            elif clear_of_track((under[0], 0, under[2]), under - UP * .6, i):
                leg((under[0], under[2]), under, .28 if tall > 7 else .22, .17)
                last = s
            if last == s:
                kit.tube(under - u * .08, under + u * .12, .3, colour=SPINE, sides=8)
    # The loops hang from a tall goalpost each, outside the track.
    for i in range(1, n - 1):
        if pos[i][1] > pos[i - 1][1] and pos[i][1] >= pos[i + 1][1] and path[i][2][1] < -.6:
            p, r, u = path[i]
            kit.chunk = f"far_supports_{i // 200}"
            level = np.array([r[0], 0, r[2]]) / math.hypot(r[0], r[2])
            crown = p - u * .8
            feet = [crown + level * 5.2 * k for k in (-1, 1)]
            for q in feet:
                leg((q[0], q[2]), crown + UP * .1, .36, .22)
            for off in (-1, 1):                                            # and a post to each shoulder
                span = range(i - 60, i + 60)
                j = max((j for j in span if (j - i) * off > 0), key=lambda j: np.linalg.norm((pos[j % n] - p)[[0, 2]]) if abs(path[j % n][2][1]) < .25 else -1)
                q, _, v = path[j % n]
                hold = q - v * .78
                leg((hold[0] - v[0] * 1.2, hold[2] - v[2] * 1.2), hold, .3, .2)
    kit.chunk = None




def build():
    comet()
    coaster()

