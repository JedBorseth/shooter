"""The harbour's working vehicles, each drawn in its own frame (rig.py): the
market's van, the haulier's lorry, the trailer at the gate, the cold store's
forklift. Their places and collision stay with the areas they stand in.
"""

from __future__ import annotations

import math
import random

from .rig import AMBER, BLACK, IRON, LENS, MUD, RED, RUST, SOOT, ZINC, Machine, blend, rounded
from .plan import PI
from .van import _wing

CRANE = (0.400, 0.200, 0.020)
CREAM, NAVY, WHITE = (0.50, 0.41, 0.235), (0.014, 0.036, 0.092), (0.50, 0.51, 0.49)
CABBLUE, YELLOW, OXIDE = (0.022, 0.085, 0.190), (0.54, 0.275, 0.020), (0.200, 0.026, 0.016)
CLOTH = (0.055, 0.045, 0.036)


def along(table, q):
    """`table` of (key, value), read between its rows."""
    if q <= table[0][0]:
        return table[0][1]
    for (a, u), (b, v) in zip(table, table[1:]):
        if q <= b:
            return u + (v - u) * (q - a) / (b - a)
    return table[-1][1]


def arch_over(z, zc, yc, r, floor):
    """The height of a wheel arch's edge over z, or the sill's."""
    d = abs(z - zc)
    return max(floor, yc + math.sqrt(max(0.0, r * r - d * d))) if d < r else floor


def around(zc, r, ks=(-1.0, -0.94, -0.77, -0.42, 0.0, 0.42, 0.77, 0.94, 1.0)):
    return [zc + r * k for k in ks]


def housing(v, zc, yc, r, x0, x1, floor):
    """The dark box of a wheel arch, seen past the tyre."""
    ts = [PI * i / 8 for i in range(9)]
    pts = [(zc + r * math.cos(t), max(floor, yc + r * math.sin(t))) for t in ts]
    v.skin([(x, y, z) for x in (x0, x1) for z, y in pts], [(i, i + 1, i + 10, i + 9) for i in range(8)], blend(MUD, SOOT, 0.7), lambda p: (0.0, yc - p[1], zc - p[2]), rough=1.8, dirt=0.6)
    v.skin([(x0, y, z) for z, y in pts], [tuple(range(9))], SOOT, (x1 - x0, 0, 0), rough=1.8, dirt=0.4)


# --- The market's van -----------------------------------------------------------------
def market_van(at, droop):
    """A forward-set delivery van of the fifties: tall flat sides ribbed along the
    skirt, a two-pane screen, a short round bonnet between pressed wings.
    `droop`: how far the off front wheel hangs into the shell hole."""
    v = Machine(at, ((-1.45, 0.36), (1.42, 0.36)), sill=0.42, seed=20, look="paint_navy")
    side = [(0.42, 0.955), (0.6, 0.978), (1.0, 0.985), (1.22, 0.982), (1.5, 0.968), (1.8, 0.945)]
    roof = [(0.0, 2.11), (0.3, 2.103), (0.6, 2.078), (0.8, 2.03), (0.9, 1.95), (0.945, 1.8)]
    rows = [(along(side, y), y) for y in (1.0, 1.22, 1.5, 1.8)] + [(0.90, 1.95), (0.8, 2.03), (0.6, 2.078), (0.3, 2.103), (0.0, 2.11)]

    def front(x, y):
        return 1.46 - 0.27 * max(0.0, y - 1.2) - 0.11 * min(1.0, abs(x) / 0.96) ** 3
    base = front(0.97, 1.0)

    def shell(s):
        def fn(u, row):
            zb, lean = u
            x, y = row
            k = max(0.0, (-2.02 - zb) / 0.26)  # the tail tucks in
            return (s * x * (1 - 0.045 * k * k), y - 0.09 * k * k * max(0.0, y - 1.4) / 0.7, zb + lean * (front(x, y) - base))
        return fn
    cols = [(-2.28, 0), (-2.2, 0), (-2.08, 0), (-1.75, 0), (-1.3, 0), (-0.85, 0), (-0.4, 0), (0.05, 0), (0.44, 0), (0.56, 0.05), (0.85, 0.4), (1.16, 0.9), (base, 1)]
    skirt = [(q, 0.0) for q in sorted({-2.28, -2.2, -2.08, -0.6, -0.1, 0.44, 0.9, *around(-1.45, 0.44)})]
    for s in (-1, 1):
        fn = shell(s)
        v.panel(fn, cols, rows, CREAM, lambda p, s=s: (s * 1.0, max(0.0, p[1] - 1.6) * 3, 0.0), holes=[((0.56, 0.05), (1.16, 0.9), rows[1], rows[3])], lining=blend(CREAM, SOOT, 0.35), rough=0.55)

        def low(u, t, s=s):
            y0 = arch_over(u[0], -1.45, 0.36, 0.44, 0.42)
            y = y0 + (1.0 - y0) * t
            k = max(0.0, (-2.02 - u[0]) / 0.26)
            return (s * along(side, y) * (1 - 0.045 * k * k), y, u[0])
        v.panel(low, skirt, (0.0, 0.3, 0.65, 1.0), NAVY, (s, 0, 0), look="steel_painted", rough=1.0)
        v.rod([(s * 0.975, arch_over(z, -1.45, 0.36, 0.44, 0.42), z) for z in around(-1.45, 0.44)], 0.014, look="paint_navy", sides=5)
        housing(v, -1.45, 0.36, 0.44, s * 0.66, s * 0.96, 0.42)
        for zz in [-2.12 + 0.135 * i for i in range(19) if s < 0]:  # (the other side stands against a wall) pressed ribs along the skirt
            y0 = arch_over(zz, -1.45, 0.36, 0.44, 0.42) + 0.07
            if zz < 0.44 and y0 < 0.84:
                q = [(0.979, y, zz + d) for y in (y0, 0.93) for d in (-0.024, 0.024)] + [(0.994, y, zz + d) for y in (y0 + 0.03, 0.9) for d in (-0.011, 0.011)]
                v.at.hull([(s * (x - (0.018 if y < 0.6 else 0.0) * (0.6 - y) / 0.18), y, z) for x, y, z in q], "paint_navy")
        v.rod([(s * 0.95, 1.0, -2.29), (s * 0.99, 1.0, -2.08), (s * 0.992, 1.0, base)], 0.016, look="chrome", sides=5)
        gut = [(s * 0.957 * (0.955 if z < -2.2 else 1.0), 1.815, z) for z in (-2.27, -2.05, -0.6, 0.5, 1.08)]
        v.rod(gut, 0.012, look="paint_cream", sides=5)
        # The door: its shut lines, handle, hinges, and a step under it.
        door = [fn((0.47, 0.0), r) for r in rows[:4]]
        v.seam([(s * 0.984, 0.48, 0.47), *[(s * (abs(x) + 0.002), y, z) for x, y, z in door], fn((1.2, 0.93), rows[3]), fn((1.27, 0.97), rows[1]), fn((1.27, 0.97), rows[0]), (s * 0.987, 0.92, 1.0), (s * 0.984, 0.48, 0.96)])
        v.rod([(s * 0.985, 1.12, 0.56), (s * 1.025, 1.12, 0.57), (s * 1.025, 1.115, 0.70)], 0.011, look="chrome", sides=6)
        for y in (0.7, 1.12):
            v.rod([(s * 0.99, y - 0.045, 1.0 + 0.27 * (y > 1)), (s * 0.99, y + 0.045, 1.0 + 0.27 * (y > 1))], 0.015, look="paint_navy" if y < 1 else "paint_cream", sides=6)
        v.brick(s * 0.62, s * 0.97, 0.29, 0.325, 0.42, 0.98, IRON, 0.008)
        # The name, painted on the flat of the side.
        for body, dx, y, size, look in (("HARBOUR", 0.986, 1.50, 0.29, "paint_navy"), ("FISH MARKET", 0.991, 1.27, 0.22, "paint_navy"), ("FRESH EVERY MORNING", 0.993, 1.11, 0.095, "paint_oxide")) if s < 0 else ():
            v.text(body, s * dx, y, -0.92, s, size, look)
        # The mirror, its arm off the pillar.
        v.rod([(s * 0.95, 1.36, 1.27), (s * 1.09, 1.44, 1.36), (s * 1.10, 1.56, 1.36)], 0.009, look="chrome", sides=5)
        v.slab([(s * 1.10 + a, 1.62 + b) for a, b in rounded(-0.062, 0.062, -0.1, 0.1, 0.04, 2)], 1.345, 1.375, BLACK, "z", 0.008, rough=0.5)
        v.slab([(s * 1.10 + a, 1.62 + b) for a, b in rounded(-0.052, 0.052, -0.09, 0.09, 0.034, 2)], 1.341, 1.3455, (0.20, 0.23, 0.26), "z", 0.0, rough=0.1, dirt=0.3, detail=True)

    # The face: two panes in the one pressing, wipers, the roof's front edge.
    us = (-1.0, -0.96, -0.89, -0.5, -0.05, 0.05, 0.5, 0.89, 0.96, 1.0)

    def face(u, t):
        x = u * along(side, min(t, 1.8))
        y = min(t, along(roof, abs(x)))
        return (x, y, front(x, y))
    v.panel(face, us, (1.0, 1.24, 1.5, 1.82, 1.9, 2.2), CREAM, (0.0, 0.25, 1.0), holes=[(-0.89, -0.05, 1.24, 1.82), (0.05, 0.89, 1.24, 1.82)], lining=blend(CREAM, SOOT, 0.35), rough=0.5, rubber=0.017)
    v.rod([(x, along(roof, abs(x)) + 0.004, front(x, along(roof, abs(x))) + 0.004) for x in (-0.945, -0.9, -0.8, -0.6, -0.3, 0.0, 0.3, 0.6, 0.8, 0.9, 0.945)], 0.017, look="paint_cream", sides=6)
    for x0, x1 in ((-0.62, -0.34), (0.28, 0.58)):
        a, b = (x0, 1.215, front(x0, 1.215) + 0.02), (x1, 1.50, front(x1, 1.5) + 0.022)
        v.rod([a, b], 0.006, look="paint_black", sides=4)
        v.rod([(x1 - 0.13, 1.34, front(x1 - 0.13, 1.34) + 0.013), (x1 + 0.10, 1.66, front(x1 + 0.1, 1.66) + 0.013)], 0.0075, look="rubber", sides=4)
        v.turn((x0, 1.21, front(x0, 1.21)), "z", [(-0.01, 0.022), (0.025, 0.018), (0.03, 0.0)], BLACK, 8, detail=True)
    # Bonnet: short and round, its hinge, side seams, vents and maker's bar.
    st = [(1.22, 0.92, 1.235), (1.42, 0.86, 1.225), (1.62, 0.77, 1.195), (1.8, 0.695, 1.145), (1.94, 0.645, 1.075), (2.05, 0.61, 0.985), (2.105, 0.585, 0.90)]
    half = [(1.0, 0.0), (1.0, 0.55), (0.985, 0.78), (0.93, 0.90), (0.80, 0.965), (0.55, 0.99), (0.25, 1.0), (0.0, 1.0)]
    arcs = half + [(-a, b) for a, b in reversed(half[:-1])]

    def hood(q, k):  # behind the grille it tucks in under the wings
        inside = k[1] < 0.6 and q[0] < 2.0
        return (k[0] * (0.5 if inside else q[1]), 0.5 + (q[2] - 0.5) * k[1], q[0])
    v.panel(hood, st, arcs, lambda p: SOOT if p[2] < 2.0 and p[1] < 0.95 and abs(p[0]) < 0.51 else CREAM, lambda p: (p[0], max(0.0, p[1] - 0.8) * 1.5, 0.25), rough=0.5)
    end = [hood(st[-1], k) for k in arcs]
    v.skin(end, [tuple(range(len(end)))], CREAM, (0, 0, 1), rough=0.6)
    v.rod([(0.0, q[2] + 0.004, q[0]) for q in st], 0.009, look="chrome", sides=5)
    for s in (-1, 1):
        v.seam([(s * (hood(q, half[2])[0] + 0.001), hood(q, half[2])[1], q[0]) for q in st[1:]])
        v.rod([(s * 0.80, 1.05, 1.56), (s * 0.83, 1.05, 1.57), (s * 0.80, 1.05, 1.68)], 0.009, look="chrome", sides=5, detail=True)
    # Grille: a pressed oval mouth, dark inside, seven bowed bars.
    mouth = rounded(-0.47, 0.47, 0.55, 0.89, 0.13, 4)
    v.slab(mouth, 2.09, 2.112, SOOT, "z", 0.0, rough=1.8)
    v.rod([(x, y, 2.118) for x, y in mouth + mouth[:1]], 0.021, look="chrome", sides=6)
    for k in range(6):
        y = 0.60 + 0.048 * k
        w = 0.455 if 0.66 < y < 0.79 else 0.425
        v.rod([(-w, y, 2.115), (-w * 0.5, y, 2.137), (0.0, y, 2.145), (w * 0.5, y, 2.137), (w, y, 2.115)], 0.0095, look="chrome", sides=5)
    v.rod([(0.0, 0.565, 2.14), (0.0, 0.88, 2.14)], 0.012, look="chrome", sides=5)
    v.turn((0.0, 0.965, 2.075), "z", [(0.0, 0.05), (0.022, 0.046), (0.028, 0.0)], NAVY, 14, rough=0.3, detail=True)
    # Wings, the valance between them, lamps, bumper, plate.
    _wing(v, 1.42, 0.56, 1.0, 0.44, -0.3, PI - 0.12, tail=0.0)
    for s in (-1, 1):  # the wings' inner walls
        v.slab([(1.42 + 0.44 * math.cos(PI * k / 8), 0.36 + 0.46 * math.sin(PI * k / 8)) for k in range(9)], s * 0.62, s * 0.65, SOOT, "x", 0.0, rough=1.8)
    v.slab([(-0.66, 0.40), (0.66, 0.40), (0.62, 0.56), (-0.62, 0.56)], 1.98, 2.08, NAVY, "z", 0.015, look="steel_painted")
    for s in (-1, 1):
        v.lamp((s * 0.765, 0.935, 1.985), 0.108, CREAM, 0.24)
        v.rod([(s * 0.765, 0.83, 1.9), (s * 0.755, 0.72, 1.82)], 0.036, look="paint_navy", sides=8)
        v.turn((s * 0.83, 0.735, 1.89), "z", [(-0.09, 0.0), (-0.06, 0.03), (0.0, 0.038)], NAVY, 10)
        v.turn((s * 0.83, 0.735, 1.89), "z", [(0.0, 0.038), (0.014, 0.034), (0.026, 0.0)], AMBER, 10, (0, 0, 1), rough=0.25)
        v.brick(s * 0.46, s * 0.40, 0.36, 0.48, 1.9, 2.17, IRON, 0.008)
    plan = [(-0.99, 2.02), (-0.9, 2.12), (-0.6, 2.175), (0.0, 2.195), (0.6, 2.175), (0.9, 2.12), (0.99, 2.02)]
    v.slab(plan + [(x * 0.985, z + 0.035) for x, z in reversed(plan)], 0.37, 0.48, (0.40, 0.40, 0.385), "y", 0.012, look="plate", rough=0.45)
    v.brick(-0.27, 0.27, 0.485, 0.595, 2.15, 2.165, BLACK, 0.004)
    v.text("BKW 227", 0.0, 0.503, 2.169, 2, 0.105, "timber_painted_white")
    v.rod([(0.0, 0.40, 2.2), (0.0, 0.33, 2.2)], 0.014, look="rust_heavy", sides=6, detail=True)

    # The tail: two doors with their lights, strap hinges, bar and handle.
    def tail(u, t):
        x = u * along(side, min(t, 1.8)) * 0.955
        y = min(t, along(roof, min(0.945, abs(x) / 0.955)) - 0.09 * max(0.0, min(t, 2.0) - 1.4) / 0.7)
        return (x, y, -2.28 - 0.025 * (1 - u * u))
    two = lambda p: NAVY if p[1] < 0.985 else CREAM  # noqa: E731
    v.panel(tail, (-1.0, -0.72, -0.4, -0.1, 0.1, 0.4, 0.72, 1.0), (0.42, 0.65, 0.98, 0.99, 1.4, 1.75, 1.9, 2.2), two, (0, 0.1, -1), holes=[(-0.72, -0.1, 1.4, 1.75), (0.1, 0.72, 1.4, 1.75)], rough=0.6)
    v.seam([(0.0, 0.43, -2.307), (0.0, 1.98, -2.307)], 0.007)
    v.rod([(0.055, 0.6, -2.32), (0.055, 1.9, -2.32)], 0.012, look="steel_galv", sides=6)
    v.rod([(0.055, 1.12, -2.325), (0.055, 1.12, -2.36), (0.21, 1.12, -2.36)], 0.012, look="chrome", sides=6)
    for s in (-1, 1):
        v.seam([(s * 0.9, 0.46, -2.286), (s * 0.895, 1.8, -2.286)], 0.005)
        for y in (0.62, 1.2, 1.83):
            v.brick(s * 0.5, s * 0.91, y - 0.02, y + 0.02, -2.308, -2.285, CREAM if y > 1 else NAVY, 0.006)
            v.rod([(s * 0.905, y - 0.05, -2.297), (s * 0.905, y + 0.05, -2.297)], 0.016, look="steel_galv", sides=6)
        v.turn((s * 0.82, 0.80, -2.29), "z", [(0.0, 0.055), (-0.012, 0.055)], BLACK, 12, detail=True)
        v.turn((s * 0.82, 0.80, -2.302), "z", [(0.0, 0.046), (-0.02, 0.04), (-0.032, 0.0)], RED, 12, (0, 0, -1), rough=0.25, dirt=0.3)
    v.brick(-0.97, 0.97, 0.36, 0.45, -2.37, -2.31, (0.40, 0.40, 0.385), 0.015, rough=0.5)
    # Underneath, and the cab to look into.
    v.brick(-0.64, 0.64, 0.36, 0.45, -2.26, 1.3, SOOT, 0.02, rough=1.7)
    v.brick(-0.9, 0.9, 0.42, 0.45, -0.95, 0.93, SOOT, 0.005, rough=1.7)
    v.brick(-0.42, 0.42, 0.22, 0.38, -2.1, 1.95, SOOT, 0.03, rough=1.7)
    v.slab([(-0.94, 0.45), (0.94, 0.45), (0.93, 1.75), (0.75, 2.0), (-0.75, 2.0), (-0.93, 1.75)], 0.36, 0.39, blend(NAVY, IRON, 0.5), "z", 0.0, rough=1.2)
    for s in (-1, 1):
        v.slab([(0.44, 0.80), (0.90, 0.80), (0.93, 0.88), (0.88, 0.94), (0.55, 0.93), (0.52, 1.0), (0.46, 1.48), (0.40, 1.48), (0.42, 0.9)], s * 0.16, s * 0.72, CLOTH, "x", 0.02, rough=1.5)
        v.brick(s * 0.12, s * 0.76, 0.45, 0.80, 0.42, 0.85, IRON, 0.01)
    v.slab([(1.36, 1.0), (1.16, 1.06), (1.14, 1.2), (1.4, 1.23)], -0.93, 0.93, NAVY, "x", 0.01, rough=0.7)
    v.steering((-0.44, 1.20, 1.0), 0.2, 0.7)
    v.rod([(-0.44, 1.20, 1.0), (-0.44, 0.7, 1.3)], 0.02, look="paint_black", sides=6)
    # Wheels: the off front one has dropped into the hole, the near front is soft.
    for zc in (-1.45, 1.42):
        for s in (-1, 1):
            hang = droop if zc > 0 and s < 0 else 0.0
            soft = 0.055 if zc > 0 and s > 0 else 0.015
            v.wheel(s * 0.845, zc, 0.36, 0.185, CREAM, y=0.36 - soft - hang, sink=soft, ground=None if hang else 0.0, ratio=0.58, dish=0.25, nuts=5, n=20, grooves=1, hub=0.52, plain=s > 0)
    return v


# --- The haulier's lorry ------------------------------------------------------------------
def cab_lorry(at):
    """A six-wheel refrigerated rigid of the eighties: a tilt cab, a white plastic
    box body in aluminium edges, its fridge on the bulkhead over the cab."""
    v = Machine(at, ((2.55, 0.5), (-1.65, 0.5), (-2.7, 0.5)), sill=0.75, mud=0.9, seed=40)
    hw = 1.36
    alu = (0.42, 0.43, 0.44)
    box = Machine(at, (), sill=1.12, mud=0.7, rust=0.0, seed=41)
    zs, ys = (-3.68, -3.0, -2.2, -1.4, -0.6, 0.2, 0.9, 1.42), (1.12, 1.3, 1.6, 2.4, 3.3, 3.78)
    for s in (-1, 1):
        box.panel(lambda z, y, s=s: (s * hw, y, z), zs, ys, WHITE, (s, 0, 0), rough=0.6)
        # Aluminium edges, their rivets, the panel joints.
        for y0, y1 in ((1.05, 1.23), (3.68, 3.82)):
            box.brick(s * (hw - 0.03), s * (hw + 0.022), y0, y1, -3.72, 1.46, alu, 0.012, rough=0.8)
        for zz in (-3.72, 1.39):
            box.brick(s * (hw - 0.03), s * (hw + 0.026), 1.05, 3.82, zz, zz + 0.075, alu, 0.02, rough=0.8)
        for k in range(1, 5):
            z = -3.68 + 1.02 * k
            box.brick(s * (hw - 0.004), s * (hw + 0.006), 1.23, 3.68, z - 0.025, z + 0.025, blend(WHITE, alu, 0.4), 0.003, detail=False)
        # Two raked stripes and the name.
        for a, b in ((-0.45, 0.45), (0.6, 0.78)):
            box.skin([(s * (hw + 0.0075), y, z) for z, y in ((a, 1.24), (b, 1.24), (b + 0.55, 3.67), (a + 0.55, 3.67))], [(0, 1, 2, 3)], CABBLUE, (s, 0, 0), rough=0.6)
        if s > 0:  # against the haulier's dock: nobody sees this side
            continue
        box.text("NORTHWAY", s * (hw + 0.008), 2.62, -2.05, s, 0.56, "paint_navy")
        box.text("CHILLED DISTRIBUTION", s * (hw + 0.008), 2.28, -2.05, s, 0.2, "paint_navy")
        for z in (-3.2, -1.2, 1.1):  # marker lamps along the skirt
            box.brick(s * (hw + 0.02), s * (hw + 0.04), 1.11, 1.17, z - 0.06, z + 0.06, AMBER, 0.008, rough=0.25, detail=True)
        rng = random.Random(7)
        for _ in range(12):  # splinters
            y, zz, r = rng.uniform(1.5, 3.1), rng.gauss(-0.4, 0.7), rng.uniform(0.012, 0.034)
            ring = [(s * (hw + 0.009), y + r * q * rng.uniform(0.8, 1.25) * math.sin(t), zz + r * q * math.cos(t)) for q in (1.0, 2.1) for t in (PI * j / 4 for j in range(8))]
            box.skin(ring, [tuple(range(8))], SOOT, (s, 0, 0), rough=1.8, dirt=0, detail=True)
            box.skin(ring, [(j, (j + 1) % 8, 8 + (j + 1) % 8, 8 + j) for j in range(8)], blend(WHITE, IRON, 0.75), (s, 0, 0), rough=1.6, dirt=0, detail=True)
    box.brick(-hw, hw, 3.76, 3.83, -3.7, 1.44, blend(WHITE, MUD, 0.25), 0.02)
    box.skin([(x, y, 1.42) for x, y in ((-hw, 1.12), (hw, 1.12), (hw, 3.78), (-hw, 3.78))], [(0, 1, 2, 3)], WHITE, (0, 0, 1))
    box.skin([(x, 1.12, z) for x, z in ((-hw, -3.68), (hw, -3.68), (hw, 1.42), (-hw, 1.42))], [(0, 1, 2, 3)], blend(IRON, MUD, 0.5), (0, -1, 0))
    # The doors at the tail: hinges, lock rods with their cams and handles, seals.
    box.panel(lambda x, y: (x, y, -3.70), (-hw, -0.7, 0.0, 0.7, hw), ys, WHITE, (0, 0, -1), rough=0.6)
    box.seam([(0.0, 1.16, -3.703), (0.0, 3.74, -3.703)], 0.012)
    for y0, y1 in ((1.05, 1.16), (3.72, 3.83)):
        box.brick(-hw - 0.02, hw + 0.02, y0, y1, -3.75, -3.69, alu, 0.012)
    for s in (-1, 1):
        for k in range(4):
            y = 1.36 + k * 0.72
            box.brick(s * 1.12, s * (hw + 0.024), y, y + 0.075, -3.735, -3.70, alu, 0.01, rough=0.8)
            box.rod([(s * (hw + 0.012), y - 0.03, -3.73), (s * (hw + 0.012), y + 0.105, -3.73)], 0.018, look="steel_galv", sides=6)
        for u in (0.30, 0.92):
            box.rod([(s * u, 1.13, -3.74), (s * u, 3.74, -3.74)], 0.019, look="steel_galv", sides=8)
            for y in (1.30, 1.95, 2.8, 3.55):
                box.brick(s * u - 0.045, s * u + 0.045, y, y + 0.06, -3.768, -3.70, alu, 0.008, detail=True)
            for y in (1.135, 3.725):
                box.brick(s * u - 0.05, s * u + 0.05, y - 0.03, y + 0.03, -3.785, -3.72, alu, 0.01)
            box.rod([(s * u, 1.72, -3.75), (s * u + s * 0.05, 1.70, -3.775), (s * u + s * 0.40, 1.68, -3.77)], 0.014, look="steel_galv", sides=6)
            box.brick(s * u + s * 0.32, s * u + s * 0.4, 1.63, 1.74, -3.765, -3.70, alu, 0.01, detail=True)
    # Chassis: two channels, axles on their springs, wings, tanks, side guards.
    for s in (-1, 1):
        v.brick(s * 0.42, s * 0.5, 0.74, 1.04, -3.6, 3.2, IRON, 0.012, rough=1.2)
        for zz in (-2.7, -1.65):
            v.wheel(s * 1.13, zz, 0.5, 0.29, (0.36, 0.36, 0.34), ratio=0.57, dish=-0.55, nuts=8, holes=6, n=20, hub=0.34, plain=s > 0)
            v.turn((s * 0.80, 0.485, zz), "x", [(-0.13, 0.30), (-0.12, 0.485), (0.12, 0.485), (0.13, 0.30)], (0.019, 0.019, 0.020), 10, look="rubber", rough=1.6, dirt=0.4)
            for q in (0.0, 0.05, 0.1):  # the spring's leaves
                v.brick(s * 0.42, s * 0.5, 0.60 + q * 0.6, 0.625 + q * 0.6, zz - 0.5 + 2 * q, zz + 0.5 - 2 * q, IRON, 0.004, detail=True)
            ts = [PI * (0.12 + 0.76 * k / 8) for k in range(9)]
            wing = [(zz + 0.57 * math.cos(t), 0.5 + 0.57 * math.sin(t)) for t in ts]
            v.slab(wing + [(z * 1.0, y + 0.012) for z, y in reversed(wing)], s * 0.66, s * 1.31, BLACK, "x", 0.0, crease=60, rough=1.2)
        v.wheel(s * 1.06, 2.55, 0.5, 0.29, (0.36, 0.36, 0.34), ratio=0.57, dish=0.55, nuts=8, holes=6, n=20, hub=0.34, plain=s > 0)
        v.brick(s * 0.72, s * 1.29, 0.30, 0.72, -3.42, -3.405, BLACK, 0.004, rough=1.4)  # mudflap
        if s < 0:  # the fuel tank, strapped; on the other side a box of chains
            v.slab([(s * a, b) for a, b in rounded(0.72, 1.28, 0.42, 0.95, 0.13, 3)], -0.72, 0.5, (0.33, 0.34, 0.35), "z", 0.02, rough=0.6)
            for z in (-0.45, 0.22):
                strap = [(s * a, b) for a, b in rounded(0.712, 1.288, 0.412, 0.958, 0.135, 3)]
                v.slab(strap, z - 0.03, z + 0.03, IRON, "z", 0.0)
            v.turn((s * 1.0, 0.95, 0.38), "y", [(-0.02, 0.065), (0.035, 0.062), (0.045, 0.0)], IRON, 10, detail=True)
        else:
            v.brick(s * 0.74, s * 1.28, 0.46, 0.96, -0.72, 0.5, OXIDE, 0.02, look="steel_painted", rough=1.0)
            v.seam([(s * 1.283, y, z) for y, z in ((0.5, -0.66), (0.5, 0.44), (0.92, 0.44), (0.92, -0.66), (0.5, -0.66))])
            v.brick(s * 1.275, s * 1.30, 0.84, 0.9, -0.16, -0.06, ZINC, 0.006, detail=True)
        for y in (0.52, 0.80):
            v.brick(s * 1.31, s * 1.34, y, y + 0.1, -1.0, 1.72, alu, 0.01, rough=0.8)
        for z in (-0.9, 0.62, 1.6):
            v.brick(s * 1.27, s * 1.31, 0.5, 1.06, z - 0.025, z + 0.025, IRON, 0.006)
        # The tail lamps in their cluster.
        v.brick(s * 0.78, s * 1.32, 0.66, 0.84, -3.70, -3.62, BLACK, 0.015)
        for a, b, c in ((0.80, 0.93, RED), (0.95, 1.08, RED), (1.10, 1.19, LENS), (1.21, 1.30, AMBER)):
            v.lens(min(s * a, s * b), max(s * a, s * b), 0.685, 0.815, -3.70, -1, c, bezel=False)
        v.brick(s * 0.62, s * 0.7, 0.55, 0.9, -3.68, -3.6, IRON, 0.01)
    for zz in (-2.7, -1.65, 2.55):
        v.rod([(-0.95, 0.485, zz), (0.95, 0.485, zz)], 0.075, look="steel_painted_dark", sides=8)
        if zz < 0:
            v.turn((0.0, 0.485, zz), "z", [(-0.2, 0.0), (-0.17, 0.15), (0.0, 0.2), (0.17, 0.15), (0.2, 0.0)], IRON, 10, dirt=1.0)
    v.brick(-1.28, 1.28, 0.47, 0.59, -3.74, -3.65, IRON, 0.02)  # under-run bar with its marker boards
    for s in (-1, 1):
        v.brick(s * 0.5, s * 1.24, 0.478, 0.582, -3.746, -3.735, (0.50, 0.05, 0.01), 0.002, rough=0.6)
        for k in range(4):
            x = 0.56 + 0.18 * k
            v.skin([(s * a, y, -3.7475) for a, y in ((x, 0.482), (x + 0.07, 0.482), (x + 0.13, 0.578), (x + 0.06, 0.578))], [(0, 1, 2, 3)], (0.54, 0.33, 0.02), (0, 0, -1), rough=0.6, detail=True)
    v.brick(-0.26, 0.26, 0.68, 0.79, -3.665, -3.65, (0.50, 0.33, 0.03), 0.003)
    v.text("NW 61 RFR", 0.0, 0.698, -3.669, 0, 0.1, "paint_black")

    # --- The cab: one pressing round the screen, its corners turned tight.
    def nose(x, y):
        return 3.665 - 0.27 * max(0.0, y - 1.78) - 0.21 * (abs(x) / 1.22) ** 9
    wide = [(0.7, 1.20), (1.0, 1.215), (1.75, 1.22), (2.3, 1.19), (2.74, 1.135)]
    top = [(0.0, 3.03), (0.5, 3.02), (0.9, 2.985), (1.05, 2.93), (1.11, 2.86), (1.135, 2.74)]
    rows = [(along(wide, y), y) for y in (1.3, 1.72, 1.84, 2.25, 2.68)] + [(1.13, 2.78), (1.10, 2.88), (1.03, 2.945), (0.9, 2.985), (0.5, 3.02), (0.0, 3.03)]
    corner = nose(1.22, 1.3)
    cols = [(1.50, 0), (1.78, 0), (2.14, 0), (2.26, 0), (2.7, 0), (3.17, 0.5), (3.3, 0.8), (corner, 1)]
    low = sorted({1.50, 1.78, 3.36, corner, *around(2.55, 0.62)})
    arch = lambda z: arch_over(z, 2.55, 0.5, 0.62, 0.74)  # noqa: E731
    for s in (-1, 1):
        def side(u, r, s=s):
            return (s * r[0], r[1], u[0] + u[1] * (nose(r[0], r[1]) - corner))
        glazed = ((2.26, 0), (3.17, 0.5), rows[2], rows[4])
        v.panel(side, cols, rows, CABBLUE, lambda p, s=s: (s, max(0.0, p[1] - 2.7) * 6, 0.0), holes=[glazed], lining=IRON, rough=0.45)
        v.panel(lambda z, t, s=s: (s * along(wide, arch(z) + (1.3 - arch(z)) * t), arch(z) + (1.3 - arch(z)) * t, z), low, (0.0, 0.35, 1.0), CABBLUE, (s, 0, 0), rough=0.5)
        lip = [(s * 1.215, arch(z), z) for z in around(2.55, 0.62)]
        v.rod([(s * 1.215, 0.6, lip[0][2]), *lip[1:-1], (s * 1.215, 0.6, lip[-1][2])], 0.024, look="paint_black", sides=6)
        housing(v, 2.55, 0.5, 0.62, s * 0.74, s * 1.2, 0.6)
        # The door: shut lines, a sunk handle, the quarterlight's bar, grab rail.
        v.seam([(s * 1.217, 1.16, 2.17), side((2.17, 0), rows[1]), side((2.17, 0), rows[4]), side((2.17, 0), rows[5]), side((3.24, 0.7), rows[5]), side((3.28, 0.8), rows[2]), (s * 1.222, 1.3, 3.33), (s * 1.215, 1.02, 3.33), (s * 1.214, 0.97, 2.98)], 0.006)
        v.slab(rounded(2.24, 2.44, 1.55, 1.64, 0.03, 2), s * 1.216, s * 1.224, SOOT, "x", 0.0, detail=True)
        v.brick(s * 1.222, s * 1.24, 1.605, 1.635, 2.25, 2.43, BLACK, 0.006, detail=True)
        v.rod([side((2.95, 0.3), rows[2]), side((2.95, 0.3), rows[4])], 0.012, look="paint_black", sides=5)
        v.rod([(s * 1.2, 1.28, 2.08), (s * 1.27, 1.31, 2.05), (s * 1.27, 2.1, 2.05), (s * 1.2, 2.13, 2.08)], 0.014, look="paint_black", sides=6)
        # Two steps under the door, sunk in the bumper's return.
        v.brick(s * 0.92, s * 1.2, 0.40, 0.45, 3.2, 3.42, IRON, 0.01, dirt=1.2)
        # Mirrors: a long one and a wide-angle under it, on a loop of tube.
        v.rod([(s * 1.17, 2.62, 3.36), (s * 1.31, 2.64, 3.50), (s * 1.33, 1.98, 3.54), (s * 1.215, 1.92, 3.45)], 0.013, look="paint_black", sides=6)
        for y0, y1 in ((2.18, 2.6), (2.0, 2.15)):
            shape = rounded(1.235, 1.40, y0, y1, 0.045, 2)
            v.slab([(s * a, b) for a, b in shape], 3.50, 3.58, BLACK, "z", 0.018, rough=0.6)
            v.slab([(s * (1.3175 + (a - 1.3175) * 0.88), (y0 + y1) / 2 + (b - (y0 + y1) / 2) * 0.93) for a, b in shape], 3.496, 3.501, (0.20, 0.23, 0.26), "z", 0.0, rough=0.1, dirt=0.3, detail=True)

    us = (-1.0, -0.985, -0.95, -0.89, -0.45, 0.0, 0.45, 0.89, 0.95, 0.985, 1.0)

    def face(u, t):
        x = u * along(wide, min(t, 2.74))
        y = min(t, along(top, abs(x)))
        return (x, y, nose(x, y))
    v.panel(face, us, (0.78, 1.12, 1.62, 1.80, 2.3, 2.72, 2.84, 3.2), CABBLUE, (0.0, 0.2, 1.0), holes=[(-0.95, 0.95, 1.80, 2.72)], lining=IRON, rough=0.45, rubber=0.022)
    v.skin([(x, y, 1.50) for x, y in ((-1.2, 0.78), (1.2, 0.78), (1.22, 1.75), (1.13, 2.78), (0.9, 2.98), (-0.9, 2.98), (-1.13, 2.78), (-1.22, 1.75))], [tuple(range(8))], CABBLUE, (0, 0, -1), rough=0.6)
    v.skin([(x, y, 1.53) for x, y in ((-1.2, 0.78), (1.2, 0.78), (1.13, 2.78), (-1.13, 2.78))], [(0, 1, 2, 3)], blend(IRON, CLOTH, 0.5), (0, 0, 1), dirt=0)
    # Its grille: a black moulding of deep slats, the name bar over it.
    v.slab(rounded(-0.86, 0.86, 1.0, 1.60, 0.05, 2), 3.62, 3.668, SOOT, "z", 0.0, rough=1.8)
    v.rod([(x, y, 3.672) for x, y in (lambda r: r + r[:1])(rounded(-0.86, 0.86, 1.0, 1.60, 0.05, 2))], 0.016, look="paint_black", sides=5)
    for k in range(7):
        y = 1.035 + k * 0.064
        v.slab([(3.665, y), (3.70, y - 0.008), (3.706, y + 0.012), (3.665, y + 0.034)], -0.845, 0.845, BLACK, "x", 0.0, rough=0.7)
    v.brick(-0.845, 0.845, 1.485, 1.585, 3.66, 3.70, BLACK, 0.01, rough=0.6)
    v.text("NORTHWAY", 0.0, 1.50, 3.704, 2, 0.095, "timber_painted_white")
    for x in (-0.42, 0.42):
        v.brick(x - 0.012, x + 0.012, 1.02, 1.47, 3.67, 3.708, BLACK, 0.004, detail=True)
    # Bumper with its lamps, a step in its top, spoiler lip, plate, towing eye.
    plan = [(-1.23, 3.30), (-1.23, 3.52), (-1.17, 3.62), (-0.9, 3.70), (0.0, 3.725), (0.9, 3.70), (1.17, 3.62), (1.23, 3.52), (1.23, 3.30)]
    v.slab(plan, 0.42, 0.93, (0.055, 0.057, 0.060), "y", 0.03, crease=50, rough=1.1)
    v.slab([(x * 0.97, z * 0.99 + 0.008) for x, z in plan], 0.33, 0.43, BLACK, "y", 0.015, crease=50, rough=1.3)
    for s in (-1, 1):
        x0, x1 = sorted((s * 0.62, s * 0.98))
        v.brick(x0 - 0.02, x1 + 0.02, 0.635, 0.865, 3.62, 3.704, BLACK, 0.01, rough=0.6)
        v.brick(x0, x1, 0.655, 0.845, 3.66, 3.706, (0.30, 0.31, 0.32), 0.006, rough=0.3, dirt=0.2)
        v.turn(((x0 + x1) / 2 + s * 0.05, 0.75, 3.708), "z", [(0.0, 0.085, (0.52, 0.54, 0.55)), (0.002, 0.03, (0.20, 0.21, 0.22)), (0.004, 0.0, (0.7, 0.68, 0.6))], ZINC, 14, (0, 0, 1), rough=0.25, dirt=0, detail=True)
        v.skin([(x, y, 3.722) for x, y in ((x0, 0.655), (x1, 0.655), (x1, 0.845), (x0, 0.845))], [(0, 1, 2, 3)], (0, 0, 0), (0, 0, 1), look="glass_clear", dirt=0, rough=1.0)
        for k in range(1, 6):
            x = x0 + 0.06 * k
            v.rod([(x, 0.66, 3.722), (x, 0.84, 3.722)], 0.003, look="glass_clear", sides=3, detail=True)
        v.brick(s * 1.0, s * 1.13, 0.67, 0.83, 3.58, 3.672, AMBER, 0.015, rough=0.25, dirt=0.3)
        v.turn((s * 0.80, 0.52, 3.70), "z", [(0.0, 0.062, BLACK), (0.022, 0.06, BLACK), (0.022, 0.05), (0.03, 0.0)], LENS, 12, (0, 0, 1), rough=0.3, dirt=0.4, detail=True)
        v.brick(s * 0.30, s * 0.34, 1.62, 1.70, 3.64, 3.69, BLACK, 0.006, detail=True)
        # Wipers, resting on the rubber.
        a, b = (s * 0.32 + 0.1, 1.735, 3.69), (s * 0.32 - 0.30, 1.92, nose(0, 1.92) + 0.035)
        v.rod([a, b], 0.009, look="paint_black", sides=4)
        v.rod([(b[0] - 0.33, 1.90, nose(0, 1.90) + 0.022), (b[0] + 0.33, 1.95, nose(0, 1.95) + 0.022)], 0.010, look="rubber", sides=4)
    v.brick(-0.27, 0.27, 0.47, 0.585, 3.722, 3.735, (0.50, 0.50, 0.46), 0.004)
    v.text("NW 61 RFR", 0.0, 0.487, 3.738, 2, 0.1, "paint_black")
    # A smoked visor over the screen, marker lamps, the cab's inside.
    v.slab([(3.38, 2.80), (3.53, 2.715), (3.537, 2.728), (3.39, 2.83)], -0.98, 0.98, BLACK, "x", 0.004, rough=0.3)
    for x in (-0.85, 0.0, 0.85):
        v.brick(x - 0.05, x + 0.05, 3.0 - 0.03 * (x != 0), 3.045 - 0.03 * (x != 0), 3.16, 3.24, AMBER, 0.012, rough=0.3, detail=True)
    v.brick(-1.18, 1.18, 1.70, 1.76, 3.2, 3.58, BLACK, 0.015, rough=1.2)
    for s in (-1, 1):
        v.slab(rounded(2.02, 2.16, 1.2, 2.18, 0.05, 2), s * 0.42, s * 0.92, CLOTH, "x", 0.03, rough=1.6)
        v.slab(rounded(2.04, 2.13, 2.2, 2.42, 0.03, 2), s * 0.55, s * 0.79, CLOTH, "x", 0.02, rough=1.6)
    v.steering((-0.67, 1.93, 3.1), 0.22, 1.05)
    # The fridge on the bulkhead: a rounded cowl, its intake, a fan behind bars.
    v.slab([(1.44, 3.06), (2.05, 3.08), (2.16, 3.18), (2.18, 3.56), (2.08, 3.70), (1.9, 3.74), (1.44, 3.75)], -0.98, 0.98, WHITE, "x", 0.05, crease=50, rough=0.6)
    for s in (-1, 1):
        v.slab([(s * 0.5 + a, 3.37 + b) for a, b in rounded(-0.36, 0.36, -0.15, 0.15, 0.04, 2)], 2.15, 2.185, SOOT, "z", 0.0, rough=1.8)
        for k in range(6):
            v.brick(s * 0.5 - 0.35, s * 0.5 + 0.35, 3.245 + k * 0.047, 3.262 + k * 0.047, 2.17, 2.205, IRON, 0.004, detail=True)
    return v


# --- The trailer at the gate -----------------------------------------------------------------
def flatbed(at):
    """A tandem-axle flatbed on its landing legs, a lift of channel and baulks
    still strapped down."""
    v = Machine(at, ((-1.65, 0.46), (-2.75, 0.46)), sill=0.6, seed=60, look="paint_oxide")
    hw, steel = 1.32, {"look": "steel_painted", "rough": 1.0}
    rng = random.Random(6)
    for s in (-1, 1):
        web = [(-3.66, 0.95), (-2.1, 0.76), (2.35, 0.76), (2.9, 0.93), (3.66, 0.93), (3.66, 1.10), (-3.66, 1.10)]
        v.slab(web, s * 0.46, s * 0.475, OXIDE, "x", 0.0, **steel)
        for (z0, y0), (z1, y1) in zip(web[:5], web[1:5]):  # its bottom flange
            v.slab([(z0, y0), (z1, y1), (z1, y1 - 0.022), (z0, y0 - 0.022)], s * 0.38, s * 0.56, OXIDE, "x", 0.004, **steel)
        for z in (-1.1, -0.3, 0.5, 1.3, 2.1) if s < 0 else ():
            v.brick(s * 0.475, s * 0.55, 0.77, 1.09, z - 0.006, z + 0.006, OXIDE, 0.002, detail=True, **steel)
        # The side rave: a channel, its rope hooks, reflective tape.
        v.slab([(s * a, b) for a, b in ((hw - 0.08, 1.0), (hw, 1.0), (hw, 1.2), (hw - 0.08, 1.2), (hw - 0.08, 1.185), (hw - 0.015, 1.185), (hw - 0.015, 1.015), (hw - 0.08, 1.015))], -3.7, 3.7, OXIDE, "z", 0.0, **steel)
        for k in range(9 if s < 0 else 0):
            z = -3.5 + k * 0.86
            v.brick(s * (hw + 0.001), s * (hw + 0.004), 1.075, 1.125, z, z + 0.3, (0.44, 0.02, 0.015) if k % 2 else (0.5, 0.5, 0.47), 0.0005, rough=0.5, detail=True)
        for zz in (-2.4, -0.9, 0.6, 2.1, 3.2) if s < 0 else ():
            v.rod([(s * (hw - 0.03), 1.015, zz - 0.05), (s * (hw - 0.02), 0.955, zz - 0.05), (s * (hw + 0.012), 0.945, zz), (s * (hw - 0.02), 0.955, zz + 0.05), (s * (hw - 0.03), 1.015, zz + 0.05)], 0.011, look="rust_heavy", sides=5, detail=True)
        for zz in (-2.75, -1.65):
            flat = s > 0 and zz < -2
            v.wheel(s * 1.06, zz, 0.46, 0.40, (0.30, 0.30, 0.29), ratio=0.56, dish=-0.4, nuts=8, holes=6, n=20, sink=0.05 if flat else 0.015, hub=0.40, plain=s > 0)
            ts = [PI * (0.10 + 0.80 * k / 8) for k in range(9)]
            wing = [(zz + 0.525 * math.cos(t), 0.42 + 0.50 * math.sin(t)) for t in ts]
            v.slab(wing + [(z, y + 0.012) for z, y in reversed(wing)], s * 0.82, s * 1.29, BLACK, "x", 0.0, crease=60, rough=1.2)
            for k, (dz, y) in enumerate(((0.42, 0.63), (0.32, 0.605), (0.22, 0.58))):
                v.brick(s * 0.62, s * 0.70, y, y + 0.022, zz - dz, zz + dz, IRON, 0.004, detail=k > 0)
            v.brick(s * 0.60, s * 0.72, 0.44, 0.6, zz - 0.06, zz + 0.06, IRON, 0.01)
        for zz in (-3.25, -2.2, -1.1):
            v.slab([(zz - 0.07, 0.6), (zz + 0.07, 0.6), (zz + 0.14, 0.95), (zz - 0.14, 0.95)], s * 0.60, s * 0.72, OXIDE, "x", 0.008, **steel)
        # Landing leg: a square inner tube out of its housing, a pivoting foot, braces.
        v.brick(s * 0.68, s * 0.82, 0.42, 1.02, 2.29, 2.43, OXIDE, 0.012, **steel)
        v.brick(s * 0.70, s * 0.80, 0.09, 0.44, 2.31, 2.41, ZINC, 0.008, dirt=1.2)
        v.rod([(s * 0.66, 0.10, 2.36), (s * 0.84, 0.10, 2.36)], 0.028, look="rust_heavy", sides=8)
        v.slab([(2.18, 0.03), (2.22, 0.0), (2.50, 0.0), (2.54, 0.03), (2.44, 0.05), (2.41, 0.12), (2.31, 0.12), (2.28, 0.05)], s * 0.62, s * 0.88, IRON, "x", 0.006, dirt=1.2)
        v.rod([(s * 0.75, 0.5, 2.3), (s * 0.5, 0.86, 1.5)], 0.024, look="paint_oxide", sides=6)
        # Tail lamps in a steel guard.
        v.brick(s * 0.80, s * 1.26, 0.72, 0.90, -3.72, -3.66, IRON, 0.012)
        for a, b, c in ((0.83, 0.97, RED), (0.99, 1.10, RED), (1.12, 1.23, AMBER)):
            v.lens(min(s * a, s * b), max(s * a, s * b), 0.745, 0.875, -3.72, -1, c, bezel=False)
        v.brick(s * 0.62, s * 0.70, 0.45, 1.0, -3.60, -3.54, OXIDE, 0.008, **steel)
        v.brick(s * 0.78, s * 1.28, 0.28, 0.68, -3.42, -3.405, BLACK, 0.004, rough=1.4)
    v.brick(-1.22, 1.22, 0.45, 0.55, -3.68, -3.60, OXIDE, 0.015, **steel)
    v.brick(-hw, hw, 1.0, 1.2, -3.72, -3.68, OXIDE, 0.008, **steel)
    v.brick(-0.26, 0.26, 0.74, 0.85, -3.7, -3.68, (0.50, 0.33, 0.03), 0.003)
    v.text("T 408 HB", 0.0, 0.757, -3.722 + 0.018, 0, 0.1, "paint_black")
    v.rod([(0.84, 0.72, 2.42), (0.94, 0.72, 2.42), (0.94, 0.55, 2.42), (1.03, 0.55, 2.42)], 0.013, look="steel_galv", sides=6)  # its crank
    v.rod([(-0.68, 0.72, 2.36), (0.68, 0.72, 2.36)], 0.02, look="rust_heavy", sides=6)
    v.rod([(0.9, 0.46, -2.75), (-0.9, 0.46, -2.75)], 0.06, look="steel_painted_dark", sides=8)
    v.rod([(0.9, 0.46, -1.65), (-0.9, 0.46, -1.65)], 0.06, look="steel_painted_dark", sides=8)
    for zz in (-3.4, -2.2, -0.6, 0.6, 1.8, 3.0):
        v.brick(-hw + 0.08, hw - 0.08, 1.02, 1.12, zz - 0.035, zz + 0.035, OXIDE, 0.004, **steel)
    v.turn((0.0, 0.93, 2.95), "y", [(-0.12, 0.0), (-0.12, 0.055), (-0.08, 0.055), (-0.07, 0.036), (-0.03, 0.036), (-0.02, 0.06), (0.0, 0.06)], ZINC, 10, detail=True)  # the king pin
    # Deck boards, one gone; the headboard with its posts and airline couplings.
    for k in range(9):
        a = -hw + 0.085 + k * 0.2745
        q = rng.uniform(0.7, 1.0)
        v.brick(a, a + 0.262, 1.12, 1.2, -3.68, -0.6 if k == 6 else 3.6, (q, q * 0.96, q * 0.9), 0.008, look="timber_weathered", rough=1.0, dirt=0)
    v.brick(-hw, hw, 1.2, 1.74, 3.64, 3.67, OXIDE, 0.004, **steel)
    v.rod([(-hw + 0.02, 1.0, 3.655), (-hw + 0.02, 1.76, 3.655), (hw - 0.02, 1.76, 3.655), (hw - 0.02, 1.0, 3.655)], 0.032, look="paint_oxide", sides=8)
    for a in (-0.7, 0.0, 0.7):
        v.slab([(3.44, 1.2), (3.64, 1.2), (3.64, 1.7), (3.60, 1.7)], a - 0.03, a + 0.03, OXIDE, "x", 0.004, **steel)
    for x, c in ((-0.18, (0.44, 0.02, 0.015)), (0.18, (0.02, 0.08, 0.25))):
        v.turn((x, 1.08, 3.67), "z", [(0.0, 0.035), (0.05, 0.035), (0.06, 0.0)], c, 8, (0, 0.2, 1), detail=True)
    # The load: channel nested on bearers, baulks beside it, ratchet straps.
    for zz in (-2.6, -0.2, 2.2):
        v.brick(-1.15, 1.15, 1.2, 1.28, zz - 0.05, zz + 0.05, (1.0, 0.95, 0.85), 0.006, look="timber_weathered", rough=1.0, dirt=0)
    for j in range(4):
        for k in range(6 - j % 2):
            a, y = -1.12 + k * 0.21 + (j % 2) * 0.105, 1.28 + j * 0.104
            z0, z1 = -3.2 + rng.uniform(-0.15, 0.15), 2.9 + rng.uniform(-0.2, 0.2)
            v.slab([(a, y), (a + 0.012, y), (a + 0.012, y + 0.082), (a + 0.178, y + 0.082), (a + 0.178, y), (a + 0.19, y), (a + 0.19, y + 0.096), (a, y + 0.096)], z0, z1, (1, 1, 1), "z", 0.0, look="rust_heavy", rough=1.0, dirt=0)
    for j in range(2):
        for k in range(3 - j):
            a = 0.28 + k * 0.3 + 0.14 * j
            v.brick(a, a + 0.27, 1.28 + 0.27 * j, 1.54 + 0.2 * j, -2.9 + 0.2 * k + 0.5 * j, 3.1 - 0.35 * k - 0.6 * j, (0.95 - 0.15 * j, 0.85 - 0.13 * j, 0.7 - 0.1 * j), 0.014, look="timber_weathered", rough=1.0, dirt=0)
    for zz in (-2.0, 0.55, 2.0):
        pts = [(-1.337, 0.985), (-1.337, 1.215), (-1.15, 1.58), (-1.0, 1.692), (0.24, 1.695), (0.42, 1.752), (1.02, 1.752), (1.17, 1.548), (1.337, 1.215), (1.337, 0.985)]
        for d in (-0.0, ):
            v.skin([(x, y + 0.006, zz + e) for x, y in pts for e in (-0.025, 0.025)], [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(len(pts) - 1)], (0.55, 0.26, 0.02), lambda p: (p[0], p[1] - 0.6, 0.0), rough=1.4, dirt=0.4, smooth=False)
        v.brick(-1.365, -1.335, 1.05, 1.16, zz - 0.028, zz + 0.028, IRON, 0.01, detail=True)
    return v


# --- The cold store's forklift -----------------------------------------------------------------
def fork_truck(at):
    """A three-ton truck of the seventies: a cast counterweight round the tail, the
    seat over the engine, a barred guard over the driver, a gas bottle behind."""
    v = Machine(at, ((0.22, 0.42), (-1.6, 0.32)), sill=0.3, mud=0.8, rust=1.3, seed=80, look="paint_yellow")
    steel = {"look": "steel_painted", "rough": 1.0}
    # The counterweight, one casting: round in plan, tucked in at top and foot.
    plan = [(0.0, -2.30), (0.35, -2.29), (0.62, -2.23), (0.79, -2.10), (0.86, -1.92), (0.87, -1.6), (0.87, -1.18)]
    ring = [(-x, z) for x, z in reversed(plan[1:])] + plan
    lift = ((0.30, 0.90), (0.36, 0.95), (0.55, 0.995), (0.86, 1.0), (1.0, 0.985), (1.09, 0.955), (1.14, 0.90))

    def cast(p, q):
        y, k = q
        x, z = p
        if y < 0.62 and z > -2.0:  # the wheels' arches
            y = max(y, arch_over(z, -1.6, 0.32, 0.40, 0.30))
        return (x * (k if abs(x) > 0.1 else 1.0), y, -1.18 + (z + 1.18) * k)
    more = sorted({*[z for _, z in plan[4:]], *around(-1.6, 0.39, (-1, -0.8, -0.4, 0, 0.4, 0.8, 1))})
    fine = [(0.0, -2.30), (0.35, -2.29), (0.62, -2.23), (0.79, -2.10)] + [(along([(-1.92, 0.86), (-1.6, 0.87)], z), z) for z in more if z > -2.05]
    ring = [(-x, z) for x, z in reversed(fine[1:])] + fine
    v.panel(cast, ring, lift, YELLOW, lambda p: (p[0], (p[1] - 0.75) * 0.4, min(-0.05, p[2] + 1.6)), rough=0.8)
    top = [cast(p, lift[-1]) for p in ring]
    v.skin(top, [tuple(range(len(top)))], YELLOW, (0, 1, 0), rough=0.8)
    v.slab(rounded(-0.46, 0.46, 0.50, 0.94, 0.05, 2), -2.306, -2.28, SOOT, "z", 0.0, rough=1.8)
    for k in range(7):
        v.slab([(-2.30, 0.53 + k * 0.058), (-2.32, 0.52 + k * 0.058), (-2.322, 0.535 + k * 0.058), (-2.30, 0.562 + k * 0.058)], -0.45, 0.45, BLACK, "x", 0.0, rough=0.8)
    v.rod([(0.0, 0.30, -2.24), (0.0, 0.46, -2.27)], 0.03, look="rust_heavy", sides=8)
    # Frame, footwells, engine cover with its seat.
    v.slab([(-1.2, 0.30), (0.02, 0.30), (0.02, 0.56), (-0.42, 0.60), (-0.46, 1.02), (-1.2, 1.12)], -0.80, 0.80, YELLOW, "x", 0.02, **steel)
    v.slab([(-1.86, 1.10), (-0.62, 1.05), (-0.56, 1.09), (-0.58, 1.17), (-1.80, 1.20), (-1.88, 1.17)], -0.50, 0.50, BLACK, "x", 0.03, rough=0.9)
    v.slab([(-1.06, 1.17), (-0.56, 1.17), (-0.50, 1.24), (-0.54, 1.30), (-0.80, 1.285), (-1.05, 1.28)], -0.25, 0.25, SOOT, "x", 0.035, crease=60, rough=1.1)
    v.slab([(-1.02, 1.26), (-0.93, 1.27), (-1.02, 1.62), (-1.08, 1.70), (-1.16, 1.69), (-1.16, 1.4)], -0.24, 0.24, SOOT, "x", 0.035, crease=60, rough=1.1)
    # The gas bottle, strapped on its bracket behind the seat.
    v.turn((0.0, 1.36, -1.62), "x", [(-0.42, 0.0), (-0.41, 0.07), (-0.36, 0.13), (-0.29, 0.155), (0.29, 0.155), (0.36, 0.13), (0.41, 0.07), (0.42, 0.0)], (0.42, 0.10, 0.02), 16, rough=0.7)
    for x in (-0.2, 0.2):
        v.turn((x, 1.36, -1.62), "x", [(-0.02, 0.159), (0.02, 0.159)], IRON, 14, detail=True)
        v.brick(x - 0.03, x + 0.03, 1.17, 1.24, -1.75, -1.49, IRON, 0.006)
    v.rod([(0.42, 1.36, -1.62), (0.50, 1.36, -1.62), (0.52, 1.24, -1.5), (0.50, 1.16, -1.3)], 0.012, look="rubber", sides=5)
    # The cowl over the axle: dash, pump levers, steering.
    v.slab([(0.0, 0.3), (0.40, 0.3), (0.40, 0.9), (0.30, 1.06), (0.12, 1.10), (0.02, 0.98)], -0.52, 0.52, YELLOW, "x", 0.03, crease=50, **steel)
    v.brick(-0.80, 0.80, 0.55, 0.585, -0.42, 0.05, IRON, 0.008, rough=1.6)
    v.rod([(0.0, 1.0, 0.1), (0.0, 1.29, -0.14)], 0.026, look="paint_black", sides=8)
    v.steering((0.0, 1.31, -0.155), 0.18, 0.6)
    for k in range(3):
        x = -0.24 - k * 0.075
        v.rod([(x, 1.05, 0.14), (x, 1.27, 0.03)], 0.008, look="steel_galv", sides=5, detail=True)
        v.turn((x, 1.28, 0.025), "y", [(-0.025, 0.0), (-0.012, 0.02), (0.012, 0.02), (0.025, 0.0)], BLACK, 8, detail=True)
    for s in (-1, 1):
        v.wheel(s * 0.80, 0.22, 0.42, 0.30, (0.32, 0.32, 0.30), ratio=0.52, dish=0.1, nuts=8, n=20, grooves=0, lugs=0.022, hub=0.5, plain=s < 0)
        v.wheel(s * 0.79, -1.6, 0.32, 0.22, (0.32, 0.32, 0.30), ratio=0.52, dish=0.15, nuts=6, n=20, grooves=0, lugs=0.016, hub=0.5, plain=s < 0)
        housing(v, -1.6, 0.32, 0.39, s * 0.52, s * 0.85, 0.3)
        # The drive wheels' mudguards, rolled at their edge.
        ts = [PI * (-0.02 + 0.98 * k / 10) for k in range(11)]
        arc = [(0.22 + 0.50 * math.cos(t), 0.42 + 0.49 * math.sin(t)) for t in ts]
        v.panel(lambda i, x, s=s: (s * x, arc[i][1] - (0.035 if x > 0.97 else 0.0), arc[i][0]), range(11), (0.56, 0.75, 0.93, 0.965, 0.98), YELLOW, lambda p: (0.4 * s * (abs(p[0]) > 0.96), p[1] - 0.42, p[2] - 0.22), **steel)
        v.panel(lambda i, x, s=s: (s * x, arc[i][1] - 0.015, arc[i][0]), range(11), (0.56, 0.965), MUD, lambda p: (0.0, 0.42 - p[1], 0.22 - p[2]), rough=1.7)
        # Guard: two bent legs a side, tied; its lamps.
        v.rod([(s * 0.62, 0.92, 0.34), (s * 0.62, 1.5, 0.22), (s * 0.60, 1.98, 0.06), (s * 0.59, 2.06, -0.04), (s * 0.59, 2.08, -1.12), (s * 0.60, 2.02, -1.24), (s * 0.62, 1.10, -1.52)], 0.036, look="paint_black", sides=8)
        v.rod([(s * 0.585, 0.95, 0.36), (s * 0.62, 0.95, 0.36)], 0.05, look="paint_black", sides=8, detail=True)
        v.brick(s * 0.60, s * 0.66, 1.66, 1.70, 0.12, 0.26, BLACK, 0.006, detail=True)
        v.lamp((s * 0.65, 1.74, 0.30), 0.07, BLACK, 0.10)
        v.turn((s * 0.62, 1.01, -2.115), "z", [(0.0, 0.05, BLACK), (-0.025, 0.048), (-0.035, 0.0)], RED if s > 0 else AMBER, 10, (s * 0.35, 0, -1), rough=0.25, detail=True)
        v.text("CS 3", s * 0.8735, 0.72, -1.40, s, 0.18, "paint_black")
        for k in range(4):  # hazard stripes on the casting's foot
            z = -1.98 - 0.0 * k
            t = 0.30 + 0.155 * k
            v.skin([cast((s * x, zz), (y, 1.004)) for x, zz, y in ((t, -2.30 + 0.09 * max(0, t - 0.3), 0.37), (t + 0.075, -2.295 + 0.11 * max(0, t - 0.3), 0.37), (t + 0.02, -2.295 + 0.10 * max(0, t - 0.3), 0.47), (t - 0.055, -2.303 + 0.06 * max(0, t - 0.3), 0.47))], [(0, 1, 2, 3)], BLACK, (0, 0, -1), rough=0.9, detail=True)
    for k in range(9):
        z = -1.05 + k * 0.125
        v.brick(-0.58, 0.58, 2.065, 2.09, z - 0.014, z + 0.014, BLACK, 0.005)
    for z in (0.0, -1.2):
        v.rod([(-0.59, 2.05, z), (0.59, 2.05, z)], 0.032, look="paint_black", sides=8)
    v.turn((-0.42, 2.10, -1.12), "y", [(0.0, 0.055, BLACK), (0.02, 0.055, BLACK), (0.022, 0.048), (0.08, 0.042), (0.10, 0.0)], AMBER, 12, rough=0.25, dirt=0.2)
    # The mast: two channels in two, its rams, chains and hoses; tilt rams.
    for s in (-1, 1):
        x0, x1, x2 = s * 0.54, s * 0.40, s * 0.30
        for a, b, y0, y1, z0, z1 in ((x0, x1, 0.10, 2.10, 0.42, 0.56), (x1 - s * 0.005, x2, 0.14, 2.14, 0.50, 0.63)):
            w = 0.022 * s
            v.slab([(a, z0), (a, z1), (b, z1), (b, z1 - 0.022), (a - w, z1 - 0.022), (a - w, z0 + 0.022), (b, z0 + 0.022), (b, z0)], y0, y1, IRON, "y", 0.0, **steel)
        v.rod([(s * 0.21, 0.18, 0.49), (s * 0.21, 1.22, 0.49)], 0.042, look="steel_painted_dark", sides=10)
        v.rod([(s * 0.21, 1.20, 0.49), (s * 0.21, 1.25, 0.49)], 0.05, look="steel_painted_dark", sides=10)
        v.rod([(s * 0.21, 1.25, 0.49), (s * 0.21, 2.04, 0.49)], 0.026, look="steel_galv", sides=8)
        v.brick(s * 0.115, s * 0.145, 0.62, 2.02, 0.555, 0.575, (0.06, 0.05, 0.04), 0.003, rough=0.9)  # lift chain
        v.turn((s * 0.13, 2.05, 0.545), "x", [(-0.025, 0.06), (-0.012, 0.045), (0.012, 0.045), (0.025, 0.06)], IRON, 12)
        v.rod([(s * 0.56, 0.52, 0.14), (s * 0.56, 0.66, 0.42)], 0.03, look="steel_painted_dark", sides=8)
        # A fork: a forged L, tapered to its tip, hooked over the carriage.
        v.slab([(0.69, 0.12), (1.0, 0.12), (1.96, 0.13), (1.96, 0.142), (1.0, 0.172), (0.76, 0.175), (0.735, 0.20), (0.732, 0.74), (0.69, 0.76)], s * 0.28, s * 0.42, IRON, "x", 0.008, rough=0.7)
        v.brick(s * 0.31, s * 0.39, 0.72, 0.80, 0.62, 0.72, IRON, 0.01, detail=True)
    for y in (0.16, 1.94):
        v.brick(-0.52, 0.52, y, y + 0.1, 0.42, 0.47, IRON, 0.01, **steel)
    v.rod([(0.06, 2.06, 0.53), (0.07, 1.4, 0.58), (0.05, 0.75, 0.62)], 0.013, look="rubber", sides=5)
    v.rod([(-0.06, 2.06, 0.53), (-0.05, 1.4, 0.58), (-0.05, 0.75, 0.62)], 0.013, look="rubber", sides=5)
    for y in (0.32, 0.64):
        v.brick(-0.62, 0.62, y, y + 0.1, 0.635, 0.69, IRON, 0.012, **steel)
    for a in range(6):
        x = -0.58 + a * 0.232
        v.brick(x - 0.016, x + 0.016, 0.72, 1.28, 0.645, 0.67, IRON, 0.005, **steel)
    v.brick(-0.60, 0.60, 1.26, 1.30, 0.64, 0.675, IRON, 0.008, **steel)
    return v


# --- The reach stacker on the freight quay --------------------------------------------------------
def reach_truck(at):
    """A forty-ton container handler: a rounded counterweight over its steer
    wheels, a glass cab beside the boom, the boom in two lengths on its rams."""
    v = Machine(at, ((-1.55, 0.65), (2.55, 0.8)), sill=0.6, mud=1.1, rust=1.5, seed=100, look="paint_red")
    red, steel = (0.250, 0.019, 0.013), {"look": "steel_painted", "rough": 1.0}
    v.slab([(-1.2, 0.62), (3.25, 0.62), (3.32, 0.75), (3.2, 1.2), (0.7, 1.26), (-1.2, 1.32)], -0.70, 0.70, red, "x", 0.03, **steel)
    # Counterweight and engine bay in one: round in plan, its shoulders rolled.
    plan = [(0.0, -2.60), (0.45, -2.585), (0.78, -2.52), (0.97, -2.38), (1.05, -2.2)] + [(1.06, z) for z in sorted((*around(-1.55, 0.72, (-0.85, -0.6, -0.25, 0.1, 0.5, 0.8, 1.0)), -0.72))]
    ring = [(-x, z) for x, z in reversed(plan[1:])] + plan

    def cast(p, q):
        y, k = q
        return (p[0] * (k if abs(p[0]) > 0.1 else 1.0), max(y, arch_over(p[1], -1.55, 0.65, 0.76, 0.62)) if y < 1.0 else y, -0.72 + (p[1] + 0.72) * k)
    lift = ((0.64, 0.92), (0.75, 0.97), (1.0, 1.0), (1.45, 1.0), (1.80, 0.985), (1.94, 0.955), (2.0, 0.90))
    v.panel(cast, ring, lift, red, lambda p: (p[0], (p[1] - 1.2) * 0.4, min(-0.05, p[2] + 1.5)), rough=0.7)
    lid = [cast(p, lift[-1]) for p in ring]
    v.skin(lid, [tuple(range(len(lid)))], IRON, (0, 1, 0), rough=1.4)
    v.skin([cast(p, (lift[3][0], 1.0)) for p in (ring[0], ring[-1])] + [(1.06, 0.7, -0.72), (-1.06, 0.7, -0.72)], [(0, 1, 2, 3)], blend(red, SOOT, 0.6), (0, 0, 1))
    # The radiator's grille in the tail, lamps either side, a tow pin, its number.
    v.slab(rounded(-0.52, 0.52, 1.02, 1.74, 0.07, 2), -2.612, -2.58, SOOT, "z", 0.0, rough=1.8)
    v.rod([(x, y, -2.612) for x, y in (lambda r: r + r[:1])(rounded(-0.52, 0.52, 1.02, 1.74, 0.07, 2))], 0.02, look="paint_black", sides=5)
    for k in range(9):
        y = 1.07 + k * 0.071
        v.slab([(-2.605, y), (-2.635, y - 0.012), (-2.638, y + 0.008), (-2.605, y + 0.035)], -0.50, 0.50, BLACK, "x", 0.0, rough=0.8)
    v.slab([(-2.62, 0.72), (-2.70, 0.74), (-2.70, 0.78), (-2.62, 0.80)], -0.12, 0.12, IRON, "x", 0.01, dirt=1.2)
    v.rod([(0.0, 0.68, -2.665), (0.0, 0.92, -2.665)], 0.025, look="rust_heavy", sides=8)
    for s in (-1, 1):
        for y, c in ((1.62, AMBER), (1.50, RED), (1.38, LENS)):
            v.turn((s * 0.74, y, -2.53), "z", [(0.03, 0.058, BLACK), (-0.01, 0.056, BLACK), (-0.01, 0.047), (-0.026, 0.036), (-0.032, 0.0)], c, 12, (s * 0.3, 0, -1), rough=0.25, dirt=0.3)
        for k in range(6):  # louvres in the engine's side doors
            y = 1.46 + k * 0.055
            v.slab([(-2.0, y), (-1.35, y), (-1.35, y + 0.012), (-2.0, y + 0.012)], s * 1.045, s * 1.066, SOOT, "x", 0.0, rough=1.2, detail=True)
        v.seam([(s * 1.061, y, z) for y, z in ((1.42, -2.12), (1.42, -0.86), (1.82, -0.86), (1.82, -2.12), (1.42, -2.12))], 0.007)
        v.brick(s * 1.055, s * 1.08, 1.60, 1.64, -1.06, -0.94, BLACK, 0.006, detail=True)
        # A round white number board on each flank.
        v.turn((s * 1.063, 1.62, -1.17 + 0.0), "x", [(0.0, 0.135), (s * 0.004, 0.0)], (0.48, 0.48, 0.45), 18, (s, 0, 0), rough=0.7)
        f = -s
        v.skin([(s * 1.069, 1.62 + b, -1.17 + f * a) for a, b in ((-0.06, 0.085), (0.065, 0.085), (0.065, 0.055), (0.0, -0.085), (-0.035, -0.085), (0.025, 0.055), (-0.06, 0.055))], [(0, 1, 2, 5, 6), (2, 3, 4, 5)], BLACK, (s, 0, 0), dirt=0.2)
        # Steer wheels behind, driven pairs in front under their mudguards.
        v.wheel(s * 1.02, -1.55, 0.62, 0.36, YELLOW, y=0.652, ratio=0.55, dish=0.15, nuts=10, n=20, grooves=0, lugs=0.035, hub=0.5)
        v.rod([(s * 0.80, 0.652, -1.55), (s * 0.86, 0.652, -1.55)], 0.33, look="paint_black", sides=16)  # its drum, on the axle
        v.wheel(s * 1.24, 2.55, 0.80, 0.36, YELLOW, ratio=0.55, dish=-0.3, nuts=10, n=20, grooves=2, hub=0.5, ground=None)
        v.wheel(s * 0.84, 2.55, 0.80, 0.32, YELLOW, ratio=0.55, dish=-0.3, n=18, grooves=0, ground=None, plain=True)
        housing(v, -1.55, 0.652, 0.75, s * 0.66, s * 1.04, 0.62)
        ts = [PI * (0.06 + 0.84 * k / 8) for k in range(9)]
        guard = [(2.55 + 0.92 * math.cos(t), 0.80 + 0.90 * math.sin(t)) for t in ts]
        v.slab(guard + [(z, y + 0.02) for z, y in reversed(guard)], s * 0.68, s * 1.42, red, "x", 0.0, crease=60, **steel)
        # Handrail along the engine deck.
        v.rod([(s * 0.93, 1.94, -2.05), (s * 0.95, 2.46, -2.05), (s * 0.95, 2.52, -1.98), (s * 0.95, 2.52, -1.02), (s * 0.95, 2.46, -0.95), (s * 0.93, 1.94, -0.95)], 0.02, look="paint_yellow", sides=6)
        v.rod([(s * 0.945, 2.22, -2.05), (s * 0.945, 2.22, -0.95)], 0.015, look="paint_yellow", sides=5)
    v.rod([(-0.82, 0.652, -1.55), (0.82, 0.652, -1.55)], 0.11, look="paint_black", sides=10)
    v.rod([(-0.62, 1.95, -1.75), (-0.62, 2.62, -1.75), (-0.62, 2.74, -1.84)], 0.055, look="rust_heavy", sides=10)
    v.turn((0.72, 2.0, -1.72), "y", [(0.0, 0.17), (0.28, 0.17), (0.30, 0.10), (0.36, 0.10), (0.37, 0.19), (0.43, 0.17), (0.45, 0.0)], BLACK, 14, rough=0.8)
    # The cab, stood off to one side: four glazed faces, a rounded roof.
    x0, x1, z0, z1, y0, yw, y1 = -1.16, -0.20, -0.72, 0.62, 1.26, 1.72, 2.74
    lean = lambda y: 0.16 * max(0.0, y - yw)  # noqa: E731
    v.slab([(z0, y0), (z1 - 0.02, y0), (z1, y0 + 0.05), (z1, yw - 0.02), (z0, yw - 0.02)], x0, x1, red, "x", 0.025, **steel)
    vs = (yw - 0.05, yw + 0.05, 2.2, 2.62, y1)
    for x, s in ((x0, -1), (x1, 1)):
        v.panel(lambda z, y, x=x: (x, y, z - lean(y) * (z - z0) / (z1 - z0)), (z0, z0 + 0.07, -0.08, z1 - 0.07, z1), vs, BLACK, (s, 0, 0), holes=[(z0 + 0.07, z1 - 0.07, vs[1], vs[3])], lining=IRON, rough=0.6)
    v.panel(lambda x, y: (x, y, z1 - lean(y)), (x0, x0 + 0.07, -0.68, x1 - 0.07, x1), vs, BLACK, (0, 0.1, 1), holes=[(x0 + 0.07, x1 - 0.07, vs[1], vs[3])], lining=IRON, rough=0.6)
    v.panel(lambda x, y: (x, y, z0), (x0, x0 + 0.07, -0.68, x1 - 0.07, x1), vs, BLACK, (0, 0, -1), holes=[(x0 + 0.07, x1 - 0.07, vs[1], vs[3])], lining=IRON, rough=0.6)
    v.slab([(z0 - 0.08, 2.72), (0.56, 2.72), (0.60, 2.76), (0.52, 2.83), (-0.2, 2.86), (z0 - 0.02, 2.83), (z0 - 0.08, 2.78)], x0 - 0.05, x1 + 0.05, red, "x", 0.03, crease=50, rough=0.7)
    v.turn((-0.68, 2.86, -0.3), "y", [(0.0, 0.07, BLACK), (0.025, 0.07, BLACK), (0.027, 0.058), (0.10, 0.052), (0.125, 0.0)], AMBER, 12, rough=0.25, dirt=0.2)
    v.slab([(-0.42, yw), (0.02, yw), (0.06, yw + 0.1), (-0.28, yw + 0.13), (-0.38, 2.45), (-0.48, 2.45)], -0.90, -0.46, CLOTH, "x", 0.03, rough=1.5)
    v.steering((-0.68, 2.05, 0.30), 0.18, 0.8)
    v.rod([(-0.75, 1.8, z1 + 0.0), (-0.62, 2.35, z1 - lean(2.35) + 0.02)], 0.008, look="paint_black", sides=4)
    for z in (-0.5, 0.0):  # the way up to it
        v.brick(x0 - 0.10, x0 + 0.02, 0.86 + 0.0 * z, 0.89, z - 0.16, z + 0.16, IRON, 0.006)
    v.rod([(x0 - 0.02, 1.3, -0.78), (x0 - 0.10, 1.35, -0.78), (x0 - 0.10, 2.5, -0.78), (x0 - 0.02, 2.55, -0.78)], 0.016, look="paint_yellow", sides=6)
    # The boom on its posts; collar and wear pads where the inner length runs out.
    a, m, b, cx = (-1.95, 2.53), (2.2, 3.89), (5.6, 5.0), 0.35
    d = (math.cos(math.atan2(m[1] - a[1], m[0] - a[0])), math.sin(math.atan2(m[1] - a[1], m[0] - a[0])))
    e = lambda p, u, w: (p[0] + d[0] * u - d[1] * w, p[1] + d[1] * u + d[0] * w)  # noqa: E731
    v.slab([e(a, 0.0, -0.18), e(a, 0.25, -0.33), e(m, 0, -0.33), e(m, 0, 0.33), e(a, 0.12, 0.33), e(a, 0.0, 0.2)], cx - 0.26, cx + 0.26, red, "x", 0.03, **steel)
    v.slab([e(m, -0.28, -0.37), e(m, 0.02, -0.37), e(m, 0.02, 0.37), e(m, -0.28, 0.37)], cx - 0.30, cx + 0.30, red, "x", 0.015, **steel)
    v.slab([e(m, -0.5, -0.25), e(b, 0, -0.25), e(b, 0, 0.25), e(m, -0.5, 0.25)], cx - 0.2, cx + 0.2, YELLOW, "x", 0.02, **steel)
    for s in (-1, 1):
        v.slab([(-2.2, 1.95), (-1.5, 1.95), e(a, 0.42, -0.05), e(a, 0.36, 0.14), e(a, 0.02, 0.14), e(a, -0.06, 0.0)], cx + s * 0.29, cx + s * 0.34, red, "x", 0.008, **steel)
        pin = e(a, 0.2, 0.02)
        v.rod([(cx + s * 0.27, pin[1], pin[0]), (cx + s * 0.40, pin[1], pin[0])], 0.085, look="steel_galv", sides=12)
        x = cx + s * 0.36
        lo, mid, hi = (1.35, 1.22), (2.02, 2.22), (2.62, 3.68)
        lo, hi = (lo[0], lo[1]), (2.55, 3.66)
        k = 0.55
        mid = (lo[0] + (hi[0] - lo[0]) * k, lo[1] + (hi[1] - lo[1]) * k)
        v.rod([(x, lo[1], lo[0]), (x, mid[1], mid[0])], 0.10, look="paint_black", sides=12)
        v.rod([(x, mid[1], mid[0]), (x, mid[1] + 0.07, mid[0] + 0.035)], 0.115, look="paint_black", sides=12)
        v.rod([(x, mid[1], mid[0]), (x, hi[1], hi[0])], 0.055, look="steel_galv", sides=10)
        v.rod([(x - s * 0.12, hi[1], hi[0]), (x + s * 0.06, hi[1], hi[0])], 0.075, look="steel_galv", sides=10)
        v.slab([(1.12, 1.2), (1.58, 1.2), (1.45, 1.38), (1.25, 1.38)], x + s * 0.09, x + s * 0.12, red, "x", 0.006, **steel)
    for w in (0.06, 0.11, 0.16):  # hoses clipped along the boom's cheek
        p, q = e(a, 0.6, w), e(m, -0.35, w)
        v.rod([(cx - 0.275, p[1], p[0]), (cx - 0.275, q[1], q[0])], 0.016, look="rubber", sides=5)
    return v


# --- A builder's skip ---------------------------------------------------------------------------------
def skip_body(at, l, w, h):
    """An eight-yard skip about its middle, `l` along x by `w` along z: folded
    plate, ribbed ends and sides, a boxed rim beaten out of true, its lugs."""
    v = Machine(at, (), sill=0.1, mud=0.7, rust=1.6, seed=120, look="paint_yellow")
    steel = {"look": "steel_painted", "rough": 1.0}
    foot, side = 0.30, 0.05  # how far the ends and the sides draw in at the floor
    dent = [(-0.9, 0.7, 1, 0.05), (0.35, 0.45, 1, 0.035), (1.0, 0.55, -1, 0.05)]

    def scraped(p):
        t = max(0.0, (p[1] - h + 0.28) / 0.28)
        return blend(YELLOW, RUST, min(0.75, 0.75 * t * (0.4 + 0.6 * abs(math.sin(p[0] * 7 + p[2] * 9)))))
    us, vs = [-1 + k / 5 for k in range(11)], (0.0, 0.3, 0.62, 0.85, 1.0)
    for thick, inner in ((0.0, False), (0.035, True)):
        for s in (-1, 1):
            def long(u, t, s=s, k=thick):
                x = u * (l / 2 - foot * (1 - t))
                push = sum(d * max(0.0, 1 - math.hypot(x - a, (0.14 + (h - 0.14) * t) - b) / 0.35) for a, b, q, d in dent if q == s)
                return (x, 0.14 + (h - 0.14) * t, s * (w / 2 - side * (1 - t) - k - push))

            def end(u, t, s=s, k=thick):
                return (s * (l / 2 - foot * (1 - t) - k), 0.14 + (h - 0.14) * t, u * (w / 2 - side * (1 - t)))
            out = -s if inner else s
            c = (lambda p: blend(scraped(p), RUST, 0.35)) if inner else scraped
            v.panel(long, us, vs, c, (0, 0, out), **steel)
            v.panel(end, us[::2], vs, c, (out, 0, 0), **steel)
    v.brick(-l / 2 + foot, l / 2 - foot, 0.10, 0.16, -w / 2 + side, w / 2 - side, IRON, 0.01, dirt=1.2)
    for s in (-1, 1):
        v.brick(s * (l / 2 - 0.52), s * (l / 2 - 0.40), 0.0, 0.12, -w / 2 + 0.2, w / 2 - 0.2, IRON, 0.012, dirt=1.4)  # skids
        # The rim: a folded box, sagging between its corners.
        sag = [(-l / 2 - 0.02, 0.0), (-0.8, -0.012), (-0.2, 0.006), (0.5, -0.016), (l / 2 + 0.02, 0.0)]
        for (xa, ya), (xb, yb) in zip(sag, sag[1:]):
            v.at.hull([(x, h + y + d, s * (w / 2 - 0.02) + e) for x, y in ((xa, ya), (xb, yb)) for d, e in ((-0.055, -0.035), (-0.055, 0.035), (0.03, 0.035), (0.03, -0.035), (0.042, 0.02), (0.042, -0.02))], v.look)
        v.at.hull([(s * (l / 2 - 0.0) + e, h + d, z) for z in (-w / 2, w / 2) for d, e in ((-0.055, -0.035), (-0.055, 0.035), (0.03, 0.035), (0.03, -0.035), (0.042, 0.02), (0.042, -0.02))], v.look)
        # Pressed ribs down the sides (the middle left flat for the name) and the ends.
        for x in (-1.12, -0.88, 0.88, 1.12):
            v.at.hull([(x * (1 - 0.18 * (1 - t)) + a, 0.17 + (h - 0.24) * t, s * (w / 2 - side * (1 - t) * 0.95 + o)) for t in (0.0, 1.0) for a, o in ((-0.05, -0.01), (0.05, -0.01), (0.03, 0.04), (-0.03, 0.04))], v.look)
        for z in (-0.55, 0.0, 0.55):
            v.at.hull([(s * (l / 2 - foot * (1 - t) * 0.97 + o), 0.17 + (h - 0.24) * t, z + a) for t in (0.0, 1.0) for a, o in ((-0.045, -0.01), (0.045, -0.01), (0.03, 0.045), (-0.03, 0.045))], v.look)
        # The lugs the chains hook on: a pin through a doubled plate.
        for z in (-0.3, 0.3):
            q = lambda t: s * (l / 2 - foot * (1 - t))  # noqa: E731, B023
            v.at.hull([(q(t) + s * o, 0.14 + (h - 0.14) * t, z + a) for t in (0.52, 0.82) for a in (-0.11, 0.11) for o in (0.0, 0.016)], v.look)
            v.rod([(q(0.67) - s * 0.01, 0.885, z), (q(0.67) + s * 0.11, 0.885, z)], 0.036, look="rust_heavy", sides=10)
            v.rod([(q(0.67) + s * 0.10, 0.885, z), (q(0.67) + s * 0.125, 0.885, z)], 0.058, look="rust_heavy", sides=10)
    return v


# --- The dock crane's running gear ---------------------------------------------------------------------
def bogie(x, z, out, paint, drive=True):
    """A two-wheel bogie on its rail at (x, z), z along the rail: cheek plates,
    flanged wheels, sweeps, buffers, and on the `out` side its motor."""
    from .containers import Local
    v = Machine(Local(x, 0.0, z, 0.0), (), sill=0.2, mud=0.5, rust=2.2, seed=round(x * 7 + z * 3))
    steel = {"look": "steel_painted", "rough": 1.0}
    cheek = [(-0.86, 0.36), (-0.78, 0.22), (-0.72, 0.22), (-0.66, 0.36), (-0.38, 0.36), (-0.26, 0.28), (0.26, 0.28), (0.38, 0.36), (0.66, 0.36), (0.72, 0.22), (0.78, 0.22), (0.86, 0.36), (0.86, 0.56), (0.42, 0.80), (-0.42, 0.80), (-0.86, 0.56)]
    for s in (-1, 1):
        v.slab(cheek, s * 0.155, s * 0.185, paint, "x", 0.004, **steel)
        for dz in (-0.52, 0.52):  # axle boxes, four bolts and a grease cap
            v.brick(s * 0.185, s * 0.225, 0.17, 0.40, dz - 0.12, dz + 0.12, IRON, 0.012, dirt=1.0)
            v.turn((s * 0.225, 0.285, dz), "x", [(0.0, 0.075), (s * 0.03, 0.07), (s * 0.04, 0.0)], RUST, 6, (s, 0, 0), rough=1.3)
        for dz in (-0.1, 0.1):
            v.slab([(dz - 0.012, 0.30), (dz + 0.012, 0.30), (dz + 0.012, 0.78), (dz - 0.012, 0.78)], s * 0.185, s * 0.23, paint, "x", 0.0, detail=True, **steel)
        v.turn((0.0, 0.47, s * 0.86), "z", [(0.0, 0.055, IRON), (s * 0.05, 0.055, IRON), (s * 0.05, 0.085), (s * 0.115, 0.075), (s * 0.115, 0.0)], (0.019, 0.019, 0.020), 8)
        v.slab([(s * 0.80, 0.05), (s * 0.84, 0.04), (s * 0.88, 0.30), (s * 0.84, 0.36)], -0.06, 0.06, IRON, "x", 0.004, dirt=1.4)  # rail sweep
    for dz in (-0.52, 0.52):
        bright, dull = (0.20, 0.19, 0.18), blend(IRON, RUST, 0.5)
        v.turn((0.0, 0.285, dz), "x", [(-0.12, 0.10, dull), (-0.115, 0.305, dull), (-0.075, 0.305, bright), (-0.065, 0.262, bright), (0.065, 0.262, bright), (0.075, 0.305, bright), (0.115, 0.305, dull), (0.12, 0.10, dull)], dull, 14, rough=0.8)
    # The cap over the cheeks, and the leg's bolted foot.
    v.slab([(-0.44, 0.78), (0.44, 0.78), (0.40, 0.83), (-0.40, 0.83)], -0.235, 0.235, paint, "x", 0.008, **steel)
    v.brick(-0.29, 0.29, 0.83, 0.862, -0.34, 0.34, paint, 0.01, **steel)
    for s in (-1, 1):
        for k in (0, 3):
            v.rod([(s * 0.262, 0.855, -0.27 + k * 0.18), (s * 0.262, 0.895, -0.27 + k * 0.18)], 0.02, look="rust_heavy", sides=4, detail=True)
    if drive:  # a finned motor on its gearbox, chained to the wheel
        blue = (0.03, 0.055, 0.075)
        v.brick(out * 0.24, out * 0.46, 0.40, 0.70, -0.32, -0.10, blue, 0.03, **steel)
        v.turn((out * 0.36, 0.56, 0.0), "z", [(-0.12, 0.10), (-0.10, 0.125), (0.24, 0.125), (0.25, 0.115), (0.31, 0.115), (0.33, 0.0)], blue, 10, rough=0.9)
        for k in range(4):
            t = PI * k / 3
            c, s = math.cos(t), math.sin(t)
            v.at.hull([(out * 0.36 + r * c - e * s, 0.56 + r * s + e * c, dz) for r in (0.12, 0.15) for e in (-0.006, 0.006) for dz in (-0.06, 0.21)], "steel_painted_dark", True)
        v.brick(out * 0.30, out * 0.42, 0.68, 0.76, 0.0, 0.14, IRON, 0.01, detail=True)
        v.rod([(out * 0.36, 0.74, 0.14), (out * 0.34, 0.80, 0.26), (out * 0.25, 0.95, 0.22)], 0.014, look="rubber", sides=5, detail=True)
        v.brick(out * 0.185, out * 0.26, 0.20, 0.62, -0.62, -0.18, YELLOW, 0.02, **steel)  # chain guard
    return v


def cable_reel(at):
    """The drum the crane pays its supply cable out from, on the leg's outer
    face: z out from the leg, its lowest edge over a player's head."""
    v = Machine(at, (), sill=-2.0, mud=0.3, rust=1.6, seed=140)
    red = (0.200, 0.026, 0.016)
    for z in (0.12, 0.30):
        v.turn((0.0, 0.0, z), "z", [(-0.012, 0.50), (-0.012, 0.56), (0.012, 0.56), (0.012, 0.50)], red, 16, rough=0.9)
        for k in range(6):
            t = PI * k / 6
            v.rod([(0.51 * math.cos(t), 0.51 * math.sin(t), z), (-0.51 * math.cos(t), -0.51 * math.sin(t), z)], 0.016, look="paint_oxide", sides=5)
    v.turn((0.0, 0.0, 0.21), "z", [(-0.09, 0.0), (-0.09, 0.34), (-0.045, 0.375), (0.0, 0.34), (0.045, 0.375), (0.09, 0.34), (0.09, 0.0)], SOOT, 18, rough=1.6)
    v.turn((0.0, 0.0, 0.30), "z", [(0.0, 0.11), (0.05, 0.10), (0.06, 0.0)], IRON, 12)
    v.brick(-0.10, 0.10, -0.12, 0.12, -0.02, 0.12, IRON, 0.015)
    v.rod([(0.355, 0.0, 0.21), (0.36, -0.7, 0.2), (0.33, -1.6, 0.12), (0.25, -2.3, 0.05)], 0.02, look="rubber", sides=6)
    return v


def crab(at, reach):
    """The crab on the girders' rails: end carriages, a grooved rope drum
    between its gearbox and motor, a rail round the lot. `reach`: half the
    girders' spacing."""
    v = Machine(at, (), sill=-4.0, mud=0.2, rust=1.4, seed=150)
    for s in (-1, 1):
        v.brick(-1.15, 1.15, 0.05, 0.30, s * reach - 0.12, s * reach + 0.12, IRON, 0.02)
        for x in (-0.85, 0.85):
            v.turn((x, 0.12, s * reach), "z", [(-0.07, 0.0), (-0.07, 0.16), (0.07, 0.16), (0.07, 0.0)], RUST, 10)
        v.brick(s * 0.95 - 0.09, s * 0.95 + 0.09, 0.10, 0.30, -reach, reach, IRON, 0.02)
        for y in (0.85, 1.3):
            v.rod([(-1.15, y, s * reach), (1.15, y, s * reach)], 0.02, look="steel_galv", sides=5)
        for x in (-1.15, 0.0, 1.15):
            v.rod([(x, 0.3, s * reach), (x, 1.3, s * reach)], 0.02, look="steel_galv", sides=5)
    grooves = [q for k in range(3) for q in ((-0.60 + k * 0.42, 0.30, IRON), (-0.39 + k * 0.42, 0.34, RUST))]
    v.turn((0.0, 0.62, 0.0), "x", [(-0.68, 0.0), (-0.68, 0.42), (-0.64, 0.42), *grooves, (0.66, 0.42), (0.70, 0.42), (0.70, 0.0)], IRON, 10, dirt=1.0)
    v.slab([(-0.42, 0.30), (0.42, 0.30), (0.42, 0.75), (0.25, 1.05), (-0.25, 1.05), (-0.42, 0.75)], 0.72, 1.02, (0.10, 0.11, 0.115), "x", 0.03)
    v.brick(-0.80, -0.70, 0.30, 0.85, -0.3, 0.3, IRON, 0.02)
    v.turn((0.55, 0.62, 0.62), "x", [(-0.35, 0.0), (-0.34, 0.12), (-0.28, 0.16), (0.2, 0.16), (0.2, 0.0)], (0.03, 0.055, 0.075), 12)
    return v
