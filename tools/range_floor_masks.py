# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Paint the Testing Area floor's layout masks (shaders/range_floor.gdshader).

    uv run tools/range_floor_masks.py

Writes `godot/assets/textures/range/floor_layout_{a,b}.png`, 12 px a metre over
the range (-32..32 in x and z, the shader's `layout_rect`):

- layout_a: R sand blown in and drifted against the walls (deepest in the
  corners and along the walls the wind piles it on) and in the lee of big
  cover; G the vehicle route's tyre tracks from the gate to the ammunition container; B grime packed into
  the line where anything meets the slab; A broken slab (spalled corners where
  joints cross, the ramp's foot, the culvert mouths and the gate).
- layout_b: R oil (under the covered car, at the container doors, by the
  gate); G the scorch of practice frags; B damp round the drains, the
  scuppers and the culvert.

Seeded, so a rerun writes the same images. Everything placed here mirrors the
scene (scenes/main.tscn) and its dressing (tools/map_dressing.py).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "godot/assets/textures/range"
RECT = (-32.0, -32.0, 64.0, 64.0)
PX = 12  # pixels per metre
SIZE = int(RECT[2] * PX)

# Footprints on the slab (x0, x1, z0, z1): tall and low cover, the culvert, the
# platform and its ramp, the container, office, crates, car, tower legs,
# bench line, barrels and sandbags. Mirrors scenes/main.tscn.
FOOTPRINTS = [
    (9.6, 10.4, 7.5, 12.5), (-17.0, -11.0, -2.4, -1.6),          # block walls
    (-5.5, -2.5, 5.7, 6.3), (3.5, 6.5, 1.7, 2.3), (-2.0, 2.0, -6.3, -5.7),  # jersey barriers
    (-12.0, -8.0, -20.0, -16.0),                                  # culvert
    (12.0, 20.0, -20.0, -12.0), (14.0, 18.0, -12.2, -5.4),        # platform, ramp
    (29.5, 31.94, -7.0, -0.94),                                   # container
    (-31.4, -25.4, 29.2, 31.6),                                   # site office
    (-18.6, -16.2, 13.7, 14.3),                                   # crates
    (25.7, 27.5, 26.4, 30.8),                                     # covered car
    (-31.9, -26.0, -25.25, -24.75),                               # sandbag position
    (27.5, 29.4, -7.4, -5.9),                                     # barrels by the container
]
TOWER_LEGS = [(26.6, -31.2), (31.2, -31.2), (26.6, -26.1), (31.2, -26.1)]
BENCHES = [(-7.0, 9.6 + 2.2 * k) for k in range(8)]
ROUTE = [(21.0, 31.5), (21.0, 26.0), (22.0, 18.0), (24.5, 10.0), (27.0, 4.0), (28.4, 1.0)]
ROUTE_B = [(19.5, 31.5), (19.0, 25.0), (20.5, 18.0)]
DRAINS = [(-4.0, -12.0), (8.0, -24.0), (4.0, 16.0), (-20.0, 8.0), (24.0, -8.0), (-24.0, -20.0), (20.0, 20.0)]
# Wind off the open country to the south-east piles sand on the north and west
# walls: drift depth (metres) per wall.
WALL_DRIFT = {"n": 2.6, "w": 2.2, "s": 1.2, "e": 1.0}


def grid():
    i = (np.arange(SIZE) + 0.5) / PX
    return np.meshgrid(RECT[0] + i, RECT[1] + i)


def value_noise(x, z, scale, seed):
    rng = np.random.default_rng(seed)
    lattice = rng.random((257, 257))
    u, v = x / scale + 64.0, z / scale + 64.0
    i0, j0 = np.floor(u).astype(int), np.floor(v).astype(int)
    fu, fv = u - i0, v - j0
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    i0 %= 256
    j0 %= 256
    a, b = lattice[j0, i0], lattice[j0, i0 + 1]
    c, d = lattice[j0 + 1, i0], lattice[j0 + 1, i0 + 1]
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def fbm(x, z, scale, seed, octaves=4):
    total, amp, norm = 0.0, 1.0, 0.0
    for o in range(octaves):
        total = total + amp * value_noise(x, z, scale / 2 ** o, seed + o)
        norm += amp
        amp *= 0.5
    return total / norm


def rect_dist(x, z, r):
    x0, x1, z0, z1 = r
    dx = np.maximum(np.maximum(x0 - x, x - x1), 0.0)
    dz = np.maximum(np.maximum(z0 - z, z - z1), 0.0)
    return np.hypot(dx, dz)


def seg_dist(x, z, a, b):
    ax, az = a
    bx, bz = b
    vx, vz = bx - ax, bz - az
    t = np.clip(((x - ax) * vx + (z - az) * vz) / (vx * vx + vz * vz), 0.0, 1.0)
    return np.hypot(x - (ax + t * vx), z - (az + t * vz))


def path_dist(x, z, path, offset=0.0):
    """Distance to a polyline shifted sideways by `offset` metres."""
    d = np.full(x.shape, 1e9)
    for a, b in zip(path, path[1:]):
        nx, nz = -(b[1] - a[1]), b[0] - a[0]
        n = np.hypot(nx, nz)
        nx, nz = nx / n * offset, nz / n * offset
        d = np.minimum(d, seg_dist(x, z, (a[0] + nx, a[1] + nz), (b[0] + nx, b[1] + nz)))
    return d


def blob(x, z, cx, cz, r):
    return np.exp(-((x - cx) ** 2 + (z - cz) ** 2) / (r * r))


def main() -> int:
    x, z = grid()
    rng = np.random.default_rng(23)
    n1 = fbm(x, z, 6.0, 1)
    n2 = fbm(x, z, 1.6, 11)
    n3 = fbm(x, z, 0.5, 21, octaves=3)

    # --- Sand -----------------------------------------------------------------
    sand = np.zeros_like(x)
    walls = {"n": z + 32.0, "s": 32.0 - z, "w": x + 32.0, "e": 32.0 - x}
    for side, d in walls.items():
        depth = WALL_DRIFT[side] * (0.6 + 0.8 * fbm(x, z, 9.0, 40 + len(side) + ord(side)))
        sand = np.maximum(sand, np.clip(1.0 - d / depth, 0.0, 1.0) ** 1.4)
    # Corners hold the deepest drifts.
    for cx, cz in ((-32, -32), (32, -32), (-32, 32), (32, 32)):
        sand = np.maximum(sand, np.clip(1.0 - np.hypot(x - cx, z - cz) / 5.0, 0.0, 1.0) ** 1.2)
    # A little caught in the lee of big cover (not round every foot: a pale
    # ring at a base reads as light leaking under it).
    for r in FOOTPRINTS[:7]:
        reach = 0.25 + 0.6 * n1
        sand = np.maximum(sand, 0.5 * np.clip(1.0 - rect_dist(x, z, r) / reach, 0.0, 1.0) ** 2.0)
    # Sand blown through the culvert.
    sand = np.maximum(sand, 0.7 * np.clip(1.0 - rect_dist(x, z, (-11.0, -9.0, -20.0, -16.0)) / 1.5, 0, 1)
                      * (rect_dist(x, z, (-11.0, -9.0, -21.5, -14.5)) <= 0.0))
    # Thin sheets over open slab, swept clear along the walkways.
    sheet = np.clip((n1 - 0.55) * 2.2, 0.0, 1.0) * 0.45
    walk = np.minimum(path_dist(x, z, ROUTE), np.hypot(x + 3.0, np.maximum(abs(z - 17.0) - 9.0, 0.0)))
    sheet *= np.clip(walk / 2.5, 0.0, 1.0)
    sand = np.maximum(sand, sheet)
    sand *= 0.7 + 0.6 * n2
    sand = np.clip(sand * (0.85 + 0.3 * n3), 0.0, 1.0)

    # --- Tyre tracks ------------------------------------------------------------
    tyre = np.zeros_like(x)
    for path, strength in ((ROUTE, 1.0), (ROUTE_B, 0.55)):
        for off in (-0.85, 0.85):
            d = path_dist(x, z, path, off)
            tyre = np.maximum(tyre, strength * np.clip(1.0 - d / 0.2, 0.0, 1.0) ** 0.7)
    tyre *= 0.55 + 0.6 * fbm(x, z, 3.0, 50)
    tyre = np.clip(tyre, 0.0, 1.0)

    # --- Grime where things meet the slab --------------------------------------
    grime = np.zeros_like(x)
    for d in walls.values():
        grime = np.maximum(grime, np.clip(1.0 - d / 0.35, 0.0, 1.0) ** 1.5)
    for r in FOOTPRINTS:
        grime = np.maximum(grime, np.clip(1.0 - rect_dist(x, z, r) / 0.32, 0.0, 1.0) ** 1.3)
    for cx, cz in TOWER_LEGS:
        grime = np.maximum(grime, np.clip(1.0 - np.hypot(x - cx, z - cz) / 0.4, 0.0, 1.0))
    for cx, cz in BENCHES:
        for dz in (-0.6, 0.6):
            for dx in (-0.2, 0.2):
                grime = np.maximum(grime, 0.7 * np.clip(1.0 - np.hypot(x - cx - dx, z - cz - dz) / 0.18, 0, 1))
    grime *= 0.7 + 0.5 * n2
    grime = np.clip(grime, 0.0, 1.0)

    # --- Broken slab -------------------------------------------------------------
    broken = np.zeros_like(x)
    # Spalled corners where four slabs meet, and a few spalls along joints.
    for _ in range(34):
        i, j = rng.integers(1, 16, size=2)
        cx, cz = -32.0 + 4.0 * i, -32.0 + 4.0 * j
        if rng.random() < 0.4:
            if rng.random() < 0.5:
                cx += rng.uniform(-1.6, 1.6)
            else:
                cz += rng.uniform(-1.6, 1.6)
        broken = np.maximum(broken, rng.uniform(0.55, 0.9) * blob(x, z, cx, cz, rng.uniform(0.22, 0.45)))
    for cx, cz, r in ((16.0, -4.8, 1.2), (-10.0, -15.2, 0.9), (-10.0, -20.8, 0.9), (21.0, 30.6, 1.3),
                      (19.5, 29.2, 0.8), (-24.5, 28.6, 0.7)):
        broken = np.maximum(broken, blob(x, z, cx, cz, r))
    broken *= np.clip(0.6 + 0.8 * n3, 0.0, 1.0)
    broken = np.clip(broken, 0.0, 1.0)

    # --- Oil, scorch, damp -------------------------------------------------------
    oil = np.zeros_like(x)
    for cx, cz, r, s in ((26.4, 27.9, 0.6, 1.0), (26.9, 29.6, 0.35, 0.8), (28.3, 2.2, 0.55, 0.85),
                         (27.4, 3.4, 0.3, 0.7), (21.6, 27.4, 0.4, 0.6), (24.2, 11.5, 0.3, 0.5),
                         (28.6, -6.6, 0.5, 0.6)):
        oil = np.maximum(oil, s * blob(x, z, cx, cz, r * (0.8 + 0.5 * n3)))
    oil = np.clip(oil * (0.8 + 0.4 * n2), 0.0, 1.0)

    scorch = np.zeros_like(x)
    for cx, cz, r in ((-3.0, -21.0, 1.1), (3.5, -24.5, 0.9), (-6.5, -26.0, 1.0), (1.0, -27.5, 0.7)):
        d = np.hypot(x - cx, z - cz) / (r * (0.7 + 0.6 * n2))
        scorch = np.maximum(scorch, np.clip(1.0 - d, 0.0, 1.0) ** 0.8)
    scorch = np.clip(scorch * (0.7 + 0.5 * n3), 0.0, 1.0)

    damp = np.zeros_like(x)
    for cx, cz in DRAINS:
        damp = np.maximum(damp, 0.8 * blob(x, z, cx, cz, 1.1 * (0.7 + 0.6 * n2)))
    damp = np.maximum(damp, 0.75 * np.clip(1.0 - rect_dist(x, z, (-11.0, -9.0, -20.6, -15.4)) / 1.2, 0, 1)
                      * (rect_dist(x, z, (-11.0, -9.0, -22.0, -14.0)) <= 0.0))
    for side, (axis, sign) in enumerate((("z", -1), ("z", 1), ("x", -1), ("x", 1))):
        for t in [-26.0 + k * 8.0 for k in range(8)]:
            cx, cz = (t, sign * 31.7) if axis == "z" else (sign * 31.7, t)
            damp = np.maximum(damp, 0.6 * blob(x, z, cx, cz, 0.7))
    damp = np.clip(damp * (0.7 + 0.5 * n3), 0.0, 1.0)

    OUT.mkdir(parents=True, exist_ok=True)

    def img(*chans):
        return Image.fromarray(np.dstack([np.round(c * 255).astype(np.uint8) for c in chans]))

    img(sand, tyre, grime, broken).save(OUT / "floor_layout_a.png", optimize=True)
    img(oil, scorch, damp, np.ones_like(x)).save(OUT / "floor_layout_b.png", optimize=True)
    print(f"wrote {OUT.relative_to(ROOT)}/floor_layout_{{a,b}}.png ({SIZE} px)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
