"""The two tiling sheets ropes and nets repeat along, drawn as relief: rope_*
(1024 x 512: a hemp strip over a plain light one the vertex colours dye) and
net_* (1024 square, 0.4 m: knotted twine; behind its holes, the net under it,
for the solid core of a heap)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

HEMP, PLAIN = (0.53, 0.97), (0.03, 0.47)  # v of each strip, from the bottom


def noise(shape, cells, rng):
    """Smooth tiling noise, 0 to 1, `cells` = (down, across)."""
    grid = rng.random(cells)
    out = grid
    for axis in (0, 1):
        n, c = shape[axis], cells[axis]
        t = np.arange(n) / n * c
        i = t.astype(int)
        f = t - i
        f = f * f * (3 - 2 * f)
        a, b = np.take(out, i % c, axis), np.take(out, (i + 1) % c, axis)
        f = f[:, None] if axis == 0 else f[None, :]
        out = a * (1 - f) + b * f
    return out


def srgb(linear):
    linear = np.clip(linear, 0, 1)
    return (np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


def relief(height, strength):
    """OpenGL normals of a tiling height (rows run down)."""
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * 0.5 * strength
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * 0.5 * strength
    n = np.stack([-dx, dy, np.ones_like(dx)], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    return ((n * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)


def rope(out: Path):
    rng = np.random.default_rng(4)
    h, w = 256, 1024
    live = 226  # rows of one turn round the rope
    v = (np.arange(h) - (h - live) / 2) / live
    u = np.arange(w) / w
    U, V = np.meshgrid(u, v)
    wrapped = np.floor((V % 1.0) * live).astype(int) % live
    rows = {"diff": [], "nor": [], "arm": []}
    for hemp in (True, False):
        wobble = 0.05 * (noise((live, w), (3, 9), rng)[wrapped, np.arange(w)[None, :]] - 0.5)
        p = (V * 3 + U * 12 + wobble) % 1.0
        strand = np.sqrt(np.clip(1 - (2 * p - 1) ** 2, 0, 1))
        yarns = 21
        q = (V * yarns - U * 5 + 3 * wobble) % 1.0
        yarn = np.sqrt(np.clip(1 - (2 * q - 1) ** 2, 0, 1))
        fibre = noise((live, w), (113, 40), rng)[wrapped, np.arange(w)[None, :]]
        fine = noise((live, w), (113, 170), rng)[wrapped, np.arange(w)[None, :]]
        broad = noise((live, w), (3, 8), rng)[wrapped, np.arange(w)[None, :]]
        height = strand * 26 + yarn * strand * (3.0 if hemp else 2.0) + (fibre - 0.5) * (5 if hemp else 2) + (fine - 0.5) * (3 if hemp else 1)
        which = np.floor(V * yarns - U * 5 + 3 * wobble).astype(int) % yarns
        tone = 0.86 + 0.28 * rng.random(yarns)[which]
        shade = (0.32 + 0.68 * strand**0.8) * (0.78 + 0.22 * yarn) * tone * (0.75 + 0.5 * fibre) * (0.8 + 0.4 * broad)
        if hemp:
            colour = np.array([0.30, 0.215, 0.125]) * shade[..., None]
            grey = colour @ np.array([0.3, 0.6, 0.1])
            colour += (grey[..., None] * np.array([1.0, 0.97, 0.9]) - colour) * (0.55 * broad)[..., None]
        else:
            colour = np.array([0.62, 0.62, 0.60]) * shade[..., None]
        rows["diff"].append(srgb(colour))
        rows["nor"].append(relief(height, 0.55))
        rough = 0.82 + 0.14 * (1 - strand) if hemp else 0.52 + 0.3 * (1 - strand)
        rows["arm"].append((np.stack([0.4 + 0.6 * strand, rough, 0 * rough], -1) * 255).astype(np.uint8))
    for kind, name in (("diff", "diff"), ("nor", "nor_gl"), ("arm", "arm")):
        Image.fromarray(np.concatenate(rows[kind], 0)).save(out / f"rope_{name}.jpg", quality=93)


def mesh_layer(n, cells, twine, rng, shift=(0.0, 0.0), sag=0.16):
    """(height, along) of one net: `cells` diamonds a tile, twine as a share of
    a cell; height is 0 off the twine."""
    x, y = np.meshgrid(np.arange(n) / n, np.arange(n) / n)
    wx = sag * (noise((n, n), (cells // 2, cells // 2), rng) - 0.5) + 0.07 * (noise((n, n), (cells * 2, cells * 2), rng) - 0.5)
    wy = sag * (noise((n, n), (cells // 2, cells // 2), rng) - 0.5) + 0.07 * (noise((n, n), (cells * 2, cells * 2), rng) - 0.5)
    a = (x + y) * cells + wx + shift[0]
    b = (x - y) * cells + wy + shift[1]
    da, db = np.abs((a + 0.5) % 1.0 - 0.5), np.abs((b + 0.5) % 1.0 - 0.5)
    ha = np.sqrt(np.clip(1 - (da / twine) ** 2, 0, 1))
    hb = np.sqrt(np.clip(1 - (db / twine) ** 2, 0, 1))
    knot = np.sqrt(np.clip(1 - (np.hypot(da, db) / (twine * 2.3)) ** 2, 0, 1))
    ply = np.where(ha > hb, np.sin((b * 11 + da / twine * 0.8) * 2 * np.pi), np.sin((a * 11 + db / twine * 0.8) * 2 * np.pi))
    lumps = np.sin((da - db) / twine * 3.0) * 0.12
    height = np.maximum(np.maximum(ha, hb) * (1 + 0.13 * ply), knot * (1.55 + lumps))
    return height * (np.maximum(np.maximum(ha, hb), knot) > 0), np.maximum(np.maximum(ha, hb), knot)


def net(out: Path):
    n, cells = 1024, 6
    rng = np.random.default_rng(8)
    wear = noise((n, n), (5, 5), rng)
    grit = noise((n, n), (180, 180), rng)
    top, cover = mesh_layer(n, cells, 0.066, rng)
    under = np.full((n, n), -4.0)
    tone = np.full((n, n), 0.05)
    for layer in range(5, 0, -1):
        other, _ = mesh_layer(n, cells + (layer % 3) * 1, 0.085, rng, (0.31 * layer, 0.47 * layer), 0.5)
        shade = 0.62 - 0.095 * layer
        on = other > 0.12
        under = np.where(on, other - layer * 1.1, under)
        tone = np.where(on, shade * (0.5 + 0.5 * np.minimum(other, 1)), tone * 0.86)
    on = cover > 0.05
    height = np.where(on, top + 0.3, under)
    colour = np.where(on, (0.42 + 0.5 * np.minimum(top, 1.3)) * 0.92, tone) * (0.78 + 0.25 * wear) * (0.85 + 0.3 * grit)
    colour = colour[..., None] * np.array([0.66, 0.66, 0.63])
    dirt = np.clip(wear * 1.6 - 0.75, 0, 0.6)[..., None]
    colour = colour * (1 - dirt) + colour.mean(-1, keepdims=True) * np.array([0.8, 0.66, 0.46]) * dirt
    # A soft edge: far off, where the twine is thinner than a pixel, the net
    # thins out instead of vanishing all at once.
    alpha = np.clip(cover * 1.9, 0, 1) * 0.8 + 0.2
    alpha = np.where(cover > 0, np.maximum(alpha, 0.45), 0.17 + 0.12 * wear)
    rgba = np.concatenate([srgb(colour), (alpha * 255).astype(np.uint8)[..., None]], -1)
    Image.fromarray(rgba, "RGBA").save(out / "net_diff.png", optimize=True)
    Image.fromarray(relief(height, 5.0)).save(out / "net_nor_gl.jpg", quality=92)


def write(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    rope(out)
    net(out)
