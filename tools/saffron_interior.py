"""Saffron's rooms: the hotel, the tea house, the police post, and what lights
them. The garage, the bakery, the shops and the cinema are in
saffron_trades.py. See the catalogue in tools/saffron_models.py.

The big pieces (hotel_desk, lounge, tea_counter, police_desk, lockers) fill
the cover the layout plans: w along x, d along z, h high, front to +z.
"""

from __future__ import annotations

import math

import saffron_arch as A
import saffron_kit as K
import saffron_souk as SK
import saffron_street as ST
from mathutils import noise
from saffron_kit import PI, TAU, add, ball, box, cloth, coarse, crease, decal, lathe, lite, move, picture, pipe, rng, saf, sheet, vary

BOOKS = ("ledger", "book_red", "book_green", "leather", "card", "leather_dark")


# --- Shapes the rooms share ---------------------------------------------------------------
def soft(b, m, w, h, d, look, r, e=0.05, crown=0.025, dent=0.0, tone=None):
    """A stuffed slab standing on y = 0: a cushion, a mattress, a seat. `crown`
    is how far its middle rises, `dent` how far someone has sat it down."""
    if coarse(b):
        box(b, -w / 2, w / 2, 0, h, -d / 2, d / 2, look, m=m, skip="d", tone=tone)
        return
    e = min(e, w * 0.3, d * 0.3, h * 0.48)
    per = 2 if lite(b) else 3
    s0 = r.uniform(0, 60)
    ox, oz = r.uniform(-0.12, 0.12) * w, r.uniform(-0.12, 0.12) * d

    def ring(inset, y, squeeze=1.0):
        hx, hz = (w / 2 - inset) * squeeze, (d / 2 - inset) * squeeze
        q = min(e * 1.3, hx * 0.6, hz * 0.6)
        out = []
        for c, (sx, sz) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for k in range(per):
                a = PI / 2 * (c + k / (per - 1))
                x, z = sx * (hx - q) + math.cos(a) * q, sz * (hz - q) + math.sin(a) * q
                n = noise.noise((x * 5 + s0, y * 6, z * 5)) * min(0.012, e * 0.25)
                out.append((x + n, y + n * 0.6, z + n))
        return out
    top = h + crown
    rings = [ring(e * 0.45, 0.0), ring(0, h * 0.35), ring(0, h - e * 0.75), ring(e * 0.3, h - e * 0.2), ring(e * 0.95, h), ring(0, h + crown * 0.7 - dent * 0.7, 0.55)]
    v = [p for q in rings for p in q] + [(ox, top - dent, oz)]
    n = per * 4
    f = [(i * n + k, (i + 1) * n + k, (i + 1) * n + (k + 1) % n, i * n + (k + 1) % n) for i in range(len(rings) - 1) for k in range(n)]
    last = (len(rings) - 1) * n
    f += [(last + k, len(v) - 1, last + (k + 1) % n) for k in range(n)]
    add(b, look, v, f, True, color=("tone", [K._tone(tone)] * len(v)), m=m)


def panelled(b, m, w, y0, y1, look, r, n=3, stile=0.075, proud=0.02, field="raised", wear=0.5, inlay=None):
    """Joiner's work over a face at z = 0: stiles and rails with a raised (or
    tiled: `inlay`) panel in each of `n` bays."""
    h = y1 - y0
    if coarse(b):
        return
    kw = dict(bevel=0.006, m=m, r=r, wear=wear)
    box(b, -w / 2, w / 2, y0, y0 + stile * 1.3, 0, proud * 1.3, look, tone=vary(r, 0.06), skip="b", **kw)
    box(b, -w / 2, w / 2, y1 - stile, y1, 0, proud, look, tone=vary(r, 0.06), skip="b", **kw)
    for k in range(n + 1):
        x = -w / 2 + w * k / n
        a, c = max(-w / 2, x - stile / 2), min(w / 2, x + stile / 2)
        box(b, a, c, y0 + stile * 1.3, y1 - stile, 0, proud, look, tone=vary(r, 0.06), skip="bud", **kw)
    for k in range(n):
        a, c = -w / 2 + w * k / n + stile / 2 + 0.02, -w / 2 + w * (k + 1) / n - stile / 2 - 0.02
        q0, q1 = y0 + stile * 1.3 + 0.02, y1 - stile - 0.02
        if inlay:
            sheet(b, [(a - 0.02, q0 - 0.02), (c + 0.02, q0 - 0.02), (c + 0.02, q1 + 0.02), (a - 0.02, q1 + 0.02)], 0.004, inlay, m=m)
        elif field == "raised" and h > 0.2:
            box(b, a + 0.01, c - 0.01, q0 + 0.01, q1 - 0.01, 0, proud * 0.8, look, bevel=0.012, m=m, r=r, wear=wear, tone=vary(r, 0.08), skip="b")


def case(b, m, w, d, y0, y1, look, r, sides="flr", n=3, **kw):
    """A solid body with panelled faces on the `sides` named (f, b, l, r)."""
    box(b, -w / 2, w / 2, y0, y1, -d / 2, d / 2, look, m=m, tone=-0.12)
    for s, (mm, ln) in {"f": (move(0, 0, d / 2), w), "b": (move(0, 0, -d / 2, yaw=PI), w), "l": (move(-w / 2, 0, 0, yaw=-PI / 2), d),
                        "r": (move(w / 2, 0, 0, yaw=PI / 2), d)}.items():
        if s in sides:
            panelled(b, mm if m is None else m @ mm, ln, y0, y1, look, r, n=max(1, round(n * ln / max(w, d))), **kw)


def drawer(b, m, x0, x1, y0, y1, look, r, out=0.0, deep=0.4, pull="brass_old"):
    """A drawer front on a face at z = 0, slid `out`."""
    box(b, x0, x1, y0, y1, 0 if not out else out - 0.02, out + 0.018, look, 0.006, m=m, r=r, wear=0.6, tone=vary(r, 0.08), skip="" if out else "b")
    if out and not coarse(b):
        for x in (x0 + 0.015, x1 - 0.015):
            box(b, x - 0.008, x + 0.008, y0 + 0.01, y1 - 0.025, 0, out, look, m=m)
        box(b, x0 + 0.02, x1 - 0.02, y0 + 0.01, y0 + 0.03, 0, out, look, m=m, tone=-0.3)
        box(b, x0 + 0.03, x1 - 0.05, y0 + 0.03, y1 - 0.05, 0.02, out - 0.03, r.choice(("paper", "bed_linen", "card")), m=m, r=r, warp=0.01)
    x, y = (x0 + x1) / 2, (y0 + y1) / 2
    if pull and not coarse(b):
        s = min(0.05, (x1 - x0) * 0.2)
        pipe(b, [(x - s, y, out + 0.016), (x - s * 0.8, y - 0.012, out + 0.042), (x + s * 0.8, y - 0.012, out + 0.042), (x + s, y, out + 0.016)], 0.005, pull, 5, m=m, detail=True)


def leg(b, m, h, look, s=1.0, square=False):
    if square or coarse(b):
        box(b, -0.03 * s, 0.03 * s, 0, h, -0.03 * s, 0.03 * s, look, 0.006, m=m, taper=-0.25, skip="d")
        return
    lathe(b, [(0.016 * s, 0), (0.026 * s, h * 0.08), (0.018 * s, h * 0.14), (0.034 * s, h * 0.55), (0.022 * s, h * 0.68), (0.036 * s, h * 0.74), (0.036 * s, h * 0.78), (0.032 * s, h * 0.8), (0.032 * s, h)], look, 9, m=m)


def telephone(b, m, r, look="plastic_black", off=False):
    v = [(-0.11, 0, 0.10), (0.11, 0, 0.10), (0.11, 0, -0.09), (-0.11, 0, -0.09), (-0.10, 0.035, 0.09), (0.10, 0.035, 0.09), (0.06, 0.11, -0.06), (-0.06, 0.11, -0.06), (0.06, 0.09, -0.085), (-0.06, 0.09, -0.085)]
    add(b, look, v, [(0, 1, 5, 4), (4, 5, 6, 7), (7, 6, 8, 9), (9, 8, 2, 3), (1, 2, 8, 6, 5), (3, 0, 4, 7, 9)], m=m)
    if not coarse(b):
        dm = m @ move(0, 0.077, 0.022, pitch=0.47)
        lathe(b, crease([(0.05, 0), (0.05, 0.008), (0.044, 0.011), (0.0001, 0.011)]), "v_chrome", 14, m=dm, detail=True)
        for k in range(10):
            a = TAU * k / 12 + 0.6
            lathe(b, [(0.0068, 0.0125), (0.0001, 0.0125)], "v_dark", 6, m=dm @ move(math.cos(a) * 0.033, 0, math.sin(a) * 0.033), detail=True, cap=False)
    hm = m @ (move(0.16, 0.028, 0.06, yaw=0.9) if off else move(0, 0.135, -0.066))
    pipe(b, [(-0.10, -0.012, 0), (-0.075, 0.012, 0), (0, 0.02, 0), (0.075, 0.012, 0), (0.10, -0.012, 0)], 0.013, look, 7, m=hm)
    for s in (-1, 1):
        lathe(b, [(0.026, -0.022), (0.03, -0.012), (0.018, 0.012), (0.0001, 0.016)], look, 9, m=hm @ move(s * 0.092, 0, 0, roll=-s * 0.35))


def open_book(b, m, w=0.46, d=0.32, look="ledger"):
    box(b, -w / 2, w / 2, 0, 0.008, -d / 2, d / 2, look, m=m)
    g = [[(w / 2 * t * 0.96, 0.012 + 0.028 * (1 - abs(t)) ** 0.5 * min(1, abs(t) * 6), z) for z in (-d * 0.47, d * 0.47)] for t in (-1, -0.6, -0.25, -0.06, 0, 0.06, 0.25, 0.6, 1)]
    v = [p for c in g for p in c]
    add(b, "paper", v, [(i * 2, i * 2 + 1, i * 2 + 3, i * 2 + 2) for i in range(len(g) - 1)], True, m=m)
    if not coarse(b):
        for s in (-1, 1):
            for k in range(7):
                y = 0.0225 + 0.012 * 0.6
                box(b, s * 0.05 * w, s * 0.42 * w, y, y + 0.0005, d * (-0.34 + 0.11 * k), d * (-0.34 + 0.11 * k) + 0.004, "ledger", m=m, detail=True)


def papers(b, m, r, n=5, w=0.21, d=0.297, spread=0.05):
    for k in range(n if not coarse(b) else 1):
        box(b, -w / 2, w / 2, k * 0.004, k * 0.004 + 0.003, -d / 2, d / 2, r.choice(("paper", "paper", "paper", "card")), m=m @ move(r.uniform(-1, 1) * spread, 0, r.uniform(-1, 1) * spread, yaw=r.uniform(-0.5, 0.5)), detail=k > 1, tone=vary(r, 0.08))


def desk_lamp(b, m, shade="gl_green", lit=True):
    """A banker's lamp: a brass stem and a glazed trough of a shade."""
    lathe(b, crease([(0.075, 0), (0.08, 0.012), (0.03, 0.03), (0.011, 0.05), (0.009, 0.28), (0.018, 0.30), (0.0001, 0.33)]), "brass_old", 12, m=m)
    v, f = [], []
    n = 6
    for x in (-0.13, 0.13):
        for k in range(n + 1):
            a = PI * (0.08 + 0.84 * k / n)
            v.append((x, 0.265 + math.sin(a) * 0.062, 0.03 - math.cos(a) * 0.072))
    f = [(k, k + 1, n + 2 + k, n + 1 + k) for k in range(n)]
    add(b, shade, v, f + [tuple(reversed(q)) for q in f], True, m=m)
    add(b, shade, v, [tuple(range(n + 1)), tuple(reversed(range(n + 1, 2 * n + 2)))], m=m)
    if lit:
        pipe(b, [(-0.10, 0.285, 0.03), (0.10, 0.285, 0.03)], 0.012, "gl_bulb", 5, m=m, detail=True)


def frame_on(b, m, name, w, r, look="tb_dark", h=None, thick=0.028):
    """A framed picture from the atlas on a wall at z = 0."""
    ratio = K.PICTURES["atlas"][name][4]
    h = h or w / ratio
    t = 0.045
    for x0, x1, y0, y1 in ((-w / 2 - t, w / 2 + t, h / 2, h / 2 + t), (-w / 2 - t, w / 2 + t, -h / 2 - t, -h / 2), (-w / 2 - t, -w / 2, -h / 2, h / 2), (w / 2, w / 2 + t, -h / 2, h / 2)):
        box(b, x0, x1, y0, y1, 0, thick, look, 0.007, m=m, r=r, wear=0.5, skip="b")
    decal(b, name, w, m, z=0.012, h=h, detail=False)


def drape(b, r, x0, x1, y0, y1, look, m=None, depth=0.07, folds=0.16, gather=0.0, step=4, tone=None):
    """A hanging curtain from y1 down to y0 across x0 to x1, in folds, tied in
    toward its outer edge by `gather` (-1 left, 1 right) half way down."""
    w = x1 - x0
    n = max(4, round(w / folds) * (2 if coarse(b) else step))
    rows = 2 if coarse(b) or not gather else 6
    p0 = r.uniform(0, 6)
    g, deep = [], []
    for i in range(n + 1):
        t = i / n
        col = []
        ph = TAU * t * w / folds + p0 + 0.8 * math.sin(t * 7 + p0)
        for j in range(rows + 1):
            v = j / rows
            pull = abs(gather) * math.exp(-((v - 0.62) / 0.22) ** 2) * 0.72
            x = x0 + w * t
            anchor = x1 if gather > 0 else x0
            x = x + (anchor - x) * pull
            z = 0.02 + depth * (0.5 + 0.5 * math.sin(ph)) * (0.65 + 0.5 * v)
            y = y1 + (y0 - y1) * v + (0.03 * math.sin(ph * 0.5) if j == rows else 0)
            col.append((x, y, z))
        deep.append(0.5 - 0.5 * math.sin(ph))
        g.append(col)
    cloth(b, g, look, tones=lambda i, j: (0.10, 0.04, 0.04, deep[i] * 0.55) if tone is None else tone, m=m)
    return g


# --- Chairs and tables --------------------------------------------------------------------
@saf(dust=0.15, dirt=0.35, reach=0.3)
def chair(b, style="wood", color=None, fallen=False, seed=0):
    """A chair, 0.45 wide, its seat to +z. `style`: wood (a rush seat and
    ladder back), cafe (bent steel, a wooden seat), plastic (a white garden
    chair), office (a steel swivel chair). `fallen` lies on its back."""
    chair_shape(b, move(0, 0.285, 0.1) @ move(pitch=-PI / 2) @ move(0, -0.42, 0.0) if fallen else move(), rng("chair", style, seed), style, color)


def chair_shape(b, m, r, style="wood", color=None):
    if style == "wood":
        c = color or r.choice(("tb_walnut", "tb_dark", "tb_turquoise", "tb_blue"))
        for s in (-1, 1):
            pipe(b, [(s * 0.20, 0, 0.20), (s * 0.19, 0.45, 0.19)], 0.019, c, 6, m=m, ends=[0.75, 1.0])
            pipe(b, [(s * 0.19, 0, -0.21), (s * 0.18, 0.45, -0.19), (s * 0.18, 0.92, -0.25)], 0.019, c, 6, m=m, ends=[0.75, 1.0, 0.8])
            for y in (0.16, 0.27):
                pipe(b, [(s * 0.195, y, 0.195), (s * 0.186, y, -0.20)], 0.011, c, 5, m=m)
            ball(b, (s * 0.18, 0.93, -0.251), 0.022, c, m=m, rings=4, sides=7)
        pipe(b, [(-0.195, 0.22, 0.197), (0.195, 0.22, 0.197)], 0.012, c, 5, m=m)
        soft(b, m @ move(0, 0.425, 0), 0.42, 0.035, 0.42, "wicker", r, e=0.016, crown=-0.012)
        for k, y in enumerate((0.60, 0.72, 0.84)):
            q = -0.205 - (y - 0.45) * 0.12
            v = [(x, y + dy, q - 0.03 * (1 - (x / 0.18) ** 2) + dz) for dz in (0.007, -0.007) for x in (-0.18, -0.06, 0.06, 0.18) for dy in (-0.028, 0.032)]
            f = []
            for i in range(3):
                a, c0 = i * 2, 8 + i * 2
                f += [(a, a + 2, a + 3, a + 1), (c0, c0 + 1, c0 + 3, c0 + 2), (a + 1, a + 3, c0 + 3, c0 + 1), (a, c0, c0 + 2, a + 2)]
            add(b, c + "_h" if c.startswith("tb") else c, v, f, m=m, color=("tone", [K._tone(vary(r, 0.1))] * len(v)))
    elif style == "cafe":
        c = color or "st_iron"
        for s in (-1, 1):
            pipe(b, [(s * 0.20, 0, 0.21), (s * 0.185, 0.43, 0.17), (s * 0.18, 0.45, 0.0), (s * 0.185, 0.45, -0.17), (s * 0.20, 0.0, -0.24)], 0.011, c, 6, m=m)
            pipe(b, [(s * 0.185, 0.44, -0.17), (s * 0.185, 0.84, -0.25)], 0.011, c, 6, m=m)
        pipe(b, [(-0.185, 0.84, -0.25), (-0.10, 0.90, -0.275), (0.10, 0.90, -0.275), (0.185, 0.84, -0.25)], 0.011, c, 6, m=m)
        box(b, -0.20, 0.20, 0.45, 0.472, -0.19, 0.20, "tb_walnut", 0.008, m=m, r=r, wear=0.8)
        box(b, -0.175, 0.175, 0.66, 0.80, -0.008, 0.008, "tb_walnut", 0.005, m=m @ move(0, 0, -0.232), r=r, wear=0.8)
        pipe(b, [(-0.19, 0.2, 0.19), (0.19, 0.2, 0.19)], 0.008, c, 5, m=m)
    elif style == "plastic":
        c = color or "plastic_white"
        for s in (-1, 1):
            for z, lean in ((0.20, 0.03), (-0.20, -0.05)):
                box(b, s * 0.225 - 0.022, s * 0.225 + 0.022, 0, 0.42, z + lean - 0.022, z + lean + 0.022, c, 0.006, m=m, taper=-0.2)
            pipe(b, [(s * 0.245, 0.41, 0.20), (s * 0.255, 0.64, 0.16), (s * 0.255, 0.66, 0.0), (s * 0.235, 0.68, -0.21)], 0.02, c, 6, m=m)
        soft(b, m @ move(0, 0.40, 0), 0.47, 0.03, 0.46, c, r, e=0.014, crown=-0.014)
        v, f = [], []
        cols = 7
        for i in range(cols):
            t = i / (cols - 1) * 2 - 1
            for y in (0.43, 0.62, 0.84):
                v.append((t * (0.215 - 0.02 * (y - 0.43)), y + (0.035 * (1 - t * t) if y > 0.8 else 0), -0.20 - (y - 0.43) * 0.24 - 0.045 * (1 - t * t)))
        for i in range(cols - 1):
            for j in range(2):
                if i % 2 == 1 and j == 0:
                    continue
                q = i * 3 + j
                f += [(q, q + 3, q + 4, q + 1), (q + 1, q + 4, q + 3, q)]
        add(b, c, v, f, m=m)
        pipe(b, [tuple(v[i * 3 + 2]) for i in range(cols)], 0.012, c, 5, m=m)
    else:
        c = color or "leather_dark"
        for k in range(5):
            a = TAU * k / 5
            pipe(b, [(0, 0.09, 0), (math.cos(a) * 0.27, 0.05, math.sin(a) * 0.27)], 0.018, "st_grey", 5, m=m, ends=[1.1, 0.7])
            ball(b, (math.cos(a) * 0.27, 0.028, math.sin(a) * 0.27), 0.027, "v_dark", m=m, rings=4, sides=7)
        lathe(b, [(0.03, 0.06), (0.03, 0.22), (0.017, 0.23), (0.017, 0.42)], "v_chrome", 8, m=m)
        soft(b, m @ move(0, 0.42, 0.01), 0.47, 0.075, 0.45, c, r, e=0.035, crown=0.015, dent=0.03)
        pipe(b, [(0, 0.42, -0.15), (0, 0.45, -0.27), (0, 0.66, -0.27)], 0.014, "st_grey", 5, m=m)
        soft(b, m @ move(0, 0.80, -0.26, pitch=PI / 2 - 0.1), 0.40, 0.05, 0.30, c, r, e=0.03, crown=0.012)


def table_shape(b, m, r, w, d, h, look="tb_walnut", drawers=0, turned=True, apron=0.10):
    n = max(2, round(d / 0.22))
    for k in range(n):
        z0 = -d / 2 + d * k / n
        box(b, -w / 2, w / 2, h - 0.032, h, z0 + 0.0008, z0 + d / n - 0.0008, look, 0.004, m=m, r=r, wear=0.6, tone=vary(r, 0.08))
    i = 0.055
    for s in (-1, 1):
        box(b, -w / 2 + i, w / 2 - i, h - 0.032 - apron, h - 0.032, s * (d / 2 - i) - 0.011, s * (d / 2 - i) + 0.011, look, 0.003, m=m, r=r, wear=0.4)
        box(b, s * (w / 2 - i) - 0.011, s * (w / 2 - i) + 0.011, h - 0.032 - apron, h - 0.032, -d / 2 + i, d / 2 - i, look, 0.003, m=m)
        for q in (-1, 1):
            leg(b, m @ move(s * (w / 2 - i), 0, q * (d / 2 - i)), h - 0.032, look, 1.05, square=not turned)
    for k in range(drawers):
        a = -w / 2 + 0.1 + (w - 0.2) * k / drawers
        drawer(b, m @ move(0, 0, d / 2 - i + 0.011), a + 0.02, a + (w - 0.2) / drawers - 0.02, h - 0.032 - apron + 0.012, h - 0.04, look, r)


@saf(dust=0.2, dirt=0.4, reach=0.35)
def cafe_table(b, stools=3, rad=0.34, game=True, chairs=False, seed=0):
    """The tea house's table: a round stone top on an iron pedestal, tea and a
    game of dominoes left on it, stools (or `chairs`) round it, one knocked
    over. About 1.9 m across with its stools."""
    r = rng("cafe", seed)
    lathe(b, crease([(rad * 0.96, 0.725), (rad, 0.735), (rad, 0.755), (rad * 0.98, 0.76), (0.0001, 0.76)]), "stone_pale", 24, tone=vary(r, 0.1))
    lathe(b, crease([(rad * 1.01, 0.728), (rad * 1.015, 0.752)]), "brass_old", 24, cap=False)
    lathe(b, [(0.05, 0.03), (0.06, 0.08), (0.028, 0.14), (0.024, 0.34), (0.04, 0.38), (0.024, 0.42), (0.026, 0.66), (0.12, 0.725)], "st_iron", 10)
    for k in range(3):
        a = TAU * k / 3 + 0.4
        c, s = math.cos(a), math.sin(a)
        pipe(b, [(c * 0.03, 0.10, s * 0.03), (c * 0.12, 0.10, s * 0.12), (c * 0.22, 0.02, s * 0.22), (c * 0.27, 0.018, s * 0.27)], 0.016, "st_iron", 6, ends=[1.2, 1.0, 0.9, 1.2])
    # A tray, a pot, glasses with tea in them.
    t = move(-0.10, 0.76, -0.10, yaw=r.random())
    lathe(b, [(0.12, 0), (0.135, 0.012), (0.125, 0.008), (0.0001, 0.006)], "brass_bright", 18, m=t)
    SK.teapot(b, t @ move(0.02, 0.008, 0), r, "brass_old", 0.85)
    for k in range(3):
        a = TAU * k / 3 + r.random()
        glass(b, move(math.cos(a) * rad * 0.62, 0.76, math.sin(a) * rad * 0.62), r)
    if game and not coarse(b):
        x, z, yaw = 0.05, 0.06, 0.3
        for k in range(7):
            m = move(x, 0.76, z, yaw=yaw)
            box(b, -0.011, 0.011, 0, 0.008, -0.022, 0.022, "ceramic", 0.002, m=m, detail=True)
            box(b, -0.009, 0.009, 0.0082, 0.0085, -0.001, 0.001, "v_dark", m=m, detail=True)
            for q in (-0.012, 0.012):
                box(b, -0.004, 0.004, 0.0082, 0.0085, q - 0.004, q + 0.004, "v_dark", m=m, detail=True)
            x += math.sin(yaw) * 0.046
            z += math.cos(yaw) * 0.046
            yaw += r.choice((0, 0, PI / 2, -PI / 2)) * 0.6
    fell = r.randrange(max(1, stools))
    for k in range(stools):
        a = TAU * k / max(1, stools) + r.uniform(-0.25, 0.25) + 0.5
        q = rad + 0.36
        m = move(math.cos(a) * q, 0, math.sin(a) * q, yaw=-PI / 2 - a)
        if chairs:
            chair_shape(b, m @ (move(0, 0.285, 0.1) @ move(pitch=-PI / 2) @ move(0, -0.42, 0) if k == fell else move()), r, "cafe")
        else:
            if k == fell:
                m = m @ move(0, 0.22, 0, pitch=PI / 2 - 0.08) @ move(0, -0.2, 0)
            stool_shape(b, m, r)


def glass(b, m, r, tea=True):
    """A waisted tea glass, a finger of tea in it, on a saucer."""
    lathe(b, [(0.035, 0), (0.046, 0.007), (0.02, 0.004)], r.choice(("gl_white", "gl_teal", "gl_blue")), 10, m=m, detail=True)
    lathe(b, [(0.018, 0.006), (0.024, 0.02), (0.018, 0.04), (0.027, 0.075)], "glass_shop", 9, m=m, detail=True, cap=False)
    if tea:
        lathe(b, [(0.016, 0.008), (0.022, 0.02), (0.016, 0.038), (0.019, 0.05), (0.0001, 0.05)], "insulator", 8, m=m, detail=True)


def stool_shape(b, m, r, color=None, h=0.44):
    c = color or r.choice(("tb_turquoise", "tb_blue", "tb_red", "tb_bare", "tb_yellow"))
    box(b, -0.16, 0.16, h - 0.028, h, -0.16, 0.16, c, 0.008, m=m, r=r, wear=1.0)
    for s in (-1, 1):
        for q in (-1, 1):
            pipe(b, [(s * 0.155, 0, q * 0.155), (s * 0.115, h - 0.02, q * 0.115)], 0.018, c, 5, m=m, ends=[0.8, 1.0])
        pipe(b, [(s * 0.14, 0.16, -0.14), (s * 0.14, 0.16, 0.14)], 0.011, c, 5, m=m)
        pipe(b, [(-0.135, 0.21, s * 0.135), (0.135, 0.21, s * 0.135)], 0.011, c, 5, m=m)


@saf(dust=0.2, dirt=0.4, reach=0.35)
def divan(b, w=2.4, d=0.75, look="cushion_red", wood="tb_dark", tiled=False, seed=0):
    """A built-in bench along a wall (its back at -z): a panelled or `tiled`
    base, seat cushions, bolsters and cushions pushed about."""
    r = rng("divan", seed)
    case(b, None, w, d - 0.05, 0, 0.36, wood, r, "flr", n=max(2, round(w / 0.7)), inlay="zellige" if tiled else None)
    box(b, -w / 2 - 0.02, w / 2 + 0.02, 0.36, 0.40, -d / 2, d / 2, wood, 0.008, r=r, wear=0.8)
    n = max(1, round(w / 0.8))
    for k in range(n):
        c = -w / 2 + w * (k + 0.5) / n
        soft(b, move(c, 0.40, 0.03, yaw=r.uniform(-0.02, 0.02)), w / n - 0.015, 0.12, d - 0.08, look, r, e=0.05, crown=0.03, dent=r.choice((0, 0.03, 0.05)), tone=vary(r, 0.08))
        soft(b, move(c + r.uniform(-0.03, 0.03), 0.70, -d / 2 + 0.05, pitch=PI / 2 - 0.16), w / n - 0.06, 0.13, 0.40, look, r, e=0.06, crown=0.03, tone=vary(r, 0.08))
    for k in range(max(1, n)):
        q = ("cushion_saffron", "cushion_teal", "cushion_red")[(k + seed) % 3]
        soft(b, move(-w / 2 + w * (k + r.uniform(0.25, 0.75)) / n, 0.66, -d / 2 + 0.24, yaw=r.uniform(-0.3, 0.3)) @ move(pitch=PI / 2 - 0.45) @ move(yaw=r.uniform(-0.5, 0.5)), 0.38, 0.09, 0.38, q, r, e=0.08, crown=0.05)


# --- The hotel ------------------------------------------------------------------------------
@saf(dust=0.2, dirt=0.35, reach=0.45)
def hotel_desk(b, w=2.6, d=2.0, h=2.2, wood="tb_walnut", seed=0):
    """The hotel's reception: a panelled counter with a tile band and a stone
    top (front, +z), a gap for the porter, and the key rack against the back,
    its keys half gone. A ledger, a bell, a lamp, the telephone off its hook."""
    r = rng("desk", seed)
    z1 = d / 2 - 0.05
    cd = 0.55
    zc = z1 - cd / 2
    m = move(0, 0, zc)
    case(b, m, w - 0.06, cd, 0.0, 0.80, wood, r, "flr", n=4)
    box(b, -w / 2 + 0.03, w / 2 - 0.03, 0.80, 1.04, z1 - cd, z1, wood, tone=-0.1)
    for mm, ln in ((move(0, 0, z1), w - 0.06), (move(-w / 2 + 0.03, 0, zc, yaw=-PI / 2), cd), (move(w / 2 - 0.03, 0, zc, yaw=PI / 2), cd)):
        box(b, -ln / 2, ln / 2, 0.82, 0.985, 0, 0.012, "zellige", m=mm, skip="b")
        for y in (0.795, 0.985):
            box(b, -ln / 2 - 0.02, ln / 2 + 0.02, y, y + 0.03, 0, 0.03, wood, 0.006, m=mm, r=r, wear=0.6, skip="b")
    box(b, -w / 2 - 0.0, w / 2 + 0.0, 1.04, 1.085, z1 - cd - 0.04, d / 2, "stone_pale", 0.014, r=r, wear=0.9)
    pipe(b, [(-w / 2 + 0.1, 0.17, d / 2 + 0.03), (w / 2 - 0.1, 0.17, d / 2 + 0.03)], 0.016, "brass_old", 7)
    for k in range(4):
        x = -w / 2 + 0.15 + (w - 0.3) * k / 3
        pipe(b, [(x, 0.17, d / 2 + 0.03), (x, 0.17, z1)], 0.01, "brass_old", 5, detail=True)
    y = 1.085
    open_book(b, move(-0.35, y, zc + 0.05, yaw=0.12))
    pipe(b, [(-0.05, y + 0.012, zc + 0.10), (0.06, y + 0.014, zc - 0.02)], 0.004, "v_trim", 5, detail=True)
    lathe(b, crease([(0.05, 0), (0.05, 0.012), (0.043, 0.014), (0.036, 0.036), (0.012, 0.05), (0.006, 0.052), (0.006, 0.062), (0.0001, 0.064)]), "brass_bright", 14, m=move(0.25, y, zc + 0.12))
    desk_lamp(b, move(-w / 2 + 0.28, y, zc - 0.03, yaw=0.2))
    telephone(b, move(w / 2 - 0.42, y, zc - 0.02, yaw=PI + 0.3), r, off=True)
    papers(b, move(0.52, y, zc - 0.1), r, 4)
    ratio = K.PICTURES["atlas"]["plate_reception"][4]
    pw = min(0.9, w * 0.4)
    box(b, -pw / 2 - 0.02, pw / 2 + 0.02, 0.60 - pw / ratio / 2 - 0.02, 0.60 + pw / ratio / 2 + 0.02, z1 + 0.018, z1 + 0.032, "brass_old", 0.005)
    decal(b, "plate_reception", pw, move(0, 0.60, z1 + 0.032), z=0.003)
    # The rack: a cupboard below, pigeonholes over it.
    back = -d / 2
    rd = 0.38
    case(b, move(0, 0, back + rd / 2), w, rd, 0, 0.88, wood, r, "flr", n=4)
    box(b, -w / 2 - 0.02, w / 2 + 0.02, 0.88, 0.92, back - 0.0, back + rd + 0.03, wood, 0.008, r=r, wear=0.8)
    box(b, -w / 2, w / 2, 0.92, h - 0.12, back, back + 0.03, wood, tone=-0.25)
    zf = back + 0.26
    for s in (-1, 1):
        box(b, s * (w / 2 - 0.05), s * w / 2, 0.92, h - 0.12, back, zf + 0.02, wood, 0.008, r=r, wear=0.6)
    box(b, -w / 2 - 0.03, w / 2 + 0.03, h - 0.12, h - 0.06, back - 0.0, zf + 0.05, wood, 0.012, r=r, wear=0.6)
    box(b, -w / 2 - 0.06, w / 2 + 0.06, h - 0.06, h, back - 0.0, zf + 0.09, wood, 0.016, r=r, wear=0.6)
    cols, rows = (5, 3) if coarse(b) else (max(6, round((w - 0.7) / 0.19)), 5)
    x0, x1 = -w / 2 + 0.05, w / 2 - 0.62
    y0, y1 = 0.92, h - 0.12
    for k in range(cols + 1):
        x = x0 + (x1 - x0) * k / cols
        box(b, x - 0.007, x + 0.007, y0, y1, back + 0.03, zf, wood, skip="b")
    for q in range(1, rows):
        yy = y0 + (y1 - y0) * q / rows
        box(b, x0, x1, yy - 0.007, yy + 0.007, back + 0.03, zf - 0.004, wood, skip="b")
    for q in range(0 if coarse(b) else rows):
        for k in range(cols):
            x, yy = x0 + (x1 - x0) * (k + 0.5) / cols, y0 + (y1 - y0) * q / rows + 0.007
            cell = (y1 - y0) / rows
            if r.random() < 0.32:
                box(b, -0.055, 0.055, 0, 0.004, -0.08, 0.08, "paper", m=move(x, yy + 0.05, zf - 0.11, roll=r.uniform(0.5, 1.0) * r.choice((-1, 1)), yaw=0.1), detail=True)
            if r.random() < 0.55:
                km = move(x + 0.02, yy + cell - 0.03, zf + 0.004, roll=r.uniform(-0.1, 0.1))
                pipe(b, [(0, 0, 0), (0, 0, 0.018)], 0.003, "brass_old", 4, m=km, detail=True)
                pipe(b, [(0, -0.004, 0.014), (0, -0.06, 0.014)], 0.0035, "v_chrome", 4, m=km, detail=True)
                lathe(b, [(0.0001, -0.006), (0.021, -0.004), (0.021, 0.004), (0.0001, 0.006)], r.choice(("brass_bright", "tb_red", "brass_bright")), 9, m=km @ move(0, -0.085, 0.014, pitch=PI / 2), detail=True)
    # Beside it: the clock, the day's notices, a shelf of registers.
    xc = (x1 + w / 2 - 0.05) / 2
    sheet(b, [(x1, y0), (w / 2 - 0.05, y0), (w / 2 - 0.05, y1), (x1, y1)], back + 0.06, wood)
    lathe(b, crease([(0.17, 0), (0.17, 0.03), (0.15, 0.045), (0.145, 0.03), (0.0001, 0.03)]), "brass_old", 20, m=move(xc, y1 - 0.24, back + 0.06, pitch=PI / 2))
    decal(b, "round_clock", 0.29, move(xc, y1 - 0.24, back + 0.06), z=0.033)
    box(b, x1 + 0.02, w / 2 - 0.05, y0 + 0.36, y0 + 0.38, back + 0.06, zf, wood, 0.003)
    x = x1 + 0.05
    while x < w / 2 - 0.12:
        t = r.uniform(0.03, 0.06)
        hh = r.uniform(0.20, 0.27)
        box(b, x, x + t, y0, y0 + hh, back + 0.07, zf - r.uniform(0, 0.03), r.choice(BOOKS), 0.004, tone=vary(r, 0.12))
        x += t + 0.003
    box(b, xc - 0.10, xc + 0.12, y0 + 0.38, y0 + 0.44, back + 0.08, zf - 0.02, "card", 0.004)


@saf(dust=0.2, dirt=0.35, reach=0.45)
def lounge(b, w=2.5, d=2.0, h=2.2, looks=("cushion_red", "cushion_teal"), wood="tb_walnut", seed=0):
    """Two sofas back to back on a carved lattice screen `h` high, which stops
    sight; the seats are 0.45 m high."""
    r = rng("lounge", seed)
    n = 4
    for k in range(n + 1):
        x = -w / 2 + 0.04 + (w - 0.08) * k / n
        box(b, x - 0.04, x + 0.04, 0, h - (0.0 if k in (0, n) else 0.06), -0.05, 0.05, wood, 0.012, r=r, wear=0.6)
        if k in (0, n):
            lathe(b, [(0.03, 0), (0.05, 0.03), (0.045, 0.06), (0.012, 0.09), (0.0001, 0.10)], wood, 9, m=move(x, h, 0))
    for y0, y1 in ((0.02, 0.12), (0.92, 1.02), (h - 0.16, h - 0.06)):
        box(b, -w / 2 + 0.04, w / 2 - 0.04, y0, y1, -0.04, 0.04, wood, 0.010, r=r, wear=0.6)
    pw = (w - 0.08) / n - 0.08
    ph = h - 0.16 - 1.02
    for k in range(n):
        c = -w / 2 + 0.04 + (w - 0.08) * (k + 0.5) / n
        box(b, c - pw / 2, c + pw / 2, 0.12, 0.92, -0.015, 0.015, wood, tone=-0.1)
        # Star-cut panels, backed so nobody sees through.
        holes = []
        nx, ny = 2, max(2, round(ph / (pw / 2)))
        for i in range(nx):
            for j in range(ny):
                hx, hy = -pw / 2 + pw * (i + 0.5) / nx, ph * (j + 0.5) / ny
                q = min(pw / nx, ph / ny) * 0.47
                holes.append([(hx + math.cos(TAU * t / 16) * q * (0.74 if t % 2 else 1), hy + math.sin(TAU * t / 16) * q * (0.74 if t % 2 else 1)) for t in range(16)])
        out = [(-pw / 2, 0), (pw / 2, 0), (pw / 2, ph), (-pw / 2, ph)]
        for s in (0, PI):
            m = move(c, 1.02, 0, yaw=s)
            sheet(b, out, 0.022, wood, () if coarse(b) else holes, m=m, tone=0.04)
            if not coarse(b):
                for q in holes:
                    K.rim(b, q, 0.004, 0.022, wood, inward=True, m=m)
                sheet(b, out, 0.004, "tb_dark", m=m, tone=-0.35)
    for s, look in zip((1, -1), looks):
        m = move(yaw=0 if s > 0 else PI)
        sd = d / 2 - 0.05
        box(b, -w / 2 + 0.10, w / 2 - 0.10, 0.10, 0.26, 0.05, sd - 0.03, wood, 0.012, m=m, r=r, wear=0.7)
        for x in (-w / 2 + 0.16, w / 2 - 0.16):
            for z in (0.12, sd - 0.09):
                leg(b, m @ move(x, 0, z), 0.10, wood, 1.4, square=True)
        seats = 3
        sw = (w - 0.56) / seats
        for k in range(seats):
            c = -w / 2 + 0.28 + sw * (k + 0.5)
            soft(b, m @ move(c, 0.26, 0.12 + (sd - 0.12) / 2 + 0.03, yaw=r.uniform(-0.02, 0.02)), sw - 0.012, 0.17, sd - 0.16, look, r, e=0.055, crown=0.035, dent=r.choice((0.0, 0.05, 0.03)), tone=vary(r, 0.06))
            soft(b, m @ move(c, 0.66, 0.08, pitch=PI / 2 - 0.15), sw - 0.02, 0.17, 0.46, look, r, e=0.07, crown=0.04, tone=vary(r, 0.06))
        for x in (-w / 2 + 0.17, w / 2 - 0.17):
            soft(b, m @ move(x, 0.10, sd / 2 + 0.04), 0.20, 0.54, sd - 0.10, look, r, e=0.07, crown=0.02)
        if not coarse(b):
            for k in range(2):
                q = ("cushion_saffron", "cushion_teal", "cushion_red")[(k + (s < 0)) % 3]
                soft(b, m @ move(r.uniform(-0.9, 0.9) * (w / 2 - 0.45), 0.61, 0.33, yaw=r.uniform(-0.3, 0.3)) @ move(pitch=PI / 2 - 0.4) @ move(yaw=r.uniform(-0.7, 0.7)), 0.36, 0.09, 0.36, q, r, e=0.08, crown=0.05)


@saf(dust=0.18, dirt=0.3, reach=0.4)
def bed(b, w=1.0, length=2.0, style="iron", state="slept", cover="cl_blue", seed=0):
    """A bed, its head at -z, its foot at +z. `style`: iron (barred ends with
    brass knobs), wood (panelled ends). `state`: made, slept (the covers thrown
    back), stripped (a rolled mattress on the springs), cot (a police or army
    cot: no footboard, a grey blanket)."""
    r = rng("bed", seed)
    z0, z1 = -length / 2, length / 2
    hi, lo = (1.08, 0.78) if style == "iron" else (1.0, 0.62)
    if state == "cot":
        hi, lo = 0.72, 0.45
    for z, h in ((z0 + 0.03, hi), (z1 - 0.03, lo)):
        if style == "iron":
            for s in (-1, 1):
                pipe(b, [(s * w / 2, 0, z), (s * w / 2, h - 0.08, z)], 0.017, "st_iron", 7)
                ball(b, (s * w / 2, h - 0.05, z), 0.032, "brass_old" if state != "cot" else "st_iron", rings=5, sides=9)
            up = 0.10 if state != "cot" else 0.0
            top = [(-w / 2, h - 0.12, z), (-w * 0.36, h - 0.10 + up * 0.7, z), (0, h - 0.10 + up, z), (w * 0.36, h - 0.10 + up * 0.7, z), (w / 2, h - 0.12, z)]
            pipe(b, top, 0.013, "st_iron", 6)
            pipe(b, [(-w / 2, 0.38, z), (w / 2, 0.38, z)], 0.013, "st_iron", 6)
            bars = 3 if coarse(b) else (7 if state != "cot" else 5)
            for k in range(1, bars):
                x = -w / 2 + w * k / bars
                pipe(b, [(x, 0.38, z), (x, h - 0.12 + up * (1 - (2 * x / w) ** 2), z)], 0.007, "st_iron", 5)
            if state != "cot" and not coarse(b):
                for s in (-1, 1):
                    pts = [(s * w * 0.16 + math.cos(TAU * t / 9 + 1) * 0.055 * (1 - t * 0.06), h - 0.30 + math.sin(TAU * t / 9 + 1) * 0.055 * (1 - t * 0.06), z) for t in range(11)]
                    pipe(b, pts, 0.006, "brass_old", 4, detail=True)
        else:
            box(b, -w / 2 - 0.02, w / 2 + 0.02, 0.18, h - 0.08, z - 0.018, z + 0.018, "tb_walnut", 0.005)
            for q in (0, PI):
                panelled(b, move(0, 0, z, yaw=q) @ move(0, 0, 0.018), w + 0.04, 0.22, h - 0.08, "tb_walnut", r, n=2)
            box(b, -w / 2 - 0.06, w / 2 + 0.06, h - 0.08, h - 0.03, z - 0.04, z + 0.04, "tb_walnut", 0.014, r=r, wear=0.6)
            for s in (-1, 1):
                box(b, s * (w / 2 + 0.01) - 0.035, s * (w / 2 + 0.01) + 0.035, 0, h, z - 0.032, z + 0.032, "tb_walnut", 0.01, r=r, wear=0.6)
    for s in (-1, 1):
        box(b, s * (w / 2 - 0.02) - 0.012, s * (w / 2 - 0.02) + 0.012, 0.26, 0.33, z0 + 0.03, z1 - 0.03, "st_iron" if style == "iron" else "tb_walnut", 0.003)
    # Springs, seen when it is stripped and from below.
    if state == "stripped" and not coarse(b):
        for k in range(12):
            z = z0 + 0.1 + (length - 0.2) * k / 11
            pipe(b, [(-w / 2 + 0.02, 0.31, z), (0, 0.29, z), (w / 2 - 0.02, 0.31, z)], 0.005, "nail_iron", 4, cap=False)
        for k in range(1, 6):
            x = -w / 2 + w * k / 6
            pipe(b, [(x, 0.305, z0 + 0.04), (x, 0.29, 0), (x, 0.305, z1 - 0.04)], 0.005, "nail_iron", 4, cap=False)
        # The mattress rolled up at the head, tied.
        pts = []
        for t in range(22):
            a = t * 0.62
            q = 0.07 + 0.0125 * t * 0.9
            pts.append((z0 + 0.42 + math.cos(a) * q, 0.60 + math.sin(a) * q))
        g = [[(x, y, z) for z, y in pts] for x in (-w / 2 + 0.05, w / 2 - 0.05)]
        cloth(b, g, "cl_white", tones=lambda i, j: (0.5, 0.4, 0.3, 0.25 if j % 2 else 0.05))
        lathe(b, [(0.0001, 0), (0.29, 0), (0.29, w - 0.12), (0.0001, w - 0.12)], "bed_linen", 14, m=move(-w / 2 + 0.06, 0.60, z0 + 0.42, roll=-PI / 2))
        return
    box(b, -w / 2 + 0.03, w / 2 - 0.03, 0.29, 0.33, z0 + 0.05, z1 - 0.05, "v_dark", skip="u")
    soft(b, move(0, 0.33, 0), w - 0.02, 0.17, length - 0.10, "bed_linen", r, e=0.05, crown=0.015, tone=(0.62, 0.56, 0.46, 0.15))
    top = 0.51
    pil = move(r.uniform(-0.04, 0.04), top - 0.01, z0 + 0.27, yaw=r.uniform(-0.12, 0.12), pitch=0.12)
    soft(b, pil, min(0.62, w * 0.72), 0.10, 0.36, "bed_linen", r, e=0.10, crown=0.05, dent=0.05 if state == "slept" else 0.0, tone=0.12)
    if state == "cot":
        cover = "cl_grey"
    # The blanket: over the edges, tucked at the foot, and thrown back.
    over = [(-w / 2 - 0.035, -0.23), (-w / 2 - 0.03, -0.10), (-w / 2 + 0.005, 0.004)]
    mid = 2 if coarse(b) else 8
    prof = over + [(-w / 2 + 0.06 + (w - 0.12) * k / mid, 0.012) for k in range(mid + 1)] + [(-x, y) for x, y in reversed(over)]
    ni = len(prof)
    s0 = r.uniform(0, 40)
    start = z0 + (0.52 if state != "slept" else 0.72)
    rows = 3 if coarse(b) else 11
    end = z1 - 0.055
    g = []
    for i, (x, y) in enumerate(prof):
        u = i / (ni - 1)
        col = []
        turn = (0.10 + 0.55 * u ** 1.6) if state == "slept" else 0.14
        z_top = start + (0.45 * u if state == "slept" else 0.0)
        # Folded over at its top edge: back toward the foot, then down the bed.
        lift = 0.05 if state == "slept" else 0.018
        col.append((x * 0.99, top + y + lift * 0.7, min(end - 0.1, z_top + turn)))
        col.append((x, top + y + lift, z_top + turn * 0.4))
        col.append((x, top + y + lift * 0.75, z_top - 0.012))
        col.append((x, top + y + 0.006, z_top + 0.015))
        for j in range(1, rows + 1):
            z = z_top + 0.03 + (end - z_top - 0.03) * j / rows
            f = noise.noise((x * 3.2 + s0, z * 2.6, 1.0)) * (0.05 if state == "slept" else 0.012) + noise.noise((x * 9 + s0, z * 7 + x * 6, 4.0)) * (0.022 if state == "slept" else 0.006)
            hem = 0.02 * math.sin(z * 11 + s0) if i in (0, ni - 1) else 0.0
            side = 0.018 * math.sin(z * 13 + s0 + i) if i < 2 or i > ni - 3 else 0.0
            col.append((x + math.copysign(abs(side), x), top + y + max(-0.006, f) + hem, z))
        g.append(col)
    band = {"cl_grey": "cl_white"}.get(cover, "cl_sand")
    looks = [cover] * (ni - 1)
    cloth(b, g, looks, tones=lambda i, j: (0.75, 0.68, 0.55, 0.55) if j in (rows, rows + 1) and band else (0.3, 0.24, 0.18, 0.12 + 0.3 * abs(noise.noise((i * 0.6, j * 0.5, s0)))))


@saf(dust=0.2, dirt=0.35, reach=0.4)
def wardrobe(b, w=1.3, d=0.56, h=2.05, wood="tb_walnut", state="ajar", mirror=True, seed=0):
    """A wardrobe, its back at -z: a cornice, panelled doors, a `mirror` on the
    left one. `state`: closed, ajar (the right door open 0.4 m past the front,
    clothes left behind), empty."""
    r = rng("wardrobe", seed)
    t = 0.028
    z0, z1 = -d / 2, d / 2 - 0.03
    if state == "closed":
        box(b, -w / 2, w / 2, 0.10, h - 0.09, z0, z1, wood, skip="fud")
    else:
        for s in (-1, 1):
            box(b, s * (w / 2 - t), s * w / 2, 0.10, h - 0.09, z0, z1, wood)
        box(b, -w / 2 + t, w / 2 - t, 0.10, h - 0.09, z0, z0 + 0.015, wood, tone=-0.3)
        box(b, -w / 2 + t, w / 2 - t, h - 0.12, h - 0.09, z0, z1, wood)
    box(b, -w / 2 - 0.015, w / 2 + 0.015, 0.0, 0.12, z0, z1 + 0.02, wood, 0.01, r=r, wear=0.9)
    for y, o in ((h - 0.09, 0.02), (h - 0.05, 0.05)):
        box(b, -w / 2 - o, w / 2 + o, y, y + 0.045, z0, z1 + 0.02 + o, wood, 0.012, r=r, wear=0.6)
    dw = w / 2 - 0.006
    for s in (-1, 1):
        a = 0.0
        if s > 0 and state != "closed":
            a = r.uniform(1.0, 1.7)
        m = move(s * (w / 2 - 0.003), 0.125, z1, yaw=s * a)
        lo, hi = 0.0, h - 0.225
        x0, x1 = sorted((-s * dw, 0.0))
        box(b, x0, x1, lo, hi, 0, 0.018, wood, 0.004, m=m, r=r, wear=0.4)
        c = m @ move((x0 + x1) / 2, 0, 0.018)
        if s < 0 and mirror:
            panelled(b, c, dw, lo, 0.42, wood, r, n=1)
            panelled(b, c, dw, 0.42, hi, wood, r, n=1, field=None)
            sheet(b, [(-dw / 2 + 0.05, 0.53), (dw / 2 - 0.05, 0.53), (dw / 2 - 0.05, hi - 0.09), (-dw / 2 + 0.05, hi - 0.09)], 0.006, "mirror", m=c)
        else:
            panelled(b, c, dw, lo, 0.62, wood, r, n=1)
            panelled(b, c, dw, 0.62, hi, wood, r, n=1)
        kx = (x0 + 0.045) if s > 0 else (x1 - 0.045)
        ball(b, (kx, 0.88, 0.055), 0.016, "brass_old", m=m, rings=4, sides=8, detail=True)
        pipe(b, [(kx, 0.88, 0.03), (kx, 0.88, 0.05)], 0.006, "brass_old", 5, m=m, detail=True)
    if state != "closed" and not coarse(b):
        pipe(b, [(-w / 2 + t, h - 0.28, -0.02), (w / 2 - t, h - 0.28, -0.02)], 0.012, "brass_old", 6)
        for k in range(5 if state == "ajar" else 1):
            x = w * (0.06 + 0.085 * k) + r.uniform(-0.02, 0.02)
            m = move(x, h - 0.32, -0.02, yaw=PI / 2 + r.uniform(-0.2, 0.2))
            pipe(b, [(-0.18, -0.07, 0), (0, 0.0, 0), (0.18, -0.07, 0), (-0.18, -0.07, 0)], 0.004, "tb_bare", 4, m=m, detail=True)
            if state == "ajar" and k != 2:
                ln = r.uniform(0.6, 1.1)
                for q in (-1, 1):
                    g = [[(sx, y0, q * 0.012), (sx * 1.02, -ln * 0.5, q * (0.03 + 0.02 * math.sin(sx * 20))), (sx * 1.08, -ln, q * (0.035 + 0.02 * math.sin(sx * 20)))] for sx, y0 in ((-0.2, -0.09), (-0.08, -0.03), (0.08, -0.03), (0.2, -0.09))]
                    cloth(b, g if q > 0 else g[::-1], ("cl_white", "cl_rust", "cl_blue", "cl_sand", "cl_black")[(k + seed) % 5], m=m)
        box(b, 0.10, 0.44, 0.12, 0.26, -0.15, 0.12, "card", 0.005)


@saf(dust=0.2, dirt=0.3, reach=0.35)
def bedside(b, w=0.46, d=0.38, h=0.62, lamp=True, wood="tb_walnut", seed=0):
    """A bedside cabinet: a drawer left open, a lamp with a cloth shade, a
    book, a glass of water, a stopped alarm clock."""
    r = rng("bedside", seed)
    m = move()
    box(b, -w / 2, w / 2, 0.08, h - 0.03, -d / 2, d / 2 - 0.02, wood)
    panelled(b, move(0, 0, d / 2 - 0.02), w, 0.08, h - 0.20, wood, r, n=1, stile=0.05)
    drawer(b, move(0, 0, d / 2 - 0.02), -w / 2 + 0.015, w / 2 - 0.015, h - 0.18, h - 0.045, wood, r, out=r.choice((0.0, 0.14, 0.2)))
    box(b, -w / 2 - 0.015, w / 2 + 0.015, h - 0.03, h, -d / 2, d / 2 + 0.01, wood, 0.008, r=r, wear=0.9)
    for s in (-1, 1):
        for q in (-1, 1):
            leg(b, m @ move(s * (w / 2 - 0.03), 0, q * (d / 2 - 0.04)), 0.08, wood, 0.9, square=True)
    if lamp:
        lm = move(-0.09, h, -0.05)
        lathe(b, [(0.06, 0), (0.065, 0.015), (0.03, 0.03), (0.055, 0.10), (0.05, 0.16), (0.014, 0.20), (0.012, 0.26)], r.choice(("gl_teal", "gl_blue", "gl_white")), 12, m=lm)
        lathe(b, [(0.12, 0.23), (0.075, 0.40)], "cl_sand", 14, m=lm, cap=False)
        ball(b, (0, 0.30, 0), 0.03, "gl_lantern", m=lm, rings=4, sides=7, detail=True)
    box(b, -0.06, 0.06, 0, 0.028, -0.085, 0.085, r.choice(BOOKS), 0.003, m=move(0.11, h, 0.03, yaw=r.uniform(-0.6, 0.6)))
    lathe(b, [(0.026, 0), (0.03, 0.09)], "glass_shop", 9, m=move(0.13, h, -0.12), detail=True)


@saf(dust=0.15, dirt=0.3, reach=0.35)
def dresser(b, w=1.05, d=0.48, h=0.92, look="tb_walnut", mirror=True, drawers=3, open_at=1, seed=0):
    """A chest of drawers, one pulled out; with `mirror`, a swing glass on top
    (1.65 m). In st_green or st_grey it is an office's plan chest."""
    r = rng("dresser", seed)
    box(b, -w / 2 + 0.01, w / 2 - 0.01, 0.10, h - 0.035, -d / 2, d / 2 - 0.02, look, 0.004)
    for s in (-1, 1):
        panelled(b, move(s * (w / 2 - 0.01), 0, -0.01, yaw=s * PI / 2), d - 0.02, 0.10, h - 0.04, look, r, n=1)
        for q in (-1, 1):
            leg(b, move(s * (w / 2 - 0.045), 0, q * (d / 2 - 0.05)), 0.10, look, 1.3, square=True)
    box(b, -w / 2 - 0.015, w / 2 + 0.015, h - 0.035, h, -d / 2, d / 2 + 0.015, "stone_pale" if mirror else look, 0.010, r=r, wear=0.8)
    for k in range(drawers):
        y0 = 0.115 + (h - 0.165) * k / drawers
        y1 = 0.115 + (h - 0.165) * (k + 1) / drawers - 0.014
        cols = 2 if k == drawers - 1 else 1
        for c in range(cols):
            x0 = -w / 2 + 0.03 + (w - 0.06) * c / cols
            drawer(b, move(0, 0, d / 2 - 0.02), x0 + 0.004, x0 + (w - 0.06) / cols - 0.004, y0, y1, look, r, out=0.2 if k == open_at and c == 0 else 0.0)
    if mirror:
        for s in (-1, 1):
            pipe(b, [(s * w * 0.32, h, -d / 2 + 0.10), (s * w * 0.32, h + 0.42, -d / 2 + 0.10)], 0.016, look, 7)
        mm = move(0, h + 0.38, -d / 2 + 0.10, pitch=0.10)
        q = [(math.cos(TAU * k / 20) * w * 0.29, math.sin(TAU * k / 20) * 0.33) for k in range(20)]
        K.slab(b, [(x * 1.12, y * 1.10) for x, y in q], -0.02, 0.012, look, m=mm, back=True, smooth_rim=True)
        sheet(b, q, 0.014, "mirror", m=mm)
        lathe(b, [(0.03, 0), (0.035, 0.06), (0.012, 0.09), (0.014, 0.11), (0.0001, 0.115)], "gl_blue", 9, m=move(w * 0.36, h, 0.05))
        box(b, -0.09, 0.09, 0, 0.05, -0.05, 0.05, "tb_red", 0.006, m=move(-w * 0.3, h, 0.08, yaw=0.3))


@saf(dust=0.1, dirt=0.2, reach=0.3)
def washbasin(b, w=0.56, mirror=True, towel=True, seed=0):
    """A hotel basin on its pedestal against a wall (z = 0): a tiled splash,
    a mirror, a shelf, a towel on its ring. 1.8 m high."""
    r = rng("basin", seed)
    lathe(b, [(0.12, 0), (0.13, 0.03), (0.08, 0.10), (0.07, 0.55), (0.12, 0.70)], "ceramic", 14, m=move(0, 0, 0.20))
    k = w / 0.56
    lathe(b, [(0.09, 0.64), (0.20, 0.72), (0.255, 0.80), (0.265, 0.84), (0.245, 0.845), (0.215, 0.80), (0.12, 0.735), (0.0001, 0.725)], "ceramic", 20, m=move(0, 0, 0.255) @ K.Matrix.Diagonal((1.1 * k, 1, 0.9, 1)))
    box(b, -0.24 * k, 0.24 * k, 0.77, 0.86, 0.0, 0.10, "ceramic", 0.02)
    lathe(b, [(0.018, 0.726), (0.0001, 0.7265)], "v_dark", 8, m=move(0, 0.004, 0.25), detail=True, cap=False)
    for s in (-1, 1):
        lathe(b, [(0.018, 0), (0.014, 0.04), (0.026, 0.05), (0.026, 0.06), (0.0001, 0.066)], "brass_old", 8, m=move(s * 0.09, 0.86, 0.05))
    pipe(b, [(0, 0.86, 0.05), (0, 0.95, 0.055), (0, 0.98, 0.09), (0, 0.95, 0.14)], 0.011, "brass_old", 7)
    sheet(b, [(-w * 0.62, 0.86), (w * 0.62, 0.86), (w * 0.62, 1.28), (-w * 0.62, 1.28)], 0.012, "glaze_white")
    K.rim(b, [(-w * 0.62, 0.86), (w * 0.62, 0.86), (w * 0.62, 1.28), (-w * 0.62, 1.28)], 0, 0.012, "gl_white")
    box(b, -w * 0.63, w * 0.63, 1.28, 1.31, 0, 0.018, "gl_teal", 0.004)
    if mirror:
        for x0, x1, y0, y1 in ((-0.24, 0.24, 1.40, 1.43), (-0.24, 0.24, 1.82, 1.85), (-0.24, -0.21, 1.43, 1.82), (0.21, 0.24, 1.43, 1.82)):
            box(b, x0, x1, y0, y1, 0, 0.025, "tb_white", 0.005, r=r, wear=0.8)
        sheet(b, [(-0.21, 1.43), (0.21, 1.43), (0.21, 1.82), (-0.21, 1.82)], 0.012, "mirror")
        box(b, -0.24, 0.24, 1.345, 1.355, 0, 0.11, "glass_shop")
        lathe(b, [(0.026, 0), (0.03, 0.09)], "gl_white", 9, m=move(-0.13, 1.355, 0.06), detail=True)
        pipe(b, [(-0.13, 1.37, 0.06), (-0.115, 1.50, 0.05)], 0.005, "plastic_red", 4, detail=True)
    if towel:
        x = w * 0.62 + 0.14
        pipe(b, [(x - 0.12, 1.12, 0.01), (x - 0.12, 1.12, 0.07), (x + 0.12, 1.12, 0.07), (x + 0.12, 1.12, 0.01)], 0.007, "v_chrome", 6)
        g = [[(x - 0.10 + 0.05 * i, y, z + 0.012 * math.sin(i * 2.4) * (y < 1.1)) for y, z in ((0.80, 0.05), (1.0, 0.055), (1.125, 0.06), (1.131, 0.07), (1.125, 0.08), (0.9, 0.09), (0.64, 0.095))] for i in range(5)]
        cloth(b, [list(c) for c in g[::-1]], "cl_white", tones=lambda i, j: (0.12, 0.30, 0.45, 0.8) if j == 5 else 0.0)


@saf(dust=0.35, dirt=0.0, reach=0.2, ground=False, drift=0.06)
def tile_floor(b, w=4.0, d=3.0, look="cement_tile", border="zellige", band=0.24, broken=0.5, seed=0):
    """A tiled floor laid on another, 1.2 cm thick, centred on its origin: a
    field, a `border` band between dark strips, tiles gone or cracked in a few
    spots (`broken`). Lay one per room; it needs no collision."""
    r = rng("floor", seed)
    t = 0.012
    hx, hz = w / 2, d / 2
    flat = move(pitch=-PI / 2)
    size = 0.2
    holes = []
    ix, iz = hx - band - 0.06, hz - band - 0.06
    if not coarse(b):
        for _ in range(round(w * d * 0.12 * broken)):
            cx, cz = round(r.uniform(-ix + 0.4, ix - 0.4) / size) * size, round(r.uniform(-iz + 0.4, iz - 0.4) / size) * size
            if any(abs(cx - q[0]) < 0.7 and abs(cz - q[1]) < 0.7 for q in holes):
                continue
            nx, nz = r.randint(1, 2), r.randint(1, 2)
            holes.append((cx, cz, nx * size, nz * size))
    outs = [[(x, z), (x + p, z), (x + p, z + q), (x, z + q)] for x, z, p, q in holes]
    sheet(b, [(-ix, -iz), (ix, -iz), (ix, iz), (-ix, iz)], t, look, outs, m=flat, grid=0.0 if coarse(b) else 0.7, tone=lambda x, y: -0.10 - 0.16 * noise.noise((x * 0.9, y * 0.9, seed)))
    for q in outs:
        K.rim(b, q, 0.002, t, "clay_pale", inward=True, m=flat)
        sheet(b, q, 0.002, "stone_worn", m=flat, tone=-0.25)
        x, z = q[0]
        for _ in range(3):
            k = r.uniform(0.03, 0.08)
            mm = flat @ move(x + r.uniform(0, 0.3), z + r.uniform(-0.05, 0.3), t + 0.004, roll=r.random() * 6, pitch=r.uniform(-0.05, 0.05))
            K.slab(b, [(-k, -k * 0.7), (k * 0.8, -k), (k * 0.4, k * 0.9)], 0, 0.009, look, m=mm, detail=True)
    for i0, i1, lk in ((0.0, 0.03, "gl_blue"), (0.03, 0.03 + band, border), (0.03 + band, 0.06 + band, "gl_blue")):
        o = [(-hx + i0, -hz + i0), (hx - i0, -hz + i0), (hx - i0, hz - i0), (-hx + i0, hz - i0)]
        n = [(-hx + i1, -hz + i1), (hx - i1, -hz + i1), (hx - i1, hz - i1), (-hx + i1, hz - i1)]
        v = [(x, y, t) for x, y in o + n]
        add(b, lk, v, [(k, (k + 1) % 4, 4 + (k + 1) % 4, 4 + k) for k in range(4)], m=flat)


# --- The tea house -------------------------------------------------------------------------
@saf(dust=0.15, dirt=0.35, reach=0.4)
def tea_counter(b, w=3.0, d=1.6, h=2.1, wood="tb_blue", trim="tb_white", tile="glaze_teal", seed=0):
    """The tea house's counter (front, +z): tiled, with a stone top, a samovar,
    trays of glasses and pots, before shelves of tins and jars on a boarded
    wall `h` high; behind that a bench with cushions faces -z."""
    r = rng("teacounter", seed)
    z1 = d / 2 - 0.04
    cd = 0.55
    zc = z1 - cd / 2
    box(b, -w / 2 + 0.03, w / 2 - 0.03, 0.0, 1.0, z1 - cd, z1, wood, tone=-0.1)
    for mm, ln in ((move(0, 0, z1), w - 0.06), (move(-w / 2 + 0.03, 0, zc, yaw=-PI / 2), cd), (move(w / 2 - 0.03, 0, zc, yaw=PI / 2), cd)):
        panelled(b, mm, ln, 0.0, 1.0, wood, r, n=max(1, round(ln / 0.72)), inlay=tile, wear=0.9)
    # A star in each tiled bay.
    n = max(1, round((w - 0.06) / 0.72))
    for k in range(0 if coarse(b) else n):
        x = -w / 2 + 0.03 + (w - 0.06) * (k + 0.5) / n
        for turn in (0, PI / 4):
            q = 0.13
            sheet(b, [(math.cos(PI / 4 + turn + PI / 2 * i) * q, math.sin(PI / 4 + turn + PI / 2 * i) * q) for i in range(4)], 0.009 + turn * 0.002, "gl_white" if not turn else "gl_saffron", m=move(x, 0.52, z1))
    box(b, -w / 2, w / 2, 1.0, 1.045, z1 - cd - 0.02, d / 2, "stone_pale", 0.014, r=r, wear=0.9)
    y = 1.045
    ST.samovar(b, move(-w / 2 + 0.36, y, zc - 0.04, yaw=0.3), 0.95)
    for c, (x, z) in enumerate(((-0.22, 0.05), (0.42, 0.0))):
        t = move(x, y, zc + z, yaw=r.random() * 3)
        lathe(b, [(0.19, 0), (0.21, 0.018), (0.195, 0.012), (0.0001, 0.010)], ("brass_bright", "alu")[c], 20, m=t)
        for k in range(7):
            a = TAU * k / 6
            q = 0.13 if k < 6 else 0
            if c == 0 and k == 6:
                SK.teapot(b, t @ move(0, 0.01, 0), r, "brass_old", 0.95)
            else:
                gm = t @ move(math.cos(a) * q, 0.01, math.sin(a) * q)
                lathe(b, [(0.02, 0), (0.025, 0.02), (0.019, 0.04), (0.029, 0.08)], ("gl_teal", "gl_saffron", "gl_white")[k % 3], 8, m=gm, detail=True)
    for k in range(3):
        SK.teapot(b, move(0.85 + 0.2 * k, y, zc - 0.12 + 0.1 * (k % 2), yaw=r.random() * 6), r, ("brass_old", "alu", "enamel")[k], r.uniform(0.85, 1.05))
    lathe(b, [(0.07, 0), (0.09, 0.05), (0.088, 0.055), (0.06, 0.02), (0.0001, 0.02)], "gl_white", 12, m=move(0.02, y, zc + 0.19))
    SK.heap(b, move(0.02, y + 0.04, zc + 0.19), r, 0.09, 0.09, 0.012, "sp_salt", 0.012, rise=0.01) if not coarse(b) else None
    # The wall: boards with a rail, shelves facing the counter.
    zb = -0.06
    m = move(0, 0, zb)
    k = max(4, round(w / 0.17))
    for i in range(k):
        a = -w / 2 + w * i / k
        box(b, a + 0.001, a + w / k - 0.001, 0, h - 0.05, -0.016, 0.016, wood, 0.004, m=m, r=r, wear=0.5, tone=vary(r, 0.07))
    box(b, -w / 2 - 0.03, w / 2 + 0.03, h - 0.06, h, zb - 0.06, zb + 0.24, trim, 0.012, r=r, wear=0.8)
    for s in (-1, 1):
        box(b, s * (w / 2 - 0.03), s * w / 2, 0, h - 0.05, zb - 0.03, zb + 0.20, trim, 0.008, r=r, wear=0.8)
    for y0, y1 in ((1.16, 1.42), (1.45, 1.72), (1.75, 2.0)):
        box(b, -w / 2 + 0.03, w / 2 - 0.03, y0 - 0.022, y0, zb + 0.016, zb + 0.19, trim, 0.005, r=r, wear=0.8)
        stock(b, move(0, y0, zb + 0.02), r, w - 0.08, min(y1, h - 0.07) - y0, 0.16, "tea")
    # The bench on its far side.
    bm = move(0, 0, zb - 0.02, yaw=PI)
    bd = d / 2 - 0.10
    case(b, bm @ move(0, 0, bd / 2), w, bd - 0.05, 0, 0.38, wood, r, "flr", n=4, wear=0.9)
    box(b, -w / 2 - 0.02, w / 2 + 0.02, 0.38, 0.42, 0.0, bd, trim, 0.008, m=bm, r=r, wear=1.0)
    for i in range(4):
        c = -w / 2 + w * (i + 0.5) / 4
        soft(b, bm @ move(c, 0.42, bd / 2 + 0.03), w / 4 - 0.02, 0.09, bd - 0.10, ("cushion_red", "cushion_saffron", "cushion_teal")[(i + seed) % 3], r, e=0.04, crown=0.025, dent=r.choice((0, 0.03)))
    panelled(b, bm, w - 0.04, 0.55, h - 0.10, wood, r, n=4, field="raised")
    if not coarse(b):
        frame_on(b, bm @ move(-w / 4 + w / 8, 1.45, 0.018), "poster_concert", 0.34, r, "brass_old")
        frame_on(b, bm @ move(w * 0.375, 1.45, 0.018), "poster_travel", 0.34, r, "brass_old")


TINS = ("gl_teal", "brass_old", "gl_saffron", "book_red", "st_green", "gl_white", "gl_blue", "alu", "clay")
JARS = ("sp_mint", "sp_cumin", "sp_paprika", "sp_salt", "sp_turmeric", "sp_saffron", "sp_sumac", "sp_indigo")
BOLTS = ("cl_red", "cl_saffron", "cl_blue", "cl_teal", "cl_plum", "cl_sand", "cl_green", "cl_pink", "cl_rust", "cl_white")


def stock(b, m, r, w, gap, d, kind="grocer", gone=0.12):
    """Fills one shelf `w` wide (centred), `gap` high and `d` deep from z = 0
    out. `kind`: tea, spice, grocer, cloth, bread, pots, files."""
    x = -w / 2 + 0.02
    end = w / 2 - 0.02
    if coarse(b):
        while x < end - 0.1:
            t = min(r.uniform(0.3, 0.6), end - x)
            if r.random() > gone:
                look = {"cloth": BOLTS, "bread": ("bread", "bread_dark"), "files": BOOKS, "spice": JARS}.get(kind, TINS)
                box(b, x, x + t - 0.03, 0, gap * r.uniform(0.5, 0.85), d * 0.15, d * 0.9, r.choice(look), m=m, skip="db")
            x += t
        return
    while x < end - 0.05:
        if r.random() < gone:
            x += r.uniform(0.12, 0.32)
            continue
        if kind == "cloth":
            # A pile of folded lengths, or bolts stood on end.
            t = min(r.uniform(0.34, 0.48), end - x)
            if t < 0.2:
                break
            y, top = 0.0, gap * r.uniform(0.5, 0.92)
            while y < top:
                q = r.uniform(0.045, 0.085)
                look = r.choice(BOLTS)
                mm = m @ move(x + t / 2 + r.uniform(-0.01, 0.01), y, d / 2, yaw=r.uniform(-0.012, 0.012))
                hw, hd = t / 2 - r.uniform(0.004, 0.014), d / 2 - r.uniform(0.01, 0.025)
                e = q * 0.35
                v = [(-hw, 0, -hd), (-hw, q, -hd), (-hw, q, hd - e), (-hw, q * 0.75, hd - e * 0.3), (-hw, q * 0.25, hd - e * 0.3), (-hw, 0, hd - e)]
                n = len(v)
                v += [(-p[0], p[1], p[2]) for p in v]
                add(b, look, v, [(i, i + 1, n + i + 1, n + i) for i in range(1, n - 1)] + [tuple(reversed(range(n))), tuple(range(n, 2 * n))], color=("tone", [K._tone(vary(r, 0.12))] * len(v)), m=mm)
                y += q + 0.002
            x += t + 0.02
        elif kind == "bread":
            q = r.uniform(0.11, 0.14)
            if x + 2 * q > end:
                break
            for k in range(r.randint(1, 3)):
                loaf(b, m @ move(x + q + r.uniform(-0.01, 0.01), k * 0.052, d * 0.52, yaw=r.random() * 6, pitch=r.uniform(-0.06, 0.06)), r, q)
            x += 2 * q + 0.015
        elif kind == "files":
            t = r.uniform(0.03, 0.075)
            hh = min(gap - 0.02, r.uniform(0.24, 0.31))
            lean = r.uniform(0.05, 0.2) if r.random() < 0.12 else 0.0
            box(b, 0, t, 0, hh, 0.01, d - r.uniform(0.01, 0.05), r.choice(BOOKS), 0.003, m=m @ move(x + 0.02 * (lean > 0), 0, 0, roll=lean), tone=vary(r, 0.14), skip="b")
            if t > 0.045:
                box(b, t * 0.25, t * 0.75, hh * 0.55, hh * 0.8, d - 0.011, d - 0.008, "paper", m=m @ move(x, 0, 0), detail=True)
            x += t + 0.004 + (0.06 if lean else 0)
        elif kind == "pots":
            s = min(gap / 0.56, d / 0.42) * r.uniform(0.75, 0.98)
            k = r.choice(("jar", "vase", "tagine", "bowl", "jar"))
            q = max(p for p, _y in SK.POTS[k]) * s
            if x + 2 * q > end:
                break
            SK.pot(b, k, m @ move(x + q, 0, d * 0.5), r, size=s)
            if k == "bowl":
                for j in range(1, 4):
                    SK.pot(b, k, m @ move(x + q, j * 0.045 * s, d * 0.5), r, size=s)
            x += 2 * q + 0.02
        else:
            hh = gap * r.uniform(0.55, 0.92)
            form = r.random()
            jar = 0.62 if kind == "spice" else (0.45 if kind == "tea" else 0.2)
            if form < jar:
                q = min(d * 0.46, hh * r.uniform(0.30, 0.42))
                if x + 2 * q > end:
                    break
                mm = m @ move(x + q, 0, d * 0.52)
                look = r.choice(JARS)
                full = r.uniform(0.5, 0.82)
                lathe(b, [(q * 0.97, 0), (q, hh * full)], look, 8, m=mm, cap=False, tone=vary(r, 0.1))
                lathe(b, [(q, hh * full), (q, hh * 0.80), (q * 0.72, hh * 0.86)], "gl_white", 8, m=mm, cap=False)
                lathe(b, [(q * 0.80, hh * 0.86), (q * 0.80, hh * 0.95), (0.0001, hh)], r.choice(("brass_old", "tb_dark", "v_chrome")), 8, m=mm, cap=False)
                if r.random() < 0.7:
                    box(b, -q * 0.5, q * 0.5, hh * 0.22, hh * 0.46, q * 0.93, q * 1.0, "paper", m=mm, detail=True)
                x += 2 * q + 0.015
            elif form < jar + 0.25:
                q = min(d * 0.45, r.uniform(0.035, 0.055))
                n = r.randint(2, 4)
                look = r.choice(TINS)
                hh = min(gap * 0.92, r.uniform(0.11, 0.17))
                up = 2 if hh * 2.05 < gap and r.random() < 0.6 else 1
                for i in range(n):
                    if x + 2 * q > end:
                        break
                    for j in range(up if i < n - 1 or up == 1 else 1):
                        mm = m @ move(x + q, j * (hh + 0.002), d * 0.6 + r.uniform(-0.01, 0.01))
                        lathe(b, [(q, 0), (q, hh), (q, hh), (0.0001, hh * 0.985)], look, 7, m=mm, cap=False)
                        lathe(b, [(q * 1.012, hh * 0.25), (q * 1.012, hh * 0.72)], "paper" if look != "gl_white" else "book_red", 7, m=mm, cap=False, detail=True)
                    x += 2 * q + 0.006
            else:
                t = min(r.uniform(0.10, 0.24), end - x)
                if t < 0.06:
                    break
                look = r.choice(("card", "paper", "book_red", "ledger", "gl_saffron", "st_green", "plastic_white", "book_green"))
                q = r.randint(1, 3)
                for j in range(q):
                    box(b, x, x + t - 0.004, hh * j / q + 0.002, hh * (j + 1) / q - 0.002, d * r.uniform(0.1, 0.2), d * r.uniform(0.86, 0.97), look, 0.003, m=m, tone=vary(r, 0.1), skip="b")
                    if t > 0.12:
                        box(b, x + t * 0.2, x + t * 0.8, hh * (j + 0.3) / q, hh * (j + 0.7) / q, d * 0.968, d * 0.974, "paper" if look != "paper" else "book_red", m=m, detail=True)
                x += t + 0.012


def loaf(b, m, r, q=0.13, long=False):
    """A flat round loaf, scored; or a `long` one."""
    look = r.choice(("bread", "bread", "bread_dark"))
    if long:
        n = 7
        pts = [(0, 0.03, -0.24 + 0.48 * i / (n - 1)) for i in range(n)]
        pipe(b, pts, 0.036, look, 8, m=m, ends=[0.3, 0.8, 1.0, 1.05, 1.0, 0.8, 0.3], tone=vary(r, 0.14))
        for i in range(4):
            box(b, -0.02, 0.02, 0.0655, 0.068, -0.012, 0.012, "sp_salt", m=m @ move(0, 0, -0.14 + 0.09 * i, yaw=0.6), detail=True)
        return
    lathe(b, [(q * 0.82, 0), (q, 0.015), (q * 0.97, 0.034), (q * 0.75, 0.05), (q * 0.35, 0.056), (0.0001, 0.055)], look, 10, m=m, tone=vary(r, 0.16), wobble=0.05, r=r, cap=False)
    lathe(b, [(q * 0.42, 0.0565), (0.0001, 0.0585)], "bread_dark", 7, m=m, cap=False, detail=True)


# --- The police post ------------------------------------------------------------------------
@saf(dust=0.2, dirt=0.4, reach=0.45)
def police_desk(b, w=5.0, d=1.8, h=2.1, look="tb_green", trim="tb_white", seed=0):
    """The charge desk: a counter with a stone top (1.05 m) along x, a screen
    down its middle to `h` with a barred hatch, notices and faces on both
    sides, a bench before each long side."""
    r = rng("charge", seed)
    cw = 0.84
    case(b, None, w, cw, 0, 1.0, look, r, "fblr", n=max(3, round(w / 0.8)), wear=0.9)
    box(b, -w / 2 - 0.02, w / 2 + 0.02, 1.0, 1.045, -cw / 2 - 0.05, cw / 2 + 0.05, "stone_pale", 0.014, r=r, wear=1.0)
    y0, y1 = 1.045, h
    n = max(3, round(w / 0.95))
    xs = [-w / 2 + 0.04 + (w - 0.08) * k / n for k in range(n + 1)]
    hatch = n // 2
    for x in xs:
        box(b, x - 0.035, x + 0.035, y0, y1 - 0.03, -0.045, 0.045, trim, 0.008, r=r, wear=0.8)
    box(b, -w / 2, w / 2, y1 - 0.09, y1, -0.055, 0.055, trim, 0.010, r=r, wear=0.8)
    box(b, -w / 2, w / 2, y0, y0 + 0.06, -0.045, 0.045, trim, 0.008, r=r, wear=0.9)
    for k in range(n):
        a, c = xs[k] + 0.035, xs[k + 1] - 0.035
        if k == hatch:
            # The hatch: a sliding board half down, bars over it.
            box(b, a, c, y0 + 0.44, y1 - 0.09, -0.012, 0.012, look, 0.004, r=r, wear=0.8)
            box(b, a, c, y0 + 0.42, y0 + 0.46, -0.03, 0.03, trim, 0.006, r=r, wear=1.0)
            for i in range(1, 9):
                x = a + (c - a) * i / 9
                pipe(b, [(x, y0 + 0.06, 0), (x, y0 + 0.44, 0)], 0.008, "st_iron", 5)
            for q in (0, PI):
                decal(b, "sign_police", 0.62, move((a + c) / 2, y1 - 0.22, 0, yaw=q), z=0.02)
            continue
        box(b, a, c, y0 + 0.06, y1 - 0.09, -0.012, 0.012, "card", tone=0.1)
        for q in (0, PI):
            mm = move((a + c) / 2, (y0 + y1) / 2 - 0.02, 0, yaw=q)
            notices(b, mm @ move(0, 0, 0.012), r, c - a - 0.05, y1 - y0 - 0.22, big=(k + (q > 0)) % 3 == 0)
    # What is on it.
    y = y0
    open_book(b, move(-1.35, y, 0.25, yaw=0.1), look="ledger")
    telephone(b, move(1.45, y, 0.24, yaw=0.4), r, off=True)
    telephone(b, move(-1.75, y, -0.24, yaw=PI - 0.2), r, "plastic_red") if w > 4 else None
    desk_lamp(b, move(0.75, y, 0.26))
    papers(b, move(0.15, y, 0.28), r, 6)
    papers(b, move(-0.7, y, -0.26), r, 5)
    lathe(b, [(0.035, 0), (0.04, 0.09), (0.036, 0.088), (0.033, 0.01)], "enamel", 10, m=move(-0.9, y, 0.30))
    box(b, -0.16, 0.16, 0, 0.09, -0.12, 0.12, "card", 0.004, m=move(1.1, y, -0.24, yaw=0.2))
    # A cap left behind.
    cap = move(1.9, y, 0.22, yaw=0.5)
    lathe(b, [(0.092, 0), (0.096, 0.05), (0.125, 0.085), (0.118, 0.10), (0.0001, 0.105)], "cl_blue", 16, m=cap)
    lathe(b, [(0.0965, 0.008), (0.0985, 0.045)], "v_dark", 16, m=cap, cap=False)
    add(b, "v_dark", [(math.cos(a) * q, yy, math.sin(a) * q) for a in (0.5, 0.95, 1.4, 1.74, 2.2, 2.64) for q, yy in ((0.095, 0.012), (0.155, -0.002 + 0.004))], [(i * 2, i * 2 + 2, i * 2 + 3, i * 2 + 1) for i in range(5)] + [(i * 2 + 1, i * 2 + 3, i * 2 + 2, i * 2) for i in range(5)], m=cap)
    for s in (-1, 1):
        for x in ((-w * 0.27, w * 0.27) if w > 3.6 else (0.0,)):
            bench_shape(b, move(x, 0, s * (d / 2 - 0.16), yaw=0 if s > 0 else PI), r, w=min(1.7, w * 0.36), d=0.30)


def bench_shape(b, m, r, w=1.6, d=0.32, h=0.44, look="tb_bare"):
    for k in range(2):
        z0 = -d / 2 + d * k / 2
        box(b, -w / 2, w / 2, h - 0.035, h, z0 + 0.004, z0 + d / 2 - 0.004, look, 0.006, m=m, r=r, wear=1.0, tone=vary(r, 0.1))
    for s in (-1, 1):
        x = s * (w / 2 - 0.16)
        pipe(b, [(x, 0, -d / 2 + 0.02), (x, h - 0.04, -d / 2 + 0.05), (x, h - 0.04, d / 2 - 0.05), (x, 0, d / 2 - 0.02)], 0.014, "st_iron", 6, m=m)
    pipe(b, [(-w / 2 + 0.16, h * 0.42, 0), (w / 2 - 0.16, h * 0.42, 0)], 0.010, "st_iron", 5, m=m)


def notices(b, m, r, w, h, big=False):
    """Papers pinned to a board w x h, centred on `m`, some curling."""
    if coarse(b):
        decal(b, "board_notices", w * 0.9, m, z=0.004, h=h * 0.9, detail=False)
        return
    if big:
        ratio = K.PICTURES["atlas"]["board_notices"][4]
        ww = min(w * 0.96, h * 0.96 * ratio)
        decal(b, "board_notices", ww, m, z=0.004, detail=False)
        return
    names = ("poster_notice", "paper_0", "paper_1", "paper_2", "poster_vote", "plate_danger", "poster_notice")
    x = -w / 2
    while x < w / 2 - 0.12:
        pw = r.uniform(0.16, 0.24)
        ph = min(pw * r.uniform(1.2, 1.45), h)
        y = r.uniform(-h / 2 + ph / 2, h / 2 - ph / 2)
        if x + pw > w / 2:
            break
        cu, side = r.uniform(0.004, 0.03), r.choice((-1, 1))
        kind = r.random()
        c = x + pw / 2
        mm = m @ move(c, y, 0.004, roll=r.uniform(-0.07, 0.07))
        g = [[((i / 2 - 0.5) * pw, ph / 2 - ph * j / 3, 0.002 + cu * (j / 3) ** 2 * (1 if side * (i - 1) >= 0 else 0.3)) for j in range(4)] for i in range(3)]
        if kind < 0.6:
            picture(b, r.choice(names), g, m=mm, detail=True)
        else:
            v = [p for q in g for p in q]
            add(b, r.choice(("paper", "paper", "card", "cl_pink")), v, [(i * 4 + j, i * 4 + j + 1, (i + 1) * 4 + j + 1, (i + 1) * 4 + j) for i in range(2) for j in range(3)], True, m=mm, detail=True)
            for k in range(6):
                q = ph * (0.36 - 0.115 * k)
                box(b, -pw * 0.38, pw * r.uniform(0.0, 0.38), q, q + 0.005, cu + 0.004, cu + 0.0045, "ledger", m=mm, detail=True)
        ball(b, (0, ph / 2 - 0.012, 0.008), 0.006, r.choice(("plastic_red", "brass_old", "plastic_blue")), m=mm, rings=3, sides=6, detail=True)
        x += pw + r.uniform(0.01, 0.06)


@saf(dust=0.1, dirt=0.0, ground=False, reach=0.2)
def notice_board(b, w=1.5, h=0.95, look="tb_dark", seed=0):
    """A framed cork board on a wall (z = 0, centred), full of papers."""
    r = rng("board", seed)
    box(b, -w / 2, w / 2, -h / 2, h / 2, 0, 0.012, "card", skip="b")
    for x0, x1, y0, y1 in ((-w / 2, w / 2, h / 2 - 0.045, h / 2), (-w / 2, w / 2, -h / 2, -h / 2 + 0.045), (-w / 2, -w / 2 + 0.045, -h / 2 + 0.045, h / 2 - 0.045), (w / 2 - 0.045, w / 2, -h / 2 + 0.045, h / 2 - 0.045)):
        box(b, x0, x1, y0, y1, 0, 0.032, look, 0.007, r=r, wear=0.7, skip="b")
    for k in range(2):
        notices(b, move(0, (0.5 - k) * (h - 0.12) / 2 - 0.0, 0.012), r, w - 0.14, (h - 0.12) / 2)


@saf(dust=0.2, dirt=0.45, reach=0.4)
def lockers(b, w=2.6, d=2.0, h=2.1, look="st_green", seed=0):
    """Two banks of steel lockers back to back, `h` high, some hanging open
    and emptied, a changing bench before each bank."""
    r = rng("lockers", seed)
    dp = 0.46
    n = max(2, round(w / 0.33))
    lw = w / n
    for s in (0, PI):
        m = move(yaw=s)
        box(b, -w / 2 + 0.02, w / 2 - 0.02, 0, 0.10, 0.0, dp - 0.05, "v_dark", m=m, skip="b")
        opened = {k for k in range(n) if r.random() < 0.25}
        box(b, -w / 2, w / 2, 0.10, 0.12, 0, dp, look, m=m)
        box(b, -w / 2, w / 2, h - 0.02, h, 0, dp + 0.01, look, 0.004, m=m)
        box(b, -w / 2, w / 2, 0.12, h - 0.02, 0, 0.012, look, m=m, tone=-0.35)
        for k in range(n + 1):
            x = -w / 2 + lw * k
            a, c = max(-w / 2, x - 0.008), min(w / 2, x + 0.008)
            box(b, a, c, 0.12, h - 0.02, 0, dp, look, m=m)
        for k in range(n):
            x0 = -w / 2 + lw * k + 0.010
            ang = r.uniform(0.5, 1.9) if k in opened else 0.0
            dm = m @ move(x0, 0.13, dp, yaw=-ang)
            dw = lw - 0.02
            bend = 0.02 if k in opened and r.random() < 0.5 else 0.0
            box(b, 0, dw, 0, h - 0.17, 0, 0.018, look, 0.005, m=dm, r=r, wear=0.7, tone=vary(r, 0.05), warp=bend)
            for q in (0.22, 0.26, 0.30, h - 0.50, h - 0.46, h - 0.42):
                box(b, dw * 0.25, dw * 0.75, q, q + 0.012, 0.0172, 0.0195, "v_dark", m=dm, detail=True)
            box(b, dw - 0.05, dw - 0.025, 0.86, 0.98, 0.016, 0.034, "v_chrome", 0.004, m=dm, detail=True)
            box(b, dw * 0.35, dw * 0.65, h - 0.36, h - 0.32, 0.0172, 0.0195, "paper", m=dm, detail=True)
            if k in opened and not coarse(b):
                box(b, x0, x0 + dw, h - 0.42, h - 0.41, 0.012, dp - 0.02, look, m=m)
                if r.random() < 0.6:
                    lk = r.choice(("cl_blue", "cl_sand", "cl_grey"))
                    g = [[(x0 + dw * (0.25 + 0.17 * i), h - 0.50 - j * 0.32, 0.12 + 0.05 * math.sin(i * 2.2) * (0.3 + j * 0.4)) for j in range(4)] for i in range(4)]
                    cloth(b, g, lk, m=m)
                box(b, x0 + 0.04, x0 + dw - 0.04, 0.12, 0.2, 0.1, 0.36, r.choice(("leather_dark", "card")), 0.02, m=m)
        bench_shape(b, m @ move(0, 0, d / 2 - 0.17), r, w=w - 0.3, d=0.30)


@saf(dust=0.2, dirt=0.4, reach=0.35)
def filing_cabinet(b, count=2, h=1.32, look="st_green", rifled=True, seed=0):
    """Steel filing cabinets side by side (0.47 x 0.62 each), four drawers
    each; `rifled` leaves some out, files strewn on top and before them."""
    r = rng("filing", seed)
    fw, d = 0.47, 0.62
    for k in range(count):
        x = (k - (count - 1) / 2) * (fw + 0.012)
        hh = h * (1.0 if r.random() < 0.7 else 0.78)
        n = 4 if hh > h * 0.9 else 3
        m = move(x, 0, 0, yaw=r.uniform(-0.03, 0.03))
        box(b, -fw / 2, fw / 2, 0.03, hh, -d / 2, d / 2 - 0.02, look, 0.006, m=m, r=r, wear=0.8)
        box(b, -fw / 2 + 0.02, fw / 2 - 0.02, 0, 0.03, -d / 2 + 0.02, d / 2 - 0.05, "v_dark", m=m)
        for q in range(n):
            y0, y1 = 0.05 + (hh - 0.07) * q / n, 0.05 + (hh - 0.07) * (q + 1) / n - 0.012
            out = r.choice((0.12, 0.3, 0.38)) if rifled and r.random() < 0.3 else 0.0
            fm = m @ move(0, 0, d / 2 - 0.02)
            box(b, -fw / 2 + 0.014, fw / 2 - 0.014, y0, y1, max(0, out - 0.02), out + 0.02, look, 0.005, m=fm, r=r, wear=0.8, tone=vary(r, 0.05))
            pipe(b, [(-0.055, y1 - 0.09, out + 0.02), (-0.05, y1 - 0.095, out + 0.045), (0.05, y1 - 0.095, out + 0.045), (0.055, y1 - 0.09, out + 0.02)], 0.006, "v_chrome", 5, m=fm, detail=True)
            box(b, -0.045, 0.045, y1 - 0.065, y1 - 0.03, out + 0.02, out + 0.024, "paper", m=fm, detail=True)
            if out:
                for s in (-1, 1):
                    box(b, s * (fw / 2 - 0.02) - 0.004, s * (fw / 2 - 0.02) + 0.004, y0 + 0.02, y1 - 0.08, 0, out, look, m=fm)
                box(b, -fw / 2 + 0.02, fw / 2 - 0.02, y0 + 0.015, y0 + 0.025, 0, out, look, m=fm, tone=-0.3)
                for i in range(max(2, int(out / 0.035))):
                    z = 0.02 + i * 0.033
                    box(b, -fw / 2 + 0.05, fw / 2 - 0.05, y0 + 0.03, y1 - 0.05 + r.uniform(-0.02, 0.02), z, z + 0.012, r.choice(("card", "card", "paper")), m=fm @ move(0, 0, 0), tone=vary(r, 0.1), detail=True)
        papers(b, m @ move(0, hh, 0), r, 4, spread=0.08)
    if rifled:
        for _ in range(4):
            papers(b, move(r.uniform(-0.6, 0.6) * count * 0.4, 0.002, d / 2 + r.uniform(0.2, 0.7), yaw=r.random() * 6), r, 2, spread=0.09)


@saf(dust=0.2, dirt=0.35, reach=0.35)
def office_desk(b, w=1.5, d=0.8, look="st_green", chair=True, lamp=True, seed=0):
    """A clerk's desk (0.76 m high), the sitter's side at -z: a steel or
    timber (`look`) double pedestal, a typewriter with a page in it, a lamp,
    the telephone, papers, a chair pushed back."""
    r = rng("office", seed)
    h = 0.76
    top = "leather_dark" if look.startswith("st") else look
    for s in (-1, 1):
        m = move(s * (w / 2 - 0.22), 0, 0)
        box(b, -0.2, 0.2, 0.06, h - 0.04, -d / 2 + 0.05, d / 2 - 0.05, look, 0.004, m=m, r=r, wear=0.6)
        box(b, -0.17, 0.17, 0, 0.06, -d / 2 + 0.08, d / 2 - 0.08, "v_dark", m=m)
        for q in range(3):
            drawer(b, m @ move(0, 0, -d / 2 + 0.05, yaw=PI), -0.18, 0.18, 0.08 + q * 0.21, 0.275 + q * 0.21, look, r, out=0.18 if (q + s) % 4 == 2 else 0.0, pull="v_chrome")
    panelled(b, move(0, 0, d / 2 - 0.05), w - 0.04, 0.10, h - 0.04, look, r, n=3) if look.startswith("tb") else box(b, -w / 2 + 0.4, w / 2 - 0.4, 0.22, h - 0.04, d / 2 - 0.07, d / 2 - 0.055, look, r=r, wear=0.5)
    box(b, -w / 2, w / 2, h - 0.04, h, -d / 2, d / 2, look, 0.008, r=r, wear=1.0)
    box(b, -w / 2 + 0.06, w / 2 - 0.06, h, h + 0.003, -d / 2 + 0.06, d / 2 - 0.06, top, tone=vary(r, 0.05))
    typewriter(b, move(0.0, h + 0.003, 0.02, yaw=PI + 0.08), r)
    if lamp:
        desk_lamp(b, move(-w / 2 + 0.22, h, 0.12, yaw=PI))
    telephone(b, move(w / 2 - 0.22, h, 0.14, yaw=PI - 0.4), r, off=seed % 2 == 1)
    papers(b, move(w / 2 - 0.36, h, -0.16), r, 6)
    papers(b, move(-w / 2 + 0.34, h, -0.12), r, 4)
    box(b, -0.12, 0.12, 0, 0.05, -0.16, 0.16, "card", 0.004, m=move(-0.33, h, 0.16, yaw=0.1))
    if chair:
        chair_shape(b, move(r.uniform(-0.1, 0.15), 0, -d / 2 - 0.36, yaw=r.uniform(-0.5, 0.5)), r, "office" if look.startswith("st") else "wood", None if look.startswith("st") else "tb_dark")


def typewriter(b, m, r, look="st_grey"):
    """Its keys to +z."""
    v = [(-0.16, 0, 0.16), (0.16, 0, 0.16), (0.16, 0, -0.14), (-0.16, 0, -0.14), (-0.16, 0.035, 0.16), (0.16, 0.035, 0.16), (0.16, 0.085, 0.0), (-0.16, 0.085, 0.0), (0.14, 0.125, -0.05), (-0.14, 0.125, -0.05), (0.14, 0.125, -0.14), (-0.14, 0.125, -0.14)]
    add(b, look, v, [(0, 1, 5, 4), (4, 5, 6, 7), (7, 6, 8, 9), (9, 8, 10, 11), (11, 10, 2, 3), (1, 2, 10, 8, 6, 5), (3, 0, 4, 7, 9, 11)], m=m)
    pipe(b, [(-0.21, 0.145, -0.10), (0.21, 0.145, -0.10)], 0.02, "v_dark", 8, m=m)
    for s in (-1, 1):
        lathe(b, [(0.024, 0), (0.024, 0.02)], "v_trim", 9, m=m @ move(s * 0.215, 0.145, -0.10, roll=-s * PI / 2))
    if coarse(b):
        return
    for q in range(4):
        for k in range(10):
            x = -0.125 + 0.027 * k + 0.007 * q
            t = 0.145 - q * 0.032
            lathe(b, [(0.0095, 0), (0.0095, 0.012), (0.0001, 0.013)], "plastic_white" if (k + q) % 9 else "plastic_red", 6, m=m @ move(x, 0.040 + (0.16 - t) * 0.31, t), detail=True)
    g = [[(x, y, z) for y, z in ((0.33, -0.17), (0.24, -0.145), (0.17, -0.125), (0.158, -0.085))] for x in (-0.10, 0.10)]
    add(b, "paper", [p for c in g for p in c], [(j, j + 1, 5 + j, 4 + j) for j in range(3)] + [(4 + j, 5 + j, j + 1, j) for j in range(3)], True, m=m)


@saf(dust=0.15, dirt=0.35, reach=0.25)
def cell_bars(b, w=3.0, h=2.9, gate=0.9, open=0.9, gate_at=0.0, look="st_grey", seed=0):
    """A run of cell bars along x, floor to ceiling: upright bars through flat
    rails, a gate `gate` wide at `gate_at` along it swung `open` radians to +z
    (0 shut), its lock plate and hasp."""
    r = rng("bars", seed)
    rad = 0.0125
    g0, g1 = gate_at - gate / 2, gate_at + gate / 2
    head = 2.08
    for y in (0.03, 1.05, head, h - 0.04):
        for a, c in ((-w / 2, g0), (g1, w / 2)) if y < head else ((-w / 2, w / 2),):
            if c - a > 0.02:
                box(b, a, c, y - 0.025, y + 0.025, -0.012, 0.012, look, 0.004, r=r, wear=0.8)
    for x in (-w / 2 + 0.025, w / 2 - 0.025, g0, g1):
        box(b, x - 0.025, x + 0.025, 0, h, -0.025, 0.025, look, 0.006, r=r, wear=0.8)
    step = 0.115
    n = round(w / step)
    for k in range(1, n):
        x = -w / 2 + w * k / n
        if abs(x - g0) < 0.05 or abs(x - g1) < 0.05:
            continue
        y0 = head if g0 < x < g1 else 0.0
        pipe(b, [(x, y0, 0), (x, h, 0)], rad, look, 6, cap=False, tone=vary(r, 0.05))
    m = move(g0 + 0.03, 0, 0, yaw=-open)
    gw = gate - 0.06
    for x in (0.0, gw):
        box(b, x - 0.018, x + 0.018, 0.05, head - 0.04, -0.016, 0.016, look, 0.005, m=m, r=r, wear=0.9)
    for y in (0.07, 1.05, head - 0.06):
        box(b, 0, gw, y - 0.022, y + 0.022, -0.012, 0.012, look, 0.004, m=m, r=r, wear=0.9)
    for k in range(1, 7):
        x = gw * k / 7
        pipe(b, [(x, 0.07, 0), (x, head - 0.06, 0)], rad, look, 6, m=m, cap=False)
    box(b, gw - 0.17, gw + 0.02, 0.94, 1.16, -0.03, 0.03, "st_iron", 0.006, m=m, r=r, wear=1.0)
    box(b, gw - 0.02, gw + 0.06, 1.03, 1.06, -0.008, 0.008, "v_chrome", 0.003, m=m)
    lathe(b, [(0.012, 0), (0.012, 0.002)], "v_dark", 7, m=m @ move(gw - 0.09, 1.03, 0.030, pitch=PI / 2), detail=True)
    for s in (-1, 1):
        pipe(b, [(gw - 0.12, 0.86, s * 0.012), (gw - 0.12, 0.88, s * 0.06), (gw - 0.12, 0.72, s * 0.06), (gw - 0.12, 0.74, s * 0.012)], 0.008, "st_iron", 5, m=m)
    for y in (0.35, 1.7):
        pipe(b, [(g0 + 0.015, y - 0.05, 0.02), (g0 + 0.015, y + 0.05, 0.02)], 0.014, "st_iron", 6)
    # Keys left in the lock.
    if not coarse(b):
        km = m @ move(gw - 0.09, 1.03, 0.034)
        pipe(b, [(0, 0, 0), (0, 0, 0.05)], 0.004, "brass_old", 4, m=km, detail=True)
        pipe(b, [(math.cos(TAU * t / 10) * 0.035, -0.035 + math.sin(TAU * t / 10) * 0.035, 0.05) for t in range(11)], 0.003, "v_chrome", 4, m=km, detail=True, cap=False)
        for k in range(4):
            box(b, -0.006, 0.006, -0.06, 0, -0.001, 0.001, "brass_old" if k % 2 else "v_chrome", m=km @ move(-0.012 + 0.008 * k, -0.068, 0.05 + 0.002 * k, roll=-0.2 + 0.13 * k), detail=True)


@saf(dust=0.2, dirt=0.4, reach=0.4)
def cell_bunk(b, w=1.95, d=0.72, seed=0):
    """A cell's plank bunk chained to the wall behind it (-z), a thin mattress
    and a blanket slipping off, a bucket, tallies scratched in its edge."""
    r = rng("bunk", seed)
    h = 0.45
    for k in range(4):
        z0 = -d / 2 + d * k / 4
        box(b, -w / 2, w / 2, h - 0.04, h, z0 + 0.003, z0 + d / 4 - 0.003, "tb_grey", 0.006, r=r, wear=1.0, tone=vary(r, 0.12))
    for s in (-1, 1):
        box(b, s * (w / 2 - 0.12) - 0.02, s * (w / 2 - 0.12) + 0.02, h - 0.08, h - 0.04, -d / 2, d / 2 - 0.03, "st_iron", 0.004)
        pipe(b, [(s * (w / 2 - 0.12), 0, d / 2 - 0.08), (s * (w / 2 - 0.12), h - 0.06, d / 2 - 0.08)], 0.018, "st_iron", 6)
        pipe(b, [(s * (w / 2 - 0.06), h, d / 2 - 0.04), (s * (w / 2 - 0.06), h + 0.62, -d / 2)], 0.007, "st_iron", 4)
    soft(b, move(0, h, 0), w - 0.10, 0.07, d - 0.06, "sack", r, e=0.03, crown=0.01, dent=0.02, tone=(0.45, 0.40, 0.34, 0.4))
    soft(b, move(-w / 2 + 0.24, h + 0.07, 0, yaw=0.2), 0.28, 0.07, 0.42, "sack_pale", r, e=0.06, crown=0.03)
    s0 = r.uniform(0, 30)
    g = []
    for i in range(9):
        x = -0.05 + 0.88 * i / 8
        col = []
        for q, (z, y) in enumerate(((-0.24, 0.085), (-0.08, 0.095), (0.12, 0.09), (0.30, 0.085), (0.375, 0.04), (0.40, -0.14), (0.42, -0.30 - 0.12 * (i / 8)), (0.44 + 0.05 * i / 8, -0.44))):
            f = noise.noise((x * 5 + s0, z * 6, 0)) * 0.05
            col.append((x + f * 0.5, h + y + max(-0.01, f), z + abs(f) * 0.6 * (y < 0)))
        g.append(col)
    cloth(b, g, "cl_grey", tones=lambda i, j: (0.75, 0.72, 0.66, 0.6) if j == 1 else vary(r, 0.08))
    ST.bucket(b, move(w / 2 - 0.25, 0, -0.05, yaw=0.5), r)


# --- Lamps and fans ---------------------------------------------------------------------------
@saf(dust=0.35, dirt=0.0, ground=False, reach=0.3)
def ceiling_fan(b, rad=0.66, drop=0.45, blades=4, light=False, turn=None, look="tb_walnut", seed=0):
    """A ceiling fan hung from its origin at the ceiling: a rod, a brass
    motor, bowed blades `rad` long, a pull chain; with `light`, a glass bowl."""
    r = rng("fan", seed)
    lathe(b, [(0.0001, 0), (0.075, 0), (0.07, -0.03), (0.02, -0.06)][::-1], "brass_old", 14, cap=False)
    pipe(b, [(0, -0.05, 0), (0, -drop, 0)], 0.012, "brass_old", 7)
    lathe(b, [(0.03, -drop - 0.17), (0.09, -drop - 0.16), (0.12, -drop - 0.12), (0.12, -drop - 0.05), (0.09, -drop - 0.02), (0.03, -drop + 0.02), (0.014, -drop + 0.05)], "brass_old", 18)
    lathe(b, crease([(0.122, -drop - 0.10), (0.127, -drop - 0.095), (0.127, -drop - 0.075), (0.122, -drop - 0.07)]), "st_white", 18, cap=False)
    t0 = r.random() * TAU if turn is None else turn
    for k in range(blades):
        m = move(0, -drop - 0.13, 0, yaw=t0 + TAU * k / blades + r.uniform(-0.02, 0.02))
        pipe(b, [(0.08, 0, 0), (0.15, -0.012, 0.02), (0.20, 0.0, 0.0)], 0.009, "brass_old", 5, m=m)
        pipe(b, [(0.08, 0, 0), (0.15, -0.012, -0.02), (0.20, 0.0, 0.0)], 0.009, "brass_old", 5, m=m)
        bm = m @ move(0, 0, 0) @ move(pitch=0.21)
        outline = [(0.17, -0.035), (0.24, -0.055), (rad - 0.05, -0.075), (rad - 0.01, -0.06), (rad, -0.02), (rad, 0.02), (rad - 0.01, 0.06), (rad - 0.05, 0.075), (0.24, 0.055), (0.17, 0.035)]
        sag = r.uniform(0.0, 0.03)
        v = [(x, y - sag * (x / rad) ** 2, z) for y in (0.004, -0.004) for x, z in outline]
        n = len(outline)
        add(b, look, v, [tuple(reversed(range(n))), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)], m=bm, color=("tone", [K._tone(vary(r, 0.08))] * len(v)))
    if light:
        lathe(b, [(0.0001, -drop - 0.29), (0.06, -drop - 0.275), (0.10, -drop - 0.23), (0.095, -drop - 0.18)], "gl_bulb", 14, cap=False)
    pipe(b, [(0.05, -drop - 0.16, 0), (0.05, -drop - 0.42, 0)], 0.002, "brass_old", 3, detail=True, cap=False)
    ball(b, (0.05, -drop - 0.43, 0), 0.010, "brass_old", detail=True, rings=3, sides=6)


@saf(dust=0.35, dirt=0.0, ground=False, reach=0.3)
def pendant(b, kind="enamel", drop=0.9, lit=True, seed=0):
    """A hanging lamp, its origin at the ceiling. `kind`: enamel (a green tin
    shade for workshops), globe (a milk glass ball), brass (a six-armed hotel
    light), pierced (a big souk lantern), cage (a police post's bulkhead)."""
    r = rng("pendant", kind, seed)
    lean = r.uniform(-0.02, 0.02)
    lathe(b, [(0.018, -0.045), (0.045, -0.02), (0.05, 0.0)], "brass_old" if kind != "enamel" else "v_trim", 10, cap=False)
    m = move(roll=lean)
    glow = "gl_bulb" if lit else "ceramic"
    if kind == "cage":
        box(b, -0.10, 0.10, -0.03, 0, -0.10, 0.10, "st_grey", 0.006)
        lathe(b, [(0.0001, -0.17), (0.045, -0.155), (0.07, -0.10), (0.07, -0.03)], glow, 12, cap=False)
        for k in range(6):
            a = TAU * k / 6
            pipe(b, [(math.cos(a) * 0.09, -0.03, math.sin(a) * 0.09), (math.cos(a) * 0.09, -0.12, math.sin(a) * 0.09), (math.cos(a) * 0.05, -0.18, math.sin(a) * 0.05), (0, -0.19, 0)], 0.005, "st_iron", 4)
        return
    if kind == "brass":
        links = max(3, round(drop / 0.05))
        pipe(b, [(0, -0.04, 0), (0, -drop + 0.1, 0)], 0.007, "brass_old", 5, m=m)
        lathe(b, [(0.0001, -drop - 0.20), (0.025, -drop - 0.17), (0.012, -drop - 0.13), (0.055, -drop - 0.06), (0.06, -drop - 0.02), (0.02, -drop + 0.04), (0.035, -drop + 0.08), (0.008, -drop + 0.12)], "brass_old", 12, m=m, cap=False)
        for k in range(6 if links else 0):
            a = m @ move(yaw=TAU * k / 6)
            pipe(b, [(0.04, -drop - 0.04, 0), (0.14, -drop - 0.13, 0), (0.24, -drop - 0.10, 0), (0.28, -drop - 0.0, 0)], 0.008, "brass_old", 5, m=a)
            lathe(b, [(0.012, -drop), (0.04, -drop + 0.005), (0.042, -drop + 0.012), (0.012, -drop + 0.015)], "brass_bright", 10, m=a @ move(0.28, 0, 0))
            lathe(b, [(0.035, -drop + 0.02), (0.05, -drop + 0.06), (0.038, -drop + 0.11), (0.05, -drop + 0.135)], "gl_lantern" if lit and k != 2 else "ceramic", 10, m=a @ move(0.28, 0, 0), cap=False)
        return
    pipe(b, [(0, -0.03, 0), (0.004, -drop * 0.5, 0.0), (0, -drop, 0)], 0.005, "cable_black", 5, m=m)
    if kind == "enamel":
        shade = [(0.225, -drop - 0.17), (0.23, -drop - 0.16), (0.15, -drop - 0.07), (0.055, -drop - 0.03), (0.04, -drop + 0.03), (0.012, -drop + 0.045)]
        lathe(b, shade, "st_green", 20, m=m, cap=False)
        lathe(b, [(q * 0.985, y - 0.003) for q, y in reversed(shade[:4])], "enamel", 20, m=m, cap=False)
        ball(b, (0, -drop - 0.10, 0), 0.036, glow, m=m, rings=5, sides=9)
    elif kind == "globe":
        lathe(b, [(0.05, -drop), (0.055, -drop + 0.02), (0.03, -drop + 0.05), (0.012, -drop + 0.06)], "brass_old", 12, m=m, cap=False)
        ball(b, (0, -drop - 0.11, 0), 0.125, "gl_lantern" if lit else "ceramic", m=m, rings=9, sides=16)
    else:
        A.lantern_shape(b, m @ move(0, -drop - 0.60, 0), 0.62, r, lit)


@saf(dust=0.35, dirt=0.0, ground=False, reach=0.2)
def tube_light(b, w=1.25, tubes=2, drop=0.0, lit=1.0, seed=0):
    """A fluorescent batten on the ceiling (its origin), along x: `tubes`
    tubes, of which a share `lit` still burn; `drop` hangs it on chains."""
    r = rng("tube", seed)
    y = -drop
    if drop:
        for s in (-1, 1):
            pipe(b, [(s * w * 0.36, 0, 0), (s * w * 0.36, y - 0.01, 0)], 0.004, "galv", 4)
    m = move(0, y, 0, roll=r.uniform(-0.05, 0.05) if drop else 0)
    box(b, -w / 2, w / 2, -0.055, 0, -0.035, 0.035, "st_white", 0.006, m=m, r=r, wear=0.8)
    for s in (-1, 1):
        for t in (0.02,):
            add(b, "st_white", [(-w / 2, -0.03, s * 0.035), (w / 2, -0.03, s * 0.035), (w / 2, -0.075, s * 0.11), (-w / 2, -0.075, s * 0.11)], [(0, 1, 2, 3), (3, 2, 1, 0)], m=m)
    for k in range(tubes):
        z = (k - (tubes - 1) / 2) * 0.075
        on = r.random() < lit
        pipe(b, [(-w / 2 + 0.03, -0.085, z), (w / 2 - 0.03, -0.085, z)], 0.015, "gl_tube" if on else "ceramic", 7, m=m)
        for s in (-1, 1):
            box(b, s * (w / 2 - 0.025) - 0.012, s * (w / 2 - 0.025) + 0.012, -0.105, -0.05, z - 0.018, z + 0.018, "plastic_white", 0.003, m=m)


@saf(dust=0.25, dirt=0.0, ground=False, reach=0.25)
def wall_lamp(b, kind="brass", lit=True, seed=0):
    """A lamp on a wall (z = 0, centred on its plate). `kind`: brass (a curled
    arm and a glass tulip), pierced (a half lantern), fan (the cinema's
    plaster shell)."""
    glow = "gl_lantern" if lit else "ceramic"
    if kind == "fan":
        # Fluted plaster, a scalloped lip, the light thrown up the wall behind.
        n = 14
        rows = []
        for q, z in ((0.05, 0.06), (0.16, 0.10), (0.26, 0.15), (0.29, 0.16)):
            rows.append([(math.cos(PI * (0.12 + 0.76 * k / n)) * q * (1 + 0.05 * (k % 2) * (q > 0.25)), math.sin(PI * (0.12 + 0.76 * k / n)) * q * (1 + 0.05 * (k % 2) * (q > 0.25)) - 0.03, z * (0.55 + 0.45 * math.sin(PI * k / n)) + (0.012 if k % 2 else -0.012)) for k in range(n + 1)])
        v = [p for row in rows for p in row]
        f = [(i * (n + 1) + k, i * (n + 1) + k + 1, (i + 1) * (n + 1) + k + 1, (i + 1) * (n + 1) + k) for i in range(3) for k in range(n)]
        add(b, "pl_chalk", v, f + [tuple(reversed(q)) for q in f])
        sheet(b, [(math.cos(PI * (0.14 + 0.72 * k / 8)) * 0.27, math.sin(PI * (0.14 + 0.72 * k / 8)) * 0.27 - 0.03) for k in range(9)], 0.012, glow)
        lathe(b, [(0.02, -0.16), (0.05, -0.12), (0.07, -0.05), (0.03, -0.02)], "brass_old", 12, m=move(0, 0, 0.03))
        return
    lathe(b, crease([(0.06, 0), (0.06, 0.01), (0.04, 0.018), (0.02, 0.03), (0.0001, 0.03)]), "brass_old", 14, m=move(pitch=PI / 2))
    if kind == "brass":
        pipe(b, [(0, 0, 0.02), (0, -0.05, 0.08), (0, -0.04, 0.15), (0, 0.03, 0.17)], 0.009, "brass_old", 6)
        lathe(b, [(0.012, 0), (0.035, 0.01), (0.012, 0.02)], "brass_bright", 10, m=move(0, 0.03, 0.17))
        lathe(b, [(0.03, 0.03), (0.055, 0.08), (0.045, 0.14), (0.065, 0.18)], glow, 12, m=move(0, 0.03, 0.17), cap=False)
    else:
        pipe(b, [(0, 0.02, 0.02), (0, 0.14, 0.10), (0, 0.12, 0.16)], 0.008, "brass_old", 5)
        SK.lamp_shape(b, move(0, 0.12, 0.16), rng("wl", seed), 0.34, "brass_old", lit)
