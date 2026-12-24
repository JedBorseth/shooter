"""The Midway: the game stalls, the bandstand, Teddy Prizes and its neighbours, and the Spin Cycle swings.

Along an edge a frame's x runs along it, -z points at the players, and +z goes back behind the counter."""

import math
import random

import numpy as np
from shapely import affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from playland.common import *  # noqa: F403
from playland.common import kit, place, plan  # noqa: F401

rng = random.Random(6)
BULB, INK, WOOD, DARKWOOD = "#fff0b0", "#2a2438", "#c99a63", "#8a5a34"
BEARS = ("teddy_brown", "teddy_pink", "teddy_blue", "teddy_yellow")


# --- Tools this file and edges.py share ------------------------------------------------------------
def mural(f, x, y, z, shape, colour, material="paint", depth=0.0):
    """A flat shape on a wall, seen by the players: its own x runs to their right."""
    kit.plate(shape, f.at(x, y, z), f.way(-1, 0), UP, colour, material, depth)


def words(f, x, y, z, text, high, colour=WHITE, wide=None, turn=0.0, lit=True, under=None):
    """Letters, made smaller to fit `wide`; `under` is the colour of their drop shadow."""
    shape = lettering(text, high, FONT)
    x0, _, x1, _ = shape.bounds
    if wide and x1 - x0 > wide:
        shape = affinity.scale(shape, wide / (x1 - x0), wide / (x1 - x0), origin=(0, 0))
    shape = affinity.rotate(shape, turn, origin=(0, 0))
    if under:
        mural(f, x + .035, y - .035, z + .008, shape, under)
    mural(f, x, y, z, shape, colour, "glow" if lit else "paint")


def bulb(at, r=.05, colour=BULB):
    kit.ball(at, r, colour, "glow", 5, 3)


def bulbs(f, shape, x, y, z, gap=.32, r=.045, colour=BULB):
    ring = shape.exterior
    for k in range(max(3, int(ring.length / gap))):
        p = ring.interpolate(k * ring.length / max(3, int(ring.length / gap)))
        bulb(f.at(x - p.x, y + p.y, z), r, colour)


def board(f, x, y, z, shape, rim, colour, gap=.34, depth=.14, border=.09):
    """A sign's board with a painted rim and bulbs round it."""
    mural(f, x, y, z, shape, rim, depth=depth)
    mural(f, x, y, z - .012, shape.buffer(-border), colour)
    if gap:
        bulbs(f, shape.buffer(-border / 2), x, y, z - .04, gap)


def pill(w, h, r=None):
    r = min(w, h) / 2 - .001 if r is None else r
    return box(-w / 2 + r, -h / 2 + r, w / 2 - r, h / 2 - r).buffer(r, 4)


def arch(w, h, rise):
    """A board with a curved top."""
    return Polygon([(-w / 2, 0), (w / 2, 0), *[(w / 2 * math.cos(t), h + rise * math.sin(t)) for t in np.linspace(0, math.pi, 13)]])


def oval(rx, ry, x=0.0, y=0.0, sides=4):
    return affinity.translate(affinity.scale(Point(0, 0).buffer(1, sides), rx, ry), x, y)


def star(n, r0, r1, turn=90):
    return Polygon([((r0 if k % 2 else r1) * math.cos(math.radians(turn) + math.pi * k / n),
                     (r0 if k % 2 else r1) * math.sin(math.radians(turn) + math.pi * k / n)) for k in range(2 * n)])


def rays(within, centre, n, r=12):
    """Every other ray of a sunburst, cut to a shape."""
    cx, cy = centre
    return unary_union([Polygon([(cx, cy), *[(cx + r * math.cos(t), cy + r * math.sin(t)) for t in (math.tau * k / n, math.tau * (k + .5) / n)]])
                        for k in range(n)]).intersection(within)


def duck_shape(s=1.0):
    d = unary_union([oval(.5, .3, 0, .3), oval(.21, .21, .3, .68), Polygon([(-.38, .3), (-.68, .62), (-.2, .5)]), Polygon([(.46, .72), (.7, .64), (.46, .58)])])
    return affinity.scale(d, s, s, origin=(0, 0))


def bear_shape(s=1.0):
    return affinity.scale(unary_union([oval(.5, .45), oval(.17, .17, -.38, .38), oval(.17, .17, .38, .38)]), s, s, origin=(0, 0))


def tri(a, b, c, out, colour, material="canvas"):
    n = np.asarray(out, float) / np.linalg.norm(out)
    kit.faces([a, b, c], [n] * 3, colour, material)
    kit.faces([a, b, c], [-n] * 3, shade(colour, .8), material)


def canopy(f, x0, x1, y, z, reach, colours, drop=.42, stripe=.42, skirt=.3, cheeks=True):
    """A striped awning toward the players with a scalloped edge that hangs to y - drop - skirt."""
    n = max(2, round((x1 - x0) / stripe))
    w = (x1 - x0) / n
    flap = unary_union([box(-w / 2, -skirt + w / 2 * .7, w / 2, 0), affinity.translate(affinity.scale(Point(0, 0).buffer(w / 2, 3), 1, .7), 0, -skirt + w / 2 * .7)])
    for k in range(n):
        a, b, c = x0 + w * k, x0 + w * (k + 1), colours[k % len(colours)]
        q = [f.at(a, y, z), f.at(b, y, z), f.at(b, y - drop, z - reach), f.at(a, y - drop, z - reach)]
        kit.quad(*q, c, "canvas", UP)
        kit.quad(*[v - UP * .02 for v in q], shade(c, .8), "canvas", -UP)
        mural(f, (a + b) / 2, y - drop, z - reach, flap, c, "canvas", .012)
    if cheeks:
        for x, c in ((x0, colours[0]), (x1, colours[(n - 1) % len(colours)])):
            tri(f.at(x, y, z), f.at(x, y - drop, z), f.at(x, y - drop, z - reach), f.way(1, 0), c)


def put(f, name, x, y, z, turn=0.0, solid=None, scale=1.0, area_name="Midway"):
    """A prop in a frame, facing the players at turn 0."""
    out = f.way(0, -1)
    place(area_name, name, f.at(x, y, z), math.degrees(math.atan2(out[0], out[2])) + turn, solid, scale)


def bears(f, spots, start=0):
    """Prize bears at (x, y, z), hung or sat, each turned a little."""
    for k, (x, y, z) in enumerate(spots):
        put(f, BEARS[(k * 3 + start) % 4], x, y, z, rng.uniform(-22, 22))


def booth(f, x0, x1, high, deep, inside, outside, material="boards", fall=.35, roof=("#d9d2c3", "roofing"), t=.12):
    """A stall's floor, back, cheeks, and roof."""
    low = high - fall
    kit.block(f, x0, x1, 0, .07, .1, deep, WOOD, "planks")
    kit.block(f, x0 + t, x1 - t, .07, low, deep - .03, deep, inside, material)
    kit.block(f, x0, x1, 0, low, deep, deep + t, outside, material, "wood")
    for x in (x0, x1 - t):
        kit.block(f, x, x + t, 0, low, .02, deep, outside, material, "wood")
    for a, b in ((x0 + t, x0 + t + .02), (x1 - t - .02, x1 - t)):
        kit.block(f, a, b, .07, low, .06, deep - .03, inside, material)
    p = [f.at(x, y, z) for x in (x0 - .08, x1 + .08) for y, z in ((high, -.1), (low, deep + .25))]
    kit.quad(p[0], p[2], p[3], p[1], *roof, UP)
    kit.quad(*[v - UP * .14 for v in (p[0], p[2], p[3], p[1])], shade(outside, .9), "boards", -UP)
    for a, b, out in ((p[0], p[2], f.way(0, -1)), (p[1], p[3], f.way(0, 1)), (p[0], p[1], f.way(-1, 0)), (p[2], p[3], f.way(1, 0))):
        kit.quad(a, b, b - UP * .14, a - UP * .14, WHITE, "paint", out)
    kit.hull([*p, *[v - UP * .14 for v in p]], "wood")


def counter(f, x0, x1, high, colour, top=WHITE, material="boards", deep=.55):
    kit.block(f, x0, x1, 0, .12, .05, deep - .05, shade(colour, .45), "paint")
    kit.block(f, x0, x1, .12, high - .06, 0, deep, colour, material)
    kit.block(f, x0 - .02, x1 + .02, high - .06, high, -.07, deep + .05, top, "planks" if top in (WOOD, DARKWOOD) else "paint")
    kit.hull([f.at(x, y, z) for x in (x0, x1) for y in (0, high) for z in (0, deep)], "wood")


def price(f, x, y, z, lines, colour, turn=-4):
    """A small painted price board."""
    shape = affinity.rotate(pill(.62, .24 + .17 * len(lines), .06), turn, origin=(0, 0))
    mural(f, x, y, z, shape, colour, depth=.03)
    mural(f, x, y, z - .006, shape.buffer(-.035), CREAM)
    for k, line in enumerate(lines):
        words(f, x, y + .17 * ((len(lines) - 1) / 2 - k), z - .014, line, .11, INK, .5, turn, lit=False)


def curtain(f, x0, x1, y0, y1, z, colour, fold=.16):
    """Pleated cloth across the back of something."""
    n = max(2, round((x1 - x0) / fold))
    for k in range(n):
        a, b = x0 + (x1 - x0) * k / n, x0 + (x1 - x0) * (k + 1) / n
        za, zb = (z, z - .07) if k % 2 else (z - .07, z)
        kit.quad(f.at(a, y0, za), f.at(b, y0, zb), f.at(b, y1, zb), f.at(a, y1, za), colour if k % 2 else shade(colour, .82), "canvas", f.way(0, -1))


def balloon(at, r, colour):
    kit.ball(at, (r * .88, r, r * .88), colour, "paint", 8, 6)
    kit.tube(at - UP * r * 1.12, at - UP * r * .95, r * .13, .01, colour, sides=5, caps=False)


# --- The stalls ----------------------------------------------------------------------------------------
def duck_stall(f, x0, x1):
    """QUACK ATTACK: hook a duck out of the water, under a pavilion with the biggest duck of all on top."""
    m, w = (x0 + x1) / 2, x1 - x0
    sea, sky = "#1597b8", "#9fe0ee"
    kit.block(f, x0, x1, 0, .07, 0, 2.7, WOOD, "planks")
    kit.block(f, x0, x1, 0, 2.95, 2.7, 2.82, sky, "boards", "wood")
    for k, (y, tint) in enumerate(((1.45, "#4fc0d8"), (1.1, "#1fa3c4"), (.75, sea))):          # painted sea
        wave = Polygon([(-w / 2, -y), *[(-w / 2 + w * i / 28, .13 * math.sin(i * math.pi / 2 + k)) for i in range(29)], (w / 2, -y)])
        mural(f, m, y, 2.68 - .012 * k, wave, tint)
    mural(f, m - .9, 2.2, 2.69, Point(0, 0).buffer(.42, 6), YELLOW)
    mural(f, m - .9, 2.2, 2.695, star(12, .5, .72), ORANGE)
    for dx, s, tint in ((.95, .75, WHITE), (.1, .5, YELLOW)):
        mural(f, m + dx, 1.3, 2.64, duck_shape(s), tint)
    for x in (x0, x1 - .14):
        kit.block(f, x, x + .14, 0, 3.0, 0, .14, YELLOW, "paint", "wood")
        kit.block(f, x, x + .14, 0, 2.95, 2.56, 2.7, YELLOW)
        kit.block(f, x + .03, x + .11, 0, 1.0, .14, 2.56, sea, "boards", "wood")
        kit.tube(f.at(x + .07, 2.75, .14), f.at(x + .07, 2.75, 2.6), .03, colour=WHITE, sides=6)
    # The counter is the water itself.
    for dx in (-w / 4, w / 4):
        put(f, "duck_trough", m + dx, .07, .46)
    kit.block(f, x0 + .14, x1 - .14, 0, .2, .06, .86, sea, "paint")
    kit.block(f, x0 + .14, x1 - .14, .88, .95, -.05, .06, WHITE, "paint")
    kit.block(f, x0 + .14, x1 - .14, .2, .88, .0, .05, YELLOW, "boards")
    for k in range(7):
        mural(f, x0 + .45 + (w - .9) * k / 6, .4, -.01, duck_shape(.36), WHITE if k % 2 else ORANGE)
    kit.hull([f.at(x, y, z) for x in (x0, x1) for y in (0, .95) for z in (0, .86)], "wood")
    # Hooked poles in a tub, one left across the water.
    c = f.at(x1 - .5, .07, 1.35)
    kit.tube(c, c + UP * .5, .2, .24, RED, sides=10)
    for k in range(5):
        a = k * 1.3
        kit.tube(c + UP * .1, c + np.array([.22 * math.cos(a), 1.5, .22 * math.sin(a)]), .014, colour=WOOD, sides=5)
    kit.tube(f.at(m - .6, 1.0, -.12), f.at(m + .55, 1.0, .75), .014, colour=WOOD, sides=5)
    # A hipped canvas roof.
    peak, y = f.at(m, 4.35, 1.35), 3.0
    ring = [(x0 - .3, -.5), (x1 + .3, -.5), (x1 + .3, 3.0), (x0 - .3, 3.0)]
    for (ax, az), (bx, bz) in zip(ring, ring[1:] + ring[:1]):
        n = 10 if abs(bx - ax) > 1 else 8
        out = f.way((ax + bx) / 2 - m, (az + bz) / 2 - 1.35) + UP * 1.6
        for k in range(n):
            a, b = f.at(ax + (bx - ax) * k / n, y, az + (bz - az) * k / n), f.at(ax + (bx - ax) * (k + 1) / n, y, az + (bz - az) * (k + 1) / n)
            tri(a, b, peak, out, (YELLOW, WHITE)[k % 2])
            kit.quad(a, b, b - UP * .28, a - UP * .28, (YELLOW, WHITE)[k % 2], "canvas", out * (1, 0, 1))
            kit.quad(a, b, b - UP * .28, a - UP * .28, shade((YELLOW, WHITE)[k % 2], .8), "canvas", -out * (1, 0, 1))
    kit.tube(f.at(m, 3.8, 1.2), f.at(m, 4.2, 1.2), .75, .8, sea, sides=14)
    put(f, "rubber_duck", m, 4.2, 1.2, 28, scale=9)
    sign_ = arch(3.1, .5, .22)
    board(f, m, 2.95, -.56, sign_, WHITE, sea)
    words(f, m, 3.27, -.6, "QUACK ATTACK", .42, YELLOW, 2.75, under=NAVY)
    price(f, x0 + .55, 2.2, .1, ("3 HOOKS", "1 TOKEN"), ORANGE)
    bears(f, [(m - 1.3 + .62 * k, 2.32, 2.4) for k in range(5)], 1)
    kit.block(f, m - 1.65, m + 1.65, 2.26, 2.31, 2.2, 2.68, WHITE)


def shooting_gallery(f, x0, x1):
    """DEADEYE GULCH: tin targets behind a wild west front."""
    m, w, tint = (x0 + x1) / 2, x1 - x0, "#c8563a"
    booth(f, x0, x1, 3.35, 3.1, "#79cfe0", tint, roof=("#a7553a", "roofing"))
    # The painted desert.
    w2 = w / 2 - .14
    mural(f, m, 0, 3.05, box(-w2, 1.5, w2, 1.95), "#ffd98a")
    mural(f, m + .9, 1.95, 3.045, Point(0, 0).buffer(.5, 6).intersection(box(-1, 0, 1, 1)), "#fff0b0")
    mesa = lambda x, a, b, h: Polygon([(x - a, 0), (x - b, h), (x + b, h), (x + a, 0)])  # noqa: E731
    mural(f, m, 1.4, 3.03, unary_union([mesa(-1.5, .75, .5, .95), mesa(.35, .5, .3, .6), mesa(1.75, .6, .42, 1.15)]), "#e2703f")
    mural(f, m, 1.4, 3.02, unary_union([mesa(-1.55, .7, .52, .4), mesa(1.75, .56, .47, .55)]), "#c4502f")
    mural(f, m, 0, 3.0, Polygon([(-w2, .07), (w2, .07), (w2, 1.5), (.9, 1.62), (-.5, 1.42), (-w2, 1.6)]), "#f0b45c")
    # Three steps of targets on rails, some already down.
    for row, (y, z) in enumerate(((.75, 1.75), (1.25, 2.25), (1.78, 2.7))):
        kit.block(f, x0 + .14, x1 - .14, .07, y, z, z + .12, (TEAL, "#8a4fd3", "#2c7be5")[row], "boards", "wood")
        kit.block(f, x0 + .14, x1 - .14, y, y + .05, z - .05, z + .17, YELLOW)
        n = (7, 8, 6)[row]
        for k in range(n):
            x = x0 + .5 + (w - 1.0) * (k + .5 * (row == 1) * 0) / (n - 1)
            down = rng.random() < .22
            if row == 1:
                shape = duck_shape(.42)
                pick = (YELLOW, WHITE)[k % 2]
            elif row == 0:
                shape, pick = unary_union([box(-.1, 0, .1, .3), oval(.1, .05, 0, .3)]), (RED, GREEN, BLUE)[k % 3]
            else:
                shape, pick = affinity.translate(Point(0, 0).buffer(.22, 4), 0, .24), RED
            if down:
                kit.block(f, x - .13, x + .13, y + .05, y + .075, z - .02, z + .3, pick)
                continue
            mural(f, x, y + .05, z + .05, shape, pick, depth=.02)
            if row == 2:
                mural(f, x, y + .29, z + .04, Point(0, 0).buffer(.15, 4), WHITE)
                mural(f, x, y + .29, z + .03, Point(0, 0).buffer(.07, 3), RED)
    counter(f, x0 + .12, x1 - .12, 1.04, "#7b4a2c", WOOD, "planks", .6)
    for k in range(4):                                                    # pop guns, chained down; one put down crooked
        x, a = x0 + .8 + (w - 1.6) * k / 3, (0, .12, -.7, .05)[k]
        g = Frame(*f.at(x, 0, .22)[[0, 2]], math.atan2(f.s, f.c) + a, 1.04)
        kit.block(g, -.03, .03, .02, .12, -.38, -.05, WOOD, "planks")
        kit.block(g, -.02, .02, .06, .12, -.05, .12, INK)
        kit.tube(g.at(0, .1, .1), g.at(0, .1, .62), .016, colour=STEEL, sides=6)
        kit.tube(g.at(0, .03, -.1), f.at(x + .16, .7, -.015), .008, colour=STEEL, sides=4, caps=False)
        kit.ball(g.at(0, .1, .63), .03, ORANGE, sides=6, rings=4)
    # The false front, stepped like a saloon's.
    front = Polygon([(-w / 2 - .05, 0), (w / 2 + .05, 0), (w / 2 + .05, .75), (w / 2 - .7, .75), (w / 2 - .7, 1.25), (1.15, 1.25), *[(1.15 * math.cos(t), 1.25 + .5 * math.sin(t)) for t in np.linspace(0, math.pi, 9)][1:-1],
                     (-1.15, 1.25), (-w / 2 + .7, 1.25), (-w / 2 + .7, .75), (-w / 2 - .05, .75)])
    mural(f, m, 3.0, -.12, front, tint, "boards", .1)
    mural(f, m, 3.0, -.13, front.difference(front.buffer(-.1)), CREAM)
    words(f, m, 3.72, -.16, "DEADEYE GULCH", .56, YELLOW, w - 1.7, under="#5a2415")
    mural(f, m, 4.42, -.15, star(5, .13, .32), YELLOW)
    words(f, m, 3.24, -.16, "TIN TARGETS ONLY  ·  NO SHOOTING THE STAFF", .15, CREAM, w - .8, lit=False)
    for x in (x0 + .06, x1 - .06):
        kit.block(f, x - .09, x + .09, 0, 3.0, -.1, .08, CREAM, "boards", "wood")
        for k in range(2):
            kit.tube(f.at(x, 2.6, -.02), f.at(x + (.4 if x < m else -.4), 3.0, -.02), .035, colour=CREAM, sides=5)
    for k in range(3):                                                    # back stays, seen from above
        x = x0 + .6 + (w - 1.2) * k / 2
        kit.tube(f.at(x, 4.0, .0), f.at(x, 3.2, 1.2), .035, colour=WOOD, sides=5)
    price(f, x1 - .62, 2.35, .0, ("6 SHOTS", "2 TOKENS"), TEAL, 5)
    bears(f, [(x0 + .42, 2.2, 1.3), (x1 - .42, 1.75, 1.1), (x0 + .42, 1.55, .95)], 2)


def milk_stall(f, x0, x1):
    """UDDER CHAOS: knock the bottles down. Cow hide from counter to roof."""
    m, w = (x0 + x1) / 2, x1 - x0
    booth(f, x0, x1, 3.0, 2.7, "#7fd06a", WHITE, roof=(RED, "roofing"), fall=.1)
    counter(f, x0 + .12, x1 - .12, 1.0, WHITE, RED)
    blot = random.Random(3)

    def hide(x_, y_, z_, area_, n):
        spots = [affinity.rotate(oval(blot.uniform(.12, .3), blot.uniform(.09, .2), blot.uniform(*area_.bounds[::2]), blot.uniform(*area_.bounds[1::2]), 3), blot.uniform(-40, 40)) for _ in range(n)]
        mural(f, x_, y_, z_, unary_union([s.union(affinity.translate(s, .12, .08)) for s in spots]).intersection(area_), INK)

    hide(m, 0, -.012, box(-w / 2 + .16, .16, w / 2 - .16, .92), 9)
    mural(f, m, 0, 2.66, Polygon([(-w / 2 + .15, .07), (w / 2 - .15, .07), (w / 2 - .15, 1.7), (.6, 1.95), (-.4, 1.6), (-w / 2 + .15, 1.85)]), "#4fa04a")
    mural(f, m + .75, 2.2, 2.65, unary_union([oval(.3, .14), oval(.2, .16, .2, .1), oval(.18, .13, -.2, .06)]), WHITE)
    # Three milk churn stands, the bottles on two of them still up.
    for k, x in enumerate((m - w * .3, m, m + w * .3)):
        kit.tube(f.at(x, .07, 1.75), f.at(x, .95, 1.75), .3, .26, (RED, BLUE, RED)[k], sides=12)
        kit.tube(f.at(x, .95, 1.75), f.at(x, 1.0, 1.75), .34, colour=WHITE, sides=12)
        if k < 2:
            put(f, "milk_bottles", x, 1.0, 1.75, 12 * k)
    for x, z, a in ((m + w * .3, 1.75, .4), (m + w * .3 - .55, 1.35, 1.7)):       # and one set all over the floor
        c, d = f.at(x, 1.07 if z > 1.5 else .14, z), f.way(math.cos(a), math.sin(a))
        kit.tube(c - d * .13, c + d * .06, .07, colour=WHITE, sides=8)
        kit.tube(c + d * .06, c + d * .16, .07, .035, WHITE, sides=8)
    # Balls in a crate on the counter, one that got away.
    kit.block(f, m - .8, m - .35, 1.0, 1.14, .1, .42, WOOD, "planks")
    for k in range(5):
        put(f, "baseball", m - .73 + .08 * k, 1.13, .2 + .11 * (k % 2))
    put(f, "baseball", m + .5, 1.0, .18)
    # A gabled front and the bottle on the roof.
    gable = Polygon([(-w / 2 - .15, 0), (w / 2 + .15, 0), (w / 2 + .15, .35), (0, 1.3), (-w / 2 - .15, .35)])
    mural(f, m, 2.82, -.12, gable, WHITE, "boards", .12)
    hide(m, 2.82, -.128, gable.buffer(-.12), 8)
    mural(f, m, 2.82, -.135, gable.difference(gable.buffer(-.11)), RED)
    board(f, m, 3.3, -.2, pill(min(2.7, w - .4), .52), RED, CREAM, None, .06, .05)
    words(f, m, 3.3, -.23, "UDDER CHAOS", .34, RED, w - .85, lit=False)
    for r0, r1, y0, y1, tint in ((.42, .42, 0, .95, WHITE), (.42, .2, .95, 1.35, WHITE), (.2, .2, 1.35, 1.6, WHITE), (.25, .25, 1.6, 1.75, BLUE)):
        kit.tube(f.at(m, 3.0 + y0, 1.2), f.at(m, 3.0 + y1, 1.2), r0, r1, tint, sides=14)
    kit.tube(f.at(m, 3.3, 1.2), f.at(m, 3.75, 1.2), .435, colour=BLUE, sides=14, caps=False)
    words(f, m, 3.52, .755, "MOO", .22, WHITE)
    canopy(f, x0 + .05, x1 - .05, 2.95, -.13, .55, (RED, WHITE), .1, .36, .26)
    price(f, x1 - .5, 1.75, .1, ("3 BALLS", "1 TOKEN"), RED, 3)
    bears(f, [(m - w * .33, 2.05, 2.35), (m, 2.05, 2.35), (m + w * .33, 2.05, 2.35)], 3)
    kit.block(f, x0 + .14, x1 - .14, 1.99, 2.04, 2.15, 2.66, WHITE)


def ring_stall(f, x0, x1):
    """RING-A-DING: a purple and gold tent with its bottles in the middle."""
    m, w, tint, gold = (x0 + x1) / 2, x1 - x0, "#6d3fc0", "#ffc83a"
    kit.block(f, x0, x1, 0, .07, .1, 3.2, WOOD, "planks")
    kit.block(f, x0, x1, 0, 2.95, 3.2, 3.32, "#2f2a6b", "boards", "wood")
    night = box(-w / 2 + .1, .07, w / 2 - .1, 2.9)
    mural(f, m, 0, 3.18, rays(night, (0, .2), 18), "#3d3789")
    mural(f, m + 1.0, 2.15, 3.16, Point(0, 0).buffer(.42, 6).difference(Point(.2, .1).buffer(.36, 6)), gold)
    for k in range(9):
        mural(f, m - 1.5 + 3.0 * ((k * .37) % 1), 1.6 + 1.1 * ((k * .61) % 1), 3.165, star(5, .035, .09, 90 + 9 * k), "#fff3c4", "glow")
    counter(f, x0 + .14, x1 - .14, .98, tint, gold)
    for k in range(5):
        c = x0 + .14 + (w - .28) * (k + .5) / 5
        diamond = Polygon([(0, .12), (.26, .5), (0, .88), (-.26, .5)])
        mural(f, c, .02, -.012, diamond, gold)
        mural(f, c, .02, -.018, affinity.scale(diamond, .55, .55), RED)
    for x in (x0 + .07, x1 - .07):
        for z in (.07, 3.1):
            kit.tube(f.at(x, 0, z), f.at(x, 3.05, z), .07, colour=gold, sides=8)
        kit.solid(f.area(x - .06, x + .06, 0, .14), 0, 3, "wood")
        kit.block(f, x - .04, x + .04, 0, 1.0, .14, 3.1, tint, "boards", "wood")
        # The tent's sides, tied back to the posts.
        s = 1 if x < m else -1
        for k in range(5):
            a, b = .14 + .13 * k, .14 + .13 * (k + 1)
            kit.quad(f.at(x + s * .03 * (k % 2), 1.0, a * .8), f.at(x + s * .03 * ((k + 1) % 2), 1.0, b * .8), f.at(x, 3.0, b), f.at(x, 3.0, a), (tint, gold)[k % 2], "canvas", f.way(s, 0))
            kit.quad(f.at(x + s * .03 * (k % 2), 1.0, a * .8), f.at(x + s * .03 * ((k + 1) % 2), 1.0, b * .8), f.at(x, 3.0, b), f.at(x, 3.0, a), (tint, gold)[k % 2], "canvas", f.way(-s, 0))
    # The bottles, on a stepped round table.
    c = f.at(m, 0, 1.85)
    kit.tube(c + UP * .07, c + UP * .62, .95, .95, RED, sides=16)
    kit.tube(c + UP * .62, c + UP * .68, 1.0, colour=gold, sides=16)
    for x in (m - .45, m + .45):
        put(f, "ring_bottles", x, .68, 1.85, 8)
    for k in range(6):                                                     # rings: a stack on the counter, some that missed
        at = f.at(m + .9, 1.0 + .03 * k, .2) if k < 3 else f.at(m - 1.2 + .8 * k * .5, .09, 1.0 + .2 * (k % 2))
        for i in range(8):
            u, v = (at + np.array([math.cos(t), 0, math.sin(t)]) * .1 for t in (math.tau * i / 8, math.tau * (i + 1) / 8))
            kit.tube(u, v, .013, colour=(RED, YELLOW, TEAL)[k % 3], sides=4, caps=False)
    # A pagoda roof with a flag.
    at = f.at(m, 0, 1.6)[[0, 2]]
    r = math.hypot(w / 2 + .3, 1.95)
    base = [f.at(x, 3.05, z) for x, z in ((x0 - .25, -.45), (m, -.45), (x1 + .25, -.45), (x1 + .25, 1.6), (x1 + .25, 3.6), (m, 3.6), (x0 - .25, 3.6), (x0 - .25, 1.6))]
    top, peak = [], np.array([at[0], 6.0, at[1]])
    for p in base:
        top.append(np.array([at[0], 4.0, at[1]]) + (p - np.array([at[0], 3.05, at[1]])) * .4)
    for k in range(8):
        a, b, A, B = base[k], base[(k + 1) % 8], top[k], top[(k + 1) % 8]
        out = (a + b) / 2 - np.array([at[0], 3.05, at[1]])
        for j in range(4):
            u, v, U, V = a + (b - a) * j / 4, a + (b - a) * (j + 1) / 4, A + (B - A) * j / 4, A + (B - A) * (j + 1) / 4
            c_ = (tint, gold)[j % 2]
            kit.quad(u, v, V, U, c_, "canvas", out + UP * 2)
            kit.quad(u - UP * .02, v - UP * .02, V, U, shade(c_, .7), "canvas", -out - UP * 2)
            tri(U, V, peak, out + UP, c_)
            mid = (u + v) / 2
            tri(u, v, mid - UP * .42, out, c_)
        bulb(a - UP * .06, .06)
    kit.tube(peak - UP * .1, peak + UP * .9, .025, colour=gold, sides=6)
    tri(peak + UP * .9, peak + UP * .45, peak + UP * .68 + f.way(.8, .1), f.way(0, -1), RED)
    board(f, m, 2.98, -.6, pill(3.0, .62), gold, "#2f2a6b")
    words(f, m, 2.98, -.64, "RING-A-DING", .4, gold, 2.5)
    price(f, x0 + .55, 2.05, .02, ("5 RINGS", "1 TOKEN"), tint, 4)
    bears(f, [(x0 + .5, 2.2, 2.7), (m - .6, 2.35, 2.95), (m + .25, 2.35, 2.95), (x1 - .5, 2.2, 2.7), (x1 - .4, 1.5, 2.8)], 0)
    for x, y, z in ((x0 + .5, 2.2, 2.7), (x1 - .5, 2.2, 2.7)):
        kit.tube(f.at(x, y + .4, z), f.at(x, 3.1, z), .008, colour=WHITE, sides=4, caps=False)


def striker_yard(f, x0, x1):
    """MIGHTY MOOSE: the lane's landmark, a striker as tall as a house."""
    m, w = (x0 + x1) / 2, x1 - x0
    kit.block(f, x0, x1, 0, .22, .25, 2.6, "#c43a2f", "boards")
    kit.block(f, x0, x1, .22, .25, .22, 2.6, WOOD, "planks")
    z = 2.3
    tower = Polygon([(-.95, 0), (.95, 0), (.8, 6.0), (-.8, 6.0)])
    mural(f, m, .2, z, tower, NAVY, "boards", .16)
    kit.hull([f.at(m + x, y, z + d) for x in (-.9, .9) for y in (0, 6.2) for d in (0, .16)], "wood")
    for k, (name, tint) in enumerate((("SOGGY CHIP", BLUE), ("MY NAN", TEAL), ("GETTING THERE", GREEN), ("HAS A BIKE", YELLOW), ("ARM WRESTLER", ORANGE), ("MIGHTY MOOSE", RED))):
        y0, y1 = 1.05 + .78 * k, 1.05 + .78 * (k + 1)
        mural(f, m, .2, z - .012, tower.intersection(box(-2, y0, 2, y1 - .05)).buffer(-.07), tint)
        for s in (-1, 1):
            words(f, m + s * .5 * (1 if k > 9 else 1), .2 + (y0 + y1) / 2, z - .02, str((k + 1) * 100) if s > 0 else name, .2 if s > 0 else .12, WHITE if tint != YELLOW else INK, .5, lit=False)
    # The bell in a burst of light.
    kit.tube(f.at(m, 6.55, z - .02), f.at(m, 6.55, z + .16), 1.12, colour=RED, sides=16)
    mural(f, m, 6.55, z - .03, star(16, .82, 1.3), YELLOW, depth=.05)
    mural(f, m, 6.55, z - .045, Point(0, 0).buffer(.72, 6), RED)
    words(f, m, 6.57, z - .06, "DING!", .5, WHITE, 1.2, 8)
    for k in range(16):
        t = math.tau * (k + .5) / 16
        bulb(f.at(m + 1.0 * math.cos(t), 6.55 + 1.0 * math.sin(t), z - .07), .06)
    for s in (-1, 1):
        for k in range(12):
            bulb(f.at(m + s * (.9 - .025 * .5 * k), .6 + .46 * k, z - .04), .05)
        kit.tube(f.at(m + s * .9, 3.6, z + .2), f.at(m + s * 1.35, .1, z + 1.3), .05, colour=NAVY, sides=6)
    put(f, "high_striker", m, .25, 1.25, 0, "metal", 1.3)
    # Hedge boxes and a picket fence; its gate was left open.
    for x in (x0 + .38, x1 - .38):
        kit.block(f, x - .34, x + .34, .25, .62, 1.7, 2.4, WHITE, "boards")
        hedge(f, x - .3, x + .3, 1.74, 2.36, 1.9, .55, False)
    n = round(w / .17)
    for k in range(n + 1):
        x = x0 + .05 + (w - .1) * k / n
        slat = Polygon([(-.05, 0), (.05, 0), (.05, .92), (0, 1.02), (-.05, .92)])
        mural(f, x, 0, .04, slat, (RED, WHITE)[k % 2], depth=.025)
    for y in (.25, .75):
        kit.block(f, x0, x1, y, y + .07, .07, .11, WHITE)
    kit.hull([f.at(x, y, z_) for x in (x0, x1) for y in (0, 1.0) for z_ in (.02, .12)], "wood")
    put(f, "megaphone", x0 + .45, 1.07, .3, 20)
    kit.block(f, x0 + .2, x0 + .7, .25, 1.07, .16, .5, BLUE, "boards", "wood")


def balloon_stall(f, x0, x1):
    """BALLOONATIC: darts, in a mouth of balloons."""
    m, w, tint = (x0 + x1) / 2, x1 - x0, "#ff5f9b"
    booth(f, x0, x1, 3.2, 2.5, "#3aa8e8", "#8fd8ff", "sheet", roof=("#ff8fb8", "roofing"), fall=.2)
    counter(f, x0 + .12, x1 - .12, 1.0, "#8fd8ff", tint, "paint")
    band = box(-w / 2 + .14, .13, w / 2 - .14, .92)
    stripes = unary_union([Polygon([(u, .1), (u + .2, .1), (u + .75, .95), (u + .55, .95)]) for u in np.arange(-w / 2 - 1, w / 2, .4)])
    mural(f, m, 0, -.012, stripes.intersection(band), tint)
    mural(f, m, .1, 2.45, rays(box(-w / 2 + .14, 0, w / 2 - .14, 2.8), (0, 1.5), 14), "#62bdf0")
    put(f, "balloon_board", m, 1.12, 2.38)
    kit.block(f, m - 1.0, m + 1.0, 1.02, 1.1, 2.2, 2.46, WHITE)
    kit.block(f, m - .2, m + .15, 1.0, 1.06, .12, .35, NAVY)                 # darts in their tray, two left out
    for k in range(5):
        a, x = rng.uniform(-.5, .5), m - .35 + .19 * k
        kit.tube(f.at(x, 1.075, .15), f.at(x + .12 * math.sin(a), 1.075, .15 + .13 * math.cos(a)), .008, colour=(RED, YELLOW, GREEN)[k % 3], sides=4)
    tints = (RED, YELLOW, "#39b6ff", tint, "#a45ee0", "#57c84d", WHITE, ORANGE)
    ring = [(x0 - .02, .9 + .2 * k) for k in range(12)] + [(x0 + w * k / 13, 3.15 + .28 * math.sin(math.pi * k / 13)) for k in range(14)] + [(x1 + .02, 3.1 - .2 * k) for k in range(12)]
    for k, (x, y) in enumerate(ring):
        balloon(f.at(x + rng.uniform(-.06, .06), y, -.02 + rng.uniform(-.09, .05)), rng.uniform(.13, .2), tints[(k * 5) % 8])
    s = pill(2.9, .75, .3)
    board(f, m, 4.0, .05, s, WHITE, "#3aa8e8")
    words(f, m, 4.0, 0, "BALLOONATIC", .46, YELLOW, 2.45, under=NAVY)
    for x in (m - 1.0, m + 1.0):
        kit.block(f, x - .04, x + .04, 3.1, 3.8, .2, .28, WHITE)
    for k in range(9):                                                   # the spare ones, tied to the roof
        a = k * 2.4
        p = f.at(m + .9 + .16 * math.sqrt(k) * math.cos(a) * 1.5, 4.9 + .11 * (k % 4), 1.3 + .22 * math.sqrt(k) * math.sin(a))
        balloon(p, .22, tints[k % 8])
        kit.tube(p - UP * .24, f.at(m + .9, 3.1, 1.3), .007, colour=WHITE, sides=3, caps=False)
    price(f, x0 + .52, 2.25, .1, ("3 DARTS", "1 TOKEN"), YELLOW, -5)
    bears(f, [(x0 + .35, 1.1, 1.7), (x1 - .38, 1.6, 1.9)], 1)


def wheel_stall(f, x0, x1):
    """WHEEL OF MAYBE: a little theatre for the prize wheel."""
    m, w, tint, gold = (x0 + x1) / 2, x1 - x0, "#0f8f86", "#ffc83a"
    booth(f, x0, x1, 3.7, 2.8, "#0c5f63", tint, "boards", roof=("#0f8f86", "roofing"))
    counter(f, x0 + .3, x1 - .3, .95, tint, gold)
    for k in range(9):
        c = x0 + .5 + (w - 1.0) * k / 8
        mural(f, c, .16, -.012, Polygon([(-.2, 0), (0, .3), (.2, 0), (.2, .32), (0, .62), (-.2, .32)]), (gold, CREAM)[k % 2])
    curtain(f, x0 + .14, x1 - .14, .07, 3.2, 2.72, "#c22b46")
    for x0_, x1_, tie in ((x0 + .3, x0 + .95, x0 + .32), (x1 - .95, x1 - .3, x1 - .32)):      # curtains drawn to each side
        n = 6
        for k in range(n):
            a, b = x0_ + (x1_ - x0_) * k / n, x0_ + (x1_ - x0_) * (k + 1) / n
            la, lb = tie + (a - tie) * .35, tie + (b - tie) * .35
            za, zb = (.7, .62) if k % 2 else (.62, .7)
            for (ya, pa, pb), (yb, qa, qb) in (((3.3, a, b), (1.7, la, lb)), ((1.7, la, lb), (.95, tie + (a - tie) * .7, tie + (b - tie) * .7))):
                kit.quad(f.at(pa, ya, za), f.at(pb, ya, zb), f.at(qb, yb, zb), f.at(qa, yb, za), "#e23a55" if k % 2 else "#b42840", "canvas", f.way(0, -1))
        kit.ball(f.at((tie * 2 + x0_ * .5 + x1_ * .5) / 3, 1.7, .6), (.17, .06, .1), gold, sides=8, rings=4)
    kit.block(f, m - 1.0, m + 1.0, .07, .5, 1.3, 2.2, gold, "boards")
    put(f, "prize_wheel", m, .5, 1.75)
    for x in (x0 + 1.0, x1 - 1.0):
        put(f, "prize_shelf", x, .07, 2.4, scale=.8)
    # A proscenium with columns and a curved top.
    for x in (x0 + .16, x1 - .16):
        kit.block(f, x - .2, x + .2, 0, .5, -.12, .28, gold, "paint", "wood")
        kit.tube(f.at(x, .5, .06), f.at(x, 3.2, .06), .14, .12, CREAM, sides=12)
        kit.block(f, x - .2, x + .2, 3.2, 3.4, -.14, .26, gold)
        kit.solid(f.area(x - .15, x + .15, -.08, .2), 0, 3.4, "wood")
    top = arch(w + .2, .75, .7)
    mural(f, m, 3.35, -.1, top, gold, "paint", .22)
    mural(f, m, 3.35, -.115, top.buffer(-.1), tint)
    bulbs(f, top.buffer(-.05), m, 3.35, -.14, .3)
    words(f, m, 4.22, -.15, "WHEEL OF", .3, CREAM, 2, under="#0b4a4a")
    words(f, m, 3.8, -.15, "MAYBE", .5, gold, 2.6, under="#0b4a4a")
    for s in (-1, 1):
        mural(f, m + s * 1.45, 3.85, -.13, star(6, .12, .26), RED)
    price(f, m + 1.0, 1.32, .3, ("1 SPIN", "NO REFUNDS"), RED, 0)


def hoop_stall(f, x0, x1):
    """SLAM DUNCE: a cage of net with nothing over it, taller than its neighbours."""
    m, w, tint = (x0 + x1) / 2, x1 - x0, "#ff7a1f"
    deep, high = 3.0, 4.3
    kit.block(f, x0, x1, 0, .07, .1, deep, "#4b78c9", "paint")
    kit.block(f, x0, x1, 0, high, deep, deep + .12, "#1f3f86", "sheet", "metal")
    mural(f, m, .07, deep - .012, rays(box(-w / 2 + .1, 0, w / 2 - .1, high - .1), (0, 0), 22), "#2c55ad")
    for x in (x0 + .05, x1 - .05):                                          # the cage
        kit.solid(f.area(x - .04, x + .04, 0, deep), 0, high, "body")
        for z in (.05, 1.5, deep - .04):
            kit.tube(f.at(x, 0, z), f.at(x, high, z), .05, colour=tint, sides=8)
        for y in (high, 1.0):
            kit.tube(f.at(x, y, .05), f.at(x, y, deep), .04, colour=tint, sides=6)
        for k in range(12):
            z = .05 + (deep - .1) * k / 11
            kit.tube(f.at(x, 1.0, z), f.at(x, high, z), .009, colour=WHITE, sides=3, caps=False)
        for k in range(12):
            y = 1.0 + (high - 1.0) * k / 12
            kit.tube(f.at(x, y, .05), f.at(x, y, deep), .009, colour=WHITE, sides=3, caps=False)
        kit.block(f, x - .03, x + .03, 0, 1.0, .05, deep, "#1f3f86", "sheet", "metal")
    kit.tube(f.at(x0, high, .05), f.at(x1, high, .05), .05, colour=tint, sides=8)
    n = 3
    for k in range(n):
        x = x0 + w * (k + .5) / n
        put(f, "hoop_board", x, (2.0, 2.45, 2.0)[k], deep - .1)
        mural(f, x, .5, deep - .02, unary_union([Point(0, 0).buffer(.34, 5)]), tint)
        words(f, x, .5, deep - .03, str((5, 20, 5)[k]), .34, WHITE, lit=False)
    counter(f, x0 + .1, x1 - .1, .98, "#1f3f86", tint, "sheet", .5)
    stripes = unary_union([box(-w / 2 + .3 + .72 * k, .3, -w / 2 + .66 + .72 * k, .75) for k in range(int((w - .4) / .72))])
    mural(f, m, 0, -.02, stripes, tint)

    def ball(at, r=.12):
        kit.ball(at, r, "#e8702a", sides=10, rings=7)
        for a in (0, math.pi / 2):
            u = np.array([math.cos(a), 0, math.sin(a)]) * r * 1.01
            ring = [at + u * math.cos(t) + UP * r * 1.01 * math.sin(t) for t in np.linspace(0, math.tau, 11)]
            for p, q in zip(ring, ring[1:]):
                kit.tube(p, q, .006, colour=INK, sides=3, caps=False)

    for k in range(4):
        ball(f.at(x0 + .55 + .27 * k, 1.1, .25))
    for x, y, z in ((m + .7, .19, 1.5), (m - .9, .19, 2.2), (x1 - .5, .19, 2.6), (m + 1.0, 1.1, .3)):
        ball(f.at(x, y, z))
    for x in (m - 1.5, m + 1.5):
        kit.block(f, x - .05, x + .05, high - .1, high + .9, .12, .2, tint)
    shape = pill(3.9, .85, .12)
    board(f, m, high + .55, .1, shape, WHITE, tint)
    words(f, m, high + .55, .05, "SLAM DUNCE", .58, WHITE, 3.3, under="#7a2f08")
    price(f, x0 + .6, 1.75, .0, ("4 THROWS", "2 TOKENS"), BLUE, 3)
    put(f, "teddy_giant", x1 - .75, .07, 1.45, 14, scale=.75)


def clown_stall(f, x0, x1):
    """SOGGY CLOWNS: fill the clown, burst the balloon."""
    m, w = (x0 + x1) / 2, x1 - x0
    booth(f, x0, x1, 3.25, 2.5, "#ffe08a", RED, "boards", roof=(WHITE, "canvas"), fall=.25)
    for k in range(int(w / .5)):                                            # a circus tent's wall behind them
        a = x0 + .14 + (w - .28) * k / int(w / .5)
        if k % 2:
            kit.block(f, a, a + (w - .28) / int(w / .5), .07, 2.95, 2.44, 2.47, "#f06a3c", "boards")
    counter(f, x0 + .12, x1 - .12, 1.0, YELLOW, RED)
    n = 5
    hair = (ORANGE, GREEN, "#39b6ff", PINK, PURPLE)
    kit.block(f, x0 + .3, x1 - .3, .07, 1.0, 1.75, 2.35, BLUE, "boards", "wood")
    for k in range(n):
        x = x0 + w * (k + .5) / n
        mural(f, x, .52, -.012, Point(0, 0).buffer(.3, 6), (RED, BLUE)[k % 2])
        words(f, x, .52, -.02, str(k + 1), .34, WHITE, lit=False)
        # A water gun on its swivel.
        kit.tube(f.at(x, 1.0, .28), f.at(x, 1.16, .28), .03, colour=INK, sides=6)
        a = rng.uniform(-.35, .35)
        kit.tube(f.at(x - .12 * math.sin(a), 1.2, .28 - .12), f.at(x + .3 * math.sin(a), 1.24, .28 + .3 * math.cos(a)), .045, .03, hair[k], sides=7)
        # The clown, mouth open, and its balloon at a different size each.
        c = f.at(x, 1.38, 2.0)
        kit.ball(c, (.25, .3, .24), "#fff4e6", sides=12, rings=8)
        kit.ball(c + f.way(0, -.25) + UP * .02, .07, RED, sides=8, rings=5)
        mural(f, x, 1.23, 1.755, oval(.12, .085), RED, depth=.04)
        mural(f, x, 1.23, 1.748, oval(.08, .055), "#3a1220")
        for s in (-1, 1):
            kit.ball(f.at(x + .25 * s, 1.44, 2.05), (.13, .15, .13), hair[k], "canvas", 7, 5)
            mural(f, x + .09 * s, 1.47, 1.765, oval(.045, .065), WHITE, depth=.03)
            mural(f, x + .09 * s, 1.46, 1.758, oval(.02, .03), INK)
        kit.tube(c + UP * .27, c + UP * .33, .2, colour=hair[(k + 2) % 5], sides=10)
        kit.tube(c + UP * .33, c + UP * .5, .12, .1, hair[(k + 2) % 5], sides=10)
        size = (.14, .3, .2, .1, .24)[k]
        balloon(c + UP * (.55 + size), size, (YELLOW, RED, TEAL, WHITE, "#39b6ff")[k])
    canopy(f, x0 - .05, x1 + .05, 3.4, -.1, .75, (RED, WHITE), .42, .5, .32)
    top = unary_union([arch(w - .4, .45, .55), affinity.translate(Point(0, 0).buffer(.5, 6), 0, .95)])
    board(f, m, 3.32, .0, top, YELLOW, RED, .3)
    words(f, m, 3.68, -.05, "SOGGY CLOWNS", .5, WHITE, w - 1.6, under="#7a1210")
    mural(f, m, 4.38, -.03, oval(.24, .27), "#fff4e6")
    mural(f, m, 4.36, -.05, Point(0, 0).buffer(.07, 3), RED)
    mural(f, m, 4.24, -.045, oval(.13, .05), RED)
    for s in (-1, 1):
        mural(f, m + .26 * s, 4.42, -.035, oval(.12, .14), ORANGE)
        mural(f, m + .09 * s, 4.45, -.045, oval(.03, .05), INK)
    price(f, x1 - .55, 2.05, .1, ("SQUIRT IT", "1 TOKEN"), BLUE, -3)
    bears(f, [(x0 + .4, 2.25, 1.0), (x0 + .4, 1.65, .85), (x1 - .4, 1.5, 1.0)], 3)


def floss_stall(f, x0, x1):
    """FLUFF LOVE: candyfloss, and the biggest stick of it on the roof."""
    m, w, pink = (x0 + x1) / 2, x1 - x0, "#ff9ccc"
    booth(f, x0, x1, 3.0, 2.4, "#fff2f8", "#9fe3dc", "boards", roof=(pink, "roofing"), fall=.15)
    counter(f, x0 + .12, x1 - .12, 1.0, "#9fe3dc", WHITE)
    lattice = unary_union([LineString([(u, .15), (u + s * .75, .9)]).buffer(.022) for u in np.arange(-w / 2 - .7, w / 2 + .7, .28) for s in (1, -1)])
    mural(f, m, 0, -.012, lattice.intersection(box(-w / 2 + .2, .15, w / 2 - .2, .9)), WHITE)
    fluff = lambda at, r, tint: [kit.ball(at + np.array(d) * r, r * s, tint if i % 2 else shade(tint, .94), "grass" if r > .5 else "canvas", 8, 6)  # noqa: E731
                                 for i, (d, s) in enumerate((((0, 0, 0), 1), ((.55, .3, .2), .7), ((-.5, .35, -.2), .72), ((.1, .75, 0), .7), ((0, .2, -.6), .62)))]
    # The machine: a steel bowl under a dome, a batch still in it.
    c = f.at(m + .35, 1.0, .3)
    kit.block(f, m + .02, m + .68, .07, .95, .62, 1.2, pink, "paint")
    kit.tube(c + f.way(0, .62), c + f.way(0, .62) + UP * .2, .3, .38, STEEL, "chrome", 16)
    fluff(c + f.way(0, .62) + UP * .16, .15, "#ffc1dd")
    for k in range(6):                                                    # sticks of it in the rack, one half eaten on the counter
        p = f.at(x0 + .5 + .24 * k * .9, 1.02, .28)
        if k > 3:
            continue
        kit.tube(p, p + UP * .3, .012, .025, WHITE, sides=6)
        fluff(p + UP * .42, .11, (pink, "#9fd8ff")[k % 2])
    kit.block(f, x0 + .36, x0 + 1.32, 1.0, 1.06, .16, .4, WHITE)
    for k in range(5):                                                   # bags hung along the back
        kit.ball(f.at(x0 + .5 + (w - 1.0) * k / 4, 1.95, 2.2), (.2, .27, .15), (pink, "#9fd8ff", "#fff0a8")[k % 3], "canvas", 8, 6)
        kit.tube(f.at(x0 + .5 + (w - 1.0) * k / 4, 2.2, 2.2), f.at(x0 + .5 + (w - 1.0) * k / 4, 2.4, 2.2), .02, colour=WHITE, sides=4)
    kit.tube(f.at(x0 + .15, 2.4, 2.2), f.at(x1 - .15, 2.4, 2.2), .025, colour=STEEL, sides=6)
    canopy(f, x0 - .1, x1 + .1, 3.15, -.1, .7, (pink, WHITE, "#9fe3dc", WHITE), .3, .4, .24)
    kit.tube(f.at(m + .5, 2.95, 1.1), f.at(m + .5, 4.0, 1.1), .1, .34, CREAM, sides=12)
    fluff(f.at(m + .5, 4.55, 1.1), .72, pink)
    shape = unary_union([oval(.7, .42, -.75, 0), oval(.8, .5), oval(.7, .42, .75, 0)])
    board(f, m - .55, 3.65, .05, shape, WHITE, "#e0458f", None)
    words(f, m - .55, 3.66, .01, "FLUFF LOVE", .36, WHITE, 2.3)
    price(f, x1 - .5, 1.6, .1, ("ON A STICK", "2 TOKENS"), "#e0458f", 4)


# --- Hedges, used here and along the park's edge --------------------------------------------------------
def hedge(f, x0, x1, z0, z1, high, base=0.0, flowers=True, tint="#3f8a3c", step=.45):
    """A clipped hedge: lumpy leaves in front and on top, a plain back."""
    nx, ny = max(1, round((x1 - x0) / step)), max(1, round((high - base) / step))
    nz = max(1, round((z1 - z0) / step))
    grid = {}
    for i in range(nx + 1):
        for j in range(ny + nz + 1):
            u = x0 + (x1 - x0) * i / nx
            y, z = (base + (high - base) * j / ny, z0) if j <= ny else (high, z0 + (z1 - z0) * (j - ny) / nz)
            grid[i, j] = f.at(u + rng.uniform(-.05, .05) * (0 < i < nx), y + rng.uniform(-.05, .06) * (j > 0), z + rng.uniform(-.06, .06))
    for i in range(nx):
        for j in range(ny + nz):
            c = shade(tint, rng.uniform(.86, 1.16))
            kit.quad(grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1], c, "grass", f.way(0, -1) if j < ny else UP)
    for x in (x0, x1):
        kit.quad(f.at(x, base, z0), f.at(x, base, z1), f.at(x, high, z1), f.at(x, high, z0), shade(tint, .85), "grass", f.way(x - (x0 + x1) / 2, 0))
    kit.quad(f.at(x0, base, z1), f.at(x1, base, z1), f.at(x1, high, z1), f.at(x0, high, z1), shade(tint, .8), "grass", f.way(0, 1))
    if flowers:
        for _ in range(int((x1 - x0) * 2.2)):
            kit.ball(f.at(rng.uniform(x0, x1), rng.uniform(base + .3, high), z0 - .02), rng.uniform(.04, .075), rng.choice((PINK, WHITE, "#ff5f7a", YELLOW)), "canvas", 5, 3)


# --- The bandstand -------------------------------------------------------------------------------------
def bandstand():
    """PLAYLAND LIVE: a shell of arches one inside the next, its band gone in the middle of a song."""
    f = Frame(8, 0, 0)                                                 # already faces the players: -z is out of the stage
    kit.extrude(box(1.6, 26.9, 14.4, 31.6), 0, .42, "#16517f", "boards", ("#d9ae78", "planks"), "wood")
    kit.block(f, -6.42, 6.42, .34, .43, 26.86, 26.95, YELLOW)
    for k in range(22):
        bulb(f.at(-6.15 + 12.3 * k / 21, .22, 26.86), .05)
    for k in range(8):
        mural(f, -5.7 + 11.4 * k / 7, .2, 26.885, star(5, .05, .13), CREAM)
    # Four arches, each smaller and further back.
    arches = ((6.45, 28.2, RED), (5.95, 29.1, CREAM), (5.45, 30.0, "#ffb52e"), (4.95, 30.9, TEAL))
    n = 18
    point = lambda r, t: (8 + r * math.cos(t), .42 + r * .84 * math.sin(t))  # noqa: E731
    for i, (r, z, tint) in enumerate(arches):
        back = arches[i + 1][1] if i < 3 else 31.6
        inner = arches[i + 1][0] if i < 3 else 0
        for k in range(n):
            t0, t1 = math.pi * k / n, math.pi * (k + 1) / n
            a, b, m = point(r, t0), point(r, t1), (t0 + t1) / 2
            out = np.array([math.cos(m), math.sin(m), 0])
            kit.quad((*a, z), (*b, z), (*b, back), (*a, back), shade(tint, .92 if k % 2 else 1), "boards", -out)
            c, d = point(r + .28, t0), point(r + .28, t1)
            if i == 0:
                kit.quad((*a, z - .05), (*b, z - .05), (*d, z - .05), (*c, z - .05), YELLOW, "paint", (0, 0, -1))
                kit.quad((*a, z - .05), (*b, z - .05), (*b, z), (*a, z), YELLOW, "paint", -out)
                kit.quad((*c, z - .05), (*d, z - .05), (*d, 31.75), (*c, 31.75), ("#d6413a", "#b9322d")[k % 2], "roofing", out)
                bulb((*point(r + .14, m), z - .09), .07)
            if inner:
                e, g = point(inner, t0), point(inner, t1)
                kit.quad((*a, back), (*b, back), (*g, back), (*e, back), shade(arches[i + 1][2], .8), "boards", (0, 0, -1))
                if k % 2:
                    bulb((*point(inner + .22, m), back - .04), .05)
        if inner:                                                    # the steps between them are solid
            for s in (-1, 1):
                x0, x1 = 8 + s * inner, 8 + s * 6.4
                kit.solid(box(min(x0, x1), back, max(x0, x1), 31.6), .42, 2.2, "wood")
    dome = Polygon([(r * math.cos(t), r * .84 * math.sin(t)) for r in (4.95,) for t in np.linspace(0, math.pi, 19)])
    mural(f, 0, .42, 31.55, dome, "#2b4fa8", "boards")
    mural(f, 0, .42, 31.54, rays(dome, (0, .3), 26), "#3963c8", "boards")
    mural(f, 0, .42, 31.53, rays(Point(0, .3).buffer(2.1, 8).intersection(dome), (0, .3), 26).union(Point(0, .3).buffer(1.25, 8).intersection(dome)), "#ff7fb0", "boards")
    for k in range(13):
        t = math.pi * (k + .7) / 14
        mural(f, 3.9 * math.cos(t), .42 + 3.3 * math.sin(t), 31.52, star(5, .06, .15 + .05 * (k % 3), 90 + 13 * k), "#ffe9a0", "glow")
    words(f, 0, 3.0, 31.5, "THE STALE BREAD BAND", .5, WHITE, 5.6, under=NAVY)
    kit.solid(box(1.6, 31.6, 14.4, 31.85), 0, 6.2, "wood")
    kit.quad((1.3, 0, 31.78), (14.7, 0, 31.78), (14.7, 3.2, 31.78), (1.3, 3.2, 31.78), "#b9322d", "sheet", (0, 0, 1))
    mural(Frame(8, 31.8, math.pi), 0, .42, 0, Polygon([(6.7 * math.cos(t), 5.6 * math.sin(t)) for t in np.linspace(0, math.pi, 19)]), "#b9322d", "sheet")
    # The two towers, rounded toward the crowd.
    for x, name, tint in ((1.0, "TODAY", "#8a4fd3"), (15.0, "LIVE", "#e0458f")):
        plan_ = unary_union([Point(x, 27.0).buffer(.6, 5), box(x - .6, 27.0, x + .6, 32.0)])
        kit.extrude(plan_, 0, 4.4, tint, "boards", ("#d9d2c3", "roofing"), "concrete")
        kit.extrude(plan_.buffer(.05), 0, .45, NAVY, "plaster")
        for y0, y1, out, c in ((2.95, 3.05, .05, YELLOW), (4.3, 4.6, .1, YELLOW), (4.6, 4.7, .16, CREAM)):
            kit.extrude(plan_.buffer(out, 5), y0, y1, c, "paint", under=True)
        kit.ball((x, 4.95, 27.0), .32, YELLOW, sides=10, rings=7)
        for k in range(7):
            t = math.pi + math.pi * k / 6
            bulb((x + .68 * math.cos(t), 4.45, 27.0 + .68 * math.sin(t)), .055)
        g = Frame(x, 26.37, 0)
        shape = pill(.78, 1.5, .08)
        board(g, 0, 1.75, 0, shape, YELLOW, CREAM, None, .06, .05)
        lines = ("TODAY", "11 PUPPETS", "12 THE BAND", "1 SAME BAND", "2 REFUNDS") if name == "TODAY" else ("SOON", "MR WOBBLE", "& HIS 40", "INVISIBLE", "DOGS")
        for k, line in enumerate(lines):
            words(g, 0, 2.28 - .26 * k, -.02, line, .17 if k == 0 else .12, RED if k == 0 else INK, .62, lit=False)
    # The lights over the front, on a truss between the towers.
    chords = [(y, z) for y in (4.75, 5.1) for z in (27.5, 27.85)]
    for y, z in chords:
        kit.tube((1.0, y, z), (15.0, y, z), .03, colour=STEEL, sides=5)
    for k in range(20):
        xa, xb = 1.0 + .7 * k, 1.7 + .7 * k
        for (ya, za), (yb, zb) in (((4.75, 27.5), (5.1, 27.5)), ((4.75, 27.85), (5.1, 27.85)), ((4.75, 27.5), (4.75, 27.85))):
            a, b = ((ya, za), (yb, zb)) if k % 2 else ((yb, zb), (ya, za))
            kit.tube((xa, *a), (xb, *b), .016, colour=STEEL, sides=3, caps=False)
    for x in (1.0, 15.0):
        kit.block(f, x - 8.12, x - 7.88, 4.6, 5.2, 27.45, 27.9, STEEL)
    for k in range(8):
        c = np.array([2.4 + 1.6 * k, 4.55, 27.67])
        aim = np.array([(8 - c[0]) * .12, -.8, .55])
        aim /= np.linalg.norm(aim)
        kit.tube(c + UP * .2, c, .015, colour=INK, sides=4)
        kit.tube(c - aim * .16, c + aim * .2, .1, .14, INK, sides=9)
        kit.tube(c + aim * .2, c + aim * .21, .12, colour=("#ff9cc4", "#ffe08a", "#8fd8ff")[k % 3], material="glow", sides=9)
    # Hung from the truss, clear of the stage by three metres.
    shape = pill(5.6, .95, .2)
    board(f, 0, 5.72, 27.45, shape, YELLOW, NAVY, .36)
    words(f, 0, 5.72, 27.4, "PLAYLAND LIVE", .62, YELLOW, 4.9)
    for x in (-2, 2):
        kit.block(f, x - .04, x + .04, 5.05, 5.4, 27.55, 27.62, STEEL)
    # What the band left: drums on a riser, a bass on its stand, a dropped microphone, keys, and the amps still on.
    kit.tube((8, .42, 30.4), (8, .67, 30.4), 1.35, colour=NAVY, sides=16)
    kit.tube((8, .64, 30.4), (8, .68, 30.4), 1.4, colour=YELLOW, sides=16)
    kit.solid(Point(8, 30.4).buffer(1.35, 3), .42, .68, "wood")

    def drum(x, y, z, r, h, tint, axis=UP):
        a, axis = np.array([x, y, z], float), np.asarray(axis, float)
        kit.tube(a, a + axis * h, r, colour=tint, sides=14)
        for e in (0, h):
            kit.tube(a + axis * (e - .012), a + axis * (e + .012), r * 1.05, colour=STEEL, sides=14)
        kit.tube(a - axis * .016, a + axis * (h + .016), r * .95, colour=CREAM, sides=14)

    red = "#d02c3c"
    drum(8, .98, 29.95, .3, .42, red, (0, 0, 1))
    mural(Frame(8, 29.93, 0), 0, .98, 0, unary_union([oval(.2, .13, 0, .02), box(-.17, -.13, .17, .03)]), "#c98a45")
    drum(7.45, 1.05, 30.3, .19, .16, red)
    drum(8.55, .75, 30.45, .24, .38, red)
    drum(7.8, 1.32, 30.12, .15, .16, red)
    drum(8.2, 1.32, 30.12, .15, .16, red)
    for x, y, z in ((7.0, 1.6, 30.2), (8.95, 1.65, 30.15), (7.0, 1.2, 30.75)):
        kit.tube((x, .68, z), (x, y, z), .014, colour=STEEL, sides=5)
        kit.tube((x, y, z), (x, y + .02, z), .24, .04, "#e8c04a", "chrome", 14)
    kit.tube((8, .68, 30.85), (8, 1.15, 30.85), .03, colour=STEEL, sides=6)
    kit.tube((8, 1.15, 30.85), (8, 1.23, 30.85), .18, colour=INK, sides=12)
    kit.solid(box(7.2, 29.95, 8.8, 30.9), .68, 1.4, "wood")
    for x, z, a in ((8.9, 29.2, .5), (7.2, 28.9, 2.1)):                  # the sticks, where they were thrown
        kit.tube((x, .435, z), (x + .3 * math.cos(a), .435, z + .3 * math.sin(a)), .011, colour=WOOD, sides=5)
    for x, tint in ((5.6, INK), (10.4, INK)):
        g = Frame(x, 30.75, .12 if x < 8 else -.12, .42)
        kit.block(g, -.42, .42, 0, .75, -.2, .2, tint, "paint", "wood")
        kit.block(g, -.37, .37, .05, .58, -.215, -.2, "#6b6257", "carpet")
        kit.block(g, -.37, .37, .62, .71, -.215, -.2, STEEL)
        bulb(g.at(.3, .665, -.22), .018, "#ff4a3a")
        kit.block(g, -.38, .38, .75, 1.05, -.17, .17, tint)
        for k in range(5):
            kit.ball(g.at(-.25 + .12 * k, .9, -.18), .022, WHITE, sides=5, rings=3)
    # Keys, on a crossed stand.
    g = Frame(11.3, 29.5, -.55, .42)
    for s in (-1, 1):
        kit.tube(g.at(-.45 * s, 0, 0), g.at(.45 * s, .82, 0), .02, colour=INK, sides=5)
    kit.block(g, -.68, .68, .82, .93, -.17, .17, RED)
    kit.block(g, -.62, .62, .93, .94, .0, .15, WHITE)
    for k in range(14):
        if k % 7 not in (2, 6):
            kit.block(g, -.56 + .085 * k, -.52 + .085 * k, .94, .955, .0, .09, INK)
    kit.hull([g.at(x, y, z) for x in (-.68, .68) for y in (0, .94) for z in (-.17, .17)], "wood")
    # A guitar propped on its stand, another laid down.
    body = unary_union([oval(.2, .17, 0, .17), oval(.15, .13, 0, .38)])
    neck = box(-.025, .4, .025, 1.05).union(box(-.045, 1.0, .045, 1.16))
    g = Frame(4.7, 29.4, -.25, .5)
    for shape, tint, d in ((body, TEAL, .05), (neck, DARKWOOD, .03)):
        kit.plate(shape, g.at(0, 0, -.02), g.way(-1, 0), np.array([0, .97, 0]) + g.way(0, .22), tint, depth=d)
    for s in (-1, 1):
        kit.tube(g.at(.16 * s, -.08, -.08), g.at(0, .5, .16), .012, colour=INK, sides=4)
    kit.plate(body, (10.0, .47, 28.7), (.8, 0, .6), (.6, 0, -.8), YELLOW, depth=.05)
    kit.plate(neck, (10.0, .475, 28.7), (.8, 0, .6), (.6, 0, -.8), DARKWOOD, depth=.03)
    # Microphones: two up, one knocked over.
    for x, z in ((6.4, 28.6), (9.0, 28.5)):
        kit.tube((x, .42, z), (x, .45, z), .15, colour=INK, sides=10)
        kit.tube((x, .45, z), (x, 1.75, z), .012, colour=STEEL, sides=5)
        kit.ball((x, 1.8, z - .03), .04, INK, sides=7, rings=5)
    kit.tube((3.5, .46, 28.4), (4.7, .5, 28.0), .012, colour=STEEL, sides=5)
    kit.tube((3.5, .44, 28.4), (3.45, .6, 28.42), .15, colour=INK, sides=10)
    kit.ball((4.75, .47, 27.98), .04, INK, sides=7, rings=5)
    for a, b in (((6.4, 28.6), (5.7, 30.4)), ((9.0, 28.5), (10.2, 30.4)), ((4.7, 28.0), (5.4, 30.4))):     # leads
        a, b = np.array(a), np.array(b)
        line = [a + (b - a) * t + np.array([math.sin(t * 9) * .18, 0]) * (t * (1 - t) * 4) for t in np.linspace(0, 1, 9)]
        for p, q in zip(line, line[1:]):
            kit.tube((p[0], .43, p[1]), (q[0], .43, q[1]), .01, colour=INK, sides=3, caps=False)
    # Speakers stood against the towers.
    for x, s in ((2.05, 1), (13.95, -1)):
        g = Frame(x, 28.0, .15 * s, .42)
        for y, h in ((0, 1.05), (1.05, 1.05), (2.1, .55)):
            kit.block(g, -.36, .36, y, y + h - .02, -.32, .32, "#24262c", "paint")
            kit.block(g, -.31, .31, y + .05, y + h - .07, -.335, -.32, "#3a3d45", "carpet")
            if h > 1:
                for yy, r in ((.32, .23), (.75, .16)):
                    kit.tube(g.at(0, y + yy, -.34), g.at(0, y + yy, -.355), r, r * .9, "#15161a", sides=14)
                    kit.ball(g.at(0, y + yy, -.345), (r * .35, r * .35, .04), STEEL, sides=8, rings=4)
        kit.hull([g.at(a, y, z) for a in (-.36, .36) for y in (0, 2.65) for z in (-.32, .32)], "wood")
    lamp("Midway", (8, 4.4, 29.3), "#ffd9b8", 2.2, 7)


# --- The Spin Cycle ----------------------------------------------------------------------------------------
def swings():
    """SPIN CYCLE, the chair swings, stopped part way down."""
    cx, cz = plan.SWINGS
    c = np.array([cx, 0, cz])
    way = lambda t: np.array([math.cos(t), 0, math.sin(t)])  # noqa: E731
    turned = lambda t, r, y=0.0: Frame(cx + r * math.cos(t), cz + r * math.sin(t), t + math.pi / 2, y)  # noqa: E731  (-z points out)
    gate_at = -.15                                                              # toward the arcade
    deck = Point(cx, cz).buffer(3.6, 8)
    kit.extrude(deck, 0, .95, "#187f8f", "boards", ("#d9ae78", "planks"), "wood")
    kit.extrude(Point(cx, cz).buffer(3.66, 8), .84, .97, YELLOW, "paint", under=True)
    kit.flat(Point(cx, cz).buffer(3.5, 8), .975, "#d9ae78", "planks")
    kit.extrude(Point(cx, cz).buffer(3.68, 8), 0, .14, NAVY, "paint")
    n = 32
    for k in range(n):
        t = math.tau * (k + .5) / n
        g = turned(t, 3.585)
        if abs((t - gate_at + math.pi) % math.tau - math.pi) < .22:
            continue
        mural(g, 0, .16, 0, arch(.44, .3, .2), (CREAM, "#ff7a59")[k % 2])
        if k % 2:
            bulb(g.at(0, .42, -.03), .06)
    # The way up is shut: steps set into the drum behind a gate.
    g = turned(gate_at, 3.6)
    kit.block(g, -.7, .7, .0, .97, -.05, .06, "#0f4c57", "boards")
    for k in range(4):
        kit.block(g, -.6, .6, .2 * k + .04, .2 * k + .18, -.1 + .03 * k, .02, STEEL)
    # The fence round the deck: nobody climbs onto it.
    m, posts = 24, []
    for k in range(m + 1):
        posts.append(c + way(gate_at + math.tau * k / m) * 3.48 + UP * .97)
    for k, (a, b) in enumerate(zip(posts, posts[1:])):
        for h, r in ((1.12, .03), (.12, .02)):
            kit.tube(a + UP * h, b + UP * h, r, colour=WHITE, sides=6, caps=False)
        kit.tube(a, a + UP * 1.15, .035, colour=YELLOW, sides=6)
        for j in range(1, 5):
            p = a + (b - a) * j / 5
            kit.tube(p + UP * .12, p + UP * 1.12, .012, colour=WHITE, sides=4, caps=False)
        side = way(gate_at + math.tau * (k + .5) / m) * .06
        kit.hull([p + s + h for p in (a, b) for s in (side, -side) for h in (0 * UP, UP * 1.15)], "body")
    # The tower: a base with painted panels, a middle that turns, and a neck.
    for y0, y1, r0, r1, tint in ((.97, 1.25, 1.55, 1.5, NAVY), (1.25, 2.7, 1.38, 1.34, CREAM), (2.7, 2.9, 1.5, 1.5, YELLOW), (2.9, 4.9, 1.2, 1.1, "#e8413c"),
                                 (4.9, 5.1, 1.28, 1.28, YELLOW), (5.1, 6.9, .95, .9, CREAM)):
        kit.tube(c + UP * y0, c + UP * y1, r0, r1, tint, sides=20)
    kit.solid(Point(cx, cz).buffer(1.45, 3), .97, 7.4, "wood")
    for k in range(10):
        t = math.tau * k / 10
        g = turned(t, 1.375)
        mural(g, 0, 1.36, 0, arch(.62, .85, .28), (TEAL, "#ff8fb8", "#ffb52e", "#5aa9ec", "#a77be0")[k % 5])
        (mural(g, 0, 1.95, -.012, star(8, .13, .26, 90 + 5 * k), WHITE) if k % 2 else mural(g, 0, 1.7, -.012, duck_shape(.42) if k % 4 else oval(.17, .24, 0, .25), YELLOW))
        g = turned(t + .31, 1.17)
        mural(g, 0, 3.9, 0, oval(.2, .62), YELLOW)
        mural(g, 0, 3.9, -.015, oval(.14, .54), "#dff4ff", "chrome")
        g = turned(t, .945)
        if k % 2:
            mural(g, 0, 6.0, 0, oval(.13, .6), RED)
        for y, r in ((2.8, 1.53), (5.0, 1.31)):
            bulb(c + way(t) * r + UP * y, .055)
    # The top: a ring of painted boards round a canvas roof, with ribs and lamps beneath.
    R, y = 5.2, 6.75
    sides = 16
    skirt = unary_union([box(-1.03, 0, 1.03, .95), affinity.scale(Point(0, 0).buffer(1.03, 5), 1, .32)])
    for k in range(sides):
        t = math.tau * (k + .5) / sides
        g = turned(t, R * math.cos(math.pi / sides), y)
        tint = (RED, TEAL, YELLOW, "#5aa9ec")[k % 4]
        mural(g, 0, 0, 0, skirt, tint, "paint", .07)
        mural(g, 0, 0, -.012, skirt.difference(skirt.buffer(-.07)), CREAM)
        if k % 2:
            mural(g, 0, .42, -.02, oval(.5, .3), CREAM)
            mural(g, 0, .42, -.03, oval(.42, .23), "#dff4ff", "chrome")
        else:
            mural(g, 0, .42, -.02, star(8, .17, .33), CREAM)
        for x in (-.95, 0):
            bulb(g.at(x, .98, -.02), .065)
        kit.tube(c + way(t) * .9 + UP * 6.9, c + way(t) * 5.0 + UP * 6.95, .05, colour=WHITE, sides=5)
        a, b = (c + way(math.tau * j / sides) * 5.05 + UP * 7.05 for j in (k, k + 1))
        in_a, in_b = (c + way(math.tau * j / sides) * .9 + UP * 7.25 for j in (k, k + 1))
        kit.quad(a, b, in_b, in_a, (CREAM, "#ffd98a")[k % 2], "canvas", -UP)
        if k % 2 == 0:
            bulb(c + way(t) * 3.2 + UP * 7.0, .07)
    kit.cone((cx, cz), 7.68, 9.2, 5.25, 1.15, ("#ff6a4d", CREAM), sides=32)
    kit.tube(c + UP * 9.1, c + UP * 9.75, 1.15, 1.15, TEAL, sides=16)
    for k in range(8):
        bulb(c + way(math.tau * k / 8) * 1.18 + UP * 9.42, .08)
    kit.cone((cx, cz), 9.75, 10.7, 1.4, .06, ("#ff6a4d", CREAM), sides=16)
    kit.tube(c + UP * 10.6, c + UP * 12.0, .035, colour=YELLOW, sides=6)
    tri(c + UP * 12, c + UP * 11.4, c + UP * 11.72 + np.array([1.1, 0, .35]), (0, 0, 1), RED)
    kit.ball(c + UP * 12.05, .1, YELLOW, sides=8, rings=5)
    for t in (.35, 2.5, 4.55):
        g = turned(t, R * math.cos(math.pi / sides) + .12, 8.35)
        shape = pill(3.0, .8)
        board(g, 0, 0, 0, shape, YELLOW, NAVY, .33)
        words(g, 0, 0, -.05, "SPIN CYCLE", .5, YELLOW, 2.4)
        for x in (-1, 1):
            kit.tube(g.at(x, -.3, .1), g.at(x, -.6, .3), .03, colour=WHITE, sides=5)
    # The chairs, hanging still, high enough to walk under.
    for ring_, r, count, seat in ((0, 4.6, 16, 3.05), (1, 3.55, 10, 3.0)):
        for k in range(count):
            t = math.tau * (k + .5 * ring_) / count
            d, s = way(t), way(t + math.pi / 2)
            top, low = c + d * r + UP * 6.95, c + d * r + UP * (seat + .02 * (k % 3))
            for e in (-.22, .22):
                kit.tube(top + s * e * .8, low + s * e + UP * .5, .012, colour=STEEL, sides=3, caps=False)
            place("Midway", "swing_seat", low, math.degrees(math.atan2(s[0], s[2])), None)
    # Its sign on the ground and the rules.
    lamp("Midway", (cx + 2.6, 6.2, cz + 1.2), "#ffe2b0", 1.4, 6)


# --- The shops on the Midway's near side ---------------------------------------------------------------------
def side_of(mass, near):
    """The frame along the side of a building nearest a point, facing out, and its length."""
    ring = list(mass.exterior.coords)
    a, b = min(zip(ring, ring[1:]), key=lambda e: LineString(e).distance(Point(near)) + .001 * abs(math.dist(*e) - 5))
    m, n = (np.array(a) + b) / 2, np.array([b[1] - a[1], a[0] - b[0]]) / math.dist(a, b)
    return edge_frame(a, b, m + n if not mass.contains(Point(m + n * .05)) else m - n)


def shell(mass, high, colour, material, holes, base, trim, roof="#b8b2a6", parapet=.55):
    """A building with rooms cut into its sides to look into. `holes`: (frame, x0, x1, y0, y1, depth, colour inside)."""
    levels = sorted({0, high, *(y for h in holes for y in h[3:5])})
    for y0, y1 in zip(levels, levels[1:]):
        cut = [h[0].area(h[1], h[2], -.2, h[5]) for h in holes if h[3] <= y0 and h[4] >= y1]
        rest = mass.difference(unary_union(cut)) if cut else mass
        kit.extrude(rest, y0, y1, colour, material, ("#e9dcc6", "planks") if y1 < high else (roof, "roofing"), under=y0 > 0)
        kit.solid(rest, y0, y1, "concrete")
    for f, x0, x1, y0, y1, deep, tint in holes:
        kit.block(f, x0, x1, y0, y1, deep - .03, deep + .01, tint, "plaster")
        for x in (x0, x1):
            kit.block(f, x - .012, x + .012, y0, y1, .12, deep, shade(tint, .9), "plaster")
        kit.block(f, x0, x1, y1 - .02, y1 + .01, .12, deep, WHITE, "plaster")
    doors = [h[0].area(h[1], h[2], -.4, .4) for h in holes if h[3] == 0]
    kit.extrude(mass.buffer(.05, join_style="mitre").difference(unary_union(doors)), 0, .5, base, "plaster")
    kit.extrude(mass.difference(mass.buffer(-.28, join_style="mitre")), high, high + parapet, colour, material)
    for y0, y1, out in ((high - .22, high - .06, .08), (high + parapet, high + parapet + .1, .1)):
        kit.extrude(mass.buffer(out, join_style="mitre").difference(mass.buffer(-.34, join_style="mitre") if y0 > high else Polygon()), y0, y1, trim, "paint", under=True)
    kit.solid(mass, high, high + parapet, "concrete")
    kit.solid(mass, high + parapet, 12, "body")


def window(f, x0, x1, y0, y1, trim, panes=3, bars=1, sill=True, solid=True):
    """A frame, bars, and glass over a hole."""
    for a, b, c, d in ((x0 - .12, x0, y0 - .1, y1 + .14), (x1, x1 + .12, y0 - .1, y1 + .14), (x0 - .12, x1 + .12, y1, y1 + .14), (x0 - .12, x1 + .12, y0 - .12, y0)):
        kit.block(f, a, b, c, d, -.08, .12, trim)
    if sill:
        kit.block(f, x0 - .2, x1 + .2, y0 - .16, y0 - .08, -.16, .05, WHITE)
    for k in range(1, panes):
        x = x0 + (x1 - x0) * k / panes
        kit.block(f, x - .025, x + .025, y0, y1, -.02, .07, trim)
    for k in range(bars):
        y = y1 - .5 * (k + 1)
        kit.block(f, x0, x1, y - .025, y + .025, -.02, .07, trim)
    kit.quad(f.at(x0, y0, .04), f.at(x1, y0, .04), f.at(x1, y1, .04), f.at(x0, y1, .04), "#e6f4ff", "glass", f.way(0, -1))
    if solid:
        kit.hull([f.at(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (.0, .08)], "glass")


def door(f, x, colour, trim, wide=1.15, high=2.3, note=None):
    """A shut shop door in its frame, with a step."""
    w = wide / 2
    kit.block(f, x - w, x + w, 0, high, .1, .18, colour, "boards", "wood")
    kit.block(f, x - w + .16, x + w - .16, 1.0, high - .18, .085, .11, "#9ccfe4", "window")
    kit.block(f, x - w + .16, x + w - .16, .2, .82, .07, .11, shade(colour, .85), "boards")
    for a, b in ((x - w - .14, x - w), (x + w, x + w + .14)):
        kit.block(f, a, b, 0, high + .14, -.07, .18, trim)
    kit.block(f, x - w - .2, x + w + .2, high, high + .18, -.12, .18, trim)
    kit.block(f, x - w - .1, x + w + .1, 0, .05, -.2, .12, "#a9a294", "concrete")
    kit.tube(f.at(x + w - .1, 1.0, .06), f.at(x + w - .1, 1.32, .06), .018, colour="#e8c04a", material="chrome", sides=6)
    if note:
        mural(f, x - .02, 1.62, .07, affinity.rotate(pill(.5, .3, .02), 5), CREAM, depth=.01)
        for k, line in enumerate(note):
            words(f, x - .02, 1.69 - .14 * k, .055, line, .085, RED, .42, 5, lit=False)


def roof_kit(mass, high, seed):
    """What stands on a flat roof: a plant box, a vent, a hatch, a run of pipe."""
    r, inside = random.Random(seed), mass.buffer(-1.0)
    if inside.is_empty:
        return
    c = np.array(inside.representative_point().coords[0])
    f = Frame(*c, r.random() * .4, high)
    kit.block(f, -.55, .55, .12, .95, -.4, .4, "#d5d9db", "sheet")
    for x in (-.45, .45):
        kit.block(f, x - .06, x + .06, 0, .12, -.4, .4, INK)
    kit.tube(f.at(0, .95, 0), f.at(0, .99, 0), .3, colour=INK, sides=12)
    for k in range(4):
        kit.block(f, -.5, .5, .25 + .15 * k, .3 + .15 * k, -.42, -.4, "#aab2b8")
    for dx, dz, h in ((-1.6, .5, .7), (1.5, -.6, .5)):
        p = f.at(dx, 0, dz)
        if mass.buffer(-.5).contains(Point(p[0], p[2])):
            kit.tube(p, p + UP * h, .13, colour=STEEL, sides=8)
            kit.tube(p + UP * h, p + UP * (h + .16), .24, .05, STEEL, sides=8)


def corners(mass, high, colour, wide=.16):
    for x, z in list(mass.exterior.coords)[:-1]:
        kit.extrude(box(x - wide, z - wide, x + wide, z + wide).intersection(mass.buffer(.06, join_style="mitre")), .5, high - .22, colour, "paint")


def teddy_prizes():
    """TEDDY PRIZES: a window full of bears with a giant in the middle, and the biggest one on the roof."""
    mass, high, coral, honey = mass_at(-14.5, 24.5).simplify(.3), 4.7, "#f0604f", "#ffce54"
    a, la = side_of(mass, (-18.5, 27.3))                                          # the long front on the Midway
    b, lb = side_of(mass, (-12.1, 28.2))                                          # the end by the food terrace's stair
    c, lc = side_of(mass, (-22.0, 24.0))                                          # toward the swings
    ax0, ax1, dx = -la / 2 + .55, la / 2 - 2.35, la / 2 - 1.3
    bx0, bx1 = -lb / 2 + .55, lb / 2 - .55
    holes = [(a, ax0, ax1, .55, 2.75, 1.5, "#ffe3b0"), (a, dx - .575, dx + .575, 0, 2.3, .18, coral), (b, bx0, bx1, .55, 2.75, 1.3, "#bfe6ee")]
    shell(mass, high, coral, "boards", holes, "#9b2f35", honey)
    corners(mass, high, CREAM)
    window(a, ax0, ax1, .55, 2.75, CREAM, 4)
    window(b, bx0, bx1, .55, 2.75, CREAM, 3)
    door(a, dx, TEAL, CREAM, note=("BACK IN", "5 MINS"))
    # The long window: a stepped stand of bears about the giant.
    mid = (ax0 + ax1) / 2
    mural(a, mid, .55, 1.45, rays(box(ax0 - mid + .05, 0, ax1 - mid - .05, 2.15), (0, .3), 20), "#ffc36b")
    for y0, y1, z in ((.55, .78, .85), (.78, 1.2, 1.12)):
        for u0, u1 in ((ax0, mid - .95), (mid + .95, ax1)):
            kit.block(a, u0, u1, .55, y1, z, 1.46, "#d8485c" if y1 > 1 else "#ef7f8d", "carpet")
    put(a, "teddy_giant", mid, .55, .85, 6)
    k = 0
    for u0, u1 in ((ax0, mid - .95), (mid + .95, ax1)):
        for y, z, n in ((.55, .5, 3), (.78, .98, 2), (1.2, 1.3, 3)):
            for i in range(n):
                put(a, BEARS[(k * 3 + k // 4) % 4], u0 + (u1 - u0) * (i + .5) / n, y, z, rng.uniform(-20, 20))
                k += 1
    words(a, mid, 2.5, .1, "WIN ONE  ·  HUG ONE  ·  KEEP ONE", .16, RED, ax1 - ax0 - .4, lit=False)
    # The end window: a bears' picnic.
    kit.block(b, bx0, bx1, .55, .57, .12, 1.28, "#7fc25f", "carpet")
    kit.block(b, -.55, .55, .57, .585, .35, 1.0, WHITE, "canvas")
    for i in range(4):
        kit.block(b, -.55 + .3 * i, -.4 + .3 * i, .585, .59, .35, 1.0, RED, "canvas")
    for x, z, t, name in ((-1.0, .6, -60, 0), (-.35, 1.12, 10, 1), (.45, 1.12, -15, 3), (1.05, .65, 65, 2)):
        put(b, BEARS[name], x, .57, z, t)
    kit.tube(b.at(0, .59, .65), b.at(0, .75, .65), .1, .13, "#b98a55", "planks", 10)
    for y, z, r in ((2.2, 1.27, .28), (1.95, 1.265, .2)):
        mural(b, -1.0 + r, y, z, unary_union([oval(r * 1.6, r * .6), oval(r, r * .8, .1, .1)]), WHITE)
    lamp("Midway", a.at(mid, 2.55, .75), "#ffe0b0", 1.6, 3.2)
    lamp("Midway", b.at(0, 2.55, .7), "#ffe8c8", 1.2, 2.8)
    canopy(a, -la / 2 + .3, dx - .85, 3.5, -.03, .8, (honey, WHITE), .4, .45, .3)
    canopy(b, -lb / 2 + .3, lb / 2 - .3, 3.5, -.03, .8, (TEAL, WHITE), .4, .45, .3)
    # Names: letters over the front, a bear's face on the end, and paw prints toward the swings.
    s = arch(5.2, .8, .42)
    board(a, -.2, high - .72, -.16, s, honey, "#8c2740", .33)
    words(a, -.2, high - .17, -.21, "TEDDY PRIZES", .66, honey, 4.5, under="#4a1022")
    for at, frame, y, size in ((0, b, high + .3, .85), (0, c, 2.9, .9)):
        mural(frame, at, y, -.1, bear_shape(size * 1.5), "#a4683a", depth=.12)
        mural(frame, at, y - .12, -.115, oval(size * .33, size * .25), "#f0d3a6")
        mural(frame, at, y - .02, -.125, oval(size * .1, size * .07), INK)
        for q in (-1, 1):
            mural(frame, at + q * size * .27, y + .18, -.115, oval(size * .06, size * .08), INK)
            mural(frame, at + q * size * .57, y + size * .57, -.115, oval(size * .13, size * .13), "#f0b8a0")
    words(c, 0, 1.85, -.02, "PRIZES THIS WAY", .34, CREAM, lc - 1.2, lit=False)
    paw = unary_union([oval(.13, .1), *[oval(.045, .055, .13 * math.cos(q), .13 * math.sin(q) + .02) for q in (.5, 1.2, 1.95, 2.65)]])
    for i in range(5):
        mural(c, 1.5 - .75 * i, 1.2 + .12 * (i % 2), -.02, affinity.rotate(paw, -80), honey)
    for frame, xs, y in ((a, (-la / 2 + .2, dx + .85), 2.9), (b, (-lb / 2 + .2, lb / 2 - .2), 2.9)):
        for x in xs:
            put(frame, "lantern_wall", x, y - .5, -.02)
    # The roof: the biggest bear sits on the corner over the lane and waves everyone in.
    out = a.at(-la / 2 + 1.9, high, 1.4)
    kit.tube(out, out + UP * .5, 1.15, 1.05, honey, sides=16)
    put(a, "teddy_giant", -la / 2 + 1.9, high + .5, 1.4, -14, scale=2.2)
    kit.block(a, -.4, 2.6, high, high + .09, 2.2, 3.4, "#aab2b8", "paint")
    roof_kit(mass, high, 3)
    kit.tube(c.at(lc / 2 - .5, 0, -.06), c.at(lc / 2 - .5, high - .2, -.06), .05, colour=CREAM, sides=8)


def hat_shop():
    """HATS OFF: party hats, propeller hats, and one far too big for anybody."""
    mass, high, blue, sun = mass_at(22, 24.5).simplify(.3), 4.3, "#3f7fe0", "#ffd23f"
    a, la = side_of(mass, (20.6, 24.9))
    c, lc = side_of(mass, (24.4, 25.0))
    x0, x1, dx = -la / 2 + 1.0, la / 2 - 3.0, la / 2 - 2.0
    deep = .62
    holes = [(a, x0, x1, .7, 2.6, deep, "#fff0c4"), (a, dx - .575, dx + .575, 0, 2.3, .18, blue)]
    shell(mass, high, blue, "plaster", holes, NAVY, sun)
    window(a, x0, x1, .7, 2.6, sun, 3)
    door(a, dx, RED, sun, note=("GONE TO", "LUNCH"))
    k = 0
    for y in (.7, 1.42):
        if y > .7:
            kit.block(a, x0, x1, y - .05, y, .2, deep - .03, WHITE)
        for i in range(5):
            p, tint = a.at(x0 + (x1 - x0) * (i + .5) / 5, y, .38), (RED, TEAL, YELLOW, PINK, PURPLE, GREEN)[k % 6]
            if k % 3 == 0:                                                        # a cone with a bobble
                kit.tube(p, p + UP * .42, .15, .01, tint, sides=10)
                kit.ball(p + UP * .44, .05, WHITE, sides=6, rings=4)
            elif k % 3 == 1:                                                     # a top hat
                kit.tube(p, p + UP * .025, .23, colour=tint, sides=12)
                kit.tube(p + UP * .025, p + UP * .3, .13, .15, tint, sides=12)
                kit.tube(p + UP * .03, p + UP * .09, .14, colour=WHITE, sides=12)
            else:                                                                # a propeller
                kit.ball(p + UP * .02, (.17, .15, .17), tint, sides=10, rings=6)
                kit.tube(p + UP * .16, p + UP * .24, .012, colour=INK, sides=4)
                kit.block(Frame(p[0], p[2], .7 * k, p[1]), -.16, .16, .23, .25, -.03, .03, YELLOW)
            k += 1
    canopy(a, x0 - .35, x1 + .35, 3.3, -.03, .75, (sun, WHITE, RED, WHITE), .38, .4, .28)
    s = pill(3.9, .85, .15)
    board(a, -.25, high + .02, -.12, s, sun, NAVY, .34)
    words(a, -.25, high + .02, -.17, "HATS OFF", .62, sun, 3.3)
    # The hat on the roof, tipped at the lane.
    t = a.at(la / 2 - 2.0, high + .3, .95)
    lean = UP * .97 - a.way(0, 1) * .16 + a.way(.18, 0)
    lean /= np.linalg.norm(lean)
    kit.tube(t, t + lean * .1, 1.3, 1.3, RED, sides=20)
    kit.tube(t + lean * .1, t + lean * 1.55, .8, .92, RED, sides=20)
    kit.tube(t + lean * .12, t + lean * .5, .83, .84, sun, sides=20)
    kit.tube(t + lean * .3 - a.way(0, .86), t + lean * 1.9 - a.way(.35, .8), .02, colour=WHITE, sides=5)
    kit.ball(t + lean * 1.95 - a.way(.36, .8), (.1, .32, .22), TEAL, sides=8, rings=6)
    for x, y, tint in ((-.9, 1.75, "#ffe08a"), (.55, 1.65, "#ff9cc4")):             # posters on the end wall
        poster = affinity.rotate(box(-.45, -.65, .45, .65), 2 if x < 0 else -3)
        mural(c, x, y, -.03, poster, tint, depth=.02)
        mural(c, x, y + .12, -.04, Polygon([(-.25, 0), (.25, 0), (0, .45)]), RED if x < 0 else BLUE)
        words(c, x, y - .28, -.045, "ONE SIZE" if x < 0 else "BIG HEADS", .15, INK, .75, lit=False)
        words(c, x, y - .47, -.045, "FITS NONE" if x < 0 else "WELCOME", .15, INK, .75, lit=False)
    kit.tube(c.at(lc / 2 - .25, 0, -.06), c.at(lc / 2 - .25, high - .2, -.06), .05, colour=WHITE, sides=8)
    roof_kit(mass, high, 5)


def lemon_stand():
    """LEMON AID: a small round-shouldered kiosk under a lemon the size of a car."""
    mass, high, green, zest = mass_at(30, 25).simplify(.3), 3.5, "#2fa36b", "#ffe04a"
    a, la = side_of(mass, (28.9, 26.7))
    b, lb = side_of(mass, (31.4, 25.3))
    c, lc = side_of(mass, (27.8, 25.0))
    holes = [(c, -lc / 2 + .45, lc / 2 - .45, 1.05, 2.45, .9, "#fff6d0"), (b, -lb / 2 + .5, lb / 2 - .5, 1.05, 2.45, .7, "#fff6d0")]
    shell(mass, high, "#fff3c2", "tiles", holes, green, green, parapet=.3)
    for f, wide in ((c, lc), (b, lb)):
        for x in (-wide / 2 + .45, wide / 2 - .45):
            kit.block(f, x - .07, x + .07, 1.05, 2.55, -.06, .1, green)
        kit.block(f, -wide / 2 + .3, wide / 2 - .3, .97, 1.05, -.3, .3, WHITE)
        kit.block(f, -wide / 2 + .3, wide / 2 - .3, 2.45, 2.6, -.08, .1, green)
        canopy(f, -wide / 2 + .15, wide / 2 - .15, 3.15, -.03, .7, (zest, green), .28, .36, .24)
        for k in range(3):                                                        # a jug, cups, and a bowl of lemons
            p = f.at(-.5 + .28 * k, 1.05, .02)
            kit.tube(p, p + UP * .13, .035, .045, (WHITE, "#ffd9e6", WHITE)[k], sides=8)
        p = f.at(.45, 1.05, .1)
        kit.tube(p, p + UP * .24, .09, .08, "#fff0a0", sides=10)
        for k in range(5):
            kit.ball(f.at(.75 + .1 * (k % 3), 1.1 + .08 * (k // 3), .05 + .08 * (k % 2)), (.06, .05, .05), zest, sides=6, rings=4)
    kit.block(c, -.9, .9, 1.7, 1.74, .55, .85, WHITE)
    for k in range(7):
        kit.tube(c.at(-.8 + .26 * k, 1.74, .7), c.at(-.8 + .26 * k, 1.98, .7), .06, .05, (zest, "#ff9cc4", "#c8ec7a")[k % 3], sides=8)
    slice_ = Point(0, 0).buffer(.62, 6)
    mural(a, 0, 1.7, -.05, slice_, zest, depth=.06)
    mural(a, 0, 1.7, -.06, slice_.buffer(-.07), "#fff9d8")
    mural(a, 0, 1.7, -.07, unary_union([Polygon([(.06 * math.cos(t), .06 * math.sin(t)), (.47 * math.cos(t - .3), .47 * math.sin(t - .3)), (.5 * math.cos(t), .5 * math.sin(t)), (.47 * math.cos(t + .3), .47 * math.sin(t + .3))]) for t in np.arange(8) * math.tau / 8]), zest)
    mid = np.array(mass.centroid.coords[0])
    top = np.array([mid[0], high + 1.25, mid[1]])
    lean = np.array([[math.cos(.25), -math.sin(.25), 0], [math.sin(.25), math.cos(.25), 0], [0, 0, 1]])
    kit.tube((mid[0], high, mid[1]), (mid[0], high + .45, mid[1]), 1.0, .8, green, sides=14)
    kit.ball(top, (1.6, 1.08, 1.08), zest, sides=18, rings=12, turn=lean)
    for s in (-1, 1):
        kit.ball(top + lean @ np.array([1.6 * s, 0, 0]), (.3, .24, .24), shade(zest, .96), sides=8, rings=6, turn=lean)
    for s, t in ((1, .5), (-1, .3)):
        leaf = affinity.rotate(oval(.6, .2, .6, 0), 25)
        for q in (1, -1):
            kit.plate(leaf, top + lean @ np.array([1.75, .1, 0]), np.array([.2 * s * q, 0, .98 * q]), np.array([.4, .9, 0]), green, "canvas")
    for f, wide in ((c, lc), (b, lb)):
        board(f, 0, high + .1, -.12, pill(min(wide - .3, 2.9), .62, .2), green, WHITE, None)
        words(f, 0, high + .1, -.15, "LEMON AID", .4, green, min(wide - .8, 2.3), lit=False)
    lamp("Midway", c.at(0, 2.3, .45), "#fff0c0", .9, 2.4)


# --- What stands on the lane itself: all of it along the edges ----------------------------------------------
def lane():
    bunting([((-22, 27.5), (-19.5, 33.4)), ((-9.5, 27.6), (-8, 33.6)), ((17.5, 24.0), (20, 32.2)), ((27.6, 26.4), (27.4, 32.6))])
    place("Midway", "park_bin_blue", (-23.0, 0, 26.6), 160, "metal")
    place("Midway", "teddy_pink", (-15.9, 0, 28.75), 200, None)                       # dropped outside the prize shop
    place("Midway", "food_litter", (-3.2, 0, 32.1), 30, None)
    place("Midway", "park_bin_red", (16.9, 0, 23.0), 215, "metal")
    place("Midway", "park_bench", (-39.3, 0, 21.8), 90, "wood")


def build():
    bandstand()
    swings()
    teddy_prizes()
    hat_shop()
    lemon_stand()
    lane()
