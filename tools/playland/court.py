"""Carousel Court in the middle, and the food terrace and Top Dog south of it."""

import math

import numpy as np
from shapely.affinity import rotate, scale, translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401
from playland.kit import lettering

GOLD, BRASS, BULB, SKY = "#ffc93c", "#f2b632", "#fff2b8", "#bfe6f7"
CX, CZ = 0.0, 0.0
SOFFIT = UPPER - .22
RIM = UPPER + 3.25          # the top of the canopy's posts


# --- Shapes of its own -------------------------------------------------------------------------------
def pick(colour, *index):
    return colour(*index) if callable(colour) else colour


def surface(grid, colour, material="paint", middle=None, flip=False):
    """A smooth skin over a (rows, columns, 3) grid of points; `colour` is one, or a function of (row,
    column). It faces away from each row's middle, or from `middle`, or the other way with `flip`."""
    p = np.asarray(grid, float)
    n = np.cross(np.gradient(p, axis=1), np.gradient(p, axis=0))
    if np.allclose(p[:, 0], p[:, -1]):                         # closed round: no crease where it meets
        seam = np.cross((p[:, 1] - p[:, -2]) / 2, np.gradient(p[:, 0], axis=0))
        n[:, 0] = n[:, -1] = seam
    size = np.linalg.norm(n, axis=2, keepdims=True)
    centre = p[:, :-1].mean(axis=1, keepdims=True) if middle is None else np.asarray(middle, float)
    n = np.where(size > 1e-9, n / np.maximum(size, 1e-9), (p - centre) / np.maximum(np.linalg.norm(p - centre, axis=2, keepdims=True), 1e-9))
    if (np.einsum("ijk,ijk->ij", n, p - centre).sum() < 0) != flip:
        n = -n
    groups = {}
    for i in range(p.shape[0] - 1):
        for j in range(p.shape[1] - 1):
            groups.setdefault(pick(colour, i, j), []).append((i, j))
    for tint, cells in groups.items():
        i, j = np.array(cells).T
        order = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j), (i + 1, j + 1), (i, j + 1))
        kit.faces(np.stack([p[c] for c in order], 1).reshape(-1, 3), np.stack([n[c] for c in order], 1).reshape(-1, 3), tint, material)


def lathe(profile, colour, material="paint", sides=48, a0=0.0, a1=math.tau, centre=(CX, CZ)):
    """A profile of (radius, height) turned about an upright axis. It faces out where the profile climbs and
    up where it comes in. `colour` may be a function of (step round, step along)."""
    turns = np.linspace(a0, a1, sides + 1)
    for s, ((r0, y0), (r1, y1)) in enumerate(zip(profile, profile[1:])):
        length = math.hypot(r1 - r0, y1 - y0) or 1
        out, rise = (y1 - y0) / length, (r0 - r1) / length
        groups = {}
        for k in range(sides):
            groups.setdefault(pick(colour, k, s), []).append(k)
        for tint, ks in groups.items():
            points, normals = [], []
            for k in ks:
                (c0, s0), (c1, s1) = ((math.cos(t), math.sin(t)) for t in turns[k:k + 2])
                a, b, c, d = ((centre[0] + r * u, y, centre[1] + r * v) for r, y, u, v in ((r0, y0, c0, s0), (r0, y0, c1, s1), (r1, y1, c1, s1), (r1, y1, c0, s0)))
                m, n = (c0 * out, rise, s0 * out), (c1 * out, rise, s1 * out)
                points += [a, b, c, a, c, d]
                normals += [m, n, n, m, n, m]
            kit.faces(points, normals, tint, material)


def twisted(foot, y1, radius, sides=7, step=.18, turn=9.0):
    """A twisted brass pole from `foot` up to y1: a rope of three strands."""
    rows = []
    for y in np.linspace(foot[1], y1, max(2, round((y1 - foot[1]) / step)) + 1):
        t = np.linspace(0, math.tau, sides + 1)
        r = radius * (1 + .2 * np.cos(3 * (t - turn * (y - foot[1]) / 3)))
        rows.append(np.column_stack([foot[0] + r * np.cos(t), np.full(sides + 1, y), foot[2] + r * np.sin(t)]))
    surface(rows, BRASS, "chrome")


def pipe(points, radius, colour, material="paint", sides=6):
    """A bent bar through points."""
    p = np.asarray(points, float)
    way = np.gradient(p, axis=0)
    way /= np.linalg.norm(way, axis=1, keepdims=True)
    side = np.cross(way, UP)
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    kit.sweep(list(zip(p, side, np.cross(side, way))), [(0, 0)], radius, colour, material, sides)


def bulb(at_, size=.055, way=-UP):
    """A lit bulb, domed toward `way`."""
    way = np.asarray(way, float)
    u = np.cross(way, UP if abs(way[1]) < .9 else (1.0, 0, 0))
    u = u / np.linalg.norm(u) * size
    v, tip = np.cross(way, u), at_ + way * size * .9
    rim = [at_ + u * math.cos(t) + v * math.sin(t) for t in np.linspace(0, math.tau, 8)]
    kit.faces([q for a, b in zip(rim, rim[1:]) for q in (a, b, tip)], [way] * 21, BULB, "glow")


class Face:
    """An upright face from its bottom left corner, seen from outside: u right, y up, w out of it."""

    def __init__(self, left, right, y=0.0):
        left, right = np.asarray(left, float), np.asarray(right, float)
        self.long = float(np.hypot(*(right - left)))
        d = (right - left) / self.long
        self.f = Frame(left[0], left[1], math.atan2(d[1], d[0]), y)
        self.right, self.out = self.f.way(1, 0), self.f.way(0, 1)
        self.at = self.f.at
        self.yaw = math.degrees(math.atan2(self.out[0], self.out[2]))

    def plate(self, shape, w, colour, material="paint", depth=0.0):
        kit.plate(shape, self.at(0, 0, w), self.right, UP, colour, material, depth)

    def block(self, u0, u1, y0, y1, w0, w1, colour, material="paint", surface=None):
        kit.block(self.f, u0, u1, y0, y1, w0, w1, colour, material, surface)

    def text(self, words, u, y, height, w, colour=WHITE, material="paint", depth=0.0):
        self.plate(translate(lettering(words, height, FONT), u, y), w, colour, material, depth)

    def quad(self, corners, colour, material="paint", out=None):
        kit.quad(*[self.at(*c) for c in corners], colour, material, out)


def oval(x, y, rx, ry, n=6):
    return scale(Point(x, y).buffer(1, n), rx, ry)


def star(x, y, r, points=5, inner=.45):
    return Polygon([(x + q * math.sin(math.pi * k / points), y + q * math.cos(math.pi * k / points)) for k in range(2 * points) for q in [r if k % 2 == 0 else r * inner]])


def picture(name, x, y, s):
    """A little painting about (x, y), 2.4 s wide and 1 s tall: (shape, colour), back to front."""
    P = lambda *p: Polygon([(x + a * s, y + b * s) for a, b in p])  # noqa: E731
    O = lambda a, b, rx, ry, n=6: oval(x + a * s, y + b * s, rx * s, ry * s, n)  # noqa: E731, E741
    L = lambda w, *p: LineString([(x + a * s, y + b * s) for a, b in p]).buffer(w * s, 2)  # noqa: E731
    hills = [(O(-.7, -.62, .75, .5), "#7cc65a"), (O(.55, -.7, .95, .55), "#57ab4c")]
    if name == "balloon":
        return [(O(.85, .3, .13, .13), YELLOW), *hills, (O(-.1, .16, .3, .33), RED), (O(-.1, .16, .1, .33), WHITE),
                (P((-.19, -.28), (-.01, -.28), (-.03, -.42), (-.17, -.42)), "#9a5b2c"), (O(-.75, .22, .13, .15), ORANGE), (O(.42, .1, .1, .12), PURPLE)]
    if name == "boat":
        return [(O(-.8, .28, .16, .16), YELLOW), (P((-1.15, -.45), (1.15, -.45), (1.15, -.2), (-1.15, -.2)), BLUE),
                (P((-.4, -.16), (.5, -.16), (.32, -.36), (-.24, -.36)), RED), (P((.02, -.12), (.02, .46), (-.42, -.12)), WHITE), (P((.07, -.12), (.07, .36), (.42, -.12)), YELLOW),
                (L(.02, (-.9, -.32), (-.7, -.28), (-.5, -.32)), WHITE), (L(.02, (.6, -.32), (.8, -.28), (1., -.32)), WHITE)]
    if name == "coaster":
        loop = [(-1.1, -.1), (-.8, .32), (-.5, .1), (-.2, -.36), (.25, -.3)] + [(.2 + .36 * math.sin(t), .04 - .36 * math.cos(t)) for t in np.linspace(.4, math.tau, 12)] + [(.6, -.32), (1.1, .0)]
        return [*hills, (L(.035, *loop), RED), (P((-.95, .3), (-.72, .46), (-.62, .32), (-.82, .17)), YELLOW)]
    if name == "dog":
        return [(O(0, -.5, 1.1, .18), "#57ab4c"), (O(-.05, -.08, .62, .19), "#a5562a"), (O(.62, .14, .24, .19), "#a5562a"), (O(.86, .08, .16, .09), "#a5562a"),
                (O(1.0, .1, .05, .05), "#22181a"), (O(.5, .04, .1, .22), "#713517"), (O(.68, .2, .035, .045), "#22181a"),
                *[(P((a, -.42), (a + .13, -.42), (a + .13, -.15), (a, -.15)), "#a5562a") for a in (-.55, -.36, .24, .42)],
                (L(.035, (-.64, -.02), (-.84, .12), (-.88, .3)), "#a5562a"), (P((-.42, .1), (.3, .1), (.3, -.18), (-.42, -.18)), RED)]
    if name == "ice":
        return [(P((-.2, -.02), (.2, -.02), (0, -.48)), "#e0a04e"), (O(-.13, .08, .18, .17), PINK), (O(.13, .08, .18, .17), "#fff1c9"), (O(0, .3, .18, .16), "#8a4a2a"),
                (O(.02, .47, .055, .055), RED), *[(star(x + a * s, y + b * s, .12 * s), YELLOW) for a, b in ((-.75, .15), (.75, .15), (-.55, -.25), (.55, -.25))]]
    if name == "duck":
        return [(P((-1.15, -.45), (1.15, -.45), (1.15, -.26), (-1.15, -.26)), BLUE), (O(-.06, -.14, .46, .24), YELLOW), (O(.32, .2, .2, .2), YELLOW),
                (P((.48, .24), (.72, .15), (.48, .08)), ORANGE), (O(.36, .25, .035, .04), "#22181a"), (O(-.12, -.1, .22, .11), "#f2a81d"), (P((-.45, -.02), (-.68, .16), (-.4, .1)), YELLOW)]
    if name == "stars":
        return [(star(x + a * s, y + b * s, r * s), c) for a, b, r, c in ((0, 0, .42, YELLOW), (-.72, .08, .24, WHITE), (.72, .08, .24, WHITE), (-1.05, -.22, .13, YELLOW), (1.05, -.22, .13, YELLOW))]
    return []


def painting(face, name, x, y, s, w, clip=None):
    for k, (shape, colour) in enumerate(picture(name, x, y, s)):
        face.plate(shape.intersection(clip) if clip is not None else shape, w + .004 * k, colour)


# --- The carousel ----------------------------------------------------------------------------------------
def at(r, a, y=0.0):
    return np.array([CX + r * math.cos(a), y, CZ + r * math.sin(a)])


def out(a):
    return np.array([math.cos(a), 0, math.sin(a)])


def chord(r, a0, a1, y=0.0):
    """The face over the arc a0 to a1 of a circle, seen from outside it."""
    return Face(at(r, a1)[[0, 2]], at(r, a0)[[0, 2]], y)


def sector(r0, r1, a0, a1, y0, y1, stuff, parts=3):
    kit.hull([at(r, a, y) for r in (r0, r1) for a in np.linspace(a0, a1, parts + 1) for y in (y0, y1)], stuff)


CORE, OUTER = .8, 3.2                                       # the stair's inside and the drum's wall
FOOT, TURN = math.radians(100), math.radians(235)          # where the stair starts, and how far it winds
HEAD = FOOT + TURN
OPEN = math.radians(43), math.radians(123)                 # the drum's doorway
LANDING = math.radians(400)
BAYS = [math.radians(123 + 20 * k) for k in range(15)]     # the drum's flat panels, all the way back to the doorway
HORSES = [math.radians(a + 8 + 16 * k) for a in (20, 110, 200, 290) for k in range(3)]
POSTS = [math.radians(20 + 45 * k) for k in range(8)]


def platform():
    disc = Point(CX, CZ).buffer(7.16, 12)
    rings = [(0, 3.4, "#e6c08c", "planks"), (3.4, 5.15, "#f0d6a6", "planks"), (5.15, 5.3, RED, "paint"), (5.3, 6.8, "#dcb47c", "planks"), (6.8, 7.0, RED, "paint"), (7.0, 7.16, BRASS, "paint")]
    for r0, r1, tint, stuff in rings:
        kit.flat(Point(CX, CZ).buffer(r1, 12).difference(Point(CX, CZ).buffer(r0, 12) if r0 else Polygon()), .1, tint, stuff)
    lathe([(7.2, 0), (7.23, .05), (7.2, .09), (7.16, .1)], lambda k, s: RED if s == 0 else BRASS)
    kit.solid(disc, 0, .1, "wood")


def stairwell():
    """The drum's inside: a wide stair winding up round a barber's pole to a landing."""
    height = lambda t: .1 + (UPPER - .1) * min(1, max(0, (t - FOOT) / TURN))  # noqa: E731
    count = 19
    for k in range(count):
        t0, t1 = FOOT + TURN * k / count, FOOT + TURN * (k + 1) / count
        y0, y = height(t0), height(t1)
        kit.quad(at(CORE, t0, y), at(OUTER - .1, t0, y), at(OUTER - .1, t1, y), at(CORE, t1, y), "#e98d6f" if k % 2 else "#f2a386", "planks", UP)
        kit.quad(at(CORE, t0, y + .004), at(OUTER - .1, t0, y + .004), at(OUTER - .1, t0 + .022, y + .004), at(CORE, t0 + .06, y + .004), YELLOW, "paint", UP)
        kit.quad(at(CORE, t0, y0), at(OUTER - .1, t0, y0), at(OUTER - .1, t0, y), at(CORE, t0, y), CREAM, "paint", at(1, t0 - 1.57) - at(0, 0))
        if t0 < OPEN[1]:
            kit.quad(at(OUTER - .1, t0, .1), at(OUTER - .1, t1, .1), at(OUTER - .1, t1, y), at(OUTER - .1, t0, y), RED, "paint", out(t0))
        kit.hull([at(r, t, h) for r in (CORE, OUTER - .1) for t in (t0, t1) for h in (0, height(t))], "wood")
    # The landing at the top, over the ride's motor room.
    for k in range(4):
        t0, t1 = (HEAD + (LANDING - HEAD) * j / 4 for j in (k, k + 1))
        kit.quad(*[at(r, t, UPPER) for r, t in ((CORE, t0), (OUTER - .1, t0), (OUTER - .1, t1), (CORE, t1))], "#f0d6a6", "planks", UP)
    sector(CORE, OUTER, HEAD, LANDING, 0, UPPER, "wood", 4)
    motor = Face(at(OUTER - .1, LANDING)[[0, 2]], at(CORE, LANDING)[[0, 2]])
    if np.dot(motor.out, at(1, LANDING + 1.57) - at(0, 0)) < 0:
        motor = Face(at(CORE, LANDING)[[0, 2]], at(OUTER - .1, LANDING)[[0, 2]])
    motor.plate(box(0, .1, motor.long, UPPER), 0, TEAL)
    motor.plate(box(.55, .1, 1.55, 2.2), .02, "#f0b429", depth=.03)
    motor.plate(box(.63, .18, 1.47, 2.12), .035, "#e39c19")
    motor.plate(box(.72, 1.42, 1.38, 1.78), .05, WHITE)
    motor.text("RIDE MOTOR", 1.05, 1.67, .1, .06, RED)
    motor.text("STAFF ONLY", 1.05, 1.53, .09, .06, NAVY)
    for k in range(4):
        motor.block(.75, 1.35, .4 + .09 * k, .44 + .09 * k, .03, .055, "#a86d10")
    kit.tube(motor.at(1.4, 1.05, .04), motor.at(1.4, 1.05, .11), .035, colour=STEEL, material="chrome", sides=8)
    motor.block(1.75, 2.1, 1.15, 1.7, 0, .12, "#8d979f")                 # the stop button by the door
    motor.block(1.82, 2.03, 1.3, 1.55, .12, .13, YELLOW)
    kit.tube(motor.at(1.925, 1.43, .12), motor.at(1.925, 1.43, .19), .055, colour=RED, sides=10)
    # The pole up the middle, striped like a barber's, and the wall about the stair.
    turns = np.linspace(0, math.tau, 17)
    pole = [[at(CORE, t + .55 * (y - .1), y) for t in turns] for y in np.linspace(.1, UPPER + 2.4, 20)]
    surface(pole, lambda i, k: (RED, WHITE, "#ffc2b8", WHITE)[k // 2 % 4])
    kit.solid(Point(CX, CZ).buffer(CORE, 3), .1, RIM, "metal")
    for t in np.arange(math.radians(10), math.tau, math.radians(20)):    # a frieze of diamonds on the inside of the wall
        if not OPEN[0] < t % math.tau < OPEN[1]:
            a = chord(OUTER - .13, t + .16, t - .16)
            y = height(t if t > FOOT else t + math.tau)
            if y < 2.1:
                a = Face(at(OUTER - .13, t - .12)[[0, 2]], at(OUTER - .13, t + .12)[[0, 2]])
                a.plate(star(a.long / 2, max(y, .1) + 1.45, .2, 4, .5), 0, GOLD)
    for r, lift in ((OUTER - .17, .95), (CORE + .06, .95)):              # brass handrails
        turns = np.linspace(FOOT + .05, HEAD - .1, 26)
        if r > 2:
            turns = turns[turns > OPEN[1] + .03]
        pipe([at(r, t, height(t) + lift) for t in turns], .024, BRASS, "chrome")
        for t in turns[1::4]:
            wall_r = OUTER - .1 if r > 2 else CORE
            kit.tube(at(r, t, height(t) + lift), at(wall_r, t, height(t) + lift - .05), .014, colour=BRASS, sides=4)


def drum():
    """The painted middle: mirrors and paintings in gilt frames, an organ, and the way up."""
    arts = iter(("dog", "boat", "coaster", "duck", "balloon", "ice"))
    grounds = iter((SKY, "#ffe9a8", SKY, "#d9f2c9", "#ffd3e2", SKY))
    for k, (a0, a1) in enumerate(zip(BAYS[:14], BAYS[1:])):
        f = chord(OUTER, a0, a1)
        inside = Face(at(OUTER - .1, a0)[[0, 2]], at(OUTER - .1, a1)[[0, 2]])
        w = f.long
        f.plate(box(0, .1, w, SOFFIT), 0, CREAM)
        inside.plate(box(0, .1, inside.long, SOFFIT), 0, "#ffe7b5")
        inside.plate(box(0, .1, inside.long, .4), .012, RED)
        kit.hull([p for r in (OUTER - .1, OUTER) for a in (a0, a1) for p in (at(r, a, .1), at(r, a, SOFFIT))], "wood")
        f.plate(box(0, .1, w, .46), .035, RED, depth=.035)
        f.plate(box(0, .46, w, .52), .05, GOLD, depth=.05)
        f.plate(box(0, 2.66, w, SOFFIT), .05, BLUE, depth=.05)
        f.plate(box(0, 2.6, w, 2.67), .08, GOLD, depth=.08)
        for j in range(4):
            bulb(f.at(w * (j + .5) / 4, 2.82, .05), .05, f.out)
        kit.tube(at(OUTER + .02, a0, .1), at(OUTER + .02, a0, 2.66), .055, colour=GOLD, sides=8)
        for y in (.62, 1.5, 2.45):
            kit.ball(at(OUTER + .02, a0, y), (.08, .06, .08), RED if y == 1.5 else GOLD, sides=8, rings=4)
        if k in (2, 3):
            continue
        frame = box(.13, .66, w - .13, 1.98).union(oval(w / 2, 1.98, w / 2 - .13, .42))
        f.plate(frame, .035, GOLD, depth=.035)
        pane = frame.buffer(-.07)
        if k % 2 == 0:                                                   # a mirror, and a jewel over it
            f.plate(pane, .045, "#e6f3fa", "chrome")
            f.plate(star(w / 2, 2.38, .1, 4, .5), .06, RED)
            swag = LineString([(.2 + (w - .4) * t, 2.08 - .22 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 7)]).buffer(.03, 2)
            f.plate(swag, .055, GOLD)
        else:
            f.plate(pane, .04, next(grounds))
            f.plate(pane.intersection(box(0, 0, w, .98)), .044, TEAL)
            painting(f, next(arts), w / 2, 1.5, .36, .05, pane)
            f.plate(star(w / 2, .82, .09), .06, YELLOW)
    a0, a1 = BAYS[14], BAYS[0] + math.tau                                # over the doorway
    for k in range(4):
        t0, t1 = (a0 + (a1 - a0) * j / 4 for j in (k, k + 1))
        f = chord(OUTER, t0, t1)
        for g, w in ((f, .05), (Face(at(OUTER - .1, t0)[[0, 2]], at(OUTER - .1, t1)[[0, 2]]), 0)):
            g.plate(box(0, 2.5, g.long, SOFFIT), w, BLUE if w else "#ffe7b5", depth=w)
        kit.quad(at(OUTER - .1, t0, 2.5), at(OUTER + .05, t0, 2.5), at(OUTER + .05, t1, 2.5), at(OUTER - .1, t1, 2.5), GOLD, "paint", -UP)
        kit.hull([at(r, t, y) for r in (OUTER - .1, OUTER) for t in (t0, t1) for y in (2.5, SOFFIT)], "wood")
    f = chord(OUTER + .3, (a0 + a1) / 2 - .3, (a0 + a1) / 2 + .3)
    f.plate(box(0, 2.53, f.long, 2.95), .06, GOLD, depth=.16)
    f.plate(box(.04, 2.57, f.long - .04, 2.91), .07, RED)
    f.text("TOP DECK", f.long / 2 - .16, 2.74, .22, .08, WHITE, "glow")
    f.plate(Polygon([(f.long - .34, 2.62), (f.long - .24, 2.62), (f.long - .24, 2.74), (f.long - .14, 2.74), (f.long - .29, 2.88), (f.long - .44, 2.74), (f.long - .34, 2.74)]), .08, YELLOW, "glow")
    for a in (a0, a1):
        kit.tube(at(OUTER - .02, a, .1), at(OUTER - .02, a, 2.6), .085, colour=GOLD, sides=8)
    organ()


def organ():
    """A fairground organ on the drum's west side, facing Main Street."""
    a0, a1 = BAYS[2], BAYS[4]
    middle = (a0 + a1) / 2
    n = 15
    for k in range(n):
        t = a0 + .05 + (a1 - a0 - .1) * k / (n - 1)
        side = abs(k - 7) / 7
        top = 2.52 - .75 * math.sin(math.pi * min(1, side * 1.05)) ** 2
        foot = at(OUTER + .12, t, 1.02)
        kit.tube(foot, foot + UP * .2, .015, .05, BRASS, "chrome", 8, caps=False)
        kit.tube(foot + UP * .2, at(OUTER + .12, t, top), .05, colour=BRASS, material="chrome", sides=8)
        kit.ball(foot + UP * .36 + out(t) * .042, (.03, .035, .03), "#22181a", sides=6, rings=4)
    for t0, t1 in ((a0, middle), (middle, a1)):
        f = chord(OUTER + .02, t0, t1)
        w = f.long
        f.block(.02, w - .02, .1, .95, 0, .24, "#fff3d6", surface="wood")
        f.block(0, w, .95, 1.03, 0, .28, GOLD)
        f.block(0, w, .1, .2, 0, .27, RED)
        f.plate(box(.1, .28, w - .1, .86), .25, TEAL)
        f.plate(box(.14, .32, w - .14, .82), .255, "#0f8d85")
        for u in (.3, w - .3):
            kit.tube(f.at(u, .57, .25), f.at(u, .57, .3), .2, colour=RED, sides=16)
            kit.tube(f.at(u, .57, .3), f.at(u, .57, .31), .17, colour=WHITE, sides=16)
            f.plate(star(u, .57, .13), .318, BLUE)
        f.plate(star(w / 2, .57, .12, 4, .4), .27, YELLOW)


def deck():
    """The upper deck: planked, railed, open to the footbridge, bright underneath."""
    inner = Point(CX, CZ).buffer(OUTER - .1, 12)
    for r0, r1, tint, stuff in ((OUTER - .1, 3.45, RED, "paint"), (3.45, 6.75, "#f0d6a6", "planks"), (6.75, 6.95, RED, "paint"), (6.95, 7.2, BRASS, "paint")):
        kit.flat(Point(CX, CZ).buffer(r1, 12).difference(Point(CX, CZ).buffer(r0, 12)), UPPER, tint, stuff)
    del inner
    for k in range(16):
        sector(OUTER - .1, 7.2, math.tau * k / 16, math.tau * (k + 1) / 16, SOFFIT, UPPER, "wood")
    lathe([(OUTER, SOFFIT), (7.2, SOFFIT)], lambda k, s: ("#fff3d6", SKY)[k // 3 % 2])        # underneath
    lathe([(OUTER - .1, UPPER), (OUTER - .1, SOFFIT)], CREAM)                                   # the stairwell's lip
    # The sweeps the horses' poles hang from, with bulbs along them.
    for a in sorted([*HORSES, *(math.radians(89 + 90 * k) for k in (1, 2, 3))]):
        f = Frame(CX, CZ, a)
        kit.block(f, OUTER, 7.1, 2.84, SOFFIT, -.07, .07, WHITE)
        kit.block(f, OUTER, 7.1, 2.8, 2.84, -.09, .09, GOLD)
        for r in (4.0, 4.7, 5.4, 6.7):
            bulb(f.at(r, 2.79, 0), .045)
        kit.tube(f.at(OUTER + .1, 2.72, .14), f.at(6.3, 2.72, .14), .022, colour=BRASS, material="chrome", sides=6)
    # The edge: a gilt moulding, painted panels, scallops, and bulbs.
    start = arcade.at(11.0, 0, -plan.arcade.half[1])[[0, 2]]
    bridge = math.atan2(start[1] - CZ, start[0] - CX)
    gap = lambda a: abs((a - bridge + math.pi) % math.tau - math.pi)  # noqa: E731
    n = 32
    for k in range(n):
        t0, t1 = math.tau * k / n, math.tau * (k + 1) / n
        f = chord(7.27, t0, t1)
        w = f.long
        under = gap((t0 + t1) / 2) < .27
        top = SOFFIT - .01 if under else UPPER
        fringe = unary_union([box(0, 2.84, w, top), *(oval(w * (j + .5) / 3, 2.84, w / 6, .13, 3) for j in range(3))])
        f.plate(fringe, 0, (RED, "#fff3d6")[k % 2], depth=.05)
        if not under:
            f.plate(box(0, 3.1, w, UPPER + .02), .03, GOLD, depth=.1)
            f.plate(star(w / 2, 2.98, .09), .02, (YELLOW, RED)[k % 2])
            kit.quad(f.at(0, UPPER + .02, .03), f.at(w, UPPER + .02, .03), f.at(w, UPPER + .02, -.1), f.at(0, UPPER + .02, -.1), GOLD, "paint", UP)
        for j in range(2):
            bulb(f.at(w * (j + .5) / 2, 2.86, .0), .05, f.out)
    fence(7.1, 0, math.tau, lambda a: gap(a) > 1.3 / 7.1)
    fence(OUTER + .02, LANDING, math.radians(318) + math.tau, lambda a: True, 26)
    end = at(OUTER, LANDING), at(CORE, LANDING)
    balusters([*end], UPPER)
    kit.hull([p + s + h for p in end for s in (at(.05, LANDING + 1.57) - at(0, 0), at(-.05, LANDING + 1.57) - at(0, 0)) for h in (UP * UPPER, UP * (UPPER + RAIL))], "body")


def balusters(points, y):
    """A brass rail on turned posts through (x, z) points; no collision."""
    p = [np.array([q[0], y, q[-1]]) for q in points]
    for lift, r, tint in ((RAIL, .035, BRASS), (.14, .022, BRASS), (.86, .018, WHITE)):
        for a, b in zip(p, p[1:]):
            kit.tube(a + UP * lift, b + UP * lift, r, colour=tint, material="chrome" if tint == BRASS else "paint", sides=6, caps=False)
    for a, b in zip(p, p[1:]):
        count = max(1, round(np.linalg.norm(b - a) / .27))
        for k in range(count):
            q = a + (b - a) * (k + .5) / count
            kit.tube(q + UP * .14, q + UP * .86, .013, colour=WHITE, sides=4, caps=False)
            kit.ball(q + UP * .5, (.034, .055, .034), RED if k % 2 else GOLD, sides=4, rings=2)


def fence(r, a0, a1, wanted, count=48):
    edges = np.linspace(a0, a1, count + 1)
    for t0, t1 in zip(edges, edges[1:]):
        if not wanted((t0 + t1) / 2):
            continue
        balusters([at(r, t0), at(r, t1)], UPPER)
        for t in (t0, t1):
            if round((t - a0) / (edges[1] - edges[0])) % 4 == 0 or not wanted(t + (t1 - t0) / 2) or not wanted(t - (t1 - t0) / 2):
                kit.tube(at(r, t, UPPER), at(r, t, UPPER + 1.14), .035, colour=RED, sides=6)
                kit.ball(at(r, t, UPPER + 1.2), .06, GOLD, sides=7, rings=4)
        kit.hull([at(r + s, t, UPPER + h) for s in (-.05, .05) for t in (t0, t1) for h in (0, RAIL)], "body")


def crown():
    """The canopy: striped canvas on gilded sweeps, and rounding boards of paintings and mirrors."""
    for a in POSTS:
        twisted(at(6.95, a, .1), SOFFIT, .085)
        twisted(at(6.95, a, UPPER), RIM, .085)
        for y in (.1, UPPER):
            kit.tube(at(6.95, a, y), at(6.95, a, y + .16), .15, .1, RED, sides=10)
            kit.ball(at(6.95, a, y + .2), (.13, .05, .13), GOLD, sides=10, rings=4)
        for y in (SOFFIT - .14, RIM - .1):
            kit.tube(at(6.95, a, y - .12), at(6.95, a, y + .14), .09, .17, GOLD, sides=10)
        kit.solid(Point(*at(6.95, a)[[0, 2]]).buffer(.1, 2), .1, RIM, "metal")
    top = [(7.95, RIM + .02), (6.6, RIM + .42), (5.0, RIM + 1.02), (3.4, RIM + 1.78), (1.9, RIM + 2.7), (1.0, RIM + 3.45)]
    lathe(top, lambda k, s: (RED, "#fff7ea")[k % 2], "canvas", 32)
    lathe([(r, y - .05) for r, y in reversed(top)], lambda k, s: ("#ffb9a8", "#fff7ea")[k % 2], "canvas", 32)
    # The cupola, its finial, and its flag.
    y = RIM + 3.3
    lathe([(1.15, y), (1.2, y + .12), (1.0, y + .2)], GOLD, sides=16)
    lathe([(.85, y + .2), (.85, y + .95)], lambda k, s: ("#fff3d6", RED)[k % 2], sides=16)
    lathe([(.85, y + .95), (1.15, y + 1.0), (1.05, y + 1.1), (.7, y + 1.4), (.3, y + 1.75), (.08, y + 2.2)], lambda k, s: GOLD if s < 1 else (BLUE, "#4c9cf5")[k % 2], sides=16)
    kit.ball((CX, y + 2.25, CZ), .2, GOLD, "chrome", 12, 7)
    kit.tube((CX, y + 2.3, CZ), (CX, y + 3.9, CZ), .03, colour=BRASS, sides=6)
    kit.ball((CX, y + 3.95, CZ), .08, GOLD, sides=8, rings=5)
    wave = np.array([[(CX + .03 + 1.5 * u, y + 3.8 - (.42 * u if v == 0 else .85 - .42 * u) + .05 * math.sin(6 * u), CZ + .14 * math.sin(5 * u)) for u in np.linspace(0, 1, 9)] for v in (0, 1)])
    for flip in (False, True):
        surface(wave, YELLOW, "canvas", (CX, y + 3, CZ - 50), flip)
    for k in range(16):
        bulb(at(1.17, math.tau * k / 16, y + .08), .07, out(math.tau * k / 16))
    # The rounding boards.
    arts = ("balloon", None, "dog", None, "stars", None, "coaster", None, "ice", None, "boat", None, "stars", None, "duck", None)
    grounds = {"balloon": SKY, "dog": "#ffe08a", "stars": BLUE, "coaster": SKY, "ice": "#19a99b", "boat": "#ffd3e2", "duck": "#d9f2c9"}
    n, turn, low = 16, math.radians(11.25), RIM - .95
    for k in range(n):
        t0, t1 = (turn + math.tau * j / n for j in (k, k + 1))
        f = chord(8.05, t0, t1)
        w = f.long
        board = box(0, low, w, RIM + .1).union(oval(w / 2, RIM + .1, w * .4, .5, 5))
        f.plate(board, 0, GOLD, depth=.12)
        back = Face(at(7.93, t0)[[0, 2]], at(7.93, t1)[[0, 2]])
        back.plate(box(0, low, back.long, RIM - .02), .012, RED)
        back.plate(box(.12, low + .12, back.long - .12, RIM - .14), .02, "#fff3d6")
        for j in range(3):
            back.plate(star(back.long * (j + .5) / 3, (low + RIM) / 2, .22), .028, (BLUE, RED, BLUE)[j])
        field = board.buffer(-.11)
        name = arts[k]
        middle = RIM - .33
        if name:
            f.plate(field, .01, grounds[name])
            painting(f, name, w / 2, middle, .95, .02, field)
        else:                                                            # a mirror between scrolls
            f.plate(field, .01, (RED, TEAL, PURPLE)[k // 2 % 3])
            f.plate(oval(w / 2, middle + .06, .86, .52, 8), .02, GOLD)
            f.plate(oval(w / 2, middle + .06, .77, .44, 8), .03, "#e6f3fa", "chrome")
            for s in (-1, 1):
                for u, q in ((1.12, .2), (1.33, .12)):
                    f.plate(star(w / 2 + s * u, middle - .02, q, 4, .45), .02, YELLOW)
        for j in range(9):
            t = math.pi * (j + .5) / 9
            bulb(f.at(w / 2 + w * .385 * math.cos(t), RIM + .1 + .45 * math.sin(t), 0), .055, f.out)
        for j in range(8):
            bulb(f.at(w * (j + .5) / 8, low + .05, 0), .05, f.out)
        fringe = unary_union([box(0, low - .06, w, low + .02), *(oval(w * (j + .5) / 5, low - .06, w / 10, .2, 3) for j in range(5))])
        f.plate(fringe, -.02, (RED, WHITE)[k % 2], "canvas", .03)
        kit.tube(at(8.1, t0, low - .12), at(8.1, t0, RIM + .28), .1, .08, WHITE, sides=8)
        kit.ball(at(8.1, t0, RIM + .38), .13, GOLD, sides=8, rings=5)
        kit.ball(at(8.1, t0, low - .16), (.11, .13, .11), RED, sides=7, rings=4)
        s = Frame(CX, CZ, t0)                                            # its sweep, and the rod that holds it up
        kit.block(s, 1.0, 7.95, RIM - .16, RIM, -.06, .06, "#fff3d6")
        kit.block(s, 1.0, 7.95, RIM - .2, RIM - .16, -.08, .08, RED)
        kit.tube(s.at(1.0, RIM + 2.6, 0), s.at(6.4, RIM, 0), .022, colour=BRASS, sides=5, caps=False)
        for r in (3.9, 5.1, 6.3):
            bulb(s.at(r, RIM - .22, 0), .06)
    # The painted drum that hangs over the stair, above everyone's head.
    y0, y1 = UPPER + 2.35, RIM + 1.35
    lathe([(CORE, y0), (3.15, y0)], lambda k, s: ("#fff3d6", "#ffb14a")[k % 2], sides=32)
    for k in range(12):
        t0, t1 = math.tau * k / 12, math.tau * (k + 1) / 12
        f = chord(3.15, t0, t1)
        w = f.long
        f.plate(box(0, y0, w, y1), 0, (PINK, "#fff3d6")[k % 2])
        f.plate(box(0, y0, w, y0 + .16), .05, GOLD, depth=.05)
        frame = box(.2, y0 + .3, w - .2, RIM - .3)
        f.plate(frame, .03, GOLD, depth=.03)
        f.plate(frame.buffer(-.06), .04, "#e6f3fa" if k % 2 else SKY, "chrome" if k % 2 else "paint")
        if not k % 2:
            painting(f, ("duck", "boat", "balloon", "coaster", "stars", "dog")[k // 2], w / 2, (y0 + RIM) / 2, .4, .05, frame.buffer(-.06))
        for j in range(4):
            bulb(f.at(w * (j + .5) / 4, y0 + .08, .05), .055, f.out)


def horses():
    """Three to a quarter, with four ways between them, some up and some down."""
    coats = ("white", "bay", "palomino", "black", "white", "palomino", "bay", "white", "black", "palomino", "white", "bay")
    lifts = (.0, .16, .05, .14, .02, .18, .04, .0, .15, .1, .17, .03)
    for a, coat, lift, r in zip(HORSES, coats, lifts, (6.0, 6.3, 5.9, 6.25, 5.95, 6.3) * 2):
        name = "carousel_horse_" + coat
        p = at(r, a, .1)
        kit.tube(p, p + UP * 2.74, .022, colour=BRASS, material="chrome", sides=6)
        kit.tube(p, p + UP * .03, .09, colour=GOLD, sides=10)
        place("court", name, p + UP * lift, -math.degrees(a), None)
        if prop_box(name) is None:
            continue
        f = Frame(p[0], p[2], a, p[1] + lift)                            # its x is outward, its z the way the horse runs
        for x, y0, y1, z0, z1 in ((.21, .62, 1.2, -.5, .42), (.15, .95, 1.62, .3, .72)):
            kit.hull([f.at(s * x, y, z) for s in (-1, 1) for y in (y0, y1) for z in (z0, z1)], "wood")
        kit.solid(Point(p[0], p[2]).buffer(.04, 1), .1, 2.8, "metal")


def carousel():
    platform()
    stairwell()
    drum()
    deck()
    crown()
    horses()
    lamp("court", at(5.0, math.radians(180), 2.5), "#ffe2b0", 1.6, 6)
    lamp("court", at(5.0, math.radians(0), 2.5), "#ffe2b0", 1.6, 6)
    lamp("court", at(2.2, math.radians(95), 2.7), "#ffe2b0", .8, 5)
    lamp("court", at(0, 0, UPPER + 1.9), "#ffe2b0", 2.2, 9)


# --- Top Dog -----------------------------------------------------------------------------------------------
WALL, TILE, CORNICE, HIGH = "#ffe39a", "#e4312f", "#fff3d6", 5.4
CEILING = 3.0


def frankfurter(f, x, y, z, long, turn=0.0, mustard=True):
    """One to eat, `long` metres, in a frame; soft enough for a tray."""
    g = Frame(*f.at(x, 0, z)[[0, 2]], math.atan2(f.s, f.c) + turn, f.origin[1] + y)
    r = long * .13
    for s in (-1, 1):
        kit.ball(g.at(0, r * .8, s * r * .75), (long * .46, r * .85, r * .7), "#dd9a48", sides=8, rings=6, turn=np.column_stack([g.way(1, 0), UP, g.way(0, 1)]))
    kit.ball(g.at(0, r * 1.35, 0), (long * .54, r * .62, r * .62), "#a93a22", sides=8, rings=6, turn=np.column_stack([g.way(1, 0), UP, g.way(0, 1)]))
    if mustard:
        pipe([g.at(long * (-.42 + .84 * k / 12), r * 1.98, r * .3 * math.sin(k * 1.6)) for k in range(13)], r * .14, "#ffd21f", sides=4)


def bottle(at_, colour, tall=.2):
    kit.tube(at_, at_ + UP * tall * .7, tall * .17, colour=colour, sides=8)
    kit.tube(at_ + UP * tall * .7, at_ + UP * tall * .78, tall * .17, tall * .08, colour, sides=8)
    kit.tube(at_ + UP * tall * .78, at_ + UP * tall, tall * .06, tall * .02, WHITE, sides=6)


def cup(at_, colour=RED):
    kit.tube(at_, at_ + UP * .14, .032, .043, colour, sides=8)
    kit.tube(at_ + UP * .14, at_ + UP * .15, .046, colour=WHITE, sides=8)
    kit.tube(at_ + UP * .15, at_ + UP * .23, .005, colour=RED, sides=4)


def canopy(f, u0, u1, y, reach, colours, drop=.42):
    """A striped awning with a scalloped hem, on brackets."""
    n = max(3, round((u1 - u0) / .42))
    for k in range(n):
        a, b = u0 + (u1 - u0) * k / n, u0 + (u1 - u0) * (k + 1) / n
        c = colours[k % len(colours)]
        q = [(a, y, .02), (b, y, .02), (b, y - drop, reach), (a, y - drop, reach)]
        f.quad(q, c, "canvas", UP + f.out)
        f.quad([(u, v - .02, w) for u, v, w in q], shade(c, .82), "canvas", -UP)
        hem = box(a, y - drop - .1, b, y - drop).union(oval((a + b) / 2, y - drop - .1, (b - a) / 2, .1, 3))
        f.plate(hem, reach, c, "canvas", .012)
    for u in (u0 + .03, u1 - .03):
        kit.tube(f.at(u, y - drop, reach - .02), f.at(u, y - drop, .0), .02, colour=WHITE, sides=5)
        kit.tube(f.at(u, y - drop, reach - .02), f.at(u, y - .01, .0), .02, colour=WHITE, sides=5)
    kit.tube(f.at(u0, y - drop, reach - .02), f.at(u1, y - drop, reach - .02), .02, colour=WHITE, sides=5)


def front(f, holes=(), y1=HIGH, base=1.0):
    """A stretch of Top Dog's wall: tiled to the counter, boarded above, trimmed, with holes cut in it."""
    holes = unary_union(list(holes)) if holes else Polygon()
    f.plate(box(0, .16, f.long, base).difference(holes), .0, "#fff3d6", "tiles")
    n = round(f.long / .3)
    for k in range(n):                                                   # a band of checks along the tiles
        for row in range(2):
            if (k + row) % 2:
                f.plate(box(f.long * k / n, .62 + .15 * row, f.long * (k + 1) / n, .77 + .15 * row).difference(holes), .006, TILE, "tiles")
    f.plate(box(0, 0, f.long, .18).difference(holes), .05, "#7c2320", "tiles", .05)
    f.plate(box(0, base, f.long, y1).difference(holes), 0, WALL, "boards")
    f.plate(box(0, base, f.long, base + .07).difference(holes), .04, "#dfe6ea", "chrome", .04)


def framed(f, u0, u1, y0, y1, colour=TILE, sill=True, w=.07):
    """A frame round an opening."""
    f.plate(box(u0 - .11, y0 - .02, u1 + .11, y1 + .12).difference(box(u0, y0, u1, y1)), w, colour, depth=w + .06)
    if sill:
        f.block(u0 - .16, u1 + .16, y0 - .08, y0, 0, .16, CORNICE)


def window(f, u0, u1, y0, y1, bars=3, colour=TILE):
    """A glazed window: the pane's own shader paints the room behind it."""
    f.quad([(u0, y0, -.1), (u1, y0, -.1), (u1, y1, -.1), (u0, y1, -.1)], "#ffe9c4", "window", f.out)
    for q in ([(u0, y0, 0), (u0, y1, 0), (u0, y1, -.1), (u0, y0, -.1)], [(u1, y0, 0), (u1, y1, 0), (u1, y1, -.1), (u1, y0, -.1)],
              [(u0, y0, 0), (u1, y0, 0), (u1, y0, -.1), (u0, y0, -.1)], [(u0, y1, 0), (u1, y1, 0), (u1, y1, -.1), (u0, y1, -.1)]):
        middle = f.at((u0 + u1) / 2, (y0 + y1) / 2, 0)
        f.quad(q, CORNICE, "paint", middle - f.at(*np.mean(q, 0)))
    framed(f, u0, u1, y0, y1, colour)
    for k in range(1, bars):
        u = u0 + (u1 - u0) * k / bars
        f.block(u - .025, u + .025, y0, y1, -.09, -.02, colour)
    f.block(u0, u1, y1 - .5, y1 - .45, -.09, -.03, colour)


def niche(f, u0, u1, y0, y1, deep, back, side=CORNICE, floor=None, material="paint"):
    """The inside of a hole in the wall."""
    f.quad([(u0, y0, -deep), (u1, y0, -deep), (u1, y1, -deep), (u0, y1, -deep)], back, material, f.out)
    for u, s in ((u0, 1), (u1, -1)):
        f.quad([(u, y0, 0), (u, y1, 0), (u, y1, -deep), (u, y0, -deep)], side, material, f.right * s)
    f.quad([(u0, y0, 0), (u1, y0, 0), (u1, y0, -deep), (u0, y0, -deep)], floor or side, "paint", UP)
    f.quad([(u0, y1, 0), (u1, y1, 0), (u1, y1, -deep), (u0, y1, -deep)], side, "paint", -UP)


HATCHES = ((1.75, 4.75), (5.35, 8.35))
KITCHEN = (1.0, 9.0, -3.0)                                              # along the west wall, and how deep


def serving(f):
    """The front on the terrace: two hatches into a real kitchen, under one long awning."""
    front(f, [box(a, 1.08, b, 2.42) for a, b in HATCHES] + [box(9.45, 0, 10.45, 2.15)])
    u0, u1, deep = KITCHEN
    # The kitchen's shell, seen from inside, and the wall between it and the terrace.
    f.quad([(u0, 0, deep), (u1, 0, deep), (u1, CEILING, deep), (u0, CEILING, deep)], "#f4fbfb", "tiles", f.out)
    for u, s in ((u0, 1), (u1, -1)):
        f.quad([(u, 0, -.2), (u, CEILING, -.2), (u, CEILING, deep), (u, 0, deep)], "#f4fbfb", "tiles", f.right * s)
    f.quad([(u0, .01, -.2), (u1, .01, -.2), (u1, .01, deep), (u0, .01, deep)], "#b5614a", "tiles", UP)
    f.quad([(u0, CEILING, -.2), (u1, CEILING, -.2), (u1, CEILING, deep), (u0, CEILING, deep)], "#fffaf0", "paint", -UP)
    inner = box(u0, 0, u1, CEILING).difference(unary_union([box(a, 1.08, b, 2.42) for a, b in HATCHES]))
    kit.plate(inner, f.at(0, 0, -.2), f.right, UP, "#f4fbfb", "tiles")
    kit.plate(scale(inner, -1, 1, origin=(0, 0)), f.at(0, 0, -.2), -f.right, UP, "#f4fbfb", "tiles")
    kit.hull([f.at(u, y, w) for u in (u0, u1) for y in (0, 1.08) for w in (0, -.2)], "wood")
    for a, b in ((u0, HATCHES[0][0]), (HATCHES[0][1], HATCHES[1][0]), (HATCHES[1][1], u1)):
        kit.hull([f.at(u, y, w) for u in (a, b) for y in (1.08, 2.42) for w in (0, -.2)], "wood")
    kit.hull([f.at(u, y, w) for u in (u0, u1) for y in (2.42, CEILING) for w in (0, -.2)], "wood")
    for a, b in HATCHES:
        for q in ([(a, 1.08, 0), (a, 2.42, 0), (a, 2.42, -.2), (a, 1.08, -.2)], [(b, 1.08, 0), (b, 2.42, 0), (b, 2.42, -.2), (b, 1.08, -.2)], [(a, 2.42, 0), (b, 2.42, 0), (b, 2.42, -.2), (a, 2.42, -.2)]):
            f.quad(q, CORNICE, "paint", f.at((a + b) / 2, 1.7, -.1) - f.at(*np.mean(q, 0)))
        framed(f, a, b, 1.08, 2.42, TILE, sill=False)
        f.block(a - .16, b + .16, 1.03, 1.08, -.55, .3, "#dfe6ea", "chrome")        # the counter, inside and out
        f.block(a - .16, b + .16, .97, 1.03, -.02, .28, TILE)
        for u in (a + .2, (a + b) / 2, b - .2):
            kit.tube(f.at(u, .72, .02), f.at(u, .98, .25), .02, colour=STEEL, sides=5)
        for y in (1.5, 2.36):                                            # the rails of the glass screen
            kit.tube(f.at(a, y, -.1), f.at(b, y, -.1), .018, colour="#dfe6ea", material="chrome", sides=6)
        for k in range(4):
            u = a + .03 + (b - a - .06) * k / 3
            kit.tube(f.at(u, 1.08, -.1), f.at(u, 2.36, -.1), .018, colour="#dfe6ea", material="chrome", sides=6)
        f.quad([(a, 1.5, -.1), (b, 1.5, -.1), (b, 1.95, -.1), (a, 1.95, -.1)], "#eefaff", "glass", f.out)
        kit.hull([f.at(u, y, w) for u in (a, b) for y in (1.08, 2.42) for w in (-.06, -.14)], "body")
        for k in range(3):                                               # heat lamps
            u = a + (b - a) * (k + .5) / 3
            kit.tube(f.at(u, CEILING, -.55), f.at(u, 2.42, -.55), .01, colour="#33363b", sides=4)
            kit.tube(f.at(u, 2.42, -.55), f.at(u, 2.24, -.55), .05, .15, RED, sides=10, caps=False)
            kit.ball(f.at(u, 2.26, -.55), .06, "#ffcf7a", "glow", 6, 4)
    # What stands on the counters: lunch, half served.
    a, b = HATCHES[0]
    for u, tint in ((a + .22, "#d8261c"), (a + .33, "#ffc61a"), (a + .44, "#4f9a3a")):
        bottle(f.at(u, 1.08, .14), tint, .23)
    f.block(a + 1.12, a + 1.62, 1.08, 1.1, .0, .28, "#d63a2f")
    frankfurter(f.f, a + 1.33, 1.1, .13, .24, .2)
    cup(f.at(a + 1.54, 1.1, .15), BLUE)
    f.block(b - .5, b - .24, 1.08, 1.24, .06, .2, STEEL, "chrome")       # napkins
    f.block(b - .47, b - .27, 1.12, 1.27, .08, .18, WHITE)
    a, b = HATCHES[1]
    f.block(a + .15, a + .6, 1.08, 1.32, -.5, -.18, "#33363b")           # the till
    f.quad([(a + .18, 1.32, -.2), (a + .57, 1.32, -.2), (a + .57, 1.58, -.32), (a + .18, 1.58, -.32)], "#8fe3ff", "glow", f.out)
    f.quad([(a + .16, 1.3, -.34), (a + .59, 1.3, -.34), (a + .59, 1.6, -.34), (a + .16, 1.6, -.34)], "#33363b", "paint", -f.out)
    for u in (b - .2, b - .33, b - .5):
        cup(f.at(u, 1.08, .12), (RED, BLUE, YELLOW)[int(u * 10) % 3])
    kit.tube(f.at(a + 1.3, 1.08, .12), f.at(a + 1.3, 1.24, .12), .07, colour="#cfeaf2", sides=10)   # the tip jar
    kit.tube(f.at(a + 1.3, 1.08, .12), f.at(a + 1.3, 1.14, .12), .073, colour="#c98a2c", sides=10)
    bottle(f.at(b - .75, 1.08, .15), "#d8261c", .23)
    kitchen(f)
    # The staff's door at the end, menus between, the awning, and the name.
    door(f, 9.45, 10.45, "KITCHEN", TEAL)
    canopy(f, 1.3, 8.8, 3.35, 1.15, (RED, "#fff7ea"))
    place("court", "menu_board", f.at(9.0, 1.2, .03), f.yaw, None)
    for u, words in ((3.25, "ORDER HERE"), (6.85, "PICK UP")):
        f.plate(box(u - .75, 2.52, u + .75, 2.8), .06, NAVY, depth=.06)
        f.text(words, u, 2.66, .17, .07, YELLOW, "glow")
    lit_name(f, "TOP DOG", 5.05, 4.32, 1.05)
    downpipe(f, .28)
    downpipe(f, 10.85)
    for u in (1.02, 9.05):
        wall_lamp(f, u, 3.7)


def kitchen(f):
    """Behind the hatches: a grill under its hood, a fryer, shelves of buns, menus over it all."""
    w = KITCHEN[2]
    steel = "#c9d2d8"
    f.block(1.12, 2.0, 0, 2.05, w, w + .75, steel, "chrome")             # the fridge
    f.block(1.55, 1.57, .1, 2.0, w + .75, w + .77, "#6b757c")
    for u in (1.47, 1.65):
        kit.tube(f.at(u, .9, w + .8), f.at(u, 1.4, w + .8), .015, colour="#6b757c", sides=5)
    f.block(2.2, 4.3, 0, .92, w, w + .8, steel, "chrome")                # the grill
    f.block(2.25, 4.25, .92, .96, w + .08, w + .76, "#26282c")
    for k in range(4):
        kit.tube(f.at(2.45 + .5 * k, .78, w + .8), f.at(2.45 + .5 * k, .78, w + .84), .035, colour="#26282c", sides=8)
    for k in range(9):                                                   # sausages left on it, some of them black
        for row in range(2):
            u, t = 2.4 + .2 * k, w + .27 + .3 * row
            kit.tube(f.at(u, .995, t - .1), f.at(u, .995, t + .1), .028, colour="#4a2016" if (k + row) % 5 == 0 else "#b0442a", sides=6)
    hood = [[f.at(u, y, z) for u, z in ((3.25 - a, w + .01), (3.25 - a, w + d), (3.25 + a, w + d), (3.25 + a, w + .01))] for y, a, d in ((2.05, 1.2, .95), (2.2, 1.2, .95), (2.62, .45, .5), (CEILING, .45, .5))]
    for low, high in zip(hood, hood[1:]):
        for k in range(3):
            kit.quad(low[k], low[k + 1], high[k + 1], high[k], steel, "chrome", np.mean([low[k], low[k + 1]], 0) - f.at(3.25, 2.0, w + .3))
    f.quad([(2.05, 2.05, w), (4.45, 2.05, w), (4.45, 2.05, w + .95), (2.05, 2.05, w + .95)], "#3d4449", "paint", -UP)
    for k in range(5):                                                   # ladles and tongs from the hood
        kit.tube(f.at(2.4 + .36 * k, 2.05, w + .9), f.at(2.4 + .36 * k, 1.72, w + .9), .01, colour=steel, sides=4)
        kit.ball(f.at(2.4 + .36 * k, 1.7, w + .9), (.04, .03, .04), steel, "chrome", 6, 4)
    f.block(4.45, 5.25, 0, .95, w, w + .8, steel, "chrome")              # the fryer and its baskets
    f.block(4.52, 5.18, .95, .97, w + .1, w + .7, "#d59a2a")
    for u in (4.68, 5.0):
        f.block(u - .12, u + .12, .96, 1.1, w + .15, w + .55, "#8b949a")
        f.block(u - .11, u + .11, 1.1, 1.13, w + .16, w + .54, "#f1c34b")
        kit.tube(f.at(u, 1.1, w + .55), f.at(u, 1.22, w + .85), .012, colour="#26282c", sides=5)
    f.block(5.4, 8.9, .86, .92, w, w + .7, steel, "chrome")              # a bench of buns, and shelves over it
    f.block(5.4, 8.9, .3, .34, w, w + .65, steel, "chrome")
    for u in (5.45, 7.1, 8.82):
        f.block(u - .03, u + .03, 0, .86, w + .6, w + .66, "#8b949a")
    for y in (1.35, 1.8):
        f.block(5.45, 8.85, y, y + .035, w, w + .38, "#e9eef0")
    for k in range(4):                                                   # trays of buns
        u = 5.55 + .55 * k
        f.block(u, u + .5, .92, .96, w + .1, w + .6, "#5b6a74")
        for j in range(6):
            kit.ball(f.at(u + .1 + .15 * (j % 3), 1.0, w + .23 + .22 * (j // 3)), (.065, .05, .1), "#dd9a48", sides=7, rings=4, turn=np.column_stack([f.right, UP, f.out]))
    for k in range(11):
        u = 5.6 + .3 * k
        if k % 4 == 3:
            f.block(u - .12, u + .12, 1.835, 2.1, w + .05, w + .3, "#c99a5b")
        else:
            bottle(f.at(u, 1.835, w + .18), ("#d8261c", "#ffc61a", "#4f9a3a")[k % 3], .3)
        kit.tube(f.at(u, 1.385, w + .2), f.at(u, 1.385 + (.12 if k % 3 else .24), w + .2), .055, colour=(RED, WHITE, "#8b949a", BLUE)[k % 4], sides=8)
    for u, tint, lines in ((5.15, NAVY, 3), (6.5, NAVY, 4), (7.85, NAVY, 3)):  # menus, lit
        f.block(u - .6, u + .6, 2.2, 2.88, w, w + .08, YELLOW)
        f.plate(box(u - .56, 2.24, u + .56, 2.84), w + .09, tint)
        for j in range(lines):
            y = 2.7 - .13 * j
            f.plate(box(u - .5, y, u - .5 + .5 + .07 * (j * 7 % 3), y + .045), w + .1, "#fff3d6", "glow")
            f.plate(box(u + .3, y, u + .48, y + .045), w + .1, YELLOW, "glow")
    f.text("MENU", 6.5, 2.79, .07, w + .1, RED, "glow")
    lamp("court", f.at(3.4, 2.6, -1.3), "#ffe8c4", 2.2, 5)
    lamp("court", f.at(6.8, 2.6, -1.3), "#ffe8c4", 2.2, 5)
    for u in (3.4, 6.8):
        f.block(u - .5, u + .5, CEILING - .05, CEILING, -1.4, -1.2, "#fffbe8", "glow")


def door(f, u0, u1, words, colour):
    """A door shut in the wall, with a porthole, a kick plate, and a step."""
    m = (u0 + u1) / 2
    f.quad([(u0, 0, -.12), (u1, 0, -.12), (u1, 2.15, -.12), (u0, 2.15, -.12)], colour, "paint", f.out)
    for u, s in ((u0, 1), (u1, -1)):
        f.quad([(u, 0, 0), (u, 2.15, 0), (u, 2.15, -.12), (u, 0, -.12)], CORNICE, "paint", f.right * s)
    f.quad([(u0, 2.15, 0), (u1, 2.15, 0), (u1, 2.15, -.12), (u0, 2.15, -.12)], CORNICE, "paint", -UP)
    framed(f, u0, u1, .02, 2.15, TILE, sill=False)
    f.plate(box(u0 + .06, .05, u1 - .06, .4), -.1, "#dfe6ea", "chrome")
    f.plate(oval(m, 1.6, .2, .2, 8), -.105, "#dfe6ea", "chrome")
    f.plate(oval(m, 1.6, .155, .155, 8), -.1, "#ffe9c4", "window")
    f.plate(box(m - .3, 1.12, m + .3, 1.28), -.105, WHITE)
    f.text(words, m, 1.2, .1, -.1, NAVY)
    kit.tube(f.at(u1 - .12, 1.02, -.12), f.at(u1 - .12, 1.02, -.05), .02, colour=STEEL, material="chrome", sides=6)
    f.block(u1 - .24, u1 - .1, 1.0, 1.035, -.06, -.035, STEEL, "chrome")
    f.block(u0 - .05, u1 + .05, 0, .05, 0, .28, "#8b949a", "concrete")


def lit_name(f, words, u, y, height, colour="#fff7ea", board=TILE):
    """The name on a gilt-edged board, with bulbs round it."""
    shape = lettering(words, height, FONT)
    a, _, b, _ = shape.bounds
    half, tall = (b - a) / 2 + .42, height / 2 + .3
    back = box(u - half, y - tall, u + half, y + tall).union(oval(u - half, y, .4, tall, 6)).union(oval(u + half, y, .4, tall, 6))
    f.plate(back, .16, GOLD, depth=.16)
    f.plate(back.buffer(-.12), .175, board)
    f.plate(translate(shape, u + .035, y - .04), .19, "#8c1512")
    f.plate(translate(shape, u, y), .235, colour, "glow", .03)
    edge = back.buffer(-.06).exterior
    count = round(edge.length / .24)
    for k in range(count):
        p = edge.interpolate(k / count, normalized=True)
        bulb(f.at(p.x, p.y, .16), .05, f.out)


def downpipe(f, u):
    kit.tube(f.at(u, .2, .09), f.at(u, HIGH - .75, .09), .05, colour=CORNICE, sides=8)
    kit.tube(f.at(u, .2, .09), f.at(u, .06, .22), .05, colour=CORNICE, sides=8)
    f.block(u - .14, u + .14, HIGH - .85, HIGH - .6, 0, .24, CORNICE)
    for y in (1.2, 2.9):
        f.block(u - .08, u + .08, y, y + .05, 0, .15, STEEL)


def wall_lamp(f, u, y):
    pipe([f.at(u, y, .0), f.at(u, y + .16, .16), f.at(u, y + .16, .36), f.at(u, y + .02, .44)], .016, "#33363b", sides=5)
    kit.tube(f.at(u, y + .04, .44), f.at(u, y - .1, .44), .05, .17, TEAL, sides=10, caps=False)
    kit.tube(f.at(u, y - .1, .44), f.at(u, y + .03, .44), .165, .045, WHITE, sides=10, caps=False)
    kit.ball(f.at(u, y - .06, .44), .055, BULB, "glow", 6, 4)


def sauce_bar(f):
    """Help yourself: three giant pump bottles in a hole in the wall."""
    u0, u1, y0, y1, deep = .35, f.long - .35, .92, 2.3, .55
    front(f, [box(u0, y0, u1, y1)])
    niche(f, u0, u1, y0, y1, deep, "#fff7ea", material="tiles")
    framed(f, u0, u1, y0, y1, TEAL, sill=False)
    f.block(u0 - .12, u1 + .12, y0 - .06, y0 + .015, -deep, .16, "#dfe6ea", "chrome")
    for k, (tint, cap) in enumerate((("#d8261c", WHITE), ("#ffc61a", RED), ("#4f9a3a", YELLOW))):
        u = u0 + (u1 - u0) * (k + .5) / 3
        p = f.at(u, y0 + .015, -.28)
        kit.tube(p, p + UP * .58, .15, colour=tint, sides=14)
        kit.ball(p + UP * .58, (.15, .08, .15), tint, sides=14, rings=6)
        kit.tube(p + UP * .62, p + UP * .74, .06, colour=cap, sides=10)
        kit.tube(p + UP * .74, p + UP * .9, .02, colour=STEEL, material="chrome", sides=6)
        kit.tube(p + UP * .9, p + UP * .96, .07, colour=cap, sides=10)
        pipe([p + UP * .93, p + UP * .93 + f.out * .16, p + UP * .84 + f.out * .24], .022, cap, sides=6)
        f.plate(oval(u, y0 + .32, .09, .12, 5), -.125, WHITE, depth=.01)
        kit.ball(p + f.out * .3 + UP * .004 + f.right * .05 * (k - 1), (.05, .006, .035), tint, sides=8, rings=3)   # drips
    f.plate(box(u0 + .2, 2.5, u1 - .2, 2.95), .07, NAVY, depth=.07)
    f.plate(box(u0 + .2, 2.5, u1 - .2, 2.95).difference(box(u0 + .25, 2.55, u1 - .25, 2.9)), .08, GOLD)
    f.text("SAUCE BAR", f.long / 2, 2.725, .25, .09, YELLOW, "glow")
    canopy(f, .12, f.long - .12, 3.55, .75, (YELLOW, "#fff7ea"), .4)
    lit_name(f, "TOP DOG", f.long / 2, 4.15, .55)


def mural(f, u0, u1, y0, y1, words=None):
    """Top Dog, the dachshund in the bun, in sunglasses, painted on the wall."""
    field = box(u0, y0, u1, y1)
    f.plate(field.buffer(.1, join_style="mitre"), .03, CORNICE, depth=.03)
    f.plate(field, .04, "#36b7c9", "boards")
    x, y, s = (u0 + u1) / 2, y0 + (y1 - y0) * .43, min((u1 - u0) / 6.4, (y1 - y0) / 2.6)
    layer = [.046]

    def paint(shape, colour):
        f.plate(shape.intersection(field), layer[0], colour)
        layer[0] += .004

    E = lambda a, b, rx, ry, n=8: oval(x + a * s, y + b * s, rx * s, ry * s, n)  # noqa: E731, E741
    rays = [Polygon([(x, y), (x + 9 * s * math.cos(t), y + 9 * s * math.sin(t)), (x + 9 * s * math.cos(t + .13), y + 9 * s * math.sin(t + .13))]) for t in np.arange(0, math.tau, math.tau / 24)]
    paint(unary_union(rays), "#5bcbd9")
    paint(LineString([(x - 2.05 * s, y + .1 * s), (x - 2.5 * s, y + .55 * s), (x - 2.45 * s, y + .95 * s)]).buffer(.1 * s, 3), "#8a431d")
    for a in (-1.7, -1.3, 1.1, 1.5):
        paint(box(x + a * s, y - .95 * s, x + (a + .26) * s, y - .2 * s).union(E(a + .2, -.95, .22, .1)), "#8a431d")
    paint(E(0, .28, 1.95, .42), "#e2a154")
    paint(E(0, .1, 2.15, .42), "#a5562a")
    paint(E(2.05, .72, .62, .52), "#a5562a")
    paint(E(2.62, .55, .42, .24), "#b9693a")
    paint(E(2.98, .66, .12, .1), "#1d1416")
    paint(E(1.62, .5, .24, .58), "#713517")
    paint(LineString([(x + a * s, y + (.2 + .13 * math.sin(a * 5)) * s) for a in np.linspace(-1.75, 1.35, 32)]).buffer(.055 * s, 2), "#ffd21f")
    paint(E(0, -.22, 1.95, .36), "#eab264")
    paint(box(x + 1.75 * s, y + .78 * s, x + 2.6 * s, y + .86 * s).union(E(2.06, .76, .2, .16)).union(E(2.46, .76, .17, .15)), "#15161a")
    paint(LineString([(x + a * s, y + b * s) for a, b in ((2.35, .36), (2.55, .3), (2.8, .38))]).buffer(.025 * s, 2), "#1d1416")
    if words:
        f.text(words, (u0 + u1) / 2, y1 - .3 * s, .4 * s, .11, "#fff7ea")


def giant(foot, heading, long=7.4, tilt=.16):
    """Top Dog in person, on the roof: bun, crumb, and seam; a grilled sausage; mustard; and shades."""
    ahead = np.array([math.cos(heading) * math.cos(tilt), math.sin(tilt), math.sin(heading) * math.cos(tilt)])
    side = np.cross(ahead, UP)
    side /= np.linalg.norm(side)
    up = np.cross(side, ahead)
    foot = np.asarray(foot, float)
    P = lambda x, y, z: foot + ahead * x + up * y + side * z  # noqa: E731
    half, r = long / 2, .82
    # Two halves of a bun, crusty outside and pale where it was cut, hinged at the bottom.
    n = 20
    for s in (-1, 1):
        rows = []
        for k in range(n + 1):
            t = -1 + 2 * k / n
            q = max(.02, (1 - abs(t) ** 4.5)) ** .5
            a = np.linspace(-.5 * math.pi, .62 * math.pi, 12)
            ring = [(.98 * math.sin(math.pi / 2 - v) + .22, .95 * math.sin(v) + .02) for v in a]
            ring += [(.36, .72), (.22, .3), (.06, -.2), (.0, -.7), (.18, -.93)]
            rows.append([P(half * .9 * t, y * q, s * z * q + s * .02) for z, y in ring])
        crust = lambda i, j: ("#c97a2b", "#d98d38", "#e09a45", "#e09a45", "#dd9340", "#d68a36", "#cf7f2e", "#cf7f2e", "#d98d38", "#e6a955", "#f0c27c")[j] if j < 11 else "#ffe9bd"  # noqa: E731
        surface(rows, crust)
    # The sausage: a little bent, tight at the ends, knotted.
    bend = lambda t: .16 * (1 - t * t)  # noqa: E731
    rows = []
    for t in np.linspace(-1, 1, 33):
        q = max(.0, 1 - abs(t) ** 7) ** .5
        rows.append([P(half * 1.04 * t, .62 - bend(t) + r * q * math.sin(v), r * q * math.cos(v)) for v in np.linspace(0, math.tau, 19)])
    surface(rows, lambda i, j: "#b43a20" if j % 18 < 9 else "#9c2f1a")
    for s in (-1, 1):
        kit.tube(P(s * half * 1.02, .62, 0), P(s * half * 1.09, .62, 0), .2, .09, "#8a2716", sides=10)
        kit.ball(P(s * half * 1.1, .62, 0), .12, "#8a2716", sides=8, rings=5)
    for k in range(9):                                                   # grill marks
        t0 = -.86 + .17 * k
        for lo, hi in ((.12, 1.15), (math.pi - 1.15, math.pi - .12)):
            strip = [[P(half * 1.04 * (t0 + d + .05 * v), .62 - bend(t0) + (r + .012) * max(0, 1 - abs(t0 + d) ** 7) ** .5 * math.sin(v), (r + .012) * max(0, 1 - abs(t0 + d) ** 7) ** .5 * math.cos(v)) for v in np.linspace(lo, hi, 7)] for d in (0, .028)]
            surface(strip, "#5b190f", middle=P(0, .5, 0))
    line = [P(half * x, .62 - bend(x) + r * .97 + .03, .34 * math.sin(x * 16)) for x in np.linspace(-.84, .5, 70)]
    pipe(line, .1, "#ffd21f", sides=8)
    for p in (line[0], line[-1]):
        kit.ball(p, .13, "#ffd21f", sides=8, rings=5)
    # The face looks out over the court: shades, a grin, and a paper crown.
    face = half * .84
    for s in (-1, 1):
        lens = [[P(face + .14 + .05 * math.cos(v), 1.02 + .27 * q * math.sin(v) - .06 * q * abs(math.cos(v)), s * .4 + .34 * q * math.cos(v)) for v in np.linspace(0, math.tau, 13)] for q in (0, .7, 1)]
        kit.ball(P(face + .02, .98, s * .4), (.36, .3, .36), "#15161a", sides=12, rings=8, turn=np.column_stack([ahead, up, side]))
        kit.ball(P(face + .2, 1.08, s * .4 - .1), (.19, .06, .09), "#6f86a0", sides=8, rings=5, turn=np.column_stack([ahead, up, side]))
        del lens
        pipe([P(face + .1, 1.08, s * .7), P(face - .2, 1.1, s * .84), P(face - .85, 1.0, s * .84)], .045, "#15161a", sides=6)
    kit.tube(P(face + .3, 1.04, -.12), P(face + .3, 1.04, .12), .05, colour="#15161a", sides=6)
    end = lambda v, h: P(half * 1.04 * max(.0, 1 - ((v * v + h * h) / (r * r)) ** 3.5) ** (1 / 7) + .03, .62 + h, v)  # noqa: E731
    pipe([end(.5 * math.sin(a), .02 - .42 * math.cos(a)) for a in np.linspace(-1.15, 1.15, 11)], .045, "#4a130b", sides=6)
    hat = half * .56
    for k in range(10):
        t0, t1 = math.tau * k / 10, math.tau * (k + 1) / 10
        c = lambda t, y, q=1.0: P(hat + .46 * q * math.cos(t), y, .46 * q * math.sin(t))  # noqa: E731
        kit.quad(c(t0, 1.32), c(t1, 1.32), c(t1, 1.72), c(t0, 1.72), GOLD, "paint", c((t0 + t1) / 2, 1.5) - P(hat, 1.5, 0))
        kit.quad(c(t0, 1.32, .97), c(t1, 1.32, .97), c(t1, 1.72, .97), c(t0, 1.72, .97), "#d99a1c", "paint", P(hat, 1.5, 0) - c((t0 + t1) / 2, 1.5))
        point = c((t0 + t1) / 2, 2.1, 1.12)
        for s in (1, -1):
            o = (c((t0 + t1) / 2, 1.5) - P(hat, 1.5, 0)) * s
            kit.faces([c(t0, 1.72), c(t1, 1.72), point], [o / np.linalg.norm(o)] * 3, GOLD, "paint")
        kit.ball(point, .06, RED, sides=6, rings=4)
    # What holds it up: two saddles on a steel frame.
    for x in (-half * .5, half * .42):
        for s in (-1, 1):
            top = P(x, -.72, s * .55)
            low = np.array([top[0], HIGH, top[2]]) + side * s * .35 * (1, 0, 1)
            kit.tube(low, top, .08, colour=STEEL, sides=8)
            kit.tube(low, low + UP * .06, .2, colour="#6b757c", sides=8)
        kit.tube(P(x, -.78, -.7), P(x, -.78, .7), .1, colour=STEEL, sides=8)
        a, b = P(x, -.72, -.55), P(x, -.72, .55)
        kit.tube(np.array([a[0], HIGH + .1, a[2]]), b, .035, colour=STEEL, sides=5)


def roof(mass):
    """Top Dog's flat roof: a parapet, the kitchen's fan and duct, a cooler, a skylight, and the frame of a sign."""
    kit.extrude(mass, HIGH, HIGH + .02, "#d9d2c4", "roofing")
    edge = mass.buffer(.1, join_style="mitre").difference(mass.buffer(-.22, join_style="mitre"))
    kit.extrude(edge, HIGH - .55, HIGH + .38, CORNICE, "paint", (CORNICE, "paint"), under=True)
    for out_, y0, y1, tint in ((.2, HIGH + .3, HIGH + .44, TILE), (.16, HIGH - .62, HIGH - .5, TILE), (.14, HIGH - .3, HIGH - .22, TEAL)):
        kit.extrude(mass.buffer(out_, join_style="mitre").difference(mass.buffer(-.26, join_style="mitre")), y0, y1, tint, "paint", under=True)
    ring = mass.buffer(.13, join_style="mitre").exterior
    for k in range(1, int(ring.length / .5)):
        p, q = ring.interpolate(k * .5 - .05), ring.interpolate(k * .5 + .05)
        n_ = np.array([q.y - p.y, 0, p.x - q.x])
        n_ = n_ / np.linalg.norm(n_) * (1 if mass.distance(Point(p.x + n_[0], p.y + n_[2])) > mass.distance(p) else -1)
        if p.x < 13.2:
            bulb(np.array([p.x, HIGH - .1, p.y]), .05, n_)
    f = Frame(0, 0, 0, HIGH)
    for p, wide in (((3.0, 15.4), .55),):                                # over the grill
        g = Frame(*p, 0, HIGH)
        kit.block(g, -wide, wide, 0, .5, -wide, wide, "#aab4ba", "sheet")
        kit.tube(g.at(0, .5, 0), g.at(0, 1.5, 0), .34, colour="#c9d2d8", material="sheet", sides=14)
        kit.tube(g.at(0, 1.5, 0), g.at(0, 1.62, 0), .55, colour="#c9d2d8", sides=14)
        kit.tube(g.at(0, 1.62, 0), g.at(0, 1.95, 0), .5, .1, "#8b949a", sides=14)
    kit.block(f, 9.6, 11.6, .12, 1.25, 16.6, 18.0, "#c9d2d8", "sheet")   # the cooler
    for u in (10.1, 11.1):
        kit.tube(f.at(u, 1.25, 17.3), f.at(u, 1.33, 17.3), .4, colour="#33363b", sides=14)
        for t in (0, 1.05, 2.1):
            kit.tube(f.at(u + .38 * math.cos(t), 1.35, 17.3 + .38 * math.sin(t)), f.at(u - .38 * math.cos(t), 1.35, 17.3 - .38 * math.sin(t)), .012, colour="#8b949a", sides=4)
    for z in (16.8, 17.8):
        kit.block(f, 9.5, 11.7, 0, .12, z - .06, z + .06, "#6b757c")
    kit.block(f, 7.7, 9.6, .3, .62, 17.1, 17.5, "#aab4ba", "sheet")      # its duct
    kit.block(f, 7.4, 7.8, 0, .62, 17.05, 17.55, "#aab4ba", "sheet")
    kit.block(f, 9.6, 11.4, 0, .3, 12.6, 14.0, WHITE)                    # the skylight
    for s in (0, 1):
        kit.quad(f.at(9.6, .3, 12.6 + 1.4 * s), f.at(11.4, .3, 12.6 + 1.4 * s), f.at(11.4, .75, 13.3), f.at(9.6, .75, 13.3), "#8fc7dd", "paint", (0, .8, 2 * s - 1))
    for u in (9.6, 11.4):
        kit.faces([f.at(u, .3, 12.6), f.at(u, .3, 14.0), f.at(u, .75, 13.3)], [(math.copysign(1, u - 10), 0, 0)] * 3, WHITE, "paint")
    for x, z, tall in ((6.0, 19.6, .7), (12.4, 11.4, .5), (2.0, 20.5, .9)):
        kit.tube((x, HIGH, z), (x, HIGH + tall, z), .07, colour="#8b949a", sides=8)
        kit.tube((x, HIGH + tall, z), (x, HIGH + tall + .12, z), .13, .03, "#8b949a", sides=8)


def top_dog():
    mass = mass_at(7.5, 16.5)
    ring = list(mass.simplify(.16).exterior.coords)[:-1]
    if Polygon(ring).exterior.is_ccw is False:
        ring = ring[::-1]
    walks_ = walks.union(clear)
    faces = []
    for a, b in zip(ring, ring[1:] + ring[:1]):
        f = Face(b, a)
        middle = f.at(f.long / 2, 0, .5)
        if not mass.buffer(-.01).intersects(Point(*f.at(f.long / 2, 0, -.2)[[0, 2]])):
            f = Face(a, b)
            middle = f.at(f.long / 2, 0, .5)
        faces.append((f, walks_.contains(Point(middle[0], middle[2]))))
    west = next(f for f, _ in faces if f.long > 10 and f.out[0] < -.9)
    room = Polygon([tuple(west.at(u, 0, w)[[0, 2]]) for u, w in ((KITCHEN[0], .5), (KITCHEN[1], .5), (KITCHEN[1], KITCHEN[2]), (KITCHEN[0], KITCHEN[2]))])
    kit.solid(mass.difference(room), 0, CEILING, "concrete")
    kit.solid(mass, CEILING, HIGH + .44, "concrete")
    kit.solid(mass, HIGH + .44, 12, "body")
    near = lambda x, z: min((f for f, _ in faces if f is not west), key=lambda f: math.dist(f.at(f.long / 2, 0, 0)[[0, 2]], (x, z)))  # noqa: E731
    done = {id(west)}
    serving(west)

    f = near(7.2, 10.2)                                                  # on the court's curve: help yourself to sauce
    sauce_bar(f)
    done.add(id(f))
    f = near(2.1, 12.1)
    front(f, [box(.4, 1.12, f.long - .5, 2.55)])
    window(f, .4, f.long - .5, 1.12, 2.55)
    canopy(f, .15, f.long - .2, 3.35, .9, (RED, "#fff7ea"))
    for u in (.85, 2.15):                                                # flowers under it
        place("court", "planter_box_long", f.at(u, 0, .27), f.yaw, None)
        for k in range(4):
            place("court", "gazania_bloom" if k % 2 else "gazania_clump", f.at(u - .42 + .28 * k, .4, .27), 70 * k, None, 1.5)
    done.add(id(f))
    f = near(4.7, 11.5)
    front(f, [box(.35, 0, 1.35, 2.15)])
    door(f, .35, 1.35, "STAFF", BLUE)
    wall_lamp(f, .85, 2.85)
    place("court", "menu_board", f.at(1.9, 1.15, .03), f.yaw, None)
    done.add(id(f))
    f = near(12.8, 8.4)                                                  # the service side: a delivery hatch, half shut
    front(f, [box(.8, 1.1, 3.0, 2.5)])
    niche(f, .8, 3.0, 1.1, 2.5, .4, "#5b6a74")
    framed(f, .8, 3.0, 1.1, 2.5, BLUE)
    for k in range(9):
        f.block(.8, 3.0, 1.62 + .1 * k, 1.7 + .1 * k, -.1, -.05, "#c9d2d8", "sheet")
        f.block(.8, 3.0, 1.7 + .1 * k, 1.72 + .1 * k, -.1, -.07, "#8b949a")
    for u, tint in ((1.1, "#d8261c"), (1.45, "#c99a5b"), (2.2, "#c99a5b")):
        f.block(u, u + .3, 1.1, 1.42, -.38, -.14, tint)
    downpipe(f, f.long - .3)
    f.plate(box(1.0, 3.0, 2.8, 3.5), .06, NAVY, depth=.06)
    f.text("DELIVERIES", 1.9, 3.25, .27, .07, YELLOW)
    done.add(id(f))
    f = near(9.6, 21)                                                    # the Midway side: the painted dog
    front(f)
    mural(f, .9, f.long - .9, 1.35, 4.35, "HOWLING GOOD!")
    downpipe(f, .3)
    for u in (f.long * .3, f.long * .7):
        wall_lamp(f, u, 4.5)
    done.add(id(f))
    f = near(2.8, 22.3)
    front(f, [box(.7, 1.12, f.long - .7, 2.6)])
    window(f, .7, f.long - .7, 1.12, 2.6, 4)
    canopy(f, .4, f.long - .4, 3.35, 1.0, (YELLOW, "#fff7ea"))
    lit_name(f, "TOP DOG", f.long / 2, 4.25, .7)
    done.add(id(f))
    for f, seen in faces:
        if id(f) in done:
            continue
        if not seen or f.long < 1.4:
            f.plate(box(0, 0, f.long, HIGH), 0, WALL, "boards")
            continue
        front(f)                                                         # between the sauce and the deliveries: today's dog
        w = min(f.long - .5, 1.8)
        u = f.long / 2
        f.plate(box(u - w / 2, 1.3, u + w / 2, 3.5), .06, GOLD, depth=.06)
        f.plate(box(u - w / 2 + .08, 1.38, u + w / 2 - .08, 3.42), .07, TILE)
        f.text("DOG OF", u, 3.15, .28, .08, "#fff7ea")
        f.text("THE DAY", u, 2.8, .28, .08, YELLOW)
        painting(f, "dog", u - .05, 2.05, w * .4, .08)
        for k in range(8):
            for y in (1.34, 3.46):
                bulb(f.at(u - w / 2 + .1 + (w - .2) * k / 7, y, .06), .035, f.out)
    for x, z in ring:                                                    # a post at every corner
        kit.tube((x, 0, z), (x, HIGH - .5, z), .09, colour=CORNICE, sides=8)
    roof(mass)
    giant((6.3, 7.25, 14.6), math.atan2(-13.2, -5.2))


# --- The terrace -------------------------------------------------------------------------------------------
def fallen_chair(x, z, yaw, colour):
    """A chair on its back, where someone got up in a hurry."""
    f = Frame(x, z, yaw)
    kit.block(f, -.2, .2, .18, .6, .0, .04, colour)                      # the seat, on edge
    kit.block(f, -.2, .2, .02, .055, -.46, -.02, colour)                 # the back, on the ground
    for u in (-.18, .18):
        for y in (.2, .57):
            kit.tube(f.at(u, y, .03), f.at(u * 1.1, y + (.03 if y > .4 else -.04), .45), .014, colour=STEEL, sides=5)
        kit.tube(f.at(u, .2, .02), f.at(u, .04, -.46), .014, colour=STEEL, sides=5)


def terrace():
    """Lunch, left on the food terrace."""
    tables = ((-1.15, 12.95, 20), (-1.1, 22.3, 75), (-4.35, 20.1, -30))
    for x, z, yaw in tables:
        place("court", "parasol_table", (x, 0, z), yaw, None)
        if prop_box("parasol_table") is not None:
            kit.solid(Point(x, z).buffer(.52, 2), 0, .76, "wood")
            kit.solid(Point(x, z).buffer(.04, 1), .76, 2.3, "metal")
    place("court", "food_tray", (tables[0][0] + .1, .76, tables[0][1] + .3), 25, None)
    place("court", "food_tray", (tables[1][0] - .22, .76, tables[1][1] - .2), 160, None)
    place("court", "food_tray", (tables[2][0] + .25, .76, tables[2][1] - .1), -60, None)
    place("court", "food_tray", (-1.75, 0, 18.7), 40, None)              # dropped on the way to a table
    place("court", "food_litter", (-1.55, 0, 19.05), 10, None)
    fallen_chair(-2.45, 22.95, .7, BLUE)
    place("court", "teddy_pink", (-3.2, 0, 21.25), 215, None)            # and a bear left behind by it
    place("court", "pushchair", (-5.3, 0, 21.35), 130, None)
    place("court", "park_bin_red", (.22, 0, 21.55), -90)
    place("court", "park_bin_blue", (.2, 0, 13.95), -90)
    place("court", "chalkboard_stand", (-.35, 0, 23.75), -40, "wood")


def build():
    carousel()
    terrace()
    top_dog()
