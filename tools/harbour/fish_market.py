"""The fish market: a Victorian auction hall on the quay.

Red brick banded in dark, sandstone dressings, three cart arches to the quay and
a clock over the middle one. Inside, one tall room under iron trusses and a glazed
lantern: granite auction slabs, tiled walls, gutters in a floor that never dries.
East of the tiled partition is the cold room, low and white. A shell came through
the slates in the north-west corner and took the end off the first truss.

`skin`, `lump` and the other small makers at the top also serve lanes.py.
"""

from __future__ import annotations

import math
import random

from . import finish
from .containers import _wound
from .kit import Block, Face, rubble
from .plan import (
    COLLIDERS, DAMP, FISH_MARKET, PARTS, PI, STREET, T, WALK, Wall, band, blocker, clip, cyl, deco,
    light, solid, stain, streak, tube,
)

EAVE, SLOPE, RIDGE_Z = 6.2, 0.5, -17.5
SPLIT = (-21.4, -21.2)  # the partition between the hall and the cold room
COLD_TOP = 3.6
TRUSSES = (-32.25, -28.25, -24.25)  # the last two over a slab each, one column standing through the granite
COLUMNS = (-20.5, -14.5)
LANTERN = (-33.0, -22.7, 1.25)  # x0, x1, half width
GREEN = (0.10, 0.26, 0.17)  # the glazed band, against white tile
DARK = (0.62, 0.60, 0.66)  # Staffordshire blues, against red brick
IRON = "paint_teal"
RED = "timber_painted_red"
LEAF = (0.33, 0.055, 0.04)  # the cart doors: the same red, forty years older


# --- Small makers -------------------------------------------------------------------
def lump(verts, faces, look, colour, rough=1.0, detail=False, smooth=False):
    """A convex piece in a look times `colour` (linear), its faces turned outward."""
    n = len(verts)
    c = [sum(v[i] for v in verts) / n for i in range(3)]
    out = []
    for f in faces:
        mid = [sum(verts[k][i] for k in f) / len(f) for i in range(3)]
        out.append(tuple(f) if _wound(verts, f, [a - b for a, b in zip(mid, c)]) else tuple(reversed(f)))
    PARTS.append({"kind": "painted", "look": look, "verts": verts, "faces": out, "colors": [(*colour, rough)] * n,
                  "smooth": smooth, **({"detail": True} if detail else {})})


BOX = ((0, 1, 3, 2), (4, 5, 7, 6), (0, 1, 5, 4), (2, 3, 7, 6), (0, 2, 6, 4), (1, 3, 7, 5))


def tinted(face, a0, a1, y0, y1, d0, d1, look, colour, rough=1.0, detail=None):
    """`Face.box`, in a look times a colour."""
    v = [face.point(a, y, d) for a in (a0, a1) for y in (y0, y1) for d in (d0, d1)]
    lump(v, BOX, look, colour, rough, max(a1 - a0, y1 - y0) < 1.5 if detail is None else detail)


def slab_of(face, corners, d0, d1, look, colour, rough=1.0, detail=True):
    """A flat piece with any four corners (a, y), from d0 to d1."""
    v = [face.point(a, y, d) for d in (d0, d1) for a, y in corners]
    n = len(corners)
    f = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n)]
    lump(v, f, look, colour, rough, detail)


def skin(face, a0, a1, y0, y1, d0, d1, look, openings=(), falls=(), colour=None, rough=1.0, du=0.15, dy=0.075, seed=0,
         jag=0.35):
    """A coat over a wall (tile, render), cut at `openings` (a0, a1, y0, y1) and
    broken away in `falls` (a, y, half width, half height), by whole tiles."""
    cuts = {a0, a1}
    for o in openings:
        cuts |= {o[0], o[1]}
    for a, _, ra, _ in falls:
        k0, k1 = math.floor((a - ra * 1.4) / du), math.ceil((a + ra * 1.4) / du)
        cuts |= {round(k * du, 4) for k in range(k0, k1 + 1)}
    cuts = sorted(c for c in cuts if a0 <= c <= a1)
    strips = []
    for p, q in zip(cuts, cuts[1:]):
        if q - p < 1e-4:
            continue
        mid = (p + q) / 2
        spans = [(y0, y1)]

        def cut(lo, hi, spans=None):
            return [s for b0, b1 in spans for s in ((b0, min(b1, lo)), (max(b0, hi), b1)) if s[1] - s[0] > 0.004]

        for o in openings:
            if o[0] < mid < o[1]:
                spans = cut(o[2], o[3], spans)
        for i, (a, y, ra, ry) in enumerate(falls):
            rng = random.Random(seed * 977 + i * 131 + round(mid * 1000))
            u = (mid - a) / (ra * rng.uniform(1 - jag, 1 + jag))
            if abs(u) < 1:
                h = ry * math.sqrt(1 - u * u)
                lo = round((y - h * rng.uniform(1 - jag, 1 + jag)) / dy) * dy
                hi = round((y + h * rng.uniform(1 - jag, 1 + jag)) / dy) * dy
                spans = cut(lo, hi, spans)
        if strips and strips[-1][2] == spans and abs(strips[-1][1] - p) < 1e-6:
            strips[-1][1] = q
        else:
            strips.append([p, q, spans])
    for p, q, spans in strips:
        for b0, b1 in spans:
            if colour:
                tinted(face, p, q, b0, b1, d0, d1, look, colour, rough, False)
            else:
                face.box(p, q, b0, b1, d0, d1, look, detail=False)


def coat(face, a0, a1, y0, y1, d, look, falls=(), colour=(1.0, 1.0, 1.0), rough=1.0, du=0.12, seed=0, jag=0.3, frayed=0.0):
    """A coat that breaks away in ragged curves (render, limewash, a painted
    sign): `falls` as in `skin`; `frayed` ruffles its top edge."""
    rng = random.Random(seed)
    n = max(1, round((a1 - a0) / du))
    at = [a0 + (a1 - a0) * i / n for i in range(n + 1)]
    tops = [y1 - frayed * rng.random() for _ in at]
    # Each fall is one hole eaten wider by smaller ones, its edge a slow wander
    # with a little grit on it, never a saw.
    lobes = []
    for a, y, ra, ry in falls:
        lobes.append((a, y, ra, ry))
        for _ in range(3):
            t, k = rng.uniform(0, 2 * PI), rng.uniform(0.35, 0.6)
            lobes.append((a + ra * 0.75 * math.cos(t), y + ry * 0.7 * math.sin(t), ra * k, ry * k))
    falls = lobes
    bites = []
    for a, y, ra, ry in falls:
        row = []
        f0, f1, p0, p1 = rng.uniform(5, 9), rng.uniform(13, 21), rng.uniform(0, 6), rng.uniform(0, 6)
        for u in at:
            k = (u - a) / ra
            h = ry * math.sqrt(1 - k * k) if abs(k) < 1 else 0.0
            lo, hi = (1 + jag * (0.6 * math.sin(f0 * u + p) + 0.4 * math.sin(f1 * u + 2 * p)) + 0.1 * rng.uniform(-1, 1) for p in (p0, p1))
            row.append((y - h * lo, y + h * hi) if h else None)
        bites.append(row)
    for i in range(n):
        pieces = [((y0, y0), (tops[i], tops[i + 1]))]
        for row, (_, y, _, _) in zip(bites, falls):
            if row[i] is None and row[i + 1] is None:
                continue
            p, q = row[i] or (y, y), row[i + 1] or (y, y)
            cut = []
            for lo, hi in pieces:
                under = tuple(max(l, min(h, k)) for l, h, k in zip(lo, hi, (p[0], q[0])))
                over = tuple(min(h, max(l, k)) for l, h, k in zip(lo, hi, (p[1], q[1])))
                cut += [(lo, under), (over, hi)]
            pieces = cut
        for lo, hi in pieces:
            if max(h - l for l, h in zip(lo, hi)) < 0.01:
                continue
            quad = [(at[i], lo[0]), (at[i + 1], lo[1]), (at[i + 1], max(hi[1], lo[1] + 0.001)), (at[i], max(hi[0], lo[0] + 0.001))]
            slab_of(face, quad, 0.0, d, look, colour, rough, False)


def bar(a, b, w, h, look, detail=False):
    """A straight timber or rolled section from a to b."""
    from .hard import beam
    beam(a, b, w, h, look, detail)


def frustum(x, z, y0, y1, r0, r1, look, sides=12, detail=False, turn=0.0):
    PARTS.append({"kind": "hull", "look": look, **({"detail": True} if detail else {}),
                  "points": [(x + r * math.cos(turn + 2 * PI * k / sides), y, z + r * math.sin(turn + 2 * PI * k / sides))
                             for y, r in ((y0, r0), (y1, r1)) for k in range(sides)]})


def fish_box(x, y, z, yaw, colour=(0.05, 0.12, 0.30), seed=0, l=0.8, w=0.45, h=0.2, fill=None, look="plate", rough=0.9):
    """A stacking fish box, thin walled and flared, with its rim; `fill` (a
    colour) shows ice in it."""
    c, s = math.cos(yaw), math.sin(yaw)

    def at(px, py, pz):
        return x + px * c + pz * s, y + py, z - px * s + pz * c

    hx, hz, t, f = l / 2, w / 2, 0.018, 0.03
    verts = [at(sx * (hx - d), yy, sz * (hz - d)) for yy, d in ((0.0, f), (h, 0.0), (h, t), (0.03, f + t))
             for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    faces = [(3, 2, 1, 0)] + [(r * 4 + k, r * 4 + (k + 1) % 4, (r + 1) * 4 + (k + 1) % 4, (r + 1) * 4 + k)
                              for r in range(3) for k in range(4)] + [(12, 13, 14, 15)]
    # Wound by hand: out on the outside, in on the inside.
    out = []
    for i, fc in enumerate(faces):
        mid = [sum(verts[k][j] for k in fc) / 4 for j in range(3)]
        core = at(0, h * 0.5, 0)
        want = [a - b for a, b in zip(mid, core)]
        if i == 0:
            want = (0, -1, 0)
        elif i == 13 or 5 <= i <= 8:
            want = (0, 1, 0)
        elif 9 <= i <= 12:
            want = [-v for v in want]
        out.append(fc if _wound(verts, fc, want) else tuple(reversed(fc)))
    rng = random.Random(seed + round(x * 31 + z * 17 + y * 7))
    k = rng.uniform(0.75, 1.1)
    PARTS.append({"kind": "painted", "look": look, "verts": verts, "faces": out, "detail": True, "smooth": False,
                  "colors": [(*(v * k * (0.75 if i < 4 or i >= 12 else 1.0) for v in colour), rough) for i in range(len(verts))]})
    if fill:
        n = 5
        vs, fs = [], []
        for i in range(n + 1):
            for j in range(4):
                vs.append(at((i / n - 0.5) * (l - 0.09), h * rng.uniform(0.62, 0.92), (j / 3 - 0.5) * (w - 0.09)))
        for i in range(n):
            for j in range(3):
                q = i * 4 + j
                fs.append((q, q + 1, q + 5, q + 4))
        fs = [f_ if _wound(vs, f_, (0, 1, 0)) else tuple(reversed(f_)) for f_ in fs]
        PARTS.append({"kind": "painted", "look": "plate", "verts": vs, "faces": fs, "detail": True, "smooth": False,
                      "colors": [(*(v * rng.uniform(0.8, 1.05) for v in fill), 0.5) for _ in vs]})


BLUE, YELLOW, WHITE, ORANGE, GREY = ((0.028, 0.075, 0.155), (0.29, 0.185, 0.04), (0.33, 0.34, 0.31), (0.24, 0.075, 0.03),
                                     (0.16, 0.18, 0.19))
ICE = (0.50, 0.56, 0.60)


def box_stack(x, z, y, n, yaw=0.0, colours=(BLUE,), seed=0, fill=None):
    """Fish boxes stacked by hand: none quite square on the one below."""
    rng = random.Random(seed + round(x * 7 + z * 3))
    for i in range(n):
        fish_box(x + rng.uniform(-0.02, 0.02), y + i * 0.2, z + rng.uniform(-0.02, 0.02), yaw + rng.uniform(-0.04, 0.04),
                 rng.choice(colours), seed + i, fill=fill if i == n - 1 else None)


def arch_hole(wall, a0, a1, y, n=12):
    """The half-round head of an opening `a0`..`a1` springing at y: cut by
    strips whose steps the voussoirs cover."""
    mid, r = (a0 + a1) / 2, (a1 - a0) / 2
    edge = [mid - r * math.cos(PI * i / n) for i in range(n + 1)]
    for p, q in zip(edge, edge[1:]):
        u = (p + q) / 2 - mid
        wall.holes.append((p, q, y - 0.001, y + math.sqrt(max(0.0, r * r - u * u)), False))


def voussoirs(face, mid, y, r, h=0.32, d=0.05, back=T, n=17, stone="sandstone_trim", missing=(), full=False, brick=DARK):
    """An arch of stone and blue brick by turns, through the wall's thickness."""
    for i in range(n):
        if i in missing:
            continue
        span = 2 * PI if full else PI
        t0, t1 = span * i / n + 0.006, span * (i + 1) / n - 0.006
        key = not full and i == n // 2
        rr = r + h + (0.1 if key else 0.0)
        dd = d + (0.03 if key else 0.0)
        ring = [(mid - q * math.cos(t), y + q * math.sin(t)) for q, t in ((r, t0), (r, t1), (rr, t1), (rr, t0))]
        if i % 2 == 0:
            face.hull([(a, b, e) for a, b in ring for e in (-back - 0.012, dd)], stone, detail=False)
        else:
            slab_of(face, ring, -back - 0.012, dd - 0.02, "brick_warehouse", brick, detail=False)


def fanlight(face, mid, y, r, look="timber_painted_white", glass="glass_tint", back=0.2, broken=0):
    """Glazing under a round arch: a half ring, spokes, and old glass."""
    n = 14
    pts = [(mid - (r - 0.03) * math.cos(PI * i / n), y + (r - 0.03) * math.sin(PI * i / n)) for i in range(n + 1)]
    if not broken:
        face.hull([(a, b, d) for a, b in pts for d in (-back - 0.004, -back + 0.004)], glass, detail=False)
    face.tube([(a, b, -back) for a, b in pts], 0.045, look, sides=6)
    q = r * 0.42
    face.tube([(mid - q * math.cos(PI * i / 8), y + q * math.sin(PI * i / 8), -back) for i in range(9)], 0.022, look, sides=5)
    for i in range(1, 7):
        t = PI * i / 7
        face.tube([(mid - q * math.cos(t), y + q * math.sin(t), -back), (mid - r * math.cos(t), y + r * math.sin(t), -back)],
                  0.018, look, sides=5)


def leaf(face, a0, a1, y0, y1, d=0.05, lean=0.0):
    """A cart door's leaf, folded back flat on the wall: boards, a frame, a brace."""
    n = max(4, round((a1 - a0) / 0.15))
    for i in range(n):
        b0, b1 = a0 + (a1 - a0) * i / n, a0 + (a1 - a0) * (i + 1) / n
        shade = 0.85 + 0.25 * ((i * 7) % 5) / 5
        slab_of(face, [(a + lean * (y - y0), y) for a, y in ((b0 + 0.003, y0), (b1 - 0.003, y0), (b1 - 0.003, y1), (b0 + 0.003, y1))], d, d + 0.03,
                RED, tuple(c * shade for c in LEAF), 1.1, False)
    for y in (y0 + 0.05, (y0 + y1) / 2, y1 - 0.2):
        slab_of(face, [(a + lean * (yy - y0), yy) for a, yy in ((a0 + 0.02, y), (a1 - 0.02, y), (a1 - 0.02, y + 0.14), (a0 + 0.02, y + 0.14))],
                d + 0.03, d + 0.055, RED, LEAF)
    for y in (y0 + 0.12, y1 - 0.13):
        face.box(a0 - 0.02, a0 + (a1 - a0) * 0.8, y - 0.025, y + 0.025, d + 0.055, d + 0.068, "steel_painted_dark")
    face.box(a1 - 0.2, a1 - 0.16, y0 + 1.0, y0 + 1.3, d + 0.03, d + 0.075, "steel_painted_dark")


def lamp_shade(x, y, z, top, r=0.19, lit=True, look="paint_green"):
    """An enamel shade on its flex from `top`."""
    tube([(x, top, z), (x, y + 0.2, z)], 0.009, "paint_black", sides=4)
    frustum(x, z, y + 0.03, y + 0.17, r, 0.05, look, 14)
    frustum(x, z, y + 0.17, y + 0.25, 0.05, 0.03, "paint_black", 8, True)
    cyl(x, y + 0.012, y + 0.03, z, r * 0.95, "soffit", sides=14, detail=True)
    cyl(x, y - 0.03, y + 0.02, z, 0.04, "lamp_day" if lit else "paper_white", sides=8, detail=True)


# --- The building --------------------------------------------------------------------
def roof_y(z):
    """The underside of the roof at z."""
    return EAVE + SLOPE * (8.5 - abs(z - RIDGE_Z))


def roof_piece(side, x0, x1, t0, t1, lo, hi, look, slip=0.0):
    """A piece of the north (-1) or south slope: t metres up it from the wall's
    face (level), `lo` to `hi` metres above the underside."""
    pts = []
    for t in (t0, t1):
        for k in (lo, hi):
            pts += [(x, EAVE + SLOPE * t + k - slip, RIDGE_Z + side * (8.5 - t)) for x in (x0, x1)]
    PARTS.append({"kind": "hull", "look": look, "points": pts})


HOLE = (-33.35, 2.3, 1.05, 1.35)  # the shell's: x, t up the north slope, half sizes


def main_roof():
    x0, x1, _, _ = FISH_MARKET
    l0, l1, hw = LANTERN
    rng = random.Random(41)
    top = 8.5 - hw
    for side in (-1, 1):
        # Slates by courses of strips; the hole breaks through both skins.
        for lo, hi, look, grow, du in ((0.06, 0.13, "roof_slate", 1.15, 0.3), (0.0, 0.055, "timber_weathered", 0.92, 0.2)):
            cols = []
            u = x0 - (0.02 if lo else 0.0)
            end = x1 + (0.12 if lo else 0.0)
            while u < end - 1e-6:
                v = min(end, u + du)
                mid = (u + v) / 2
                reach = top if l0 < mid < l1 else 8.5
                spans = [(-0.28 if lo else 0.0, reach)]
                q = (mid - HOLE[0]) / (HOLE[2] * grow)
                if side < 0 and abs(q) < 1:
                    h = HOLE[3] * grow * math.sqrt(1 - q * q)
                    a, b = HOLE[1] - h * rng.uniform(0.75, 1.2), HOLE[1] + h * rng.uniform(0.75, 1.2)
                    if lo:
                        a, b = round(a / 0.18) * 0.18, round(b / 0.18) * 0.18
                    spans = [(spans[0][0], a), (b, reach)]
                if cols and cols[-1][2] == spans:
                    cols[-1][1] = v
                else:
                    cols.append([u, v, spans])
                u = v
            for a, b, spans in cols:
                for t0, t1 in spans:
                    roof_piece(side, a, b, t0, t1, lo, hi, look)
        # A few repairs in sheet, and slates slipped onto the gutter.
        for a, b, t0, t1 in (((-27.4, -25.9, 0.6, 3.0), (-19.6, -17.8, 3.4, 5.6)) if side > 0 else ((-20.0, -18.6, 1.0, 3.2),)):
            roof_piece(side, a, b, t0, t1, 0.13, 0.155, "corrugated_rusty")
        # The timber that carries it, over the hall only.
        inner = side * 8.15
        for t in (2.2, 4.4, 6.6):
            y, z = EAVE + SLOPE * t - 0.1, RIDGE_Z + side * (8.5 - t)
            spans = [(x0 + T, SPLIT[0])]
            if side < 0 and t < 3:
                spans = [(-32.3, SPLIT[0])]
                bar((-32.3, y, z), (-33.3, y - 0.35, z + 0.15), 0.11, 0.18, "timber_tarred")
            for a, b in spans:
                deco(a, b, y - 0.1, y + 0.1, z - 0.06, z + 0.06, "timber_tarred")
        # The wall plate, closing the wedge over the wall's head.
        z = RIDGE_Z + inner
        PARTS.append({"kind": "hull", "look": "timber_tarred", "points": [
            (x, y, zz) for x in (x0 + T, SPLIT[0]) for y, zz in (
                (EAVE, z - side * 0.06), (EAVE + 0.16, z - side * 0.06), (EAVE, z + side * 0.3), (EAVE + 0.03, z + side * 0.3))]})
        # Collision: two flat slopes, left open under the hole.
        def tilt(a, b, t0, t1, side=side):
            COLLIDERS.append(("convex", "wood", [
                (x, EAVE + SLOPE * t + k, RIDGE_Z + side * (8.5 - t)) for x in (a, b) for t in (t0, t1) for k in (0.0, 0.13)]))
        if side < 0:
            tilt(x0, HOLE[0] + HOLE[2], HOLE[1] + HOLE[3], top)
            tilt(HOLE[0] + HOLE[2], x1, 0.0, top)
        else:
            tilt(x0, x1, 0.0, top)
    # Ridge tiles where there is no lantern.
    for a, b in ((x0 - 0.02, l0), (l1, x1 + 0.1)):
        n = max(1, round((b - a) / 0.45))
        for i in range(n):
            q0, q1 = a + (b - a) * i / n, a + (b - a) * (i + 1) / n
            PARTS.append({"kind": "hull", "look": "kerb_stone", "detail": True, "points": [
                (q, EAVE + SLOPE * 8.5 + 0.06 + 0.13 * math.sin(t), RIDGE_Z + 0.15 * math.cos(t))
                for q in (q0 + 0.004, q1 - 0.004) for t in (0.0, PI / 4, PI / 2, 3 * PI / 4, PI)]})


def lantern():
    """The glazed lantern along the ridge: louvred sides, a glass roof on iron
    bars, and the panes that went when the shell came in."""
    x0, x1, hw = LANTERN
    base = EAVE + SLOPE * (8.5 - hw)
    head, top = base + 0.95, base + 1.5
    for side in (-1, 1):
        z = RIDGE_Z + side * hw
        deco(x0, x1, base - 0.18, base + 0.24, z - 0.06, z + 0.06, "timber_painted_white")
        deco(x0 - 0.05, x1 + 0.05, head - 0.1, head, z - 0.07, z + 0.07, "timber_painted_white")
        n = 8
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            deco(x - 0.05, x + 0.05, base + 0.2, head - 0.1, z - 0.05, z + 0.05, "timber_painted_white")
        for i in range(n):
            a, b = x0 + (x1 - x0) * i / n + 0.05, x0 + (x1 - x0) * (i + 1) / n - 0.05
            if (i * 7 + (side > 0) * 3) % 5 == 2:  # louvres in a few bays, glass in the rest
                for k in range(5):
                    y = base + 0.28 + k * 0.12
                    PARTS.append({"kind": "hull", "look": "timber_painted_white", "detail": True, "points": [
                        (x, y + dy + e, z + side * dz) for x in (a, b) for dy, dz in ((0.0, 0.05), (0.09, -0.05)) for e in (0, 0.012)]})
            else:
                deco(a, b, base + 0.24, head - 0.1, z - 0.004, z + 0.004, "glass_clear")
        # Its roof: bars at 0.6 m, a pane between each pair.
        m = 17
        edge = hw + 0.16
        lift = lambda q: head + (top - head) * (1 - q / hw)  # noqa: E731
        for i in range(m + 1):
            x = x0 + (x1 - x0) * i / m
            bar((x, lift(edge), RIDGE_Z + side * edge), (x, top, RIDGE_Z), 0.035, 0.06, "timber_painted_white", True)
        gone = {9, 10, 11} if side < 0 else {10, 11}
        half = {8, 3} if side < 0 else {9, 12, 5}
        for i in range(m):
            if i in gone:
                continue
            a, b = x0 + (x1 - x0) * i / m + 0.02, x0 + (x1 - x0) * (i + 1) / m - 0.02
            lo, hi = (hw * 0.45, 0.02) if i in half else (edge, 0.02)
            PARTS.append({"kind": "hull", "look": "glass_clear", "points": [
                (x, lift(q) + e, RIDGE_Z + side * q) for x in (a, b) for q in (lo, hi) for e in (0.0, 0.008)]})
        a, b = x0 + (x1 - x0) * 9 / m, x0 + (x1 - x0) * 12 / m
        for p, q in ((x0, a), (b, x1)):
            COLLIDERS.append(("convex", "glass", [(x, y, RIDGE_Z + side * dz) for x in (p, q) for y, dz in (
                (head, hw), (head + 0.06, hw), (top, 0.0), (top + 0.06, 0.0))]))
        clip(x0, x1, base, head, z - 0.06, z + 0.06, "wood", sight=False)
    deco(x0 - 0.08, x1 + 0.08, top - 0.02, top + 0.07, RIDGE_Z - 0.07, RIDGE_Z + 0.07, "steel_galv")
    for x in (x0, x1):
        PARTS.append({"kind": "hull", "look": "timber_painted_white", "points": [
            (x + e, y, RIDGE_Z + z) for e in (-0.03, 0.03) for y, z in ((base - 0.2, -hw), (base - 0.2, hw), (head, hw), (head, -hw), (top, 0))]})
    # The pulley cords that worked the louvres, down to a cleat on the wall.
    tube([(-29.9, head - 0.2, RIDGE_Z + hw), (-29.9, 7.2, RIDGE_Z + 3.0), (-29.9, 3.2, -9.45)], 0.006, "rope_tan", sag=0.5)


def truss(x, bent=False):
    """An iron roof truss across the hall: principals, tie rod, struts, king rod."""
    z0, z1, look = -25.65, -9.35, IRON
    hw = LANTERN[2]
    tie = 6.05
    for side in (-1, 1):
        wall = z0 if side < 0 else z1
        up = lambda t, d=0.27: (x, EAVE + SLOPE * t - d, RIDGE_Z + side * (8.5 - t))  # noqa: B023, E731
        if bent and side < 0:
            # Snapped below the strut; the rest hangs by the tie rod, its foot in the heap.
            bar(up(3.7), up(8.5), 0.09, 0.2, look)
            bar(up(3.7), (x - 0.35, 5.2, -23.2), 0.09, 0.2, look)
            bar((x - 0.35, 5.2, -23.2), (x - 0.95, 1.0, -24.3), 0.09, 0.2, look)
            COLLIDERS.append(("convex", "metal", [(a + dx, y, b + dz) for a, y, b in ((x - 0.35, 5.2, -23.2), (x - 0.95, 0.9, -24.33)) for dx in (-0.06, 0.06) for dz in (-0.1, 0.1)]))
            tube([(x, tie, COLUMNS[0]), (x - 0.1, 5.4, -22.8), (x - 0.7, 3.6, -23.5), (x - 0.55, 2.9, -23.9)], 0.022, look, sides=6)
        else:
            bar((x, EAVE - 0.05, wall), up(8.5), 0.09, 0.2, look)
            tube([(x, EAVE - 0.05, wall), (x, tie, COLUMNS[0 if side < 0 else 1])], 0.025, look, sides=6)
            solid(x - 0.14, x + 0.14, EAVE - 0.35, EAVE - 0.12, *sorted((wall, wall - side * 0.3)), "sandstone_trim")
        col = COLUMNS[0 if side < 0 else 1]
        t = 8.5 - abs(col - RIDGE_Z)
        # The post over the column, struts to the principal, the inclined ties.
        tube([(x, 5.7, col), up(t)], 0.045, look, sides=8, detail=False)
        tube([(x, tie, col), up(t + 1.9)], 0.028, look, sides=6)
        if not (bent and side < 0):
            tube([(x, tie, col), up(t - 2.0)], 0.028, look, sides=6)
        tube([up(8.5 - hw, 0.3), (x, tie + 0.25, RIDGE_Z)], 0.022, look, sides=6)
        # The spandrel bracket under the tie: a quarter ring and its eye.
        for s in (-1, 1):
            pts = [(x, 5.95 - 0.9 * (1 - math.sin(a)), col + s * (0.1 + 0.9 * (1 - math.cos(a)))) for a in (0, 0.35, 0.7, 1.05, 1.35, PI / 2)]
            tube(pts, 0.024, look, sides=6)
            tube([(x, 5.72 + 0.12 * math.sin(a), col + s * (0.3 + 0.12 * math.cos(a))) for a in [k * PI / 4 for k in range(9)]], 0.014, look, sides=5)
    bar((x, tie, COLUMNS[0]), (x, tie, COLUMNS[1]), 0.07, 0.12, look)
    tube([(x, tie, RIDGE_Z), (x, EAVE + SLOPE * 8.5 - 0.3, RIDGE_Z)], 0.022, look, sides=6)


def column(x, z):
    """A cast-iron column with its moulded foot, collars and capital."""
    look, trim = IRON, "paint_cream"
    clip(x - 0.11, x + 0.11, WALK, 5.8, z - 0.11, z + 0.11, "metal", sight=False)
    frustum(x, z, WALK, WALK + 0.16, 0.21, 0.2, look, 8, turn=PI / 8)
    frustum(x, z, WALK + 0.16, WALK + 0.3, 0.17, 0.12, look, 12)
    frustum(x, z, WALK + 0.3, 5.45, 0.105, 0.085, look, 12)
    for y in (1.55, 4.9):
        cyl(x, y, y + 0.06, z, 0.125, trim, sides=12, detail=True)
    frustum(x, z, 5.4, 5.72, 0.09, 0.17, look, 12)
    deco(x - 0.2, x + 0.2, 5.72, 5.8, z - 0.2, z + 0.2, trim, bevel=0.01)


def north_front(b):
    """To the quay: three cart arches between piers, a frieze, a clock gablet."""
    f, wall = b.face["N"], b.walls["N"]
    arches = ((-32.0, -29.5), (-26.5, -24.0), (-21.0, -18.5))
    spring = 2.7
    cuts = [(a0 - 0.02, a1 + 0.02) for a0, a1 in arches]
    for i, (a0, a1) in enumerate(arches):
        mid, r = (a0 + a1) / 2, (a1 - a0) / 2
        b.door("N", a0, a1, h=spring - WALK, frame=None, step="kerb_stone")
        arch_hole(wall, a0, a1, spring)
        voussoirs(f, mid, spring, r, missing=(12, 13) if i == 2 else ())
        fanlight(f, mid, spring, r)
        f.box(a0, a1, spring - 0.06, spring + 0.08, -0.27, -0.12, "timber_painted_white", bevel=0.01, detail=False)
        for a, s in ((a0, -1), (a1, 1)):  # stone jambs, long and short
            for k in range(7):
                w = 0.34 if k % 2 else 0.2
                y = WALK + 0.02 + k * 0.345
                p, q = sorted((a, a + s * w))
                f.box(p, q, y, y + 0.335, -T * 0.55 if k % 2 else -0.1, 0.035, "sandstone_trim", bevel=0.01)
            f.box(*sorted((a - s * 0.03, a + s * 0.42)), spring - 0.12, spring + 0.0, -0.2, 0.09, "sandstone_trim", bevel=0.02)
            frustum(a + s * 0.16, f.plane - 0.12, STREET, 0.62, 0.16, 0.11, "kerb_stone", 10)  # a wheel guard
    # Leaves folded back on the wall; one of the east pair is off its hinge.
    leaf(f, -33.33, -32.16, WALK + 0.02, 2.62)
    leaf(f, -29.32, -28.3, WALK + 0.02, 2.62)
    leaf(f, -27.62, -26.84, WALK + 0.02, 2.62)
    leaf(f, -23.66, -22.85, WALK + 0.02, 2.62)
    leaf(f, -18.3, -17.2, WALK - 0.1, 2.5, lean=0.06)
    # Plinth, bands of blue brick, impost, string, frieze and corbels.
    f.course(-35.0, -15.0, STREET, 0.7, 0.07, "kerb_stone", cuts)
    f.course(-35.0, -15.0, 0.7, 0.08, 0.1, "sandstone_trim", cuts)
    for y in (1.5, 2.1):
        for p, q in ((-35.0, -33.4), (-28.2, -26.75), (-23.75, -22.6), (-17.1, -15.0)):
            tinted(f, p, q, y, y + 0.15, -0.01, 0.006, "brick_warehouse", DARK, detail=False)
    f.course(-35.02, -14.98, 4.62, 0.12, 0.08)
    for k in range(40):  # a chequer of cream and blue headers in the frieze
        a = -34.9 + k * 0.5
        if -28.0 < a < -22.8:
            continue
        tinted(f, a, a + 0.225, 4.95, 5.1, -0.01, 0.006, "brick_warehouse", DARK if k % 2 else (1.0, 1.0, 0.8), detail=True)
        tinted(f, a + 0.25, a + 0.475, 5.1, 5.25, -0.01, 0.006, "brick_warehouse", DARK if k % 2 == 0 else (1.0, 1.0, 0.8), detail=True)
    f.box(-28.0, -22.5, 4.86, 5.48, -0.01, 0.05, "sandstone_trim", bevel=0.015, detail=False)
    f.text("FISH MARKET", -25.25, 4.98, 0.05, 0.52, "paint_navy", depth=0.03)
    for k in range(50):
        a = -34.85 + k * 0.4
        f.hull([(p, y, d) for p in (a, a + 0.2) for y, d in ((5.62, 0.0), (5.62, 0.04), (5.82, 0.13), (5.95, 0.13), (5.95, 0.0))],
               "brick_warehouse")
    f.course(-35.0, -15.0, 5.95, 0.12, 0.15, "brick_warehouse", bevel=0.0)
    f.course(-35.04, -14.96, 6.07, 0.13, 0.2)
    for a in (-33.75, -28.0, -22.5, -16.75):
        f.pilaster(a, 0.55, STREET, 5.6, 0.12, "brick_warehouse", cap=0.0, base=0.0)
        f.box(a - 0.33, a + 0.33, STREET, 0.78, -0.01, 0.17, "kerb_stone", bevel=0.02, detail=False)
        f.box(a - 0.33, a + 0.33, 4.55, 4.78, -0.01, 0.19, "sandstone_trim", bevel=0.02)
    for a, s in ((-35.0, 1), (-15.0, -1)):
        f.quoins(a, s, 0.78, 4.6, seed=3)
    # The gablet over the middle bay.
    a0, a1, mid, y0, y1, ym = -28.05, -22.45, -25.25, 6.2, 6.75, 8.75
    for d0, d1, look in ((-T, 0.0, "brick_warehouse"),):
        f.hull([(a, y, d) for a, y in ((a0, y0), (a1, y0), (a1, y1), (mid, ym), (a0, y1)) for d in (d0, d1)], look, detail=False)
    for s, a in ((-1, a0), (1, a1)):
        f.hull([(p, y, d) for p, y in ((a + s * 0.1, y1 - 0.05), (a + s * 0.1, y1 + 0.12), (mid, ym + 0.17), (mid, ym)) for d in (-T - 0.05, 0.08)],
               "sandstone_trim", detail=False)
        f.box(*sorted((a + s * 0.12, a - s * 0.34)), y1 - 0.35, y1 + 0.12, -T - 0.05, 0.1, "sandstone_trim", bevel=0.02)
        frustum(a - s * 0.1, f.plane + 0.12, y1 + 0.12, y1 + 0.5, 0.15, 0.02, "sandstone_trim", 8)
    frustum(mid, f.plane + 0.15, ym + 0.1, ym + 0.65, 0.12, 0.03, "sandstone_trim", 8)
    f.box(mid - 0.62, mid + 0.62, 6.3, 6.62, -0.01, 0.04, "sandstone_trim", bevel=0.015)
    f.text("1887", mid, 6.36, 0.04, 0.27, "paint_navy", depth=0.015)
    clock(f, mid, 7.38, 0.52, 0.03)
    PARTS.append({"kind": "hull", "look": "steel_galv", "points": [
        (a0 + 0.3, 6.5, -25.7), (a1 - 0.3, 6.5, -25.7), (mid, 8.6, -25.7), (mid, 8.6, -21.3)]})
    # Rainwater: a gutter each side of the gablet, the west one brought down by the shell.
    f.gutter(-22.3, -14.95, 6.3, d=0.2)
    f.gutter(-30.4, -28.2, 6.3, d=0.2)
    f.hull([(a, y - (a + 30.4) * -0.55 * 1.0 - 0.0, d) for a in (-32.2, -30.4) for y in (6.22, 6.29) for d in (0.22, 0.36)], "steel_painted_dark")
    f.downpipe(-17.15 + 0.75, STREET, 6.2, d=0.1)
    f.downpipe(-28.0 - 0.42, STREET, 6.2, look="rust_heavy", d=0.1)
    # The narrow blind light in the east end bay, and what is fixed to the wall.
    f.box(-16.1, -15.55, 1.6, 3.6, -0.01, 0.012, "sandstone_trim", detail=False)
    f.box(-16.02, -15.63, 1.7, 3.5, 0.0, 0.02, "brick_warehouse", detail=False)
    f.sill(-16.02, -15.63, 1.7)
    tinted(f, -34.6, -34.15, 1.1, 2.3, 0.0, 0.03, "steel_painted", (0.03, 0.05, 0.12))
    f.text("ICE", -34.375, 1.95, 0.031, 0.17, "paint_cream", depth=0.004, detail=True)
    f.text("AT", -34.375, 1.68, 0.031, 0.12, "paint_cream", depth=0.004, detail=True)
    f.text("KILN", -34.375, 1.42, 0.031, 0.14, "paint_cream", depth=0.004, detail=True)
    for a in (-30.75, -19.75):  # a swan-neck lamp over each way in
        f.tube([(a, 4.42, 0.0), (a, 4.55, 0.3), (a, 4.5, 0.62), (a, 4.36, 0.7)], 0.016, "steel_painted_dark", sides=6)
        frustum(a, f.plane - 0.7, 4.16, 4.36, 0.2, 0.05, "paint_green", 12)
        cyl(a, 4.14, 4.2, f.plane - 0.7, 0.04, "lamp_day", sides=8, detail=True)
        light(a, 4.05, f.plane - 0.7, 1.1, (1.0, 0.82, 0.58), 6.0, kind="spot", angle=62.0, size=0.2)
    streak(-25.9, 4.6, -26.02, PI, 0.5, 1.5, "brick_warehouse", False, color=(0.5, 0.5, 0.48), w=0.6)
    streak(-20.9, 5.6, -26.0, PI, 0.7, 2.2, "brick_warehouse", False, color=(0.55, 0.55, 0.52), w=0.35, seed=3)


def clock(f, a, y, r, d):
    """A public clock on a wall, stopped at twenty past six."""
    ring = [(a + (r + 0.07) * math.cos(2 * PI * k / 20), y + (r + 0.07) * math.sin(2 * PI * k / 20)) for k in range(20)]
    f.hull([(p, q, e) for p, q in ring for e in (-0.01, d)], "paint_navy", detail=False)
    ring = [(a + r * math.cos(2 * PI * k / 20), y + r * math.sin(2 * PI * k / 20)) for k in range(20)]
    f.hull([(p, q, e) for p, q in ring for e in (d, d + 0.012)], "paint_cream", detail=False)
    flip = -1 if f.yaw() in (PI,) or (f.axis == "z" and f.out > 0) else 1
    for k in range(12):
        t = 2 * PI * k / 12
        s, c = math.sin(t), math.cos(t)
        i0, w = (r * 0.74, 0.014 if k % 3 else 0.026)
        f.hull([(a + flip * (s * q + c * e), y + c * q - s * e, d + 0.012 + g) for q in (i0, r * 0.93) for e in (-w, w) for g in (0, 0.004)], "paint_black")
    for t, l, w in ((2 * PI * (6 + 1 / 3) / 12, 0.5, 0.03), (2 * PI / 3, 0.8, 0.02)):
        s, c = math.sin(t), math.cos(t)
        f.hull([(a + flip * (s * q * r + c * e), y + c * q * r - s * e, d + 0.02 + g) for q, w_ in ((-0.12, w), (l, w * 0.4)) for e in (-w_, w_) for g in (0, 0.006)], "paint_black")


def west_gable(b):
    """To the market road: a stone-coped gable, a tall bricked-up window over the
    door, a bull's-eye, and what is left of a painted sign."""
    f, wall = b.face["W"], b.walls["W"]
    mid = RIDGE_Z
    b.door("W", -18.5, -16.0, h=2.55, frame=None)
    f.box(-19.0, -15.5, 2.7, 3.12, -0.02, 0.06, "sandstone_trim", bevel=0.02, detail=False)
    f.course(-19.15, -15.35, 3.12, 0.1, 0.16)
    f.text("AUCTION HALL", mid, 2.81, 0.06, 0.24, "paint_navy", depth=0.012)
    for a, s in ((-18.5, -1), (-16.0, 1)):
        for k in range(8):
            w = 0.42 if k % 2 else 0.28
            f.box(*sorted((a, a + s * w)), 0.02 + k * 0.335, 0.02 + (k + 1) * 0.335 - 0.01, -0.16, 0.04, "sandstone_trim", bevel=0.01)
    # The blind window: an arch of stone, dark brick set back in it, the old frame's bars.
    a0, a1, y0, ys = mid - 1.15, mid + 1.15, 3.55, 4.85
    wall.holes.append((a0, a1, y0, ys, False))
    arch_hole(wall, a0, a1, ys)
    tinted(f, a0 - 0.3, a1 + 0.3, y0, 6.15, -T + 0.03, -0.17, "brick_warehouse", (0.62, 0.6, 0.62), detail=False)
    voussoirs(f, mid, ys, 1.15, h=0.3, d=0.05, back=0.2, n=15)
    f.sill(a0, a1, y0, d=0.13, h=0.14)
    for a in (mid - 0.38, mid + 0.38):
        f.box(a - 0.03, a + 0.03, y0, 5.8 if a < mid else 4.9, -0.17, -0.11, "timber_painted_white", detail=False)
    f.box(a0, a1, ys - 0.04, ys + 0.04, -0.17, -0.1, "timber_painted_white", detail=False)
    f.box(a0, mid - 0.4, 4.15, 4.2, -0.17, -0.12, "timber_painted_white")
    # Bands and piers.
    cuts = ((-19.0, -15.5),)
    f.course(-26.0, -9.0, STREET, 0.7, 0.07, "kerb_stone", cuts)
    f.course(-26.0, -9.0, 0.7, 0.08, 0.1, "sandstone_trim", cuts)
    f.course(-26.0, -9.0, 3.3, 0.1, 0.05, "sandstone_trim", ((-19.2, -15.3),))
    for a in (-25.7, -9.3):
        f.pilaster(a, 0.62, STREET, 6.2, 0.12, "brick_warehouse")
        f.box(a - 0.38, a + 0.38, STREET, 0.78, -0.01, 0.17, "kerb_stone", bevel=0.02, detail=False)
    for y in (6.0, 6.3, 6.6):
        half = (8.5 - (max(y, EAVE) - EAVE) / SLOPE) - 0.4
        for p, q in ((mid - half, mid - 1.5), (mid + 1.5, mid + half)) if y < 6.4 else ((mid - half, mid + half),):
            tinted(f, p, q, y, y + 0.15, -0.01, 0.006, "brick_warehouse", DARK, detail=False)
    # The gable, its coping and kneelers, and the bull's-eye.
    top = EAVE + SLOPE * 8.5
    up = 0.32
    f.hull([(a, y, d) for a, y in ((-26.0, EAVE - 0.001), (-9.0, EAVE - 0.001), (-9.0, EAVE + up), (mid, top + up), (-26.0, EAVE + up)) for d in (-T, 0.0)],
           "brick_warehouse", detail=False)
    for s in (-1, 1):
        n = 7
        for k in range(n):
            q0, q1 = k / n, (k + 1) / n - 0.002
            pt = lambda q: (mid + s * 8.62 * (1 - q), EAVE + up - 0.06 + SLOPE * 8.62 * q)  # noqa: B023, E731
            f.hull([(a, y + e, d) for a, y in (pt(q0), pt(q1)) for e in (0.0, 0.13) for d in (-T - 0.06, 0.09)], "sandstone_trim", detail=False)
        a = mid + s * 8.5
        f.box(*sorted((a - s * 0.5, a + s * 0.2)), EAVE - 0.2, EAVE + up + 0.05, -T - 0.05, 0.16, "sandstone_trim", bevel=0.03)
        f.hull([(a + s * p, y, d) for p, y in ((-0.4, EAVE - 0.5), (-0.4, EAVE - 0.2), (0.16, EAVE - 0.2)) for d in (-T, 0.12)], "sandstone_trim")
    frustum(-35.0 + T / 2, mid, top + up, top + up + 0.75, 0.17, 0.04, "sandstone_trim", 8)
    voussoirs(f, mid, 8.35, 0.5, h=0.26, d=0.06, back=0.0, n=14, full=True)
    ring = [(mid + 0.51 * math.cos(2 * PI * k / 20), 8.35 + 0.51 * math.sin(2 * PI * k / 20)) for k in range(20)]
    f.hull([(a, y, d) for a, y in ring for d in (0.0, 0.01)], "paint_black", detail=False)
    for k in range(6):
        y = 7.97 + k * 0.145
        h = math.sqrt(max(0.0, 0.5 ** 2 - (y - 8.35) ** 2))
        f.hull([(a, y + e + g, d) for a in (mid - h, mid + h) for e, d in ((0.09, 0.012), (0.0, 0.05)) for g in (0.0, 0.014)], "timber_painted_white")
    # The painted sign, on a dark ground the weather has had most of.
    coat(f, -24.95, -20.0, 3.5, 5.75, 0.004, "brick_painted", ((-24.7, 3.9, 0.9, 0.7), (-20.3, 5.5, 0.9, 0.5), (-22.4, 5.72, 0.8, 0.2),
         (-21.0, 3.55, 1.1, 0.35), (-23.4, 4.8, 0.5, 0.12), (-20.1, 4.4, 0.4, 0.5)), colour=(0.22, 0.27, 0.34), du=0.09, seed=6, jag=0.45, frayed=0.12)
    for body, y, size in (("FRESH FISH", 5.02, 0.55), ("LANDED DAILY", 4.45, 0.36), ("ICE  SALT  HERRING", 3.98, 0.27), ("MKT ROAD & QUAY", 3.62, 0.2)):
        f.text(body, -22.5, y, 0.004, size, "render_grey", depth=0.002)
    # South of the door: a way in that was bricked up, tie plates, a vent.
    f.box(-13.4, -12.0, 0.78, 2.55, -0.02, 0.012, "blockwork_painted", detail=False)
    f.lintel(-13.4, -12.0, 2.55, h=0.26, d=0.05)
    for a, y in ((-22.5, 6.05), (-12.5, 5.2), (-19.9, 6.9), (-15.1, 6.9)):
        tie_plate(f, a, y)
    vent(f, -10.9, 3.0, 0.5, 0.4)
    f.downpipe(-9.75, STREET, 6.1, d=0.1)
    streak(-35.0, 8.0, -17.1, -PI / 2, 0.4, 1.7, "brick_warehouse", False, color=(0.5, 0.5, 0.48), w=0.6)
    streak(-35.0, 3.5, -16.6, -PI / 2, 0.3, 0.8, "brick_warehouse", False, color=(0.5, 0.5, 0.48), w=0.6, seed=2)
    band((-35.0, -15.4), (-35.0, -9.7), -PI / 2, 0.78, 1.6, "brick_warehouse", False, color=(0.62, 0.68, 0.45), w=0.6, seed=4)


def tie_plate(f, a, y, r=0.2):
    """The cast cross at the end of a tie rod."""
    for t in (PI / 4, -PI / 4):
        c, s = math.cos(t), math.sin(t)
        f.hull([(a + c * u - s * v, y + s * u + c * v, d) for u in (-r, r) for v in (-0.035, 0.035) for d in (0.0, 0.035)], "rust_heavy")
    cylinder = [(a + 0.06 * math.cos(k * PI / 3), y + 0.06 * math.sin(k * PI / 3)) for k in range(6)]
    f.hull([(p, q, d) for p, q in cylinder for d in (0.0, 0.075)], "rust_heavy")


def vent(f, a, y, w=0.45, h=0.3):
    """A cast air brick, or a louvred vent in its frame."""
    f.box(a - w / 2, a + w / 2, y, y + h, -0.005, 0.02, "paint_black")
    n = max(3, round(h / 0.075))
    for k in range(n):
        yy = y + h * k / n
        f.hull([(p, yy + e + g, d) for p in (a - w / 2, a + w / 2) for e, d in ((h / n * 0.9, 0.018), (0.0, 0.05)) for g in (0.0, 0.006)], "steel_galv")
    for p in (a - w / 2, a + w / 2):
        f.box(p - 0.02, p + 0.02, y - 0.02, y + h + 0.02, 0.0, 0.055, "steel_galv")


def south_side(b):
    """To Market Lane: the plain back, patched for a hundred years."""
    f, wall = b.face["S"], b.walls["S"]
    b.door("S", -27.0, -24.5, h=2.55, frame="timber_painted_blue")
    f.box(-27.35, -24.15, 2.7, 2.95, -0.05, 0.02, "rust_heavy", detail=False)  # a steel joist for a lintel
    f.course(-35.0, -15.0, STREET, 0.45, 0.05, "kerb_stone", ((-27.05, -24.45),))
    # Render over the lower wall east of the door, coming away.
    coat(f, -24.1, -19.05, 0.45, 3.35, 0.022, "render_white", ((-23.9, 3.3, 0.7, 0.5), (-22.4, 0.8, 0.7, 0.5), (-20.5, 3.4, 1.2, 0.35),
         (-20.9, 1.9, 0.35, 0.5), (-24.1, 1.3, 0.3, 0.8), (-19.2, 0.5, 0.5, 0.7)), colour=(0.78, 0.78, 0.72), du=0.05, seed=12, frayed=0.05)
    # High lights: two still glazed, two blocked up.
    b.window("S", -22.6, -21.5, 3.85, 5.1, frame="timber_painted_white", lintel="arch", panes=(3, 4))
    b.window("S", -33.7, -32.6, 3.85, 5.1, frame="timber_painted_white", lintel="arch", panes=(3, 4))
    for a, look in ((-30.0, "blockwork_painted"), (-18.9, "brick_painted")):
        f.box(a, a + 1.1, 3.85, 5.1, -0.02, 0.01, look, detail=False)
        f.sill(a, a + 1.1, 3.85)
        f.arch(a, a + 1.1, 5.1)
    for k in range(66):
        a = -34.95 + k * 0.3
        f.box(a, a + 0.15, 5.8, 5.95, -0.01, 0.06, "brick_warehouse")
    f.course(-35.0, -15.0, 5.95, 0.16, 0.1, "brick_warehouse", bevel=0.0)
    f.gutter(-34.9, -20.5, 6.27, d=0.1)
    f.gutter(-19.6, -15.0, 6.22, d=0.1)
    f.downpipe(-28.0, STREET, 6.15, d=0.08)
    f.downpipe(-15.6, STREET, 6.15, look="rust_heavy", d=0.08)
    # The gutter leaks where a length is gone, and the wall under it shows it.
    streak(-20.05, 5.75, -9.0, 0.0, 1.1, 3.6, "brick_warehouse", False, color=(0.5, 0.62, 0.36), w=0.6, seed=5)
    streak(-27.7, 5.7, -9.0, 0.0, 0.5, 2.6, "brick_warehouse", False, color=(0.55, 0.55, 0.5), w=0.5, seed=6)
    streak(-24.7, 2.7, -8.975, 0.0, 0.25, 1.3, "brick_warehouse", False, w=0.6, seed=7)
    band((-35.0, -9.0), (-27.4, -9.0), 0.0, 0.45, 1.3, "brick_warehouse", False, color=(0.62, 0.68, 0.45), w=0.6, seed=8)
    for a in (-31.4, -24.6, -17.0):
        tie_plate(f, a, 5.45)
    # Conduit from the plant room along the wall to a bulkhead lamp by the door.
    f.tube([(-19.0, 3.12, 0.03), (-24.0, 3.12, 0.03), (-24.0, 3.3, 0.03)], 0.014, "steel_galv")
    f.box(-24.12, -23.88, 3.28, 3.5, 0.0, 0.12, "steel_painted_dark")
    f.box(-24.08, -23.92, 3.31, 3.47, 0.12, 0.16, "bulb")
    light(-24.0, 3.35, -8.5, 0.7, (1.0, 0.84, 0.62), 5.0, size=0.15)
    f.boarded_door(-34.4, -33.5, 0.15, 2.15, d=0.0, look="timber_painted_green")
    f.lintel(-34.4, -33.5, 2.17, look="kerb_stone")
    vent(f, -29.0, 0.9, 0.4, 0.25)
    vent(f, -23.0, 2.2, 0.5, 0.35)


def east_side(b):
    """To the ice passage: no sun, moss to the waist, and the brine pipes."""
    f, wall = b.face["E"], b.walls["E"]
    b.door("E", -17.0, -14.5, h=2.55, frame=None)
    f.box(-17.3, -14.2, 2.7, 2.98, -0.05, 0.03, "concrete_wall", detail=False)
    for p, q in ((-26.0, -17.0), (-14.5, -9.0)):
        band((-14.994, p), (-14.994, q), PI / 2, 0.0, 1.45, "brick_warehouse", False, color=(0.5, 0.66, 0.34), w=0.6, seed=9)
    # The gable over the passage, plain brick with a hoist hatch.
    top = EAVE + SLOPE * 8.5
    f.hull([(a, y, d) for a, y in ((-26.0, EAVE - 0.001), (-9.0, EAVE - 0.001), (RIDGE_Z, top + 0.03)) for d in (-T, 0.0)], "brick_warehouse", detail=False)
    for s in (-1, 1):
        pt = lambda t: (RIDGE_Z + s * (8.8 - t), EAVE - 0.15 + SLOPE * t)  # noqa: B023, E731
        f.hull([(a, y + e, d) for a, y in (pt(0), pt(8.8)) for e in (-0.02, 0.24) for d in (0.1, 0.14)], "timber_painted_white", detail=False)
    f.boarded_door(-18.6, -17.2, 4.5, 6.6, d=0.0, look=RED)
    f.sill(-18.7, -17.1, 4.5, d=0.2, h=0.16)
    f.lintel(-18.6, -17.2, 6.62)
    f.box(-17.98, -17.82, 7.05, 7.27, -0.02, 1.25, "timber_tarred", detail=False)
    f.tube([(-17.9, 7.0, 1.1), (-17.9, 5.5, 1.1)], 0.012, "rust_heavy")
    f.tube([(-17.9, 5.5, 1.1), (-17.86, 5.38, 1.1), (-17.9, 5.3, 1.1), (-17.97, 5.36, 1.1)], 0.016, "rust_heavy")
    # Buttress piers, one cut back for the pipes.
    for a in (-24.0, -12.0):
        f.pilaster(a, 0.7, STREET, 5.2, 0.16, "brick_warehouse")
        f.hull([(p, y, d) for p in (a - 0.35, a + 0.35) for y, d in ((5.2, 0.0), (5.2, 0.16), (5.5, 0.0))], "sandstone_trim")
    # Lagged brine pipes from the ice plant, on brackets, dropping into the cold room.
    for k, (r, look) in enumerate(((0.085, "render_white"), (0.085, "render_white"), (0.045, "rust_heavy"))):
        y, d = 3.75 - k * 0.24, 0.24
        f.tube([(-26.0, y, d), (-20.4 - k * 0.35, y, d), (-20.2 - k * 0.35, y - 0.2, d), (-20.2 - k * 0.35, 2.5, d), (-20.2 - k * 0.35, 2.35, 0.0)],
               r, look, sides=10, detail=False)
        for a in (-25.2, -23.3, -21.9):
            f.box(a - 0.1, a + 0.1, y - r - 0.012, y + r + 0.012, d - r - 0.012, d + r + 0.012, "steel_galv")
    for a in (-25.2, -23.3, -21.9):
        f.box(a - 0.03, a + 0.03, 3.05, 3.95, 0.0, 0.05, "rust_heavy")
        f.box(a - 0.03, a + 0.03, 3.1, 3.16, 0.0, 0.36, "rust_heavy")
    streak(-15.0, 3.1, -20.9, PI / 2, 0.7, 2.6, "brick_warehouse", False, color=(0.6, 0.6, 0.55), w=0.45, seed=14)
    streak(-15.0, 3.1, -23.3, PI / 2, 0.3, 2.0, "brick_warehouse", False, w=0.55, seed=15)
    # The insulated door, run back along its rail.
    f.box(-17.2, -11.8, 2.86, 2.94, 0.05, 0.14, "steel_galv", detail=False)
    f.box(-14.4, -12.5, 0.2, 2.78, 0.05, 0.15, "steel_galv", bevel=0.02, detail=False)
    for a in (-14.1, -12.8):
        f.box(a - 0.05, a + 0.05, 2.7, 2.92, 0.12, 0.18, "steel_painted_dark")
    f.box(-14.25, -14.17, 1.1, 1.5, 0.15, 0.22, "steel_painted_dark")
    f.text("KEEP SHUT", -13.35, 1.75, 0.15, 0.2, "paint_red", depth=0.003, detail=True)
    vent(f, -10.4, 2.2, 0.6, 0.6)
    f.downpipe(-9.4, STREET, 6.1, look="rust_heavy", d=0.08)


# --- Inside -----------------------------------------------------------------------------
# Where barrows and feet go: door to door, round the slabs.
RUNS = [[(-30.75, -25.6), (-30.9, -20.0), (-31.2, -17.2)], [(-34.6, -17.25), (-26.6, -17.6), (-22.4, -20.0), (-21.4, -22.4)],
        [(-25.25, -25.6), (-26.3, -21.0), (-26.6, -13.0), (-25.75, -9.4)], [(-25.25, -24.6), (-21.4, -22.4)], [(-22.4, -20.0), (-22.6, -13.5), (-25.75, -9.4)]]
HALL_FALLS = {
    "N": ((-33.6, 2.2, 1.3, 0.7), (-23.0, 0.5, 0.6, 0.35), (-28.4, 1.2, 0.3, 0.25)),
    "S": ((-30.4, 0.6, 0.8, 0.4), (-22.6, 2.4, 0.4, 0.4)),
    "W": ((-24.7, 1.9, 0.8, 1.0), (-13.4, 1.1, 0.35, 0.5), (-10.2, 2.5, 0.6, 0.3)),
    "P": ((-19.0, 0.55, 0.9, 0.35), (-14.9, 2.3, 0.45, 0.35)),
}


def tiling(face, a0, a1, y0, y1, openings, falls, seed, band_at=1.275):
    """White glazed tile with a green band and capping, whole tiles missing."""
    kw = {"openings": openings, "falls": falls, "seed": seed}
    skin(face, a0, a1, WALK - 0.02, WALK + 0.15, 0.0, 0.036, "tiles_white", colour=GREEN, rough=0.8, **kw)
    skin(face, a0, a1, WALK + 0.15, band_at, 0.0, 0.03, "tiles_white", **kw)
    skin(face, a0, a1, band_at, band_at + 0.15, 0.0, 0.031, "tiles_white", colour=GREEN, rough=0.8, **kw)
    skin(face, a0, a1, band_at + 0.15, y1 - 0.075, 0.0, 0.03, "tiles_white", **kw)
    skin(face, a0, a1, y1 - 0.075, y1, 0.0, 0.045, "tiles_white", colour=GREEN, rough=0.8, **kw)
    for a, y, ra, ry in falls:
        p, q = max(a0, a - ra * 1.35), min(a1, a + ra * 1.35)
        lo, hi = max(WALK, y - ry * 1.35), min(y1 - 0.01, y + ry * 1.35)
        spans = [(p, q)]
        for o in openings:
            spans = [s for s0, s1 in spans for s in ((s0, min(s1, o[0])), (max(s0, o[1]), s1)) if s[1] - s[0] > 0.02]
        for s0, s1 in spans:
            face.box(s0, s1, lo, hi, 0.0, 0.012, "concrete_wall", detail=False)


def hall_floor():
    """Concrete laid to fall to two gutters, worn pale where the barrows ran."""
    x0, x1, z0, z1 = -34.65, SPLIT[0], -25.65, -9.35
    clip(-35.0 + T, -15.0 - T, STREET, WALK, z0, z1, "concrete", sight=False)
    gutters = (-30.25, -25.95)
    nx, nz = 27, 32
    rng = random.Random(8)
    verts, cols = [], []
    for j in range(nz + 1):
        for i in range(nx + 1):
            x, z = x0 + (x1 - x0) * i / nx, z0 + (z1 - z0) * j / nz
            near = min(abs(x - g) for g in gutters)
            wet = math.exp(-((near / 0.7) ** 2))
            heap = math.exp(-(((x + 33.4) / 1.6) ** 2 + ((z + 24.4) / 1.6) ** 2))
            drip = math.exp(-(((x + 26.6) / 1.3) ** 2 + ((z + 17.5) / 1.5) ** 2))
            verts.append((x, WALK - 0.022 * wet - 0.006 * rng.random(), z))
            k = (1.0 - 0.34 * wet) * rng.uniform(0.86, 1.0) * (1 - 0.35 * drip) * (1 - 0.3 * heap)
            # Green with a century of wash-down, scrubbed pale where the barrows run.
            run = max(math.exp(-((finish._near(x, z, line) / 0.9) ** 2)) for line in RUNS)
            rim = math.exp(-((min(x - x0, x1 - x, z - z0, z1 - z) / 0.5) ** 2))
            k *= (0.50 + 0.42 * run) * (1 - 0.3 * rim)
            cols.append((k * (0.80 + 0.18 * run), k, k * (0.90 + 0.06 * run), max(0.3, 0.85 - 0.5 * wet - 0.5 * drip)))
    m = nx + 1
    faces = [(j * m + i, (j + 1) * m + i, (j + 1) * m + i + 1, j * m + i + 1) for j in range(nz) for i in range(nx)]
    PARTS.append({"kind": "painted", "look": "floor_concrete_sealed", "verts": verts, "faces": faces, "colors": cols, "smooth": True})
    for g in gutters:
        a, b = z0 + 0.5, z1 - 0.6
        deco(g - 0.15, g + 0.15, WALK - 0.03, WALK - 0.012, a, b, "paint_black", faces="top")
        for s in (-1, 1):
            deco(g + s * 0.15 - 0.02, g + s * 0.15 + 0.02, WALK - 0.03, WALK - 0.004, a, b, "rust_heavy", detail=False)
        n = 28
        for k in range(n):
            p, q = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
            if (k * 5 + int(-g)) % 13 == 4:  # a grating lifted and never put back
                continue
            for e in range(5):
                x = g - 0.1 + e * 0.05
                deco(x - 0.011, x + 0.011, WALK - 0.02, WALK - 0.004, p + 0.01, q - 0.01, "rust_heavy", detail=True, faces="top")
            deco(g - 0.13, g + 0.13, WALK - 0.02, WALK - 0.005, p + 0.005, p + 0.035, "rust_heavy", detail=True)


def auction_slab(x0, x1, z0, z1, seed, broken=None):
    """A buyers' slab: granite on a glazed-brick base, lipped, drained at one end."""
    rng = random.Random(seed)
    blocker(x0, x1, WALK, WALK + 0.9, z0, z1, surface="concrete")
    f = 0.07
    deco(x0 + f + 0.05, x1 - f - 0.05, WALK, WALK + 0.12, z0 + f + 0.05, z1 - f - 0.05, "paint_black")
    deco(x0 + f, x1 - f, WALK + 0.12, WALK + 0.72, z0 + f, z1 - f, "tiles_white")
    for face, a0, a1 in ((Face("z", x0 + f, -1), z0 + f, z1 - f), (Face("z", x1 - f, 1), z0 + f, z1 - f),
                         (Face("x", z0 + f, -1), x0 + f, x1 - f), (Face("x", z1 - f, 1), x0 + f, x1 - f)):
        tinted(face, a0 - 0.004, a1 + 0.004, WALK + 0.57, WALK + 0.72, -0.01, 0.006, "tiles_white", GREEN, 0.8, False)
        for a in (a0, a1):  # an iron angle up each corner
            face.box(a - 0.035, a + 0.035, WALK + 0.1, WALK + 0.72, -0.01, 0.009, "rust_heavy")
        n = max(1, round((a1 - a0) / 1.6))
        for k in range(1, n):
            a = a0 + (a1 - a0) * k / n
            face.box(a - 0.14, a + 0.14, WALK + 0.17, WALK + 0.35, 0.0, 0.014, "paint_black")
    n = round((z1 - z0) / 1.6)
    for k in range(n):
        a, b = z0 + (z1 - z0) * k / n + 0.004, z0 + (z1 - z0) * (k + 1) / n - 0.004
        h = rng.uniform(-0.006, 0.004)
        if k == broken:  # split across, one half tipped off its bed
            c = a + (b - a) * 0.45
            deco(x0, x1, WALK + 0.72, WALK + 0.86, a, c, "kerb_stone", bevel=0.015)
            PARTS.append({"kind": "hull", "look": "kerb_stone", "points": [
                (x, WALK + y + e, z) for x, dy in ((x0, -0.0), (x1, -0.16)) for z, y0 in ((c + 0.03, 0.70), (b, 0.72)) for e in (0.0, 0.14) for y in (y0 + dy,)]})
            continue
        deco(x0, x1, WALK + 0.72, WALK + 0.86 + h, a, b, "kerb_stone", bevel=0.015)
        for p, q in ((x0, x0 + 0.05), (x1 - 0.05, x1)):
            deco(p, q, WALK + 0.86, WALK + 0.9 + h, a, b, "kerb_stone", bevel=0.01)
    tube([((x0 + x1) / 2, WALK + 0.68, z1 - f), ((x0 + x1) / 2, WALK + 0.68, z1 + 0.02), ((x0 + x1) / 2, WALK + 0.03, z1 + 0.02)], 0.03, "rust_heavy")


def scales(x, y, z, yaw):
    """A counter scale: iron base, a pan, and a dial as big as a dinner plate."""
    c, s = math.cos(yaw), math.sin(yaw)

    def at(px, py, pz):
        return x + px * c + pz * s, y + py, z - px * s + pz * c

    def block(a, b, look):
        PARTS.append({"kind": "hull", "look": look, "detail": True,
                      "points": [at(p, q, r) for p in (a[0], b[0]) for q in (a[1], b[1]) for r in (a[2], b[2])]})

    block((-0.28, 0.0, -0.2), (0.28, 0.1, 0.2), "paint_green")
    block((-0.07, 0.1, -0.16), (0.07, 0.42, -0.06), "paint_green")
    tube([at(0, 0.1, 0.05), at(0, 0.2, 0.05)], 0.03, "steel_galv")
    block((-0.27, 0.19, -0.13), (0.27, 0.215, 0.24), "alu_brushed")
    for r, d0, d1, look in ((0.21, -0.17, -0.06, "paint_green"), (0.18, -0.06, -0.052, "paper_white")):
        PARTS.append({"kind": "hull", "look": look, "detail": True, "points": [
            at(r * math.cos(k * PI / 9), 0.56 + r * math.sin(k * PI / 9), d) for k in range(18) for d in (d0, d1)]})
    tube([at(0, 0.56, -0.045), at(-0.09, 0.68, -0.045)], 0.006, "paint_red", sides=4)
    for k in range(12):
        t = 2 * PI * k / 12
        tube([at(0.14 * math.cos(t), 0.56 + 0.14 * math.sin(t), -0.05), at(0.165 * math.cos(t), 0.56 + 0.165 * math.sin(t), -0.05)], 0.004, "paint_black", sides=3)


def rostrum():
    """The auctioneer's box in the south-east corner: two steps up, a desk to
    lean on, the tally board on the wall beside it."""
    x0, x1, z0, z1 = -23.1, SPLIT[0], -11.2, -9.35
    top = WALK + 0.9
    clip(x0, x1, STREET, top, z0, z1, "wood")
    deco(x0 + 0.05, x1, WALK, top - 0.05, z0 + 0.05, z1, RED)
    deco(x0 - 0.02, x1, top - 0.05, top, z0 - 0.02, z1, "timber_weathered", bevel=0.01)
    deco(x0 + 0.01, x1, WALK, WALK + 0.14, z0 + 0.01, z1, "timber_tarred")
    for face, a0, a1, n in ((Face("z", x0 + 0.05, -1), z0 + 0.1, z1 - 0.05, 3), (Face("x", z0 + 0.05, -1), x0 + 0.1, x1 - 1.05, 1)):
        for k in range(n):  # fielded panels
            p, q = a0 + (a1 - a0) * k / n + 0.05, a0 + (a1 - a0) * (k + 1) / n - 0.05
            face.box(p, q, WALK + 0.24, top - 0.14, 0.0, 0.03, RED, bevel=0.02, detail=False)
    for k in (0, 1):
        z = z0 - 0.32 * (2 - k)
        h = WALK + 0.3 * (k + 1)
        solid(x1 - 1.0, x1, STREET, h, z, z0, "timber_weathered", "wood", bevel=0.012)
    # Rail and desk on the hall side; the rail stops a body but not a look.
    for a, b in (((x0 + 0.06, z0 + 0.06), (x0 + 0.06, z1 - 0.05)), ((x0 + 0.06, z0 + 0.06), (x1 - 1.05, z0 + 0.06))):
        deco(min(a[0], b[0]) - 0.035, max(a[0], b[0]) + 0.035, top + 0.93, top + 0.99, min(a[1], b[1]) - 0.035, max(a[1], b[1]) + 0.035, RED, bevel=0.015)
        clip(min(a[0], b[0]) - 0.04, max(a[0], b[0]) + 0.04, top, top + 0.99, min(a[1], b[1]) - 0.04, max(a[1], b[1]) + 0.04, "wood", sight=False)
        n = max(2, round(math.dist(a, b) / 0.17))
        for k in range(n + 1):
            x, z = a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n
            if k in (0, n):
                deco(x - 0.045, x + 0.045, top, top + 1.08, z - 0.045, z + 0.045, RED, bevel=0.01)
                frustum(x, z, top + 1.08, top + 1.16, 0.055, 0.02, RED, 8, True)
            else:
                tube([(x, top, z), (x, top + 0.3, z), (x, top + 0.94, z)], 0.018, RED, sides=6)
    PARTS.append({"kind": "hull", "look": RED, "points": [
        (x, top + y + e, z) for x, y in ((x0 - 0.06, 0.97), (x0 + 0.42, 1.07)) for e in (0.0, 0.035) for z in (-10.8, -9.95)]})
    # On the desk: the day book, the bell, a mug.
    PARTS.append({"kind": "hull", "look": "paper_white", "detail": True, "points": [
        (x, top + y + e, z) for x, y in ((x0 + 0.02, 1.022), (x0 + 0.33, 1.087)) for e in (0.0, 0.02) for z in (-10.6, -10.15)]})
    frustum(x0 + 0.3, -10.05, top + 1.075, top + 1.17, 0.055, 0.03, "paint_yellow", 10, True)


TALLY = (("MAREN SKYE", "HADDOCK", "42", "1.85"), ("BONXIE", "COD", "18", "2.10"), ("GRACE ELLEN", "MACKEREL", "60", ".95"),
         ("STORMCOCK", "LING", "11", "1.40"), ("TWO SISTERS", "CRAB", "24", "2.60"))


def tally_board():
    """The buyers' chalk board along the partition, the last day's sale still on it."""
    f = Face("z", SPLIT[0], -1)
    a0, a1, y0, y1 = -18.9, -13.0, 2.82, 4.55
    f.box(a0, a1, y0, y1, 0.0, 0.05, "paint_black", detail=False)
    for b in ((a0 - 0.08, a1 + 0.08, y1, y1 + 0.1), (a0 - 0.08, a1 + 0.08, y0 - 0.1, y0), (a0 - 0.08, a0, y0, y1), (a1, a1 + 0.08, y0, y1)):
        f.box(*b, 0.0, 0.09, RED, bevel=0.01, detail=False)
    f.box(a0, a1, y0 - 0.14, y0 - 0.1, 0.0, 0.16, RED)
    look = "render_grey"
    f.text("BOAT", a0 + 1.05, y1 - 0.25, 0.051, 0.17, look, depth=0.002, detail=True)
    f.text("BOXES    PRICE", a1 - 1.0, y1 - 0.25, 0.051, 0.17, look, depth=0.002, detail=True)
    f.box(a0 + 0.1, a1 - 0.1, y1 - 0.33, y1 - 0.322, 0.05, 0.053, look)
    for a in (a0 + 2.05, a0 + 3.95, a0 + 4.9):
        f.box(a - 0.004, a + 0.004, y0 + 0.08, y1 - 0.08, 0.05, 0.053, look)
    left = a0  # the board faces west, so north is on the reader's left
    for k, (boat, fish, count, price) in enumerate(TALLY):
        y = y1 - 0.55 - k * 0.235
        for body, a in ((boat, left + 1.05), (fish, left + 2.95), (count, left + 4.45), (price, left + 5.35)):
            f.text(body, a, y, 0.051, 0.15, look, depth=0.002, detail=True)
    for a, y, w in ((-15.2, 3.0, 0.5), (-17.9, 3.75, 0.35)):  # a sleeve's wipe
        f.box(a - w, a + w, y - 0.07, y + 0.07, 0.0505, 0.052, "steel_painted_dark")
    clock(f, -20.2, 3.75, 0.36, 0.06)


def strip_curtain(face, a0, a1, y, keep, d=-0.1, drop=2.45, seed=0):
    """What is left of a PVC strip curtain: `keep` strips at each side, the
    middle torn short, on its rail."""
    rng = random.Random(seed)
    face.box(a0, a1, y - 0.06, y, d - 0.03, d + 0.03, "steel_galv")
    n = round((a1 - a0) / 0.2)
    for i in range(n):
        side = min(i, n - 1 - i)
        l = drop * rng.uniform(0.9, 1.0) if side < keep else rng.uniform(0.12, 0.4)
        p = a0 + i * 0.2
        k = 0.012 * (i % 2)
        w = rng.uniform(-0.05, 0.05)
        face.hull([(p + q + (w if e else 0), y - 0.03 - e * l, d + k + g) for q in (0.0, 0.21) for e in (0, 1) for g in (0.0, 0.003)], "glass_clear")


def cold_room(b):
    """Low, white, and stripped: rails and hooks, evaporators, racks, an ice bin."""
    x0, x1, z0, z1 = SPLIT[1], -15.0 - T, -26.0 + T, -9.0 - T
    solid(x0, x1, COLD_TOP, COLD_TOP + 0.15, z0, z1, "ceiling_panel")
    # Blue floor paint, gone where the barrows cross; a steel sill to the hall.
    finish.laid(x0, x1, z0, z1, WALK, "floor_concrete_sealed", (0.07, 0.27, 0.58), (0.58, 0.68, 0.72), [
        [(-19.75, z0), (-19.0, -21.5), (-18.2, -17.0), (x1, -15.75)], [(x0, -22.4), (-19.0, -21.5)], [(-18.2, -17.0), (-18.8, -12.0)]],
        blots=((-18.5, -15.75, 0.9, (0.20, 0.26, 0.28), 0.6), (-16.6, -11.6, 0.8, (0.5, 0.62, 0.66), 0.5), (-20.2, -13.4, 0.7, (0.30, 0.16, 0.12), 0.35)), wide=0.8, wear=0.75, seed=4)
    finish.threshold(SPLIT[0] - 0.04, SPLIT[1] + 0.04, -23.6, -21.2, look="steel_galv")
    faces = {"N": Face("x", z0, 1), "S": Face("x", z1, -1), "E": Face("z", x1, -1), "P": Face("z", x0, 1)}
    ways = {"N": ((-21.0, -18.5, 0, 2.7),), "S": (), "E": ((-17.0, -14.5, 0, 2.7),), "P": ((-23.6, -21.2, 0, 2.5),)}
    falls = {"N": ((-16.6, 2.6, 0.5, 0.4),), "S": ((-18.8, 1.2, 0.5, 0.3),), "E": ((-20.0, 0.6, 0.7, 0.3), (-11.5, 2.6, 0.4, 0.5)), "P": ((-13.0, 1.6, 0.4, 0.6),)}
    for i, (side, f) in enumerate(faces.items()):
        a0, a1 = (x0, x1) if side in "NS" else (z0, z1)
        kw = {"openings": ways[side], "falls": falls[side], "seed": 50 + i}
        skin(f, a0, a1, WALK - 0.02, WALK + 1.125, 0.0, 0.034, "tiles_white", colour=(0.09, 0.27, 0.50), **kw)
        skin(f, a0, a1, WALK + 1.125, WALK + 1.2, 0.0, 0.042, "tiles_white", colour=(0.03, 0.07, 0.17), **kw)
        skin(f, a0, a1, WALK + 1.2, COLD_TOP, 0.0, 0.03, "tiles_white", colour=(0.92, 0.95, 0.95), **kw)
        for a, y, ra, ry in falls[side]:
            f.box(a - ra * 1.35, a + ra * 1.35, max(WALK, y - ry * 1.35), y + ry * 1.35, 0.0, 0.012, "concrete_wall", detail=False)
        spans = [(a0, a1)]
        for o in ways[side]:
            spans = [s for s0, s1 in spans for s in ((s0, o[0] - 0.1), (o[1] + 0.1, s1)) if s[1] - s[0] > 0.1]
        for s0, s1 in spans:  # a bumper rail at barrow height
            f.box(s0, s1, 0.72, 0.86, 0.03, 0.075, "timber_weathered", bevel=0.01, detail=False)
    # Two hanging rails on brackets from the ceiling, hooks bunched where they were pushed.
    rng = random.Random(77)
    for x, start in ((-19.75, z0 + 0.6), (-17.3, z0 + 0.6)):
        bar((x, 3.02, start), (x, 3.02, z1 - 0.7), 0.025, 0.08, "steel_galv")
        for k in range(7):
            z = start + 0.4 + k * (z1 - z0 - 2.2) / 6
            tube([(x, COLD_TOP, z), (x, 3.05, z)], 0.02, "steel_galv", sides=6)
            deco(x - 0.07, x + 0.07, COLD_TOP - 0.02, COLD_TOP, z - 0.07, z + 0.07, "steel_galv", detail=True)
        for group in (-24.6, -20.2, -13.2, -10.8):
            for k in range(rng.randint(2, 5)):
                z = group + k * rng.uniform(0.09, 0.2)
                t = rng.uniform(-0.6, 0.6)
                c, s = math.cos(t), math.sin(t)
                tube([(x, 3.08, z), (x + 0.03, 3.1, z), (x + 0.035, 3.0, z), (x + 0.012, 2.94, z), (x + 0.012, 2.8, z),
                      (x + 0.012 + 0.045 * c, 2.74, z + 0.045 * s), (x + 0.012 + 0.08 * c, 2.8, z + 0.08 * s)], 0.007, "steel_galv", sides=5)
    # Evaporators under the ceiling at the south end, their drip trays and drain.
    for xa in (-20.3, -17.6):
        z = -10.0
        deco(xa - 0.95, xa + 0.95, 2.95, 3.5, z - 0.3, z + 0.3, "steel_galv", bevel=0.02)
        deco(xa - 1.0, xa + 1.0, 2.9, 2.95, z - 0.34, z + 0.34, "steel_galv")
        for dx in (-0.47, 0.47):
            ring = [(xa + dx + 0.22 * math.cos(k * PI / 8), 3.22 + 0.22 * math.sin(k * PI / 8)) for k in range(16)]
            PARTS.append({"kind": "hull", "look": "paint_black", "detail": True, "points": [(p, q, zz) for p, q in ring for zz in (z - 0.31, z - 0.3)]})
            for r in (0.08, 0.15, 0.22):
                tube([(xa + dx + r * math.cos(k * PI / 6), 3.22 + r * math.sin(k * PI / 6), z - 0.33) for k in range(13)], 0.005, "steel_galv", sides=4)
            for k in range(4):
                t = k * PI / 2 + 0.4
                tube([(xa + dx, 3.22, z - 0.33), (xa + dx + 0.22 * math.cos(t), 3.22 + 0.22 * math.sin(t), z - 0.33)], 0.006, "steel_galv", sides=4)
        tube([(xa + 0.9, 2.92, z + 0.2), (xa + 0.9, 2.7, z + 0.58), (xa + 0.9, 0.2, z + 0.58)], 0.02, "steel_galv")
    # The ice bin under the chute from the ice plant, half full of what has frozen to a lump, out of every way through.
    bx0, bx1, bz0, bz1 = -17.6, x1, -11.0, z1
    blocker(bx0, bx1, WALK, WALK + 1.05, bz0, bz1)
    for p in ((bx0, bx0 + 0.05, bz0, bz1), (bx0, bx1, bz0, bz0 + 0.05)):
        deco(p[0], p[1], WALK, WALK + 1.05, p[2], p[3], "steel_galv", bevel=0.01)
    vs, cs, n = [], [], 7
    for i in range(n + 1):
        for j in range(n + 1):
            u, v = i / n, j / n
            vs.append((bx0 + 0.05 + (bx1 - bx0 - 0.05) * u, WALK + 0.62 + 0.45 * u * v + rng.uniform(-0.04, 0.04), bz0 + 0.05 + (bz1 - bz0 - 0.05) * v))
            q = rng.uniform(0.85, 1.05)
            cs.append((0.5 * q, 0.57 * q, 0.62 * q, 0.35))
    fs = [(i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j) for i in range(n) for j in range(n)]
    PARTS.append({"kind": "painted", "look": "plate", "verts": vs, "faces": fs, "colors": cs, "smooth": False})
    PARTS.append({"kind": "hull", "look": "steel_galv", "points": [(x, y, z) for x, y in ((x1 - 0.9, 2.0), (x1 - 0.75, 2.45), (x1, 2.75), (x1, 2.2)) for z in (-10.55, -9.85)]})
    # Racks down the partition's back, south of its door: shelves of boxes.
    rx0, rx1, rz0, rz1 = x0 + 0.04, x0 + 0.62, -20.4, -17.4
    blocker(rx0, rx1, WALK, WALK + 1.95, rz0, rz1)
    for z in (rz0, (rz0 + rz1) / 2, rz1):
        for x in (rx0 + 0.02, rx1 - 0.02):
            deco(x - 0.02, x + 0.02, WALK, WALK + 1.95, z - 0.02, z + 0.02, "steel_galv")
    for y in (0.2, 0.78, 1.36, 1.9):
        deco(rx0, rx1, WALK + y, WALK + y + 0.035, rz0, rz1, "steel_galv")
    for k, (z, n_, col) in enumerate(((-20.0, 2, WHITE), (-19.2, 1, BLUE), (-18.4, 2, WHITE), (-17.8, 1, YELLOW))):
        for lv in (0.235, 0.815, 1.395):
            if (k * 3 + int(lv * 10)) % 5 == 1:
                continue
            for i in range(n_):
                fish_box((rx0 + rx1) / 2 + rng.uniform(-0.03, 0.03), WALK + lv + i * 0.2, z + rng.uniform(-0.04, 0.04), rng.uniform(-0.1, 0.1),
                         col if lv < 1 else BLUE, k, l=0.46, w=0.68)
    deco(rx0 + 0.05, rx0 + 0.07, WALK + 0.2, WALK + 1.9, rz0, rz1, "tiles_white")
    # Boxes left against the east wall, north of the way out.
    blocker(-16.2, x1, WALK, WALK + 1.0, -20.4, -18.6, surface="wood")
    for z, n_ in ((-20.0, 5), (-19.5, 5), (-19.0, 4)):
        box_stack(-15.78, z, WALK, n_, 0.0, (WHITE, WHITE, BLUE), seed=n_ + 5, fill=ICE)
    # The insulated door to the hall, slid back on its rail; fittings.
    p = faces["P"]
    p.box(-25.6, -21.0, 2.56, 2.64, 0.04, 0.12, "steel_galv", detail=False)
    p.box(-25.6, -23.65, 0.2, 2.55, 0.05, 0.16, "paint_white", bevel=0.03, detail=False)
    p.box(-23.9, -23.82, 1.1, 1.45, 0.16, 0.24, "steel_galv")
    p.text("CHILL 1", -24.7, 1.75, 0.16, 0.2, "paint_blue", depth=0.003, detail=True)
    for z in (-22.6, -13.4):
        deco(-19.2, -17.9, COLD_TOP - 0.1, COLD_TOP, z - 0.09, z + 0.09, "paint_white", bevel=0.01)
        deco(-19.15, -17.95, COLD_TOP - 0.13, COLD_TOP - 0.1, z - 0.06, z + 0.06, "diffuser_lit")
        light(-18.55, COLD_TOP - 0.2, z, 2.0, (0.86, 0.95, 1.0), 8.0, kind="spot", angle=68.0, size=0.5)
        light(-18.55, COLD_TOP - 0.35, z, 0.5, (0.86, 0.95, 1.0), 6.0, shadow=False)
    strip_curtain(b.room["E"], -17.0, -14.5, 2.7, 2, d=-0.12, seed=3)
    strip_curtain(p, -23.6, -21.2, 2.5, 1, d=-0.1, seed=4)
    # The brine mains from the ice plant, lagged and furred with frost, along the passage wall to the evaporators.
    e = faces["E"]
    for k, (r, y) in enumerate(((0.10, 3.28), (0.10, 3.02))):
        a = -20.2 - 0.35 * k
        e.tube([(a, 2.5, 0.0), (a, 2.5, 0.14), (a, y, 0.14), (-10.4 + 0.3 * k, y, 0.14), (-10.0, y, 0.6)], r, "render_white", sides=10, detail=False)
        for q in (-19.0, -17.4, -13.4, -11.8):
            e.box(q - 0.03, q + 0.03, y - r - 0.015, y + r + 0.015, 0.0, 0.26, "steel_galv")
    e.text("ICE HOUSE", -12.4, 1.95, 0.031, 0.62, "paint_navy", depth=0.003)
    p_text = faces["P"]
    p_text.text("ICE HOUSE", -16.0, 2.55, 0.031, 0.5, "paint_navy", depth=0.003)
    # A drain in the floor, and the wet round it.
    deco(-18.75, -18.25, WALK, WALK + 0.004, -16.0, -15.5, "rust_heavy", faces="top")
    for k in range(7):
        deco(-18.71 + k * 0.065, -18.68 + k * 0.065, WALK + 0.004, WALK + 0.008, -15.96, -15.54, "paint_black", detail=True, faces="top")
    stain(-18.5, -15.75, 1.3, "floor_concrete_sealed", False, y=WALK, color=DAMP, w=0.22, rough=0.4, seed=3)


def wreckage():
    """Under the hole: slates, laths and brick in the corner, clear of the arch."""
    cx, cz = -33.45, -24.45
    rubble(cx, cz, 1.05, 0.5, seed=23, base=WALK, chunks=34)
    COLLIDERS.append(("convex", "concrete", [(cx + r * math.cos(t), y, cz + r * math.sin(t)) for r, y in ((0.95, WALK), (0.45, WALK + 0.75))
                                             for t in (PI * i / 4 for i in range(8))]))
    rng = random.Random(5)
    for _ in range(85):
        t, q = rng.uniform(0, 2 * PI), 1.45 * math.sqrt(rng.random())
        x, z = cx + q * math.cos(t), cz + q * math.sin(t)
        if x < -34.5 or z < -25.5:
            continue
        y = WALK + max(0.0, 0.5 * (1 - q / 1.05)) + 0.02
        yaw, lean, roll = rng.uniform(0, PI), rng.uniform(-0.45, 0.45), rng.uniform(-0.3, 0.3)
        l, w = rng.uniform(0.1, 0.2), rng.uniform(0.07, 0.13)
        if q > 1.05:
            lean = roll = rng.uniform(-0.04, 0.04)
        pts = [(sx * l, sy * 0.005 + sx * l * math.sin(lean) + sz * w * math.sin(roll), sz * w * (1 if sx < 0 else rng.uniform(0.5, 1.0)))
               for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        PARTS.append({"kind": "hull", "look": "roof_slate", "detail": True, "points": [
            (x + a * math.cos(yaw) + c * math.sin(yaw), max(WALK, y + b), z - a * math.sin(yaw) + c * math.cos(yaw)) for a, b, c in pts]})
    for a, b, w in (((-34.5, 0.3, -23.2), (-33.0, 0.95, -24.9), 0.11), ((-32.6, 0.2, -23.4), (-34.2, 0.85, -24.3), 0.1), ((-34.3, 0.4, -25.4), (-34.52, 2.5, -24.4), 0.1),
                    ((-33.4, 0.62, -25.2), (-32.5, 0.2, -24.2), 0.07)):
        bar(a, b, w, w * 1.5, "timber_tarred")
    for k in range(9):  # sarking boards and laths hanging in the hole's edge
        x = -34.3 + k * 0.24
        l = rng.uniform(0.3, 1.1)
        y, z = roof_y(-23.0) + 0.02, -22.75 - 0.15 * (k % 3)
        bar((x, y, z), (x + rng.uniform(-0.1, 0.1), y - l * 0.8, z - l * 0.5), 0.12, 0.02, "timber_weathered", True)


def hall(b):
    x0, z0, z1 = -34.65, -25.65, -9.35
    room = {"N": Face("x", z0, 1), "S": Face("x", z1, -1), "W": Face("z", x0, 1), "P": Face("z", SPLIT[0], -1)}
    ways = {"N": ((-32.0, -29.5, 0, 2.7), (-26.5, -24.0, 0, 2.7)), "S": ((-27.0, -24.5, 0, 2.7),), "W": ((-18.5, -16.0, 0, 2.7),),
            "P": ((-23.6, -21.2, 0, 2.5),)}
    for i, (side, f) in enumerate(room.items()):
        a0, a1 = (x0, SPLIT[0]) if side in "NS" else (z0, z1)
        tiling(f, a0, a1, WALK, 2.7, ways[side], HALL_FALLS[side], 30 + i)
    # Gable ends and the partition's head, limewashed up to the slates.
    for f, a0, a1 in ((room["W"], z0, z1), (room["P"], z0, z1)):
        f.hull([(a, y, d) for a, y in ((a0, 5.55), (a1, 5.55), (a1, roof_y(a1) + 0.02), (RIDGE_Z, roof_y(RIDGE_Z) + 0.02), (a0, roof_y(a0) + 0.02))
                for d in (0.0, 0.012)], "brick_painted", detail=False)
    PARTS.append({"kind": "hull", "look": "brick_painted", "points": [
        (x, y, z) for x in SPLIT for y, z in ((5.5, z0), (5.5, z1), (roof_y(z1), z1), (roof_y(RIDGE_Z), RIDGE_Z), (roof_y(z0), z0))]})
    for i, x in enumerate(TRUSSES):
        truss(x, bent=i == 0)
        for z in COLUMNS:
            column(x, z)
    # Two slabs, not in line, with room for a barrow all round each.
    auction_slab(-29.0, -27.5, -22.6, -18.4, 2, broken=2)
    auction_slab(-25.4, -23.9, -17.0, -13.8, 3)
    scales(-28.2, WALK + 0.87, -21.6, PI / 2)
    rostrum()
    tally_board()
    # The carved cod, gilded in 1887, that every sale was held under.
    finish.gilt_cod(-28.25, 4.55, RIDGE_Z, 2.5, 1.45)
    # Numbered stands on the far wall, and the rule about them.
    s = room["S"]
    finish.board(s, -31.0, 3.75, "BUYERS", 0.42, "timber_painted_navy", "sign_white", frame=RED)
    n = room["N"]
    finish.board(n, -28.0, 3.7, "HERRING", 0.36, "timber_painted_red", "sign_white", w=2.1)
    finish.board(n, -22.7, 3.7, "COD", 0.36, "timber_painted_navy", "sign_white", w=1.3)
    finish.conduit(room["P"], [(-24.4, 5.4), (-24.4, 1.7)])
    wreckage()
    for x, z in ((-30.25, -21.0), (-30.25, -13.5), (-25.95, -20.5), (-25.95, -13.0)):
        lamp_shade(x, 4.25, z, 6.6, 0.24)
        light(x, 4.2, z, 1.9, (1.0, 0.88, 0.70), 8.5, kind="spot", angle=66.0, size=0.35)
    light(-28.0, 6.5, RIDGE_Z, 1.4, (0.82, 0.90, 1.0), 13.0, shadow=False)  # the lantern's grey light
    # Boxes on the slabs: the last sale, never collected.
    rng = random.Random(3)
    for x, z, col, ice in ((-28.6, -20.0, YELLOW, None), (-27.95, -19.9, BLUE, ICE), (-25.0, -16.4, WHITE, ICE), (-24.35, -16.1, WHITE, ICE),
                           (-25.0, -15.4, ORANGE, None)):
        fish_box(x, WALK + 0.87, z, PI / 2 + rng.uniform(-0.12, 0.12), col, 1, fill=ice, l=0.7, w=0.42, h=0.16)
    # Stacks along the walls, the porters' in the south-west corner.
    for bx in ((-34.62, -34.05, -15.4, -12.5, 1.85), (-30.9, -28.0, -9.95, -9.38, 1.0)):
        blocker(bx[0], bx[1], WALK, WALK + bx[4], bx[2], bx[3], surface="wood")
    for k, z in enumerate((-15.0, -14.1, -13.05)):
        box_stack(-34.33, z, WALK, (9, 8, 9)[k], PI / 2, (WHITE, BLUE, BLUE), seed=k + 9)
    for k, x in enumerate((-30.4, -29.5, -28.55)):
        box_stack(x, -9.66, WALK, (5, 3, 5)[k], 0.0, (YELLOW, ORANGE, YELLOW), seed=k + 19)
    strip_curtain(b.room["S"], -27.0, -24.5, 2.7, 2, d=-0.12, seed=8)
    # A wash-down hose off its reel on the west wall, by the door.
    w = room["W"]
    for r, d in ((0.24, 0.16), (0.21, 0.2), (0.24, 0.24), (0.2, 0.28)):
        w.tube([(-19.7 + r * math.cos(k * PI / 8), 1.55 + r * math.sin(k * PI / 8), d) for k in range(17)], 0.02, "paint_red", sides=6)
    w.tube([(-19.46, 1.55, 0.2), (-19.44, 0.7, 0.2), (-19.3, 0.18, 0.3), (-18.9, 0.18, 0.6), (-19.4, 0.18, 1.0), (-20.2, 0.18, 0.8), (-20.6, 0.18, 1.1)], 0.02, "paint_red", sides=6)
    w.box(-19.78, -19.62, 1.45, 1.65, 0.03, 0.32, "steel_painted_dark")
    ring = [(-19.7 + 0.28 * math.cos(k * PI / 8), 1.55 + 0.28 * math.sin(k * PI / 8)) for k in range(16)]
    for d in (0.12, 0.31):
        w.hull([(a, y, d + e) for a, y in ring for e in (0.0, 0.01)], "paint_red")
    # A cable run and its switch box by the rostrum; the main water pipe round the south wall.
    s = room["S"]
    s.tube([(-34.6, 3.0, 0.09), (-27.6, 3.0, 0.09), (-27.6, 3.15, 0.09), (-23.9, 3.15, 0.09), (-23.9, 1.9, 0.09)], 0.035, "steel_galv", sides=8)
    for a in (-33.5, -31.0, -28.6, -25.4):
        s.box(a - 0.02, a + 0.02, 2.95, 3.22, 0.0, 0.13, "rust_heavy")


def gutting_bench():
    """The filleting bench along the partition's cold side: a steel trough of a
    table, its boards, a tap at each place and a drain into the floor."""
    x0, x1, z0, z1 = SPLIT[1] + 0.04, SPLIT[1] + 0.74, -14.9, -12.0
    top = WALK + 0.9
    blocker(x0, x1, WALK, top, z0, z1)
    deco(x0, x1, top - 0.05, top, z0, z1, "steel_galv", bevel=0.008)
    deco(x0, x0 + 0.02, top, top + 0.28, z0, z1, "steel_galv")
    deco(x1 - 0.03, x1, top, top + 0.04, z0, z1, "steel_galv")
    deco(x0 + 0.05, x1 - 0.06, WALK + 0.25, WALK + 0.28, z0 + 0.05, z1 - 0.05, "steel_galv")
    for z in (z0 + 0.06, (z0 + z1) / 2, z1 - 0.06):
        for x in (x0 + 0.05, x1 - 0.06):
            tube([(x, WALK, z), (x, top - 0.05, z)], 0.02, "steel_galv", sides=6)
    for k, z in enumerate((-14.25, -13.4, -12.55)):
        t = (0.05, -0.12, 0.03)[k]
        c, s = math.cos(t), math.sin(t)
        pts = [(x0 + 0.38 + a * c + b * s, top + y, z - a * s + b * c) for a in (-0.2, 0.2) for b in (-0.29, 0.29) for y in (0.0, 0.035)]
        PARTS.append({"kind": "hull", "look": ("paint_white", "timber_weathered", "paint_white")[k], "points": pts})
        tube([(x0 + 0.02, top + 0.2, z + 0.33), (x0 + 0.02, top + 0.42, z + 0.33), (x0 + 0.1, top + 0.47, z + 0.33), (x0 + 0.17, top + 0.42, z + 0.33), (x0 + 0.17, top + 0.34, z + 0.33)],
             0.012, "steel_galv", sides=6)
    # A filleting knife left on the middle board, a magnet strip with two more over it.
    bar((x0 + 0.42, top + 0.042, -13.55), (x0 + 0.42, top + 0.042, -13.33), 0.028, 0.004, "steel_galv", True)
    bar((x0 + 0.42, top + 0.05, -13.33), (x0 + 0.42, top + 0.05, -13.2), 0.026, 0.022, "paint_yellow", True)
    deco(x0 - 0.02, x0, WALK + 1.6, WALK + 1.65, -13.9, -13.1, "steel_painted_dark", detail=True)
    for z in (-13.75, -13.5):
        bar((x0 + 0.012, WALK + 1.68, z), (x0 + 0.012, WALK + 1.42, z), 0.004, 0.03, "steel_galv", True)
        bar((x0 + 0.018, WALK + 1.8, z), (x0 + 0.018, WALK + 1.67, z), 0.022, 0.026, "paint_yellow", True)
    tube([(x0 + 0.3, top - 0.05, -14.8), (x0 + 0.3, WALK + 0.35, -14.8), (x0 + 0.5, WALK + 0.05, -14.8)], 0.03, "steel_galv", sides=6)


def furniture():
    """What stands under the dressing (dressing_fish_market.tscn)."""
    blocker(-34.6, -33.35, WALK, WALK + 0.8, -10.15, -9.38, surface="wood")  # the porters' table
    blocker(-33.05, -32.45, WALK, WALK + 0.85, -10.15, -9.5)  # and chair
    blocker(-22.95, -21.45, WALK, WALK + 0.95, -25.62, -24.9, surface="wood")  # hand truck and salt barrel
    blocker(-24.2, -23.55, WALK, WALK + 0.95, -10.0, -9.38)  # bin
    blocker(-20.9, -20.1, WALK, WALK + 0.95, -9.95, -9.38)  # totes at the cold room's end
    blocker(-28.3, -27.6, STREET, 0.95, -26.85, -26.05, surface="wood")  # a barrel on the pier between the arches
    blocker(-35.65, -35.05, STREET, 0.5, -15.45, -14.25, surface="wood")  # the bench on the sunset side


def build():
    x0, x1, z0, z1 = FISH_MARKET
    b = Block(x0, x1, z0, z1, EAVE, "brick_warehouse", inner="brick_painted")
    north_front(b)
    west_gable(b)
    south_side(b)
    east_side(b)
    b.emit()
    main_roof()
    lantern()
    wall = Wall("z", z0 + T, z1 - T, WALK, 5.6, *SPLIT, "brick_painted")
    wall.door(-23.6, -21.2, 2.5, frame=False)
    wall.emit()
    hall_floor()
    hall(b)
    cold_room(b)
    gutting_bench()
    furniture()
