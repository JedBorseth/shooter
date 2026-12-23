"""The waterfront, three edges that are nothing alike.

West, the fish quay: granite coping, bollards, landing steps, a potter lying
alongside, and the portal crane that has not turned since the shelling. In the
middle the pier head: a sea wall breached onto rock and piles, the harbour
light, the ice plant's tower with its chute over the berth. East, the freight
quay of the 1970s: a concrete edge that a hit broke, and the reach stacker that
went over it. Beside them the small buildings of the quay roads: kilns, weigh
office, transformer kiosk, gate cabin.

What lies past the edges (z beyond -33, -36 and -31) is only seen.
"""

from __future__ import annotations

import math
import random

import harbour_boats as boats

from .containers import HEIGHT, Local, container
from .harbour_office import CLOTH, beam, fallen, lathe, noise1, surf
from .fish_market import lamp_shade
from .kit import Face
from .plan import COLLIDERS, PARTS, PI, SEA, STREET, blocker, clip, deco, ladder_down, light, place, round_solid, solid, text, tube

GRANITE, IRON, ROPE = "kerb_stone", "steel_painted_dark", "timber_weathered"
BLUE_BOX, WHITE_BOX, YELLOW_BOX, RED_BOX = (0.035, 0.085, 0.17), (0.30, 0.31, 0.28), (0.27, 0.165, 0.035), (0.17, 0.028, 0.02)


def coping(axis, a0, a1, t0, t1, look=GRANITE, top=0.13, seed=0, length=1.25, gaps=()):
    """Edge stones, none quite level with the next; `gaps` (a0, a1) are gone."""
    rng = random.Random(seed)
    a = a0
    while a < a1 - 0.05:
        b = min(a1, a + length * rng.uniform(0.85, 1.15))
        if not any(g0 < (a + b) / 2 < g1 for g0, g1 in gaps):
            y, d = top + rng.uniform(-0.02, 0.015), rng.uniform(-0.02, 0.02)
            q = (a + 0.006, b - 0.006, -0.35, y, t0 + d, t1)
            if axis == "x":
                deco(*q, look, bevel=0.035)
            else:
                deco(q[4], q[5], q[2], q[3], q[0], q[1], look, bevel=0.035)
        a = b


def bollard(x, z, y=0.12, s=1.0, look="paint_black"):
    """A cast-iron mooring post with its mushroom head, worn bright by warps."""
    lathe(x, z, [(0.27 * s, y), (0.27 * s, y + 0.04), (0.18 * s, y + 0.07), (0.145 * s, y + 0.2), (0.14 * s, y + 0.38 * s), (0.2 * s, y + 0.48 * s),
                 (0.25 * s, y + 0.54 * s), (0.24 * s, y + 0.6 * s), (0.12 * s, y + 0.65 * s), (0.0, y + 0.66 * s)], look, sides=18)


def turns(x, z, y, r, n=3, look=ROPE, t=0.022):
    """A warp's turns round a post."""
    pts = []
    for i in range(n * 10 + 1):
        a = 2 * PI * i / 10
        pts.append((x + r * math.cos(a), y + i * t * 0.2, z + r * math.sin(a)))
    tube(pts, t, look, sides=6)


def warp(a, b, sag, look=ROPE, r=0.022):
    n = 10
    tube([(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n - sag * 4 * i / n * (1 - i / n), a[2] + (b[2] - a[2]) * i / n) for i in range(n + 1)],
         r, look, sides=6, detail=False)


def coil(x, y, z, r, seed=0, look=ROPE, t=0.02):
    rng = random.Random(seed)
    pts = []
    for i in range(12 * 5):
        a = 2 * PI * i / 12
        k = r * (1 - 0.1 * (i // 12)) + rng.uniform(-0.015, 0.015)
        pts.append((x + k * math.cos(a), y + t + 0.6 * t * (i // 12), z + k * math.sin(a)))
    tube(pts, t, look, sides=6)


# --- The fish quay ------------------------------------------------------------------------
def fish_quay():
    coping("x", -41.4, -13.0, -33.68, -33.0, seed=1, gaps=[(-39.9, -37.0)])
    # A strip of old granite paving behind the edge, sunk and patched.
    rng = random.Random(4)
    x = -41.0
    while x < -13.2:
        w = rng.uniform(0.7, 1.3)
        if rng.random() < 0.85 and not -28.2 < x < -23.4 and not -35.2 < x < -32.4:
            deco(x + 0.005, min(-13.0, x + w) - 0.005, -0.05, rng.uniform(0.006, 0.014), -33.0, -32.42, GRANITE, faces="top")
        x += w
    for x in (-36.3, -30.4, -21.6, -13.7):
        bollard(x, -33.33)
    # Timber fenders and a ladder down the face, seen from the pier.
    for x in (-34.2, -31.6, -22.4, -20.0, -17.6, -15.2):
        deco(x - 0.13, x + 0.13, -2.8, 0.08, -33.92, -33.66, "timber_tarred", bevel=0.03)
        deco(x - 0.14, x + 0.14, -0.5, -0.44, -33.94, -33.62, "rust_heavy")
    ladder_down(-22.95, -33.35, False)
    landing()
    fish_boxes()
    tubs()
    crane()
    potter(-17.9, -35.42)
    for a, b, sag in (((-21.6, 0.42, -33.33), (-21.1, -1.0, -34.85), 0.12), ((-13.7, 0.42, -33.33), (-14.3, -0.55, -35.1), 0.08), ((-21.6, 0.46, -33.33), (-15.6, -0.9, -34.3), 0.35)):
        warp(a, b, sag)
    for x in (-21.6, -13.7, -36.3):
        turns(x, -33.33, 0.36, 0.165)
    coil(-20.7, 0.012, -32.75, 0.36, seed=2)
    coil(-29.6, 0.012, -32.8, 0.3, seed=5, look="fabric_blue", t=0.016)
    # Chain between iron posts, where the steps go down.
    posts = [(-39.95, -33.2), (-39.95, -33.06), (-38.5, -33.06), (-37.0, -33.06)]
    for x, z in posts[1:]:
        lathe(x, z, [(0.06, 0.0), (0.05, 0.06), (0.03, 0.1), (0.028, 0.9), (0.05, 0.94), (0.0, 1.0)], "paint_white", sides=10)
    for (x0, z0), (x1, z1) in zip(posts[1:], posts[2:]):
        warp((x0, 0.88, z0), (x1, 0.88, z1), 0.17, look="rust_heavy", r=0.012)


def landing():
    """Landing steps built onto the quay's face: down to the boats, weed on the
    lower ones."""
    x0, n = -39.8, 12
    for i in range(n):
        y = -0.18 * (i + 1)
        surf_dirt = min(1.0, i / n * 1.2)
        deco(x0 + i * 0.3, x0 + 0.3 * (i + 1) + 0.02, SEA - 1.0, y, -35.25, -33.6, GRANITE)
        if surf_dirt > 0.55:
            surf(GRANITE, [(x0 + i * 0.3, y + 0.004, -35.25), (x0 + (i + 1) * 0.3, y + 0.004, -35.25), (x0 + (i + 1) * 0.3, y + 0.004, -33.62), (x0 + i * 0.3, y + 0.004, -33.62)],
                 [(0, 1, 2, 3)], lambda c: (0, 1, 0), mix=[(0.07, 0.10, 0.04, 0.6, 0.6)] * 4)
    deco(x0 + 0.3 * n, x0 + 0.3 * n + 1.6, SEA - 1.0, -0.18 * n, -35.25, -33.6, GRANITE)
    deco(x0 - 0.7, x0, SEA - 1.0, 0.02, -35.3, -33.6, GRANITE)
    tube([(x0 - 0.1, 0.9, -35.2), (x0 + 0.1, 0.85, -35.2), (x0 + 3.5, -1.2, -35.2)], 0.022, "steel_galv", sides=6)
    for i in (0, 5, 11):
        tube([(x0 + 0.1 + i * 0.3, -0.18 * (i + 1), -35.2), (x0 + 0.1 + i * 0.3, 0.84 - 0.18 * i, -35.2)], 0.02, "steel_galv", sides=5)
    place("rowing_boat", -34.6, SEA - 0.13, -34.75, 0.12, hue=1)
    warp((-36.3, 0.4, -33.33), (-36.0, -1.62, -34.75), 0.1, r=0.012)


def stack_of(x, z, w, d, n, colour, yaw, rng, y=0.0):
    """Nested fish boxes: every rim, slot and shade of plastic its own."""
    verts, faces, cols, first = [], [], [], colour
    c, s = math.cos(yaw), math.sin(yaw)

    def ring(k, yy, shade, ox, oz):
        b = len(verts)
        for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            u, v = sx * w * k / 2 + ox, sz * d * k / 2 + oz
            verts.append((x + u * c + v * s, yy, z - u * s + v * c))
            g = 0.35 * noise1(u * 5 + yy * 3 + z * 7, 3)
            cols.append((*(q * shade * (1 - g) + d_ * g * shade for q, d_ in zip(colour, (0.10, 0.085, 0.06))), 0.55))
        return b

    def join(a, b):
        faces.extend((a + i, a + (i + 1) % 4, b + (i + 1) % 4, b + i) for i in range(4))

    for i in range(n):
        yy, ox, oz = y + i * 0.236, rng.uniform(-0.028, 0.028), rng.uniform(-0.028, 0.028)
        f = rng.uniform(0.6, 1.1)
        colour = first if rng.random() < 0.82 else rng.choice((BLUE_BOX, WHITE_BOX, RED_BOX, YELLOW_BOX))
        join(ring(0.9, yy, 0.45 * f, ox, oz), ring(0.955, yy + 0.185, 0.85 * f, ox, oz))
        join(ring(0.955, yy + 0.185, 0.6 * f, ox, oz), ring(1.0, yy + 0.19, 0.7 * f, ox, oz))
        join(ring(1.0, yy + 0.19, 0.95 * f, ox, oz), ring(1.0, yy + 0.236, 1.05 * f, ox, oz))
        if i == n - 1:
            o = len(faces)
            join(ring(1.0, yy + 0.236, 1.1 * f, ox, oz), ring(0.93, yy + 0.236, 1.0 * f, ox, oz))
            join(ring(0.93, yy + 0.236, 0.7 * f, ox, oz), ring(0.88, yy + 0.02, 0.35 * f, ox, oz))
            b = ring(0.88, yy + 0.02, 0.4 * f, ox, oz)
            faces.append((b, b + 1, b + 2, b + 3))
            inner = set(range(o + 4, len(faces)))
    mid = (x, z)
    surf(CLOTH, verts, [f for i, f in enumerate(faces) if i not in inner], lambda p: (p[0] - mid[0], 0.02, p[2] - mid[1]), colors=cols)
    surf(CLOTH, verts, [faces[i] for i in inner], lambda p: (mid[0] - p[0], 0.3, mid[1] - p[2]), colors=cols)


def fish_boxes():
    """The market's boxes, stacked high at the end of the last good week."""
    blocker(-35.6, -34.5, STREET, 2.4, -33.0, -29.55, surface="wood")
    rng = random.Random(11)
    hues = (BLUE_BOX, WHITE_BOX, BLUE_BOX, YELLOW_BOX, BLUE_BOX)
    for i, n in enumerate((10, 10, 10, 9, 10)):
        stack_of(-35.05, -32.65 + 0.7 * i, 1.02, 0.64, n, hues[i], rng.uniform(-0.06, 0.06), rng, y=0.02)
    # A tarpaulin roped over the seaward three.
    mid, half = -35.05, 0.6
    nx, nz, verts, cols = 16, 18, [], []
    for i in range(nx + 1):
        for k in range(nz + 1):
            u, v = -1.06 + 2.12 * i / nx, -33.12 + 2.2 * k / nz
            over = max(0.0, abs(u) - half)
            y = 2.485 - 2.9 * over + 0.02 * math.sin(v * 9) * (over > 0) - 0.035 * noise1(u * 2 + v * 1.4, 4)
            x = mid + math.copysign(min(abs(u), half + over * 0.25), u) + 0.05 * math.sin(v * 7 + i) * (over > 0)
            verts.append((x, y, v))
            k_ = 0.6 + 0.5 * noise1(u * 3 + 0.6 * v, 2) + 0.15 * math.sin(v * 9)
            cols.append((0.030 * k_, 0.045 * k_, 0.036 * k_, 0.85))
    faces = [(i * (nz + 1) + k, i * (nz + 1) + k + 1, (i + 1) * (nz + 1) + k + 1, (i + 1) * (nz + 1) + k) for i in range(nx) for k in range(nz)]
    surf(CLOTH, verts, faces, lambda c: (c[0] - mid, 0.8, 0.0), colors=cols, smooth=True)
    for z in (-32.4, -31.4):
        tube([(mid + s * d, y, z) for s, d, y in ((-1, 0.6, 0.8), (-1, 0.77, 1.25), (-1, 0.68, 2.33), (-1, 0.6, 2.49), (0, 0, 2.5),
                                                  (1, 0.6, 2.49), (1, 0.68, 2.33), (1, 0.77, 1.25), (1, 0.6, 0.8))], 0.012, ROPE, sides=5)


def tubs():
    """Two insulated tubs heaped with net, waiting for a mender."""
    blocker(-17.6, -15.4, STREET, 1.1, -32.0, -30.5, surface="wood")
    for x0, look in ((-17.58, "paint_grey"), (-16.46, "paint_teal")):
        x1 = x0 + 1.04
        PARTS.append({"kind": "hull", "look": look, "points": [(x, y, z) for y, k in ((0.13, 0.05), (0.84, 0.0)) for x in (x0 + k, x1 - k) for z in (-31.98 + k, -30.52 - k)]})
        deco(x0 - 0.02, x1 + 0.02, 0.78, 0.86, -32.0, -30.5, look, bevel=0.02)
        for x in (x0 + 0.1, x1 - 0.3):
            deco(x, x + 0.2, STREET, 0.14, -31.95, -30.55, look, detail=True)
        for k in range(3):
            deco(x0 + 0.2 + k * 0.24, x0 + 0.28 + k * 0.24, 0.25, 0.72, -30.53, -30.5, look, detail=True)
    net_heap(-17.05, -31.25, 0.5, 0.72, 0.83, 0.36, (0.018, 0.062, 0.055), 3)
    net_heap(-15.92, -31.25, 0.5, 0.72, 0.83, 0.34, (0.13, 0.042, 0.014), 8)
    # One has slid over the side.
    net_heap(-15.25, -31.1, 0.55, 0.75, 0.0, 0.34, (0.018, 0.055, 0.10), 9)
    rng = random.Random(3)
    for i in range(9):
        x, z = -15.2 + rng.uniform(-0.45, 0.5), -31.1 + rng.uniform(-0.6, 0.6)
        lathe(x, z, [(0.0, 0.18), (0.06, 0.2), (0.075, 0.26), (0.06, 0.32), (0.0, 0.34)], rng.choice(("paint_orange", "paint_cream", "paint_orange")), sides=8)


def net_heap(x, z, rx, rz, y, h, colour, seed):
    """Net thrown down in folds: ropes of twine, light on the ridges."""
    n, m = 48, 14
    verts, cols = [(x, y + h, z)], [(*(c * 0.5 for c in colour), 0.95)]
    for j in range(1, m + 1):
        for i in range(n):
            t, q = 2 * PI * i / n, j / m
            wx, wz = math.cos(t) * q, math.sin(t) * q
            fold = noise1(wx * 4.0 + 1.6 * noise1(wz * 3.1, seed), seed + 1) + noise1(wz * 4.6 + 1.9 * noise1(wx * 2.7, seed + 2), seed + 3) - 1.0
            fine = noise1(i * 0.71 + j * 1.37, seed + 4) - 0.5
            k = 1 + 0.12 * fold + 0.05 * fine
            verts.append((x + rx * k * wx, y + h * (1 - q ** 2.6) * (1 + 0.45 * fold) + 0.05 * fine * (1 - q) + 0.006, z + rz * k * wz))
            b = 0.75 + 0.75 * fold + 0.9 * fine
            cols.append((*(c * max(0.16, b) for c in colour), 0.95))
    faces = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    faces += [(1 + (j - 1) * n + i, 1 + (j - 1) * n + (i + 1) % n, 1 + j * n + (i + 1) % n, 1 + j * n + i) for j in range(1, m) for i in range(n)]
    surf(CLOTH, verts, faces, lambda c: (c[0] - x, 0.6, c[2] - z), colors=cols)
    rng = random.Random(seed)
    for _ in range(3):  # head rope and floats, in and out of the folds
        t0, a, pts = rng.uniform(0, 6), rng.uniform(0.35, 0.8), []
        for i in range(16):
            t = t0 + i * 0.28
            q = a + 0.16 * math.sin(i * 1.1 + seed)
            j_, i_ = max(1, round(q * m)), round(t / (2 * PI) * n) % n
            v = verts[1 + (min(m, j_) - 1) * n + i_]
            pts.append((v[0], v[1] + 0.012 * math.sin(i * 2.3), v[2]))
        tube(pts, 0.012, ROPE, sides=5)
        for p in pts[2::5]:
            lathe(p[0], p[2], [(0.0, p[1] - 0.05), (0.05, p[1] - 0.03), (0.062, p[1] + 0.012), (0.05, p[1] + 0.055), (0.0, p[1] + 0.075)], rng.choice(("paint_orange", "paint_cream", "paint_grey")), sides=8)


def crane():
    """No. 3, ten tons, 1931: a riveted house on a granite plinth, its jib
    still out over the potter's berth."""
    x0, x1, z0, z1 = -28.0, -23.5, -33.0, -30.2
    blocker(x0, x1, STREET, 4.0, z0, z1)
    look = "paint_green"
    faces = {"S": Face("x", z1, 1), "N": Face("x", z0, -1), "E": Face("z", x1, 1), "W": Face("z", x0, -1)}
    deco(x0 + 0.1, x1 - 0.1, STREET, 0.95, z0 + 0.1, z1 - 0.1, "concrete_wall")
    for f, a0, a1 in ((faces["S"], x0, x1), (faces["E"], z0, z1), (faces["W"], z0, z1)):
        rng = random.Random(round(a0 * 3 + f.plane))
        for row, (y0, y1, k) in enumerate(((0.0, 0.5, 0.0), (0.5, 0.95, 0.55))):
            a = a0 - k
            while a < a1:
                b = a + rng.uniform(0.95, 1.25)
                p, q = max(a, a0), min(b, a1)
                if q - p > 0.05:
                    f.box(p + 0.006, q - 0.006, y0 + 0.004, y1 - 0.004, -0.2, rng.uniform(-0.02, 0.01), GRANITE, bevel=0.03, detail=False)
                a = b
    deco(x0 - 0.05, x1 + 0.05, 0.95, 1.08, z0 - 0.05, z1 + 0.05, GRANITE, bevel=0.03)
    # The plated house: panels between flanges, a door, lights, louvres.
    deco(x0 + 0.12, x1 - 0.12, 1.08, 3.8, z0 + 0.12, z1 - 0.12, look)
    for f, a0, a1 in ((faces["S"], x0, x1), (faces["E"], z0, z1), (faces["W"], z0, z1), (faces["N"], x0, x1)):
        n = max(3, round((a1 - a0) / 0.9))
        for i in range(n + 1):
            a = a0 + 0.12 + (a1 - a0 - 0.24) * i / n
            f.box(a - 0.045, a + 0.045, 1.08, 3.8, -0.12, -0.05, look, detail=False)
            for k in range(9):
                f.box(a - 0.012, a + 0.012, 1.2 + k * 0.3, 1.224 + k * 0.3, -0.05, -0.04, look)
        for y in (1.08, 2.42, 3.62):
            f.box(a0 + 0.08, a1 - 0.08, y, y + 0.1, -0.12, -0.04, look, detail=False)
    deco(x0 - 0.06, x1 + 0.06, 3.8, 4.0, z0 - 0.06, z1 + 0.06, look, bevel=0.03)
    s = faces["S"]
    s.box(-24.95, -24.05, 1.08, 3.05, -0.12, -0.03, "paint_black", detail=False)
    s.box(-24.9, -24.1, 1.12, 3.0, -0.04, -0.015, look, detail=False)
    for y in (1.35, 2.2):
        s.box(-24.8, -24.2, y, y + 0.65, -0.015, -0.005, look, bevel=0.01)
    s.tube([(-24.2, 2.0, -0.01), (-24.2, 2.0, 0.05), (-24.2, 2.16, 0.05)], 0.012, "steel_galv", sides=6)
    for i in range(3):  # steps to it, iron rungs in the granite
        s.box(-24.8, -24.2, 0.27 + i * 0.27, 0.3 + i * 0.27, 0.0, 0.14, "rust_heavy", detail=False)
    s.text("No. 3", -26.4, 2.72, -0.055, 0.5, "paint_cream", depth=0.01)
    s.text("SAFE LOAD 10 TONS", -26.4, 2.52, -0.055, 0.17, "paint_cream", depth=0.01)
    for f, c in ((faces["E"], -31.6), (faces["W"], -31.6)):
        f.box(c - 0.55, c + 0.55, 2.55, 3.4, -0.1, -0.05, "paint_black", detail=False)
        for i in range(3):
            f.box(c - 0.55 + i * 0.36, c - 0.51 + i * 0.36 + 0.03, 2.55, 3.4, -0.05, -0.02, look)
        f.box(c - 0.6, c + 0.6, 2.94, 2.99, -0.05, -0.02, look)
    cx, cz = -25.75, -31.6
    lathe(cx, cz, [(1.36, 4.0), (1.36, 4.16), (1.22, 4.2), (1.22, 4.42), (1.4, 4.46), (1.4, 4.6)], "rust_heavy", sides=28)
    # Above the slewing ring: the cabin, the counterweight, the A-frame, the jib.
    at = Local(cx, 0.0, cz, 2.55)
    at.box(-1.35, 1.35, 4.6, 4.78, -2.5, 1.9, IRON)
    at.box(-1.2, 1.2, 4.78, 6.9, -1.9, 0.6, look)
    at.hull([(x, y, z) for x in (-1.35, 1.35) for y, z in ((6.88, -2.05), (6.88, 0.75), (7.2, -0.65), (6.95, -2.05), (6.95, 0.75))], "corrugated_rusty")
    at.box(-1.25, 1.25, 4.78, 6.2, -2.55, -1.95, "rust_heavy")
    at.box(-1.2, -0.05, 4.78, 5.6, 0.6, 1.75, look)
    at.box(-1.15, -0.1, 5.6, 6.6, 0.62, 1.7, "glass_tint")
    for x in (-1.2, -0.12):
        for z in (0.62, 1.68):
            at.box(x, x + 0.07, 5.6, 6.62, z, z + 0.07, look)
    at.box(-1.3, 0.05, 6.62, 6.72, 0.5, 1.9, look)
    for x in (-1.21, 1.2):
        for k in range(8):
            at.box(x, x + 0.01, 5.2 + k * 0.12, 5.26 + k * 0.12, -1.5, -0.7, "paint_black", True)
    foot, tip = (0.55, 4.95, 1.75), (0.55, 14.2, 9.6)
    lattice(at, foot, tip, look)
    for x in (0.05, 1.05):
        beam(at((x, 6.9, 0.3)), at((0.55 + (x - 0.55) * 0.5, 10.4, -0.9)), 0.13, 0.13, look)
        beam(at((x, 6.9, -1.8)), at((0.55 + (x - 0.55) * 0.5, 10.4, -0.9)), 0.1, 0.1, look)
        tube([at((0.55 + (x - 0.55) * 0.5, 10.4, -0.9)), at((x * 0.4 + 0.33, 14.2, 9.5))], 0.022, "paint_black", sides=5, detail=False)
    tube([at((0.2, 10.4, -0.9)), at((0.9, 10.4, -0.9))], 0.2, "rust_heavy", sides=14, detail=False)
    tube([at((0.35, 14.25, 9.75)), at((0.75, 14.25, 9.75))], 0.33, "rust_heavy", sides=16, detail=False)
    hook = at((0.55, 0.0, 10.05))
    for d in (-0.07, 0.07):
        tube([(hook[0] + d, 14.2, hook[2]), (hook[0] + d, 5.2, hook[2])], 0.013, "paint_black", sides=4, detail=False)
    deco(hook[0] - 0.17, hook[0] + 0.17, 4.55, 5.2, hook[2] - 0.1, hook[2] + 0.1, "steel_painted_yellow", bevel=0.05)
    tube([(hook[0], 4.6, hook[2]), (hook[0], 4.35, hook[2]), (hook[0] + 0.13, 4.2, hook[2]), (hook[0] + 0.08, 4.02, hook[2]), (hook[0] - 0.08, 4.04, hook[2])], 0.04, "rust_heavy", sides=8, detail=False)


def lattice(at, a, b, look, n=11):
    d = [q - p for p, q in zip(a, b)]
    length = math.hypot(*d)
    f = [c / length for c in d]
    up = (0.0, f[2], -f[1])

    def corner(t, i):
        w = 0.5 * min(1.0, 0.35 + 3 * t, 0.3 + 2.0 * (1 - t))
        sx, sy = ((-1, -1), (1, -1), (1, 1), (-1, 1))[i % 4]
        p = [a[k] + d[k] * t for k in range(3)]
        return at((p[0] + sx * w, p[1] + up[1] * sy * w, p[2] + up[2] * sy * w))

    ts = [i / n for i in range(n + 1)]
    for i in range(4):
        for t0, t1 in ((0.0, 0.22), (0.22, 0.6), (0.6, 1.0)):
            beam(corner(t0, i), corner(t1, i), 0.09, 0.09, look)
        for k, (t0, t1) in enumerate(zip(ts, ts[1:])):
            beam(corner(t0, i + (k % 2)), corner(t1, i + 1 - (k % 2)), 0.045, 0.045, look)
            beam(corner(t1, i), corner(t1, i + 1), 0.04, 0.04, look)


def potter(x, z):
    """The SULA, a 8.6 m crab boat, still tied up: bow to the east, pots on her
    deck, the wheelhouse door open."""
    L = boats.Lines(8.6, 1.42, 1.85, keel=0.0, sheer=0.3, transom=0.78, rake=0.3)
    y0 = SEA - 0.72
    rng = random.Random(41)
    nu, nv = 26, 10
    for side in (-1, 1):
        verts, cols = [], []
        for i in range(nu + 1):
            for j in range(nv + 1):
                px, py, pz = L.at(i / nu, j / nv, side)
                verts.append((x + px, y0 + py, z + pz))
                h = py - 0.72
                c = (0.11, 0.02, 0.015) if h < 0.12 else (0.025, 0.075, 0.15) if j < nv - 1 else (0.42, 0.41, 0.35)
                if h < 0.02:
                    c = (0.035, 0.05, 0.02)
                run = noise1(i * 0.9 + side * 3, 7)
                w = 0.75 * max(0.0, run - 0.62) / 0.38 * (0.4 + 0.6 * j / nv) + 0.12 * noise1(i * 2.3 + j, 3)
                f = 0.75 + 0.45 * noise1(i * 0.6 + j * 1.3, 5)
                cols.append((*(q * f * (1 - w) + r * w for q, r in zip(c, (0.13, 0.05, 0.02))), 0.5))
        faces = [(i * (nv + 1) + j, i * (nv + 1) + j + 1, (i + 1) * (nv + 1) + j + 1, (i + 1) * (nv + 1) + j) for i in range(nu) for j in range(nv)]
        surf(CLOTH, verts, faces, lambda c, side=side: (0, -0.2, side), colors=cols, smooth=True)
        surf(CLOTH, [(a, b, c - side * 0.05) for a, b, c in verts], faces, lambda c, side=side: (0, 0.2, -side),
             colors=[(0.34 * f_, 0.33 * f_, 0.28 * f_, 0.6) for f_ in (0.6 + 0.4 * noise1(k * 0.37, 2) for k in range(len(verts)))], smooth=True)
        rail = [L.at(i / 14, 1.0, side) for i in range(15)]
        tube([(x + a, y0 + b + 0.02, z + c) for a, b, c in rail], 0.05, "timber_weathered", sides=6, detail=False)
        rub = [L.at(i / 14, 0.86, side, 0.02) for i in range(15)]
        tube([(x + a, y0 + b, z + c) for a, b, c in rub], 0.035, "paint_black", sides=6, detail=False)
    # Transom and deck.
    ring = [L.at(0.0, j / 8, 1) for j in range(9)]
    verts = [(x + a, y0 + b, z + s * c) for a, b, c in ring for s in (-1, 1)]
    surf(CLOTH, verts, [(2 * j, 2 * j + 1, 2 * j + 3, 2 * j + 2) for j in range(8)], lambda c: (-1, 0, 0), colors=[(0.025, 0.07, 0.14, 0.5)] * len(verts))
    deck, verts = 1.28, []
    for i in range(15):
        u = 0.005 + 0.97 * i / 14
        v = next((k / 60 for k in range(60) if L.at(u, k / 60, 1)[1] >= deck), 0.98)
        px, _, pz = L.at(u, v, 1)
        verts += [(x + px, y0 + deck + 0.12 * max(0.0, u - 0.6), z - pz), (x + px, y0 + deck + 0.12 * max(0.0, u - 0.6), z + pz)]
    surf("timber_weathered", verts, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(14)], lambda c: (0, 1, 0))
    d = y0 + deck
    # The wheelhouse, forward of midships, its mast and lights.
    wx0, wx1, w = x + 0.7, x + 2.35, 0.82
    deco(wx0, wx1, d, d + 1.0, z - w, z + w, "paint_cream")
    deco(wx0 + 0.04, wx1 - 0.04, d + 1.0, d + 1.62, z - w + 0.04, z + w - 0.04, "glass_tint")
    for px in (wx0, (wx0 + wx1) / 2 - 0.03, wx1 - 0.07):
        for pz in (z - w, z + w - 0.07):
            deco(px, px + 0.07, d + 0.98, d + 1.66, pz, pz + 0.07, "paint_cream")
    for pz in (z - 0.28, z + 0.24):
        deco(wx1 - 0.07, wx1, d + 0.98, d + 1.66, pz, pz + 0.05, "paint_cream")
    deco(wx0 - 0.12, wx1 + 0.2, d + 1.62, d + 1.7, z - w - 0.1, z + w + 0.1, "paint_white", bevel=0.02)
    deco(wx0 - 0.015, wx0, d + 0.1, d + 1.55, z - 0.3, z + 0.32, "paint_black")
    for s in (-1, 1):
        text("SULA", x + 3.05, y0 + 1.73, z + s * (abs(L.at(0.855, 0.9, 1)[2]) + 0.03), 0.0 if s > 0 else PI, 0.24, "paint_white", depth=0.01)
    tube([(x + 1.2, d + 1.7, z), (x + 1.2, d + 3.9, z)], 0.04, "paint_white", sides=8, detail=False)
    tube([(x + 1.2, d + 3.0, z - 0.6), (x + 1.2, d + 3.0, z + 0.6)], 0.022, "paint_white", sides=6)
    for e in ((x + 4.1, d + 0.75, z), (x - 4.1, d + 0.6, z - 0.9), (x - 4.1, d + 0.6, z + 0.9)):
        tube([(x + 1.2, d + 3.8, z), e], 0.008, "steel_galv", sides=4, detail=False)
    lathe(x + 1.2, z, [(0.05, d + 3.9), (0.06, d + 4.02), (0.0, d + 4.06)], "paint_red", sides=8)
    tube([(x + 0.95, d + 1.7, z + 0.5), (x + 0.95, d + 2.25, z + 0.5), (x + 0.75, d + 2.35, z + 0.5)], 0.05, "rust_heavy", sides=8)
    # Pots two high aft, the hauler, a coil, a fish box.
    for i in range(7):
        px, pz = x - 3.3 + 0.78 * (i % 4 if i < 4 else i - 4 + 0.4), z - 0.45 + 0.1 * (i % 2)
        pot(px, d + (0.02 if i < 4 else 0.44), pz, rng.uniform(-0.1, 0.1))
    tube([(x + 0.2, d, z + 0.85), (x + 0.2, d + 1.15, z + 0.85), (x + 0.2, d + 1.3, z + 1.25)], 0.05, "paint_grey", sides=8)
    tube([(x + 0.14, d + 1.18, z + 1.2), (x + 0.26, d + 1.18, z + 1.2)], 0.2, "rust_heavy", sides=14)
    coil(x - 0.4, d, z + 0.55, 0.26, seed=6)
    for px in (-3.0, -0.6, 2.0):  # tyres on her quay side
        a = L.at((px + 4.3) / 8.6, 0.9, 1)
        c, yy, zz = x + px, y0 + 1.25, z + a[2] + 0.12
        tube([(c + 0.24 * math.cos(t), yy + 0.24 * math.sin(t), zz) for t in (2 * PI * k / 14 for k in range(15))], 0.085, "rubber", sides=8, detail=False)
        tube([(c, yy + 0.25, zz), (c, y0 + a[1] + 0.25, zz - 0.1)], 0.01, ROPE, sides=4)


def pot(x, y, z, yaw=0.0, l=0.66, w=0.46, h=0.4):
    """A creel: a slatted base, three hoops, net and rope over them."""
    at = Local(x, y, z, yaw)
    at.box(-l / 2, l / 2, 0.0, 0.03, -w / 2, w / 2, "timber_weathered", True)
    arc = [(math.cos(t) * w / 2, 0.03 + math.sin(t) * h * 0.92) for t in (PI * k / 7 for k in range(8))]
    for px in (-l / 2 + 0.02, 0.0, l / 2 - 0.02):
        tube([at((px, b, a)) for a, b in arc], 0.012, "paint_black", sides=5)
    verts = [at((px, b * 0.98, a * 0.98)) for px in (-l / 2, l / 2) for a, b in arc]
    for s in (1, -1):
        surf(CLOTH, verts, [(k, k + 1, k + 9, k + 8) for k in range(7) if k % 3 or s > 0], lambda c, s=s: (s * (c[0] - x), s * 0.5 * (c[1] - y), s * (c[2] - z)),
             colors=[(0.012 + 0.014 * (k % 2), 0.026 + 0.03 * (k % 2), 0.024 + 0.02 * (k % 2), 1.0) for k in range(16)])


# --- The pier head ----------------------------------------------------------------------------
def pier_head():
    sea_wall()
    light_tower()
    ice_plant()
    # Raking dolphins off the end, tarred, their bands rusted through.
    for x, z, h in ((-8.6, -38.6, 1.5), (4.9, -39.0, 1.1)):
        for k, (dx, dz) in enumerate(((0.0, 0.0), (0.75, 0.25), (0.3, 0.8))):
            tube([(x + dx * 1.7, SEA - 1.5, z - dz * 1.4 + 0.4), (x + dx * 0.7, h - 0.25 * k, z - dz * 0.4)], 0.19, "timber_tarred", sides=10, detail=False)
        tube([(x - 0.15, h - 0.75, z + 0.1), (x + 0.75, h - 0.75, z - 0.05), (x + 0.45, h - 0.75, z - 0.55), (x - 0.15, h - 0.75, z + 0.1)], 0.045, "rust_heavy", sides=6, detail=False)
    # A row of older piles where the first pier stood.
    rng = random.Random(9)
    for i in range(7):
        x = -12.2 + i * 1.5 + rng.uniform(-0.2, 0.2)
        if abs(x + 8) > 1.4:
            tube([(x, SEA - 1, -37.5), (x + rng.uniform(-0.1, 0.1), rng.uniform(-1.2, -0.2), -37.5 + rng.uniform(-0.1, 0.1))], 0.15, "timber_tarred", sides=9, detail=False)


def sea_wall():
    """Rubble granite under a rounded coping, breached on the light's east side."""
    rng = random.Random(23)
    spans = [(-13.0, -0.1), (2.3, 9.55)]
    for s0, s1 in spans:
        deco(s0, s1, -0.2, 0.74, -36.5, -36.06, "concrete_wall")
        for row in range(2):
            a = s0 - (0.4 if row else 0.0)
            while a < s1:
                b = a + rng.uniform(0.6, 1.15)
                p, q = max(a, s0), min(b, s1)
                if q - p > 0.06:
                    deco(p + 0.008, q - 0.008, 0.006 + row * 0.37, 0.362 + row * 0.38, -36.55, -36.0 - rng.uniform(0.0, 0.025), GRANITE, bevel=0.035)
                a = b
        a = s0
        while a < s1 - 0.05:
            b = min(s1, a + rng.uniform(1.0, 1.4))
            dy = rng.uniform(-0.015, 0.015)
            PARTS.append({"kind": "hull", "look": GRANITE, "points": [
                (xx, y + dy, z) for xx in (a + 0.006, b - 0.006)
                for y, z in ((0.74, -36.62), (0.74, -35.95), (0.86, -36.62), (0.86, -35.95), (0.95, -36.5), (0.95, -36.07))]})
            a = b
    # Broken ends step down to the breach; stones from it lie where they fell.
    for x, w, h in ((-0.05, 0.55, 0.4), (1.85, 0.45, 0.42), (0.5, 0.3, 0.12)):
        deco(x, x + w, -0.2, h, -36.52, -36.03, GRANITE, bevel=0.05)
    # Its return on the west, lower, with a rail: the quay is three metres further in.
    deco(-13.55, -13.0, -0.35, 0.3, -36.55, -33.0, GRANITE, bevel=0.04)
    deco(-13.55, -13.0, SEA - 1.0, -0.3, -36.5, -33.6, "concrete_wall")
    for z in (-36.2, -35.2, -34.2, -33.25):
        tube([(-13.28, 0.3, z), (-13.28, 1.2, z)], 0.026, "steel_galv", sides=6, detail=False)
    for y in (0.75, 1.2):
        tube([(-13.28, y, -36.2), (-13.28, y, -33.25)], 0.024, "steel_galv", sides=6, detail=False)
    # A step along the wall for hauling lines and watching boats in.
    clip(3.6, 8.9, STREET, 0.32, -36.0, -35.35, sight=False)
    a = 3.6
    while a < 8.9 - 0.05:
        b = min(8.9, a + rng.uniform(0.9, 1.3))
        deco(a + 0.005, b - 0.005, -0.05, 0.32 + rng.uniform(-0.012, 0.008), -36.02, -35.35, GRANITE, bevel=0.03)
        a = b
    for x in (-10.9, 7.2):
        bollard(x, -35.4 if x < 0 else -35.68, y=0.0 if x < 0 else 0.32, s=0.9)
    blocker(-11.12, -10.68, STREET, 0.6, -35.62, -35.18)
    blocker(6.98, 7.42, 0.32, 0.9, -35.9, -35.46)


def light_tower():
    """The harbour light: a square keeper's base, a white shaft with a red
    band, an iron gallery, and the lens still burning. It stands on the sea
    wall, clear of the way along the pier head."""
    x0, x1, z0, z1 = -3.0, 0.0, -35.9, -33.3
    cx, cz = -1.5, -34.6
    # Two steps round its three landward sides.
    for k, (d, y) in enumerate(((0.95, 0.15), (0.5, 0.3))):
        back = -35.98
        clip(x0 - d, x1 + d, STREET, y, back, z1 + d, sight=False)
        for a0, a1, b0, b1 in ((x0 - d, x1 + d, z1 + d - 0.5, z1 + d), (x0 - d, x0 - d + 0.5, back, z1 + d - 0.5), (x1 + d - 0.5, x1 + d, back, z1 + d - 0.5)):
            along = a1 - a0 > b1 - b0
            n = round(max(a1 - a0, b1 - b0) / 1.1)
            for i in range(n):
                u, v = i / n, (i + 1) / n
                q = (a0 + (a1 - a0) * u + 0.004, a0 + (a1 - a0) * v - 0.004, b0, b1) if along else (a0, a1, b0 + (b1 - b0) * u + 0.004, b0 + (b1 - b0) * v - 0.004)
                deco(q[0], q[1], -0.05, y, q[2], q[3], GRANITE, bevel=0.02)
    clip(x0, x1, STREET, 3.3, z0, z1)
    deco(x0 + 0.06, x1 - 0.06, STREET, 3.0, z0 + 0.06, z1 - 0.06, "render_white")
    deco(x0, x1, STREET, 0.85, z0, z1, GRANITE, bevel=0.04)
    deco(x0 - 0.06, x1 + 0.06, 2.95, 3.12, z0 - 0.06, z1 + 0.06, GRANITE, bevel=0.03)
    PARTS.append({"kind": "hull", "look": GRANITE, "points": [(x, 3.12, z) for x in (x0, x1) for z in (z0, z1)] +
                  [(cx + 1.32 * math.cos(PI * (k + 0.5) / 4), 3.5, cz + 1.32 * math.sin(PI * (k + 0.5) / 4)) for k in range(8)]})
    # Its door toward the office, a small light either side, the date over it.
    s, e, w, n = Face("x", z1 - 0.06, 1), Face("z", x1 - 0.06, 1), Face("z", x0 + 0.06, -1), Face("x", z0 + 0.06, -1)
    for a in (-2.12, -1.0):
        s.box(a, a + 0.12, 0.3, 2.35, -0.01, 0.1, GRANITE, bevel=0.015, detail=False)
    s.box(-2.2, -0.8, 2.35, 2.62, -0.01, 0.13, GRANITE, bevel=0.02, detail=False)
    s.text("1894", -1.5, 2.41, 0.132, 0.17, "paint_black", depth=0.006)
    s.boarded_door(-2.0, -1.0, 0.32, 2.35, d=0.0, look="timber_painted_red", ledges=IRON)
    s.box(-1.12, -1.04, 1.25, 1.4, 0.035, 0.08, "paint_black")
    s.box(-2.12, -0.88, 0.3, 0.42, 0.0, 0.3, GRANITE, bevel=0.02)
    for f, c in ((e, -34.6), (w, -34.3)):
        f.box(c - 0.3, c + 0.3, 1.45, 2.25, -0.01, 0.006, "glass_tint", detail=False)
        for b in ((c - 0.42, c - 0.3, 1.35, 2.37), (c + 0.3, c + 0.42, 1.35, 2.37), (c - 0.3, c + 0.3, 2.25, 2.37)):
            f.box(*b, -0.01, 0.05, GRANITE, bevel=0.01)
        f.sill(c - 0.36, c + 0.36, 1.42, GRANITE)
        f.box(c - 0.015, c + 0.015, 1.45, 2.25, 0.0, 0.03, "timber_painted_white")
        f.box(c - 0.3, c + 0.3, 1.84, 1.87, 0.0, 0.03, "timber_painted_white")
    for f, a, y, ra, ry, k in ((e, -35.4, 1.5, 0.4, 0.5, 1), (w, -35.2, 2.3, 0.4, 0.45, 2), (s, -0.55, 1.6, 0.35, 0.6, 3), (n, -2.0, 1.6, 0.6, 0.7, 4), (w, -33.8, 1.2, 0.3, 0.25, 5)):
        fallen(f, a, y, ra, ry, k + 100)
    # The shaft tapers; the band is a repaint, and faded.
    round_solid(cx, cz, 1.3, 3.3, 7.5, surface="concrete", sides=12)
    prof = [(1.31, 3.3), (1.24, 4.0), (1.18, 4.7), (1.17, 4.72), (1.09, 5.7), (1.08, 5.72), (1.0, 6.7), (0.96, 7.2)]
    n_ = 24
    verts = [(cx + r * math.cos(2 * PI * k / n_), y, cz + r * math.sin(2 * PI * k / n_)) for r, y in prof for k in range(n_)]
    faces = [(j * n_ + k, j * n_ + (k + 1) % n_, (j + 1) * n_ + (k + 1) % n_, (j + 1) * n_ + k) for j in range(len(prof) - 1) for k in range(n_)]
    mix = []
    for x, y, z in verts:
        red = 4.71 < y < 5.71
        g = noise1(x * 2.1 + z * 1.7, 3) * 0.3 + 0.1 * noise1(y * 3, 2)
        mix.append((0.36, 0.022, 0.016, 0.95 - 0.35 * g, 0.9) if red else (0.22, 0.21, 0.16, g * 0.5 * (1.4 if y > 6.6 or y < 4.1 else 0.7), 1.0))
    surf("render_white", verts, faces, lambda c: (c[0] - cx, 0.1, c[2] - cz), mix=mix, smooth=True)
    for t, y in ((PI / 2, 4.15), (PI / 2 - 0.9, 6.0), (PI + 0.5, 5.9), (0.2, 4.3)):
        r = 1.3 - (y - 3.5) * 0.095
        px, pz, c, s_ = cx + r * math.cos(t), cz + r * math.sin(t), math.cos(t), math.sin(t)
        for (u0, u1, v0, v1, o0, o1, look) in ((-0.2, 0.2, 0.0, 0.72, -0.12, 0.03, GRANITE), (-0.12, 0.12, 0.08, 0.62, 0.0, 0.045, "paint_black"), (-0.012, 0.012, 0.08, 0.62, 0.04, 0.055, "timber_painted_white"), (-0.12, 0.12, 0.34, 0.365, 0.04, 0.055, "timber_painted_white")):
            PARTS.append({"kind": "hull", "look": look, "detail": True, "points": [
                (px + c * o - s_ * u, y + v - 0.0, pz + s_ * o + c * u) for u in (u0, u1) for v in (v0, v1) for o in (o0, o1)]})
    # Gallery: a stone corbel, iron plates, stanchions and two rails; a fog horn.
    lathe(cx, cz, [(0.95, 7.05), (1.02, 7.15), (1.02, 7.25), (1.25, 7.42), (1.5, 7.5), (1.5, 7.62), (0.7, 7.63)], GRANITE, sides=24)
    for k in range(12):
        t = 2 * PI * k / 12
        tube([(cx + 1.43 * math.cos(t), 7.6, cz + 1.43 * math.sin(t)), (cx + 1.46 * math.cos(t), 8.55, cz + 1.46 * math.sin(t))], 0.02, "paint_red", sides=6, detail=False)
    for y, r in ((8.55, 0.024), (8.25, 0.014), (7.95, 0.014)):
        tube([(cx + 1.455 * math.cos(2 * PI * k / 24), y, cz + 1.455 * math.sin(2 * PI * k / 24)) for k in range(25)], r, "paint_red", sides=5, detail=False)
    lathe(cx, cz, [(0.86, 7.62), (0.86, 8.1), (0.9, 8.12), (0.9, 8.18), (0.84, 8.2)], "paint_red", sides=16)
    lathe(cx, cz, [(0.82, 8.18), (0.82, 9.35)], "glass_clear", sides=12)
    for k in range(12):
        t = 2 * PI * k / 12
        tube([(cx + 0.83 * math.cos(t), 8.15, cz + 0.83 * math.sin(t)), (cx + 0.83 * math.cos(t), 9.38, cz + 0.83 * math.sin(t))], 0.02, "paint_red", sides=5, detail=False)
    tube([(cx + 0.83 * math.cos(2 * PI * k / 12), 8.78, cz + 0.83 * math.sin(2 * PI * k / 12)) for k in range(13)], 0.015, "paint_red", sides=5, detail=False)
    lens = [(0.2, 8.25), (0.34, 8.36), (0.32, 8.4), (0.42, 8.5), (0.4, 8.54), (0.46, 8.66), (0.47, 8.8), (0.46, 8.94), (0.4, 9.04), (0.42, 9.08), (0.32, 9.18), (0.34, 9.22), (0.2, 9.32)]
    lathe(cx, cz, lens, "glass_clear", sides=20, smooth=False)
    lathe(cx, cz, [(0.05, 8.5), (0.15, 8.62), (0.17, 8.8), (0.15, 8.97), (0.05, 9.08)], "lamp_warm", sides=10)
    lathe(cx, cz, [(0.98, 9.32), (0.98, 9.42), (0.88, 9.5), (0.7, 9.78), (0.4, 9.98), (0.16, 10.06), (0.14, 10.2), (0.2, 10.28), (0.14, 10.4), (0.0, 10.44)], "paint_red", sides=20)
    tube([(cx, 10.4, cz), (cx, 11.4, cz)], 0.018, IRON, sides=6, detail=False)
    tube([(cx - 0.4, 11.05, cz - 0.15), (cx + 0.4, 11.05, cz + 0.15)], 0.012, IRON, sides=5, detail=False)
    PARTS.append({"kind": "hull", "look": IRON, "points": [(cx + u * 0.94, y, cz + u * 0.35 + d) for u, y in ((0.05, 11.3), (0.5, 11.2), (0.5, 11.42), (0.62, 11.31)) for d in (-0.006, 0.006)]})
    # The horn, the lamp lead and an iron ladder up the seaward side.
    tube([(cx + 0.9, 7.9, cz - 0.4), (cx + 1.3, 7.95, cz - 0.62)], 0.07, "paint_grey", sides=10, detail=False)
    for k in range(4):
        tube([(cx + 1.3 + k * 0.09, 7.95 + k * 0.012, cz - 0.62 - k * 0.05), (cx + 1.39 + k * 0.09, 7.962 + k * 0.012, cz - 0.67 - k * 0.05)], 0.08 + k * 0.045, "paint_grey", sides=12)
    tube([(cx - 1.02, 7.3, cz + 0.35), (cx - 1.12, 5.6, cz + 0.4), (cx - 1.3, 3.55, cz + 0.4), (x0 + 0.04, 3.1, cz + 0.95), (x0 + 0.04, 0.3, cz + 0.95)], 0.016, "rubber", sides=6)


def ice_plant():
    """The ice plant's tower: red boarding on a concrete stage that bridges
    the way from the quay to the passage, its engine room to the east; the crusher under the gable, the chute over the berth."""
    x0, x1, z0, z1, zo, xo, top = -14.0, -9.0, -29.5, -26.0, -28.0, -10.0, 7.2
    # It stands round the corner of the harbour office, whose room it must not enter.
    nose, core, under = -12.6, -11.5, 2.75
    clip(nose, x1, STREET, under, z0, zo, "concrete")
    clip(core, xo, STREET, under, zo, z1, "concrete")
    clip(x0, x1, under, top, z0, zo, "concrete")
    clip(x0, xo, under, top, zo, z1, "concrete")
    deco(x0 - 0.06, core + 0.05, -0.1, 0.012, zo - 0.05, z1 + 0.06, "quay_concrete", faces="top")
    deco(x0 - 0.06, nose + 0.05, -0.1, 0.012, z0 - 0.06, zo - 0.05, "quay_concrete", faces="top")
    # The stage hangs out west of the engine room on deep joists.
    deco(x0, core, under, 3.0, z0, z1, "concrete_wall")
    for k in range(4):
        z = z0 + 0.95 + k * 0.72
        deco(x0 + 0.03, core, under - 0.13, under + 0.01, z - 0.09, z + 0.09, "concrete_wall", bevel=0.01, detail=False)
    lamp_shade(-13.3, 2.3, -27.3, under, 0.17)
    light(-13.3, 2.24, -27.3, 1.5, (1.0, 0.84, 0.62), 6.5, kind="spot", angle=66.0, size=0.2)
    for a0, a1, b0, b1 in ((nose, x1, z0, zo - 0.001), (core, xo - 0.001, zo - 0.002, z1)):
        deco(a0, a1, STREET, 2.7, b0, b1, "concrete_wall")
        deco(a0 - 0.05, a1 + (0.05 if a1 > -9.5 else 0.0), STREET, 0.3, b0 - (0.05 if b0 < -29 else 0.0), b1 + (0.05 if b1 > -27 else 0.0), "concrete_wall", bevel=0.03)
    faces = {"N": Face("x", z0, -1), "W": Face("z", x0, -1), "S": Face("x", z1, 1), "E": Face("z", x1, 1)}
    spans = {"N": (x0, x1), "W": (z0, z1), "S": (x0, xo), "E": (z0, zo)}
    deco(x0, x1, 3.0, top, z0, zo - 0.001, "cladding_oxide")
    deco(x0, xo - 0.001, 3.0, top, zo - 0.002, z1, "cladding_oxide")
    for k, f in faces.items():
        a0, a1 = spans[k]
        f.box(a0 - 0.06, a1 + 0.06, 2.72, 3.02, -0.02, 0.09, "concrete_wall", bevel=0.01, detail=False)
        f.box(a0 - 0.03, a1 + 0.03, 7.05, 7.22, -0.02, 0.07, "timber_painted_white", bevel=0.01, detail=False)
        for a in (a0, a1):
            f.box(a - 0.07, a + 0.07, 3.0, 7.1, -0.02, 0.05, "timber_painted_white", detail=False)
    # Gable roof along x, and the crusher's lantern on it.
    zm, rz0, rz1, ridge = -27.75, z0 - 0.35, z1 + 0.35, 8.75
    for s, foot in ((-1, rz0), (1, rz1)):
        PARTS.append({"kind": "hull", "look": "roof_sheet", "points": [(x, y, z) for x in (x0 - 0.3, x1 + 0.3) for y, z in ((7.12, foot), (ridge, zm), (ridge + 0.06, zm), (7.18, foot))]})
    for x in (x0, x1 - 0.12):
        PARTS.append({"kind": "hull", "look": "cladding_oxide", "points": [(xx, y, z) for xx in (x, x + 0.12) for y, z in ((7.2, z0), (7.2, z1), (ridge - 0.04, zm))]})
        for s, foot in ((-1, rz0), (1, rz1)):
            xx = x - 0.3 if x < -12 else x + 0.36
            PARTS.append({"kind": "hull", "look": "timber_painted_white", "points": [(q, y, z) for q in (xx, xx + 0.05) for y, z in ((7.0, foot), (ridge - 0.12, zm), (ridge + 0.08, zm), (7.2, foot))]})
    COLLIDERS.append(("convex", "metal", [(x, y, z) for x in (x0, x1) for y, z in ((7.2, z0), (7.2, z1), (ridge, zm))]))
    deco(-12.3, -11.0, 8.3, 9.5, zm - 0.6, zm + 0.6, "cladding_oxide")
    PARTS.append({"kind": "hull", "look": "roof_sheet", "points": [(x, y, z) for x in (-12.5, -10.8) for y, z in ((9.45, zm - 0.8), (9.95, zm), (9.45, zm + 0.8), (9.5, zm - 0.8), (10.0, zm), (9.5, zm + 0.8))]})
    for k in range(6):
        deco(-12.1, -11.2, 8.75 + k * 0.1, 8.8 + k * 0.1, zm - 0.63, zm - 0.6, "paint_black", detail=True)
        deco(-12.1, -11.2, 8.75 + k * 0.1, 8.8 + k * 0.1, zm + 0.6, zm + 0.63, "paint_black", detail=True)
    n, w, s, e = faces["N"], faces["W"], faces["S"], faces["E"]
    n.text("ICE", -12.9, 5.3, 0.02, 1.25, "paint_white", depth=0.03)
    s.text("ICE", -12.0, 5.4, 0.02, 1.1, "paint_white", depth=0.03)
    # The hatch the chute leaves by, its trough, slings and struts.
    n.box(-11.55, -10.25, 4.5, 6.3, -0.02, 0.03, "paint_black", detail=False)
    for b in ((-11.7, -11.55, 4.4, 6.45), (-10.25, -10.1, 4.4, 6.45), (-11.7, -10.1, 6.3, 6.45)):
        n.box(*b, -0.02, 0.09, "timber_painted_white", bevel=0.01, detail=False)
    a, b, cx = (4.75, -29.5), (3.0, -37.3), -10.9
    beam((cx, a[0], a[1]), (cx, b[0], b[1]), 0.8, 0.05, "steel_galv")
    for s_ in (-1, 1):
        beam((cx + s_ * 0.41, a[0] + 0.2, a[1]), (cx + s_ * 0.41, b[0] + 0.2, b[1]), 0.04, 0.42, "steel_galv")
        beam((cx + s_ * 0.44, a[0] + 0.41, a[1]), (cx + s_ * 0.44, b[0] + 0.41, b[1]), 0.09, 0.05, "rust_heavy")
        for t, y in ((0.45, 6.9), (0.92, 6.95)):
            tube([(cx + s_ * 0.35, y, -29.5), (cx + s_ * 0.44, a[0] + (b[0] - a[0]) * t + 0.42, a[1] + (b[1] - a[1]) * t)], 0.014, "paint_black", sides=5, detail=False)
        beam((cx + s_ * 0.38, 2.9, -29.5), (cx + s_ * 0.38, a[0] + (b[0] - a[0]) * 0.3 - 0.05, a[1] + (b[1] - a[1]) * 0.3), 0.09, 0.09, "rust_heavy")
    for k in range(8):
        t = (k + 0.5) / 8
        y, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        deco(cx - 0.47, cx + 0.47, y - 0.09, y - 0.03, z - 0.035, z + 0.035, "rust_heavy", detail=True)
    PARTS.append({"kind": "hull", "look": "rubber", "points": [(cx + u, y, z) for u in (-0.36, 0.36) for y, z in ((3.02, -37.25), (3.32, -37.25), (1.9, -37.75), (2.0, -37.95))]})
    # A door on the quay, the ammonia pipes, a window, the conveyor from the ice house.
    n.box(-10.75, -9.75, 0.0, 2.1, 0.0, 0.012, "paint_black", detail=False)
    n.boarded_door(-10.74, -9.76, 0.02, 2.08, d=0.012, look="timber_painted_green")
    n.box(-10.85, -9.65, 2.1, 2.22, 0.0, 0.12, "concrete_wall", bevel=0.01)
    inner, end = Face("z", core, -1), Face("z", nose, -1)
    end.box(-29.4, -28.1, 1.52, 1.88, 0.0, 0.02, "timber_painted_white", bevel=0.006, detail=False)
    end.text("NO SMOKING", -28.75, 1.63, 0.022, 0.19, "timber_painted_red", depth=0.004)
    e.box(-29.1, -28.35, 3.6, 4.9, -0.01, 0.015, "glass_tint", detail=False)
    for b in ((-29.2, -29.1, 3.5, 5.0), (-28.35, -28.25, 3.5, 5.0), (-29.1, -28.35, 4.9, 5.0), (-29.2, -28.25, 3.42, 3.5), (-28.74, -28.7, 3.6, 4.9)):
        e.box(*b, -0.01, 0.06, "timber_painted_white")
    for k in range(3):
        y, d = 2.08 + k * 0.17, 0.12 + 0.02 * k
        inner.tube([(-26.4 - 0.25 * k, 0.0, d), (-26.4 - 0.25 * k, y, d), (-28.0, y, d)], 0.045, ("paint_yellow", "steel_galv", "steel_galv")[k], sides=8, detail=False)
    s.box(-11.35, -10.15, 0.9, 2.2, 0.0, 0.03, "paint_grey", detail=False)
    for k in range(9):
        s.box(-11.29, -10.21, 0.98 + k * 0.13, 1.05 + k * 0.13, 0.03, 0.06, "paint_grey")
    solid(-15.0, -14.0, 3.5, 5.0, -27.3, -26.1, "corrugated_rusty", "metal")
    deco(-15.02, -13.98, 5.0, 5.08, -27.4, -26.0, "roof_sheet")


# --- The freight quay ----------------------------------------------------------------------------
def rubble_bank(x0, x1, edge, reach, seed, top=0.1, step=0.28):
    """Where the edge has gone: broken rock from the quay's lip down into the water."""
    nx, nz = round((x1 - x0) / step), round(reach / step)
    verts, mix = [], []
    for i in range(nx + 1):
        for k in range(nz + 1):
            u, v = i / nx, k / nz
            x, z = x0 + (x1 - x0) * u, edge - reach * v
            side = min(1.0, 5 * u, 5 * (1 - u))
            n = noise1(x * 1.1 + 0.8 * noise1(z * 1.3, seed), seed) + noise1(z * 1.4 + x * 0.6, seed + 2) + 0.7 * noise1(x * 2.9 - z * 2.3, seed + 4) - 1.35
            y = (top - 0.12) * (1 - v) - (2.9 * max(0.0, v - 0.16)) + 0.36 * n * min(1.0, 4 * v + 0.15)
            verts.append((x + 0.08 * n, y - (1 - side) * (0.35 + 1.4 * v), z))
            mix.append((0.07, 0.08, 0.05, min(0.6, max(0.0, -0.9 - y) * 0.6), 0.75))
    faces = []
    for i in range(nx):
        for k in range(nz):
            q = (i * (nz + 1) + k, i * (nz + 1) + k + 1, (i + 1) * (nz + 1) + k + 1, (i + 1) * (nz + 1) + k)
            faces += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    surf("rock_rubble", verts, faces, lambda c: (0, 1, -0.2), mix=mix)


def freight_quay():
    # The pier's flank, stacked with boxes that close its corner: two along the
    # sea wall, two short ones at the turn onto the freight quay.
    deco(13.0, 15.95, SEA - 1.0, STREET, -36.6, -31.0, "concrete_wall")
    coping("z", -36.6, -31.0, 15.55, 15.95, look="concrete_wall", top=0.06, seed=5)
    for x, z, yaw, base, colour, doors, mark, number, seed, look, length in (
            (12.85, -34.74, PI / 2 + 0.004, STREET, "paint_navy", "shut", "CORMORANT", "CMRU 330 918 5", 31, "paint_white", 6.06),
            (12.7, -34.78, PI / 2 - 0.02, HEIGHT, "paint_yellow", "shut", "GREYLAG", "GLGU 077 341 6", 33, "paint_navy", 6.06),
            (14.24, -31.98, 0.0, STREET, "paint_oxide", "shut", "TERN & CO", "TRNU 512 007 1", 32, "paint_white", 2.99),
            (14.3, -32.0, 0.05, HEIGHT, "paint_teal", "shut", "PELAGIC", "PLGU 640 182 9", 34, "paint_white", 2.99)):
        container(x, z, yaw, colour, base=base, doors=doors, mark=mark, number=number, seed=seed, text_look=look, length=length)
    # The kerb beam: cast in lengths, striped once, missing where the edge went.
    rng = random.Random(7)
    x = 23.3
    while x < 41.4:
        b = x + 2.4
        if not 26.6 < (x + b) / 2 < 31.6:
            deco(x + 0.01, b - 0.01, -0.3, 0.27, -31.42, -31.02, "concrete_wall", bevel=0.04)
            for k in range(6):
                p = x + 0.05 + k * 0.4
                if rng.random() < 0.8:
                    PARTS.append({"kind": "hull", "look": "paint_yellow" if k % 2 else "paint_black", "points": [
                        (p + u, y, z) for u in (0.0, 0.38) for y, z in ((0.02, -31.018), (0.24, -31.018), (0.272, -31.05), (0.273, -31.38))]})
            for c in (x + 0.7, x + 1.7):
                tube([(c + 0.33 * math.cos(t), -0.55 + 0.33 * math.sin(t), -31.75) for t in (2 * PI * k / 14 for k in range(15))], 0.115, "rubber", sides=8, detail=False)
                tube([(c, -0.2, -31.75), (c, 0.2, -31.44)], 0.012, "rust_heavy", sides=5)
        x = b
    for x in (25.4, 34.6):  # horned bollards on their plates
        deco(x - 0.35, x + 0.35, 0.27, 0.31, -31.42, -31.06, "rust_heavy")
        lathe(x, -31.24, [(0.17, 0.3), (0.14, 0.36), (0.13, 0.7), (0.17, 0.74), (0.0, 0.78)], "paint_yellow", sides=14)
        tube([(x - 0.33, 0.68, -31.24), (x + 0.33, 0.68, -31.24)], 0.06, "paint_yellow", sides=10)
    ladder_down(24.1, -31.35, False)
    rails()
    rubble_bank(15.95, 23.4, -30.95, 4.6, 3.0)
    rubble_bank(26.4, 32.0, -30.95, 4.2, 8.0, top=0.16)
    broken_edge()
    reach_stacker()
    container(17.4, -39.6, 1.25, "paint_orange", base=SEA - 1.55, doors="shut", mark="NORDHAV", number="NHVU 226 940 8", seed=36, collide=False)
    # The quay's end: a refrigerated box, its machinery to the sea.
    container(36.5, -28.15, 0.0, "paint_white", mark="NORDHAV", number="NHVU 881 004 3", seed=35, length=5.7, text_look="paint_navy")
    at = Local(36.5, 0.0, -28.15, 0.0)
    at.box(-1.0, 1.0, 0.25, 2.4, -2.9, -2.84, "paint_grey")
    for x in (-0.5, 0.5):
        tube([at((x, 1.75, -2.9)), at((x, 1.75, -2.95))], 0.33, "paint_black", sides=18, detail=False)
    at.box(-0.9, 0.9, 0.35, 1.1, -2.93, -2.9, "paint_black")


def rails():
    """The gantry's track: let into the quay, cut by the shells."""
    for z, cuts in ((-30.45, [(26.9, 30.6)]), (-27.0, [(33.1, 35.3)])):
        a0 = 21.2 if z < -30 else 15.6
        spans = [(a0, 34.8)]
        for c0, c1 in cuts:
            spans = [q for s0, s1 in spans for q in ((s0, min(s1, c0)), (max(s0, c1), s1)) if q[1] - q[0] > 0.1]
        for s0, s1 in spans:
            deco(s0, s1, STREET, 0.007, z - 0.2, z + 0.2, "asphalt_worn", faces="top")
            deco(s0, s1, STREET, 0.024, z - 0.035, z + 0.035, "rust_heavy")
            deco(s0, s1, STREET, 0.017, z + 0.1, z + 0.14, "rust_heavy")
        # The buffer at its end.
        PARTS.append({"kind": "hull", "look": "paint_yellow", "points": [(x, y, zz) for zz in (z - 0.13, z + 0.13) for x, y in ((34.7, 0.0), (35.2, 0.0), (35.15, 0.55), (34.9, 0.55))]})
    blocker(34.7, 35.2, STREET, 0.55, -27.13, -26.87)
    blocker(34.7, 35.2, STREET, 0.55, -30.58, -30.32)
    # An end torn up and bent.
    tube([(26.9, 0.0, -30.45), (27.3, 0.1, -30.5), (27.75, 0.42, -30.68), (28.0, 0.95, -30.95)], 0.045, "rust_heavy", sides=6, detail=False)


def broken_edge():
    """One bay of the quay heaved up by the hit: a slab to walk up, reinforcement
    bared along its broken side, the rest gone into the water."""
    x0, x1, zf, ze, h = 27.0, 30.3, -29.25, -31.0, 0.52
    lift = lambda x: h - 0.06 * (x - x0) / (x1 - x0)  # noqa: E731
    COLLIDERS.append(("convex", "concrete", [(x, y, z) for x in (x0, x1) for y, z in ((0.0, zf), (lift(x), ze), (0.0, ze))]))
    n, m, verts, mix = 14, 8, [], []
    rng = random.Random(14)
    lip = [ze - 0.35 - 0.5 * noise1(i * 0.8, 5) - 0.25 * rng.random() for i in range(n + 1)]
    for i in range(n + 1):
        for k in range(m + 1):
            x, z = x0 + (x1 - x0) * i / n, zf + (lip[i] - zf) * k / m
            t = (zf - z) / (zf - ze)
            verts.append((x, lift(x) * t + 0.008, z))
            mix.append((0.2, 0.19, 0.17, 0.4 * noise1(x * 1.7 + z, 3), 1.0))
    surf("quay_concrete", verts, [(i * (m + 1) + k, i * (m + 1) + k + 1, (i + 1) * (m + 1) + k + 1, (i + 1) * (m + 1) + k) for i in range(n) for k in range(m)], lambda c: (0, 1, 0), mix=mix)
    for x, s in ((x0, -1), (x1, 1)):  # its broken sides
        q = [(zf, 0.0), (ze, lift(x)), (lip[0 if s < 0 else n], lift(x) * 1.25)]
        verts = [(x, y + 0.008, z) for z, y in q] + [(x + s * 0.05, -0.02, z) for z, _ in q]
        surf("rock_rubble", verts, [(0, 1, 4, 3), (1, 2, 5, 4)], lambda c, s=s: (s, 0.1, 0))
    verts = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        y = lift(x) * (zf - lip[i]) / (zf - ze)
        verts += [(x, y + 0.008, lip[i]), (x, y - 0.4, lip[i] + 0.12)]
    surf("rock_rubble", verts, [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(n)], lambda c: (0, 0, -1))
    for i in range(11):
        x = x0 + 0.15 + i * 0.3
        k = min(n, round((x - x0) / (x1 - x0) * n))
        y = lift(x) * (zf - lip[k]) / (zf - ze) - 0.15
        z = lip[k]
        bend = rng.uniform(-0.5, 0.35)
        tube([(x, y, z + 0.1), (x + rng.uniform(-0.05, 0.05), y + 0.02, z - 0.25), (x + rng.uniform(-0.2, 0.2), y + bend, z - rng.uniform(0.45, 0.8))], 0.011, "rust_heavy", sides=5)
    # Slabs that slid off it, half in the bank.
    for x, y, z, sx, sz, yaw, tx, tz in ((22.4, -0.1, -32.4, 0.9, 0.7, 0.4, 0.5, 0.2), (28.4, -1.0, -33.3, 1.1, 0.8, -0.2, 0.62, -0.1), (31.2, -0.25, -31.9, 0.7, 0.6, 0.8, 0.35, -0.3), (20.1, -0.5, -32.3, 0.6, 0.8, 0.2, 0.55, 0.3)):
        at = Local(x, y, z, yaw)
        PARTS.append({"kind": "hull", "look": "quay_concrete", "points": [at((u, v + w * tx + u * tz, w)) for u, w in ((-sx, -sz), (sx * 0.8, -sz * 1.1), (sx * 1.1, sz * 0.4), (sx * 0.3, sz), (-sx * 0.9, sz * 0.8)) for v in (-0.16, 0.16)]})


def reach_stacker():
    """Forty tons of it, nose down over the broken edge: rear wheels on the
    quay, belly on the lip, the boom out over a box it dropped. It has slid far
    enough to leave the quay open between its tail and the loading platform."""
    blocker(16.2, 18.7, STREET, 2.9, -31.0, -29.3)
    px, pz, th = 17.45, -31.2, 0.42  # the pivot (the lip of the quay) and how far she has tipped
    c, s = math.cos(th), math.sin(th)

    def at(x, y, z):  # x across, y up, z forward along her
        y, z = y - 0.6, z + 0.35
        return (px - x, y * c - z * s + 0.05, pz - (y * s + z * c))

    def hull(pts, look, detail=False):
        PARTS.append({"kind": "hull", "look": look, "points": [at(*p) for p in pts], **({"detail": True} if detail else {})})

    def bx(x0, x1, y0, y1, z0, z1, look, detail=False):
        hull([(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], look, detail)

    body, dark = "paint_red", "paint_black"
    bx(-0.75, 0.75, 0.6, 1.25, -2.0, 3.3, body)
    hull([(x, y, z) for x in (-1.06, 1.06) for y, z in ((0.65, -2.05), (0.75, -2.5), (1.75, -2.55), (2.0, -2.2), (2.0, -1.1), (0.65, -1.1))], body)  # counterweight and engine
    for k in range(7):
        bx(-0.9, 0.9, 0.98 + k * 0.1, 1.02 + k * 0.1, -2.57, -2.53, dark, True)
    for x in (-1.0, 0.72):
        bx(x, x + 0.28, 1.5, 1.66, -2.58, -2.54, "paint_orange", True)
    bx(-1.06, 1.06, 2.0, 2.05, -2.2, -1.1, dark)
    for z, r in ((-1.55, 0.62), (2.55, 0.8)):
        for sx in (-1, 1):
            for o in ((0.86,) if z < 0 else (0.72, 1.12)):
                a, b = at(sx * o, r, z), at(sx * (o + 0.34), r, z)
                tube([a, b], r, "rubber", sides=22, detail=False)
                for q, w, look in ((0.93, 0.33, "rubber"), (0.80, 0.355, "rubber"), (0.60, 0.345, dark), (0.56, 0.36, "paint_yellow"), (0.42, 0.362, dark), (0.40, 0.366, "paint_yellow"), (0.18, 0.41, "paint_yellow"), (0.10, 0.44, dark)):
                    tube([at(sx * (o + 0.25), r, z), at(sx * (o + w), r, z)], r * q, look, sides=22, detail=q < 0.5)
                for k in range(22 if z < 0 else 0):  # lugs and wheel nuts
                    t = 2 * PI * k / 22
                    p, q = math.cos(t), math.sin(t)
                    hull([(sx * (o + w), r + (r * h) * p + m * q, z + (r * h) * q - m * p) for w in (0.06, 0.315) for h in (0.97, 1.03) for m in (-0.05, 0.05)], "rubber", True)
                    if k % 2:
                        tube([at(sx * (o + 0.355), r + r * 0.3 * p, z + r * 0.3 * q), at(sx * (o + 0.385), r + r * 0.3 * p, z + r * 0.3 * q)], 0.022, "rust_heavy", sides=6)
            hull([(sx * w, y + 2 * r, z + d * r) for w in (0.76, 1.24) for d in (-0.7, 0.7) for y in (0.06, 0.11)], body)
    # Cab: offset beside the boom, glass on every side.
    bx(-1.15, -0.2, 1.25, 1.75, -0.9, 0.55, body)
    bx(-1.12, -0.23, 1.75, 2.72, -0.87, 0.52, "glass_tint")
    for x in (-1.15, -0.27):
        for z in (-0.9, 0.48):
            bx(x, x + 0.07, 1.75, 2.75, z, z + 0.07, dark)
    bx(-1.2, -0.15, 2.72, 2.82, -1.0, 0.65, body)
    tube([at(-0.7, 2.82, -0.5), at(-0.7, 2.95, -0.5)], 0.06, "paint_orange", sides=10)
    # The boom, in two lengths, its rams, and the spreader hanging off the end.
    up0, up1, mid = (0.35, 2.55, -1.9), (0.35, 5.0, 5.6), (0.35, 3.89, 2.2)
    beam(at(*up0), at(*mid), 0.52, 0.66, body)
    beam(at(*mid), at(*up1), 0.4, 0.5, "paint_yellow")
    for x in (0.02, 0.68):
        tube([at(x, 1.2, 1.4), at(x, 2.2, 2.0)], 0.11, dark, sides=12, detail=False)
        tube([at(x, 2.2, 2.0), at(x, 3.65, 2.6)], 0.06, "steel_galv", sides=10, detail=False)
    e = at(*up1)
    deco(e[0] - 0.35, e[0] + 0.35, e[1] - 1.0, e[1] + 0.2, e[2] - 0.35, e[2] + 0.3, dark, bevel=0.04)
    arm = Local(e[0], e[1] - 1.15, e[2], 0.25)
    arm.box(-2.9, 2.9, -0.15, 0.13, -0.28, 0.28, "paint_yellow")
    for x in (-2.85, 2.85):
        arm.box(x - 0.13, x + 0.13, -0.2, 0.1, -1.15, 1.15, "paint_yellow")
        for z in (-1.1, 1.1):
            arm.box(x - 0.07, x + 0.07, -0.42, -0.15, z - 0.07, z + 0.07, dark)
    text("RS 7", *at(-1.075, 1.55, -1.62)[:3], PI / 2, 0.3, "paint_white", depth=0.01)


# --- The quay roads' small buildings ----------------------------------------------------------------
def kilns():
    """Three smoke kilns in a row, tar-black round every door."""
    x0, x1, z0, z1, top = -41.0, -39.2, -23.5, -20.0, 3.4
    solid(x0, x1, STREET, top, z0, z1, "brick_warehouse")
    e, n, s = Face("z", x1, 1), Face("x", z0, -1), Face("x", z1, 1)
    e.course(z0, z1, STREET, 0.3, 0.05, GRANITE)
    for i in range(3):
        c = z0 + 0.62 + i * 1.13
        e.box(c - 0.42, c + 0.42, 0.12, 2.1, -0.01, 0.006, "timber_tarred", detail=False)
        e.boarded_door(c - 0.38, c + 0.38, 0.14, 2.02, d=0.006, look="timber_tarred")
        e.arch(c - 0.42, c + 0.42, 2.12, look="brick_warehouse", d=0.03)
        e.box(c - 0.34, c + 0.34, 0.16, 0.2, 0.05, 0.075, "rust_heavy")
        e.box(c + 0.26, c + 0.31, 1.0, 1.25, 0.05, 0.1, "rust_heavy")
        for y in (0.45, 1.65):
            e.box(c - 0.42, c + 0.1, y, y + 0.05, 0.045, 0.065, "rust_heavy")
        e.text(str(i + 1), c, 2.62, 0.004, 0.3, "paint_cream", depth=0.004)
        soot = [e.point(c + u * w_, y, 0.004) for y, w_ in ((2.0, 0.5), (2.6, 0.55), (3.35, 0.35)) for u in (-1, -0.4, 0.4, 1)]
        surf("brick_warehouse", soot, [(j * 4 + k, j * 4 + k + 1, j * 4 + k + 5, j * 4 + k + 4) for j in range(2) for k in range(3)], lambda c_: (1, 0, 0),
             mix=[(0.02, 0.02, 0.02, (0.0, 0.85, 0.85, 0.0)[k % 4] * (0.9, 1.0, 0.25)[k // 4], 1.2) for k in range(12)])
    # A tiled roof with a louvred smoke vent over each kiln.
    zm, ridge = (x0 + x1) / 2, 4.3
    for sx, foot in ((-1, x0 - 0.2), (1, x1 + 0.3)):
        PARTS.append({"kind": "hull", "look": "corrugated_rusty", "points": [
            (x, y, z) for z in (z0 - 0.2, z1 + 0.2) for x, y in ((foot, top - 0.1), (zm, ridge), (zm, ridge + 0.05), (foot, top - 0.05))]})
    for z in (z0, z1 - 0.2):
        PARTS.append({"kind": "hull", "look": "brick_warehouse", "points": [(x, y, zz) for zz in (z, z + 0.2) for x, y in ((x0, top - 0.01), (x1, top - 0.01), (zm, ridge - 0.02))]})
    COLLIDERS.append(("convex", "metal", [(x, y, z) for z in (z0, z1) for x, y in ((x0, top), (x1, top), (zm, ridge))]))
    for i in range(3):
        c = z0 + 0.62 + i * 1.13
        deco(zm - 0.4, zm + 0.4, ridge - 0.4, ridge + 0.65, c - 0.36, c + 0.36, "timber_tarred")
        for k in range(5):
            for sx in (-1, 1):
                PARTS.append({"kind": "hull", "look": "timber_weathered", "detail": True, "points": [
                    (zm + sx * d, ridge + 0.05 + k * 0.11 + y, z) for z in (c - 0.33, c + 0.33) for d, y in ((0.4, 0.07), (0.5, 0.0), (0.5, 0.02), (0.4, 0.09))]})
        PARTS.append({"kind": "hull", "look": "timber_tarred", "points": [(zm + u, ridge + y, z) for z in (c - 0.45, c + 0.45) for u, y in ((-0.6, 0.62), (0.6, 0.62), (0.0, 0.92), (0.0, 0.98), (-0.6, 0.68), (0.6, 0.68))]})
    s.text("OAK SMOKED", -40.05, 2.32, 0.004, 0.27, "timber_painted_cream", depth=0.004)
    s.text("HERRING  HADDOCK  EEL", -40.05, 2.08, 0.004, 0.125, "timber_painted_cream", depth=0.004)
    # The rods the fish hang on, racked under the eave.
    for k in range(6):
        n.tube([(-40.8, 1.2 + 0.07 * k, 0.09 + 0.02 * (k % 2)), (-39.35, 1.21 + 0.07 * k, 0.1)], 0.014, "timber_weathered", sides=5)
    for a in (-40.6, -39.55):
        n.box(a - 0.03, a + 0.03, 1.1, 1.75, 0.0, 0.05, "rust_heavy")
        n.box(a - 0.03, a + 0.03, 1.12, 1.16, 0.0, 0.2, "rust_heavy")


def weigh_office():
    """A tarred hut against the market's wall, its weighbridge in the road."""
    x0, x1, z0, z1, top = -36.9, -35.0, -14.0, -10.0, 2.75
    clip(x0, x1, STREET, 3.0, z0, z1, "wood")
    deco(x0, x1, STREET, top, z0, z1, "timber_painted_blue")
    deco(x0 - 0.05, x1, STREET, 0.28, z0 - 0.05, z1 + 0.05, "brick_warehouse", bevel=0.01)
    w, n, s = Face("z", x0, -1), Face("x", z0, -1), Face("x", z1, 1)
    for f, a0, a1 in ((w, z0, z1), (n, x0, x1), (s, x0, x1)):  # weatherboards, each lapping the one below
        for i in range(15):
            y = 0.28 + i * 0.16
            f.hull([(a, yy, d) for a in (a0, a1) for yy, d in ((y, 0.0), (y, 0.026), (y + 0.17, 0.006), (y + 0.17, 0.0))], "timber_painted_blue", detail=False)
        for a in (a0, a1):  # corner boards
            f.box(a - 0.05, a + 0.05, 0.28, top, -0.01, 0.032, "timber_painted_white", detail=False)
        f.box(a0 - 0.03, a1 + 0.03, top - 0.12, top, -0.01, 0.05, "timber_painted_white", detail=False)
    for f, a0, a1, y0, y1, k in ((w, -13.0, -11.0, 1.05, 2.15, 4), (n, -36.5, -35.4, 1.2, 2.1, 2)):
        f.box(a0, a1, y0, y1, 0.0, 0.02, "glass_tint", detail=False)
        for b in ((a0 - 0.09, a0, y0 - 0.09, y1 + 0.09), (a1, a1 + 0.09, y0 - 0.09, y1 + 0.09), (a0, a1, y1, y1 + 0.09)):
            f.box(*b, 0.0, 0.06, "timber_painted_white", bevel=0.008, detail=False)
        f.box(a0 - 0.13, a1 + 0.13, y0 - 0.09, y0, 0.0, 0.13, "timber_painted_white", bevel=0.01, detail=False)
        for i in range(1, k):
            a = a0 + (a1 - a0) * i / k
            f.box(a - 0.02, a + 0.02, y0, y1, 0.01, 0.045, "timber_painted_white")
        f.box(a0, a1, (y0 + y1) / 2 - 0.018, (y0 + y1) / 2 + 0.018, 0.01, 0.04, "timber_painted_white")
    s.boarded_door(-36.5, -35.55, 0.12, 2.1, d=0.026, look="timber_painted_green")
    s.box(-36.65, -35.4, 0.0, 0.14, 0.0, 0.4, GRANITE, bevel=0.02)
    s.box(-36.57, -35.48, 2.1, 2.2, 0.0, 0.07, "timber_painted_white")
    w.box(-13.4, -10.6, 2.24, 2.58, 0.018, 0.05, "timber_painted_white", detail=False)
    w.text("ALL CATCHES TO BE WEIGHED", -12.0, 2.35, 0.052, 0.165, "timber_painted_navy", depth=0.006)
    PARTS.append({"kind": "hull", "look": "roof_felt", "points": [(x, top - 0.03, z) for x in (x0 - 0.3, x1) for z in (z0 - 0.3, z1 + 0.3)] + [(x, top + 0.05, z) for x in (x0 - 0.3, x1) for z in (z0 - 0.3, z1 + 0.3)] +
                  [(-35.9, top + 0.8, -12.6), (-35.9, top + 0.8, -11.4), (x1, top + 0.8, -12.6), (x1, top + 0.8, -11.4)]})
    COLLIDERS.append(("convex", "wood", [(x, 3.0, z) for x in (x0, x1) for z in (z0, z1)] + [(-35.9, top + 0.8, -12.6), (-35.9, top + 0.8, -11.4), (x1, top + 0.8, -12.6), (x1, top + 0.8, -11.4)]))
    tube([(-35.6, 3.3, -13.1), (-35.6, 4.6, -13.1)], 0.07, "rust_heavy", sides=10, detail=False)
    lathe(-35.6, -13.1, [(0.17, 4.6), (0.0, 4.75)], "rust_heavy", sides=10)
    # The bridge: a steel deck flush in its frame.
    deco(-40.2, -37.75, -0.02, 0.012, -14.4, -9.9, "rust_heavy", faces="top")
    for k in range(3):
        deco(-40.1, -37.85, STREET, 0.02, -14.3 + k * 1.47, -12.87 + k * 1.47, "quay_concrete" if k == 1 else "rust_heavy", faces="top")
    for x in (-40.22, -37.77):
        deco(x - 0.05, x + 0.05, STREET, 0.026, -14.45, -9.85, "rust_heavy")


def ice_bunker():
    """The passage's bunker: boarded, strapped, its lid up, the last ice in it."""
    x0, x1, z0, z1, top = -14.98, -13.65, -21.5, -19.5, 1.1
    clip(x0, x1, STREET, top, z0, z1, "wood")
    deco(x0 + 0.07, x1 - 0.07, 0.1, 0.8, z0 + 0.07, z1 - 0.07, "timber_tarred")
    for f, a0, a1 in ((Face("x", z1, 1), x0, x1), (Face("x", z0, -1), x0, x1), (Face("z", x1, 1), z0, z1), (Face("z", x0, -1), z0, z1)):
        for k in range(6):
            f.box(a0 + 0.03, a1 - 0.03, 0.08 + k * 0.165, 0.235 + k * 0.165, -0.06, -0.015, "timber_painted_grey", bevel=0.006, detail=False)
        for a in (a0 + 0.05, a1 - 0.05):
            f.box(a - 0.05, a + 0.05, STREET, top, -0.08, 0.005, "timber_tarred", bevel=0.01, detail=False)
        f.box(a0, a1, 0.62, 0.67, -0.02, 0.008, "rust_heavy")
    n, verts, cols = 8, [], []
    for i in range(n + 1):
        for k in range(n + 1):
            u, v = i / n, k / n
            verts.append((x0 + 0.07 + (x1 - x0 - 0.14) * u, 0.78 + 0.26 * noise1(u * 4 + v * 2, 3) * math.sin(PI * u) + 0.12 * noise1(v * 7 + u * 5, 1), z0 + 0.07 + (z1 - z0 - 0.14) * v))
            g = 0.8 + 0.3 * noise1(i * 1.9 + k * 2.3, 6)
            cols.append((0.40 * g, 0.45 * g, 0.47 * g, 0.18))
    surf(CLOTH, verts, [(i * (n + 1) + k, i * (n + 1) + k + 1, (i + 1) * (n + 1) + k + 1, (i + 1) * (n + 1) + k) for i in range(n) for k in range(n)], lambda c: (0, 1, 0), colors=cols)
    for k in range(4):  # half the lid is still on
        deco(x0 - 0.02, x1 + 0.03, top - 0.03, top + 0.02, z0 + k * 0.24, z0 + 0.23 + k * 0.24, "timber_weathered", bevel=0.006)


def kiosk():
    """The transformer house: rendered, steel doors, louvres, humming no longer."""
    x0, x1, z0, z1, top = 13.1, 14.0, -21.5, -19.0, 2.5
    solid(x0, x1, STREET, 2.6, z0, z1, "render_grey")
    deco(x0 - 0.12, x1, top, top + 0.16, z0 - 0.12, z1 + 0.12, "concrete_wall", bevel=0.02)
    w, n, s = Face("z", x0, -1), Face("x", z0, -1), Face("x", z1, 1)
    w.box(-21.1, -19.4, 0.1, 2.25, -0.01, 0.03, "paint_black", detail=False)
    for a0, a1 in ((-21.06, -20.27), (-20.23, -19.44)):
        w.box(a0, a1, 0.14, 2.21, 0.03, 0.055, "paint_green", detail=False)
        for k in range(8):
            for y in (0.3, 1.5):
                w.hull([(a, y + k * 0.06 + dy, d) for a in (a0 + 0.12, a1 - 0.12) for d, dy in ((0.055, 0.045), (0.085, 0.0), (0.055, 0.0))], "paint_green")
    w.box(-20.4, -20.1, 1.18, 1.34, 0.055, 0.085, "steel_galv")
    w.box(-20.95, -20.55, 1.08, 1.4, 0.056, 0.064, "paint_yellow")
    w.text("DANGER", -20.75, 1.28, 0.066, 0.075, "paint_black", depth=0.003, detail=True)
    w.hull([(a, y, d) for d in (0.064, 0.068) for a, y in ((-20.8, 1.1), (-20.74, 1.18), (-20.79, 1.18), (-20.72, 1.26), (-20.7, 1.26), (-20.73, 1.2), (-20.68, 1.2))], "paint_black")
    for f in (n, s):
        f.box(13.3, 13.82, 1.5, 2.1, -0.01, 0.01, "paint_black", detail=False)
        for k in range(7):
            f.hull([(a, 1.52 + k * 0.083 + dy, d) for a in (13.28, 13.84) for d, dy in ((0.01, 0.06), (0.06, 0.0), (0.01, 0.01))], "paint_grey")
    s.tube([(13.2, 0.0, 0.06), (13.2, 2.5, 0.06)], 0.04, "steel_galv", sides=8)
    for f, a, y, ra, ry, k in ((s, 13.6, 0.7, 0.3, 0.4, 1), (n, 13.5, 0.8, 0.3, 0.45, 2)):
        fallen(f, a, y, ra, ry, k + 130, under="blockwork_painted", coat="render_grey")
    for k in range(3):  # insulators where the lines come in
        x = 13.3 + k * 0.25
        lathe(x, -20.9, [(0.05, 2.66), (0.09, 2.7), (0.05, 2.76), (0.09, 2.8), (0.05, 2.86), (0.09, 2.9), (0.03, 2.96)], "paint_oxide", sides=10)
        tube([(x, 2.96, -20.9), (10.12, 3.3 + 0.02 * k, -20.7 + k * 0.12)], 0.014, "rubber", sides=5)


def gate_cabin():
    """The gate: a cabin glazed all round the front, its barrier up for good."""
    x0, x1, z0, z1, top = 39.4, 41.0, -18.5, -14.0, 2.85
    clip(x0, x1, STREET, 3.0, z0, z1, "metal")
    deco(x0, x1, 0.15, 1.05, z0, z1, "cladding_grey")
    deco(x0 + 0.03, x1, 1.05, 2.2, z0 + 0.03, z1 - 0.03, "glass_tint")
    deco(x0 + 0.3, x1, 0.2, 2.2, z0 + 0.3, z1 - 0.3, "paint_black")
    deco(x0, x1, 2.2, 2.6, z0, z1, "cladding_grey")
    deco(x0 - 0.35, x1, 2.6, 2.75, z0 - 0.2, z1 + 0.2, "paint_navy", bevel=0.02)
    deco(x0 - 0.3, x1, 2.75, top, z0 - 0.15, z1 + 0.15, "roof_felt")
    for x in (x0 + 0.1, 40.4):
        for z in (z0 + 0.15, -16.2, z1 - 0.35):
            deco(x, x + 0.25, STREET, 0.16, z, z + 0.2, "concrete_wall")
    w, n, s = Face("z", x0, -1), Face("x", z0, -1), Face("x", z1, 1)
    for f, marks in ((w, (-18.5, -17.4, -16.3, -15.2, -14.0)), (n, (39.4, 40.2, 41.0)), (s, (39.4, 40.6, 41.0))):
        for a in marks:
            f.box(a - 0.05, a + 0.05, 0.15, 2.6, -0.04, 0.03, "paint_white", detail=False)
        f.box(marks[0], marks[-1], 1.02, 1.1, -0.04, 0.06, "paint_white", detail=False)
    s.box(39.65, 40.55, 0.18, 2.15, 0.0, 0.04, "paint_white", detail=False)
    s.box(39.8, 40.4, 1.2, 1.95, 0.04, 0.046, "glass_tint", detail=False)
    s.box(40.42, 40.48, 1.0, 1.16, 0.04, 0.08, "steel_galv")
    s.box(39.55, 40.65, 0.0, 0.15, 0.0, 0.45, GRANITE, bevel=0.02)
    w.box(-17.75, -14.75, 2.26, 2.56, 0.0, 0.025, "timber_painted_white", detail=False)
    w.text("ALL DRIVERS REPORT", -16.25, 2.33, 0.027, 0.22, "timber_painted_navy", depth=0.004)
    w.box(-15.95, -15.35, 0.98, 1.02, 0.0, 0.28, "paint_grey")
    # The barrier, wound up.
    bx, bz = 39.6, -19.0
    deco(bx - 0.16, bx + 0.16, STREET, 1.05, bz - 0.2, bz + 0.2, "paint_yellow", bevel=0.02)
    for k in range(9):
        deco(bx - 0.045, bx + 0.045, 0.95 + k * 0.42, 0.95 + (k + 1) * 0.42, bz - 0.06, bz + 0.06, "paint_white" if k % 2 else "paint_red")
    deco(bx - 0.2, bx + 0.2, 0.55, 0.95, bz - 0.45, bz - 0.21, "rust_heavy", bevel=0.02)
    blocker(bx - 0.18, bx + 0.18, STREET, 1.1, bz - 0.45, bz + 0.2)


def build():
    # What the dressing stands about the quay, where a player could walk into it.
    for x0, x1, z0, z1, h, m in ((-23.5, -23.05, -31.75, -30.85, 0.4, "wood"),
                                 (-40.95, -39.2, -20.0, -19.35, 0.6, "wood"), (-11.05, -10.45, -26.0, -25.35, 0.8, "metal")):
        blocker(x0, x1, STREET, h, z0, z1, surface=m)
    fish_quay()
    pier_head()
    freight_quay()
    kilns()
    weigh_office()
    ice_bunker()
    kiosk()
    gate_cabin()
