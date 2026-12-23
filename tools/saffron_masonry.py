"""Saffron's masonry kit: thick plastered walls with arches, reveals, chipped
corners and uneven tops, floors, roofs, stairs, and the pieces that give a
facade its depth.

It builds on the shared generator kit (tools/slamcity_layout.py): everything
lands in the same output lists (COLLIDERS, PARTS, PLACED, SIGHT, ...), but
where that kit's walls are stacks of boxes, a wall here is one mesh, so it
bakes without seams, has no hidden faces to waste lightmap on, and can carry
wear per vertex:

- a part of kind "mesh" has explicit `verts` and `faces`, and optionally
  `mix` ((r, g, b, weight, roughness scale) per vertex, blended into the
  look's tint as the map builder's `shade` does) and `wear` ((damage, dust)
  per vertex, written to the UVs, which plaster and paving read:
  shaders/saffron_layers.gdshader).

Walls are described by the plane of their outer face. `axis` "x": the wall
runs along x and its face is at z = `face`; "z": along z, at x = `face`.
`out` is +1 or -1, the way the face looks. No dependencies, so Blender's
Python can import it.
"""

from __future__ import annotations

import math
import random

import slamcity_layout as K
from slamcity_layout import COLLIDERS, PARTS, SIGHT, clip, deco, solid, tube

PI = math.pi
STREET = K.STREET
WALK = K.WALK
THICK = 0.5  # outside walls: thick masonry, so every opening has a deep reveal
CHAMFER = 0.045  # the worn arris down every outside corner


# --- Noise --------------------------------------------------------------------------
def _hash(i, j, seed):
    n = (i * 374761393 + j * 668265263 + seed * 1442695040) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def noise(u, v, seed=0):
    """Smooth value noise in 0..1, one cell a unit."""
    i, j = math.floor(u), math.floor(v)
    f, g = u - i, v - j
    f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g)
    a = _hash(i, j, seed) * (1 - f) + _hash(i + 1, j, seed) * f
    b = _hash(i, j + 1, seed) * (1 - f) + _hash(i + 1, j + 1, seed) * f
    return a * (1 - g) + b * g


# --- Meshes ----------------------------------------------------------------------------
def mesh(look, verts, faces, mix=None, wear=None, detail=False, smooth=False, chunk=None, stain=False):
    part = {"kind": "mesh", "look": look, "verts": [tuple(v) for v in verts], "faces": [tuple(f) for f in faces]}
    if mix:
        part["mix"] = [tuple(m) for m in mix]
    if wear:
        part["wear"] = [tuple(w) for w in wear]
    for key, value in (("detail", detail), ("smooth", smooth), ("chunk", chunk), ("stain", stain)):
        if value:
            part[key] = value
    PARTS.append(part)


class Sheet:
    """Collects one mesh: vertices shared by position, faces wound to look
    along a given normal."""

    def __init__(self, look, shade=None, **kw):
        self.look, self.shade, self.kw = look, shade, kw
        self.verts, self.index, self.faces = [], {}, []
        self.mix, self.wear = [], []

    def v(self, p, key=0):
        k = (round(p[0], 4), round(p[1], 4), round(p[2], 4), key)
        if k not in self.index:
            self.index[k] = len(self.verts)
            self.verts.append((k[0], k[1], k[2]))
            if self.shade:
                m, w = self.shade(p, key)
                self.mix.append(m)
                self.wear.append(w)
        return self.index[k]

    def face(self, points, normal, key=0):
        ids = []
        for p in points:
            i = self.v(p, key)
            if i not in ids:
                ids.append(i)
        if len(ids) < 3:
            return
        nx = ny = nz = 0.0
        for a, b in zip(ids, ids[1:] + ids[:1]):
            (x0, y0, z0), (x1, y1, z1) = self.verts[a], self.verts[b]
            nx += (y0 - y1) * (z0 + z1)
            ny += (z0 - z1) * (x0 + x1)
            nz += (x0 - x1) * (y0 + y1)
        if abs(nx) + abs(ny) + abs(nz) < 1e-7:
            return
        if nx * normal[0] + ny * normal[1] + nz * normal[2] < 0:
            ids.reverse()
        self.faces.append(tuple(ids))

    def emit(self):
        if self.faces:
            mesh(self.look, self.verts, self.faces, self.mix or None, self.wear or None, **self.kw)


# --- Openings -----------------------------------------------------------------------------
def arch_curve(kind, w, h, n=18):
    """The edge of an opening `w` wide and `h` high at the crown, from its left
    springing over to its right: [(x, y), ...]. The same curves as the models'
    (tools/saffron_arch.py `arch_curve`), which needs Blender: a model of that
    kind and size drops into the hole. A horseshoe swells past its jambs."""
    hw = w / 2
    if kind == "round":
        return [(-math.cos(PI * i / n) * hw, h - hw + math.sin(PI * i / n) * hw) for i in range(n + 1)]
    bulge = 1.13 if kind.startswith("horseshoe") else 1.0
    e = {"pointed": 0.26, "horseshoe": 0.0, "horseshoe_pointed": 0.12}[kind] * w
    rad = hw * bulge + e
    yc = h - math.sqrt(max(1e-9, rad * rad - e * e))
    low = math.acos(max(-1.0, min(1.0, (hw + e) / rad)))
    top = math.acos(e / rad)
    left = []
    for i in range(n // 2 + 1):
        a = -low + (top + low) * i / (n // 2)
        left.append((e - math.cos(a) * rad, yc + math.sin(a) * rad))
    return left + [(-x, y) for x, y in reversed(left[:-1])]


class Hole:
    """An opening in a wall, a0..a1 along it and y0..y1 up it. `open` ones go
    through (doors, windows you fight through); the rest are recesses `depth`
    deep with a back in the look `back`. `arch`: 0 for a flat head, else the
    rise of the arch over its springing, in metres (half the width for a round
    one); or `kind`, one of `arch_curve`'s, which sets the rise itself. `raw`:
    cut the hole only, for a model that brings its own reveal."""

    def __init__(self, a0, a1, y0, y1, open=True, arch=0.0, depth=0.22, back="v_dark", reveal=None, tag="", kind=None,
                 raw=False):
        self.a0, self.a1, self.y0, self.y1 = a0, a1, y0, y1
        self.open, self.depth, self.back, self.reveal, self.tag = open, depth, back, reveal, tag
        self.kind, self.raw = None, raw
        self.arch = min(arch, (a1 - a0) / 2 * 1.35, y1 - y0 - 0.05) if arch else 0.0
        self.shape(kind)

    def shape(self, kind):
        """Give the hole one of `arch_curve`'s heads, keeping its size."""
        if kind and kind != "flat":
            self.kind = kind
            self.arch = self.y1 - self.y0 - arch_curve(kind, self.a1 - self.a0, self.y1 - self.y0)[0][1]

    @property
    def swell(self):
        """How far the head is wider than the jambs, a side."""
        return -min(p[0] - self.a0 for p in self.curve(20)) if self.kind and self.kind.startswith("horseshoe") else 0.0

    @property
    def spring(self):
        return self.y1 - self.arch

    @property
    def mid(self):
        return (self.a0 + self.a1) / 2

    def curve(self, n=10):
        """The arch from the left springing to the right, as (a, y)."""
        if self.kind:
            n = max(n, 14)
            return [(self.mid + x, self.y0 + y) for x, y in arch_curve(self.kind, self.a1 - self.a0, self.y1 - self.y0, n - n % 2)]
        r = (self.a1 - self.a0) / 2
        out = []
        for i in range(n + 1):
            t = PI - PI * i / n
            if self.arch > r * 1.02:  # a pointed arch: two arcs that meet at the crown
                s = -math.cos(t)
                k = (self.arch ** 2 + r ** 2) / (2 * r)
                y = math.sqrt(max(k * k - (abs(s) * r + k - r) ** 2, 0.0))
                out.append((self.mid + s * r, self.spring + min(y, self.arch)))
            else:
                out.append((self.mid + math.cos(t) * r, self.spring + math.sin(t) * self.arch))
        return out


def door(a0, a1, y1=2.4, arch=0.0, y0=0.0, **kw):
    return Hole(a0, a1, y0, y1, True, arch, **kw)


def window(a0, a1, y0, y1, arch=0.0, **kw):
    return Hole(a0, a1, y0, y1, True, arch, **kw)


def blind(a0, a1, y0, y1, arch=0.0, depth=0.22, back="v_dark", **kw):
    return Hole(a0, a1, y0, y1, False, arch, depth, back, **kw)


def _cuts(lo, hi, marks, step):
    """Marks in lo..hi, with nothing more than about `step` between them."""
    marks = sorted({lo, hi, *[m for m in marks if lo < m < hi]})
    out = [marks[0]]
    for m in marks[1:]:
        if m - out[-1] < 1e-4:
            continue
        n = max(1, math.ceil((m - out[-1]) / step - 0.25))
        a = out[-1]
        out += [a + (m - a) * i / n for i in range(1, n + 1)]
    return out


DUST = (0.62, 0.5, 0.36)  # blown sand and dust
SOOT = (0.12, 0.1, 0.09)
DAMP = (0.3, 0.24, 0.18)


class Wall:
    """One thick wall. Build it, then `emit`."""

    def __init__(self, axis, a0, a1, y0, y1, face, out, look, thick=THICK, holes=(), inner=None, inner_span=None,
                 inner_top=None, surface="concrete", damage=0.3, seed=0, rough=0.05, caps=(True, True), top=True,
                 collide=True, ends=(False, False), detail=False, chunk=None, back=False, hidden=(), skin=None, indoor=False):
        self.axis, self.a0, self.a1, self.y0, self.y1 = axis, a0, a1, y0, y1
        self.face, self.out, self.look, self.thick = face, out, look, thick
        self.holes = [h for h in holes if h]
        self.inner = inner
        self.inner_span = inner_span or (a0, a1)
        self.inner_top = y1 if inner_top is None else inner_top
        self.surface, self.damage, self.seed, self.rough = surface, damage, seed, rough
        self.caps, self.top, self.collide, self.ends = caps, top, collide, ends
        self.detail, self.chunk, self.back = detail, chunk, back
        self.indoor = indoor  # no rain has run down it
        self.hidden = list(hidden)  # (a0, a1, y0, y1) parts of the outer face behind a neighbour
        self.skin = skin or (a0, a1)  # how far the outer face runs (short of a corner the next wall turns)

    # Wall space (a along, y up, d deep from the outer face) to the world.
    def p(self, a, y, d=0.0):
        t = self.face - self.out * d
        return (a, y, t) if self.axis == "x" else (t, y, a)

    def n(self, s=1):
        return (0, 0, self.out * s) if self.axis == "x" else (self.out * s, 0, 0)

    def along(self, s=1):
        return (s, 0, 0) if self.axis == "x" else (0, 0, s)

    def box(self, a0, a1, y0, y1, d0, d1, look=None, surface=None, **kw):
        t0, t1 = sorted((self.face - self.out * d0, self.face - self.out * d1))
        if self.axis == "x":
            K.box(a0, a1, y0, y1, t0, t1, look, surface, **kw)
        else:
            K.box(t0, t1, y0, y1, a0, a1, look, surface, **kw)

    def crest(self, a):
        """The hand-laid top edge: a slow wave with small steps."""
        if not self.rough:
            return self.y1
        # In world space, so the walls of one building agree at its corners.
        u = a + self.face
        w = noise(u * 0.45, self.seed * 3.1, self.seed) - 0.5
        s = noise(u * 1.7, self.seed * 1.7 + 9, self.seed) - 0.5
        return self.y1 + self.rough * (1.3 * w + 0.7 * s)

    def _shade(self, base=0.0):
        """Vertex wear for the outer face: dust splashed up from the street,
        run-off under the coping, soft patches of tone, and how broken the
        plaster is."""
        if self.indoor:
            return self._plain()

        def shade(p, key):
            a = p[0] if self.axis == "x" else p[2]
            y = p[1]
            tone = noise(a * 0.28, y * 0.35 + self.seed, self.seed + 5) - 0.5
            foot = max(0.0, 1.0 - (y - base) / 0.9)
            head = max(0.0, 1.0 - (self.y1 - y) / 0.8)
            streak = max(0.0, noise(a * 1.3, self.seed + 0.5, self.seed + 11) - 0.45) * 1.6
            w = 0.34 * foot * foot + max(0.0, tone) * 0.24
            color = DUST
            if head * streak > w * 0.8:
                color, w = DAMP, min(0.5, head * streak * 0.75)
            elif tone < -0.12:
                color, w = DAMP, w * 0.4 + (-tone - 0.12) * 0.34
            # Plaster fails where water gets at it: the foot, the corners,
            # under the sills and the coping. Out in the wall it holds.
            broken = 0.05 + self.damage * 0.5 * noise(a * 0.22, y * 0.3, self.seed + 2)
            edge = max(0.0, 1.0 - min(a - self.a0, self.a1 - a) / 0.55)
            broken += self.damage * (0.75 * foot + 0.45 * head + 0.7 * edge)
            # Run-off: from the cornice down, and from each sill.
            wet = max(0.0, 1.0 - max(0.0, self.y1 - 1.0 - y) / 1.6) if self.y1 - self.y0 > 3.0 else 0.0
            for hole in self.holes:
                da = max(hole.a0 - a, a - hole.a1, 0.0)
                dy = max(hole.y0 - y, y - hole.y1, 0.0)
                if da + dy < 0.3:
                    broken += self.damage * 0.2
                if da < 0.1 and hole.y0 > self.y0 + 0.6 and y <= hole.y0 + 0.01:
                    under = max(0.0, 1.0 - (hole.y0 - y) / 1.1)
                    broken += self.damage * 0.45 * under
                    wet = max(wet, 0.8 * under)
            return (*color, min(0.6, w), 1.05), (max(0.01, min(1.0, broken)), foot * 0.8 if foot else -wet)
        return shade

    def _plain(self):
        def shade(p, key):
            a = p[0] if self.axis == "x" else p[2]
            y = p[1]
            foot = max(0.0, 1.0 - (y - self.y0) / 0.7)
            tone = noise(a * 0.3, y * 0.4, self.seed + 21) - 0.5
            broken = 0.04 + self.damage * (0.45 * noise(a * 0.3, y * 0.4, self.seed + 31) + 0.35 * foot)
            return (*DAMP, 0.22 * foot * foot + max(0.0, tone) * 0.2, 1.0), (broken, foot * 0.3)
        return shade

    def _skin(self, sheet, d, sgn, a0, a1, y0, y1, holes, crest, marks=(), step=2.4, hidden=()):
        """One face of the wall with its openings cut out."""
        a_marks = [m for h in holes for m in (h.a0, h.a1)] + [h.mid for h in holes if h.arch]
        y_marks = [m for h in holes for m in (h.y0, h.spring, h.y1)]
        swells = {id(h): h.swell for h in holes}
        a_marks += [m for h in holes if swells[id(h)] for m in (h.a0 - swells[id(h)], h.a1 + swells[id(h)])]
        if sgn > 0 and marks:  # where the outer face's wear turns (see _shade)
            a_marks += [a0 + 0.55, a1 - 0.55]
            for h in holes:
                if h.y0 > y0 + 0.6:
                    a_marks += [h.a0 - 0.2, h.a1 + 0.2]
                    y_marks.append(h.y0 - 1.1)
        a_marks += [m for h in hidden for m in h[:2]]
        y_marks += [m for h in hidden for m in h[2:]]
        aa = _cuts(a0, a1, a_marks, step)
        yy = _cuts(y0, y1, [*y_marks, *marks], 1.7)
        normal = self.n(sgn)

        def up(a, y):
            return crest(a) if crest and y >= y1 - 1e-6 else y

        for i in range(len(aa) - 1):
            for j in range(len(yy) - 1):
                p, q, r, s = aa[i], aa[i + 1], yy[j], yy[j + 1]
                am, ym = (p + q) / 2, (r + s) / 2
                if any(h.a0 - (swells[id(h)] if ym > h.spring else 0.0) < am < h.a1 + (swells[id(h)] if ym > h.spring else 0.0)
                       and h.y0 < ym < h.y1 for h in holes):
                    continue
                if any(h[0] < am < h[1] and h[2] < ym < h[3] for h in hidden):
                    continue
                sheet.face([self.p(p, r, d), self.p(q, r, d), self.p(q, up(q, s), d), self.p(p, up(p, s), d)], normal)
        # Over each arch: a fan from the corner above each springing.
        for h in holes:
            if not h.arch or not y0 < h.y1 <= y1 + 1e-6:
                continue
            curve = h.curve()
            half = len(curve) // 2
            sw = swells[id(h)]
            for pts, corner in ((curve[:half + 1], h.a0 - sw), (curve[half:], h.a1 + sw)):
                c = self.p(corner, h.y1, d)
                wide = max(pts, key=lambda q: abs(q[0] - h.mid))[1]  # under the swell, from the corner at the springing
                for (pa, py), (qa, qy) in zip(pts, pts[1:]):
                    low = sw and (py + qy) / 2 < wide
                    sheet.face([self.p(corner, h.spring, d) if low else c, self.p(pa, py, d), self.p(qa, qy, d)], normal)
                if sw:  # up the side, past the swell's widest point
                    sheet.face([c, self.p(corner, h.spring, d), self.p(corner, wide, d)], normal)
                # The jamb between the springing and the head shares the wall's cut.

    def _reveal(self, sheet, h, d0, d1, sill):
        """The sides, head, and sill of an opening."""
        yy = _cuts(h.y0, h.spring, [0.35], 1.7)
        for lo, hi in zip(yy, yy[1:]):
            sheet.face([self.p(h.a0, lo, d0), self.p(h.a0, hi, d0), self.p(h.a0, hi, d1), self.p(h.a0, lo, d1)],
                       self.along(1), 1)
            sheet.face([self.p(h.a1, lo, d0), self.p(h.a1, hi, d0), self.p(h.a1, hi, d1), self.p(h.a1, lo, d1)],
                       self.along(-1), 2)
        if h.arch:
            curve = h.curve()
            for (pa, py), (qa, qy) in zip(curve, curve[1:]):
                na, ny = h.mid - (pa + qa) / 2, h.spring - 0.3 - (py + qy) / 2
                ax = self.along(1)
                sheet.face([self.p(pa, py, d0), self.p(qa, qy, d0), self.p(qa, qy, d1), self.p(pa, py, d1)],
                           (ax[0] * na, ny, ax[2] * na), 3)
        else:
            sheet.face([self.p(h.a0, h.y1, d0), self.p(h.a1, h.y1, d0), self.p(h.a1, h.y1, d1), self.p(h.a0, h.y1, d1)],
                       (0, -1, 0), 3)
        if sill:
            sheet.face([self.p(h.a0, h.y0, d0), self.p(h.a1, h.y0, d0), self.p(h.a1, h.y0, d1), self.p(h.a0, h.y0, d1)],
                       (0, 1, 0), 4)

    def emit(self):
        kw = {"detail": self.detail, "chunk": self.chunk}
        crest = self.crest if self.rough and self.top else None
        c0 = CHAMFER if self.caps[0] else 0.0
        c1 = CHAMFER if self.caps[1] else 0.0
        out = Sheet(self.look, self._shade(self.y0), **kw)
        self._skin(out, 0.0, 1, self.skin[0] + c0, self.skin[1] - c1, self.y0, self.y1, self.holes, crest,
                   (self.y0 + 0.3, self.y0 + 0.9, self.y1 - 2.6, self.y1 - 1.0), hidden=self.hidden)
        # Openings: reveals, and the backs of the blind ones.
        for h in self.holes:
            if h.raw:
                continue
            deep = self.thick if h.open else h.depth
            target = out
            if h.reveal:
                target = Sheet(h.reveal, self._plain(), **kw)
            self._reveal(target, h, 0.0, deep, h.y0 > self.y0 + 0.02)
            if h.reveal:
                target.emit()
            if not h.open:
                self._back(h, kw)
        # The worn arris at each end, then the end itself where it shows.
        yy = _cuts(self.y0, self.y1, (), 1.7)
        for want, end, a, s in ((self.caps[0], self.ends[0], self.a0, 1), (self.caps[1], self.ends[1], self.a1, -1)):
            if not want:
                continue
            ax = self.along(-s)
            n = self.n()
            for lo, hi in zip(yy, yy[1:]):
                top = crest(a) if crest and hi >= self.y1 - 1e-6 else hi
                out.face([self.p(a + s * CHAMFER, lo), self.p(a, lo, CHAMFER), self.p(a, top, CHAMFER),
                          self.p(a + s * CHAMFER, top)], (n[0] + ax[0], 0, n[2] + ax[2]), 5)
                if end:
                    out.face([self.p(a, lo, CHAMFER), self.p(a, lo, self.thick), self.p(a, top, self.thick),
                              self.p(a, top, CHAMFER)], ax, 6)
        if self.top:
            self._cap(out, crest)
        out.emit()
        if self.inner:
            i0, i1 = self.inner_span
            skin = Sheet(self.inner, self._plain(), **kw)
            holes = [h for h in self.holes if h.open]
            self._skin(skin, self.thick, -1, i0, i1, self.y0, self.inner_top, holes, None)
            skin.emit()
            if self.inner_top < self.y1 - 0.05 and self.back:
                rear = Sheet(self.look, self._shade(self.inner_top), **kw)
                self._skin(rear, self.thick, -1, self.a0, self.a1, self.inner_top, self.y1, holes, crest)
                rear.emit()
        elif self.back:
            rear = Sheet(self.look, self._shade(self.y0), **kw)
            self._skin(rear, self.thick, -1, self.a0, self.a1, self.y0, self.y1, [h for h in self.holes if h.open], crest)
            rear.emit()
        if self.collide:
            self.collision()

    def _back(self, h, kw):
        back = Sheet(h.back, None, **kw)
        pts = [(h.a0, h.y0), (h.a1, h.y0)] + (list(reversed(h.curve())) if h.arch else [(h.a1, h.y1), (h.a0, h.y1)])
        if h.arch:
            c = (h.mid, h.spring - 0.01)
            for (pa, py), (qa, qy) in zip(pts, pts[1:] + pts[:1]):
                back.face([self.p(*c, h.depth), self.p(pa, py, h.depth), self.p(qa, qy, h.depth)], self.n())
        else:
            back.face([self.p(a, y, h.depth) for a, y in pts], self.n())
        back.emit()

    def _cap(self, sheet, crest):
        """The wall's top: rounded arrises over a slightly crowned bed."""
        aa = _cuts(self.a0, self.a1, (), 1.2)
        up = crest or (lambda a: self.y1)
        r = min(0.05, self.thick * 0.25)
        for a, b in zip(aa, aa[1:]):
            rows = []
            for q in (a, b):
                y = up(q)
                rows.append([self.p(q, y, 0.0), self.p(q, y + r * 0.7, r), self.p(q, y + r * 0.7, self.thick - r),
                             self.p(q, y, self.thick)])
            for k in range(3):
                sheet.face([rows[0][k], rows[1][k], rows[1][k + 1], rows[0][k + 1]], (0, 1, 0), 7)

    def collision(self):
        """Boxes round the open holes (an arch's shoulders as two steps)."""
        holes = [h for h in self.holes if h.open]
        cuts = sorted({self.a0, self.a1, *[m for h in holes for m in (h.a0, h.a1)]})
        runs = []
        for a, b in zip(cuts, cuts[1:]):
            if b - a < 1e-5:
                continue
            mid = (a + b) / 2
            spans = [(self.y0, self.y1)]
            for h in holes:
                if h.a0 < mid < h.a1:
                    spans = K._subtract(spans, h.y0, h.y1)
            if runs and runs[-1][2] == spans and abs(runs[-1][1] - a) < 1e-6:
                runs[-1][1] = b
            else:
                runs.append([a, b, spans])
        for a, b, spans in runs:
            for lo, hi in spans:
                if hi - lo > 1e-3:
                    self.box(a, b, lo, hi, 0.0, self.thick, None, self.surface)
        for h in holes:
            if h.arch > 0.25:
                r = (h.a1 - h.a0) / 2
                for f in (0.12, 0.4):  # the shoulders' width, as a share of half the opening
                    y = h.spring + h.arch * math.sqrt(max(0.0, 1.0 - (1.0 - f) ** 2))
                    if h.kind:
                        y = max(q for a, q in h.curve(24) if a <= h.a0 + r * f + 1e-6)
                    for a, b in ((h.a0, h.a0 + r * f), (h.a1 - r * f, h.a1)):
                        self.box(a, b, y, h.y1, 0.0, self.thick, None, self.surface)


def wall(*args, **kw):
    w = Wall(*args, **kw)
    w.emit()
    return w


# --- Floors, roofs, ground -------------------------------------------------------------------
def _pieces(rect, holes):
    """A rectangle (x0, x1, z0, z1) less rectangular holes, as rectangles."""
    pieces = [rect]
    for h in holes:
        cut = []
        for a0, a1, b0, b1 in pieces:
            if h[1] <= a0 or h[0] >= a1 or h[3] <= b0 or h[2] >= b1:
                cut.append((a0, a1, b0, b1))
                continue
            if h[0] > a0:
                cut.append((a0, h[0], b0, b1))
            if h[1] < a1:
                cut.append((h[1], a1, b0, b1))
            lo, hi = max(a0, h[0]), min(a1, h[1])
            if h[2] > b0:
                cut.append((lo, hi, b0, h[2]))
            if h[3] < b1:
                cut.append((lo, hi, h[3], b1))
        pieces = cut
    return pieces


def sheet_floor(x0, x1, z0, z1, y, look, holes=(), up=1, step=3.0, shade=None, seed=0, sand=0.0, **kw):
    """A horizontal surface: one mesh on a shared grid, holes left out, with
    soft patches of tone and (as wear.y) how much sand lies on it."""

    def tone(p, key):
        t = noise(p[0] * 0.23, p[2] * 0.23, seed + 31) - 0.5
        s = sand * (0.5 + 1.1 * noise(p[0] * 0.17 + 7, p[2] * 0.17, seed + 33))
        if shade:
            s += shade(p)
        return (*(DUST if t > 0 else DAMP), min(0.5, abs(t) * 0.42), 1.0), (0.0, max(0.0, min(1.0, s)))

    sheet = Sheet(look, tone, **kw)
    xx = _cuts(x0, x1, [m for h in holes for m in h[:2]], step)
    zz = _cuts(z0, z1, [m for h in holes for m in h[2:]], step)
    for a, b in zip(xx, xx[1:]):
        for c, d in zip(zz, zz[1:]):
            if any(h[0] < (a + b) / 2 < h[1] and h[2] < (c + d) / 2 < h[3] for h in holes):
                continue
            sheet.face([(a, y, c), (b, y, c), (b, y, d), (a, y, d)], (0, up, 0))
    sheet.emit()


def room_floor(x0, x1, z0, z1, look, y=WALK, surface="concrete", seed=0, sand=0.0):
    """A ground floor: a raised slab."""
    clip(x0, x1, STREET - 0.5, y, z0, z1, surface, sight=False)
    sheet_floor(x0, x1, z0, z1, y, look, seed=seed, sand=sand, step=2.5)


def slab(x0, x1, z0, z1, y, thick=0.25, top="cement_tile", under="pl_chalk", holes=(), seed=0, edge="stone_worn",
         sand=0.0, collide=True, surface="concrete", rim=()):
    """A floor between storeys, or a roof: its top at `y`, a ceiling below it,
    and finished edges round its holes and along the sides named in `rim`."""
    sheet_floor(x0, x1, z0, z1, y, top, holes, seed=seed, sand=sand, step=2.5)
    if under:
        sheet_floor(x0, x1, z0, z1, y - thick, under, holes, up=-1, seed=seed + 1, step=2.5)
    if collide:
        for a0, a1, b0, b1 in _pieces((x0, x1, z0, z1), holes):
            solid(a0, a1, y - thick, y, b0, b1, None, surface)
    for h in holes:
        for a0, a1, b0, b1 in ((h[0], h[1], h[2] - 0.04, h[2]), (h[0], h[1], h[3], h[3] + 0.04),
                               (h[0] - 0.04, h[0], h[2], h[3]), (h[1], h[1] + 0.04, h[2], h[3])):
            if a0 >= x0 - 1e-6 and a1 <= x1 + 1e-6 and b0 >= z0 - 1e-6 and b1 <= z1 + 1e-6:
                deco(a0, a1, y - thick, y + 0.005, b0, b1, edge)
    for side in rim:
        a0, a1, b0, b1 = {"N": (x0, x1, z0 - 0.05, z0), "S": (x0, x1, z1, z1 + 0.05),
                          "W": (x0 - 0.05, x0, z0, z1), "E": (x1, x1 + 0.05, z0, z1)}[side]
        deco(a0, a1, y - thick - 0.02, y + 0.02, b0, b1, edge, bevel=0.01)


def steps(axis, w0, w1, s0, s1, y0, y1, tread="stone_worn", mass="pl_sand", rail=None, under=True, surface="concrete"):
    """A masonry stair along `axis` from s0 (height y0) to s1 (y1), w0..w1
    wide: worn stone treads on a plastered flank. It collides as a ramp and,
    with `under`, is solid to the floor."""
    n = max(2, round((y1 - y0) / 0.185))
    run = (s1 - s0) / n
    rise = (y1 - y0) / n

    def at(u, s, y):
        return (u, y, s) if axis == "z" else (s, y, u)

    foot = y0 - 0.02 if under else None
    ramp = [(s0, y0), (s1, y1)] + ([(s1, foot), (s0, foot)] if under else [(s1, y1 - 0.35), (s0, y0 - 0.35)])
    COLLIDERS.append(("convex", surface, [at(u, s, y) for u in (w0, w1) for s, y in ramp]))
    pieces = max(1, round(abs(s1 - s0)))
    for k in range(pieces):
        sa, sb = s0 + (s1 - s0) * k / pieces, s0 + (s1 - s0) * (k + 1) / pieces
        ya, yb = y0 + (y1 - y0) * k / pieces, y0 + (y1 - y0) * (k + 1) / pieces
        lo, hi = sorted((sa, sb))
        low = y0 if under else min(ya, yb) - 0.35
        SIGHT.append((w0, w1, low, (ya + yb) / 2, lo, hi) if axis == "z" else (lo, hi, low, (ya + yb) / 2, w0, w1))
    way = 1 if s1 > s0 else -1
    treads = Sheet(tread, lambda p, key: ((*DUST, 0.12 + 0.3 * noise(p[0] * 1.3, p[2] * 1.3 + p[1], 3), 1.0), (0.0, 0.25)))
    flank = Sheet(mass, lambda p, key: ((*DAMP, 0.1, 1.0), (0.12, 0.2)))
    for i in range(n):
        a, b = s0 + run * i, s0 + run * (i + 1)
        y, below = y0 + rise * (i + 1), y0 + rise * i
        nose = a - way * 0.025
        treads.face([at(w0, nose, y), at(w1, nose, y), at(w1, b, y), at(w0, b, y)], (0, 1, 0), i)
        treads.face([at(w0, nose, y - 0.05), at(w1, nose, y - 0.05), at(w1, nose, y), at(w0, nose, y)],
                    at(0, -way, 0) if axis == "x" else (0, 0, -way), i)
        treads.face([at(w0, a, below), at(w1, a, below), at(w1, a, y - 0.05), at(w0, a, y - 0.05)],
                    at(0, -way, 0) if axis == "x" else (0, 0, -way), i)
        base = y0 if under else max(y0, y - 0.35)
        for u, s in ((w0, -1), (w1, 1)):
            normal = (s, 0, 0) if axis == "z" else (0, 0, s)
            flank.face([at(u, a, base), at(u, b, base), at(u, b, y), at(u, a, y)], normal, s)
    if not under:
        flank.face([at(w0, s0, y0 - 0.2), at(w1, s0, y0 - 0.2), at(w1, s1, y1 - 0.35), at(w0, s1, y1 - 0.35)], (0, -1, 0), 9)
    treads.emit()
    flank.emit()
    for side in rail or ():
        u = w0 + 0.05 if side < 0 else w1 - 0.05
        iron_rail([at(u, s0 + run * 0.5, y0 + rise), at(u, s1, y1)])


def iron_rail(points, height=1.0, look="st_iron", bars=0.16, collide=False, top="tb_dark"):
    """A wrought-iron rail along floor points: flat bars under a timber or
    iron hand rail. Rails at the edge of a floor collide as one thin box."""
    for (ax, ay, az), (bx, by, bz) in zip(points, points[1:]):
        length = math.dist((ax, az), (bx, bz))
        tube([(ax, ay + height, az), (bx, by + height, bz)], 0.028, top, sides=6, detail=False)
        tube([(ax, ay + height - 0.12, az), (bx, by + height - 0.12, bz)], 0.012, look, sides=4)
        tube([(ax, ay + 0.1, az), (bx, by + 0.1, bz)], 0.012, look, sides=4)
        count = max(1, int(length / bars))
        for k in range(count + 1):
            t = k / count
            x, y, z = ax + (bx - ax) * t, ay + (by - ay) * t, az + (bz - az) * t
            thick = 0.018 if k % 8 == 0 or k == count else 0.008
            tube([(x, y + (0.0 if thick > 0.01 else 0.1), z), (x, y + height - (0.0 if thick > 0.01 else 0.12), z)],
                 thick, look, sides=4)
        if collide:
            x0, x1 = sorted((ax, bx))
            z0, z1 = sorted((az, bz))
            clip(x0 - 0.04, x1 + 0.04, min(ay, by), max(ay, by) + height, z0 - 0.04, z1 + 0.04, "metal", sight=False)


# --- Facade depth: mouldings laid over a wall -------------------------------------------------
def band(axis, a0, a1, y0, y1, face, out, proj, look, gaps=(), bevel=0.012, detail=False, returns=(0.0, 0.0)):
    """A string course, plinth, or cornice along a face, broken at `gaps`
    ((a0, a1) spans, the openings it would cross) and carried `returns` past
    each end to meet the next face's."""
    spans = [(a0 - returns[0], a1 + returns[1])]
    for g0, g1 in gaps:
        spans = K._subtract(spans, g0, g1)
    t0, t1 = sorted((face - out * 0.02, face + out * proj))
    for b0, b1 in spans:
        if b1 - b0 < 0.05:
            continue
        if axis == "x":
            deco(b0, b1, y0, y1, t0, t1, look, bevel=bevel, detail=detail)
        else:
            deco(t0, t1, y0, y1, b0, b1, look, bevel=bevel, detail=detail)


def cornice(axis, a0, a1, y, face, out, look="stone_pale", size=1.0, returns=(0.0, 0.0)):
    """A stepped cornice under the parapet."""
    for k, (dy0, dy1, proj) in enumerate(((0.0, 0.1, 0.07), (0.1, 0.2, 0.13), (0.2, 0.27, 0.19))):
        r = (returns[0] * proj * size, returns[1] * proj * size)
        band(axis, a0, a1, y + dy0 * size, y + dy1 * size, face, out, proj * size, look, returns=r)


def arch_trim(axis, hole, face, out, look="stone_pale", width=0.22, proj=0.05, foot=None, key=True, detail=False, pair=None):
    """Voussoirs round an arched opening (or a surround on a flat one), and
    its jambs down to `foot`. `pair`: a second stone that alternates with the
    first (ablaq)."""
    base = hole.y0 if foot is None else foot
    looks = (look, pair or look)

    def pt(a, y, d):
        return (a, y, face + out * d) if axis == "x" else (face + out * d, y, a)

    def block(quad, d, k=0):
        pts = [pt(a, y, e) for a, y in quad for e in (-0.02, d)]
        PARTS.append({"kind": "hull", "look": looks[k % 2], "points": pts, **({"detail": True} if detail else {})})

    rows = max(1, round((hole.spring - base) / 0.42))
    for s, a in ((-1, hole.a0), (1, hole.a1)):
        for i in range(rows):
            y0 = base + (hole.spring - base) * i / rows + 0.004
            y1 = base + (hole.spring - base) * (i + 1) / rows - 0.004
            w = width * (1.0 if i % 2 else 1.28)
            block([(a, y0), (a + s * w, y0), (a + s * w, y1), (a, y1)], proj, i)
    if hole.arch:
        fine = hole.curve(48)
        length = [0.0]
        for p, q in zip(fine, fine[1:]):
            length.append(length[-1] + math.dist(p, q))
        n = max(9, round(length[-1] / 0.32))
        n += 1 - n % 2

        def at(t):
            t *= length[-1]
            k = max(0, min(len(fine) - 2, next((i for i, v in enumerate(length[1:]) if v >= t), len(fine) - 2)))
            f = (t - length[k]) / max(length[k + 1] - length[k], 1e-9)
            (pa, py), (qa, qy) = fine[k], fine[k + 1]
            return pa + (qa - pa) * f, py + (qy - py) * f

        def outward(t):
            """Square to the curve, so the joints fan out."""
            if abs(t - 0.5) < 1e-6:
                return 0.0, 1.0
            (pa, py), (qa, qy) = at(max(0.0, t - 0.02)), at(min(1.0, t + 0.02))
            k = math.dist((pa, py), (qa, qy)) or 1.0
            return -(qy - py) / k, (qa - pa) / k

        def stone(t0, t1, w, d, k, steps=3):
            """One voussoir, its two long edges bent to the curve."""
            sheet = Sheet(looks[k % 2], None, detail=detail)
            ring = []
            for q in range(steps + 1):
                t = t0 + (t1 - t0) * q / steps
                (a, y), (na, ny) = at(t), outward(t)
                ring.append(((a, y), (a + na * w, y + ny * w)))
            front = (0, 0, out) if axis == "x" else (out, 0, 0)

            def way(a, y):
                return (a, y, 0) if axis == "x" else (0, y, a)
            for (p, q), (r, s) in zip(ring, ring[1:]):
                sheet.face([pt(*p, d), pt(*q, d), pt(*s, d), pt(*r, d)], front)
                (na, ny) = (q[0] - p[0], q[1] - p[1])
                sheet.face([pt(*p, d), pt(*r, d), pt(*r, -0.02), pt(*p, -0.02)], way(-na, -ny), 1)
                sheet.face([pt(*q, d), pt(*s, d), pt(*s, -0.02), pt(*q, -0.02)], way(na, ny), 2)
            for (p, q), (r, s) in ((ring[0], ring[1]), (ring[-1], ring[-2])):
                sheet.face([pt(*p, d), pt(*q, d), pt(*q, -0.02), pt(*p, -0.02)], way(p[0] - r[0], p[1] - r[1]), 3)
            sheet.emit()

        gap = 0.012 / max(length[-1] / n, 0.05) / n / 2
        for i in range(n):
            t0, t1 = i / n + gap, (i + 1) / n - gap
            crown = key and i == n // 2
            w = width * (1.22 if crown else 1.0)
            stone(t0, t1, w, proj * (1.35 if crown else 1.0), i + (rows if rows % 2 else rows + 1), 4 if crown else 3)
    else:
        block([(hole.a0 - width * 1.3, hole.y1), (hole.a1 + width * 1.3, hole.y1),
               (hole.a1 + width * 1.3, hole.y1 + width * 1.05), (hole.a0 - width * 1.3, hole.y1 + width * 1.05)],
              proj * 1.15)


def drift(axis, a0, a1, face, out, depth=0.6, height=0.1, seed=0, look="dust_ground", y=STREET):
    """Sand blown against the foot of a wall: a low, uneven wedge."""
    n = max(2, round((a1 - a0) / 0.6))
    rows = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        edge = min(1.0, i / 1.5, (n - i) / 1.5) if n > 3 else 0.6
        k = (0.35 + 1.0 * noise(a * 0.55, seed * 2.3, seed + 41)) * edge
        d, h = depth * (0.25 + 0.95 * k), height * k

        def pt(b, yy, t):
            return (b, yy, face + out * t) if axis == "x" else (face + out * t, yy, b)
        rows.append([pt(a, y + h, -0.01), pt(a, y + h * 0.42 + 0.004, d * 0.42), pt(a, y - 0.012, d)])
    sheet = Sheet(look, lambda p, key: ((*DAMP, 0.12 * noise(p[0], p[2], seed), 1.0), (0.0, 1.0)), smooth=True)
    for p, q in zip(rows, rows[1:]):
        for k in range(2):
            sheet.face([p[k], q[k], q[k + 1], p[k + 1]], (0, 1, 0))
    sheet.emit()


def awning(axis, a0, a1, y, face, out, depth, looks=("cl_red", "cl_white"), stripe=0.45, fall=0.55, sag=0.1,
           poles=False, valance=0.22, seed=0, height=None):
    """Striped canvas stretched from a wall over the street, sagging between
    its poles, with a scalloped front edge. Light comes through it."""
    n = max(2, round((a1 - a0) / stripe))
    m = 5
    rng = random.Random(seed * 71 + round(a0 * 10))
    lean = rng.uniform(-0.06, 0.06)

    def pt(a, yy, t):
        return (a, yy, face + out * t) if axis == "x" else (face + out * t, yy, a)

    grid = []
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        s = math.sin(PI * i / n)
        row = []
        for k in range(m + 1):
            t = k / m
            dip = sag * (math.sin(PI * t) * 0.8 + s * t * 0.6)
            row.append(pt(a, y - fall * t - dip + lean * (i / n - 0.5), depth * t))
        front = row[-1]
        row.append((front[0], front[1] - valance * (0.75 + 0.25 * math.cos(i * PI)), front[2]))
        grid.append(row)
    for look_i, look in enumerate(looks):
        sheet = Sheet(look, None, smooth=True)
        for i in range(n):
            if i % len(looks) != look_i:
                continue
            for k in range(m + 1):
                sheet.face([grid[i][k], grid[i + 1][k], grid[i + 1][k + 1], grid[i][k + 1]], (0, 1, 0) if k < m else
                           ((0, 0, out) if axis == "x" else (out, 0, 0)))
        sheet.emit()
    if poles:
        for i in (0, n):
            x, yy, z = grid[i][m]
            tube([(x, STREET, z), (x, yy + 0.02, z)], 0.028, "tb_grey", sides=6, detail=False)
    x0, y0, z0 = grid[0][m]
    x1, y1, z1 = grid[n][m]
    tube([(x0, y0 + 0.01, z0), (x1, y1 + 0.01, z1)], 0.018, "tb_grey", sides=5)


def canopy(p00, p10, p11, p01, looks=("cl_sand",), sag=0.35, stripe=0.9, seed=0, holes=0.0, along=0):
    """A cloth slung over a street between four points (x, y, z), sagging in
    the middle; strips of `looks` across it, some missing with `holes`."""
    n, m = 10, 8
    rng = random.Random(seed * 131 + 7)
    width = math.dist(p00, p10) if along == 0 else math.dist(p00, p01)
    strips = max(1, round(width / stripe))
    n = max(n, strips * 2) if along == 0 else n
    m = max(m, strips * 2) if along == 1 else m

    def at(u, v):
        p = [((1 - u) * (1 - v) * a + u * (1 - v) * b + u * v * c + (1 - u) * v * d)
             for a, b, c, d in zip(p00, p10, p11, p01)]
        p[1] -= sag * (4 * u * (1 - u)) ** 0.8 * (0.35 + 0.65 * 4 * v * (1 - v)) + 0.05 * noise(u * 5, v * 5, seed)
        return tuple(p)

    sheets = {}
    gone = {k for k in range(strips) if rng.random() < holes}
    for i in range(n):
        for j in range(m):
            k = int(((i + 0.5) / n if along == 0 else (j + 0.5) / m) * strips)
            if k in gone:
                continue
            look = looks[k % len(looks)]
            sheet = sheets.setdefault(look, Sheet(look, None, smooth=True))
            sheet.face([at(i / n, j / m), at((i + 1) / n, j / m), at((i + 1) / n, (j + 1) / m), at(i / n, (j + 1) / m)],
                       (0, 1, 0))
    for sheet in sheets.values():
        sheet.emit()
    for a, b in ((p00, p10), (p01, p11)):
        tube([tuple(a), tuple(b)], 0.012, "rope", sides=4, sag=sag * 0.3)


def dome(x, z, y, r, look="gl_teal", rise=1.0, sides=20, rings=7, drum=0.7, drum_look="pl_chalk", finial=True):
    """A tiled dome on an octagonal drum, with a plain brass ball on top."""
    drum_pts = [(x + (r + 0.12) * math.cos(2 * PI * (i + 0.5) / 8) * 1.06, z + (r + 0.12) * math.sin(2 * PI * (i + 0.5) / 8) * 1.06)
                for i in range(8)]
    sheet = Sheet(drum_look, lambda p, key: ((*DAMP, 0.15, 1.0), (0.2, 0.0)))
    for i in range(8):
        (ax, az), (bx, bz) = drum_pts[i], drum_pts[(i + 1) % 8]
        sheet.face([(ax, y, az), (bx, y, bz), (bx, y + drum, bz), (ax, y + drum, az)],
                   ((ax + bx) / 2 - x, 0, (az + bz) / 2 - z), i)
        sheet.face([(ax, y + drum, az), (bx, y + drum, bz), (x, y + drum, z)], (0, 1, 0), 9)
    sheet.emit()
    skin = Sheet(look, None, smooth=True)
    for j in range(rings):
        for i in range(sides):
            quad = []
            for ii, jj in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)):
                t = jj / rings * PI / 2
                a = 2 * PI * ii / sides
                bulge = 1.0 + 0.05 * math.sin(t * 2)
                rr = r * math.cos(t) * bulge
                quad.append((x + rr * math.cos(a), y + drum + r * rise * math.sin(t), z + rr * math.sin(a)))
            mid = [sum(p[k] for p in quad) / 4 for k in range(3)]
            skin.face(quad, (mid[0] - x, mid[1] - y - drum + 0.1, mid[2] - z))
    skin.emit()
    if finial:
        top = y + drum + r * rise
        tube([(x, top - 0.05, z), (x, top + 0.55, z)], 0.03, "brass_old", sides=6, detail=False)
        for h, rr in ((0.16, 0.12), (0.4, 0.08)):
            K.cyl(x, top + h - rr, top + h + rr, z, rr, "brass_old", sides=8)


def invisible(x0, x1, y0, y1, z0, z1):
    """Movement-only clip at the edge of the map (layer 16): stops players,
    not bullets or sight. The scene builder puts these on their own body."""
    CLIPS.append((x0, x1, y0, y1, z0, z1))


CLIPS: list[tuple] = []
