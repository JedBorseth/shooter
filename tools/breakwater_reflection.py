"""Bake the surroundings the road tankers' polished barrels reflect.

A mirror finish reads by what it reflects. The map has no reflection probes
on Medium (a probe on High cost 0.45 ms and the barrels still read as a
smear), so shaders/polished_alu.gdshader reflects a panorama baked from the
map itself: two equirectangular views stacked in one texture,
godot/assets/maps/breakwater/alu_reflection.png (2048 x 2048),

- top half: the truck yard, from beside the gate (the yard and lorry park
  tankers, and any tanker in the open);
- bottom half: a bay under the loading rack's canopy (its soffit, columns,
  the island and the other bay).

Red's half of the map is Blue's turned half round, so the shader turns the
reflected direction for barrels on Red's side and reuses the same views.

Run from the repository root (needs a display and a GPU, like every
capture; it holds the realism GPU lock if one is given in GPU_LOCK):

    python3 tools/breakwater_reflection.py            # capture and compose
    python3 tools/breakwater_reflection.py --compose  # compose existing faces

Each view is six 90-degree faces at 1024 x 1024 taken with
godot/tests/capture_view.gd at the map's Medium look, with the exposure the
first face settled on held for the rest (CAPTURE_FREEZE), so the two views
keep their true brightness against each other. Faces are composed with
numpy; images are read and written with ImageMagick (`convert`).
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "godot/assets/maps/breakwater/alu_reflection.png"
FACES_DIR = Path(os.environ.get("FACES_DIR", REPO / "godot/.godot/breakwater_reflection"))
WIDTH = 2048
# Where each view is taken: feet position (the eye is 1.68 m above: 2.3 m,
# a barrel's middle). The yard view stands clear of the yard's tanker; the
# rack view in the bay's drive lane beside Blue's tanker.
VIEWS = {"yard": (-34.5, 0.62, 2.0), "rack": (-2.13, 0.62, 8.64)}
FACES = {"n": (0.0, 0.0), "e": (90.0, 0.0), "s": (180.0, 0.0), "w": (270.0, 0.0), "u": (0.0, 89.9),
         "d": (0.0, -89.9)}


def capture() -> None:
    views = ";".join(f"{name}_{k}:{x},{y},{z},{h},{p},90" for name, (x, y, z) in VIEWS.items()
                     for k, (h, p) in FACES.items())
    env = dict(os.environ, CAPTURE_DIR=str(FACES_DIR), CAPTURE_PRESET="medium", CAPTURE_MAP="breakwater",
               CAPTURE_VIEWS=views, CAPTURE_SETTLE="4", CAPTURE_FREEZE="1")
    cmd = ["xvfb-run", "-a", "-s", "-screen 0 1920x1080x24", "godot", "--path", str(REPO / "godot"),
           "--resolution", "1024x1024", "--audio-driver", "Dummy", "--script", "res://tests/capture_view.gd"]
    if os.environ.get("GPU_LOCK"):
        cmd = ["flock", os.environ["GPU_LOCK"], *cmd]
    subprocess.run(cmd, env=env, check=True)


def _load(path: Path) -> np.ndarray:
    w, h = (int(v) for v in subprocess.run(["identify", "-format", "%w %h", str(path)], capture_output=True,
                                           text=True, check=True).stdout.split())
    raw = subprocess.run(["convert", str(path), "-depth", "8", "rgb:-"], capture_output=True, check=True).stdout
    img = np.frombuffer(raw, np.uint8).reshape(h, w, 3).astype(np.float32)
    # Paint the crosshair out of the middle with the ring round it.
    c, r = w // 2, max(22, w // 23)
    ring = np.concatenate([img[c - r - 4:c - r, c - r:c + r].reshape(-1, 3),
                           img[c + r:c + r + 4, c - r:c + r].reshape(-1, 3)])
    img[c - r:c + r, c - r:c + r] = np.median(ring, axis=0)
    return img


def _basis(heading: float, pitch: float) -> np.ndarray:
    """The camera's basis as capture_view.gd sets it: rotation (pitch,
    -heading, 0) in Godot's YXZ order."""
    h, p = math.radians(-heading), math.radians(pitch)
    ry = np.array([[math.cos(h), 0.0, math.sin(h)], [0.0, 1.0, 0.0], [-math.sin(h), 0.0, math.cos(h)]])
    rx = np.array([[1.0, 0.0, 0.0], [0.0, math.cos(p), -math.sin(p)], [0.0, math.sin(p), math.cos(p)]])
    return ry @ rx


def equirect(name: str, width: int) -> np.ndarray:
    """One view as an equirectangular image, width x width/2: u is the
    heading (0 at -Z, a quarter at +X), v runs from straight up to down."""
    height = width // 2
    j, i = np.meshgrid(np.arange(width), np.arange(height))
    lon = (j + 0.5) / width * 2.0 * math.pi
    lat = math.pi / 2.0 - (i + 0.5) / height * math.pi
    dirs = np.stack([np.sin(lon) * np.cos(lat), np.sin(lat), -np.cos(lon) * np.cos(lat)], -1)
    out = np.zeros((height, width, 3), np.float32)
    best = np.full((height, width), -2.0)
    for key, (heading, pitch) in FACES.items():
        img = _load(FACES_DIR / f"{name}_{key}.png")
        local = dirs @ _basis(heading, pitch)
        fwd = -local[..., 2]
        # Stay a little inside each face: the frame's outermost pixels carry
        # the post effects' edge artefacts.
        x = local[..., 0] / np.maximum(fwd, 1e-6) * 0.985
        y = local[..., 1] / np.maximum(fwd, 1e-6) * 0.985
        ok = (fwd > best) & (fwd > 0.0) & (np.abs(x) <= 1.0) & (np.abs(y) <= 1.0)
        h_, w_ = img.shape[:2]
        px = np.clip((x + 1.0) / 2.0 * (w_ - 1), 0, w_ - 1)
        py = np.clip((1.0 - y) / 2.0 * (h_ - 1), 0, h_ - 1)
        x0, y0 = np.floor(px).astype(int), np.floor(py).astype(int)
        x1, y1 = np.minimum(x0 + 1, w_ - 1), np.minimum(y0 + 1, h_ - 1)
        fx, fy = (px - x0)[..., None], (py - y0)[..., None]
        val = (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x1] * fx * (1 - fy) + img[y1, x0] * (1 - fx) * fy
               + img[y1, x1] * fx * fy)
        out[ok] = val[ok]
        best[ok] = fwd[ok]
    return out


def compose() -> None:
    full = np.concatenate([equirect(name, WIDTH) for name in VIEWS], 0).clip(0, 255).astype(np.uint8)
    subprocess.run(["convert", "-size", f"{WIDTH}x{full.shape[0]}", "-depth", "8", "rgb:-", str(OUT)],
                   input=full.tobytes(), check=True)
    print(f"wrote {OUT.relative_to(REPO)} ({full.shape[1]} x {full.shape[0]})")


if __name__ == "__main__":
    if "--compose" not in sys.argv:
        capture()
    compose()
