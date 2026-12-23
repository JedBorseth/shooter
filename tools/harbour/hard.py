"""The hard round the dock: the dock's crane, the ways up to the trawler, the
loading terrace, and what is waiting to be moved, set back against the walls.

The dock splits the middle into open ways round it: four metres under the
harbour office, seven beside the net loft, five past flag B. The trawler and
the terrace close the long views across it.
"""

from __future__ import annotations

import math
import random

from . import ground
import harbour_boats as boats

from .containers import HEIGHT, Local, container
from .machines import CRANE, bogie, cable_reel, crab
from .plan import COLLIDERS, DOCK, PARTS, PI, SIGHT, STREET, TRAWLER, blocker, clip, deco, oriented, place, shaded, solid, text, tube
from .terrain import _dirt, _noise, bays

CRANE_X = (-8.8, 8.3)  # its rails, either side of the dock
CRANE_Z = (-5.4, 1.7)  # its legs
RAILS = {-8.8: ((-9.6, -3.4), (0.7, 9.6)), 8.3: ((-10.5, -4.72), (-1.08, 3.3))}  # the way up to the trawler buried the west one, the ramp cut the east
GIRDER_Z = (-3.2, -0.8)
GIRDER_Y = 11.4


def beam(a, b, w, h, look, detail=False):
    """A box-section beam from a to b, `w` wide (level) and `h` deep."""
    d = [q - p for p, q in zip(a, b)]
    n = math.hypot(*d)
    d = [c / n for c in d]
    side = (d[2], 0.0, -d[0]) if abs(d[1]) < 0.98 else (1.0, 0.0, 0.0)
    m = math.hypot(*side)
    side = [c / m for c in side]
    up = (d[1] * side[2] - d[2] * side[1], d[2] * side[0] - d[0] * side[2], d[0] * side[1] - d[1] * side[0])
    pts = [tuple(e[i] + side[i] * s * w / 2 + up[i] * t * h / 2 for i in range(3)) for e in (a, b) for s in (-1, 1) for t in (-1, 1)]
    PARTS.append({"kind": "hull", "look": look, "points": pts, **({"detail": True} if detail else {})})


def crane():
    look = "paint_crane"
    for sx, x in zip((-1, 1), CRANE_X):
        # Rails let into the hard, with their check rail and the tar round them.
        for r0, r1 in RAILS[x]:
            deco(x - 0.2, x + 0.2, STREET, 0.006, r0, r1, "asphalt_worn", faces="top")
            deco(x - 0.035, x + 0.035, STREET, 0.022, r0, r1, "rust_heavy")
            deco(x - sx * 0.13 - 0.02, x - sx * 0.13 + 0.02, STREET, 0.016, r0, r1, "rust_heavy")
        for z in (RAILS[x][-1][1],):  # buffer stops
            solid(x - 0.28, x + 0.28, STREET, 0.7, z - 0.15, z + 0.15, "steel_painted_dark", "metal")
            deco(x - 0.32, x + 0.32, 0.42, 0.66, z - 0.22, z + 0.22, "timber_tarred")
        for z, gz in zip(CRANE_Z, GIRDER_Z):
            # A two-wheel bogie, its motor and guard, and the leg.
            clip(x - 0.24, x + 0.24, 0.24, 0.86, z - 0.85, z + 0.85, "metal", sight=True)
            bogie(x, z, sx, CRANE)
            oriented(x, z, 0.3, 0.9, 0.0, STREET, 0.9, surface="metal")
            top = (x, GIRDER_Y - 0.5, gz)
            beam((x, 0.86, z), top, 0.46, 0.5, look)
            COLLIDERS.append(("convex", "metal", [(x + dx, y, zz + dz) for y, zz in ((0.86, z), (GIRDER_Y - 0.5, gz))
                                                  for dx in (-0.23, 0.23) for dz in (-0.26, 0.26)]))
            SIGHT.append((x - 0.2, x + 0.2, STREET, 2.6, z - 0.2, z + 0.2))
            # Gussets, stiffeners and the black-and-yellow base.
            for t in (0.16, 0.36, 0.56, 0.76):
                y = 0.86 + (GIRDER_Y - 1.36) * t
                zz = z + (gz - z) * t
                deco(x - 0.26, x + 0.26, y - 0.05, y + 0.05, zz - 0.29, zz + 0.29, look, detail=True)
            up = lambda y, z=z, gz=gz: z + (gz - z) * (y - 0.86) / (GIRDER_Y - 1.36)  # noqa: E731
            for k in range(3):  # painted on the plate, flush with it
                y = 1.0 + k * 0.34
                PARTS.append({"kind": "hull", "look": "paint_black", "points": [
                    (x + dx, yy, up(yy) + dz) for yy in (y, y + 0.17) for dx in (-0.233, 0.233) for dz in (-0.253, 0.253)]})
            # The splice where the leg was bolted together: cover plates and their bolts.
            for s in (-1, 1):
                PARTS.append({"kind": "hull", "look": look, "points": [
                    (x + s * d, yy, up(yy) + dz) for yy in (2.05, 2.55) for d in (0.22, 0.244) for dz in (-0.2, 0.2)]})
                for yy in (2.13, 2.47):
                    for dz in (-0.14, 0.14):
                        tube([(x + s * 0.24, yy, up(yy) + dz), (x + s * 0.262, yy, up(yy) + dz)], 0.02, "rust_heavy", sides=4)
        # The tie between the legs and the bracing above it, clear of the head of
        # anyone jumping: the west one spans the way up to the trawler, 1.6 m up.
        tie = 4.75 if sx < 0 else 3.5
        lo, hi = CRANE_Z
        at = lambda y, i: CRANE_Z[i] + (GIRDER_Z[i] - CRANE_Z[i]) * (y - 0.86) / (GIRDER_Y - 1.36)  # noqa: E731
        beam((x, tie, at(tie, 0)), (x, tie, at(tie, 1)), 0.36, 0.42, look)
        for y, w, h in ((tie, 0.18, 0.21), (7.3, 0.12, 0.14)):
            clip(x - w, x + w, y - h, y + h, at(y, 0), at(y, 1), "metal", sight=False)
        beam((x, 7.3, at(7.3, 0)), (x, 7.3, at(7.3, 1)), 0.24, 0.28, look)
        if sx < 0:
            # Her load board, hung on the west tie. It also shuts the loft's one
            # line under the crane to the far flag, 50 m off.
            z0, z1 = -0.85, 1.5
            solid(x - 0.31, x - 0.275, 4.22, 4.94, z0, z1, "paint_white", "metal", sight=False)
            for a, b, c, d in ((4.22, 4.26, z0, z1), (4.9, 4.94, z0, z1), (4.26, 4.9, z0, z0 + 0.04), (4.26, 4.9, z1 - 0.04, z1)):
                deco(x - 0.318, x - 0.31, a, b, c, d, "paint_red", detail=True)
            for zz in (z0 + 0.3, z1 - 0.3):
                deco(x - 0.275, x - 0.17, 4.24, 4.92, zz - 0.04, zz + 0.04, "rust_heavy", detail=True)
            text("SAFE WORKING LOAD", x - 0.313, 4.68, (z0 + z1) / 2, -PI / 2, 0.19, "paint_black", depth=0.0)
            text("15 TONS", x - 0.313, 4.36, (z0 + z1) / 2, -PI / 2, 0.27, "paint_red", depth=0.0)
        beam((x, tie + 0.1, at(tie + 0.1, 0)), (x, 7.2, at(7.2, 1)), 0.14, 0.14, look)
        beam((x, tie + 0.1, at(tie + 0.1, 1)), (x, 7.2, at(7.2, 0)), 0.14, 0.14, look)
        beam((x, GIRDER_Y - 0.3, GIRDER_Z[0] - 0.5), (x, GIRDER_Y - 0.3, GIRDER_Z[1] + 0.5), 0.5, 0.5, look)
    # Box girders, their diaphragms, and a rail on top of each for the crab.
    x0, x1 = CRANE_X[0] - 1.7, CRANE_X[1] + 1.7
    for z in GIRDER_Z:
        beam((x0, GIRDER_Y + 0.4, z), (x1, GIRDER_Y + 0.4, z), 0.42, 0.95, look)
        deco(x0, x1, GIRDER_Y + 0.86, GIRDER_Y + 0.9, z - 0.3, z + 0.3, look)
        deco(x0, x1, GIRDER_Y - 0.1, GIRDER_Y - 0.06, z - 0.3, z + 0.3, look)
        deco(x0, x1, GIRDER_Y + 0.9, GIRDER_Y + 0.96, z - 0.03, z + 0.03, "rust_heavy")
        for k in range(13):
            xx = x0 + 0.4 + k * (x1 - x0 - 0.8) / 12
            deco(xx - 0.02, xx + 0.02, GIRDER_Y - 0.08, GIRDER_Y + 0.88, z - 0.28, z + 0.28, look, detail=True)
    for x in (x0 + 0.1, x1 - 0.1):
        deco(x - 0.12, x + 0.12, GIRDER_Y - 0.05, GIRDER_Y + 0.8, GIRDER_Z[0], GIRDER_Z[1], look)
    # The walkway along the south girder, its rail, and the ladder up the east leg.
    wz = GIRDER_Z[1] + 0.75
    deco(x0, x1, GIRDER_Y + 0.82, GIRDER_Y + 0.87, GIRDER_Z[1] + 0.3, wz + 0.1, "steel_galv")
    for y in (0.45, 0.9):
        tube([(x0, GIRDER_Y + 0.87 + y, wz + 0.08), (x1, GIRDER_Y + 0.87 + y, wz + 0.08)], 0.02, "steel_galv", sides=6)
    for k in range(12):
        xx = x0 + k * (x1 - x0) / 11
        tube([(xx, GIRDER_Y + 0.85, wz + 0.08), (xx, GIRDER_Y + 1.77, wz + 0.08)], 0.02, "steel_galv", sides=5)
    lx = CRANE_X[1] + 0.36
    foot, head = (CRANE_Z[1] - 0.35, 2.2), (GIRDER_Z[1] + 0.35, GIRDER_Y + 0.9)
    for s in (-0.2, 0.2):
        tube([(lx, foot[1], foot[0] + s), (lx, head[1], head[0] + s)], 0.022, "steel_galv", sides=5)
    for k in range(int((head[1] - foot[1]) / 0.3)):
        t = k * 0.3 / (head[1] - foot[1])
        zz = foot[0] + (head[0] - foot[0]) * t
        tube([(lx, foot[1] + k * 0.3, zz - 0.2), (lx, foot[1] + k * 0.3, zz + 0.2)], 0.013, "steel_galv", sides=4)
    # The driver's cab, slung under the girders by the west legs.
    cx, cz = CRANE_X[1] - 2.3, GIRDER_Z[1] + 1.15
    deco(cx - 1.0, cx + 1.0, GIRDER_Y - 2.25, GIRDER_Y - 2.15, cz - 0.85, cz + 0.85, look)
    deco(cx - 1.0, cx + 1.0, GIRDER_Y - 0.2, GIRDER_Y - 0.1, cz - 0.9, cz + 0.9, look)
    deco(cx - 1.0, cx + 1.0, GIRDER_Y - 2.15, GIRDER_Y - 1.35, cz - 0.85, cz + 0.85, look)
    deco(cx - 0.96, cx + 0.96, GIRDER_Y - 1.35, GIRDER_Y - 0.2, cz - 0.81, cz + 0.81, "glass_tint")
    for px in (-1.0, 0.0, 0.94):
        for pz in (-0.85, 0.79):
            deco(cx + px, cx + px + 0.06, GIRDER_Y - 1.4, GIRDER_Y - 0.15, cz + pz, cz + pz + 0.06, look)
    # The company's board on the south girder.
    text("BREAKWATER DOCK CO.", 1.6, GIRDER_Y + 0.2, GIRDER_Z[1] + 0.305, 0.0, 0.5, "paint_black", depth=0.01)
    text("SWL 32 T", -7.0, GIRDER_Y + 0.24, GIRDER_Z[1] + 0.305, 0.0, 0.34, "paint_black", depth=0.01)
    text("BREAKWATER DOCK CO.", -1.6, GIRDER_Y + 0.2, GIRDER_Z[0] - 0.305, PI, 0.5, "paint_black", depth=0.01)
    # The crab, its ropes and spreader, and the container left on the hook.
    hx, hz = -3.4, (GIRDER_Z[0] + GIRDER_Z[1]) / 2
    crab(Local(hx, GIRDER_Y + 0.96, hz, 0.0), GIRDER_Z[1] - hz)
    cable_reel(Local(CRANE_X[1] + 0.24, 2.75, CRANE_Z[0] + 0.45, PI / 2))
    yaw, low = PI / 2 - 0.5, 7.1
    top = low + HEIGHT
    loc = Local(hx, 0.0, hz, yaw)
    loc.box(-0.16, 0.16, top + 0.55, top + 0.83, -2.2, 2.2, look)
    for s in (-1, 1):  # the head block: two sheaves between cheek plates
        loc.box(s * 0.13 - 0.012, s * 0.13 + 0.012, top + 0.80, top + 1.34, -0.5, 0.5, "steel_painted_dark")
        tube([loc((-0.11, top + 1.18, s * 0.27)), loc((0.11, top + 1.18, s * 0.27))], 0.22, "rust_heavy", sides=12)
    for z in (-2.1, 2.1):
        loc.box(-1.2, 1.2, top + 0.6, top + 0.78, z - 0.09, z + 0.09, look)
        for x in (-1.15, 1.15):
            tube([loc((x, top + 0.6, z)), loc((x, top - 0.05, z * 1.42))], 0.016, "steel_galv", sides=5)
            tube([loc((x * 0.3, GIRDER_Y + 1.25, z * 0.2)), loc((x * 0.2, top + 0.83, z * 0.25))], 0.014, "paint_black", sides=5)
    container(hx, hz, yaw, "paint_orange", base=low, doors="ajar", mark="NORDHAV", number="NHVU 418 220 6", seed=9, collide=False)


def upturned_boat(x, z, yaw):
    """The collision of a `rowing_boat` laid keel up on her trestles at (x, z):
    her shell from the gunwale up, and the trestles under it."""
    lines = boats.Lines(3.2, 0.68, 0.5, keel=0.06, sheer=0.42, transom=0.6, rake=0.32)  # the model's own
    c, s = math.cos(yaw), math.sin(yaw)

    def at(p):
        return (round(x + p[0] * c + p[2] * s, 4), round(STREET + p[1], 4), round(z - p[0] * s + p[2] * c, 4))
    shell = [lines.at(u, v, side) for u in (0.0, 0.2, 0.45, 0.7, 0.88, 1.0) for v in (0.0, 0.35, 1.0) for side in (-1, 1)]
    COLLIDERS.append(("convex", "wood", [at((a, 1.27 - b, d)) for a, b, d in shell]))
    for u in (-0.85, 0.75):
        COLLIDERS.append(("convex", "wood", [at((u + d, y, w)) for y, d in ((0.0, 0.22), (0.7, 0.05)) for d in (-d, d) for w in (-0.74, 0.74)]))


def baulks():
    """Keel blocks and shores for the dock, stacked by its edge: cover to crouch behind."""
    for x, z, long, rows, seed in ((-6.1, 5.1, 2.4, 3, 1), (2.2, 9.25, 2.8, 3, 2)):
        rng = random.Random(seed)
        for k in range(rows):
            y = STREET + 0.1 + k * 0.38
            for s in (-0.8, 0.0, 0.8):
                deco(x + s * long / 2.2 - 0.05, x + s * long / 2.2 + 0.05, y - 0.08, y, z - 0.45, z + 0.45, "timber_weathered")
            for i in range(3 if k < rows - 1 else 2):
                d = rng.uniform(-0.12, 0.12)
                zz = z - 0.3 + i * 0.3 + (0.15 if k == rows - 1 else 0.0)
                deco(x - long / 2 + d, x + long / 2 + d, y, y + 0.29, zz - 0.14, zz + 0.14, "timber_tarred", bevel=0.015)
        blocker(x - long / 2, x + long / 2, STREET, 0.1 + rows * 0.38 - 0.08, z - 0.45, z + 0.45, surface="wood")


TERRACE = 1.2
TERRACE_RECT = (7.5, 12.0, 3.6, 9.7)
RAMP_UP = (8.6, 12.0, 0.4)  # x0, x1 and foot of the way up to it from Freight Lane
SLOPE = (4.7, 5.6, 9.5)  # where the rubble runs out, and between which z
STEPS = (10.2, 12.0, 11.1)  # x0, x1 and foot of the steps down to the shed's yard


def terrace():
    """The loading terrace by the dock's south-east corner: a cast retaining
    wall on old granite, a ramp up from Freight Lane, steps to the shed's yard,
    and a slope of rubble in the west where its wall gave way."""
    x0, x1, z0, z1 = TERRACE_RECT
    clip(x0, x1, STREET, TERRACE, z0, z1, "concrete")
    bays((x0 + 0.35, x1 - 0.35, z0 + 0.35, z1 - 0.35), "quay_concrete", size=2.6, y=TERRACE)
    rng = random.Random(5)
    foot, s0, s1 = SLOPE
    for axis, a0, a1, face, out in (("x", x0, RAMP_UP[0], z0, -1), ("z", z0, s0, x0, -1), ("x", x0, STEPS[0], z1, 1), ("z", z0, z1, x1, 1)):
        n = max(1, round((a1 - a0) / 1.9))
        for i in range(n):
            u0, u1 = a0 + (a1 - a0) * i / n + 0.008, a0 + (a1 - a0) * (i + 1) / n - 0.008
            d = rng.uniform(-0.012, 0.012)
            lo, hi = (0.0, 0.34)
            t0, t1 = (face + d, face + hi) if out < 0 else (face - hi, face - d)
            w = (u0, u1, 0.3, TERRACE - 0.22, t0, t1) if axis == "x" else (t0, t1, 0.3, TERRACE - 0.22, u0, u1)
            deco(*w, "concrete_wall", bevel=0.02)
            f0, f1 = (face - 0.1, face + 0.3) if out < 0 else (face - 0.3, face + 0.1)
            w = (u0, u1, STREET - 0.1, 0.32, f0, f1) if axis == "x" else (f0, f1, STREET - 0.1, 0.32, u0, u1)
            deco(*w, "kerb_stone", bevel=0.03)
            c0, c1 = (face - 0.05, face + 0.36) if out < 0 else (face - 0.36, face + 0.05)
            top = TERRACE + rng.uniform(-0.004, 0.01)
            w = (u0, u1, TERRACE - 0.23, top, c0, c1) if axis == "x" else (c0, c1, TERRACE - 0.23, top, u0, u1)
            deco(*w, "kerb_stone", bevel=0.03)
    # The edges the ramp, the steps and the slope come up to.
    for box in ((RAMP_UP[0], x1 - 0.3, z0, z0 + 0.36), (STEPS[0], x1 - 0.3, z1 - 0.36, z1), (x0, x0 + 0.36, s0, z1 - 0.3)):
        deco(box[0], box[1], TERRACE - 0.1, TERRACE + 0.002, box[2], box[3], "kerb_stone", faces="top")
    # Its west wall gave way: a slope of rubble down to flag B.
    slope = [(x0 + 0.3, s0, TERRACE), (x0 + 0.3, s1, TERRACE), (foot, s1, STREET), (foot, s0, STREET)]
    COLLIDERS.append(("convex", "dirt", [(x, y, z) for x, z, h in slope for y in {h, STREET}]))
    n, verts = 18, []
    for i in range(n + 1):
        for j in range(n + 1):
            u, v = i / n, j / n
            side = max(0.0, abs(v - 0.5) * 2 - 0.86) / 0.14
            x = (x0 + 0.32) * (1 - u) + (foot - 0.1 + 0.5 * side) * u
            z = s0 - 0.35 + (s1 - s0 + 0.55) * v
            y = TERRACE * (1 - u) * (1 - 0.75 * side * side) - 0.05 * u
            verts.append((x, y + 0.02 + (_noise(x * 2.6, z * 2.6, 41.0) - 0.45) * 0.1 * min(1.0, 5 * u, 6 * (1 - u)), z))
    faces = [(i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j) for i in range(n) for j in range(n)]
    shaded("rock_rubble", verts, faces, [_dirt(x, z) for x, _, z in verts], (0, 1, 0), False)
    PARTS[-1]["smooth"] = True
    # Up from the lane.
    a0, a1, za = RAMP_UP
    zb = z0
    COLLIDERS.append(("convex", "concrete", [(x, y, z) for x in (a0, a1) for z, y in ((za, STREET), (zb, TERRACE), (zb, STREET))]))
    ground.slope("quay_concrete", (a0, a1, za, zb), lambda x, z: STREET + 0.004 + TERRACE * (z - za) / (zb - za), STREET, TERRACE, seed=3.0)
    for x, w in ((a0, 0.16), (a1, -0.16)):
        PARTS.append({"kind": "hull", "look": "kerb_stone", "points": [
            (xx, y, z) for xx in (x - 0.02 * (1 if w > 0 else -1), x + w)
            for z, y in ((za, STREET - 0.05), (za, STREET + 0.03), (zb, TERRACE + 0.03), (zb, STREET - 0.05))]})
    # Granite steps down to the yard; a ramp underfoot, so nobody trips on them.
    a0, a1, zb = STEPS
    COLLIDERS.append(("convex", "concrete", [(x, y, z) for x in (a0, a1) for z, y in ((z1, TERRACE), (z1, STREET), (zb + 0.35, STREET))]))
    n = 5
    for i in range(1, n):
        top = TERRACE * (1 - i / n)
        t = (zb - z1) / (n - 1)
        deco(a0, a1, STREET - 0.05, top, z1 + (i - 1) * t, z1 + i * t + 0.02, "kerb_stone", bevel=0.02)


def gangplank(a, b, width=1.2, rail=None):
    """Scaffold boards on two poles from a to b (their top, in the middle), a
    batten underfoot every pace, and a rope on `rail`'s side (-1 or 1)."""
    d = [q - p for p, q in zip(a, b)]
    flat = math.hypot(d[0], d[2])
    n = math.hypot(flat, d[1])
    f, s = [c / n for c in d], (d[2] / flat, 0.0, -d[0] / flat)

    def at(t, u, h):
        return tuple(a[i] + f[i] * t + s[i] * u + (h if i == 1 else 0.0) for i in range(3))

    def bar(t0, t1, u0, u1, h0, h1, look, detail=False):
        PARTS.append({"kind": "hull", "look": look, "points": [at(t, u, h) for t in (t0, t1) for u in (u0, u1) for h in (h0, h1)],
                      **({"detail": True} if detail else {})})

    rng = random.Random(round(a[0] * 31 + b[2] * 17))
    COLLIDERS.append(("convex", "wood", [at(t, u, h) for t in (0, n) for u in (-width / 2, width / 2) for h in (-0.12, 0.0)]))
    k = round(width / 0.24)
    for i in range(k):
        u0, u1 = -width / 2 + width * i / k, -width / 2 + width * (i + 1) / k
        joint = n * rng.uniform(0.35, 0.65)
        for t0, t1 in ((rng.uniform(-0.25, 0.0), joint), (joint + 0.01, n + rng.uniform(0.0, 0.25))):
            sag = rng.uniform(-0.012, 0.0)
            bar(t0, t1, u0 + 0.004, u1 - 0.004, -0.045 + sag, sag, "timber_weathered")
    t = 0.4
    while t < n - 0.2:
        bar(t, t + 0.045, -width / 2 + 0.06, width / 2 - 0.06, 0.0, 0.022, "timber_tarred", True)
        t += 0.42
    for u in (-width / 2 + 0.15, width / 2 - 0.15):
        tube([at(-0.2, u, -0.11), at(n + 0.15, u, -0.11)], 0.055, "steel_galv", sides=10)
    if rail:
        u = rail * (width / 2 + 0.03)
        m = max(2, round(n / 1.7))
        tops = []
        for i in range(m + 1):
            q = 0.1 + (n - 0.2) * i / m
            tube([at(q, u, -0.2), at(q, u + rail * 0.03, 1.0)], 0.024, "steel_galv", sides=8)
            tops.append(at(q, u + rail * 0.03, 0.96))
        for h in (0.0, -0.45):
            line = []
            for p, q in zip(tops, tops[1:]):
                line += [tuple(p[i] + (q[i] - p[i]) * t + ((h - 0.16 * t * (1 - t) * 4) if i == 1 else 0.0) for i in range(3)) for t in (0.0, 0.25, 0.5, 0.75)]
            line.append((tops[-1][0], tops[-1][1] + h, tops[-1][2]))
            tube(line, 0.013, "timber_weathered", sides=6)


def build():
    crane()
    baulks()
    terrace()
    gangplank((-6.7, 2.3, -1.35), (-1.75, TRAWLER + 0.02, -1.1), width=2.4)
    gangplank((7.9, TERRACE + 0.03, 4.6), (2.65, TRAWLER + 0.02, -0.75), width=2.3, rail=1)
    # The yard's own boat, turned over against the cold store's wall for the winter.
    place("rowing_boat", 13.1, STREET, -7.6, PI / 2 + 0.05, upturned=True)
    upturned_boat(13.1, -7.6, PI / 2 + 0.05)
    # Two rocks by the way up (dressing_hard.tscn).
    blocker(-11.6, -10.2, STREET, 0.55, -5.0, -4.1, surface="concrete")
    blocker(-11.0, -9.6, STREET, 0.75, 1.25, 2.25, surface="concrete")
