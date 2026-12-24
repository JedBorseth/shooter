"""The gate plaza Blue starts in, Main Street's shops, and the bumper cars.

Shopfronts are drawn on a `Front`: a frame along one side of a building with x to the viewer's right,
y up, and +z out toward them."""

import json
import math
import random

import numpy as np
from shapely.affinity import rotate, scale, translate
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from playland.common import *  # noqa: F403
from playland.common import kit, lamp, place, plan, prop_box, prop_library  # noqa: F401

rng = random.Random(7)
CANDY, MINT, LEMON, SKY, EMERALD, CORAL, GOLD, INK, WARM = (
    "#ff7db4", "#7ed9b5", "#ffd23f", "#5bb8ea", "#159268", "#ff6b57", "#e8b23a", "#1d2440", "#fff0b8")
CONFETTI = (RED, YELLOW, BLUE, GREEN, PINK, ORANGE, TEAL, PURPLE)

# --- The buildings: the plan's three blocks, cut into the shops that share them -------------------------
# The toy shop's wing stops short of the plan's tip, which left 3 m between two corners on the way
# from Main Street to the bumper cars; now it is 4.3 m.
S, W, NW, TIP = (-34.37, -8.93), (-35.72, -14.74), (-35.15, -18.75), (-33.21, -21.04)
P = (-30.6, -11.17)
TICKETS = Polygon([S, P, W])
LOCKERS = Polygon([W, NW, TIP, (-33.3, -19.79), (-31.5, -19.4), P])
TOYS = Polygon([P, (-31.5, -19.4), (-29.42, -18.95), (-30.12, -15.32), (-27.0, -14.63), (-26.93, -13.35)])
WING = Polygon([(-26.93, -13.35), (-27.0, -14.63), (-24.2, -14.0), (-24.2, -12.8), (-25.07, -13.35)])
A, B, C, D, E_ = (-35.75, -.11), (-34.98, -1.99), (-33.43, -2.44), (-26.26, -6.78), (-17.52, .33)
P1, P2 = (-30.86, -3.99), (-22.07, -3.37)
PRAMS = Polygon([A, B, C, P1, (-28.5, 4.4), (-30.34, 4.25), (-30.55, 4.7)])
SWEETS = Polygon([P1, D, P2, (-24.5, 3.9), (-26.29, 3.77), (-26.46, 4.55), (-28.5, 4.4)])
HATS = Polygon([P2, E_, (-17.81, 4.33), (-24.5, 3.9)])
DONUTS = Polygon([(-14.37, 1.37), (-10.05, 2.82), (-9.45, 5.05), (-14.76, 4.67)])


# --- Tools ------------------------------------------------------------------------------------------------
def front(poly, near):
    """The side of `poly` whose middle is nearest (x, z): its frame, and how long it is."""
    ring = list(poly.exterior.coords)
    a, b = min(zip(ring, ring[1:]), key=lambda e: math.dist((np.array(e[0]) + e[1]) / 2, near))
    a, b = np.array(a), np.array(b)
    n = np.array([b[1] - a[1], a[0] - b[0]]) / math.dist(a, b)
    m = (a + b) / 2
    if poly.contains(Point(*(m + n * .05))):
        n = -n
    return Frame(m[0], m[1], math.atan2(-n[0], n[1])), math.dist(a, b)


def facing(f):
    return f.way(0, 1)[[0, 2]]


def stand(area_name, name, f, x, y, z, turn=0.0, **more):
    """A prop in a frame, its front along the frame's +z when `turn` is 0."""
    place(area_name, name, f.at(x, y, z), turn - math.degrees(math.atan2(f.s, f.c)), **more)


def plate(f, shape, z, colour, material="paint", depth=0.0):
    kit.plate(shape, f.at(0, 0, z), f.way(1, 0), UP, colour, material, depth)


def words(f, text, x, y, z, height, colour=WHITE, material="glow", lean=0.0, depth=0.0, back=None, grow=.05):
    """Letters alone, standing off a wall; `back` is a darker outline behind them."""
    shape = translate(rotate(lettering(text, height, FONT), lean, origin=(0, 0)), x, y)
    if back:
        plate(f, shape.buffer(grow, 2), z - .015, back, "paint", depth or .05)
    plate(f, shape, z, colour, material, 0 if back else depth)
    return shape


def lathe(at, profile, colours, material="paint", sides=16, twist=0.0, axis=UP, group=1, turn=0.0):
    """A turned shape: `profile` is (radius, height) along `axis`; `twist` winds its stripes, in sides a step."""
    at, axis = np.asarray(at, float), np.asarray(axis, float) / np.linalg.norm(axis)
    u = np.cross(axis, UP if abs(axis[1]) < .9 else np.array([1.0, 0, 0]))
    u /= np.linalg.norm(u)
    v = np.cross(u, axis)
    colours = (colours,) if isinstance(colours, str) else colours
    way = lambda k: math.cos(turn + math.tau * k / sides) * u + math.sin(turn + math.tau * k / sides) * v  # noqa: E731
    found = {}
    for i, ((r0, y0), (r1, y1)) in enumerate(zip(profile, profile[1:])):
        long = math.hypot(r1 - r0, y1 - y0) or 1
        out, up = (y1 - y0) / long, (r0 - r1) / long
        for k in range(sides):
            d0, d1 = way(k), way(k + 1)
            q = [at + d0 * r0 + axis * y0, at + d1 * r0 + axis * y0, at + d1 * r1 + axis * y1, at + d0 * r1 + axis * y1]
            if sides > 8:
                n = [d0 * out + axis * up, d1 * out + axis * up]
            else:
                n = [way(k + .5) * out + axis * up] * 2
            tint = colours[int((k + twist * i) // group) % len(colours)]
            ps, ns = found.setdefault(tint, ([], []))
            ps += [q[0], q[1], q[2], q[0], q[2], q[3]]
            ns += [n[0], n[1], n[1], n[0], n[1], n[0]]
    for tint, (ps, ns) in found.items():
        kit.faces(ps, ns, tint, material)


def bulbs(points, r=.06, colour=WARM):
    for p in points:
        kit.ball(p, r, colour, "glow", 5, 3)


def along(a, b, step):
    a, b = np.asarray(a, float), np.asarray(b, float)
    n = max(1, round(np.linalg.norm(b - a) / step))
    return [a + (b - a) * k / n for k in range(n + 1)]


def star(points, r0, r1, turn=0.0, x=0.0, y=0.0):
    return Polygon([(x + r * math.sin(turn + math.pi * k / points), y + r * math.cos(turn + math.pi * k / points))
                    for k in range(2 * points) for r in ((r1 if k % 2 == 0 else r0),)])


def burst(f, text, x, y, z, r, colours, lean=0.0, points=13):
    """A comic-book bang."""
    one, two, ink = colours
    plate(f, star(points, r * .74, r * 1.08, .1, x, y), z, INK, "paint", .03)
    plate(f, star(points, r * .7, r, .1, x, y), z + .012, one)
    plate(f, star(points, r * .52, r * .78, .25, x, y), z + .024, two)
    k = lettering(text, 1, FONT).bounds
    words(f, text, x, y, z + .05, min(r * .62, 1.5 * r / (k[2] - k[0])), ink, "paint", lean, back=WHITE, grow=.045)


def hole(kind, x, y, w, h):
    """The outline of an opening standing on `y`: rect, arch, or round (h its diameter)."""
    if kind == "round":
        return Point(x, y + h / 2).buffer(h / 2, 5)
    if kind == "arch":
        return unary_union([box(x - w / 2, y, x + w / 2, y + h - w / 2), Point(x, y + h - w / 2).buffer(w / 2, 5).intersection(box(x - w, y, x + w, y + h + w))])
    return box(x - w / 2, y, x + w / 2, y + h)


def niche(f, x, y, w, h, deep, back, floor="#f1e2c4", side=None, light=True):
    """The room behind a shop window: back, floor, ceiling, sides, and a strip of light."""
    side = side or shade(back, .82)
    z0, x0, x1, y1 = -deep, x - w / 2, x + w / 2, y + h
    kit.quad(f.at(x0, y, z0), f.at(x1, y, z0), f.at(x1, y1, z0), f.at(x0, y1, z0), back, "plaster", f.way(0, 1))
    kit.quad(f.at(x0, y, z0), f.at(x1, y, z0), f.at(x1, y, 0), f.at(x0, y, 0), floor, "planks", UP)
    kit.quad(f.at(x0, y1, z0), f.at(x1, y1, z0), f.at(x1, y1, 0), f.at(x0, y1, 0), side, "plaster", -UP)
    for u, s in ((x0, 1), (x1, -1)):
        kit.quad(f.at(u, y, z0), f.at(u, y, 0), f.at(u, y1, 0), f.at(u, y1, z0), side, "plaster", f.way(s, 0))
    if light:
        kit.block(f, x0 + .1, x1 - .1, y1 - .05, y1 - .005, -.32, -.24, WARM, "glow")


def pane(f, kind, x, y, w, h, frame=WHITE, bars=(2, 1), back=None, deep=.62, sill=None, wide=.09, glass="#dff1fb"):
    """A window with its frame, bars, and sill; `back` is the colour of the display behind it, or None for a
    window onto a room. Returns the hole to cut."""
    shape = hole(kind, x, y, w, h)
    plate(f, shape.buffer(wide, join_style="mitre").difference(shape), .06, frame, "paint", .16)
    inside = shape.buffer(.01)
    z = -.1
    for k in range(1, bars[0]):
        u = x - w / 2 + w * k / bars[0]
        plate(f, box(u - .025, y, u + .025, y + h).intersection(inside), z + .045, frame, "paint", .06)
    for k in range(1, bars[1]):
        v = y + h * k / bars[1]
        plate(f, box(x - w / 2, v - .025, x + w / 2, v + .025).intersection(inside), z + .045, frame, "paint", .06)
    if back:
        plate(f, inside, z, glass, "glass")
        x0, y0, x1, y1 = shape.bounds
        niche(f, (x0 + x1) / 2, y0, x1 - x0, y1 - y0, deep, back)
    else:
        plate(f, inside, z, "#cfe6f2", "window")
    if sill:
        kit.block(f, x - w / 2 - .16, x + w / 2 + .16, y - .1, y, -.02, .2, sill)
    return shape


def door(f, x, w=1.0, h=2.15, colour=RED, frame=WHITE, double=False, sign_=None):
    """A shut door in its frame, up a threshold, with glass in its top half. Returns the hole to cut."""
    shape = hole("rect", x, 0, w, h)
    plate(f, shape.buffer(.12, join_style="mitre").intersection(box(-99, 0, 99, 99)).difference(shape), .07, frame, "paint", .2)
    kit.block(f, x - w / 2, x + w / 2, 0, .03, -.14, .1, "#8d9499", "chrome")
    leaves = 2 if double else 1
    for k in range(leaves):
        a, b = x - w / 2 + w * k / leaves + .02, x - w / 2 + w * (k + 1) / leaves - .02
        light = box(a + .13, 1.05, b - .13, h - .16)
        low = box(a + .13, .3, b - .13, .86)
        plate(f, box(a, .03, b, h - .02).difference(light), -.1, colour)
        plate(f, light, -.12, "#cfe6f2", "window")
        plate(f, low.difference(low.buffer(-.04)), -.085, shade(colour, .72))
        edge = (b - .1) if (k == 0) else (a + .1)
        kit.tube(f.at(edge, .92, -.04), f.at(edge, 1.3, -.04), .018, colour=GOLD, material="chrome", sides=6)
        plate(f, box(a + .02, .05, b - .02, .22), -.085, "#b9bfc4", "chrome")
    if sign_:
        words(f, sign_, x + (w / 4 if double else 0), 1.5, -.07, .1, RED, "paint", back=WHITE, grow=.04)
    return shape


def awning_(f, x0, x1, y, reach, drop, colours, step=.42, scallop=True, material="canvas"):
    """A striped awning on brackets, its valance cut in scallops."""
    n = max(2, round((x1 - x0) / step))
    tip = y - drop
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        c = colours[k % len(colours)]
        q = [f.at(a, y, 0), f.at(b, y, 0), f.at(b, tip, reach), f.at(a, tip, reach)]
        kit.quad(*q, c, material, UP)
        kit.quad(*[v - UP * .02 for v in q], shade(c, .8), material, -UP)
        m, r = (a + b) / 2, (b - a) / 2
        flap = unary_union([box(a, tip - .1, b, tip), scale(Point(m, tip - .1).buffer(r, 3), 1, .75).intersection(box(a, tip - 1, b, tip - .1))]) if scallop else box(a, tip - .2, b, tip)
        plate(f, flap, reach + .005, c, material, .012)
    for x in (x0, x1):                                          # its ends, and the arms that hold it
        s = 1 if x == x1 else -1
        kit.faces([f.at(x, y, 0), f.at(x, tip, reach), f.at(x, tip, 0)] * 1, [f.way(s, 0)] * 3, colours[0], material)
        kit.faces([f.at(x, y, 0), f.at(x, tip, reach), f.at(x, tip, 0)] * 1, [f.way(-s, 0)] * 3, shade(colours[0], .8), material)
        kit.tube(f.at(x, tip - .12, .02), f.at(x, tip + .0, reach - .03), .018, colour=STEEL, sides=5, caps=False)


def lamp_arm(f, x, y, colour=INK):
    """A gooseneck lamp over a sign or a door."""
    p = [f.at(x, y + dy, z) for dy, z in ((0, 0), (.22, .12), (.3, .34), (.2, .52))]
    for a, b in zip(p, p[1:]):
        kit.tube(a, b, .02, colour=colour, sides=6, caps=False)
    lathe(p[-1] - UP * .16, [(.17, 0), (.13, .08), (.04, .17), (0, .18)], colour, sides=12)
    lathe(p[-1] - UP * .16, [(.13, .04), (.165, .005)], WHITE, sides=12)
    kit.ball(p[-1] - UP * .12, .07, WARM, "glow", 8, 5)


def pipe(f, x, high, colour=WHITE):
    """A downpipe with its hopper and clips."""
    kit.tube(f.at(x, .12, .09), f.at(x, high, .09), .05, colour=colour, sides=8, caps=False)
    kit.tube(f.at(x, .12, .09), f.at(x, .04, .2), .05, colour=colour, sides=8)
    kit.block(f, x - .11, x + .11, high, high + .2, .0, .2, colour)
    for y in np.arange(.7, high, 1.3):
        kit.block(f, x - .075, x + .075, y, y + .05, 0, .15, colour)


def moulding(poly, bands, colour):
    """Cornices and base courses: (bottom, top, how far out)."""
    for y0, y1, out in bands:
        kit.extrude(poly.buffer(out, join_style="mitre"), y0, y1, colour, "paint", under=True)


def shell(poly, high, colour, material, fronts, roof="#b9b3a6", base=None, stuff="roofing"):
    """A building: `fronts` maps an edge, by a point near its middle, to the holes in it (and a parapet's outline
    to add on top). Other edges are plain. Solid all through, and nobody stands on its roof."""
    ring = list(poly.exterior.coords)
    given = {}
    for near, holes, *top in fronts:
        f, w = front(poly, near)
        given[tuple(np.round(f.origin[[0, 2]], 3))] = (holes, top[0] if top else None)
    for a, b in zip(ring, ring[1:]):
        m = (np.array(a) + b) / 2
        f, w = front(poly, m)
        holes, top = given.get(tuple(np.round(f.origin[[0, 2]], 3)), ((), None))
        shape = box(-w / 2, 0, w / 2, high)
        if top is not None:
            shape = shape.union(top)
        plate(f, shape.difference(unary_union(list(holes))) if holes else shape, 0, colour, material, .2)
        if base:
            low = box(-w / 2 - .04, 0, w / 2 + .04, base[0])
            plate(f, low.difference(unary_union([h.buffer(.13, join_style="mitre") for h in holes])) if holes else low, .05, base[1], base[2] if len(base) > 2 else "tiles", .06)
    kit.extrude(poly.buffer(-.19), high - .35, high - .3, roof, stuff, under=True)
    kit.solid(poly, 0, high, "concrete")
    kit.solid(poly, high, 12, "body")


def roof_unit(x, z, y, yaw=0.0, colour="#d5d9da"):
    """An air handler on feet: louvres, a fan, and a pipe back into the roof."""
    f = Frame(x, z, yaw, y)
    kit.block(f, -.55, .55, .12, .85, -.38, .38, colour, "sheet")
    for u in (-.45, .45):
        kit.block(f, u - .05, u + .05, 0, .12, -.36, .36, STEEL)
    kit.tube(f.at(0, .85, 0), f.at(0, .9, 0), .31, colour=INK, sides=12)
    for k in range(4):
        kit.block(f, -.3, .3, .905, .915, -.02 + .14 * (k - 1.5), .02 + .14 * (k - 1.5), STEEL)
    for k in range(5):
        kit.block(f, -.45, .45, .22 + .11 * k, .26 + .11 * k, .38, .4, shade(colour, .6))
    kit.tube(f.at(.5, .3, -.2), f.at(.85, .3, -.2), .05, colour=STEEL, sides=6)
    kit.tube(f.at(.85, .3, -.2), f.at(.85, 0, -.2), .05, colour=STEEL, sides=6)


def vent(x, z, y, high=.7):
    kit.tube((x, y, z), (x, y + high, z), .1, colour=STEEL, sides=8)
    lathe((x, y + high, z), [(.2, 0), (.2, .05), (0, .16)], STEEL, sides=10)


def jar(at, colour, size=1.0):
    """A sweet jar, full."""
    lathe(at, [(0, 0), (.09 * size, .005), (.1 * size, .04 * size), (.1 * size, .21 * size), (.07 * size, .25 * size)], colour, "paint", 10)
    lathe(np.asarray(at) + UP * .25 * size, [(.075 * size, 0), (.075 * size, .05 * size), (0, .055 * size)], "#d9dee2", "chrome", 10)


def lolly(at, r, colours, face, stick=1.2, tilt=0.0):
    """A swirled lollipop facing the horizontal way `face`; `at` is the foot of its stick."""
    at = np.asarray(at, float)
    face = np.asarray(face, float)
    side = np.cross(UP, face)
    up = UP * math.cos(tilt) + side * math.sin(tilt)
    c = at + up * (stick + r * .9)
    kit.tube(at, at + up * stick, .035 + r * .03, colour=WHITE, sides=8)
    d = r * .16
    lathe(c, [(0, -d), (r * .3, -d), (r * .55, -d), (r * .8, -d * .9), (r * .97, -d * .5), (r, 0), (r * .97, d * .5), (r * .8, d * .9), (r * .55, d), (r * .3, d), (0, d)],
          colours, "paint", 20, .9, axis=face, group=5 if len(colours) < 3 else 3)


# --- The gate ---------------------------------------------------------------------------------------------------
def gate():
    """The gate people came in by, shut behind them: a painted sunrise on its shutters, turnstiles, and the
    park's name over it, on both faces."""
    g = Frame(-46.0, -2.5, -math.pi / 2)                        # x north, z into the park
    bays_ = ((-5.35, -2.0), (-1.4, 1.4), (2.0, 5.35))
    # The shutters: one picture across all three.
    sun = (0, .9)
    for k, (a, b) in enumerate(bays_):
        bay = box(a, 0, b, 3.25)
        plate(g, bay, .1, "#56c4ee", "sheet")
        rays = [Polygon([sun, (12 * math.cos(t - .085), .9 + 12 * math.sin(t - .085)), (12 * math.cos(t + .085), .9 + 12 * math.sin(t + .085))]) for t in np.arange(.02, math.pi, math.pi / 9)]
        for i, ray in enumerate(rays):
            plate(g, ray.intersection(bay), .108, (YELLOW, "#ff9f43", "#ff7f9f")[i % 3], "sheet")
        hill = Polygon([(-7, 0), *[(x, .72 + .28 * math.sin(x * 1.15 + .6)) for x in np.arange(-7, 7.1, .35)], (7, 0)])
        plate(g, hill.intersection(bay), .124, "#38b06a", "sheet")
        near = Polygon([(-7, 0), *[(x, .36 + .16 * math.sin(x * 1.9 + 2)) for x in np.arange(-7, 7.1, .35)], (7, 0)])
        plate(g, near.intersection(bay), .132, "#1f8f59", "sheet")
        disc = Point(*sun).buffer(1.12, 10).intersection(bay).difference(hill)
        plate(g, disc, .116, "#fff0a3", "sheet")
        kit.block(g, a, b, 0, .09, .06, .17, INK)
        kit.block(g, (a + b) / 2 - .2, (a + b) / 2 + .2, .1, .16, .14, .2, "#c9ced2", "chrome")
        kit.block(g, a, b, 3.1, 3.4, .02, .42, INK)                # the box they roll up into
    for s in (-1, 1):                                           # the sun is awake
        kit.ball(g.at(.36 * s, 1.55, .13), (.05, .11, .02), INK, sides=8, rings=5)
    smile = LineString([(.42 * math.cos(t), 1.42 + .26 * math.sin(t)) for t in np.linspace(math.pi * 1.12, math.pi * 1.88, 9)]).buffer(.035, 2)
    plate(g, smile, .135, INK)
    # Piers between the bays, each its own colour.
    for (a, b), tint in (((-2.0, -1.4), RED), ((1.4, 2.0), TEAL)):
        kit.block(g, a, b, 0, 3.4, 0, .5, tint, "tiles", "concrete")
        kit.block(g, a - .05, b + .05, 0, .3, 0, .56, INK, "tiles")
        kit.block(g, a - .05, b + .05, 3.2, 3.42, 0, .56, GOLD)
        plate(g, star(5, .1, .24, 0, (a + b) / 2, 2.2), .53, YELLOW, "glow", .04)
        lamp_arm(g, (a + b) / 2, 2.6)
    # South: a juggler's column, its balls stacked where they came down. North: a galloper on a pillar.
    south, north = g.at(-6.05, 0, .55), g.at(6.05, 0, .55)
    for at, tint in ((south, BLUE), (north, CORAL)):
        c = at[[0, 2]]
        kit.extrude(Point(*c).buffer(.78, 3), 0, .7, INK, "tiles", (WHITE, "concrete"))
        kit.extrude(Point(*c).buffer(.68, 3), .7, .86, WHITE, "concrete")
        kit.solid(Point(*c).buffer(.76, 2), 0, .86, "concrete")
        kit.solid(Point(*c).buffer(.5, 2), .86, 5, "metal")
        lathe(at, [(.62, .86), (.62, 1.0), (.5, 1.08)], GOLD, sides=20)
        rise = np.linspace(1.08, 4.5, 13)
        lathe(at, [(.5, y) for y in rise], (tint, WHITE) if tint == BLUE else (tint, "#ffe07a"), sides=20, twist=1.25, group=5)
        lathe(at, [(.5, 4.5), (.6, 4.58), (.74, 4.7), (.74, 4.86), (0, 4.9)], GOLD, sides=20)
    y = 4.9
    for r, tint in ((.62, RED), (.48, YELLOW), (.36, TEAL), (.25, PINK)):
        kit.ball(south + UP * (y + r * .93), r, tint, sides=16, rings=10)
        lathe(south + UP * (y + r * .93), [(r * 1.004, -.09 * r), (r * 1.012, 0), (r * 1.004, .09 * r)], WHITE, sides=16)
        y += r * 1.84
    plate(Frame(south[0], south[2], g_yaw(g), y - .1), star(5, .16, .4), .0, YELLOW, "glow", .08)
    if prop_box("carousel_horse_white"):
        stand("Gate", "carousel_horse_white", g, 6.05, 4.9, .55, turn=-90, solid=None, scale=1.15)
    else:
        kit.ball(north + UP * 5.5, .6, "#fff1c9", sides=16, rings=10)
    # The lintel says goodbye, and the park's name stands on the arch above it.
    beam = Polygon([(-6.6, 3.4), (6.6, 3.4), (6.6, 4.25), *[(6.6 * math.cos(t), 4.25 + .75 * math.sin(t)) for t in np.linspace(0, math.pi, 25)][1:-1], (-6.6, 4.25)])
    beam = beam.difference(Point(-6.05, 3.9).buffer(.55)).difference(Point(6.05, 3.9).buffer(.55))
    plate(g, beam, .5, RED, "paint", .5)
    plate(g, beam.buffer(-.09), .515, "#c3223c")
    words(g, "SEE YOU SOON!", 0, 3.98, .54, .72, "#fff6d8", back=INK)
    edge = beam.buffer(-.16).exterior
    bulbs([g.at(*edge.interpolate(t).coords[0], .55) for t in np.arange(0, edge.length, .34)], .05)
    for x in np.arange(-5, 5.1, 2.5):                           # trusses that carry the letters
        kit.tube(g.at(x, 4.2, .25), g.at(x * .97, 5.55 + .8 * (1 - (x / 5.6) ** 2), .25), .05, colour=GOLD, sides=8)
    arch = [g.at(x, 5.2 + 1.0 * (1 - (x / 5.6) ** 2), .25) for x in np.linspace(-5.5, 5.5, 23)]
    for p, q in zip(arch, arch[1:]):
        kit.tube(p, q, .07, colour=GOLD, sides=8, caps=False)
        kit.tube(p + UP * .55, q + UP * .55, .045, colour=GOLD, sides=6, caps=False)
    for (p, q) in zip(arch[::2], arch[1::2]):
        kit.tube(p, q + UP * .55, .025, colour=GOLD, sides=5, caps=False)
    tints = (RED, YELLOW, BLUE, PINK, TEAL, ORANGE, GREEN, PURPLE)
    for k, ch in enumerate("PLAYLAND"):
        x = -4.72 + 9.44 * k / 7
        lift, lean = 6.35 + .95 * (1 - (x / 5.6) ** 2), -math.degrees(math.atan(1.9 * x / 5.6 ** 2)) * .8
        for face, sx in ((g, x), (Frame(-46.0 + .5, -2.5, math.pi / 2), -x)):
            shape = translate(rotate(lettering(ch, 1.75, FONT), lean if face is g else -lean, origin=(0, 0)), sx, lift)
            z0 = .42 if face is g else .42
            if face is g:
                plate(face, shape.buffer(.13, 3), z0, WHITE, "paint", .34)
            plate(face, shape.buffer(.13, 3).buffer(-.03), z0 + .005, shade(tints[k], .55))
            plate(face, shape, z0 + .02, tints[k])
            inner = shape.buffer(-.135)
            for ring in [r for p in polygons(inner) for r in (p.exterior,)]:
                n = max(3, round(ring.length / .3))
                if face is g:
                    bulbs([face.at(*ring.interpolate(j / n, normalized=True).coords[0], z0 + .04) for j in range(n)], .05)
    top = 7.3 + .95
    s = star(5, .36, .85, 0, 0, top + .55)
    plate(g, s.buffer(.09), .4, WHITE, "paint", .3)
    plate(g, s, .42, YELLOW, "glow")
    plate(g, star(5, .17, .42, 0, 0, top + .55), .44, RED)
    # Turnstiles, in the two outer bays; the middle is the way out.
    for k, x in enumerate((-4.95, -3.7, -2.45, 2.45, 3.7, 4.95)):
        turnstile(g, x, 1.15, CONFETTI[k])
    for x0, x1 in ((-1.35, -.95), (.95, 1.35)):
        kit.block(g, x0, x1, 0, .95, .95, 1.35, "#d7dcdf", "paint", "metal")
        kit.block(g, x0 - .03, x1 + .03, .95, 1.0, .92, 1.38, INK)
    words(g, "WAY OUT", 0, 2.72, .14, .3, INK, "paint", back=WHITE, grow=.07)
    # The wall beside the gate, up to where the lake path starts: flags in a bed.
    for z, high, tint in ((-11.2, 7.6, BLUE), (-10.2, 8.8, YELLOW), (6.4, 7.0, RED)):
        flag((-45.3, 0, z), high, tint)
    stand("Gate", "ticket_booth", g, -7.9, 0, 1.15, turn=18, solid="wood")
    stand("Gate", "park_map", g, 7.6, 0, .55, solid="wood")
    stand("Gate", "flower_tub", g, 8.95, 0, .7)
    stand("Gate", "flower_tub", g, -9.0 + .35, 0, 2.5)


def g_yaw(f):
    return math.atan2(f.s, f.c)


def turnstile(f, x, z, colour):
    """A cabinet with a reader on top and three arms to push through."""
    c = Frame(*f.at(x, 0, z)[[0, 2]], g_yaw(f))
    kit.block(c, -.14, .14, 0, .92, -.5, .5, "#dfe4e7", "paint", "metal")
    kit.block(c, -.15, .15, .3, .78, -.42, .42, colour)
    kit.block(c, -.17, .17, .92, .98, -.53, .53, "#c2c8cc", "chrome")
    kit.block(c, -.09, .09, .98, 1.05, .2, .44, INK)
    kit.block(c, -.06, .06, 1.05, 1.056, .24, .4, "#54e08a", "glow")
    hub = c.at(.2, .82, 0)
    kit.tube(c.at(.12, .82, 0), hub, .07, colour=INK, sides=8)
    for t in (.0, 2.1, 4.2):
        kit.tube(hub, hub + c.way(.62 if t == 0 else .16, .0) + UP * (0 if t == 0 else -.4) + c.way(0, .36 * math.sin(t)), .02, colour="#d9dee2", material="chrome", sides=6)


def flag(at, high, colour):
    """A pole with a long flag, mid-wave."""
    at = np.asarray(at, float)
    kit.extrude(Point(at[0], at[2]).buffer(.2, 3), 0, .16, INK, "concrete")
    kit.tube(at, at + UP * high, .055, .035, WHITE, sides=8)
    kit.ball(at + UP * (high + .07), .1, GOLD, sides=8, rings=5)
    n, long, tall = 8, 1.9, .85
    p = [at + np.array([.06 + long * k / n * .55, high - .12 - .1 * (k / n) ** 2, .16 * math.sin(k * 1.1) * (k / n) - long * k / n * .8]) for k in range(n + 1)]
    for k in range(n):
        for s, tint in ((0, colour), (1, WHITE), (2, colour)):
            q = [p[k] - UP * tall * s / 3, p[k + 1] - UP * tall * s / 3, p[k + 1] - UP * tall * (s + 1) / 3, p[k] - UP * tall * (s + 1) / 3]
            kit.quad(*q, tint, "canvas", (1, 0, .6))
            kit.quad(*q, shade(tint, .9), "canvas", (-1, 0, -.6))


# --- The shops ---------------------------------------------------------------------------------------------------
def tickets():
    """Tickets: blue clapboard under a clock tower, on the corner everyone meets at."""
    blue = "#2f86e8"
    f, w = front(TICKETS, (-35.0, -11.8))                       # to the plaza
    holes = [door(f, -2.15, .95, 2.1, YELLOW, WHITE, sign_="STAFF")]
    for x in (-.65, 1.15):
        holes.append(pane(f, "rect", x, 1.05, 1.35, 1.1, WHITE, (1, 1), "#ffe3a0", .6))
        kit.block(f, x - .8, x + .8, .97, 1.05, -.1, .28, WHITE)
        for u in (-.62, .62):
            kit.block(f, x + u - .04, x + u + .04, .7, .97, 0, .2, YELLOW)
        plate(f, Point(x, 1.52).buffer(.13, 4).difference(Point(x, 1.52).buffer(.09, 4)), -.06, GOLD, "chrome", .03)
        kit.block(f, x - .28, x + .02, 1.05, 1.3, -.48, -.24, INK)             # till, and a roll of tickets
        kit.block(f, x - .25, x - .01, 1.3, 1.44, -.42, -.36, "#bfe9d2", "glow")
        kit.tube(f.at(x + .3, 1.06, -.3), f.at(x + .3, 1.14, -.3), .09, colour=PINK, sides=10)
    awning_(f, -1.55, 2.0, 3.02, .85, .3, (YELLOW, WHITE))
    words(f, "TICKETS", .15, 3.62, .1, .62, "#fff6d8", back=INK, grow=.07)
    board = box(-2.72, .0, -2.7, .01)
    plate(f, board, .05, WHITE)
    lamp_arm(f, -2.15, 2.6)
    e, we = front(TICKETS, (-32.5, -10.05))                     # to Main Street
    holes2 = [pane(e, "arch", 1.05, .75, 1.5, 2.1, WHITE, (3, 2), "#ffd98a", .55, YELLOW)]
    burst(e, "KIDS GO FREE!", 1.05, 1.75, -.42, .62, (RED, YELLOW, INK), 8)
    for k, (x, tint) in enumerate(((-.62, PINK), (-.05 - 1.25, TEAL))):       # posters in frames
        x = -.45 if k == 0 else -1.45
        kit.block(e, x - .42, x + .42, .95, 2.15, 0, .05, WHITE)
        plate(e, box(x - .36, 1.01, x + .36, 2.09), .055, tint)
        if k == 0:
            plate(e, star(9, .16, .3, 0, x, 1.72), .06, YELLOW)
            words(e, "NIGHT", x, 1.34, .065, .17, WHITE, "paint")
            words(e, "RIDES", x, 1.14, .065, .17, WHITE, "paint")
        else:
            plate(e, LineString([(x - .3, 1.45), (x - .15, 1.9), (x, 1.5), (x + .14, 1.98), (x + .3, 1.5)]).buffer(.035, 2), .06, RED)
            words(e, "NEW LOOP!", x, 1.2, .065, .14, WHITE, "paint")
    awning_(e, .1, 2.0, 3.15, .6, .28, (WHITE, YELLOW), .38)
    pipe(e, 2.06, 4.15, WHITE)
    shell(TICKETS, 4.5, blue, "boards", [((-35.0, -11.8), holes), ((-32.5, -10.05), holes2)], "#8aa2b5", (.5, "#ffcf3a"))
    moulding(TICKETS, ((4.35, 4.48, .1), (4.48, 4.66, .2), (3.1, 3.18, .03)), WHITE)
    for f_, a, b in ((f, -w / 2, w / 2), (e, -we / 2, we / 2)):    # brackets under the cornice
        for x in np.arange(a + .3, b - .1, .5):
            kit.block(f_, x - .05, x + .05, 4.16, 4.36, 0, .13, YELLOW)
    for f_, x in ((f, w / 2 - .11), (e, -we / 2 + .11), (f, -w / 2 + .11)):
        kit.block(f_, x - .11, x + .11, .5, 4.3, 0, .05, WHITE)
    # The clock tower. The clocks stopped when the park was cleared: 1:43.
    t = Frame(-33.62, -10.6, .62)
    y0, y1 = 4.5, 7.35
    kit.block(t, -.95, .95, y0, y0 + .5, -.95, .95, WHITE, "boards")
    kit.block(t, -.82, .82, y0 + .5, y1, -.82, .82, YELLOW, "boards")
    kit.block(t, -.98, .98, y1, y1 + .16, -.98, .98, WHITE)
    for sx in (-1, 1):
        for sz in (-1, 1):
            kit.block(t, sx * .84 - .09, sx * .84 + .09, y0 + .5, y1, sz * .84 - .09, sz * .84 + .09, WHITE)
    for k in range(4):
        q = Frame(*t.at(0, 0, 0)[[0, 2]], .62 + k * math.pi / 2)
        dial = Point(0, 6.2).buffer(.62, 8)
        plate(q, dial.buffer(.09), .86, RED, "paint", .06)
        plate(q, dial, .87, "#fffbe9", "glow")
        for h in range(12):
            a = math.tau * h / 12
            kit.block(q, .52 * math.sin(a) - .025, .52 * math.sin(a) + .025, 6.2 + .52 * math.cos(a) - .045, 6.2 + .52 * math.cos(a) + .045, .87, .88, INK)
        for a, long, wide in ((math.tau * (1 + 43 / 60) / 12, .32, .04), (math.tau * 43 / 60, .5, .026)):
            plate(q, LineString([(0, 6.2), (long * math.sin(a), 6.2 + long * math.cos(a))]).buffer(wide, 2), .89, INK)
        plate(q, Polygon([(-1.12, y1 + .16), (1.12, y1 + .16), (0, y1 + 1.0)]), .98, WHITE, "boards", .1)
        plate(q, Point(0, y1 + .47).buffer(.17, 5), 1.0, RED)
    lathe(t.at(0, y1 + .16, 0), [(1.55, 0), (1.3, .5), (.75, 1.5), (.25, 2.5), (0, 3.0)], (RED,), "roofing", 4, turn=math.pi / 4 - .62)
    lathe(t.at(0, y1 + 3.05, 0), [(.0, 0), (.07, .1), (.17, .25), (.07, .4), (.03, .5), (0, 1.2)], GOLD, "chrome", 10)
    roof_unit(-34.3, -13.3, 4.2, .3)


def lockers():
    """Left bags: mint tiles, a wave for a roof line, and a wall of lockers, some left open."""
    f, w = front(LOCKERS, (-35.4, -16.7))
    bank = hole("rect", 0, .3, 3.3, 2.05)
    niche(f, 0, .3, 3.3, 2.05, .6, INK)
    plate(f, bank.buffer(.1, join_style="mitre").difference(bank), .05, WHITE, "paint", .15)
    cols, rows = 7, 4
    for i in range(cols):
        for j in range(rows):
            x0, y0 = -1.62 + 3.24 * i / cols, .33 + 1.98 * j / rows
            x1, y1 = x0 + 3.24 / cols - .03, y0 + 1.98 / rows - .03
            tint = (YELLOW, CORAL, SKY, PINK, LEMON)[(i * 2 + j * 3) % 5]
            if (i, j) in ((1, 2), (4, 1), (5, 3)):              # left open in a hurry
                kit.quad(f.at(x0, y0, -.12), f.at(x0 - .1, y0, .24), f.at(x0 - .1, y1, .24), f.at(x0, y1, -.12), tint, "paint", f.way(1, 0))
                kit.quad(f.at(x0 - .01, y0, -.12), f.at(x0 - .11, y0, .24), f.at(x0 - .11, y1, .24), f.at(x0 - .01, y1, -.12), tint, "paint", f.way(-1, 0))
                kit.quad(f.at(x0, y0 + .01, -.5), f.at(x1, y0 + .01, -.5), f.at(x1, y0 + .01, -.12), f.at(x0, y0 + .01, -.12), STEEL, "paint", UP)
                if j != 3:
                    kit.ball(f.at((x0 + x1) / 2, y0 + .15, -.28), (.15, .15, .11), (RED, PURPLE)[i % 2], "canvas", 8, 5)
            else:
                kit.block(f, x0, x1, y0, y1, -.16, -.1, tint)
                kit.block(f, x1 - .09, x1 - .05, (y0 + y1) / 2 - .05, (y0 + y1) / 2 + .05, -.1, -.08, INK)
    top = Polygon([(-w / 2, 3.4), *[(x, 3.95 + .28 * math.sin(x * 2.4 + 1)) for x in np.linspace(-w / 2, w / 2, 25)], (w / 2, 3.4)])
    n, wn = front(LOCKERS, (-34.2, -19.9))
    ports = [pane(n, "round", x, 1.2, .8, .8, YELLOW, (2, 2)) for x in (-.75, .65)]
    kit.block(n, -1.2, 1.1, 2.35, 2.5, 0, .1, WHITE)
    words(n, "LEFT LUGGAGE", -.05, 2.75, .05, .28, INK, "paint")
    b, wb = front(LOCKERS, (-32.4, -19.6))
    shell(LOCKERS, 3.7, MINT, "tiles", [((-35.4, -16.7), [bank], top), ((-34.2, -19.9), ports), ((-32.4, -19.6), [])], "#d6e2d8", (.3, "#1f7a68"))
    edge = LineString([(x, 3.95 + .28 * math.sin(x * 2.4 + 1)) for x in np.linspace(-w / 2 - .06, w / 2 + .06, 25)]).buffer(.07, cap_style="flat")
    plate(f, edge, .1, WHITE, "paint", .36)
    moulding(LOCKERS.buffer(-.02), ((3.62, 3.8, .08),), WHITE)
    words(f, "LOCKERS", -.35, 2.98, .1, .5, YELLOW, back=INK, grow=.06)
    key = unary_union([Point(1.3, 3.0).buffer(.2, 5).difference(Point(1.3, 3.0).buffer(.09, 4)), box(1.45, 2.96, 1.95, 3.04), box(1.72, 2.82, 1.78, 3.0), box(1.86, 2.84, 1.92, 3.0)])
    plate(f, key, .1, GOLD, "chrome", .05)
    pipe(n, wn / 2 - .2, 3.5, WHITE)
    vent(-33.9, -17.6, 3.4)
    roof_unit(-33.4, -15.3, 3.4, 1.2)


def toys():
    """The toy shop: orange plaster, stepped gable, and the biggest rubber duck they could get."""
    f, w = front(TOYS, (-28.8, -12.3))
    orange = "#ff8a34"
    steps = unary_union([box(-w / 2, 5, w / 2, 5.5), box(-1.6, 5, 1.6, 6.05), box(-1.05, 6, 1.05, 6.6), box(-.5, 6.5, .5, 7.1)])
    holes = [door(f, -1.35, 1.05, 2.15, "#1a9e8f", CREAM, sign_="SHUT")]
    holes.append(pane(f, "rect", .75, .62, 2.35, 1.75, CREAM, (3, 1), "#74cdf0", .62, "#1a9e8f"))
    for x in (-1.3, 0, 1.3):
        holes.append(pane(f, "arch", x, 3.55, .72, 1.2, CREAM, (2, 2), None, sill=CREAM))
    holes.append(pane(f, "round", 0, 5.55, .7, .7, CREAM, (2, 2)))
    # In the window: bears on blocks, a ball, and a spinning top.
    for k, (x, y, size, tint) in enumerate(((-.05, .62, .5, "#b57a45"), (.5, .9, .42, PINK), (1.05, .62, .55, SKY), (1.6, .84, .4, "#f4e3b8"))):
        if y > .62:
            kit.block(f, x - .17, x + .17, .62, y, -.5, -.18, CONFETTI[k])
            words(f, "ABCD"[k], x, (.62 + y) / 2, -.17, .16, WHITE, "paint")
        teddy(f.at(x, y, -.36), size, tint, f.way(0, 1))
    kit.ball(f.at(.22, .74, -.2), .12, RED, sides=10, rings=7)
    awning_(f, -.55, 2.0, 3.0, .85, .3, ("#1a9e8f", CREAM))
    words(f, "QUACKERS", 0, 5.17, .07, .46, CREAM, back=INK, grow=.06)
    words(f, "TOYS", -1.35, 2.62, .06, .34, YELLOW, back=INK, grow=.05)
    r, wr = front(TOYS, (-29.5, -17.1))
    shell(TOYS, 5.15, orange, "plaster", [((-28.8, -12.3), holes, steps)], "#b7a58e", (.62, "#1a9e8f"))
    moulding(TOYS.buffer(-.02), ((3.12, 3.24, .06), (4.98, 5.12, .1)), CREAM)
    for a, b, y in ((-w / 2, -1.6, 5.5), (1.6, w / 2, 5.5), (-1.6, -1.05, 6.05), (1.05, 1.6, 6.05), (-1.05, -.5, 6.6), (.5, 1.05, 6.6), (-.5, .5, 7.1)):
        kit.block(f, a - .05, b + .05, y, y + .1, -.25, .08, CREAM, "concrete")
    for x in (-w / 2 + .12, w / 2 - .12):                       # quoins
        for k in range(9):
            wide = .2 if k % 2 else .13
            kit.block(f, x - wide / 2, x + wide / 2, .66 + .5 * k, 1.08 + .5 * k, 0, .045, CREAM)
    # The duck, sat on the roof behind the gable, looking over it.
    box_ = prop_box("rubber_duck")
    at = f.at(.1, 4.85, -2.35)
    if box_:
        place("Gate", "rubber_duck", at, math.degrees(math.atan2(*facing(f))) + 14, solid=None, scale=11)
    lathe(at - UP * .02, [(1.55, 0), (1.55, .1), (1.4, .14)], SKY, sides=20)
    vent(-30.6, -17.8, 4.85)
    roof_unit(-30.4, -16.4, 4.85, .2)
    # Its wing: the workshop where the bears are mended.
    g, wg = front(WING, (-26.0, -13.35))
    h, wh = front(WING, (-24.63, -13.07))
    ghole = [pane(g, "rect", .0, .95, 1.25, 1.2, WHITE, (2, 2), "#ffd98a", .5, ORANGE)]
    teddy(g.at(-.2, .95, -.3), .55, "#8b5a34", g.way(0, 1))
    kit.block(g, .1, .5, .95, 1.1, -.42, -.2, RED)
    kit.block(g, .24, .36, 1.1, 1.13, -.35, -.27, WHITE)
    awning_(g, -.85, .85, 2.95, .5, .22, (ORANGE, WHITE), .34)
    shell(WING, 3.35, "#ffd9a0", "boards", [((-26.0, -13.35), ghole)], "#b7a58e", (.62, "#1a9e8f"))
    moulding(WING, ((3.2, 3.34, .07), (3.34, 3.46, .14)), "#1a9e8f")
    words(g, "TEDDY HOSPITAL", .02, 3.06, .06, .17, RED, "paint")
    v, wv = front(WING, (-24.2, -13.4))
    plate(v, unary_union([box(-.1, 1.75, .1, 2.35), box(-.3, 1.95, .3, 2.15)]), .06, RED, "paint", .05)
    vent(-25.8, -13.8, 3.05, .5)


def prams():
    """Pushchair hire: a lemon-yellow shed with a barrel roof and a big wheel on its front."""
    f, w = front(PRAMS, (-32.15, -3.2))                         # to Main Street
    rounded = Polygon([(w / 2 * math.cos(t), 3.55 + 1.1 * math.sin(t)) for t in np.linspace(0, math.pi, 21)])
    bay = hole("rect", .1, 0, 2.2, 2.3)
    niche(f, .1, .02, 2.2, 2.28, 1.3, "#2b62b8", "#c8ccd0")
    plate(f, bay.buffer(.12, join_style="mitre").intersection(box(-9, 0, 9, 9)).difference(bay), .06, BLUE, "paint", .2)
    kit.block(f, -1.0, 1.2, 0, .5, -.12, -.08, CORAL, "boards")   # a half door across it, and the counter behind
    kit.block(f, -1.02, 1.22, .92, 1.0, -.3, .16, WHITE, "planks")
    kit.block(f, -1.0, 1.2, .5, .92, -.12, -.08, CORAL, "boards")
    for x in (-.6, .1, .8):                                     # hire tags on their hooks
        kit.block(f, x - .28, x + .28, 1.85, 1.89, -1.28, -1.2, WHITE)
        for k in range(3):
            plate(f, Point(x - .18 + .18 * k, 1.72).buffer(.06, 3), -1.24, CONFETTI[(k * 3 + int(x * 5)) % 8])
    lamp("Gate", f.at(.1, 2.0, -.6), "#ffe2b0", 1.0, 3.0)
    words(f, "WHEELS FOR WEE ONES", 0, 2.75, .06, .235, INK, "paint")
    wheel = Point(0, 3.72).buffer(.5, 8)
    plate(f, wheel.difference(wheel.buffer(-.1)), .14, INK, "paint", .1)
    plate(f, Point(0, 3.72).buffer(.12, 4), .16, CORAL, "paint", .12)
    for k in range(6):
        a = math.pi * k / 6
        kit.tube(f.at(-.42 * math.cos(a), 3.72 - .42 * math.sin(a), .1), f.at(.42 * math.cos(a), 3.72 + .42 * math.sin(a), .1), .016, colour=WHITE, sides=5, caps=False)
    s1, w1 = front(PRAMS, (-34.2, -2.2))
    s2, w2 = front(PRAMS, (-35.37, -1.05))
    h1 = [pane(s2, "round", 0, 1.25, .95, .95, BLUE, (2, 2))]
    q, wq = front(PRAMS, (-33.15, 2.3))                         # to the path to the clown
    h2 = [door(q, -2.5, .95, 2.1, BLUE, WHITE), pane(q, "rect", -.75, 1.1, 1.3, 1.15, BLUE, (2, 2), None, sill=WHITE), pane(q, "rect", 1.0, 1.1, 1.3, 1.15, BLUE, (2, 2), None, sill=WHITE)]
    for x in (-.75, 1.0):                                       # window boxes, in flower
        kit.block(q, x - .7, x + .7, .82, 1.0, .02, .26, CORAL)
        for k in range(9):
            kit.ball(q.at(x - .6 + .15 * k, 1.04 + .03 * (k % 2), .15), .075, (PINK, YELLOW, WHITE, "#3f9b46")[k % 4], sides=6, rings=4)
    burst(q, "HONK HONK!", 2.65, 2.0, .04, .8, (CORAL, YELLOW, INK), 9)
    lamp_arm(q, -2.5, 2.5)
    shell(PRAMS, 3.6, LEMON, "boards", [((-32.15, -3.2), [bay], rounded), ((-35.37, -1.05), h1), ((-33.15, 2.3), h2)], "#5f8fb8", (.32, BLUE))
    moulding(PRAMS.buffer(-.02), ((3.45, 3.62, .12),), BLUE)
    arc_ = LineString([(w / 2 * 1.03 * math.cos(t), 3.55 + 1.16 * math.sin(t)) for t in np.linspace(0, math.pi, 21)]).buffer(.07, cap_style="flat")
    plate(f, arc_, .12, BLUE, "paint", .34)
    pipe(q, wq / 2 - .25, 3.3, WHITE)
    vent(-32.2, .6, 3.3)
    roof_unit(-31.2, 2.0, 3.3, .8)


def sweets():
    """The Candy Shop, on the bend of Main Street: pink, iced, and topped with a swirl."""
    pink, icing = CANDY, "#fff4f7"
    g, wg = front(SWEETS, (-28.56, -5.4))                       # to the gate
    f, w = front(SWEETS, (-24.17, -5.08))                       # to the street's far half
    # Toward the gate: a double door between striped canes, and one tall window.
    hg = [door(g, -1.25, 1.5, 2.25, "#d9367c", icing, True, "SHUT"), pane(g, "arch", 1.0, .6, 1.5, 2.15, icing, (3, 1), "#8fe0d0", .6, icing)]
    for x in (-2.2, -.3):
        cane(g.at(x, 0, .16), 2.5, .1)
    lolly(g.at(1.0, .6, -.35), .36, (RED, WHITE), g.way(0, 1), .75)
    for k, (x, tint) in enumerate(((.5, YELLOW), (.75, GREEN), (1.3, ORANGE), (1.55, PURPLE))):
        jar(g.at(x, .6, -.3 - .1 * (k % 2)), tint, 1.35)
    hg += [pane(g, "round", x, 4.05, .85, .85, icing, (2, 2)) for x in (-1.7, -.35, 1.0)]
    awning_(g, .1, 1.9, 3.12, .7, .3, (icing, "#ff4f93"), .36)
    # Toward the carousel: the big window, shelf over shelf of jars.
    hf = [pane(f, "rect", .35, .62, 3.6, 1.85, icing, (4, 1), "#ffe39a", .62, icing)]
    for j, y in enumerate((.62, 1.2, 1.72)):
        if j:
            kit.block(f, -1.4, 2.1, y - .03, y, -.55, -.22, icing)
        for k in range(12):
            if (k * 5 + j * 3) % 11 == 0:
                continue
            jar(f.at(-1.27 + .29 * k, y, -.38), CONFETTI[(k * 3 + j * 2) % 8], .98 + .3 * (j == 0))
    hf += [pane(f, "round", x, 4.05, .85, .85, icing, (2, 2)) for x in (-.85, .5, 1.85)]
    awning_(f, -1.5, 2.2, 3.1, .85, .3, ("#ff4f93", icing), .41)
    words(f, "CANDY SHOP", .45, 3.62, .08, .52, "#fff6d8", back="#a01655", grow=.07)
    words(g, "SWEET!", -.35, 3.62, .08, .44, "#fff6d8", back="#a01655", grow=.06)
    shell(SWEETS, 5.7, pink, "plaster", [((-28.56, -5.4), hg), ((-24.17, -5.08), hf)], "#e9c9d6", (.55, "#a8235f"))
    for face, wide in ((g, wg), (f, w)):                        # icing, run down from the eaves
        drips = [box(-wide / 2, 5.35, wide / 2, 5.95)]
        x, k = -wide / 2 + .16, 0
        while x < wide / 2 - .1:
            long = (.2, .42, .28, .55, .24, .36)[k % 6]
            drips += [box(x - .13, 5.35 - long, x + .13, 5.4), Point(x, 5.35 - long).buffer(.13, 4)]
            x, k = x + .3, k + 1
        plate(face, unary_union(drips), .1, icing, "paint", .3)
        for k, x in enumerate(np.arange(-wide / 2 + .7, wide / 2 - .2, .72)):   # gumdrops
            if math.dist(face.at(x, 0, 0)[[0, 2]], D) > 1.5:
                lathe(face.at(x, 5.95, -.05), [(.19, 0), (.2, .08), (.15, .24), (.07, .32), (0, .34)], CONFETTI[(k * 3) % 8], sides=10)
    moulding(SWEETS.buffer(-.02), ((3.18, 3.3, .07),), icing)
    # The turret on the corner.
    c = np.array([D[0] + .06, 0, D[1] + 1.0])
    lathe(c, [(.1, 2.75), (.5, 2.95), (1.0, 3.35), (1.28, 3.6)], ("#ff4f93", icing), sides=24, twist=1.5, group=3)
    lathe(c, [(1.28, 3.6), (1.28, 3.75), (1.2, 3.75), (1.2, 6.1), (1.38, 6.2), (1.38, 6.42), (1.2, 6.45)], icing, sides=24)
    for k in range(9):
        a = -math.pi / 2 + (k - 4) * .52
        o = np.array([math.cos(a), 0, math.sin(a)])
        t = Frame(c[0] + o[0] * 1.17, c[2] + o[2] * 1.17, math.atan2(-o[0], o[2]))
        if k % 2 == 0:
            shape = hole("arch", 0, 4.1, .46, 1.5)
            plate(t, shape.buffer(.07), .06, "#ff4f93", "paint", .1)
            plate(t, shape, .07, "#cfe6f2", "window")
        else:
            plate(t, scale(star(4, .06, .17, 0, 0, 4.85), 1, 1.6), .06, YELLOW, "glow", .04)
    for k in range(16):
        a = math.tau * k / 16
        bulbs([c + (1.4 * math.cos(a), 6.31, 1.4 * math.sin(a))], .06)
    y = 6.4
    for k, r in enumerate((1.3, 1.08, .84, .58, .3)):           # a swirl of ice cream, each turn leaning on the last
        a = k * 2.2
        lathe(c + (.07 * math.cos(a), y, .07 * math.sin(a)), [(r * .8, 0), (r, .13), (r * 1.02, .27), (r * .92, .42), (r * .7, .52), (0, .55)], (icing, icing, "#ffb3d2"), sides=24, twist=2, group=2)
        y += .45
    kit.ball(c + UP * (y + .22), .27, RED, sides=14, rings=9)
    kit.tube(c + UP * (y + .42), c + (.18, y + .85, .1), .025, colour="#3f7d3a", sides=6)
    for x, r, tints, stick, tilt in ((-1.95, .55, (RED, WHITE), 1.35, .16), (-.75, .7, (YELLOW, ORANGE, WHITE), 1.7, -.06), (.55, .5, (TEAL, WHITE), 1.2, -.2)):
        lolly(f.at(x + .9, 5.6, -.7), r, tints, f.way(0, 1), stick, tilt)
    roof_unit(-26.6, 1.0, 5.4, .4)
    roof_unit(-28.4, 1.6, 5.4, 1.1)
    vent(-25.0, -.8, 5.4)


def cane(at, high, r):
    """A striped cane, crooked at its top."""
    lathe(at, [(r, y) for y in np.linspace(0, high, 14)], (RED, WHITE), sides=12, twist=1.0, group=3)
    lathe(at, [(r * 1.5, 0), (r * 1.5, .1), (r, .12)], GOLD, sides=12)
    kit.ball(np.asarray(at) + UP * (high + r * .7), r * 1.35, GOLD, sides=10, rings=7)


def hat(at, kind, colour, size=1.0, band=None, axis=UP):
    p = {"top": [(.3, 0), (.3, .03), (.18, .035), (.165, .2), (.2, .36), (0, .37)],
         "bowler": [(.24, 0), (.25, .04), (.17, .03), (.17, .1), (.13, .19), (0, .22)],
         "party": [(.15, 0), (.1, .15), (.05, .3), (0, .42)],
         "sun": [(.36, 0), (.35, .02), (.15, .04), (.14, .1), (.1, .15), (0, .16)]}[kind]
    colours = (colour, WHITE) if kind == "party" else colour
    lathe(at, [(r * size, y * size) for r, y in p], colours, sides=16 if size > 2 else 12, twist=1, group=2, axis=axis)
    if band:
        y0, y1, r = {"top": (.04, .12, .185), "bowler": (.035, .07, .178), "sun": (.045, .075, .153)}[kind]
        lathe(at, [(r * size, y0 * size), (r * size * .97, y1 * size)], band, sides=16 if size > 2 else 12, axis=axis)


def hats():
    """The hat shop: bottle green and gold, with a topper on its roof."""
    f, w = front(HATS, (-19.8, -1.52))
    green, gold = EMERALD, "#f2c14b"
    holes = [door(f, 2.05, 1.05, 2.2, "#8e1f3d", gold, sign_="SHUT")]
    holes += [pane(f, "arch", x, .7, 1.45, 1.95, gold, (2, 1), "#f7a8c8", .62, gold) for x in (-2.0, -.1)]
    for x, kind, tint, band, up in ((-2.35, "top", "#5a3fc0", YELLOW, .75), (-1.72, "sun", YELLOW, RED, .5), (-.42, "party", RED, None, .55), (.2, "bowler", TEAL, INK, .8), (-2.0, "party", BLUE, None, .2), (-.1, "sun", PINK, WHITE, .25)):
        kit.tube(f.at(x, .7, -.36), f.at(x, .7 + up, -.36), .02, colour=gold, material="chrome", sides=6)
        kit.ball(f.at(x, .7 + up, -.36), (.1, .12, .1), "#f1dcc0", sides=8, rings=6)
        hat(f.at(x, .74 + up, -.36), kind, tint, 1.0, band)
    for x in (-2.0, -.1, 2.05):                                 # three little hoods, not one long awning
        n = 6
        for k in range(n):
            a0, a1 = math.pi * k / n, math.pi * (k + 1) / n
            r = .88 if x < 2 else .68
            q = [f.at(x - r * math.cos(a0), 2.72 + .0, 0 + .62 * math.sin(a0)), f.at(x - r * math.cos(a1), 2.72, .62 * math.sin(a1)), f.at(x, 3.2, 0)]
            m = f.way(-math.cos((a0 + a1) / 2), math.sin((a0 + a1) / 2)) + UP * .9
            kit.faces(q, [m] * 3, (gold, "#8e1f3d")[k % 2], "canvas")
            kit.faces([v - UP * .015 for v in q], [-m] * 3, shade((gold, "#8e1f3d")[k % 2], .8), "canvas")
    crown = Polygon([(-w / 2, 4.7), (-w / 2, 5.05), *[(x, 5.05 + .75 * math.exp(-(x / 1.15) ** 2)) for x in np.linspace(-w / 2, w / 2, 25)], (w / 2, 5.05), (w / 2, 4.7)])
    e, we = front(HATS, (-17.66, 2.33))                         # to the alley: a face for the hat you like best
    shell(HATS, 4.8, green, "boards", [((-19.8, -1.52), holes, crown)], "#6f8a80", (.6, "#0c4f3a", "tiles"))
    moulding(HATS.buffer(-.02), ((3.3, 3.42, .07), (4.62, 4.78, .12)), gold)
    line = LineString([(x, 5.05 + .75 * math.exp(-(x / 1.15) ** 2)) for x in np.linspace(-w / 2 - .06, w / 2 + .06, 25)]).buffer(.07, cap_style="flat")
    plate(f, line, .1, gold, "paint", .34)
    words(f, "MAD ABOUT HATS", 0, 4.02, .08, .5, "#fff6d8", back=INK, grow=.06)
    plate(f, Point(0, 5.15).buffer(.3, 6), .06, gold, "paint", .06)
    hat(f.at(0, 5.02, .1), "top", "#8e1f3d", .55, WHITE)
    for x in (-w / 2 + .13, 1.05, w / 2 - .13):                 # pilasters
        kit.block(f, x - .13, x + .13, .6, 3.3, 0, .08, gold)
        kit.block(f, x - .17, x + .17, 3.1, 3.3, 0, .13, gold)
        kit.block(f, x - .17, x + .17, 0, .62, 0, .13, "#0c4f3a", "tiles")
    # The alley side.
    plate(e, Point(-.1, 1.95).buffer(.95, 9), .02, "#ffd9b0", "paint", .02)
    for s in (-1, 1):
        plate(e, scale(Point(-.1 + .36 * s, 2.15).buffer(.13, 5), 1, 1.5), .03, INK)
        plate(e, Point(-.06 + .36 * s, 2.22).buffer(.045, 3), .04, WHITE)
        plate(e, Polygon([(-.1, 1.72), *[(-.1 + s * u, 1.72 + .17 * math.sin(u * 5.5) - .05 * u) for u in np.linspace(.02, .75, 9)], (-.1 + s * .7, 1.62), (-.1 + s * .3, 1.5)]).buffer(0), .035, "#5b3420")
    plate(e, Point(-.1, 1.9).buffer(.14, 5), .045, RED)
    plate(e, unary_union([box(-1.1, 2.72, .9, 2.86), box(-.65, 2.86, .45, 3.75)]), .045, "#5a3fc0")
    plate(e, box(-.65, 2.88, .45, 3.08), .05, YELLOW)
    words(e, "HATS SUIT YOU, SIR!", -.1, .8, .03, .2, gold, "paint")
    pipe(e, 1.6, 4.5, gold)
    # On the roof, the topper, tipped over one eye.
    tip = f.at(-.3, 4.6, -2.0)
    axis = UP + f.way(.16, .2)
    hat(tip, "top", INK, 4.4, "#e4312f", axis)
    kit.tube(tip, tip + UP * .5, .3, colour=STEEL, sides=8)
    lathe(tip + axis / np.linalg.norm(axis) * .38 + f.way(.0, .85), [(.0, 0), (.16, .03), (.18, .12), (0, .16)], YELLOW, sides=10, axis=f.way(0, 1))
    roof_unit(-19.6, 2.3, 4.5, .6)
    vent(-22.6, 1.8, 4.5)


def ring_cake(at, big, small, axis, dough, ice, sprinkles=0, sides=20):
    """A doughnut about `axis`, iced on that side."""
    at, axis = np.asarray(at, float), np.asarray(axis, float) / np.linalg.norm(axis)
    way = [(big + small * math.cos(t), small * math.sin(t)) for t in np.linspace(-math.pi, math.pi, 13)]
    lathe(at, way, dough, sides=sides, axis=axis)
    lathe(at, [(big + small * 1.06 * math.cos(t), small * 1.06 * math.sin(t)) for t in np.linspace(.22, math.pi - .22, 8)], ice, sides=sides, axis=axis)
    u = np.cross(axis, UP if abs(axis[1]) < .9 else np.array([1.0, 0, 0]))
    u /= np.linalg.norm(u)
    v = np.cross(u, axis)
    for k in range(sprinkles):
        a, t = k * 2.399, .5 + 2.1 * ((k * .618) % 1)
        d = math.cos(a) * u + math.sin(a) * v
        p = at + d * (big + small * 1.07 * math.cos(t)) + axis * small * 1.07 * math.sin(t)
        q = (np.cross(d, axis) * math.cos(k) + d * math.sin(k)) * small * .16
        kit.tube(p - q, p + q, small * .05, colour=(WHITE, YELLOW, SKY, GREEN, RED)[k % 5], sides=5)


def donuts():
    """Dizzy Donuts, a kiosk by the court, under a doughnut as tall as a man."""
    f, w = front(DONUTS, (-12.2, 2.1))
    sky, brown = SKY, "#6b3a22"
    hatch = hole("rect", .95, 1.05, 2.0, 1.2)
    niche(f, .95, 1.05, 2.0, 1.2, .9, "#fff0c9", "#e9d3a3")
    plate(f, hatch.buffer(.1, join_style="mitre").difference(hatch), .05, PINK, "paint", .2)
    kit.block(f, -.15, 2.05, .97, 1.05, -.5, .28, WHITE)
    for j, y in enumerate((1.05, 1.5)):
        if j:
            kit.block(f, .0, 1.9, 1.47, 1.5, -.85, -.5, WHITE)
        for k in range(6):
            if (k, j) != (2, 0):
                at = f.at(.15 + .31 * k, y + .05, (-.2, -.68)[j])
                ring_cake(at, .085, .045, UP + f.way(0, .25 * j), "#d99a55", (PINK, brown, WHITE, YELLOW)[(k + j) % 4], sides=10)
    drip = [box(-w / 2, 3.35, w / 2, 3.95)]
    for k, x in enumerate(np.arange(-w / 2 + .2, w / 2, .37)):
        long = (.15, .38, .22, .3)[k % 4]
        drip += [box(x - .15, 3.35 - long, x + .15, 3.4), Point(x, 3.35 - long).buffer(.15, 4)]
    e, we = front(DONUTS, (-9.75, 3.9))
    he = [pane(e, "round", 0, 1.1, 1.1, 1.1, PINK, (1, 1), "#fff0c9", .5)]
    ring_cake(e.at(0, 1.64, -.32), .3, .14, e.way(0, 1), "#d99a55", PINK, 14)
    a, wa = front(DONUTS, (-14.56, 3.0))
    burst(a, "HOLE LOTTA", .2, 2.0, .03, .85, (PINK, YELLOW, INK), 7)
    shell(DONUTS, 3.9, sky, "tiles", [((-12.2, 2.1), [hatch]), ((-9.75, 3.9), he)], "#c98fa4", (.5, PINK))
    plate(f, unary_union(drip), .1, brown, "paint", .25)
    moulding(DONUTS.buffer(-.02), ((3.8, 4.0, .14),), brown)
    for k in range(26):                                         # hundreds and thousands
        x, y = -w / 2 + .15 + (w - .3) * ((k * .618) % 1), 3.42 + .34 * ((k * .377) % 1)
        plate(f, translate(rotate(box(-.055, -.017, .055, .017), k * 47, origin=(0, 0)), x, y), .115, (WHITE, YELLOW, PINK, TEAL)[k % 4])
    words(f, "DIZZY DONUTS", -.0, 2.72, .06, .36, "#fff6d8", back=INK, grow=.05)
    top = f.at(.35, 5.28, -1.05)
    ring_cake(top, .95, .43, f.way(.28, 1), "#d99a55", "#ff6fa8", 46, 28)
    for x in (-.45, .45):
        kit.tube(f.at(.35 + x * 1.1, 3.6, -1.05), f.at(.35 + x, 4.5, -1.05), .06, colour=STEEL, sides=6)
    roof_unit(-13.6, 3.6, 3.6, .1)


# --- Main Street --------------------------------------------------------------------------------------------------
def main_street():
    """What hangs over the street, and what stands along it."""
    # The arch into the street, from Tickets to the pushchairs.
    a, b = np.array([-34.55, -8.42]), np.array([-33.72, -2.72])
    d = (b - a) / math.dist(a, b)
    f = Frame(*((a + b) / 2), math.atan2(d[1], d[0]))           # +z looks back at the gate
    if np.dot(facing(f), (-1, 0)) < 0:
        f = Frame(*((a + b) / 2), math.atan2(-d[1], -d[0]))
    half = math.dist(a, b) / 2
    for x, tint in ((-half, TEAL), (half, PINK)):
        at = f.at(x, 0, 0)
        lathe(at, [(.2, 0), (.2, .35), (.12, .45)], INK, sides=12)
        lathe(at, [(.1, y) for y in np.linspace(.45, 4.45, 14)], (tint, WHITE), sides=12, twist=1, group=3)
        kit.ball(at + UP * 4.62, .22, YELLOW, sides=12, rings=8)
        kit.solid(Point(at[0], at[2]).buffer(.13, 2), 0, 4.4, "metal")
    lift = lambda x: 4.0 + .85 * (1 - (x / half) ** 2)  # noqa: E731
    xs = np.linspace(-half, half, 23)
    band = Polygon([(x, lift(x)) for x in xs] + [(x, lift(x) + .82) for x in xs[::-1]])
    back = Frame(*f.origin[[0, 2]], g_yaw(f) + math.pi)
    plate(f, band.buffer(.07), .09, YELLOW, "paint", .18)
    for face, text in ((f, "MAIN STREET"), (back, "THIS WAY OUT")):
        plate(face, band, .1, "#3a2a8c")
        s = lettering(text, .5, FONT)
        x0, _, x1, _ = s.bounds
        long = x1 - x0
        for k in range(len(text)):                              # the letters follow the curve
            if text[k] == " ":
                continue
            before, upto = lettering(text[:k] + "I", .5, FONT).bounds, lettering(text[:k + 1], .5, FONT).bounds
            one = lettering(text[k], .5, FONT)
            wide = one.bounds[2] - one.bounds[0]
            x = (-long / 2 + (upto[2] - upto[0]) - wide / 2) * 1.12
            slope = -1.7 * x / half ** 2
            plate(face, translate(rotate(one, math.degrees(math.atan(slope)), origin=(0, 0)), x, lift(x) + .41), .125, "#fff6d8", "glow")
        bulbs([face.at(x, lift(x) + dy, .13) for x in np.linspace(-half + .2, half - .2, 17) for dy in (.09, .73)], .045)
    # Umbrellas over the last stretch, before the carousel.
    k = 0
    for (ax, az), (bx, bz) in (((-22.4, -4.0), (-17.9, -8.0)), ((-20.7, -2.6), (-16.4, -6.6)), ((-18.9, -1.1), (-14.6, -5.3))):
        u, v = np.array([ax, 4.75, az]), np.array([bx, 4.75, bz])
        n = 4
        sag = lambda t: u + (v - u) * t - UP * 1.1 * t * (1 - t)  # noqa: E731
        for j in range(12):
            kit.tube(sag(j / 12), sag((j + 1) / 12), .012, colour=INK, sides=4, caps=False)
        for j in range(n):
            umbrella(sag((j + .5) / n) - UP * .02, CONFETTI[(k * 3 + 1) % 8], .28 * math.sin(k * 2.1), k * 1.3)
            k += 1
    bunting([((-31.4, -10.2), (-29.4, -5.2)), ((-26.0, -13.2), (-25.6, -6.4))])

    # Along the walls.
    e, _ = front(TICKETS, (-32.5, -10.05))
    stand("Gate", "park_lamp", e, 2.55, 0, .35, solid=None)
    t, _ = front(TOYS, (-28.8, -12.3))
    stand("Gate", "park_bin_blue", t, 2.0, 0, .42)
    g, _ = front(WING, (-26.0, -13.35))
    stand("Gate", "photo_board", front(WING, (-24.63, -13.07))[0], .0, 0, .32, solid="wood")
    h, _ = front(HATS, (-19.8, -1.52))
    stand("Gate", "park_bench", h, -1.05, 0, .42, solid="wood")
    stand("Gate", "flower_tub", h, 2.95, 0, .5, turn=20, scale=.8)
    s, _ = front(SWEETS, (-24.17, -5.08))
    stand("Gate", "chalkboard_stand", s, 2.45, 0, .5, turn=-18)
    stand("Gate", "park_bin_red", s, -1.75, 0, .36)
    m, _ = front(SWEETS, (-28.56, -5.4))
    stand("Gate", "flower_tub", m, 2.15, 0, .55, scale=.8)
    k, _ = front(DONUTS, (-12.2, 2.1))
    stand("Gate", "popcorn_cart", k, -1.15, 0, .66, solid=None)
    c = Frame(*k.at(-1.15, 0, .66)[[0, 2]], g_yaw(k))
    kit.solid(c.area(-.95, .95, -.45, .45), 0, 1.1, "metal")
    kit.solid(c.area(-.6, .6, -.38, .38), 1.1, 2.0, "glass")
    stand("Gate", "food_litter", k, .55, 0, .75, turn=40, solid=None)
    p, _ = front(PRAMS, (-32.15, -3.2))
    stand("Gate", "pushchair", p, 1.5, 0, .55, turn=70, solid=None)
    w, _ = front(PRAMS, (-34.2, -2.2))
    stand("Gate", "pushchair", w, -.1, 0, .5, turn=25, solid=None)
    lk, _ = front(LOCKERS, (-34.2, -19.9))
    stand("Gate", "drinks_vending", lk, -.05, 0, .46, solid="metal")
    q, _ = front(PRAMS, (-33.15, 2.3))
    stand("Gate", "park_bench", q, .15, 0, .42, solid="wood")
    # A balloon seller's bunch, caught on the signpost by the plaza.
    post = (-39.6, 0, -14.9)
    place("Gate", "direction_sign", post, 60, solid=None)
    kit.solid(Point(post[0], post[2]).buffer(.09, 2), 0, 2.7, "metal")
    place("Gate", "balloon_bunch", (post[0] + .12, 1.9, post[2] + .1), 20, solid=None)
    place("Gate", "teddy_pink", (-39.9, 0, -3.4), 130, solid=None)   # dropped on the way out
    place("Gate", "food_tray", h.at(-.6, .46, .42), 15, solid=None)


def umbrella(at, colour, tilt, turn):
    at = np.asarray(at, float)
    axis = UP + np.array([math.cos(turn), 0, math.sin(turn)]) * tilt
    lathe(at - UP * .34, [(.62, 0), (.5, .16), (.28, .29), (0, .34)], (colour, shade(colour, 1.18)), "canvas", 8, axis=axis)
    lathe(at - UP * .355, [(0, .34), (.28, .29), (.5, .16), (.62, 0)], shade(colour, .85), "canvas", 8, axis=axis)
    n = axis / np.linalg.norm(axis)
    kit.tube(at, at - n * .95, .012, colour=STEEL, sides=5, caps=False)
    kit.tube(at - n * .95, at - n * .95 + (.08, .04, 0), .018, colour=INK, sides=5)


# --- Bumper cars --------------------------------------------------------------------------------------------------
EAVES, RIDGE = 4.0, 4.95


def bumper_cars():
    hx, hz = plan.bumpers.half
    f, teal = bumpers, "#0fa89d"
    openings = {"n": [(-3, 8, 0, 3.1)], "s": [(2.5, 7, 0, 3.1)], "w": [(1, 3.5, 0, 2.9)], "e": []}
    for s, o in openings.items():
        wall(f, s, (hx, hz), 0, EAVES if s in "ns" else EAVES + .42, teal, o, band=YELLOW, material="sheet" if s in "ew" else "boards")
    # The roof: a folded one, red and white by turns, with light let in under each fold.
    reach, deep, folds = hx + .85, hz + .95, 6
    step = 2 * reach / folds
    for k in range(folds):
        x0 = -reach + step * k
        xm, x1 = x0 + step / 2, x0 + step
        for a, ya, b, yb, tint in ((x0, EAVES, xm, RIDGE, RED), (xm, RIDGE, x1, EAVES, "#fff3e2")):
            q = [f.at(a, ya + .16, -deep), f.at(b, yb + .16, -deep), f.at(b, yb + .16, deep), f.at(a, ya + .16, deep)]
            kit.quad(*q, tint, "roofing", UP)
            kit.quad(*[v - UP * .16 for v in q], ("#3a2a8c", "#5b3fc4")[tint != RED], "paint", -UP)
            for z, s in ((-deep, -1), (deep, 1)):               # its zigzag edge, and the bulbs along it
                kit.quad(f.at(a, ya - .1, z), f.at(b, yb - .1, z), f.at(b, yb + .2, z), f.at(a, ya + .2, z), YELLOW, "paint", f.way(0, s))
                kit.quad(f.at(a, ya - .1, z - .06 * s), f.at(b, yb - .1, z - .06 * s), f.at(b, yb + .2, z - .06 * s), f.at(a, ya + .2, z - .06 * s), YELLOW, "paint", f.way(0, -s))
                bulbs([p + UP * .05 + f.way(0, s * .05) for p in along(f.at(a, ya, z), f.at(b, yb, z), .36)[:-1]], .06)
        for z, s in ((-hz, -1), (hz, 1)):                       # coloured glass in the gables
            tri = [f.at(max(x0, -hx), EAVES, z - .2 * s), f.at(min(x1, hx), EAVES, z - .2 * s), f.at(xm, RIDGE, z - .2 * s)]
            for way in (s, -s):
                kit.faces(tri, [f.way(0, way)] * 3, (PINK, SKY, YELLOW)[k % 3], "glass")
    for x in (-reach, reach):
        kit.block(f, x - .07, x + .07, EAVES - .08, EAVES + .2, -deep, deep, YELLOW)
    kit.solid(f.area(-reach, reach, -deep, deep), EAVES + .3, RIDGE + .16, "metal")
    # Under it: the live mesh the poles draw from, and lights along the folds.
    for u in np.arange(-hx + .4, hx - .3, .62):
        kit.quad(f.at(u - .012, 3.55, -hz + .4), f.at(u + .012, 3.55, -hz + .4), f.at(u + .012, 3.55, hz - .4), f.at(u - .012, 3.55, hz - .4), "#c8cdd2", "paint", -UP)
    for v in np.arange(-hz + .4, hz - .3, .62):
        kit.quad(f.at(-hx + .4, 3.552, v - .012), f.at(hx - .4, 3.552, v - .012), f.at(hx - .4, 3.552, v + .012), f.at(-hx + .4, 3.552, v + .012), "#c8cdd2", "paint", -UP)
    for k in range(1, folds):
        x = -reach + step * k
        kit.block(f, x - .05, x + .05, EAVES - .13, EAVES - .04, -hz + .5, hz - .5, ("#ff5fa8", "#40e0ff", "#ffe14d", "#7dff8a", "#ff9a3d")[k - 1], "glow")
    for x, z, tint in ((-5, -2.5, "#ff8fc4"), (0.5, 2.0, "#ffe9b0"), (5.4, -2, "#7fdcff")):
        lamp("Bumpers", f.at(x, 3.3, z), tint, 2.2, 8.5)
    # The floor: steel plates, worn to a shine, bolted edge to edge.
    kit.flat(f.area(-hx + .4, hx - .4, -hz + .4, hz - .4), .012, "#2a2f38", "tiles")
    sizes = (1.94, 2.42)
    for i, x in enumerate(np.arange(-hx + .42, hx - .5, sizes[0])):
        for j, z in enumerate(np.arange(-hz + .42, hz - .5, sizes[1])):
            tint = ("#4a525e", "#525b68", "#454c58")[(i * 2 + j) % 3]
            kit.flat(f.area(x + .015, min(x + sizes[0], hx - .4) - .015, z + .015, min(z + sizes[1], hz - .4) - .015), .018, tint, "paint")
    for x, z, a, long in ((-3.6, -1.5, .5, 1.6), (1.4, -1.0, 2.2, 1.9), (3.9, 1.9, -.4, 1.4), (-1.2, 4.2, 1.2, 1.2), (6.1, -.6, .9, 1.1)):   # rubber, where they spun
        for off in (0, .5):
            arc_ = LineString([(x + (long + off) * math.cos(a + t), z + (long + off) * math.sin(a + t)) for t in np.linspace(0, 1.3, 9)]).buffer(.05, cap_style="flat")
            kit.flat(Polygon([tuple(f.at(u, 0, v)[[0, 2]]) for u, v in arc_.exterior.coords]), .022, "#23262c", "paint")
    # The kerb: tyres under pads, along every wall, and cut across one corner for the operator.
    runs = [((-7, -hz + .4), (-hx + .4, -hz + .4)), ((hx - .4, -hz + .4), (1, -hz + .4)), ((hx - .4, hz - .4), (hx - .4, -hz + .4)), ((6, hz - .4), (hx - .4, hz - .4)),
            ((-4.7, hz - .4), (-1, hz - .4)), ((-hx + .4, 3.1), (-4.7, hz - .4)), ((-hx + .4, -hz + .4), (-hx + .4, -.75))]
    for a, b in runs:
        a, b = np.array(a), np.array(b)
        d = (b - a) / math.dist(a, b)
        n = np.array([-d[1], d[0]])
        if np.dot(n, -(a + b) / 2) < 0:
            n = -n
        o = a + (b - a) / 2
        run = Frame(*f.at(o[0], 0, o[1])[[0, 2]], g_yaw(f) + math.atan2(-n[0], n[1]))
        long = math.dist(a, b)
        count = max(1, round(long / .95))
        kit.block(run, -long / 2, long / 2, 0, .12, -.02, .2, INK, "paint")
        for k in range(count):
            u0, u1 = -long / 2 + long * k / count + .02, -long / 2 + long * (k + 1) / count - .02
            pad = Polygon([(.0, .1), (.24, .1), (.3, .18), (.3, .34), (.24, .42), (.0, .42)])
            tint = (RED, "#fff3e2")[k % 2]
            pts = list(pad.exterior.coords)
            for (z0, y0), (z1, y1) in zip(pts, pts[1:]):
                kit.quad(run.at(u0, y0, z0), run.at(u1, y0, z0), run.at(u1, y1, z1), run.at(u0, y1, z1), tint, "paint", run.way(0, (z0 + z1) / 2 - .12) + UP * ((y0 + y1) / 2 - .26))
            for u, s in ((u0, -1), (u1, 1)):
                kit.quad(run.at(u, .1, 0), run.at(u, .1, .27), run.at(u, .42, .27), run.at(u, .42, 0), tint, "paint", run.way(s, 0))
        kit.hull([run.at(u, y, z) for u in (-long / 2, long / 2) for y, z in ((0, 0), (.42, 0), (0, .3), (.3, .3), (.42, .22))], "metal")
    # The operator's corner: a step up, and the booth on it, its door left open.
    corner = [(-hx + .4, 3.1), (-4.7, hz - .4), (-hx + .4, hz - .4)]
    dais = Polygon([tuple(f.at(x, 0, z)[[0, 2]]) for x, z in corner])
    kit.extrude(dais, 0, .3, INK, "paint", ("#ffcf3a", "tiles"), "wood")
    booth(f)
    walls_inside(f, hx, hz)
    signs_out(f, hx, hz)
    # The cars, where they stopped; the pink one is still nose-first in the kerb.
    for k, (x, z) in enumerate(((-5.5, -3.4), (-1.5, 1.8), (3.2, -3.6), (5.6, 4.4), (-5.4, 3.8))):
        yaw = (.4, -.7, 2.6, .2, 2.42)[k]
        dodgem(f, x - (.12 if k == 4 else 0), z, yaw, ("red", "yellow", "blue", "green", "pink")[k])
    kit.quad(f.at(-3 - 4, .016, -hz - .15), f.at(1, .016, -hz - .15), f.at(1, .016, -hz + .4), f.at(-7, .016, -hz + .4), YELLOW, "paint", UP)
    # The queue, along the lake side: one lane, its gate left open.
    n = Frame(*f.at(0, 0, -hz)[[0, 2]], g_yaw(f) + math.pi)     # x west along the wall, z to the lake
    for x in (-2.4, -4.4):
        stand("Bumpers", "queue_rail", n, x, 0, 1.15, solid=None)
        kit.solid(n.area(x - 1, x + 1, 1.12, 1.18), 0, 1.0, "body")
    stand("Bumpers", "queue_post", n, -5.6, 0, 1.15, solid=None)
    lathe(f.at(-hx + .2, 0, -hz - .5), [(0, 0)] * 2, WHITE)


def dodgem(f, x, z, yaw, name):
    """A bumper car, its pole up to the mesh, solid to its own shape."""
    prop, a = f"bumper_car_{name}", g_yaw(f) + yaw
    c = Frame(*f.at(x, 0, z)[[0, 2]], a)
    points = prop_points(prop)
    if points is None:
        bumper_car(f, x, z, yaw, {"red": RED, "yellow": YELLOW, "blue": BLUE, "green": GREEN, "pink": PINK}[name], .02, solid=False)
        points = np.array([(u, y, w) for u, y, w in [(s * 1.05, h, t * .4) for s in (-1, 1) for t in (-1, 1) for h in (.1, .34)] + [(s * .7, h, t * .7) for s in (-1, 1) for t in (-1, 1) for h in (.1, .34)]
                           + [(s * .85, .6, t * .45) for s in (-1, 1) for t in (-1, 1)] + [(-.8, 1.05, -.35), (-.8, 1.05, .35), (-.62, 1.05, .35), (-.62, 1.05, -.35), (.55, .84, .3), (.55, .84, -.3)]])
    else:
        long_z = np.ptp(points[:, 2]) > np.ptp(points[:, 0])     # the prop's nose is toward +z; the frame's is +x
        if long_z:
            points = np.column_stack([points[:, 2], points[:, 1], -points[:, 0]])
        place("Bumpers", prop, c.at(0, .02, 0), (90 if long_z else 0) - math.degrees(a), solid=None)
    long = points[:, 0]
    for part in (points[points[:, 1] < .62], points[long < np.quantile(long, .5)], points[(long > 0) & (points[:, 1] < .9)]):
        kit.hull([c.at(*p) for p in extreme(part)], "metal")
    kit.tube(c.at(-.78, .8, 0), c.at(-.86, 3.5, 0), .025, colour="#c9ced2", material="chrome", sides=8, caps=False)
    kit.tube(c.at(-.86, 3.5, 0), c.at(-.7, 3.56, 0), .02, colour=GOLD, sides=6)
    kit.block(Frame(*c.at(-.86, 0, 0)[[0, 2]], a), -.14, .14, 3.5, 3.53, -.03, .03, GOLD, "chrome")


def extreme(points):
    """The points furthest out in 34 directions: a hull that is close to all of them."""
    ways = [(math.cos(a) * math.cos(b), math.sin(b), math.sin(a) * math.cos(b)) for b in (-.5, .0, .55, 1.0) for a in np.arange(0, math.tau, math.tau / 8)] + [(0, 1, 0), (0, -1, 0)]
    return points[sorted({int(np.argmax(points @ np.array(w))) for w in ways})]


def prop_points(name):
    """Every vertex of a library prop, or None while nobody has built it yet."""
    if prop_box(name) is None:
        return None
    path = REPO / "godot" / prop_library.res_path(name).removeprefix("res://")
    data = json.loads(path.read_text())
    blob = [(path.parent / b["uri"]).read_bytes() for b in data["buffers"]]
    out = []
    for a in (data["accessors"][p["attributes"]["POSITION"]] for m in data["meshes"] for p in m["primitives"]):
        view = data["bufferViews"][a["bufferView"]]
        at, stride = view.get("byteOffset", 0) + a.get("byteOffset", 0), view.get("byteStride", 12)
        raw = np.frombuffer(blob[view["buffer"]], np.uint8, count=stride * (a["count"] - 1) + 12, offset=at)
        out.append(np.stack([raw[i * stride:i * stride + 12] for i in range(a["count"])]).copy().view("<f4").reshape(-1, 3))
    return np.concatenate(out).astype(float)


def booth(f):
    """The control booth: half glass, a desk of buttons, and the operator's mug."""
    o = f.at(-7.25, .3, 5.25)
    b = Frame(o[0], o[2], g_yaw(f), .3)
    w, d = .8, .8
    kit.block(b, -w, w, 0, 1.0, -d, -d + .06, PINK, "boards")
    kit.block(b, w - .06, w, 0, 1.0, -d, .15, PINK, "boards")
    for x, z in ((-w, -d), (w - .08, -d), (w - .08, d - .08)):
        kit.block(b, x, x + .08, 0, 2.35, z, z + .08, WHITE)
    kit.block(b, w - .08, w, 2.0, 2.35, -d, d, WHITE)
    kit.block(b, -w, w, 2.0, 2.35, -d, -d + .08, WHITE)
    for z, s in ((-d + .03, -1), (-d + .03, 1)):
        kit.quad(b.at(-w, 1, z), b.at(w, 1, z), b.at(w, 2, z), b.at(-w, 2, z), "#dff1fb", "glass", b.way(0, s))
    for s in (-1, 1):
        kit.quad(b.at(w - .03, 1, -d), b.at(w - .03, 1, .15), b.at(w - .03, 2, .15), b.at(w - .03, 2, -d), "#dff1fb", "glass", b.way(s, 0))
    kit.block(b, -w - .1, w + .15, 2.35, 2.45, -d - .15, d, YELLOW)
    lathe(b.at(0, 2.45, 0), [(.16, 0), (.16, .16), (.1, .24), (0, .27)], ORANGE, "glow", 10)
    words(b_front(b, d), "CONTROL", 0, 2.17, .02, .2, INK, "paint")
    kit.block(b, -w + .02, w - .08, .88, .94, -d + .06, -.3, "#454c58")          # the desk
    for k in range(7):
        kit.tube(b.at(-.6 + .17 * k, .94, -.5), b.at(-.6 + .17 * k, .975, -.5), .04, colour=(RED, GREEN, YELLOW, RED, BLUE, GREEN, YELLOW)[k], material="glow", sides=8)
    kit.tube(b.at(.55, .94, -.42), b.at(.55, 1.04, -.42), .042, colour=SKY, sides=10)
    kit.tube(b.at(-.2, .94, -.62), b.at(-.17, 1.25, -.52), .012, colour=INK, sides=5)
    kit.ball(b.at(-.17, 1.28, -.51), .035, INK, sides=6, rings=4)
    kit.solid(b.area(-w, w, -d, -d + .08), .3, 1.3, "wood")
    kit.solid(b.area(w - .08, w, -d, .15), .3, 1.3, "wood")
    kit.solid(b.area(-w, w, -d, -d + .08), 1.3, 2.75, "glass")
    kit.solid(b.area(w - .08, w, -d, .15), 1.3, 2.75, "glass")
    stand("Bumpers", "round_stool", b, -.1, 0, .1)


def b_front(b, d):
    p = b.at(0, 0, -d)
    return Frame(p[0], p[2], g_yaw(b) + math.pi, b.origin[1])


def walls_inside(f, hx, hz):
    """Mirrors in lit frames, bangs, and the rules."""
    def side(x, z, nx, nz):
        o = f.at(x, 0, z)
        n = f.way(nx, nz)
        return Frame(o[0], o[2], math.atan2(-n[0], n[2]))

    def mirror(s, x, w, tint):
        glass = box(x - w / 2, .75, x + w / 2, 2.85).buffer(-.12).buffer(.12, 3)
        plate(s, glass.buffer(.12, 3), .03, WHITE, "paint", .04)
        plate(s, glass, .035, "#b9cbd8", "chrome")
        tube = glass.buffer(.06, 3)
        plate(s, tube.difference(tube.buffer(-.045)), .05, tint, "glow", .02)

    e = side(hx - .4, 0, -1, 0)                                  # x runs along the wall, the viewer's right
    for x, w, tint in ((-5.1, 1.5, "#40e0ff"), (-3.2, 1.5, "#ff5fa8"), (3.1, 1.5, "#ffe14d"), (5.0, 1.5, "#40e0ff")):
        mirror(e, x, w, tint)
    burst(e, "WALLOP!", 0, 1.95, .03, 1.75, (RED, YELLOW, INK), 8, 15)
    n = side(4.6, -hz + .4, 0, 1)
    burst(n, "BUMP!", -1.9, 1.95, .03, 1.25, (BLUE, "#8ef0ff", INK), -9)
    for x, w, tint in ((.4, 1.4, "#7dff8a"), (2.3, 1.4, "#ff5fa8")):
        mirror(n, x, w, tint)
    s = side(-3.0, hz - .4, 0, -1)
    kit.block(s, -1.7, 1.55, 1.0, 2.75, 0, .05, WHITE)
    plate(s, box(-1.62, 1.08, 1.47, 2.67), .055, "#3a2a8c")
    for k, (text, tint) in enumerate((("RULES OF THE ROAD", YELLOW), ("NO BUMPING*", WHITE), ("ONE DRIVER PER WHEEL", WHITE), ("SAY SORRY NICELY", WHITE), ("*ONLY JOKING", "#ff9fc8"))):
        words(s, text, -.08, 2.44 - .29 * k, .06, .2 if k else .24, tint, "paint")
    w = side(-hx + .4, -3.4, 1, 0)
    mirror(w, -1.1, 1.5, "#ffe14d")
    burst(w, "OOF!", 1.2, 1.9, .03, 1.0, (PINK, WHITE, INK), 10, 11)


def signs_out(f, hx, hz):
    """BUMPER CARS, in blocks that have been bumped about; and the walls outside."""
    tints = (RED, YELLOW, BLUE, PINK, "#1cc4b2", ORANGE)
    for s, x0, z in ((1, 2.3, hz + 1.1), (-1, -3.2, -hz - 1.1)):
        o = f.at(x0, 0, z)
        face = Frame(o[0], o[2], g_yaw(f) + (0 if s > 0 else math.pi))
        text = "BUMPER CARS"
        for k, ch in enumerate(text):
            if ch == " ":
                continue
            x, y = -4.0 + .8 * k, 5.55 + .13 * math.sin(k * 2.3 + s)
            lean = (7, -9, 4, -5, 10, -7, 0, -6, 8, -10, 6)[k]
            tile = translate(rotate(box(-.41, -.46, .41, .46).buffer(-.08).buffer(.08, 3), lean, origin=(0, 0)), x, y)
            plate(face, tile.buffer(.05), .05, WHITE, "paint", .2)
            plate(face, tile, .06, tints[(k * 5 + (s > 0)) % 6])
            words(face, ch, x, y, .085, .62, "#fffbe9" if tints[(k * 5 + (s > 0)) % 6] != YELLOW else INK, "glow", lean)
        for x in np.arange(-3.8, 4.2, 1.9):                     # struts back to the roof
            kit.tube(face.at(x, 5.2, -.1), face.at(x, 4.55, -.9), .035, colour=STEEL, sides=6)
            kit.tube(face.at(x, 5.75, -.1), face.at(x, 4.6, -1.4), .03, colour=STEEL, sides=6)
        kit.tube(face.at(-4.2, 5.3, -.12), face.at(4.3, 5.3, -.12), .035, colour=STEEL, sides=6)
        kit.tube(face.at(-4.2, 5.75, -.12), face.at(4.3, 5.75, -.12), .035, colour=STEEL, sides=6)
    o = f.at(0, 0, hz)
    south = Frame(o[0], o[2], g_yaw(f))
    plate(south, box(-3.4, .7, -1.35, 2.75), .03, WHITE, "paint", .04)
    plate(south, box(-3.33, .77, -1.42, 2.68), .04, YELLOW)
    duck = unary_union([scale(Point(-2.6, 1.35).buffer(.45, 6), 1.1, .75), Point(-2.25, 1.8).buffer(.27, 6)])
    plate(south, duck, .05, ORANGE)
    plate(south, Polygon([(-2.02, 1.84), (-1.72, 1.76), (-2.02, 1.7)]), .055, RED)
    plate(south, Point(-2.18, 1.87).buffer(.045, 3), .06, INK)
    words(south, "AS TALL AS THIS DUCK?", -2.37, 2.47, .05, .155, INK, "paint")
    words(south, "YOU CAN DRIVE!", -2.37, .92, .05, .19, INK, "paint")
    o = f.at(4.8, 0, -hz)
    north = Frame(o[0], o[2], g_yaw(f) + math.pi)               # x runs west
    burst(north, "BUMP!", -2.2, 2.0, .03, 1.3, (YELLOW, RED, WHITE), 10)
    burst(north, "CRASH!", .7, 2.25, .03, 1.45, (PINK, WHITE, INK), -8, 15)
    burst(north, "SORRY!", 2.7, 1.35, .03, .85, (SKY, YELLOW, INK), 6, 11)
    o = f.at(hx, 0, 0)
    n = f.way(1, 0)
    east = Frame(o[0], o[2], math.atan2(-n[0], n[2]))
    for x in np.arange(-hz + .1, hz, 1.6):
        kit.block(east, x - .05, x + .05, 0, 4.2, 0, .07, YELLOW)
    burst(east, "BONK!", 2.3, 2.1, .08, 1.4, (ORANGE, YELLOW, INK), 7)
    # A car that did not stop at the edge of the roof.
    for u, z, turn, name in ((-6.6, hz - .4, -12, "yellow"),):
        if prop_box(f"bumper_car_{name}"):
            stand("Bumpers", f"bumper_car_{name}", f, u, RIDGE + .16, z, turn=turn, solid=None, scale=1.7)


def build():
    gate()
    tickets()
    lockers()
    toys()
    prams()
    sweets()
    hats()
    donuts()
    main_street()
    bumper_cars()
    # Where the toy shop's wing was cut back.
    left = mass_at(-32.5, -14.5).difference(unary_union([TICKETS, LOCKERS, TOYS, WING]).buffer(.05)).intersection(box(-24.3, -16, -20, -11))
    kit.flat(left.buffer(.12), -.002, "#d3b283", "pavers")
