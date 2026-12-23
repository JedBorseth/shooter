"""The two yards beside The Anchor, and nothing alike.

West, the net yard: bedrock coming up through the gravel along the chandler's
wall, a few worn steps cut to it, nets hung across from wall to wall, a boat
laid keel up, an anchor nobody has moved since it was landed. East, the pub's
yard: cracked concrete, the cellar flaps, kegs, a wall a lorry or a shell
brought half down, bottled gas behind bars, somebody's washing.

street.py has the creel stack, the whitewashed outhouse, the bins and barrels.
"""

from __future__ import annotations

import math
import random

from .kit import Face, rubble
from .net_loft import IRON, ball, baulk, beam, cloth, hull, net
from .plan import COLLIDERS, DAMP, OIL, PI, STREET, blocker, clip, cyl, deco, place, stain, streak, tube
from .terrain import Rock, _noise, bays

LOFT, SHOP, PUB, SHED = -15.0, -10.0, 10.0, 15.0  # the walls either side: net loft and chandler's, pub and boat shed


# --- The net yard ----------------------------------------------------------------------
def _beds(x, z, cx, cz, beds, seed):
    """Beds of rock lying back into a corner at (cx, cz): (reach, top) each."""
    d = math.hypot(x - cx, (z - cz) * 0.9)
    a = math.atan2(z - cz, x - cx)
    h = -0.05
    for i, (reach, top) in enumerate(beds):
        r = reach * (0.86 + 0.34 * _noise(2.4 * math.cos(a) + seed, 2.4 * math.sin(a) + i, seed + i))
        if d < r:
            h = max(h, top * min(1.0, (r - d) / 0.2))
    return h


def _long(x, z):
    """The low back of rock along the chandler's wall, north of its door."""
    u = (z - 12.7) / 2.2
    if not 0.0 < u < 1.0:
        return -0.05
    r = 1.25 * math.sin(PI * u) ** 0.6 * (0.7 + 0.5 * _noise(z * 1.4, 2.0, 61.0))
    d = SHOP - x
    low = 0.27 * min(1.0, (r - d) / 0.2) if d < r else -0.05
    return max(low, 0.56 * min(1.0, (r * 0.6 - d) / 0.2)) if d < r * 0.6 else low


def _corner(x, z):
    return _beds(x, z, SHOP + 0.1, 19.1, ((2.35, 0.32), (1.7, 0.64), (1.1, 0.96)), 7.0)


def _kind(_x, _z, _h):
    return "gravel_yard"


def _edge(x, z, h):
    """Rock where it stands clear of the gravel, along a broken line."""
    return h - 0.02 - 0.08 * _noise(x * 2.3, z * 2.3, 62.0)


BANKS = [Rock((-12.4, -9.9, 16.95, 19.2), 0.25, _corner, _kind, _edge), Rock((-11.5, -9.9, 12.65, 14.95), 0.25, _long, _kind, _edge)]


def bank():
    for rock in BANKS:
        rock.collide()
        rock.mesh(0.1)
    # Three steps cut and laid up the rock by the end house, hollowed by boots.
    for x0, x1, top, z0 in ((-12.35, -11.85, 0.27, 17.95), (-11.95, -11.45, 0.56, 18.05), (-11.55, -11.0, 0.86, 18.12)):
        z1 = 18.97
        clip(x0, x1, STREET, top, z0, z1, "concrete", sight=False)
        n = 5
        for i in range(n):  # worn: lowest where the foot falls
            a, b = z0 + (z1 - z0) * i / n, z0 + (z1 - z0) * (i + 1) / n
            dip = [0.035 * math.sin(PI * (v - z0) / (z1 - z0)) for v in (a, b)]
            hull([(x, y, z) for x in (x0, x1) for z, d in ((a, dip[0]), (b, dip[1])) for y in (STREET - 0.05, top - d - (0.012 if x == x0 else 0.0))],
                 "kerb_stone")


def anchor_on_wall():
    """A stocked anchor against the loft's pier, its chain run out in the grit."""
    x, z = LOFT + 0.42, 13.98
    ring, crown = (x - 0.22, 1.62, z), (x + 0.12, 0.12, z)
    beam(ring, crown, 0.09, 0.09, "rust_heavy")
    tube([(x - 0.17, 1.42, z - 0.5), (x - 0.17, 1.42, z + 0.5)], 0.032, "rust_heavy", sides=8, detail=False)
    for s in (-1, 1):
        ball(x - 0.17, 1.42, z + s * 0.52, 0.055, "rust_heavy")
        pts = [(x + 0.12 + 0.02 * k, 0.12 + 0.03 * k * k, z + s * 0.13 * k) for k in range(5)]
        tube(pts, 0.045, "rust_heavy", sides=8, detail=False)
        px, py, pz = pts[-1]
        hull([(px + e, py + dy, pz + s * dz) for e in (-0.09, 0.09) for dy, dz in ((-0.06, 0.02), (0.1, 0.07))] + [(px, py + 0.22, pz + s * 0.02)], "rust_heavy")
    pts = [(x - 0.22, 1.7, z), (x + 0.02, 1.1, z + 0.12), (x + 0.2, 0.35, z + 0.2), (x + 0.5, 0.03, z + 0.1), (x + 0.95, 0.03, z - 0.25), (x + 1.1, 0.03, z + 0.05)]
    k = 0
    for a, b in zip(pts, pts[1:]):
        m = max(1, round(math.dist(a, b) / 0.075))
        for i in range(m):
            p, q = (tuple(a[j] + (b[j] - a[j]) * (i + e) / m for j in range(3)) for e in (-0.15, 1.15))
            w = 0.026
            if k % 2:
                tube([p, (p[0], p[1] + w, p[2]), (q[0], q[1] + w, q[2]), q], 0.01, "rust_heavy", sides=4)
            else:
                tube([p, (p[0] + w, p[1], p[2]), (q[0] + w, q[1], q[2]), q], 0.01, "rust_heavy", sides=4)
            k += 1
    blocker(LOFT, x + 0.2, STREET, 1.9, z - 0.4, z + 0.4)


def net_yard():
    bank()
    # Laid up by the loft's wall, just north of the yard, clear of both doors.
    place("rowing_boat", -14.2, STREET, 9.02, PI / 2, upturned=True, hue=1)
    blocker(-14.86, -13.54, STREET, 1.3, 7.45, 10.55, surface="wood")
    # Nets on ropes from the loft's hooks to the chandler's, over heads.
    for z, y0, y1, drop, look, seed in ((13.7, 4.55, 4.2, 1.35, "paint_teal", 21), (18.45, 4.9, 4.65, 1.6, "paint_orange", 22)):
        net((LOFT + 0.12, y0, z), (SHOP - 0.02, y1, z - 0.35), drop, look, sag=0.35, seed=seed, corks=11)
        for x, y, s in ((LOFT + 0.05, y0, 0.0), (SHOP - 0.05, y1, -0.35)):
            tube([(x - 0.07, y, z + s), (x + 0.07, y, z + s)], 0.018, "rust_heavy", sides=6)
    anchor_on_wall()
    # A bench against the shop, spare corks and a mender's bucket on it (dressing).
    baulk(SHOP - 0.42, SHOP - 0.05, 0.42, 0.47, 10.25, 11.15)
    for z in (10.38, 11.02):
        baulk(SHOP - 0.38, SHOP - 0.08, 0.0, 0.42, z - 0.035, z + 0.035)
    clip(SHOP - 0.42, SHOP, STREET, 0.47, 10.25, 11.15, "wood", sight=False)
    stain(-12.6, 12.2, 1.1, "gravel_yard", False, color=DAMP, w=0.22, rough=0.6, seed=4, stretch=1.7)


# --- The pub's yard -----------------------------------------------------------------------
def cellar():
    """The cellar flaps: two leaves on a granite kerb, sloping off the wall."""
    z0, z1, x1, high, low = 14.98, 16.06, PUB + 1.12, 0.46, 0.16
    COLLIDERS.append(("convex", "wood", [(x, y, z) for z in (z0, z1) for x, y in ((PUB, 0.0), (PUB, high), (x1, low), (x1, 0.0))]))
    for a, b in ((z0, z0 + 0.12), (z1 - 0.12, z1)):
        hull([(x, y, z) for z in (a, b) for x, y in ((PUB, -0.02), (PUB, high - 0.02), (x1, low - 0.02), (x1, -0.02))], "kerb_stone")
    deco(x1 - 0.12, x1, -0.02, low, z0, z1, "kerb_stone", bevel=0.02)
    at = lambda t, e: (PUB + 0.02 + (x1 - 0.08 - PUB) * t, high + (low - high) * t + e)  # noqa: E731
    n = 8
    for i in range(n):
        a, b = z0 + 0.03 + (z1 - z0 - 0.06) * i / n, z0 + 0.03 + (z1 - z0 - 0.06) * (i + 1) / n
        (xa, ya), (xb, yb) = at(0, 0), at(1, 0)
        beam((xa, ya, (a + b) / 2), (xb, yb, (a + b) / 2), b - a - 0.008, 0.045, "timber_tarred")
    for z in (z0 + 0.28, z1 - 0.28):
        for t in (0.2, 0.75):
            (xa, ya), (xb, yb) = at(t - 0.02, 0.03), at(t + 0.02, 0.03)
            beam((xa, ya, z - 0.22), (xa, ya, z + 0.22), 0.05, 0.012, "rust_heavy")
        x, y = at(0.88, 0.03)
        tube([(x + 0.05 * math.cos(t), y, z + 0.05 * math.sin(t)) for t in (2 * PI * i / 10 for i in range(11))], 0.009, "rust_heavy", sides=5)


def keg(x, y, z, lying=None):
    r, h = 0.195, 0.58
    if lying is None:
        for a, b, q in ((0.0, 0.05, 0.17), (0.04, h - 0.04, r), (h - 0.05, h, 0.17)):
            cyl(x, y + a, y + b, z, q, "steel_galv", sides=16)
        for k in (0.2, 0.38):
            cyl(x, y + k - 0.012, y + k + 0.012, z, r + 0.01, "steel_galv", sides=16, detail=True)
        cyl(x, y + 0.23, y + 0.35, z, r + 0.002, "paint_oxide" if z < 16.8 else "paint_green", sides=16)
        cyl(x, y + h - 0.05, y + h - 0.02, z, 0.035, "steel_painted_dark", sides=8, detail=True)
        return
    tube([(x, y + r, z - h / 2), (x, y + r, z + h / 2)], r, "steel_galv", sides=16, detail=False)
    for k in (-0.1, 0.1):
        tube([(x, y + r, z + k - 0.012), (x, y + r, z + k + 0.012)], r + 0.01, "steel_galv", sides=16)


def broken_wall():
    """A blockwork wall off the shed, knocked down in steps, its blocks where they fell."""
    z0, z1 = 12.1, 12.32
    rng = random.Random(4)
    tops = {}
    cols = 9
    for row in range(9):
        for i in range(-1, cols):
            off = 0.225 * (row % 2)
            x1 = SHED - i * 0.225 * 2 + off - 0.0
            a, b = max(SHED - 1.95, x1 - 0.45), min(SHED, x1)
            if b - a < 0.05:
                continue
            u = (SHED - (a + b) / 2) / 1.95
            if row * 0.225 > 2.02 - 1.75 * u ** 0.75 + rng.uniform(-0.12, 0.12) and row > 1:
                continue
            j = rng.uniform(-0.006, 0.006)
            deco(a + 0.004, b - 0.004, row * 0.225 + 0.004, row * 0.225 + 0.221, z0 + j, z1 + j, "blockwork_painted" if rng.random() < 0.35 else "concrete_wall", bevel=0.006)
            for k in range(8):
                p = SHED - 1.95 * (k + 0.5) / 8
                if a < p < b:
                    tops[k] = max(tops.get(k, 0.0), row * 0.225 + 0.225)
    for k, top in tops.items():
        clip(SHED - 1.95 * (k + 1) / 8, SHED - 1.95 * k / 8, STREET, top, z0, z1, "concrete")
    for x, y, z, yaw, lean in ((13.0, 0.11, 11.75, 0.4, 0.1), (13.5, 0.11, 11.6, 1.1, -0.1), (12.75, 0.1, 12.45, 0.2, 0.0), (13.35, 0.31, 11.68, 0.7, 0.35), (14.1, 0.11, 11.8, 2.0, 0.05)):
        c, s = math.cos(yaw), math.sin(yaw)
        hull([(x + u * c + w * s, y + v + u * lean, z - u * s + w * c) for u in (-0.22, 0.2) for v in (-0.105, 0.105) for w in (-0.1, 0.1)], "concrete_wall")
    rubble(13.35, 11.75, 0.65, 0.2, look="concrete_wall", seed=12, chunks=22, dust="concrete_cracked")
    tube([(SHED - 0.9, 1.1, z0 + 0.1), (SHED - 1.15, 1.32, z0 + 0.05), (SHED - 1.3, 1.62, z0 - 0.05)], 0.008, "rust_heavy", sides=5)


def gas_cage():
    """Bottled gas behind bars against the shed, a padlock and a warning on it."""
    x0, x1, z0, z1, h = 14.2, SHED - 0.03, 16.75, 18.0, 1.75
    clip(x0, SHED, STREET, h, z0, z1, "metal")
    deco(x0 - 0.05, SHED, 0.0, 0.06, z0 - 0.05, z1 + 0.05, "concrete_wall", bevel=0.01)
    for x in (x0, x1):
        for z in (z0, (z0 + z1) / 2, z1):
            if x == x1 and z == (z0 + z1) / 2:
                continue
            tube([(x, 0.05, z), (x, h, z)], 0.02, IRON, sides=6, detail=False)
    for y in (0.12, 0.95, h):
        tube([(x1, y, z0), (x0, y, z0), (x0, y, z1), (x1, y, z1)], 0.016, IRON, sides=6, detail=False)
    n = 15
    for i in range(1, n):
        z = z0 + (z1 - z0) * i / n
        tube([(x0, 0.12, z), (x0, h, z)], 0.006, "steel_galv", sides=4)
    for z in (z0, z1):
        for i in range(1, 8):
            x = x0 + (x1 - x0) * i / 8
            tube([(x, 0.12, z), (x, h, z)], 0.006, "steel_galv", sides=4)
    hull([(x, y + e, z) for x, y in ((x0 - 0.08, h + 0.02), (SHED, h + 0.14)) for z in (z0 - 0.08, z1 + 0.08) for e in (0.0, 0.03)], "roof_sheet_x")
    f = Face("z", x0, -1)
    f.box(17.12, 17.62, 1.1, 1.4, 0.02, 0.03, "paint_yellow")
    f.text("DANGER", 17.37, 1.27, 0.031, 0.1, "paint_black", depth=0.002)
    f.text("NO NAKED LIGHTS", 17.37, 1.15, 0.031, 0.055, "paint_black", depth=0.002)
    f.box(17.33, 17.41, 0.84, 0.94, 0.0, 0.05, "paint_yellow", bevel=0.01)
    for i, (x, z) in enumerate(((14.43, 16.98), (14.43, 17.37), (14.43, 17.76), (14.78, 17.0), (14.78, 17.4), (14.78, 17.78))):
        look = ("paint_orange", "paint_red", "paint_blue")[(i * 2) % 3]
        tall = 1.15 if x > 14.6 else 0.72
        cyl(x, 0.06, 0.06 + tall, z, 0.155, look, sides=14)
        cyl(x, 0.06 + tall, 0.06 + tall + 0.05, z, 0.1, look, sides=14, detail=True)
        cyl(x, 0.06 + tall, 0.06 + tall + 0.13, z, 0.03, "brass", sides=8, detail=True)


def washing():
    """A line from the pub's wall to the shed's, over the way in from the dock."""
    a, b = (PUB, 4.15, 10.9), (SHED, 4.3, 11.3)
    on = lambda t: tuple(p + (q - p) * t - (0.32 * 4 * t * (1 - t) if i == 1 else 0.0) for i, (p, q) in enumerate(zip(a, b)))  # noqa: E731
    tube([on(i / 12) for i in range(13)], 0.007, "rope_tan", sides=4)
    for t, w, h, colour, shape in ((0.17, 0.85, 0.95, (0.50, 0.49, 0.45), "sheet"), (0.38, 0.62, 0.68, (0.07, 0.10, 0.15), "shirt"), (0.53, 0.42, 0.5, (0.36, 0.27, 0.19), "sheet"),
                                 (0.66, 0.6, 0.7, (0.42, 0.42, 0.40), "shirt"), (0.83, 0.75, 0.6, (0.15, 0.18, 0.14), "sheet")):
        x, y, z = on(t)
        pieces = [(-w / 2, w / 2, -h, 0.0)] if shape == "sheet" else [(-w * 0.32, w * 0.32, -h, 0.0), (-w * 0.62, -w * 0.32, -h * 0.42, -0.02), (w * 0.32, w * 0.62, -h * 0.42, -0.02)]
        for u0, u1, y0, y1 in pieces:
            m, k = max(3, round((u1 - u0) / 0.06)), 6
            rows = []
            for j in range(k + 1):  # hanging in folds, wet through
                v = j / k
                rows.append([(x + u, y + y1 + (y0 - y1) * v - 0.025 * math.sin(u * 7 + t * 9) * v, z + 0.08 * u + (0.045 * math.sin(u * 17 + t * 40) + 0.02 * math.sin(u * 31)) * v)
                             for u in (u0 + (u1 - u0) * i / m for i in range(m + 1))])
            cloth(rows, colour, 0.25, t, both=True)
        for s in (-0.3, 0.3):
            deco(x + s * w - 0.007, x + s * w + 0.007, y - 0.05, y + 0.03, z - 0.012, z + 0.012, "timber_weathered", detail=True)


def pub_yard():
    bays((PUB, SHED, 10.0, 19.2), "concrete_cracked", size=2.4, y=0.008)
    cellar()
    for x, y, z in ((10.24, 0.0, 16.56), (10.24, 0.0, 16.98), (10.65, 0.0, 16.62), (10.26, 0.58, 16.62)):
        keg(x, y, z)
    keg(10.9, 0.0, 17.2, lying=1)
    blocker(PUB, 10.85, STREET, 0.6, 16.36, 17.18)
    blocker(PUB, 10.46, 0.6, 1.16, 16.42, 16.82)
    broken_wall()
    gas_cage()
    washing()
    f = Face("z", PUB, 1)
    # The kitchen's extract: a galvanised duct up the wall to a cowl.
    f.box(12.02, 12.34, 2.47, 2.85, 0.0, 0.3, "steel_painted_dark", bevel=0.02, detail=False)
    f.box(11.98, 12.38, 2.81, 2.86, 0.0, 0.34, "rust_heavy", bevel=0.006)
    for k in range(5):  # its louvres, thick with fat
        f.hull([(a, 2.5 + k * 0.058 + e, d) for a in (12.05, 12.31) for e, d in ((0.0, 0.335), (0.05, 0.3), (0.012, 0.337), (0.062, 0.3))], "steel_galv")
    f.tube([(12.18, 2.8, 0.18), (12.18, 6.75, 0.18)], 0.13, "steel_galv", sides=14, detail=False)
    for y in (3.4, 4.6, 5.8):
        f.box(12.02, 12.34, y - 0.02, y + 0.02, 0.0, 0.33, IRON)
    f.hull([(12.18 + r * math.cos(t), y, 0.18 + r * math.sin(t)) for r, y in ((0.24, 6.85), (0.03, 7.0)) for t in (2 * PI * i / 14 for i in range(14))], "steel_galv")
    streak(PUB, 2.45, 12.18, PI / 2, 0.5, 1.7, "brick_cream", False, color=(0.12, 0.08, 0.04), w=0.7, rough=0.6, seed=3)
    # The yard's own drain, and what has been poured down it.
    deco(11.55, 11.95, 0.008, 0.022, 14.55, 14.95, "steel_painted_dark")
    for k in range(6):
        deco(11.59, 11.91, 0.022, 0.03, 14.58 + k * 0.06, 14.61 + k * 0.06, "rust_heavy", detail=True)
    for x, z, r, c, s in ((11.7, 14.9, 0.7, DAMP, 1), (11.3, 13.4, 0.8, OIL, 2), (13.4, 16.6, 0.8, (0.03, 0.03, 0.03), 3), (11.0, 16.9, 0.7, DAMP, 4), (12.2, 11.4, 0.9, OIL, 5)):
        stain(x, z, r, "concrete_cracked", False, y=0.01, color=c, w=0.3, rough=0.5, seed=s, stretch=1.6)


def build():
    net_yard()
    pub_yard()
