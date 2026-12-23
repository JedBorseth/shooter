"""Saffron's street kit: the square's fountain, kiosks, the well, checkpoint and
barricade pieces, power poles and cables, what is bolted to walls and roofs,
signs and posters, luggage and rubbish. See the catalogue in
tools/saffron_models.py.
"""

from __future__ import annotations

import math

import saffron_arch as A
import saffron_kit as K
import saffron_plants as P
import saffron_souk as SK
import saffron_vehicles as V
from mathutils import Vector, noise
from saffron_kit import PI, TAU, add, ball, box, coarse, decal, hang, lathe, move, pipe, rng, saf, sub, vary


def polygon(n, rad, turn=0.0):
    return [(math.cos(TAU * (k + 0.5) / n + turn) * rad, math.sin(TAU * (k + 0.5) / n + turn) * rad) for k in range(n)]


def side_frames(n, rad, turn=0.0):
    """A matrix at the middle of each side of a regular polygon, +z outward,
    and the side's length."""
    ap = rad * math.cos(PI / n)
    return [(move(yaw=PI / 2 - (TAU * (k + 1) / n + turn)) @ move(0, 0, ap), 2 * rad * math.sin(PI / n)) for k in range(n)]


# --- The square ------------------------------------------------------------------------------------
@saf(dust=0.55, dirt=0.75, reach=0.6, ao=0.85)
def fountain(b, rad=1.95, h=2.6, sides=8, seed=0):
    """The square's fountain, dry: a tiled octagonal basin on a worn step, a
    turned stone stem with two bowls and a finial, `h` high. Dust, leaves, a
    fallen tile or two and a tide line inside."""
    r = rng("fountain", seed)
    # Step and basin wall.
    rs = rad + 0.0
    for m, ln in side_frames(sides, rs):
        n = 2
        for k in range(n):
            a, c = -ln / 2 + ln * k / n, -ln / 2 + ln * (k + 1) / n
            box(b, a + 0.003, c - 0.003, 0, 0.14, -0.42, 0.0, "stone_worn", 0.03, m=m, r=r, wear=1.0, tone=vary(r, 0.08))
    ri = rad - 0.26
    for m, ln in side_frames(sides, ri):
        box(b, -ln / 2, ln / 2, 0.10, 0.60, -0.20, 0.0, "stone", 0.01, m=m, r=r, wear=0.5)
        box(b, -ln / 2 + 0.05, ln / 2 - 0.05, 0.20, 0.54, -0.01, 0.010, "zellige", 0.004, m=m)
        for y in (0.175, 0.555):
            box(b, -ln / 2 + 0.03, ln / 2 - 0.03, y - 0.018, y + 0.018, -0.01, 0.016, "gl_blue", 0.006, m=m, r=r, wear=0.8)
        n = 2
        for k in range(n):
            a, c = -ln / 2 - 0.02 + (ln + 0.04) * k / n, -ln / 2 - 0.02 + (ln + 0.04) * (k + 1) / n
            box(b, a + 0.002, c - 0.002, 0.60, 0.70, -0.27, 0.05, "stone_pale", 0.028, m=m, r=r, wear=1.2, tone=vary(r, 0.07))
        box(b, -ln / 2 + 0.1, ln / 2 - 0.1, 0.13, 0.60, -0.215, -0.19, "glaze_teal", 0.0, m=m)
    floor = polygon(sides, ri - 0.16)
    # A dusty floor that dishes to a dirty drain, with drifted sand on one side.
    rows, verts, faces, tones = 5, [], [], []
    for i in range(rows + 1):
        q = 1 - i / rows
        for k in range(sides * 2):
            a = TAU * k / (sides * 2)
            j = int((a / TAU * sides) % sides)
            p = Vector(floor[j]).lerp(Vector(floor[(j + 1) % sides]), (a / TAU * sides) % 1.0) * q
            y = 0.17 - 0.03 * (1 - q) + 0.10 * max(0.0, noise.noise((p.x * 1.4 + 3, p.y * 1.4, seed))) * q
            verts.append((p.x, y, p.y))
            tones.append(K._tone((0.72, 0.58, 0.40, 0.55 + 0.4 * noise.noise((p.x * 3, p.y * 3, 1)))))
    n = sides * 2
    for i in range(rows):
        for k in range(n):
            c = (k + 1) % n
            faces.append((i * n + k, (i + 1) * n + k, (i + 1) * n + c, i * n + c))
    add(b, "glaze_teal", verts, faces, True, color=("tone", tones))
    # Stem and bowls.
    s = h / 2.6
    lathe(b, [(0.46, 0.12), (0.46, 0.24), (0.40, 0.30), (0.30, 0.34), (0.22, 0.44), (0.19, 0.62), (0.24, 0.80), (0.31, 0.92), (0.27, 1.00), (0.20, 1.05)], "stone_pale", 18, m=move(scale=s))

    def bowl(y, q, lip):
        prof = [(0.16, y - 0.14), (q * 0.45, y - 0.10), (q * 0.82, y + 0.02), (q * 0.98, y + 0.12), (q, y + 0.16), (q * 0.97, y + 0.185), (q * 0.90, y + 0.16), (q * 0.70, y + 0.06), (q * 0.3, y + 0.0), (0.0001, y - 0.01)]
        sides_ = 24
        if coarse(b):
            lathe(b, prof, "stone_pale", sides_, m=move(scale=s))
            return
        v, f, t = [], [], []
        for i, (rr, yy) in enumerate(prof):
            for k in range(sides_ * 2):
                a = TAU * k / (sides_ * 2)
                g = 1 + (0.045 * math.cos(a * 12) if 0 < i < 7 else 0)
                v.append((math.cos(a) * rr * g * s, yy * s, math.sin(a) * rr * g * s))
                t.append(K._tone((0.42, 0.34, 0.22, 0.45 if i > 6 else 0.12 + 0.25 * max(0, noise.noise((math.cos(a) * 3, yy * 5, math.sin(a) * 3))))))
        w = sides_ * 2
        for i in range(len(prof) - 1):
            for k in range(w):
                c = (k + 1) % w
                f.append((i * w + k, (i + 1) * w + k, (i + 1) * w + c, i * w + c))
        add(b, "stone_pale", v, f, True, color=("tone", t))
        for k in range(8):
            a = TAU * (k + 0.5) / 8
            box(b, -0.035, 0.035, 0, 0.06, -0.05, 0.07, lip, 0.012, m=move(math.cos(a) * q * 0.97 * s, (y + 0.13) * s, math.sin(a) * q * 0.97 * s, yaw=PI / 2 - a), detail=True)
    bowl(1.10, 0.80, "brass_old")
    lathe(b, [(0.17, 1.05), (0.20, 1.12), (0.13, 1.20), (0.10, 1.38), (0.14, 1.58), (0.19, 1.68), (0.14, 1.74)], "stone_pale", 16, m=move(scale=s))
    bowl(1.80, 0.44, "brass_old")
    lathe(b, [(0.10, 1.76), (0.12, 1.86), (0.07, 1.94), (0.055, 2.08), (0.12, 2.18), (0.145, 2.30), (0.10, 2.40), (0.04, 2.46), (0.05, 2.50), (0.0001, 2.60)], "stone_pale", 14, m=move(scale=s))
    pipe(b, [(0.02, 2.55 * s, 0), (0.02, 2.66 * s, 0)], 0.012, "brass_old", 6, detail=True)
    # What has blown in.
    for k in range(20):
        a, q = r.random() * TAU, r.uniform(0.55, ri - 0.32)
        P.leaf_card(b, r.choice(("fig", "olive_a", "boug_b")), move(math.cos(a) * q, 0.225 + r.uniform(0, 0.02), math.sin(a) * q, yaw=r.random() * 6) @ move(pitch=PI / 2 - r.uniform(0.0, 0.25)), 0.22, 0.2, tone=(0.75, 0.55, 0.34), sway=0.02) if not coarse(b) else None
    for _ in range(3):
        a = r.random() * TAU
        box(b, -0.05, 0.05, 0, 0.014, -0.05, 0.05, "gl_teal", 0.002, m=move(math.cos(a) * 1.2, 0.20, math.sin(a) * 1.2, yaw=a, pitch=0.1), detail=True)


@saf(dust=0.4, dirt=0.8, reach=0.5)
def well(b, h=2.7, seed=0):
    """A covered well, 2 x 2 m: a round stone kerb with rope grooves, four
    timber posts and a tiled pyramid roof, a windlass, a bucket on its rope."""
    r = rng("well", seed)
    n = 11
    for row in range(3):
        for k in range(n):
            a0, a1 = TAU * (k + 0.5 * (row % 2)) / n, TAU * (k + 1 + 0.5 * (row % 2)) / n
            q0, q1 = 0.50, 0.72 + r.uniform(-0.012, 0.012) + (0.05 if row == 2 else 0)
            y0, y1 = row * 0.27, row * 0.27 + (0.26 if row < 2 else 0.20)
            poly = [(math.cos(a0 + 0.004) * q1, math.sin(a0 + 0.004) * q1), (math.cos((a0 + a1) / 2) * q1, math.sin((a0 + a1) / 2) * q1), (math.cos(a1 - 0.004) * q1, math.sin(a1 - 0.004) * q1), (math.cos(a1 - 0.004) * q0, math.sin(a1 - 0.004) * q0), (math.cos(a0 + 0.004) * q0, math.sin(a0 + 0.004) * q0)]
            A.stone(b, poly, -y1, -y0, "stone_worn" if row < 2 else "stone_pale", 0.02, m=move(pitch=PI / 2), tone=vary(r, 0.12), r=r, wear=0.3)
    lathe(b, [(0.51, 0.30), (0.0001, 0.29)], "v_dark", 14, cap=False)
    for x in (-0.86, 0.86):
        for z in (-0.86, 0.86):
            box(b, x - 0.06, x + 0.06, 0, h - 0.68, z - 0.06, z + 0.06, "tb_dark", 0.012, r=r, wear=0.8)
            box(b, x - 0.12, x + 0.12, 0, 0.16, z - 0.12, z + 0.12, "stone_worn", 0.02, r=r, wear=1.0)
        box(b, x - 0.055, x + 0.055, h - 0.76, h - 0.64, -1.0, 1.0, "tb_dark", 0.012, r=r, wear=0.6)
    for z in (-0.86, 0.86):
        box(b, -1.0, 1.0, h - 0.68, h - 0.56, z - 0.055, z + 0.055, "tb_dark", 0.012, r=r, wear=0.6)
    e, y0 = 1.18, h - 0.58
    v = [(-e, y0, e), (e, y0, e), (e, y0, -e), (-e, y0, -e), (0, h, 0)]
    add(b, "roof_tile", v, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
    add(b, "tb_dark", [(x, y - 0.03, z) for x, y, z in v], [(1, 0, 4), (2, 1, 4), (3, 2, 4), (0, 3, 4)])
    for k in range(4):
        a = PI / 4 + k * PI / 2
        c = Vector((math.cos(a) * e * 1.414, y0, math.sin(a) * e * 1.414))
        pipe(b, [tuple(c), (0, h + 0.02, 0)], 0.045, "clay", 6)
        c2 = Vector((math.cos(a + PI / 2) * e * 1.414, y0, math.sin(a + PI / 2) * e * 1.414))
        pipe(b, [tuple(c), tuple(c2)], 0.03, "tb_dark", 5)
    ball(b, (0, h + 0.05, 0), 0.08, "gl_teal", rings=6, sides=10)
    pipe(b, [(-0.86, 1.25, 0), (0.86, 1.25, 0)], 0.055, "tb_bare", 9)
    for x in (-0.86, 0.86):
        box(b, x - 0.05, x + 0.05, 1.1, 1.42, -0.09, 0.09, "tb_dark", 0.01)
        box(b, x - 0.05, x + 0.05, 1.12, 1.22, -0.86, 0.86, "tb_dark", 0.01, r=r, wear=0.6)
    pipe(b, [(0.86, 1.25, 0), (1.02, 1.25, 0), (1.02, 1.48, 0.08), (1.18, 1.48, 0.08)], 0.016, "st_iron", 6)
    for k in range(6):
        lathe(b, [(0.062, 0), (0.074, 0.012), (0.062, 0.024)], "rope", 9, m=move(-0.10 + k * 0.03, 1.25, 0, roll=-PI / 2), cap=False)
    pipe(b, [(0.0, 1.25, 0.07), (0.02, 1.02, 0.09), (0.30, 0.95, 0.50)], 0.011, "rope", 5)
    bucket(b, move(0.35, 0.74, 0.56, yaw=0.4), r)


def bucket(b, m, r, look="galv"):
    lathe(b, [(0.0001, 0.01), (0.10, 0.0), (0.14, 0.24), (0.148, 0.25), (0.135, 0.245), (0.10, 0.02), (0.0001, 0.02)], look, 14, m=m, cap=False)
    pipe(b, [(-0.14, 0.23, 0), (-0.10, 0.34, 0.03), (0.0, 0.38, 0.04), (0.10, 0.34, 0.03), (0.14, 0.23, 0)], 0.005, "nail_iron", 4, m=m, detail=True)


# --- Kiosks ------------------------------------------------------------------------------------------
KIOSKS = {
    "tea": dict(w=2.9, d=2.2, h=2.45, look="tb_turquoise", trim="tb_white", sign="sign_cafe", roof="tin"),
    "news": dict(w=2.0, d=1.6, h=2.4, look="st_green", trim="st_white", sign="sign_news", roof="tin"),
    "ticket": dict(w=2.7, d=2.1, h=2.6, look="tb_blue", trim="tb_white", sign="sign_ticket", roof="tin"),
    "guard": dict(w=1.5, d=1.5, h=2.45, look="st_white", trim="st_red", sign=None, roof="tin"),
}


@saf(dust=0.5, dirt=0.85, reach=0.5, ao=0.85)
def kiosk(b, kind="tea", w=None, d=None, h=None, awning=True, seed=0):
    """A free-standing booth facing +z, its hatch over a counter. `kind`: tea
    (2.9 x 2.2, a samovar, glasses, a striped awning), news (2.0 x 1.6, papers
    on racks and strings), ticket (2.7 x 2.1, two barred windows, a timetable),
    guard (1.5 x 1.5, red and white, windows all round, an open door at the
    back). Counters and awnings reach about 0.4 m past `d`."""
    r = rng("kiosk", kind, seed)
    p = KIOSKS[kind]
    w, d, h = w or p["w"], d or p["d"], h or p["h"]
    look, trim = p["look"], p["trim"]
    x, z = w / 2, d / 2
    # Plinth, floor, corner posts.
    box(b, -x - 0.05, x + 0.05, 0, 0.14, -z - 0.05, z + 0.05, "concrete_wall" if False else "stone_worn", 0.02, r=r, wear=1.0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            box(b, sx * x - 0.05, sx * x + 0.05, 0.14, h, sz * z - 0.05, sz * z + 0.05, trim, 0.012, r=r, wear=0.8)
    sill, head = (0.98, h - 0.42) if kind != "guard" else (1.05, h - 0.35)

    def panel(m, ln, y0, y1, boards=True):
        """Boards or pressed sheet between two posts."""
        if look.startswith("tb") and boards:
            n = max(1, round(ln / 0.16))
            for k in range(n):
                a = -ln / 2 + ln * k / n
                box(b, a + 0.002, a + ln / n - 0.002, y0, y1, -0.025, 0.0 + r.uniform(-0.002, 0.003), look, 0.006, m=m, r=r, wear=0.7, tone=vary(r, 0.08))
        else:
            box(b, -ln / 2, ln / 2, y0, y1, -0.025, 0.0, look, 0.004, m=m)
            if y1 - y0 > 0.4:
                e = 0.09
                for a, c, q0, q1 in ((-ln / 2 + e, ln / 2 - e, y0 + e, y0 + e + 0.02), (-ln / 2 + e, ln / 2 - e, y1 - e - 0.02, y1 - e), (-ln / 2 + e, -ln / 2 + e + 0.02, y0 + e, y1 - e), (ln / 2 - e - 0.02, ln / 2 - e, y0 + e, y1 - e)):
                    box(b, a, c, q0, q1, -0.004, 0.010, look, 0.004, m=m)
        box(b, -ln / 2, ln / 2, y0, y0 + 0.07, -0.01, 0.018, trim, 0.006, m=m, r=r, wear=0.8)
    front, back = move(0, 0, z), move(0, 0, -z, yaw=PI)
    left, right = move(-x, 0, 0, yaw=-PI / 2), move(x, 0, 0, yaw=PI / 2)
    hatch = [front] if kind != "guard" else [front, left, right]
    for m, ln in ((front, w - 0.1), (back, w - 0.1), (left, d - 0.1), (right, d - 0.1)):
        if m in hatch:
            panel(m, ln, 0.14, sill)
            panel(m, ln, head, h)
        elif m is back and kind == "guard":
            panel(m, ln, h - 0.35, h)
        else:
            panel(m, ln, 0.14, h)
    # Inner lining, dark, so the hatch reads as a room.
    for m, ln in ((back, w - 0.1), (left, d - 0.1), (right, d - 0.1)):
        if m in hatch or (kind == "guard" and m is back):
            continue
        box(b, -ln / 2, ln / 2, 0.14, h, -0.05, -0.03, "tb_dark", 0, m=m)
    box(b, -x, x, 0.14, 0.17, -z, z, "tb_grey")
    # Roof: a tin sheet over a boarded fascia, pitched to the back.
    o = 0.16
    box(b, -x - 0.06, x + 0.06, h - 0.02, h + 0.05, -z - 0.06, z + 0.06, trim, 0.012, r=r, wear=0.7)
    v = [(-x - o, h + 0.06, -z - o), (x + o, h + 0.06, -z - o), (x + o, h + 0.17, z + o), (-x - o, h + 0.17, z + o)]
    K.sheet(b, v, 0.012, p["roof"]) if False else add(b, p["roof"], v + [(a, c - 0.015, q) for a, c, q in v], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])
    for sx in (-1, 1):
        box(b, sx * x - 0.02, sx * x + 0.02, h + 0.04, h + 0.12, -z, z, trim, 0.004)
    # The counter.
    if kind != "guard":
        box(b, -x - 0.06, x + 0.06, sill - 0.045, sill, z - 0.32, z + 0.26, "tb_walnut", 0.012, r=r, wear=1.0)
        for sx in (-0.7, 0.7):
            A.stone(b, [(0, 0), (0.22, 0.24), (0, 0.24)], -0.02, 0.02, trim, 0.004, m=move(sx * x, sill - 0.29, z, yaw=-PI / 2))
    if p["sign"]:
        sw = min(w * 0.86, 0.34 * K.PICTURES["atlas"][p["sign"]][4])
        sh = sw / K.PICTURES["atlas"][p["sign"]][4]
        sm = move(0, h + 0.17 + sh / 2, z + 0.10, pitch=0.06)
        box(b, -sw / 2 - 0.03, sw / 2 + 0.03, -sh / 2 - 0.03, sh / 2 + 0.03, -0.03, 0.0, trim, 0.008, m=sm, r=r, wear=0.8)
        decal(b, p["sign"], sw, sm, z=0.004, detail=False)
        for sx in (-0.6, 0.6):
            pipe(b, [(sx * sw / 2, h + 0.1 + sh, z + 0.07), (sx * sw / 2, h + 0.10, z - 0.35)], 0.012, "st_iron", 4)
    if kind == "tea":
        _tea_goods(b, r, x, z, sill, h)
        if awning:
            hw = x + 0.05
            SK.canvas(b, [(-hw, h - 0.02, z + 0.04), (hw, h - 0.02, z + 0.04), (hw, h - 0.38, z + 0.95), (-hw, h - 0.38, z + 0.95)], ["cl_teal", "cl_white"], r, sag=0.07, stripe=0.30, sway=0.4)
            for sx in (-1, 1):
                pipe(b, [(sx * hw, h - 0.40, z + 0.95), (sx * hw, sill + 0.35, z + 0.02)], 0.012, "st_iron", 5)
            pipe(b, [(-hw, h - 0.39, z + 0.95), (hw, h - 0.39, z + 0.95)], 0.014, "st_iron", 5)
            for k in range(6):
                pass
    elif kind == "news":
        _papers(b, r, x, z, sill, head, h)
    elif kind == "ticket":
        post = 0.05
        for sx in (-1, 0, 1):
            box(b, sx * (x - 0.05) - post, sx * (x - 0.05) + post, sill, head, z - 0.04, z + 0.01, trim, 0.008, r=r, wear=0.7)
        for sx in (-1, 1):
            c = sx * (x - 0.05) / 2
            for k in range(7):
                q = c + (k - 3) * (x - 0.2) / 7.2
                pipe(b, [(q, sill + 0.20, z - 0.02), (q, head, z - 0.02)], 0.008, "brass_old", 5)
            pipe(b, [(c - x / 2 + 0.12, sill + 0.20, z - 0.02), (c + x / 2 - 0.12, sill + 0.20, z - 0.02)], 0.010, "brass_old", 5)
            add(b, "glass_shop", [(c - x / 2 + 0.1, sill + 0.2, z - 0.03), (c + x / 2 - 0.1, sill + 0.2, z - 0.03), (c + x / 2 - 0.1, head, z - 0.03), (c - x / 2 + 0.1, head, z - 0.03)], [(0, 1, 2, 3)])
            box(b, c - 0.14, c + 0.14, sill, sill + 0.015, z - 0.12, z + 0.06, "brass_old", 0.006)
        board(b, "plate_times", 0.62, move(-x - 0.03, 1.55, 0.15, yaw=-PI / 2), r)
        decal(b, "poster_travel", 0.62, move(x + 0.004, 1.35, -0.2, yaw=PI / 2), z=0.006)
        decal(b, "poster_film2", 0.62, move(x + 0.004, 1.32, 0.48, yaw=PI / 2, roll=0.03), z=0.006)
        for k in range(3):
            box(b, -0.2, 0.2, 0, 0.32, -0.15, 0.15, "card", 0.004, m=move(-0.8 + k * 0.7, 0.17, -0.3, yaw=r.uniform(-0.3, 0.3)))
        box(b, -x + 0.1, x - 0.1, 1.75, 1.78, -z + 0.04, -z + 0.30, "tb_grey")
        for k in range(9):
            q = -x + 0.2 + k * 0.24
            box(b, q, q + 0.17, 1.78, 2.05, -z + 0.06, -z + 0.27, r.choice(("ledger", "book_red", "card", "book_green")), 0.004)
    elif kind == "guard":
        for m, ln in ((front, w - 0.1), (left, d - 0.1), (right, d - 0.1)):
            for q in (-1, 0, 1):
                box(b, q * ln / 2 - 0.02, q * ln / 2 + 0.02, sill, head, -0.03, 0.005, trim, 0.004, m=m)
            box(b, -ln / 2, ln / 2, sill - 0.03, sill + 0.01, -0.06, 0.06, trim, 0.006, m=m)
            for q in (-1, 1):
                if not (m is right and q > 0):
                    add(b, "glass_shop", [(q * ln / 4 - ln / 4 + 0.02, sill, -0.015), (q * ln / 4 + ln / 4 - 0.02, sill, -0.015), (q * ln / 4 + ln / 4 - 0.02, head, -0.015), (q * ln / 4 - ln / 4 + 0.02, head, -0.015)], [(0, 1, 2, 3)], m=m)
            # Red bands round its foot.
            n = 5
            for k in range(n):
                if k % 2 == 0:
                    a = -ln / 2 + ln * k / n
                    box(b, a, a + ln / n, 0.30, 0.62, -0.005, 0.0035, "st_red", 0, m=m)
        lathe(b, [(0.17, 0), (0.19, 0.03), (0.04, 0.05), (0.03, 0.42), (0.0001, 0.42)], "st_iron", 10, m=move(-0.1, 0.17, 0.1))
        lathe(b, [(0.0001, 0.0), (0.19, 0.0), (0.20, 0.05), (0.0001, 0.07)], "leather_dark", 14, m=move(-0.1, 0.60, 0.1))
        box(b, -x + 0.1, x - 0.1, 0.92, 0.95, z - 0.45, z - 0.05, "tb_walnut", 0.006)
        box(b, 0.15, 0.38, 0.95, 1.05, z - 0.32, z - 0.14, "plastic_black", 0.02)
        pipe(b, [(0.12, 1.08, z - 0.23), (0.41, 1.08, z - 0.23)], 0.024, "plastic_black", 7)
        box(b, -0.35, -0.08, 0.95, 0.965, z - 0.36, z - 0.16, "paper", 0, m=move())
        decal(b, "police_door", 0.95, move(0, h - 0.17, z), z=0.008)
        lathe(b, [(0.07, 0), (0.09, 0.03), (0.09, 0.14), (0.06, 0.18), (0.0001, 0.19)], "glass_red", 12, m=move(0, h + 0.14, 0))
    if kind != "guard" and not coarse(b):
        bulb(b, move(0, h - 0.06, 0.1), 0.22)


def bulb(b, m, drop=0.3, lit=True):
    pipe(b, [(0, 0, 0), (0, -drop, 0)], 0.005, "cable_black", 4, m=m, detail=True)
    lathe(b, [(0.018, -drop - 0.03), (0.022, -drop)], "plastic_black", 8, m=m, detail=True)
    ball(b, (0, -drop - 0.06, 0), 0.032, "gl_bulb" if lit else "ceramic", m=m, rings=5, sides=8)


def _tea_goods(b, r, x, z, sill, h):
    # Shelves of jars and glasses, a samovar, a tray, a menu.
    for k, y in enumerate((1.28, 1.62, 1.94)):
        box(b, -x + 0.06, x - 0.06, y - 0.025, y, -z + 0.05, -z + 0.27, "tb_turquoise", 0.004)
        q = -x + 0.16
        while q < x - 0.15:
            kind = r.random()
            m = move(q, y, -z + 0.16)
            if kind < 0.45:
                hh = r.uniform(0.15, 0.24)
                lathe(b, [(0.05, 0), (0.055, 0.02), (0.055, hh), (0.035, hh + 0.02), (0.04, hh + 0.05), (0.0001, hh + 0.05)], r.choice(("sp_mint", "sp_cumin", "sp_paprika", "sp_salt", "sp_turmeric")), 9, m=m)
            elif kind < 0.8:
                lathe(b, [(0.03, 0), (0.026, 0.05), (0.036, 0.09)], "gl_white", 8, m=m, detail=True)
            elif q < 0:
                SK.teapot(b, m, r, "brass_old", 0.8)
            else:
                lathe(b, [(0.045, 0), (0.05, 0.10), (0.02, 0.12)], "brass_old", 9, m=m)
            q += r.uniform(0.11, 0.19)
    samovar(b, move(-x + 0.42, sill, z - 0.10), 0.85)
    tray = move(0.25, sill, z + 0.04)
    lathe(b, [(0.20, 0.0), (0.22, 0.02), (0.20, 0.012), (0.0001, 0.010)], "brass_bright", 18, m=tray)
    for k in range(6):
        a = TAU * k / 6
        lathe(b, [(0.024, 0.012), (0.021, 0.05), (0.030, 0.09)], "gl_teal" if k % 2 else "gl_white", 8, m=tray @ move(math.cos(a) * 0.12, 0, math.sin(a) * 0.12), detail=True)
    SK.teapot(b, tray @ move(0, 0.01, 0), r, "brass_bright", 0.8)
    board(b, "plate_menu", 0.44, move(x - 0.28, sill - 0.44, z + 0.012), r, thick=0.02)
    for k in range(3):
        box(b, 0.75 + 0.0 * k, 1.0, sill + k * 0.012, sill + 0.01 + k * 0.012, z - 0.2, z + 0.0, "card", 0.002)


def samovar(b, m, s=1.0, look="brass_bright"):
    lathe(b, [(0.15 * s, 0), (0.16 * s, 0.03 * s), (0.09 * s, 0.07 * s), (0.08 * s, 0.12 * s), (0.15 * s, 0.19 * s), (0.18 * s, 0.30 * s), (0.185 * s, 0.44 * s), (0.15 * s, 0.52 * s), (0.10 * s, 0.55 * s), (0.105 * s, 0.60 * s), (0.055 * s, 0.63 * s), (0.05 * s, 0.70 * s), (0.08 * s, 0.73 * s), (0.0001, 0.74 * s)], look, 20, m=m)
    for a in (-1, 1):
        pipe(b, [(a * 0.17 * s, 0.44 * s, 0), (a * 0.25 * s, 0.47 * s, 0), (a * 0.25 * s, 0.36 * s, 0), (a * 0.18 * s, 0.32 * s, 0)], 0.012 * s, "brass_old", 6, m=m)
    pipe(b, [(0, 0.22 * s, 0.14 * s), (0, 0.21 * s, 0.24 * s), (0, 0.17 * s, 0.26 * s)], 0.014 * s, look, 6, m=m)
    box(b, -0.035 * s, 0.035 * s, 0.23 * s, 0.245 * s, 0.19 * s, 0.21 * s, "brass_old", 0.003, m=m, detail=True)


def _papers(b, r, x, z, sill, head, h):
    names = ("paper_0", "paper_1", "paper_2", "poster_cola", "poster_tv")
    # Stacks on the counter, sheets clipped to strings across the hatch and
    # sides, magazines standing on a sloped rack below.
    n = 5
    for k in range(n):
        q = -x + 0.24 + (2 * x - 0.48) * k / (n - 1)
        hh = r.uniform(0.03, 0.15)
        m = move(q, sill, z + 0.05, yaw=r.uniform(-0.08, 0.08))
        box(b, -0.15, 0.15, 0, hh, -0.20, 0.20, "paper", 0.004, m=m)
        decal(b, names[k % 3], 0.29, m @ move(0, hh, 0) @ move(pitch=-PI / 2), z=0.003, h=0.38)
    pipe(b, [(-x, head - 0.03, z + 0.03), (0, head - 0.06, z + 0.03), (x, head - 0.03, z + 0.03)], 0.004, "nail_iron", 3, detail=True)
    for k in range(6):
        q = -x + 0.2 + (2 * x - 0.4) * k / 5
        ph = 0.36
        grid = [[(q + (i - 0.5) * 0.26, head - 0.05 - ph * j / 3, z + 0.035 + 0.02 * math.sin(j * 1.3 + k) * j / 3) for j in range(4)] for i in range(2)]
        K.picture(b, names[(k + 1) % 5], grid)
    for sx in (-1, 1):
        for row in range(3):
            for k in range(3):
                m = move(sx * (x + 0.012), 0.62 + row * 0.50, -z + 0.28 + k * 0.50, yaw=sx * PI / 2, pitch=-0.06)
                decal(b, r.choice(names), 0.34, m, z=0.03, h=0.44)
            box(b, -z + 0.06, z - 0.06, 0.37 + row * 0.50, 0.41 + row * 0.50, 0.0, 0.05, "st_white", 0.004, m=move(sx * x, 0, 0, yaw=sx * PI / 2))
    m = move(0, 0.22, z + 0.02)
    box(b, -x + 0.1, x - 0.1, 0.0, 0.03, 0.0, 0.16, "st_white", 0.004, m=m)
    for k in range(6):
        q = -x + 0.24 + (2 * x - 0.48) * k / 5
        decal(b, r.choice(("poster_film1", "poster_concert", "poster_travel", "poster_tv", "poster_cola")), 0.26, m @ move(q, 0.22, 0.05, pitch=-0.14), z=0.0, h=0.36)


@saf(dust=0.5, dirt=0.75, reach=0.4)
def poster_column(b, rad=0.75, h=2.6, seed=0):
    """A round advertising column with a tiled foot and a small tin dome,
    pasted with film and concert posters, some torn."""
    r = rng("pcol", seed)
    lathe(b, [(rad + 0.10, 0), (rad + 0.10, 0.10), (rad + 0.04, 0.14)], "stone_worn", 28)
    lathe(b, [(rad + 0.02, 0.14), (rad + 0.02, 0.46), (rad + 0.05, 0.48), (rad + 0.05, 0.53), (rad, 0.56)], "glaze_green", 28, smooth=True)
    lathe(b, [(rad, 0.55), (rad, h - 0.62)], "pl_chalk", 28, cap=False)
    lathe(b, [(rad, h - 0.62), (rad + 0.05, h - 0.58), (rad + 0.05, h - 0.50), (rad + 0.12, h - 0.46), (rad + 0.12, h - 0.42), (rad * 0.90, h - 0.36), (rad * 0.62, h - 0.20), (rad * 0.25, h - 0.09), (0.06, h - 0.06), (0.05, h - 0.02), (0.0001, h)], "st_green", 28)
    names = ("poster_film1", "poster_film2", "poster_concert", "poster_travel", "poster_cola", "poster_tv", "poster_notice", "poster_vote")
    ln = TAU * rad
    n = max(4, int(ln / 0.72))
    for row in range(2):
        for k in range(n):
            a = TAU * (k + 0.5 * row) / n + r.uniform(-0.03, 0.03)
            if r.random() < 0.10:
                continue
            w, hh = 0.62, 0.62 / 0.71
            y0 = 0.60 + row * 0.76 + r.uniform(-0.04, 0.04)
            grid = [[(math.sin(a + (i / 4 - 0.5) * w / rad) * (rad + 0.006 + 0.003 * row), y0 + hh * (1 - j / 2), math.cos(a + (i / 4 - 0.5) * w / rad) * (rad + 0.006 + 0.003 * row)) for j in range(3)] for i in range(5)]
            K.picture(b, names[(k * 3 + row * 5 + seed) % len(names)], grid)


@saf(dust=0.45, dirt=0.7, reach=0.6, ao=0.85)
def bus_shelter(b, w=3.4, d=1.4, h=2.45, seed=0):
    """A concrete bus shelter open to +z, its slab roof tipped up at the
    front; a slatted bench, a timetable, posters, the stop's flag on a pole."""
    r = rng("shelter", seed)
    x, z = w / 2, d / 2
    for sx in (-1, 1):
        A.stone(b, [(-z, 0), (z * 0.35, 0), (z * 0.75, h), (-z, h - 0.12)], sx * x - 0.06, sx * x + 0.06, "pl_chalk", 0.012, m=move(yaw=-PI / 2) if False else move(yaw=-PI / 2), r=r)
    box(b, -x, x, 0, h - 0.12, -z, -z + 0.10, "pl_chalk", 0.01, r=r, wear=0.5)
    for i, (y0, y1, look) in enumerate(((0.0, 0.9, "pl_blue"), (0.9, 0.96, "tb_white"))):
        box(b, -x + 0.06, x - 0.06, y0, y1, -z + 0.09, -z + 0.112 + 0.004 * i, look, 0.002)
    v = [(-x - 0.2, h - 0.13, -z - 0.12), (x + 0.2, h - 0.13, -z - 0.12), (x + 0.2, h + 0.04, z + 0.12), (-x - 0.2, h + 0.04, z + 0.12)]
    add(b, "stone_worn", v + [(a, c + 0.13, q) for a, c, q in v], [(0, 1, 2, 3), (7, 6, 5, 4), (1, 0, 4, 5), (2, 1, 5, 6), (3, 2, 6, 7), (0, 3, 7, 4)])
    for k in range(4):
        box(b, -x + 0.3, x - 0.3, 0.44, 0.475, -z + 0.16 + k * 0.11, -z + 0.25 + k * 0.11, "tb_green", 0.006, r=r, wear=1.0, tone=vary(r, 0.08))
    for sx in (-0.75, 0, 0.75):
        box(b, sx * x - 0.03, sx * x + 0.03, 0, 0.44, -z + 0.18, -z + 0.56, "st_iron", 0.004)
    board(b, "plate_times", 0.6, move(-x * 0.55, 1.55, -z + 0.12), r)
    decal(b, "poster_travel", 0.66, move(x * 0.12, 1.45, -z + 0.12), z=0.008)
    decal(b, "poster_notice", 0.58, move(x * 0.60, 1.50, -z + 0.12, roll=-0.04), z=0.008)
    pipe(b, [(x + 0.42, 0, z - 0.1), (x + 0.42, h + 0.35, z - 0.1)], 0.03, "st_white", 8)
    board(b, "plate_road1", 0.72, move(x + 0.42, h + 0.1, z - 0.06), r, both=True)
    suit = V.suitcase
    suit(b, move(x * 0.5, 0.0, 0.05, yaw=0.3), r)
    suit(b, move(x * 0.5 - 0.5, 0.0, 0.16, yaw=-0.2, pitch=0.0), r)


# --- Signs --------------------------------------------------------------------------------------------
def board(b, name, w, m, r, thick=0.03, look="st_iron", both=False, border=0.018):
    """A picture on a thin framed board, its back at `m`'s origin."""
    ratio = K.PICTURES["atlas"][name][4]
    h = w / ratio
    box(b, -w / 2 - border, w / 2 + border, -h / 2 - border, h / 2 + border, 0.0, thick, look, 0.005, m=m)
    decal(b, name, w, m, z=thick + 0.004, detail=False)
    if both:
        decal(b, name, w, m @ move(yaw=PI), z=0.004, detail=False)


@saf(dust=0.3, dirt=0.0, ground=False, reach=0.3)
def shop_sign(b, name="spices", w=3.0, lamps=True, frame="tb_dark", tilt=0.10, seed=0):
    """A painted board over a shop, on the wall's face (origin: its middle at
    the bottom). `name`: spices, bakery, cafe, hotel, garage, pharmacy, grocer,
    barber, carpets, cloth, pottery, books, phone, repair, station, police,
    school, cinema, news, ticket. `lamps`: two gooseneck lamps over it."""
    r = rng("sign", name, seed)
    h = w / K.PICTURES["atlas"]["sign_" + name][4]
    m = move(0, 0, 0.05, pitch=tilt)
    box(b, -w / 2, w / 2, 0, h, 0.0, 0.03, "tb_grey", 0.0, m=m)
    decal(b, "sign_" + name, w, m, y=h / 2, z=0.034, detail=False)
    e = 0.05
    for x0, x1, y0, y1 in ((-w / 2 - e, w / 2 + e, -e, 0.0), (-w / 2 - e, w / 2 + e, h, h + e), (-w / 2 - e, -w / 2, 0, h), (w / 2, w / 2 + e, 0, h)):
        box(b, x0, x1, y0, y1, -0.01, 0.055, frame, 0.008, m=m, r=r, wear=0.8)
    for sx in (-0.8, 0.8):
        pipe(b, [(sx * w / 2, h * 0.9, 0.0), (sx * w / 2, h * 0.9, 0.12)], 0.014, "st_iron", 4)
    if lamps:
        for sx in (-0.5, 0.5):
            x = sx * w / 2
            pipe(b, [(x, h + 0.10, 0.0), (x, h + 0.26, 0.10), (x, h + 0.34, 0.32), (x, h + 0.26, 0.45)], 0.011, "st_iron", 6)
            lathe(b, [(0.035, 0.09), (0.05, 0.06), (0.13, -0.02), (0.135, -0.03), (0.12, -0.02), (0.03, 0.05)], "st_green", 12, m=move(x, h + 0.20, 0.47, pitch=-0.45), cap=False)
            ball(b, (x, h + 0.19, 0.46), 0.03, "ceramic", rings=4, sides=7, detail=True)


@saf(dust=0.3, dirt=0.0, ground=False, reach=0.3)
def blade_sign(b, name="round_stop", w=0.6, out=0.75, seed=0):
    """A sign standing out from a wall on an iron bracket, read from both ways
    along the street: any atlas picture (`sign_...`, `plate_...`,
    `poster_cola`). Origin: the wall at the bracket's height."""
    r = rng("blade", name, seed)
    h = w / K.PICTURES["atlas"][name][4]
    pipe(b, [(0, 0, 0), (0, 0, out)], 0.014, "st_iron", 6)
    pipe(b, [(0, 0.26, 0), (0, 0.24, out * 0.4), (0, 0.02, out * 0.72)], 0.009, "st_iron", 5)
    box(b, -0.03, 0.03, -0.12, 0.34, 0.0, 0.012, "st_iron", 0.003)
    m = move(0, -h / 2 - 0.05, out - w / 2 - 0.03, yaw=PI / 2, roll=r.uniform(-0.02, 0.02))
    board(b, name, w, m @ move(0, 0, -0.015), r, both=True)
    for q in (-0.35, 0.35):
        pipe(b, [(0, 0, out - w / 2 - 0.03 + q * w), (0, -0.05, out - w / 2 - 0.03 + q * w)], 0.006, "nail_iron", 4, detail=True)


@saf(dust=0.35, dirt=0.0, ground=False, reach=0.4)
def vertical_sign(b, name="cinema", h=4.6, lit=True, seed=0):
    """A tall projecting sign, `name` cinema or hotel, `h` high, standing 1 m
    out from the wall on steel arms, bulbs down its edges (`lit`). Origin: the
    wall, at its foot."""
    r = rng("vert", name, seed)
    w = h * K.PICTURES["atlas"]["vert_" + name][4]
    t = 0.13
    m = move(0, 0, 0.20 + w / 2, yaw=PI / 2)
    look = "st_red" if name == "cinema" else "st_blue"
    box(b, -w / 2 - 0.05, w / 2 + 0.05, 0, h, -t, t, look, 0.02, m=m)
    for s in (0, 1):
        decal(b, "vert_" + name, w * 0.98, m @ move(0, h / 2, 0, yaw=PI * s), z=t + 0.006, h=h * 0.98, detail=False)
    for y in (0.35, h * 0.5, h - 0.35):
        for sx in (-0.07, 0.07):
            pipe(b, [(sx, y, 0), (sx, y, 0.2)], 0.022, "st_iron", 5)
        pipe(b, [(0, y + 0.45, 0), (0, y, 0.2)], 0.012, "st_iron", 4)
    lathe(b, [(0.12, 0), (0.12, 0.06), (0.05, 0.14), (0.0001, 0.36)], "brass_old", 10, m=move(0, h, 0.20 + w / 2))
    n = round(h / 0.28)
    for k in range(n):
        for z in (0.17, 0.23 + w):
            y = h * (k + 0.5) / n
            on = lit and r.random() > 0.3
            ball(b, (0, y, z + (0.01 if z > 0.2 else -0.01)), 0.032, "gl_marquee" if on else "ceramic", rings=4, sides=7, detail=True)


@saf(dust=0.35, dirt=0.0, ground=False, reach=0.6)
def marquee(b, w=6.0, d=1.7, lit=True, seed=0):
    """The cinema's canopy: a slab `d` deep on the wall's face, letter boards on
    three sides, bulbs under it and along its lip, tie rods up to the wall.
    Origin: the wall, at the underside. Hang it 3 m up or more."""
    r = rng("marquee", seed)
    h = 0.85
    x = w / 2
    box(b, -x, x, 0.0, 0.10, 0, d, "st_red", 0.02)
    box(b, -x, x, h - 0.08, h, 0, d, "st_red", 0.02)
    box(b, -x + 0.08, x - 0.08, 0.1, h - 0.08, 0, d - 0.08, "st_white", 0.0)
    fw = min(w - 0.3, 0.66 * 4)
    bh = 0.60
    n = max(1, round((w - 0.2) / (bh * 4)))
    for k in range(n):
        c = -x + 0.1 + (w - 0.2) * (k + 0.5) / n
        decal(b, "marquee", (w - 0.24) / n, move(c, h / 2, d - 0.08), z=0.012, h=bh, detail=False)
    for s in (-1, 1):
        decal(b, "sign_cinema", d - 0.2, move(s * (x - 0.08), h / 2, d / 2 - 0.02, yaw=s * PI / 2), z=0.012, h=0.42, detail=False)
    n = round(w / 0.26)
    for k in range(n + 1):
        on = lit and r.random() > 0.25
        for y in (0.05, h - 0.04):
            ball(b, (-x + w * k / n, y, d + 0.015), 0.032, "gl_marquee" if on else "ceramic", rings=4, sides=7, detail=True)
    for i in range(round(w / 0.75)):
        for j in range(3):
            if not coarse(b):
                on = lit and r.random() > 0.4
                lathe(b, [(0.05, 0.0), (0.045, -0.02), (0.0001, -0.03)], "gl_marquee" if on else "ceramic", 8, m=move(-x + 0.4 + i * 0.75, 0.0, 0.3 + j * (d - 0.6) / 2), cap=False, detail=True)
    for s in (-0.8, 0.8):
        pipe(b, [(s * x, h, d - 0.25), (s * x, h + 1.3, 0.0)], 0.016, "st_iron", 5)
    del fw


@saf(dust=0.0, dirt=0.0, ground=False, ao=0.0, drift=0.04)
def posters(b, w=2.4, count=4, torn=True, names=None, seed=0):
    """Bills pasted in an uneven row on a wall, corners lifting. Origin: the
    row's foot, on the wall. `names`: pictures to use (default: a mix)."""
    r = rng("posters", seed)
    pool = list(names or ("poster_film1", "poster_concert", "poster_vote", "poster_cola", "poster_film2", "poster_travel", "poster_notice", "poster_tv"))
    if not names:
        r.shuffle(pool)
    for k in range(count):
        x = -w / 2 + w * (k + 0.5) / count
        pw = r.uniform(0.52, 0.66)
        ph = pw / 0.71
        y0 = r.uniform(0.0, 0.18)
        turn = r.uniform(-0.05, 0.05)
        lift = r.choice((0, 0, 1, 2)) if torn else 0
        z = 0.008 + 0.004 * k
        m = move(x, y0, 0, roll=turn)
        grid = [[((i / 3 - 0.5) * pw, ph * (1 - j / 3), z + (0.10 * max(0.0, (i + (3 - j)) / 6 - 0.6) / 0.4 if lift == 1 else 0.12 * max(0.0, (3 - i + j) / 6 - 0.6) / 0.4 if lift == 2 else 0)) for j in range(4)] for i in range(4)] if not coarse(b) else [[((i - 0.5) * pw, ph * (1 - j), z) for j in range(2)] for i in range(2)]
        K.picture(b, pool[k % len(pool)], grid, m=m)


@saf(dust=0.1, dirt=0.0, ground=False, ao=0.2)
def framed(b, name="poster_travel", w=0.6, wood="tb_dark", glass=False, tilt=0.03, seed=0):
    """A picture from the atlas in a moulded frame, hung a little crooked.
    Origin: the picture's middle, on the wall."""
    r = rng("framed", name, seed)
    h = w / K.PICTURES["atlas"][name][4]
    m = move(roll=r.uniform(-tilt, tilt), pitch=0.02)
    decal(b, name, w, m, z=0.018, detail=False)
    e = 0.045
    for x0, x1, y0, y1 in ((-w / 2 - e, w / 2 + e, h / 2, h / 2 + e), (-w / 2 - e, w / 2 + e, -h / 2 - e, -h / 2),
                           (-w / 2 - e, -w / 2, -h / 2, h / 2), (w / 2, w / 2 + e, -h / 2, h / 2)):
        box(b, x0, x1, y0, y1, 0.002, 0.036, wood, 0.008, m=m)
    if glass:
        box(b, -w / 2, w / 2, -h / 2, h / 2, 0.024, 0.026, "glass_shop", 0.0, m=m, detail=True)


@saf(dust=0.12, dirt=0.0, ground=False, ao=0.2)
def wall_clock(b, rad=0.19, seed=0):
    """A stopped clock in a turned wooden case. Origin: its middle, on the wall."""
    m = move(pitch=PI / 2)
    lathe(b, [(rad * 1.12, 0.0), (rad * 1.16, 0.03), (rad * 1.05, 0.06), (rad, 0.045)], "tb_walnut", 20, m=m, cap=False)
    decal(b, "round_clock", rad * 2, z=0.044)
    r = rng("clock", seed)
    for a, ln in ((r.random() * TAU, rad * 0.5), (r.random() * TAU, rad * 0.78)):
        box(b, -0.006, 0.006, -0.02, ln, 0.047, 0.05, "v_dark", 0.0, m=move(roll=a), detail=True)


@saf(dust=0.2, dirt=0.0, ground=False, ao=0.25)
def shelf_radio(b, look="book_red", seed=0):
    """A transistor radio still playing on a bracket shelf, its aerial up.
    Origin: the shelf's top, on the wall."""
    r = rng("radio", seed)
    box(b, -0.24, 0.24, -0.022, 0.0, 0.002, 0.19, "tb_walnut", 0.004, r=r, wear=0.8)
    for s in (-1, 1):
        box(b, s * 0.17 - 0.012, s * 0.17 + 0.012, -0.14, -0.022, 0.002, 0.022, "st_iron", 0.003)
        pipe(b, [(s * 0.17, -0.13, 0.016), (s * 0.17, -0.026, 0.15)], 0.007, "st_iron", 6)
    m = move(0, 0, 0.1, yaw=r.uniform(-0.15, 0.15))
    box(b, -0.165, 0.165, 0.004, 0.19, -0.045, 0.045, look, 0.016, m=m, r=r, wear=0.6)
    box(b, -0.15, 0.155, 0.018, 0.176, 0.044, 0.05, "tb_white", 0.004, m=m)
    for k in range(9):
        box(b, -0.138 + k * 0.018, -0.128 + k * 0.018, 0.034, 0.16, 0.049, 0.054, "v_dark", 0.0, m=m, detail=True)
    box(b, 0.04, 0.142, 0.12, 0.158, 0.049, 0.054, "gl_saffron", 0.0, m=m, detail=True)
    box(b, 0.085, 0.088, 0.12, 0.158, 0.053, 0.056, "book_red", 0.0, m=m, detail=True)
    for x in (0.062, 0.12):
        lathe(b, [(0.02, 0.0), (0.02, 0.016), (0.016, 0.02), (0.0001, 0.02)], "v_chrome", 10, m=m @ move(x, 0.065, 0.049, pitch=PI / 2))
    pipe(b, [(-0.14, 0.19, 0), (-0.13, 0.235, 0), (0.13, 0.235, 0), (0.14, 0.19, 0)], 0.007, "v_chrome", 6, m=m)
    pipe(b, [(0.13, 0.19, -0.03), (0.21, 0.62, -0.04)], 0.0035, "v_chrome", 5, m=m)


@saf(dust=0.0, dirt=0.0, ground=False, ao=0.0, drift=0.02)
def wall_paint(b, name="paint_tyres", w=2.6, seed=0):
    """Letters painted or sprayed straight on a wall or a shutter. `name`:
    paint_cafe, paint_tyres, paint_dates, paint_hotel, scrawl_a, scrawl_b,
    scrawl_c, scrawl_arrow, stencil_exit, stencil_closed, ... Origin: the
    middle, on the wall."""
    decal(b, name, w, move(), z=0.007)


@saf(dust=0.25, dirt=0.7, reach=0.3)
def road_sign(b, name="round_stop", h=2.5, w=0.62, lean=0.05, plate=None, seed=0):
    """A sign on a pipe post, leaning a little: round_stop, round_noparking,
    round_oneway, round_limit, plate_road1, plate_road2, plate_check, ... with
    an optional smaller `plate` under it."""
    r = rng("rsign", name, seed)
    m = move(roll=lean, pitch=lean * 0.4)
    pipe(b, [(0, -0.1, 0), (0, h, 0)], 0.028, "galv", 8, m=m)
    ph = w / K.PICTURES["atlas"][name][4]
    y = h - ph / 2 - 0.02
    mm = m @ move(0, y, 0.035, roll=r.uniform(-0.03, 0.03))
    if name.startswith("round"):
        lathe(b, [(w / 2 - 0.006, -0.004), (w / 2, 0.0), (w / 2 - 0.006, 0.003), (0.0001, 0.003)], "galv", 22, m=mm @ move(pitch=PI / 2))
        decal(b, name, w, mm, z=0.006, detail=False)
    else:
        board(b, name, w, mm, r, thick=0.012, look="galv", border=0.0)
    for q in (-0.12, 0.12):
        box(b, -0.05, 0.05, y + q - 0.012, y + q + 0.012, -0.035, 0.036, "galv", 0.003, m=m, detail=True)
    if plate:
        pw = w * 0.95
        board(b, plate, pw, m @ move(0, y - ph / 2 - pw / K.PICTURES["atlas"][plate][4] / 2 - 0.06, 0.035), r, thick=0.012, look="galv", border=0.0)
    lathe(b, [(0.16, 0), (0.13, 0.05), (0.03, 0.07)], "stone_worn", 9, wobble=0.12, r=r)


# --- The checkpoint and the barricades --------------------------------------------------------------------
@saf(dust=0.5, dirt=0.75, reach=0.3, ao=0.8)
def sandbags(b, length=2.4, h=1.05, bend=0.0, depth=2, slits=0, seed=0):
    """A wall of filled bags along x, laid in bond, `depth` bags thick at the
    foot; `bend` metres its ends come forward (+z). `slits`: firing gaps left in
    the top two courses."""
    r = rng("bags", seed)
    bl, bh, bd = 0.52, 0.165, 0.29
    rows = max(2, round(h / (bh * 0.94)))
    step = h / rows
    gaps = [(-length / 2 + length * (k + 1) / (slits + 1)) for k in range(slits)]
    for row in range(rows):
        thick = depth if row < rows * 0.6 else max(1, depth - 1)
        for lane in range(thick):
            n = max(1, round(length / (bl * 0.93)))
            half = 0.5 * (row % 2)
            for k in range(n + (row % 2)):
                x = -length / 2 + length * (k + 0.5 - half) / n
                w = bl
                if row % 2 and k in (0, n):
                    w = bl * 0.55
                    x += (0.12 if k == 0 else -0.12)
                if row >= rows - 2 and any(abs(x - g) < 0.24 for g in gaps):
                    continue
                q = x / (length / 2)
                z = bend * q * q + (lane - (thick - 1) / 2) * bd * 0.86 + r.uniform(-0.02, 0.02)
                yaw = -math.atan(2 * bend * q / (length / 2)) + r.uniform(-0.07, 0.07)
                if lane and row % 3 == 1 and False:
                    yaw += PI / 2
                bag(b, move(x, row * step, z, yaw=yaw, roll=r.uniform(-0.05, 0.05), pitch=r.uniform(-0.06, 0.06)), w * 1.02, step * 1.16, bd, r)
    for _ in range(2):
        s = r.choice((-1, 1))
        bag(b, move(s * (length / 2 - 0.2) + r.uniform(-0.1, 0.1), 0, bend + depth * bd * 0.5 + 0.22, yaw=r.uniform(-0.8, 0.8)), bl, bh, bd, r)


def bag(b, m, w, h, d, r, look="sandbag"):
    """A flattened, slumped sandbag, its neck tied at one end."""
    nu, nv = (3, 6) if coarse(b) else (6, 8)
    v, f = [], []
    sag = r.uniform(-0.012, 0.012)
    seed = r.random() * 50
    for i in range(nu + 1):
        t = i / nu
        s = min(t, 1 - t) * 2
        q = min(1.0, (0.30 + 1.5 * s) if s < 0.45 else 1.0)
        q = math.sin(min(1.0, q) * PI / 2)
        for k in range(nv):
            a = TAU * k / nv
            c, sn = math.cos(a), math.sin(a)
            # A squared-off oval: flat top and foot.
            px = math.copysign(abs(c) ** 0.65, c) * d / 2 * (0.78 + 0.22 * q)
            py = math.copysign(abs(sn) ** 0.75, sn) * h / 2 * q
            bump = 0.012 * noise.noise((t * 4 + seed, a * 1.2, seed))
            v.append(((t - 0.5) * w * (1.0 if 0 < i < nu else 0.96), h / 2 + py + bump + sag * math.sin(t * PI) * 2, px + bump))
    for i in range(nu):
        for k in range(nv):
            c = (k + 1) % nv
            f.append((i * nv + k, i * nv + c, (i + 1) * nv + c, (i + 1) * nv + k))
    f += [tuple(reversed(range(nv))), tuple(range(nu * nv, (nu + 1) * nv))]
    add(b, look, v, [q[::-1] for q in f], True, m=m, color=("tone", [K._tone(vary(r, 0.16))] * len(v)))
    if not coarse(b):
        box(b, w / 2 - 0.005, w / 2 + 0.045, h * 0.38, h * 0.62, -0.06, 0.06, look, 0.0, m=m, detail=True)


@saf(dust=0.45, dirt=0.8, reach=0.35)
def road_block(b, length=2.0, paint="red", seed=0):
    """A cast concrete road barrier along x, 0.8 m high, chipped, with lifting
    eyes; `paint`: red, yellow or None for its worn bands."""
    r = rng("block", seed)
    prof = [(-0.30, 0), (0.30, 0), (0.30, 0.08), (0.17, 0.30), (0.10, 0.80), (-0.10, 0.80), (-0.17, 0.30), (-0.30, 0.08)]
    n = 1 if coarse(b) else round(length / 0.25)
    v, f, t = [], [], []
    for i in range(n + 1):
        for k, (z, y) in enumerate(prof):
            q = 0.012 * noise.noise((i * 1.7 + seed, k * 2.3, 0)) if 0 < i < n else 0
            chip = -0.03 * max(0, noise.noise((i * 2.9, k * 5.1, seed)) - 0.15) if y > 0.7 else 0
            v.append((-length / 2 + length * i / n, y + chip * 2, z * (1 + chip * 2) + q))
    m = len(prof)
    for i in range(n):
        for k in range(m):
            c = (k + 1) % m
            f.append((i * m + k, i * m + c, (i + 1) * m + c, (i + 1) * m + k))
    f += [tuple(reversed(range(m))), tuple(range(n * m, (n + 1) * m))]
    add(b, "stone_worn", v, [q[::-1] for q in f], color=("tone", [K._tone((0.62, 0.60, 0.56, 0.8))] * len(v)))
    if paint:
        look = "st_red" if paint == "red" else "st_yellow"
        w = 0.25
        x = -length / 2 + 0.12
        k = 0
        while x + w < length / 2:
            if k % 2 == 0:
                for s in (-1, 1):
                    p = [(0.10, 0.795), (0.17, 0.30)]
                    q = [(x, p[0][1], s * (p[0][0] + 0.004)), (x + w, p[0][1], s * (p[0][0] + 0.004)), (x + w - 0.0, 0.42, s * 0.158), (x, 0.42, s * 0.158)]
                    add(b, look, q, [(3, 2, 1, 0) if s > 0 else (0, 1, 2, 3)], detail=True)
            x += w
            k += 1
    for x in (-length * 0.3, length * 0.3):
        pipe(b, [(x - 0.06, 0.78, 0), (x - 0.05, 0.87, 0), (x + 0.05, 0.87, 0), (x + 0.06, 0.78, 0)], 0.010, "stain_rust", 5, detail=True)
    del t


@saf(dust=0.4, dirt=0.7, reach=0.35)
def tyres(b, count=4, loose=1, seed=0):
    """A leaning stack of worn tyres, 0.65 m across, with one or two beside."""
    r = rng("tyres", seed)
    y = 0
    for k in range(count):
        rad = r.uniform(0.29, 0.34)
        w = r.uniform(0.17, 0.21)
        tyre(b, move(r.uniform(-0.05, 0.05), y + w / 2, r.uniform(-0.05, 0.05), pitch=r.uniform(-0.03, 0.03), roll=r.uniform(-0.03, 0.03)), rad, w)
        y += w * 0.97
    for k in range(loose):
        s = -1 if k else 1
        if (k + seed) % 2:
            tyre(b, move(s * 0.62, 0.09, r.uniform(-0.2, 0.3)), 0.31, 0.19)
        else:
            tyre(b, move(s * 0.44, 0.30, 0.1, yaw=0.3, roll=PI / 2 - 0.28 * s), 0.31, 0.18)


def tyre(b, m, rad=0.31, w=0.19, look="v_tyre"):
    """A bare tyre lying flat about `m`'s +y."""
    q, h = rad * 0.60, w / 2
    lathe(b, [(q, -h * 0.70), (rad * 0.84, -h * 1.02), (rad, -h * 0.70), (rad, h * 0.70), (rad * 0.84, h * 1.02), (q, h * 0.70), (rad * 0.86, h * 0.4), (rad * 0.86, -h * 0.4), (q, -h * 0.70)], look, 18, m=m, cap=False)
    if not coarse(b):
        for k in range(18):
            # The tread: grooves drawn dark across the crown.
            a = TAU * (k + 0.5) / 18
            s = 1 if k % 2 else -1
            q0, c = rad * math.cos(PI / 18) + 0.0015, m @ move(yaw=a)
            add(b, "v_dark", [(-0.007, s * h * 0.1 - h * 0.5, q0), (0.007, s * h * 0.1 - h * 0.5, q0), (0.007 + 0.02 * s, s * h * 0.1 + h * 0.5, q0), (-0.007 + 0.02 * s, s * h * 0.1 + h * 0.5, q0)], [(0, 1, 2, 3)], m=c, detail=True)


@saf(dust=0.45, dirt=0.75, reach=0.5)
def barricade(b, w=5.0, d=2.4, h=2.3, seed=0):
    """A street closed in a hurry, `w` along x: concrete blocks, tyres stacked
    behind, pallets, doors, a table and bed frame on top, planks, and coils of
    wire. Solid to about 1.3 m, broken above that to `h`."""
    r = rng("barricade", seed)
    n = max(1, round(w / 2.1))
    for k in range(n):
        x = -w / 2 + w * (k + 0.5) / n
        sub(b, road_block, move(x, 0, d * 0.22 + r.uniform(-0.1, 0.1), yaw=r.uniform(-0.12, 0.12)), length=w / n - 0.12, paint="red" if k % 2 == 0 else None, seed=seed + k)
        if r.random() < 0.7:
            sub(b, road_block, move(x + r.uniform(-0.2, 0.2), 0.80, d * 0.15, yaw=r.uniform(-0.2, 0.2), roll=r.uniform(-0.03, 0.03)), length=min(1.5, w / n - 0.4), paint=None, seed=seed + k + 9)
    x = -w / 2 + 0.35
    while x < w / 2 - 0.2:
        y = 0
        for _ in range(r.choice((4, 5, 6, 7))):
            t = r.uniform(0.17, 0.21)
            tyre(b, move(x + r.uniform(-0.05, 0.05), y + t / 2, -d * 0.22 + r.uniform(-0.05, 0.05)), r.uniform(0.29, 0.34), t)
            y += t * 0.97
        x += 0.70
    for k in range(3):
        pallet(b, move(-w * 0.32 + k * w * 0.3, 0.72 + r.uniform(0, 0.2), d * 0.02, yaw=r.uniform(-0.3, 0.3), pitch=-0.35 + r.uniform(-0.1, 0.1), roll=r.uniform(-0.25, 0.25)), r)
    A.door_leaf(b, 0.9, 2.0, "panel", "tb_green", r, move(w * 0.12, 0.25, d * 0.42, roll=1.25, pitch=-0.25) @ move(-0.45, 0, 0))
    for k in range(7):
        box(b, -r.uniform(0.8, 1.5), r.uniform(0.8, 1.4), -0.018, 0.018, -0.07, 0.07, r.choice(("tb_bare", "tb_grey", "tb_blue")), 0.004, m=move(r.uniform(-0.35, 0.35) * w, r.uniform(0.9, 1.5), r.uniform(-0.2, 0.3), yaw=r.uniform(-0.8, 0.8), roll=r.uniform(-0.7, 0.7), pitch=r.uniform(-0.5, 0.5)), r=r, wear=0.7, tone=vary(r, 0.14))
    for k in range(4):
        SK.crate_shape(b, move(r.uniform(-0.4, 0.4) * w, 1.3 + r.uniform(-0.1, 0.1), -d * 0.15 + r.uniform(-0.1, 0.1), yaw=r.random() * 3, roll=r.uniform(-0.2, 0.2)), r, 0.6, 0.42, 0.36)
    pts = []
    turns = round(w / 0.22)
    if not coarse(b):
        for k in range(turns * 9 + 1):
            t = k / (turns * 9)
            a = TAU * k / 9
            pts.append((-w / 2 + 0.1 + (w - 0.2) * t + 0.05 * math.sin(a), min(h, 1.72 + 0.12 * math.sin(t * 9)) + math.sin(a) * 0.30, d * 0.1 + math.cos(a) * 0.30))
        pipe(b, pts, 0.006, "galv", 3, detail=True)


def pallet(b, m, r, look="tb_bare"):
    for k in range(5):
        z = -0.5 + k * 0.25
        box(b, -0.6, 0.6, 0.11, 0.13, z - 0.05, z + 0.05, look, 0.002, m=m, r=r, wear=0.6, tone=vary(r, 0.14))
    for x in (-0.55, 0, 0.55):
        box(b, x - 0.045, x + 0.045, 0.02, 0.11, -0.55, 0.55, look, 0.002, m=m, tone=vary(r, 0.14))
    for z in (-0.5, 0, 0.5):
        box(b, -0.6, 0.6, 0.0, 0.02, z - 0.05, z + 0.05, look, 0.0, m=m, detail=True)


@saf(dust=0.35, dirt=0.7, reach=0.35)
def barrier_gate(b, length=4.2, up=0.0, seed=0):
    """A checkpoint's lifting pole across x, red and white, on a post with a
    counterweight at x = 0; `up` 0 closed to 1 upright. A stop plate hangs from
    its middle."""
    r = rng("gate", seed)
    box(b, -0.24, 0.24, 0, 0.10, -0.24, 0.24, "stone_worn", 0.02, r=r, wear=1.0)
    for s in (-1, 1):
        box(b, -0.06, 0.06, 0.1, 1.10, s * 0.10 - 0.02, s * 0.10 + 0.02, "st_white", 0.006)
    m = move(0, 1.0, 0, roll=up * 1.45)
    n = 9
    for k in range(n):
        a = -0.1 + (length + 0.1) * k / n
        pipe(b, [(a, 0, 0), (a + (length + 0.1) / n, 0, 0)], 0.045, "st_red" if k % 2 else "st_white", 10, m=m)
    pipe(b, [(-0.85, 0, 0), (-0.1, 0, 0)], 0.045, "st_white", 10, m=m)
    box(b, -1.05, -0.70, -0.20, 0.16, -0.13, 0.13, "stone_worn", 0.03, m=m, r=r, wear=1.0)
    pipe(b, [(0, 0, -0.14), (0, 0, 0.14)], 0.02, "st_iron", 7, m=m)
    mm = m @ move(length * 0.55, -0.35, 0)
    lathe(b, [(0.24, -0.004), (0.24, 0.002), (0.0001, 0.002)], "galv", 20, m=mm @ move(pitch=PI / 2))
    for s in (0, 1):
        decal(b, "round_stop", 0.5, mm @ move(yaw=PI * s), z=0.007, detail=False)
    for x in (-0.12, 0.12):
        pipe(b, [(x, 0.18, 0), (x, 0.33, 0)], 0.004, "nail_iron", 3, m=mm, detail=True)
    pipe(b, [(length + 0.02, 0, 0), (length + 0.02, 0.92, 0)], 0.03, "st_white", 6, m=move(0, 0, 0))
    pipe(b, [(length - 0.1, -1.0 + 1.9, 0.0), (length + 0.02, 0.92, 0), (length + 0.14, 1.04, 0)], 0.018, "st_white", 5)


@saf(dust=0.35, dirt=0.7, reach=0.3)
def bollards(b, count=4, spacing=1.4, kind="stone", chain=True, seed=0):
    """Bollards along x: turned "stone", or "iron" ones painted in bands, with
    a chain slung between."""
    r = rng("bollards", kind, seed)
    x0 = -(count - 1) * spacing / 2
    for k in range(count):
        m = move(x0 + k * spacing, 0, r.uniform(-0.02, 0.02), roll=r.uniform(-0.04, 0.04), pitch=r.uniform(-0.04, 0.04))
        if kind == "stone":
            shaft = [(0.20, -0.02), (0.205, 0.10), (0.19, 0.125), (0.158, 0.16), (0.148, 0.36), (0.136, 0.60)]
            ball_ = [(0.128, 0.725), (0.146, 0.75), (0.154, 0.80), (0.142, 0.855), (0.10, 0.905), (0.05, 0.928), (0.0001, 0.933)]
            lathe(b, K.crease([(0.20, -0.02), (0.205, 0.10)]) + shaft[1:] + [(0.136, 0.60), (0.158, 0.625), (0.168, 0.655), (0.158, 0.69), (0.128, 0.725)] + ball_, "stone_worn", 20, m=m, wobble=0.012, r=r)
        else:
            lathe(b, [(0.12, -0.02), (0.12, 0.05), (0.075, 0.08), (0.07, 0.40), (0.07, 0.40)], "st_iron", 12, m=m)
            lathe(b, [(0.071, 0.40), (0.071, 0.58)], "st_white", 12, m=m, cap=False)
            lathe(b, [(0.07, 0.58), (0.07, 0.76), (0.09, 0.79), (0.09, 0.82), (0.06, 0.90), (0.0001, 0.92)], "st_iron", 12, m=m)
        if chain and k < count - 1:
            y = 0.62 if kind == "stone" else 0.70
            pipe(b, hang((x0 + k * spacing + 0.14, y, 0), (x0 + (k + 1) * spacing - 0.14, y, 0), 0.22, 9), 0.014, "st_iron", 4)


# --- Wires -------------------------------------------------------------------------------------------------------
@saf(dust=0.2, dirt=0.6, reach=0.3)
def power_pole(b, h=7.5, arms=2, transformer=False, lamp=True, lean=0.10, seed=0):
    """A weathered timber pole with `arms` crossarms along x, brown insulators,
    a stay, a meter, coils of spare cable and a tangle under the arms; an
    optional `transformer` can and street lamp (reaching to +z). Wire ends:
    the insulators, 0.12 m above arms at h - 0.35 and h - 1.0, at x = -0.75,
    -0.45, 0.45 and 0.75; `cable_run` spans between them."""
    r = rng("pole", seed)
    m = move(roll=-lean / h * 1.0)
    prof = [(0.155 - 0.05 * t, h * t) for t in [k / 6 for k in range(7)]] + [(0.0001, h + 0.03)]
    lathe(b, prof, "tb_grey", 11, m=m, wobble=0.05, r=r)
    for k in range(arms):
        y = h - 0.35 - k * 0.65
        box(b, -0.90, 0.90, y - 0.055, y + 0.055, 0.08, 0.18, "tb_grey", 0.012, m=m, r=r, wear=0.8, tone=vary(r, 0.12))
        for s in (-1, 1):
            pipe(b, [(s * 0.55, y - 0.03, 0.13), (0, y - 0.42, 0.10)], 0.014, "st_ironrust", 4, m=m)
            for x in (0.45, 0.75):
                mm = m @ move(s * x, y + 0.05, 0.13)
                lathe(b, [(0.012, 0), (0.012, 0.05), (0.045, 0.05), (0.03, 0.075), (0.042, 0.085), (0.028, 0.11), (0.034, 0.125), (0.0001, 0.15)], "insulator" if (k + seed) % 2 == 0 else "ceramic", 9, m=mm)
    # The tangle: loops and drops between the arms and down the pole.
    if not coarse(b):
        for _ in range(9):
            x0, x1 = r.choice((-0.75, -0.45, 0.45, 0.75)), r.choice((-0.75, -0.45, 0.0, 0.45, 0.75))
            y0, y1 = h - 0.35 + 0.15, h - 0.35 - 0.65 * (arms - 1) + r.uniform(-0.6, 0.1)
            pipe(b, hang((x0, y0, 0.14 + r.uniform(-0.05, 0.05)), (x1, y1, 0.16 + r.uniform(-0.05, 0.12)), r.uniform(0.15, 0.6), 7), 0.007, "cable_black", 4, m=m, detail=True)
        for k in range(3):
            a = 0.5 + k * 0.5
            pipe(b, [(math.sin(a) * 0.15, h - 1.2, math.cos(a) * 0.15), (math.sin(a) * 0.16, h * 0.5, math.cos(a) * 0.165), (math.sin(a) * 0.17, 1.9 - 0.2 * k, math.cos(a) * 0.17)], 0.009, "cable_black", 4, m=m, detail=True)
        for k in range(3):
            q = 0.20 + 0.03 * k
            ring = [(math.cos(TAU * i / 14) * q, h - 1.75 + math.sin(TAU * i / 14) * q * 1.15 - 0.03 * k, 0.17 + 0.012 * k) for i in range(15)]
            pipe(b, ring, 0.010, "cable_black", 4, m=m, cap=False, detail=True)
    box(b, -0.11, 0.11, 1.45, 1.80, 0.12, 0.26, "st_grey", 0.012, m=m)
    box(b, -0.07, 0.07, 1.62, 1.76, 0.26, 0.268, "v_dark", 0.004, m=m, detail=True)
    board(b, "plate_volt", 0.24, m @ move(0, 2.15, 0.145), r, thick=0.008, look="galv", border=0)
    if transformer:
        y = h - 2.35
        lathe(b, [(0.0001, 0), (0.25, 0.0), (0.27, 0.03), (0.27, 0.78), (0.29, 0.80), (0.29, 0.84), (0.12, 0.90), (0.0001, 0.91)], "st_grey", 18, m=m @ move(0.0, y, 0.44))
        for k in range(10):
            a = TAU * k / 10
            box(b, -0.008, 0.008, 0.12, 0.70, 0.26, 0.34, "st_grey", m=m @ move(0, y, 0.44, yaw=a), detail=True)
        for x in (-0.12, 0.12):
            lathe(b, [(0.05, 0.86), (0.03, 0.91), (0.045, 0.95), (0.028, 1.0), (0.04, 1.04), (0.0001, 1.10)], "insulator", 9, m=m @ move(x, y, 0.44))
            pipe(b, hang((x, y + 1.08, 0.44), (x * 4, h - 0.9, 0.16), 0.12, 6), 0.007, "cable_black", 4, m=m, detail=True)
        for yy in (0.15, 0.68):
            box(b, -0.05, 0.05, y + yy, y + yy + 0.05, 0.1, 0.2, "st_ironrust", 0.004, m=m)
    if lamp:
        y = h - 2.0 if not transformer else h - 2.9
        pipe(b, [(0, y, 0.12), (0, y + 0.35, 0.45), (0, y + 0.42, 0.95), (0, y + 0.34, 1.12)], 0.022, "st_grey", 6, m=m)
        lathe(b, [(0.05, 0.10), (0.07, 0.05), (0.20, -0.03), (0.205, -0.05), (0.18, -0.03), (0.05, 0.03)], "enamel", 14, m=m @ move(0, y + 0.27, 1.17, pitch=0.15), cap=False)
        ball(b, (0, y + 0.23, 1.17), 0.05, "ceramic", m=m, rings=5, sides=8)
    # A stay wire to the ground.
    pipe(b, [(-0.05, h - 1.3, -0.1), (-0.35, 0.05, -2.0)], 0.006, "galv", 3, m=m)


@saf(dust=0.0, dirt=0.0, ground=False, ao=0.0)
def cable_run(b, length=12.0, count=5, sag=0.55, drop=0.0, spread=1.5, tangle=1, seed=0):
    """Wires along x from (0, 0, 0) to (`length`, -`drop`, 0), `count` of them
    `spread` apart across z, each with its own sag, two of them twisted
    together; `tangle` adds that many knots and a pair of shoes or rags."""
    r = rng("cables", seed)
    for k in range(count):
        z = (k / max(1, count - 1) - 0.5) * spread
        s = sag * r.uniform(0.75, 1.35)
        pts = hang((0, r.uniform(-0.02, 0.02), z), (length, -drop + r.uniform(-0.02, 0.02), z * r.uniform(0.7, 1.0)), s, 6 if coarse(b) else 14)
        pipe(b, pts, r.choice((0.008, 0.010, 0.014)), "cable_black", 3 if coarse(b) else 4)
        if k == 0 and not coarse(b):
            pipe(b, [(x, y - 0.02 + 0.018 * math.sin(x * 9), zz + 0.018 * math.cos(x * 9)) for x, y, zz in K.along(pts, 40)] if False else [(x, y - 0.025, zz + 0.01) for x, y, zz in pts], 0.007, "cable_black", 3)
    if coarse(b):
        return
    for _ in range(tangle):
        t = r.uniform(0.2, 0.8)
        z = r.uniform(-0.5, 0.5) * spread
        c = Vector((length * t, -drop * t - sag * 4 * t * (1 - t) - 0.05, z))
        for q in range(3):
            pts = [tuple(c + Vector((math.cos(a + q) * 0.16, math.sin(a * 1.0 + q) * 0.14 - 0.08, math.cos(a * 2 + q) * 0.10))) for a in [TAU * i / 9 for i in range(10)]]
            pipe(b, pts, 0.007, "cable_black", 3, cap=False, detail=True)


@saf(dust=0.15, dirt=0.0, ground=False, reach=0.15, ao=0.5)
def wall_cables(b, length=5.0, count=4, boxes=2, seed=0):
    """Cables stapled along a wall's face (x, at z = 0), drooping between
    clips, with junction boxes and a loose end or two."""
    r = rng("wcables", seed)
    for k in range(count):
        y = -0.05 * k + r.uniform(-0.02, 0.02)
        x = 0
        pts = [(-length / 2, y, 0.02)]
        while x < length:
            step = r.uniform(0.5, 1.1)
            nx = min(length, x + step)
            pts += [((x + nx) / 2 - length / 2, y - r.uniform(0.01, 0.06), 0.025), (nx - length / 2, y + r.uniform(-0.01, 0.01), 0.018)]
            x = nx
        pipe(b, pts, r.choice((0.007, 0.010)), r.choice(("cable_black", "cable_black", "st_grey")), 4)
    for k in range(boxes):
        x = -length / 2 + length * (k + 0.5) / boxes + r.uniform(-0.3, 0.3)
        box(b, x - 0.09, x + 0.09, -0.19, 0.07, 0, 0.08, "st_grey", 0.01)
        if not coarse(b):
            pipe(b, hang((x - 0.03, -0.18, 0.05), (x + 0.15, -1.1 - r.random(), 0.02), 0.05, 5), 0.007, "cable_black", 4, detail=True)


# --- On walls and roofs -----------------------------------------------------------------------------------------------
@saf(dust=0.35, dirt=0.0, ground=False, reach=0.3)
def ac_unit(b, w=0.82, stain=True, seed=0):
    """An air conditioner's outdoor box on brackets, its fan behind a wire
    guard, pipes into the wall, and a rust run below. Origin: the wall, at its
    foot."""
    r = rng("ac", seed)
    h, d = w * 0.68, w * 0.36
    z0 = 0.09
    box(b, -w / 2, w / 2, 0, h, z0, z0 + d, "st_white", 0.014)
    c = move(-w * 0.12, h * 0.5, z0 + d)
    q = h * 0.40
    lathe(b, [(q * 1.06, 0.0), (q * 1.06, 0.012), (q, 0.012), (q, -0.005), (0.0001, -0.02)], "v_dark", 20, m=c @ move(pitch=PI / 2), cap=False)
    for k in range(5):
        a = TAU * k / 5 + 0.3
        add(b, "st_grey", [(math.cos(a) * q * 0.2, math.sin(a) * q * 0.2, 0.002), (math.cos(a) * q * 0.9, math.sin(a) * q * 0.9, 0.0), (math.cos(a + 0.5) * q * 0.85, math.sin(a + 0.5) * q * 0.85, 0.006), (math.cos(a + 0.8) * q * 0.2, math.sin(a + 0.8) * q * 0.2, 0.004)], [(0, 1, 2, 3)], m=c)
    for k in range(4):
        rr = q * (0.28 + 0.24 * k)
        pipe(b, [(math.cos(TAU * i / 18) * rr, math.sin(TAU * i / 18) * rr, 0.022) for i in range(19)], 0.004, "st_grey", 3, m=c, cap=False, detail=True)
    for k in range(6):
        a = TAU * k / 6
        pipe(b, [(0, 0, 0.026), (math.cos(a) * q * 1.04, math.sin(a) * q * 1.04, 0.018)], 0.004, "st_grey", 3, m=c, detail=True)
    for k in range(6):
        box(b, w * 0.26, w * 0.46, h * 0.22 + k * h * 0.10, h * 0.22 + k * h * 0.10 + 0.012, z0 + d - 0.002, z0 + d + 0.006, "st_grey", detail=True)
    for s in (-1, 1):
        box(b, s * w * 0.36 - 0.02, s * w * 0.36 + 0.02, -0.035, 0.0, 0, z0 + d, "st_ironrust", 0.003)
        pipe(b, [(s * w * 0.36, -0.30, 0.01), (s * w * 0.36, -0.03, z0 + d - 0.05)], 0.012, "st_ironrust", 4)
    pipe(b, [(w * 0.46, h * 0.25, z0 + d * 0.5), (w * 0.62, h * 0.22, z0 + d * 0.4), (w * 0.64, h * 0.6, 0.06), (w * 0.60, h * 0.75, 0.0)], 0.022, "sack_pale", 6)
    if stain:
        K.streak(b, -w * 0.2, 0.0, 0.5, 1.5, r, strength=0.55, color=(0.55, 0.38, 0.24))
        pipe(b, [(-w * 0.3, 0.0, z0 + 0.05), (-w * 0.32, -0.25, 0.05), (-w * 0.31, -0.8, 0.025)], 0.008, "plastic_white", 4, detail=True)


@saf(dust=0.25, dirt=0.35, reach=0.3)
def drainpipe(b, h=6.0, color="galv", shoe=True, seed=0):
    """A rainwater pipe down a wall: a hopper at the top, clips, one joint that
    leaks, and a kicked-in shoe at the foot (`shoe`; without it the pipe stops
    short, broken off). Origin: the wall, at the pipe's foot."""
    r = rng("drain", seed)
    q, z = 0.048, 0.085
    foot = 0.22 if shoe else r.uniform(0.7, 1.3)
    bend = r.uniform(-0.02, 0.02)
    pipe(b, [(0, h - 0.3, z), (bend, h * 0.55, z + 0.004), (0, foot + 0.05, z), (0.0, foot - 0.06, z + (0.05 if shoe else 0.0))], q, color, 8)
    if shoe:
        pipe(b, [(0, foot, z + 0.02), (0.01, foot - 0.10, z + 0.12)], q * 1.12, color, 8)
    lathe(b, [(q * 1.05, -0.30), (0.10, -0.12), (0.12, 0.0), (0.105, 0.0), (0.05, -0.12)], color, 8, m=move(0, h, z + 0.03))
    pipe(b, [(0, h - 0.04, z + 0.03), (0, h + 0.10, 0.0)], 0.035, color, 6)
    y = foot + 0.5
    while y < h - 0.5:
        lathe(b, [(q * 1.22, 0), (q * 1.22, 0.045)], color, 8, m=move(0, y, z), cap=False)
        box(b, -0.075, 0.075, y + 0.005, y + 0.04, 0.0, z, "st_ironrust", 0.004, detail=True)
        y += r.uniform(1.25, 1.6)
    K.streak(b, 0.0, r.uniform(h * 0.45, h * 0.8), 0.34, r.uniform(1.2, 2.2), r, strength=0.5, color=(0.50, 0.40, 0.29))
    K.streak(b, 0.0, 0.75, 0.5, 0.7, r, strength=0.2, color=(0.58, 0.51, 0.41))


@saf(dust=0.2, dirt=0.0, ground=False, reach=0.2)
def meters(b, count=3, seed=0):
    """Electricity meters and a fuse box on a painted board, conduit up and
    down. Origin: the wall, at the board's foot."""
    r = rng("meters", seed)
    w = 0.10 + count * 0.24
    box(b, -w / 2, w / 2, 0, 0.62, 0, 0.022, "tb_grey", 0.005, r=r, wear=0.6)
    for k in range(count):
        x = -w / 2 + 0.05 + 0.24 * (k + 0.5)
        y = 0.24 + r.uniform(-0.02, 0.03)
        box(b, x - 0.085, x + 0.085, y, y + 0.27, 0.02, 0.10, "plastic_black" if k % 2 else "st_grey", 0.016)
        lathe(b, [(0.068, 0), (0.068, 0.03), (0.055, 0.04), (0.0001, 0.042)], "glass_shop", 14, m=move(x, y + 0.17, 0.10, pitch=PI / 2), cap=False)
        lathe(b, [(0.062, 0.004), (0.0001, 0.004)], "enamel", 12, m=move(x, y + 0.17, 0.10, pitch=PI / 2), cap=False)
        pipe(b, [(x, y, 0.05), (x + r.uniform(-0.03, 0.03), 0.04, 0.03), (x, -0.4 - 0.2 * r.random(), 0.015)], 0.009, "cable_black", 4)
    pipe(b, [(-w / 2 + 0.03, 0.6, 0.03), (-w / 2 + 0.03, 1.8, 0.02)], 0.016, "galv", 6)
    decal(b, "plate_volt", 0.16, move(w / 2 - 0.12, 0.12, 0.022), z=0.004)


@saf(dust=0.4, dirt=0.1, reach=0.3)
def sat_dish(b, rad=0.45, wall=False, seed=0):
    """A satellite dish aimed up to +z, on a roof post, or on a wall arm
    (`wall`: origin on the wall's face)."""
    r = rng("dish", seed)
    if wall:
        pipe(b, [(0, 0, 0), (0, 0.0, 0.30), (0, 0.18, 0.36)], 0.02, "galv", 6)
        box(b, -0.07, 0.07, -0.09, 0.09, 0, 0.01, "galv", 0.003)
        c = move(0, 0.22, 0.38, yaw=0.35, pitch=-0.65)
    else:
        lathe(b, [(0.17, 0), (0.15, 0.10), (0.03, 0.12)], "stone_worn", 9, wobble=0.1, r=r)
        pipe(b, [(0, 0.05, 0), (0, 0.62, 0)], 0.024, "galv", 7)
        c = move(0, 0.66, 0.05, yaw=0.0, pitch=-0.65)
    prof = [(0.0001, 0.0), (rad * 0.35, rad * 0.035), (rad * 0.7, rad * 0.15), (rad, rad * 0.31), (rad * 1.03, rad * 0.32)]
    t = vary(r, 0.1)
    lathe(b, prof[::-1] if False else prof, "st_white", 20, m=c @ move(0, 0, 0.05, pitch=PI / 2), cap=False, tone=t)
    lathe(b, [(q, y - 0.008) for q, y in prof][::-1], "st_grey", 20, m=c @ move(0, 0, 0.05, pitch=PI / 2), cap=False)
    pipe(b, [(0, -rad * 0.95, 0.05 + rad * 0.2), (0, -rad * 0.55, rad * 1.0), (0, -rad * 0.12, rad * 1.12)], 0.010, "galv", 5, m=c)
    lathe(b, [(0.028, -0.05), (0.035, 0.05), (0.0001, 0.055)], "plastic_white", 8, m=c @ move(0, -rad * 0.06, rad * 1.12, pitch=-PI / 2 + 0.3))


@saf(dust=0.5, dirt=0.4, reach=0.5)
def water_tank(b, kind="plastic", seed=0):
    """A rooftop water tank with its pipe, about 1.2 m across and 1.7 m high:
    "plastic" (a ribbed white or blue drum on blocks) or "steel" (a riveted
    galvanised cylinder on an angle-iron stand)."""
    r = rng("tank", kind, seed)
    if kind == "plastic":
        look = "plastic_white" if seed % 2 == 0 else "plastic_blue"
        for x in (-0.35, 0.35):
            box(b, x - 0.1, x + 0.1, 0, 0.20, -0.5, 0.5, "brick_mud", 0.01, r=r, wear=0.8)
        prof = [(0.56, 0.20), (0.58, 0.24)]
        for k in range(5):
            y = 0.30 + k * 0.19
            prof += [(0.58, y), (0.605, y + 0.03), (0.605, y + 0.09), (0.58, y + 0.12)]
        prof += [(0.56, 1.28), (0.46, 1.40), (0.24, 1.48), (0.24, 1.54), (0.26, 1.54), (0.26, 1.60), (0.0001, 1.62)]
        lathe(b, prof, look, 22)
        top = 1.3
    else:
        for x in (-0.45, 0.45):
            for z in (-0.45, 0.45):
                box(b, x - 0.025, x + 0.025, 0, 0.62, z - 0.025, z + 0.025, "st_ironrust", 0.003)
            pipe(b, [(x, 0.05, -0.45), (x, 0.58, 0.45)], 0.012, "st_ironrust", 4)
        box(b, -0.52, 0.52, 0.60, 0.64, -0.52, 0.52, "st_ironrust", 0.004)
        lathe(b, [(0.52, 0.64), (0.52, 1.50), (0.54, 1.52), (0.50, 1.54), (0.15, 1.66), (0.0001, 1.68)], "galv", 22)
        for y in (0.70, 1.08, 1.46):
            lathe(b, [(0.52, y - 0.02), (0.532, y - 0.015), (0.532, y + 0.015), (0.52, y + 0.02)], "st_ironrust", 22, cap=False)
        top = 1.4
    pipe(b, [(0.50, top - 0.75, 0.1), (0.72, top - 0.75, 0.1), (0.74, 0.10, 0.12), (1.1, 0.06, 0.2)], 0.022, "galv", 6)
    pipe(b, [(-0.50, top, 0.0), (-0.68, top, 0.0), (-0.70, 0.05, 0.02)], 0.018, "galv", 6)


@saf(dust=0.2, dirt=0.0, ground=False, reach=0.2, ao=0.4)
def laundry(b, length=4.5, count=8, sag=0.22, poles=False, wall=False, seed=0):
    """Washing on a line from (-x, 0, 0) to (x, 0, 0): sheets, shirts, trousers,
    a rug, pegged. `poles`: stands it on two roof poles 1.9 m high (the origin
    is then the ground). `wall`: iron arms carry the line 0.5 m off the wall behind."""
    r = rng("laundry", seed)
    y = 1.9 if poles else 0.0
    line = hang((-length / 2, y, 0), (length / 2, y, 0), sag, 16)
    pipe(b, line, 0.005, "cable_black", 3)
    if wall:
        for s in (-1, 1):
            pipe(b, [(s * length / 2, 0.03, 0.04), (s * length / 2, 0.0, -0.5)], 0.012, "st_ironrust", 5)
            pipe(b, [(s * length / 2, 0.01, -0.12), (s * length / 2, -0.32, -0.5)], 0.008, "st_ironrust", 4)
    if poles:
        for s in (-1, 1):
            pipe(b, [(s * length / 2, 0, 0), (s * length / 2, y + 0.08, 0)], 0.022, "galv", 6)
            lathe(b, [(0.18, 0), (0.16, 0.12), (0.03, 0.14)], "stone_worn", 9, m=move(s * length / 2, 0, 0), wobble=0.1, r=r)

    def at(x):
        t = x / length + 0.5
        return y - sag * 4 * t * (1 - t)
    x = -length / 2 + 0.25
    colors = ("cl_white", "cl_blue", "cl_red", "cl_teal", "cl_saffron", "cl_grey", "cl_pink", "cl_white", "cl_green")
    n = 0
    while n < count and x < length / 2 - 0.3:
        kind = r.choice(("sheet", "shirt", "shirt", "trousers", "towel"))
        w, h = {"sheet": (1.05, 1.15), "shirt": (0.62, 0.66), "trousers": (0.42, 0.95), "towel": (0.45, 0.75)}[kind]
        if x + w > length / 2 - 0.1:
            break
        c = r.choice(colors)
        nx, ny = (3, 3) if coarse(b) else (8, 7)
        puff, phase = r.uniform(0.05, 0.16), r.random() * 6

        def point(u, v, w=w, h=h, x=x, puff=puff, phase=phase):
            px = x + u * w
            return (px, at(px) - 0.01 - v * h, puff * v * math.sin(PI * u + phase * 0.2) + 0.03 * math.sin(u * 13 + phase) * (0.4 + v))
        holes = []
        looks = c
        if kind == "sheet" and r.random() < 0.6:
            looks = [c, "cl_white", c, c]
        grid = [[point(i / nx, j / ny) for j in range(ny + 1)] for i in range(nx + 1)]
        if kind == "trousers" and not coarse(b):
            holes = [(i, j) for i in (3, 4) for j in range(3, ny)]
        if kind == "shirt" and not coarse(b):
            # Upside down by its hem: sleeves hang from the far corners.
            holes = [(i, j) for i in (0, 1, 6, 7) for j in range(0, 4)] + [(i, 6) for i in (3, 4)]
        K.cloth(b, grid, looks, sway=[[0.6 * j / ny for j in range(ny + 1)] for _ in range(nx + 1)], holes=holes)
        for q in (0.12, 0.88) if kind != "shirt" else (0.30, 0.70):
            px = x + q * w
            box(b, px - 0.006, px + 0.006, at(px) - 0.045, at(px) + 0.025, -0.010, 0.010, "tb_pale", detail=True)
        x += w + r.uniform(0.05, 0.22)
        n += 1


# --- Ground clutter ---------------------------------------------------------------------------------------------------
def spill(b, m, r, look, size):
    """A garment dropped in a heap: creases run out from where it landed, the
    hem lies flat and ragged."""
    s0, n = r.uniform(0, 60), 6 if coarse(b) else 14
    turn, squash = r.random() * TAU, r.uniform(0.6, 0.9)
    g = []
    for i in range(n):
        row = []
        for j in range(n):
            u, v = i / (n - 1) * 2 - 1, j / (n - 1) * 2 - 1
            a, q = math.atan2(v, u), max(abs(u), abs(v))
            # A square of cloth drawn in to a rough round, lobed like sleeves.
            rim = 0.62 + 0.30 * noise.noise((math.cos(a) * 1.3 + s0, math.sin(a) * 1.3, 3.0)) + 0.16 * math.cos(3 * a + turn)
            rad = q * rim * size
            fold = 1.0 - abs(noise.noise((math.cos(a) * 2.6 + s0, math.sin(a) * 2.6, q * 1.4))) * 3.2
            lump = noise.noise((u * 1.9 + s0, v * 1.9, 9.0))
            y = 0.012 + (1.0 - q * q) * (0.075 + 0.06 * lump) + max(0.0, fold) ** 2 * 0.045 * min(1.0, q * 2.2) * (1.15 - q)
            row.append((math.cos(a) * rad, max(0.010, y), math.sin(a) * rad * squash))
        g.append(row)
    K.cloth(b, g, look, m=m)


@saf(dust=0.35, dirt=0.6, reach=0.3)
def luggage(b, count=7, w=1.8, cart=False, seed=0):
    """Bags dropped by people leaving: cases standing and burst open, bundles,
    a pram-sized trunk; `cart` loads them on a two-wheeled hand truck."""
    r = rng("luggage", seed)
    for k in range(count):
        x = (r.random() - 0.5) * w
        z = (r.random() - 0.5) * 0.9
        kind = r.random()
        m = move(x, 0, z, yaw=r.random() * TAU)
        if kind < 0.55:
            V.suitcase(b, m, r, flat=r.random() < 0.35)
        elif kind < 0.8:
            q = r.uniform(0.19, 0.27)
            lathe(b, [(0.02, 0), (q, 0.05), (q * 1.05, q * 0.8), (q * 0.6, q * 1.35), (0.06, q * 1.5), (0.10, q * 1.8), (0.0001, q * 1.7)], r.choice(("cushion_teal", "cushion_red", "bed_linen", "sack")), 11, m=m, wobble=0.10, r=r)
        else:
            lw, lh = 0.8, 0.42
            box(b, -lw / 2, lw / 2, 0, lh, -0.24, 0.24, "tb_green", 0.015, m=m, r=r, wear=0.8)
            for q in (-0.3, 0, 0.3):
                box(b, q - 0.025, q + 0.025, -0.002, lh + 0.006, -0.247, 0.247, "tb_pale", 0.004, m=m)
            box(b, -0.05, 0.05, lh - 0.12, lh - 0.02, 0.24, 0.255, "brass_old", 0.004, m=m, detail=True)
    # One burst open, clothes spilling.
    m = move(w * 0.42, 0, 0.45, yaw=0.5)
    box(b, -0.34, 0.34, 0, 0.10, -0.24, 0.24, "leather", 0.015, m=m)
    box(b, -0.31, 0.31, 0.10, 0.105, -0.21, 0.21, "leather_dark", m=m)
    box(b, -0.34, 0.34, 0, 0.08, 0.0, 0.46, "leather", 0.015, m=m @ move(0, 0.10, -0.24, pitch=-1.9))
    for k in range(6):
        c = r.choice(("cl_white", "cl_red", "cl_blue", "cl_saffron", "cl_sand", "cl_teal", "cl_grey"))
        spill(b, m @ move(r.uniform(-0.28, 0.28), 0.10 if k < 2 else 0.0, r.uniform(-0.08, 0.1) if k < 2 else r.uniform(0.2, 0.75), yaw=r.random() * TAU), r, c, r.uniform(0.34, 0.5))
    del cart


@saf(dust=0.4, dirt=0.7, reach=0.35)
def crates(b, w=2.0, d=1.4, h=2.2, kind="mixed", seed=0):
    """A stack of goods to `h`: slatted and boarded crates, cartons, drums,
    under a tarpaulin corner. `kind`: mixed, wood, bottles."""
    r = rng("crates", kind, seed)
    y = 0
    level = 0
    while y < h - 0.25:
        ch = min(h - y, r.choice((0.42, 0.55, 0.62)))
        nx = max(1, round(w / 0.75) - (level > 1))
        nz = max(1, round(d / 0.7) - (level > 1))
        for i in range(nx):
            for j in range(nz):
                if level and r.random() < 0.22:
                    continue
                cw, cd = w / nx * 0.94, d / nz * 0.94
                m = move(-w / 2 + w / nx * (i + 0.5), y, -d / 2 + d / nz * (j + 0.5), yaw=r.uniform(-0.05, 0.05) * (1 + level))
                q = r.random()
                if kind == "mixed" and q < 0.28:
                    box(b, -cw / 2, cw / 2, 0, ch, -cd / 2, cd / 2, "card", 0.008, m=m, r=r, tone=vary(r, 0.12))
                    box(b, -0.03, 0.03, -0.001, ch + 0.002, -cd / 2 - 0.002, cd / 2 + 0.002, "clay_pale" if False else "paper", 0, m=m, detail=True)
                    if r.random() < 0.6:
                        decal(b, "stencil_fragile", cw * 0.7, m @ move(0, ch * 0.5, cd / 2), z=0.004)
                elif q < 0.65 or kind == "bottles":
                    SK.crate_shape(b, m, r, cw, cd, ch)
                    if kind == "bottles" or r.random() < 0.3:
                        for a in range(3):
                            for c in range(2):
                                lathe(b, [(0.045, 0), (0.045, 0.2), (0.016, 0.28), (0.016, 0.34)], "gl_green" if r.random() < 0.7 else "gl_saffron", 7, m=m @ move((a - 1) * cw * 0.27, 0.04, (c - 0.5) * cd * 0.4))
                else:
                    box(b, -cw / 2, cw / 2, 0, ch, -cd / 2, cd / 2, "tb_pale", 0.006, m=m, r=r, wear=0.6, tone=vary(r, 0.14))
                    for s in (-1, 1):
                        for q2 in (-1, 1):
                            box(b, s * cw / 2 - 0.035 * (1 + s) + 0.0, s * cw / 2 + 0.035 * (1 - s), 0, ch, q2 * cd / 2 - 0.008, q2 * cd / 2 + 0.014, "tb_bare", 0.003, m=m, detail=True)
                        box(b, -cw / 2, cw / 2, (ch - 0.07) * (s > 0), (ch - 0.07) * (s > 0) + 0.07, cd / 2 - 0.005, cd / 2 + 0.015, "tb_bare", 0.003, m=m, r=r, wear=0.5, detail=True)
                    if r.random() < 0.4:
                        decal(b, r.choice(("stencil_fragile", "stencil_flour")), cw * 0.6, m @ move(0, ch * 0.5, cd / 2), z=0.006)
        y += ch
        level += 1


@saf(dust=0.35, dirt=0.85, reach=0.35)
def bins(b, count=3, bags=5, seed=0):
    """Steel rubbish bins, one lid off, one tipped over, with tied bags and
    litter, along x."""
    r = rng("bins", seed)
    for k in range(count):
        x = -count * 0.36 + 0.36 + k * 0.72
        tipped = k == count - 1 and count > 1
        m = move(x, 0, r.uniform(-0.05, 0.05), yaw=r.random() * 6) if not tipped else move(x + 0.15, 0.29, 0.25, yaw=0.5, pitch=PI / 2 - 0.04)
        prof = [(0.24, 0.0), (0.25, 0.02)]
        for q in range(4):
            y = 0.12 + q * 0.17
            prof += [(0.255 + 0.006 * q, y), (0.272 + 0.006 * q, y + 0.03), (0.258 + 0.006 * q, y + 0.06)]
        prof += [(0.285, 0.80), (0.30, 0.82), (0.28, 0.82), (0.255, 0.1), (0.0001, 0.08)]
        lathe(b, prof, "galv", 18, m=m, cap=False, tone=vary(r, 0.14))
        for s in (-1, 1):
            pipe(b, [(s * 0.28, 0.62, -0.06), (s * 0.34, 0.62, 0), (s * 0.28, 0.62, 0.06)], 0.009, "nail_iron", 4, m=m, detail=True)
        if k == 0:
            lid = m @ move(0, 0.82, 0)
        elif k == 1:
            lid = move(x - 0.2, 0.28, 0.40, pitch=1.25)
        else:
            lid = None
        if lid is not None:
            lathe(b, [(0.31, -0.03), (0.315, 0.0), (0.28, 0.035), (0.10, 0.07), (0.0001, 0.075)], "galv", 18, m=lid)
            pipe(b, [(-0.06, 0.07, 0), (-0.05, 0.11, 0), (0.05, 0.11, 0), (0.06, 0.07, 0)], 0.009, "nail_iron", 4, m=lid, detail=True)
    for _ in range(bags):
        q = r.uniform(0.20, 0.30)
        lathe(b, [(0.03, 0), (q, 0.03), (q * 1.12, q * 0.55), (q * 0.85, q * 1.05), (0.07, q * 1.35), (0.05, q * 1.42), (0.10, q * 1.62), (0.0001, q * 1.5)], r.choice(("plastic_black", "plastic_black", "plastic_blue")), 12, m=move(r.uniform(-0.5, 0.5) * count * 0.8, 0, r.choice((-0.42, 0.45)) + r.uniform(-0.1, 0.1), yaw=r.random() * 6), wobble=0.16, r=r)
    for _ in range(8):
        a = r.random() * TAU
        decal(b, r.choice(("paper_0", "paper_1", "paper_2")), 0.22, move(r.uniform(-0.6, 0.6) * count * 0.7, 0.008 + r.random() * 0.006, r.uniform(-0.6, 0.8), yaw=a) @ move(pitch=-PI / 2 + r.uniform(0.0, 0.12)))


@saf(dust=0.0, dirt=0.0, ground=False, ao=0.2, drift=0.05)
def litter(b, w=3.0, d=2.0, count=22, seed=0):
    """Papers, cartons, leaves and a shoe blown over `w` x `d` of ground."""
    r = rng("litter", seed)
    for _ in range(count):
        m = move((r.random() - 0.5) * w, 0.006 + r.random() * 0.008, (r.random() - 0.5) * d, yaw=r.random() * TAU)
        q = r.random()
        if q < 0.55:
            g = [[((i - 1) * 0.10, 0.012 * math.sin(i * 2.1 + q * 40) + 0.012, (j - 1) * 0.14) for j in range(3)] for i in range(3)]
            K.picture(b, r.choice(("paper_0", "paper_1", "paper_2", "poster_notice")), g, m=m, tones=(0.42, 0.35, 0.25, r.uniform(0.45, 0.8)))
        elif q < 0.75:
            box(b, -0.09, 0.09, 0, 0.05, -0.06, 0.06, "card", 0.004, m=m, r=r, warp=0.02)
        elif q < 0.9:
            P.leaf_card(b, "palm_dry", m @ move(pitch=PI / 2 - 0.05), 0.2, 0.55, tone=(0.9, 0.8, 0.62), sway=0.02)
        else:
            lathe(b, [(0.03, 0), (0.03, 0.10), (0.0001, 0.10)], r.choice(("tin_rust", "tin", "galv")), 9, m=m @ move(0, 0.03, 0, pitch=PI / 2))


@saf(dust=0.45, dirt=0.8, reach=0.6, ao=0.85)
def utility_hut(b, w=2.4, d=2.6, h=2.6, seed=0):
    """A small flat-roofed block hut (transformer, pump, latrine): louvred
    steel doors at +z, a vent, a danger plate, a drain."""
    r = rng("hut", seed)
    x, z = w / 2, d / 2
    box(b, -x, x, 0, h - 0.12, -z, z, "pl_sand", 0.02, r=r, wear=0.6)
    box(b, -x - 0.10, x + 0.10, h - 0.14, h, -z - 0.10, z + 0.10, "stone_worn", 0.02, r=r, wear=1.0)
    for s in ((move(0, 0, z), w), (move(0, 0, -z, yaw=PI), w), (move(x, 0, 0, yaw=PI / 2), d), (move(-x, 0, 0, yaw=-PI / 2), d)):
        box(b, -s[1] / 2 - 0.01, s[1] / 2 + 0.01, 0, 0.55, -0.01, 0.012, "pl_terracotta", 0.004, m=s[0], r=r, wear=0.4)
    A.brick_patch_shape(b, 0.9, 0.7, "pl_sand", seed + 3, m=move(-x, 1.5, 0.3, yaw=-PI / 2))
    dw = min(1.5, w - 0.6)
    box(b, -dw / 2 - 0.07, dw / 2 + 0.07, 0, 2.12, z - 0.02, z + 0.03, "st_iron", 0.006)
    for s in (-1, 1):
        m = move(s * dw / 4, 0.03, z + 0.03)
        box(b, -dw / 4 + 0.008, dw / 4 - 0.008, 0, 2.02, 0, 0.025, "st_green", 0.006, m=m)
        for q in range(2):
            for k in range(9):
                box(b, -dw / 4 + 0.09, dw / 4 - 0.09, 0.25 + q * 0.95 + k * 0.055, 0.285 + q * 0.95 + k * 0.055, 0.02, 0.040, "st_green", 0.003, m=m, detail=True)
        for y in (0.25, 1.75):
            box(b, s * (dw / 4 - 0.03) - 0.03, s * (dw / 4 - 0.03) + 0.03, y, y + 0.10, 0.02, 0.045, "st_iron", 0.004, m=m, detail=True)
    pipe(b, [(0.05, 0.9, z + 0.06), (0.05, 1.25, z + 0.06)], 0.012, "st_iron", 5)
    board(b, "plate_danger", 0.36, move(-dw / 4, 1.42, z + 0.055), r, thick=0.006, look="galv", border=0)
    decal(b, "poster_notice", 0.5, move(x + 0.002, 1.35, 0.2, yaw=PI / 2), z=0.006)
    K.streak(b, 0.3, h - 0.14, 0.8, 1.5, r, m=move(0, 0, z), z=0.008) if False else None
    pipe(b, [(-x - 0.05, h - 0.1, z * 0.6), (-x - 0.05, 0.1, z * 0.6), (-x - 0.16, 0.05, z * 0.6)], 0.04, "galv", 7)
    lathe(b, [(0.09, 0), (0.09, 0.30), (0.15, 0.32), (0.15, 0.36), (0.0001, 0.44)], "galv", 12, m=move(x * 0.4, h, -z * 0.4))


@saf(dust=0.45, dirt=0.7, reach=0.5, ao=0.9)
def kiln(b, seed=0):
    """A potter's updraught kiln, 2.8 x 2.4 x 2.4 m: a mud-and-brick beehive,
    scorched round its fire mouth (+z), wood stacked by it, wasters on top."""
    r = rng("kiln", seed)
    n, rows = 26, 13
    v, f, t = [], [], []
    for j in range(rows + 1):
        q = j / rows
        y = 2.05 * q
        rad = 1.12 * (1 - 0.10 * q) if q < 0.55 else 1.12 * 0.945 * math.sqrt(max(0.0, 1 - ((q - 0.55) / 0.50) ** 2)) + 0.0
        rad = max(rad, 0.36)
        for k in range(n):
            a = TAU * k / n
            w = 1 + 0.045 * noise.noise((math.cos(a) * 1.7, y * 1.6, math.sin(a) * 1.7 + seed))
            v.append((math.cos(a) * rad * w * 1.08, y, math.sin(a) * rad * w))
            heat = math.exp(-((a - PI / 2) / 0.5) ** 2) * (0.35 + 0.5 * q) + (0.6 if q > 0.9 else 0)
            t.append(K._tone((0.12, 0.09, 0.07, min(0.8, heat)) if heat > 0.12 else (0.62, 0.42, 0.28, 0.3 * max(0, noise.noise((a * 2, y * 3, 4))))))
    for j in range(rows):
        for k in range(n):
            c = (k + 1) % n
            f.append((j * n + k, (j + 1) * n + k, (j + 1) * n + c, j * n + c))
    add(b, "pl_mud", v, f, True, color=("tone", t))
    lathe(b, [(0.38, 1.98), (0.40, 2.12), (0.30, 2.14), (0.28, 1.95), (0.0001, 1.9)], "brick_burnt", 16, cap=False)
    # The fire mouth: an arch of bricks round a dark hole.
    m = move(0, 0, 0.98)
    box(b, -0.36, 0.36, 0, 0.60, -0.2, 0.22, "char", 0.0, m=m)
    A.voussoirs(b, "round", 0.62, 0.62, r, ring=0.17, z0=0.0, z1=0.30, looks=("brick_burnt", "brick_mud"), m=m)
    for s in (-1, 1):
        box(b, s * 0.31 if s > 0 else -0.49, 0.49 if s > 0 else -0.31, 0, 0.33, 0.0, 0.30, "brick_burnt", 0.01, m=m, r=r, wear=0.8)
    lathe(b, [(0.5, 0.003), (0.3, 0.03), (0.0001, 0.05)], "ash", 12, m=m @ move(0, 0, 0.42), wobble=0.2, r=r, cap=False)
    for k in range(3):
        a = 0.35 + k * 1.05
        box(b, -0.10, 0.10, -0.08, 0.08, -0.1, 0.04, "char", 0, m=move(math.cos(a - 0.9) * 1.13, 1.05, math.sin(a - 0.9) * 1.03, yaw=PI / 2 - (a - 0.9)))
    for k in range(26):
        y = 0.07 + (k // 7) * 0.13
        pipe(b, [(1.0 + (k % 7) * 0.02, 0, 0), (0, 0, 0)], 0.055, "bark_olive", 6, m=move(0.62 + r.uniform(-0.05, 0.05), y, 0.62 + (k % 7) * 0.115, yaw=r.uniform(-0.1, 0.1))) if False else pipe(b, [(-1.32 + r.uniform(-0.05, 0.05), y, 0.30 + (k % 7) * 0.12), (-0.78 + r.uniform(-0.05, 0.05), y, 0.30 + (k % 7) * 0.12 + r.uniform(-0.03, 0.03))], r.uniform(0.045, 0.065), "bark_olive", 6)
    for k in range(5):
        SK.pot(b, r.choice(("jar", "amphora")), move(0.75 + (k % 3) * 0.26, 0, 0.75 + (k // 3) * 0.28, yaw=r.random() * 6), r, "clay", r.uniform(0.6, 0.9))


@saf(dust=0.3, dirt=0.7, reach=0.4)
def dye_vats(b, nx=2, nz=1, size=1.0, seed=0):
    """Dyers' vats: round plastered pits built up in a block, each a different
    colour, 1 m high, 1 m a vat; a rail with dyed cloth over one side."""
    r = rng("vats", seed)
    h = 0.85
    w, d = nx * size, nz * size * 1.3
    dyes = ("sp_indigo", "sp_saffron", "sp_paprika", "sp_mint", "sp_sumac", "sp_turmeric")
    q = size * 0.40
    n = 14 if not coarse(b) else 8
    for i in range(nx):
        for j in range(nz):
            c = ((i + 0.5) * size - w / 2, (j + 0.5) * size * 1.3 - d / 2)
            m = move(c[0], 0, c[1])
            # The deck round the hole: a square ring triangulated to a circle.
            x, z = size / 2, size * 0.65
            v, f = [], []
            for k in range(n * 2):
                a = TAU * k / (n * 2)
                s = 1 / max(abs(math.cos(a)) / x, abs(math.sin(a)) / z)
                v += [(math.cos(a) * s, h, math.sin(a) * s), (math.cos(a) * q * 1.04, h + 0.05, math.sin(a) * q * 1.12), (math.cos(a) * q * 0.94, h + 0.045, math.sin(a) * q * 1.02), (math.cos(a) * q * 0.88, h - 0.5, math.sin(a) * q * 0.95)]
            for k in range(n * 2):
                e = (k + 1) % (n * 2)
                for p in range(3):
                    f.append((k * 4 + p, k * 4 + p + 1, e * 4 + p + 1, e * 4 + p))
            dye = dyes[(i + j * nx + seed) % len(dyes)]
            tone = K.LOOKS[dye]["color"]
            add(b, "pl_chalk", v, f, True, m=m, color=("tone", [K._tone((*tone, (0.0, 0.5, 0.85, 0.95)[p % 4])) for p in range(len(v))]))
            disc = [(math.cos(TAU * k / n) * q * 0.94, h - 0.12 - 0.0, math.sin(TAU * k / n) * q * 1.01) for k in range(n)]
            add(b, "gl_blue" if False else dye, disc, [tuple(reversed(range(n)))], m=m)
            for k in range(3):
                a = r.random() * TAU
                K.streak(b, 0, 0, 0.2, 0.4, r, strength=0.0) if False else None
    box(b, -w / 2, w / 2, 0, h, -d / 2, d / 2, "pl_chalk", 0.0, r=r) if False else None
    for m, ln in ((move(0, 0, d / 2), w), (move(0, 0, -d / 2, yaw=PI), w), (move(w / 2, 0, 0, yaw=PI / 2), d), (move(-w / 2, 0, 0, yaw=-PI / 2), d)):
        k_n = max(2, round(ln / 0.2))
        v = [(-ln / 2 + ln * i / k_n, y, 0) for i in range(k_n + 1) for y in (0, h * 0.5, h)]
        t = []
        for i in range(k_n + 1):
            drip = max(0.0, noise.noise((i * 0.9 + seed, ln * 3, 5))) * 1.8
            c = K.LOOKS[dyes[(i // 3 + seed) % len(dyes)]]["color"]
            t += [K._tone((*c, 0.08)), K._tone((*c, min(0.7, drip * 0.8))), K._tone((*c, min(0.85, 0.25 + drip)))]
        f = [(i * 3 + p, (i + 1) * 3 + p, (i + 1) * 3 + p + 1, i * 3 + p + 1) for i in range(k_n) for p in (0, 1)]
        add(b, "pl_chalk", v, f, True, m=m, color=("tone", t))
    for s in (-1, 1):
        pipe(b, [(s * w * 0.46, 0, -d / 2 - 0.05), (s * w * 0.46, h + 0.55, -d / 2 - 0.02)], 0.025, "tb_dark", 6)
    pipe(b, [(-w * 0.5, h + 0.55, -d / 2 - 0.02), (w * 0.5, h + 0.55, -d / 2 - 0.02)], 0.022, "tb_dark", 6)
    for k in range(3):
        x = -w * 0.32 + k * w * 0.30
        c = ("cl_blue", "cl_saffron", "cl_red", "cl_teal")[(k + seed) % 4]
        g = [[(x + (i / 5 - 0.5) * w * 0.26 + 0.015 * math.sin(i * 2 + j), h + 0.58 - abs(j - 3) * 0.17 * (1 + 0.15 * (j > 3)), -d / 2 - 0.02 + (j - 3) * 0.02 + 0.02 * math.sin(i * 1.9)) for j in range(7)] for i in range(6)]
        K.cloth(b, g, c, sway=[[0.2 * abs(j - 3) / 3 for j in range(7)] for _ in range(6)])


@saf(dust=0.35, dirt=0.6, reach=0.3)
def bench(b, w=1.7, look="tb_green", seed=0):
    """A slatted street bench with cast-iron ends, facing +z."""
    r = rng("bench", seed)
    for s in (-1, 1):
        x = s * (w / 2 - 0.15)
        pipe(b, [(x, 0, 0.24), (x, 0.42, 0.22), (x, 0.44, -0.16), (x, 0.90, -0.28)], 0.022, "st_iron", 6)
        pipe(b, [(x, 0, -0.28), (x, 0.44, -0.16)], 0.022, "st_iron", 6)
        pipe(b, [(x, 0.42, 0.22), (x, 0.64, 0.20), (x, 0.66, -0.20)], 0.018, "st_iron", 6)
    for k in range(4):
        box(b, -w / 2, w / 2, 0.45, 0.48, -0.15 + k * 0.10, -0.07 + k * 0.10, look, 0.006, r=r, wear=1.0, tone=vary(r, 0.08))
    for k in range(3):
        box(b, -w / 2, w / 2, 0, 0.085, 0, 0.026, look, 0.006, m=move(0, 0.56 + k * 0.115, -0.185 - k * 0.030, pitch=-0.25), r=r, wear=1.0, tone=vary(r, 0.08))


@saf(dust=0.3, dirt=0.6, reach=0.3)
def gas_bottles(b, count=4, seed=0):
    """Cooking-gas cylinders in a row, blue, orange and bare."""
    r = rng("gas", seed)
    for k in range(count):
        m = move((k - (count - 1) / 2) * 0.36, 0, r.uniform(-0.05, 0.05), yaw=r.random() * 6)
        look = r.choice(("st_blue", "st_yellow", "st_grey", "st_blue"))
        lathe(b, [(0.12, 0), (0.13, 0.03), (0.13, 0.05), (0.155, 0.08), (0.158, 0.12), (0.158, 0.42), (0.14, 0.49), (0.08, 0.535), (0.035, 0.55), (0.03, 0.60), (0.0001, 0.61)], look, 16, m=m)
        lathe(b, [(0.10, 0.52), (0.105, 0.66), (0.098, 0.66), (0.095, 0.52)], look, 16, m=m, cap=False, arc=TAU * 0.78)
        box(b, -0.02, 0.02, 0.58, 0.64, -0.035, 0.035, "brass_old", 0.006, m=m, detail=True)
