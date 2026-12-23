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

import math
import random

import saffron_masonry as S
from saffron_masonry import Hole, blind
from slamcity_layout import clip, deco, place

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
                 thick=T, base=0.0, chunk=None, roof_holes=(), shape=None, stones=None, quoins="", vigas=None, under=None,
                 surrounds=("stone", "band", "timber"), crown=None):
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
        # The house's own manner: the heads of its openings, the stones round
        # them, its corners, and what shows where the plaster has gone.
        style = random.Random(seed * 104729)
        self.shape = shape or style.choice(("flat", "flat", "round", "pointed", "horseshoe_pointed"))
        self.stones = stones or style.choice(("plain", "pale", "pale", "mixed", "ablaq"))
        self.quoins = style.choice((None, None, "plain", "pale", "mixed", "brick")) if quoins == "" else quoins
        self.vigas = style.random() < 0.3 if vigas is None else vigas
        self.under = under or style.choice(("brick_mud", "brick_mud", "brick_burnt", "fieldstone"))
        self.surrounds, self.crown = surrounds, crown
        if crown:
            self.rough = 0.0
        self.taken: dict[str, list] = {}
        for holes in self.open.values():
            for h in holes:
                if h.arch > 0.3 and self.shape != "flat":
                    h.shape(self.shape)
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
            if kind in ("oriel", "balcony"):
                half = 1.25
                self.taken.setdefault(side, []).append((c - half, c + half, storey - 0.8, storey + 3.0))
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
        if self.crown:
            self._crown(wall, side, hidden)
        self._wear(wall, side, hidden)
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
                half = {"shop": 1.35, "vent": 0.3, "oriel": 1.15, "balcony": 1.0}.get(kind, 0.75) + 0.3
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
                if any(p0 - half < c < p1 + half and y0 < floor + 2.6 and y1 > floor for p0, p1, y0, y1 in self.taken.get(side, ())):
                    continue
                if floor + 3.0 > self.top:
                    continue
                out.append((c, floor, kind))
        return out

    # --- What a bay gets -----------------------------------------------------------------
    def _bay(self, kind, c, floor):
        """(hole, dress) for a bay: the opening to cut, and what to stand in it
        once the wall is up. Joinery, ironwork, and stone come from the model
        library (tools/saffron_models.py), which brings its own reveals."""
        rng, wood = self.rng, self.wood
        y = floor + (1.2 if floor < 0.5 else 1.0)
        shape = self.shape if floor > 0.5 or kind == "door" else "flat"
        seed = rng.randrange(9999)
        surround_ = {"flat": rng.choice(self.surrounds)}.get(shape, "stone")
        if kind in ("shutter", "ajar", "grille", "board"):
            w = rng.choice((0.9, 1.0, 1.1))
            h = 1.55 if floor > 0.5 else 1.3
            params = {"w": w, "h": h, "kind": shape, "look": self.look, "surround": surround_, "stones": self.stones, "seed": seed,
                      "color": wood, "state": "closed"}
            if kind == "ajar":
                params["state"] = rng.choices(("ajar", "open", "broken"), (4, 4, 1))[0]
                params["hood"] = shape == "flat" and rng.random() < 0.3
            elif kind == "grille":
                params.update(state="none", grille=rng.choice(("bars", "belly", "lattice")))
            elif floor < 0.5:
                params["style"] = "board"
            return raw(c, w, y, h, shape), lambda wall: stand(wall, "saf_window", c, y, **params)
        if kind == "vent":
            y0 = floor + 2.3
            hole = blind(c - 0.17, c + 0.17, y0, y0 + 0.34, depth=0.3)
            return hole, lambda wall: vent_blocks(wall, hole)
        if kind == "shop":
            w = rng.choice((2.3, 2.5))
            params = {"w": w, "h": 2.6, "look": self.look, "seed": seed, "state": rng.choices(("closed", "bent"), (4, 1))[0],
                      "color": rng.choice(("st_shutter", "st_shutter_blue", "st_shutter_green", "st_shutter_red"))}
            return raw(c, w, 0.0, 2.6), lambda wall: stand(wall, "saf_roll_shutter", c, 0.0, **params)
        if kind == "door":
            w = 1.35
            h = 2.6 if shape != "flat" else 2.35
            params = {"w": w, "h": h, "kind": shape, "look": self.look, "color": wood, "stones": self.stones, "seed": seed,
                      "surround": rng.choice(("stone", "stone", "tile")), "style": rng.choice(("studded", "panel", "plank"))}
            return raw(c, w, 0.0, h, shape), lambda wall: stand(wall, "saf_door", c, 0.0, **params)
        if kind == "blocked":
            w, h = 1.1, 1.5
            hole = blind(c - w / 2, c + w / 2, y, y + h, depth=0.12, back="brick_mud")
            return hole, lambda wall: surround(wall, hole, self.trim, sill=True)
        if kind == "oriel":  # a carved timber bay over the street, on the wall
            w = 2.2 if self.bay > 2.8 else 1.7

            def dress(wall):
                stand(wall, "saf_mashrabiya", c, floor + 0.2, w=w, h=2.45, d=0.75, seed=seed,
                      color=rng.choice(("tb_walnut", "tb_dark", wood)))
                wall.box(c - w / 2, c + w / 2, floor + 0.05, floor + 2.7, -0.75, 0.0, None, "wood")
            return None, dress
        if kind == "balcony":
            w, h = 1.05, 2.2
            params = {"w": w, "h": h, "kind": shape, "look": self.look, "surround": surround_, "stones": self.stones, "seed": seed,
                      "color": wood, "state": rng.choice(("open", "ajar")), "sill": False}

            def dress(wall):
                stand(wall, "saf_window", c, floor + 0.12, **params)
                stand(wall, "saf_iron_balcony", c, floor + 0.12, w=1.9, d=0.8, seed=seed)
                wall.box(c - 0.95, c + 0.95, floor - 0.02, floor + 1.1, -0.8, 0.0, None, "metal")
            return raw(c, w, floor + 0.12, h, shape), dress
        raise ValueError(kind)

    def _crown(self, wall, side, hidden):
        """A worked parapet on top of the wall: steps, crenels, or waves."""
        import slamcity_layout as K
        spans = [self.span(side)]
        for h in hidden:
            if h[3] > self.top - 0.5:
                spans = K._subtract(spans, h[0], h[1])
        for a0, a1 in spans:
            if a1 - a0 > 0.8:
                stand(wall, "saf_parapet", (a0 + a1) / 2, self.top - 0.02, length=round(a1 - a0, 2), h=0.75, kind=self.crown,
                      look=self.look, seed=self.rng.randrange(9999))

    def _wear(self, wall, side, hidden):
        """What the years did to a wall: plaster off in patches, beam ends,
        and rain spouts with the stain under them."""
        rng = self.rng
        a0, a1 = self.span(side)
        top = self.roof_y - 0.35

        def clear_of(c, y, half, tall, pad=0.25):
            if any(h.a0 - h.swell - pad < c + half and c - half < h.a1 + h.swell + pad and h.y0 - pad < y + tall and y - tall < h.y1 + pad + 0.2
                   for h in wall.holes):
                return False
            if any(b0 - pad < c + half and c - half < b1 + pad and y0 < y + tall and y - tall < y1 for b0, b1, y0, y1 in self.taken.get(side, ())):
                return False
            return not any(h[0] - pad < c + half and c - half < h[1] + pad and h[3] > y - tall for h in hidden)

        want = round((a1 - a0) * self.damage / 2.2)
        for _ in range(want * 6):
            if want <= 0:
                break
            w, h = rng.uniform(0.7, 2.0), rng.uniform(0.5, 1.1)
            c, y = rng.uniform(a0 + 0.6 + w / 2, max(a0 + 0.7 + w / 2, a1 - 0.6 - w / 2)), rng.uniform(1.3 if self.dado else 0.7, max(1.5, top - 0.5))
            if any(abs(y - f) < h / 2 + 0.2 for f in self.storeys) or c + w / 2 > a1 - 0.3 or not clear_of(c, y, w / 2, h / 2, 0.32):
                continue
            stand(wall, "saf_brick_patch", c, y, w=round(w, 2), h=round(h, 2), look=self.look, under=self.under, seed=rng.randrange(9999))
            self.taken.setdefault(side, []).append((c - w / 2, c + w / 2, y - h / 2, y + h / 2))
            want -= 1
        if self.vigas and a1 - a0 > 3.0:
            runs = [(a0 + 0.5, a1 - 0.5)]
            import slamcity_layout as K
            for h in hidden:
                if h[3] > top - 0.6:
                    runs = K._subtract(runs, h[0] - 0.3, h[1] + 0.3)
            for r0, r1 in runs:
                if r1 - r0 > 1.5:
                    stand(wall, "saf_vigas", (r0 + r1) / 2, top - 0.15, length=round(r1 - r0, 1), seed=rng.randrange(9999))
        for k in range(max(1, round((a1 - a0) / 6.5))):
            c = a0 + (a1 - a0) * (k + rng.uniform(0.3, 0.7)) / max(1, round((a1 - a0) / 6.5))
            if self.roof and not any(h[0] - 0.4 < c < h[1] + 0.4 and h[3] > top for h in hidden) and clear_of(c, top - 0.4, 0.2, 0.6, 0.05):
                stand(wall, "saf_rain_spout", c, self.roof_y + 0.16, d=-0.03, kind=rng.choice(("timber", "clay", "stone")), seed=rng.randrange(999))

    def corners(self):
        """Stone or broken plaster up the building's outside corners."""
        turn = {("E", "S"): 0.0, ("E", "N"): math.pi / 2, ("W", "N"): math.pi, ("W", "S"): -math.pi / 2}
        for (sx, sz), yaw in turn.items():
            if sx not in self.faces or sz not in self.faces:
                continue
            x, z = self.face(sx), self.face(sz)
            if any(h[0] < x < h[1] or abs(h[0] - x) < 0.02 or abs(h[1] - x) < 0.02 for h in self.hidden(sz) if h[3] > 2.0) or any(
                    h[0] < z < h[1] or abs(h[0] - z) < 0.02 or abs(h[1] - z) < 0.02 for h in self.hidden(sx) if h[3] > 2.0):
                continue
            place("saf_corner_strip", x, self.base, z, yaw, h=round(self.roof_y - 0.15 - self.base, 2), look=self.look,
                  stones=self.quoins, seed=self.rng.randrange(9999), chunk=self.chunk)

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
        self.corners()
        t = self.thick
        x0, x1 = (self.x0 + t if "W" in self.faces else self.x0), (self.x1 - t if "E" in self.faces else self.x1)
        z0, z1 = (self.z0 + t if "N" in self.faces else self.z0), (self.z1 - t if "S" in self.faces else self.z1)
        if self.roof:
            S.sheet_floor(x0, x1, z0, z1, self.roof_y, "roof_earth", self.roof_holes, seed=self.seed, sand=0.4, step=3.0)
            clip(x0, x1, self.roof_y - 0.25, self.roof_y, z0, z1)
        if not self.ceil:
            # A solid mass: one block of collision behind the walls.
            clip(self.x0, self.x1, self.base, self.roof_y, self.z0, self.z1, self.surface)


def raw(c, w, y, h, shape="flat"):
    """A hole for a model that brings its own reveal and back."""
    return blind(c - w / 2, c + w / 2, y, y + h, kind=shape, raw=True)


YAW = {("x", 1): 0.0, ("x", -1): math.pi, ("z", 1): math.pi / 2, ("z", -1): -math.pi / 2}


def stand(wall, model, a, y, d=0.0, **params):
    """A library model on a wall's outer face (d: how deep in it), its front
    the way the wall looks."""
    x, y, z = wall.p(a, y, d)
    place(model, x, y, z, YAW[(wall.axis, wall.out)], chunk=wall.chunk, **params)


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


def vent_blocks(wall, hole):
    """A little pierced block: a cross of clay in the opening."""
    m, ym = hole.mid, (hole.y0 + hole.y1) / 2
    kw = {"detail": True, "sight": False}
    wall.box(m - 0.03, m + 0.03, hole.y0, hole.y1, 0.03, 0.12, "clay_pale", **kw)
    wall.box(hole.a0, hole.a1, ym - 0.03, ym + 0.03, 0.03, 0.12, "clay_pale", **kw)


def raise_all():
    for b in BUILDINGS:
        b.build()


__all__ = ["Building", "Hole", "BUILDINGS", "raise_all", "deco"]
