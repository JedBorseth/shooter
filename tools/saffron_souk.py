"""Saffron's market: stalls under striped canvas, what they sell, and the
cloth and reed mats strung over the streets. See the catalogue in
tools/saffron_models.py.
"""

from __future__ import annotations

import math

import saffron_kit as K
from saffron_kit import PI, TAU, add, ball, box, cloth, coarse, crease, hang, lathe, lite, move, noise, picture, pipe, rng, saf, sub, vary

STRIPES = {"saffron": ("cl_saffron", "cl_white"), "red": ("cl_red", "cl_white"), "teal": ("cl_teal", "cl_white"), "blue": ("cl_blue", "cl_sand"),
           "rust": ("cl_rust", "cl_sand"), "green": ("cl_green", "cl_white"), "sand": ("cl_sand", "cl_sand"), "plum": ("cl_plum", "cl_saffron"),
           "patch": ("cl_sand", "cl_rust", "cl_white", "cl_teal", "cl_sand", "cl_saffron")}
SPICES = ["sp_saffron", "sp_turmeric", "sp_paprika", "sp_cumin", "sp_sumac", "sp_mint", "sp_salt", "sp_indigo"]
FRUIT = ["fr_orange", "fr_lemon", "fr_tomato", "fr_pomegranate", "fr_aubergine", "fr_green", "fr_melon"]
RUGS = 8


def bob(x, z, seed=0.0, f=1.0):
    return noise.noise((x * f + seed, z * f - seed, seed * 1.7))


# --- Cloth -----------------------------------------------------------------------------
def canvas(b, corners, looks, r, sag=0.25, stripe=0.32, across=True, wrinkle=1.0, sway=1.0, tears=0, detail=False, patches=0, m=None, rows=8):
    """A sheet pinned at four corners (left near, right near, right far, left
    far), hanging between them. Stripes run near to far, `stripe` wide."""
    a, c, d, e = (K.Vector(p) for p in corners)
    wide = max((c - a).length, (d - e).length)
    ni = max(2, round(wide / stripe))
    nj = rows
    if coarse(b):
        ni, nj = max(2, ni // 2 if len(looks) == 2 and ni > 6 else ni), 3
    elif lite(b):
        nj = max(4, rows // 2)
    s0 = r.uniform(0, 50)
    grid, loose = [], []
    for i in range(ni + 1):
        u = i / ni
        col, sw = [], []
        for j in range(nj + 1):
            v = j / nj
            p = a.lerp(c, u).lerp(e.lerp(d, u), v)
            belly = 4 * u * (1 - u) * 0.45 + 4 * v * (1 - v) * 0.55
            edge = 4 * u * (1 - u) * 4 * v * (1 - v)
            p = p - K.Vector((0, sag * belly, 0))
            # Folds pulled out of each pinned corner, and slack between ropes.
            fold = 0.0
            for cu, cv in ((0, 0), (1, 0), (1, 1), (0, 1)):
                du, dv = (u - cu) * wide, (v - cv) * (e - a).length
                q = math.hypot(du, dv)
                fold += math.sin(math.atan2(abs(dv), abs(du) + 1e-6) * 14) * math.exp(-q * 0.9) * min(1, q) * 0.09
            fold += bob(u * wide, v * 3, s0, 0.9) * 0.10 * edge + bob(u * wide, v * 2, s0 + 9, 2.6) * 0.035 * min(1, edge * 2)
            col.append((p.x, p.y + fold * wrinkle, p.z))
            sw.append(edge * sway * 0.6)
        grid.append(col)
        loose.append(sw)
    holes = set()
    for _ in range(0 if coarse(b) else tears):
        i, j = r.randrange(0, ni), r.randrange(1, max(2, nj - 1))
        for q in range(r.randint(1, 2)):
            holes.add((i, min(nj - 1, j + q)))
    dirt = lambda i, j: (0.42, 0.32, 0.20, max(0.0, 0.26 + 0.5 * bob(grid[i][j][0], grid[i][j][2], s0 + 3, 0.8)) + (0.18 if j in (0, nj) else 0.0))  # noqa: E731
    names = [looks[i % len(looks)] for i in range(ni)]
    cloth(b, grid, names, sway=loose, tones=dirt, holes=holes, detail=detail, m=m)
    for i, j in holes:
        # A torn cell keeps its rags hanging from the top edge.
        p, q = grid[i][j], grid[i + 1][j]
        n = 4
        for k in range(n):
            u0, u1 = k / n, (k + r.uniform(0.5, 0.95)) / n
            x0, x1 = (tuple(K.lerp(p[t], q[t], u) for t in range(3)) for u in (u0, u1))
            ln = r.uniform(0.08, 0.34)
            g = [[x0, (x0[0] + 0.01, x0[1] - ln, x0[2] + 0.03)], [x1, (x1[0] - 0.03, x1[1] - ln * r.uniform(0.5, 1), x1[2] + 0.03)]]
            cloth(b, g, names[i], sway=[[0.2, 1.0], [0.2, 1.0]], detail=True, m=m)
    for _ in range(0 if coarse(b) else patches):
        # Mends in another cloth, a finger's width proud.
        i, j = r.randrange(0, ni - 1), r.randrange(0, nj - 1)
        g = [[(grid[i + p][j + q][0], grid[i + p][j + q][1] + 0.012, grid[i + p][j + q][2]) for q in range(2)] for p in range(2)]
        cloth(b, g, r.choice(("cl_sand", "cl_grey", "cl_rust", "cl_blue")), sway=[[loose[i + p][j + q] for q in range(2)] for p in range(2)], detail=True, m=m)
    return grid, names, loose


def valance(b, line, names, loose, r, drop=0.22, m=None, scallop=True):
    """A cut edge hanging from a row of points, one tongue per stripe."""
    for i, look in enumerate(names):
        p, q = line[i], line[i + 1]
        d0 = drop * r.uniform(0.85, 1.1)
        out = r.uniform(-0.02, 0.05)
        mid = tuple((p[t] + q[t]) / 2 for t in range(3))
        cols = [(p, d0 * (0.62 if scallop else 1)), (mid, d0), (q, d0 * (0.62 if scallop else 1))]
        g = [[pt, (pt[0], pt[1] - dd * 0.5, pt[2] + out * 0.5), (pt[0], pt[1] - dd, pt[2] + out)] for pt, dd in cols]
        if coarse(b):
            g = [[c[0], c[2]] for c in (g[0], g[2])]
        cloth(b, g, look, sway=[[0.1, 0.5, 0.9][: len(c)] for c in g], m=m)


@saf(dust=0.35, dirt=0.0, ground=False, ao=0.4, reach=0.6, drift=0.12)
def canvas_span(b, length=6.0, width=3.0, colors="saffron", sag=0.45, rise=0.0, tears=1, patches=2, ropes=True, seed=0):
    """Canvas strung over a street: `length` along x between two walls,
    `width` along z, hung by ropes from its corners and middles. Origin at the
    middle, at the height of its anchors (`rise` lifts the +x end); it sags
    `sag` below. `colors`: saffron, red, teal, blue, rust, green, sand, plum,
    patch."""
    r = rng("span", seed)
    hl, hw = length / 2 - 0.35, width / 2
    y0, y1 = -0.05, rise - 0.05
    c = [(-hl, y0, hw), (-hl, y0 + r.uniform(-0.1, 0.1), -hw), (hl, y1, -hw + r.uniform(-0.1, 0.1)), (hl, y1 + r.uniform(-0.1, 0.1), hw)]
    grid, names, loose = canvas(b, c, STRIPES[colors], r, sag, stripe=0.36, tears=tears, patches=patches, rows=max(6, round(length / 0.55)))
    for side in (0, -1):
        # A rope hem along each free edge.
        pipe(b, [grid[0][j] for j in range(len(grid[0]))] if side == 0 else [grid[-1][j] for j in range(len(grid[-1]))], 0.012, "rope", 4, detail=True, cap=False)
    if ropes:
        n = len(grid) - 1
        for s, j, y in ((-1, 0, 0.0), (1, len(grid[0]) - 1, rise)):
            for i in sorted({0, n // 2, n}):
                p = grid[i][j]
                w = (s * length / 2, y + r.uniform(0.02, 0.16), p[2] + r.uniform(-0.12, 0.12))
                pipe(b, [p, w], 0.009, "rope", 4, detail=True, cap=False)
                box(b, w[0] - 0.02, w[0] + 0.02, w[1] - 0.05, w[1] + 0.05, w[2] - 0.03, w[2] + 0.03, "st_iron", detail=True)


@saf(dust=0.35, dirt=0.0, ground=False, ao=0.5, reach=0.5)
def mat_span(b, length=5.0, width=3.0, holes=3, seed=0):
    """Reed mats laid over poles across a street, frayed and slipped, with
    gaps where light falls through. Origin at the middle, at the poles'
    height; the poles run along x from wall to wall."""
    r = rng("mat", seed)
    n = max(2, round(width / 0.9) + 1)
    zs = [-width / 2 + 0.1 + (width - 0.2) * i / (n - 1) for i in range(n)]
    for z in zs:
        bow = r.uniform(0.02, 0.08)
        pipe(b, [(-length / 2 - 0.15, r.uniform(-0.03, 0.03), z), (0, -bow, z + r.uniform(-0.05, 0.05)), (length / 2 + 0.15, r.uniform(-0.03, 0.03), z)], 0.036, "tb_grey", 6)
    x = -length / 2
    skip = {r.randrange(0, max(1, int(length / 1.0))) for _ in range(holes // 2)}
    k = 0
    while x < length / 2 - 0.2:
        w = min(r.uniform(0.8, 1.15), length / 2 - x)
        if k not in skip:
            turn = r.uniform(-0.05, 0.05)
            ni, nj = 3, max(4, 2 * n)
            s0 = r.uniform(0, 40)
            over = r.uniform(0.0, 0.3)
            grid = []
            for i in range(ni + 1):
                col = []
                for j in range(nj + 1):
                    v = j / nj
                    z = K.lerp(-width / 2 - over, width / 2 + r.uniform(-0.02, 0.02) + (0.3 - over), v)
                    xx = x + (w + 0.06) * i / ni + turn * z
                    y = 0.045 - 0.06 * abs(math.sin(PI * v * (n - 1))) + bob(xx, z, s0, 1.4) * 0.05
                    if abs(z) > width / 2:
                        y -= (abs(z) - width / 2) * r.uniform(0.5, 0.8)
                    col.append((xx, y, z))
                grid.append(col)
            gone = {(r.randrange(ni), r.randrange(nj)) for _ in range(r.randint(0, 2) if holes else 0)}
            cloth(b, grid, "cl_mat", tones=lambda i, j: (0.34, 0.24, 0.14, 0.18 + 0.4 * abs(bob(i * 0.7, j * 0.6, s0))), holes=set() if coarse(b) else gone)
            if not coarse(b):
                # Loose reeds at the ends.
                for _ in range(7):
                    xx = x + r.random() * w
                    s = r.choice((-1, 1))
                    z = s * (width / 2 + 0.2)
                    y = -0.12
                    pipe(b, [(xx, y + 0.06, z - s * 0.2), (xx + r.uniform(-0.06, 0.06), y - r.uniform(0.0, 0.1), z + s * r.uniform(0.02, 0.2))], 0.004, "wicker", 3, detail=True, cap=False)
        x += w
        k += 1


# --- Goods -----------------------------------------------------------------------------------
def sack_shape(b, m, r, rad=0.24, h=0.46, look="sack", fill=None, cone=0.2):
    """A sack with its mouth rolled down, heaped with a cone of `fill`."""
    lean = m @ move(yaw=r.random() * TAU, pitch=r.uniform(-0.05, 0.05))
    p = [(rad * 0.80, 0), (rad * 1.04, h * 0.10), (rad * 1.10, h * 0.34), (rad * 1.0, h * 0.66), (rad * 0.90, h * 0.86)]
    roll = [(rad * 0.98, h * 0.90), (rad * 1.04, h * 0.97), (rad * 0.97, h * 1.02), (rad * 0.86, h * 0.98)]
    lathe(b, p + roll, look, 12, m=lean, wobble=0.05, r=r, tone=vary(r, 0.14), cap=False)
    if fill:
        lathe(b, [(rad * 0.90, h * 0.94), (rad * 0.62, h * 0.94 + cone * 0.42), (rad * 0.30, h * 0.94 + cone * 0.82), (0.0001, h * 0.94 + cone)], fill, 12, m=lean, wobble=0.04, r=r,
              tone=vary(r, 0.08), cap=False)
        if not coarse(b):
            # A scoop stuck in it.
            if r.random() < 0.4:
                sc = lean @ move(rad * 0.25, h * 0.94 + cone * 0.55, 0.05, pitch=-0.9, yaw=r.random() * 6)
                lathe(b, [(0.035, 0.0), (0.045, 0.10)], "brass_old", 7, m=sc, detail=True, arc=PI * 1.2)
                pipe(b, [(0, 0.0, 0), (0, -0.11, 0.01)], 0.009, "tb_bare", 4, m=sc, detail=True)


def crate_shape(b, m, r, w=0.52, d=0.36, h=0.24, look="tb_pale"):
    """A slatted fruit crate; inside it is `h` deep less its boards."""
    t = 0.012
    if coarse(b):
        box(b, -w / 2, w / 2, 0, h * 0.95, -d / 2, d / 2, look, m=m, tone=-0.1, skip="d")
        return
    for sx in (-1, 1):
        for sz in (-1, 1):
            box(b, sx * (w / 2 - t), sx * (w / 2 - t - 0.03), 0, h, sz * (d / 2 - t), sz * (d / 2 - t - 0.03), look, m=m, tone=vary(r, 0.12), skip="d")
    rows = 3 if h > 0.2 else 2
    for k in range(rows):
        y0 = 0.012 + (h - 0.02) * k / rows
        y1 = y0 + (h - 0.02) / rows - 0.018
        for s in (-1, 1):
            box(b, -w / 2, w / 2, y0, y1, s * (d / 2 - t), s * d / 2, look, m=m, tone=vary(r, 0.16), r=r, warp=0.002)
            box(b, s * (w / 2 - t), s * w / 2, y0, y1, -d / 2 + t, d / 2 - t, look, m=m, tone=vary(r, 0.16), skip="fb")
    box(b, -w / 2 + t, w / 2 - t, 0.0, 0.012, -d / 2 + t, d / 2 - t, look, m=m, tone=-0.3)


def heap(b, m, r, w, d, y, look, rad=0.042, rise=0.05, squash=1.0, gaps=0.05):
    """Round things filling a tray w x d, their middle `rise` higher."""
    if coarse(b):
        box(b, -w / 2, w / 2, y - 0.03, y + rise * 0.6, -d / 2, d / 2, look, m=m, taper=0.25, skip="d")
        return
    box(b, -w / 2, w / 2, y - 0.05, y - rad * 0.3, -d / 2, d / 2, look, m=m, tone=-0.55, skip="lrfbd")
    nx, nz = max(1, int(w / (rad * 1.86))), max(1, int(d / (rad * 1.66)))
    for j in range(nz):
        for i in range(nx - (j % 2 if nx > 2 else 0)):
            if r.random() < gaps:
                continue
            x = (i + 0.5 + (0.5 if j % 2 and nx > 2 else 0)) / nx * w - w / 2
            z = (j + 0.5) / nz * d - d / 2
            up = rise * max(0.0, 1 - (2 * x / w) ** 2) * max(0.0, 1 - (2 * z / d) ** 2)
            q = rad * r.uniform(0.88, 1.08)
            mm = move(x + r.uniform(-1, 1) * rad * 0.12, y + up + r.uniform(-0.1, 0.2) * rad, z + r.uniform(-1, 1) * rad * 0.12, yaw=r.random() * 6)
            # Only the upper half shows.
            lathe(b, [(q * 0.86, -q * 0.5 * squash), (q, q * 0.1), (q * 0.66, q * 0.75 * squash), (0.0001, q * squash)], look, 6, m=mm if m is None else m @ mm, tone=vary(r, 0.14), cap=False)


POTS = {
    "jar": [(0.11, 0), (0.17, 0.10), (0.20, 0.24), (0.17, 0.36), (0.10, 0.44), (0.09, 0.48), (0.12, 0.51), (0.11, 0.515), (0.075, 0.48)],
    "bowl": [(0.06, 0), (0.06, 0.02), (0.13, 0.07), (0.17, 0.13), (0.165, 0.13), (0.12, 0.075), (0.0001, 0.035)],
    "tagine": [(0.13, 0), (0.17, 0.05), (0.18, 0.075), (0.165, 0.08), (0.12, 0.15), (0.05, 0.25), (0.025, 0.28), (0.035, 0.31), (0.02, 0.33), (0.0001, 0.332)],
    "vase": [(0.07, 0), (0.11, 0.08), (0.12, 0.17), (0.07, 0.28), (0.045, 0.34), (0.07, 0.40), (0.06, 0.40), (0.04, 0.35)],
    "amphora": [(0.06, 0), (0.12, 0.12), (0.19, 0.34), (0.18, 0.50), (0.09, 0.62), (0.07, 0.70), (0.10, 0.74), (0.09, 0.745), (0.055, 0.70)],
    "plate": [(0.05, 0), (0.06, 0.012), (0.14, 0.035), (0.135, 0.04), (0.05, 0.02), (0.0001, 0.018)],
}


def pot(b, kind, m, r, look=None, size=1.0, detail=False):
    look = look or r.choice(("clay", "clay", "clay_pale", "gl_blue", "gl_teal", "gl_white", "gl_green"))
    p = [(q * size, y * size) for q, y in POTS[kind]]
    near = size > 0.7 and not lite(b)
    lathe(b, K.rounded(p, 2 if near else 1) if not lite(b) else p, look, 20 if near else 11, m=m @ move(yaw=r.random() * 6), tone=vary(r, 0.12), cap=False, detail=detail)
    if kind in ("jar", "amphora") and look.startswith("clay") and not lite(b):
        # A painted band.
        k = 0.24 if kind == "jar" else 0.42
        q = max(x for x, _y in POTS[kind]) * 1.006
        lathe(b, [(q * size * 0.985, (k - 0.03) * size), (q * size, k * size), (q * size * 0.985, (k + 0.03) * size)], "pl_blue", 20 if near else 11, m=m, cap=False, detail=True)
    if kind == "amphora":
        for s in (-1, 1):
            pipe(b, [(s * 0.075 * size, 0.67 * size, 0), (s * 0.18 * size, 0.66 * size, 0), (s * 0.19 * size, 0.52 * size, 0)], 0.013 * size, look, 5, m=m)


def lamp_shape(b, m, r, size=0.36, look="brass_old", lit=True):
    """A pierced pendant lamp hung from its top at the origin."""
    q = size * r.uniform(0.32, 0.42)
    kind = r.randrange(3)
    glow = r.choice(("gl_lantern", "gl_lantern", "glass_red")) if lit else "glass_shop"
    if kind == 0:
        p = [(0.02, -size), (q * 0.7, -size * 0.86), (q, -size * 0.58), (q * 0.75, -size * 0.32), (q * 0.3, -size * 0.18), (q * 0.12, -size * 0.06), (0.0001, 0)]
    elif kind == 1:
        p = [(0.015, -size), (q * 0.35, -size * 0.9), (q * 0.85, -size * 0.68), (q * 0.85, -size * 0.30), (q * 0.2, -size * 0.10), (0.0001, 0)]
    else:
        p = [(q * 0.55, -size * 0.92), (q, -size * 0.52), (q * 0.55, -size * 0.18), (q * 0.12, -size * 0.06), (0.0001, 0)]
    lathe(b, p, look, 8, m=m, smooth=kind != 1, cap=False, tone=vary(r, 0.12))
    wide = max(p, key=lambda t: t[0])
    n = 8
    if not coarse(b):
        # Lit piercings round the belly.
        for k in range(n):
            a = TAU * (k + 0.5) / n
            mm = m @ move(math.sin(a) * wide[0] * 0.94, wide[1], math.cos(a) * wide[0] * 0.94, yaw=a)
            s = size * 0.075
            add(b, glow, [(0, -s, 0.004), (s * 0.7, 0, 0.004), (0, s, 0.004), (-s * 0.7, 0, 0.004)], [(0, 1, 2, 3)], m=mm, detail=True)


# --- Stalls --------------------------------------------------------------------------------------
def table(b, r, w, d, h=0.86, skirt=None, m=None, look="tb_grey"):
    """A trestle of planks on legs, with a cloth skirt."""
    n = max(3, round(d / 0.2))
    for k in range(n):
        z0 = -d / 2 + d * k / n
        box(b, -w / 2 + r.uniform(-0.02, 0.02), w / 2 + r.uniform(-0.02, 0.02), h - 0.035, h, z0 + 0.003, z0 + d / n - 0.003, look, 0.004, m=m, r=r, wear=0.5, tone=vary(r, 0.14), warp=0.004)
    for sx in (-1, 1):
        for sz in (-1, 1):
            box(b, sx * (w / 2 - 0.12) - 0.035, sx * (w / 2 - 0.12) + 0.035, 0, h - 0.035, sz * (d / 2 - 0.08) - 0.035, sz * (d / 2 - 0.08) + 0.035, look, 0.006, m=m, r=r, wear=0.6)
        box(b, sx * (w / 2 - 0.12) - 0.02, sx * (w / 2 - 0.12) + 0.02, h * 0.35, h * 0.35 + 0.08, -d / 2 + 0.08, d / 2 - 0.08, look, 0.0, m=m)
    if skirt:
        n = max(3, round(w / (0.3 if coarse(b) else 0.075)))
        g, sw, deep = [], [], []
        p0 = r.random() * 6
        for i in range(n + 1):
            x = -w / 2 - 0.01 + (w + 0.02) * i / n
            # Gathers: sharp ridges, wide valleys, no two the same.
            wave = math.sin(x * 17 + p0 + 1.4 * math.sin(x * 3.1 + p0))
            f = (abs(wave) - 0.5) * 0.055
            deep.append(max(0.0, 0.55 - abs(wave)))
            g.append([(x, h + 0.006, d / 2 - 0.12), (x, h + 0.004, d / 2 + 0.012), (x, h * 0.55, d / 2 + 0.03 + f), (x, 0.10 + r.uniform(-0.02, 0.03), d / 2 + 0.045 + f * 1.8)])
            sw.append([0.0, 0.0, 0.1, 0.35])
        cloth(b, g, skirt, sway=sw, tones=lambda i, j: (0.20, 0.15, 0.10, deep[i] * 0.9) if j in (2, 1) and deep[i] > 0.12 else (0.42, 0.32, 0.20, (0.05, 0.1, 0.12, 0.5)[j]), m=m)


def goods_on(b, r, kind, w, d, h, m):
    """Fills a counter w x d at height h, sloping toward the customer."""
    if kind == "spice":
        n = max(3, int(w / 0.36))
        for row in range(2):
            for i in range(n):
                x = -w / 2 + w * (i + 0.5) / n
                z = d / 2 - 0.20 - row * 0.34
                mm = m @ move(x, h + row * 0.10, z)
                look = SPICES[(i * 3 + row * 2 + r.randrange(2)) % len(SPICES)]
                if row:
                    box(b, -0.16, 0.16, -0.10, 0.0, -0.16, 0.16, "tb_grey", m=mm, skip="d")
                q = 0.145
                lathe(b, [(q * 0.86, 0), (q, 0.07), (q * 1.05, 0.075)], r.choice(("wicker", "brass_old", "clay")), 10, m=mm, cap=False, tone=vary(r, 0.15))
                lathe(b, [(q * 0.97, 0.06), (q * 0.55, 0.15), (q * 0.2, 0.205), (0.0001, 0.225)], look, 10, m=mm, cap=False, wobble=0.04, r=r)
                if not lite(b):
                    box(b, -0.045, 0.045, 0.0, 0.06, -0.001, 0.001, "paper", m=mm @ move(0.02, 0.19, 0.02, yaw=r.uniform(-0.4, 0.4)), detail=True)
    elif kind == "fruit":
        n = max(2, int(w / 0.56))
        for row in range(2):
            for i in range(n):
                x = -w / 2 + w * (i + 0.5) / n
                mm = m @ move(x, h + 0.02 + row * 0.13, d / 2 - 0.22 - row * 0.40, pitch=0.24, yaw=r.uniform(-0.03, 0.03))
                look = FRUIT[(i * 2 + row * 3 + r.randrange(2)) % len(FRUIT)]
                crate_shape(b, mm, r, h=0.17)
                rad = {"fr_melon": 0.085, "fr_lemon": 0.034, "fr_tomato": 0.036, "fr_aubergine": 0.045}.get(look, 0.042)
                heap(b, mm, r, 0.48, 0.32, 0.15, look, rad * 1.12, squash=1.3 if look in ("fr_lemon", "fr_aubergine") else 0.94)
                if row and not coarse(b):
                    box(b, -w / n / 2 + 0.03, w / n / 2 - 0.03, 0, row * 0.13, -0.15, 0.1, "tb_dark", m=m @ move(x, h, d / 2 - 0.62), skip="d")
    elif kind == "bread":
        for i in range(int(w / 0.17)):
            for row in range(3):
                if r.random() < 0.12:
                    continue
                x, z = -w / 2 + 0.12 + i * 0.17, d / 2 - 0.16 - row * 0.22
                look = "bread" if row != 1 else "bread_dark"
                for k in range(r.randint(1, 3)):
                    lathe(b, [(0.072, 0), (0.088, 0.018), (0.07, 0.036), (0.0001, 0.044)], look, 9, m=m @ move(x + r.uniform(-0.01, 0.01), h + 0.012 + k * 0.036, z + r.uniform(-0.01, 0.01)), tone=vary(r, 0.14), cap=False)
        box(b, -w / 2 + 0.03, w / 2 - 0.03, h, h + 0.012, d / 2 - 0.72, d / 2 - 0.05, "bed_linen", m=m)
    elif kind == "pottery":
        x = -w / 2 + 0.2
        while x < w / 2 - 0.12:
            k = r.choice(("jar", "bowl", "tagine", "vase", "plate"))
            s = r.uniform(0.7, 0.95)
            for q in range(r.randint(2, 4) if k in ("bowl", "plate") else 1):
                pot(b, k, m @ move(x, h + q * 0.045, d / 2 - 0.24 + r.uniform(-0.04, 0.04)), r, size=s)
            pot(b, r.choice(("jar", "tagine", "vase")), m @ move(x + 0.1, h, d / 2 - 0.62), r, size=0.9)
            x += r.uniform(0.30, 0.40)
    elif kind == "brass":
        x = -w / 2 + 0.18
        while x < w / 2 - 0.12:
            for z, big in ((d / 2 - 0.2, 0.7), (d / 2 - 0.55, 1.0)):
                k = r.randrange(4)
                mm = m @ move(x + r.uniform(-0.03, 0.03), h, z, yaw=r.random() * 6)
                look = r.choice(("brass_old", "brass_bright", "copper"))
                s = big * r.uniform(0.8, 1.0)
                if k == 0:
                    teapot(b, mm, r, look, s)
                elif k == 1:
                    lathe(b, crease([(0.03 * s, 0), (0.09 * s, 0.015), (0.03 * s, 0.05), (0.02 * s, 0.18 * s), (0.05 * s, 0.22 * s), (0.02 * s, 0.24 * s)]), look, 10, m=mm, cap=False)
                elif k == 2:
                    lathe(b, [(0.12 * s, 0), (0.16 * s, 0.05), (0.15 * s, 0.13 * s), (0.17 * s, 0.15 * s), (0.155 * s, 0.15 * s), (0.13 * s, 0.05)], look, 12, m=mm, cap=False)
                else:
                    # A tray stood on edge.
                    lathe(b, crease([(0.17 * s, 0), (0.17 * s, 0.012), (0.155 * s, 0.006), (0.0001, 0.006)]), look, 16, m=mm @ move(0, 0.165 * s, 0, pitch=1.35), cap=False)
            x += r.uniform(0.20, 0.28)
    elif kind == "cloth":
        x = -w / 2 + 0.05
        while x < w / 2 - 0.25:
            ww = r.uniform(0.26, 0.36)
            y = h
            for k in range(r.randint(3, 7)):
                t = r.uniform(0.03, 0.06)
                box(b, x, x + ww, y, y + t, d / 2 - 0.62 + r.uniform(0, 0.03), d / 2 - 0.12 + r.uniform(-0.03, 0.03), r.choice(("cushion_red", "cushion_teal", "cushion_saffron", "bed_linen", "sack_pale", "velvet_red")),
                    t * 0.42, m=m, tone=vary(r, 0.14))
                y += t + 0.001
            x += ww + r.uniform(0.02, 0.06)
    elif kind == "lamps":
        goods_on(b, r, "brass", w, d, h, m)


def teapot(b, m, r, look="brass_old", s=1.0):
    lathe(b, [(0.05 * s, 0), (0.085 * s, 0.03 * s), (0.09 * s, 0.07 * s), (0.055 * s, 0.13 * s), (0.045 * s, 0.15 * s), (0.05 * s, 0.155 * s), (0.03 * s, 0.19 * s), (0.012 * s, 0.205 * s), (0.016 * s, 0.22 * s), (0.0001, 0.23 * s)],
          look, 10, m=m, cap=False)
    pipe(b, [(0.075 * s, 0.05 * s, 0), (0.12 * s, 0.09 * s, 0), (0.15 * s, 0.16 * s, 0)], 0.012 * s, look, 5, m=m, ends=[1.4, 1.0, 0.7])
    pipe(b, [(-0.05 * s, 0.14 * s, 0), (-0.11 * s, 0.14 * s, 0), (-0.12 * s, 0.08 * s, 0), (-0.08 * s, 0.04 * s, 0)], 0.008 * s, look, 4, m=m)


@saf(dust=0.35, dirt=0.6, reach=0.4)
def stall(b, w=2.8, d=1.9, goods="spice", colors="saffron", h=2.15, skirt=None, lamps=True, tears=1, seed=0):
    """A market stall: rough posts, a striped canvas roof pitched forward with
    a cut valance, a counter of `goods` (spice, fruit, bread, pottery, brass,
    cloth), and things hung from its rail. The counter fills the front 1 m;
    the keeper stands behind it. Front +z."""
    r = rng("stall", seed)
    back = h + 0.42
    hw = w / 2 - 0.05
    zf, zb = d / 2 + 0.25, -d / 2 + 0.06
    posts = [(-hw, d / 2 - 0.05, h), (hw, d / 2 - 0.05, h), (-hw, zb, back), (hw, zb, back)]
    for x, z, y in posts:
        pipe(b, [(x + r.uniform(-0.02, 0.02), 0, z), (x + r.uniform(-0.015, 0.015), y * 0.5, z + r.uniform(-0.015, 0.015)), (x, y + 0.06, z)], 0.032, "tb_grey", 7, tone=vary(r, 0.12))
    for a, c in (((-hw - 0.15, h, d / 2 - 0.05), (hw + 0.15, h, d / 2 - 0.05)), ((-hw - 0.15, back, zb), (hw + 0.15, back, zb)), ((-hw, h, d / 2 - 0.05), (-hw, back, zb)), ((hw, h, d / 2 - 0.05), (hw, back, zb)),
                 ((-hw, back * 0.62, zb), (hw, back * 0.62 + 0.03, zb))):
        pipe(b, [a, c], 0.024, "tb_grey", 6, tone=vary(r, 0.12))
    # The rope lashings at the joints.
    if not lite(b):
        for x, z, y in posts:
            for k in range(3):
                lathe(b, [(0.040, 0), (0.044, 0.008), (0.040, 0.016)], "rope", 7, m=move(x, y - 0.03 + k * 0.016, z, pitch=r.uniform(-0.2, 0.2), roll=r.uniform(-0.3, 0.3)), detail=True, cap=False)
    slope = (back - h) / (d - 0.1)
    c = [(-hw - 0.12, h + 0.03 - slope * 0.25, zf), (hw + 0.12, h + 0.03 - slope * 0.25, zf), (hw + 0.12, back + 0.05, zb - 0.06), (-hw - 0.12, back + 0.05, zb - 0.06)]
    grid, names, loose = canvas(b, c, STRIPES[colors], r, sag=0.10, stripe=0.28, tears=tears, patches=1, wrinkle=0.6, sway=0.5)
    valance(b, [col[0] for col in grid], names, loose, r)
    if r.random() < 0.6:
        # A side cloth against the sun.
        s = r.choice((-1, 1))
        g = [[(s * (hw + 0.03) + math.sin(k * 2.1) * 0.03, y, K.lerp(zb, d / 2 - 0.1, k / 6)) for y in ((K.lerp(back, h, k / 6)) - 0.02, 1.6, 0.9)] for k in range(7)]
        cloth(b, g, STRIPES[colors][0], sway=[[0, 0.3, 0.6]] * 7)
    skirt = skirt or r.choice(("cl_red", "cl_blue", "cl_teal", "cl_sand", "cl_plum", "cl_rust"))
    td = 0.95
    tm = move(0, 0, d / 2 - td / 2 - 0.02)
    table(b, r, w - 0.22, td, 0.84, skirt, tm)
    goods_on(b, r, goods, w - 0.3, td, 0.84, tm)
    rail = d / 2 - 0.05
    if goods in ("spice", "fruit"):
        for _ in range(3):
            # Strings of garlic, peppers and dried figs.
            x = r.uniform(-0.8, 0.8) * hw
            look = r.choice(("fr_tomato", "sp_salt", "fr_date"))
            for k in range(9):
                ball(b, (x + r.uniform(-0.02, 0.02), h - 0.06 - k * 0.045, rail + r.uniform(-0.02, 0.02)), 0.026, look, detail=True, rings=3, sides=5, tone=vary(r, 0.15))
    if goods in ("brass", "lamps") or (lamps and goods != "cloth"):
        for k in range(int(w / 0.5) if goods in ("brass", "lamps") else 2):
            x = -hw + 0.3 + (2 * hw - 0.6) * (k + 0.5) / (int(w / 0.5) if goods in ("brass", "lamps") else 2) + r.uniform(-0.05, 0.05)
            drop = r.uniform(0.08, 0.3)
            pipe(b, [(x, h, rail), (x, h - drop, rail)], 0.004, "brass_old", 3, detail=True, cap=False)
            lamp_shape(b, move(x, h - drop, rail), r, r.uniform(0.24, 0.36))
    if goods == "cloth":
        for k in range(5):
            x = -hw + 0.25 + (2 * hw - 0.5) * k / 4
            scarf(b, r, x, h - 0.02, rail + 0.03, r.uniform(0.22, 0.34), r.uniform(0.5, 0.8))
    # What stands on the ground at its sides.
    if goods == "spice":
        for x in (-hw - 0.12, hw + 0.10):
            sack_shape(b, move(x, 0, d / 2 + 0.24), r, 0.22, 0.42, fill=r.choice(SPICES))
    elif goods == "fruit":
        mm = move(r.choice((-1, 1)) * (hw + 0.02), 0, d / 2 + 0.28, yaw=r.uniform(-0.2, 0.2))
        crate_shape(b, mm, r)
        crate_shape(b, mm @ move(0.02, 0.245, 0, yaw=0.06), r)
        heap(b, mm @ move(0.02, 0.245, 0, yaw=0.06), r, 0.48, 0.32, 0.21, "fr_orange")
    elif goods == "pottery":
        for x in (-hw, hw):
            pot(b, "amphora", move(x, 0, d / 2 + 0.28), r, "clay")


def scarf(b, r, x, y, z, w, length):
    """A length of cloth folded over a rail."""
    look = r.choice(("cl_red", "cl_saffron", "cl_teal", "cl_blue", "cl_plum", "cl_pink", "cl_green", "cl_white"))
    n = 9
    g, sw = [], []
    p = r.random() * 6
    for i in range(n + 1):
        xx = x - w / 2 + w * i / n
        f = math.sin(i * 1.7 + p) * 0.045
        g.append([(xx, y + 0.02, z - 0.03), (xx, y + 0.045, z), (xx, y - length * 0.4, z + 0.035 + f * 0.6), (xx + r.uniform(-0.01, 0.01), y - length, z + 0.04 + f)])
        sw.append([0, 0, 0.3, 0.9])
    cloth(b, g, look, sway=sw)


@saf(dust=0.25, dirt=0.35, reach=0.35)
def hanging_rugs(b, w=3.2, h=2.3, count=3, rail=True, seed=0):
    """Rugs hung over a pole against a wall, a rolled pair stood by them.
    Origin on the wall at the ground; the pole is at `h`, 0.16 m out."""
    r = rng("rugs", seed)
    if rail:
        pipe(b, [(-w / 2, h, 0.16), (w / 2, h + r.uniform(-0.02, 0.02), 0.16)], 0.025, "tb_dark", 7)
        for s in (-1, 1):
            pipe(b, [(s * (w / 2 - 0.1), h - 0.12, 0.0), (s * (w / 2 - 0.1), h - 0.02, 0.16)], 0.014, "st_iron", 4)
    pick = r.sample(range(RUGS), min(RUGS, count))
    pitch = w / count
    for k, i in enumerate(pick):
        rw = min(pitch - 0.05, 1.12) * r.uniform(0.9, 1.0)
        rl = min(rw / 0.6286, h - 0.12)
        x = -w / 2 + pitch * (k + 0.5)
        p = r.random() * 6
        ni, nj = (3, 3) if coarse(b) else (6, 7)
        grid = []
        for a in range(ni + 1):
            col = []
            for c in range(nj + 1):
                u, v = a / ni, c / nj
                wave = math.sin(u * 7 + p) * 0.020 * v + math.sin(u * 3 + p * 2) * 0.025 * v
                y = h + 0.03 - rl * v + (0.02 * math.sin(u * PI) if c == nj else 0)
                col.append((x - rw / 2 + rw * u, y, 0.19 + wave - 0.03 * v))
            grid.append(col)
        picture(b, f"rug_{i}", grid, tones=(0.62, 0.50, 0.34, r.uniform(0.0, 0.14)))
        # The end folded over the pole's back.
        box(b, x - rw / 2, x + rw / 2, h - 0.25, h + 0.028, 0.10, 0.13, "cl_rust" if i in (0, 5, 6) else "cl_blue" if i in (1, 3) else "cl_sand", tone=-0.1, skip="fd")
    for k in range(2):
        rolled_rug(b, move(w / 2 + 0.12 + k * 0.2, 0, 0.2 + k * 0.03, roll=0.06 + k * 0.05, pitch=-0.08), r, 1.5 - k * 0.2)


@saf(dust=0.12, dirt=0.0, ground=False, ao=0.0)
def floor_rug(b, w=1.6, d=2.5, rug=0, ruck=0.03, seed=0):
    """A knotted rug on the floor, `w` along x by `d` along z: a ruck or two
    across it, one corner kicked up, and a fringe at both short ends. `rug`:
    0 to 7, which picture."""
    r = rng("floor rug", seed)
    long_x = w > d
    p, q = r.random() * 6, r.uniform(0.3, 0.7)
    ni, nj = (2, 2) if coarse(b) else (7, 11)
    a, c = (d, w) if long_x else (w, d)

    def at(u, v):
        rise = ruck * math.exp(-((v - q - 0.06 * math.sin(u * 4 + p)) / 0.05) ** 2) + 0.05 * max(0.0, u + v - 1.72) / 0.28
        x, z = (u - 0.5) * a, (v - 0.5) * c
        return (z, 0.012 + rise, -x) if long_x else (x, 0.012 + rise, z)
    picture(b, f"rug_{rug % RUGS}", [[at(i / ni, j / nj) for j in range(nj + 1)] for i in range(ni + 1)],
            tones=(0.50, 0.42, 0.32, r.uniform(0.05, 0.2)))
    if not coarse(b):
        for v, out in ((0.0, -1), (1.0, 1)):
            for k in range(round(a / 0.05)):
                u = (k + 0.5) / round(a / 0.05)
                x, y, z = at(u, v)
                e = 0.05 * r.uniform(0.7, 1.2) * out
                s = 0.008
                pts = [(x, y, z - s), (x, y, z + s), (x + e, 0.004, z + s), (x + e, 0.004, z - s)] if long_x else [
                    (x - s, y, z), (x + s, y, z), (x + s, 0.004, z + e), (x - s, 0.004, z + e)]
                n = (pts[1][0] - pts[0][0]) * (pts[2][2] - pts[0][2]) - (pts[1][2] - pts[0][2]) * (pts[2][0] - pts[0][0])
                add(b, "bed_linen", pts, [(0, 1, 2, 3) if n < 0 else (3, 2, 1, 0)], detail=True)


def rolled_rug(b, m, r, length=1.6, rad=0.095):
    """A rug rolled up, standing on its end."""
    look = r.choice(("cushion_red", "cushion_teal", "cushion_saffron", "velvet_red", "sack_pale"))
    lathe(b, [(rad, 0), (rad * 1.03, length * 0.5), (rad, length)], look, 11, m=m, wobble=0.04, r=r, tone=vary(r, 0.12), cap=False)
    # The spiral on its end.
    for k in range(3):
        q0, q1 = rad * (1 - k * 0.33), rad * (1 - k * 0.33 - 0.17)
        lathe(b, [(q0, length), (q1, length + 0.001)], ("bed_linen", look, "bed_linen")[k], 11, m=m, cap=False)
        lathe(b, [(q1, length), (max(0.0001, q1 - rad * 0.16), length)], look, 11, m=m, cap=False, tone=-0.3)
    for y in (0.25, 0.75):
        lathe(b, [(rad * 1.05, length * y), (rad * 1.05, length * y + 0.025)], "rope", 11, m=m, cap=False, detail=True)


@saf(dust=0.3, dirt=0.6, reach=0.35)
def rug_stack(b, w=1.5, d=1.0, count=7, seed=0):
    """Folded rugs in a pile, one laid open over the top, a roll beside it."""
    r = rng("rugpile", seed)
    y = 0.0
    for k in range(count):
        t = r.uniform(0.045, 0.075)
        box(b, -w / 2 + r.uniform(0, 0.08), w / 2 - r.uniform(0, 0.08), y, y + t, -d / 2 + r.uniform(0, 0.08), d / 2 - r.uniform(0, 0.08), r.choice(("cushion_red", "cushion_teal", "cushion_saffron", "velvet_red", "sack_pale", "sack")),
            t * 0.45, tone=vary(r, 0.12), r=r, warp=0.012)
        y += t
    g = [[(x * (w / 2 + 0.01), y + 0.012 - (0 if abs(v) <= 1 else 0.22), min(1, abs(v)) * (1 if v > 0 else -1) * (d / 2 + 0.012)) for v in (-1.3, -1, 0, 1, 1.3)] for x in (-1, -0.4, 0.4, 1)]
    picture(b, f"rug_{r.randrange(RUGS)}", g, tones=(0.62, 0.50, 0.34, 0.1))
    rolled_rug(b, move(-w / 2, 0.10, d / 2 + 0.13, roll=-PI / 2 + 0.01, yaw=r.uniform(-0.05, 0.05)), r, w * 0.95)


@saf(dust=0.3, dirt=0.7, reach=0.35)
def spice_sacks(b, count=6, cols=3, look="sack", seed=0):
    """Open sacks of spice, grain and dried fruit stood in rows, 0.52 m apart."""
    r = rng("sacks", seed)
    for k in range(count):
        i, j = k % cols, k // cols
        x = (i - (min(cols, count) - 1) / 2) * 0.52 + r.uniform(-0.03, 0.03)
        z = -j * 0.50 + ((count - 1) // cols) * 0.25 + r.uniform(-0.03, 0.03)
        sack_shape(b, move(x, 0, z), r, r.uniform(0.21, 0.25), r.uniform(0.38, 0.52), r.choice((look, "sack_pale")), SPICES[(k * 3 + seed) % len(SPICES)], r.uniform(0.12, 0.24))


@saf(dust=0.3, dirt=0.7, reach=0.3)
def fruit_crates(b, stacks=3, high=3, spill=True, seed=0):
    """Slatted crates in stacks along x, the top ones full of fruit, some of it
    rolled out on the ground."""
    r = rng("crates", seed)
    for i in range(stacks):
        x = (i - (stacks - 1) / 2) * 0.60
        n = max(1, high - r.randrange(0, 2))
        look = FRUIT[(i * 2 + seed) % len(FRUIT)]
        for k in range(n):
            m = move(x + r.uniform(-0.02, 0.02), k * 0.245, r.uniform(-0.03, 0.03), yaw=r.uniform(-0.09, 0.09))
            crate_shape(b, m, r)
        heap(b, m, r, 0.48, 0.32, 0.20, look, 0.042 if look != "fr_melon" else 0.085)
    if spill:
        look = FRUIT[seed % len(FRUIT)]
        for _ in range(11):
            ball(b, (r.gauss(0, 0.5) * stacks * 0.4, 0.038, 0.28 + abs(r.gauss(0, 0.3))), 0.04, look, detail=True, rings=4, sides=6, tone=vary(r, 0.14))


@saf(dust=0.35, dirt=0.6, reach=0.3)
def pottery(b, w=2.0, d=0.9, count=11, seed=0):
    """Jars, amphorae, tagines and stacked bowls set out on the ground."""
    r = rng("pots", seed)
    used = []
    for k in range(count * 3):
        if len(used) >= count:
            break
        kind = r.choice(("jar", "jar", "amphora", "bowl", "tagine", "vase"))
        s = r.uniform(0.9, 1.35)
        rad = max(q for q, _y in POTS[kind]) * s
        x, z = r.uniform(-w / 2 + rad, w / 2 - rad), r.uniform(-d / 2 + rad, d / 2 - rad)
        if any(math.hypot(x - a, z - c) < rad + q for a, c, q in used):
            continue
        used.append((x, z, rad))
        for q in range(r.randint(3, 6) if kind == "bowl" else 1):
            pot(b, kind, move(x, q * 0.05 * s, z, roll=0.0), r, size=s)


@saf(dust=0.2, dirt=0.0, ground=False, ao=0.4)
def lamp_string(b, length=5.0, count=7, sag=0.5, kind="lamps", seed=0):
    """A cable slung between two walls along x, hung with brass lamps or
    (`kind` "bulbs") bare bulbs. Origin at the middle, at the anchors' height."""
    r = rng("string", seed)
    line = hang((-length / 2, 0, 0), (length / 2, 0, 0), sag, 12)
    pipe(b, line, 0.007, "cable_black", 4, detail=True, cap=False)
    for k in range(count):
        t = (k + 0.5) / count
        x = -length / 2 + length * t
        y = -sag * 4 * t * (1 - t)
        if kind == "bulbs":
            lathe(b, [(0.016, 0.0), (0.016, -0.05)], "plastic_black", 6, m=move(x, y, 0), detail=True)
            ball(b, (x, y - 0.085, 0), 0.034, "gl_bulb" if r.random() > 0.2 else "enamel", detail=True, rings=5, sides=7, squash=1.2)
        else:
            drop = r.uniform(0.05, 0.35)
            pipe(b, [(x, y, 0), (x, y - drop, 0)], 0.004, "brass_old", 3, detail=True, cap=False)
            lamp_shape(b, move(x, y - drop, 0, yaw=r.random() * 6), r, r.uniform(0.28, 0.48), r.choice(("brass_old", "brass_bright", "copper")))


@saf(dust=0.2, dirt=0.4, reach=0.3)
def clothes_rail(b, w=1.7, h=1.65, count=14, seed=0):
    """A steel rail on feet, packed with robes and shirts on hangers."""
    r = rng("rail", seed)
    for s in (-1, 1):
        pipe(b, [(s * w / 2, 0.03, 0), (s * w / 2, h, 0)], 0.014, "galv", 6)
        pipe(b, [(s * w / 2, 0.03, -0.26), (s * w / 2, 0.03, 0.26)], 0.014, "galv", 6)
    pipe(b, [(-w / 2, h, 0), (w / 2, h, 0)], 0.014, "galv", 6)
    for k in range(count):
        x = -w / 2 + 0.1 + (w - 0.2) * (k + 0.5) / count + r.uniform(-0.02, 0.02)
        long = r.uniform(0.75, 1.3)
        look = r.choice(("cl_white", "cl_blue", "cl_sand", "cl_red", "cl_teal", "cl_plum", "cl_green", "cl_saffron", "cl_grey", "cl_black"))
        yaw = r.uniform(-0.16, 0.16)
        m = move(x, h - 0.05, 0, yaw=yaw)
        prof = [(-0.24, -0.10), (-0.08, -0.02), (0.08, -0.02), (0.24, -0.10)]
        for s in (-1, 1):
            g = []
            for i, (z, y) in enumerate(prof):
                f = 0.02 * math.sin(i * 2.1 + k)
                g.append([(s * 0.012, y, z), (s * 0.034 + f, -long * 0.5, z * 0.95), (s * 0.04 + f * 1.6, -long + r.uniform(-0.01, 0.01), z * 1.05)])
            cloth(b, g if s > 0 else g[::-1], look, sway=[[0, 0.15, 0.4]] * 4, tones=lambda i, j, t=vary(r, 0.1): t, m=m)
        if not coarse(b):
            # A sleeve hanging each side.
            for s in (-1, 1):
                g = [[(dx, -0.09, s * 0.23), (dx * 1.2, -0.36, s * 0.27), (dx * 1.2, -0.62, s * 0.26)] for dx in (-0.03, 0.04)]
                cloth(b, g, look, sway=[[0, 0.2, 0.5]] * 2, m=m)
            pipe(b, [(0, 0.0, 0), (0, 0.05, 0), (0, 0.075, 0.018)], 0.003, "galv", 3, m=m, detail=True, cap=False)


@saf(dust=0.35, dirt=0.6, reach=0.3)
def baskets(b, count=5, seed=0):
    """Woven baskets: stacked, nested, and one on its side."""
    r = rng("baskets", seed)

    def one(m, q, h, look):
        lathe(b, [(q * 0.72, 0), (q * 0.92, h * 0.4), (q, h * 0.92), (q * 1.05, h), (q * 0.98, h * 1.01), (q * 0.90, h * 0.9), (q * 0.66, h * 0.06), (0.0001, h * 0.05)], look, 14, m=m, tone=vary(r, 0.14))
        if not coarse(b):
            for s in (-1, 1):
                pts = [(s * (q * 0.95 + 0.02 * math.sin(PI * t)), h * 0.88 + 0.11 * math.sin(PI * t), (t - 0.5) * 0.2) for t in (0, 0.25, 0.5, 0.75, 1)]
                pipe(b, pts, 0.011, look, 5, m=m, detail=True)
    x = -0.35 * (count - 1) / 2
    for k in range(count):
        q = r.uniform(0.17, 0.30)
        look = r.choice(("wicker", "wicker_dark", "wicker"))
        if k == count - 1:
            one(move(x + 0.12, q, 0.18, yaw=r.uniform(-0.5, 0.5), pitch=PI / 2 - 0.15), q, q * 1.5, look)
        else:
            for j in range(r.randint(1, 3)):
                one(move(x, j * q * 0.45, r.uniform(-0.12, 0.12), yaw=r.random() * 6), q * (1 - j * 0.04), q * r.uniform(1.2, 1.6), look)
        x += q + 0.22


@saf(dust=0.2, dirt=0.0, ground=False, reach=0.15)
def scales(b, seed=0):
    """A brass balance on its stand, weights beside it: for a counter."""
    r = rng("scales", seed)
    lathe(b, crease([(0.09, 0), (0.09, 0.018), (0.05, 0.03), (0.018, 0.05), (0.014, 0.30), (0.024, 0.33), (0.0001, 0.37)]), "brass_old", 12, cap=False)
    tilt = r.uniform(-0.14, 0.14)
    m = move(0, 0.33, 0, roll=tilt)
    pipe(b, [(-0.24, 0.0, 0), (0, 0.012, 0), (0.24, 0.0, 0)], 0.009, "brass_old", 6, m=m)
    for s in (-1, 1):
        p = m @ K.Vector((s * 0.235, 0, 0))
        for k in range(3):
            a = TAU * k / 3
            pipe(b, [tuple(p), (p.x + math.cos(a) * 0.1, p.y - 0.2, math.sin(a) * 0.1)], 0.0025, "brass_old", 3, detail=True, cap=False)
        lathe(b, [(0.03, -0.028), (0.08, -0.018), (0.112, 0.004), (0.108, 0.006), (0.075, -0.012), (0.0001, -0.02)], "brass_bright", 14, m=move(p.x, p.y - 0.2, 0), cap=False)
    for k in range(4):
        q = 0.024 - k * 0.004
        lathe(b, crease([(q, 0), (q, q * 1.6), (q * 0.4, q * 1.8), (q * 0.55, q * 2.4), (0.0001, q * 2.6)]), "brass_old", 8, m=move(0.13 + k * 0.05, 0, 0.11), cap=False)


@saf(dust=0.45, dirt=0.7, reach=0.35)
def handcart(b, load="sacks", seed=0):
    """A two-wheeled market barrow, 1.9 m with its shafts, resting on its leg;
    `load`: sacks, crates, rugs, or None. Shafts toward -x."""
    r = rng("cart", seed)
    y = 0.62
    for k in range(6):
        z0 = -0.42 + 0.84 * k / 6
        box(b, -0.62, 0.72, y, y + 0.03, z0 + 0.003, z0 + 0.137, "tb_turquoise" if seed % 2 else "tb_bare", 0.004, r=r, wear=0.8, tone=vary(r, 0.14), warp=0.003)
    for s in (-1, 1):
        box(b, -1.25, 0.76, y - 0.07, y, s * 0.36 - 0.03, s * 0.36 + 0.03, "tb_dark", 0.008, r=r, wear=0.5)
        box(b, -0.60, 0.72, y + 0.03, y + 0.24, s * 0.43 - 0.012, s * 0.43 + 0.012, "tb_blue" if seed % 2 else "tb_green", 0.005, r=r, wear=0.8)
        wheel(b, move(0.12, 0.40, s * 0.52, yaw=PI / 2), 0.40, r)
        box(b, -0.55, -0.49, 0, y - 0.07, s * 0.28 - 0.03, s * 0.28 + 0.03, "tb_dark", 0.006, r=r, wear=0.5)
    box(b, 0.70, 0.725, y + 0.03, y + 0.24, -0.42, 0.42, "tb_blue" if seed % 2 else "tb_green", 0.005, r=r, wear=0.8)
    pipe(b, [(0.12, 0.40, -0.52), (0.12, 0.40, 0.52)], 0.022, "st_iron", 6)
    box(b, 0.05, 0.19, 0.40, y - 0.07, -0.33, -0.27, "tb_dark")
    box(b, 0.05, 0.19, 0.40, y - 0.07, 0.27, 0.33, "tb_dark")
    if load == "sacks":
        for x, z in ((-0.30, -0.18), (0.18, 0.17), (0.42, -0.2)):
            sack_shape(b, move(x, y + 0.03, z), r, 0.19, 0.34, fill=r.choice(SPICES))
        lying_sack(b, move(-0.12, y + 0.03, 0.2, yaw=0.3), r)
    elif load == "crates":
        for x in (-0.30, 0.30):
            m = move(x, y + 0.03, 0, yaw=PI / 2 + r.uniform(-0.05, 0.05))
            crate_shape(b, m, r, 0.7, 0.5)
            heap(b, m, r, 0.64, 0.44, 0.21, r.choice(FRUIT[:4]))
    elif load == "rugs":
        for k in range(4):
            rolled_rug(b, move(-0.7, y + 0.13 + (k // 3) * 0.17, -0.22 + (k % 3) * 0.21 + (k // 3) * 0.1, roll=-PI / 2), r, 1.45)


def wheel(b, m, rad, r, look="tb_dark", tyre="st_iron"):
    """A spoked cart wheel in the plane of `m`, hub along z."""
    lathe(b, [(rad * 0.90, -0.026), (rad, -0.026), (rad, 0.026), (rad * 0.90, 0.026), (rad * 0.90, -0.026)], tyre if coarse(b) else look, 20, m=m @ move(pitch=PI / 2), smooth=False, cap=False)
    lathe(b, [(rad * 1.0, -0.022), (rad * 1.012, -0.022), (rad * 1.012, 0.022), (rad * 1.0, 0.022)], tyre, 20, m=m @ move(pitch=PI / 2), cap=False)
    lathe(b, crease([(0.05, -0.07), (0.06, -0.03), (0.06, 0.03), (0.05, 0.07)]), look, 9, m=m @ move(pitch=PI / 2))
    for k in range(5 if coarse(b) else 10):
        a = TAU * k / (5 if coarse(b) else 10)
        box(b, -0.014, 0.014, 0.05, rad * 0.92, -0.012, 0.012, look, m=m @ move(roll=a), tone=vary(r, 0.12), skip="ud")


def lying_sack(b, m, r, length=0.62, rad=0.15, look="sack"):
    """A full sack tied at the neck, lying down along x."""
    p = [(0.02, 0), (rad * 0.75, 0.02), (rad, length * 0.22), (rad * 1.04, length * 0.55), (rad * 0.8, length * 0.84), (rad * 0.28, length * 0.95), (rad * 0.4, length * 1.04)]
    lathe(b, p, look, 11, m=m @ move(-length / 2, rad * 0.86, 0, roll=-PI / 2) @ K.Matrix.Diagonal((0.85, 1, 1.12, 1)), wobble=0.06, r=r, tone=vary(r, 0.14))


@saf(dust=0.4, dirt=0.5, reach=0.3)
def folded_trestle(b, seed=0):
    """A stall packed up: trestles, planks and a rolled canvas leaning on a
    wall. Origin on the wall at the ground."""
    r = rng("trestle", seed)
    for k in range(5):
        x = -0.55 + k * 0.2 + r.uniform(-0.03, 0.03)
        ln = r.uniform(1.9, 2.4)
        box(b, -0.09, 0.09, 0, ln, 0, 0.03, "tb_grey", 0.004, m=move(x, 0, 0.42 + (k % 2) * 0.035, pitch=-0.18, roll=r.uniform(-0.04, 0.04)), r=r, wear=0.5, tone=vary(r, 0.14))
    for k in range(2):
        m = move(0.62 + k * 0.06, 0, 0.36 + k * 0.1, pitch=-0.2, yaw=0.15)
        for s in (-1, 1):
            box(b, s * 0.34 - 0.03, s * 0.34 + 0.03, 0, 0.9, 0, 0.04, "tb_bare", 0.005, m=m, r=r, wear=0.6)
        for y in (0.14, 0.82):
            box(b, -0.4, 0.4, y, y + 0.07, 0.04, 0.07, "tb_bare", 0.005, m=m, r=r, wear=0.6)
    lathe(b, [(0.09, 0), (0.10, 1.0), (0.085, 2.0)], "sack_pale", 9, m=move(1.12, 0, 0.36, pitch=-0.17), wobble=0.1, r=r)
    for y in (0.4, 1.1, 1.7):
        lathe(b, [(0.104, y), (0.104, y + 0.03)], "rope", 9, m=move(1.12, 0, 0.36, pitch=-0.17), cap=False, detail=True)


@saf(dust=0.3, dirt=0.7, reach=0.35)
def flour_sacks(b, count=9, seed=0):
    """Filled sacks thrown in a pile, one split and spilling."""
    r = rng("flour", seed)
    k = 0
    layer = 0
    while k < count:
        n = max(1, 4 - layer)
        for i in range(n):
            if k >= count:
                break
            m = move((i - (n - 1) / 2) * 0.32 + r.uniform(-0.04, 0.04), layer * 0.235, r.uniform(-0.06, 0.06), yaw=PI / 2 + r.uniform(-0.14, 0.14))
            lying_sack(b, m, r, 0.74, 0.165, r.choice(("sack_pale", "sack_pale", "sack")))
            if i == n // 2 and not coarse(b):
                K.decal(b, "stencil_flour", 0.26, m @ move(-0.02, 0.303, 0, pitch=-PI / 2, yaw=PI / 2), z=0.004)
            k += 1
        layer += 1
    lathe(b, [(0.34, 0.0), (0.2, 0.05), (0.06, 0.10), (0.0001, 0.11)], "sp_salt", 12, m=move(0.5, 0, 0.42), wobble=0.12, r=r, cap=False)


@saf(dust=0.3, dirt=0.5, reach=0.4)
def tea_corner(b, stools=3, seed=0):
    """A low brass tray table with a teapot and glasses, leather poufs and
    stools round it."""
    r = rng("tea", seed)
    lathe(b, crease([(0.33, 0.40), (0.35, 0.41), (0.35, 0.43), (0.33, 0.42), (0.0001, 0.42)]), "brass_bright", 20, cap=False)
    for k in range(3):
        a = TAU * k / 3
        pipe(b, [(math.cos(a) * 0.26, 0, math.sin(a) * 0.26), (-math.cos(a) * 0.2, 0.40, -math.sin(a) * 0.2)], 0.014, "tb_walnut", 5)
    teapot(b, move(0.05, 0.42, -0.04, yaw=r.random() * 6), r, "brass_old", 1.05)
    for k in range(4):
        a = TAU * k / 4 + 0.5
        lathe(b, [(0.018, 0), (0.024, 0.07)], "glass_shop" if k % 2 else "glass_red", 7, m=move(math.cos(a) * 0.2, 0.42, math.sin(a) * 0.2), detail=True)
    for k in range(stools):
        a = TAU * k / stools + r.uniform(-0.2, 0.2) + 0.6
        m = move(math.cos(a) * 0.72, 0, math.sin(a) * 0.72, yaw=r.random() * 6)
        if k % 2:
            lathe(b, [(0.2, 0), (0.25, 0.08), (0.255, 0.2), (0.2, 0.30), (0.0001, 0.32)], r.choice(("leather", "cushion_red", "cushion_teal")), 14, m=m, cap=False)
        else:
            if r.random() < 0.4:
                m = m @ move(0, 0.15, 0, roll=PI / 2)
            box(b, -0.17, 0.17, 0.38, 0.41, -0.17, 0.17, "tb_turquoise", 0.01, m=m, r=r, wear=0.7)
            for sx in (-1, 1):
                for sz in (-1, 1):
                    pipe(b, [(sx * 0.15, 0, sz * 0.15), (sx * 0.12, 0.38, sz * 0.12)], 0.016, "tb_turquoise", 5, m=m)
