"""What lies on Saffron's ground: blown sand, kerbstones, patched and painted
tarmac, fallen plaster, papers, and what people dropped as they left. All of it
is thin geometry that nobody can trip on. No dependencies.
"""

from __future__ import annotations

import math
import random

import saffron_facades as F
import saffron_layout as L
import saffron_masonry as S
import slamcity_layout as K
from saffron_dressing import K_hull
from slamcity_layout import deco

PI = math.pi
STREET = S.STREET


def ground_at(x, z):
    """The look of the street under a point, or None indoors."""
    for (x0, x1, z0, z1), look, _surface in L.STREETS.values():
        if x0 <= x <= x1 and z0 <= z <= z1:
            return look
    return None


def blocked(x, z, r=0.0):
    """Whether a building or a piece of cover stands on a point."""
    for b in F.BUILDINGS:
        if b.x0 - r < x < b.x1 + r and b.z0 - r < z < b.z1 + r:
            return True
    return any(x0 - r < x < x1 + r and z0 - r < z < z1 + r for (x0, x1, z0, z1), _h, _s, _y in L.COVER.values())


def mound(x, z, rx, rz, h, look="dust_ground", seed=0, turn=0.0, y=STREET, rings=3, sides=16):
    """A low heap whose edge runs under the ground, so its outline is as
    ragged as the ground is flat: sand on a road, spilt grain."""
    c, s = math.cos(turn), math.sin(turn)
    sheet = S.Sheet(look, None, smooth=True)
    rows = []
    for r in range(rings + 1):
        t = r / rings
        row = []
        for k in range(sides):
            a = 2 * PI * k / sides
            wob = 0.62 + 0.76 * S.noise(math.cos(a) * 1.3 + seed * 3.1, math.sin(a) * 1.3 + seed * 1.7, seed)
            px, pz = math.cos(a) * rx * t * wob, math.sin(a) * rz * t * wob
            up = h * (1 - t * t) * (0.7 + 0.6 * S.noise(px * 1.1 + seed, pz * 1.1, seed + 5)) - 0.012 * (r == rings)
            row.append((x + px * c + pz * s, y + up, z - px * s + pz * c))
        rows.append(row)
    for a, b in zip(rows, rows[1:]):
        for k in range(sides):
            quad = [a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]]
            sheet.face(quad, (0.0, 1.0, 0.0))
    sheet.emit()


def patch(x, z, w, d, look, seed=0, turn=0.0, y=0.004):
    """A flat repair, cut square."""
    rng = random.Random(seed)
    c, s = math.cos(turn), math.sin(turn)
    pts = []
    for k in range(16):
        a = 2 * PI * k / 16
        q = 1.0 / max(abs(math.cos(a)), abs(math.sin(a)))
        q = q * rng.uniform(0.96, 1.02)
        px, pz = math.cos(a) * w / 2 * q, math.sin(a) * d / 2 * q
        pts.append((x + px * c + pz * s, STREET + y, z - px * s + pz * c))
    sheet = S.Sheet(look, None)
    sheet.face(pts, (0.0, 1.0, 0.0))
    sheet.emit()


def crumbs(x, z, n, spread, looks, seed, y=STREET, size=(0.03, 0.12)):
    """Broken plaster and brick."""
    rng = random.Random(seed)
    for _ in range(n):
        a, r = rng.uniform(0, 2 * PI), spread * rng.random() ** 0.7
        px, pz, q = x + math.cos(a) * r, z + math.sin(a) * r * 0.7, rng.uniform(*size) * (1.0 - 0.5 * r / spread)
        pts = []
        for _k in range(7):
            u, v = rng.uniform(0, 2 * PI), rng.uniform(-1, 1)
            w = math.sqrt(1 - v * v)
            pts.append((px + math.cos(u) * w * q, y + 0.3 * q + v * q * 0.55, pz + math.sin(u) * w * q * 0.8))
        K_hull(pts, rng.choice(looks), detail=q < 0.07)


def paper(x, z, seed, look="paper", y=STREET, size=(0.21, 0.297)):
    """A sheet, a corner of it lifting."""
    rng = random.Random(seed)
    a = rng.uniform(0, 2 * PI)
    c, s = math.cos(a), math.sin(a)
    w, d = size[0] / 2, size[1] / 2
    up = rng.uniform(0.01, 0.06)
    pts = [(-w, -d, 0.006), (w, -d, 0.006), (w, 0.0, 0.004), (w, d, up), (-w, d, 0.01), (-w, 0.0, 0.012)]
    world = [(x + p * c + q * s, y + h, z - p * s + q * c) for p, q, h in pts]
    sheet = S.Sheet(look, None, detail=True)
    sheet.face([world[0], world[1], world[2], world[5]], (0, 1, 0))
    sheet.face([world[5], world[2], world[3], world[4]], (0, 1, 0))
    sheet.emit()


def suitcase(x, z, turn, look="leather", w=0.68, d=0.42, h=0.2, y=STREET, open_=False, seed=0):
    """A dropped case; burst open, its clothes come out of it."""
    c, s = math.cos(turn), math.sin(turn)

    def block(x0, x1, y0, y1, z0, z1, lk, tilt=0.0, hinge=0.0, **kw):
        pts = []
        for px in (x0, x1):
            for py in (y0, y1):
                for pz in (z0, z1):
                    q, r = py, pz
                    if tilt:
                        ct, st = math.cos(tilt), math.sin(tilt)
                        q, r = hinge + (py - hinge) * ct - (pz - z0) * st, z0 + (pz - z0) * ct + (py - hinge) * st
                    pts.append((x + px * c + r * s, y + q, z - px * s + r * c))
        K_hull(pts, lk, **kw)

    hw, hd = w / 2, d / 2
    if not open_:
        block(-hw, hw, 0.0, h, -hd, hd, look)
        for q in (-hw * 0.55, hw * 0.55):
            block(q - 0.02, q + 0.02, -0.0, h + 0.008, -hd - 0.008, hd + 0.008, "leather_dark")
        block(-0.08, 0.08, h * 0.4, h * 0.55, hd, hd + 0.05, "leather_dark", detail=True)
        return
    block(-hw, hw, 0.0, h * 0.55, -hd, hd, look)
    block(-hw + 0.02, hw - 0.02, h * 0.55, h * 0.62, -hd + 0.02, hd - 0.02, "bed_linen")
    block(-hw, hw, h * 0.55, h * 1.05, -hd, hd, look, tilt=-1.9, hinge=h * 0.55)
    rng = random.Random(seed)
    for k in range(6):
        px, pz = rng.uniform(-0.7, 0.7), rng.uniform(-0.1, 0.8)
        q, r = x + px * c + pz * s, z - px * s + pz * c
        mound(q, r, rng.uniform(0.14, 0.26), rng.uniform(0.1, 0.2), 0.05, rng.choice(("cl_red", "cl_blue", "cl_white", "cl_teal", "cl_pink")), seed * 7 + k,
              rng.uniform(0, 3), rings=2, sides=9, y=y)


# --- The town's streets -------------------------------------------------------------------
def kerbs():
    """Worn kerbstones along the walls that stand on tarmac."""
    for b in F.BUILDINGS:
        if b.base > 0.1:
            continue
        for side, wall in b.walls.items():
            axis, out = F.SIDES[side]
            a0, a1 = b.span(side)
            face = b.face(side)
            spans = [(a0 - 0.02, a1 + 0.02)]
            for h in wall.holes:
                if h.y0 < 0.3:
                    spans = K._subtract(spans, h.a0 - 0.05, h.a1 + 0.05)
            for h in wall.hidden:
                spans = K._subtract(spans, h[0], h[1])
            for s0, s1 in spans:
                n = max(1, round((s1 - s0) / 0.85))
                for k in range(n):
                    p0, p1 = s0 + (s1 - s0) * k / n, s0 + (s1 - s0) * (k + 1) / n
                    m, f = (p0 + p1) / 2, face + out * 0.3
                    look = ground_at(*((m, f) if axis == "x" else (f, m)))
                    if not look or not look.startswith("tarmac") or blocked(*((m, f) if axis == "x" else (f, m))):
                        continue
                    rng = random.Random(f"{b.seed}{side}{k}{s0:.1f}")
                    if rng.random() < 0.08:
                        continue
                    h = 0.045 + rng.uniform(-0.012, 0.014)
                    f0, f1 = sorted((face + out * 0.02, face + out * (0.3 + rng.uniform(-0.012, 0.012))))
                    rect = (p0 + 0.008, p1 - 0.008, f0, f1) if axis == "x" else (f0, f1, p0 + 0.008, p1 - 0.008)
                    deco(rect[0], rect[1], STREET - 0.02, STREET + h, rect[2], rect[3], "stone_worn", bevel=0.018)


def roads():
    """Paint, patches, and drains on the tarmac."""
    for rect in ((-31.6, -20.6, -0.06, 0.06), (20.6, 31.6, -0.06, 0.06)):
        n = 5
        for k in range(n):
            a = rect[0] + (rect[1] - rect[0]) * (k + 0.2) / n
            deco(a, a + 1.25, STREET, STREET + 0.004, rect[2], rect[3], "pl_chalk", faces="top", bevel=0.0)
    for x0, x1, z in ((-40, -12, 27.2), (-14, 13, 32.4), (17, 40, 28.6)):
        n = int((x1 - x0) / 2.6)
        for k in range(n):
            a = x0 + 2.6 * k
            if not blocked(a + 0.6, z):
                deco(a, a + 1.2, STREET, STREET + 0.004, z - 0.055, z + 0.055, "pl_chalk", faces="top", bevel=0.0)
    # A crossing from the square to the caravanserai's gate side, worn away.
    for k in range(6):
        z = -3.1 + k * 1.1
        for x in (-31.4, 31.0):
            deco(x, x + 1.9, STREET, STREET + 0.004, z, z + 0.5, "pl_chalk", faces="top", bevel=0.0)
    rng = random.Random(5)
    for name in ("depot street", "school street", "river road west", "river road east", "crossing", "cinema street", "depot"):
        (x0, x1, z0, z1), _look, _s = L.STREETS[name]
        for k in range(int((x1 - x0) * (z1 - z0) / 45)):
            x, z = rng.uniform(x0 + 1, x1 - 1), rng.uniform(z0 + 1, z1 - 1)
            if not blocked(x, z, 0.5):
                patch(x, z, rng.uniform(0.7, 2.4), rng.uniform(0.6, 1.3), "asphalt_new", rng.randrange(999),
                      rng.choice((0.0, PI / 2)) + rng.uniform(-0.05, 0.05))


def fallen():
    """Plaster at the foot of the walls it came off, and litter blown along
    them."""
    rng = random.Random(19)
    for b in F.BUILDINGS:
        if b.base > 0.1:
            continue
        for side in b.walls:
            axis, out = F.SIDES[side]
            a0, a1 = b.span(side)
            face = b.face(side)
            for _k in range(max(1, int((a1 - a0) / 4.5))):
                a, f = rng.uniform(a0 + 0.5, a1 - 0.5), face + out * rng.uniform(0.25, 0.6)
                x, z = (a, f) if axis == "x" else (f, a)
                if ground_at(x, z) is None or blocked(x, z):
                    continue
                if any(h.a0 - 0.4 < a < h.a1 + 0.4 and h.y0 < 0.3 and getattr(h, "through", True) for h in b.open.get(side, ())):
                    continue
                crumbs(x, z, rng.randrange(5, 12), rng.uniform(0.35, 0.8), (b.look, b.look, "brick_mud", "render_coat"), rng.randrange(9999))
            for _k in range(max(1, int((a1 - a0) / 3.0))):
                a, f = rng.uniform(a0, a1), face + out * rng.uniform(0.3, 2.2)
                x, z = (a, f) if axis == "x" else (f, a)
                if ground_at(x, z) and not blocked(x, z, 0.1):
                    paper(x, z, rng.randrange(9999), rng.choice(("paper", "paper", "paper", "card", "cl_pink", "sp_salt")))
    # Flyers dropped over the depot and the square an hour ago.
    for cx, cz, r, n in ((-30.0, 0.5, 5.0, 26), (-15.5, 4.0, 4.5, 22), (15.5, -2.0, 5.0, 22), (28.0, 0.0, 5.0, 22), (-6.0, 32.5, 4.5, 14), (-18.0, -24.5, 4.0, 14)):
        for _k in range(n):
            a, q = rng.uniform(0, 2 * PI), r * math.sqrt(rng.random())
            x, z = cx + math.cos(a) * q, cz + math.sin(a) * q
            if ground_at(x, z) and not blocked(x, z, 0.1):
                paper(x, z, rng.randrange(9999), rng.choice(("paper", "sp_salt", "cl_pink")), size=(0.15, 0.21))


def left_behind():
    """Cases, a pushchair's worth of bundles, shoes: the way to the buses."""
    for x, z, turn, look, open_, seed in (
            (-37.0, -5.2, 0.3, "leather", False, 1), (-36.4, -5.4, 1.2, "leather_dark", False, 2), (-37.4, 3.9, 2.0, "plastic_blue", True, 3),
            (-31.0, 2.6, 0.8, "leather", True, 4), (-26.2, -3.2, 2.4, "leather_dark", False, 5), (-12.3, 3.2, 0.5, "plastic_red", True, 6),
            (36.9, -5.6, 0.2, "leather", False, 7), (36.4, -5.0, 1.7, "plastic_green", False, 8), (30.4, 3.0, 2.8, "leather", True, 9),
            (18.8, -0.6, 0.9, "leather_dark", False, 10), (-10.2, 28.6 + 0.9, 1.0, "leather", True, 11), (33.0, -29.3, 0.4, "plastic_blue", False, 12)):
        suitcase(x, z, turn, look, open_=open_, seed=seed)


def build():
    kerbs()
    roads()
    fallen()
    left_behind()
