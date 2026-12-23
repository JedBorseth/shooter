"""Saffron's workplaces: the garage, the bakery, the shops, and the cinema.
See the catalogue in tools/saffron_models.py. The furniture they share with
the other rooms is in saffron_interior.py.
"""

from __future__ import annotations

import math

import saffron_arch as A
import saffron_interior as I
import saffron_kit as K
import saffron_souk as SK
import saffron_street as ST
import saffron_vehicles as V
from mathutils import noise
from saffron_kit import PI, TAU, add, ball, box, cloth, coarse, crease, decal, lathe, move, picture, pipe, rng, saf, sheet, slab, sub, vary


# --- The garage -----------------------------------------------------------------------------
@saf(dust=0.2, dirt=0.45, reach=0.45)
def car_lift(b, car="vp_white", length=3.95, h=0.52, seed=0):
    """A scissor lift with a car on it (`car` is its paint, or None), its
    bonnet up and one front wheel off; the control post, a trolley jack, an
    oil tray and a creeper beside and under it. The car runs along z, its nose
    to +z; 2.5 x 4.0 x 2.1 m with the car. You can see under it, just."""
    r = rng("lift", seed)
    for s in (-1, 1):
        box(b, s * 0.46 - 0.26, s * 0.46 + 0.26, 0.0, 0.05, -0.95, 0.95, "st_yellow", 0.008, r=r, wear=1.0)
        box(b, s * 0.46 - 0.24, s * 0.46 + 0.24, h - 0.09, h, -0.85, 0.85, "st_yellow", 0.010, r=r, wear=1.0)
        for q in (-1, 1):
            for a, c in (((-0.75, 0.06), (0.72, h - 0.10)), ((0.75, 0.06), (-0.72, h - 0.10))):
                x = s * 0.46 + q * 0.19 + (0.02 if a[0] < 0 else -0.02)
                n = K.Vector((0, c[1] - a[1], c[0] - a[0]))
                m = move(x, (a[1] + c[1]) / 2, (a[0] + c[0]) / 2, pitch=-math.atan2(n.y, n.z))
                box(b, -0.012, 0.012, -0.04, 0.04, -n.length / 2, n.length / 2, "st_yellow" if q > 0 else "st_iron", 0.004, m=m, r=r, wear=0.8)
            pipe(b, [(s * 0.46 + q * 0.23, h / 2, -0.015), (s * 0.46 + q * 0.16, h / 2, -0.015)], 0.03, "st_iron", 8)
        pipe(b, [(s * 0.46, 0.10, -0.55), (s * 0.46, h - 0.16, 0.25)], 0.035, "st_iron", 8)
        pipe(b, [(s * 0.46, h * 0.45, -0.1), (s * 0.46, h - 0.14, 0.32)], 0.022, "v_chrome", 8)
        for q in (-0.7, 0.7):
            box(b, s * 0.46 - 0.12, s * 0.46 + 0.12, h, h + 0.06, q - 0.08, q + 0.08, "v_tyre", 0.012)
    # The control post and its hose.
    px, pz = 1.08, -1.55
    box(b, px - 0.14, px + 0.14, 0, 0.95, pz - 0.11, pz + 0.11, "st_blue", 0.012, r=r, wear=0.9)
    box(b, px - 0.10, px + 0.10, 0.66, 0.86, pz + 0.11, pz + 0.118, "st_grey", 0.003)
    for k, look in enumerate(("plastic_green", "plastic_red", "plastic_black")):
        lathe(b, [(0.018, 0), (0.018, 0.018), (0.0001, 0.022)], look, 9, m=move(px - 0.05 + 0.05 * k, 0.78, pz + 0.118, pitch=PI / 2))
    pipe(b, [(px, 0.12, pz + 0.1), (px - 0.05, 0.03, pz + 0.35), (0.75, 0.02, -0.7), (0.50, 0.08, -0.5)], 0.014, "cable_black", 6)
    if car:
        sub(b, V.saloon, move(0, h - 0.16, 0), state="parked", color=car, length=length, bonnet=True, wheels=False, seed=seed)
        for x, z, off in ((1, 1.36, True), (-1, 1.36, False), (1, -1.30, False), (-1, -1.30, False)):
            mm = move(x * 0.70, h - 0.16 + 0.27, z - math.copysign((4.70 - length) / 2, z), yaw=0 if x > 0 else PI)
            if off:
                lathe(b, crease([(0.13, -0.02), (0.13, 0.01), (0.055, 0.02), (0.055, 0.07), (0.0001, 0.08)]), "st_ironrust", 16, m=mm @ move(roll=-PI / 2))
                for i in range(4):
                    a = TAU * i / 4
                    pipe(b, [(0.0, math.cos(a) * 0.05, math.sin(a) * 0.05), (0.075, math.cos(a) * 0.05, math.sin(a) * 0.05)], 0.007, "v_chrome", 5, m=mm, detail=True)
            else:
                V.road_wheel(b, mm, 0.31, 0.185, "v_rim", tyre=True, hub="v_chrome")
        # The wheel that is off leans on the lift.
        V.road_wheel(b, move(1.04, 0.29, 0.98, yaw=0.12, roll=0.24), 0.31, 0.185, "v_rim", tyre=True, hub=None)
    jack(b, move(-0.88, 0, 1.55, yaw=2.6), r)
    lathe(b, [(0.0001, 0.012), (0.22, 0.012), (0.25, 0.07), (0.26, 0.07), (0.235, 0.0)], "st_iron", 16, m=move(0.0, 0, 1.25), cap=False)
    lathe(b, [(0.225, 0.028), (0.0001, 0.029)], "v_dark", 16, m=move(0.0, 0, 1.25), cap=False)
    box(b, -0.24, 0.24, 0.05, 0.08, -0.55, 0.55, "tb_bare", 0.008, m=move(-0.95, 0, -0.85, yaw=0.3), r=r, wear=1.0)
    soft_m = move(-0.95, 0.08, -0.85, yaw=0.3)
    I.soft(b, soft_m @ move(0, 0, -0.42), 0.40, 0.05, 0.22, "leather_dark", r, e=0.03)
    for x in (-0.2, 0.2):
        for z in (-0.48, 0.48):
            ball(b, (x, 0.026, z), 0.026, "v_dark", m=move(-0.95, 0, -0.85, yaw=0.3), rings=4, sides=7)


def jack(b, m, r):
    """A trolley jack, its handle up behind."""
    for s in (-1, 1):
        box(b, s * 0.11 - 0.012, s * 0.11 + 0.012, 0.04, 0.13, -0.28, 0.30, "st_red", 0.006, m=m, r=r, wear=1.0)
        for z in (-0.24, 0.26):
            lathe(b, [(0.042, -0.018), (0.042, 0.018)], "st_iron", 10, m=m @ move(s * 0.135, 0.042, z, roll=PI / 2))
    box(b, -0.05, 0.05, 0.08, 0.13, -0.05, 0.26, "st_red", 0.008, m=m @ move(0, 0.02, 0, pitch=-0.25), r=r, wear=1.0)
    lathe(b, [(0.05, 0), (0.055, 0.02), (0.0001, 0.02)], "st_iron", 10, m=m @ move(0, 0.20, 0.24))
    pipe(b, [(0, 0.12, -0.26), (0, 0.55, -0.60), (0, 0.80, -0.74)], 0.014, "v_chrome", 7, m=m)
    pipe(b, [(-0.12, 0.80, -0.74), (0.12, 0.80, -0.74)], 0.015, "v_trim", 7, m=m)


SPANNER = [(-0.030, 0.0), (-0.034, 0.035), (-0.014, 0.05), (-0.014, 0.028), (0.014, 0.028), (0.014, 0.05), (0.034, 0.035), (0.030, 0.0), (0.012, -0.026), (0.011, -0.20), (0.030, -0.232), (0.026, -0.262), (0.0, -0.275), (-0.026, -0.262), (-0.030, -0.232), (-0.011, -0.20), (-0.012, -0.026)]


def tool(b, kind, m, r, s=1.0):
    """One hand tool hung up from the origin, flat against a board."""
    if kind == "spanner":
        slab(b, [(x * s, y * s) for x, y in SPANNER], 0.006, 0.013, r.choice(("v_chrome", "v_chrome", "st_iron")), m=m)
    elif kind == "hammer":
        box(b, -0.055 * s, 0.05 * s, -0.018 * s, 0.018 * s, 0.006, 0.036, "st_iron", 0.005, m=m)
        slab(b, [(0.05 * s, 0.016 * s), (0.095 * s, 0.0), (0.05 * s, -0.012 * s)], 0.010, 0.032, "st_iron", m=m)
        pipe(b, [(0, -0.01 * s, 0.02), (0, -0.30 * s, 0.02)], 0.012 * s, "tb_pale", 6, m=m, ends=[0.8, 1.2])
    elif kind == "saw":
        slab(b, [(-0.05, 0), (0.05, 0), (0.035, -0.42), (-0.01, -0.42)], 0.006, 0.009, "v_chrome", m=m)
        slab(b, [(-0.065, -0.01), (-0.05, 0.085), (0.0, 0.11), (0.06, 0.09), (0.065, -0.01)], 0.004, 0.026, "tb_walnut", [[(-0.03, 0.025), (0.035, 0.025), (0.03, 0.07), (-0.02, 0.075)]], m=m)
    elif kind == "driver":
        pipe(b, [(0, 0, 0.018), (0, -0.09 * s, 0.018)], 0.013 * s, r.choice(("plastic_red", "gl_saffron", "plastic_blue", "plastic_green")), 7, m=m, ends=[0.8, 1.0])
        pipe(b, [(0, -0.09 * s, 0.018), (0, -0.21 * s, 0.018)], 0.0045 * s, "v_chrome", 5, m=m)
    elif kind == "pliers":
        for q in (-1, 1):
            pipe(b, [(q * 0.028, -0.16, 0.014), (q * 0.030, -0.08, 0.014), (q * 0.006, -0.02, 0.014), (-q * 0.008, 0.03, 0.014)], 0.008, r.choice(("plastic_red", "plastic_blue")), 5, m=m)
        slab(b, [(-0.015, -0.02), (0.015, -0.02), (0.008, 0.045), (-0.008, 0.045)], 0.006, 0.022, "st_iron", m=m)
    elif kind == "belt":
        rx, ry = 0.055 * s, 0.17 * s
        pipe(b, [(math.sin(TAU * k / 14) * rx * (1 + 0.25 * math.cos(TAU * k / 14)), -ry + math.cos(TAU * k / 14) * ry, 0.016) for k in range(15)], 0.007, "v_tyre", 5, m=m, cap=False)
    elif kind == "square":
        for a in ((-0.02, 0.0, 0.02, -0.34), (-0.02, 0.0, 0.18, 0.035)):
            box(b, min(a[0], a[2]), max(a[0], a[2]), min(a[1], a[3]), max(a[1], a[3]), 0.006, 0.010, "v_chrome", m=m)
    elif kind == "brace":
        pipe(b, [(0, 0.05, 0.02), (0, -0.06, 0.02), (0.07, -0.09, 0.02), (0.07, -0.20, 0.02), (0, -0.23, 0.02), (0, -0.33, 0.02)], 0.007, "v_chrome", 6, m=m)
        ball(b, (0, 0.06, 0.02), 0.022, "tb_walnut", m=m, rings=4, sides=8)


@saf(dust=0.15, dirt=0.0, ground=False, reach=0.15)
def tool_wall(b, w=3.0, h=1.1, seed=0):
    """A garage's tool board on a wall (z = 0, its foot at y = 0): spanners in
    order of size, hammers, saws, pliers, belts, each over its painted
    outline; some hooks are empty."""
    r = rng("tools", seed)
    box(b, -w / 2, w / 2, 0, h, 0, 0.016, "tb_pale", 0.004, r=r, wear=0.5)
    for x0, x1, y0, y1 in ((-w / 2 - 0.02, w / 2 + 0.02, h - 0.02, h + 0.03), (-w / 2 - 0.02, w / 2 + 0.02, -0.03, 0.02), (-w / 2 - 0.02, -w / 2 + 0.03, 0.02, h - 0.02), (w / 2 - 0.03, w / 2 + 0.02, 0.02, h - 0.02)):
        box(b, x0, x1, y0, y1, 0, 0.034, "tb_blue", 0.006, r=r, wear=1.0, skip="b")
    if coarse(b):
        for k in range(8):
            box(b, -w / 2 + w * (k + 0.4) / 8, -w / 2 + w * (k + 0.6) / 8, h * 0.25, h * 0.8, 0.016, 0.03, "st_iron", skip="b")
        return

    def hang(kind, x, y, s=1.0):
        m = move(x, y, 0.016)
        here = r.random() > 0.16
        pipe(b, [(0, 0.012 * s, 0), (0, 0.012 * s, 0.03), (0, 0.024 * s, 0.034)], 0.003, "nail_iron", 4, m=m, detail=True)
        if kind == "spanner":
            sheet(b, [(px * s * 1.18, py * s * 1.04) for px, py in SPANNER], 0.0015, "tb_blue", m=m, detail=True)
        elif not here and kind in ("hammer", "saw"):
            sheet(b, [(-0.05 * s, 0.03), (0.06 * s, 0.03), (0.05 * s, -0.30), (-0.04 * s, -0.30)], 0.0015, "tb_blue", m=m, detail=True)
        if here:
            tool(b, kind, m @ move(roll=r.uniform(-0.05, 0.05)), r, s)
    x = -w / 2 + 0.12
    for k in range(9):
        s = 1.15 - k * 0.09
        hang("spanner", x, h - 0.12, s)
        x += 0.085 * s + 0.02
    for kind, gap in (("hammer", 0.17), ("hammer", 0.17), ("saw", 0.17), ("square", 0.24), ("brace", 0.18), ("saw", 0.17)):
        if x > w / 2 - 0.2:
            break
        hang(kind, x + 0.04, h - 0.14, r.uniform(0.85, 1.1))
        x += gap
    x = -w / 2 + 0.12
    for k in range(int((w - 0.24) / 0.085)):
        if x > w / 2 - 0.12:
            break
        kind = "driver" if k < 10 else ("pliers" if k < 15 else "belt")
        hang(kind, x, h * 0.50 if kind != "belt" else h * 0.58, 1.2 - (k % 10) * 0.05 if kind == "driver" else 1.0)
        x += {"driver": 0.062, "pliers": 0.095, "belt": 0.14}[kind]
    # A shelf of tins under them.
    box(b, -w / 2 + 0.06, w / 2 - 0.06, 0.10, 0.12, 0.016, 0.15, "tb_blue", 0.005, r=r, wear=1.0)
    I.stock(b, move(0, 0.12, 0.016), r, w - 0.2, 0.17, 0.12, "grocer", 0.2)


@saf(dust=0.2, dirt=0.4, reach=0.35)
def workbench(b, w=2.8, d=0.7, seed=0):
    """A mechanic's bench (0.9 m high, its back at -z): thick scarred planks,
    drawers, a vice, a cylinder head in pieces, oil cans, rags, a lamp."""
    r = rng("bench", seed)
    h = 0.90
    for k in range(4):
        z0 = -d / 2 + d * k / 4
        box(b, -w / 2, w / 2, h - 0.065, h, z0 + 0.002, z0 + d / 4 - 0.002, "tb_bare", 0.008, r=r, wear=1.0, tone=vary(r, 0.12) - 0.12)
    for x in (-w / 2 + 0.08, w / 2 - 0.08) + ((0.0,) if w > 2.2 else ()):
        for z in (-d / 2 + 0.08, d / 2 - 0.10):
            box(b, x - 0.045, x + 0.045, 0, h - 0.065, z - 0.045, z + 0.045, "tb_grey", 0.008, r=r, wear=1.0)
        box(b, x - 0.03, x + 0.03, 0.16, 0.25, -d / 2 + 0.08, d / 2 - 0.10, "tb_grey", 0.004)
    for k in range(3):
        z0 = -d / 2 + 0.08 + (d - 0.2) * k / 3
        box(b, -w / 2 + 0.05, w / 2 - 0.05, 0.25, 0.275, z0, z0 + (d - 0.2) / 3 - 0.006, "tb_grey", 0.003, r=r, wear=0.8, tone=vary(r, 0.12))
    n = max(2, round(w / 0.8))
    for k in range(n):
        a = -w / 2 + 0.16 + (w - 0.32) * k / n
        c = a + (w - 0.32) / n - 0.05
        box(b, a, c, h - 0.21, h - 0.065, -d / 2 + 0.1, d / 2 - 0.08, "tb_grey", tone=-0.2)
        I.drawer(b, move(0, 0, d / 2 - 0.08), a, c, h - 0.21, h - 0.075, "tb_bare", r, out=0.2 if k == 1 else 0.0, pull="st_iron")
    # The vice.
    m = move(-w / 2 + 0.42, h, d / 2 - 0.12)
    lathe(b, [(0.09, 0), (0.09, 0.02), (0.055, 0.035), (0.05, 0.08)], "st_blue", 12, m=m)
    box(b, -0.06, 0.06, 0.06, 0.15, -0.13, 0.05, "st_blue", 0.012, m=m, r=r, wear=1.0)
    box(b, -0.085, 0.085, 0.13, 0.20, -0.02, 0.025, "st_blue", 0.008, m=m, r=r, wear=1.0)
    box(b, -0.05, 0.05, 0.08, 0.13, 0.05, 0.22, "st_blue", 0.008, m=m, r=r, wear=1.0)
    box(b, -0.085, 0.085, 0.10, 0.20, 0.075, 0.125, "st_blue", 0.008, m=m, r=r, wear=1.0)
    for s, e in ((-1, 0.025), (1, 0.075)):
        box(b, -0.08, 0.08, 0.165, 0.198, e if s < 0 else e - 0.012, e + 0.012 if s < 0 else e, "v_chrome", 0.002, m=m)
    pipe(b, [(0, 0.105, 0.2), (0, 0.105, 0.28)], 0.014, "v_chrome", 7, m=m)
    pipe(b, [(-0.10, 0.075, 0.27), (0.10, 0.135, 0.27)], 0.007, "v_chrome", 6, m=m)
    # A cylinder head and its pistons laid out on newspaper.
    m = move(0.12, h, 0.02, yaw=0.12)
    decal(b, "paper_1", 0.56, m @ move(pitch=-PI / 2), z=0.003, h=0.42)
    box(b, -0.21, 0.21, 0.004, 0.10, -0.11, 0.06, "alu", 0.008, m=m, r=r, wear=0.4, tone=-0.25)
    for k in range(4):
        lathe(b, [(0.036, 0.1015), (0.0001, 0.1012)], "v_dark", 10, m=m @ move(-0.15 + 0.1 * k, 0, -0.03), detail=True, cap=False)
        lathe(b, crease([(0.034, 0), (0.034, 0.02), (0.032, 0.022), (0.034, 0.026), (0.034, 0.06), (0.0001, 0.063)]), "alu", 11, m=m @ move(-0.17 + 0.11 * k + r.uniform(-0.01, 0.01), 0.004, 0.125 + r.uniform(-0.015, 0.02)), tone=-0.2)
    # Cans, a box of tools, rags, a jar of bolts.
    for k in range(3):
        q = 0.05 + 0.012 * (k % 2)
        lathe(b, crease([(q, 0), (q, 0.19), (q * 0.9, 0.2), (0.0001, 0.2)]), ("st_red", "st_yellow", "st_green")[k], 12, m=move(w / 2 - 0.55 + 0.13 * k, h, -d / 2 + 0.12))
        lathe(b, [(q * 1.01, 0.05), (q * 1.01, 0.14)], "plastic_white", 12, m=move(w / 2 - 0.55 + 0.13 * k, h, -d / 2 + 0.12), cap=False, detail=True)
    can = move(-0.42, h, -0.14, yaw=2.0)
    lathe(b, [(0.055, 0), (0.06, 0.03), (0.02, 0.10), (0.012, 0.12), (0.004, 0.24)], "copper", 11, m=can)
    m = move(w / 2 - 0.42, h, 0.10, yaw=-0.25)
    box(b, -0.23, 0.23, 0, 0.14, -0.10, 0.10, "st_red", 0.008, m=m, r=r, wear=1.0, skip="u")
    box(b, -0.215, 0.215, 0.10, 0.11, -0.085, 0.085, "v_dark", m=m, skip="d")
    pipe(b, [(-0.21, 0.14, 0), (-0.21, 0.23, 0), (0.21, 0.23, 0), (0.21, 0.14, 0)], 0.011, "v_chrome", 6, m=m)
    for k in range(5):
        pipe(b, [(-0.17 + 0.07 * k, 0.12, r.uniform(-0.05, 0.05)), (-0.14 + 0.07 * k, 0.17 + 0.015 * (k % 3), r.uniform(-0.05, 0.05)), (0.0 + 0.04 * k, 0.12, 0.03)], 0.008, r.choice(("v_chrome", "st_iron", "plastic_red")), 5, m=m)
    s0 = r.uniform(0, 30)
    g = [[(-0.62 + 0.07 * i, h + 0.008 + max(0, noise.noise((i * 0.7 + s0, j * 0.7, 0))) * 0.06 if j < 4 else h - 0.10 - 0.03 * (i % 2), d / 2 - 0.20 + 0.07 * j if j < 4 else d / 2 + 0.018) for j in range(5)] for i in range(4)]
    cloth(b, g, "cl_red", tones=lambda i, j: (0.1, 0.08, 0.06, 0.5 * abs(noise.noise((i * 1.3, j * 1.1, s0))) + 0.15))
    # Under it.
    for k, x in enumerate((-w / 2 + 0.5, -0.1, w / 2 - 0.55)):
        if k == 1:
            lathe(b, crease([(0.14, 0), (0.14, 0.30), (0.12, 0.32), (0.0001, 0.32)]), "st_blue", 14, m=move(x, 0.275, 0))
        else:
            box(b, -0.2, 0.2, 0, 0.24, -0.16, 0.16, r.choice(("card", "tb_pale", "st_grey")), 0.006, m=move(x, 0.275, 0, yaw=r.uniform(-0.2, 0.2)), r=r, wear=0.6)


@saf(dust=0.2, dirt=0.4, reach=0.35)
def tyre_rack(b, w=2.4, d=0.55, h=2.0, rows=3, seed=0):
    """An angle-iron rack of tyres stood on edge, gaps where some have gone,
    price tags, inner tubes hung at its end."""
    r = rng("tyrerack", seed)
    for x in (-w / 2 + 0.02, w / 2 - 0.02):
        for z in (-d / 2 + 0.02, d / 2 - 0.02):
            box(b, x - 0.02, x + 0.02, 0, h, z - 0.02, z + 0.02, "st_blue", 0.003, r=r, wear=1.0)
        for y in (0.1, h - 0.06):
            box(b, x - 0.014, x + 0.014, y, y + 0.04, -d / 2 + 0.04, d / 2 - 0.04, "st_blue", r=r, wear=0.6)
    pitch = (h - 0.12) / rows
    for k in range(rows):
        y = 0.10 + pitch * k
        for z in (-0.15, 0.15):
            pipe(b, [(-w / 2 + 0.02, y, z), (w / 2 - 0.02, y, z)], 0.018, "st_blue", 6, tone=-0.1)
        x = -w / 2 + 0.16
        rad = min(0.31, pitch / 2 - 0.012)
        lift = math.sqrt(max(0.0, (rad + 0.018) ** 2 - 0.15 ** 2))
        while x < w / 2 - 0.12:
            t = r.choice((0.165, 0.185, 0.20))
            if r.random() > 0.14:
                ST.tyre(b, move(x + t / 2, y + lift, r.uniform(-0.01, 0.01), roll=PI / 2 + r.uniform(-0.03, 0.03), yaw=r.uniform(-0.03, 0.03)) @ move(yaw=r.random() * 6), rad * r.uniform(0.94, 1.0), t)
                if r.random() < 0.3:
                    box(b, -0.035, 0.035, -0.05, 0.05, 0, 0.001, r.choice(("paper", "gl_saffron")), m=move(x + t / 2, y + lift + rad * 0.5, rad * 0.86 + 0.02, pitch=-0.5), detail=True)
            x += t + 0.012
    for k in range(3):
        c = move(w / 2 + 0.03 + 0.025 * k, h - 0.32 - 0.02 * k, 0.05 * k - 0.05, yaw=PI / 2)
        pipe(b, [(math.sin(TAU * i / 14) * 0.20, math.cos(TAU * i / 14) * 0.26, 0) for i in range(15)], 0.026, "v_tyre", 6, m=c, cap=False)


@saf(dust=0.2, dirt=0.4, reach=0.4)
def engine_hoist(b, h=2.0, engine=True, seed=0):
    """A folding engine crane, 1.0 x 1.7 m, an engine swinging from its
    chain over a tray."""
    r = rng("hoist", seed)
    for s in (-1, 1):
        box(b, s * 0.42 - 0.035, s * 0.42 + 0.035, 0.08, 0.15, -0.75, 0.90, "st_red", 0.008, m=move(yaw=s * 0.05), r=r, wear=1.0)
        for z in (-0.7, 0.86):
            lathe(b, [(0.05, -0.02), (0.05, 0.02)], "st_iron", 11, m=move(s * 0.45, 0.05, z, roll=PI / 2))
    box(b, -0.48, 0.48, 0.08, 0.16, -0.79, -0.70, "st_red", 0.008, r=r, wear=1.0)
    box(b, -0.045, 0.045, 0.12, h - 0.42, -0.79, -0.70, "st_red", 0.008, r=r, wear=1.0)
    for s in (-1, 1):
        pipe(b, [(s * 0.40, 0.16, -0.2), (s * 0.05, h - 0.62, -0.72)], 0.018, "st_red", 6)
    tip = K.Vector((0, h, 0.42))
    base = K.Vector((0, h - 0.44, -0.745))
    n = tip - base
    bm = move(*((tip + base) / 2), pitch=-math.atan2(n.y, n.z))
    box(b, -0.04, 0.04, -0.045, 0.045, -n.length / 2, n.length / 2, "st_red", 0.008, m=bm, r=r, wear=1.0)
    pipe(b, [(0, 0.62, -0.68), (0, 1.18, -0.42)], 0.036, "st_iron", 9)
    pipe(b, [(0, 1.1, -0.45), (0, h - 0.30, -0.22)], 0.019, "v_chrome", 8)
    y = h - 0.05
    ey = 0.78 if engine else 1.2
    for k in range(int((y - ey - 0.42) / 0.045)):
        yy = y - k * 0.045
        lk = [(math.sin(TAU * i / 6) * 0.013, yy + math.cos(TAU * i / 6) * 0.026, 0.40) for i in range(7)]
        pipe(b, lk, 0.0045, "st_iron", 4, m=move(0, 0, 0.40, yaw=PI / 2 * (k % 2)) @ move(0, 0, -0.40), cap=False)
    if not engine:
        return
    m = move(0, ey, 0.40, yaw=0.35, roll=0.05)
    for s in (-1, 1):
        pipe(b, [(0, 0.42, 0), (0.0, 0.20, s * 0.22)], 0.006, "st_iron", 4, m=m)
    box(b, -0.14, 0.14, -0.16, 0.12, -0.27, 0.27, "st_iron", 0.02, m=m, r=r, wear=0.6)
    box(b, -0.10, 0.10, 0.12, 0.20, -0.26, 0.26, "st_blue", 0.018, m=m, r=r, wear=1.0)
    box(b, -0.12, 0.12, -0.26, -0.16, -0.22, 0.20, "v_dark", 0.03, m=m)
    for k in range(4):
        z = -0.19 + 0.126 * k
        pipe(b, [(-0.14, 0.08, z), (-0.22, 0.06, z), (-0.24, -0.02, z), (-0.23, -0.10, -0.02 + (z * 0.3))], 0.02, "st_ironrust", 6, m=m)
        box(b, 0.02, 0.05, 0.2, 0.235, z - 0.012, z + 0.012, "ceramic", 0.003, m=m, detail=True)
    for q, y0, x0 in ((0.09, -0.06, 0.0), (0.05, 0.10, 0.08), (0.045, 0.06, -0.09)):
        lathe(b, crease([(q, 0), (q, 0.012), (q * 0.88, 0.02), (q, 0.028), (q, 0.04), (0.0001, 0.042)]), "st_iron", 14, m=m @ move(x0, y0, 0.27, pitch=PI / 2))
    lathe(b, [(0.045, -0.06), (0.05, 0.06), (0.0001, 0.065)], "st_blue", 10, m=m @ move(0.19, -0.05, 0.08))
    lathe(b, [(0.0001, 0.012), (0.26, 0.012), (0.29, 0.06), (0.30, 0.06), (0.275, 0.0)], "galv", 16, m=move(0, 0, 0.42), cap=False)
    lathe(b, [(0.27, 0.024), (0.0001, 0.025)], "v_dark", 16, m=move(0, 0, 0.42), cap=False)


# --- The bakery -----------------------------------------------------------------------------
@saf(dust=0.25, dirt=0.35, reach=0.45)
def bread_oven(b, w=2.6, d=1.6, h=2.3, look="pl_chalk", lit=True, seed=0):
    """The bakery's wood oven (front, +z): a plastered block with a brick arch
    round its mouth, embers and loaves inside, soot up its face, a tiled
    shelf, a wood store under it, an iron door swung open, a hood and a flue
    stub to `h`. Peels lean at its side."""
    r = rng("oven", seed)
    z1 = d / 2 - 0.10
    x = w / 2
    top = h - 0.42
    mw, mh, my = 1.0, 0.56, 0.98
    sw, sh = 1.15, 0.56
    mouth = [(px, py + my) for px, py in A.opening("round", mw, mh, 14)]
    store = [(px, py + 0.10) for px, py in A.opening("round", sw, sh, 12)]

    def soot(px, py):
        up = py - my - 0.1
        if up < 0:
            return vary(r, 0.05)
        k = math.exp(-(px / (0.36 + up * 0.18)) ** 2) * math.exp(-max(0, up - 0.35) * 1.1)
        return (0.05, 0.045, 0.04, min(0.92, k * (1.0 + 0.5 * noise.noise((px * 4, py * 4, seed)))))
    sheet(b, [(-x, 0), (x, 0), (x, top), (-x, top)], z1, look, () if coarse(b) else [mouth, store], grid=0.16, r=r, tone=soot)
    if coarse(b):
        sheet(b, mouth, z1 + 0.01, "v_dark")
        sheet(b, store, z1 + 0.01, "v_dark")
    for s in (-1, 1):
        K.sheet(b, [(-d / 2, 0), (z1, 0), (z1, top), (-d / 2, top)], x, look, m=move(yaw=PI / 2) @ K.Matrix.Diagonal((-1, 1, 1, 1)) if s > 0 else move(yaw=-PI / 2), grid=0.4, r=r)
    sheet(b, [(-x, 0), (x, 0), (x, top), (-x, top)], -d / 2, look, back=True)
    if not coarse(b):
        # Inside: a low brick vault, a glowing bed at one side, loaves.
        for hole, deep, lk in ((mouth, 1.15, "brick_burnt"), (store, 0.7, "brick_mud")):
            K.rim(b, hole, z1 - deep, z1, lk, inward=True, tone=-0.35)
            sheet(b, hole, z1 - deep, lk, tone=-0.7)
        fl = my + 0.004
        for k in range(16):
            q = r.uniform(0.03, 0.07)
            ball(b, (-0.36 + r.uniform(-0.08, 0.12), fl + 0.02, z1 - r.uniform(0.35, 1.05)), q, "gl_ember" if lit and k % 3 else "ash", rings=3, sides=6, squash=0.7)
        if lit:
            for k in range(3):
                pipe(b, [(-0.42 + k * 0.08, fl + 0.05, z1 - 1.0), (-0.36 + k * 0.05, fl + 0.09, z1 - 0.5)], 0.035, "tb_char", 6)
        for k in range(6):
            I.loaf(b, move(0.02 + (k % 2) * 0.27, fl, z1 - 0.30 - (k // 2) * 0.29), r, 0.12)
        for k in range(11):
            row = 0 if k < 5 else (1 if k < 9 else 2)
            i = k if row == 0 else (k - 5 if row == 1 else k - 9)
            q = r.uniform(0.045, 0.065)
            pipe(b, [(-0.42 + 0.19 * i + 0.095 * row, 0.17 + row * 0.105, z1 - 0.62), (-0.42 + 0.19 * i + 0.095 * row + r.uniform(-0.02, 0.02), 0.17 + row * 0.105, z1 - r.uniform(-0.02, 0.08))], q, r.choice(("bark_olive", "tb_bare", "bark_olive")), 7, tone=vary(r, 0.12), cap=False)
            end = b.main.pieces[-1][1][-7:]
            add(b, "tb_pale", [(px, py, pz + 0.001) for px, py, pz in end], [tuple(range(7)), tuple(reversed(range(7)))], color=("tone", [K._tone(vary(r, 0.12))] * 7))
    # Brick rings round both mouths.
    for hole_w, hole_h, y0, n, ring, lk in ((mw, mh, my, 15, 0.17, ("brick_burnt", "brick_mud")), (sw, sh, 0.10, 13, 0.12, ("brick_mud", "brick_burnt"))):
        A.voussoirs(b, "round", hole_w, hole_h, r, ring=ring, z0=z1, z1=z1 + 0.035, looks=lk, count=n, m=move(0, y0, 0))
    # The working shelf, tiled.
    box(b, -x - 0.03, x + 0.03, my - 0.085, my - 0.01, z1 - 0.03, z1 + 0.13, "stone_pale", 0.014, r=r, wear=1.0)
    box(b, -x + 0.02, x - 0.02, my - 0.21, my - 0.085, z1, z1 + 0.014, "zellige", skip="b")
    box(b, -x - 0.02, x + 0.02, 0, 0.10, -d / 2, z1 + 0.03, "stone_worn", 0.014, r=r, wear=1.0)
    # The hood and the flue.
    hw = 0.95
    v = [(-hw, top - 0.24, z1 + 0.10), (hw, top - 0.24, z1 + 0.10), (hw * 0.75, top + 0.02, z1), (-hw * 0.75, top + 0.02, z1), (-hw, top - 0.24, z1), (hw, top - 0.24, z1), (-hw, top - 0.17, z1 + 0.10), (hw, top - 0.17, z1 + 0.10)]
    add(b, look, v, [(0, 1, 7, 6), (6, 7, 2, 3), (1, 5, 2, 7), (4, 0, 6, 3), (5, 1, 0, 4)], color=("tone", [K._tone((0.05, 0.045, 0.04, q)) for q in (0.75, 0.75, 0.3, 0.3, 0.9, 0.9, 0.5, 0.5)]))
    box(b, -x - 0.03, x + 0.03, top, top + 0.06, -d / 2, z1 + 0.04, "stone_pale", 0.016, r=r, wear=0.9)
    n = 7
    dome = [[(math.cos(PI * i / 10) * (x - 0.12) * math.cos(PI / 2 * j / n), top + 0.06 + 0.20 * math.sin(PI / 2 * j / n), z1 - 0.1 - (d - 0.24) * 0.5 + math.sin(PI * i / 10) * (d - 0.24) * 0.5 * math.cos(PI / 2 * j / n)) for j in range(n + 1)] for i in range(21)]
    v = [p for c in dome for p in c]
    add(b, look, v, [(i * (n + 1) + j, i * (n + 1) + j + 1, (i + 1) * (n + 1) + j + 1, (i + 1) * (n + 1) + j) for i in range(20) for j in range(n)], True, color=("tone", [K._tone(-0.05)] * len(v)))
    box(b, 0.35, 0.72, top + 0.05, h, -d / 2 + 0.06, -d / 2 + 0.42, look, 0.02, r=r, wear=0.8, tone=-0.1)
    # The iron door on its hinge.
    m = move(-mw / 2 - 0.12, my + 0.01, z1 + 0.05, yaw=-2.3)
    slab(b, [(px + mw / 2 + 0.06, py) for px, py in A.opening("round", mw + 0.04, mh, 12)], 0, 0.018, "st_ironrust", m=m, back=True)
    for y in (0.12, 0.34):
        box(b, 0.0, mw, y, y + 0.045, 0.018, 0.028, "st_iron", 0.004, m=m)
    pipe(b, [(0.88, 0.24, 0.02), (0.88, 0.24, 0.07), (0.88, 0.36, 0.07), (0.88, 0.36, 0.02)], 0.009, "st_iron", 5, m=m)
    # Peels and a rake against its side, a tray of loaves on the shelf.
    for k in range(3):
        m = move(x - 0.18 - 0.11 * k, 0, z1 + 0.20 + 0.03 * k, pitch=-0.10 - 0.01 * k, roll=0.03 * (k - 1))
        pipe(b, [(0, 0.0, 0), (0, 1.75, 0)], 0.014, "tb_pale", 6, m=m, tone=vary(r, 0.1))
        slab(b, [(-0.05, 1.70), (0.05, 1.70), (0.13, 1.82), (0.13, 2.05), (0.0, 2.13), (-0.13, 2.05), (-0.13, 1.82)], -0.008, 0.008, "tb_pale" if k else "st_iron", m=m, back=True)
    I.loaf(b, move(-0.95, my - 0.01, z1 + 0.02), r, 0.10) if not coarse(b) else None


@saf(dust=0.12, dirt=0.3, reach=0.35)
def bread_rack(b, w=0.75, d=0.6, h=1.75, trays=6, seed=0):
    """A baker's trolley: wire-sided steel uprights on castors, trays of
    loaves and long bread, some empty, one pulled half out."""
    r = rng("rack", seed)
    for s in (-1, 1):
        for q in (-1, 1):
            pipe(b, [(s * w / 2, 0.09, q * (d / 2 - 0.03)), (s * w / 2, h, q * (d / 2 - 0.03))], 0.013, "alu", 6)
            lathe(b, [(0.042, -0.014), (0.042, 0.014)], "v_dark", 10, m=move(s * w / 2, 0.042, q * (d / 2 - 0.03), roll=PI / 2, yaw=r.uniform(-1, 1)))
        for y in (0.12, h - 0.02):
            pipe(b, [(s * w / 2, y, -d / 2 + 0.03), (s * w / 2, y, d / 2 - 0.03)], 0.011, "alu", 5)
    for q in (-1, 1):
        pipe(b, [(-w / 2, h - 0.02, q * (d / 2 - 0.03)), (w / 2, h - 0.02, q * (d / 2 - 0.03))], 0.011, "alu", 5)
    for k in range(trays):
        y = 0.20 + (h - 0.36) * k / max(1, trays - 1)
        for s in (-1, 1):
            box(b, s * (w / 2 - 0.013) - 0.012, s * (w / 2 - 0.013) + 0.012, y - 0.018, y - 0.012, -d / 2 + 0.03, d / 2 - 0.03, "alu")
        m = move(0, y - 0.012, 0.22 if k == trays // 2 else r.uniform(-0.01, 0.02))
        tw, td = w - 0.05, d - 0.04
        box(b, -tw / 2, tw / 2, 0, 0.008, -td / 2, td / 2, "st_iron", m=m)
        for x0, x1, z0, z1 in ((-tw / 2, tw / 2, td / 2 - 0.006, td / 2), (-tw / 2, tw / 2, -td / 2, -td / 2 + 0.006), (-tw / 2, -tw / 2 + 0.006, -td / 2, td / 2), (tw / 2 - 0.006, tw / 2, -td / 2, td / 2)):
            box(b, x0, x1, 0, 0.022, z0, z1, "st_iron", m=m)
        if r.random() < 0.16 or coarse(b):
            if coarse(b):
                box(b, -tw / 2 + 0.04, tw / 2 - 0.04, 0.008, 0.055, -td / 2 + 0.04, td / 2 - 0.04, "bread", m=m, skip="d")
            continue
        if k % 3 == 1:
            for i in range(6):
                if r.random() > 0.12:
                    I.loaf(b, m @ move(-tw / 2 + 0.08 + (tw - 0.16) * i / 5, 0.012, 0, yaw=r.uniform(-0.04, 0.04)), r, long=True)
        else:
            nx = max(2, int(tw / 0.23))
            for i in range(nx):
                for j in range(2):
                    if r.random() > 0.12:
                        I.loaf(b, m @ move(-tw / 2 + tw * (i + 0.5) / nx, 0.008, (j - 0.5) * 0.255, yaw=r.random() * 6), r, 0.105)


@saf(dust=0.12, dirt=0.35, reach=0.35)
def dough_table(b, w=2.0, d=0.85, seed=0):
    """A baker's table (0.86 m high) white with flour: balls of dough in
    rows, a rolling pin, a scraper, a bowl, a sack, a scale, a wooden trough
    on its lower shelf."""
    r = rng("dough", seed)
    h = 0.86
    n = 4
    for k in range(n):
        z0 = -d / 2 + d * k / n
        box(b, -w / 2, w / 2, h - 0.05, h, z0 + 0.001, z0 + d / n - 0.001, "tb_pale", 0.008, r=r, wear=0.8, tone=vary(r, 0.08))
    for s in (-1, 1):
        for q in (-1, 1):
            box(b, s * (w / 2 - 0.10) - 0.04, s * (w / 2 - 0.10) + 0.04, 0, h - 0.05, q * (d / 2 - 0.09) - 0.04, q * (d / 2 - 0.09) + 0.04, "tb_pale", 0.008, r=r, wear=0.8)
        box(b, -w / 2 + 0.1, w / 2 - 0.1, h - 0.15, h - 0.05, s * (d / 2 - 0.09) - 0.014, s * (d / 2 - 0.09) + 0.014, "tb_pale", 0.004)
    box(b, -w / 2 + 0.08, w / 2 - 0.08, 0.22, 0.25, -d / 2 + 0.07, d / 2 - 0.07, "tb_pale", 0.005, tone=-0.15)
    flat = move(0, h, 0) @ move(pitch=-PI / 2)
    if not coarse(b):
        for k in range(3):
            sheet(b, K.ragged(r.uniform(-0.5, 0.5) * w * 0.7, r.uniform(-0.12, 0.12), r.uniform(0.5, 0.8), r.uniform(0.35, 0.5), r, 18, 0.4), 0.0015 + k * 0.0004, "sp_salt", m=flat, detail=True)
        for i in range(5):
            for j in range(3):
                if r.random() > 0.12:
                    lathe(b, [(0.052, 0), (0.062, 0.018), (0.05, 0.045), (0.02, 0.058), (0.0001, 0.06)], "sp_salt", 10, tone=(0.80, 0.68, 0.48, 0.5), m=move(-w / 2 + 0.22 + 0.15 * i, h, -0.22 + 0.15 * j) @ move(r.uniform(-0.012, 0.012), 0, r.uniform(-0.012, 0.012)), wobble=0.05, r=r)
    m = move(w * 0.14, h + 0.032, 0.16, yaw=0.5)
    pipe(b, [(-0.27, 0, 0), (-0.19, 0, 0), (-0.185, 0, 0), (0.185, 0, 0), (0.19, 0, 0), (0.27, 0, 0)], 0.03, "tb_bare", 9, m=m, ends=[0.42, 0.5, 1, 1, 0.5, 0.42])
    lathe(b, [(0.10, 0), (0.19, 0.10), (0.205, 0.15), (0.195, 0.15), (0.17, 0.09), (0.0001, 0.05)], "gl_white", 18, m=move(w / 2 - 0.30, h, -0.16))
    lathe(b, [(0.18, 0.12), (0.10, 0.17), (0.0001, 0.18)], "sp_salt", 14, tone=(0.80, 0.68, 0.48, 0.5), m=move(w / 2 - 0.30, h, -0.16), cap=False, wobble=0.05, r=r)
    sub(b, SK.scales, move(w / 2 - 0.34, h, 0.24, yaw=-0.3), seed=seed)
    # The trough, and a sack of flour at the end.
    tm = move(-w * 0.12, 0.25, 0)
    v = [(-0.55, 0.0, -0.18), (0.55, 0, -0.18), (0.55, 0, 0.18), (-0.55, 0, 0.18), (-0.62, 0.26, -0.26), (0.62, 0.26, -0.26), (0.62, 0.26, 0.26), (-0.62, 0.26, 0.26)]
    add(b, "tb_bare", v, [(3, 2, 6, 7), (1, 0, 4, 5), (2, 1, 5, 6), (0, 3, 7, 4)], m=tm)
    add(b, "tb_bare", [(px * 0.96, py + 0.02, pz * 0.92) for px, py, pz in v], [(7, 6, 2, 3), (5, 4, 0, 1), (6, 5, 1, 2), (4, 7, 3, 0), (0, 3, 2, 1)][:4], m=tm, color=("tone", [K._tone((0.9, 0.86, 0.78, 0.5))] * 8))
    box(b, -0.54, 0.54, 0.10, 0.16, -0.19, 0.19, "sp_salt", 0.03, m=tm, r=r, warp=0.02, tone=(0.80, 0.68, 0.48, 0.5))
    SK.sack_shape(b, move(w / 2 - 0.02 + 0.28, 0, 0.05), r, 0.22, 0.50, "sack_pale", "sp_salt", 0.10)


# --- Shops ---------------------------------------------------------------------------------------
@saf(dust=0.15, dirt=0.3, reach=0.35)
def shelving(b, w=3.4, d=1.8, h=2.3, goods="spice", wood="tb_dark", double=True, feet=True, bays=None, seed=0):
    """A shop's shelves, stocked. `double`: two faces back to back on a
    boarded wall, for the middle of a room; or one face, its back at -z.
    `goods`: spice, tea, grocer, cloth, bread, pots, files. If `d` leaves
    room, sacks or baskets stand at their feet (`feet`)."""
    r = rng("shelving", goods, seed)
    depth = min(d / 2 if double else d, 0.62 if goods == "cloth" else 0.5)
    n = bays or max(1, round(w / 1.05))
    rows = 4 if goods in ("cloth", "pots") else 5
    for side in ((0, PI) if double else (0,)):
        m = move(0, 0, 0 if double else -d / 2, yaw=side)
        # The back: upright boards.
        k = 1 if coarse(b) else max(3, round(w / 0.24))
        for i in range(k):
            a = -w / 2 + w * i / k
            box(b, a + 0.001, a + w / k - 0.001, 0.05, h - 0.05, 0.0, 0.022, "tb_pale" if wood == "tb_bare" else wood, 0.003, m=m, tone=vary(r, 0.08), skip="b")
        for i in range(n + 1):
            x = -w / 2 + 0.02 + (w - 0.04) * i / n
            box(b, x - 0.02, x + 0.02, 0, h - 0.04, 0.0, depth, wood, 0.006, m=m, r=r, wear=0.8, tone=vary(r, 0.06))
        box(b, -w / 2 - 0.02, w / 2 + 0.02, h - 0.05, h, 0, depth + 0.02, wood, 0.010, m=m, r=r, wear=0.8)
        box(b, -w / 2, w / 2, h - 0.15, h - 0.05, depth - 0.02, depth + 0.004, wood, 0.006, m=m, r=r, wear=0.6)
        box(b, -w / 2 + 0.02, w / 2 - 0.02, 0, 0.10, 0.02, depth - 0.03, wood, m=m, tone=-0.2)
        ys = [0.10 + (h - 0.24) * (q / rows) ** 0.94 for q in range(rows + 1)]
        for q in range(rows):
            y = ys[q]
            box(b, -w / 2 + 0.02, w / 2 - 0.02, y - 0.022, y, 0.0, depth - 0.004, wood, 0.004, m=m, r=r, wear=0.9, tone=vary(r, 0.06))
            for i in range(n):
                bw = (w - 0.04) / n - 0.05
                c = -w / 2 + 0.02 + (w - 0.04) * (i + 0.5) / n
                kind = goods
                if goods == "spice" and (q == 0 or r.random() < 0.25):
                    kind = "grocer"
                I.stock(b, m @ move(c, y, max(0.02, depth - 0.42 if goods != "cloth" else 0.02)), r, bw, ys[q + 1] - y - 0.03 if q < rows - 1 else h - 0.16 - y, min(0.40, depth - 0.03) if goods != "cloth" else depth - 0.04, kind)
        room = (d / 2 if double else d) - depth
        if feet and room > 0.35:
            if goods in ("spice", "grocer", "tea"):
                q = 0.19
                cnt = int(w / (q * 2.25))
                for i in range(cnt):
                    if r.random() < 0.12:
                        continue
                    SK.sack_shape(b, m @ move(-w / 2 + w * (i + 0.5) / cnt, 0, depth + room / 2 + r.uniform(-0.03, 0.03)), r, q, r.uniform(0.34, 0.48), r.choice(("sack", "sack_pale")), SK.SPICES[(i * 3 + seed) % 8], 0.13)
            elif goods == "bread":
                for i in range(int(w / 0.6)):
                    SK.crate_shape(b, m @ move(-w / 2 + 0.32 + 0.6 * i, 0, depth + room / 2), r)
                    for j in range(3):
                        I.loaf(b, m @ move(-w / 2 + 0.2 + 0.6 * i + 0.12 * j, 0.10, depth + room / 2, pitch=0.8, yaw=0.3 * j), r, 0.11)


@saf(dust=0.12, dirt=0.35, reach=0.35)
def shop_counter(b, w=2.2, d=0.7, kind="spice", wood="tb_green", seed=0):
    """A shopkeeper's counter (0.98 m high, front to +z): a glazed or tiled
    front, scales, a till, wrapping paper, and what the shop sells in it.
    `kind`: spice, bread, grocer, cloth."""
    r = rng("counter", kind, seed)
    h = 0.98
    z1 = d / 2 - 0.02
    glazed = kind in ("bread", "grocer")
    top = "stone_pale" if kind != "cloth" else "tb_bare"
    if glazed:
        # A show case over a panelled foot.
        I.case(b, None, w - 0.04, d - 0.04, 0, 0.42, wood, r, "flr", n=max(2, round(w / 0.7)))
        box(b, -w / 2 + 0.02, w / 2 - 0.02, 0.42, h - 0.04, -d / 2 + 0.02, -d / 2 + 0.05, wood)
        for x in (-w / 2 + 0.04, w / 2 - 0.04) + ((0.0,) if w > 1.6 else ()):
            box(b, x - 0.02, x + 0.02, 0.42, h - 0.04, z1 - 0.04, z1, wood, 0.006, r=r, wear=0.9)
        for s in (-1, 1):
            box(b, s * (w / 2 - 0.04) - 0.02, s * (w / 2 - 0.04) + 0.02, 0.42, h - 0.04, -d / 2 + 0.02, -d / 2 + 0.07, wood, 0.006)
            add(b, "glass_shop", [(s * (w / 2 - 0.03), 0.42, z1 - 0.03), (s * (w / 2 - 0.03), 0.42, -d / 2 + 0.05), (s * (w / 2 - 0.03), h - 0.04, -d / 2 + 0.05), (s * (w / 2 - 0.03), h - 0.04, z1 - 0.03)], [(0, 1, 2, 3) if s > 0 else (3, 2, 1, 0)])
        sheet(b, [(-w / 2 + 0.04, 0.42), (w / 2 - 0.04, 0.42), (w / 2 - 0.04, h - 0.04), (-w / 2 + 0.04, h - 0.04)], z1 - 0.01, "glass_shop")
        box(b, -w / 2 + 0.05, w / 2 - 0.05, 0.68, 0.69, -d / 2 + 0.05, z1 - 0.12, "tb_white", 0.002)
        for y, dz in ((0.42, 0.0), (0.69, -0.06)):
            I.stock(b, move(0, y + 0.004, z1 - 0.38 + dz), r, w - 0.16, 0.22, 0.30, "bread" if kind == "bread" else "grocer", 0.08)
    else:
        box(b, -w / 2 + 0.02, w / 2 - 0.02, 0, h - 0.04, -d / 2 + 0.02, z1, wood, tone=-0.1)
        for mm, ln in ((move(0, 0, z1), w - 0.04), (move(-w / 2 + 0.02, 0, 0, yaw=-PI / 2), d - 0.04), (move(w / 2 - 0.02, 0, 0, yaw=PI / 2), d - 0.04)):
            I.panelled(b, mm, ln, 0, h - 0.04, wood, r, n=max(1, round(ln / 0.7)), inlay="zellige" if kind == "spice" else None, wear=0.9)
    box(b, -w / 2, w / 2, h - 0.04, h, -d / 2, d / 2 + 0.02, top, 0.012, r=r, wear=1.0)
    till(b, move(w / 2 - 0.34, h, -0.06, yaw=PI - 0.15), r)
    if kind != "cloth":
        sub(b, SK.scales, move(-w / 2 + 0.42, h, 0.02, yaw=0.2), seed=seed)
        m = move(-0.05, h, -d / 2 + 0.16)
        pipe(b, [(-0.20, 0.09, 0), (0.20, 0.09, 0)], 0.05, "card", 12, m=m)
        for s in (-1, 1):
            box(b, s * 0.215 - 0.008, s * 0.215 + 0.008, 0, 0.12, -0.05, 0.05, "st_iron", m=m)
        sheet(b, [(-0.19, 0.0), (0.19, 0.0), (0.19, 0.17), (-0.19, 0.16)], 0.004, "card", m=m @ move(0, 0, 0.23) @ move(pitch=-PI / 2))
    if kind == "spice":
        for k in range(4):
            q = 0.075
            m = move(-0.32 + 0.19 * k, h, 0.18)
            lathe(b, [(q * 0.7, 0), (q, 0.05), (q * 1.04, 0.055)], r.choice(("brass_old", "clay", "gl_teal")), 12, m=m, cap=False)
            lathe(b, [(q * 0.96, 0.045), (q * 0.4, 0.10), (0.0001, 0.12)], SK.SPICES[(k * 3 + seed) % 8], 12, m=m, cap=False)
    elif kind == "cloth":
        for k in range(3):
            I.stock(b, move(-0.55 + 0.42 * k, h, -0.14), r, 0.44, 0.34, 0.34, "cloth", 0.0)
        s0 = 3.0
        g = [[(-0.55 + 0.11 * i, h + 0.006 + max(0, noise.noise((i * 0.6, j * 0.6, s0))) * 0.03 if j < 4 else h - 0.12 * (j - 3) - 0.02 * (i % 2), 0.12 + 0.08 * j if j < 3 else d / 2 + 0.024 + 0.012 * math.sin(i * 1.9) * (j - 3)) for j in range(8)] for i in range(7)]
        cloth(b, g, "cl_saffron")
    elif kind == "bread":
        lathe(b, [(0.15, 0), (0.20, 0.10), (0.21, 0.105), (0.17, 0.02), (0.0001, 0.02)], "wicker", 14, m=move(0.25, h, 0.12))
        for k in range(5):
            a = TAU * k / 5
            I.loaf(b, move(0.25 + math.cos(a) * 0.09, h + 0.05 + 0.02 * (k % 2), 0.12 + math.sin(a) * 0.09, pitch=0.5, yaw=-a), r, 0.085)


def till(b, m, r):
    """An old brass-trimmed cash register, its keys to +z, its drawer out."""
    box(b, -0.19, 0.19, 0, 0.11, -0.18, 0.18, "tb_walnut", 0.008, m=m, r=r, wear=0.6)
    box(b, -0.165, 0.165, 0.02, 0.09, 0.16, 0.30, "tb_walnut", 0.005, m=m, r=r, wear=0.6)
    box(b, -0.15, 0.15, 0.088, 0.092, 0.18, 0.29, "v_dark", m=m)
    v = [(0.17, 0.11), (0.05, 0.17), (-0.02, 0.27), (-0.07, 0.35), (-0.16, 0.35), (-0.17, 0.11)]
    n = len(v)
    p = [(s * 0.17, y, z) for s in (-1, 1) for z, y in v]
    add(b, "brass_old", p, [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)] + [tuple(range(n)), tuple(reversed(range(n, 2 * n)))], m=m)
    box(b, -0.13, 0.13, 0.35, 0.42, -0.13, -0.09, "glass_shop", m=m)
    if coarse(b):
        return
    for q in range(4):
        for k in range(6):
            t = (q + 0.5) / 4
            lathe(b, [(0.012, 0), (0.012, 0.016), (0.0001, 0.018)], "plastic_white" if k < 5 else "plastic_red", 7, m=m @ move(-0.115 + 0.046 * k, 0.115 + 0.075 * t, 0.165 - 0.125 * t, pitch=0.5), detail=True)
    # The side the customer sees: a pressed brass panel, the price flags up.
    for x0, x1, y0, y1 in ((-0.15, 0.15, 0.13, 0.145), (-0.15, 0.15, 0.305, 0.32), (-0.15, -0.135, 0.145, 0.305), (0.135, 0.15, 0.145, 0.305)):
        box(b, x0, x1, y0, y1, 0, 0.008, "brass_bright", 0.003, m=m @ move(0, 0, -0.165, yaw=PI))
    for q in (0, PI / 4):
        slab(b, [(math.cos(q + PI / 2 * k) * 0.06, 0.225 + math.sin(q + PI / 2 * k) * 0.06) for k in range(4)], 0, 0.006 + q * 0.002, "brass_bright", m=m @ move(0, 0, -0.165, yaw=PI))
    for k, lk in enumerate(("paper", "gl_saffron", "paper")):
        box(b, -0.025, 0.025, 0.355, 0.40, -0.112, -0.108, lk, m=m @ move(-0.06 + 0.06 * k, 0, 0))
    pipe(b, [(0.17, 0.2, 0), (0.21, 0.2, 0), (0.22, 0.28, 0.05)], 0.008, "v_chrome", 5, m=m)
    ball(b, (0.22, 0.29, 0.055), 0.016, "tb_dark", m=m, rings=4, sides=7)


@saf(dust=0.15, dirt=0.3, reach=0.35)
def sewing_table(b, w=1.1, d=0.55, chair=True, seed=0):
    """A treadle sewing machine on its iron stand, cloth under the needle and
    down to the floor, thread, shears, a chair pushed back (to +z)."""
    r = rng("sewing", seed)
    h = 0.76
    box(b, -w / 2, w / 2, h - 0.035, h, -d / 2, d / 2, "tb_walnut", 0.010, r=r, wear=1.0)
    for s in (-1, 1):
        # Cast-iron ends: a curl either way.
        x = s * (w / 2 - 0.14)
        for q in (-1, 1):
            pipe(b, [(x, 0.0, q * 0.24), (x, 0.03, q * 0.21), (x, 0.16, q * 0.08), (x, 0.38, q * 0.03), (x, 0.60, q * 0.14), (x, h - 0.035, q * 0.21)], 0.013, "st_iron", 6)
            pipe(b, [(x, 0.44 + math.sin(TAU * t / 9) * 0.07 * (1 - t * 0.05), q * 0.10 + math.cos(TAU * t / 9) * 0.06 * (1 - t * 0.05)) for t in range(10)], 0.008, "st_iron", 4, detail=True)
        pipe(b, [(x, 0.025, -0.23), (x, 0.025, 0.23)], 0.011, "st_iron", 5)
    pipe(b, [(-w / 2 + 0.14, 0.14, 0), (w / 2 - 0.14, 0.14, 0)], 0.011, "st_iron", 5)
    box(b, -0.16, 0.16, 0.10, 0.115, -0.13, 0.13, "st_iron", 0.003, m=move(pitch=0.12))
    wm = move(w / 2 - 0.19, 0.38, -0.05, roll=PI / 2)
    pipe(b, [(math.cos(TAU * k / 18) * 0.17, 0, math.sin(TAU * k / 18) * 0.17) for k in range(19)], 0.011, "st_iron", 5, m=wm, cap=False)
    for k in range(3):
        a = PI * k / 3
        pipe(b, [(math.cos(a) * 0.17, 0, math.sin(a) * 0.17), (-math.cos(a) * 0.17, 0, -math.sin(a) * 0.17)], 0.006, "st_iron", 4, m=wm)
    # The machine: a black swan neck with gold lines.
    m = move(0.02, h, -0.02)
    box(b, -0.20, 0.20, 0, 0.035, -0.09, 0.09, "tb_walnut", 0.006, m=m)
    box(b, -0.19, 0.19, 0.035, 0.05, -0.08, 0.08, "v_trim", 0.008, m=m)
    neck = [(0.18, 0.05), (0.18, 0.26), (0.14, 0.285), (-0.10, 0.27), (-0.145, 0.25), (-0.15, 0.13), (-0.11, 0.13), (-0.10, 0.20), (0.05, 0.215), (0.09, 0.17), (0.09, 0.05)]
    slab(b, neck, -0.032, 0.032, "v_trim", m=m, back=True)
    for z in (0.0335, -0.0335):
        pipe(b, [(-0.12, 0.225, z), (0.05, 0.24, z), (0.13, 0.22, z), (0.14, 0.08, z)], 0.0025, "brass_bright", 3, m=m, detail=True)
    lathe(b, crease([(0.062, 0), (0.066, 0.008), (0.066, 0.02), (0.05, 0.024), (0.0001, 0.024)]), "v_chrome", 16, m=m @ move(0.18, 0.215, 0, roll=-PI / 2))
    pipe(b, [(-0.13, 0.13, 0), (-0.13, 0.055, 0)], 0.005, "v_chrome", 5, m=m)
    lathe(b, [(0.012, 0), (0.016, 0.004), (0.016, 0.035), (0.012, 0.039)], "plastic_red", 8, m=m @ move(0.04, 0.275, 0))
    s0 = seed * 3.1
    look = ("cl_teal", "cl_saffron", "cl_plum")[seed % 3]
    prof = [(-0.20, 0.004), (-0.10, 0.008), (0.0, 0.05), (0.06, 0.055), (0.12, 0.03), (0.22, 0.012), (0.285, 0.0), (0.30, -0.12), (0.315, -0.30), (0.33, -0.52), (0.37, -0.735), (0.50, -0.752)]
    g = [[(-0.44 + 0.085 * i + 0.02 * math.sin(j + i), h + y + (max(0, noise.noise((i * 0.7 + s0, j * 0.6, 0))) * 0.05 if y > -0.05 else 0), z + (0.022 * math.sin(i * 2.0 + j * 0.3) if y < -0.05 else 0)) for j, (z, y) in enumerate(prof)] for i in range(6)]
    cloth(b, g, look)
    for k in range(4):
        lathe(b, crease([(0.02, 0), (0.02, 0.005), (0.015, 0.006), (0.015, 0.05), (0.02, 0.051), (0.02, 0.056)]), ("plastic_red", "plastic_blue", "plastic_white", "gl_saffron")[k], 9, m=move(0.34 + 0.05 * (k % 3), h, -0.14 + 0.06 * (k // 3) + 0.03 * (k % 2)))
    for s in (-1, 1):
        pipe(b, [(0, 0.006, 0), (s * 0.012, 0.006, -0.12)], 0.006, "v_chrome", 4, m=move(0.38, h, 0.10, yaw=0.6), ends=[1.2, 0.3])
        pipe(b, [(s * 0.022 + math.cos(TAU * k / 8) * 0.02, 0.006, 0.05 + math.sin(TAU * k / 8) * 0.03) for k in range(9)], 0.004, "v_trim", 4, m=move(0.38, h, 0.10, yaw=0.6), cap=False)
    if chair:
        I.chair_shape(b, move(r.uniform(-0.1, 0.1), 0, d / 2 + 0.48, yaw=PI + r.uniform(-0.4, 0.4)), r, "wood", "tb_bare")


# --- The cinema -------------------------------------------------------------------------------
def seat_shape(b, m, r, w=0.54, down=False, torn=False, left=True, number=None):
    """One tip-up seat facing +z, with its right-hand standard (and its left
    one)."""
    for x in ((-w / 2, w / 2) if left else (w / 2,)):
        if coarse(b):
            box(b, x - 0.02, x + 0.02, 0, 0.62, -0.18, 0.2, "st_iron", m=m)
        else:
            slab(b, [(-0.20, 0), (0.17, 0), (0.15, 0.03), (0.02, 0.07), (0.0, 0.30), (0.10, 0.44), (0.20, 0.50), (0.21, 0.60), (-0.16, 0.60), (-0.20, 0.44), (-0.10, 0.30), (-0.08, 0.08), (-0.20, 0.03)], -0.016, 0.016, "st_iron", m=m @ move(x, 0, 0, yaw=-PI / 2), back=True)
            box(b, x - 0.032, x + 0.032, 0.60, 0.635, -0.17, 0.23, "tb_walnut", 0.010, m=m, r=r, wear=1.0)
    bw = w - 0.06
    bm = m @ move(0, 0.42, -0.17, pitch=-0.18)
    box(b, -bw / 2, bw / 2, 0.0, 0.52, -0.035, -0.015, "tb_walnut", 0.006, m=bm, r=r, wear=0.7)
    I.soft(b, bm @ move(0, 0.265, -0.02, pitch=PI / 2), bw - 0.02, 0.075, 0.50, "velvet_red", r, e=0.04, crown=0.03, tone=vary(r, 0.12))
    if down:
        sm = m @ move(0, 0.38, 0.05)
        I.soft(b, sm, bw - 0.02, 0.10, 0.42, "velvet_red", r, e=0.045, crown=0.025, dent=0.03, tone=vary(r, 0.12))
        box(b, -bw / 2 + 0.01, bw / 2 - 0.01, 0.355, 0.38, -0.15, 0.25, "tb_walnut", 0.005, m=m)
    else:
        sm = m @ move(0, 0.60, 0.02, pitch=PI / 2 + 0.16)
        I.soft(b, sm @ move(0, 0.0, 0, roll=PI), bw - 0.02, 0.09, 0.40, "velvet_red", r, e=0.045, crown=0.02, tone=vary(r, 0.12))
        box(b, -bw / 2 + 0.01, bw / 2 - 0.01, 0.0, 0.02, -0.19, 0.19, "tb_walnut", 0.005, m=sm)
        sm = sm @ move(0, 0.02, 0)
    if torn and not coarse(b):
        # A slash with the stuffing out: in the seat if it is down, else the back.
        q = sm @ move(r.uniform(-0.08, 0.08), 0.105, r.uniform(-0.08, 0.08), pitch=-PI / 2) if down else bm @ move(r.uniform(-0.1, 0.1), 0.36, 0.09, roll=r.uniform(-0.6, 0.6))
        sheet(b, K.ragged(0, 0, 0.18, 0.07, r, 12, 0.5), 0.012, "sp_salt", m=q, detail=True)
    if number is not None and not coarse(b):
        lathe(b, [(0.016, 0), (0.0001, 0.002)], "brass_bright", 9, m=m @ move(w / 2, 0.57, 0.215, pitch=PI / 2), detail=True, cap=False)


@saf(dust=0.2, dirt=0.4, reach=0.35)
def cinema_seats(b, w=3.0, d=1.6, h=2.2, seed=0):
    """Two short rows of tip-up seats back to back against a hoarding of film
    bills `h` high (cover in the hall): some seats down, some slashed."""
    r = rng("seats", seed)
    n = max(2, int((w - 0.08) / 0.54))
    sw = (w - 0.08) / n
    for x in (-w / 2 + 0.05, 0.0, w / 2 - 0.05):
        box(b, x - 0.045, x + 0.045, 0, h, -0.055, 0.055, "tb_dark", 0.010, r=r, wear=0.9)
    box(b, -w / 2, w / 2, 0.05, h - 0.06, -0.016, 0.016, "tb_red", tone=-0.1)
    for y0, y1 in ((0.0, 0.10), (1.02, 1.09), (h - 0.09, h)):
        box(b, -w / 2, w / 2, y0, y1, -0.045, 0.045, "tb_dark", 0.010, r=r, wear=0.8)
    names = ["poster_film1", "poster_film2", "poster_concert", "poster_travel", "poster_cola", "poster_film2"]
    for s in (0, PI):
        m = move(yaw=s)
        count = 2 * max(1, round((w - 0.2) / 1.5))
        for k in range(count):
            x = -w / 2 + 0.1 + (w - 0.2) * (k + 0.5) / count
            nm = names[(k + (3 if s else 0) + seed) % 6]
            decal(b, nm, 0.60, m @ move(x, 1.56, 0.018, roll=r.uniform(-0.03, 0.03)), z=0.003, detail=False)
        for k in range(n):
            seat_shape(b, m @ move(-w / 2 + 0.04 + sw * (k + 0.5), 0, 0.42), r, sw, down=r.random() < 0.4, torn=r.random() < 0.3, left=k == 0, number=k)


@saf(dust=0.2, dirt=0.4, reach=0.35)
def seat_row(b, count=5, missing=1, seed=0):
    """A row of tip-up cinema seats facing +z, 0.54 m each, `missing` of them
    torn out to the standards."""
    r = rng("row", seed)
    sw = 0.54
    gone = set(r.sample(range(count), min(missing, count - 1))) if missing else set()
    for k in range(count):
        m = move((k - (count - 1) / 2) * sw, 0, 0.0, yaw=0)
        if k in gone:
            box(b, sw / 2 - 0.02, sw / 2 + 0.02, 0, 0.60, -0.12, 0.12, "st_iron", 0.006, m=m, r=r, wear=0.5)
            box(b, -0.22, 0.22, 0, 0.02, -0.17, 0.17, "tb_walnut", 0.004, m=m @ move(0, 0.02, 0.15, yaw=0.5, pitch=0.08))
            if k == 0:
                box(b, -sw / 2 - 0.02, -sw / 2 + 0.02, 0, 0.60, -0.12, 0.12, "st_iron", 0.006, m=m)
        else:
            seat_shape(b, m, r, sw, down=r.random() < 0.35, torn=r.random() < 0.25, left=k == 0, number=k)


@saf(dust=0.15, dirt=0.0, ground=False, reach=0.5)
def cinema_screen(b, w=9.0, h=4.4, torn=2, curtain=1.2, seed=0):
    """The cinema's screen on a wall (origin: the wall, the screen's bottom
    centre): white cloth laced in a black frame, `torn` slashes hanging open,
    red curtains `curtain` wide either side reaching 0.8 m below it, a
    swagged pelmet with a gold fringe over it, `h` + 0.75 high."""
    r = rng("screen", seed)
    hw = w / 2
    sheet(b, [(-hw - curtain, -0.75), (hw + curtain, -0.75), (hw + curtain, h + 0.5), (-hw - curtain, h + 0.5)], 0.01, "tb_char")
    for x0, x1, y0, y1 in ((-hw - 0.14, hw + 0.14, -0.14, 0.0), (-hw - 0.14, hw + 0.14, h, h + 0.14), (-hw - 0.14, -hw, 0, h), (hw, hw + 0.14, 0, h)):
        box(b, x0, x1, y0, y1, 0.02, 0.18, "tb_char", 0.012, r=r, wear=0.4)
    holes = []
    for k in range(0 if coarse(b) else torn):
        x = r.uniform(-hw * 0.75, hw * 0.75)
        y = r.uniform(h * 0.45, h * 0.8)
        ln, lean = r.uniform(0.7, 1.5), r.uniform(-0.35, 0.35)
        if any(abs(x - q[0]) < 1.2 for q in holes):
            continue
        holes.append((x, y, ln, lean))
    cuts = []
    for x, y, ln, lean in holes:
        cuts.append([(x + lean * 0.5 * ln, y), (x - 0.06, y - ln * 0.35), (x - lean * 0.4 * ln, y - ln), (x + 0.16, y - ln * 0.62), (x + 0.20 + lean * 0.2, y - ln * 0.28)])
    sheet(b, [(-hw, 0), (hw, 0), (hw, h), (-hw, h)], 0.10, "sp_salt", cuts, grid=0.0 if coarse(b) else 0.6, tone=lambda px, py: (0.62, 0.52, 0.38, 0.12 + 0.28 * max(0, noise.noise((px * 0.6, py * 0.6, seed))) + 0.25 * max(0, 1 - py / 0.5)))
    for (x, y, ln, lean), cut in zip(holes, cuts):
        # The cut flap folded out and hanging.
        a, c = cut[4], cut[3]
        g = [[(a[0], a[1], 0.105), (a[0] + 0.10, a[1] - 0.03, 0.17), (a[0] + 0.12, a[1] - 0.16, 0.20)], [((a[0] + c[0]) / 2, (a[1] + c[1]) / 2, 0.105), ((a[0] + c[0]) / 2 + 0.14, (a[1] + c[1]) / 2 - 0.05, 0.20), ((a[0] + c[0]) / 2 + 0.12, (a[1] + c[1]) / 2 - 0.26, 0.18)], [(c[0], c[1], 0.105), (c[0] + 0.05, c[1] - 0.04, 0.16), (c[0] + 0.03, c[1] - 0.12, 0.15)]]
        cloth(b, g[::-1], "cl_white")
    if curtain:
        for s in (-1, 1):
            x0, x1 = sorted((s * (hw - 0.12), s * (hw + curtain)))
            I.drape(b, r, x0, x1, -0.78, h + 0.25, "velvet_red", m=move(0, 0, 0.18), depth=0.15, folds=0.20, gather=s * 0.55)
            tb = move(s * (hw + curtain * 0.62), h * 0.36, 0.22)
            pipe(b, [(-s * 0.24, -0.02, 0.10), (0, -0.10, 0.20), (s * 0.30, 0.10, 0.02)], 0.022, "brass_bright", 6, m=tb)
    # The pelmet: swags between knots.
    n = max(3, round((w + 2 * curtain) / 1.35))
    x0 = -hw - curtain
    sw = (w + 2 * curtain) / n
    for k in range(n):
        g = []
        cols = 4 if coarse(b) else 9
        for i in range(cols):
            u = i / (cols - 1)
            drop = 0.32 + 0.36 * 4 * u * (1 - u)
            g.append([(x0 + sw * (k + u), h + 0.72 - drop * t, 0.30 + 0.10 * math.sin(PI * u) * math.sin(PI * min(1, t * 1.1)) + 0.03 * math.sin(t * 15) * (4 * u * (1 - u))) for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0)])
        cloth(b, g, "velvet_red", tones=lambda i, j: (0.10, 0.03, 0.03, 0.35 * (j % 2)))
        lip = [c[-1] for c in g]
        cloth(b, [[p, (p[0], p[1] - 0.09, p[2] + 0.01)] for p in lip], "cl_saffron")
    for k in range(n + 1):
        x = x0 + sw * k
        g = [[(x + dx, h + 0.74, 0.33 + dz), (x + dx * 0.7, h + 0.42, 0.37 + dz), (x + dx * 1.3, h - 0.02 - abs(dx), 0.35 + dz)] for dx, dz in ((-0.11, -0.03), (-0.04, 0.04), (0.04, 0.0), (0.11, 0.04))]
        cloth(b, g, "velvet_red")
    box(b, x0 - 0.05, -x0 + 0.05, h + 0.68, h + 0.78, 0.0, 0.40, "tb_dark", 0.02, r=r, wear=0.4)


@saf(dust=0.2, dirt=0.4, reach=0.45)
def ticket_booth(b, w=3.0, d=2.0, h=2.4, seed=0):
    """The cinema's box office (front, +z), its corners cut: red panels with
    brass flutes, a marble sill, glass with a brass grille and a speaking
    hole, a roof with bulbs along its edge, film bills on its sides, rolls of
    tickets and a stool inside."""
    r = rng("booth", seed)
    c = 0.42
    x, z = w / 2 - 0.06, d / 2 - 0.06
    plan = [(-x, -z), (x, -z), (x, z - c), (x - c, z), (-x + c, z), (-x, z - c)]
    n = len(plan)
    sill, head = 1.0, h - 0.40
    flat = move(pitch=-PI / 2)

    def ring(grow, y0, y1, look, bevel=0.012, wear=0.8):
        poly = []
        for i, (px, pz) in enumerate(plan):
            poly.append((px * (1 + grow / abs(px)), -pz * (1 + grow / abs(pz))))
        A.stone(b, poly, y0, y1, look, bevel, m=flat, r=r, wear=wear)
    ring(0.03, 0.0, 0.14, "stone_worn")
    ring(0.05, sill - 0.05, sill, "stone_pale", 0.014)
    ring(0.04, head + 0.02, head + 0.10, "brass_old", 0.01, 0.2)
    ring(0.02, head + 0.10, h - 0.08, "tb_red")
    ring(0.07, h - 0.08, h, "tb_dark", 0.014)
    for i in range(n):
        (x0, z0), (x1, z1) = plan[i], plan[(i + 1) % n]
        ln = math.hypot(x1 - x0, z1 - z0)
        # Outward: the plan runs anticlockwise seen from above with z down.
        yaw = math.atan2(-(z1 - z0), x1 - x0)
        m = move((x0 + x1) / 2, 0, (z0 + z1) / 2, yaw=yaw) @ move(yaw=PI)
        front = i in (2, 3, 4)
        top = sill - 0.05 if front else head + 0.02
        box(b, -ln / 2, ln / 2, 0.14, top, -0.05, 0.0, "tb_red", m=m, tone=-0.05)
        # Flutes of brass on dark panels.
        I.panelled(b, m, ln, 0.14, sill - 0.05, "tb_red", r, n=max(1, round(ln / 0.7)), wear=0.7)
        if front and not coarse(b):
            for k in range(3):
                for s in (-1, 1):
                    box(b, s * (0.05 + 0.055 * k) - 0.006, s * (0.05 + 0.055 * k) + 0.006, 0.34, 0.76, 0.016, 0.024, "brass_old", m=m, detail=True)
        if front:
            for s in (-1, 1):
                box(b, s * ln / 2 - 0.03, s * ln / 2 + 0.03, sill, head + 0.02, -0.045, 0.01, "tb_red", 0.008, m=m, r=r, wear=0.9)
            gap = 0.24 if i == 3 else 0.0
            add(b, "glass_shop", [(-ln / 2 + 0.03, sill + gap, -0.02), (ln / 2 - 0.03, sill + gap, -0.02), (ln / 2 - 0.03, head + 0.02, -0.02), (-ln / 2 + 0.03, head + 0.02, -0.02)], [(0, 1, 2, 3)], m=m)
            if i == 3:
                bars = max(6, round(ln / 0.16))
                for k in range(1, bars):
                    q = -ln / 2 + ln * k / bars
                    pipe(b, [(q, sill + gap, 0.0), (q, sill + 0.62, 0.0)], 0.007, "brass_bright", 5, m=m)
                for y in (sill + gap, sill + 0.62):
                    pipe(b, [(-ln / 2 + 0.03, y, 0.0), (ln / 2 - 0.03, y, 0.0)], 0.011, "brass_bright", 6, m=m)
                lathe(b, crease([(0.075, 0), (0.08, 0.01), (0.06, 0.014), (0.055, 0.006), (0.0001, 0.006)]), "brass_bright", 14, m=m @ move(0, sill + 0.80, -0.015, pitch=PI / 2))
                box(b, -0.16, 0.16, sill, sill + 0.012, -0.12, 0.07, "brass_old", 0.005, m=m)
                decal(b, "sign_ticket", min(1.15, ln * 0.8), m @ move(0, h - 0.24, 0.02), z=0.006, h=0.20)
        else:
            if ln > 1.0:
                for k, nm in enumerate(("poster_film1", "poster_film2") if i else ("poster_film2", "poster_travel", "poster_concert")):
                    cnt = 2 if i else 3
                    q = ln * ((k + 0.5) / cnt - 0.5)
                    I.frame_on(b, m @ move(q, 1.50, 0.0), nm, min(0.52, ln / cnt - 0.16), r, "brass_old")
            else:
                I.frame_on(b, m @ move(0, 1.48, 0.0), "plate_times", min(0.55, ln - 0.2), r, "brass_old")
        # Bulbs along the roof's edge.
        cnt = max(2, round(ln / 0.24))
        for k in range(cnt):
            ball(b, (-ln / 2 + ln * (k + 0.5) / cnt, head + 0.06, 0.065), 0.026, "gl_marquee" if r.random() > 0.2 else "ceramic", m=m, rings=4, sides=7, detail=True)
    # Inside, seen through the glass.
    box(b, -x + c, x - c, 0.70, 0.74, z - 0.55, z - 0.06, "tb_walnut", 0.005)
    box(b, -x + 0.05, x - 0.05, 0.14, 0.16, -z + 0.05, z - 0.42, "tb_grey")
    for k in range(3):
        lathe(b, crease([(0.055, 0), (0.055, 0.05), (0.015, 0.05), (0.015, 0.03)]), ("cl_pink", "sp_salt", "gl_saffron")[k] if k else "card", 14, m=move(-0.42 + 0.14 * k, 0.74, z - 0.30))
    till(b, move(0.48, 0.74, z - 0.34, yaw=PI + 0.1), r)
    lathe(b, [(0.16, 0.5), (0.17, 0.55), (0.0001, 0.57)], "leather", 14, m=move(0.05, 0.14, z - 0.86))
    for k in range(3):
        a = TAU * k / 3
        pipe(b, [(0.05 + math.cos(a) * 0.17, 0.14, z - 0.86 + math.sin(a) * 0.17), (0.05 + math.cos(a) * 0.08, 0.66, z - 0.86 + math.sin(a) * 0.08)], 0.012, "st_iron", 5)
    lathe(b, [(0.16, h - 0.44), (0.05, h - 0.36), (0.02, h - 0.35)], "st_green", 14, m=move(0, 0, 0.1), cap=False)
    ball(b, (0, h - 0.42, 0.1), 0.035, "gl_bulb", rings=4, sides=7)


@saf(dust=0.2, dirt=0.35, reach=0.35)
def projector(b, h=1.75, lens=1.18, seed=0):
    """A 35 mm film projector on its cast pedestal, its lens to +z at `lens`
    high: two spool boxes, a lamp house with a chimney, the film threaded; a
    stack of tins at its foot. 0.7 x 1.4 m."""
    r = rng("projector", seed)
    lathe(b, [(0.30, 0), (0.30, 0.04), (0.14, 0.10), (0.09, 0.20), (0.075, 0.72), (0.13, 0.80)], "st_grey", 14)
    m = move(0, lens, 0, pitch=0.06)
    box(b, -0.20, 0.20, -0.40, -0.34, -0.50, 0.24, "st_grey", 0.012, m=m, r=r, wear=0.8)
    box(b, -0.15, 0.15, -0.34, 0.24, -0.02, 0.24, "st_grey", 0.025, m=m, r=r, wear=0.8)
    box(b, -0.19, 0.19, -0.34, 0.26, -0.56, -0.10, "st_green", 0.03, m=m, r=r, wear=0.9)
    for k in range(5):
        box(b, 0.19, 0.196, 0.04 + 0.035 * k, 0.055 + 0.035 * k, -0.46, -0.20, "v_dark", m=m, detail=True)
    lathe(b, [(0.07, 0.26), (0.07, 0.42), (0.09, 0.42), (0.09, 0.46), (0.0001, 0.48)], "st_green", 12, m=m @ move(0, 0, -0.34))
    pipe(b, [(0, -0.04, -0.10), (0, -0.04, -0.02)], 0.06, "st_iron", 10, m=m)
    for q0, q1, z0, z1, lk in ((0.052, 0.052, 0.24, 0.34, "v_trim"), (0.062, 0.062, 0.34, 0.40, "brass_old"), (0.050, 0.055, 0.40, 0.46, "v_trim")):
        lathe(b, [(q0, z0), (q1, z1)], lk, 14, m=m @ move(0, -0.02, 0, pitch=PI / 2))
    lathe(b, [(0.046, 0.462), (0.0001, 0.468)], "mirror", 12, m=m @ move(0, -0.02, 0, pitch=PI / 2), cap=False)
    # The spools, on arms above in front and below behind.
    spools = ((0.52, 0.16, 0.24), (-0.52, 0.20, 0.19))
    for y, z, q in spools:
        pipe(b, [(0.0, 0.2 if y > 0 else -0.3, 0.12), (0.0, y, z)], 0.022, "st_grey", 7, m=m)
        sm = m @ move(0.10, y, z, roll=PI / 2)
        for t in (0.0, 0.045):
            n = 5
            outer = [(math.cos(TAU * k / 24) * q, math.sin(TAU * k / 24) * q) for k in range(24)]
            holes = [] if coarse(b) else [[(math.cos(TAU * (k + 0.5) / n) * q * 0.60 + math.cos(TAU * i / 8) * q * 0.19, math.sin(TAU * (k + 0.5) / n) * q * 0.60 + math.sin(TAU * i / 8) * q * 0.19) for i in range(8)] for k in range(n)]
            slab(b, outer, t, t + 0.004, "alu", holes, m=sm @ move(pitch=-PI / 2), back=True)
        lathe(b, [(q * 0.72 if y > 0 else q * 0.42, 0.004), (q * 0.72 if y > 0 else q * 0.42, 0.044)], "insulator", 20, m=sm)
        lathe(b, [(0.03, -0.02), (0.03, 0.065), (0.0001, 0.07)], "v_chrome", 9, m=sm)
    pts = [(0.075, 0.52 - 0.16, 0.16 + 0.10), (0.155, 0.20, 0.21), (0.16, 0.02, 0.22), (0.155, -0.18, 0.20), (0.075, -0.40, 0.24)]
    v = [(x + dx, y, z) for x, y, z in pts for dx in (-0.017, 0.017)]
    f = [(i * 2, i * 2 + 1, i * 2 + 3, i * 2 + 2) for i in range(len(pts) - 1)]
    add(b, "insulator", v, f + [tuple(reversed(q)) for q in f], True, m=m)
    for y in (0.20, -0.18):
        lathe(b, [(0.028, -0.03), (0.028, 0.03)], "v_chrome", 9, m=m @ move(0.155, y, 0.19, roll=PI / 2))
    for k in range(4):
        lathe(b, crease([(0.185, 0), (0.185, 0.038), (0.175, 0.042), (0.0001, 0.042)]), r.choice(("alu", "galv", "st_ironrust")), 18, m=move(0.42 + r.uniform(-0.02, 0.02), k * 0.043, -0.35 + r.uniform(-0.02, 0.02)))
        if k == 3:
            box(b, -0.06, 0.06, 0.042, 0.043, -0.03, 0.03, "paper", m=move(0.42, k * 0.043, -0.35, yaw=0.4), detail=True)


@saf(dust=0.15, dirt=0.35, reach=0.35)
def snack_bar(b, w=3.4, d=0.75, seed=0):
    """The foyer's snack bar (front, +z): a striped counter with a stone top,
    a popcorn cart's glass box, a row of bottles, cups, a till."""
    r = rng("snack", seed)
    h = 1.0
    z1 = d / 2 - 0.04
    n = max(4, round(w / 0.17))
    box(b, -w / 2 + 0.03, w / 2 - 0.03, 0, h - 0.04, -d / 2 + 0.02, z1, "tb_red")
    for k in range(n):
        a = -w / 2 + 0.03 + (w - 0.06) * k / n
        box(b, a + 0.001, a + (w - 0.06) / n - 0.001, 0.12, h - 0.10, z1, z1 + 0.016, "tb_white" if k % 2 else "tb_red", 0.004, r=r, wear=0.9, skip="b")
    box(b, -w / 2 + 0.02, w / 2 - 0.02, 0, 0.12, z1, z1 + 0.026, "tb_dark", 0.006, r=r, wear=1.0)
    box(b, -w / 2 + 0.02, w / 2 - 0.02, h - 0.10, h - 0.04, z1, z1 + 0.026, "brass_old", 0.006)
    box(b, -w / 2, w / 2, h - 0.04, h, -d / 2, d / 2 + 0.02, "stone_pale", 0.014, r=r, wear=0.9)
    # The popcorn machine.
    m = move(-w / 2 + 0.50, h, -0.02)
    box(b, -0.30, 0.30, 0, 0.12, -0.24, 0.24, "st_red", 0.012, m=m, r=r, wear=0.8)
    box(b, -0.30, 0.30, 0.68, 0.78, -0.24, 0.24, "st_red", 0.012, m=m, r=r, wear=0.8)
    for s in (-1, 1):
        for q in (-1, 1):
            box(b, s * 0.285 - 0.012, s * 0.285 + 0.012, 0.12, 0.68, q * 0.225 - 0.012, q * 0.225 + 0.012, "brass_old", 0.003, m=m)
    for yaw, half, out in ((0, 0.28, 0.225), (PI / 2, 0.22, 0.285), (-PI / 2, 0.22, 0.285)):
        add(b, "glass_shop", [(-half, 0.12, out), (half, 0.12, out), (half, 0.68, out), (-half, 0.68, out)], [(0, 1, 2, 3)], m=m @ move(yaw=yaw))
    lathe(b, [(0.12, 0.38), (0.13, 0.52), (0.12, 0.53)], "alu", 14, m=m @ move(0.05, 0, 0))
    pipe(b, [(0.05, 0.53, 0), (0.05, 0.68, 0)], 0.012, "alu", 6, m=m)
    if not coarse(b):
        SK.heap(b, m, r, 0.54, 0.42, 0.20, "sp_salt", 0.024, rise=0.10, gaps=0.02)
        for k in range(9):
            q = r.choice(("gl_green", "insulator", "gl_saffron", "gl_green"))
            lathe(b, [(0.03, 0), (0.032, 0.01), (0.032, 0.13), (0.013, 0.19), (0.012, 0.235), (0.015, 0.236), (0.015, 0.247), (0.0001, 0.248)], q, 9, m=move(-0.35 + 0.085 * k, h, -0.14 + 0.07 * (k % 2)))
        for k in range(3):
            for j in range(4 - k):
                lathe(b, [(0.026, 0), (0.038, 0.10), (0.036, 0.10)], "plastic_white" if (j + k) % 2 else "plastic_red", 9, m=move(0.52 + 0.09 * k, h + j * 0.022, 0.10), cap=False)
    till(b, move(w / 2 - 0.36, h, -0.02, yaw=PI), r)
    decal(b, "poster_cola", 0.46, move(0.35, 0.50, z1 + 0.017), z=0.004)
