"""Simulate a smoke grenade's cloud in Blender and bake it to 3D textures.

    BLENDER=<blender 4.5> blender -b --factory-startup --python tools/build_smoke_volume.py -- [--quick] [--skip-sim]

Use an official Blender 4.5 build (blender.org): some Linux distributions'
Blender packages crash as soon as Mantaflow starts.

A canister at the middle of the domain throws thick smoke out on every side for
a second (Mantaflow, with its noise upres), and it rolls up into lobes. One
frame of that gas is stretched, by direction, to fill a unit ball evenly, since
the game draws a round cloud whose size it sets itself, and written as two
stacks of slices (Godot's Texture2DArray and Texture3D importers cut them up
again):

    smoke_volume.png          RGBA. RGB: which way the light gets in (the
                              slope of A over the sphere of directions, 0.5 is
                              none). A: how much of it, averaged over every
                              direction. Together they are the first four terms
                              of the light that reaches a point of the cloud
                              through the smoke round it, from any side:
                              `A + dot(RGB * 2 - 1, to_light)`.
    smoke_volume_density.png  Grey: how thick the smoke is.

Both are SIZE cubed.

`shaders/smoke_core.gdshader` marches a few steps through them to colour the
cloud. They never decide what it hides: that is a plain sum
(`equipment::smoke_depth`).

The simulation goes to SMOKE_CACHE (default ~/.cache/shooter-smoke), not the
repository. Original, CC0.
"""

from __future__ import annotations

import math
import os
import random
import shutil
import sys
from pathlib import Path

import bpy
import numpy as np
import openvdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_flipbooks as fb  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = Path(os.environ.get("SMOKE_OUT", ROOT / "godot" / "assets" / "textures" / "effects"))
CACHE = Path(os.environ.get("SMOKE_CACHE", Path.home() / ".cache" / "shooter-smoke"))
ARGS = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
QUICK = "--quick" in ARGS

# The domain, in units of the cloud's radius, and the frame that is kept.
REACH = 2.0
FRAMES = 60
KEEP = 52
RESOLUTION = 72 if QUICK else 128
SIZE = 128
# How much light a radius of the thickest smoke stops, for the baked light:
# over any distance, and how much more of it close by. Thinner than the cloud
# is for sight, since real smoke scatters light on and its shaded side is grey,
# not black; thick close by, so the creases between lobes are drawn.
THICKNESS = 4.0
CLOSE_THICKNESS = 30.0
CLOSE_STEPS = (0.022, 8)
FAR_STEPS = (0.07, 14)


def simulate() -> Path:
    book = fb.Flipbook(
        centre=(0, 0, 0),
        size=(REACH * 2,) * 3,
        resolution=RESOLUTION,
        noise=0 if QUICK else 2,
        frames=FRAMES,
        first=1,
        step=1,
        across=1,
        down=1,
        cell=16,
        samples=1,
        setup=flows,
        domain={"vorticity": 0.35, "alpha": 0.15, "beta": 0.05, "use_adaptive_timesteps": True, "cfl_condition": 3.0},
    )
    fb.CACHE = CACHE
    fb.simulate(book, "cloud")
    return CACHE / "cloud" / "sim"


def flows(_book: fb.Flipbook) -> None:
    rng = random.Random(4)
    # Many small jets on a ball, each its own way: every one rolls up into a
    # lobe of its own.
    count = 26
    for i in range(count):
        y = 1 - 2 * (i + 0.5) / count
        turn = i * math.pi * (3 - math.sqrt(5)) + rng.uniform(-0.25, 0.25)
        flat = math.sqrt(1 - y * y)
        way = (math.cos(turn) * flat, math.sin(turn) * flat, y)
        size = rng.uniform(0.13, 0.24)
        jet = fb.blob(f"Jet{i}", tuple(0.42 * w for w in way), size, i, 0.5)
        speed = rng.uniform(1.6, 3.2)
        fb.make_flow(
            jet,
            density=1.0,
            temperature=0.0,
            velocity=tuple(speed * w for w in way),
            velocity_random=0.6,
            texture=fb.flow_texture(f"Grain{i}", rng.uniform(0.15, 0.3), 1.6),
            on=(1 + rng.randrange(3), rng.randrange(14, 26)),
        )


def load(sim: Path, frame: int) -> np.ndarray:
    folder = sim / ("data" if QUICK else "noise")
    path = next(folder.glob(f"*_{frame:04d}.vdb"))
    grids = {g.name: g for g in openvdb.readAllGridMetadata(str(path))}
    grid = openvdb.read(str(path), "density" if "density" in grids else "density_noise")
    lo, hi = grid.evalActiveVoxelBoundingBox()
    full = RESOLUTION * (1 if QUICK else 2)
    out = np.zeros((full,) * 3, np.float32)
    grid.copyToArray(out, ijk=(0, 0, 0))
    fb.log("density", path.name, "active", lo, hi, "max", float(out.max()))
    return out


def sample(field: np.ndarray, p: np.ndarray) -> np.ndarray:
    """Trilinear, with zero outside. `p` is in voxels (x, y, z)."""
    n = field.shape[0]
    i = np.floor(p).astype(np.int32)
    f = p - i
    total = np.zeros(p.shape[:-1], np.float32)
    for corner in range(8):
        o = np.array([corner & 1, corner >> 1 & 1, corner >> 2 & 1])
        at = i + o
        inside = np.all((at >= 0) & (at < n), axis=-1)
        w = np.prod(np.where(o == 1, f, 1 - f), axis=-1)
        c = np.clip(at, 0, n - 1)
        total += np.where(inside, w * field[c[..., 0], c[..., 1], c[..., 2]], 0)
    return total


def ball(n: int) -> np.ndarray:
    """Voxel middles of an n-cubed grid over the unit ball's box."""
    a = (np.arange(n) + 0.5) / n * 2 - 1
    return np.stack(np.meshgrid(a, a, a, indexing="ij"), -1).astype(np.float32)


def fill_ball(gas: np.ndarray) -> np.ndarray:
    """The gas stretched along each direction so its edge, smoothed over
    neighbouring directions, lies just inside the unit sphere."""
    n = gas.shape[0]
    ways = fibonacci(1500)
    steps = np.linspace(0.05, REACH, 140)
    p = ways[:, None] * steps[None, :, None]
    along = sample(gas, (p / REACH * 0.5 + 0.5) * n - 0.5)
    # How far out the smoke reaches: where all but 6% of it lies nearer in.
    mass = np.cumsum(along, axis=1)
    edge = steps[np.argmax(mass >= mass[:, -1:] * 0.94, axis=1)]
    q = ball(SIZE)
    r = np.linalg.norm(q, axis=-1)
    d = q / np.maximum(r, 1e-4)[..., None]
    reach = np.empty_like(r)
    flat, out = d.reshape(-1, 3), reach.reshape(-1)
    for at in range(0, len(flat), 60000):
        w = np.exp(((flat[at : at + 60000] @ ways.T) - 1) * 14)
        out[at : at + 60000] = (w @ edge) / w.sum(1)
    fb.log("reach", float(edge.min()), float(np.median(edge)), float(edge.max()))
    p = q * (reach / 0.9)[..., None]
    dense = sample(gas, (p / REACH * 0.5 + 0.5) * n - 0.5)
    dense = np.clip(dense / np.quantile(dense[r < 0.9], 0.85), 0, 1)
    return np.where(r < 1, dense, 0)


def fibonacci(count: int) -> np.ndarray:
    i = np.arange(count) + 0.5
    y = 1 - 2 * i / count
    turn = i * math.pi * (3 - math.sqrt(5))
    flat = np.sqrt(1 - y * y)
    return np.stack([np.cos(turn) * flat, np.sin(turn) * flat, y], -1).astype(np.float32)


def moved(field: np.ndarray, by: np.ndarray) -> np.ndarray:
    """`field` read `by` voxels further along, zero outside."""
    n = field.shape[0]
    for axis in range(3):
        whole = math.floor(by[axis])
        part = float(by[axis] - whole)
        out = np.zeros_like(field)
        for step, share in ((whole, 1 - part), (whole + 1, part)):
            if abs(step) >= n or share == 0:
                continue
            here, there = [slice(None)] * 3, [slice(None)] * 3
            here[axis] = slice(max(-step, 0), n - max(step, 0))
            there[axis] = slice(max(step, 0), n - max(-step, 0))
            out[tuple(here)] += share * field[tuple(there)]
        field = out
    return field


def light(dense: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How much light reaches each voxel, averaged over all directions, and its
    slope over them (the first two orders of the sphere's harmonics)."""
    n = dense.shape[0]
    ways = fibonacci(32)
    mean = np.zeros_like(dense)
    slope = np.zeros((*dense.shape, 3), np.float32)
    for way in ways:
        gone = np.zeros_like(dense)
        at = 0.0
        for (stride, count), close in ((CLOSE_STEPS, CLOSE_THICKNESS), (FAR_STEPS, 0.0)):
            for i in range(count):
                stops = THICKNESS + close * (1 - i / count)
                gone += moved(dense, way * (at + stride / 2) * n / 2) * stride * stops
                at += stride
        through = np.exp(-gone)
        mean += through / len(ways)
        slope += 3 * through[..., None] * way / len(ways)
    return mean, slope


def write(path: Path, volume: np.ndarray, across: int) -> None:
    """Slices along the game's Z, left to right and top to bottom. Blender's Z
    is up; the game's is Y. One channel is written as grey, so the game keeps
    it in a quarter of the memory."""
    # Volume axes (x, y, z) in Blender: the game's (x, y, z) are (x, z, -y).
    game = np.transpose(volume, (0, 2, 1, 3))[:, :, ::-1]
    n, channels = game.shape[0], game.shape[-1]
    down = n // across
    sheet = np.zeros((down * n, across * n, channels), np.float32)
    for k in range(n):
        row, col = divmod(k, across)
        # Rows of the picture run down the game's Y as the texture's V does.
        sheet[row * n : (row + 1) * n, col * n : (col + 1) * n] = np.transpose(game[:, :, k], (1, 0, 2))
    fb.save_png(path, sheet)
    fb.log("wrote", path, sheet.shape)


def main() -> None:
    sim = CACHE / "cloud" / "sim"
    if "--skip-sim" not in ARGS:
        shutil.rmtree(CACHE, ignore_errors=True)
        sim = simulate()
    dense = fill_ball(load(sim, KEEP))
    mean, slope = light(dense)
    fb.log("light", float(mean.min()), float(mean.max()), "slope", float(np.abs(slope).max()))
    turned = np.stack([slope[..., 0], slope[..., 2], -slope[..., 1]], -1)
    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT / "smoke_volume.png", np.concatenate([np.clip(turned * 0.5 + 0.5, 0, 1), mean[..., None]], -1), 8)
    write(OUT / "smoke_volume_density.png", dense[..., None], 8)


main()
