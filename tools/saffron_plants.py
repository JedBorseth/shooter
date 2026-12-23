"""Saffron's plants: date palms, bougainvillea, an olive and a fig, pots,
grass and scrub. Leaves are cards from textures/saffron/foliage.png
(tools/saffron_atlas.py), alpha-tested; trunks are solid. Each frond and crown
also lays plain blades in the `shadow_only` look, for a builder that keeps
see-through materials out of its shadow proxy.
"""

from __future__ import annotations

import math

import saffron_kit as K
from mathutils import Matrix, Vector, noise
from saffron_kit import PI, TAU, add, ball, box, coarse, lathe, move, pipe, rng, saf, vary


def leaf_card(b, name, m, w, h, r=None, bend=0.12, tone=(1, 1, 1), sway=0.5, shade=False):
    """A plant picture standing on `m`'s origin, facing its +z, a little
    curved so it never shows edge-on as a line."""
    n = 1 if coarse(b) else 2
    grid, sways = [], []
    for i in range(n + 1):
        u = i / n * 2 - 1
        col, sw = [], []
        for j in range(n + 1):
            v = 1 - j / n
            col.append((u * w / 2, v * h, bend * w * (u * u - 0.5) + bend * h * v * v * 0.6))
            sw.append(sway * v * v)
        grid.append(col)
        sways.append(sw)
    K.picture(b, name, grid, tones=tone, m=m, sheet_="foliage", look="leaf", sway=sways)
    if shade:
        q = 0.36
        add(b, "shadow_only", [(-w * q, h * 0.12, 0), (w * q, h * 0.12, 0), (w * q * 0.8, h * 0.85, 0), (-w * q * 0.8, h * 0.85, 0)], [(0, 1, 2, 3)], m=m)


def tint(r, base=(1, 1, 1), spread=0.12, dusty=0.0):
    k = r.uniform(1 - spread * 1.6, 1.0)
    return tuple(min(1.0, c * k * (1 - dusty) + dusty * d) for c, d in zip(base, (0.86, 0.76, 0.60)))


def tuft(b, name, m, r, w, h, cards=3, tone=(1, 1, 1), sway=0.6):
    """Crossed cards: a clump of grass, a small bush."""
    if coarse(b):
        cards = max(2, cards - 1)
    a0 = r.random() * PI
    for k in range(cards):
        a = a0 + PI * k / cards + r.uniform(-0.15, 0.15)
        s = r.uniform(0.85, 1.12)
        leaf_card(b, name if isinstance(name, str) else r.choice(name), m @ move(r.uniform(-0.06, 0.06) * w, 0, r.uniform(-0.06, 0.06) * w, yaw=a), w * s, h * s, tone=tint(r, tone), sway=sway)


def crown(b, names, m, r, size, count, card, tone=(1, 1, 1), hollow=0.5, sway=0.5, drop=0.0):
    """A leafy mass: cards spread over an ellipsoid `size` (half extents),
    each facing outward, darker within and below."""
    if coarse(b):
        count, card = max(5, count * 2 // 5), card * 1.45
    for k in range(count):
        y = 1 - 2 * (k + 0.5) / count
        a = k * 2.39996 + r.uniform(-0.3, 0.3)
        rad = math.sqrt(max(0.0, 1 - y * y))
        d = Vector((math.cos(a) * rad, y, math.sin(a) * rad))
        q = r.uniform(hollow, 1.0)
        p = Vector((d.x * size[0], d.y * size[1], d.z * size[2])) * q
        s = card * r.uniform(0.75, 1.2)
        light = 0.52 + 0.30 * q + 0.18 * max(-0.6, d.y)
        t = tuple(min(1.0, c * light) for c in tint(r, tone))
        mm = m @ move(p.x, p.y, p.z, yaw=math.atan2(d.x, d.z) + r.uniform(-0.6, 0.6), pitch=-d.y * 0.7 + r.uniform(-0.3, 0.3), roll=r.uniform(-0.5, 0.5) + (PI if drop and r.random() < drop else 0)) @ move(0, -s * 0.45, 0)
        leaf_card(b, r.choice(names), mm, s * 1.05, s, r, tone=t, sway=sway, shade=k % 2 == 0)


def limb(b, points, r0, r1, look="bark_olive", sides=8, r=None, knots=0.12, m=None):
    """A tapering, slightly knotted trunk or branch through `points`."""
    n = len(points)
    if coarse(b):
        sides = 5
    pts = [Vector(p) for p in points]
    v, f = [], []
    side = None
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.orthogonal().normalized() if side is None else (side - d * side.dot(d)).normalized()
        up = d.cross(side)
        rad = K.lerp(r0, r1, (i / (n - 1)) ** 0.8)
        for k in range(sides):
            a = TAU * k / sides
            q = rad * (1 + knots * 2 * noise.noise((p.x * 3 + math.cos(a) * 1.3, p.y * 2.2, p.z * 3 + math.sin(a) * 1.3)))
            v.append(tuple(p + (side * math.cos(a) + up * math.sin(a)) * q))
    for i in range(n - 1):
        for k in range(sides):
            c = (k + 1) % sides
            f.append((i * sides + k, i * sides + c, (i + 1) * sides + c, (i + 1) * sides + k))
    f.append(tuple(range((n - 1) * sides, n * sides)))
    add(b, look, v, f, True, m=m)


def frond(b, m, r, length, droop, name, width=0.95, tone=(1, 1, 1), fold=0.32, twist=0.0, sway=1.0, rib=True):
    """A palm leaf from `m`'s origin, rising along +y and falling over toward
    +z: the picture's stalk at the origin."""
    n = 3 if coarse(b) else 6
    pts = []
    p, a = Vector((0, 0, 0)), 0.0
    step = length / n
    path = [(Vector(p), a)]
    for k in range(n):
        a += droop / n * (0.55 + 0.9 * (k + 0.5) / n)
        p = p + Vector((0, math.cos(a), math.sin(a))) * step
        path.append((Vector(p), a))
    grid = [[], [], []]
    sways = [[], [], []]
    for k in range(n, -1, -1):
        p, a = path[k]
        t = k / n
        up = Vector((0, math.sin(a), -math.cos(a)))
        w = width / 2
        for c, u in enumerate((-1, 0, 1)):
            q = p + Vector((u * w, 0, 0)) - up * (abs(u) * w * fold) + up * (u * twist * t * w)
            grid[c].append(tuple(q))
            sways[c].append(sway * t ** 1.6)
    K.picture(b, name, grid, tones=tone, m=m, sheet_="foliage", look="leaf", sway=sways)
    # Plain blades for shadows: about as much of the light as the leaf stops.
    v, f = [], []
    for k in range(0, n + 1, 1 if not coarse(b) else 3):
        p, _a = path[k]
        w = width * 0.30 * math.sin(PI * min(0.96, 0.12 + 0.86 * k / n))
        v += [(p.x - w, p.y, p.z), (p.x + w, p.y, p.z)]
        i = len(v) // 2 - 1
        if i:
            f.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
    add(b, "shadow_only", v, f, True, m=m)
    del pts, rib


@saf(dust=0.3, dirt=0.5, reach=0.5, ao=0.6)
def date_palm(b, h=7.5, lean=0.35, fronds=26, wind=0.0, dates=True, skirt=True, seed=0):
    """A date palm, `h` to the crown's heart (its leaves reach about 1.6 m
    higher and 3 m out), leaning `lean` metres toward +x. `wind` 0 to 1 sweeps
    the crown toward +x. Fronds arch up, out, and down in rings; old ones hang
    dead against the trunk (`skirt`)."""
    r = rng("palm", seed)
    # The trunk: a stack of old leaf bases, slightly bulged at foot and head.
    bend = [Vector((lean * (t ** 1.7) + 0.05 * math.sin(t * 5 + seed), h * t, 0.12 * math.sin(t * 3.1 + seed))) for t in [i / 14 for i in range(15)]]

    def axis(y):
        t = max(0.0, min(0.9999, y / h)) * 14
        i = int(t)
        return bend[i].lerp(bend[i + 1], t - i)

    def rad(y):
        t = y / h
        return 0.17 + 0.10 * math.exp(-y / 0.30) + 0.05 * K.smoothstep(0.80, 0.97, t) + 0.02 * math.sin(y * 1.3 + seed)
    ring = 0.75 if coarse(b) else 0.095
    sides = 7 if coarse(b) else 18
    n = max(4, round(h / ring))
    v, f, tones = [], [], []
    for i in range(n + 1):
        for lip in ((0,) if coarse(b) else (0, 1)):
            y = h * i / n + (0.0 if not lip else ring * 0.80)
            if y > h:
                continue
            c = axis(y)
            for k in range(sides):
                a = TAU * k / sides
                # Cut leaf bases: pointed scales, each row between the last's.
                tip = (k + i) % 2 and not coarse(b)
                q = rad(y) + ((0.024 if tip else -0.004) if lip else (0.002 if tip else -0.012))
                v.append((c.x + math.cos(a) * q, y + ((0.055 if tip else -0.05) if lip and not coarse(b) else 0.0) * ring / 0.17, c.z + math.sin(a) * q))
                g = 0.8 + 0.4 * r.random()
                tones.append((0.60 * g, 0.49 * g, 0.35 * g, 0.75) if lip and tip else (0.27, 0.20, 0.135, 0.7) if not lip else (0.44, 0.35, 0.245, 0.65))
    rows = len(v) // sides
    for i in range(rows - 1):
        for k in range(sides):
            c = (k + 1) % sides
            f.append((i * sides + k, (i + 1) * sides + k, (i + 1) * sides + c, i * sides + c))
    add(b, "palm_boot", v, f, True, color=("tone", [K._tone(t) for t in tones]))
    heart = axis(h)
    if not coarse(b):
        # Cut stalks under the crown.
        for k in range(30):
            y = h - 0.05 - 0.75 * (k / 30)
            a = k * 2.39996
            c = axis(y)
            q = rad(y)
            mm = move(c.x, y, c.z, yaw=-a + PI / 2) @ move(0, 0, q - 0.03, pitch=0.42)
            ln = r.uniform(0.16, 0.36)
            box(b, -0.050, 0.050, -0.03, ln, -0.018, 0.022, "palm_boot", 0.0, m=mm, taper=0.45, tone=vary(r, 0.25))
    # The crown.
    push = Vector((1, 0, 0)) * wind
    count = fronds if not coarse(b) else max(9, fronds // 2)
    for k in range(count):
        t = (k + 0.5) / count  # 0 the newest, upright; 1 the oldest, hanging
        a = k * 2.39996 + r.uniform(-0.18, 0.18)
        tilt = 0.12 + 1.42 * t ** 0.85 + r.uniform(-0.08, 0.08)
        length = h * 0.0 + r.uniform(2.6, 3.3) * (0.80 + 0.35 * math.sin(PI * min(1.0, t + 0.25)))
        droop = 0.75 + 0.75 * t + r.uniform(-0.12, 0.2)
        d = Vector((math.sin(a) * math.sin(tilt), math.cos(tilt), math.cos(a) * math.sin(tilt)))
        d = (d + push * 0.75).normalized()
        yaw, pitch = math.atan2(d.x, d.z), math.acos(max(-1.0, min(1.0, d.y)))
        old = t > 0.88
        name = "palm_dry" if old and r.random() < 0.6 else r.choice(("palm_a", "palm_b"))
        light = 1.0 - 0.28 * t
        mm = move(heart.x, h + 0.02 - 0.28 * t, heart.z, yaw=yaw) @ move(pitch=pitch) @ move(0, 0.06, 0.03, yaw=r.uniform(-0.35, 0.35))
        frond(b, mm, r, length * (1.35 if coarse(b) and False else 1.0), droop, name, r.uniform(0.95, 1.2) * (1.35 if coarse(b) else 1.0), tone=tuple(light * c for c in tint(r, (1.0, 0.98, 0.88), 0.1, 0.10)), twist=r.uniform(-0.3, 0.3))
    if skirt:
        for k in range(5 if coarse(b) else 9):
            a = k * 2.39996 + 0.7
            mm = move(heart.x, h - 0.45 - 0.25 * r.random(), heart.z, yaw=a) @ move(0, 0, rad(h) * 0.8, pitch=2.35 + r.uniform(-0.15, 0.25))
            frond(b, mm, r, r.uniform(1.5, 2.3), 0.55, "palm_dry", 0.75, tone=tint(r, (0.92, 0.88, 0.80), 0.16), sway=0.45)
    if dates:
        for k in range(4):
            a = 0.6 + k * 1.7
            d = Vector((math.sin(a), 0, math.cos(a)))
            p0 = heart + Vector((0, -0.15, 0)) + d * 0.18
            p1, p2 = p0 + d * 0.45 + Vector((0, 0.05, 0)), p0 + d * 0.62 + Vector((0, -0.55, 0))
            pipe(b, [tuple(p0), tuple(p1), tuple(p1.lerp(p2, 0.5) + d * 0.05), tuple(p2)], 0.018, "fr_lemon", 4, detail=True)
            for q in range(4 if coarse(b) else 26):  # strings of small fruit in a long tapered bunch
                t = q / (4 if coarse(b) else 26)
                spread = 0.13 * (1.0 - 0.6 * t)
                c = p2 + Vector((r.uniform(-spread, spread), 0.16 - 0.55 * t, r.uniform(-spread, spread)))
                ball(b, tuple(c), r.uniform(0.10, 0.12) if coarse(b) else r.uniform(0.028, 0.042), "sp_cumin" if q % 3 else "tb_yellow", rings=3, sides=5)


@saf(dust=0.3, dirt=0.4, reach=0.4, ao=0.5)
def young_palm(b, h=1.0, fronds=15, seed=0):
    """A young or fan-less palm, its crown near the ground: a shrub 2.5 m
    across, for planters and yards."""
    r = rng("ypalm", seed)
    lathe(b, [(0.20, 0), (0.24, h * 0.4), (0.20, h), (0.0001, h + 0.05)], "palm_bark", 9, wobble=0.1, r=r)
    for k in range(fronds if not coarse(b) else fronds // 2):
        t = (k + 0.5) / (fronds if not coarse(b) else fronds // 2)
        a = k * 2.39996
        mm = move(0, h, 0, yaw=a) @ move(pitch=0.15 + 1.05 * t)
        frond(b, mm, r, r.uniform(1.3, 1.75), 0.9 + 0.4 * t, r.choice(("palm_a", "palm_b")), 0.62, tone=tint(r, (1, 1, 0.92), 0.12, 0.08))


@saf(dust=0.2, dirt=0.3, ground=False, reach=0.4, ao=0.5)
def bougainvillea(b, w=3.2, h=2.6, drop=1.3, color="pink", trunk=True, seed=0):
    """Bougainvillea climbing a wall and spilling over its top: `w` wide along
    x, the wall's face at z = 0, its top at y = `h`, the flowers falling `drop`
    in front and a little behind. `color`: pink or orange. `trunk`: stems from
    the ground."""
    r = rng("boug", seed)
    names = {"pink": ("boug_a", "boug_b", "boug_a"), "orange": ("boug_c", "boug_b" if False else "boug_c")}[color]
    count = round(w * (6 if coarse(b) else 14))
    for k in range(count):
        t = r.random()
        x = (r.random() - 0.5) * w
        edge = 1 - abs(x / w * 2) ** 2.5
        fall = drop * (0.25 + 0.75 * noise.noise((x * 1.1, seed, 1.7)) ** 2 * 2.2 + 0.35 * r.random()) * edge
        y = h + 0.12 - fall * t
        z = 0.10 + 0.24 * math.sin(PI * min(1.0, t + 0.15)) * edge + r.uniform(0, 0.10)
        s = r.uniform(0.50, 0.85) * (1.35 if coarse(b) else 1.0)
        light = 0.66 + 0.34 * min(1.0, z / 0.32)
        mm = move(x, y, z, yaw=r.uniform(-0.7, 0.7), pitch=r.uniform(-0.1, 0.55), roll=PI + r.uniform(-0.9, 0.9) if t > 0.25 else r.uniform(-0.8, 0.8)) @ move(0, -s * 0.45, 0)
        leaf_card(b, r.choice(names), mm, s * 1.1, s, r, tone=tuple(light * c for c in tint(r)), sway=0.35, shade=k % 2 == 0)
    for k in range(round(w * (2 if coarse(b) else 4))):
        x = (r.random() - 0.5) * w * 0.9
        s = r.uniform(0.5, 0.8)
        mm = move(x, h - 0.05, r.uniform(-0.35, 0.05), yaw=r.uniform(-0.5, 0.5), pitch=r.uniform(-0.9, -0.2))
        leaf_card(b, r.choice(names), mm, s * 1.2, s, r, tone=tint(r), sway=0.4)
    if trunk:
        for k in range(3):
            x0 = r.uniform(-0.12, 0.12)
            x1 = (k - 1) * w * 0.28 + r.uniform(-0.2, 0.2)
            pts = [(K.lerp(x0, x1, (i / 7) ** 1.3) + 0.07 * math.sin(i * 1.7 + k), h * i / 7, 0.07 + 0.03 * math.sin(i * 2.3 + k)) for i in range(8)]
            limb(b, pts, 0.05 - 0.012 * k, 0.02, "bark_olive", 6, r)


@saf(dust=0.3, dirt=0.5, reach=0.6, ao=0.5)
def tree(b, kind="olive", h=4.2, spread=2.0, seed=0):
    """A small tree: "olive" (a twisted split trunk, silver leaves) or "fig" (a
    low forked trunk, broad dark leaves). `h` to its top, `spread` its radius."""
    r = rng("tree", kind, seed)
    fork = h * (0.34 if kind == "olive" else 0.24)
    names = ("olive_a", "olive_b") if kind == "olive" else ("fig",)
    arms = 5 if kind == "olive" else 6
    base = [(0.10 * math.sin(i * 1.4 + seed), fork * i / 4, 0.10 * math.cos(i * 1.9 + seed) - 0.1) for i in range(5)]
    limb(b, base, 0.27 if kind == "olive" else 0.2, 0.17, "bark_olive", 11, r, 0.28)
    if kind == "olive":
        limb(b, [(x + 0.13 * math.cos(i), y, z + 0.13 * math.sin(i * 1.3)) for i, (x, y, z) in enumerate(base)], 0.17, 0.11, "bark_olive", 8, r, 0.3)
    top = Vector(base[-1])
    for k in range(arms):
        a = TAU * k / arms + r.uniform(-0.3, 0.3)
        reach = spread * r.uniform(0.45, 0.7)
        rise = (h - fork) * r.uniform(0.40, 0.70)
        end = top + Vector((math.cos(a) * reach, rise, math.sin(a) * reach))
        mid = top.lerp(end, 0.5) + Vector((math.cos(a + 1.5) * 0.12, 0.12, math.sin(a + 1.5) * 0.12))
        limb(b, [tuple(top - Vector((0, 0.08, 0))), tuple(top.lerp(mid, 0.6)), tuple(mid), tuple(end)], 0.10, 0.03, "bark_olive", 6, r, 0.2)
        size = (spread * 0.50, (h - fork) * 0.27, spread * 0.50)
        crown(b, names, move(end.x, end.y + 0.05, end.z), r, size, 15, 0.95 if kind == "olive" else 0.85, tone=(1.0, 1.0, 0.96), hollow=0.35, sway=0.3)
    crown(b, names, move(top.x, h - (h - fork) * 0.30, top.z), r, (spread * 0.62, (h - fork) * 0.30, spread * 0.62), 20, 1.0, tone=(1.0, 1.0, 0.96), hollow=0.35, sway=0.3)


POT_PLANTS = ("pot_a", "pot_b", "pot_a", "blade", "fig", "boug_b")


def potted(b, m, r, kind=None, size=1.0, pot_look=None):
    """One pot with something growing in it (or dried out)."""
    kind = kind or r.choice(POT_PLANTS)
    style = r.choice(("round", "tin", "round", "square"))
    h = 0.30 * size * r.uniform(0.85, 1.25)
    q = 0.17 * size * r.uniform(0.9, 1.2)
    look = pot_look or r.choice(("clay", "clay", "clay_pale", "gl_teal", "gl_blue", "tb_white" if False else "clay"))
    if style == "tin":
        look = r.choice(("st_blue", "st_yellow", "galv", "st_red"))
        lathe(b, [(q * 0.92, 0), (q * 0.94, h * 0.32), (q * 0.97, h * 0.34), (q * 0.94, h * 0.36), (q * 0.94, h), (q * 0.88, h), (q * 0.88, h * 0.90)], look, 14, m=m, cap=False)
    elif style == "square":
        w = q * 1.1
        box(b, -w, w, 0, h, -w, w, look, 0.012, m=m, taper=-0.12)
    else:
        lathe(b, [(q * 0.66, 0), (q * 0.95, h * 0.80), (q * 1.08, h * 0.80), (q * 1.10, h), (q * 0.95, h), (q * 0.92, h * 0.88)], look, 14, m=m, cap=False)
    lathe(b, [(q * 1.0, h * 0.89), (0.0001, h * 0.92)], "dust_ground" if False else "fr_date", 10, m=m, cap=False)
    top = m @ move(0, h * 0.86, 0)
    if kind == "blade":
        n = 6 if coarse(b) else 11
        for k in range(n):
            a = k * 2.39996
            ln = r.uniform(0.35, 0.62) * size
            leaf_card(b, "blade", top @ move(math.cos(a) * 0.04, 0, math.sin(a) * 0.04, yaw=a) @ move(pitch=r.uniform(0.15, 0.65)), 0.075 * size, ln, bend=0.35, tone=tint(r), sway=0.1)
    else:
        w = {"pot_a": 0.62, "pot_b": 0.66, "fig": 0.9, "boug_b": 0.8, "twigs": 0.6}.get(kind, 0.6) * size
        tuft(b, kind, top @ move(0, -0.03, 0), r, w, w * 1.02, 3, sway=0.25)


@saf(dust=0.25, dirt=0.5, reach=0.25)
def pots(b, w=1.6, d=0.5, count=5, seed=0):
    """A row of potted plants in clay, glaze, and old oil tins, some dried
    out; stands on the ground, a doorstep, or a roof."""
    r = rng("pots", seed)
    for k in range(count):
        x = -w / 2 + w * (k + 0.5) / count + r.uniform(-0.05, 0.05)
        kind = "twigs" if r.random() < 0.15 else POT_PLANTS[(k + seed) % len(POT_PLANTS)]
        potted(b, move(x, 0, r.uniform(-0.5, 0.5) * d, yaw=r.random() * TAU), r, kind, r.uniform(0.75, 1.3))


@saf(dust=0.1, dirt=0.2, reach=0.2, ao=0.3)
def grass(b, w=1.6, d=1.0, count=9, kind="dry", seed=0):
    """Tufts along a wall's foot or a kerb. `kind`: dry, green, scrub."""
    r = rng("grass", kind, seed)
    names = {"dry": ("grass_dry", "grass_dry_b", "grass_dry"), "green": ("grass_green", "grass_dry_b", "grass_green"), "scrub": ("scrub", "twigs", "scrub")}[kind]
    for _ in range(count):
        s = r.uniform(0.25, 0.55) * (1.8 if kind == "scrub" else 1.0)
        tuft(b, names, move((r.random() - 0.5) * w, -0.01, (r.random() - 0.5) * d), r, s * 1.25, s, 2 if coarse(b) else 3, tone=(1, 0.98, 0.94), sway=0.5)


@saf(dust=0.35, dirt=0.7, reach=0.45)
def planter(b, w=2.5, d=1.5, h=0.62, plant="mixed", look="pl_chalk", tiles=True, seed=0):
    """A masonry planter with a tile band and a worn stone cap, 1.05 m high or
    more with what grows in it (`plant`: mixed, palm, dead)."""
    r = rng("planter", seed)
    t = 0.18
    for x0, x1, z0, z1 in ((-w / 2, w / 2, d / 2 - t, d / 2), (-w / 2, w / 2, -d / 2, -d / 2 + t), (-w / 2, -w / 2 + t, -d / 2 + t, d / 2 - t), (w / 2 - t, w / 2, -d / 2 + t, d / 2 - t)):
        box(b, x0, x1, 0, h - 0.06, z0, z1, look, 0.012, r=r, wear=0.6)
    for x0, x1, z0, z1 in ((-w / 2 - 0.04, w / 2 + 0.04, d / 2 - t - 0.02, d / 2 + 0.04), (-w / 2 - 0.04, w / 2 + 0.04, -d / 2 - 0.04, -d / 2 + t + 0.02), (-w / 2 - 0.04, -w / 2 + t + 0.02, -d / 2 + t, d / 2 - t), (w / 2 - t - 0.02, w / 2 + 0.04, -d / 2 + t, d / 2 - t)):
        n = max(1, round(max(x1 - x0, z1 - z0) / 0.62))
        for k in range(n):
            if x1 - x0 > z1 - z0:
                a, c = K.lerp(x0, x1, k / n), K.lerp(x0, x1, (k + 1) / n)
                box(b, a + 0.003, c - 0.003, h - 0.06, h + r.uniform(-0.004, 0.006), z0, z1, "stone_worn", 0.018, r=r, wear=1.0, tone=vary(r, 0.08))
            else:
                a, c = K.lerp(z0, z1, k / n), K.lerp(z0, z1, (k + 1) / n)
                box(b, x0, x1, h - 0.06, h + r.uniform(-0.004, 0.006), a + 0.003, c - 0.003, "stone_worn", 0.018, r=r, wear=1.0, tone=vary(r, 0.08))
    if tiles:
        for s in (-1, 1):
            box(b, -w / 2 + 0.05, w / 2 - 0.05, 0.16, h - 0.14, s * (d / 2 - 0.005), s * (d / 2 + 0.008), "zellige", 0.003)
            box(b, s * (w / 2 - 0.005), s * (w / 2 + 0.008), 0.16, h - 0.14, -d / 2 + 0.05, d / 2 - 0.05, "zellige", 0.003)
    K.slab(b, [(-w / 2 + t, -d / 2 + t), (w / 2 - t, -d / 2 + t), (w / 2 - t, d / 2 - t), (-w / 2 + t, d / 2 - t)], h - 0.16, h - 0.09, "fr_date") if False else box(b, -w / 2 + t, w / 2 - t, h - 0.3, h - 0.10, -d / 2 + t, d / 2 - t, "dust_ground")
    m = move(0, h - 0.11, 0)
    if plant == "palm":
        for k in range(18 if not coarse(b) else 9):
            a = k * 2.39996
            frond(b, m @ move(0, 0.25, 0, yaw=a) @ move(pitch=0.12 + 0.055 * k), r, r.uniform(1.0, 1.4), 1.1, r.choice(("palm_a", "palm_b")), 0.55, tone=tint(r, (1, 1, 0.92), 0.12, 0.08))
        lathe(b, [(0.15, 0), (0.17, 0.2), (0.0001, 0.32)], "palm_boot", 8, m=m)
        for _ in range(5):
            tuft(b, ("grass_dry", "grass_green"), m @ move(r.uniform(-0.4, 0.4) * w, 0, r.uniform(-0.3, 0.3) * d), r, 0.45, 0.32)
    else:
        names = ("twigs", "grass_dry", "scrub") if plant == "dead" else ("pot_b", "pot_a", "fig", "scrub", "grass_green", "boug_b")
        nx = max(2, round(w / 0.5))
        for i in range(nx):
            for j in range(2):
                name = r.choice(names)
                s = r.uniform(0.5, 0.75)
                tuft(b, name, m @ move((i + 0.5) / nx * (w - 0.5) - (w - 0.5) / 2 + r.uniform(-0.08, 0.08), 0, (j - 0.5) * (d - 0.6) * 0.7), r, s * 1.1, s, 3, sway=0.3)


@saf(dust=0.2, dirt=0.3, reach=0.3, ao=0.4)
def cactus(b, h=1.6, seed=0):
    """A prickly pear: flat pads budding from each other, with red fruit."""
    r = rng("cactus", seed)

    def pad(m, s, depth):
        n = 6 if coarse(b) else 10
        v = []
        for z in (-0.028 * s / 0.3, 0.028 * s / 0.3):
            for k in range(n):
                a = TAU * k / n
                w = 0.74 * (1 + 0.16 * math.sin(a))
                v.append((math.cos(a) * s * 0.5 * w * 1.1, (math.sin(a) * 0.5 + 0.48) * s, z * 0.55))
        c0, c1 = len(v), len(v) + 1
        v += [(0, s * 0.5, -0.05 * s / 0.3), (0, s * 0.5, 0.05 * s / 0.3)]
        f = []
        for k in range(n):
            q = (k + 1) % n
            f += [(k, n + k, n + q, q)[::-1], (c1, n + k, n + q), (c0, q, k)]
        add(b, "sp_mint", v, f, True, m=m, color=("tone", [K._tone((0.30, 0.40, 0.20, r.uniform(0.35, 0.8)))] * len(v)))
        if depth and s > 0.12:
            for k in range(r.choice((1, 2, 2, 3))):
                a = PI / 2 + r.uniform(-1.0, 1.0)
                pad(m @ move(math.cos(a) * s * 0.36, (math.sin(a) * 0.42 + 0.48) * s, 0, roll=a - PI / 2) @ move(yaw=r.uniform(-1.1, 1.1), pitch=r.uniform(-0.2, 0.2)), s * r.uniform(0.70, 0.92), depth - 1)
        elif not coarse(b):
            for k in range(3):
                a = PI / 2 + (k - 1) * 0.5
                ball(b, (math.cos(a) * s * 0.42, (math.sin(a) * 0.5 + 0.50) * s, 0), 0.022, "fr_pomegranate", m=m, rings=4, sides=6, detail=True)
    for _ in range(4):
        pad(move(r.uniform(-0.35, 0.35), -0.03, r.uniform(-0.35, 0.35), yaw=r.random() * TAU, pitch=r.uniform(-0.2, 0.2)), h * r.uniform(0.24, 0.32), 3)


del Matrix
