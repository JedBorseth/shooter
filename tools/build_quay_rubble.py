# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy", "scikit-image", "pillow>=11"]
# ///
"""Break the quay: slabs, a lump of dock wall, and loose chunks of concrete;
and cut steps in the bedrock under it.

    uv run tools/build_quay_rubble.py [name ...]

Each piece is carved as a distance field (cast faces, and fracture surfaces
that wander through them), meshed finely, and handed to Blender
(tools/bake_quay_rubble.py), which cuts it to its triangle budget and bakes
the fine mesh and the scans onto one texture set: cast faces take the harbour's
own `concrete_cast` set, broken ones exposed aggregate, copings `granite`, the
bent bars `rust`, and bedrock `rock` with `rock_lichen` on its tops
(tools/harbour_looks.py). Everything is seeded.

Writes godot/assets/props/<name>/ for the entries of tools/prop_library.py with
generator "build_quay_rubble". Then import, run `uv run tools/build_textures.py
--fix-imports`, and `python3 tools/prop_catalog.py --write`. Axes here are
Blender's: z up, the ground at 0.
"""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from skimage import measure

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prop_library import PROPS  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
CACHE = Path.home() / ".cache/harbour-textures"
AGGREGATE = "gravel_embedded_concrete"
THICK = 0.35


class Grid:
    """A block of space sampled every `h` metres."""

    def __init__(self, lo, hi, h: float, seed: int):
        self.lo, self.h, self.seed = np.array(lo, float), h, seed
        self.shape = tuple(int(math.ceil((b - a) / h)) + 1 for a, b in zip(lo, hi))
        axes = [a + np.arange(n) * h for a, n in zip(lo, self.shape)]
        self.x, self.y, self.z = (a.astype(np.float32) for a in np.meshgrid(*axes, indexing="ij"))

    def noise(self, wave: float, key: int) -> np.ndarray:
        """Smooth noise of about -1 to 1 with features `wave` metres across."""
        rng = np.random.default_rng((self.seed, key))
        coarse = [max(4, int(math.ceil(n * self.h / wave)) + 3) for n in self.shape]
        lattice = rng.uniform(-1.0, 1.0, coarse).astype(np.float32)
        at = np.meshgrid(*[np.arange(n) * self.h / wave + 1.0 for n in self.shape], indexing="ij")
        return ndimage.map_coordinates(lattice, at, order=3, mode="nearest").astype(np.float32)

    def rough(self, key: int, big=0.06, mid=0.022, small=0.007) -> np.ndarray:
        """How far a fracture wanders off its plane: broad curves, ridged steps
        where it jumps from stone to stone, and grit."""
        ridge = 1.0 - 2.0 * np.abs(self.noise(0.16, key + 1))
        return big * self.noise(0.55, key) + mid * ridge + small * 1.6 * self.noise(0.05, key + 2)


def polygon(x, y, points) -> np.ndarray:
    """The signed distance to a polygon in the plane (negative inside)."""
    best = np.full(x.shape, 1e9, np.float32)
    inside = np.zeros(x.shape, bool)
    for (ax, ay), (bx, by) in zip(points, points[1:] + points[:1]):
        ex, ey, wx, wy = bx - ax, by - ay, x - ax, y - ay
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0.0, 1.0)
        best = np.minimum(best, np.hypot(wx - ex * t, wy - ey * t))
        inside ^= ((ay > y) != (by > y)) & (wx < ex * (y - ay) / (ey if abs(ey) > 1e-9 else 1e-9))
    return np.where(inside, -best, best)


def mesh(grid: Grid, solid: np.ndarray, broken: np.ndarray, granite=None):
    """Vertices, triangles, and each vertex's (broken, granite, rust) mask."""
    verts, faces, _, _ = measure.marching_cubes(np.pad(solid, 1, constant_values=1.0), 0.0)
    verts -= 1.0
    # Only the piece itself: the noise may leave crumbs hanging in the air.
    label, count = ndimage.label(solid < 0.0)
    if count > 1:
        biggest = 1 + np.argmax(np.bincount(label.ravel())[1:])
        solid = np.where((solid < 0.0) & (label != biggest), 0.01, solid)
        verts, faces, _, _ = measure.marching_cubes(np.pad(solid, 1, constant_values=1.0), 0.0)
        verts -= 1.0
    masks = np.zeros((len(verts), 3), np.float32)
    masks[:, 0] = ndimage.map_coordinates(broken, verts.T, order=1, mode="nearest")
    if granite is not None:
        masks[:, 1] = ndimage.map_coordinates(granite, verts.T, order=1, mode="nearest")
    return verts * grid.h + grid.lo, faces, masks


def step(a, width=0.012):
    return np.clip(0.5 + a / (2 * width), 0.0, 1.0).astype(np.float32)


def bar(points, radius=0.01, sides=6):
    """A reinforcing bar through `points`."""
    points = np.array(points, float)
    verts, faces = [], []
    for i, p in enumerate(points):
        d = points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]
        d /= np.linalg.norm(d)
        u = np.cross(d, (0.31, 0.2, 0.93))
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(p + radius * (math.cos(a) * u + math.sin(a) * v))
    for i in range(len(points) - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces += [(a, b, b + sides), (a, b + sides, a + sides)]
    end = (len(points) - 1) * sides
    for k in range(1, sides - 1):
        faces += [(0, k + 1, k), (end, end + k, end + k + 1)]
    return np.array(verts), np.array(faces)


def bent(start, heading, length, droop, rng, inside=0.14):
    """A bar's path: straight inside the concrete, then bent out of true."""
    d = np.array([math.cos(heading), math.sin(heading), 0.0])
    side = np.array([-d[1], d[0], 0.0])
    p = np.array(start, float)
    path = [p - d * inside, p]
    sway = rng.uniform(-0.5, 0.5)
    pieces = 5
    for i in range(1, pieces + 1):
        t = i / pieces
        turn = d + side * sway * t + np.array([0, 0, droop * t])
        p = p + turn / np.linalg.norm(turn) * length / pieces
        path.append(p)
    return path


def slab(outline, cast_edges, seed, bars, h=0.011):
    """A piece of quay deck lying on its back or face. `outline` is its plan;
    `cast_edges` are half-planes (nx, ny, d) that were joints: straight and clean."""
    xs, ys = zip(*outline)
    pad = 0.16
    g = Grid((min(xs) - pad, min(ys) - pad, -0.03), (max(xs) + pad, max(ys) + pad, THICK + 0.03), h, seed)
    # Fractures lean: the plan shifts with depth, by its own amount all round.
    lean = (g.z - THICK / 2) * 0.55
    fx = g.x + lean * g.noise(0.9, 40) + 0.05 * g.noise(0.35, 41)
    fy = g.y + lean * g.noise(0.9, 42) + 0.05 * g.noise(0.35, 43)
    crack = polygon(fx, fy, outline) + g.rough(1)
    top, under = g.z - THICK, -g.z
    # The underside was cast on rubble; the deck is floated nearly flat.
    under = under + 0.007 * g.noise(0.4, 50) + 0.0012 * g.noise(0.07, 51)
    top = top + 0.0025 * g.noise(0.3, 52)
    cast = np.maximum(top, under)
    for nx, ny, d in cast_edges:
        cast = np.maximum(cast, g.x * nx + g.y * ny - d + 0.003 * g.noise(0.15, 53))
    # Spalls: bites out of the arrises, deep in places and absent in others.
    bite = 0.045 * g.noise(0.22, 60) + 0.02 * g.noise(0.07, 61)
    spall = np.maximum((top + crack) * 0.72 + 0.012 + bite, (under + crack) * 0.72 + 0.004 + bite)
    for nx, ny, d in cast_edges:
        edge = g.x * nx + g.y * ny - d
        spall = np.maximum(spall, (top + edge) * 0.72 - 0.018 + bite)
    broken = np.maximum(crack, spall)
    parts = [mesh(g, np.maximum(cast, broken), step(broken - cast))]
    rng = np.random.default_rng((seed, 9))
    rods = [bar(bent((x, y, z), math.radians(a), length, droop, rng)) for x, y, z, a, length, droop in bars]
    return parts, rods


def slab_a():
    outline = [(-1.2, -0.62), (-0.55, -0.8), (0.1, -0.7), (0.62, -0.84), (1.18, -0.42), (0.98, 0.08), (1.22, 0.5),
               (0.6, 0.72), (0.05, 1.0), (-1.3, 1.0), (-1.3, 0.1)]
    bars = [(1.02, -0.2, 0.09, -8, 0.42, -0.35), (1.05, 0.28, 0.1, 12, 0.6, 0.7), (0.98, 0.05, 0.26, 4, 0.22, 0.3),
            (0.35, -0.72, 0.09, -84, 0.36, 0.5), (-0.25, -0.7, 0.09, -100, 0.55, -0.12), (-0.9, -0.66, 0.1, -92, 0.2, 0.2)]
    return slab(outline, [(0, 1, 0.78), (-1, 0, 1.12)], 11, bars)


def slab_b():
    outline = [(-0.78, -0.3), (-0.42, -0.62), (0.12, -0.5), (0.5, -0.72), (0.86, -0.3), (0.62, 0.12), (0.7, 0.42),
               (0.1, 0.58), (-0.3, 0.46), (-0.66, 0.6), (-0.9, 0.16)]
    bars = [(0.7, 0.05, 0.1, 5, 0.38, 0.6), (0.72, -0.22, 0.09, -14, 0.5, -0.05), (-0.78, 0.1, 0.24, 176, 0.24, 0.2),
            (-0.1, 0.5, 0.1, 95, 0.32, 0.9), (0.28, 0.5, 0.1, 82, 0.18, 0.1)]
    return slab(outline, [], 23, bars, 0.009)


def slab_c():
    outline = [(-0.6, -0.42), (0.0, -0.5), (0.52, -0.36), (0.3, 0.06), (0.12, 0.5), (-0.24, 0.36), (-0.44, 0.02)]
    bars = [(0.3, -0.1, 0.1, 25, 0.3, 0.8), (-0.45, -0.1, 0.1, 190, 0.26, 0.1), (0.0, 0.42, 0.22, 100, 0.2, -0.3)]
    return slab(outline, [(0, -1, 0.4)], 37, bars, 0.008)


def rotation(rx, ry, rz):
    c, s = np.cos(np.radians([rx, ry, rz])), np.sin(np.radians([rx, ry, rz]))
    x = np.array([[1, 0, 0], [0, c[0], -s[0]], [0, s[0], c[0]]])
    y = np.array([[c[1], 0, s[1]], [0, 1, 0], [-s[1], 0, c[1]]])
    z = np.array([[c[2], -s[2], 0], [s[2], c[2], 0], [0, 0, 1]])
    return z @ y @ x


def wall_lump():
    """Mass concrete of the dock wall, its granite coping still on, thrown over."""
    g = Grid((-1.15, -0.62, -0.55), (1.15, 0.62, 0.82), 0.013, 51)
    face = -g.y - 0.42 + 0.004 * g.noise(0.3, 1)
    crack = np.full(g.shape, -9.0, np.float32)
    for i, (n, d, big) in enumerate((((1, 0.12, 0.3), 0.8, 0.09), ((-1, 0.25, 0.22), 0.74, 0.1), ((0.1, 1, -0.2), 0.36, 0.08),
                                     ((0.25, 0.15, -1), 0.38, 0.1), ((-0.5, 0.3, -1), 0.5, 0.06), ((0.8, -0.5, -0.8), 0.78, 0.05))):
        n = np.array(n, float) / np.linalg.norm(n)
        crack = np.maximum(crack, g.x * n[0] + g.y * n[1] + g.z * n[2] - d + g.rough(100 + 10 * i, big))
    bed = g.z - 0.42
    bite = 0.05 * g.noise(0.25, 60) + 0.02 * g.noise(0.08, 61)
    crack = np.maximum(crack, (face + crack) * 0.72 + 0.01 + bite)
    wall = np.maximum(np.maximum(face, bed), crack)
    # Two coping stones, proud of the face, their top arris rounded by ropes.
    stones = np.full(g.shape, 9.0, np.float32)
    for i, (a, b, shift) in enumerate(((-0.98, -0.008, 0.0), (0.008, 0.86, 0.012))):
        rough = 0.004 * g.noise(0.12, 70 + i) + 0.002 * g.noise(0.04, 75 + i)
        q = [np.abs(g.x - (a + b) / 2) - (b - a) / 2, np.abs(g.y + 0.1 + shift) - 0.38, np.abs(g.z - 0.575) - 0.145]
        r = 0.028
        outside = np.sqrt(sum(np.maximum(v + r, 0.0) ** 2 for v in q)) - r
        stone = np.maximum(outside, np.maximum(np.maximum(q[0], q[1]), q[2])) + rough
        # The end stone lost its back corner; the other only chipped.
        n = np.array(((-0.75, 0.8, 0.25), (0.95, 0.35, 0.35))[i], float)
        n /= np.linalg.norm(n)
        cut = g.x * n[0] + (g.y + 0.1) * n[1] + (g.z - 0.55) * n[2] - (0.72, 0.78)[i] + g.rough(200 + 20 * i, 0.04, 0.012, 0.003)
        stones = np.minimum(stones, np.maximum(stone, cut))
    mortar = np.maximum(np.maximum(np.abs(g.x) - 0.02, np.abs(g.y + 0.1) - 0.35), np.abs(g.z - 0.57) - 0.13)
    body = np.minimum(wall, mortar)
    solid = np.minimum(body, stones)
    verts, faces, masks = mesh(g, solid, step(crack - np.maximum(face, bed)) * (stones > body), step(body - stones, 0.006))
    verts = verts @ rotation(-34, 9, 0).T
    verts[:, 2] -= np.percentile(verts[:, 2], 0.6)  # settled a little into the ground
    return [(verts, faces, masks)], []


def chunks():
    rng = np.random.default_rng(77)
    parts, placed = [], []
    sizes = [0.34, 0.27, 0.24, 0.2, 0.18, 0.16, 0.14, 0.13, 0.12, 0.11, 0.1, 0.09, 0.085, 0.08, 0.075, 0.07, 0.065, 0.06]
    for i, size in enumerate(sizes):
        half = size / 2
        g = Grid((-size * 0.85,) * 3, (size * 0.85,) * 3, max(size / 34, 0.004), 300 + i)
        solid = np.full(g.shape, -9.0, np.float32)
        for k in range(8):
            n = rng.normal(size=3) * (1.0, 0.8, 1.25)
            n /= np.linalg.norm(n)
            d = half * rng.uniform(0.6, 1.0)
            solid = np.maximum(solid, g.x * n[0] + g.y * n[1] + g.z * n[2] - d
                               + size * (0.10 * g.noise(size * 0.6, k * 5) + 0.05 * g.noise(size * 0.2, k * 5 + 1)))
        # Half of them kept a piece of the cast face.
        cast = g.z - half * (0.42 if i % 2 == 0 else 9)
        verts, faces, masks = mesh(g, np.maximum(solid, cast), step(solid - cast, 0.006))
        verts = verts @ rotation(*(rng.uniform(-22, 22, 2) if i % 2 == 0 else rng.uniform(0, 360, 2)), rng.uniform(0, 360)).T
        for _ in range(400):
            a, r = rng.uniform(0, 2 * math.pi), 0.95 * rng.uniform(0, 1) ** 0.6 * (0.55 if i < 3 else 1.0)
            x, y = r * math.cos(a), 0.75 * r * math.sin(a)
            if all(math.hypot(x - px, y - py) > 0.42 * (size + s) for px, py, s in placed):
                break
        placed.append((x, y, size))
        verts += (x, y, -np.percentile(verts[:, 2], 1.5))
        parts.append((verts, faces, masks))
    return parts, []


def rock_steps():
    """Jointed bedrock in three level treads of about 0.35 m, each block a
    little out of line with the next."""
    g = Grid((-1.75, -1.3, -0.3), (1.75, 1.3, 1.24), 0.0145, 91)
    rng = np.random.default_rng(91)
    turn = math.radians(11)
    wx, wy = g.x + 0.09 * g.noise(0.6, 1) + 0.12 * g.z, g.y + 0.10 * g.noise(0.6, 2)
    u, v = wx * math.cos(turn) + wy * math.sin(turn), wy * math.cos(turn) - wx * math.sin(turn)
    chip = 0.09 * g.noise(0.42, 3) + 0.03 * g.noise(0.13, 4)
    skin = 0.035 * (1.0 - 2.0 * np.abs(g.noise(0.33, 5))) + 0.012 * g.noise(0.11, 6)
    solid = np.full(g.shape, 9.0, np.float32)
    v0 = -1.12
    for tread, depth in enumerate((0.62, 0.66, 0.78)):
        u0, end = -1.45 + rng.uniform(0, 0.4), 1.5 - rng.uniform(0, 0.4)
        while u0 < end - 0.3:
            width = min(rng.choice((0.42, 0.6, 0.85, 1.15)) * rng.uniform(0.9, 1.1), end - u0)
            top = 0.355 * (tread + 1) + rng.uniform(-0.045, 0.03)
            front, back = v0 + rng.uniform(-0.17, 0.17), v0 + depth + 0.12
            tilt = ((u - u0) * rng.uniform(-0.05, 0.05) + (v - v0) * rng.uniform(-0.05, 0.05))
            slew = (u - u0 - width / 2) * rng.uniform(-0.32, 0.32)
            face = front + slew - v - rng.uniform(0.05, 0.4) * (top - g.z)  # leans back as it rises
            sides = np.maximum(np.maximum(u0 + 0.006 - u, u - u0 - width + 0.006), np.maximum(face, v - back))
            lid = g.z - top + tilt
            block = np.maximum(np.maximum(sides + skin, lid + 0.5 * skin), (sides + lid) * 0.72 + 0.03 + chip)
            solid = np.minimum(solid, block)
            u0 += width
        v0 += depth
    # The rock behind the joints, a hand's depth down.
    level = 0.355 * np.clip(np.floor((v + 1.12) / 0.66) + 1, 0, 3)
    core = np.maximum(np.maximum(np.abs(u) - 1.3, np.abs(v + 0.08) - 0.95), g.z - level + 0.07) + skin
    solid = np.maximum(np.minimum(solid, core), -0.27 - g.z)
    verts, faces, masks = mesh(g, solid, np.zeros(g.shape, np.float32), np.ones(g.shape, np.float32))
    return [(verts, faces, masks)], []


PIECES = {"rock_steps": rock_steps, "quay_slab_a": slab_a, "quay_slab_b": slab_b, "quay_slab_c": slab_c, "quay_wall_lump": wall_lump,
          "quay_chunks": chunks}
TEXTURE = {"rock_steps": 2048, "quay_slab_a": 2048, "quay_wall_lump": 2048}


def aggregate() -> Path:
    """The aggregate scan's maps, in the harbour textures' cache."""
    out = CACHE / AGGREGATE
    api = "https://api.polyhaven.com/files/" + AGGREGATE
    want = {"Diffuse": "diffuse", "Displacement": "height"}
    if not all((out / f"{name}_1k.jpg").exists() for name in want.values()):
        def fetch(url):
            return urllib.request.urlopen(
                urllib.request.Request(url, headers={"User-Agent": "asset-fetcher/1.0"}), timeout=120
            ).read()

        files = json.loads(fetch(api))
        out.mkdir(parents=True, exist_ok=True)
        for key, name in want.items():
            entry = files[key]["1k"]["jpg"]
            data = fetch(entry["url"])
            if hashlib.md5(data).hexdigest() != entry["md5"]:
                sys.exit(f"{AGGREGATE} {key} does not match its checksum")
            (out / f"{name}_1k.jpg").write_bytes(data)
    # One dressed stone of the granite scan, without the joints round it.
    side = Image.open(REPO / "godot/assets/textures/harbour/granite/albedo.jpg").convert("RGB")
    lines = np.asarray(side.convert("L"), np.float32)
    first = [int(np.argmin(lines.mean(axis)[: side.width // 3 * 3].reshape(3, -1).mean(0))) for axis in (0, 1)]
    third, inset = side.width // 3, 14
    stone = side.crop((first[0] + inset, first[1] + inset, first[0] + third - inset, first[1] + third - inset))
    square = Image.new("RGB", (2 * stone.width, 2 * stone.height))
    for i, piece in enumerate((stone, stone.transpose(Image.FLIP_LEFT_RIGHT))):
        square.paste(piece, (i * stone.width, 0))
        square.paste(piece.transpose(Image.FLIP_TOP_BOTTOM), (i * stone.width, stone.height))
    square.save(out / "granite.png")
    # Evenly grey, and paler than the weathered faces: a fresh break.
    grey = np.asarray(Image.open(out / "diffuse_1k.jpg").convert("L"), np.float32) / 255.0
    linear = np.where(grey <= 0.04045, grey / 12.92, ((grey + 0.055) / 1.055) ** 2.4)
    linear = (linear / linear.mean()) ** 1.1
    linear *= 0.152 / linear.mean()
    rgb = np.clip(linear[..., None] * np.array([1.0, 0.985, 0.94]), 0.02, 0.6)
    srgb = 1.055 * rgb ** (1 / 2.4) - 0.055
    Image.fromarray((srgb * 255 + 0.5).astype(np.uint8)).save(out / "grey_1k.png")
    return out


def build(name: str) -> str:
    parts, rods = PIECES[name]()
    with tempfile.TemporaryDirectory(prefix="quay-rubble-") as temp:
        arrays = {}
        for kind, group in (("part", parts), ("rod", rods)):
            for i, item in enumerate(group):
                for key, value in zip(("v", "f", "m"), item):
                    arrays[f"{kind}{i}_{key}"] = value.astype(np.int32 if key == "f" else np.float32)
        source = Path(temp) / "piece.npz"
        np.savez(source, **arrays)
        spec = {"name": name, "source": str(source), "tris": PROPS[name].tris, "size": TEXTURE.get(name, 1024),
                "rock": name.startswith("rock"), "aggregate": str(CACHE / AGGREGATE), "textures": str(REPO / "godot/assets/textures/harbour"),
                "out": str(REPO / "godot/assets/props" / name)}
        run = subprocess.run(
            ["blender", "-b", "-t", "4", "--python-exit-code", "1", "--python", str(REPO / "tools/bake_quay_rubble.py"),
             "--", json.dumps(spec)], capture_output=True, text=True, timeout=600)
    if run.returncode:
        return f"{name}: FAILED\n{run.stdout[-1500:]}{run.stderr[-2500:]}"
    return "\n".join(line for line in run.stdout.splitlines() if line.startswith(name))


def main() -> None:
    names = sys.argv[1:] or list(PIECES)
    aggregate()
    with ThreadPoolExecutor(2) as pool:
        reports = list(pool.map(build, names))
    print("\n".join(reports))
    if any("FAILED" in r for r in reports):
        sys.exit(1)


if __name__ == "__main__":
    main()
