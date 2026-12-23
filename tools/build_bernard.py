# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scikit-image>=0.24", "fast-simplification>=0.1.9"]
# ///
"""Sculpt Bernard, the harbour cat whose statue stands on Harbour Street, and
write him to tools/harbour/bernard.json (verts, faces, and how worn the bronze
is at each vertex), which `tools/harbour/street.py` stands on his plinth.

He is modelled as a signed distance field: rounded solids blended into each
other the way a sculptor adds clay, turned into a mesh by marching cubes, then
thinned to what a statue needs. Metres; x to his left, y up, z the way he
faces; his seat is at y = 0.

    uv run tools/build_bernard.py
"""

import json
from pathlib import Path

import fast_simplification
import numpy as np
from skimage.measure import marching_cubes

OUT = Path(__file__).resolve().parent / "harbour" / "bernard.json"
# He is meshed in two pieces that meet under his collar: his face is finer.
SEAM = 1.03
BODY = {"lo": (-0.42, 0.0, -0.62), "hi": (0.52, 1.1, 0.52), "step": 0.009, "faces": 5500}
HEAD = {"lo": (-0.27, 0.95, -0.17), "hi": (0.27, 1.56, 0.4), "step": 0.0042, "faces": 7500}


def v(*a):
    return np.array(a, dtype=np.float32)


def ball(p, c, r):
    """An ellipsoid (the usual scaled distance, near enough at the surface)."""
    q, r = p - v(*c), v(*np.broadcast_to(r, 3))
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)


def limb(p, a, b, ra, rb):
    """A capsule from a to b whose radius runs from ra to rb."""
    a, b = v(*a), v(*b)
    t = np.clip(((p - a) @ (b - a)) / ((b - a) @ (b - a)), 0.0, 1.0)
    return np.linalg.norm(p - a - t[..., None] * (b - a), axis=-1) - (ra + (rb - ra) * t)


def curve(p, pts, radii):
    """A tube along a smooth line through pts."""
    pts = np.array(pts, float)
    t = np.linspace(0, len(pts) - 1, 9 * (len(pts) - 1) + 1)
    ext = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    line = []
    for u in t:
        i = min(int(u), len(pts) - 2)
        f = u - i
        a, b, c, d = ext[i : i + 4]
        line.append(0.5 * (2 * b + (c - a) * f + (2 * a - 5 * b + 4 * c - d) * f**2 + (3 * b - a - 3 * c + d) * f**3))
    rad = np.interp(t, np.linspace(0, len(pts) - 1, len(radii)), radii)
    out = np.full(p.shape[:-1], 9.0, np.float32)
    for a, b, ra, rb in zip(line, line[1:], rad, rad[1:]):
        out = np.minimum(out, limb(p, a, b, ra, rb))
    return out


def add(a, b, k):
    """Union with a fillet about k wide."""
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def cut(a, b, k):
    return -add(-a, b, k)


def turned(p, pivot, yaw=0.0, pitch=0.0, roll=0.0):
    """Points as seen from a part turned about `pivot`."""
    q = p - v(*pivot)
    for angle, (i, j) in ((-yaw, (2, 0)), (-pitch, (1, 2)), (-roll, (0, 1))):
        c, s = np.cos(angle), np.sin(angle)
        a, b = q[..., i] * c - q[..., j] * s, q[..., i] * s + q[..., j] * c
        q = q.copy()
        q[..., i], q[..., j] = a, b
    return q + v(*pivot)


def body(p):
    d = limb(p, (0, 0.36, -0.2), (0, 0.8, 0.02), 0.285, 0.2)  # the trunk
    d = add(d, ball(p, (0, 0.27, -0.27), (0.29, 0.28, 0.27)), 0.1)  # his seat
    d = add(d, ball(p, (0, 0.76, 0.08), (0.185, 0.24, 0.165)), 0.08)  # the chest
    for s in (-1, 1):
        d = add(d, ball(turned(p, (s * 0.24, 0.27, -0.08), pitch=-0.35), (s * 0.235, 0.27, -0.08), (0.125, 0.26, 0.25)), 0.035)  # thigh
        d = add(d, ball(p, (s * 0.145, 0.72, 0.03), (0.095, 0.2, 0.13)), 0.05)  # shoulder
        foot = ball(p, (s * 0.265, 0.05, 0.13), (0.075, 0.058, 0.17))
        for i in (-1, 0, 1):
            foot = add(foot, ball(p, (s * 0.265 + i * 0.044, 0.04, 0.275), (0.029, 0.037, 0.045)), 0.012)
        d = add(d, foot, 0.03)
    d = add(d, limb(p, (0, 0.86, 0.02), (0, 1.1, 0.08), 0.165, 0.125), 0.09)  # the neck
    for s in (-1, 1):  # forelegs, a step apart
        z = 0.02 if s > 0 else 0.0
        d = add(d, limb(p, (s * 0.118, 0.66, 0.1), (s * 0.102, 0.34, 0.165 + z), 0.082, 0.062), 0.04)
        d = add(d, limb(p, (s * 0.102, 0.34, 0.165 + z), (s * 0.1, 0.09, 0.18 + z), 0.06, 0.055), 0.02)
        paw = ball(p, (s * 0.1, 0.055, 0.225 + z), (0.076, 0.058, 0.098))
        for i in (-1.5, -0.5, 0.5, 1.5):
            paw = add(paw, ball(p, (s * 0.1 + i * 0.036, 0.042, 0.3 + z - 0.012 * abs(i)), (0.023, 0.038, 0.036)), 0.008)
        d = add(d, paw, 0.025)
    # The ruff: locks of fur down his chest.
    rng = np.random.default_rng(6)
    for row, (y, z, half, n) in enumerate(((0.97, 0.205, 0.085, 4), (0.88, 0.235, 0.115, 5), (0.79, 0.245, 0.105, 4), (0.7, 0.235, 0.075, 3))):
        for i in range(n):
            x = half * (2 * i / (n - 1) - 1) + rng.uniform(-0.01, 0.01)
            back = 0.55 * x * x / 0.1
            d = add(d, limb(p, (x, y, z - back - 0.022), (x * 0.86, y - 0.105, z - back + 0.02), 0.03, 0.007), 0.012)
    # His tail, round his side and over his paws.
    d = add(d, curve(p, [(-0.06, 0.09, -0.49), (0.26, 0.075, -0.46), (0.42, 0.068, -0.2), (0.41, 0.066, 0.12), (0.25, 0.066, 0.37), (0.0, 0.068, 0.42), (-0.15, 0.08, 0.38)],
                         [0.085, 0.074, 0.066, 0.062, 0.062, 0.06, 0.03]), 0.012)
    return d


def head(p):
    d = ball(p, (0, 1.245, 0.12), (0.192, 0.158, 0.17))
    d = add(d, ball(p, (0, 1.32, 0.1), (0.135, 0.085, 0.12)), 0.06)
    for s in (-1, 1):
        d = add(d, ball(p, (s * 0.115, 1.19, 0.15), (0.088, 0.08, 0.085)), 0.06)  # jowl: he was a tom
        for y, x, z in ((1.2, 0.185, 0.05), (1.15, 0.165, 0.06), (1.115, 0.125, 0.085)):  # his cheeks' ruff
            d = add(d, limb(p, (s * (x - 0.06), y + 0.04, z), (s * (x + 0.012), y - 0.04, z - 0.015), 0.045, 0.014), 0.045)
    d = add(d, limb(p, (0, 1.285, 0.225), (0, 1.215, 0.275), 0.052, 0.036), 0.05)  # bridge of the nose
    for s in (-1, 1):
        d = cut(d, ball(turned(p, (s * 0.083, 1.25, 0.27), roll=s * 0.3), (s * 0.083, 1.25, 0.277), (0.056, 0.036, 0.034)), 0.012)  # sockets
        eye = ball(p, (s * 0.082, 1.249, 0.227), (0.05, 0.046, 0.046))
        eye = cut(eye, ball(p, (s * 0.085, 1.249, 0.274), (0.0105, 0.03, 0.02)), 0.003)  # slit pupils
        d = add(d, eye, 0.003)
        for (x0, y0, z0), (x1, y1, z1), (x2, y2, z2), r in (
                ((0.034, 1.243, 0.268), (0.082, 1.293, 0.262), (0.134, 1.266, 0.208), 0.0115),
                ((0.034, 1.241, 0.268), (0.078, 1.212, 0.262), (0.134, 1.262, 0.208), 0.0085)):  # lids
            d = add(d, curve(p, [(s * x0, y0, z0), (s * x1, y1, z1), (s * x2, y2, z2)], [r * 0.7, r, r * 0.7]), 0.008)
        d = add(d, ball(p, (s * 0.036, 1.167, 0.272), (0.053, 0.037, 0.05)), 0.018)  # whisker pads
    d = add(d, ball(p, (0, 1.127, 0.256), (0.042, 0.026, 0.04)), 0.012)  # chin
    for s in (-1, 1):
        d = cut(d, curve(p, [(0, 1.178, 0.325), (s * 0.012, 1.15, 0.318), (s * 0.045, 1.139, 0.297), (s * 0.08, 1.152, 0.255)], [0.0055, 0.0065, 0.006, 0.004]), 0.004)  # mouth
        for i in range(3):
            for j in range(2):
                d = cut(d, ball(p, (s * (0.042 + 0.016 * i), 1.178 - 0.017 * j, 0.3245 - 0.0095 * i - 0.002 * j), 0.0052), 0.002)
    nose = add(ball(p, (0, 1.207, 0.311), (0.026, 0.013, 0.018)), ball(p, (0, 1.193, 0.315), (0.012, 0.014, 0.013)), 0.012)
    d = add(d, nose, 0.004)
    for s in (-1, 1):  # ears, hollow in front; the left one lost a piece to a gull
        root, tip = (s * 0.108, 1.315, 0.075), (s * 0.155, 1.492, 0.07)
        q = turned(p, root, yaw=s * 0.4)
        squash = q.copy()
        squash[..., 2] = root[2] + (q[..., 2] - root[2]) * 1.9
        ear = limb(squash, root, tip, 0.103, 0.014) * 0.65
        inner = q.copy()
        inner[..., 2] = root[2] + 0.05 + (q[..., 2] - root[2] - 0.05) * 1.2
        ear = cut(ear, limb(inner, (root[0], root[1] + 0.04, root[2] + 0.05), (tip[0], tip[1] - 0.035, tip[2] + 0.02), 0.066, 0.008) * 0.8, 0.005)
        for i in (-1, 0, 1):  # the tufts in them
            ear = add(ear, limb(p, (s * (0.075 + 0.022 * i), 1.35, 0.125), (s * (0.098 + 0.026 * i), 1.415, 0.105), 0.014, 0.003), 0.01)
        if s > 0:
            ear = cut(ear, ball(p, (0.21, 1.432, 0.07), (0.036, 0.026, 0.09)), 0.004)
        d = add(d, ear, 0.02)
    # A tabby's M on his brow: grooves seen from the front, as deep as the skull is there.
    brow = np.clip((p[..., 1] - 1.31) / 0.02, 0, 1) * np.clip((1.41 - p[..., 1]) / 0.02, 0, 1) * np.clip((p[..., 2] - 0.06) / 0.05, 0, 1)
    lines = np.min([np.abs(np.abs(p[..., 0]) - (x0 + lean * (p[..., 1] - 1.32))) for x0, lean in ((0.016, -0.05), (0.052, 0.12), (0.09, 0.3))], axis=0)
    d = d + 0.006 * brow * np.clip(1.6 - lines / 0.006, 0, 1)
    return d


def stripes(p):
    """How deep a tabby's stripes are cut: across his flanks and round his tail."""
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    wave = np.sin(2 * np.pi * (y * 0.75 - z * 0.62 + 0.035 * np.sin(9 * y + 4 * z)) / 0.105)
    side = np.clip((np.abs(x) - 0.1) / 0.08, 0, 1) * np.clip((y - 0.2) / 0.1, 0, 1) * np.clip((0.98 - y) / 0.08, 0, 1) * np.clip((0.06 - z) / 0.1, 0, 1)
    round_tail = np.sin(np.arctan2(z + 0.05, x - 0.02) * 17.0)
    tail = np.clip((0.15 - y) / 0.03, 0, 1) * np.clip((np.hypot(x - 0.02, z + 0.05) - 0.37) / 0.03, 0, 1)
    return 0.0065 * (np.clip(wave * 2.2 - 0.9, 0, 1) * side + np.clip(round_tail * 2.2 - 0.9, 0, 1) * tail)


LOOK = {"yaw": -0.3, "pitch": -0.05, "roll": 0.045}  # his head, turned a little toward the sea
NECK = (0, 1.12, 0.08)


def bernard(p):
    d = add(body(p) + stripes(p), head(turned(p, NECK, **LOOK)), 0.045)
    # A collar, and the tag he was known by.
    q = turned(p, (0, 1.03, 0.075), pitch=0.3)
    ring = np.hypot(np.hypot(q[..., 0] / 1.0, q[..., 2] - 0.075) - 0.148, (q[..., 1] - 1.03) * 0.62) - 0.017
    d = add(d, ring, 0.004)
    tag = np.maximum(np.hypot(p[..., 0], p[..., 1] - 0.945) - 0.042, np.abs(p[..., 2] - 0.246) - 0.012)
    d = add(d, limb(p, (0, 0.98, 0.244), (0, 1.0, 0.225), 0.012, 0.012), 0.004)
    return add(d, tag, 0.006)


def herring(p):
    q = turned(p, (0.0, 0.05, 0.0), yaw=0.0)
    d = ball(q, (0, 0.05, 0), (0.19, 0.052, 0.034))
    for s in (-1, 1):
        d = add(d, limb(q, (-0.17, 0.05, 0), (-0.255, 0.05 + s * 0.05, 0.004), 0.016, 0.007), 0.012)
    d = add(d, limb(q, (0.02, 0.095, 0), (-0.05, 0.115, 0), 0.012, 0.004), 0.01)
    d = cut(d, ball(q, (0.142, 0.062, 0.034), 0.011), 0.003)
    gill = np.abs(np.hypot(q[..., 0] - 0.16, q[..., 1] - 0.05) - 0.058) - 0.003
    return cut(d, np.maximum(gill, 0.012 - q[..., 2]), 0.003)


def mesh(field, lo, hi, step, faces):
    axes = [np.arange(a, b + step, step, dtype=np.float32) for a, b in zip(lo, hi)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), -1)
    d = np.concatenate([field(part) for part in np.array_split(grid, 12)])
    d = np.maximum(d, 0.002 - grid[..., 1])  # flat where he sits
    verts, tris, _, _ = marching_cubes(d, 0.0, spacing=(step,) * 3)
    verts, tris = fast_simplification.simplify((verts + v(*lo)).astype(np.float32), tris.astype(np.int32), target_count=faces, agg=4)
    return verts, tris


def worn(verts, tris):
    """0 for bronze gone green, 1 for bronze kept bright by hands: his nose, his
    brow, his forepaws, and whatever stands proud of what is round it."""
    n = np.zeros_like(verts)
    f = np.cross(verts[tris[:, 1]] - verts[tris[:, 0]], verts[tris[:, 2]] - verts[tris[:, 0]])
    for i in range(3):
        np.add.at(n, tris[:, i], f)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
    hollow = np.zeros(len(verts))  # how far the field is from flat just outside
    for r in (0.02, 0.05):
        hollow += np.clip(bernard(verts + n * r) / r, 0.0, 1.0) / 2
    seat = turned(verts, NECK, **LOOK)
    touch = np.zeros(len(verts))
    for c, r, k, q in (((0, 1.2, 0.32), 0.05, 1.0, seat), ((0, 1.39, 0.13), 0.1, 0.7, seat), ((0.1, 0.05, 0.3), 0.1, 0.9, verts), ((-0.1, 0.05, 0.28), 0.1, 0.8, verts),
                       ((0, 0.945, 0.26), 0.045, 1.0, verts), ((0, 0.07, 0.45), 0.13, 0.5, verts)):
        touch = np.maximum(touch, k * np.exp(-((np.linalg.norm(q - v(*c), axis=1) / r) ** 2)))
    return np.clip(touch * hollow, 0, 1), hollow


def whiskers():
    """Bronze wires, set in his whisker pads: polylines in his own space."""
    spin = turned(np.eye(3, dtype=np.float64) + v(*NECK), NECK, **LOOK) - v(*NECK)  # rows: the axes, seen from his head
    lines = []
    for s in (-1, 1):
        for i, (rise, reach) in enumerate(((0.03, 0.17), (0.0, 0.19), (-0.035, 0.16))):
            pts = [(s * (0.056 + reach * t), 1.172 - 0.012 * i + rise * t - 0.045 * t * t, 0.308 - 0.004 * i - 0.09 * t) for t in (0.0, 0.35, 0.7, 1.0)]
            lines.append([[round(float(c), 4) for c in spin @ (np.array(q) - v(*NECK)) + v(*NECK)] for q in pts])
    return lines


def joined(*meshes):
    verts, tris, n = [], [], 0
    for p, t in meshes:
        verts.append(p)
        tris.append(t + n)
        n += len(p)
    return np.concatenate(verts), np.concatenate(tris)


def main():
    below = mesh(lambda p: np.maximum(bernard(p), p[..., 1] - SEAM), **BODY)
    above = mesh(lambda p: np.maximum(bernard(p), SEAM - 0.012 - p[..., 1]), **HEAD)
    pieces = [(p, t, *worn(p, t)) for p, t in (below, above)]
    verts, tris = joined(below, above)
    touch, hollow = (np.concatenate([w[i] for w in pieces]) for i in (2, 3))
    fish, fish_tris = mesh(herring, (-0.28, -0.01, -0.05), (0.21, 0.13, 0.05), 0.005, 420)
    parts = {}
    for name, (p, t, *w) in {"cat": (verts, tris, touch, hollow), "herring": (fish, fish_tris)}.items():
        parts[name] = {"verts": [[round(float(c), 4) for c in q] for q in p], "faces": [[int(i) for i in q] for q in t]}
        if w:
            parts[name]["touch"] = [round(float(c), 2) for c in w[0]]
            parts[name]["open"] = [round(float(c), 2) for c in w[1]]
        print(name, len(p), "verts", len(t), "faces", "from", np.round(p.min(0), 3), "to", np.round(p.max(0), 3))
    parts["whiskers"] = whiskers()
    OUT.write_text(json.dumps(parts, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    main()
