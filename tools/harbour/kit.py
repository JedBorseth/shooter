"""Architecture for the harbour's buildings: what turns a box into a building.

A `Face` is a wall's outside (or a room's inside) as a flat drawing board: `a`
runs along the wall, `y` up, `d` out from it, so a quoin or a shopfront is
written once and works on any side. `Block` is a building's four outside walls,
left open so openings, windows and breaches can be cut before `emit`.

Everything here is seen, not touched, unless it says it collides.
"""

from __future__ import annotations

import math
import random

from .plan import (
    PARTS, PI, STREET, T, WALK, Wall, clip, deco, prism, solid, tube,
)
from .plan import text as _text

COURSE = 0.075  # a brick course
HEADER = 0.1125  # half a stretcher: the step of a broken brick edge


class Face:
    """The outside of a wall: `axis` it runs along, its plane, and the way it
    faces (+1 or -1 on the other axis)."""

    def __init__(self, axis, plane, out):
        self.axis, self.plane, self.out = axis, plane, out

    def point(self, a, y, d):
        t = self.plane + self.out * d
        return (a, y, t) if self.axis == "x" else (t, y, a)

    def yaw(self):
        """The yaw (radians, Godot's) that turns a model's front (+Z) out of the wall."""
        if self.axis == "x":
            return 0.0 if self.out > 0 else PI
        return PI / 2 if self.out > 0 else -PI / 2

    def box(self, a0, a1, y0, y1, d0, d1, look, **kw):
        kw.setdefault("detail", max(a1 - a0, y1 - y0) < 2.0)
        t0, t1 = sorted((self.plane + self.out * d0, self.plane + self.out * d1))
        if self.axis == "x":
            deco(a0, a1, y0, y1, t0, t1, look, **kw)
        else:
            deco(t0, t1, y0, y1, a0, a1, look, **kw)

    def solid(self, a0, a1, y0, y1, d0, d1, look, surface="concrete", **kw):
        t0, t1 = sorted((self.plane + self.out * d0, self.plane + self.out * d1))
        if self.axis == "x":
            solid(a0, a1, y0, y1, t0, t1, look, surface, **kw)
        else:
            solid(t0, t1, y0, y1, a0, a1, look, surface, **kw)

    def hull(self, points, look, detail=True):
        """A convex piece from (a, y, d) points."""
        PARTS.append({"kind": "hull", "look": look, "points": [self.point(*p) for p in points],
                      **({"detail": True} if detail else {})})

    def tube(self, points, r, look, **kw):
        tube([self.point(*p) for p in points], r, look, **kw)

    def text(self, body, a, y, d, size, look, **kw):
        _text(body, *self.point(a, y, d), self.yaw(), size, look, **kw)

    # --- Trim ---------------------------------------------------------------------
    def course(self, a0, a1, y, h, d, look="sandstone_trim", cuts=(), bevel=0.012):
        """A projecting band (plinth, string course, cornice), broken at `cuts`."""
        spans = [(a0, a1)]
        for c0, c1 in cuts:
            spans = [q for s0, s1 in spans for q in ((s0, min(s1, c0)), (max(s0, c1), s1)) if q[1] - q[0] > 0.01]
        for s0, s1 in spans:
            self.box(s0, s1, y, y + h, -0.01, d, look, bevel=bevel, detail=False)

    def quoins(self, a, side, y0, y1, look="sandstone_trim", h=0.3, seed=0):
        """Corner stones up an edge at `a`; the wall lies on `side` (+1/-1) of it."""
        rng = random.Random(seed + round(a * 10))
        y, long = y0, True
        while y < y1 - 0.05:
            top = min(y1, y + h)
            w = (0.42 if long else 0.26) + rng.uniform(-0.015, 0.015)
            a0, a1 = sorted((a - side * 0.012, a + side * w))
            self.box(a0, a1, y + 0.006, top - 0.006, -0.01, 0.022 + rng.uniform(0, 0.008), look, bevel=0.008)
            y, long = top, not long

    def lintel(self, a0, a1, y, look="sandstone_trim", h=0.22, d=0.03, over=0.12):
        self.box(a0 - over, a1 + over, y, y + h, -0.01, d, look, bevel=0.012)

    def sill(self, a0, a1, y, look="sandstone_trim", h=0.09, d=0.09, over=0.07):
        self.box(a0 - over, a1 + over, y - h, y, -0.02, d, look, bevel=0.012)

    def arch(self, a0, a1, y, rise=0.16, h=0.23, look="brick_warehouse", d=0.018):
        """A segmental brick arch over an opening: soldier bricks fanned."""
        n = max(5, round((a1 - a0 + 0.1) / 0.08))
        mid, half = (a0 + a1) / 2, (a1 - a0) / 2 + 0.05
        radius = (half * half + rise * rise) / (2 * rise)
        reach = math.asin(min(1.0, half / radius))
        for i in range(n):
            t = -reach + 2 * reach * (i + 0.5) / n
            w = 2 * reach / n * radius * 0.44
            c, s = math.cos(t), math.sin(t)
            pts = []
            for r, k in ((radius, 1.0), (radius + h, 1.0)):
                for u in (-w, w):
                    pts.append((mid + s * r + c * u * k, y - radius + rise + c * r - s * u * k - rise))
            self.hull([(a, yy, dd) for a, yy in pts for dd in (-0.02, d)], look)

    def pilaster(self, a, w, y0, y1, d, look, cap=0.0, base=0.0):
        self.box(a - w / 2, a + w / 2, y0, y1, -0.01, d, look, bevel=0.008, detail=False)
        if base:
            self.box(a - w / 2 - 0.03, a + w / 2 + 0.03, y0, y0 + base, -0.01, d + 0.03, look, bevel=0.012)
        if cap:
            self.box(a - w / 2 - 0.03, a + w / 2 + 0.03, y1 - cap, y1, -0.01, d + 0.04, look, bevel=0.02)

    # --- Windows and doors: seen, set in a hole cut with Block.window ---------------------
    def sash(self, a0, a1, y0, y1, look="timber_painted_blue", panes=(2, 2), set_back=0.12, w=0.05):
        """A timber sash's frame and bars, `set_back` into the reveal."""
        d0, d1 = -set_back - 0.05, -set_back
        for b in ((a0, a0 + w, y0, y1), (a1 - w, a1, y0, y1), (a0, a1, y0, y0 + w), (a0, a1, y1 - w, y1)):
            self.box(*b, d0, d1, look)
        mid = y0 + (y1 - y0) * 0.5
        self.box(a0 + w, a1 - w, mid - 0.025, mid + 0.025, d0, d1 + 0.015, look)
        nx, ny = panes
        for i in range(1, nx):
            a = a0 + (a1 - a0) * i / nx
            self.box(a - 0.012, a + 0.012, y0 + w, y1 - w, d0 + 0.01, d1 - 0.005, look)
        for half in (0, 1):
            for k in range(1, ny // 2 + 1):
                y = (y0 if half == 0 else mid) + (mid - y0) * k / (ny // 2 + 1)
                self.box(a0 + w, a1 - w, y - 0.012, y + 0.012, d0 + 0.01, d1 - 0.005, look)

    def boards(self, a0, a1, y0, y1, look="timber_weathered", seed=0, across=True, d=0.02, gap=0.5):
        """Rough boards nailed over an opening, none of them straight."""
        rng = random.Random(seed + round(a0 * 13 + y0 * 7))
        y = y0 - 0.05
        while y < y1:
            h = rng.uniform(0.13, 0.2)
            if rng.random() < 0.9:
                l0, l1 = a0 - rng.uniform(0.06, 0.2), a1 + rng.uniform(0.06, 0.2)
                tilt = rng.uniform(-0.05, 0.05)
                k = d + rng.choice((0.0, 0.0, 0.025))
                self.hull([(l0, y - tilt, k), (l1, y + tilt, k), (l1, y + tilt + h, k), (l0, y - tilt + h, k),
                           (l0, y - tilt, k + 0.022), (l1, y + tilt, k + 0.022), (l1, y + tilt + h, k + 0.022),
                           (l0, y - tilt + h, k + 0.022)], look)
            y += h + rng.uniform(0.01, 0.12 if rng.random() < gap else 0.02)

    def frame(self, a0, a1, y0, y1, look="timber_weathered", w=0.09, d=0.05, back=0.1, sill=False):
        """A door or window frame lining an opening's outside edge."""
        for b in ((a0 - 0.01, a0 + w, y0, y1), (a1 - w, a1 + 0.01, y0, y1), (a0, a1, y1 - w, y1 + 0.01)):
            self.box(*b, -back, -back + d, look, bevel=0.006)
        if sill:
            self.box(a0, a1, y0, y0 + 0.04, -back, -back + d + 0.02, look)

    def boarded_door(self, a0, a1, y0, y1, d=0.0, look="timber_painted_blue", ledges="timber_weathered"):
        """A shut ledged-and-braced door leaf of vertical boards, flat on the wall."""
        n = max(3, round((a1 - a0) / 0.14))
        for i in range(n):
            b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
            self.box(b0 + 0.003, b1 - 0.003, y0, y1, d, d + 0.035 + 0.003 * (i % 2), look, bevel=0.004)
        for y in (y0 + 0.25, y1 - 0.35):
            self.box(a0 + 0.02, a1 - 0.25, y - 0.025, y + 0.025, d + 0.035, d + 0.05, "steel_painted_dark")

    def downpipe(self, a, y0, y1, look="steel_painted_dark", r=0.045, d=0.09):
        """A cast-iron downpipe with a hopper, collars, and a shoe."""
        self.tube([(a, y1 - 0.15, d), (a, y0 + 0.18, d), (a, y0 + 0.06, d + 0.09)], r, look, sides=10, detail=False)
        self.hull([(a + u * w, y, dd) for y, w, e in ((y1 - 0.32, 0.06, 0.05), (y1, 0.14, 0.11)) for u in (-1, 1)
                   for dd in (d - 0.08, d + e)], look)
        y = y0 + 0.9
        while y < y1 - 0.5:
            self.box(a - 0.075, a + 0.075, y - 0.03, y + 0.03, 0.0, d + r + 0.012, look, bevel=0.006)
            y += 1.8

    def gutter(self, a0, a1, y, look="steel_painted_dark", d=0.02, r=0.075):
        """A half-round gutter along an eave, on brackets."""
        n = 5
        for i in range(n):
            t0, t1 = PI + PI * i / n, PI + PI * (i + 1) / n
            c = d + r + 0.01
            q = [(math.cos(t) * k, math.sin(t) * k) for t in (t0, t1) for k in (r, r - 0.012)]
            self.hull([(a, y + v, c + u) for a in (a0, a1) for u, v in q], look, detail=False)
        a = a0 + 0.3
        while a < a1:
            self.box(a - 0.015, a + 0.015, y - r - 0.02, y + 0.01, 0.0, d + 2 * r + 0.02, look)
            a += 1.4


class Block:
    """A building's four outside walls. N faces -z, S +z, W -x, E +x."""

    def __init__(self, x0, x1, z0, z1, top, look, inner=None, inner_top=None, base=STREET, looks=None):
        looks = looks or {}
        kw = {"inner": inner, "inner_top": inner_top}
        self.rect, self.top, self.base = (x0, x1, z0, z1), top, base
        self.walls = {
            "N": Wall("x", x0, x1, base, top, z0, z0 + T, looks.get("N", look), out=-1, **kw),
            "S": Wall("x", x0, x1, base, top, z1 - T, z1, looks.get("S", look), out=1, **kw),
            "W": Wall("z", z0 + T, z1 - T, base, top, x0, x0 + T, looks.get("W", look), out=-1, **kw),
            "E": Wall("z", z0 + T, z1 - T, base, top, x1 - T, x1, looks.get("E", look), out=1, **kw),
        }
        self.face = {"N": Face("x", z0, -1), "S": Face("x", z1, 1), "W": Face("z", x0, -1), "E": Face("z", x1, 1)}
        self.room = {"N": Face("x", z0 + T, 1), "S": Face("x", z1 - T, -1), "W": Face("z", x0 + T, 1),
                     "E": Face("z", x1 - T, -1)}

    def door(self, side, a0, a1, h=2.35, y0=None, frame="timber_weathered", step="kerb_stone"):
        """A way through, with a worn stone step and a timber frame."""
        y = WALK if y0 is None else y0
        self.walls[side].door(a0, a1, y + h, frame=False, y0=self.base if y0 is None else y0)
        if y0 is None:
            self.face[side].box(a0, a1, self.base, WALK, -T, 0.03, step, bevel=0.012, detail=False)
        if frame:
            self.face[side].frame(a0, a1, y, y + h, frame)

    def window(self, side, a0, a1, y0, y1, pane="window_dark", frame="timber_painted_blue", panes=(2, 2), sill=True,
               lintel="stone", trim="sandstone_trim"):
        """A window you cannot get through or shoot out: a sash over a dark room."""
        wall, face = self.walls[side], self.face[side]
        wall.holes.append((a0, a1, y0, y1, False))
        plane = face.plane - face.out * 0.17
        from .plan import K
        K.pane(a0, a1, y0, y1, plane, wall.axis, wall.out, False, pane)
        if frame:
            face.sash(a0, a1, y0, y1, frame, panes)
        if sill:
            face.sill(a0, a1, y0, trim)
        if lintel == "stone":
            face.lintel(a0, a1, y1, trim)
        elif lintel == "arch":
            face.arch(a0, a1, y1)

    def opening(self, side, a0, a1, y0, y1, trim="sandstone_trim", glazing="window_steel"):
        """A window with its glass gone: players see and shoot through it."""
        self.walls[side].window(a0, a1, y0, y1, frame=False, sill=False, glazing=glazing)
        self.face[side].sill(a0, a1, y0, trim)
        self.face[side].lintel(a0, a1, y1, trim)

    def breach(self, side, a0, a1, y0, y1, seed=0, open_=None, steps=None):
        """A hole blown through a brick wall: its edge steps brick by brick.
        `open_` (a0, a1, y0, y1) is the part players see, shoot, or walk
        through; without it the collision stays shut."""
        wall = self.walls[side]
        rng = random.Random(seed + 31)
        n = max(3, round((a1 - a0) / (2 * HEADER)))
        mid, half = (y0 + y1) / 2, (y1 - y0) / 2
        for i in range(n):
            u = (i + 0.5) / n * 2 - 1
            r = math.sqrt(max(0.0, 1 - u * u)) ** 0.8
            lo = mid - half * r * rng.uniform(0.82, 1.08) if y0 > wall.y0 + 0.01 else y0
            hi = mid + half * r * rng.uniform(0.82, 1.08)
            lo, hi = (round(v / COURSE) * COURSE for v in (lo, hi))
            if hi - lo > COURSE:
                wall.holes.append((a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n, max(lo, wall.y0), hi, False))
        if open_:
            wall.holes.append((*open_, True))

    def emit(self):
        for wall in self.walls.values():
            wall.emit()


# --- Roofs ---------------------------------------------------------------------------
def pitched_roof(x0, x1, z0, z1, eave, ridge, along="x", look="roof_slate", gable="brick_painted", over=0.25,
                 verge="timber_painted_blue", collide=True):
    """A gabled roof whose ridge runs along x or z: two slopes, gable walls
    under them, bargeboards, and ridge tiles."""
    a0, a1, b0, b1 = (x0, x1, z0, z1) if along == "x" else (z0, z1, x0, x1)
    mid, rise = (b0 + b1) / 2, ridge - eave
    slope = rise / (mid - b0)
    slate = look if along == "x" else (look + "_x" if look in ("roof_slate", "roof_sheet") else look)

    def at(a, b, y):
        return (a, y, b) if along == "x" else (b, y, a)

    for side in (-1, 1):
        edge = b0 if side < 0 else b1
        foot, fy = edge + side * over, eave - slope * over
        quad = [(foot, fy), (mid, ridge), (mid, ridge + 0.07), (foot, fy + 0.07)]
        PARTS.append({"kind": "hull", "look": slate,
                      "points": [at(a, b, y) for a in (a0 - 0.12, a1 + 0.12) for b, y in quad]})
        for a, d in ((a0 - 0.15, -0.03), (a1 + 0.15, 0.03)):
            board = [(foot, fy - 0.16), (mid, ridge - 0.16), (mid, ridge + 0.09), (foot, fy + 0.09)]
            PARTS.append({"kind": "hull", "look": verge, "points": [at(q, b, y) for q in (a, a + d) for b, y in board]})
        if collide:
            prism([at(0, b, y)[1:] if along == "x" else at(0, b, y)[:2] for b, y in ((edge, eave), (mid, ridge), (mid, eave))],
                  along, a0, a1, None, "concrete")
    for a, d in ((a0, 0.3), (a1, -0.3)):
        PARTS.append({"kind": "hull", "look": gable,
                      "points": [at(q, b, y) for q in (a, a + d) for b, y in ((b0, eave - 0.01), (b1, eave - 0.01), (mid, ridge - 0.01))]})
    n = max(1, round((a1 - a0) / 0.45))
    for i in range(n):
        q0, q1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        ring = [(mid + 0.13 * math.cos(t), ridge - 0.02 + 0.13 * math.sin(t)) for t in (0.0, PI / 4, PI / 2, 3 * PI / 4, PI)]
        PARTS.append({"kind": "hull", "look": "kerb_stone", "detail": True,
                      "points": [at(q, b, y) for q in (q0 + 0.004, q1 - 0.004) for b, y in ring]})


def chimney(x, z, y0, y1, look="brick_warehouse", w=0.55, l=1.1, pots=2, axis="z"):
    hx, hz = (w / 2, l / 2) if axis == "z" else (l / 2, w / 2)
    deco(x - hx, x + hx, y0, y1, z - hz, z + hz, look)
    deco(x - hx - 0.05, x + hx + 0.05, y1 - 0.32, y1 - 0.24, z - hz - 0.05, z + hz + 0.05, look)
    deco(x - hx - 0.06, x + hx + 0.06, y1, y1 + 0.07, z - hz - 0.06, z + hz + 0.06, "concrete_wall", bevel=0.02)
    from .plan import cyl
    for i in range(pots):
        u = (i + 0.5) / pots * 2 - 1
        px, pz = (x, z + u * hz * 0.75) if axis == "z" else (x + u * hx * 0.75, z)
        cyl(px, y1 + 0.05, y1 + 0.5, pz, 0.11, "brick_warehouse", sides=12)


# --- Ground ---------------------------------------------------------------------------
def pavement(x0, x1, z0, z1, kerbs="", flag=0.9, look="quay_concrete", y=WALK, seed=0):
    """A raised pavement: flags of differing height and lean behind granite
    kerbs on the sides named in `kerbs`. Its collision is a flat slab."""
    clip(x0, x1, STREET, y, z0, z1, "concrete", sight=False)
    rng = random.Random(seed + round(x0 * 7 + z0 * 3))
    k = 0.18
    ix0, ix1 = x0 + (k if "W" in kerbs else 0), x1 - (k if "E" in kerbs else 0)
    iz0, iz1 = z0 + (k if "N" in kerbs else 0), z1 - (k if "S" in kerbs else 0)
    nx, nz = max(1, round((ix1 - ix0) / flag)), max(1, round((iz1 - iz0) / flag))
    deco(ix0, ix1, STREET - 0.02, y - 0.02, iz0, iz1, "crater_rubble", faces="top")
    for i in range(nx):
        for j in range(nz):
            a0, a1 = ix0 + (ix1 - ix0) * i / nx, ix0 + (ix1 - ix0) * (i + 1) / nx
            b0, b1 = iz0 + (iz1 - iz0) * j / nz, iz0 + (iz1 - iz0) * (j + 1) / nz
            h = [y + rng.uniform(-0.012, 0.004) for _ in range(4)]
            g = 0.006
            top = [(a0 + g, h[0], b0 + g), (a1 - g, h[1], b0 + g), (a1 - g, h[2], b1 - g), (a0 + g, h[3], b1 - g)]
            PARTS.append({"kind": "hull", "look": look,
                          "points": top + [(px, STREET, pz) for px, _, pz in top]})
    for side, rect in (("N", (x0, x1, z0, z0 + k)), ("S", (x0, x1, z1 - k, z1)),
                       ("W", (x0, x0 + k, iz0, iz1)), ("E", (x1 - k, x1, iz0, iz1))):
        if side not in kerbs:
            continue
        a0, a1, b0, b1 = rect
        along = a1 - a0 > b1 - b0
        length = a1 - a0 if along else b1 - b0
        n = max(1, round(length / 0.95))
        for i in range(n):
            u0, u1 = length * i / n + 0.004, length * (i + 1) / n - 0.004
            dy = rng.uniform(-0.008, 0.006)
            if along:
                deco(a0 + u0, a0 + u1, STREET - 0.05, y + dy, b0, b1, "kerb_stone", bevel=0.018)
            else:
                deco(a0, a1, STREET - 0.05, y + dy, b0 + u0, b0 + u1, "kerb_stone", bevel=0.018)


def rubble(x, z, r, h, look="brick_warehouse", seed=0, base=STREET, collide=True, chunks=None, dust="crater_rubble"):
    """A heap of fallen masonry: a mound of dust and rubble with bricks and
    broken lumps over it. Under 0.45 m a player steps up onto it."""
    rng = random.Random(seed + round(x * 11 + z * 5))
    n = 14
    ring = [(x + r * rng.uniform(0.8, 1.05) * math.cos(2 * PI * i / n), z + r * rng.uniform(0.8, 1.05) * math.sin(2 * PI * i / n))
            for i in range(n)]
    inner = [(x + (px - x) * 0.5, z + (pz - z) * 0.5) for px, pz in ring]
    verts = [(x, base + h, z)] + [(px, base + h * rng.uniform(0.6, 0.8), pz) for px, pz in inner]
    verts += [(px, base - 0.02, pz) for px, pz in ring]
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    faces += [(1 + i, 1 + n + i, 1 + n + (i + 1) % n, 1 + (i + 1) % n) for i in range(n)]
    from .plan import COLLIDERS, shaded
    shaded(dust, verts, faces, [(0.5, 0.48, 0.45, 0.2 * rng.random(), 1.0) for _ in verts], (0, 1, 0), False)
    for _ in range(chunks if chunks is not None else round(26 * r * r) + 8):
        t, q = rng.uniform(0, 2 * PI), r * 1.15 * math.sqrt(rng.random())
        cx, cz = x + q * math.cos(t), z + q * math.sin(t)
        cy = base + max(0.0, h * (1 - q / r) * 0.95)
        big = rng.random() < 0.2
        s = (rng.uniform(0.12, 0.26), rng.uniform(0.07, 0.16), rng.uniform(0.1, 0.2)) if big else (0.1075, 0.0325, 0.051)
        yaw, lean = rng.uniform(0, PI), rng.uniform(-0.5, 0.5)
        pts = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    k = rng.uniform(0.75, 1.0) if big else 1.0
                    ux, uy, uz = sx * s[0] * k, sy * s[1] * k, sz * s[2] * k
                    uy += ux * math.sin(lean)
                    pts.append((cx + ux * math.cos(yaw) + uz * math.sin(yaw), cy + uy + s[1] * 0.5,
                                cz - ux * math.sin(yaw) + uz * math.cos(yaw)))
        PARTS.append({"kind": "hull", "look": look if rng.random() < 0.75 else "concrete_wall", "points": pts,
                      "detail": True})
    if collide:
        pts = [(x, base + h, z)] + [(px, base, pz) for px, pz in ring[::2]] + [(px, base + h * 0.6, pz) for px, pz in inner[::2]]
        COLLIDERS.append(("convex", "dirt", pts))
