"""The Bumper Car Hospital: the workshop where the park mends its bumper cars, its gantry, and the
staff yard Red starts in.

The cars are its patients. They come in under the gantry, are stripped down by the north wall, go up on
the lift, are painted in the south-west corner, and wait in bright rows by the east door. Lengths inside
are in the workshop's own frame: x -9.5 to 9.5, z -7.5 (Service Road) to 7.5."""

import math
import random

import numpy as np
import shapely.affinity
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from playland.common import *  # noqa: F403
from playland.common import kit, lamp, place, plan, prop_box  # noqa: F401

rng = random.Random(5)
F = workshop
HX, HZ = plan.workshop.half
THICK = 0.4
EAVE, RIDGE, VALLEY = 6.2, 7.9, 6.3     # a saw-tooth roof: three teeth, upright to the north
TEETH = (-7.5, -2.5, 2.5)
FRAMES = (-6.0, 0.2, 5.6)               # the steel frames, clear of every door
SKY, BRICK, ROOF, INK, CORAL = "#56b4f2", "#d9775a", "#ea4f45", "#22262c", "#ff7a66"
SOFT, DADO = "#f3efe2", "#23a596"
TURN = math.degrees(plan.workshop.yaw)
OUTWARD = {"n": (0, -1), "s": (0, 1), "w": (-1, 0), "e": (1, 0)}


# --- Working on a wall --------------------------------------------------------------------------------
def on(side, u, v, d=0.0, inside=False):
    """The point `u` along a wall and `v` up it, `d` proud of its outer (or inner) face."""
    nx, nz = OUTWARD[side]
    reach = (HX if nx else HZ) + (-THICK - d if inside else d)
    return F.at(nx * reach if nx else u, v, nz * reach if nz else u)


def face(side, shape, colour, material="paint", d=0.0, inside=False, depth=0.0):
    """A flat shape in (along the wall, up) on a wall's outer or inner face."""
    nx, nz = OUTWARD[side]
    out = F.way(nx, nz) * (-1 if inside else 1)
    right = np.cross(UP, out)
    if np.dot(right, F.way(0, 1) if nx else F.way(1, 0)) < 0:
        shape = shapely.affinity.scale(shape, -1, 1, origin=(0, 0))
    kit.plate(shape, on(side, 0, 0, d, inside), right, UP, colour, material, depth)


def bar(side, u0, u1, v0, v1, d0, d1, colour, material="paint", surface=None, inside=False):
    """A box on a wall, from `d0` to `d1` proud of it."""
    a, b = on(side, u0, v0, d0, inside), on(side, u1, v1, d1, inside)
    base = F.origin
    local = [((p - base) @ F.way(1, 0), (p - base) @ F.way(0, 1)) for p in (a, b)]
    kit.block(F, local[0][0], local[1][0], v0, v1, local[0][1], local[1][1], colour, material, surface)


def letters(text, height):
    return lettering(text, height, FONT).simplify(height * .012)


def words(side, text, u, v, height, colour, d=0.02, inside=False, material="paint", depth=0.0, tilt=0):
    """Letters that read the right way round on either face of a wall."""
    nx, nz = OUTWARD[side]
    out = F.way(nx, nz) * (-1 if inside else 1)
    kit.plate(shapely.affinity.rotate(letters(text, height), tilt, origin=(0, 0)), on(side, u, v, d, inside), np.cross(UP, out), UP, colour, material, depth)


def board(side, text, u, v, height, colour, back, d=0.0, inside=False, pad=.16, material="paint"):
    """A painted board with a rim, and one or more lines of words."""
    lines = text.split("\n")
    widths = [letters(t, height).bounds for t in lines]
    w = max(b[2] - b[0] for b in widths) / 2 + pad
    h = height * (1.35 * len(lines) - .35) / 2 + pad
    face(side, box(u - w - .05, v - h - .05, u + w + .05, v + h + .05), shade(back, .65), d=d + .05, inside=inside, depth=.05)
    face(side, box(u - w, v - h, u + w, v + h), back, d=d + .062, inside=inside)
    for k, line in enumerate(lines):
        words(side, line, u, v + height * 1.35 * ((len(lines) - 1) / 2 - k), height, colour, d + .072, inside, material)


def put(name, x, y, z, yaw=0.0, **more):
    """A library prop at the workshop's own (x, y, z), turned from its axes."""
    place("Workshop", name, F.at(x, y, z), yaw - TURN, **more)


def car(tint, x, y, z, yaw=0.0, solid="metal", scale=1.0):
    """A bumper car: the library's, or until that is built the plain one."""
    if prop_box(f"bumper_car_{tint}"):
        put(f"bumper_car_{tint}", x, y, z, yaw, solid=solid, scale=scale)
    else:
        bumper_car(F, x, z, -math.radians(yaw) + math.pi / 2, {"primer": "#c9c4b8", "red": RED, "blue": BLUE, "yellow": YELLOW, "green": GREEN, "pink": PINK}[tint], y, bool(solid))


def splat(r, spread=1.0, drops=6):
    """A flat blob of spilt or test-fired paint, with drops round it."""
    turns = np.linspace(0, math.tau, 14, endpoint=False)
    shapes = [Polygon([(math.cos(t) * r * (q := rng.uniform(.68, 1.12)), math.sin(t) * r * q) for t in turns])]
    for _ in range(drops):
        t, d = rng.uniform(0, math.tau), r * rng.uniform(1.15, 1.9) * spread
        shapes.append(Point(math.cos(t) * d, math.sin(t) * d).buffer(r * rng.uniform(.05, .16), 2))
    return unary_union(shapes)


def on_floor(shape, x, z, y, colour, material="paint"):
    """A flat shape about the workshop's own (x, z)."""
    kit.flat(shapely.affinity.affine_transform(shape, [F.c, -F.s, F.s, F.c, *F.at(x, 0, z)[[0, 2]]]), y, colour, material)


def hazard(x0, x1, z0, z1, y, wide=.22):
    """Yellow and black slanted stripes on the floor."""
    area_ = box(x0, z0, x1, z1)
    on_floor(area_, 0, 0, y, YELLOW)
    step = 2 * wide
    stripes = [Polygon([(a, z0), (a + wide, z0), (a + wide + z1 - z0, z1), (a + z1 - z0, z1)]) if x1 - x0 > z1 - z0 else
               Polygon([(x0, a), (x0, a + wide), (x1, a + wide + x1 - x0), (x1, a + x1 - x0)])
               for a in np.arange(min(x0, z0) - 3, max(x1, z1) + 1, step)]
    on_floor(unary_union(stripes).intersection(area_), 0, 0, y + .003, INK)


def beam(a, b, size, colour):
    kit.tube(a, b, size, colour=colour, sides=4, caps=False)


def hoop(centre, right, up, w, h, r, colour, sides=6, steps=18):
    """A round bar bent into a ring: a tyre, a steering wheel."""
    path = []
    for k in range(steps + 1):
        t = math.tau * k / steps
        out = right * math.cos(t) + up * math.sin(t)
        path.append((np.asarray(centre) + right * math.cos(t) * w + up * math.sin(t) * h, out, np.cross(right, up)))
    kit.sweep(path, [(0, 0)], r, colour, sides=sides)


# --- The shed ------------------------------------------------------------------------------------------
OPENINGS = {
    "n": [(-3, 4.5, 0, 2.75), (-7.6, 1.8, UPPER, 5.6)],
    "e": [(-3.5, 3.5, 0, 2.9), (3.4, 5.2, 4.15, 5.6)],
    "s": [(3, 3.5, 0, 2.9), (-4, 6.4, 5.0, 6.0)],
    "w": [],
}


def walls():
    for side, openings in OPENINGS.items():
        half = HX if side in "ns" else HZ
        whole = box(-half, 0, half, EAVE)
        holes = unary_union([box(c - w / 2, v0 - .01, c + w / 2, v1) for c, w, v0, v1 in openings]) if openings else Polygon()
        # Outside: a brick base, a sill, and blue sheet. Inside: a painted dado under pale sheet.
        inner = box(-half + THICK, 0, half - THICK, EAVE)
        for v0, v1, tint, stuff in ((0, 1.0, BRICK, "brick"), (1.0, EAVE, SKY, "sheet")):
            face(side, whole.difference(holes).intersection(box(-20, v0, 20, v1)), tint, stuff)
        for v0, v1, tint, stuff in ((0, 1.25, DADO, "plaster"), (1.25, EAVE, SOFT, "sheet")):
            face(side, inner.difference(holes).intersection(box(-20, v0, 20, v1)), tint, stuff, inside=True)
        for v0, v1, inside, tint in ((1.0, 1.1, False, WHITE), (1.22, 1.3, True, ORANGE)):
            for p in polygons(box(-half, v0, half, v1).difference(holes.buffer(.13))):
                u0, _, u1, _ = p.bounds
                bar(side, max(u0, -half + (THICK if inside else 0)), min(u1, half - (THICK if inside else 0)), v0, v1, -.01, .05, tint, inside=inside)
        cuts = sorted({-half, half, *(c + s * w / 2 for c, w, *_ in openings for s in (-1, 1))})
        for u0, u1 in zip(cuts, cuts[1:]):
            y = 0
            for c, w, v0, v1 in sorted((o for o in openings if abs((u0 + u1) / 2 - o[0]) < o[1] / 2), key=lambda o: o[2]):
                if v0 > y:
                    kit.hull([on(side, u, v, d) for u in (u0, u1) for v in (y, v0) for d in (0, -THICK)], "metal")
                y = v1
            kit.hull([on(side, u, v, d) for u in (u0, u1) for v in (y, EAVE) for d in (0, -THICK)], "metal")
        # Frames, right through the wall.
        for c, w, v0, v1 in openings:
            a, b = c - w / 2, c + w / 2
            for u0, u1, h0, h1 in ((a - .13, a, v0, v1 + .13), (b, b + .13, v0, v1 + .13), (a, b, v1, v1 + .13)) + (((a - .13, b + .13, v0 - .1, v0),) if v0 else ()):
                bar(side, u0, u1, h0, h1, -THICK - .05, .07, ORANGE)
            if v0 and v0 != UPPER:                              # strip windows, some of them tilted open
                n = round(w / 1.05)
                for k in range(1, n):
                    bar(side, a + w * k / n - .025, a + w * k / n + .025, v0, v1, -.26, -.18, WHITE)
                for k in range(n):
                    u0, u1 = a + w * k / n + .03, a + w * (k + 1) / n - .03
                    if k in (1, 4):
                        q = [on(side, u, v, d) for u, v, d in ((u0, v0 + .02, -.2), (u1, v0 + .02, -.2), (u1, v1 - .12, .32), (u0, v1 - .12, .32))]
                        kit.quad(*q, "#cfeaf5", "glass", UP)
                        kit.quad(*q, "#cfeaf5", "glass", -UP)
                        for i in range(4):
                            beam(q[i], q[(i + 1) % 4], .025, WHITE)
                    else:
                        bar(side, u0, u1, v0, v1, -.225, -.215, "#cfeaf5", "glass")
    # Corner trims, and a band under the eaves.
    for x in (-1, 1):
        for z in (-1, 1):
            kit.block(F, x * (HX - .16), x * (HX + .05), 0, EAVE, z * (HZ - .16), z * (HZ + .05), ORANGE)
    for side in OUTWARD:
        half = HX if side in "ns" else HZ
        bar(side, -half - .05, half + .05, EAVE - .12, EAVE + .1, -.01, .09, ORANGE)


def roof():
    run = 5.0
    tilt = np.hypot(run, RIDGE - VALLEY)
    up = F.way(0, -run / tilt) + UP * (RIDGE - VALLEY) / tilt
    ex = F.way(1, 0)
    out = np.cross(ex, up)
    lights = {-7.5: ((-2.9, 3.6), (2.9, 3.0)), -2.5: ((-3.2, 3.2), (3.0, 3.8)), 2.5: ((-2.8, 4.2), (7.6, 2.2))}
    for z0 in TEETH:
        low = F.at(0, VALLEY, z0 + run)
        holes = [box(c - w / 2, 1.3, c + w / 2, 3.9) for c, w in lights[z0]]
        slope = box(-HX - .2, -.12, HX + .2, tilt + .1).difference(unary_union(holes))
        kit.plate(slope, low, ex, up, ROOF, "roofing")
        kit.plate(shapely.affinity.scale(slope, -1, 1, origin=(0, 0)), low - out * .12, -ex, up, SOFT, "sheet")
        kit.hull([low + ex * x + up * v - out * d for x in (-HX, HX) for v in (0, tilt) for d in (0, .12)], "metal")
        at = lambda x, v, d=0.0: low + ex * x + up * v + out * d  # noqa: E731
        for h in holes:                                         # skylights, open to the sun
            x0, v0, x1, v1 = h.bounds
            for a, b in (((x0, v0), (x1, v0)), ((x1, v0), (x1, v1)), ((x1, v1), (x0, v1)), ((x0, v1), (x0, v0))):
                beam(at(*a, -.05), at(*b, -.05), .13, YELLOW)
            n = round((x1 - x0) / .75)
            for k in range(1, n):
                beam(at(x0 + (x1 - x0) * k / n, v0, .02), at(x0 + (x1 - x0) * k / n, v1, .02), .03, WHITE)
            beam(at(x0, (v0 + v1) / 2, .02), at(x1, (v0 + v1) / 2, .02), .03, WHITE)
            for s in (1, -1):
                kit.quad(at(x0, v0, .05), at(x1, v0, .05), at(x1, v1, .05), at(x0, v1, .05), "#cfeaf5", "glass", out * s)
        # Ridge cap, and the upright face under it: glazed, but for the front one, which carries the sign.
        beam(at(-HX - .2, tilt + .02, .02), at(HX + .2, tilt + .02, .02), .12, YELLOW)
        if z0 == TEETH[0]:
            kit.block(F, -HX, HX, EAVE, RIDGE - .05, z0 + .02, z0 + .14, WHITE, "sheet", "metal")
        else:
            kit.block(F, -HX, HX, EAVE - .1, 6.55, z0, z0 + .12, SOFT, "paint", "metal")
            kit.block(F, -HX, HX, RIDGE - .25, RIDGE - .08, z0, z0 + .12, SOFT)
            for k in range(13):
                x = -HX + 2 * HX * k / 12
                kit.block(F, x - .04, x + .04, 6.55, RIDGE - .25, z0, z0 + .1, WHITE)
            kit.block(F, -HX, HX, 6.55, RIDGE - .25, z0 + .05, z0 + .06, "#cfeaf5", "glass")
            kit.block(F, -HX - .1, HX + .1, EAVE + .08, EAVE + .16, z0 - .42, z0 - .02, STEEL)      # the valley's gutter
        # Purlins.
        for v in (.7, 2.4, 4.2):
            beam(at(-HX + .4, v, -.2), at(HX - .4, v, -.2), .06, ORANGE)
    gable = unary_union([Polygon([(z, EAVE), (z, RIDGE), (z + run, VALLEY), (z + run, EAVE)]) for z in TEETH])
    for side in "we":
        face(side, gable, WHITE, "sheet", depth=.12)
        face(side, gable, SOFT, "sheet", inside=True)
        for k, z0 in enumerate(TEETH):
            beam(on(side, z0, RIDGE, .06), on(side, z0 + run, VALLEY, .06), .11, ORANGE)
            beam(on(side, z0, EAVE, .06), on(side, z0, RIDGE, .06), .11, ORANGE)
            face(side, Point(z0 + 1.15, 6.85).buffer(.42, 5), ORANGE, d=.05, depth=.05)              # louvred vents
            face(side, Point(z0 + 1.15, 6.85).buffer(.34, 5), INK, d=.056)
            for v in (6.65, 6.79, 6.93, 7.07):
                w = math.sqrt(max(0, .33 ** 2 - (v - 6.85) ** 2))
                bar(side, z0 + 1.15 - w, z0 + 1.15 + w, v - .025, v + .025, .05, .1, STEEL)
    # The gutter along the back, and pipes down to the ground.
    kit.block(F, -HX - .2, HX + .2, EAVE + .02, EAVE + .16, HZ + .02, HZ + .2, WHITE)
    for x, z in ((HX + .14, -7.1), (HX + .14, -2.62 + 1.2), (-HX - .14, 7.0), (.5, HZ + .12)):
        a, b = F.at(x, .12, z), F.at(x, EAVE + .1, z)
        kit.tube(a, b, .055, colour=WHITE, sides=8)
        for v in (.9, 2.6, 4.4):
            kit.tube(F.at(x, v, z), F.at(x, v + .06, z), .08, colour=STEEL, sides=8)
        kit.tube(a, F.at(x * 1.015, .03, z * 1.01), .055, colour=WHITE, sides=8)
    # On top: the paint booth's stack, two turning vents, and the cooling for the loft office.
    stack = F.at(-4.8, 0, 6.3)
    kit.tube(stack + UP * 6.4, stack + UP * 9.0, .3, colour=STEEL, sides=12, caps=False)
    kit.tube(stack + UP * 6.5, stack + UP * 6.75, .46, .32, colour=ORANGE, sides=12)
    kit.tube(stack + UP * 8.35, stack + UP * 8.5, .33, colour=YELLOW, sides=12, caps=False)
    kit.tube(stack + UP * 9.2, stack + UP * 9.5, .52, .06, colour=ORANGE, sides=12)
    for k in range(3):
        t = math.tau * k / 3
        kit.tube(stack + np.array([math.cos(t) * .28, 8.95, math.sin(t) * .28]), stack + np.array([math.cos(t) * .28, 9.25, math.sin(t) * .28]), .02, colour=STEEL, sides=4)
    for x, z in ((8.0, -5.4), (-7.6, -.3), (.2, 5.0)):
        z0 = max(t for t in TEETH if t <= z)
        y = RIDGE - (RIDGE - VALLEY) * (z - z0) / run
        c = F.at(x, y, z)
        kit.tube(c - UP * .15, c + UP * .3, .22, colour=STEEL, sides=10)
        kit.ball(c + UP * .5, (.34, .28, .34), "#c3cbd1", "paint", 12, 5)
    put("aircon", -8.6, VALLEY + .12, -3.05, 180, solid=None)


def steelwork():
    """Portal frames and trusses, the hoist's rail, and the lamps."""
    for x in FRAMES:
        for z in (-7.1, 7.1):
            s = -1 if z < 0 else 1
            kit.block(F, x - .13, x + .13, 0, EAVE - .1, z - s * .26, z - s * .2, ORANGE)
            kit.block(F, x - .13, x + .13, 0, EAVE - .1, z - s * .06, z, ORANGE)
            kit.block(F, x - .025, x + .025, 0, EAVE - .1, z - s * .2, z - s * .06, shade(ORANGE, .8))
            kit.block(F, x - .2, x + .2, 0, .04, z - s * .34, z, STEEL)
            for k in range(5):                                  # hazard paint where a car could hit it
                kit.block(F, x - .137, x + .137, .15 + .22 * k, .26 + .22 * k, z - s * .267, z - s * .19, INK if k % 2 else YELLOW)
            kit.solid(F.area(x - .13, x + .13, z - s * .26, z), 0, EAVE - .1, "metal")
        kit.block(F, x - .07, x + .07, 5.82, 5.96, -7.1, 7.1, ORANGE)
        for z0 in TEETH:
            beam(F.at(x, 5.9, z0 + .15), F.at(x, RIDGE - .2, z0 + .15), .05, ORANGE)
            beam(F.at(x, RIDGE - .3, z0 + .15), F.at(x, VALLEY - .15, z0 + 4.95), .06, ORANGE)
            beam(F.at(x, 5.9, z0 + 1.7), F.at(x, RIDGE - .3, z0 + .15), .04, ORANGE)
            beam(F.at(x, 5.9, z0 + 1.7), F.at(x, 7.0, z0 + 2.7), .04, ORANGE)
            beam(F.at(x, 5.9, z0 + 3.7), F.at(x, 7.0, z0 + 2.7), .04, ORANGE)
    for x, z in ((-2.9, -3.2), (3.0, -3.4), (-2.9, 3.4), (7.6, 1.6)):
        c = F.at(x, 0, z)
        kit.tube(c + UP * 4.95, c + UP * 5.9, .012, colour=INK, sides=4, caps=False)
        kit.cone(c[[0, 2]], 4.7, 4.98, .34, .08, (GREEN,), "paint", 12)
        kit.ball(c + UP * 4.74, (.17, .07, .17), "#fff4d6", "glow", 8, 4)
    lamp("Workshop", F.at(-2.9, 4.4, -2.0), energy=2.2, reach=9)
    lamp("Workshop", F.at(5.6, 4.4, 1.0), energy=2.2, reach=9)


def doors():
    """The big doors: two roller shutters, and a pair that slides under the gantry."""
    for side, c, w, high, inside in (("e", -3.5, 3.5, 2.9, False), ("s", 3, 3.5, 2.9, False)):
        a, b = c - w / 2, c + w / 2
        bar(side, a - .22, b + .22, high + .13, high + .68, 0, .46, YELLOW, "paint", "metal")        # the drum's housing
        for u in np.linspace(a, b, 6):
            bar(side, u - .02, u + .02, high + .13, high + .68, .455, .475, shade(YELLOW, .8))
        for k in range(3):                                      # the end of the shutter, just showing
            bar(side, a, b, high - .19 + .07 * k, high - .13 + .07 * k, -.2, -.14, STEEL)
        bar(side, a, b, high - .25, high - .19, -.22, -.12, RED)
        for u in (a, b):
            s = -1 if u == a else 1
            bar(side, u - .02 if s > 0 else u - .08, u + .08 if s > 0 else u + .02, 0, high, -.22, -.12, STEEL)
            for k in range(6):
                bar(side, u if s > 0 else u - .135, u + .135 if s > 0 else u, .1 + .2 * k, .3 + .2 * k, .05, .075, INK if k % 2 else YELLOW)
        bar(side, a, b, 0, .022, -THICK - .1, .12, STEEL)
    # The sliding pair, rolled right back.
    bar("n", -8.1, 2.2, 2.78, 2.9, .06, .2, STEEL)
    for u0, tint, other in ((-7.75, RED, WHITE), (-.6, WHITE, RED)):
        u1 = u0 + 2.32
        bar("n", u0, u1, .06, 2.76, .1, .18, tint, "boards", "wood")
        for v0, v1 in ((.06, .24), (1.3, 1.44), (2.58, 2.76)):
            bar("n", u0, u1, v0, v1, .18, .21, other)
        for u in (u0, u1 - .14):
            bar("n", u, u + .14, .06, 2.76, .18, .212, other)
        for v0, v1 in ((.24, 1.3), (1.44, 2.58)):
            m, r = (u0 + u1) / 2, .09
            face("n", LineString([(u0 + .14, v0), (u1 - .14, v1)]).buffer(r, cap_style="flat").intersection(box(u0, v0, u1, v1)), other, d=.2)
        for u in (u0 + .35, u1 - .35):
            kit.tube(on("n", u, 2.84, .07), on("n", u, 2.84, .24), .09, colour=INK, sides=10)
            bar("n", u - .03, u + .03, 2.6, 2.84, .2, .23, STEEL)
        handle = u1 - .3 if u0 < -3 else u0 + .3
        bar("n", handle - .03, handle + .03, 1.02, 1.32, .21, .27, INK)
    bar("n", -5.25, -.75, 0, .022, -THICK - .1, .1, STEEL)


# --- Fronts ----------------------------------------------------------------------------------------------
def cross(u, v, r):
    return box(u - r, v - r / 3, u + r, v + r / 3).union(box(u - r / 3, v - r, u + r / 3, v + r))


def front():
    """The hospital's sign, and one patient who did not stop in time."""
    u0, u1, v0, v1 = -5.4, 4.6, 5.55, 7.75
    whole = box(u0, v0, u1, v1).buffer(.12)
    face("n", whole.buffer(.12), ORANGE, d=.18, depth=.17)
    face("n", whole, WHITE, d=.2)
    face("n", whole.intersection(box(-20, 6.72, 20, 9)), RED, d=.206)
    words("n", "BUMPER CAR", -1.05, 7.25, .72, WHITE, .22)
    words("n", "HOSPITAL", -1.05, 6.12, .86, NAVY, .22)
    for u in (-4.6, 3.8):
        face("n", Point(u, 6.65).buffer(.62, 5), WHITE if u < 0 else YELLOW, d=.215)
    face("n", cross(3.8, 6.65, .44), RED, d=.222)
    # A cartoon car with a plaster on its nose and a thermometer in its mouth.
    face("n", Point(-4.6, 6.65).buffer(.56, 5), "#bfe6fb", d=.22)
    face("n", box(-4.95, 6.42, -4.25, 6.72).buffer(.1), RED, d=.225)
    face("n", box(-5.02, 6.3, -4.18, 6.38).buffer(.05), INK, d=.228)
    for u in (-4.78, -4.45):
        face("n", Point(u, 6.84).buffer(.12, 4), WHITE, d=.23)
        face("n", Point(u + .02, 6.82).buffer(.055, 3), INK, d=.235)
    face("n", shapely.affinity.rotate(box(-4.72, 6.5, -4.4, 6.6), 25), "#ffd9a8", d=.235)
    edge = whole.buffer(.06).exterior
    n = 46
    for k in range(n):
        p = edge.interpolate(edge.length * k / n)
        if k == 17:                                             # the one the ladder is up for
            kit.ball(on("n", p.x, p.y, .19), .035, INK, "paint", 6, 4)
            continue
        kit.ball(on("n", p.x, p.y, .22), .062, "#fff0b0" if k % 2 else "#ffd36b", "glow", 6, 4)
    for u in (-3.6, 1.6):                                       # swan-neck lamps over it
        kit.sweep([(on("n", u, 7.95 + .28 * math.sin(t), .1 + .75 * (1 - math.cos(t)) / 2), F.way(1, 0), UP) for t in np.linspace(0, math.pi, 7)], [(0, 0)], .025, INK, sides=6)
        c = on("n", u, 7.9, .85)
        kit.tube(c - UP * .12, c + UP * .08, .17, .05, colour=GREEN, sides=10)
    # The car through the wall.
    burst = Polygon([(7.35 + r * math.cos(t), 4.35 + r * .82 * math.sin(t)) for k in range(22) for t, r in [(math.tau * k / 22, (1.75, 1.05)[k % 2] * (1.0 + .12 * math.sin(k * 2.3)))]])
    face("n", burst, YELLOW, d=.03)
    face("n", shapely.affinity.scale(burst, .8, .8), RED, d=.036)
    hole = Polygon([(7.35 + r * math.cos(t), 4.35 + r * math.sin(t)) for k in range(13) for t, r in [(math.tau * k / 13, .82 + .16 * math.sin(k * 4.1))]])
    face("n", hole, INK, d=.042)
    for k in range(11):                                         # sheet peeled back round the hole
        t = math.tau * (k + .5) / 11
        a, b = [on("n", 7.35 + .82 * math.cos(t + s), 4.35 + .82 * math.sin(t + s), .05) for s in (-.2, .2)]
        tip = on("n", 7.35 + 1.12 * math.cos(t), 4.35 + 1.12 * math.sin(t), .34 + .1 * (k % 3))
        for s in (1, -1):
            kit.quad(a, b, tip, tip, SKY if s > 0 else STEEL, "paint", F.way(0, -s))
    car("yellow", 7.35, 3.75, -7.75, 180, solid=None, scale=1.12)
    kit.hull([F.at(x, y, z) for x in (6.65, 8.05) for y in (3.75, 4.75) for z in (-8.75, -7.5)], "metal")
    words("n", "BONK!", 8.55, 5.45, .42, NAVY, .05, tilt=-14)
    # Under it the hatch where cars are signed in, shut for the day.
    bar("n", 6.35, 8.45, .98, 1.06, .0, .42, WHITE, "paint", "wood")
    bar("n", 6.4, 8.4, 1.1, 2.3, .0, .09, STEEL)
    for k in range(9):
        bar("n", 6.5, 8.3, 1.12 + .125 * k, 1.21 + .125 * k, .09, .115, "#c9d2d8")
    bar("n", 6.3, 8.5, 2.3, 2.5, 0, .22, ORANGE)
    for u in (6.7, 8.1):
        kit.quad(on("n", u - .03, .98, .4), on("n", u + .03, .98, .4), on("n", u + .03, .6, .02), on("n", u - .03, .6, .02), ORANGE, "paint", F.way(0, -1) - UP)
    board("n", "VISITING HOURS\n2 TILL BUMP", 7.4, 1.72, .15, NAVY, YELLOW, d=.1, pad=.1)
    words("n", "ADMISSIONS", 7.4, 2.4, .13, WHITE, .225)
    # East door, for the breakdown cart.
    board("e", "AMBULANCES ONLY", -3.5, 4.35, .42, WHITE, RED, pad=.2)
    face("e", cross(-6.35, 2.35, .5), WHITE, d=.012)
    face("e", cross(-6.35, 2.35, .42), RED, d=.016)
    for v, u in ((3.35, -6.1), (3.35, -.95)):
        put_lamp("e", u, v)
    # South door.
    board("s", "BUMPER CAR HOSPITAL\nSTAFF & PATIENTS", 3.0, 4.35, .34, WHITE, NAVY, pad=.18)
    put("utility_box", 9.05 - .3, 0, -7.75, 180, solid="metal")


def put_lamp(side, u, v, inside=False):
    """A small shaded lamp on a wall."""
    a, b = on(side, u, v, 0, inside), on(side, u, v + .12, .3, inside)
    kit.tube(on(side, u, v, 0, inside), on(side, u, v, .03, inside), .08, colour=INK, sides=8)
    kit.tube(a, b, .018, colour=INK, sides=5, caps=False)
    kit.tube(b - UP * .1, b + UP * .06, .15, .04, colour=YELLOW, sides=10)
    kit.ball(b - UP * .1, .06, "#fff4d6", "glow", 6, 4)


def gantry():
    """The deck over the Service Road: how the sign is mended, and how parts reach the loft."""
    x0, x1, z0 = -9.5, 5.0, -10.1
    slab = F.area(x0, x1, z0, -HZ)
    kit.extrude(slab, UPPER - .16, UPPER, ORANGE, "paint", ("#8f9ba6", "sheet"), "metal", under=True)
    kit.block(F, x0, x1, UPPER - .3, UPPER - .02, z0 - .04, z0 + .08, ORANGE)
    kit.block(F, x1 - .08, x1 + .04, UPPER - .3, UPPER - .02, z0, -HZ, ORANGE)
    kit.block(F, x0 - .04, x0 + .06, UPPER - .3, UPPER - .02, z0, -HZ, ORANGE)
    for x in np.linspace(x0 + 1.2, x1 - 1.0, 9):
        kit.block(F, x - .05, x + .05, UPPER - .28, UPPER - .16, z0, -HZ, shade(ORANGE, .8))
    for z in (z0 + .12, -HZ - .16):
        kit.block(F, x0, x1, UPPER + .002, UPPER + .012, z, z + .07, YELLOW)
    kit.block(F, x0, x1, UPPER, UPPER + .12, z0 + .01, z0 + .03, YELLOW)
    # The stair, close against the wall so that the lane beside it is as wide as it can be.
    stairs(F.at(-15.3, 0, -8.5)[[0, 2]], F.at(-9.5, 0, -8.5)[[0, 2]], 2.0, 0, UPPER, colour="#c5ccd2", skirt=TEAL)
    rail([tuple(F.at(x, 0, z)[[0, 2]]) for x, z in ((-9.45, -9.5), (-9.45, -10.05), (4.95, -10.05), (4.95, -HZ))], UPPER, YELLOW)
    for x in (-9.2, -5.8, 0, 4.7):
        a = F.at(x, 0, -9.95)
        kit.tube(a, a + UP * (UPPER - .3), .1, colour=ORANGE)
        kit.tube(a, a + UP * .05, .19, colour=STEEL, sides=8)
        for k in range(4):
            kit.tube(a + UP * (.2 + .2 * k), a + UP * (.4 + .2 * k), .106, colour=INK if k % 2 else YELLOW, sides=10, caps=False)
        for s in (-1, 1):
            if x0 < x + s * .55 < x1:
                beam(a + UP * 2.62, F.at(x + s * .55, UPPER - .3, -9.95), .035, ORANGE)
        kit.solid(Point(*a[[0, 2]]).buffer(.12, 2), 0, UPPER - .2, "metal")
    for x in (-7.6, -1.4, 3.2):                                 # lamps under it, over the road
        c = F.at(x, UPPER - .3, -8.9)
        kit.tube(c - UP * .1, c, .13, colour=WHITE, sides=10)
        kit.ball(c - UP * .1, (.11, .05, .11), "#fff4d6", "glow", 8, 4)
    # A jib on the end post lifts parts from the road.
    post = F.at(4.55, UPPER, -9.75)
    kit.tube(post, post + UP * 2.7, .07, colour=RED, sides=8)
    kit.solid(Point(*post[[0, 2]]).buffer(.08, 2), UPPER, UPPER + 2.7, "metal")
    arm = F.at(4.0, UPPER + 2.55, -11.35)
    beam(post + UP * 2.55, arm, .07, RED)
    beam(post + UP * 1.6, post * .45 + arm * .55 + UP * .2, .04, RED)
    hook = arm * .93 + (post + UP * 2.55) * .07
    kit.block(Frame(hook[0], hook[2], plan.workshop.yaw), -.14, .14, hook[1] - .38, hook[1] - .06, -.1, .1, YELLOW)
    kit.tube(hook - UP * .38, hook - UP * 1.55, .014, colour=INK, sides=4, caps=False)
    load = Frame(hook[0], hook[2], .5, hook[1] - 2.35)          # a net of horns and lamps, halfway up
    kit.block(load, -.42, .42, 0, .5, -.3, .3, "#c98f4d", "planks", "wood")
    kit.block(load, -.45, .45, .06, .13, -.33, .33, RED)
    kit.block(load, -.45, .45, .36, .43, -.33, .33, RED)
    for x in (-.4, .4):
        for z in (-.28, .28):
            kit.tube(load.at(x, .5, z), hook - UP * 1.55, .01, colour=INK, sides=4, caps=False)
    for k in range(5):
        kit.ball(load.at(-.28 + .14 * k, .54, .08 * (-1) ** k), .1, (RED, YELLOW, GREEN, BLUE, PINK)[k], sides=8, rings=5)
    # Whoever was changing the sign's bulbs left them here.
    put("ladder", .55, UPPER, -7.95, 180, solid=None)
    put("toolbox", 1.55, UPPER, -7.85, 200, solid=None)
    for k in range(5):
        kit.ball(F.at(2.1 + .13 * k, UPPER + .3 + .02 * (k % 2), -7.85 + .05 * (k % 3)), .06, "#fff0b0", "glow", 6, 4)
    kit.block(F, 2.0, 2.75, UPPER, UPPER + .28, -8.02, -7.62, "#d8a86a", "canvas")
    # The loft's door: a rail for its leaf, and a sill.
    kit.block(F, -8.7, -4.55, 5.68, 5.78, -7.66, -7.52, STEEL)
    bar("n", -6.55, -4.85, UPPER + .03, 5.66, .1, .16, YELLOW, "boards", "wood")
    words("n", "PARTS", -5.7, 4.55, .42, NAVY, .17)
    face("n", Polygon([(-6.1, 3.95), (-5.3, 3.95), (-5.3, 4.08), (-5.1, 3.88), (-5.3, 3.68), (-5.3, 3.81), (-6.1, 3.81)]), NAVY, d=.17)


# --- Inside ------------------------------------------------------------------------------------------------
def floor():
    kit.flat(F.area(-HX + THICK, HX - THICK, -HZ + THICK, HZ - THICK), .012, "#b4bbbd", "concrete")
    for c, w, side in ((-3, 4.5, "n"), (3, 3.5, "s")):
        z = -HZ if side == "n" else HZ - THICK
        kit.flat(F.area(c - w / 2, c + w / 2, z, z + THICK), .012, "#b4bbbd", "concrete")
    kit.flat(F.area(HX - THICK, HX, -5.25, -1.75), .012, "#b4bbbd", "concrete")
    # The lift's edge, the bays, and a line to follow from door to door.
    for a in ((-3.55, 2.55, -1.45, -1.2), (-3.55, 2.55, 1.6, 1.85), (-3.55, -3.3, -1.2, 1.6), (2.3, 2.55, -1.2, 1.6)):
        hazard(*a, .018)
    path_ = LineString([(-3, -7), (-3.4, -3.6), (3.6, -3.6), (3.6, 7)]).buffer(.62, join_style="round", cap_style="flat")
    on_floor(path_, 0, 0, .016, "#5fc08a")
    on_floor(path_.buffer(-.02).difference(path_.buffer(-.1)), 0, 0, .019, WHITE)
    on_floor(LineString([(3.5, -3.5), (9.1, -3.5)]).buffer(.6, cap_style="flat").difference(path_), 0, 0, .016, "#5fc08a")
    for k, tint in enumerate((RED, GREEN, BLUE)):
        z = -.15 + 1.75 * k
        on_floor(box(6.7, z - .8, 9.05, z + .8).difference(box(6.78, z - .72, 9.1, z + .72)), 0, 0, .018, WHITE)
        on_floor(shapely.affinity.rotate(letters(str(k + 1), .5), 90, origin=(0, 0)), 6.4, z, .018, tint)
    # Paint, and oil.
    on_floor(box(-7.0, 4.75, -2.6, 7.1), 0, 0, .015, "#e9e6da")
    for x, z, r, tint in ((-6.5, 5.2, .3, PINK), (-3.0, 5.4, .36, YELLOW), (-4.0, 4.8, .24, BLUE), (-5.8, 4.7, .17, RED), (-2.4, 6.0, .2, GREEN), (-6.7, 6.3, .26, TEAL)):
        on_floor(splat(r), x, z, .02 + .001 * rng.random(), tint)
    for x, z, r in ((-.4, -2.2, .34), (1.4, 2.5, .28), (2.1, -5.1, .4), (6.0, 1.0, .2)):
        on_floor(splat(r, 1, 3), x, z, .0175, "#7f8687")


def lift():
    """Surgery: two cars up on a scissor lift."""
    kit.block(F, -2.9, 1.9, 0, .05, -.85, 1.1, STEEL)
    for x in (-1.75, .75):
        for z in (-.7, .95):
            for s in (-1, 1):
                beam(F.at(x - .85 * s, .08, z), F.at(x + .85 * s, 1.12, z), .06, YELLOW)
            kit.tube(F.at(x, .6, z - .08), F.at(x, .6, z + .08), .07, colour=INK, sides=8)
            kit.solid(F.area(x - .8, x + .8, z - .06, z + .06), .02, 1.12, "metal")
        kit.tube(F.at(x - .6, .15, .12), F.at(x + .2, .8, .12), .07, colour=STEEL, sides=8)
    kit.block(F, -3.0, 2.0, 1.15, 1.27, -.95, 1.2, YELLOW)
    kit.block(F, -2.92, 1.92, 1.272, 1.278, -.87, 1.12, "#5d666d")
    for k in range(20):
        if k % 2:
            for z0, z1 in ((-.955, -.95), (1.2, 1.205)):
                kit.block(F, -3.0 + .25 * k, -2.75 + .25 * k, 1.15, 1.27, z0, z1, INK)
    car("green", -1.55, 1.278, .12, 8, solid=None)
    put("bumper_chassis", .8, 1.278, .1, -4, solid=None)
    if not prop_box("bumper_chassis"):
        car("primer", .8, 1.278, .1, -4, solid=None)
    kit.solid(F.area(-3.0, 2.0, -.95, 1.2), 1.15, 2.2, "metal")
    # Its control post.
    kit.block(F, 2.05, 2.25, 0, 1.15, 1.25, 1.45, YELLOW, "paint", "metal")
    for v, tint in ((1.0, RED), (.85, GREEN)):
        kit.tube(F.at(2.15, v, 1.45), F.at(2.15, v, 1.49), .035, colour=tint, sides=8)


def hoist():
    """A car on its way from the lift to its bay."""
    x, z = 4.6, 2.1
    for v0, v1, w in ((5.3, 5.35, .11), (5.35, 5.6, .03), (5.6, 5.65, .11)):
        kit.block(F, x - w, x + w, v0, v1, -7.1, 7.1, RED)
    for z1 in (-4.6, 0, 4.6):
        for s in (-1, 1):
            beam(F.at(x, 5.65, z1), F.at(x + s * 1.0 if s > 0 else FRAMES[1], 5.95, z1), .035, STEEL)
    kit.block(F, x - .2, x + .2, 5.12, 5.42, z - .28, z + .28, INK)
    kit.block(F, x - .16, x + .16, 4.72, 5.14, z - .2, z + .2, YELLOW)
    kit.tube(F.at(x, 4.72, z), F.at(x, 4.35, z), .018, colour=STEEL, sides=5, caps=False)
    kit.block(F, x - .06, x + .06, 4.25, 4.36, z - .85, z + .85, RED)
    for dz in (-.8, .8):
        for dx in (-.5, .5):
            kit.tube(F.at(x, 4.28, z + dz), F.at(x + dx, 3.35, z + dz * .85), .012, colour=INK, sides=4, caps=False)
    car("pink", x, 2.72, z, 0, solid=None)
    kit.solid(F.area(x - .6, x + .6, z - .95, z + .95), 2.74, 3.7, "metal")
    kit.tube(F.at(x + .3, 5.1, z), F.at(x + .75, 1.55, z + .1), .01, colour=INK, sides=4, caps=False)
    kit.block(F, x + .7, x + .8, 1.3, 1.6, z + .06, z + .14, YELLOW)


def paint_corner():
    """Cosmetic surgery: a car masked for its new colour, under the extractor."""
    face("s", box(-7.0, .12, -2.6, 2.75), WHITE, "paint", d=.03, inside=True, depth=.03)
    for u in (-7.0, -5.55, -4.05, -2.6):
        bar("s", u - .03, u + .03, .12, 2.8, .03, .07, STEEL, inside=True)
    for u, v, r, tint in ((-6.3, 1.7, .33, RED), (-5.0, 2.15, .24, YELLOW), (-3.4, 1.75, .36, BLUE), (-6.0, .8, .22, TEAL), (-3.1, .75, .2, PINK), (-4.55, 1.5, .3, PINK), (-5.6, 2.35, .15, GREEN), (-3.9, 2.4, .17, ORANGE)):
        shape = splat(r, .8, 5)
        drips = [box(x - .016, -r * rng.uniform(1.3, 2.1), x + .016, 0) for x in (-.4 * r, .1 * r, .5 * r)]
        face("s", shapely.affinity.translate(unary_union([shape, *drips]), u, v), tint, d=.036, inside=True)
    # The hood, and its duct to the stack.
    lo, hi = [F.at(x, 2.72, z) for x, z in ((-6.7, 5.3), (-2.9, 5.3), (-2.9, 7.1), (-6.7, 7.1))], [F.at(x, 3.35, z) for x, z in ((-5.5, 6.1), (-4.1, 6.1), (-4.1, 7.1), (-5.5, 7.1))]
    middle = sum(lo) / 4
    for i in range(4):
        j = (i + 1) % 4
        out = (lo[i] + lo[j]) / 2 - middle
        kit.quad(lo[i], lo[j], hi[j], hi[i], STEEL, "paint", out + UP * .3)
        kit.quad(lo[i], lo[j], hi[j], hi[i], shade(STEEL, .6), "paint", -out - UP * .3)
        beam(lo[i], lo[j], .06, YELLOW)
    kit.hull(lo + hi, "metal")
    c = F.at(-4.8, 0, 6.5)
    kit.tube(c + UP * 3.3, c + UP * 6.5, .28, colour="#c3cbd1", sides=12, caps=False)
    for v in (3.9, 4.8, 5.7):
        kit.tube(c + UP * v, c + UP * (v + .07), .31, colour=STEEL, sides=12)
    for x in (-5.9, -3.7):
        kit.block(F, x - .5, x + .5, 2.76, 2.8, 5.75, 5.87, "#fff8e6", "glow")
    lamp("Workshop", F.at(-4.8, 2.4, 5.3), "#fff4e0", 1.8, 5.5)
    car("primer", -4.8, 0, 6.1, 90)
    put("spray_gun_hose", -3.2, 0, 6.6, 20)
    put("paint_tins", -6.5, 0, 6.6, -10)
    put("spray_cans_new", -1.95, .92, 6.8, 0)
    board("s", "COSMETIC SURGERY", -4.8, 3.78, .34, WHITE, PINK, inside=True)
    # Waiting for paint, then the compressor.
    car("blue", -8.35, 0, 6.05, 0)
    bench(-2.4, -1.3, 6.85, "s")
    put("compressor", -.75 + .1, 0, 6.35, 90, solid="metal")
    # The wall chart of colours.
    for k, tint in enumerate((RED, ORANGE, YELLOW, GREEN, TEAL, BLUE, PURPLE, PINK)):
        bar("s", -2.3 + .27 * k, -2.07 + .27 * k, 1.75, 2.35, .01, .03, tint, inside=True)
    words("s", "PICK YOUR SHADE", -1.25, 2.52, .15, NAVY, .02, inside=True)


def bench(x0, x1, z, wall_side, colour=BLUE):
    """A steel-framed bench against the north or south wall, `z` its middle."""
    kit.block(F, x0, x1, .86, .93, z - .3, z + .3, "#c98f4d", "planks")
    kit.block(F, x0 + .06, x1 - .06, .16, .2, z - .26, z + .26, STEEL)
    for x in (x0 + .05, x1 - .05):
        for dz in (-.25, .25):
            kit.block(F, x - .035, x + .035, 0, .86, z + dz - .035, z + dz + .035, colour)
    kit.solid(F.area(x0, x1, z - .3, z + .3), 0, .93, "wood")


def strip_down():
    """The north wall: a car taken apart, the bench, and shelves of what came off."""
    for x in (1.35, 2.75):                                      # trestles under the chassis
        kit.block(F, x - .05, x + .05, .5, .6, -6.85, -5.75, YELLOW)
        for z in (-6.75, -5.85):
            for s in (-1, 1):
                beam(F.at(x, .52, z), F.at(x + .22 * s, 0, z), .035, YELLOW)
    if prop_box("bumper_chassis"):
        put("bumper_chassis", 2.05, .6, -6.3, 90, solid=None)
    else:
        car("primer", 2.05, .6, -6.3, 90, solid=None)
    kit.solid(F.area(1.1, 3.0, -6.9, -5.7), 0, 1.2, "metal")
    bench(3.55, 5.35, -6.75, "n")
    for x, tint in ((3.95, TEAL), (4.55, RED)):                 # motors, opened up
        c = F.at(x, 1.1, -6.75)
        kit.tube(c - F.way(.17, 0), c + F.way(.17, 0), .16, colour=tint, sides=12)
        kit.tube(c + F.way(.17, 0), c + F.way(.23, 0), .1, colour="#c98a3a", sides=10)
        kit.block(F, x - .14, x + .14, .93, .98, -6.87, -6.63, INK)
    put("bench_vice", 5.1, .93, -6.62, 0, solid=None)
    put("cordless_drill", 4.95, .93, -6.95, 30, solid=None)
    # The tool board, each tool on its painted outline.
    face("n", box(3.5, 1.45, 5.4, 2.65), YELLOW, "paint", d=.03, inside=True, depth=.03)
    spanner = LineString([(0, 0), (0, .42)]).buffer(.03, cap_style="flat").union(Point(0, .46).buffer(.075, 3)).union(Point(0, -.02).buffer(.06, 3)).difference(box(-.03, .47, .03, .6))
    hammer = box(-.02, 0, .02, .42).union(box(-.13, .4, .11, .5))
    driver = box(-.035, 0, .035, .16).union(box(-.012, .16, .012, .42))
    for k, (tool, tint) in enumerate(((spanner, STEEL), (spanner, STEEL), (hammer, RED), (None, None), (driver, GREEN), (driver, BLUE), (spanner, STEEL))):
        shape = shapely.affinity.translate(tool if tool else hammer, 3.72 + .245 * k, 1.75)
        face("n", shape.buffer(.025), shade(YELLOW, .62), d=.034, inside=True)
        if tool:
            face("n", shape, tint, d=.06, inside=True, depth=.02)
    bar("n", 3.5, 5.4, 2.65, 2.72, 0, .12, WHITE, inside=True)
    board("n", "STRIP DOWN", 4.4, 3.35, .3, WHITE, BLUE, inside=True)
    # Shelves, and rings hung up over the chassis like lifebelts.
    put("workshop_shelves", 7.3, 0, -6.72, 0, solid="metal")
    for x, y, tint in ((6.5, 1.32, RED), (6.85, 1.32, GREEN)):
        hoop(F.at(x, y, -6.7), F.way(1, 0), UP, .15, .15, .02, tint, 5, 12)
    put("storage_tote", 7.6, .62, -6.72, 0, solid=None)
    put("cardboard_box", 7.9, 1.62, -6.72, 90, solid=None)
    put("cardboard_box", 7.3, 1.62, -6.75, 80, solid=None)
    put("plastic_crate", 6.6, 2.32, -6.72, 0, solid=None)
    for u, v, tint in ((1.3, 2.5, INK), (2.75, 2.35, RED)):
        centre = on("n", u, v, .13, True)
        hoop(centre, F.way(1, 0), UP, .56, .78, .095, tint, 7, 20)
        bar("n", u - .03, u + .03, v + .62, v + .7, 0, .22, STEEL, inside=True)
    put("tool_chest", 3.2 + .1, 0, -5.55 - .2, 0, solid=None) if False else None
    board("n", "DAYS SINCE\nLAST BUMP", 7.3, 3.75, .26, WHITE, NAVY, inside=True)
    face("n", box(8.35, 3.35, 9.0, 4.15), WHITE, d=.05, inside=True, depth=.05)
    words("n", "0", 8.67, 3.75, .56, RED, .06, inside=True)


def recovery():
    """Finished cars in their bays by the east door, and the staff's lockers."""
    for k, tint in enumerate(("red", "yellow", "green")):
        z = -.15 + 1.75 * k
        car(tint, 8.05, 0, z, -90)
    board("e", "GOOD AS NEW", 2.1, 3.25, .42, WHITE, GREEN, inside=True)
    for k, tint in enumerate((RED, YELLOW, PINK, BLUE, GREEN, ORANGE, RED)):    # bunting for the ones going home
        a, b = on("e", -.95 + .87 * k, 2.72 - .1 * math.sin(k * 1.1) ** 2, .03, True), on("e", -.08 + .87 * k, 2.72 - .1 * math.sin(k * 1.1 + 1.1) ** 2, .03, True)
        kit.tube(a, b, .01, colour=WHITE, sides=4, caps=False)
        for s in (0, .5):
            p = a + (b - a) * s
            q = a + (b - a) * (s + .42)
            kit.faces([p, q, (p + q) / 2 - UP * .3], [F.way(-1, 0)] * 3, tint if s else WHITE, "canvas")
    for k, tint in enumerate((CORAL, TEAL, YELLOW, BLUE, PINK, GREEN)):
        x0 = 6.15 + .46 * k
        kit.block(F, x0 + .01, x0 + .45, .1, 1.95, 6.62, 7.1, tint, "paint")
        kit.block(F, x0 + .05, x0 + .41, .16, 1.88, 6.6, 6.62, shade(tint, 1.12))
        for v in (1.6, 1.66, 1.72):
            kit.block(F, x0 + .13, x0 + .33, v, v + .02, 6.594, 6.6, INK)
        kit.block(F, x0 + .36, x0 + .39, .95, 1.1, 6.57, 6.6, STEEL)
    kit.block(F, 6.15, 8.92, 0, .1, 6.66, 7.1, INK)
    kit.block(F, 6.13, 8.94, 1.95, 1.99, 6.58, 7.1, STEEL)
    kit.solid(F.area(6.15, 8.92, 6.6, 7.1), 0, 1.98, "metal")
    put("football", 6.5, 1.99, 6.85, 0, solid=None)
    kit.block(F, 6.6, 8.4, .4, .46, 5.75, 6.05, "#c98f4d", "planks")
    for x in (6.8, 8.2):
        kit.block(F, x - .04, x + .04, 0, .4, 5.78, 6.02, STEEL)
    kit.solid(F.area(6.6, 8.4, 5.75, 6.05), 0, .46, "wood")
    put("boombox", 7.9, .46, 5.9, 170, solid=None)
    board("s", "WASH YOUR HANDS\nTHEN YOUR FEET", 7.5, 2.75, .2, NAVY, YELLOW, inside=True)
    put("fire_extinguisher", 5.05, 0, 6.85, 180, solid=None)
    put("push_broom", 5.35, 0, 6.6, 90, solid=None)


def tea_corner():
    """Under the loft: a kettle, a calendar, and the week's rota."""
    kit.block(F, -9.1, -8.5, 0, .84, -7.05, -4.4, TEAL, "boards")
    kit.block(F, -9.1, -8.44, .84, .9, -7.1, -4.35, WHITE)
    for z in (-6.4, -5.75, -5.1):
        kit.block(F, -8.5, -8.485, .1, .78, z - .3, z + .3, shade(TEAL, 1.15))
        kit.block(F, -8.485, -8.46, .6, .64, z - .1, z + .1, STEEL)
    kit.solid(F.area(-9.1, -8.45, -7.1, -4.35), 0, .9, "wood")
    put("kettle", -8.8, .9, -5.6, 90, solid=None)
    put("mug_and_plate", -8.7, .9, -5.1, 70, solid=None)
    put("microwave", -8.75, .9, -6.55, 90, solid=None)
    put("food_tray", -8.75, .9, -4.65, 90, solid=None)
    # A fridge with the park's magnets on it.
    kit.block(F, -8.3, -7.65, .04, 1.72, -7.1, -6.5, "#ffd7df")
    kit.block(F, -8.3, -7.65, 1.18, 1.2, -6.505, -6.49, shade("#ffd7df", .7))
    for v0, v1 in ((.75, 1.1), (1.28, 1.55)):
        kit.block(F, -7.74, -7.71, v0, v1, -6.5, -6.45, STEEL)
    for x, y, tint in ((-8.12, 1.5, RED), (-7.98, 1.42, YELLOW), (-8.1, .98, BLUE), (-7.95, 1.05, GREEN)):
        kit.block(F, x - .04, x + .04, y - .04, y + .04, -6.5, -6.488, tint)
    kit.solid(F.area(-8.3, -7.65, -7.1, -6.5), 0, 1.72, "metal")
    # Calendar and rota.
    face("w", box(-5.05, 1.5, -4.45, 2.4), WHITE, "canvas", d=.015, inside=True)
    face("w", box(-5.05, 1.98, -4.45, 2.4), "#7cc8f0", d=.02, inside=True)
    face("w", box(-4.95, 2.05, -4.65, 2.2).union(Point(-4.7, 2.13).buffer(.1, 4)), RED, d=.024, inside=True)
    for r in range(4):
        for k in range(7):
            u = -5.0 + .075 * k
            face("w", box(u, 1.56 + .095 * r, u + .055, 1.62 + .095 * r), RED if (r, k) in ((2, 3), (1, 5)) else "#c9d0d6", d=.02, inside=True)
    board("w", "TEA IS\nMEDICINE", -6.2, 2.05, .2, WHITE, CORAL, inside=True, pad=.12)
    put("wood_chair_a", -7.35, 0, -4.9, 100, solid=None)
    put("round_stool", -7.0, 0, -6.4, 0, solid=None)
    lamp("Workshop", F.at(-7.0, 2.6, -5.3), "#ffdba0", 1.4, 5)
    kit.tube(F.at(-7.0, 2.9, -5.3), F.at(-7.0, 3.0, -5.3), .16, colour=WHITE, sides=10)
    kit.ball(F.at(-7.0, 2.89, -5.3), (.13, .05, .13), "#ffe9bd", "glow", 8, 4)


def loft():
    """The parts loft, with its stair and the desk where cars are booked in."""
    kit.extrude(F.area(-9.1, -4.4, -7.1, -3.4), UPPER - .2, UPPER, ORANGE, "paint", ("#e9cfa4", "planks"), "wood", under=True)
    for x in (-8.2, -7.1, -6.0, -4.95):
        kit.block(F, x - .05, x + .05, UPPER - .32, UPPER - .2, -7.1, -3.4, shade(ORANGE, .8))
    post = F.at(-4.5, 0, -3.5)
    kit.tube(post, post + UP * (UPPER - .2), .08, colour=ORANGE, sides=8)
    kit.solid(Point(*post[[0, 2]]).buffer(.09, 2), 0, UPPER - .2, "metal")
    stairs(F.at(-8.0, 0, 3.0)[[0, 2]], F.at(-8.0, 0, -3.4)[[0, 2]], 2.0, 0, UPPER, rails=(1, 1), colour="#c5ccd2", skirt=TEAL)
    rail([tuple(F.at(x, 0, z)[[0, 2]]) for x, z in ((-7.0, -3.45), (-4.45, -3.45), (-4.45, -7.1))], UPPER, YELLOW)
    kit.block(F, -7.0, -4.4, UPPER, UPPER + .12, -3.44, -3.42, YELLOW)
    # A desk under the paperwork, and racks.
    put("wooden_table", -5.05, UPPER, -6.7, 0, solid="wood")
    put("ledger_open", -5.1, UPPER + .8, -6.65, 5, solid=None)
    put("desk_lamp", -4.72, UPPER + .8, -6.85, 20, solid=None)
    put("wood_chair_b", -5.05, UPPER, -6.0, 170, solid=None)
    put("metal_rack", -4.75, UPPER, -4.2, -90, solid="metal")
    for y, z, tint in ((.52, -4.4, RED), (.52, -4.05, YELLOW), (.95, -4.2, BLUE), (1.38, -4.35, GREEN), (1.38, -3.98, PINK)):
        kit.block(F, -4.98, -4.56, UPPER + y, UPPER + y + .24, z - .14, z + .14, tint)
    board("n", "PATIENTS", -5.05, 5.55, .2, WHITE, NAVY, inside=True, pad=.08)
    face("n", box(-5.75, 4.45, -4.45, 5.35), "#cfa46a", "canvas", d=.02, inside=True, depth=.02)
    for k, (tint, a) in enumerate(((WHITE, 4), (YELLOW, -5), (PINK, 3), (WHITE, -3), ("#bfe6fb", 6), (WHITE, -6))):
        u, v = -5.55 + .42 * (k % 3), 4.72 + .38 * (k // 3)
        face("n", shapely.affinity.rotate(box(u - .13, v - .15, u + .13, v + .15), a), tint, "canvas", d=.026, inside=True)
        face("n", Point(u, v + .12).buffer(.02, 2), RED, d=.032, inside=True)


def west_wall():
    """What every driver should know, over the stair."""
    face("w", box(-2.9, 3.75, 3.4, 5.85), INK, d=.05, inside=True, depth=.05)
    face("w", box(-2.84, 3.81, 3.34, 5.79), "#fff3cf", d=.056, inside=True)
    face("w", box(-2.84, 5.2, 3.34, 5.79), RED, d=.06, inside=True)
    words("w", "HOW TO DRIVE A BUMPER CAR", .25, 5.5, .34, WHITE, .066, inside=True)
    for k, (line, tint) in enumerate((("1  BUMP", BLUE), ("2  SAY SORRY", PURPLE), ("3  BUMP AGAIN", CORAL))):
        words("w", line, -.6 + .45, 4.9 - .37 * k, .25, tint, .066, inside=True)
    for u, tint, s in ((2.75, RED, 1), (1.98, BLUE, -1)):       # two of them, about to
        pass


# --- The road and the yard ----------------------------------------------------------------------------------
def hot_dog_stop():
    """The cart, in the shade under the gantry where the mechanics buy their lunch."""
    x, z = 3.55, -8.25
    if prop_box("hot_dog_cart"):
        put("hot_dog_cart", x, 0, z, 180, solid="metal")
    else:
        cart(F.at(x, 0, z)[[0, 2]], plan.workshop.yaw, "HOT DOGS", ORANGE)
    put("food_litter", 2.1, 0, -9.0, 40, solid=None)
    put("trash_can", 5.35, 0, -7.85, 180, solid="metal")


def canteen():
    """The staff's own little building between the workshop and the Midway: low, with its roof used."""
    mass = mass_at(35.5, 18)
    high, mint, trim = 3.5, "#9be3c6", CORAL
    kit.extrude(mass, 0, .5, BRICK, "brick")
    kit.extrude(mass, .5, high, mint, "boards", ("#cfc8b8", "concrete"))
    kit.extrude(mass.buffer(.06, join_style="mitre"), .5, .58, WHITE, "paint", under=True)
    parapet = mass.buffer(.12, join_style="mitre").difference(mass.buffer(-.16, join_style="mitre"))
    kit.extrude(parapet, high - .18, high + .42, trim, "paint", (WHITE, "paint"), under=True)
    kit.solid(mass, 0, high + .1, "concrete")
    kit.solid(mass, high + .1, 12, "body")
    ring = list(mass.exterior.simplify(.25).coords)
    walls_ = []
    for a, b in zip(ring, ring[1:]):
        m, length = (np.array(a) + b) / 2, math.dist(a, b)
        n = np.array([b[1] - a[1], a[0] - b[0]]) / length
        kit.tube((a[0], 0, a[1]), (a[0], high - .18, a[1]), .09, colour=WHITE, sides=6)
        if length > 1.2 and walks.union(clear).buffer(-.2).contains(Point(m + n * .9)):
            walls_.append((n, *edge_frame(a, b, m + n)))
    for n, f, length in walls_:
        facing = f.way(0, -1)[[0, 2]]
        if n[1] < -.7:                                          # north, to the yard: the staff's notice board
            kit.block(f, -.95, .95, .95, 2.15, -.07, 0, WHITE)
            kit.block(f, -.87, .87, 1.03, 2.07, -.085, 0, "#cfa46a", "canvas")
            for k in range(7):
                x, y = -.7 + .24 * k, 1.28 + .42 * (k % 2) + .03 * (k % 3)
                kit.block(f, x - .1, x + .1, y - .14, y + .14, -.095, -.08, (WHITE, YELLOW, PINK, "#bfe6fb", WHITE, "#c8f0b8", YELLOW)[k])
                kit.ball(f.at(x, y + .11, -.1), .018, RED, sides=5, rings=3)
            sign("SMILE! YOU'RE ON", f.at(0, 2.55, -.1), facing, .24, NAVY, YELLOW, .12, lit=False)
        elif length > 4:                                        # south-east, to the Midway: the canteen's hatch
            x0, x1 = -1.9, .9
            kit.block(f, x0 - .1, x1 + .1, 1.02, 2.45, -.05, .02, trim)
            kit.quad(*[f.at(x, y, -.06) for x, y in ((x0, 1.12), (x1, 1.12), (x1, 2.35), (x0, 2.35))], "#fff2d6", "window", f.way(0, -1))
            for x in np.linspace(x0, x1, 4):
                kit.block(f, x - .035, x + .035, 1.1, 2.38, -.1, -.04, WHITE)
            kit.block(f, x0 - .2, x1 + .2, .98, 1.05, -.42, 0, "#e9cfa4", "planks", "wood")
            for x in (x0 + .2, x1 - .2):
                kit.quad(f.at(x - .03, .98, -.38), f.at(x + .03, .98, -.38), f.at(x + .03, .6, -.01), f.at(x - .03, .6, -.01), trim, "paint", f.way(0, -1) - UP)
            awning(f, x0 - .25, x1 + .25, 2.95, -.02, .95, (trim, WHITE), .3)
            sign("STAFF CANTEEN", f.at(-.5, 3.62, -.2), facing, .42, WHITE, NAVY, .16)
            kit.block(f, 1.45, 2.4, 0, 2.12, -.05, .02, WHITE)
            kit.block(f, 1.53, 2.32, .02, 2.04, -.07, .02, BLUE, "boards")
            kit.block(f, 1.7, 2.15, 1.25, 1.75, -.085, .0, "#4f86ad", "window")
            kit.ball(f.at(2.22, 1.0, -.11), .035, YELLOW, sides=6, rings=4)
            kit.block(f, 1.4, 2.45, 0, .06, -.4, 0, STEEL)
        else:                                                   # a window that opens on the yard
            w = length / 2 - .45
            kit.block(f, -w - .09, w + .09, 1.0, 2.3, -.06, .02, WHITE)
            kit.quad(*[f.at(x, y, -.065) for x, y in ((-w, 1.1), (w, 1.1), (w, 2.2), (-w, 2.2))], "#dff1fb", "window", f.way(0, -1))
            kit.block(f, -.03, .03, 1.1, 2.2, -.1, -.05, WHITE)
            kit.block(f, -w, w, 1.7, 1.75, -.1, -.05, WHITE)
            kit.block(f, -w - .15, w + .15, .74, .98, -.3, 0, trim, "boards")
            for k in range(6):
                kit.ball(f.at(-w + 2 * w * (k + .5) / 6, 1.03, -.16), (.13, .11, .11), (GREEN, PINK, GREEN, YELLOW, GREEN, RED)[k], sides=6, rings=4)
    # The roof: someone's lunch break, and the kitchen's fan.
    top = Frame(35.35, 17.6, .5, high)
    for k in range(5):                                          # a deck chair
        q = [top.at(x, y, z) for x, y, z in ((-.28 + .112 * k, .3, .45), (-.168 + .112 * k, .3, .45), (-.168 + .112 * k, .95, -.55), (-.28 + .112 * k, .95, -.55))]
        for s in (1, -1):
            kit.quad(*q, (YELLOW, WHITE)[k % 2], "canvas", UP * s)
    for x in (-.31, .31):
        beam(top.at(x, .02, -.3), top.at(x, .34, .5), .03, "#c98f4d")
        beam(top.at(x, .02, .4), top.at(x, 1.0, -.58), .03, "#c98f4d")
    pole = top.at(.75, 0, -.2)
    kit.tube(pole, pole + UP * 2.1, .025, colour=WHITE, sides=6)
    kit.cone(pole[[0, 2]], high + 1.75, high + 2.15, 1.05, .04, (RED, WHITE), sides=12)
    kit.block(top, -1.0, -.6, 0, .35, -.1, .25, BLUE)
    kit.block(top, -1.02, -.58, .35, .4, -.12, .27, WHITE)
    fan = np.array([34.35, high, 20.6])
    kit.tube(fan, fan + UP * .7, .25, colour=STEEL, sides=10)
    kit.tube(fan + UP * .78, fan + UP * .98, .4, .1, colour=STEEL, sides=10)
    place("Workshop", "duct_fan", (34.6, high + .02, 16.1), 0, solid=None)


def edge_x(z):
    """Where the yard's east wall stands."""
    return 42.5 + (z + 3) / 17 if z < 14 else 43.5


def staff_gate():
    """The gate the staff come in by, in the yard's wall: shut."""
    f, _ = edge_frame((edge_x(5.0), 5.0), (edge_x(9.4), 9.4), (39, 7))
    for x in (-2.2, 2.2):
        kit.block(f, x - .2, x + .2, 0, 3.5, -.3, .1, ORANGE, "plaster", "concrete")
        kit.block(f, x - .26, x + .26, 3.5, 3.62, -.36, .16, WHITE)
        kit.ball(f.at(x, 3.82, -.1), .2, "#fff0c4", "glow", 10, 6)
        kit.block(f, x - .23, x + .23, 0, .4, -.33, .1, NAVY)
    for s in (-1, 1):
        u0, u1 = sorted((s * .03, s * 1.98))
        kit.block(f, u0, u1, .08, 2.75, -.1, -.02, TEAL, "boards", "wood")
        for v0, v1 in ((.08, .24), (1.32, 1.46), (2.6, 2.75)):
            kit.block(f, u0, u1, v0, v1, -.14, -.1, WHITE)
        for u in (u0, u1 - .13):
            kit.block(f, u, u + .13, .08, 2.75, -.142, -.1, WHITE)
        kit.block(f, *sorted((s * .1, s * .16)), 1.0, 1.3, -.2, -.14, INK)
    kit.block(f, -2.0, 2.0, 2.75, 3.4, -.1, 0, NAVY)
    sign("STAFF ONLY", f.at(0, 3.08, -.13), f.way(0, -1)[[0, 2]], .42, WHITE, None)
    sign("THIS WAY TO REAL LIFE", f.at(0, 1.89, -.15), f.way(0, -1)[[0, 2]], .15, NAVY, YELLOW, .08, lit=False)


def golf_cart(at, yaw):
    """What the park's staff get about in. Its front is the frame's -z."""
    f = Frame(*at, yaw)
    for x in (-.52, .52):
        for z in (-.78, .72):
            kit.tube(f.at(x - .09, .23, z), f.at(x + .09, .23, z), .23, colour=INK, sides=12)
            kit.tube(f.at(x - .1, .23, z), f.at(x + .1, .23, z), .12, colour=WHITE, sides=10)
    kit.block(f, -.55, .55, .28, .38, -.95, 1.12, INK)
    nose = lambda w, y, z: [f.at(-w, y, z), f.at(w, y, z)]  # noqa: E731
    line = [nose(.5, .3, -1.18), nose(.52, .62, -1.14), nose(.5, .84, -.82), nose(.5, .96, -.68)]
    for (a, b), (c, d) in zip(line, line[1:]):
        kit.quad(a, b, d, c, PINK, "paint", f.way(0, -1) + UP * .4)
    for s in (0, 1):
        side = [r[s] for r in line] + [f.at(.5 * (2 * s - 1), .3, -.68)]
        for k in range(1, 4):
            kit.quad(side[4], side[k - 1], side[k], side[k], PINK, "paint", f.way(2 * s - 1, 0))
    kit.block(f, -.5, .5, .38, .96, -.7, -.66, shade(PINK, .85))
    kit.block(f, -.53, .53, .3, .42, -1.22, -1.14, WHITE)
    for x in (-.36, .36):
        kit.ball(f.at(x, .68, -1.09), (.09, .09, .05), "#fff6cf", "glow", 8, 5)
    kit.block(f, -.55, .55, .38, .66, .1, .62, PINK)
    kit.block(f, -.52, .52, .66, .78, .06, .58, WHITE, "canvas")
    kit.block(f, -.52, .52, .8, 1.22, .56, .66, WHITE, "canvas")
    kit.block(f, -.55, .55, .38, .8, .68, 1.2, PINK)
    kit.block(f, -.5, .5, .801, .806, .73, 1.15, INK)
    kit.tube(f.at(-.24, .9, -.62), f.at(-.24, 1.05, -.36), .02, colour=INK, sides=5)
    hoop(f.at(-.24, 1.06, -.35), f.way(1, 0), UP * .8 + f.way(0, .5) * -.6, .17, .17, .016, INK, 5, 12)
    for x in (-.52, .52):
        beam(f.at(x, .94, -.7), f.at(x, 1.86, -.52), .025, WHITE)
        beam(f.at(x, .8, .66), f.at(x, 1.86, .72), .025, WHITE)
    for k in range(6):
        x0, x1 = -.62 + 1.24 * k / 6, -.62 + 1.24 * (k + 1) / 6
        kit.block(f, x0, x1, 1.86, 1.93, -.72, .92, (PINK, WHITE)[k % 2], "canvas")
    for z in (-.72, .92):
        for k in range(6):
            x0 = -.62 + 1.24 * k / 6
            for s in (1, -1):
                kit.quad(f.at(x0, 1.86, z), f.at(x0 + .206, 1.86, z), f.at(x0 + .103, 1.72, z), f.at(x0 + .103, 1.72, z), (PINK, WHITE)[k % 2], "canvas", f.way(0, s))
    # In the back: the litter round's bin bag and grabbers.
    kit.ball(f.at(-.2, .98, .95), (.24, .24, .2), "#3c4a6b", sides=8, rings=5)
    kit.tube(f.at(.3, .82, .9), f.at(.42, 1.75, 1.0), .015, colour=YELLOW, sides=5)
    kit.tube(f.at(.18, .82, 1.0), f.at(.16, 1.6, 1.1), .015, colour=GREEN, sides=5)
    kit.hull([f.at(x, y, z) for x in (-.56, .56) for y, z in ((0, -1.2), (.62, -1.16), (.96, -.68), (0, 1.2), (.8, 1.2), (.96, .1))], "metal")
    kit.hull([f.at(x, y, z) for x in (-.52, .52) for y in (.7, 1.22) for z in (.5, .68)], "metal")
    kit.hull([f.at(x, y, z) for x in (-.62, .62) for y in (1.86, 1.93) for z in (-.72, .92)], "metal")


def pallet(f, y):
    for z in (-.42, 0, .42):
        kit.block(f, -.6, .6, y, y + .09, z - .05, z + .05, "#a9793f", "planks")
    for k in range(6):
        x = -.6 + .22 * k
        kit.block(f, x, x + .1, y + .09, y + .115, -.5, .5, "#c79a5c", "planks")


def cone(x, z):
    c = np.array([x, 0, z])
    kit.block(Frame(x, z, x), -.17, .17, 0, .035, -.17, .17, "#e0561f")
    for y0, y1, tint in ((.035, .2, "#ff6a26"), (.2, .32, WHITE), (.32, .5, "#ff6a26")):
        kit.tube(c + UP * y0, c + UP * y1, .13 - .2 * y0, .13 - .2 * y1, colour=tint, sides=10, caps=y1 == .5)


def drape(f, hx, hz, lumps, colour):
    """A tarpaulin over things: `lumps` are (x, z, half x, half z, top)."""
    nx, nz = 14, 10

    def y(x, z):
        best = .02
        for lx, lz, a, b, top in lumps:
            d = math.hypot(max(0, abs(x - lx) - a), max(0, abs(z - lz) - b))
            best = max(best, top - 2.2 * d - .05 * math.sin(5 * x + 3 * z))
        return best

    g = [[f.at(x, y(x, z) + .012, z) for z in np.linspace(-hz, hz, nz + 1)] for x in np.linspace(-hx, hx, nx + 1)]
    for i in range(nx):
        for j in range(nz):
            a, b, c, d = g[i][j], g[i + 1][j], g[i + 1][j + 1], g[i][j + 1]
            for t in ((a, b, c), (a, c, d)):
                n = np.cross(t[1] - t[0], t[2] - t[0])
                n = n * (1 if n[1] > 0 else -1) / (np.linalg.norm(n) or 1)
                kit.faces(t, [n] * 3, colour, "canvas")
    for lx, lz, a, b, top in lumps:
        kit.hull([f.at(lx + sx * (a + .1), v, lz + sz * (b + .1)) for sx in (-1, 1) for sz in (-1, 1) for v in (0, top)], "wood")


def yard():
    """The staff side: everything stands along the wall, and the middle is left for people."""
    staff_gate()
    golf_cart((edge_x(1.4) - .85, 1.4), .06)
    place("Workshop", "park_bin_red", (edge_x(-1.2) - .5, 0, -1.2), -90)
    place("Workshop", "trash_bag", (edge_x(-1.9) - .45, 0, -1.95), 30, solid=None)
    for x, z in ((edge_x(3.3) - .45, 3.3), (edge_x(3.8) - .4, 3.85)):
        cone(x, z)
    f = Frame(edge_x(10.9) - .75, 10.9, math.pi / 2 + .05)
    for k in range(5):
        pallet(Frame(f.origin[0] + .02 * (k % 2), f.origin[2] - .03 * (k % 3), math.pi / 2 + .05 + .04 * (k % 2)), .118 * k)
    kit.solid(f.area(-.62, .62, -.52, .52), 0, .59, "wood")
    # Pieces of old rides, waiting for a museum: a clown's nose, a teacup, a galloper, and what the sheet hides.
    nose = np.array([edge_x(12.6) - .75, .62, 12.6])
    kit.ball(nose, .64, RED, sides=18, rings=10)
    kit.tube(nose - UP * .62, nose - UP * .45, .4, colour="#c98f4d", material="planks", sides=10)
    kit.hull([nose + np.array(v) * .6 for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1), (.7, .6, 0), (-.7, .6, 0), (0, .6, .7), (0, .6, -.7), (.7, -.6, 0), (-.7, -.6, 0), (0, -.6, .7), (0, -.6, -.7))], "wood")
    place("Workshop", "teacup", (42.4, 0, 14.75), 115, solid="wood")
    if not prop_box("teacup"):
        kit.tube((42.4, 0, 14.75), (42.4, .85, 14.75), .6, .92, colour=PINK, sides=16)
        kit.solid(Point(42.4, 14.75).buffer(.85, 3), 0, .85, "wood")
    under = Frame(42.55, 17.75, math.pi / 2 + .05)
    drape(under, 1.55, .85, ((-.75, .05, .35, .3, 1.25), (.55, 0, .6, .38, .85)), "#2f7fd0")
    for x, z in ((-.75, .85), (.5, .85)):
        kit.tube(under.at(x, 0, z), under.at(x, .1, z), .1, colour=STEEL, sides=8)
    place("Workshop", "carousel_horse_black", (42.75, 0, 16.0 + .02), 90, solid=None)


def build():
    walls()
    roof()
    steelwork()
    doors()
    front()
    gantry()
    floor()
    lift()
    hoist()
    paint_corner()
    strip_down()
    recovery()
    tea_corner()
    loft()
    west_wall()
    hot_dog_stop()
    canteen()
    yard()
