# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11", "numpy>=2", "scipy"]
# ///
"""Grow Playland's planting: park trees, clipped hedges, topiary, and bedding.

    uv run tools/build_park_plants.py              # the atlas and every plant
    uv run tools/build_park_plants.py hedge_clipped  # these, on the atlas there is

Writes godot/assets/props/park_plants/ with the means of tools/build_plants.py
(cards of leaves on one atlas, three levels of detail in one mesh, wind), from
the same CC0 leaf scans; the petals are drawn here. Kept plants, so fresh
greens, full crowns, and clipped edges. The table is tools/park_plants.py.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_plants as bp  # noqa: E402
import plant_atlas as pa  # noqa: E402
from build_plants import UP, arch, spin, unit  # noqa: E402
from park_plants import PLANTS as TABLE  # noqa: E402
from plant_atlas import Tile, pick, sprites, srgb  # noqa: E402

ATLAS = "park_plants"
OUT = bp.REPO / "godot/assets/props" / ATLAS
TILES = OUT / "tiles.json"
LEAF, LEAF_DARK, LIME = srgb(96, 140, 54), srgb(76, 122, 52), srgb(138, 172, 68)


# --- The atlas -------------------------------------------------------------------
def spray(rng, kind, tone, count, size, reach=0.44) -> Tile:
    """The end of a bough: leaves pointing out from its foot, near ones over far."""
    t = Tile(256, 256)
    for i in range(3):
        a = (-0.55, 0.0, 0.55)[i]
        t.stem([(0.5, 0.0), (0.5 + 0.18 * math.sin(a), 0.35), (0.5 + 0.42 * math.sin(a), 0.75)], 0.02, srgb(96, 78, 56))
    for i in range(count):
        r, a = reach * math.sqrt(rng.random()), rng.random() * math.tau
        x, y = 0.5 + r * math.cos(a), 0.5 + r * math.sin(a)
        angle = -math.atan2(x - 0.5, y + 0.15) + rng.normal(0, 0.5)
        long = size * rng.uniform(0.75, 1.2)
        depth = i / count
        t.leaf(pick(rng, sprites(kind)), x + math.sin(angle) * long / 2, y - math.cos(angle) * long / 2, angle, long,
               tone * rng.uniform(0.8, 1.2) * (0.5 + 0.6 * depth) * (1 + 0.12 * rng.normal() * np.array([1, 0, 0])), narrow=rng.uniform(0.7, 1.05),
               contrast=0.6, shade=0.4, flip=rng.random() < 0.5, lean=(rng.normal(0, 0.3), rng.normal(0.1, 0.3)))
    return t


def flower(t: Tile, rng, x, y, r, tone, petals=5) -> None:
    """A flat open flower, drawn petal by petal, its eye yellow."""
    turn = rng.random() * math.tau
    for k in range(petals):
        a = turn + math.tau * k / petals
        d = np.array([math.cos(a), math.sin(a)])
        side = np.array([-d[1], d[0]])
        p = np.array([x, y])
        for s in (-0.22, 0.22):
            t.stem([p + d * r * 0.15, p + d * r * 0.62 + side * r * s], r * 0.62, tone * rng.uniform(0.86, 1.06), taper=1.25, round_off=0.22)
        t.stem([p + d * r * 0.1, p + d * r * 0.5], r * 0.07, tone * 0.72, taper=0.5, round_off=0.1)
    t.stem([(x, y), (x + r * 0.02, y)], r * 0.32, srgb(236, 196, 60), taper=1)


def single_flower(rng) -> Tile:
    t = Tile(128, 128)
    flower(t, rng, 0.5, 0.5, 0.45, srgb(248, 246, 246))
    return t


def flower_mass(rng, count, r) -> Tile:
    """Many flowers side by side, as a head or a spray of blossom shows them."""
    t = Tile(256, 256)
    for i in range(count):
        q, a = 0.38 * math.sqrt(rng.random()), rng.random() * math.tau
        flower(t, rng, 0.5 + q * math.cos(a), 0.5 + q * math.sin(a), r * rng.uniform(0.8, 1.15), srgb(248, 246, 246) * (0.62 + 0.42 * i / count))
    return t


def bole() -> Tile:
    """A trunk's whole height of bark, 64 x 512."""
    t = Tile(64, 512)
    colour, normal, _ = pa.scan("Bark007")
    c = colour[:2048, :256]
    light = c.mean(-1) / c.mean()
    t.colour[:] = (np.clip(light, 0.15, 3) ** 0.9)[..., None] * srgb(128, 110, 90)
    t.normal[:] = normal[:2048, :256]
    t.alpha[:] = 1
    return t


def layout():
    r = lambda n: np.random.default_rng(700 + n)  # noqa: E731
    return {
        "round0": (0, 0, lambda: spray(r(0), "serrated", LEAF, 60, 0.2)),
        "round1": (256, 0, lambda: spray(r(1), "serrated", LEAF * 0.7 + LIME * 0.3, 60, 0.2)),
        "tall0": (512, 0, lambda: spray(r(2), "maple", LEAF * 0.9, 34, 0.27)),
        "tall1": (768, 0, lambda: spray(r(3), "maple", LEAF * 0.7 + LIME * 0.3, 34, 0.27)),
        "box0": (0, 256, lambda: spray(r(4), "serrated", LEAF_DARK, 190, 0.1, 0.47)),
        "box1": (256, 256, lambda: spray(r(5), "serrated", LEAF_DARK * 0.6 + LEAF * 0.4, 190, 0.1, 0.47)),
        "blossom0": (512, 256, lambda: flower_mass(r(6), 60, 0.075)),
        "blossom1": (768, 256, lambda: flower_mass(r(7), 46, 0.085)),
        "low0": (0, 512, lambda: spray(r(8), "serrated", LEAF, 30, 0.3)),
        "head0": (256, 512, lambda: flower_mass(r(9), 15, 0.14)),
        "flower0": (512, 512, lambda: single_flower(r(10))),
        "bark": (704, 512, bole),
    }


pa.ATLASES[ATLAS] = layout
pa.REFLECTANCE[ATLAS] = np.array([0.8, 0.82, 0.8])


# --- Plants ----------------------------------------------------------------------
def tree(plant, height, clear, crown, tiles, size, boughs, tint=(1, 1, 1), bark=0.13):
    """A park tree: a clean trunk to `clear`, then a full crown (its half width and half height)."""
    rng = plant.rng
    wide, tall = crown
    centre = np.array([0, height - tall, 0])
    trunk = arch(rng, (0, -0.1, 0), rng.uniform(0, 6), 0.015, centre[1] + 0.35 * tall, 0.05, 6, 0.015)
    for lod, sides in ((0, 9), (1, 6), (2, 4)):
        plant.tube("bark", trunk if lod < 2 else trunk[::3], bark, bark * 0.45, sides, lod=lod)
    limbs = []
    for i in range(boughs):
        a, f = i * 2.399, (i + 0.5) / boughs
        p, _ = bp.along(trunk, 0.62 + 0.36 * f)
        end = centre + np.array([math.sin(a) * wide * 0.72 * math.sin(math.pi * (0.22 + 0.6 * f)), tall * (1.4 * f - 0.62), math.cos(a) * wide * 0.72 * math.sin(math.pi * (0.22 + 0.6 * f))])
        middle = (p + end) / 2 + UP * -0.12
        limbs.append(np.array([p, middle, end]))
        plant.tube("bark", limbs[-1], bark * 0.42, 0.02, 5, lod=0)
        if i % 2 == 0:
            plant.tube("bark", limbs[-1], bark * 0.42, 0.02, 3, lod=1)
    lumps = [(centre + unit(rng.normal(size=3)) * (wide * 0.25, tall * 0.2, wide * 0.25), 0.8)] + [(limb[2], rng.uniform(0.42, 0.56)) for limb in limbs]
    for lod, count, scale in ((0, 330, 1.0), (1, 130, 1.55), (2, 46, 2.5)):
        for i in range(count):
            # Cards stand on lumps of leaves round each bough's end, so the crown has hollows and bulges.
            c, r = lumps[i % len(lumps)]
            d = unit(rng.normal(size=3) + (0, 0.25, 0) + unit((c - centre) + 1e-3) * 0.7)
            p = c + d * np.array([wide, tall, wide]) * r * rng.uniform(0.72, 1.0)
            out = unit((p - centre) / (wide, tall, wide))
            deep = float(np.clip(np.linalg.norm((p - centre) / (wide, tall, wide)), 0, 1.15))
            light = (0.42 + 0.6 * deep) * (0.82 + 0.2 * out[1]) * rng.uniform(0.88, 1.12)
            face = unit(d + rng.normal(0, 0.35, 3))
            up = unit(spin(unit(np.cross(face, [0.3, 0.2, 0.9])), face, rng.uniform(-3, 3)) + UP * 0.8)
            s = size * scale * rng.uniform(0.8, 1.2)
            plant.card(pick(rng, tiles), p, up, face, s, s, out + d * 0.6 + UP * 0.25, 0.8, 0.16 if lod == 0 else 0.1, np.asarray(tint) * light,
                       lod, 0.05 * deep, rng.random() < 0.5)


def clipped(plant, surface, count, size, core):
    """Leaf cards over a clipped shape. `surface(rng)` gives a point and its outward normal; `core`
    draws the dark inside that shows between them."""
    rng = plant.rng
    for lod, share, scale in ((0, 1.0, 1.0), (1, 0.4, 1.5), (2, 0.16, 2.3)):
        core(lod)
        for _ in range(int(count * share)):
            p, n = surface(rng)
            face = unit(n + rng.normal(0, 0.22, 3))
            up = unit(spin(unit(np.cross(face, [0.31, 0.2, 0.9])), face, rng.uniform(0, 6)))
            s = size * scale * rng.uniform(0.85, 1.15)
            light = (0.72 + 0.34 * max(n[1], 0) + 0.1 * p[1]) * rng.uniform(0.85, 1.15)
            plant.card(pick(rng, ["box0", "box0", "box1"]), p - n * 0.02, up, face, s, s, n, 0.85, 0.12, np.ones(3) * light, lod, 0.0, rng.random() < 0.5)


def panel(plant, corners, normal, lod):
    a, b, c, d = (np.asarray(v, float) for v in corners)
    plant.grid("box0", [[a, b], [d, c]], np.broadcast_to(np.asarray(normal, float), (2, 2, 3)), np.ones(3) * 0.55, lod, u=(0.25, 0.75), v=(0.25, 0.75))


def hedge(plant, long=1.5, deep=0.5, tall=0.8):
    x, z, i = long / 2, deep / 2, 0.05

    def core(lod):
        X, Z, H = x - i, z - i, tall - i
        for s in (-1, 1):
            panel(plant, [(-X, 0, s * Z), (X, 0, s * Z), (X, H, s * Z), (-X, H, s * Z)], (0, 0, s), lod)
            panel(plant, [(s * X, 0, -Z), (s * X, 0, Z), (s * X, H, Z), (s * X, H, -Z)], (s, 0, 0), lod)
        panel(plant, [(-X, H, -Z), (X, H, -Z), (X, H, Z), (-X, H, Z)], UP, lod)

    areas = np.array([long * tall, long * tall, long * deep, deep * tall, deep * tall])

    def surface(rng):
        k, u, v = rng.choice(5, p=areas / areas.sum()), rng.uniform(-1, 1), rng.random()
        return {0: ((u * x, v * tall, z), (0, 0, 1)), 1: ((u * x, v * tall, -z), (0, 0, -1)), 2: ((u * x, tall, (2 * v - 1) * z), (0, 1, 0)),
                3: ((x, v * tall, u * z), (1, 0, 0)), 4: ((-x, v * tall, u * z), (-1, 0, 0))}[int(k)]

    clipped(plant, lambda rng: tuple(np.array(v, float) for v in surface(rng)), 420, 0.2, core)


def turned(plant, profile, count, size):
    """A clipped shape turned about its middle: `profile` is (radius, height) from the foot up."""
    profile = np.array(profile, float)
    seg = np.diff(profile, axis=0)
    weight = np.hypot(*seg.T) * (profile[:-1, 0] + profile[1:, 0])

    def core(lod):
        sides = 10 if lod == 0 else 6
        for (r0, y0), (r1, y1) in zip(profile, profile[1:]):
            for k in range(sides):
                a, b = math.tau * k / sides, math.tau * (k + 1) / sides
                q = [(math.sin(t) * r * 0.92, y, math.cos(t) * r * 0.92) for r, y, t in ((r0, y0, a), (r0, y0, b), (r1, y1, b), (r1, y1, a))]
                panel(plant, q, unit([math.sin((a + b) / 2) * (y1 - y0), r0 - r1, math.cos((a + b) / 2) * (y1 - y0)]), lod)

    def surface(rng):
        k = rng.choice(len(seg), p=weight / weight.sum())
        r, y = profile[k] + seg[k] * rng.random()
        a = rng.random() * math.tau
        return np.array([math.sin(a) * r, y, math.cos(a) * r]), unit([math.sin(a) * seg[k][1], -seg[k][0], math.cos(a) * seg[k][1]])

    clipped(plant, surface, count, size, core)


def ball(r, y, steps=8, foot=0.12):
    a = np.linspace(foot, math.pi, steps)
    return [(r * math.sin(t), y - r * math.cos(t)) for t in a]


def bedding(plant, tint, spread=0.3, height=0.24):
    """A clump of bedding plants, 0.6 m across: a low mound of leaves under a carpet of flowers."""
    rng = plant.rng
    dome = lambda x, z: height * (1 - 0.45 * (x * x + z * z) / spread**2)  # noqa: E731
    for lod, leaves, blooms, scale in ((0, 26, 64, 1.0), (1, 12, 26, 1.55), (2, 5, 10, 2.5)):
        for i in range(leaves):
            a, r = i * 2.399, spread * math.sqrt((i + 0.5) / leaves)
            x, z = math.sin(a) * r, math.cos(a) * r
            out = np.array([math.sin(a), 0, math.cos(a)])
            s = 0.2 * scale * rng.uniform(0.9, 1.15)
            plant.card("low0", (x, dome(x, z) * 0.62, z), out + UP * 0.4, UP * 0.9 + out * (0.3 + 1.2 * r / spread) + rng.normal(0, 0.2, 3), s, s, UP + out * 0.4, 0.8,
                       0.1 if lod == 0 else 0, np.ones(3) * rng.uniform(0.65, 0.95), lod, 0.004)
        for i in range(blooms):
            a, r = i * 2.399 + 0.5, spread * 1.04 * math.sqrt((i + 0.5) / blooms)
            x, z = math.sin(a) * r + rng.normal(0, 0.012), math.cos(a) * r + rng.normal(0, 0.012)
            out = np.array([math.sin(a), 0, math.cos(a)])
            face = unit(UP + out * (0.15 + 0.95 * r / spread) + rng.normal(0, 0.22, 3))
            many = lod > 0 or i % 3 == 0
            s = (0.13 if many else 0.075) * scale * rng.uniform(0.85, 1.2)
            plant.card("head0" if many else "flower0", (x, dome(x, z) * rng.uniform(0.9, 1.12), z), out + rng.normal(0, 0.3, 3) + 0.01, face, s, s, UP + out * 0.3, 0.6,
                       0.14 if lod == 0 else 0, np.asarray(tint) * rng.uniform(0.82, 1.12), lod, 0.008, rng.random() < 0.5)


def colour(text):
    return np.array([int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)]) ** 2.2


SMALL = {"shadow": False, "reach": 60.0, "lods": (9.0, 20.0)}
FAR = {"lods": (20.0, 42.0)}
GROW = {
    "park_tree_round": (lambda p: tree(p, 6.2, 2.2, (2.5, 2.1), ["round0", "round1"], 0.95, 9), FAR),
    "park_tree_tall": (lambda p: tree(p, 8.6, 2.4, (2.4, 3.3), ["tall0", "tall1"], 1.1, 12, bark=0.16), FAR),
    "park_tree_blossom": (lambda p: tree(p, 4.9, 1.8, (2.3, 1.7), ["blossom0", "blossom1", "blossom0", "blossom1", "blossom0", "round1"], 0.8, 8, (1.25, 0.74, 0.92), 0.1), FAR),
    "topiary_ball": (lambda p: turned(p, ball(0.5, 0.52), 330, 0.2), {"lods": (12.0, 28.0)}),
    "topiary_cone": (lambda p: turned(p, [(0.42, 0.04), (0.5, 0.2), (0.34, 0.85), (0.17, 1.5), (0.0, 1.95)], 380, 0.2), {"lods": (12.0, 28.0)}),
    "hedge_clipped": (hedge, {"lods": (12.0, 28.0)}),
    "shrub_round": (lambda p: turned(p, ball(0.42, 0.36, foot=0.4), 190, 0.24), {"lods": (12.0, 28.0)}),
    **{f"bedding_{name}": (lambda p, c=c: bedding(p, colour(c)), SMALL) for name, c in
       {"red": "#f0242c", "yellow": "#ffd21c", "pink": "#ff4fa0", "purple": "#8b45e0", "white": "#ffffff", "orange": "#ff7d1a"}.items()},
}


def main() -> None:
    args = sys.argv[1:]
    if set(GROW) != set(TABLE):
        sys.exit(f"tools/park_plants.py and GROW disagree on {sorted(set(GROW) ^ set(TABLE))}")
    OUT.mkdir(parents=True, exist_ok=True)
    if not args or not TILES.exists():
        TILES.write_text(json.dumps({ATLAS: pa.compose(ATLAS, OUT)}, indent=1) + "\n")
        base = f"res://assets/props/{ATLAS}/"
        (OUT / f"{ATLAS}.tres").write_text(bp.MATERIAL.format(
            name=ATLAS, albedo=f"{base}{ATLAS}_albedo.png", normal=f"{base}{ATLAS}_normal.png", roughness=0.62, specular=0.25, depth=0.7,
            through="0.42, 0.46, 0.22"))
        bp.once(OUT / f"{ATLAS}_albedo.png.import", bp.IMPORT_TEXTURE.format(bc7="true", normal=0))
        bp.once(OUT / f"{ATLAS}_normal.png.import", bp.IMPORT_TEXTURE.format(bc7="false", normal=1))
    tiles = json.loads(TILES.read_text())
    for name in args or GROW:
        grow, how = GROW[name]
        plant = bp.Plant(name, tiles, ATLAS, **how)
        grow(plant)
        plant.write()
        path = OUT / f"{name}.gltf"
        path.write_text(path.read_text().replace("props/overgrowth/", f"props/{ATLAS}/").replace("../overgrowth/", "").replace("build_plants.py", "build_park_plants.py"))
        # Godot imports a .gltf again only when that file changes, not its .bin: so it names its .bin's contents.
        data = json.loads(path.read_text())
        data["asset"]["extras"] = {"data": hashlib.md5(path.with_suffix(".bin").read_bytes()).hexdigest()}
        path.write_text(json.dumps(data))
        bp.once(OUT / f"{name}.gltf.import", bp.IMPORT_MODEL)


if __name__ == "__main__":
    main()
