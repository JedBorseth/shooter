"""Saffron's architecture: what turns a map's plain wall boxes into the houses
of an old market town. See the catalogue in tools/saffron_models.py.

Openings (`arch`, `window`, `door`, `roll_shutter`, `shopfront`) stand in a
rectangular hole of the wall: origin at the hole's bottom centre on the
wall's outer face, the reveal running back (-z) by `depth`. `facade` is a
whole house front with its holes cut, and `town_house` a whole house.
"""

from __future__ import annotations

import math

import saffron_kit as K
from saffron_kit import PI, TAU, add, box, coarse, crease, lathe, lite, move, moulding, pipe, ragged, rim, rng, saf, sheet, slab, sub, vary

PLASTERS = ["pl_ochre", "pl_sand", "pl_chalk", "pl_saffron", "pl_terracotta", "pl_rose", "pl_sand", "pl_mud", "pl_blue", "pl_mint"]
TIMBERS = ["tb_turquoise", "tb_blue", "tb_deepblue", "tb_green", "tb_grey", "tb_bare", "tb_turquoise", "tb_white"]
DAMP = (0.34, 0.24, 0.15)
SALT = (0.93, 0.87, 0.76)
# Pairs of stones that alternate round an opening or up a corner.
STONES = {"plain": ("stone", "stone"), "pale": ("stone_pale", "stone_pale"), "mixed": ("stone_pale", "stone"), "ablaq": ("stone_pale", "stone_rose"),
          "blue": ("stone_pale", "pl_blue"), "brick": ("brick_burnt", "brick_burnt")}


# --- Arch curves ------------------------------------------------------------------------
def arch_curve(kind, w, h, n=18):
    """The opening's edge from its left springing over to its right one:
    [(x, y), ...], `w` wide at the jambs and `h` high at the crown."""
    hw = w / 2
    if kind == "flat":
        return [(-hw, h), (hw, h)]
    if kind == "segment":
        rise = min(h * 0.4, w * 0.16)
        rad = (hw * hw + rise * rise) / (2 * rise)
        half = math.asin(hw / rad)
        return [(math.sin(t) * rad, h - rad + math.cos(t) * rad) for t in (-half + 2 * half * i / n for i in range(n + 1))]
    if kind == "round":
        return [(-math.cos(PI * i / n) * hw, h - hw + math.sin(PI * i / n) * hw) for i in range(n + 1)]
    bulge = 1.13 if kind.startswith("horseshoe") else 1.0
    e = {"pointed": 0.26, "horseshoe": 0.0, "horseshoe_pointed": 0.12, "multifoil": 0.12}.get(kind, 0.2) * w
    if kind == "multifoil":
        bulge = 1.10
    rad = hw * bulge + e
    rise = math.sqrt(max(1e-9, rad * rad - e * e))
    yc = h - rise
    low = math.acos(max(-1.0, min(1.0, (hw + e) / rad)))
    top = math.acos(e / rad)
    left = []
    for i in range(n // 2 + 1):
        a = -low + (top + low) * i / (n // 2)
        left.append((e - math.cos(a) * rad, yc + math.sin(a) * rad))
    curve = left + [(-x, y) for x, y in reversed(left[:-1])]
    if kind != "multifoil":
        return curve
    # Scallop the curve: seven or nine lobes bitten into it.
    lobes = 9 if w > 2.2 else 7
    pts = resample(curve, lobes)
    out = [pts[0]]
    for i in range(lobes):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rl = math.dist(pts[i], pts[i + 1]) / 2
        a0 = math.atan2(y0 - cy, x0 - cx)
        for k in range(1, 6):
            a = a0 - PI * k / 5
            out.append((cx + math.cos(a) * rl, cy + math.sin(a) * rl * 0.9))
    return out


def resample(curve, n):
    """n + 1 points at even spacing along a curve."""
    acc = [0.0]
    for i in range(1, len(curve)):
        acc.append(acc[-1] + math.dist(curve[i], curve[i - 1]))
    out = []
    k = 0
    for i in range(n + 1):
        t = acc[-1] * i / n
        while k < len(acc) - 2 and acc[k + 1] < t:
            k += 1
        span = acc[k + 1] - acc[k] or 1.0
        f = (t - acc[k]) / span
        out.append((K.lerp(curve[k][0], curve[k + 1][0], f), K.lerp(curve[k][1], curve[k + 1][1], f)))
    return out


def opening(kind, w, h, n=18):
    """The whole hole as a polygon, anticlockwise from its bottom left."""
    return [(-w / 2, 0.0), (w / 2, 0.0)] + list(reversed(arch_curve(kind, w, h, n)))


def shifted(poly, x, y):
    return [(px + x, py + y) for px, py in poly]


def stone(b, poly, z0, z1, look, bevel=0.012, m=None, tone=None, r=None, wear=0.0, detail=False):
    """One dressed stone: a convex outline standing z0 to z1 with its front
    edges chamfered."""
    n = len(poly)
    cx, cy = sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n
    area = sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(n))
    if area < 0:
        poly = list(reversed(poly))
    if coarse(b) and z1 - z0 < 0.09:
        sheet(b, poly, z1, look, m=m, tone=tone, detail=detail)
        return
    if lite(b) or bevel <= 0:
        slab(b, poly, z0, z1, look, m=m, tone=tone, detail=detail)
        return
    inner = []
    for x, y in poly:
        d = math.hypot(x - cx, y - cy) or 1.0
        k = max(0.3, 1 - bevel * 1.3 / d)
        inner.append((cx + (x - cx) * k, cy + (y - cy) * k))
    verts = [(x, y, z0) for x, y in poly] + [(x, y, z1 - bevel) for x, y in poly] + [(x, y, z1) for x, y in inner]
    faces = [tuple(range(2 * n, 3 * n))]
    base = K._tone(tone)
    tones = [base]
    under = K.UNDER.get(K.LOOKS.get(look, {}).get("set"), SALT)
    for i in range(n):
        j = (i + 1) % n
        faces += [(i, j, n + j, n + i), (n + i, n + j, 2 * n + j, 2 * n + i)]
        w = wear * r.choice((0.2, 0.5, 1.0)) if r and wear else 0.0
        tones += [base, (*under, w) if w > base[3] else base]
    add(b, look, verts, faces, color=("ftone", tones), detail=detail, m=m)


def voussoirs(b, kind, w, h, r, ring=0.32, z0=0.0, z1=0.05, looks=("stone_pale", "stone_rose"), count=None, m=None,
              key=True, flip=False):
    """The ring of wedge stones round an arch, alternating two stones."""
    if kind == "multifoil":
        kind = "horseshoe_pointed"
    curve = arch_curve(kind, w, h, 24)
    if kind in ("flat", "segment"):
        # A flat arch: stones splayed about a point far below.
        n = count or max(5, round(w / 0.24) | 1)
        for i in range(n):
            def at(t, up):
                x = -w / 2 + w * t
                fan = 1 + up / (w * 1.6)
                low = K.lerp(h, h, 0) if kind == "flat" else _on(curve, x)
                return (x * (1 + (fan - 1)), low + up)
            t0, t1 = i / n + 0.002, (i + 1) / n - 0.002
            tall = ring * (1.18 if key and i == n // 2 else 1.0)
            z = z1 + (0.02 if key and i == n // 2 else r.uniform(-0.004, 0.006))
            stone(b, [at(t0, 0), at(t1, 0), at(t1, tall), at(t0, tall)], z0, z, looks[i % len(looks)], m=m,
                  tone=vary(r, 0.12), r=r, wear=0.5)
        return
    length = sum(math.dist(curve[i], curve[i - 1]) for i in range(1, len(curve)))
    n = count or max(9, round(length / 0.24) | 1)
    if coarse(b):
        n = max(7, (n // 2) | 1)
    pts = resample(curve, n * 2)
    crown = max(p[1] for p in pts)
    hub = (0.0, crown - w * 0.5)

    def out(i, d):
        # Outward: square to the curve, straightened at the springing.
        a, c = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        tx, ty = c[0] - a[0], c[1] - a[1]
        k = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / k, tx / k
        if i == n and kind != "round":
            nx, ny = 0.0, 1.0
        return pts[i][0] + nx * d, pts[i][1] + ny * d

    del hub
    for i in range(n):
        a, mid, c = 2 * i, 2 * i + 1, 2 * i + 2
        is_key = key and i == n // 2
        d = ring * (1.2 if is_key else 1.0 + r.uniform(-0.03, 0.05))
        z = z1 + (0.025 if is_key else r.uniform(-0.005, 0.007))
        poly = [pts[a], pts[mid], pts[c], out(c, d), out(mid, d), out(a, d)]
        if is_key and kind != "round":
            top = out(mid, d * 1.02)
            poly = [pts[a], pts[mid], pts[c], out(c, d), top, out(a, d)]
        cx = sum(p[0] for p in poly) / 6
        cy = sum(p[1] for p in poly) / 6
        poly = [(cx + (x - cx) * 0.985, cy + (y - cy) * 0.985) for x, y in poly]
        stone(b, poly, z0, z, looks[(i + (1 if flip else 0)) % len(looks)], m=m, tone=vary(r, 0.12), r=r, wear=0.5)


def _on(curve, x):
    for i in range(1, len(curve)):
        (x0, y0), (x1, y1) = curve[i - 1], curve[i]
        if min(x0, x1) <= x <= max(x0, x1):
            return K.lerp(y0, y1, (x - x0) / ((x1 - x0) or 1.0))
    return curve[0][1]


def jamb_stones(b, w, y1, r, ring=0.32, z0=0.0, z1=0.05, looks=("stone_pale", "stone_rose"), m=None, y0=0.0, skip_at=None):
    """Long-and-short quoins up both sides of an opening."""
    n = max(1, round((y1 - y0) / (0.5 if coarse(b) else 0.32)))
    for s in (-1, 1):
        for i in range(n):
            a, c = K.lerp(y0, y1, i / n) + 0.003, K.lerp(y0, y1, (i + 1) / n) - 0.003
            far = ring * (1.0 if i % 2 == 0 else 0.68) * r.uniform(0.95, 1.05)
            poly = [(s * w / 2, a), (s * (w / 2 + far), a), (s * (w / 2 + far), c), (s * w / 2, c)]
            stone(b, poly, z0, z1 + r.uniform(-0.005, 0.006), looks[i % len(looks)], m=m, tone=vary(r, 0.12), r=r, wear=0.5)


@saf(dust=0.35, dirt=0.45)
def arch(b, kind="horseshoe_pointed", w=2.0, h=3.0, depth=0.4, top=None, look="pl_sand", ring=0.3, stones="ablaq", jambs=True,
         both=False, tiles=False, seed=0):
    """An arch set in a rectangular hole `w` x `top` (default just over its
    crown): the wall over it, its reveal, and its ring of stones."""
    r = rng("arch", seed)
    top = top or h + 0.12
    pal = STONES[stones]
    n = 12 if coarse(b) else 22
    if kind == "multifoil":
        # The lobes are cut in a plate halfway back.
        kind = "horseshoe_pointed"
        lobes = [(x, max(0.0005, y)) for x, y in opening("multifoil", w * 0.93, h - w * 0.06, n)]
        for z, back in ((-depth * 0.38, False), (-depth * 0.62, True)):
            sheet(b, opening(kind, w, h, n), z, "pl_chalk", holes=[lobes], back=back)
        rim(b, lobes, -depth * 0.62, -depth * 0.38, "pl_chalk", inward=True, skip_floor=0.001)
    hole = opening(kind, w - 0.001, h, n)
    curve = arch_curve(kind, w - 0.001, h, n)
    # The spandrels either side of the crown.
    over = [(-w / 2, curve[0][1])] + curve + [(w / 2, curve[-1][1]), (w / 2, top), (-w / 2, top)]
    over = [p for i, p in enumerate(over) if i == 0 or math.dist(p, over[i - 1]) > 1e-4]
    if kind != "flat" or top - h > 0.02:
        sheet(b, over, 0.0, look, grid=0.4, r=r)
        sheet(b, over, -depth, look, back=True)
    rim(b, hole, -depth, 0.0, look, inward=True, skip_floor=0.0)
    if ring:
        spring = curve[0][1]
        for z0, z1, turn in ((0.0, 0.05, None), (0.0, 0.05, move(0, 0, -depth, yaw=PI)))[: 2 if both else 1]:
            voussoirs(b, kind, w, h, r, ring, z0, z1, pal, m=turn)
            if jambs and spring > 0.4:
                jamb_stones(b, w, spring - 0.13, r, ring, z0, z1, pal, m=turn)
                for s in (-1, 1):
                    # Impost blocks the arch springs from.
                    m = turn or move()
                    box(b, s * (w / 2 - 0.05), s * (w / 2 + ring + 0.03), spring - 0.13, spring, -0.02, z1 + 0.035, "stone_pale", 0.015,
                        m=m, r=r, wear=0.5)
        # A bead where the reveal meets the ring.
        rim(b, hole, -0.001, 0.05, pal[0], inward=True, skip_floor=0.0)
    if tiles:
        # A raised rectangular frame (alfiz) filled with mosaic, cut round
        # the outside of the ring.
        y0, reach = curve[0][1], ring * 1.02
        line = arch_curve("horseshoe_pointed" if kind == "multifoil" else kind, w, h, 24)
        outer = []
        for k, (px, py) in enumerate(line):
            a, c = line[max(0, k - 1)], line[min(len(line) - 1, k + 1)]
            q = math.dist(a, c) or 1.0
            outer.append((px - (c[1] - a[1]) / q * reach, py + (c[0] - a[0]) / q * reach))
        outer = [p for p in outer if p[1] > y0 + 0.01]
        x = max(p[0] for p in outer) + 0.14
        y1 = h + ring * 1.2 + 0.24
        cut = [(outer[0][0], y0 + 0.001), *outer, (outer[-1][0], y0 + 0.001)]
        sheet(b, [(-x, y0), (x, y0), (x, y1), (-x, y1)], 0.012, "zellige", holes=[cut])
        frame(b, 2 * x, curve[0][1], y1, r, "stone_pale")


def frame(b, w, y0, y1, r, look, m=None, size=0.09, proud=0.07):
    """A raised moulding round three sides of a rectangle."""
    prof = [(0.0, -size / 2), (proud * 0.55, -size / 2), (proud, -size * 0.2), (proud, size * 0.2), (proud * 0.55, size / 2), (0.0, size / 2)]
    base = m if m is not None else move()
    moulding(b, w + size, prof, look, m=base @ move(0, y1, 0), r=r, chip=0.02)
    for s in (-1, 1):
        moulding(b, y1 - y0, prof, look, m=base @ move(s * w / 2, (y0 + y1) / 2, 0, roll=PI / 2), r=r, chip=0.02)


# --- Windows ---------------------------------------------------------------------------------
def _leaf(b, w, h, look, r, style, m, missing=0.0):
    """One shutter leaf, hinged at x = 0 and reaching to x = w, 35 mm thick,
    its front +z: louvred, boarded, or panelled."""
    t = 0.046
    st = 0.065
    tn = vary(r, 0.10)
    for x0 in (0.0, w - st):
        box(b, x0, x0 + st, 0, h, 0, t, look, 0.005, m=m, r=r, wear=0.8, tone=tn)
    if coarse(b):
        # Far off a leaf is a board with darker panels.
        box(b, 0, w, 0, h, 0, t, look, m=m, tone=tn)
        for lo, hi in ((0.08, h * 0.46), (h * 0.46 + 0.08, h - 0.08)):
            box(b, st, w - st, lo, hi, -0.002, t + 0.002, look, m=m, tone=-0.16, skip="lrud")
        return
    rails = (0.0, h * 0.46, h - 0.08) if h > 0.9 else (0.0, h - 0.08)
    for y0 in rails:
        box(b, st, w - st, y0, y0 + 0.08, 0.002, t - 0.002, look, 0.004, m=m, r=r, wear=0.7, tone=tn, skip="lr")
    if style == "louvre":
        for lo, hi in zip(rails, rails[1:]):
            lo += 0.08
            n = max(3, round((hi - lo) / (0.062 if lite(b) else 0.052)))
            for i in range(n):
                if r.random() < missing:
                    continue
                y = lo + (hi - lo) * (i + 0.5) / n
                d = 0.0 if r.random() > 0.06 else r.uniform(-0.05, 0.25)
                box(b, st, w - st, -0.030, 0.030, -0.003, 0.003, look, 0.0, m=m @ move(0, y, t / 2, pitch=-0.62 + d), tone=vary(r, 0.14), skip="lrud")
    else:
        n = max(2, round((w - 2 * st) / (0.16 if lite(b) else 0.11)))
        for i in range(n):
            if r.random() < missing:
                continue
            a = st + (w - 2 * st) * i / n
            box(b, a + 0.002, a + (w - 2 * st) / n - 0.002, 0.04, h - 0.04, 0.006, t - 0.010, look, 0.004, m=m, r=r, wear=0.5, tone=vary(r, 0.14), skip="ud" if lite(b) else "")
        if style == "panel":
            for lo, hi in zip(rails, rails[1:]):
                box(b, st + 0.05, w - st - 0.05, lo + 0.13, hi - 0.05, t - 0.012, t - 0.002, look, 0.004, m=m, r=r, wear=0.8, tone=tn, skip="b")
    for y in (h * 0.12, h * 0.86):
        # Strap hinges.
        box(b, -0.012, min(0.16, w * 0.5), y - 0.012, y + 0.012, t, t + 0.004, "st_iron", m=m, detail=True)


@saf(dust=0.4, dirt=0.0, ground=False)
def window(b, w=1.0, h=1.5, depth=0.25, kind="flat", style="louvre", state="ajar", color=None, look="pl_sand", surround="stone",
           grille=None, sill=True, hood=False, back=True, stones="plain", seed=0):
    """A window in a hole `w` x `h`: reveal, sill, lintel or arch, frame, and
    two shutter leaves. `state`: closed, ajar, open (folded back on the wall),
    broken (a leaf hanging, slats gone), or none. `grille`: bars, belly, or
    lattice. `back` closes the hole with a dark room and a pane; leave it off
    where a player shoots through."""
    r = rng("window", seed)
    color = color or r.choice(TIMBERS)
    hole = opening(kind, w, h, 10 if coarse(b) else 14)
    rim(b, hole, -depth, 0.0, look, inward=True)
    if surround == "stone":
        if kind == "flat":
            moulding(b, w + 0.42, [(0, 0), (0.05, 0), (0.055, 0.02), (0.055, 0.15), (0.035, 0.17), (0, 0.17)], "stone_pale",
                     m=move(0, h, 0), r=r, chip=0.02)
        else:
            voussoirs(b, kind, w, h, r, 0.16, 0, 0.035, STONES[stones])
    elif surround == "band":
        # A painted plaster band, as on whitewashed houses.
        band = [(x * (1 + 0.24 / w), y if y < 0.01 else h + (y - h) * (1 + 0.24 / w) + 0.12) for x, y in hole]
        slab(b, band, 0.0, 0.018, "pl_chalk", holes=[hole])
    elif surround == "timber":
        box(b, -w / 2 - 0.16, w / 2 + 0.16, h, h + 0.14, -0.06, 0.03, "tb_dark", 0.012, r=r, wear=0.6, warp=0.008)
    elif surround == "tile":
        n = max(3, round(w / 0.15))
        for i in range(n):
            t = [("gl_teal", "gl_white", "gl_blue", "gl_saffron")[(i + k) % 4] for k in range(2)]
            x = -w / 2 + w * (i + 0.5) / n
            for k in range(2):
                box(b, x - w / n / 2 + 0.003, x + w / n / 2 - 0.003, h + 0.03 + k * 0.13, h + 0.15 + k * 0.13, 0, 0.014, t[k], 0.003,
                    tone=vary(r, 0.15), skip="b")
    if sill:
        moulding(b, w + 0.22, [(-depth * 0.6, 0.012), (0.09, 0.0), (0.1, -0.02), (0.1, -0.06), (0.075, -0.075), (0.03, -0.11), (0, -0.12)][::-1],
                 "stone_pale", r=r, chip=0.025, step=0.4)
        for s in (-1, 1):
            K.streak(b, s * (w / 2 + 0.02), -0.1, 0.18, r.uniform(0.5, 1.1), r, strength=0.4)
        K.streak(b, 0, -0.12, w * 0.8, r.uniform(0.3, 0.8), r, strength=0.22)
    if hood:
        # A small tiled hood on brackets.
        for i in range(max(3, round((w + 0.5) / 0.17))):
            x = -(w + 0.5) / 2 + 0.17 * (i + 0.5)
            lathe(b, [(0.085, 0), (0.075, 0.42)], "roof_tile", 8, m=move(x, h + 0.33, 0.0, pitch=PI / 2 + 0.42, yaw=0), arc=PI, tone=vary(r, 0.2),
                  smooth=True, cap=False)
        box(b, -(w + 0.5) / 2, (w + 0.5) / 2, h + 0.22, h + 0.28, 0, 0.32, "tb_dark", 0.01, m=None, r=r, wear=0.4)
        for s in (-1, 1):
            pipe(b, [(s * w * 0.5, h - 0.02, 0.0), (s * w * 0.5, h + 0.1, 0.16), (s * w * 0.5, h + 0.22, 0.28)], 0.022, "tb_dark", 4)
    zf = -min(0.12, depth * 0.5)
    if state != "none":
        # The frame the leaves hang on.
        fr = 0.055
        for s in (-1, 1):
            box(b, s * (w / 2 - fr), s * w / 2, 0.0, _on(arch_curve(kind, w, h), s * w / 2 * 0.98) if kind != "flat" else h, zf - 0.05, zf, color,
                0.005, r=r, wear=0.6)
        if kind == "flat":
            box(b, -w / 2 + fr, w / 2 - fr, h - fr, h, zf - 0.05, zf, color, 0.005, r=r, wear=0.6)
        box(b, -w / 2 + fr, w / 2 - fr, 0, fr, zf - 0.05, zf, color, 0.005, r=r, wear=0.6)
    lh = h - 0.02 if kind == "flat" else _on(arch_curve(kind, w, h), w * 0.42) - 0.02
    lw = w / 2 - 0.01
    if state in ("closed", "ajar", "open", "broken"):
        for s in (-1, 1):
            hinge = move(s * w / 2, 0.01, zf + 0.004)
            swing = {"closed": 0.0, "ajar": r.choice((0.0, 0.35, 0.9)), "open": PI - 0.12, "broken": r.choice((0.5, 2.4))}[state]
            if state == "open":
                hinge = move(s * (w / 2 + 0.015), 0.01, 0.045)
            roll = 0.0
            if state == "broken" and s == 1:
                roll = -0.14
                hinge = move(s * w / 2, -0.03, 0.05)
                swing = 2.2
            elif state == "broken":
                swing = 0.3
            leaf_m = hinge @ move(yaw=-s * swing, roll=roll * -s)
            if s == 1:
                # Mirrored: the leaf reaches back toward the middle.
                leaf_m = leaf_m @ K.Matrix.Scale(-1, 4, (1, 0, 0))
            _leaf(b, lw, lh, color, r, style, leaf_m, missing=0.3 if state == "broken" else 0.03)
    if kind != "flat" and state in ("closed", "ajar"):
        # A fixed fanlight in the head of the arch.
        head = [p for p in arch_curve(kind, w - 0.04, h - 0.02, 12) if p[1] >= lh]
        if len(head) > 2:
            sheet(b, [(head[0][0], lh), *head, (head[-1][0], lh)], zf - 0.02, color)
            for i in range(1, 6):
                a = PI * i / 6
                pipe(b, [(0, lh, zf), (math.cos(a) * w * 0.42, lh + math.sin(a) * (h - lh) * 0.9, zf)], 0.012, color, 4, detail=True)
    if back:
        sheet(b, hole, -depth + 0.004, "v_dark")
        if state in ("open", "none", "broken", "ajar"):
            glass_sash(b, w, lh if kind != "flat" else h, zf - 0.06, r, broken=state == "broken", color="tb_white" if color != "tb_white" else "tb_grey")
    if grille:
        _grille(b, w, h, kind, grille, r)


def glass_sash(b, w, h, z, r, broken=False, color="tb_white"):
    """A casement behind the shutters: glazing bars and old glass."""
    if coarse(b):
        box(b, -0.025, 0.025, 0.03, h - 0.03, z - 0.02, z + 0.015, color, skip="udb")
        add(b, "glass_car", [(-w / 2, 0.0, z), (w / 2, 0.0, z), (w / 2, h, z), (-w / 2, h, z)], [(0, 1, 2, 3)])
        return
    fr = 0.045
    for x0, x1 in ((-w / 2 + 0.04, -w / 2 + 0.04 + fr), (-fr / 2, fr / 2), (w / 2 - 0.04 - fr, w / 2 - 0.04)):
        box(b, x0, x1, 0.03, h - 0.03, z - 0.02, z + 0.015, color, r=r, skip="udb" if lite(b) else "ud")
    for y in (0.04, h * 0.36, h * 0.68, h - 0.08):
        box(b, -w / 2 + 0.05, w / 2 - 0.05, y, y + 0.03, z - 0.018, z + 0.012, color, r=r, skip="lrudb" if lite(b) else "lr")
    if not broken:
        add(b, "glass_car", [(-w / 2 + 0.05, 0.05, z), (w / 2 - 0.05, 0.05, z), (w / 2 - 0.05, h - 0.05, z), (-w / 2 + 0.05, h - 0.05, z)],
            [(0, 1, 2, 3)])
    else:
        for cx in (-w / 4, w / 4):
            for s in range(3):
                x = cx + r.uniform(-0.12, 0.12)
                y = r.choice((0.08, h * 0.38, h - 0.09))
                d = 0.16 if y < h * 0.8 else -0.16
                add(b, "glass_car", [(x - 0.09, y, z), (x + 0.1, y, z), (x + r.uniform(-0.08, 0.08), y + d, z)], [(0, 1, 2) if d > 0 else (1, 0, 2)], detail=True)


def _grille(b, w, h, kind, style, r):
    look = "st_iron"
    if coarse(b):
        for i in range(1, 5):
            x = -w / 2 + w * i / 5
            box(b, x - 0.01, x + 0.01, 0, h * (1.0 if kind == "flat" else 0.85), 0.02, 0.035, look, skip="udb")
        return
    if style == "lattice":
        n = max(3, round(w / 0.16))
        for i in range(-round(h / 0.16), n + 1):
            for s in (-1, 1):
                x0 = -w / 2 + w * i / n
                pts = []
                a, c = (x0, 0.0), (x0 + h, h)
                # Clip the diagonal to the hole.
                t0, t1 = max(0.0, (-w / 2 - a[0]) / h), min(1.0, (w / 2 - a[0]) / h)
                if t1 - t0 < 0.03:
                    continue
                for t in (t0, t1):
                    x = a[0] + (c[0] - a[0]) * t
                    pts.append((x * s, h * t, 0.012 * s + 0.03))
                pipe(b, pts, 0.007, look, 3 if lite(b) else 4, cap=False)
        return
    belly = 0.22 if style == "belly" else 0.0
    n = max(3, round(w / 0.13))
    for i in range(n + 1):
        x = -w / 2 + 0.02 + (w - 0.04) * i / n
        top = h if kind == "flat" else _on(arch_curve(kind, w, h), x)
        if belly:
            pts = [(x, top, 0.0), (x, top, 0.05), (x, h * 0.55, 0.05), (x, h * 0.34, 0.05 + belly * 0.8), (x, h * 0.18, 0.05 + belly), (x, 0.03, 0.06 + belly * 0.35), (x, 0.0, 0.0)]
        else:
            pts = [(x, 0, 0.035), (x, top, 0.035)]
        pipe(b, pts, 0.008, look, 4, cap=False)
    for y, z in ((h * 0.09, 0.05 + belly * 0.7), (h * 0.5, 0.05 + belly * 0.1), (h * 0.86, 0.05)):
        z = z if belly else 0.035
        box(b, -w / 2, w / 2, y - 0.012, y + 0.012, z - 0.004, z + 0.006, look)
    if belly:
        for i in range(n):
            x = -w / 2 + 0.02 + (w - 0.04) * (i + 0.5) / n
            ring = [(x + math.cos(TAU * k / 8) * 0.042, h * 0.68 + math.sin(TAU * k / 8) * 0.042, 0.05) for k in range(9)]
            pipe(b, ring, 0.005, look, 3, cap=False, detail=True)


# --- Doors --------------------------------------------------------------------------------------
@saf(dust=0.3, dirt=0.75)
def door(b, w=1.2, h=2.3, depth=0.3, kind="flat", style="panel", state="closed", color=None, look="pl_sand", surround="stone", double=None,
         step=True, back=True, stones="plain", seed=0):
    """A door in a hole `w` x `h`: `style` panel, studded (nail-studded
    leaves with a wicket and ring knockers), plank, or steel; `state` closed,
    ajar, open (leaves back against the reveal, the way clear), or off (one
    leaf down). `back` darkens the room behind a shut door."""
    r = rng("door", seed)
    color = color or r.choice(TIMBERS)
    double = w > 1.25 if double is None else double
    curve = arch_curve(kind, w, h, 10 if coarse(b) else 18)
    hole = opening(kind, w, h, 10 if coarse(b) else 18)
    spring = curve[0][1]
    rim(b, hole, -depth, 0.0, look, inward=True, skip_floor=0.0)
    if surround == "stone":
        voussoirs(b, kind, w, h, r, 0.24, 0, 0.045, STONES[stones])
        jamb_stones(b, w, spring if kind == "flat" else spring - 0.1, r, 0.24, 0, 0.045, STONES[stones])
        if kind != "flat":
            for s in (-1, 1):
                box(b, s * (w / 2 - 0.03), s * (w / 2 + 0.27), spring - 0.1, spring, -0.02, 0.075, "stone_pale", 0.012, r=r, wear=0.5)
    elif surround == "timber":
        box(b, -w / 2 - 0.2, w / 2 + 0.2, h, h + 0.17, -0.08, 0.035, "tb_dark", 0.014, r=r, wear=0.6, warp=0.01)
    elif surround == "band":
        band = [(-w / 2 - 0.16, 0), (w / 2 + 0.16, 0), (w / 2 + 0.16, h + 0.18), (-w / 2 - 0.16, h + 0.18)]
        slab(b, [p for p in band], 0.0, 0.02, "pl_blue" if seed % 2 else "pl_chalk", holes=[[(x * 0.999, max(y, 0.0005)) for x, y in hole]])
    elif surround == "tile":
        x = w / 2 + 0.3
        band = [(-x, 0), (x, 0), (x, h + 0.36), (-x, h + 0.36)]
        slab(b, band, 0.0, 0.014, "zellige", holes=[[(px * 0.999, max(y, 0.0005)) for px, y in hole]])
        frame(b, 2 * x, 0, h + 0.36, r, "stone_pale", size=0.07, proud=0.05)
    if step:
        box(b, -w / 2 - 0.12, w / 2 + 0.12, 0, 0.09, -depth, 0.22, "stone_worn", 0.02, r=r, wear=0.7, warp=0.008)
    zf = -min(0.16, depth * 0.55)
    y0 = 0.09 if step else 0.01
    fr = 0.07
    for s in (-1, 1):
        box(b, s * (w / 2 - fr), s * w / 2, y0, spring, zf - 0.08, zf, color, 0.008, r=r, wear=0.6)
    lh = (h if kind == "flat" else spring) - y0
    if kind == "flat":
        box(b, -w / 2 + fr, w / 2 - fr, h - fr, h, zf - 0.08, zf, color, 0.008, r=r, wear=0.6)
        lh -= fr
    else:
        # The arch's head: a fixed panel with a rosette.
        head = [(x * 0.99, y) for x, y in curve]
        sheet(b, [(head[0][0], spring), *head[1:-1], (head[-1][0], spring)], zf - 0.03, color)
        box(b, -w / 2, w / 2, spring - 0.05, spring + 0.04, zf - 0.07, zf + 0.012, color, 0.008, r=r, wear=0.6)
        for i in range(1, 1 if coarse(b) else 8):
            a = PI * i / 8
            rad = min(w * 0.46, (h - spring) * 0.92)
            pipe(b, [(0, spring + 0.04, zf - 0.015), (math.cos(a) * rad, spring + 0.04 + math.sin(a) * rad * (h - spring) / max(rad, 0.1) * 0.86, zf - 0.015)], 0.024, color, 4)
        lh -= 0.05
    if back and state in ("closed", "ajar"):
        sheet(b, hole, -depth + 0.004, "v_dark")
    leaves = [(-1, w / 2 - fr), (1, w / 2 - fr)] if double else [(-1, w - 2 * fr)]
    for s, lw in leaves:
        swing = {"closed": 0.0, "ajar": 0.5 if s < 0 else 0.0, "open": PI / 2 - 0.06, "off": PI / 2 - 0.3}[state]
        m = move(s * (w / 2 - fr), y0 + 0.012, zf - 0.02) @ move(yaw=s * swing)
        if state == "off" and s == leaves[-1][0]:
            m = move(s * (w / 2 - 0.35), y0 + 0.03, -depth - 0.25, yaw=s * 0.2, pitch=-PI / 2 + 0.05)
        if s == 1:
            m = m @ K.Matrix.Scale(-1, 4, (1, 0, 0))
        door_leaf(b, lw - 0.004, lh - 0.02, style, color, r, m)


def door_leaf(b, w, h, style, color, r, m):
    """One leaf, hinged at x = 0, reaching +x, front +z, 50 mm thick."""
    t = 0.05
    tn = vary(r, 0.08)
    if coarse(b):
        box(b, 0, w, 0, h, -t, 0, color, m=m, tone=tn)
        for y in ((0.12, h * 0.40, h * 0.76) if style == "studded" else ()):
            box(b, 0.01, w - 0.01, y - 0.035, y + 0.035, 0, 0.006, "st_iron", m=m, skip="lrudb")
        for lo, hi in (((0.16, h * 0.34), (h * 0.34 + 0.11, h * 0.74), (h * 0.74 + 0.09, h - 0.1)) if style == "panel" else ()):
            box(b, 0.12, w - 0.12, lo, hi, -t - 0.002, 0.002, color, m=m, tone=-0.14, skip="lrud")
        return
    if style == "steel":
        box(b, 0, w, 0, h, -t, 0, color, 0.006, m=m, r=r, wear=0.8, tone=tn)
        for y in (0.12, h * 0.36, h * 0.66, h - 0.12):
            box(b, 0.03, w - 0.03, y - 0.03, y + 0.03, 0, 0.012, color, 0.004, m=m, r=r, wear=0.9, tone=tn, skip="b")
        box(b, w - 0.16, w - 0.05, h * 0.44, h * 0.44 + 0.05, 0, 0.05, "nail_iron", 0.004, m=m, detail=True)
        return
    K.flecks(b, 0.02, w - 0.02, 0.02, h * 0.8, 0.0015, "tb_bare", r, 16, 0.02, m)
    if style in ("plank", "studded"):
        n = max(2, round(w / 0.16))
        for i in range(n):
            a, c = w * i / n + 0.0015, w * (i + 1) / n - 0.0015
            box(b, a, c, r.uniform(0, 0.012), h, -t, 0, color, 0.005, m=m, r=r, wear=0.6, tone=vary(r, 0.12))
        if style == "plank":
            for y in (0.22, h * 0.52, h - 0.25):
                box(b, 0.02, w - 0.02, y, y + 0.11, -t - 0.028, -t, color, 0.005, m=m, r=r, tone=vary(r, 0.1), skip="f")
            box(b, w - 0.12, w - 0.05, h * 0.44, h * 0.44 + 0.16, 0, 0.012, "nail_iron", 0.003, m=m, detail=True)
            pipe(b, [(w - 0.085, h * 0.44 + 0.03, 0.012), (w - 0.085, h * 0.44 + 0.03, 0.05), (w - 0.085, h * 0.44 + 0.13, 0.05), (w - 0.085, h * 0.44 + 0.13, 0.012)], 0.008,
                 "nail_iron", 5, m=m, detail=True)
            return
        # Bands of dome-headed nails and a framed wicket.
        rows = [0.12, 0.30, h * 0.40, h * 0.58, h * 0.76, h - 0.30, h - 0.12]
        cols = max(3, round(w / 0.115))
        for y in rows:
            box(b, 0.01, w - 0.01, y - 0.035, y + 0.035, 0, 0.004, "st_iron", m=m, tone=vary(r, 0.1), skip="b")
            for i in range(cols):
                if r.random() < 0.05:
                    continue
                x = w * (i + 0.5) / cols
                if lite(b):
                    q = 0.022
                    add(b, "brass_old", [(x - q, y, 0.004), (x, y - q, 0.004), (x + q, y, 0.004), (x, y + q, 0.004), (x, y, 0.022)],
                        [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], m=m, detail=True)
                    continue
                lathe(b, [(0.021, 0), (0.015, 0.013), (0.0001, 0.019)], "brass_old", 6, m=m @ move(x, y, 0.004, pitch=PI / 2), detail=True, cap=False)
        knocker(b, m @ move(w * 0.78, h * 0.66, 0.006))
        return
    # Panelled: stiles, rails, sunk panels with raised fields.
    st = min(0.1, w * 0.2)
    for x0 in (0.0, w - st):
        box(b, x0, x0 + st, 0, h, -t, 0, color, 0.006, m=m, r=r, wear=0.7, tone=tn)
    ys = [0.0, h * 0.30, h * 0.36 + 0.1, h * 0.80, h]
    rails = [(0.0, 0.16), (h * 0.34, 0.11), (h * 0.74, 0.09), (h - 0.1, 0.1)]
    del ys
    for y, k in rails:
        box(b, st, w - st, y, y + k, -t + 0.002, -0.002, color, 0.005, m=m, r=r, wear=0.6, tone=tn, skip="lr")
    for (y, k), (y2, _k2) in zip(rails, rails[1:]):
        lo, hi = y + k, y2
        box(b, st, w - st, lo, hi, -t * 0.7, -t * 0.42, color, m=m, tone=vary(r, 0.08) - 0.04, skip="lrud")
        box(b, st + 0.035, w - st - 0.035, lo + 0.035, hi - 0.035, -t * 0.42, -0.008, color, 0.013, m=m, r=r, wear=0.6, tone=tn, skip="b")
    lathe(b, crease([(0.012, 0), (0.012, 0.03), (0.024, 0.035), (0.027, 0.05), (0.018, 0.064), (0.0001, 0.067)]), "brass_old", 10,
          m=m @ move(w - st / 2, h * 0.45, 0, pitch=PI / 2), detail=True, cap=False)


def knocker(b, m):
    """A brass ring knocker on a pierced plate."""
    lathe(b, [(0.055, 0), (0.05, 0.006), (0.02, 0.012), (0.012, 0.028), (0.0001, 0.032)], "brass_old", 10, m=m @ move(pitch=PI / 2), detail=True, cap=False)
    ring = [(math.sin(TAU * i / 12) * 0.052, -0.05 - math.cos(TAU * i / 12) * 0.052 + 0.0, 0.026) for i in range(13)]
    pipe(b, ring, 0.007, "brass_old", 5, m=m, detail=True, cap=False)


@saf(dust=0.25, dirt=0.7)
def roll_shutter(b, w=2.6, h=2.7, depth=0.25, state="closed", color="st_shutter", look="pl_sand", surround="plaster", back=True, stones="plain", seed=0):
    """A shop's steel roller shutter in a hole `w` x `h`: `state` closed,
    half (a third down: walk under it), low (waist high off the ground), open
    (rolled up), bent (rammed in and torn at one side)."""
    r = rng("roll", seed)
    hole = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
    rim(b, hole, -depth, 0.0, look, inward=True, skip_floor=0.0)
    if back and state in ("closed", "bent"):
        sheet(b, hole, -depth + 0.004, "v_dark")
    zf = -0.10
    for s in (-1, 1):
        # Channel guides.
        box(b, s * w / 2, s * (w / 2 - 0.06), 0, h - 0.02, zf - 0.03, zf + 0.035, "st_grey", 0.004, r=r, wear=0.8)
    if state in ("closed", "low", "half"):
        K.flecks(b, -w / 2 + 0.1, w / 2 - 0.1, {"closed": 0.1, "low": 1.2, "half": h * 0.68}[state], h - 0.4, zf + 0.019, "stain_rust", r, 12, 0.028)
    # The drum's housing, dented.
    box(b, -w / 2 + 0.01, w / 2 - 0.01, h - 0.32, h - 0.01, zf - 0.14, zf + 0.07, color, 0.03, r=r, wear=0.6, warp=0.015)
    bottom = {"closed": 0.02, "half": h * 0.66, "low": 1.15, "open": h - 0.40, "bent": 0.05}[state]
    pitch = 0.21 if coarse(b) else 0.105
    n = max(1, round((h - 0.3 - bottom) / pitch))
    cols = 1 if state != "bent" else 3 if coarse(b) else 5 if lite(b) else 8
    prof = [(0.0, 0.0), (0.017, 0.022), (0.017, 0.070), (0.0, 0.092)]
    if lite(b):
        prof = [(0.0, 0.0), (0.017, 0.045)] if state != "bent" else [(0.0, 0.0), (0.019, 0.05)]
    ys = []
    for i in range(n):
        ys += [(bottom + (h - 0.3 - bottom) * i / n + y * (h - 0.3 - bottom) / n / pitch, z) for z, y in prof]
    ys.append((h - 0.3, 0.0))
    dent = (r.uniform(-0.25, 0.25) * w, r.uniform(0.5, 1.1), min(r.uniform(0.18, 0.32), depth - 0.135) if back else r.uniform(0.18, 0.32))

    def bend(x, y):
        if state != "bent":
            return 0.0, 0.0
        d = math.hypot((x - dent[0]) / (w * 0.42), (y - dent[1]) / 0.95)
        push = -dent[2] * math.exp(-d * d * 1.6)
        # One bottom corner torn out of its guide and curled forward.
        curl = max(0.0, (x / (w / 2) - 0.45) / 0.55) * max(0.0, 1 - y / 1.1)
        return push + curl * curl * 0.42, curl * 0.35
    verts, tones = [], []
    for y, z in ys:
        for k in range(cols + 1):
            x = -w / 2 + 0.03 + (w - 0.06) * k / cols
            dz, dy = bend(x, y)
            verts.append((x, y + dy, zf + z + dz))
            tones.append(K._tone(vary(r, 0.05)) if cols == 1 else (0.3, 0.17, 0.1, min(0.5, abs(dz) * 0.9)))
    faces = []
    for i in range(len(ys) - 1):
        for k in range(cols):
            a = i * (cols + 1) + k
            faces.append((a, a + 1, a + cols + 2, a + cols + 1))
    add(b, color, verts, faces, False, color=("tone", tones))
    # Backs show when it is not shut.
    if not (back and state in ("closed", "bent")):
        add(b, color, [(x, y, z - 0.004) for x, y, z in verts], [tuple(reversed(f)) for f in faces], state == "bent", color=("tone", tones))
    if state != "bent":
        box(b, -w / 2 + 0.03, w / 2 - 0.03, bottom - 0.05, bottom + 0.03, zf - 0.02, zf + 0.03, color, 0.008, r=r, wear=0.9)
        box(b, -0.09, 0.09, bottom - 0.01, bottom + 0.02, zf + 0.03, zf + 0.06, "nail_iron", 0.004, detail=True)
        for s in (-1, 1):
            box(b, s * w * 0.36 - 0.03, s * w * 0.36 + 0.03, bottom - 0.03, bottom + 0.05, zf + 0.03, zf + 0.045, "nail_iron", detail=True)
    box(b, -w / 2, w / 2, 0, 0.05, -depth, 0.05, "stone_worn", 0.012, r=r, wear=0.6)
    if surround == "stone":
        voussoirs(b, "flat", w, h, r, 0.26, 0, 0.045, STONES[stones])
        jamb_stones(b, w, h, r, 0.24, 0, 0.045, STONES[stones])


@saf(dust=0.35, dirt=0.6)
def shopfront(b, w=3.4, h=2.8, depth=0.35, color=None, look="pl_sand", door_at="left", state="smashed", back=True, seed=0):
    """A small shop's timber front in a hole `w` x `h`: stall riser, plate
    window with a transom, a glazed door (open, the way clear), and a fascia.
    `state`: glazed, or smashed (shards left in the frame)."""
    r = rng("shop", seed)
    color = color or r.choice(TIMBERS)
    hole = [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)]
    rim(b, hole, -depth, 0, look, inward=True, skip_floor=0.0)
    s = -1 if door_at == "left" else 1
    dw = 1.05
    zf = -0.12
    fascia = 0.38
    # Fascia with a moulded cap.
    box(b, -w / 2 - 0.1, w / 2 + 0.1, h - fascia, h + 0.05, zf, 0.06, color, 0.01, r=r, wear=0.6, tone=vary(r, 0.06))
    moulding(b, w + 0.32, [(0, 0), (0.07, 0.0), (0.09, 0.03), (0.14, 0.06), (0.14, 0.09), (0, 0.11)], color, m=move(0, h + 0.05, 0.0), r=r, chip=0.012)
    box(b, -w / 2 + 0.12, w / 2 - 0.12, h - fascia + 0.06, h - 0.02, 0.06, 0.068, "tb_white", 0.004, r=r, wear=0.7)
    posts = [-w / 2 + 0.05, w / 2 - 0.05, s * (w / 2 - dw - 0.12)]
    for x in posts:
        box(b, x - 0.05, x + 0.05, 0, h - fascia, zf - 0.05, zf + 0.06, color, 0.01, r=r, wear=0.7)
        box(b, x - 0.06, x + 0.06, 0, 0.22, zf - 0.05, zf + 0.075, color, 0.01, r=r, wear=0.9)
    x0, x1 = sorted((posts[2] - s * 0.05, -s * (w / 2 - 0.1)))
    # Stall riser: panels under the window.
    box(b, x0, x1, 0, 0.62, zf - 0.03, zf + 0.02, color, r=r)
    n = max(1, round((x1 - x0) / 0.6))
    for i in range(n):
        a, c = K.lerp(x0, x1, i / n) + 0.06, K.lerp(x0, x1, (i + 1) / n) - 0.06
        box(b, a, c, 0.10, 0.52, zf + 0.02, zf + 0.035, color, 0.012, r=r, wear=0.8, tone=vary(r, 0.08), skip="b")
    box(b, x0 - 0.02, x1 + 0.02, 0.60, 0.66, zf - 0.06, zf + 0.09, color, 0.01, r=r, wear=0.8)
    top = h - fascia
    for y in (2.02, top - 0.04):
        if y < top:
            box(b, x0, x1, y - 0.03, y + 0.03, zf - 0.03, zf + 0.03, color, 0.006, r=r, wear=0.5)
    for i in range(1, n):
        x = K.lerp(x0, x1, i / n)
        box(b, x - 0.018, x + 0.018, 2.05, top, zf - 0.02, zf + 0.02, color, r=r)
    if state == "glazed":
        add(b, "glass_shop", [(x0, 0.66, zf), (x1, 0.66, zf), (x1, 1.99, zf), (x0, 1.99, zf)], [(0, 1, 2, 3)])
    else:
        for i in range(12):
            t = r.random()
            edge = i % 3
            d = r.uniform(0.12, 0.38)
            if edge == 0:
                x = K.lerp(x0 + 0.1, x1 - 0.1, t)
                tri = [(x - d * 0.5, 0.66), (x + d * 0.5, 0.66), (x + r.uniform(-0.1, 0.1), 0.66 + d)]
            elif edge == 1:
                y = K.lerp(0.8, 1.9, t)
                e = x0 if r.random() < 0.5 else x1
                tri = [(e, y - d * 0.4), (e, y + d * 0.4), (e + (d if e == x0 else -d), y + r.uniform(-0.1, 0.1))]
            else:
                x = K.lerp(x0 + 0.1, x1 - 0.1, t)
                tri = [(x - d * 0.5, 1.99), (x + d * 0.5, 1.99), (x + r.uniform(-0.1, 0.1), 1.99 - d)]
            add(b, "glass_shop", [(x, y, zf) for x, y in tri], [(0, 1, 2), (0, 2, 1)], detail=True)
    # The door, back against the reveal.
    hx = s * (w / 2 - 0.1)
    m = move(hx, 0.02, zf - 0.04) @ move(yaw=s * 1.35)
    if s == 1:
        m = m @ K.Matrix.Scale(-1, 4, (1, 0, 0))
    dh = 2.0
    for a, c, y0, y1 in ((0, 0.1, 0, dh), (dw - 0.12, dw - 0.02, 0, dh), (0.1, dw - 0.12, 0, 0.24), (0.1, dw - 0.12, 0.78, 0.88), (0.1, dw - 0.12, dh - 0.1, dh)):
        box(b, a, c, y0, y1, -0.045, 0, color, 0.006, m=m, r=r, wear=0.7)
    box(b, 0.1, dw - 0.12, 0.24, 0.78, -0.03, -0.015, color, m=m)
    add(b, "glass_shop", [tuple(m @ K.Vector(p)) for p in ((0.1, 0.88, -0.02), (dw - 0.12, 0.88, -0.02), (dw - 0.12, dh - 0.1, -0.02), (0.1, dh - 0.1, -0.02))], [(0, 1, 2, 3)])
    box(b, s * (w / 2 - dw - 0.1), s * (w / 2 - 0.1), 2.02 - 0.03, 2.02 + 0.03, zf - 0.03, zf + 0.03, color, 0.006, r=r)
    box(b, -w / 2, w / 2, 0, 0.06, -depth, 0.08, "stone_worn", 0.014, r=r, wear=0.6)


# --- Balconies ----------------------------------------------------------------------------------
@saf(dust=0.45, dirt=0.0, ground=False, reach=0.6)
def mashrabiya(b, w=2.2, h=2.7, d=0.85, color="tb_walnut", roof=True, seed=0):
    """A carved timber oriel over the street: turned-lattice screens, an
    arcaded middle, a panelled belly on carved brackets, and a fretted eave.
    Origin on the wall at the floor's height; brackets hang 0.75 m below."""
    r = rng("mash", seed)
    hw = w / 2
    # Brackets.
    for x in (-hw + 0.12, 0.0, hw - 0.12) if w > 1.8 else (-hw + 0.12, hw - 0.12):
        prof = [(0, -0.75), (0.10, -0.74), (0.13, -0.6), (0.24, -0.52), (0.30, -0.38), (0.48, -0.32), (0.56, -0.18), (d - 0.06, -0.12), (d - 0.04, 0.0), (0, 0.0)]
        verts = [(x + s * 0.055, y, z) for s in (-1, 1) for z, y in prof]
        n = len(prof)
        faces = K._cap(verts, list(range(n)), (-1, 0, 0)) + K._cap(verts, list(range(n, 2 * n)), (1, 0, 0))
        faces += [(i, n + i, n + i + 1, i + 1) for i in range(n - 1)]
        fixed = []
        for f in faces[2:]:
            p = [K.Vector(verts[i]) for i in f]
            nn = (p[1] - p[0]).cross(p[2] - p[0])
            c = sum(p, K.Vector()) / 4
            fixed.append(f if nn.dot(K.Vector((0, c.y + 0.15, c.z - 0.05))) > 0 or nn.y < 0 else tuple(reversed(f)))
        add(b, color, verts, faces[:2] + fixed, color=("ftone", [K._tone(vary(r, 0.08))] * len(faces)))
    # Floor, belly panels, posts, rails.
    box(b, -hw, hw, -0.06, 0.05, 0, d, color, 0.012, r=r, wear=0.5)
    moulding(b, w + 0.10, [(0, 0), (0.03, 0), (0.05, 0.03), (0.05, 0.05), (0.02, 0.08), (0, 0.08)], color, m=move(0, 0.03, d), r=r, chip=0.01)
    levels = [0.05, 0.92, h - 0.62, h - 0.12]
    posts = [(-hw + 0.045, d - 0.045), (hw - 0.045, d - 0.045), (-hw + 0.045, 0.03), (hw - 0.045, 0.03)]
    bays = max(2, round(w / 0.62))
    xs = [-hw + 0.045 + (w - 0.09) * i / bays for i in range(bays + 1)]
    posts += [(x, d - 0.045) for x in xs[1:-1]]
    for i, (x, z) in enumerate(posts):
        t = 0.045 if i < 4 else 0.03
        box(b, x - t, x + t, 0.05, h - 0.1, z - t, z + t, color, 0.008, r=r, wear=0.6, tone=vary(r, 0.06), skip="ud")
    for y in levels:
        box(b, -hw + 0.01, hw - 0.01, y - 0.035, y + 0.035, d - 0.09, d + 0.012, color, 0.008, r=r, wear=0.6)
        for s in (-1, 1):
            box(b, s * (hw - 0.09), s * (hw + 0.012), y - 0.035, y + 0.035, 0, d - 0.09, color, 0.008, r=r, wear=0.6)

    def screen(x0, x1, y0, y1, m, kind):
        """A panel in the plane of `m`: kind panel, lattice, or arcade."""
        ww = x1 - x0
        if kind == "panel":
            box(b, x0, x1, y0, y1, -0.03, -0.012, color, m=m, tone=-0.08, skip="lrudb")
            box(b, x0 + 0.05, x1 - 0.05, y0 + 0.06, y1 - 0.06, -0.012, 0.004, color, 0.014, m=m, r=r, wear=0.5, skip="b", tone=vary(r, 0.08))
            # A carved eight-point rosette on each field.
            c = ((x0 + x1) / 2, (y0 + y1) / 2)
            rad = min(ww, y1 - y0) * 0.30
            star = [(c[0] + math.cos(TAU * k / 16) * rad * (1 if k % 2 == 0 else 0.72), c[1] + math.sin(TAU * k / 16) * rad * (1 if k % 2 == 0 else 0.72)) for k in range(16)]
            stone(b, star, 0.0, 0.018, color, 0.010, m=m, tone=0.10, r=r, wear=0.4)
            return
        if kind == "arcade":
            arch_y = y1 - 0.02
            hole = shifted(opening("horseshoe_pointed", ww * 0.62, y1 - y0 - 0.12, 12), (x0 + x1) / 2, y0 + 0.001)
            slab(b, [(x0, y0), (x1, y0), (x1, arch_y), (x0, arch_y)], -0.03, 0.0, color, holes=[hole], m=m, back=True, tone=vary(r, 0.06))
            return
        # Turned lattice: crossed rods with beads at the crossings.
        gap = 0.34 if coarse(b) else 0.10 if lite(b) else 0.075
        nx, ny = max(2, round(ww / gap)), max(2, round((y1 - y0) / gap))
        for i in range(1, nx):
            x = x0 + ww * i / nx
            box(b, x - 0.009, x + 0.009, y0, y1, -0.022, -0.004, color, m=m, tone=vary(r, 0.12), skip="udb" if lite(b) else "ud")
        for j in range(1, ny):
            y = y0 + (y1 - y0) * j / ny
            box(b, x0, x1, y - 0.009, y + 0.009, -0.020, -0.006, color, m=m, tone=vary(r, 0.12), skip="lrb" if lite(b) else "lr")
        if not coarse(b):
            for i in range(1, nx):
                for j in range(1, ny):
                    if lite(b) and (i + j) % 2:
                        continue
                    x, y = x0 + ww * i / nx, y0 + (y1 - y0) * j / ny
                    q = 0.021
                    v = [(x, y - q, -0.012), (x + q, y, -0.012), (x, y + q, -0.012), (x - q, y, -0.012), (x, y, 0.010), (x, y, -0.032)]
                    f = [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)] + ([(1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)] if (i + j) % 2 and not lite(b) else [])
                    add(b, color, v, f, m=m, detail=True)

    front = move(0, 0, d - 0.015)
    for i in range(bays):
        a, c = xs[i] + 0.03, xs[i + 1] - 0.03
        screen(a, c, levels[0] + 0.03, levels[1] - 0.03, front, "panel")
        screen(a, c, levels[1] + 0.035, levels[2] - 0.035, front, "arcade" if bays % 2 and i == bays // 2 else "lattice")
        screen(a, c, levels[2] + 0.035, levels[3] - 0.03, front, "lattice")
    for s in (-1, 1):
        m = move(s * (hw - 0.015), 0, 0, yaw=s * PI / 2)
        a, c = (-d + 0.09, -0.06) if s > 0 else (0.06, d - 0.09)
        screen(a, c, levels[0] + 0.03, levels[1] - 0.03, m, "panel")
        screen(a, c, levels[1] + 0.035, levels[2] - 0.035, m, "lattice")
        screen(a, c, levels[2] + 0.035, levels[3] - 0.03, m, "lattice")
    sheet(b, [(-hw + 0.05, 0.05), (hw - 0.05, 0.05), (hw - 0.05, h - 0.12), (-hw + 0.05, h - 0.12)], 0.01, "v_dark")
    if roof:
        box(b, -hw - 0.05, hw + 0.05, h - 0.10, h - 0.02, 0, d + 0.05, color, 0.012, r=r, wear=0.5)
        # A sloping roof of boards with a fretted eave.
        n = max(4, round((w + 0.5) / (0.4 if coarse(b) else 0.17)))
        for i in range(n):
            x0 = -(w + 0.5) / 2 + (w + 0.5) * i / n
            x1 = x0 + (w + 0.5) / n - 0.004
            y_b, y_f = h + 0.34, h + 0.02 + r.uniform(-0.008, 0.008)
            z_f = d + 0.30
            v = [(x0, y_b, 0), (x1, y_b, 0), (x1, y_f, z_f), (x0, y_f, z_f)]
            v += [(x, y - 0.022, z) for x, y, z in v]
            add(b, color, v, [(0, 3, 2, 1), (4, 5, 6, 7), (3, 7, 6, 2), (0, 4, 7, 3), (1, 2, 6, 5)], color=("tone", [K._tone(vary(r, 0.15))] * 8))
            # Fretwork: a pointed drop under each board.
            xm = (x0 + x1) / 2
            poly = [(x0 + 0.006, y_f), (x0 + 0.006, y_f - 0.06), (xm, y_f - 0.15), (x1 - 0.006, y_f - 0.06), (x1 - 0.006, y_f)]
            slab(b, poly, z_f - 0.018, z_f, color, back=not lite(b), tone=vary(r, 0.1))
        for s in (-1, 1):
            xx = s * (w + 0.5) / 2
            add(b, color, [(xx, h, 0), (xx, h + 0.32, 0), (xx, h + 0.0, d + 0.28)], [(0, 1, 2) if s < 0 else (0, 2, 1), (0, 2, 1) if s < 0 else (0, 1, 2)])


@saf(dust=0.45, dirt=0.0, ground=False, reach=0.5)
def iron_balcony(b, w=2.0, d=0.8, color="st_iron", slab_look="stone_pale", rail=1.0, clutter=True, seed=0):
    """An open iron balcony: a stone slab on scrolled brackets and a railing
    with twisted bars and C-scrolls. Origin on the wall at the slab's top."""
    r = rng("balc", seed)
    hw = w / 2
    prof = [(0, -0.16), (d - 0.10, -0.16), (d - 0.04, -0.12), (d - 0.04, -0.08), (d, -0.05), (d, 0.0), (0, 0.0)]
    moulding(b, w, prof, slab_look, r=r, chip=0.03, step=0.5)
    for x in (-hw + 0.2, hw - 0.2):
        moulding(b, 0.14, [(0, -0.62), (0.07, -0.60), (0.10, -0.46), (0.2, -0.36), (0.28, -0.30), (d * 0.62, -0.24), (d * 0.68, -0.16), (0, -0.16)], slab_look, m=move(x, 0, 0), r=r, chip=0.015)
    K.streak(b, -hw + 0.2, -0.6, 0.2, 0.9, r)
    K.streak(b, hw - 0.2, -0.6, 0.2, 0.9, r)
    # The railing, front then returns.
    runs = [((-hw + 0.03, d - 0.05), (hw - 0.03, d - 0.05)), ((-hw + 0.03, 0.0), (-hw + 0.03, d - 0.05)), ((hw - 0.03, d - 0.05), (hw - 0.03, 0.0))]
    for (x0, z0), (x1, z1) in runs:
        length = math.hypot(x1 - x0, z1 - z0)
        for y, t in ((0.07, 0.009), (rail * 0.80, 0.008), (rail, 0.016)):
            pipe(b, [(x0, y, z0), (x1, y, z1)], t, color, 5 if t > 0.01 else 4)
        n = max(2, round(length / (0.3 if coarse(b) else 0.14 if lite(b) else 0.115)))
        for i in range(n + 1):
            x, z = K.lerp(x0, x1, i / n), K.lerp(z0, z1, i / n)
            pipe(b, [(x, 0.0, z), (x, rail, z)], 0.0075, color, 4, cap=False)
            if i < n and not coarse(b) and not (lite(b) and i % 2):
                # An S-scroll between the upper rails.
                xm, zm = K.lerp(x0, x1, (i + 0.5) / n), K.lerp(z0, z1, (i + 0.5) / n)
                ux, uz = (x1 - x0) / length, (z1 - z0) / length
                pts = []
                steps = 5 if lite(b) else 8
                for k in range(steps + 1):
                    a = TAU * k / steps
                    q = 0.036 * (1 if k < 5 else 0.8)
                    pts.append((xm + ux * math.cos(a) * q, rail * 0.9 + math.sin(a) * q * 1.3, zm + uz * math.cos(a) * q))
                pipe(b, pts, 0.004, color, 3, detail=True, cap=False)
    for s in (-1, 1):
        K.ball(b, (s * (hw - 0.03), rail + 0.035, d - 0.05), 0.028, "brass_old", detail=True)
    if clutter:
        k = r.randint(1, 3)
        for i in range(k):
            x = -hw + 0.3 + r.random() * (w - 0.6)
            s = r.uniform(0.7, 1.0)
            lathe(b, [(0.09 * s, 0), (0.13 * s, 0.2 * s), (0.15 * s, 0.21 * s), (0.15 * s, 0.25 * s), (0.13 * s, 0.25 * s), (0.12 * s, 0.22 * s), (0.0001, 0.22 * s)], "clay", 12,
                  m=move(x, 0, d - 0.25), tone=vary(r, 0.15), cap=False)


# --- Mouldings, parapets and the like ------------------------------------------------------------
PROFILES = {
    "string": [(0, 0), (0.05, 0.0), (0.07, 0.02), (0.07, 0.07), (0.05, 0.09), (0.03, 0.12), (0, 0.13)],
    "cornice": [(0, 0), (0.04, 0), (0.045, 0.05), (0.09, 0.08), (0.10, 0.13), (0.16, 0.18), (0.24, 0.22), (0.26, 0.24), (0.26, 0.32), (0.22, 0.34), (0, 0.37)],
    "coping": [(0, 0), (0.05, 0.0), (0.06, 0.02), (0.06, 0.08), (0.03, 0.11), (0, 0.12)],
    "cavetto": [(0, 0), (0.05, 0.0), (0.05, 0.05), (0.06, 0.12), (0.10, 0.20), (0.18, 0.27), (0.22, 0.29), (0.22, 0.36), (0, 0.38)],
}


@saf(dust=0.7, dirt=0.0, ground=False)
def cornice(b, length=4.0, profile="cornice", look="stone_pale", dentils=False, tiles=False, seed=0):
    """A moulded course along x, its back on the wall: `profile` string,
    cornice, cavetto, or coping; optional dentil blocks and a tile band."""
    r = rng("cornice", seed)
    prof = PROFILES[profile]
    moulding(b, length, prof, look, r=r, chip=0.035, step=0.7)
    if dentils and not coarse(b):
        n = round(length / 0.22)
        for i in range(n):
            x = -length / 2 + length * (i + 0.5) / n
            if r.random() < 0.05:
                continue
            box(b, x - 0.06, x + 0.06, -0.10, 0.0, 0, 0.07, look, 0.008, r=r, wear=0.5, tone=vary(r, 0.1), skip="bu")
    if tiles:
        y0 = -0.42 if dentils else -0.32
        sheet(b, [(-length / 2, y0), (length / 2, y0), (length / 2, y0 + 0.3), (-length / 2, y0 + 0.3)], 0.012, "zellige")
        moulding(b, length, [(0, 0), (0.025, 0), (0.03, 0.02), (0.025, 0.04), (0, 0.04)], look, m=move(0, y0 - 0.03, 0), r=r, chip=0.008)
    for i in range(max(1, round(length / 2.2))):
        K.streak(b, r.uniform(-0.45, 0.45) * length, 0.0, r.uniform(0.3, 0.8), r.uniform(0.6, 1.8), r, strength=0.3)


@saf(dust=0.6, dirt=0.0, ground=False)
def parapet(b, length=4.0, h=0.9, t=0.25, kind="step", look="pl_sand", cap="stone_pale", seed=0):
    """A roof-edge wall along x, outer face at z = 0, running back to -t:
    `kind` plain, step (stepped merlons), crenel, pierced (a lattice of
    bricks), or wave (scalloped)."""
    r = rng("parapet", seed)
    hl = length / 2
    top = []
    if kind in ("step", "crenel"):
        n = max(1, round(length / 1.0))
        p = length / n
        for i in range(n):
            x = -hl + p * i
            if kind == "step" and coarse(b):
                for a, y in ((0.0, 0.55), (0.24, 0.55), (0.24, 0.9), (0.76, 0.9), (0.76, 0.55)):
                    top.append((x + p * a, h * y))
            elif kind == "step":
                for a, y in ((0.0, 0.55), (0.18, 0.55), (0.18, 0.72), (0.30, 0.72), (0.30, 0.88), (0.42, 0.88), (0.42, 1.0), (0.58, 1.0), (0.58, 0.88), (0.70, 0.88), (0.70, 0.72), (0.82, 0.72), (0.82, 0.55)):
                    top.append((x + p * a, h * y))
            else:
                for a, y in ((0.0, 0.58), (0.22, 0.58), (0.22, 1.0), (0.78, 1.0), (0.78, 0.58)):
                    top.append((x + p * a, h * y))
        top.append((hl, h * (0.55 if kind == "step" else 0.58)))
    elif kind == "wave":
        n = max(1, round(length / 1.3))
        for i in range(n * 8 + 1):
            t_ = i / 8
            top.append((-hl + length * i / (n * 8), h * (0.62 + 0.38 * abs(math.sin(PI * t_)))))
    else:
        top = [(-hl, h), (hl, h)]
    outline = [(-hl, 0), (hl, 0)] + list(reversed(top))
    holes = []
    if kind == "pierced":
        n = max(1, round(length / 0.9))
        for i in range(n):
            cx = -hl + length * (i + 0.5) / n
            for k in range(3):
                for q in range(2):
                    x, y = cx + (k - 1) * 0.2 + (0.1 if q else -0.0) - 0.05, h * (0.42 + q * 0.22)
                    holes.append([(x - 0.055, y - 0.05), (x + 0.055, y - 0.05), (x + 0.0, y + 0.07)])
    slab(b, outline, -t, 0, look, holes=() if coarse(b) else holes, back=not coarse(b))
    # Capping: slabs on the flats.
    if cap and not (coarse(b) and kind in ("step", "crenel")):
        for (x0, y0), (x1, y1) in zip(top, top[1:]):
            if abs(y1 - y0) < 1e-4 and abs(x1 - x0) > 0.08:
                box(b, min(x0, x1) - 0.02, max(x0, x1) + 0.02, y0 - 0.01, y0 + 0.05, -t - 0.035, 0.035, cap, 0.014, r=r, wear=0.6, warp=0.006, tone=vary(r, 0.08))
    for i in range(max(1, round(length / 1.6))):
        K.streak(b, r.uniform(-0.46, 0.46) * length, h * 0.5, r.uniform(0.25, 0.7), r.uniform(0.4, 1.3), r, strength=0.3)


@saf(dust=0.4, dirt=0.6)
def buttress(b, h=3.2, w=0.7, d=0.6, look="pl_sand", base="fieldstone", seed=0):
    """A battered pier against a wall, plaster over a stone foot, its corners
    broken away."""
    r = rng("butt", seed)
    n = 6
    rows = []
    for i in range(n + 1):
        t = i / n
        z = d * (1 - 0.72 * t)
        hw = w / 2 * (1 - 0.12 * t)
        rows.append([(-hw + r.uniform(-0.02, 0.02), h * t, 0), (-hw + r.uniform(-0.02, 0.02), h * t, z + r.uniform(-0.02, 0.02)), (hw + r.uniform(-0.02, 0.02), h * t, z + r.uniform(-0.02, 0.02)), (hw + r.uniform(-0.02, 0.02), h * t, 0)])
    for lo, hi, look_ in ((0, 1, base), (1, n, look)):
        verts = [p for row in rows[lo:hi + 1] for p in row]
        if look_ == base:
            verts = [(x * 1.06, y, z + (0.03 if z else 0)) for x, y, z in verts]
        faces = [(i * 4 + k, i * 4 + k + 1, i * 4 + k + 5, i * 4 + k + 4) for i in range(hi - lo) for k in range(3)]
        faces.append(((hi - lo) * 4, (hi - lo) * 4 + 1, (hi - lo) * 4 + 2, (hi - lo) * 4 + 3))
        add(b, look_, verts, faces)
    brick_patch.raw(b, w * 0.5, h * 0.3, look=look, seed=seed, m=move(0, h * 0.35, d * 0.68, pitch=-math.atan(d * 0.72 / h)))


@saf(dust=0.5, dirt=0.0, ground=False)
def vigas(b, length=4.0, spacing=0.75, out=0.4, rad=0.075, color="tb_dark", seed=0):
    """Roof-beam ends poking through a wall along x: round poles, each its own
    length, with a plaster collar and a rain stain."""
    r = rng("viga", seed)
    n = max(1, round(length / spacing))
    for i in range(n):
        if coarse(b):
            x = -length / 2 + length * (i + 0.5) / n
            box(b, x - rad * 0.9, x + rad * 0.9, -rad * 0.9, rad * 0.9, 0, out * 0.9, color, skip="b")
            continue
        x = -length / 2 + length * (i + 0.5) / n + r.uniform(-0.05, 0.05)
        q = rad * r.uniform(0.85, 1.12)
        L = out * r.uniform(0.6, 1.15)
        m = move(x, r.uniform(-0.02, 0.02), -0.02, pitch=PI / 2 + r.uniform(-0.03, 0.05), yaw=r.uniform(-0.05, 0.05))
        lathe(b, [(q, 0), (q * 0.98, L * 0.5), (q * 0.94, L - 0.012), (q * 0.82, L), (0.0001, L)], color, 9, m=m, wobble=0.05, r=r, tone=vary(r, 0.15), cap=False)
        lathe(b, [(q * 1.35, 0.018), (q * 1.05, 0.035)], "render_coat", 9, m=m, cap=False)
        K.streak(b, x, -q, q * 1.6, r.uniform(0.3, 0.7), r, strength=0.45)


@saf(dust=0.4, dirt=0.0, ground=False)
def rain_spout(b, kind="timber", out=0.7, seed=0):
    """A roof spout: a timber trough, a clay half-pipe, or a stone lip, with
    the stain it has left down the wall. Origin on the wall at its floor."""
    r = rng("spout", seed)
    if kind == "timber":
        for x0, x1, y0, y1 in ((-0.10, 0.10, -0.03, 0.0), (-0.10, -0.07, 0, 0.10), (0.07, 0.10, 0, 0.10)):
            box(b, x0, x1, y0, y1, -0.05, out, "tb_dark", 0.006, m=move(pitch=0.10), r=r, wear=0.6)
        box(b, -0.03, 0.03, -0.30, -0.03, 0.0, 0.05, "tb_dark", 0.006)
        pipe(b, [(0, -0.27, 0.03), (0, -0.07, out * 0.5)], 0.02, "tb_dark", 4)
    elif kind == "clay":
        lathe(b, [(0.085, -0.05), (0.075, out)], "clay", 10, m=move(0, 0.06, 0, pitch=PI / 2 + 0.10), arc=PI, cap=False)
        lathe(b, [(0.070, -0.05), (0.060, out)], "clay", 10, m=move(0, 0.06, 0, pitch=PI / 2 + 0.10) @ K.Matrix.Scale(-1, 4, (1, 0, 0)), arc=PI, cap=False, tone=-0.2)
    else:
        moulding(b, 0.26, [(0, -0.16), (0.12, -0.14), (out * 0.8, -0.05), (out, -0.03), (out, 0.02), (0, 0.04)], "stone_pale", r=r, chip=0.02)
    K.streak(b, 0, -0.12, 0.34, 2.4, r, strength=0.62, color=(0.45, 0.36, 0.26))


def brick_patch_shape(b, w, h, look, seed, m=None, under="brick_mud", proud=0.028):
    """Fallen plaster on a flat wall: the bricks, a rim of render coat, and
    the broken lip of the plaster round them."""
    r = rng("patch", seed, w, h)
    hole = ragged(0, 0, w, h, r, n=14 if coarse(b) else 26)
    mid = [(x * 1.10 + r.uniform(-0.02, 0.02), y * 1.10 + r.uniform(-0.02, 0.02)) for x, y in hole]
    out = [(x * 1.10 * (1 + 0.10 / max(0.3, w)), y * 1.10 * (1 + 0.10 / max(0.3, h))) for x, y in hole]
    sheet(b, hole, 0.004, under, m=m)
    n = len(hole)
    # Render coat sloping from the bricks up to the broken edge, then the
    # plaster's lip falling back to the wall.
    verts = [(x, y, 0.004) for x, y in hole] + [(x, y, proud * 0.5) for x, y in mid] + [(x * 1.02, y * 1.02, proud) for x, y in mid] + [(x, y, 0.001) for x, y in out]
    area = sum(hole[i - 1][0] * hole[i][1] - hole[i][0] * hole[i - 1][1] for i in range(n))
    for k, look_ in ((0, "render_coat"), (1, look), (2, look)):
        faces = []
        for i in range(n):
            j = (i + 1) % n
            f = (k * n + i, (k + 1) * n + i, (k + 1) * n + j, k * n + j)
            faces.append(tuple(reversed(f)) if area < 0 else f)
        tone = 0.0 if k == 0 else 0.35 if k == 1 else 0.06
        add(b, look_, verts, faces, color=("tone", [K._tone(tone)] * len(verts)), m=m)


@saf(dust=0.15, dirt=0.2, ground=False, reach=0.12)
def brick_patch(b, w=1.4, h=1.0, look="pl_sand", under="brick_mud", seed=0, m=None):
    """A place where the plaster has come off, for a flat wall: centred on
    its origin. `under`: brick_mud, brick_burnt, or fieldstone."""
    brick_patch_shape(b, w, h, look, seed, m, under)


@saf(dust=0.2, dirt=0.4, reach=0.15)
def corner_strip(b, h=3.0, look="pl_sand", size=0.16, stones=None, seed=0):
    """A building's corner, for the outer edge of two walls (-x and -z of the
    origin): plaster chipped back to brick in bites, or quoins of `stones`
    (plain, pale, mixed, ablaq, brick). Stands 12 mm proud of both faces."""
    r = rng("corner", seed)
    if stones:
        n = max(1, round(h / (0.68 if coarse(b) else 0.34)))
        for i in range(n):
            y0, y1 = h * i / n + 0.004, h * (i + 1) / n - 0.004
            a, c = (0.42, 0.24) if i % 2 else (0.24, 0.42)
            p = 0.03 + r.uniform(-0.006, 0.006)
            box(b, -a, p, y0, y1, -c, p, STONES[stones][i % 2], 0.016, r=r, wear=0.6, warp=0.004, tone=vary(r, 0.1), skip="bl")
        return
    # Bites: runs of missing plaster, wider low down where carts hit it.
    if coarse(b):
        return
    n = max(2, round(h / (0.30 if lite(b) else 0.16)))
    wid = [max(0.0, size * (r.random() ** 1.4) * (1.5 - y / n) - 0.03) for y in range(n + 1)]
    wid[-1] = 0.0
    p = 0.012
    for face in (0, 1):
        def at(u, y, z):
            return (-u, y, z) if face == 0 else (z, y, -u)
        for i in range(n):
            y0, y1 = h * i / n, h * (i + 1) / n
            a0, a1 = wid[i], wid[i + 1]
            lip = 0.05
            q = [at(0, y0, 0.002), at(a0, y0, 0.002), at(a1, y1, 0.002), at(0, y1, 0.002)]
            edge = [at(a0, y0, p), at(a0 + lip, y0, 0.001), at(a1 + lip, y1, 0.001), at(a1, y1, p)]
            riser = [at(a0, y0, 0.002), at(a0, y0, p), at(a1, y1, p), at(a1, y1, 0.002)]
            w1 = (0, 1, 2, 3) if face == 1 else (3, 2, 1, 0)
            if a0 + a1 > 0.01:
                add(b, "brick_mud", q, [w1])
                add(b, "render_coat", riser, [w1])
            add(b, look, edge, [w1], color=("tone", [K._tone(0.3), K._tone(0.05), K._tone(0.05), K._tone(0.3)]))


@saf(dust=0.5, dirt=0.5)
def stairs(b, w=1.4, rise=3.0, run=4.0, steps=None, look="stone_worn", side="pl_sand", tiles=False, seed=0):
    """A solid flight climbing toward -z from the origin (the foot of the
    first step), each tread hollowed by feet and its nosing chipped."""
    r = rng("stairs", seed)
    n = steps or max(2, round(rise / 0.18))
    dy, dz = rise / n, run / n
    cols = 1 if coarse(b) else 5
    for i in range(n):
        y, z = dy * (i + 1), -dz * i
        nose = 0.025
        verts, tones = [], []
        for k in range(cols + 1):
            t = k / cols * 2 - 1
            x = w / 2 * t
            dip = 0.014 * (1 - t * t) ** 2 * r.uniform(0.7, 1.3)
            chip = r.uniform(0.004, 0.03) if r.random() < 0.3 else 0.0
            verts += [(x, y - dy, z), (x, y - 0.045 - dip, z), (x, y - 0.045 - dip, z + nose), (x, y - 0.014 - dip - chip * 0.5, z + nose - chip * 0.6),
                      (x, y - dip - chip * 0.2, z + nose * 0.3 - chip), (x, y - dip * 0.5, z - dz)]
            tones += [K._tone(-0.05)] * 2 + [K._tone(0.02), (*SALT, 0.35 + chip * 12), (*SALT, 0.3), K._tone(0.0)]
        faces = []
        for k in range(cols):
            for j in range(5):
                a, c = k * 6 + j, (k + 1) * 6 + j
                faces.append((a, c, c + 1, a + 1))
        looks = ["zellige" if tiles else look]
        if tiles:
            add(b, looks[0], verts, [faces[k * 5] for k in range(cols)], color=("tone", tones))
            faces = [f for j, f in enumerate(faces) if j % 5]
        add(b, look, verts, faces, color=("tone", tones))
    for s in (-1, 1):
        # Flanks: a stepped sheet each side.
        pts = [(0.0, 0.0)]
        for i in range(n):
            pts += [(dz * i, dy * (i + 1)), (dz * (i + 1), dy * (i + 1))]
        pts += [(run, 0.0)]
        pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 1e-4]
        tris_pts, tris = K.fill(pts)
        verts = [(s * w / 2, y, -zz) for zz, y in tris_pts]
        faces = []
        for t in tris:
            p = [K.Vector(verts[i]) for i in t]
            faces.append(t if (p[1] - p[0]).cross(p[2] - p[0]).x * s > 0 else tuple(reversed(t)))
        add(b, side, verts, faces)


@saf(dust=0.2, dirt=0.4, ao=0.0)
def tile_dado(b, length=4.0, h=1.2, look="zellige", border="gl_blue", cap=True, broken=0.15, seed=0):
    """A band of mosaic along a wall from the ground up, with a row of glazed
    border tiles, a cap, and places where tiles have dropped off."""
    r = rng("dado", seed)
    hl = length / 2
    holes = []
    for _ in range(int(length * broken * 2)):
        w = r.uniform(0.12, 0.4)
        cx = r.uniform(-hl + 0.45, hl - 0.45) if length > 1.2 else 0.0
        hole = ragged(cx, r.uniform(0.3, h - 0.3) if h > 0.7 else h / 2, w, min(w * 1.2, h * 0.5), r, 9, 0.3)
        # Tiles drop off whole: snap the hole to their grid.
        hole = [(round(x / 0.05) * 0.05, round(y / 0.05) * 0.05) for x, y in hole]
        hole = [p for i, p in enumerate(hole) if p != hole[i - 1]]
        if len(hole) > 3 and all(abs(x) < hl - 0.02 and 0.02 < y < h - 0.02 for x, y in hole) and all(
                math.dist((cx, 0), (sum(q[0] for q in o) / len(o), 0)) > 0.8 for o in holes):
            holes.append(hole)
    slab(b, [(-hl, 0), (hl, 0), (hl, h), (-hl, h)], 0.0, 0.016, look, holes=holes)
    for o in holes:
        sheet(b, o, 0.002, "render_coat")
    n = max(1, round(length / 0.15))
    for i in range(n):
        if r.random() < 0.04:
            continue
        x0, x1 = -hl + length * i / n + 0.002, -hl + length * (i + 1) / n - 0.002
        box(b, x0, x1, h + 0.004, h + 0.075, 0, 0.02, (border, "gl_teal", border, "gl_white")[i % 4] if border == "gl_blue" else border, 0.004, tone=vary(r, 0.14), skip="b",
            r=r, wear=0.3)
    if cap:
        moulding(b, length, [(0, 0), (0.03, 0), (0.04, 0.015), (0.04, 0.035), (0.02, 0.055), (0, 0.06)], "stone_pale", m=move(0, h + 0.08, 0), r=r, chip=0.01)


# --- Columns and arcades --------------------------------------------------------------------------
def column_shape(b, h, rad, r, style="round", look="stone_pale", m=None):
    """A column with a moulded base and a carved capital, `h` to the top of
    its abacus."""
    base = move() if m is None else m
    q = rad
    box(b, -q * 1.55, q * 1.55, 0, 0.09, -q * 1.55, q * 1.55, look, 0.014, m=base, r=r, wear=0.7)
    cap_h = q * 2.6
    y1 = h - cap_h
    lathe(b, [(q * 1.42, 0.09), (q * 1.5, 0.125), (q * 1.42, 0.16), (q * 1.16, 0.175), (q * 1.12, 0.20), (q * 1.24, 0.225), (q * 1.2, 0.25), (q * 1.02, 0.262)], look, 18, m=base, cap=False)
    if style == "octagon":
        lathe(b, [(q * 1.03, 0.262), (q * 0.96, y1 - 0.05)], look, 8, m=base @ move(yaw=PI / 8), smooth=False, cap=False)
    elif style == "twist":
        n, turns = 24, 1.6
        rows = 16
        verts, faces = [], []
        for i in range(rows + 1):
            t = i / rows
            for k in range(n):
                a = TAU * k / n
                rr = q * (0.94 + 0.075 * math.cos(6 * a))
                aa = a + turns * TAU * t / 3
                verts.append((math.cos(aa) * rr, 0.262 + (y1 - 0.05 - 0.262) * t, math.sin(aa) * rr))
        for i in range(rows):
            for k in range(n):
                j = (k + 1) % n
                faces.append((i * n + k, (i + 1) * n + k, (i + 1) * n + j, i * n + j))
        add(b, look, verts, faces, True, m=base)
    else:
        lathe(b, [(q * 1.02, 0.262), (q * 1.0, h * 0.35), (q * 0.92, y1 - 0.05)], look, 18, m=base, cap=False)
    # Capital: a necking ring, a bell of upright leaves, and a square abacus.
    lathe(b, [(q * 0.95, y1 - 0.05), (q * 1.10, y1 - 0.03), (q * 1.10, y1 - 0.005), (q * 0.95, y1)], look, 18, m=base, cap=False)
    lathe(b, [(q * 0.95, y1), (q * 1.0, y1 + cap_h * 0.35), (q * 1.28, y1 + cap_h * 0.70), (q * 1.42, y1 + cap_h * 0.76)], look, 16, m=base, cap=False)
    if not coarse(b):
        for tier, (n, y, tall, lean) in enumerate(((8, 0.0, 0.42, 0.10), (8, 0.24, 0.46, 0.22))):
            for k in range(n):
                a = TAU * (k + 0.5 * tier) / n
                w = q * 0.36
                pts = []
                for t, out, wide in ((0.0, 0.98, 0.8), (0.45, 1.06, 1.0), (0.8, 1.06 + lean * 0.6, 0.8), (1.0, 1.10 + lean * 1.4, 0.25), (0.92, 1.18 + lean * 1.6, 0.15)):
                    pts.append((y1 + cap_h * (y + tall * t), q * out, w * wide))
                verts, faces = [], []
                for yy, rr, ww in pts:
                    verts += [(-ww, yy, rr), (0, yy, rr + 0.35 * ww), (ww, yy, rr)]
                for i in range(len(pts) - 1):
                    for j in range(2):
                        p = i * 3 + j
                        faces.append((p, p + 1, p + 4, p + 3))
                add(b, look, verts, faces, True, m=base @ move(yaw=a), color=("tone", [K._tone(0.12)] * len(verts)))
    s = q * 1.62
    moulding_y = y1 + cap_h * 0.76
    box(b, -s * 0.9, s * 0.9, moulding_y, moulding_y + cap_h * 0.09, -s * 0.9, s * 0.9, look, 0.01, m=base, r=r, wear=0.4)
    box(b, -s, s, moulding_y + cap_h * 0.09, h, -s, s, look, 0.014, m=base, r=r, wear=0.6)


@saf(dust=0.4, dirt=0.55)
def column(b, h=2.4, rad=0.16, style="round", look="stone_pale", seed=0):
    """A free-standing column: `style` round, octagon, or twist."""
    column_shape(b, h, rad, rng("col", seed), style, look)


@saf(dust=0.35, dirt=0.5, reach=0.6)
def arcade(b, bays=3, bay=2.4, h=3.7, spring=2.05, depth=0.42, kind="horseshoe_pointed", look="pl_sand", style="round", stones="ablaq", ends=True, tiles=True,
           two_sided=True, rad=0.15, seed=0):
    """A run of arches on columns along x, centred: the caravanserai's court,
    a gallery, or a shaded street front. Columns stand at every bay line
    (`ends` puts one at each end); the wall over them is solid to `h`."""
    r = rng("arcade", seed)
    L = bays * bay
    pal = STONES[stones]
    w = (bay - rad * 2.0) / (1.10 if kind.startswith("horseshoe") else 1.0)
    crown = min(h - 0.16 - 0.22 * 1.25, spring + w * 0.60)
    holes_top = []
    n = 10 if coarse(b) else 20
    curves = []
    for i in range(bays):
        cx = -L / 2 + bay * (i + 0.5)
        c = arch_curve(kind, w, crown - spring, n)
        lift = spring - c[0][1]
        # The arch springs from the capitals' tops, whatever its shape.
        c = [(x, y) for x, y in arch_curve(kind, w, crown - spring + 0.0, n)]
        lift = spring - c[0][1]
        c = [(x + cx, y + lift) for x, y in c]
        curves.append((cx, c))
        crown_y = max(p[1] for p in c)
        holes_top.append(crown_y)
    h = max(h, max(holes_top) + 0.44)
    line = [(-L / 2, spring)]
    for _cx, c in curves:
        line += c
    line += [(L / 2, spring)]
    line = [p for i, p in enumerate(line) if i == 0 or math.dist(p, line[i - 1]) > 1e-4]
    outline = line + [(L / 2, h), (-L / 2, h)]
    sheet(b, outline, depth / 2, look, grid=0.5, r=r)
    sheet(b, outline, -depth / 2, look, back=True, grid=0.5, r=r)
    # Soffits.
    verts = [(x, y, z) for z in (-depth / 2, depth / 2) for x, y in line]
    k = len(line)
    add(b, look, verts, [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)])
    add(b, look, [(-L / 2, h, -depth / 2), (-L / 2, h, depth / 2), (L / 2, h, depth / 2), (L / 2, h, -depth / 2)], [(0, 1, 2, 3)])
    for s in (-1, 1):
        x = s * L / 2
        q = [(x, spring, -depth / 2), (x, spring, depth / 2), (x, h, depth / 2), (x, h, -depth / 2)]
        add(b, look, q, [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)])
    for side in ((move(0, 0, depth / 2), move(0, 0, -depth / 2, yaw=PI)) if two_sided else (move(0, 0, depth / 2),)):
        for cx, c in curves:
            lift = c[0][1]
            raw = arch_curve(kind, w, crown - spring, n)
            voussoirs(b, kind, w, crown - spring, r, 0.22, 0.0, 0.035, pal, m=side @ move(cx, lift - raw[0][1], 0))
        if tiles:
            # A star of tile in each spandrel.
            for i in range(1, bays):
                x = -L / 2 + bay * i
                y = spring + (max(holes_top) - spring) * 0.78
                rad_ = 0.15
                star = [(x + math.cos(TAU * q / 16) * rad_ * (1 if q % 2 == 0 else 0.74), y + math.sin(TAU * q / 16) * rad_ * (1 if q % 2 == 0 else 0.74)) for q in range(16)]
                stone(b, star, 0, 0.03, "gl_teal", 0.012, m=side, tone=vary(r, 0.1), r=r)
                stone(b, [(x + (px - x) * 0.55, y + (py - y) * 0.55) for px, py in star], 0.02, 0.042, "gl_saffron", 0.008, m=side, r=r)
        moulding(b, L, PROFILES["string"], "stone_pale", m=side @ move(0, h - 0.16, 0), r=r, chip=0.02)
    # Imposts and columns.
    rng_c = range(0 if ends else 1, bays + 1 if ends else bays)
    for i in rng_c:
        x = -L / 2 + bay * i
        half = rad * 1.62
        for z in ((-depth / 2 + half * 0.9, depth / 2 - half * 0.9) if depth > 0.62 else (0.0,)):
            column_shape(b, spring - 0.10, rad, r, style, "stone_pale", m=move(x, 0, z, yaw=r.uniform(-0.03, 0.03)))
        box(b, x - rad * 1.25, x + rad * 1.25, spring - 0.10, spring + 0.004, -depth / 2 - 0.02, depth / 2 + 0.02, "stone_pale", 0.014, r=r, wear=0.5)


# --- Landmarks --------------------------------------------------------------------------------------
@saf(dust=0.35, dirt=0.5, reach=0.4)
def gate_portal(b, w=3.0, h=4.0, total_w=6.6, total_h=7.6, depth=1.3, leaves="open", wall=0.45, seed=0):
    """The caravanserai's gate: a tall frame standing proud of its wall, a
    deep niche whose head steps down in tiers of small arches, bands of
    mosaic, and an arched doorway (`w` x `h`, clear through) with studded
    leaves. Origin at the threshold's centre on the frame's front face; the
    doorway's wall is `depth` back and `wall` thick."""
    r = rng("gate", seed)
    hw, tw = w / 2, total_w / 2
    nw = min(tw - 0.75, hw + 0.55)          # half width of the niche
    ntop = total_h - 1.25
    niche = [(x, max(y, 0.0005)) for x, y in opening("pointed", nw * 2, ntop, 24)]
    # The frame.
    sheet(b, [(-tw, 0), (tw, 0), (tw, total_h), (-tw, total_h)], 0, "pl_ochre", holes=[niche], grid=0.35, r=r)
    rim(b, niche, -depth * 0.32, 0, "pl_chalk", inward=True, skip_floor=0.001)
    add(b, "pl_ochre", [(-tw, total_h, -depth), (-tw, total_h, 0), (tw, total_h, 0), (tw, total_h, -depth)], [(0, 1, 2, 3)])
    voussoirs(b, "pointed", nw * 2, ntop, r, 0.30, 0.0, 0.055, ("stone_pale", "stone_rose"))
    spring = arch_curve("pointed", nw * 2, ntop)[0][1]
    # Mosaic borders: two uprights and a lintel panel over the arch.
    bx = tw - 0.36
    band = 0.34
    for s in (-1, 1):
        sheet(b, [(min(s * (bx - band / 2), s * (bx + band / 2)), 0.9), (max(s * (bx - band / 2), s * (bx + band / 2)), 0.9), (max(s * (bx - band / 2), s * (bx + band / 2)), total_h - 0.35), (min(s * (bx - band / 2), s * (bx + band / 2)), total_h - 0.35)], 0.012, "zellige")
        for x in (bx - band / 2 - 0.03, bx + band / 2 + 0.03):
            moulding(b, total_h - 1.25, [(0, -0.03), (0.04, -0.03), (0.05, 0), (0.04, 0.03), (0, 0.03)], "stone_pale", m=move(s * x, 0.9 + (total_h - 1.25) / 2, 0, roll=PI / 2), r=r, chip=0.012)
        # Ashlar foot.
        box(b, s * (nw + 0.02), s * (tw + 0.05), 0, 0.85, -depth, 0.06, "ashlar", 0.02, r=r, wear=0.5, skip="b")
        moulding(b, tw - nw + 0.08, PROFILES["coping"], "stone_pale", m=move(s * (nw + tw + 0.03) / 2, 0.80, 0.03), r=r, chip=0.02)
        # Engaged columns at the niche's mouth.
        column_shape(b, spring, 0.11, r, "twist", "stone_pale", m=move(s * (nw - 0.12), 0, -0.14))
    y0 = ntop + 0.42
    sheet(b, [(-bx + band / 2 + 0.06, y0), (bx - band / 2 - 0.06, y0), (bx - band / 2 - 0.06, total_h - 0.35), (-bx + band / 2 + 0.06, total_h - 0.35)], 0.012, "zellige")
    frame(b, 2 * (bx - band / 2 - 0.06), y0, total_h - 0.35, r, "stone_pale", size=0.05, proud=0.045)
    moulding(b, 2 * (bx - band / 2 - 0.06), [(0, 0), (0.035, 0), (0.045, 0.025), (0.035, 0.05), (0, 0.05)], "stone_pale", m=move(0, y0 - 0.025, 0), r=r, chip=0.01)
    # The niche steps back in nested arches, each narrower and lower than the
    # one before it, its edge picked out in stone or glaze.
    steps = 3
    face = 0.0
    shape_w, shape_h = nw * 2, ntop
    for k in range(steps):
        z = -depth * (0.30 + 0.26 * k)
        inner_w, inner_h = shape_w - 0.34, shape_h - 0.24
        ring_w = opening("pointed", inner_w, inner_h, 24)
        outer_o = opening("pointed", shape_w, shape_h, 24)
        look_ = ("pl_chalk", "zellige", "pl_chalk")[k]
        sheet(b, outer_o, z, look_, holes=[[(x, max(y, 0.0005)) for x, y in ring_w]])
        rim(b, ring_w, -depth, z, ("pl_blue", "pl_chalk", "pl_blue")[k], inward=True, skip_floor=0.0)
        # A torus moulding round each edge.
        curve = arch_curve("pointed", inner_w + 0.03, inner_h + 0.015, 20)
        pipe(b, [(curve[0][0], 0.0, z), *((x, y, z) for x, y in curve), (curve[-1][0], 0.0, z)], 0.035, "stone_pale", 6)
        shape_w, shape_h = inner_w, inner_h
    del face
    bw, bh = shape_w, shape_h
    # The doorway wall at the niche's back.
    dhole = opening("horseshoe_pointed", w, h, 22)
    back = -depth
    clear = [(x, max(y, 0.0005)) for x, y in dhole]
    sheet(b, opening("pointed", bw, bh, 24), back + 0.002, "pl_chalk", holes=[clear], grid=0.35, r=r)
    # Mosaic fills the head over the door.
    top_y = arch_curve("horseshoe_pointed", w, h)[0][1] + 0.02
    head = [p for p in arch_curve("pointed", bw - 0.16, bh - 0.12, 24) if p[1] > top_y]
    ring_o = [(x * (1 + 0.74 / w), y + 0.36 * max(0.0, (y - top_y) / (h - top_y))) for x, y in arch_curve("horseshoe_pointed", w, h, 24) if y > top_y]
    if len(head) > 2 and ring_o:
        lim = max(abs(p[0]) for p in head) - 0.02
        sheet(b, [(head[0][0], top_y), *head, (head[-1][0], top_y)], back + 0.012, "zellige", holes=[[(max(-lim, ring_o[0][0]), top_y + 0.001), *((min(lim, max(-lim, x)), y) for x, y in ring_o), (min(lim, ring_o[-1][0]), top_y + 0.001)]])
    rim(b, dhole, back - wall, back, "stone_pale", inward=True, skip_floor=0.0)
    m = move(0, 0, back)
    voussoirs(b, "horseshoe_pointed", w, h, r, 0.34, 0, 0.05, ("stone_pale", "stone_rose"), m=m)
    s_y = arch_curve("horseshoe_pointed", w, h)[0][1]
    jamb_stones(b, w, s_y - 0.12, r, 0.34, 0, 0.05, m=m)
    for s in (-1, 1):
        box(b, s * (hw - 0.05), s * (hw + 0.38), s_y - 0.13, s_y, -0.02, 0.085, "stone_pale", 0.015, m=m, r=r, wear=0.5)
        # Benches in the cheeks.
        box(b, s * (nw - 0.01), s * (nw - 0.40), 0, 0.46, back + 0.05, -0.35, "ashlar", 0.02, r=r, wear=0.6)
    # Leaves.
    if leaves:
        lh = s_y - 0.03
        for s in (-1, 1):
            swing = {"open": PI / 2 + 0.25, "ajar": 0.7, "closed": 0.0}[leaves]
            lm = move(s * (hw - 0.02), 0.02, back - wall * 0.75) @ move(yaw=s * swing)
            if s == 1:
                lm = lm @ K.Matrix.Scale(-1, 4, (1, 0, 0))
            door_leaf(b, hw - 0.03, lh, "studded", "tb_turquoise", r, lm)
        if leaves == "closed":
            sheet(b, [(x * 0.995, y) for x, y in dhole if y >= s_y - 0.05], back - wall * 0.7, "tb_turquoise")
    # Cornice and stepped crest.
    moulding(b, total_w + 0.12, PROFILES["cornice"], "stone_pale", m=move(0, total_h - 0.22, 0), r=r, chip=0.03)
    parapet.raw(_moved(b, move(0, total_h + 0.14, 0.02)), length=total_w, h=0.85, t=0.3, kind="step", look="pl_ochre", seed=seed)
    # Flanks and top.
    for s in (-1, 1):
        sheet(b, [(0, 0), (depth, 0), (depth, total_h), (0, total_h)], tw, "pl_ochre", m=move(yaw=s * PI / 2) @ move(0 if s > 0 else -depth, 0, 0), grid=0.6, r=r)
    # A brass lantern on a chain in the arch.
    pipe(b, [(0, ntop - 0.3, -depth * 0.45), (0, h + 0.75, -depth * 0.45)], 0.008, "brass_old", 4, detail=True)
    lantern_shape(b, move(0, h + 0.25, -depth * 0.45), 0.5, r)


def lantern_shape(b, m, size, r, lit=True):
    """A pierced brass lantern `size` tall, hung from its top."""
    q = size * 0.30
    lathe(b, [(q * 0.4, 0), (q * 0.75, size * 0.06), (q, size * 0.16)], "brass_old", 8, m=m, smooth=False)
    lathe(b, [(q * 0.90, size * 0.16), (q * 0.90, size * 0.60)], "gl_lantern" if lit else "glass_shop", 8, m=m, smooth=False, cap=False)
    for k in range(8):
        a = TAU * k / 8
        x, z = math.cos(a) * q * 0.97, math.sin(a) * q * 0.97
        box(b, -0.012 * size * 2, 0.012 * size * 2, size * 0.14, size * 0.62, -0.01, 0.01, "brass_old", m=m @ move(x, 0, z, yaw=-a + PI / 2))
    lathe(b, [(q, size * 0.60), (q * 1.12, size * 0.63), (q * 0.7, size * 0.74), (q * 0.62, size * 0.82), (q * 0.2, size * 0.92), (q * 0.14, size), (0.0001, size)], "brass_old", 8, m=m, smooth=False, cap=False)


def _half_width(poly, y):
    """Half the width of a symmetric outline at height y."""
    best = 0.0
    for i in range(len(poly)):
        (x0, y0), (x1, y1) = poly[i - 1], poly[i]
        if (y0 - y) * (y1 - y) <= 0 and abs(y1 - y0) > 1e-9:
            best = max(best, abs(x0 + (x1 - x0) * (y - y0) / (y1 - y0)))
    return best


class _moved:
    """A model that puts everything added to it through a matrix."""

    def __init__(self, b, m):
        self._b, self._m = b, m
        self.main, self.detail = _Sink(b.main, m), _Sink(b.detail, m)
        self.coarse = coarse(b)
        self.lite = lite(b)
        self._part_geo = b._part_geo


class _Sink:
    def __init__(self, geo, m):
        self._geo, self._m = geo, m

    def add(self, look, verts, faces, smooth=False, uvs=None, color=None):
        self._geo.add(look, [tuple(self._m @ K.Vector(v)) for v in verts], faces, smooth, uvs, color)


def _dome_profile(rad, tall, bulge, n):
    pts = []
    for i in range(n + 1):
        t = i / n
        a = PI / 2 * t
        q = math.cos(a) ** 0.82
        pts.append((rad * (q + bulge * math.sin(PI * min(1, t * 1.9)) * (1 - t)), tall * (math.sin(a) ** 0.95 * 0.94 + 0.06 * t ** 3)))
    pts[-1] = (0.02, tall)
    return pts


@saf(dust=0.10, dirt=0.0, ground=False, reach=0.4)
def tiled_dome(b, rad=2.4, tall=2.9, drum=1.3, seed=0, ribs=16, windows=True, look="pl_chalk"):
    """A glazed dome on a pierced drum, with a brass finial: turquoise tile
    with a lattice of blue and white, some of it dropped off. Origin at the
    drum's foot."""
    r = rng("dome", seed)
    sides = 24 if coarse(b) else 48
    lathe(b, [(rad * 1.06, 0), (rad * 1.06, 0.14), (rad * 0.99, 0.18), (rad * 0.99, drum - 0.12)], look, sides, cap=False)
    lathe(b, crease([(rad * 0.99, drum - 0.12), (rad * 1.05, drum - 0.10), (rad * 1.09, drum - 0.02), (rad * 1.09, drum + 0.04), (rad * 1.0, drum + 0.07)]), "stone_pale", sides, cap=False)
    lathe(b, [(rad * 0.996, drum - 0.42), (rad * 0.996, drum - 0.14)], "zellige", sides, cap=False)
    if windows:
        for k in range(8):
            m = move(yaw=TAU * k / 8) @ move(0, 0.28, rad * 0.985)
            hole = opening("horseshoe_pointed", 0.42, drum * 0.50, 10)
            sheet(b, hole, 0.012, "v_dark", m=m)
            voussoirs(b, "horseshoe_pointed", 0.42, drum * 0.50, r, 0.08, 0, 0.04, ("stone_pale", "stone_pale"), m=m)
    rows = 10 if coarse(b) else 22
    prof = _dome_profile(rad, tall, 0.07, rows)
    # Shallow gores of glazed courses over a belt of mosaic between two
    # blue rings. The tiles themselves are in the texture.
    belt = max(1, rows // 6)

    def skin(i, k):
        q, y = prof[i]
        t = i / rows
        gore = abs(math.sin(ribs / 2 * TAU * k / sides))
        q *= 1.0 + (0.035 * gore - 0.015) * (1 if i > belt + 1 else 0) * (1 - t ** 3)
        a = TAU * k / sides
        return (math.cos(a) * q, drum + 0.07 + y, math.sin(a) * q)

    for look_, lo, hi in (("glaze_blue", 0, 1), ("zellige", 1, belt), ("glaze_blue", belt, belt + 1), ("glaze_teal", belt + 1, rows)):
        verts, faces, tones = [], [], []
        for i in range(lo, hi + 1):
            for k in range(sides):
                verts.append(skin(i, k))
                gore = abs(math.sin(ribs / 2 * TAU * k / sides))
                # Dust lies on the shoulders and in the valleys between gores.
                dusty = 0.0 if look_ == "zellige" else 0.10 + 0.30 * K.smoothstep(0.35, 0.95, i / rows) + 0.16 * (1 - gore) ** 2 + 0.12 * K.noise.noise((k * 0.35, i * 0.5, seed))
                tones.append((0.62, 0.55, 0.42, max(0.0, dusty)))
        for i in range(hi - lo):
            for k in range(sides):
                n_ = (k + 1) % sides
                faces.append((i * sides + k, (i + 1) * sides + k, (i + 1) * sides + n_, i * sides + n_))
        add(b, look_, verts, faces, True, color=("tone", tones))
    y = drum + 0.05 + tall
    lathe(b, [(0.09, y - 0.03), (0.05, y + 0.08), (0.13, y + 0.2), (0.05, y + 0.32), (0.03, y + 0.38), (0.085, y + 0.47), (0.03, y + 0.55), (0.012, y + 0.62), (0.008, y + 0.95), (0.0001, y + 0.97)], "brass_bright", 12, cap=False)


@saf(dust=0.35, dirt=0.5, reach=0.4)
def clock_tower(b, w=2.6, h=13.5, look="pl_sand", accent="pl_terracotta", stopped=(4, 40), seed=0):
    """The town's slim clock tower: battered ashlar foot, three stages with
    arched panels, a stopped clock on each face, an open belfry with a bell,
    and a small tiled dome. Solid: collide as a box `w` square."""
    r = rng("tower", seed)
    hw = w / 2
    s1, s2, s3 = h * 0.30, h * 0.56, h * 0.74
    box(b, -hw - 0.12, hw + 0.12, 0, 0.9, -hw - 0.12, hw + 0.12, "ashlar", 0.03, r=r, wear=0.5, taper=0.03)
    for i, (y0, y1, k) in enumerate(((0.9, s1, 1.0), (s1, s2, 0.95), (s2, s3, 0.90))):
        q = hw * k
        for side in range(4):
            m = move(yaw=side * PI / 2) @ move(0, y0, q)
            ph = y1 - y0
            if i < 2:
                pw = q * 1.15
                hole = shifted(opening("pointed" if i else "horseshoe_pointed", pw, ph * 0.72, 16), 0, ph * 0.12)
                sheet(b, [(-q, 0), (q, 0), (q, ph), (-q, ph)], 0, look, holes=[hole], m=m, grid=0.35, r=r)
                rim(b, hole, -0.13, 0, look, inward=True, m=m)
                sheet(b, hole, -0.13, accent, m=m)
                voussoirs(b, "pointed" if i else "horseshoe_pointed", pw, ph * 0.72, r, 0.17, 0, 0.035, m=m @ move(0, ph * 0.12, 0))
                # A slit window in the panel.
                slit = shifted(opening("round", 0.24, 0.9, 8), 0, ph * 0.34)
                sheet(b, slit, -0.125, "v_dark", m=m)
                voussoirs(b, "round", 0.24, 0.9, r, 0.07, -0.13, -0.09, ("stone_pale", "stone_pale"), m=m @ move(0, ph * 0.34, 0), count=7)
            else:
                sheet(b, [(-q, 0), (q, 0), (q, ph), (-q, ph)], 0, look, m=m, grid=0.6, r=r)
                sheet(b, [(-q * 0.94, 0.12), (q * 0.94, 0.12), (q * 0.94, ph - 0.2), (-q * 0.94, ph - 0.2)], 0.012, "zellige", m=m)
                rad = min(q * 0.78, ph * 0.40)
                clock_face(b, rad, m @ move(0, ph * 0.49, 0.015), stopped, r)
        for side in range(4):
            m = move(yaw=side * PI / 2) @ move(0, y1 - 0.12, q)
            moulding(b, 2 * q + 0.1, PROFILES["string"], "stone_pale", m=m, r=r, chip=0.02)
        # Plug the ledge where the next stage steps in.
        box(b, -q, q, y1 - 0.05, y1, -q, q, "stone_pale", skip="d")
    # Belfry: four arches on corner piers.
    q = hw * 0.86
    bh = h - s3 - 1.4
    for side in range(4):
        m = move(yaw=side * PI / 2) @ move(0, s3, q)
        hole = opening("horseshoe_pointed", q * 1.15, bh * 0.80, 16)
        slab(b, [(-q, 0), (q, 0), (q, bh), (-q, bh)], -0.22, 0, look, holes=[[(x, y + 0.02) for x, y in hole]], m=m, back=True)
        voussoirs(b, "horseshoe_pointed", q * 1.15, bh * 0.80, r, 0.14, 0, 0.03, m=m @ move(0, 0.02, 0))
        moulding(b, 2 * q + 0.16, PROFILES["cavetto"], "stone_pale", m=m @ move(0, bh - 0.1, 0), r=r, chip=0.03)
        parapet.raw(_moved(b, m @ move(0, bh + 0.26, 0.16)), length=2 * q + 0.32, h=0.42, t=0.14, kind="step", look=look, cap=None, seed=seed + side)
    box(b, -q, q, s3 + bh + 0.1, s3 + bh + 0.28, -q, q, "stone_pale")
    # The bell.
    by = s3 + bh * 0.36
    lathe(b, [(0.30, by), (0.27, by + 0.06), (0.20, by + 0.24), (0.17, by + 0.42), (0.10, by + 0.52), (0.0001, by + 0.55)], "brass_old", 16, cap=False)
    box(b, -q + 0.1, q - 0.1, by + 0.55, by + 0.67, -0.07, 0.07, "tb_dark", 0.01)
    dome_b = _moved(b, move(0, s3 + bh + 0.28, 0))
    tiled_dome.raw(dome_b, rad=q * 0.72, tall=q * 0.95, drum=0.30, windows=False, seed=seed, ribs=12)


def clock_face(b, rad, m, time, r):
    lathe(b, crease([(rad * 1.14, 0), (rad * 1.14, 0.05), (rad * 1.04, 0.085), (rad, 0.05)]), "stone_pale", 28, m=m @ move(pitch=PI / 2), cap=False)
    lathe(b, [(rad, 0.03), (0.0001, 0.03)], "enamel", 28, m=m @ move(pitch=PI / 2), cap=False, smooth=False)
    for k in range(12):
        a = TAU * k / 12
        ln = 0.17 if k % 3 == 0 else 0.10
        box(b, -0.02 * (2 if k % 3 == 0 else 1), 0.02 * (2 if k % 3 == 0 else 1), rad * (0.92 - ln), rad * 0.92, 0.031, 0.036, "nail_iron", m=m @ move(roll=-a), skip="b")
    hh, mm = time
    for ang, ln, wd in ((TAU * (hh + mm / 60) / 12, 0.52, 0.045), (TAU * mm / 60, 0.80, 0.03)):
        v = [(-wd, -rad * 0.12, 0.05), (wd, -rad * 0.12, 0.05), (wd * 0.8, rad * ln * 0.7, 0.05), (0, rad * ln, 0.05), (-wd * 0.8, rad * ln * 0.7, 0.05)]
        add(b, "nail_iron", v, [(0, 1, 2, 3, 4)], m=m @ move(roll=-ang))
    lathe(b, [(0.05, 0.03), (0.05, 0.06), (0.0001, 0.065)], "brass_old", 8, m=m @ move(pitch=PI / 2), cap=False)


# --- Ruins ------------------------------------------------------------------------------------------
@saf(dust=0.7, dirt=0.4, reach=0.6)
def ruined_wall(b, length=4.0, h=3.2, low=0.7, t=0.4, look="pl_ochre", under="brick_mud", both=True, rubble=True, seed=0):
    """The broken end of a wall: full height at -x, stepping down through torn
    courses to `low` at +x, plaster hanging on in places, reinforcing bars,
    and a spill of rubble at its foot. Centred; front +z."""
    r = rng("ruin", seed)
    hl = length / 2
    n = max(6, round(length / 0.26))
    line = []
    for i in range(n + 1):
        u = i / n
        drop = K.smoothstep(0.12, 0.95, u)
        y = K.lerp(h, low, drop) + r.uniform(-0.18, 0.18) * (0.3 + drop) * (1 if 0 < i < n else 0.3)
        # Bricks break in steps, not slopes.
        y = max(low * 0.6, round(y / 0.14) * 0.14)
        x = -hl + length * u
        if line and abs(line[-1][1] - y) > 1e-6:
            line.append((x - 0.02, line[-1][1]))
        line.append((x, y))
    line[0] = (-hl, h)
    core = [(-hl, 0), (hl, 0)] + list(reversed(line))
    core = [p for i, p in enumerate(core) if math.dist(p, core[i - 1]) > 1e-4]
    slab(b, core, -t / 2, t / 2, under, back=True)
    # The skin that is left: pulled back raggedly from the broken line.
    for z, back in ((t / 2, False), (-t / 2, True))[: 2 if both else 1]:
        skin = []
        for x, y in line:
            pull = r.uniform(0.12, 0.55) * (0.4 + (x + hl) / length)
            skin.append((x, max(0.25, y - pull)))
        cut = [p for p in skin if p[0] < hl - 0.25]
        cut = [cut[0]] + [(x + r.uniform(-0.04, 0.04), y) for x, y in cut[1:]]
        cut = [p for i, p in enumerate(cut) if i == 0 or p[0] > cut[i - 1][0] + 0.03]
        end = cut[-1][0]
        poly = [(-hl, 0), (end + 0.1, 0), (end + 0.14, cut[-1][1] * 0.5)] + list(reversed(cut))
        holes = [ragged(-hl + length * 0.28, h * 0.42, 0.7, 0.5, r, 16)] if length > 2.5 else []
        zz = 0.03 if not back else -0.03
        sheet(b, poly, z + zz, look, holes=holes, grid=0.4, r=r, back=back)
        for ring, inward in [(poly, False)] + [(o, True) for o in holes]:
            if back:
                rim(b, ring, z + zz, z, "render_coat", inward=inward)
            else:
                rim(b, ring, z, z + zz, "render_coat", inward=inward)
    for _ in range(4):
        # Bent bars out of the break.
        i = r.randint(n // 3, n)
        x, y = line[min(i, len(line) - 1)]
        p = [(x, y - 0.1, r.uniform(-0.1, 0.1))]
        for _k in range(4):
            p.append((p[-1][0] + r.uniform(-0.04, 0.16), p[-1][1] + r.uniform(0.02, 0.16), p[-1][2] + r.uniform(-0.09, 0.09)))
        pipe(b, p, 0.008, "st_ironrust", 5, detail=True)
    if rubble:
        rubble_shape(b, length * 0.62, 1.5, 0.42, r, m=move(hl * 0.5, 0, t * 0.6), look=look, under=under)


def rubble_shape(b, w, d, h, r, m=None, look="pl_ochre", under="brick_mud", chunks=26):
    """A low mound of dust and broken masonry with whole pieces on it."""
    m = m or move()
    n = 9 if not coarse(b) else 5
    verts, faces = [], []
    bump = [[r.uniform(-0.05, 0.05) for _ in range(n + 1)] for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(n + 1):
            u, v = i / n * 2 - 1, j / n * 2 - 1
            f = max(0.0, 1 - math.hypot(u, v) ** 1.5)
            y = h * f + bump[i][j] * f ** 0.4
            verts.append((u * w / 2, y - 0.01, v * d / 2))
    for i in range(n):
        for j in range(n):
            c = (verts[i * (n + 1) + j][1] + verts[(i + 1) * (n + 1) + j + 1][1])
            if c > -0.015 or f:
                a = i * (n + 1) + j
                faces.append((a, a + 1, a + n + 2, a + n + 1))
    keep = [f_ for f_ in faces if max(verts[k][1] for k in f_) > 0.004]
    add(b, "rubble_bed", verts, keep, True, m=m)
    for i in range(chunks if not coarse(b) else chunks // 3):
        a, q = r.random() * TAU, r.random() ** 0.7
        x, z = math.cos(a) * q * w / 2 * 1.08, math.sin(a) * q * d / 2 * 1.08
        y = h * max(0.0, 1 - q ** 1.5)
        s = r.uniform(0.07, 0.26) * (1.2 - 0.5 * q)
        turn = m @ move(x, y + s * 0.12, z, yaw=r.random() * TAU, pitch=r.uniform(-0.6, 0.6), roll=r.uniform(-0.6, 0.6))
        kind = r.random()
        if kind < 0.45:
            # Whole or broken bricks.
            box(b, -0.12, r.uniform(0.02, 0.12), -0.035, 0.035, -0.055, 0.055, under if under != "fieldstone" else "stone_worn", 0.008, m=turn, r=r, wear=0.5, warp=0.012, tone=vary(r, 0.2))
        elif kind < 0.8:
            poly = ragged(0, 0, s * 1.5, s * 1.2, r, 7, 0.3)
            slab(b, poly, -0.02, 0.022, "render_coat", m=turn @ move(pitch=PI / 2), back=True, tone=vary(r, 0.15), look_rim="render_coat")
            sheet(b, [(px * 0.95, py * 0.95) for px, py in poly], 0.026, look, m=turn @ move(pitch=PI / 2))
        else:
            box(b, -s * 0.6, s * 0.6, -s * 0.4, s * 0.4, -s * 0.5, s * 0.5, "render_coat", s * 0.16, m=turn, r=r, warp=s * 0.16, wear=0.4, tone=vary(r, 0.2))


@saf(dust=0.7, dirt=0.4)
def rubble_pile(b, w=2.2, d=1.6, h=0.6, look="pl_ochre", under="brick_mud", timbers=True, seed=0):
    """A heap of fallen masonry: dust and small stuff underneath, bricks and
    slabs of plaster on top, a snapped beam or two."""
    r = rng("rubble", seed)
    rubble_shape(b, w, d, h, r, look=look, under=under, chunks=int(26 * w * d / 3 + 8))
    if timbers:
        for _ in range(2):
            a = r.random() * TAU
            m = move(r.uniform(-0.3, 0.3) * w, h * 0.55, r.uniform(-0.25, 0.25) * d, yaw=a, roll=r.uniform(0.15, 0.5))
            box(b, -w * 0.3, w * 0.34, -0.05, 0.05, -0.06, 0.06, "tb_dark", 0.01, m=m, r=r, wear=0.7, warp=0.02)
