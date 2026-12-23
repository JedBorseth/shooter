"""Saffron's buildings: a rectangle on the plan becomes four thick walls with
its doors and windows cut through, every other bay filled with something a
street has (shuttered and barred windows, shop shutters, old doors, vents),
mouldings, a parapet, and a roof.

`Building` holds one; `raise_all` builds the lot once every building is known,
so a wall behind a neighbour is left out instead of baked and drawn for
nothing. Which bay gets what is drawn from the building's seed: change the
seed, or name the bays with `bays`, to change it. No dependencies.
"""

from __future__ import annotations

import random

import saffron_masonry as S
from saffron_masonry import Hole, blind
from slamcity_layout import clip, deco, tube

T = S.THICK
SIDES = {"N": ("x", -1), "S": ("x", 1), "W": ("z", -1), "E": ("z", 1)}
WOODS = ("tb_turquoise", "tb_blue", "tb_deepblue", "tb_green", "tb_bare", "tb_red")
BUILDINGS: list["Building"] = []


class Building:
    """x0..x1 by z0..z1 (outer faces), `top` the parapet's height.

    `open`: {"N": [Hole, ...]} the real openings, along x for N and S and z
    for W and E. `faces`: the sides that exist (a row at the map's edge has
    only its street front). `ceil`: the inside skin's height, or None when it
    is a solid mass. `ground`/`upper`: the kinds of bay the storeys may get.
    `bays`: {"N": [(centre, storey, kind)]} fixes some; `plain`: {"N": [(a0,
    a1)]} keeps a stretch bare."""

    def __init__(self, key, x0, x1, z0, z1, top, look, open=None, faces="NSWE", ceil=None, inner="pl_chalk",
                 seed=1, wood=None, trim="stone_pale", dado=None, ground=("grille", "shutter", "vent"),
                 upper=("shutter", "shutter", "ajar", "grille"), bay=3.0, storeys=None, bays=None, plain=None,
                 damage=0.3, cornice=True, roof=True, roof_y=None, rough=0.06, string=True, surface="concrete",
                 thick=T, base=0.0, chunk=None, roof_holes=()):
        self.key, self.x0, self.x1, self.z0, self.z1, self.top, self.look = key, x0, x1, z0, z1, top, look
        self.open, self.faces, self.ceil, self.inner, self.seed = open or {}, faces, ceil, inner, seed
        self.rng = random.Random(seed * 7919)
        self.wood = wood or self.rng.choice(WOODS)
        self.trim, self.dado, self.ground, self.upper, self.bay = trim, dado, ground, upper, bay
        self.storeys = storeys if storeys is not None else [3.8 * k for k in range(1, 4) if 3.8 * k + 2.9 < top]
        self.bays, self.plain, self.damage = bays or {}, plain or {}, damage
        self.cornice, self.roof, self.rough, self.string = cornice, roof, rough, string
        self.roof_y = top - 0.85 if roof_y is None else roof_y
        self.surface, self.thick, self.base, self.chunk = surface, thick, base, chunk
        self.roof_holes = roof_holes
        self.walls: dict[str, S.Wall] = {}
        BUILDINGS.append(self)

    def span(self, side):
        return (self.x0, self.x1) if side in "NS" else (self.z0, self.z1)

    def face(self, side):
        return {"N": self.z0, "S": self.z1, "W": self.x0, "E": self.x1}[side]

    def hidden(self, side):
        """The parts of a face that stand against (or inside) a neighbour."""
        axis, out = SIDES[side]
        at = self.face(side) + out * 0.12
        a0, a1 = self.span(side)
        spans = []
        for o in BUILDINGS:
            if o is self:
                continue
            lo, hi = (o.z0, o.z1) if axis == "x" else (o.x0, o.x1)
            if not lo < at < hi:
                continue
            b0, b1 = (o.x0, o.x1) if axis == "x" else (o.z0, o.z1)
            b0, b1 = max(a0, b0), min(a1, b1)
            if b1 - b0 > 0.05 and o.base <= self.base + 0.01:
                spans.append((b0, b1, self.base, min(self.top + 1.0, o.top - 0.1)))
        return spans

    # --- One side -------------------------------------------------------------------
    def build_side(self, side):
        axis, out = SIDES[side]
        a0, a1 = self.span(side)
        holes = list(self.open.get(side, ()))
        hidden = self.hidden(side)
        after = []
        for c, storey, kind in self._bays(side, holes, hidden):
            made = self._bay(kind, c, storey)
            if not made:
                continue
            hole, dress = made
            if hole:
                holes.append(hole)
            after.append(dress)
        ns = side in "NS"
        wall = S.Wall(
            axis, a0 if ns else a0 + self.thick, a1 if ns else a1 - self.thick, self.base, self.top, self.face(side), out,
            self.look, self.thick, holes, inner=self.inner if self.ceil else None,
            inner_span=(a0 + self.thick, a1 - self.thick), inner_top=self.ceil, surface=self.surface, damage=self.damage,
            seed=self.seed, rough=self.rough, caps=(ns, ns), back=True, hidden=hidden,
            skin=(a0, a1) if ns else (a0 + S.CHAMFER, a1 - S.CHAMFER), chunk=self.chunk)
        if not self.ceil:
            # A solid mass: only the parapet's back shows, above the roof.
            wall.inner, wall.inner_top = "pl_mud", self.roof_y
            wall.solid = True
        self.walls[side] = wall
        emit(wall, self.ceil is None, self.roof_y)
        for dress in after:
            dress(wall)
        self._mouldings(wall, side, hidden)
        return wall

    def _bays(self, side, holes, hidden):
        """(centre, storey floor, kind) for every bay left between the openings."""
        a0, a1 = self.span(side)
        fixed = list(self.bays.get(side, ()))
        out = list(fixed)
        n = max(1, round((a1 - a0 - 0.8) / self.bay))
        floors = [self.base, *self.storeys]
        for k, floor in enumerate(floors):
            kinds = self.ground if k == 0 else self.upper
            if not kinds:
                continue
            for i in range(n):
                c = a0 + 0.4 + (i + 0.5) * (a1 - a0 - 0.8) / n
                kind = kinds[self.rng.randrange(len(kinds))]
                half = {"shop": 1.35, "vent": 0.3}.get(kind, 0.75) + 0.3
                if c - half < a0 + 0.35 or c + half > a1 - 0.35 or kind == "none":
                    continue
                if any(h.a0 - half < c < h.a1 + half and h.y0 < floor + 3.0 and h.y1 > floor + 0.5 for h in holes):
                    continue
                if any(h[0] - half < c < h[1] + half and h[3] > floor + 0.4 for h in hidden):
                    continue
                if any(p0 - half < c < p1 + half for p0, p1 in self.plain.get(side, ())):
                    continue
                if any(abs(c - f[0]) < 1.7 and abs(f[1] - floor) < 1.0 for f in fixed):
                    continue
                if floor + 3.0 > self.top:
                    continue
                out.append((c, floor, kind))
        return out

    # --- What a bay gets -----------------------------------------------------------------
    def _bay(self, kind, c, floor):
        rng, wood, trim = self.rng, self.wood, self.trim
        y = floor + (1.25 if floor < 0.5 else 1.0)
        if kind in ("shutter", "ajar"):
            w, h = rng.choice((1.0, 1.1, 1.2)), rng.choice((1.45, 1.6))
            hole = blind(c - w / 2, c + w / 2, y, y + h, depth=0.15 if kind == "shutter" else 0.26,
                         back=wood if kind == "shutter" else "v_dark")

            def dress(wall):
                surround(wall, hole, trim, sill=True)
                if kind == "shutter":
                    for s in (-1, 1):
                        shutter_leaf(wall, c, c + s * w / 2, y, y + h, 0.15, wood)
                else:
                    window_bars(wall, hole, wood)
                    for s in (-1, 1):  # both leaves folded back on the wall
                        a = c + s * w / 2
                        shutter_leaf(wall, a + s * 0.03, a + s * (0.03 + w / 2), y, y + h, -0.012, wood)
            return hole, dress
        if kind == "grille":
            w, h = rng.choice((0.9, 1.1)), 1.35
            hole = blind(c - w / 2, c + w / 2, y, y + h, arch=rng.choice((0.0, 0.0, 0.3)), depth=0.3)

            def dress(wall):
                surround(wall, hole, trim, sill=True)
                grille(wall, hole)
            return hole, dress
        if kind == "vent":
            y0 = floor + 2.3
            hole = blind(c - 0.17, c + 0.17, y0, y0 + 0.34, depth=0.3)
            return hole, lambda wall: vent_blocks(wall, hole)
        if kind == "shop":
            w = rng.choice((2.3, 2.5))
            hole = blind(c - w / 2, c + w / 2, 0.02, 2.55, depth=0.24,
                         back=rng.choice(("st_shutter", "st_shutter_blue", "st_shutter_green", "st_shutter_red")))
            return hole, lambda wall: roll_shutter(wall, hole)
        if kind == "door":
            w = 1.3
            hole = blind(c - w / 2, c + w / 2, 0.02, 2.65, arch=rng.choice((0.0, 0.65)), depth=0.3, back=wood)

            def dress(wall):
                axis, out = wall.axis, wall.out
                S.arch_trim(axis, hole, wall.face, out, trim, 0.2, 0.05)
                plank_door(wall, hole, wood)
            return hole, dress
        if kind == "blocked":
            w, h = 1.1, 1.5
            hole = blind(c - w / 2, c + w / 2, y, y + h, depth=0.12, back="brick_mud")
            return hole, lambda wall: surround(wall, hole, trim, sill=True)
        raise ValueError(kind)

    def _mouldings(self, wall, side, hidden):
        """The plinth or painted dado, the string course, and the cornice, left
        out where a neighbour or an opening is."""
        axis, out = SIDES[side]
        a0, a1 = self.span(side)
        corners = (1.0, 1.0) if side in "NS" else (0.0, 0.0)

        def gaps(y0, y1, extra=0.0):
            g = [(h.a0 - extra, h.a1 + extra) for h in wall.holes if h.y0 < y1 and h.y1 > y0]
            return g + [(h[0], h[1]) for h in hidden if h[3] > y0]

        if self.base < 0.1:
            S.band(axis, a0, a1, self.base, self.base + 0.34, wall.face, out, 0.05, "stone_worn", gaps(0, 0.34, 0.01),
                   0.02, returns=(0.05 * corners[0], 0.05 * corners[1]))
        if self.dado:
            S.band(axis, a0, a1, self.base + 0.34, self.base + 1.15, wall.face, out, 0.012, self.dado,
                   gaps(0.34, 1.15, 0.12), 0.004, returns=(0.012 * corners[0], 0.012 * corners[1]))
        if self.string:
            for floor in self.storeys:
                S.band(axis, a0, a1, floor - 0.12, floor + 0.04, wall.face, out, 0.07, self.trim,
                       gaps(floor - 0.12, floor + 0.04), 0.02, returns=(0.07 * corners[0], 0.07 * corners[1]))
        if self.cornice:
            y = self.roof_y - 0.1
            spans = [(a0, a1)]
            import slamcity_layout as K
            for g0, g1 in gaps(y, y + 0.3):
                spans = K._subtract(spans, g0, g1)
            for b0, b1 in spans:
                if b1 - b0 > 0.3:
                    S.cornice(axis, b0, b1, y, wall.face, out, self.trim,
                              returns=(corners[0] * (b0 == a0), corners[1] * (b1 == a1)))

    def build(self):
        for side in self.faces:
            self.build_side(side)
        t = self.thick
        x0, x1 = (self.x0 + t if "W" in self.faces else self.x0), (self.x1 - t if "E" in self.faces else self.x1)
        z0, z1 = (self.z0 + t if "N" in self.faces else self.z0), (self.z1 - t if "S" in self.faces else self.z1)
        if self.roof:
            S.sheet_floor(x0, x1, z0, z1, self.roof_y, "roof_earth", self.roof_holes, seed=self.seed, sand=0.4, step=3.0)
            clip(x0, x1, self.roof_y - 0.25, self.roof_y, z0, z1)
        if not self.ceil:
            # A solid mass: one block of collision behind the walls.
            clip(self.x0, self.x1, self.base, self.roof_y, self.z0, self.z1, self.surface)


def emit(wall, solid, roof_y):
    """A solid mass's walls need no inside skin below its roof."""
    if not solid:
        wall.emit()
        return
    wall.inner, wall.back = None, False
    wall.emit()
    rear = S.Sheet(wall.look, wall._shade(roof_y), chunk=wall.chunk)
    wall._skin(rear, wall.thick, -1, wall.a0, wall.a1, roof_y, wall.y1, [], wall.crest if wall.rough else None)
    rear.emit()


# --- Joinery and ironwork, in a wall's own space ---------------------------------------------
def surround(wall, hole, look, sill=True, width=0.13):
    """A plain raised surround with a projecting sill."""
    d = {"detail": True, "bevel": 0.01}
    if hole.arch:
        S.arch_trim(wall.axis, hole, wall.face, wall.out, look, 0.14, 0.035, detail=True)
    else:
        wall.box(hole.a0 - width, hole.a1 + width, hole.y1, hole.y1 + width * 1.3, -0.045, 0.02, look, sight=False, **d)
        for a, b in ((hole.a0 - width, hole.a0), (hole.a1, hole.a1 + width)):
            wall.box(a, b, hole.y0, hole.y1, -0.03, 0.02, look, sight=False, **d)
    if sill:
        wall.box(hole.a0 - 0.2, hole.a1 + 0.2, hole.y0 - 0.1, hole.y0, -0.12, 0.05, look, sight=False, bevel=0.015)


def shutter_leaf(wall, a, b, y0, y1, d, look):
    """One louvred leaf from a to b, its face `d` deep in the wall (negative:
    proud of it)."""
    a, b = min(a, b) + 0.01, max(a, b) - 0.01
    f, back = d - 0.045, d
    kw = {"detail": True, "sight": False}
    s = 0.07
    for p, q in ((a, a + s), (b - s, b)):
        wall.box(p, q, y0 + 0.01, y1 - 0.01, f, back, look, bevel=0.006, **kw)
    ym = (y0 + y1) / 2
    for p, q in ((y0 + 0.01, y0 + 0.1), (ym - 0.045, ym + 0.045), (y1 - 0.09, y1 - 0.01)):
        wall.box(a + s, b - s, p, q, f, back, look + "_h", **kw)
    if d < 0:
        wall.box(a + s, b - s, y0 + 0.05, y1 - 0.05, back - 0.012, back, look, **kw)
    for lo, hi in ((y0 + 0.1, ym - 0.045), (ym + 0.045, y1 - 0.09)):
        n = max(2, int((hi - lo) / 0.075))
        for k in range(n):
            y = lo + (hi - lo) * (k + 0.5) / n
            wall.box(a + s, b - s, y - 0.014, y + 0.02, f + 0.012, back, look + "_h", faces=_front(wall), **kw)


def _front(wall):
    """The faces of a small box on a wall that can be seen: not its back."""
    side = ("z-" if wall.out > 0 else "z+") if wall.axis == "x" else ("x-" if wall.out > 0 else "x+")
    return tuple(f for f in ("x-", "x+", "y-", "top", "z-", "z+") if f != side)


def window_bars(wall, hole, look):
    """A casement's frame and glazing bars in front of a dark room."""
    kw = {"detail": True, "sight": False}
    d0, d1 = 0.14, 0.18
    mid = hole.mid
    for a, b in ((hole.a0, hole.a0 + 0.05), (mid - 0.03, mid + 0.03), (hole.a1 - 0.05, hole.a1)):
        wall.box(a, b, hole.y0, hole.y1, d0, d1, look, **kw)
    for y in (hole.y0, hole.y0 + (hole.y1 - hole.y0) * 0.62, hole.y1 - 0.05):
        wall.box(hole.a0, hole.a1, y, y + 0.05, d0, d1, look + "_h", **kw)


def grille(wall, hole, look="st_iron", d=-0.02):
    """Square iron bars let into the reveal, with a ring course in the middle."""
    n = max(3, round((hole.a1 - hole.a0) / 0.13))
    top = {}
    for k in range(1, n):
        a = hole.a0 + (hole.a1 - hole.a0) * k / n
        y1 = hole.y1
        if hole.arch:
            r = (hole.a1 - hole.a0) / 2
            y1 = hole.spring + hole.arch * (1 - ((a - hole.mid) / r) ** 2) ** 0.5
        top[k] = y1
        tube([wall.p(a, hole.y0, 0.1), wall.p(a, y1, 0.1)], 0.009, look, sides=4)
    for y in (hole.y0 + 0.12, (hole.y0 + hole.spring) / 2, hole.spring - 0.06):
        wall.box(hole.a0, hole.a1, y - 0.012, y + 0.012, 0.085, 0.115, look, detail=True, sight=False)


def vent_blocks(wall, hole):
    """A little pierced block: a cross of clay in the opening."""
    m, ym = hole.mid, (hole.y0 + hole.y1) / 2
    kw = {"detail": True, "sight": False}
    wall.box(m - 0.03, m + 0.03, hole.y0, hole.y1, 0.03, 0.12, "clay_pale", **kw)
    wall.box(hole.a0, hole.a1, ym - 0.03, ym + 0.03, 0.03, 0.12, "clay_pale", **kw)


def roll_shutter(wall, hole):
    """A shop's steel roller shutter: ribs, guides, a bottom rail, and its box."""
    look = hole.back
    kw = {"detail": True, "sight": False}
    n = int((hole.y1 - hole.y0 - 0.3) / 0.11)
    for k in range(n):
        y = hole.y0 + 0.1 + k * 0.11
        wall.box(hole.a0 + 0.05, hole.a1 - 0.05, y, y + 0.07, 0.205, 0.24, look, faces=_front(wall), bevel=0.0, **kw)
    wall.box(hole.a0 + 0.04, hole.a1 - 0.04, hole.y0, hole.y0 + 0.09, 0.17, 0.24, "st_iron", **kw)
    for a, b in ((hole.a0, hole.a0 + 0.06), (hole.a1 - 0.06, hole.a1)):
        wall.box(a, b, hole.y0, hole.y1, 0.15, 0.24, "st_grey", **kw)
    wall.box(hole.a0, hole.a1, hole.y1 - 0.22, hole.y1, 0.06, 0.24, "st_grey", bevel=0.01, **kw)


def plank_door(wall, hole, look):
    """A two-leaf timber door: planks, ledges with studs, a ring pull."""
    kw = {"detail": True, "sight": False}
    n = 8
    w = (hole.a1 - hole.a0) / n
    for k in range(n):
        a = hole.a0 + w * k
        top = hole.spring
        if hole.arch:
            m = a + w / 2 - hole.mid
            r = (hole.a1 - hole.a0) / 2
            top = hole.spring + hole.arch * max(0.0, 1 - (m / r) ** 2) ** 0.5 - 0.02
        gap = 0.012 if k == n // 2 else 0.004
        wall.box(a + gap, a + w - 0.004, hole.y0, top, 0.255, 0.3, look, faces=_front(wall), **kw)
    for y in (hole.y0 + 0.2, hole.y0 + 1.05, hole.spring - 0.15):
        wall.box(hole.a0 + 0.03, hole.a1 - 0.03, y, y + 0.12, 0.235, 0.262, look + "_h", bevel=0.006, **kw)
        for k in range(8):
            a = hole.a0 + 0.1 + (hole.a1 - hole.a0 - 0.2) * k / 7
            wall.box(a - 0.018, a + 0.018, y + 0.042, y + 0.078, 0.222, 0.24, "nail_iron", **kw)


def raise_all():
    for b in BUILDINGS:
        b.build()


__all__ = ["Building", "Hole", "BUILDINGS", "raise_all", "deco"]
