"""Saffron's vehicles: a coach, a saloon (as a taxi, parked, or burnt out), a
delivery van, a flatbed lorry (upright or on its side), a scooter, and a
donkey cart. All invented makes. See the catalogue in tools/saffron_models.py.

A body is drawn from its side view: a silhouette (rounded where it bends), the
wheel arches and the windows cut out of it, and a width that depends on where
along and how high up you are. `Body` turns that into a shell with rounded
edges, glass, shut lines that follow the surface, and wheel wells. Length runs
along z with the front toward +z; +x is the car's left.
"""

from __future__ import annotations

import math

import saffron_kit as K
from saffron_kit import PI, TAU, add, ball, box, coarse, crease, lathe, lite, move, noise, pipe, rng, saf, sub, vary


def rounded(points, n=3):
    """The silhouette with each corner turned through a fillet: `points` are
    (s, y, radius, what follows it). Returns [(s, y, what)]."""
    out = []
    for i, (s, y, rad, what) in enumerate(points):
        if i in (0, len(points) - 1) or rad <= 0 or n < 2:
            out.append((s, y, what))
            continue
        a, c = points[i - 1], points[i + 1]
        p = K.Vector((s, y))
        u, v = (K.Vector((a[0], a[1])) - p), (K.Vector((c[0], c[1])) - p)
        q = min(rad, u.length * 0.42, v.length * 0.42)
        p0, p1 = p + u.normalized() * q, p + v.normalized() * q
        for k in range(n + 1):
            t = k / n
            w = p0 * (1 - t) ** 2 + p * 2 * t * (1 - t) + p1 * t * t
            out.append((w.x, w.y, what if k == n else "same"))
    # A fillet takes the look of the panel before it.
    last = points[0][3]
    fixed = []
    for s, y, what in out:
        if what != "same":
            last = what if what != "glass" else last
            fixed.append((s, y, what))
        else:
            fixed.append((s, y, last))
    return fixed


class Skin:
    """Faces that share a vertex wherever they meet, so shading runs smoothly
    over the whole shell."""

    def __init__(self):
        self.parts = {}

    def face(self, look, pts):
        verts, index, faces = self.parts.setdefault(look, ([], {}, []))
        ids = []
        for p in pts:
            key = tuple(round(c, 4) for c in p)
            if key not in index:
                index[key] = len(verts)
                verts.append(tuple(p))
            if not ids or index[key] != ids[-1]:
                ids.append(index[key])
        if len(ids) > 2 and ids[0] == ids[-1]:
            ids.pop()
        if len(ids) > 2:
            faces.append(tuple(ids))

    def emit(self, b, m=None, tone=None):
        for look, (verts, _i, faces) in self.parts.items():
            tones = [K._tone(tone(*v)) for v in verts] if tone else [(0, 0, 0, 0)] * len(verts)
            add(b, look, verts, faces, True, color=("tone", tones), m=m)


def squeeze(b, z0, z1, by):
    """Shortens a finished vehicle by `by` metres between z0 and z1 (its wheel
    arches stay round) and centres it again. Negative stretches."""
    keep = (z1 - z0 - by) / (z1 - z0)

    def at(z):
        if z >= z1:
            return z - by / 2
        if z <= z0:
            return z + by / 2
        return z0 + by / 2 + (z - z0) * keep
    for geo in (b.main, b.detail):
        for i, (look, v, *rest) in enumerate(geo.pieces):
            geo.pieces[i] = (look, [(x, y, at(z)) for x, y, z in v], *rest)


def clip(poly, y, above):
    """The part of a polygon above or below a height."""
    out = []
    for i in range(len(poly)):
        a, c = poly[i - 1], poly[i]
        ina, inc = (a[1] >= y) == above, (c[1] >= y) == above
        if ina != inc:
            t = (y - a[1]) / (c[1] - a[1])
            out.append((a[0] + (c[0] - a[0]) * t, y))
        if inc:
            out.append(c)
    return [p for i, p in enumerate(out) if math.dist(p, out[i - 1]) > 1e-5]


class Body:
    """`sil`: the silhouette from the front's foot over the top to the rear's,
    [(s, y, fillet, look of the panel that follows, or "glass", or None)].
    `arches`: [(s, radius)], centred at the axles' height `axle`. `windows`:
    polygons in the side view. `wide(s, y)`: half the width there."""

    def __init__(self, b, sil, arches, windows, wide, sill=0.30, axle=0.32, edge=0.05, paint="vp_white", lower=None, split=0.8, crown=0.025, glass="v_glass", grid=0.24,
                 m=None, tone=None, trim="v_trim", wells=True, roof_look=None):
        self.b, self.wide, self.m, self.trim, self.crown = b, wide, m, trim, crown
        n = 1 if coarse(b) else 3
        line = rounded(sil, n)
        self.line = line
        skin = Skin()
        pts = [K.Vector((s, y)) for s, y, _w in line]
        k = len(pts)
        # Inward normals of the silhouette (the body lies to the right as it
        # runs front, top, rear).
        inn = []
        for i in range(k):
            d = (pts[min(i + 1, k - 1)] - pts[max(i - 1, 0)]).normalized()
            inn.append(K.Vector((-d.y, d.x)))
        inner = [p + q * edge for p, q in zip(pts, inn)]
        arcs = 1 if coarse(b) else 3
        self.half = []
        rings = []
        for i in range(k):
            w = wide(inner[i].x, inner[i].y)
            ring = []
            for a in range(arcs + 1):
                t = PI / 2 * a / arcs
                q = inner[i] - inn[i] * edge * math.sin(t)
                ring.append((w - edge * (1 - math.cos(t)), q.y, q.x))
            rings.append(ring)
            self.half.append(ring[-1][0])
        cols = 2 if coarse(b) else 6

        def across(i, u):
            """A point on the ribbon at silhouette point i, u from 1 (left) to -1."""
            x = rings[i][-1][0] * u
            c = crown * (1 - u * u)
            p = pts[i] - inn[i] * c
            return (x, p.y, p.x)
        for i in range(k - 1):
            what = line[i][2]
            shade = what if what not in ("glass", None) else paint
            if roof_look and what == "roof":
                shade = roof_look
            elif shade in ("paint", "roof"):
                shade = paint
            elif shade == "lower":
                shade = lower or paint
            for s in (1, -1):
                for a in range(arcs):
                    q = [rings[i][a], rings[i + 1][a], rings[i + 1][a + 1], rings[i][a + 1]]
                    q = [(x * s, y, z) for x, y, z in q]
                    skin.face(shade, q if s > 0 else q[::-1])
            if what is None:
                continue
            if what == "glass":
                e = 0.06
                ln = (pts[i + 1] - pts[i]).length
                fu, ft = 1 - e * 1.5 / max(self.half[i], 0.1), e / ln
                us, ts = [1, fu] + [fu * (1 - 2 * j / 4) for j in range(1, 4)] + [-fu, -1], [0, ft, 1 - ft, 1]

                def at(u, t, sink=0.0, i=i):
                    p, q = K.Vector(across(i, u)), K.Vector(across(i + 1, u))
                    v = p.lerp(q, t)
                    return (v.x, v.y + inn[i].y * sink, v.z + inn[i].x * sink)
                for a in range(len(us) - 1):
                    for c in range(3):
                        if c == 1 and 0 < a < len(us) - 2:
                            if glass:
                                add(b, glass, [at(us[a], ts[1], 0.015), at(us[a + 1], ts[1], 0.015), at(us[a + 1], ts[2], 0.015), at(us[a], ts[2], 0.015)], [(3, 2, 1, 0)], m=m)
                        else:
                            skin.face(shade, [at(us[a], ts[c + 1]), at(us[a + 1], ts[c + 1]), at(us[a + 1], ts[c]), at(us[a], ts[c])])
                # The rubber round the glass.
                ring = [at(fu, ft), at(-fu, ft), at(-fu, 1 - ft), at(fu, 1 - ft), at(fu, ft)]
                pipe(b, ring, 0.012, trim, 4, m=m, cap=False, detail=True)
                self.screen = getattr(self, "screen", []) + [(at, fu, ft)]
                continue
            for j in range(cols):
                u0, u1 = 1 - 2 * j / cols, 1 - 2 * (j + 1) / cols
                skin.face(shade, [across(i + 1, u0), across(i + 1, u1), across(i, u1), across(i, u0)])
        # The side: the silhouette drawn in by the rounded edge, the sill, and
        # the arches cut up into it.
        outline = [(p.x, p.y) for p in inner]
        end, start = outline[-1], outline[0]
        foot = [(end[0], sill), ]
        for s, rad in sorted(arches):
            n_a = 5 if coarse(b) else 12
            drop = max(-0.95, min(0.95, (sill - axle) / rad))
            a0 = math.asin(drop)
            for j in range(n_a + 1):
                a = PI - a0 - (PI - 2 * a0) * j / n_a
                foot.append((s + math.cos(a) * rad, axle + math.sin(a) * rad))
        foot.append((start[0], sill))
        outline = [p for p in outline if p[1] > sill + 1e-4] + foot
        outline = [p for i, p in enumerate(outline) if math.dist(p, outline[i - 1]) > 1e-4]
        g = grid * (2.2 if coarse(b) else 1.0)
        for part, look in (((outline, paint),) if not lower else ((clip(outline, split, True), paint), (clip(outline, split, False), lower))):
            holes = [w for w in windows if (min(p[1] for p in w) >= split or look == lower or not lower)]
            holes = [w for w in holes if not lower or (min(p[1] for p in w) >= split) == (look == paint)]
            flat, tris = K.fill(part, holes, g)
            for t in tris:
                p = [flat[q] for q in t]
                ccw = (p[1][0] - p[0][0]) * (p[2][1] - p[0][1]) - (p[1][1] - p[0][1]) * (p[2][0] - p[0][0]) > 0
                for s in (1, -1):
                    f = [(s * wide(ss, y), y, ss) for ss, y in p]
                    skin.face(look, f if ccw != (s > 0) else f[::-1])
        for w in windows:
            for s in (1, -1):
                ring = [(s * wide(ss, y), y, ss) for ss, y in w]
                deep = [(x - s * 0.022, y, z) for x, y, z in ring]
                n_w = len(ring)
                q = [(i, (i + 1) % n_w, n_w + (i + 1) % n_w, n_w + i) for i in range(n_w)]
                add(b, trim, ring + deep, q + [tuple(reversed(f)) for f in q], m=m)
                if glass:
                    order = tuple(range(n_w))
                    add(b, glass, deep, [order if self.turn(w) == (s < 0) else order[::-1]], m=m)
        if wells:
            for s, rad in arches:
                for side in (1, -1):
                    x1 = side * (wide(s, axle + rad) - 0.32)
                    n_a = 5 if coarse(b) else 10
                    arc = [(axle + math.sin(PI * j / n_a) * rad, s + math.cos(PI * j / n_a) * rad) for j in range(n_a + 1)]
                    v = [(side * (wide(z, y) - 0.006), y, z) for y, z in arc] + [(x1, y, z) for y, z in arc]
                    f = [(j, j + 1, n_a + 2 + j, n_a + 1 + j) for j in range(n_a)]
                    add(b, "v_dark", v, f + [tuple(reversed(q)) for q in f], m=m)
                    if not coarse(b):
                        # The arch's rolled lip.
                        lip = [(side * (wide(z, y) + 0.004), y, z) for y, z in arc if y > sill - 0.01]
                        pipe(b, lip, 0.011, paint if not lower else lower, 4, m=m, cap=False)
        skin.emit(b, m, tone)

    @staticmethod
    def turn(poly):
        """Whether a side-view polygon runs anticlockwise."""
        return sum(a[0] * c[1] - c[0] * a[1] for a, c in zip(poly, poly[1:] + poly[:1])) > 0

    # --- Things that follow the surface ---
    def front_at(self, y, rear=False):
        """How far forward (or back) the silhouette is at a height."""
        best = None
        for (s0, y0, _a), (s1, y1, _b) in zip(self.line, self.line[1:]):
            if min(y0, y1) - 1e-6 <= y <= max(y0, y1) + 1e-6 and abs(y1 - y0) > 1e-6:
                s = s0 + (s1 - s0) * (y - y0) / (y1 - y0)
                if best is None or (s < best if rear else s > best):
                    best = s
        return best + self.crown * (0.8 if not rear else -0.8)

    def strip(self, pts, width=0.007, look="v_trim", sides=(1, -1), out=0.002):
        """A thin line along the side: a shut line, a chrome strip."""
        if coarse(self.b):
            return
        if width > 0.05:
            # A wide band follows the flank's curve in rows.
            rows = math.ceil(width / 0.045)
            for k in range(rows):
                dy = width * ((k + 0.5) / rows - 0.5)
                self.strip([(s, y + dy) for s, y in pts], width / rows + 0.0005, look, sides, out)
            return
        for s in sides:
            for (s0, y0), (s1, y1) in zip(pts, pts[1:]):
                n = max(1, round(math.hypot(s1 - s0, y1 - y0) / 0.35))
                q = math.hypot(s1 - s0, y1 - y0) or 1.0
                nx, ny = -(y1 - y0) / q * width / 2, (s1 - s0) / q * width / 2
                v, f = [], []
                for i in range(n + 1):
                    ss, y = K.lerp(s0, s1, i / n), K.lerp(y0, y1, i / n)
                    for k in (-1, 1):
                        v.append((s * (self.wide(ss + nx * k, y + ny * k) + out), y + ny * k, ss + nx * k))
                for i in range(n):
                    a = (2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2)
                    f.append(a if s < 0 else a[::-1])
                add(self.b, look, v, f + [tuple(reversed(q_)) for q_ in f], m=self.m, detail=True)

    def spots(self, r, n, look="stain_rust", s0=-2.0, s1=2.0, y0=0.3, y1=0.9, size=0.05):
        """Rust and knocks along the lower side."""
        if coarse(self.b):
            return
        for _ in range(n):
            s = r.choice((1, -1))
            ss, y = r.uniform(s0, s1), y0 + (y1 - y0) * r.random() ** 2.2
            q = size * r.uniform(0.3, 1.4)
            k = 7
            pts = [(ss + math.cos(TAU * i / k) * q * r.uniform(0.5, 1.3), y + math.sin(TAU * i / k) * q * r.uniform(0.4, 1.0)) for i in range(k)]
            v = [(s * (self.wide(a, c) + 0.0022), c, a) for a, c in pts]
            add(self.b, look, v, [tuple(range(k)) if s < 0 else tuple(reversed(range(k)))], color=("tone", [K._tone(vary(r, 0.25))] * k), m=self.m, detail=True)

    def side_box(self, s0, s1, y0, y1, proud, look, bevel=0.004, sides=(1, -1), sink=0.02, detail=True):
        for s in sides:
            w = self.wide((s0 + s1) / 2, (y0 + y1) / 2)
            box(self.b, s * (w - sink), s * (w + proud), y0, y1, s0, s1, look, bevel, m=self.m, detail=detail)


def road_wheel(b, m, rad=0.31, width=0.18, rim="v_rim", flat=0.0, tyre=True, r=None, hub="v_chrome", dish=0.03):
    """A tyre on a pressed steel wheel, its outer face toward +x of `m`."""
    q = rad * 0.62
    w = width / 2
    mm = m @ move(roll=-PI / 2)
    if tyre:
        p = [(q, -w * 0.80), (rad * 0.90, -w), (rad * 0.985, -w * 0.72), (rad, -w * 0.4), (rad, w * 0.4), (rad * 0.985, w * 0.72), (rad * 0.90, w), (q, w * 0.80)]
        lathe(b, p, "v_tyre", 22, m=mm, cap=False)
    side = 1
    face = w * 0.62
    prof = [(q * 1.0, side * w * 0.80), (q * 0.97, side * w * 0.86), (q * 0.88, side * w * 0.72), (q * 0.80, side * (face - dish)), (q * 0.50, side * (face - dish * 0.2)), (q * 0.42, side * face), (0.0001, side * face)]
    lathe(b, prof, rim, 18, m=mm, cap=False)
    lathe(b, [(q, -w * 0.8), (0.0001, -w * 0.5)], "v_dark", 10, m=mm, cap=False)
    if hub and not coarse(b):
        lathe(b, [(q * 0.40, face), (q * 0.36, face + 0.018), (q * 0.18, face + 0.03), (0.0001, face + 0.032)], hub, 14, m=mm, cap=False)
        for k in range(8):
            a = TAU * k / 8
            h = mm @ move(math.cos(a) * q * 0.68, face - dish * 0.45, math.sin(a) * q * 0.68)
            lathe(b, [(q * 0.085, 0.004), (0.0001, 0.004)], "v_dark", 6, m=h, cap=False, detail=True)


def seat(b, m, w=0.5, look="v_seat", back=0.62):
    box(b, -w / 2, w / 2, 0.0, 0.16, -0.26, 0.24, look, 0.04, m=m)
    box(b, -w / 2, w / 2, 0.10, back, -0.09, 0.05, look, 0.04, m=m @ move(0, 0, -0.24, pitch=-0.2))


def steering(b, m, rad=0.19):
    ring = [(math.cos(TAU * k / 14) * rad, math.sin(TAU * k / 14) * rad, 0) for k in range(15)]
    pipe(b, ring, 0.012, "v_trim", 5, m=m, cap=False)
    for a in (0.2, PI - 0.2, -PI / 2):
        pipe(b, [(0, 0, -0.03), (math.cos(a) * rad, math.sin(a) * rad, 0)], 0.009, "v_trim", 4, m=m, cap=False)
    pipe(b, [(0, 0, -0.03), (0, 0, -0.4)], 0.02, "v_trim", 5, m=m)


def lamp(b, m, rad=0.085, look="v_lamp", bezel="v_chrome"):
    """A round lamp facing +z of `m`."""
    mm = m @ move(pitch=PI / 2)
    lathe(b, [(rad * 1.18, -0.02), (rad * 1.2, 0.012), (rad * 1.02, 0.024), (rad * 1.0, 0.008)], bezel, 16, m=mm, cap=False)
    lathe(b, [(rad, 0.008), (rad * 0.7, 0.03), (0.0001, 0.04)], look, 14, m=mm, cap=False)


def luggage(b, m, r, n=8, w=1.6, d=3.0, rope=True):
    """Suitcases, bundles and a rolled mattress roped down on a roof."""
    for k in range(n):
        z = -d / 2 + d * (k + 0.5) / n + r.uniform(-0.06, 0.06)
        x = r.uniform(-0.28, 0.28) * w
        kind = r.random()
        mm = m @ move(x, 0, z, yaw=r.uniform(-0.2, 0.2) + (PI / 2 if r.random() < 0.4 else 0))
        if kind < 0.62:
            suitcase(b, mm, r, flat=True)
        elif kind < 0.85:
            q = r.uniform(0.2, 0.28)
            lathe(b, [(0.02, 0), (q, 0.06), (q * 1.05, q * 0.8), (q * 0.6, q * 1.35), (0.06, q * 1.5), (0.09, q * 1.75), (0.0001, q * 1.7)], r.choice(("cushion_teal", "cushion_red", "bed_linen", "sack")), 11, m=mm, wobble=0.10, r=r)
        else:
            lathe(b, [(0.17, -0.55), (0.18, 0), (0.17, 0.55)], "bed_linen", 11, m=mm @ move(0, 0.18, 0, roll=PI / 2), wobble=0.07, r=r)


def suitcase(b, m, r, flat=False, size=None, look=None):
    """A case standing on its edge, or `flat`."""
    w, h, t = size or (r.uniform(0.5, 0.72), r.uniform(0.36, 0.48), r.uniform(0.15, 0.21))
    look = look or r.choice(("leather", "leather_dark", "card", "book_green", "ledger", "leather", "book_red"))
    mm = m @ (move(0, t / 2, -h / 2, pitch=PI / 2) if flat else move())
    if flat:
        mm = m @ move(0, t / 2, h / 2, pitch=-PI / 2)
    box(b, -w / 2, w / 2, 0.0, h, -t / 2, t / 2, look, 0.022, m=mm, tone=vary(r, 0.14))
    if coarse(b):
        return
    box(b, -w / 2 - 0.002, w / 2 + 0.002, -0.002, h + 0.002, -0.006, 0.006, "brass_old", 0.02, m=mm, detail=True)
    for s in (-1, 1):
        for y in (0, h):
            for z in (-1, 1):
                box(b, s * (w / 2 - 0.05), s * (w / 2 + 0.003), y - 0.003 if y == 0 else y - 0.05, y + 0.05 if y == 0 else y + 0.003, z * t / 2 - 0.02 * z, z * (t / 2 + 0.003), "leather_dark", 0.006, m=mm, detail=True)
        box(b, s * w * 0.28 - 0.016, s * w * 0.28 + 0.016, h - 0.03, h + 0.004, t / 2 - 0.03, t / 2 + 0.006, "brass_old", m=mm, detail=True)
    pipe(b, [(-0.07, h, 0), (-0.055, h + 0.035, 0), (0.055, h + 0.035, 0), (0.07, h, 0)], 0.009, "leather_dark", 5, m=mm, detail=True)


# --- The saloon --------------------------------------------------------------------------
def _saloon_width(s, y):
    w = 0.835
    w -= 0.10 * K.smoothstep(1.55, 2.3, s) + 0.085 * K.smoothstep(1.5, 2.3, -s)
    if y > 0.90:
        w -= (y - 0.90) * 0.42
    else:
        # A shoulder line, then the flank turning under.
        w += 0.012 * K.smoothstep(0.70, 0.735, y) - 0.05 * ((0.70 - min(y, 0.70)) / 0.42) ** 2
    for a in (1.36, -1.30):
        w += 0.022 * math.exp(-((s - a) / 0.42) ** 2 - ((y - 0.52) / 0.24) ** 2)
    return w


@saf(dust=0.75, dirt=0.95, reach=0.45, ao=0.8)
def saloon(b, state="taxi", color=None, wheels=True, bonnet=False, length=4.25, seed=0):
    """A boxy old four-door saloon, `length` x 1.7 x 1.45 m (4.7 is roomy, 4.0
    a runabout). `state`: taxi (saffron
    with white doors' band, a roof sign), parked, dusty (flat tyre, a window
    gone), burnt (rust and ash, no glass or tyres, the bonnet up), or barricade
    (burnt, with tyres, crates, bags and a bed frame heaped on it to 2.3 m).
    `bonnet` stands its bonnet open over the engine."""
    r = rng("saloon", seed)
    burnt = state in ("burnt", "barricade")
    open_up = state == "burnt" or bonnet
    paint = "burnt" if burnt else color or ("vp_taxi" if state == "taxi" else r.choice(("vp_white", "vp_turq", "vp_cream", "vp_blue", "vp_grey", "vp_red", "vp_green")))
    seat_look = "char" if burnt else r.choice(("v_seat", "v_seat_grey"))
    lean = 0.0 if state != "dusty" else -0.018
    m = move(0, -0.05 if not burnt else -0.13, 0, roll=lean, pitch=0.012 if burnt else 0.0)
    sil = [(2.17, 0.33, 0, "v_trim"), (2.22, 0.50, 0.03, "paint"), (2.21, 0.735, 0.05, "paint"), (0.98, 0.915, 0.05, "glass"), (0.36, 1.375, 0.10, "roof"), (-0.92, 1.385, 0.12, "glass"),
           (-1.42, 0.965, 0.05, "paint"), (-2.14, 0.895, 0.06, "paint"), (-2.21, 0.60, 0.04, "paint"), (-2.17, 0.33, 0, None)]
    if open_up:
        # The bonnet stands open: leave its panel out.
        sil[2] = (2.21, 0.735, 0.05, None)
    windows = [[(0.74, 0.955), (0.28, 1.315), (-0.27, 1.325), (-0.27, 0.955)], [(-0.36, 0.955), (-0.36, 1.325), (-0.86, 1.320), (-1.06, 1.16), (-1.06, 0.955)]]
    windows = [w[::-1] for w in windows]
    body = Body(b, sil, [(1.36, 0.375), (-1.30, 0.375)], windows, _saloon_width, sill=0.27, axle=0.33, edge=0.045, paint=paint, m=m, grid=0.10 if burnt else 0.24, glass=None if burnt else "v_glass", tone=_char_tone if burnt else None)
    for pts in ([(0.86, 0.90), (0.84, 0.42), (0.78, 0.29)], [(-0.315, 1.36), (-0.315, 0.29)], [(-1.11, 1.20), (-1.11, 0.94), (-0.98, 0.72)], [(0.86, 0.905), (-1.11, 0.925)], [(0.84, 0.292), (-0.92, 0.292)]):
        body.strip(pts)
    # Chrome along the waist and round the windows.
    if not burnt:
        body.strip([(2.10, 0.735), (0.9, 0.735), (-2.05, 0.735)], 0.020, "v_chrome", out=0.006)
        body.strip([(0.78, 0.94), (0.30, 1.335), (-0.86, 1.345), (-1.09, 1.17), (-1.09, 0.94)], 0.014, "v_chrome", out=0.003)
    for s0 in (-0.20, -1.02):
        body.side_box(s0, s0 + 0.15, 0.80, 0.825, 0.032, "v_trim" if burnt else "v_chrome")
    box(b, -0.66, 0.66, 0.24, 0.32, -1.95, 1.95, "v_dark", m=m)
    # Bumpers on irons, plates, lamps, grille.
    for s, y in ((1, 0.44), (-1, 0.46)):
        z = body.front_at(y, rear=s < 0)
        w = 0.80
        pts = [(-w - 0.02, y, z - s * 0.24), (-w, y, z + s * 0.02), (-w * 0.55, y, z + s * 0.095), (0, y, z + s * 0.11), (w * 0.55, y, z + s * 0.095), (w, y, z + s * 0.02), (w + 0.02, y, z - s * 0.24)]
        look = "burnt" if burnt else "v_chrome"
        bent = [(x, yy - (0.05 if burnt and x > 0.5 else 0), zz) for x, yy, zz in pts]
        for dy in (-0.032, 0.0, 0.032):
            pipe(b, [(x, yy + dy, zz + s * (0.012 if dy == 0 else 0)) for x, yy, zz in bent], 0.024, look, 6, m=m)
        for x in (-0.42, 0.42):
            box(b, x - 0.03, x + 0.03, y - 0.075, y + 0.075, z + s * 0.09, z + s * 0.15, look if burnt else "v_trim", 0.012, m=m)
    zf = body.front_at(0.61)
    box(b, -0.70, 0.70, 0.525, 0.70, zf - 0.10, zf + 0.004, "v_dark", m=m)
    for k in range(6):
        y = 0.545 + k * 0.026
        box(b, -0.42, 0.42, y, y + 0.010, zf - 0.03, zf + 0.018, "burnt" if burnt else "v_chrome", m=m)
    for s in (-1, 1):
        for x in (0.52, 0.665):
            if burnt:
                lathe(b, [(0.07, 0.0), (0.05, -0.05), (0.0001, -0.06)], "v_dark", 12, m=m @ move(s * x, 0.612, zf + 0.01, pitch=PI / 2), cap=False)
            else:
                lamp(b, m @ move(s * x, 0.612, zf + 0.012), 0.066)
        box(b, s * 0.60 - 0.07, s * 0.60 + 0.07, 0.505, 0.532, zf - 0.02, zf + 0.016, "v_amber" if not burnt else "burnt", m=m)
        zr = body.front_at(0.70, rear=True)
        box(b, s * 0.50, s * 0.72, 0.625, 0.79, zr - 0.012, zr + 0.05, "v_tail" if not burnt else "v_dark", 0.012, m=m)
        box(b, s * 0.38, s * 0.49, 0.625, 0.79, zr - 0.010, zr + 0.05, "v_amber" if not burnt else "v_dark", 0.012, m=m)
    if not burnt:
        n = r.randrange(3)
        for z, s in ((body.front_at(0.44) + 0.142, 1), (body.front_at(0.60, rear=True) - 0.012, -1)):
            mm = m @ move(0, 0.44 if s > 0 else 0.62, z, yaw=0 if s > 0 else PI)
            K.decal(b, f"number_{n}", 0.46, mm, z=0.012, detail=False)
            box(b, -0.24, 0.24, -0.062, 0.062, -0.004, 0.009, "v_trim", m=mm)
    # Wipers, mirrors, aerial.
    if not burnt:
        for x in (-0.35, 0.28):
            pipe(b, [(x, 0.935, 0.98), (x + 0.42, 1.03, 0.86)], 0.006, "v_trim", 4, m=m, detail=True)
        for s in (-1, 1):
            w = _saloon_width(0.66, 0.97)
            pipe(b, [(s * w, 0.95, 0.66), (s * (w + 0.09), 1.0, 0.68)], 0.010, "v_chrome", 4, m=m)
            box(b, s * (w + 0.04), s * (w + 0.20), 0.96, 1.07, 0.665, 0.70, "v_chrome", 0.014, m=m)
        pipe(b, [(-0.66, 0.90, 1.30), (-0.70, 1.75, 1.18)], 0.0035, "v_chrome", 3, m=m, detail=True)
    # Inside.
    for x in (-0.36, 0.36):
        seat(b, m @ move(x, 0.36, 0.10), 0.50, seat_look)
    box(b, -0.66, 0.66, 0.36, 0.52, -1.02, -0.52, seat_look, 0.05, m=m)
    box(b, -0.66, 0.66, 0.44, 0.96, -0.06, 0.06, seat_look, 0.05, m=m @ move(0, 0, -1.03, pitch=-0.22))
    box(b, -0.70, 0.70, 0.70, 0.90, 0.62, 0.92, "char" if burnt else "v_trim", 0.04, m=m)
    steering(b, m @ move(0.36, 0.90, 0.50, pitch=-0.45), 0.185)
    if state == "taxi":
        mm = m @ move(0, 1.415, -0.15)
        box(b, -0.27, 0.27, 0.0, 0.14, -0.07, 0.07, "enamel", 0.02, m=mm, taper=0.1)
        for s in (0, 1):
            K.decal(b, "taxi", 0.46, mm @ move(0, 0.072, 0.0, yaw=PI * s), z=0.075, detail=False)
        body.strip([(0.83, 0.62), (-0.90, 0.62)], 0.16, "vp_white", out=0.0015)
        # A rack with a case or two.
        for z in (-0.72, 0.18):
            pipe(b, [(-0.56, 1.385, z), (-0.56, 1.45, z), (0.56, 1.45, z), (0.56, 1.385, z)], 0.012, "galv", 5, m=m)
        suitcase(b, m @ move(-0.05, 1.46, -0.72, yaw=0.08), r, flat=True)
    if open_up:
        # The bonnet up on its hinges, the engine under it, ash beneath.
        bm = m @ move(0, 0.92, 0.96, pitch=-0.95)
        v = [(x, 0.018 * (1 - (x / 0.74) ** 2), z) for z in (0.0, 0.6, 1.2) for x in (-0.74, -0.37, 0, 0.37, 0.74)]
        f = [(i * 5 + j, i * 5 + j + 1, i * 5 + j + 6, i * 5 + j + 5) for i in range(2) for j in range(4)]
        add(b, paint, v, [tuple(reversed(q)) for q in f], True, m=bm)
        dark = "char" if burnt else "v_dark"
        add(b, dark, [(x, y - 0.02, z) for x, y, z in v], f, True, m=bm)
        box(b, -0.25, 0.25, 0.40, 0.72, 1.05, 1.62, "char" if burnt else "st_iron", 0.03, m=m, r=r, warp=0.02)
        lathe(b, [(0.15, 0), (0.15, 0.08), (0.05, 0.10)], "burnt" if burnt else "st_blue", 12, m=m @ move(0, 0.72, 1.35))
        for x in (-0.40, 0.42):
            box(b, x - 0.09, x + 0.09, 0.42, 0.66, 1.1, 1.4, dark if x < 0 or burnt else "plastic_white", 0.01, m=m)
        if burnt:
            lathe(b, [(1.9, 0.004), (1.2, 0.012), (0.0001, 0.018)], "ash", 18, m=move(0.1, 0, 0) @ K.Matrix.Diagonal((0.75, 1, 1.45, 1)), cap=False, wobble=0.14, r=r)
        for _ in range(12 if burnt else 0):
            a = r.random() * TAU
            box(b, -0.05, 0.05, 0, 0.012, -0.07, 0.07, r.choice(("char", "burnt")), m=move(math.cos(a) * r.uniform(0.9, 1.5), 0.0, math.sin(a) * r.uniform(1.4, 2.6), yaw=a, pitch=0.1), detail=True)
    else:
        body.spots(r, 26 if state == "dusty" else 14, y0=0.28, y1=0.75)
    if wheels:
        for i, (s, x) in enumerate(((1.36, 1), (1.36, -1), (-1.30, 1), (-1.30, -1))):
            flat_ = state == "dusty" and i == 1
            y = 0.31 - (0.05 if flat_ else 0) if not burnt else 0.20
            mm = move(x * 0.70, y, s, yaw=0 if x > 0 else PI) @ move(roll=0.03 if burnt else 0)
            road_wheel(b, mm, 0.31 if not burnt else 0.205 / 0.62, 0.185, "burnt" if burnt else "v_rim", tyre=not burnt, hub=None if burnt else "v_chrome")
    squeeze(b, -0.88, 0.94, 4.70 - length)
    if state == "barricade":
        _heap_on(b, r)


def _heap_on(b, r):
    """What people pile on a wreck to block a road."""
    import saffron_souk as SK  # noqa: PLC0415
    tyre = lambda m: road_wheel(b, m, 0.31, 0.19, "v_dark", hub=None)  # noqa: E731
    for x, y, z, p in ((0.30, 0.98, 1.25, 0.1), (-0.32, 1.0, 1.35, -0.1), (0.05, 1.17, 1.3, 0.15), (0.35, 0.99, -1.5, 0.0), (0.2, 1.46, -0.35, 0.05), (0.26, 1.65, -0.3, 0.12)):
        tyre(move(x, y, z, yaw=r.random() * 3, pitch=p) @ move(roll=PI / 2))
    tyre(move(-0.95, 0.31, 1.1, yaw=0.25, roll=0.2))
    tyre(move(1.0, 0.29, -0.7, yaw=-0.2, roll=-0.28))
    for x, y, z, w, h, d, yaw in ((-0.45, 1.36, -0.45, 0.7, 0.42, 0.5, 0.3), (-0.5, 1.78, -0.42, 0.5, 0.34, 0.42, -0.2), (-0.35, 0.90, -1.55, 0.6, 0.42, 0.42, 0.15)):
        SK.crate_shape(b, move(x, y, z, yaw=yaw), r, w, d, h)
    for k in range(5):
        SK.lying_sack(b, move(-0.55 + 0.28 * k, 0.90 + 0.02 * (k % 2), 0.98 + r.uniform(-0.05, 0.05), yaw=PI / 2 + r.uniform(-0.2, 0.2)), r, 0.6, 0.12)
    # An iron bedstead on end, leaning on the far side.
    mm = move(0.15, 0.95, -0.95, yaw=0.12, pitch=-0.22)
    for x in (-0.48, 0.48):
        pipe(b, [(x, 0, 0), (x, 1.34, 0)], 0.018, "st_white", 6, m=mm)
    for y in (0.05, 0.45, 0.95, 1.32):
        pipe(b, [(-0.48, y, 0), (0.48, y, 0)], 0.015, "st_white", 5, m=mm)
    for k in range(7):
        x = -0.36 + 0.12 * k
        pipe(b, [(x, 0.45, 0), (x, 1.32, 0)], 0.007, "st_white", 4, m=mm, detail=True)
    for k in range(4):
        box(b, -0.9, 0.9, -0.012, 0.012, -0.06, 0.06, "tb_grey", 0.003, m=move(r.uniform(-0.2, 0.2), 1.0 + 0.16 * k, 0.25 + 0.1 * k, yaw=r.uniform(-0.5, 0.5), roll=r.uniform(-0.45, 0.45), pitch=0.6), r=r, wear=0.6, tone=vary(r, 0.14))


def _char_tone(x, y, z):
    """Fire: scorched black round the windows and the bonnet, orange rust and
    bare grey where the paint went first."""
    n = noise.noise((x * 1.6 + 4, y * 2.2, z * 1.3))
    n2 = noise.noise((x * 4.1, y * 4.7 + 9, z * 3.7))
    k = n + 0.45 * n2
    rust, ash = K.smoothstep(-0.22, 0.34, k), K.smoothstep(0.05, 0.6, -k)
    soot = 0.075 if y < 0.8 else 0.055
    return tuple(soot + (a - soot) * rust * 0.8 + (c - soot) * ash * 0.6 for a, c in zip((0.40, 0.235, 0.145), (0.50, 0.47, 0.43))) + (0.9,)


# --- The van ---------------------------------------------------------------------------------
def _van_width(s, y):
    w = 0.95 - 0.16 * K.smoothstep(1.7, 2.45, s) - 0.02 * K.smoothstep(2.1, 2.5, -s)
    if y > 1.12:
        w -= (y - 1.12) * 0.075
    return w - 0.035 * ((0.9 - min(y, 0.9)) / 0.6) ** 2


@saf(dust=0.7, dirt=0.95, reach=0.5, ao=0.8)
def van(b, color=None, sign="van_name", doors="closed", rack=True, length=4.05, seed=0):
    """A forward-control delivery van, `length` x 1.9 x 2.25 m, its panel sides
    lettered (`sign`: a picture name, or None), a roof rack on top. `doors`:
    closed, or open (the rear pair swung back on a load of crates)."""
    r = rng("van", seed)
    paint = color or r.choice(("vp_cream", "vp_turq", "vp_white", "vp_blue"))
    m = move(0, -0.02, 0)
    sil = [(2.34, 0.36, 0, "v_trim"), (2.40, 0.52, 0.04, "paint"), (2.42, 1.02, 0.08, "paint"), (2.33, 1.17, 0.05, "glass"), (1.80, 1.98, 0.14, "roof"), (1.40, 2.16, 0.18, "roof"), (-2.22, 2.20, 0.12, "paint"),
           (-2.42, 1.98, 0.10, "paint"), (-2.42, 0.36, 0, None)]
    if doors == "open":
        sil[-2] = (-2.42, 1.98, 0.10, None)
    windows = [[(1.98, 1.22), (1.66, 1.78), (1.12, 1.84), (1.12, 1.22)][::-1]]
    body = Body(b, sil, [(1.42, 0.40), (-1.38, 0.40)], windows, _van_width, sill=0.33, axle=0.34, edge=0.075, paint=paint, m=m, grid=0.22)
    for pts in ([(2.06, 1.18), (1.02, 1.18), (1.02, 0.42)], [(1.02, 1.18), (1.02, 1.92)], [(2.06, 1.18), (1.98, 0.92)]):
        body.strip(pts, 0.009)
    # Pressed ribs down the panels, a rub rail, a sliding door's track.
    for y in (0.62, 0.70):
        body.strip([(0.92, y), (-0.9, y), (-2.32, y)], 0.022, paint, out=0.008)
    body.strip([(2.30, 1.10), (0, 1.10), (-2.38, 1.10)], 0.03, "v_trim", out=0.010)
    body.strip([(0.0, 1.95), (0.0, 0.42)], 0.008, sides=(-1,))
    body.strip([(0.95, 1.95), (-1.0, 1.95)], 0.02, sides=(-1,), out=0.012)
    zf = body.front_at(0.8)
    for s in (-1, 1):
        lamp(b, m @ move(s * 0.60, 0.80, body.front_at(0.80) - 0.005), 0.105)
        box(b, s * 0.60 - 0.05, s * 0.60 + 0.05, 0.95, 1.0, zf - 0.03, zf + 0.025, "v_amber", 0.008, m=m)
        w = body.wide(1.95, 1.25)
        pipe(b, [(s * w, 1.2, 2.0), (s * (w + 0.16), 1.25, 2.05), (s * (w + 0.16), 1.55, 2.02), (s * (w - 0.02), 1.62, 1.86)], 0.010, "v_trim", 5, m=m)
        box(b, s * (w + 0.08), s * (w + 0.24), 1.28, 1.52, 2.02, 2.05, "v_trim", 0.012, m=m)
        zr = body.front_at(0.7, rear=True)
        box(b, s * 0.74, s * 0.86, 0.60, 0.86, zr - 0.02, zr + 0.03, "v_tail", 0.01, m=m)
        body.side_box(1.10, 1.24, 1.02, 1.05, 0.035, "v_chrome")
    box(b, -0.36, 0.36, 0.56, 0.76, zf - 0.03, zf + 0.012, "v_dark", m=m)
    for k in range(5):
        box(b, -0.36, 0.36, 0.57 + k * 0.04, 0.585 + k * 0.04, zf - 0.02, zf + 0.022, "v_trim", m=m)
    for s, y in ((1, 0.43), (-1, 0.44)):
        z = body.front_at(y, rear=s < 0)
        box(b, -0.90, 0.90, y - 0.07, y + 0.07, z + s * 0.02, z + s * 0.10, "st_white" if s > 0 else "v_trim", 0.02, m=m, r=r, wear=0.8)
        K.decal(b, f"number_{seed % 3}", 0.46, m @ move(0.0 if s > 0 else 0.45, y + (0.0 if s > 0 else 0.0), z + s * 0.104, yaw=0 if s > 0 else PI), z=0.004)
    box(b, -0.70, 0.70, 0.34, 0.42, -2.3, 2.2, "v_dark", m=m)
    # Cab.
    for x in (-0.45, 0.45):
        seat(b, m @ move(x, 0.80, 1.36), 0.5, "v_seat", 0.7)
    box(b, -0.84, 0.84, 0.95, 1.16, 1.86, 2.22, "v_trim", 0.04, m=m)
    steering(b, m @ move(0.45, 1.22, 1.80, pitch=-0.9), 0.21)
    box(b, -0.87, 0.87, 0.40, 2.05, 0.93, 0.97, "v_dark", m=m)
    for x in (-0.3, 0.28):
        pipe(b, [(x, 1.19, 2.345), (x + 0.38, 1.40, 2.21)], 0.007, "v_trim", 4, m=m, detail=True)
    if doors == "open":
        for s in (-1, 1):
            mm = m @ move(s * 0.93, 0, -2.42) @ move(yaw=s * 1.9)
            box(b, -s * 0.90 if s > 0 else 0.0, 0.0 if s > 0 else 0.90, 0.42, 2.0, -0.025, 0.025, paint, 0.02, m=mm, r=r, wear=0.5)
        box(b, -0.86, 0.86, 0.42, 0.47, -2.38, 0.92, "v_rubberbed", m=m)
        for s in (-1, 1):
            box(b, s * 0.86, s * 0.88, 0.45, 2.02, -2.38, 0.92, "v_dark", m=m)
        for x, y, z in ((-0.5, 0.47, -1.9), (0.1, 0.47, -1.85), (-0.45, 0.72, -1.9), (0.15, 0.47, -1.3), (-0.5, 0.47, -1.3)):
            box(b, x - 0.27, x + 0.27, y, y + 0.24, z - 0.2, z + 0.2, "tb_pale", 0.006, m=m, r=r, wear=0.4, tone=vary(r, 0.12))
    else:
        zr = body.front_at(1.5, rear=True)
        for x in (0.0,):
            box(b, x - 0.005, x + 0.005, 0.42, 1.98, zr - 0.004, zr + 0.01, "v_trim", m=m, detail=True)
        for s in (-1, 1):
            box(b, s * 0.12, s * 0.70, 1.30, 1.75, zr - 0.006, zr + 0.01, "v_glass" if False else "v_dark", 0.004, m=m)
            for y in (0.7, 1.2, 1.7):
                box(b, s * 0.82, s * 0.90, y, y + 0.08, zr - 0.02, zr + 0.01, "v_trim", 0.004, m=m, detail=True)
        pipe(b, [(0.06, 0.6, zr - 0.02), (0.06, 1.85, zr - 0.02)], 0.011, "v_trim", 5, m=m)
        box(b, 0.03, 0.16, 1.05, 1.09, zr - 0.05, zr - 0.01, "v_chrome", 0.005, m=m)
    body.spots(r, 26, s0=-2.3, s1=2.2, y0=0.34, y1=1.0, size=0.06)
    if rack:
        for s in (-1, 1):
            pipe(b, [(s * 0.72, 2.32, -2.0), (s * 0.72, 2.32, 1.1)], 0.014, "galv", 5, m=m)
            for z in (-1.95, -0.95, 0.05, 1.05):
                pipe(b, [(s * 0.80, 2.14, z), (s * 0.72, 2.32, z)], 0.010, "galv", 4, m=m)
        for z in (-1.95, -1.2, -0.45, 0.3, 1.05):
            pipe(b, [(-0.72, 2.32, z), (0.72, 2.32, z)], 0.010, "galv", 4, m=m)
        for k in range(3):
            box(b, -0.6 + k * 0.24, -0.4 + k * 0.24, 2.335, 2.365, -1.95, 0.9, "tb_grey", 0.004, m=m, r=r, wear=0.5, tone=vary(r, 0.12))
    for s, x in ((1.42, 1), (1.42, -1), (-1.38, 1), (-1.38, -1)):
        road_wheel(b, move(x * 0.80, 0.335, s, yaw=0 if x > 0 else PI), 0.335, 0.19, "st_white")
    squeeze(b, -0.95, 1.0, 4.95 - length)
    if sign and not coarse(b):
        end = (4.95 - length) / 2
        for s in (1, -1):
            w = body.wide(-0.7, 1.5)
            K.decal(b, sign, 1.95, m @ move(s * (w + 0.006), 1.50, (-2.42 + 1.02) / 2 + (0.0 if s > 0 else 0.05) + end * 0.1, yaw=s * PI / 2, pitch=0.0), z=0.006, detail=True)


# --- The coach -----------------------------------------------------------------------------------
def _coach_half(s, y):
    w = 1.22 - 0.24 * K.smoothstep(4.2, 5.2, s) ** 1.3 - 0.20 * K.smoothstep(4.3, 5.2, -s) ** 1.3
    if y > 1.45:
        w -= 0.10 * ((y - 1.45) / 1.4) ** 1.8
    return w - 0.04 * ((1.0 - min(y, 1.0)) / 0.6) ** 2


@saf(dust=0.7, dirt=0.95, reach=0.7, ao=0.8)
def coach(b, color="vp_turq", upper="vp_cream", stripe="vp_orange", door="open", load=True, names=("coach_name", "coach_latin"), length=10.2, seed=0):
    """An old country coach, `length` x 2.45 x 3.0 m (3.6 with its load),
    `upper` over `color`, `names` lettered low and high on its sides, rounded at the corners; its door stands open on the -x
    side by the front; seats down both sides within, bags roped on the roof."""
    r = rng("coach", seed)
    e = 10.2 - length  # how far the back comes forward
    back = -4.2 + e
    m = move(0, 0, -e / 2)

    def _coach_width(s, y):
        return _coach_half(s if s > 0 else min(0.0, s - e), y)
    sil = [(4.98, 0.48, 0, "v_trim"), (5.06, 0.70, 0.05, "lower"), (5.08, 1.36, 0.10, "paint"), (5.02, 1.50, 0.05, "glass"), (4.66, 2.44, 0.12, "paint"), (4.42, 2.72, 0.20, "roof"), (3.7, 2.90, 0.5, "roof"),
           (-4.2 + e, 2.92, 0.5, "roof"), (-4.86 + e, 2.62, 0.35, "glass"), (-5.04 + e, 1.66, 0.12, "paint"), (-5.08 + e, 1.36, 0.05, "lower"), (-5.02 + e, 0.48, 0, None)]
    y0, y1 = 1.50, 2.36
    windows = []
    z = 3.42
    while z - 1.08 > -4.75 + e:
        windows.append([(z, y0), (z - 0.06, y1), (z - 1.02, y1), (z - 1.08, y0)][::-1])
        z -= 1.18
    windows.append([(4.42, y0), (4.24, y1), (3.66, y1), (3.60, y0)][::-1])
    body = Body(b, sil, [(3.10, 0.56), (-2.70 + e, 0.56)], windows, _coach_width, sill=0.42, axle=0.50, edge=0.10, paint=upper, lower=color, split=1.36, m=m, grid=0.35, crown=0.05)
    body.strip([(4.9, 1.36), (3, 1.36), (0, 1.36), (-3 + e, 1.36), (-4.95 + e, 1.36)], 0.035, "v_chrome", out=0.012)
    body.strip([(4.85, 1.20), (3, 1.20), (0, 1.20), (-3 + e, 1.20), (-4.9 + e, 1.20)], 0.13, stripe, out=0.003)
    for zz in (1.7, 0.4, -0.9, -2.0):
        # Luggage lockers under the floor.
        if zz - 1.05 > -2.70 + e + 0.55:
            body.strip([(zz, 1.10), (zz, 0.46), (zz - 1.05, 0.46), (zz - 1.05, 1.10), (zz, 1.10)], 0.010)
            body.side_box(zz - 0.60, zz - 0.46, 0.96, 0.99, 0.02, "v_chrome")
    if not coarse(b):
        w = body.wide(0, 0.8)
        for s in (1, -1):
            if names[0]:
                K.decal(b, names[0], 2.6 if e < 1 else 2.0, m @ move(s * (w + 0.012), 0.80, 0.55 + e * 0.3, yaw=s * PI / 2), z=0.006)
            if names[1]:
                K.decal(b, names[1], 2.4 if e < 1 else 2.0, m @ move(s * (body.wide(0, 2.6) + 0.02), 2.58, 0.2 + e / 2, yaw=s * PI / 2, pitch=0.0), z=0.012)
    zf = body.front_at(0.9)
    for s in (-1, 1):
        lamp(b, m @ move(s * 0.78, 0.98, body.front_at(0.98) - 0.03), 0.12)
        lamp(b, m @ move(s * 0.50, 0.92, body.front_at(0.92) - 0.0), 0.08, "v_amber")
        zr = body.front_at(1.0, rear=True)
        for k, look in enumerate(("v_tail", "v_amber", "v_tail")):
            lamp(b, m @ move(s * 0.86, 0.80 + k * 0.17, zr + 0.02, yaw=PI), 0.06, look)
        pipe(b, [(s * 1.02, 2.35, 4.68), (s * 1.28, 2.42, 4.98), (s * 1.28, 2.15, 5.0)], 0.014, "v_trim", 5, m=m)
        box(b, s * 1.18, s * 1.38, 1.82, 2.18, 4.98, 5.02, "v_trim", 0.02, m=m)
    # Grille, bumper, destination box.
    for k in range(7):
        box(b, -0.40, 0.40, 0.72 + k * 0.05, 0.742 + k * 0.05, zf - 0.02, zf + 0.030, "v_chrome", 0.005, m=m)
    for s in (1, -1):
        z = body.front_at(0.55, rear=s < 0)
        pts = [(-1.08, 0.52, z - s * 0.5), (-1.0, 0.52, z - s * 0.04), (-0.6, 0.52, z + s * 0.09), (0, 0.52, z + s * 0.12), (0.6, 0.52, z + s * 0.09), (1.0, 0.52, z - s * 0.04), (1.08, 0.52, z - s * 0.5)]
        for dy in (-0.05, 0.0, 0.05):
            pipe(b, [(x, y + dy, zz) for x, y, zz in pts], 0.036, "v_chrome", 6, m=m)
        K.decal(b, f"number_{seed % 3}", 0.52, m @ move(0, 0.64, z + s * 0.12, yaw=0 if s > 0 else PI), z=0.01)
    box(b, -0.62, 0.62, 2.52, 2.76, 4.36, 4.64, upper, 0.04, m=m)
    K.decal(b, "plate_road1", 1.0, m @ move(0, 2.64, 4.645), z=0.004, h=0.19, detail=False)
    # The centre post of the split screen, wipers.
    a, c = K.Vector((0, 1.52, 5.05)), K.Vector((0, 2.42, 4.71))
    pipe(b, [a, c], 0.028, upper, 5, m=m)
    for x in (-0.5, 0.45):
        pipe(b, [(x, 1.53, 5.075), (x + 0.32, 1.86, 4.93)], 0.008, "v_trim", 4, m=m, detail=True)
    # Floor, seats, poles, driver.
    box(b, -1.10, 1.10, 0.42, 0.98, -4.75 + e, 4.55, "v_dark", m=m)
    k = 0
    z = 2.9
    while z > back:
        for s in (-1, 1):
            if s < 0 and z > 2.8:
                continue
            seat(b, m @ move(s * 0.68, 1.02, z), 0.86, "v_seat" if k % 5 else "cushion_red", 0.86)
        z -= 0.80
        k += 1
    seat(b, m @ move(0.62, 1.05, 3.75), 0.5, "v_seat", 0.8)
    steering(b, m @ move(0.62, 1.52, 4.22, pitch=-1.0), 0.25)
    box(b, -1.0, 1.0, 1.0, 1.42, 4.45, 4.85, "v_trim", 0.05, m=m)
    for z in (-3.6 + e, -1.2 + e / 2, 1.2):
        pipe(b, [(0.3, 1.0, z), (0.3, 2.78, z)], 0.014, "v_chrome", 5, m=m)
    # The door: a dark way in, its leaf folded back, a step.
    w = body.wide(4.0, 1.4)
    if door:
        zz0, zz1 = 3.70, 4.40
        box(b, -w - 0.012, -w + 0.05, 0.50, 2.36, zz0, zz1, "v_dark", m=m)
        for q in (zz0, zz1):
            box(b, -w - 0.022, -w + 0.02, 0.48, 2.40, q - 0.03, q + 0.03, color, 0.006, m=m)
        box(b, -w - 0.02, -w + 0.3, 0.46, 0.52, zz0, zz1, "v_rim", 0.01, m=m)
        box(b, -w - 0.018, -w + 0.02, 0.86, 0.90, zz0, zz1, "v_rim", 0.006, m=m)
        if door == "open":
            mm = m @ move(-w - 0.03, 0, zz1, yaw=-0.25)
            box(b, -0.70, 0.0, 0.52, 1.36, -0.02, 0.02, color, 0.01, m=mm, r=r, wear=0.6)
            for p in ((-0.70, -0.64), (-0.06, 0.0)):
                box(b, *p, 1.36, 2.34, -0.02, 0.02, color, 0.006, m=mm)
            box(b, -0.70, 0.0, 2.28, 2.36, -0.02, 0.02, color, 0.006, m=mm)
            add(b, "v_glass", [(-0.64, 1.36, 0), (-0.06, 1.36, 0), (-0.06, 2.28, 0), (-0.64, 2.28, 0)], [(0, 1, 2, 3)], m=mm)
        else:
            box(b, -w - 0.03, -w - 0.01, 0.54, 1.40, zz0 + 0.04, zz1 - 0.04, color, 0.006, m=m)
    # Roof rack, ladder, and what it carries.
    for s in (-1, 1):
        for y in (3.0, 3.14):
            pipe(b, [(s * 0.88, y, -3.9 + e), (s * 0.88, y, 1.9)], 0.014, "galv", 5, m=m)
        for k in range(8):
            z = -3.9 + e + (5.8 - e) * k / 7
            pipe(b, [(s * 0.90, 2.84, z), (s * 0.88, 3.14, z)], 0.011, "galv", 4, m=m)
    for z in (-3.9 + e, 1.9):
        for y in (3.0, 3.14):
            pipe(b, [(-0.88, y, z), (0.88, y, z)], 0.014, "galv", 5, m=m)
    for k in range(6):
        box(b, -0.86, 0.86, 2.975, 3.0, -3.8 + e + k * (1.1 - e / 6), -3.6 + e + k * (1.1 - e / 6), "tb_grey", m=m, tone=vary(r, 0.12))
    for s in (-1, 1):
        pipe(b, [(0.5 + s * 0.17, 0.7, -5.13 + e), (0.5 + s * 0.17, 2.4, -5.05 + e), (0.5 + s * 0.17, 3.05, -4.55 + e), (0.5 + s * 0.17, 3.05, -3.95 + e)], 0.013, "galv", 5, m=m)
    for k in range(6):
        y = 0.85 + k * 0.3
        pipe(b, [(0.33, y, -5.12 + e), (0.67, y, -5.12 + e)], 0.011, "galv", 4, m=m)
    if load:
        luggage(b, m @ move(0, 3.0, -2.0 + e * 0.8), r, 9 if e < 1 else 4, 1.6, 3.4 - e)
        luggage(b, m @ move(0, 3.0, 0.8), r, 4, 1.6, 1.7)
        for z in (-3.0 + e, -2.1 + e, 0.0, 0.6, 1.2):
            pipe(b, [(-0.88, 3.05, z), (-0.5, 3.36 + r.uniform(-0.04, 0.06), z), (0.5, 3.36 + r.uniform(-0.04, 0.06), z + 0.1), (0.88, 3.05, z + 0.1)], 0.008, "rope", 4, m=m, detail=True)
    body.spots(r, 60, s0=-4.8 + e, s1=4.8, y0=0.44, y1=1.1, size=0.07)
    for s, x in ((3.10, 1), (3.10, -1), (-2.70 + e, 1), (-2.70 + e, -1)):
        road_wheel(b, m @ move(x * 1.04, 0.48, s, yaw=0 if x > 0 else PI), 0.48, 0.26, "vp_cream", hub="v_rim", dish=0.05 if s > 0 else -0.05)


@saf(dust=0.5, dirt=0.6, reach=0.6, ao=0.8)
def bus_wreck(b, seed=0):
    """The back 4 m of a burnt-out coach, 2.5 wide, 2.5 high, down on its rims:
    open and torn at +z, no glass, seat frames and ash inside."""
    r = rng("wreck", seed)
    m = move(0, -0.28, 3.1, roll=0.02)
    sil = [(-1.05, 0.48, 0, None), (-1.05, 2.86, 0, "roof"), (-2.6, 2.88, 0.2, "roof"), (-4.2, 2.84, 0.5, "roof"), (-4.86, 2.60, 0.35, "glass"), (-5.04, 1.66, 0.12, "paint"), (-5.08, 1.36, 0.05, "paint"), (-5.02, 0.48, 0, None)]
    windows = [[(z, 1.50), (z - 0.06, 2.36), (z - 0.92, 2.36), (z - 0.98, 1.50)][::-1] for z in (-1.22, -2.40, -3.58)]
    body = Body(b, sil, [(-2.70, 0.56)], windows, _coach_half, sill=0.42, axle=0.50, edge=0.10, paint="burnt", m=m, grid=0.14, crown=0.05, glass=None, tone=_char_tone)
    box(b, -1.08, 1.08, 0.62, 0.98, -4.75, -1.1, "char", m=m)
    # The torn edge: ribs and curling skin.
    for s in (-1, 1):
        for k in range(7):
            y = 0.5 + 0.33 * k
            w = _coach_half(-1.05, y)
            d = r.uniform(0.10, 0.42)
            v = [(s * w, y, -1.06), (s * w, y + 0.33, -1.06), (s * (w + r.uniform(-0.12, 0.16)), y + 0.2 + r.uniform(-0.12, 0.12), -1.06 + d)]
            add(b, "burnt", v, [(0, 1, 2), (2, 1, 0)], m=m, color=("tone", [K._tone(_char_tone(*p)) for p in v]))
        for z in (-1.2, -2.35, -3.55, -4.6):
            box(b, s * 1.02, s * 1.12, 0.9, 2.74, z - 0.03, z + 0.03, "char", m=m)
    for k in range(8):
        x = -1.0 + 0.25 * k
        d = r.uniform(0.05, 0.5)
        v = [(x, 2.86, -1.06), (x + 0.25, 2.86, -1.06), (x + 0.12 + r.uniform(-0.1, 0.1), 2.86 - r.uniform(0.0, 0.3), -1.06 + d)]
        add(b, "burnt", v, [(0, 1, 2), (2, 1, 0)], m=m)
    for z in (-1.5, -2.6, -3.7, -4.5):
        pipe(b, [(-1.06, 2.6, z), (-0.8, 2.80, z), (0.8, 2.80, z), (1.06, 2.6, z)], 0.025, "char", 5, m=m)
    for z in (-1.7, -2.5, -3.3, -4.1):
        for s in (-1, 1):
            mm = m @ move(s * 0.66 + r.uniform(-0.05, 0.05), 0.98, z, yaw=r.uniform(-0.15, 0.15), pitch=r.uniform(-0.15, 0.1))
            for x in (-0.40, 0.40):
                pipe(b, [(x, 0, 0.2), (x, 0.40, 0.2), (x, 0.42, -0.2), (x * 0.96, 1.0, -0.36), (0, 1.03, -0.37)], 0.016, "burnt", 5, m=mm)
                pipe(b, [(x, 0, -0.2), (x, 0.42, -0.2)], 0.014, "burnt", 4, m=mm)
            for q in range(4):
                pipe(b, [(-0.40 + 0.2 * q + 0.1, 0.42, 0.2), (-0.40 + 0.2 * q + 0.1, 0.42, -0.2)], 0.008, "burnt", 3, m=mm, detail=True)
    lathe(b, [(1.0, 0.003), (0.6, 0.03), (0.0001, 0.07)], "ash", 16, m=m @ move(0, 0.98, -2.6) @ K.Matrix.Diagonal((1, 1, 1.6, 1)), wobble=0.15, r=r, cap=False)
    lathe(b, [(1.7, 0.004), (1.0, 0.012), (0.0001, 0.02)], "ash", 18, m=move(0.1, 0, 0.3) @ K.Matrix.Diagonal((1, 1, 1.35, 1)), cap=False, wobble=0.14, r=r)
    for s in (-1, 1):
        road_wheel(b, m @ move(s * 1.02, 0.56, -2.70, yaw=0 if s > 0 else PI), 0.29 / 0.62, 0.26, "burnt", tyre=False, hub=None)
    for _ in range(16):
        a = r.random() * TAU
        box(b, -r.uniform(0.04, 0.16), 0.08, 0, 0.012, -0.05, 0.07, r.choice(("char", "burnt")), m=move(math.cos(a) * r.uniform(1.2, 1.7), 0.0, 0.6 + math.sin(a) * r.uniform(1.6, 2.4), yaw=a, pitch=r.uniform(-0.1, 0.1)), detail=True)
    body.spots(r, 0)


# --- The lorry ------------------------------------------------------------------------------------
def _cab_width(s, y):
    w = 0.92 - 0.13 * K.smoothstep(1.9, 2.55, s)
    if y > 1.30:
        w -= (y - 1.30) * 0.16
    return w - 0.03 * ((1.0 - min(y, 1.0)) / 0.6) ** 2


def _lorry(b, color, load, sides, seed, length=5.2, top=None):
    """The lorry about the origin; `flatbed` tells the rest."""
    r = rng("lorry", seed)
    m = move()
    sil = [(2.44, 0.50, 0, "v_trim"), (2.50, 0.66, 0.04, "paint"), (2.50, 1.18, 0.07, "paint"), (2.42, 1.30, 0.04, "glass"), (2.02, 1.98, 0.12, "roof"), (1.0, 2.02, 0.12, "paint"), (0.92, 1.90, 0.06, "paint"), (0.92, 0.50, 0, None)]
    windows = [[(2.14, 1.34), (1.90, 1.86), (1.26, 1.88), (1.26, 1.34)][::-1]]
    body = Body(b, sil, [(1.86, 0.45)], windows, _cab_width, sill=0.46, axle=0.40, edge=0.06, paint=color, m=m, grid=0.2)
    for pts in ([(2.20, 1.30), (1.16, 1.30), (1.16, 0.62)], [(1.16, 1.30), (1.16, 1.93)]):
        body.strip(pts, 0.009)
    body.side_box(1.22, 1.36, 1.12, 1.15, 0.035, "v_chrome")
    zf = body.front_at(0.9)
    for s in (-1, 1):
        lamp(b, m @ move(s * 0.62, 0.88, zf), 0.105)
        box(b, s * 0.62 - 0.06, s * 0.62 + 0.06, 1.02, 1.07, zf - 0.03, zf + 0.02, "v_amber", 0.008, m=m)
        w = _cab_width(2.1, 1.4)
        pipe(b, [(s * w, 1.32, 2.14), (s * (w + 0.18), 1.38, 2.20), (s * (w + 0.18), 1.74, 2.16), (s * (w - 0.05), 1.80, 1.98)], 0.011, "v_trim", 5, m=m)
        box(b, s * (w + 0.10), s * (w + 0.26), 1.42, 1.70, 2.17, 2.20, "v_trim", 0.012, m=m)
        # Steps, tank, battery box.
        box(b, s * 0.62, s * 0.90, 0.42, 0.46, 1.10, 1.36, "v_rim", 0.006, m=m)
    for k in range(6):
        box(b, -0.44, 0.44, 0.74 + k * 0.05, 0.765 + k * 0.05, zf - 0.02, zf + 0.022, "v_trim" if k % 2 else color, 0.005, m=m)
    box(b, -0.94, 0.94, 0.48, 0.64, zf + 0.0, zf + 0.10, "st_white", 0.02, m=m, r=r, wear=0.9)
    K.decal(b, f"number_{seed % 3}", 0.46, m @ move(0, 0.56, zf + 0.102), z=0.004)
    for x in (-0.44, 0.44):
        seat(b, m @ move(x, 0.98, 1.30), 0.5, "v_seat", 0.7)
    box(b, -0.80, 0.80, 1.05, 1.28, 1.98, 2.34, "v_trim", 0.04, m=m)
    steering(b, m @ move(0.44, 1.34, 1.88, pitch=-0.9), 0.21)
    box(b, -0.84, 0.84, 0.50, 0.98, 0.95, 2.3, "v_dark", m=m)
    # Chassis, axles, prop shaft, exhaust.
    for s in (-1, 1):
        box(b, s * 0.36 - 0.04, s * 0.36 + 0.04, 0.52, 0.68, -2.55, 2.3, "v_trim", 0.008, m=m)
        for z in (-2.2, -1.0):
            pipe(b, [(s * 0.36, 0.50, z), (s * 0.36, 0.42, (z - 1.6) / 2), (s * 0.36, 0.50, -1.6 + (-1.6 - z))], 0.022, "nail_iron", 4, m=m)
    for z in (-2.3, -1.2, 0.2):
        box(b, -0.36, 0.36, 0.54, 0.64, z - 0.05, z + 0.05, "v_trim", m=m)
    pipe(b, [(0, 0.46, 1.6), (0, 0.42, -1.6)], 0.045, "nail_iron", 7, m=m)
    ball(b, (0, 0.40, -1.6), 0.17, "nail_iron", m=m, rings=5, sides=9)
    for z in (1.86, -1.6):
        pipe(b, [(-0.78, 0.40, z), (0.78, 0.40, z)], 0.05, "nail_iron", 6, m=m)
    pipe(b, [(-0.2, 0.44, 1.5), (-0.2, 0.40, 0.2), (-0.24, 0.42, -0.8), (-0.62, 0.44, -1.0), (-0.95, 0.44, -1.0)], 0.03, "stain_rust", 6, m=m)
    lathe(b, [(0.20, -0.34), (0.20, 0.34)], "st_grey", 12, m=m @ move(0.66, 0.50, 0.30, pitch=PI / 2))
    # The bed.
    yb = 0.86
    for z in (-2.4, -1.6, -0.8, 0.0, 0.6):
        box(b, -0.98, 0.98, yb - 0.16, yb - 0.04, z - 0.04, z + 0.04, "tb_dark", 0.006, m=m, r=r, wear=0.4)
    n = 9
    for k in range(n):
        x = -1.0 + 2.0 * k / n
        box(b, x + 0.003, x + 2.0 / n - 0.003, yb - 0.04, yb, -2.62, 0.80, "tb_bare", 0.004, m=m, r=r, wear=0.7, tone=vary(r, 0.14))
    if sides:
        for s in (-1, 1):
            for k in range(2):
                box(b, s * 0.985, s * 1.015, yb + 0.02 + k * 0.17, yb + 0.17 + k * 0.17, -2.60, 0.78, color if k else "tb_blue", 0.006, m=m, r=r, wear=0.9)
            for z in (-2.5, -1.4, -0.35, 0.7):
                box(b, s * 1.015, s * 1.04, yb - 0.1, yb + 0.38, z - 0.03, z + 0.03, "st_iron", 0.004, m=m)
        for k in range(3):
            box(b, -0.98, 0.98, yb + 0.02 + k * 0.26, yb + 0.22 + k * 0.26, 0.80, 0.83, "tb_blue", 0.006, m=m, r=r, wear=0.8)
        # The tailboard hangs down on its chains.
        tm = m @ move(0, yb - 0.02, -2.64, pitch=0.06)
        for k in range(2):
            box(b, -0.98, 0.98, -0.17 - k * 0.17, -0.02 - k * 0.17, -0.03, 0.0, color if k else "tb_blue", 0.006, m=tm, r=r, wear=0.9)
    for s in (-1, 1):
        box(b, s * 0.70, s * 0.90, 0.60, 0.72, -2.66, -2.62, "v_tail", 0.01, m=m)
        box(b, s * 0.62, s * 0.98, 0.34, 0.74, -2.16, -2.14, "v_rubberbed", m=m)
    body.spots(r, 26, s0=1.0, s1=2.3, y0=0.50, y1=1.2, size=0.06)
    for s, x in ((1.86, 1), (1.86, -1), (-1.60, 1), (-1.60, -1)):
        road_wheel(b, m @ move(x * 0.80, 0.40, s, yaw=0 if x > 0 else PI), 0.40, 0.23, "vp_red" if seed % 2 else "st_white", hub="v_rim", dish=0.05 if s > 0 else -0.05)
    more = length - 5.2
    squeeze(b, -1.1, 0.7, -more)
    m = move(0, 0, -more / 2)
    if top == "tilt":
        _tilt(b, r, yb, 0.80 + more / 2, -2.62 - more / 2)
    elif top == "tank":
        _tank(b, r, yb, 0.70 + more / 2, -2.55 - more / 2, color)
    if load == "crates":
        for i in range(3):
            for k in range(2):
                for q in range(r.choice((1, 2))):
                    z = -2.2 + i * 0.75
                    box(b, -0.85 + k * 0.80, -0.10 + k * 0.80, yb + q * 0.5, yb + 0.48 + q * 0.5, z - 0.32, z + 0.32, "tb_pale", 0.008, m=m, r=r, wear=0.5, tone=vary(r, 0.14))
    elif load == "sacks":
        import saffron_souk as SK  # noqa: PLC0415
        for i in range(14):
            SK.lying_sack(b, m @ move(-0.65 + (i % 4) * 0.43, yb + (i // 8) * 0.24, -2.2 + (i % 8) // 4 * 0.75 + r.uniform(-0.06, 0.06), yaw=PI / 2 + r.uniform(-0.15, 0.15)), r, 0.74, 0.165)


@saf(dust=0.75, dirt=0.95, reach=0.5, ao=0.8)
def flatbed(b, color="vp_blue", load="crates", sides=True, seed=0):
    """A small flatbed lorry, 5.2 x 2.1 x 2.05 m: cab, chassis, a plank bed
    with drop sides. `load`: crates, sacks, or None."""
    _lorry(b, color, load, sides, seed)


def _tilt(b, r, yb, z1, z0, w=1.02, h=1.52, looks="cl_sand"):
    """A canvas tilt over hoops from z0 to z1, laced to the bed's sides, the
    back flap half rolled up."""
    n = max(4, round((z1 - z0) / 0.33))
    prof = [(-1.0, 0.14), (-1.01, 0.45), (-1.0, 0.76), (-0.90, 0.92), (-0.62, 0.985), (0.0, 1.0), (0.62, 0.985), (0.90, 0.92), (1.0, 0.76), (1.01, 0.45), (1.0, 0.14)]
    grid, sway = [], []
    for i in range(n * 2 + 1):
        t = i / (n * 2)
        z = K.lerp(z0, z1, t)
        slack = math.sin(PI * (t * n / 2 % 1.0)) if n else 0
        row, sw = [], []
        for j, (px, py) in enumerate(prof):
            dip = slack * (0.045 if 2 < j < 8 else 0.03) + noise.noise((z * 2.1, j * 0.7, 3.0)) * 0.018
            row.append((px * w - (dip if px > 0.7 else -dip if px < -0.7 else 0), yb + py * h - (dip if abs(px) < 0.95 else 0) + (0.03 * math.sin(i * 1.9) if j in (0, 10) else 0), z))
            sw.append(0.25 if j in (0, 10) else 0.08)
        grid.append(row)
        sway.append(sw)
    K.cloth(b, grid, looks, sway=sway)
    for i in range(0, n * 2 + 1, 4):
        z = K.lerp(z0 + 0.03, z1 - 0.03, i / (n * 2))
        pipe(b, [(px * (w - 0.03), yb + py * (h - 0.025) if j not in (0, 10) else yb, z) for j, (px, py) in enumerate(prof)], 0.016, "st_iron", 5)
    # Front wall, back flap rolled to half height.
    front = [[(px * w * 0.985 * u, yb + (0.1 + (py - 0.1) * v) * h, z1 - 0.02) for v in (1.0, 0.5, 0.0)] for px, py in ((-1.0, 0.86), (-0.6, 0.98), (0, 0.99), (0.6, 0.98), (1.0, 0.86)) for u in (1.0,)]
    K.cloth(b, front, looks)
    back = [[(px * w * 0.985, yb + (py - v * 0.30) * h, z0 + 0.01 + 0.03 * math.sin(px * 5 + v)) for v in (0.0, 0.5, 1.0)] for px, py in ((-1.0, 0.80), (-0.8, 0.94), (-0.4, 0.98), (0, 0.99), (0.4, 0.98), (0.8, 0.94), (1.0, 0.80))]
    K.cloth(b, back, looks)
    pipe(b, [(-w * 0.98, yb + 0.55 * h, z0 - 0.02), (0, yb + 0.665 * h, z0 - 0.05), (w * 0.98, yb + 0.55 * h, z0 - 0.02)], 0.06, "cl_sand" if False else "sack", 7)
    for x in (-0.5, 0.5):
        pipe(b, [(x, yb + 0.95 * h, z0 - 0.01), (x, yb + 0.55 * h, z0 - 0.10), (x, yb + 0.5 * h, z0)], 0.008, "rope", 4, detail=True)
    for s in (-1, 1):
        k = 0
        z = z0 + 0.1
        while z < z1:
            pipe(b, [(s * w, yb + 0.16 * h, z), (s * (w + 0.03), yb + 0.02, z + 0.08)], 0.006, "rope", 3, detail=True)
            z += 0.33
            k += 1


def _tank(b, r, yb, z1, z0, color):
    """An oval tank in three bays, its catwalk, lids, ladder and hose tube."""
    cy, rx, ry = yb + 0.80, 0.98, 0.72
    d = K.Matrix.Diagonal((rx, ry, 1, 1))
    mm = move(0, cy, 0) @ d @ move(pitch=PI / 2)
    prof = [(0.0001, z0), (0.55, z0 + 0.02), (0.88, z0 + 0.08), (0.985, z0 + 0.16), (1.0, z0 + 0.24), (1.0, z1 - 0.24), (0.985, z1 - 0.16), (0.88, z1 - 0.08), (0.55, z1 - 0.02), (0.0001, z1)]
    lathe(b, prof, "vp_white", 26, m=mm, cap=False)
    for k in range(4):
        z = K.lerp(z0 + 0.26, z1 - 0.26, k / 3)
        lathe(b, [(1.0, z - 0.035), (1.018, z - 0.03), (1.018, z + 0.03), (1.0, z + 0.035)], color, 26, m=mm, cap=False)
    # A band of colour along the waist.
    for s in (-1, 1):
        v = []
        for a in (-0.22, 0.0, 0.22):
            v += [(s * math.cos(a) * rx * 1.006, cy + math.sin(a) * ry * 1.006, z) for z in (z0 + 0.30, z1 - 0.30)]
        f = [(0, 1, 3, 2), (2, 3, 5, 4)]
        add(b, color, v, [q if s > 0 else q[::-1] for q in f] if False else f + [q[::-1] for q in f], True)
        box(b, s * 0.42, s * 0.52, yb - 0.02, yb + 0.18, z0 + 0.1, z1 - 0.1, "v_trim", 0.01)
        lathe(b, [(0.09, z0 + 0.3), (0.09, z1 - 0.2)], "galv", 10, m=move(s * 0.93, yb + 0.10, 0) @ move(pitch=PI / 2))
        box(b, s * 0.80, s * 1.0, yb - 0.06, yb - 0.02, z0 + 0.05, z1 - 0.05, "v_trim", 0.006)
        K.decal(b, "plate_danger", 0.42, move(s * (rx + 0.012), cy + 0.02, z0 + 0.62, yaw=s * PI / 2), z=0.004)
    K.decal(b, "plate_danger", 0.5, move(0, cy + 0.05, z0 - 0.02, yaw=PI), z=0.006)
    box(b, -0.2, 0.2, cy + ry - 0.01, cy + ry + 0.035, z0 + 0.3, z1 - 0.3, "galv", 0.006)
    for k in range(3):
        z = K.lerp(z0 + 0.6, z1 - 0.6, k / 2)
        lathe(b, [(0.21, 0), (0.21, 0.09), (0.235, 0.09), (0.235, 0.12), (0.05, 0.14), (0.0001, 0.14)], "galv", 14, m=move(0, cy + ry + 0.02, z))
        pipe(b, [(-0.18, cy + ry + 0.15, z), (0.18, cy + ry + 0.15, z)], 0.012, "v_trim", 4, detail=True)
    for x in (-0.17, 0.17):
        pipe(b, [(x + 0.55, yb - 0.15, z0 - 0.10), (x + 0.55, cy + ry * 0.8, z0 - 0.05), (x + 0.4, cy + ry + 0.1, z0 + 0.35)], 0.014, "galv", 5)
    for k in range(5):
        y = yb + 0.02 + k * 0.28
        pipe(b, [(0.38, y, z0 - 0.09), (0.72, y, z0 - 0.09)], 0.011, "galv", 4)
    pipe(b, [(-0.5, yb + 0.1, z0 + 0.1), (-0.5, yb + 0.02, z0 - 0.12), (-0.5, yb - 0.2, z0 - 0.14)], 0.05, "st_iron", 8)
    ring = [(-0.5 + math.cos(TAU * k / 10) * 0.1, yb + 0.05 + math.sin(TAU * k / 10) * 0.1, z0 - 0.2) for k in range(11)]
    pipe(b, ring, 0.012, "vp_red", 5, cap=False, detail=True)


@saf(dust=0.75, dirt=0.95, reach=0.5, ao=0.8)
def lorry(b, color="vp_green", top="tilt", seed=0):
    """The flatbed's big sister, 6.5 x 2.4 x 2.8 m: `top` "tilt" (a sand canvas
    over hoops, the back flap rolled) or "tank" (an oval fuel tank)."""
    sub(b, _lorry, move(scale=1.13), color=color, load=None, sides=top == "tilt", seed=seed, length=5.75, top=top)

@saf(dust=0.55, dirt=0.7, reach=0.5, ao=0.8)
def overturned_truck(b, color="vp_green", length=4.4, seed=0):
    """The same lorry thrown on its side across a road: `length` long (z), 2.1
    high, 2.1 wide, its load of sacks burst out over the ground on +x."""
    r = rng("crash", seed)
    m = move(0.98, 1.05, 0, roll=PI / 2 + 0.05)
    sub(b, _lorry, m, color=color, load=None, sides=True, seed=seed, length=length)
    import saffron_souk as SK  # noqa: PLC0415
    for k in range(9):
        z = r.uniform(-length / 2 + 0.2, 0.6)
        x = -1.15 - abs(r.gauss(0, 0.45))
        SK.lying_sack(b, move(x, 0, z, yaw=r.random() * 6), r, 0.70, 0.16)
    lathe(b, [(0.9, 0.003), (0.5, 0.03), (0.0001, 0.06)], "sp_salt", 14, m=move(-1.6, 0, -0.7), wobble=0.2, r=r, cap=False)
    lathe(b, [(0.8, 0.003), (0.0001, 0.006)], "v_dark", 14, m=move(0.3, 0, 1.7), wobble=0.22, r=r, cap=False)


# --- Small things ------------------------------------------------------------------------------------
@saf(dust=0.6, dirt=0.8, reach=0.25)
def scooter(b, color=None, box_on=True, seed=0):
    """A step-through motor scooter on its stand, 1.75 m long: leg shield,
    humped tail over the engine, a delivery box behind the seat."""
    r = rng("scooter", seed)
    paint = color or r.choice(("vp_turq", "vp_cream", "vp_red", "vp_blue"))
    m = move(0, 0, 0, roll=0.07)
    for z in (0.62, -0.58):
        road_wheel(b, m @ move(0.0, 0.225, z), 0.225, 0.09, "v_rim", hub="v_rim")
    # Leg shield: a bowed sheet from the headset to the footboard.
    rows = [(0.90, 0.40, 0.13), (0.78, 0.45, 0.19), (0.60, 0.47, 0.21), (0.42, 0.46, 0.20), (0.30, 0.40, 0.18), (0.27, 0.26, 0.17), (0.27, -0.04, 0.17)]
    v, f = [], []
    for y, z, w in rows:
        for k in range(5):
            u = k / 2 - 1
            v.append((u * w, y, z - 0.10 * u * u * (1 if y > 0.35 else 0)))
    for i in range(len(rows) - 1):
        for k in range(4):
            f.append((i * 5 + k, i * 5 + k + 1, i * 5 + k + 6, i * 5 + k + 5))
    add(b, paint, v, [q[::-1] for q in f], True, m=m)
    add(b, paint, [(x, y - 0.004, z - 0.012) for x, y, z in v], f, True, m=m)
    box(b, -0.14, 0.14, 0.27, 0.285, -0.04, 0.26, "v_rubberbed", 0.004, m=m)
    # The tail: a loft of ovals narrowing to the rear.
    st = [(-0.06, 0.40, 0.13, 0.13), (-0.22, 0.44, 0.20, 0.20), (-0.45, 0.46, 0.225, 0.22), (-0.68, 0.48, 0.19, 0.18), (-0.86, 0.50, 0.09, 0.09)]
    n = 12
    v, f = [], []
    for z, y, w, h in st:
        for k in range(n):
            a = TAU * k / n
            v.append((math.cos(a) * w, y + math.sin(a) * h, z))
    for i in range(len(st) - 1):
        for k in range(n):
            q = (k + 1) % n
            f.append((i * n + k, i * n + q, (i + 1) * n + q, (i + 1) * n + k))
    f += [tuple(reversed(range(n))), tuple(range((len(st) - 1) * n, len(st) * n))]
    add(b, paint, v, [q[::-1] for q in f], [True] * (len(f) - 2) + [False] * 2, m=m)
    for s in (-1, 1):
        for k in range(4):
            box(b, s * 0.215, s * 0.23, 0.40 + k * 0.03, 0.412 + k * 0.03, -0.56, -0.38, "v_trim", m=m, detail=True)
    box(b, -0.13, 0.13, 0.66, 0.74, -0.52, 0.0, "leather_dark", 0.035, m=m)
    # Forks, mudguard, headset, bars, lamp.
    pipe(b, [(0, 0.92, 0.42), (0, 0.50, 0.56), (0.055, 0.40, 0.60), (0.055, 0.225, 0.62)], 0.022, "v_rim", 6, m=m)
    g = [(x, 0.225 + math.sin(a) * 0.262, 0.62 + math.cos(a) * 0.262) for a in [0.25 + 0.36 * i for i in range(8)] for x in (-0.065, 0, 0.065)]
    g = [(x, y + (0.02 if x == 0 else 0), z) for x, y, z in g]
    f = [(i * 3 + k, i * 3 + k + 1, i * 3 + k + 4, i * 3 + k + 3) for i in range(7) for k in range(2)]
    add(b, paint, g, f + [q[::-1] for q in f], True, m=m)
    ball(b, (0, 0.95, 0.42), 0.085, paint, m=m, rings=6, sides=10)
    lamp(b, m @ move(0, 0.96, 0.49), 0.062)
    pipe(b, [(-0.32, 0.98, 0.30), (-0.12, 0.99, 0.39), (0.12, 0.99, 0.39), (0.32, 0.98, 0.30)], 0.013, "v_chrome", 5, m=m)
    for s in (-1, 1):
        pipe(b, [(s * 0.21, 0.985, 0.35), (s * 0.33, 0.98, 0.295)], 0.018, "v_trim", 6, m=m)
        pipe(b, [(s * 0.16, 0.99, 0.37), (s * 0.24, 1.14, 0.36)], 0.006, "v_chrome", 4, m=m, detail=True)
        lathe(b, [(0.045, 0), (0.05, 0.008), (0.0001, 0.012)], "v_chrome", 10, m=m @ move(s * 0.24, 1.16, 0.36, pitch=-PI / 2), detail=True)
        pipe(b, [(s * 0.12, 0.27, 0.02), (s * 0.17, 0.0, 0.10)], 0.012, "nail_iron", 5, m=m)
    lamp(b, m @ move(0, 0.56, -0.86, yaw=PI), 0.045, "v_tail")
    pipe(b, [(0.12, 0.26, -0.3), (0.15, 0.24, -0.6), (0.15, 0.26, -0.85)], 0.028, "v_rim", 7, m=m)
    if box_on:
        box(b, -0.21, 0.21, 0.72, 1.06, -0.98, -0.60, "plastic_red" if seed % 2 else "enamel", 0.02, m=m)
        box(b, -0.22, 0.22, 1.02, 1.07, -0.99, -0.59, "plastic_white" if seed % 2 else "plastic_blue", 0.012, m=m)


@saf(dust=0.5, dirt=0.75, reach=0.4)
def donkey_cart(b, load="hay", seed=0):
    """A two-wheeled farm cart, 3.2 m with its shafts (toward +z), tipped down
    on them; `load`: hay, sacks, pots, or None."""
    import saffron_souk as SK  # noqa: PLC0415
    r = rng("dcart", seed)
    m = move(0, 0.62, -0.5, pitch=0.17)
    for k in range(7):
        x = -0.56 + 1.12 * k / 7
        box(b, x + 0.003, x + 0.157, 0.0, 0.035, -0.85, 0.85, "tb_grey", 0.005, m=m, r=r, wear=0.6, tone=vary(r, 0.14), warp=0.004)
    for s in (-1, 1):
        box(b, s * 0.44 - 0.035, s * 0.44 + 0.035, -0.08, 0.0, -0.9, 2.3, "tb_bare", 0.012, m=m, r=r, wear=0.6)
        for k in range(2):
            box(b, s * 0.565, s * 0.595, 0.06 + k * 0.2, 0.20 + k * 0.2, -0.85, 0.85, "tb_turquoise" if k else "tb_red", 0.006, m=m, r=r, wear=0.9)
        for z in (-0.78, 0.0, 0.78):
            box(b, s * 0.54, s * 0.566, 0.0, 0.46, z - 0.03, z + 0.03, "tb_bare", 0.005, m=m)
        SK.wheel(b, move(s * 0.74, 0.55, -0.5, yaw=PI / 2), 0.55, r)
    for z in (-0.86, 0.86):
        box(b, -0.56, 0.56, 0.05, 0.40, z - 0.015, z + 0.015, "tb_red", 0.006, m=m, r=r, wear=0.9)
    pipe(b, [(-0.74, 0.55, -0.5), (0.74, 0.55, -0.5)], 0.03, "st_iron", 6)
    if load == "hay":
        for k in range(3):
            for i in range(2):
                box(b, -0.52 + i * 0.52, -0.02 + i * 0.52, 0.04 + (k // 2) * 0.33, 0.36 + (k // 2) * 0.33, -0.8 + (k % 2) * 0.82, -0.02 + (k % 2) * 0.82, "wicker", 0.03, m=m, r=r, warp=0.03, tone=(0.80, 0.64, 0.36, 0.6))
    elif load == "sacks":
        for k in range(6):
            SK.lying_sack(b, m @ move(-0.3 + (k % 2) * 0.55, 0.035 + (k // 4) * 0.23, -0.5 + (k % 4) // 2 * 0.8, yaw=PI / 2 + r.uniform(-0.2, 0.2)), r)
    elif load == "pots":
        for k in range(5):
            SK.pot(b, r.choice(("jar", "amphora")), m @ move(-0.3 + (k % 2) * 0.55, 0.04, -0.6 + (k // 2) * 0.55), r, "clay", 1.0)
