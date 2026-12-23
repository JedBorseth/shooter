"""How a machine is drawn: pressed panels, turned wheels, lamps, glass in rubber.

`Machine` works in the vehicle's own frame (x across, +x its left; y up; z
forward). Every vertex carries the paint and the dirt that has gathered there,
so nothing on it is one flat colour. Colours are linear albedo.
"""

from __future__ import annotations

import math

from .plan import PARTS, PI, tube
from .plan import text as _text
from .van import _noise, _Van

MUD, RUST, SOOT = (0.105, 0.082, 0.056), (0.085, 0.030, 0.012), (0.012, 0.012, 0.012)
BLACK, IRON, RUBBER = (0.013, 0.014, 0.016), (0.045, 0.047, 0.050), (0.020, 0.020, 0.021)
ZINC, LENS, AMBER, RED = (0.30, 0.31, 0.32), (0.55, 0.57, 0.56), (0.50, 0.13, 0.008), (0.26, 0.008, 0.008)


def blend(a, b, w):
    return tuple(p * (1 - w) + q * w for p, q in zip(a, b))


def normal_of(pts):
    """Newell's normal: right for bent and concave faces too."""
    n = [0.0, 0.0, 0.0]
    for p, q in zip(pts, pts[1:] + pts[:1]):
        for i in range(3):
            j, k = (i + 1) % 3, (i + 2) % 3
            n[i] += (p[j] - q[j]) * (p[k] + q[k])
    return n


def rounded(u0, u1, v0, v1, r, n=3):
    """A rectangle with rounded corners, as a profile."""
    out = []
    for cu, cv, t0 in ((u1 - r, v1 - r, 0), (u0 + r, v1 - r, 1), (u0 + r, v0 + r, 2), (u1 - r, v0 + r, 3)):
        out += [(cu + r * math.cos((t0 + i / n) * PI / 2), cv + r * math.sin((t0 + i / n) * PI / 2)) for i in range(n + 1)]
    return out


class Machine(_Van):
    def __init__(self, at, wheels=(), sill=0.4, mud=1.0, rust=1.0, seed=0, look="paint_black"):
        """`wheels`: (z, height) of each axle, which throw mud behind them."""
        self.at, self.look, self.axles, self.sill, self.mud, self.rusty, self.seed = at, look, wheels, sill, mud, rust, seed

    # --- Paint and dirt ---------------------------------------------------------------
    def soil(self, p):
        """(colour, weight, roughness scale) lying on the paint at p."""
        x, y, z = p
        k = self.seed
        mud = max(0.0, 1.0 - (y - self.sill) / 0.6) ** 1.5 * (0.45 + 0.5 * _noise(z * 3 + x, y * 4, k + 1))
        for zc, yc in self.axles:
            mud += 0.45 * max(0.0, 1.0 - math.hypot(z - zc + 0.3, (y - yc) * 1.2) / 0.85) * _noise(z * 7, y * 7 + x, k + 2)
        rust = max(0.0, _noise(z * 5.5 + x * 2, y * 5.5, k + 3) - 0.72) * 2.6 * max(0.1, 1.0 - (y - self.sill) / 0.9)
        run = max(0.0, _noise(z * 9 + x * 9, y * 0.6, k + 4) - 0.5) * 0.8
        return max(((MUD, min(0.8, mud * self.mud), 1.5), (RUST, min(0.8, rust * self.rusty), 1.6), (blend(MUD, SOOT, 0.6), run * 0.5 * self.mud, 1.3)), key=lambda q: q[1])

    def skin(self, verts, faces, colour, target, look="plate", rough=0.8, dirt=1.0, smooth=True, detail=False, post=None):
        """A mesh in its own paint, each face wound to look along `target` (a
        direction, or a function of the face's middle)."""
        out = []
        for f in faces:
            pts = [verts[k] for k in f]
            t = target([sum(p[i] for p in pts) / len(pts) for i in range(3)]) if callable(target) else target
            out.append(tuple(f) if sum(a * b for a, b in zip(normal_of(pts), t)) >= 0 else tuple(reversed(f)))
        gain, cols = 2.0 if look == "steel_painted" else 1.0, []
        for v in verts:
            c, q = colour(v) if callable(colour) else colour, rough
            if dirt:
                d, w, k = self.soil(v)
                c, q = blend(c, d, w * dirt), rough * (1 + (k - 1) * w * dirt)
            cols.append((*(e * gain for e in c[:3]), q))
        world = [self.at(v) for v in verts]
        PARTS.append({"kind": "painted", "look": look, "verts": [post(v) for v in world] if post else world, "faces": out, "colors": cols, "smooth": smooth,
                      **({"detail": True} if detail else {})})

    # --- Shapes -----------------------------------------------------------------------
    def panel(self, fn, us, vs, colour, target, holes=(), glass="glass_cab", rubber=0.014, lining=None, **kw):
        """A pressed panel: `fn(u, v)` over the grid lines `us` by `vs`. Each hole
        (u0, u1, v0, v1), on grid lines, is glazed in a rubber."""
        n = len(vs)
        verts = [fn(u, v) for u in us for v in vs]
        us, vs = list(us), list(vs)
        holes = [(us.index(a), us.index(b), vs.index(c), vs.index(d)) for a, b, c, d in holes]
        gone = lambda i, j: any(a <= i < b and c <= j < d for a, b, c, d in holes)  # noqa: E731
        quad = lambda i, j: (i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1)  # noqa: E731
        cells = [(i, j) for i in range(len(us) - 1) for j in range(n - 1)]
        faces = [quad(i, j) for i, j in cells if not gone(i, j)]
        self.skin(verts, faces, colour, target, **kw)
        aim = lambda p: target(p) if callable(target) else target  # noqa: E731

        def sunk(p, d):
            t = aim(p)
            m = math.hypot(*t) or 1.0
            return tuple(a - d * b / m for a, b in zip(p, t))
        if lining:
            self.skin([sunk(v, 0.03) for v in verts], faces, lining, lambda p: [-c for c in aim(p)], rough=1.6, dirt=0)
        for h in holes:
            iu, iv = list(range(h[0], h[1] + 1)), list(range(h[2], h[3] + 1))
            ring = [(i, iv[0]) for i in iu] + [(iu[-1], j) for j in iv[1:]] + [(i, iv[-1]) for i in reversed(iu[:-1])] + [(iu[0], j) for j in reversed(iv[1:-1])]
            pts = [verts[i * n + j] for i, j in ring]
            self.tube(pts + pts[:1], rubber, "rubber", 5)
            pane = [sunk(v, 0.006) for v in verts]
            own = [quad(i, j) for i, j in cells if i in iu[:-1] and j in iv[:-1]]
            used = sorted({k for f in own for k in f})
            at = {k: e for e, k in enumerate(used)}
            v2 = [pane[k] for k in used]
            f2 = []
            for f in own:
                q = [v2[at[k]] for k in f]
                t = aim([sum(p[i] for p in q) / 4 for i in range(3)])
                g = tuple(at[k] for k in f)
                f2.append(g if sum(a * b for a, b in zip(normal_of(q), t)) >= 0 else tuple(reversed(g)))
            PARTS.append({"kind": "shaded", "look": glass, "verts": [self.at(v) for v in v2], "faces": f2, "mix": [(0, 0, 0, 0.0, 1.0)] * len(v2), "smooth": True})

    def slab(self, profile, a0, a1, colour, axis="x", bevel=0.012, crease=35, **kw):
        """A profile run from a0 to a1 along `axis`, its two ends bevelled:
        (z, y) points along x, (x, y) along z, (x, z) along y."""
        area = sum(p[0] * q[1] - q[0] * p[1] for p, q in zip(profile, profile[1:] + profile[:1]))
        prof = list(profile) if area > 0 else list(reversed(profile))
        prof = [p for p, q in zip(prof, prof[1:] + prof[:1]) if math.dist(p, q) > 1e-5]
        n = len(prof)
        put = {"x": lambda a, p: (a, p[1], p[0]), "z": lambda a, p: (p[0], p[1], a), "y": lambda a, p: (p[0], a, p[1])}[axis]
        along = {"x": (1, 0, 0), "z": (0, 0, 1), "y": (0, 1, 0)}[axis]
        d = [((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)) for p, q in zip(prof, prof[1:] + prof[:1])]
        small, sharp = [], []
        for i, p in enumerate(prof):
            a, b = d[i - 1], d[i]
            m = (-(a[1] + b[1]), a[0] + b[0])
            k = max(0.35, 1 + a[0] * b[0] + a[1] * b[1])
            small.append((p[0] + bevel * m[0] / k, p[1] + bevel * m[1] / k))
            sharp.append(a[0] * b[0] + a[1] * b[1] < math.cos(math.radians(crease)))
        a0, a1 = sorted((a0, a1))
        starts = [i for i in range(n) if sharp[i]] or [0]
        for s, e in zip(starts, starts[1:] + [starts[0] + n]):
            run = [i % n for i in range(s, e + 1)]
            m = len(run)
            strips = [((a0 + bevel, prof), (a1 - bevel, prof))]
            if bevel:
                strips += [((a0, small), (a0 + bevel, prof)), ((a1 - bevel, prof), (a1, small))]
            for (b0, p0), (b1, p1) in strips:
                verts = [put(b0, p0[i]) for i in run] + [put(b1, p1[i]) for i in run]
                faces = [(i, i + 1, i + 1 + m, i + m) for i in range(m - 1)]
                outs = {}
                for i in range(m - 1):
                    t = d[run[i]]
                    outs[i] = put(0.0, (t[1], -t[0]))
                fs = []
                for i, f in enumerate(faces):
                    pts = [verts[k] for k in f]
                    fs.append(f if sum(a * b for a, b in zip(normal_of(pts), outs[i])) >= 0 else tuple(reversed(f)))
                self._raw(verts, fs, colour, **kw)
        for a, sg in ((a0, -1), (a1, 1)):
            ring = [put(a, p) for p in (small if bevel else prof)]
            self.skin(ring, [tuple(range(n))], colour, [sg * c for c in along], **{**kw, "smooth": False})

    def _raw(self, verts, faces, colour, **kw):
        """`skin` for faces already wound."""
        flat = {tuple(f): normal_of([verts[k] for k in f]) for f in faces}
        order = iter([flat[tuple(f)] for f in faces])
        self.skin(verts, faces, colour, lambda _: next(order), **kw)

    def brick(self, x0, x1, y0, y1, z0, z1, colour, bevel=0.012, **kw):
        """A box, the edges down its longest side broken if `bevel` is a centimetre or more."""
        (x0, x1), (y0, y1), (z0, z1) = sorted((x0, x1)), sorted((y0, y1)), sorted((z0, z1))
        span = (x1 - x0, y1 - y0, z1 - z0)
        b = min(bevel, min(span) * 0.35)
        if span[0] == max(span):
            u0, u1, v0, v1, a0, a1, axis = z0, z1, y0, y1, x0, x1, "x"
        elif span[2] == max(span):
            u0, u1, v0, v1, a0, a1, axis = x0, x1, y0, y1, z0, z1, "z"
        else:
            u0, u1, v0, v1, a0, a1, axis = x0, x1, z0, z1, y0, y1, "y"
        prof = [(u0 + b, v0), (u1 - b, v0), (u1, v0 + b), (u1, v1 - b), (u1 - b, v1), (u0 + b, v1), (u0, v1 - b), (u0, v0 + b)]
        if bevel < 0.01:
            prof = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
        self.slab(prof, a0, a1, colour, axis, bevel=0.0, **kw)

    def rod(self, points, r, colour=None, look=None, sides=8, detail=False):
        tube([self.at(p) for p in points], r, look or colour, sides=sides, detail=detail)

    def turn(self, c, axis, prof, colour, n=20, face=None, **kw):
        """`prof` (along, radius[, colour]) turned about `axis` through c. Faces
        look away from the axis, or along `face`."""
        verts, rings, shade = [], [], []
        for q in prof:
            a, r = q[:2]
            ring = []
            for k in range(n if callable(r) or r > 0 else 1):
                t = 2 * PI * (k + 0.5) / n
                rr = r(k) if callable(r) else r
                p, s = rr * math.cos(t), rr * math.sin(t)
                ring.append(len(verts))
                verts.append({"x": (c[0] + a, c[1] + s, c[2] + p), "y": (c[0] + p, c[1] + a, c[2] + s), "z": (c[0] + p, c[1] + s, c[2] + a)}[axis])
                shade.append(q[2] if len(q) > 2 else colour)
            rings.append(ring if len(ring) > 1 else ring * n)
        faces = []
        for p, q in zip(rings, rings[1:]):
            faces += [f for f in (tuple(dict.fromkeys((p[k], p[(k + 1) % n], q[(k + 1) % n], q[k]))) for k in range(n)) if len(f) > 2]
        i = "xyz".index(axis)
        if face is None:
            mid = c[i] + sum(q[0] for q in prof) / len(prof)
            target = lambda m: [m[j] - (mid if j == i else c[j]) for j in range(3)]  # noqa: E731
        else:
            target = face
        look_up = {tuple(v): s for v, s in zip(verts, shade)}
        self.skin(verts, faces, lambda v: look_up[tuple(v)], target, **kw)

    # --- Fittings -----------------------------------------------------------------------
    def wheel(self, x, z, r, w, rim, y=None, ratio=0.6, dish=-0.35, nuts=8, holes=0, n=20, sink=0.015, ground=0.0, grooves=2, lugs=0.0, hub=0.3, plain=False):
        """A tyre on a steel rim, its foot flattened on the ground. `dish`: how far
        in (-) or out (+) the disc sits, in half widths; `lugs`: the depth of a
        bar tread, cut as blocks; `plain`: one nobody comes near; `ground`: the height its foot stands at, None in the air."""
        s, h = (1 if x > 0 else -1), w / 2
        y = r - sink if y is None else y
        ri, deep = r * ratio, 0.018 if r > 0.4 else 0.012
        wall, worn = (0.019, 0.019, 0.020), (0.026, 0.025, 0.024)
        prof = [(-h, r * 0.8, wall), (-h * 0.93, r * 0.955, worn), (-h * 0.8, r * 0.992 - lugs, worn)]
        for g in ((-0.32, 0.32) if grooves == 2 else (0.0,) if grooves else ()):
            prof += [((g - 0.09) * h, r, worn), (g * h, r - deep, SOOT), ((g + 0.09) * h, r, worn)]
        prof += [(h * 0.8, r * 0.992 - lugs, worn), (h * 0.93, r * 0.955, worn), (h, r * 0.85, wall), (h * 0.98, r * 0.76, (0.030, 0.030, 0.030)), (h * 0.84, ri, wall)]
        prof = [(a * s, *q) for a, *q in prof]

        def foot(p):
            if ground is None or p[1] > ground + 0.12 * r:
                return p
            out = (0.12 * r + ground - max(ground, p[1])) / (0.12 * r)
            ax = self.at((x, y, z))
            c, sn = math.cos(self.at.yaw), -math.sin(self.at.yaw)
            u = (p[0] - ax[0]) * c + (p[2] - ax[2]) * sn
            k = u * 0.09 * out * (1 + max(0.0, sink - 0.02) * 12)
            return (p[0] + k * c, max(p[1], ground + 0.003), p[2] + k * sn)
        o = (x, y, z)
        if plain:
            self.turn(o, "x", [(q * h, r * e, worn) for q, e in ((-0.98, 0.7), (-0.9, 0.96), (-0.7, 1.0), (0.7, 1.0), (0.9, 0.96), (0.98, 0.7))], wall, 14, look="rubber", rough=1.6, dirt=0.4, post=foot)
            for q in (-1, 1):
                self.turn(o, "x", [(q * h * 0.97, r * 0.7, wall), (q * h * 0.5, ri * 0.9, rim), (q * h * 0.5, 0.0, rim)], wall, 14, (q, 0, 0), rough=1.3)
            return
        self.turn(o, "x", prof, wall, n, look="rubber", rough=1.6, dirt=0.4, post=foot)
        bars = round(2 * PI * r / (0.10 + 0.13 * r)) if lugs else 0
        for k in range(2 * bars):  # each half's bars run back from the middle, half a pitch apart
            q, t = (-1 if k % 2 else 1), PI * k / bars
            pts = []
            for a, lag in ((0.08, 0.0), (0.93, 0.5)):
                for e in (-0.27, 0.27):
                    for d in (-0.03, 0.0 if a < 0.5 else -0.018):
                        u = t + (lag + e) * 2 * PI / bars
                        pts.append(foot(self.at((x + q * a * h, y + (r + d) * math.sin(u), z + (r + d) * math.cos(u)))))
            PARTS.append({"kind": "hull", "look": "rubber", "points": pts, "detail": True})
        d = dish * h
        m = min(n, 16)
        disc = [(h * 0.88, ri * 1.0), (h * 0.80, ri * 0.93), (max(d, -h * 0.5), ri * 0.86, blend(rim, SOOT, 0.35)), (d + 0.012, ri * 0.74), (d + 0.012, 0.0)]
        self.turn(o, "x", [(q[0] * s, *q[1:]) for q in disc], rim, m, (s, 0, 0), dirt=0.8, rough=0.9)
        self.turn(o, "x", [(-s * h, r * 0.82, wall), (-s * h * 0.7, ri * 0.9, SOOT), (-s * h * 0.5, 0.0, SOOT)], wall, 10, (-s, 0, 0), dirt=0.4, rough=1.6, post=foot)  # its back
        cap = d + (0.10 if d < 0 else 0.055) * r / 0.45
        self.turn(o, "x", [((d + 0.01) * s, ri * hub * 1.1), (cap * s, ri * hub * 0.9), ((cap + 0.012) * s, 0.0)], blend(rim, MUD, 0.5), 12, (s, 0, 0), dirt=0.5, detail=r < 0.4)
        for k in range(nuts):
            t = 2 * PI * k / nuts
            p = (x + s * (d + 0.005), y + ri * 0.53 * math.sin(t), z + ri * 0.53 * math.cos(t))
            self.rod([p, (p[0] + s * 0.028, p[1], p[2])], 0.03 * ri + 0.005, look="rust_heavy", sides=4, detail=True)
        for k in range(holes):
            t = 2 * PI * (k + 0.5) / holes
            cy, cz = y + ri * 0.655 * math.sin(t), z + ri * 0.655 * math.cos(t)
            ring = [(x + s * (d + 0.016), cy + ri * 0.075 * math.sin(a), cz + ri * 0.075 * math.cos(a)) for a in (PI * j / 3 for j in range(6))]
            self.skin(ring, [tuple(range(6))], SOOT, (s, 0, 0), rough=1.8, dirt=0, detail=True)

    def lamp(self, c, r, bowl, deep=0.2, face=1, rim="chrome", lens=LENS):
        """A round lamp looking along z (`face` +1 or -1): a bowl, a plated rim,
        a reflector with its bulb, and a domed lens with its flutes."""
        x, y, z = c
        f = face
        self.turn(c, "z", [(0.0, r * 1.06), (-f * deep * 0.3, r * 1.02), (-f * deep * 0.7, r * 0.72), (-f * deep, r * 0.3), (-f * deep * 1.04, 0.0)], bowl, 16, dirt=0.5, rough=0.6)
        self.lathe(c, "z", [(f * 0.0, r * 1.09), (f * 0.016, r * 1.11), (f * 0.026, r * 1.02), (f * 0.02, r * 0.95)], rim, 16)
        self.turn(c, "z", [(-f * 0.02, 0.0, (0.75, 0.72, 0.6)), (-f * 0.02, r * 0.16, (0.16, 0.17, 0.18)), (f * 0.0, r * 0.6, (0.24, 0.25, 0.27)), (f * 0.012, r * 0.96, (0.40, 0.42, 0.43))], ZINC, 16, (0, 0, f), rough=0.3, dirt=0, detail=True)
        self.lathe(c, "z", [(f * 0.05, 0.0), (f * 0.044, r * 0.5), (f * 0.02, r * 0.96)], "glass_clear", 16, face=(0.0, 0.0, f))
        for k in (-0.4, 0.4):
            q = math.sqrt(1 - k * k) * 0.8 * r
            self.rod([(x + k * r, y - q, z + f * 0.035), (x + k * r, y, z + f * 0.05 * (1 - k * k * 0.5)), (x + k * r, y + q, z + f * 0.035)], 0.0035, look="glass_clear", sides=3, detail=True)

    def lens(self, x0, x1, y0, y1, z, face, colour, d=0.022, bezel=True):
        """A moulded lamp lens on a panel facing z, in its black bezel."""
        z1 = z + face * d
        if bezel:
            self.brick(x0 - 0.012, x1 + 0.012, y0 - 0.012, y1 + 0.012, z - face * 0.01, z + face * d * 0.45, BLACK, 0.004, detail=True, dirt=0.4)
        self.brick(x0, x1, y0, y1, z, z1, colour, 0.008, rough=0.25, dirt=0.25, detail=True)
        n = max(1, round((x1 - x0) / 0.06))
        for k in range(1, n):
            x = x0 + (x1 - x0) * k / n
            self.rod([(x, y0 + 0.008, z1), (x, y1 - 0.008, z1)], 0.0025, look="rubber", sides=3, detail=True)

    def seam(self, pts, r=0.005):
        """A shut line: the dark gap round a door."""
        self.rod(pts, r, look="paint_black", sides=4)

    def steering(self, c, r, tilt):
        ring = [(c[0] + r * math.cos(2 * PI * i / 14), c[1] + r * math.sin(2 * PI * i / 14) * math.sin(tilt), c[2] - r * math.sin(2 * PI * i / 14) * math.cos(tilt)) for i in range(15)]
        self.rod(ring, 0.014, look="paint_black", sides=5, detail=True)
        self.rod([ring[0], c, ring[7]], 0.011, look="paint_black", sides=4, detail=True)
        self.rod([c, ring[11]], 0.011, look="paint_black", sides=4, detail=True)

    def text(self, body, x, y, z, side, size, look):
        """Lettering on the side facing `side` (+1/-1 along x; 0 the back, 2 the front)."""
        turn = {1: PI / 2, -1: -PI / 2, 0: PI, 2: 0.0}[side]
        _text(body, *self.at((x, y, z)), self.at.yaw + turn, size, look, depth=0.004)
