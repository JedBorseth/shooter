# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow>=11", "numpy>=2", "scipy"]
# ///
"""Grow the overgrowth: ivy, shrubs, weeds, grass, moss, leaves and seaweed.

    uv run tools/build_plants.py              # atlases and every plant
    uv run tools/build_plants.py ivy_sheet    # these plants, on the atlases there are
    uv run tools/build_plants.py --atlas      # the atlases only

Writes godot/assets/props/overgrowth/: the two atlases every plant shares
(tools/plant_atlas.py composites them from CC0 leaf scans), a material for each,
and a glTF for each entry of tools/prop_library.py with generator
"build_plants". One mesh, one surface, one material each.

Every plant carries three levels of detail in one mesh: UV2.x holds the level
(whole part) and the wind sway in metres (fraction); far levels are fewer and
larger cards, so they cover what the near ones do. godot/tools/foliage_import.gd
turns them into Godot LODs. Everything is seeded: a rebuild writes the same file.

Axes are Godot's: y up, z out of the wall towards the viewer.
Then import, and run `python3 tools/prop_catalog.py --write`.
"""

from __future__ import annotations

import json
import math
import sys
import zlib
from pathlib import Path

import numpy as np
from scipy import ndimage

sys.path.insert(0, str(Path(__file__).resolve().parent))
import plant_atlas  # noqa: E402
from prop_library import PROPS, folder  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "godot/assets/props/overgrowth"
TILES = OUT / "tiles.json"
UP, OUTWARD = np.array([0.0, 1, 0]), np.array([0.0, 0, 1])


def pick(rng, items):
    return items[rng.integers(len(items))]


def unit(v):
    v = np.asarray(v, float)
    return v / max(np.linalg.norm(v), 1e-9)


def spin(v, axis, angle):
    """`v` turned about the unit `axis`."""
    c, s = math.cos(angle), math.sin(angle)
    return v * c + np.cross(axis, v) * s + axis * (axis @ v) * (1 - c)


class Plant:
    def __init__(self, name: str, tiles: dict, atlas: str, shadow=True, reach=0.0, lods=(12.0, 28.0)):
        self.name, self.tiles, self.atlas = name, tiles[atlas], atlas
        self.shadow, self.reach, self.lods = shadow, reach, lods
        self.rng = np.random.default_rng(zlib.crc32(name.encode()))
        self.data = {k: [] for k in ("p", "n", "t", "uv", "uv2", "c")}
        self.index: list[np.ndarray] = []
        self.count = 0

    def grid(self, tile, points, normals, tint, lod=0, sway=0.0, flip=False, u=(0.0, 1.0), v=(0.0, 1.0)):
        """A rows x columns sheet of the tile, first row at its bottom edge.
        `tint` and `sway` may be per row."""
        points, normals = np.asarray(points, float), np.asarray(normals, float)
        rows, cols = points.shape[:2]
        x0, y0, x1, y1 = self.tiles[tile]["uv"]
        inset = 0.6 / plant_atlas.SIZE
        us = np.linspace(*u, cols)
        us = 1 - us if flip else us
        vs = np.linspace(*v, rows)
        uu = x0 + inset + us * (x1 - x0 - 2 * inset)
        vv = y1 - inset - vs * (y1 - y0 - 2 * inset)
        uv = np.stack(np.broadcast_arrays(uu[None], vv[:, None]), -1)
        across = np.gradient(points, axis=1) * (-1 if flip else 1)
        along = np.gradient(points, axis=0)
        n = normals / np.maximum(np.linalg.norm(normals, axis=-1, keepdims=True), 1e-9)
        t = across - n * (across * n).sum(-1, keepdims=True)
        t /= np.maximum(np.linalg.norm(t, axis=-1, keepdims=True), 1e-9)
        w = np.sign((np.cross(n, t) * along).sum(-1, keepdims=True))
        w[w == 0] = 1
        tint = np.asarray(tint, float)
        if tint.ndim < 3:
            tint = np.broadcast_to(tint.reshape(-1, 1, 3) if tint.ndim == 2 else tint, (rows, cols, 3))
        sway = np.broadcast_to(np.asarray(sway, float).reshape(-1, 1), (rows, cols))
        info = np.stack([lod + np.clip(sway, 0, 0.9), np.full((rows, cols), self.tiles[tile]["thin"])], -1)
        i = np.arange(rows * cols).reshape(rows, cols)
        a, b, c, d = i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]
        self._add(points, n, np.concatenate([t, w], -1), uv, info, tint,
                  np.concatenate([np.stack([a, b, c], -1).reshape(-1, 3), np.stack([a, c, d], -1).reshape(-1, 3)]))

    def _add(self, p, n, t, uv, uv2, c, index):
        for key, value, width in (("p", p, 3), ("n", n, 3), ("t", t, 4), ("uv", uv, 2), ("uv2", uv2, 2), ("c", c, 3)):
            self.data[key].append(np.asarray(value, float).reshape(-1, width))
        self.index.append(np.asarray(index) + self.count)
        self.count += np.asarray(p).reshape(-1, 3).shape[0]

    def card(self, tile, centre, up, face, w, h, bent=None, bend=0.65, crown=0.0, tint=(1, 1, 1), lod=0,
             sway=0.0, flip=False):
        """A card about its centre; with a `crown` its middle stands out by that
        share of its width, as a pyramid of four triangles. Its normals lean
        by `bend` from its own face to `bent`."""
        face = unit(face)
        up = unit(up - face * (up @ face))
        right = np.cross(up, face)
        normal = unit(face * (1 - bend) + unit(bent if bent is not None else face) * bend)
        tint = np.asarray(tint, float)
        corners = [[centre - right * w / 2 - up * h / 2, centre + right * w / 2 - up * h / 2],
                   [centre - right * w / 2 + up * h / 2, centre + right * w / 2 + up * h / 2]]
        if not crown:
            self.grid(tile, corners, np.broadcast_to(normal, (2, 2, 3)), tint, lod, sway, flip)
            return
        first = self.count
        ring = [[normal + (right * x + up * y) * 0.28 for x in (-1, 1)] for y in (-1, 1)]
        self.grid(tile, corners, ring, tint * 0.84, lod, sway, flip)
        # Swap the two triangles for four about a raised middle.
        self.index.pop()
        x0, y0, x1, y1 = self.tiles[tile]["uv"]
        tangent = unit(right - normal * (right @ normal)) * (-1 if flip else 1)
        side = np.sign(np.cross(normal, tangent) @ up) or 1
        a, b, c, d = first, first + 1, first + 3, first + 2
        middle = self.count
        self._add(centre + face * crown * w, normal, [*tangent, side], [(x0 + x1) / 2, (y0 + y1) / 2],
                  [lod + float(np.max(sway)), self.tiles[tile]["thin"]], tint * 1.08,
                  np.array([[a, b, middle], [b, c, middle], [c, d, middle], [d, a, middle]]) - middle)

    def blade(self, tile, foot, up, face, w, h, rows=2, droop=0.0, bent=None, bend=0.65, tint=(1, 1, 1), lod=0,
              sway=0.0, flip=False, foot_shade=1.0, taper=1.0, cup=0.0):
        """A card that stands on its foot and droops over along `face`'s
        far side: it bends by `droop` radians by its tip. `sway` is the tip's."""
        face, up = unit(face), unit(up)
        right = unit(np.cross(up, face))
        face = np.cross(right, up)
        points, normals = [], []
        at = np.asarray(foot, float)
        for i in range(rows + 1):
            f = i / rows
            a = droop * f
            here_up = up * math.cos(a) + face * math.sin(a) * (-1)
            here_face = face * math.cos(a) + up * math.sin(a)
            if i:
                at = at + here_up * h / rows
            n = unit(here_face * (1 - bend) + (unit(bent) if bent is not None else here_face) * bend)
            half = w / 2 * (1 + (taper - 1) * f)
            if cup:
                points.append([at - right * half + here_face * cup * w, at, at + right * half + here_face * cup * w])
                normals.append([n + right * 0.3, n, n - right * 0.3])
            else:
                points.append([at - right * half, at + right * half])
                normals.append([n, n])
        f = np.linspace(0, 1, rows + 1)
        shades = np.asarray(tint)[None] * (foot_shade + (1 - foot_shade) * np.clip(f * 2.2, 0, 1))[:, None]
        self.grid(tile, points, normals, shades, lod, sway * f**1.5, flip)

    def tube(self, tile, points, r0, r1, sides=4, tint=(1, 1, 1), lod=0, sway=0.0, turns=1.0):
        points = np.asarray(points, float)
        along = np.gradient(points, axis=0)
        ref = np.array([0.31, 0.17, 0.93])
        rows, normals = [], []
        for i, p in enumerate(points):
            d = unit(along[i])
            a = unit(np.cross(d, ref))
            b = np.cross(d, a)
            r = r0 + (r1 - r0) * i / (len(points) - 1)
            ring = [a * math.cos(k / sides * math.tau) + b * math.sin(k / sides * math.tau) for k in range(sides + 1)]
            rows.append([p + q * r for q in ring])
            normals.append(ring)
        f = np.linspace(0, 1, len(points))
        self.grid(tile, rows, normals, tint, lod, sway * f**1.5, v=(0, turns))

    def triangles(self, lod: int) -> int:
        level = np.concatenate(self.data["uv2"])[:, 0].astype(int)
        return int((level[np.concatenate(self.index)[:, 0]] == lod).sum())

    def write(self) -> None:
        arrays = {k: np.concatenate(v).astype("<f4") for k, v in self.data.items()}
        index = np.concatenate(self.index).astype("<u4")
        level = arrays["uv2"][:, 0].astype(int)[index[:, 0]]
        index = index[np.argsort(level, kind="stable")]
        near = int((level == 0).sum())
        assert self.count < 65536, self.name
        chunks, views, accessors = [], [], []

        def accessor(data, kind, target, bounds=False):
            raw = data.tobytes()
            raw += b"\0" * (-len(raw) % 4)
            views.append({"buffer": 0, "byteOffset": sum(map(len, chunks)), "byteLength": len(raw), "target": target})
            chunks.append(raw)
            entry = {"bufferView": len(views) - 1, "componentType": 5126 if data.dtype.kind == "f" else 5123,
                     "count": len(data), "type": kind}
            if bounds:
                entry |= {"min": data.min(0).tolist(), "max": data.max(0).tolist()}
            accessors.append(entry)
            return len(accessors) - 1

        attributes = {"POSITION": accessor(arrays["p"], "VEC3", 34962, True)}
        for key, name, kind in (("n", "NORMAL", "VEC3"), ("t", "TANGENT", "VEC4"), ("uv", "TEXCOORD_0", "VEC2"),
                                ("uv2", "TEXCOORD_1", "VEC2"), ("c", "COLOR_0", "VEC3")):
            attributes[name] = accessor(arrays[key], kind, 34962)
        indices = accessor(index.reshape(-1).astype("<u2"), "SCALAR", 34963)
        blob = b"".join(chunks)
        shape = [self.triangles(i) for i in range(3)]
        seen = arrays["p"][np.unique(index[:near])]
        gltf = {
            "asset": {"version": "2.0", "generator": "tools/build_plants.py"},
            "scene": 0,
            "scenes": [{"nodes": [0]}],
            "nodes": [{"mesh": 0, "name": self.name, "extras": {
                "material": f"res://assets/props/overgrowth/{self.atlas}.tres", "lods": list(self.lods),
                "shadow": self.shadow, "range": self.reach}}],
            "meshes": [{"name": self.name, "extras": {"lod_triangles": shape, "min": seen.min(0).tolist(),
                                                         "max": seen.max(0).tolist()},
                        "primitives": [{"attributes": attributes, "indices": indices, "material": 0}]}],
            "materials": [{"name": self.atlas, "doubleSided": True, "alphaMode": "MASK", "alphaCutoff": 0.5,
                           "normalTexture": {"index": 1},
                           "pbrMetallicRoughness": {"baseColorTexture": {"index": 0}, "metallicFactor": 0,
                                                    "roughnessFactor": 0.7}}],
            "textures": [{"source": 0}, {"source": 1}],
            "images": [{"uri": f"{self.atlas}_albedo.png"}, {"uri": f"{self.atlas}_normal.png"}],
            "accessors": accessors,
            "bufferViews": views,
            "buffers": [{"byteLength": len(blob), "uri": f"{self.name}.bin"}],
        }
        out = OUT.parent / folder(self.name)
        for image in gltf["images"] if out != OUT else ():
            image["uri"] = "../overgrowth/" + image["uri"]
        (out / f"{self.name}.bin").write_bytes(blob)
        (out / f"{self.name}.gltf").write_text(json.dumps(gltf, indent=1) + "\n")
        print(f"{self.name:20} {np.round(np.ptp(seen, axis=0), 2)} m  triangles {shape}")


# --- Ivy ----------------------------------------------------------------------


def smooth_noise(rng, shape, cell):
    n = ndimage.gaussian_filter(rng.normal(size=shape), cell, mode="nearest")
    return n / n.std()


def walk(rng, x, y, angle, length, wander=0.16, pull=0.08, step=0.1, aim=0.0):
    """A stem's path: `angle` from up, wandering, pulled back to `aim`."""
    points = [(x, y)]
    for _ in range(max(2, round(length / step))):
        angle += rng.normal(0, wander) + (aim - angle) * pull
        x, y = x + math.sin(angle) * step, y + math.cos(angle) * step
        points.append((x, y))
    return np.array(points)


def flat(u, y, t):
    """The wall itself: where a point `t` off it is, and the wall's normal,
    sideways and up there."""
    return np.array([u, y, t]), OUTWARD, np.array([1.0, 0, 0]), UP


def round_corner(u, y, t):
    """An outside corner, its edge up the y axis: the +z wall for u < 0, the
    +x wall for u > 0."""
    a = (1 + float(np.clip(u / 0.16, -1, 1))) * math.pi / 4
    n = np.array([math.sin(a), 0, math.cos(a)])
    base = np.array([u, y, 0]) if u < 0 else np.array([0, y, -u])
    return base + n * t, n, np.array([math.cos(a), 0, -math.sin(a)]), UP


def over_top(u, y, t):
    """A wall hanging down from its top edge at the origin: above it the
    surface runs back flat along -z."""
    a = float(np.clip((y + 0.06) / 0.12, 0, 1)) * math.pi / 2
    n = np.array([0, math.sin(a), math.cos(a)])
    base = np.array([u, y, 0]) if y < 0 else np.array([u, 0, -y])
    return base + n * t, n, np.array([1.0, 0, 0]), np.array([0, math.cos(a), -math.sin(a)])


def ivy(plant: Plant, stems, shoots=(), surface=flat, depth=0.24, density=1.0, dead=0.06, bounds=None, low=0.0, hang=False):
    """Clothes the stems: (path, radius at each point). Leaves stand thickest in
    the middle of the mass and thin out to single leaves at its edge; `shoots`
    are thin stems with a leaf every few centimetres that cross the bare wall."""
    rng = plant.rng
    x0 = min(s[0][:, 0].min() for s in stems) - 0.6
    x1 = max(s[0][:, 0].max() for s in stems) + 0.6
    y0 = min(s[0][:, 1].min() for s in stems) - 0.6
    y1 = max(s[0][:, 1].max() for s in stems) + 0.6
    cell = 0.04
    gx, gy = np.arange(x0, x1, cell), np.arange(y0, y1, cell)
    field = np.full((len(gy), len(gx)), -9.0)
    for path, radius in stems:
        for (x, y), r in zip(path, radius):
            field = np.maximum(field, r - np.hypot(gx[None] - x, gy[:, None] - y))
    field += smooth_noise(rng, field.shape, 2.6) * 0.05 + smooth_noise(rng, field.shape, 7) * 0.05
    lumps = smooth_noise(rng, field.shape, 5)
    patches = smooth_noise(rng, field.shape, 9)
    if bounds:
        field = np.where((gx[None] < bounds[0]) | (gx[None] > bounds[1]) | (gy[:, None] > bounds[2]), -9, field)
    if low is not None:
        field = np.where(gy[:, None] < low + 0.04, -9, field)
    thick = 0.03 + depth * np.clip(field / 0.45, 0, 1) ** 1.15 * np.clip(0.72 + 0.28 * lumps, 0.25, 1.3)
    slope_y, slope_x = np.gradient(ndimage.gaussian_filter(thick, 1.5), cell)

    def at(grid, u, y):
        return float(grid[min(max(int((y - y0) / cell), 0), len(gy) - 1), min(max(int((u - x0) / cell), 0), len(gx) - 1)])

    ys, xs = np.nonzero(field > -0.08)
    spots = np.stack([gx[xs], gy[ys]], 1)

    def scatter(spacing, edge=0.01):
        """Points of the mass at least `spacing` apart."""
        order = rng.permutation(len(spots))
        taken: dict[tuple[int, int], tuple] = {}
        for i in order:
            u, y = spots[i] + rng.uniform(-cell / 2, cell / 2, 2)
            if at(field, u, y) < edge:
                continue
            key = (int(u // spacing), int(y // spacing))
            near = (taken.get((key[0] + a, key[1] + b)) for a in (-1, 0, 1) for b in (-1, 0, 1))
            if key in taken or any(q and (q[0] - u) ** 2 + (q[1] - y) ** 2 < spacing**2 for q in near):
                continue
            taken[key] = (u, y)
        return list(taken.values())

    def leaf(u, y, lift, w, tilt, lod=0, shade=1.0, crown=0.0, tile=None):
        t = at(thick, u, y)
        p, n, side, up = surface(u, y, max(t * lift, 0.012))
        bulge = unit(n - side * at(slope_x, u, y) * 0.8 - up * at(slope_y, u, y) * 0.8)
        roll = rng.normal(0, 0.42)
        down = up * math.cos(roll) + side * math.sin(roll)
        lean = tilt * (0.4 + 0.6 * lift)
        face = n + up * 0.4 * lean + (side * rng.normal(0, 0.55) + up * rng.normal(0, 0.45)) * lean
        old = at(patches, u, y)
        fringe = at(field, u, y) < 0.12
        if tile is None:
            roll = rng.random()
            tile = "ivy3" if roll < dead * (2.6 if old > 1.0 else 0.6) else "ivy1" if roll > (0.45 if fringe else 0.86) else \
                "ivy0" if roll > 0.42 else "ivy2"
        warm = rng.uniform(-0.06, 0.06)
        tint = np.array([1 + warm + 0.05 * old, 1.0, 1 - warm]) * shade * rng.uniform(0.86, 1.16) * (1 + 0.07 * lumps_at(u, y))
        plant.card(tile, p, down, face, w, w, bulge + UP * 0.12, 0.62, crown, tint, lod, flip=rng.random() < 0.5)

    def lumps_at(u, y):
        return float(np.clip(at(lumps, u, y), -1.5, 1.5))

    k = (density * 1.75) ** -0.5
    def kept(u, y, fade):
        """Whether a leaf this close to the edge of the mass is there at all."""
        return rng.random() < np.clip(at(field, u, y) / fade, 0.12, 1)

    for u, y in scatter(0.27 * k, 0.15):  # the dark inside
        leaf(u, y, 0.22, rng.uniform(0.42, 0.5), 0.35, shade=0.36)
    for u, y in scatter(0.172 * k):  # the leaves
        if not kept(u, y, 0.16):
            continue
        leaf(u, y, rng.uniform(0.55, 1.0), rng.uniform(0.3, 0.38), 0.8, shade=0.98, crown=rng.uniform(0.1, 0.2))
    for u, y in scatter(0.14 * k, -0.07):  # single leaves: out of the mass, and all there is at its edge
        if at(field, u, y) < 0 and rng.random() < 0.35:
            continue
        t = at(thick, u, y)
        p, n, side, up = surface(u, y, t + rng.uniform(0.0, 0.05))
        roll = rng.normal(math.pi, 0.7)
        tip = up * math.cos(roll) + side * math.sin(roll) + n * rng.uniform(0.1, 0.7)
        face = n + up * rng.uniform(0.2, 1.0) + side * rng.normal(0, 0.5)
        kind = rng.random()
        tile = "leaf3" if kind < dead * 0.8 else "leaf2" if kind > 0.94 else "leaf0" if kind < 0.5 else "leaf1"
        size = rng.uniform(0.065, 0.1)
        bulge = unit(n - side * at(slope_x, u, y) - up * at(slope_y, u, y))
        plant.card(tile, p, tip, face, size, size, bulge + UP * 0.25, 0.45, tint=np.ones(3) * rng.uniform(0.85, 1.2))
    for u, y in scatter(0.36 * k, 0.09):
        leaf(u, y, 0.25, 0.6, 0.3, lod=1, shade=0.42)
    for u, y in scatter(0.29 * k, 0.03):
        leaf(u, y, rng.uniform(0.6, 1.0), 0.52, 0.6, lod=1, shade=0.94)
    for u, y in scatter(0.5 * k, 0.12):
        leaf(u, y, 0.25, 0.85, 0.2, lod=2, shade=0.45)
    for u, y in scatter(0.42 * k, 0.05):
        leaf(u, y, 0.75, 0.74, 0.35, lod=2, shade=0.84)

    for path in shoots:
        for f in np.arange(0.12, 1.0, 0.05 / max(len(path) * 0.1, 0.2)):
            i = min(int(f * (len(path) - 1)), len(path) - 2)
            u, y = path[i] + (path[i + 1] - path[i]) * (f * (len(path) - 1) - i)
            if at(field, u, y) > 0.08 or (low is not None and y < 0.05) or (bounds and not bounds[0] < u < bounds[1]):
                continue
            p, n, side, up = surface(u, y, rng.uniform(0.018, 0.045))
            size = (0.1 - 0.05 * f) * rng.uniform(0.8, 1.2)
            turn = math.pi + rng.choice([-1, 1]) * rng.uniform(0.3, 1.9)
            tip = up * math.cos(turn) + side * math.sin(turn) + n * rng.uniform(0.0, 0.45)
            tile = "leaf2" if rng.random() < 0.15 + 0.5 * f**2 else "leaf3" if rng.random() < dead else pick(rng, ["leaf0", "leaf1"])
            plant.card(tile, p + unit(tip) * size * 0.4, tip, n + up * rng.uniform(0.1, 0.8) + side * rng.normal(0, 0.4), size,
                       size, n + UP * 0.2, 0.5, tint=np.ones(3) * rng.uniform(0.85, 1.2))
        for j in range(3, len(path), 3):
            u, y = (path[j - 3] + path[j]) / 2
            if at(field, u, y) > 0.05 or (bounds and not bounds[0] < u < bounds[1]):
                continue
            p, n, side, up = surface(u, y, 0.03)
            d = unit(path[j] - path[j - 3])
            plant.card(f"runner{rng.integers(2)}", p, side * d[0] + up * d[1], n, 0.18, 0.36, n + UP * 0.2, 0.6, lod=1)

    for path, radius in [*stems, *((s, None) for s in shoots)]:
        # Bare stems show where the mass is thin; beyond it a runner of small leaves.
        shown = [i for i, (u, y) in enumerate(path) if at(field, u, y) < 0.13 and y > (low or -9)
                 and not (bounds and not bounds[0] < u < bounds[1])]
        for i in shown:
            if i + 1 >= len(path):
                continue
            pts, nrm = [], []
            for j in (i, i + 1):
                u, y = path[j]
                d = unit(np.append(path[min(j + 1, len(path) - 1)] - path[max(j - 1, 0)], 0))
                p, n, side, up = surface(u, y, 0.012)
                across = side * d[1] - up * d[0]
                r = 0.011 * (1 - 0.6 * j / len(path))
                pts.append([p - across * r, p + n * r * 0.9, p + across * r])
                nrm.append([n - across * 0.9, n, n + across * 0.9])
            plant.grid("ivy_stem", pts, nrm, np.ones(3) * 0.9)
        if radius is None:
            continue
        end, before = path[-1], path[-4 if len(path) > 4 else 0]
        heading = unit(np.append(end - before, 0))
        if bounds and not (bounds[0] < end[0] < bounds[1]):
            continue
        for lod in (0, 1, 2):
            size = rng.uniform(0.34, 0.46)
            u, y = end + heading[:2] * size * 0.2
            p, n, side, up = surface(u, y, 0.035)
            along = side * heading[0] + up * heading[1]
            plant.card(f"runner{rng.integers(2)}", p, along, n + up * 0.15, size / 2, size, n + UP * 0.15, 0.7,
                       0.12 if lod == 0 else 0, np.ones(3) * rng.uniform(0.9, 1.1), lod)


def branches(rng, path, radius, count, length, spread, where=(0.25, 0.95), r=0.16):
    """Side stems off a path, with their radii."""
    out = []
    for _ in range(count):
        i = int(rng.uniform(*where) * (len(path) - 1))
        angle = rng.choice([-1, 1]) * rng.uniform(*spread)
        side = walk(rng, *path[i], angle, rng.uniform(0.6, 1.0) * length, 0.2, 0.05)
        out.append((side, np.linspace(min(radius[i] * 0.8, r), 0.05, len(side))))
    return out


def creepers(rng, stems, count, length):
    """Thin shoots that leave the mass and cling to the bare wall round it."""
    out = []
    for i in range(count):
        path, _ = stems[rng.integers(len(stems))]
        j = int(rng.uniform(0.3, 1.0) * (len(path) - 1))
        angle = rng.choice([-1, 1]) * rng.uniform(0.35, 1.7)
        out.append(walk(rng, *path[j], angle, length * rng.uniform(0.6, 1.3), 0.24, 0.03))
    return out


def ivy_column(plant, lean, height):
    rng, stems = plant.rng, []
    for i, x in enumerate((-0.16, 0.04, 0.2)):
        path = walk(rng, x, 0.0, lean * 0.4 + rng.normal(0, 0.1), height * (1.0, 0.86, 0.62)[(i + (lean > 0)) % 3], 0.13,
                    0.12, aim=lean * 0.3)
        radius = 0.27 * (1 - np.linspace(0, 1, len(path)) ** 2.6) + 0.09
        stems += [(path, radius), *branches(rng, path, radius, 3, 0.42, (0.5, 1.2))]
    ivy(plant, stems, creepers(rng, stems, 9, 0.7), depth=0.19)


def ivy_patch(plant, start, heading, spread):
    rng, stems = plant.rng, []
    for i in range(6):
        angle = heading + (i - 2.5) / 2.5 * spread + rng.normal(0, 0.1)
        path = walk(rng, start + rng.normal(0, 0.12), 0.0, angle, rng.uniform(1.7, 2.5), 0.17, 0.05, aim=angle * 0.7)
        radius = 0.33 * (1 - np.linspace(0, 1, len(path)) ** 3) + 0.1
        stems += [(path, radius), *branches(rng, path, radius, 3, 0.6, (0.5, 1.4))]
    ivy(plant, stems, creepers(rng, stems, 15, 0.8), depth=0.2, bounds=(-1.35, 1.35, 2.7))


def ivy_sheet(plant):
    rng, stems = plant.rng, []
    tall = (2.3, 3.2, 3.5, 3.9, 3.7, 3.3, 3.0, 2.0)
    for i, height in enumerate(tall):
        x = -1.65 + i * 0.47 + rng.normal(0, 0.08)
        path = walk(rng, x, 0.0, rng.normal(0, 0.15), height, 0.13, 0.1)
        radius = 0.42 * (1 - np.linspace(0, 1, len(path)) ** 4) + 0.12
        stems += [(path, radius), *branches(rng, path, radius, 5, 0.9, (0.6, 1.5), (0.35, 1.0), 0.26)]
    ivy(plant, stems, creepers(rng, stems, 30, 1.0), depth=0.25, bounds=(-2.15, 2.15, 4.3))


def ivy_curtain(plant, lengths):
    rng, stems = plant.rng, []
    band = np.stack([np.linspace(-0.85, 0.85, 18), 0.06 + 0.04 * np.sin(np.arange(18))], 1)
    stems.append((band, np.full(18, 0.2)))
    for i, length in enumerate(lengths):
        x = -0.85 + 1.7 * i / (len(lengths) - 1) + rng.normal(0, 0.04)
        path = walk(rng, x, 0.05, math.pi + rng.normal(0, 0.1), length, 0.09, 0.2, aim=math.pi)
        radius = 0.17 * (1 - np.linspace(0, 1, len(path)) ** 1.6) + 0.05
        stems.append((path, radius))
    ivy(plant, stems, creepers(rng, stems[1:], 8, 0.5), over_top, depth=0.17, density=1.1, low=None, bounds=(-1.0, 1.0, 0.36))


def ivy_corner(plant):
    rng, stems = plant.rng, []
    for x, height, aim in ((-0.75, 1.9, -0.1), (-0.35, 2.7, 0.05), (0.02, 3.1, 0.0), (0.4, 2.3, 0.1), (0.8, 1.5, 0.15)):
        path = walk(rng, x, 0.0, aim, height, 0.13, 0.12, aim=aim)
        radius = 0.34 * (1 - np.linspace(0, 1, len(path)) ** 3) + 0.09
        stems += [(path, radius), *branches(rng, path, radius, 3, 0.5, (0.5, 1.3))]
    ivy(plant, stems, creepers(rng, stems, 14, 0.8), round_corner, depth=0.2, bounds=(-1.25, 1.25, 3.2))


# --- Shrubs -------------------------------------------------------------------


def arch(rng, foot, heading, tilt, length, sag, steps=7, wobble=0.05):
    """A stem from `foot` leaning by `tilt` towards `heading`, bowing by `sag`."""
    out = np.array([math.sin(heading), 0, math.cos(heading)])
    points, at, a = [np.asarray(foot, float)], np.asarray(foot, float), tilt
    for i in range(steps):
        a += sag / steps * (0.4 + 1.2 * i / steps) + rng.normal(0, wobble)
        at = at + (UP * math.cos(a) + out * math.sin(a)) * length / steps
        points.append(at)
    return np.array(points)


def along(path, f):
    """Point and direction a share `f` along a path."""
    x = f * (len(path) - 1)
    i = min(int(x), len(path) - 2)
    return path[i] + (path[i + 1] - path[i]) * (x - i), unit(path[i + 1] - path[i])


def foliate(plant, path, tiles, count, size, centre, where=(0.2, 1.0), out=0.9, lod=0, shade=(0.55, 1.1), radius=1.0,
            droop=0.5, sway=0.0, flat_out=0.0, rows=2):
    """Sprays along a stem, each standing out of it with its face up and out."""
    rng = plant.rng
    for i in range(count):
        f = where[0] + (where[1] - where[0]) * (i + rng.uniform(0.2, 0.8)) / count
        p, d = along(path, f)
        tip = i == count - 1
        a = i * 2.4 + rng.normal(0, 0.4)
        ref = unit(np.cross(d, [0.3, 0.2, 0.93]))
        side = spin(ref, d, a)
        side = unit(side * (1, 1 - flat_out, 1) + (0, flat_out * 0.25, 0))
        up = unit(d * (1.0 if tip else 0.55) + side * (0.1 if tip else out))
        face = unit(np.cross(np.cross(up, UP if abs(up[1]) < 0.95 else OUTWARD), up) + rng.normal(0, 0.25, 3))
        if face[1] < 0:
            face = -face
        bent = (p + up * size * 0.5 - centre)
        deep = float(np.clip(np.linalg.norm(bent) / radius, 0, 1))
        s = size * rng.uniform(0.8, 1.2) * (0.85 if tip else 1)
        tint = np.array([1 + rng.normal(0, 0.05), 1, 1 - rng.normal(0, 0.05)]) * (shade[0] + (shade[1] - shade[0]) * deep)
        plant.blade(tiles[rng.integers(len(tiles))], p, up, face, s, s, rows, droop * rng.uniform(0.3, 1.2),
                    unit(bent) + UP * 0.45, 0.6, tint * rng.uniform(0.85, 1.15), lod, sway * (0.4 + 0.6 * f),
                    rng.random() < 0.5)


def buddleia(plant, height, stems, sprays, size, heads, one_sided=False):
    rng = plant.rng
    centre = np.array([0, height * 0.42, 0.1 if one_sided else 0])
    for i in range(stems):
        heading = i * 2.399 + rng.normal(0, 0.3)
        if one_sided:  # rooted in a wall behind it: only out of the wall
            heading = rng.uniform(-1.25, 1.25)
        foot = np.array([rng.normal(0, 0.04), 0, 0.03 + (rng.uniform(0, 0.05) if one_sided else rng.normal(0, 0.04))])
        length = height * rng.uniform(0.75, 1.15)
        path = arch(rng, foot, heading, rng.uniform(0.08, 0.4), length, rng.uniform(0.35, 0.9))
        sway = 0.03 * height
        thick = 0.0085 * height
        plant.tube("twig", path, thick, thick * 0.35, 3, sway=sway)
        plant.tube("twig", path[::3] if len(path) % 3 == 1 else path[[0, 3, -1]], thick, thick * 0.4, 3, lod=1, sway=sway)
        for lod, count, scale in ((0, sprays, 1.0), (1, max(sprays // 2, 3), 1.45), (2, max(sprays // 4, 2), 2.0)):
            foliate(plant, path, ["buddleia0", "buddleia0", "buddleia1"], count, size * scale, centre, (0.22, 1.0), 0.95,
                    lod, (0.5, 1.12), height * 0.6, 0.6, sway, rows=2 if lod == 0 else 1)
        if i < heads:
            tip, d = along(path, 1.0)
            tile = "flower0" if i % 3 != 1 else "flower1"
            long = rng.uniform(0.16, 0.24) * (0.8 + 0.2 * height)
            for lod in (0, 1):
                for k in range(2):
                    face = spin(unit(np.cross(d, [0.2, 0.1, 0.97])), d, k * math.pi / 2)
                    plant.blade(tile, tip - d * 0.03, d, face, long * 0.27, long, 2 - lod, 0.35, unit(tip - centre) + UP, 0.7,
                                np.ones(3) * rng.uniform(0.9, 1.1), lod, sway)


def bramble(plant):
    rng = plant.rng
    centre = np.array([0, 0.1, 0])
    for i in range(28):
        a = i * 2.399
        foot = np.array([math.cos(a) * rng.uniform(0, 0.62), 0, math.sin(a) * rng.uniform(0, 0.26)])
        heading = math.atan2(foot[0] * 0.7, foot[2] * 0.6) + rng.normal(0, 0.55)
        path = arch(rng, foot, heading, rng.uniform(-0.1, 0.3), rng.uniform(1.0, 1.55), rng.uniform(1.5, 2.4), 6)
        path[:, 1] = np.maximum(path[:, 1], 0.03)
        path[:, 2] = np.clip(path[:, 2], -0.55, 0.55)
        plant.tube("cane", path, 0.007, 0.004, 3)
        for lod, count, scale in ((0, 10, 1.0), (1, 4, 1.6), (2, 2, 2.3)):
            foliate(plant, path, ["bramble0", "bramble0", "bramble0", "bramble0", "bramble1"], count, 0.32 * scale, centre, (0.12, 1.0),
                    0.9, lod, (0.36, 1.12), 0.85, 0.5, 0.012, 0.5, rows=2 if lod == 0 else 1)
    for i in range(34):  # leaves down to the ground, dark inside
        a, r = i * 2.399, math.sqrt((i + 0.5) / 34)
        p = np.array([math.cos(a) * r * 0.85, 0.02 + rng.uniform(0, 0.3) * (1 - r * 0.6), math.sin(a) * r * 0.42])
        out = unit(p * (1, 0, 1.6) + 1e-3)
        plant.blade("bramble0", p, UP * rng.uniform(0.3, 1) + out, UP * 0.7 - out * 0.4, 0.36, 0.36, 1, 0.3, out + UP * 0.6, 0.7,
                    np.ones(3) * rng.uniform(0.38, 0.75), sway=0.004)
    for i in range(3):  # a few canes reach out past the mound
        a = rng.uniform(0, math.tau)
        path = arch(rng, (math.cos(a) * 0.4, 0.1, math.sin(a) * 0.2), math.atan2(math.cos(a), math.sin(a)), 0.2, 1.5, 1.5, 7)
        path[:, 1] = np.maximum(path[:, 1], 0.04)
        plant.tube("cane", path, 0.007, 0.003, 3, sway=0.02)
        foliate(plant, path, ["bramble0", "bramble1"], 6, 0.24, centre, (0.4, 1.0), 0.8, 0, (0.8, 1.1), 0.9, 0.4, 0.02)


def sapling(plant):
    rng = plant.rng
    centre = np.array([0, 1.45, 0])
    trunk = arch(rng, (0, 0, 0), 0.7, 0.03, 2.15, 0.12, 8, 0.05)
    sway = 0.045
    for lod, sides in ((0, 6), (1, 4), (2, 3)):
        plant.tube("bark", trunk if lod == 0 else trunk[[0, 3, 6, 8]], 0.026, 0.007, sides, lod=lod, sway=sway * 0.8, turns=3)
    for i in range(24):
        f = 0.34 + 0.66 * (i + 0.5) / 24
        p, _ = along(trunk, f)
        length = (0.28 + 0.62 * math.sin(math.pi * min(1, (f - 0.2) / 0.85)) ** 0.8) * rng.uniform(0.6, 1.2)
        path = arch(rng, p, i * 2.399 + rng.normal(0, 0.3), rng.uniform(0.5, 0.85), length, rng.uniform(-0.25, 0.4), 4)
        plant.tube("bark", path, 0.0085, 0.003, 3, sway=sway * f)
        for lod, count, scale in ((0, 6, 1.0), (1, 3, 1.45), (2, 2, 1.9)):
            foliate(plant, path, ["sycamore0", "sycamore0", "sycamore0", "sycamore1"], count, 0.3 * scale, centre, (0.15, 1.0),
                    0.9, lod, (0.6, 1.1), 0.9, 0.7, sway * (0.4 + 0.6 * f), 0.45, rows=2 if lod == 0 else 1)
    foliate(plant, trunk, ["sycamore0"], 6, 0.3, centre, (0.7, 1.0), 0.7, 0, (0.9, 1.1), 0.9, 0.5, sway)


# --- Grass and weeds ----------------------------------------------------------


def tuft(plant, foot, tiles, count, height, spread, lean, lod=0, sway=0.02, wide=0.5, droop=0.7, rows=3, half=False,
         shade=0.5, tint=(1, 1, 1)):
    """Cards of blades standing round `foot`, bowing outward."""
    rng = plant.rng
    for i in range(count):
        a = i * 2.399 + rng.normal(0, 0.3)
        if half:  # a wall behind it
            a = rng.uniform(-1.5, 1.5)
        out = np.array([math.sin(a), 0, math.cos(a)])
        r = spread * math.sqrt(rng.random())
        h = height * rng.uniform(0.6, 1.0)
        up = unit(UP + out * lean * rng.uniform(0.3, 1.0) + rng.normal(0, 0.05, 3))
        side = spin(out, UP, rng.normal(0, 0.7))
        tile = tiles[rng.integers(len(tiles))]
        x0, y0, x1, y1 = plant.tiles[tile]["uv"]
        plant.blade(tile, np.asarray(foot) + out * r - UP * 0.01, up, -side, h * wide * (x1 - x0) / (y1 - y0) * 2, h, rows,
                    droop * rng.uniform(0.3, 1.1), out * 0.5 + UP * 1.1, 0.8,
                    np.asarray(tint) * rng.uniform(0.85, 1.15) * (1 + np.array([0.06, 0, -0.06]) * rng.normal()), lod, sway,
                    rng.random() < 0.5, shade)


def grass_clump(plant, height, count, spread):
    tall = ["tall0", "tall0", "tall1"]
    tuft(plant, (0, 0, 0), tall, count, height, spread, 0.34, sway=0.05 * height, wide=0.42)
    tuft(plant, (0, 0, 0), ["seed0", "seed1"], count // 4, height * 1.04, spread * 0.6, 0.25, sway=0.06 * height, wide=0.36,
         droop=0.35)
    tuft(plant, (0, 0, 0), ["tuft0", "tuft1"], count // 2, height * 0.45, spread * 1.3, 0.8, sway=0.01, wide=0.5, rows=2)
    tuft(plant, (0, 0, 0), tall, max(count // 2, 7), height, spread, 0.5, 1, 0.05 * height, 0.62, rows=2)
    tuft(plant, (0, 0, 0), tall, max(count // 5, 5), height, spread, 0.4, 2, 0.05 * height, 0.85, rows=1, droop=0)


def grass_tuft(plant, height, count, spread, stalks=0):
    """A small tuft for a crack or a verge."""
    tuft(plant, (0, 0, 0), ["tuft0", "tuft1", "tuft0"], count, height, spread, 0.4, sway=0.006, wide=0.42, rows=2)
    if stalks:
        tuft(plant, (0, 0, 0), ["seed0", "seed1"], stalks, height * 1.9, spread * 0.5, 0.25, sway=0.015, wide=0.34)
    tuft(plant, (0, 0, 0), ["tuft0", "tuft1"], 4, height * 1.08, spread * 0.6, 0.5, 1, 0.0, 0.75, rows=1)
    tuft(plant, (0, 0, 0), ["tuft0"], 2, height * 1.1, spread * 0.3, 0.2, 2, 0.0, 1.1, rows=1)


def rosette(plant, foot, tiles, count, length, wide, lift=(0.2, 0.9), half=False, tint=(1, 1, 1), lod=0, rows=3, sway=0.0):
    """Leaves arching out from one crown."""
    rng = plant.rng
    for i in range(count):
        a = i * 2.399 + rng.normal(0, 0.25)
        if half:
            a = rng.uniform(-1.45, 1.45)
        out = np.array([math.sin(a), 0, math.cos(a)])
        rise = rng.uniform(*lift)
        up = out * math.cos(rise) + UP * math.sin(rise)
        face = UP * math.cos(rise) - out * math.sin(rise)
        long = length * rng.uniform(0.7, 1.1)
        plant.blade(tiles[rng.integers(len(tiles))], np.asarray(foot) + out * 0.008 + UP * 0.004, up, face, long * wide, long,
                    rows, rise * rng.uniform(0.8, 1.25), UP + out * 0.3, 0.55, np.asarray(tint) * rng.uniform(0.75, 1.15), lod,
                    sway, rng.random() < 0.5, 0.6, cup=0.12 if rows > 1 else 0)


def dandelion(plant, foot, size, heads, half=False, lod=0):
    rng = plant.rng
    rosette(plant, foot, ["dandelion0", "dandelion0", "dandelion1"], 9 if lod == 0 else 5, size, 0.27, (0.12, 0.6), half,
            lod=lod, rows=2 if lod == 0 else 1)
    for i in range(heads):
        out = rng.normal(0, 0.25, 3) * (1, 0, 1)
        path = arch(rng, foot, math.atan2(out[0], abs(out[2]) if half else out[2]), 0.15, size * rng.uniform(0.7, 1.4), 0.2, 3)
        if lod == 0:
            plant.tube("stalk", path, 0.0022, 0.0018, 3, tint=(1.1, 1.0, 0.9))
        seeded = i % 3 == 2
        r = 0.042 if not seeded else 0.05
        faces = (UP + rng.normal(0, 0.3, 3),) if not seeded else (OUTWARD, np.array([1.0, 0, 0]), UP)
        for face in faces:
            up = np.array([0.0, 0.0, -1.0]) if abs(unit(face)[1]) > 0.8 else UP
            plant.card("clock" if seeded else "flower", path[-1], up, face, r, r, UP, 0.6, 0.12 if not seeded else 0, lod=lod)


def nettles(plant, stems, height, spread):
    rng = plant.rng
    for i in range(stems):
        a = i * 2.399
        r = spread * math.sqrt((i + 0.5) / stems)
        tall = height * rng.uniform(0.45, 1.05) * (1 - 0.35 * r / spread)
        path = arch(rng, (math.sin(a) * r + rng.normal(0, 0.05), 0, math.cos(a) * r + rng.normal(0, 0.05)), a, 0.05 + 0.4 * r / spread, tall, 0.2, 4, 0.04)
        plant.tube("stalk", path, 0.004, 0.002, 3, sway=0.03)
        for lod, pairs, scale in ((0, 9, 1.0), (1, 4, 1.7), (2, 2, 2.8)):
            for k in range(pairs):
                f = 0.12 + 0.88 * (k + 0.5) / pairs
                p, d = along(path, f)
                size = (0.13 - 0.07 * f**1.6) * scale * rng.uniform(0.85, 1.15)
                turn = k * math.pi / 2 + a
                for side in (0, math.pi):
                    out = np.array([math.sin(turn + side), 0, math.cos(turn + side)])
                    droop = rng.uniform(-0.35, 0.25) + 0.3 * f
                    plant.blade(f"nettle{rng.integers(2)}", p, out + UP * droop, UP - out * droop, size, size, 1 if lod else 2,
                                0.5, UP * 0.9 + out * 0.5, 0.6, np.ones(3) * rng.uniform(0.8, 1.1) * (0.55 + 0.5 * f), lod,
                                0.03 * f, rng.random() < 0.5)
        tip = path[-1]
        plant.card("nettle1", tip + UP * 0.01, OUTWARD, UP, 0.06, 0.06, UP, sway=0.03)


def dock(plant):
    rng = plant.rng
    green = ["dock0", "dock0", "dock0", "dock1"]
    rosette(plant, (0, 0, 0), green, 19, 0.4, 0.4, (0.3, 1.35), sway=0.01)
    rosette(plant, (0, 0, 0), green, 8, 0.36, 0.55, (0.35, 1.1), lod=1, rows=1)
    rosette(plant, (0, 0, 0), ["dock0"], 6, 0.38, 0.7, (0.4, 1.1), lod=2, rows=1)
    for i in range(3):  # last year's rusty seed stalks
        path = arch(rng, (rng.normal(0, 0.02), 0, rng.normal(0, 0.02)), rng.uniform(0, 6), rng.uniform(0.1, 0.35), rng.uniform(0.45, 0.75), 0.35, 4)
        plant.tube("stalk_red", path, 0.005, 0.002, 3, sway=0.02)
        for lod in (0, 1):
            for k in range(3 if lod == 0 else 2):
                p, d = along(path, 0.38 + 0.12 * k)
                face = spin(unit(np.cross(d, OUTWARD)), d, k * 1.1 + i)
                long = np.linalg.norm(path[-1] - p) * 1.1
                plant.blade("seed0", p, unit(d + rng.normal(0, 0.16, 3)), face, long * 0.34, long, 2, 0.15, UP, 0.6,
                            np.array([0.27, 0.19, 0.16]) * rng.uniform(0.8, 1.15), lod, 0.02)


def weed_strip(plant):
    """A wall's foot, 1.5 m of it: thick against the wall, straggling out."""
    rng = plant.rng
    spots = np.linspace(-0.7, 0.7, 19) + rng.normal(0, 0.03, 19)
    for i, x in enumerate(spots):
        z = 0.03 + abs(rng.normal(0, 0.08))
        tall = rng.uniform(0.2, 0.46) * (1 - 0.35 * abs(x) / 0.75) * (1 - z)
        tuft(plant, (x, 0, z), ["tuft0", "tuft1", "weeds", "weeds"], 5, tall, 0.07, 0.6, sway=0.01, wide=0.5, rows=2, half=True)
        if i % 3 == 1:
            tuft(plant, (x, 0, 0.05), ["tall0", "tall1", "seed0"], 3, rng.uniform(0.45, 0.75), 0.05, 0.35, sway=0.025, wide=0.4,
                 half=True)
    for i in range(5):
        x, z = rng.uniform(-0.62, 0.62), rng.uniform(0.1, 0.24)
        if i < 3:
            dandelion(plant, (x, 0, z), rng.uniform(0.11, 0.16), i % 2, half=False)
        else:
            rosette(plant, (x, 0, z * 0.6), ["dock0", "dock1"], 6, 0.24, 0.42, (0.3, 1.1), half=True)
    for i, x in enumerate(np.linspace(-0.62, 0.62, 7)):
        tuft(plant, (x, 0, 0.05), ["tuft0", "tuft1", "weeds"], 3, 0.34, 0.08, 0.6, 1, 0.01, 0.7, rows=1, half=True)
    tuft(plant, (0.2, 0, 0.05), ["tall0", "tall1"], 4, 0.55, 0.3, 0.3, 1, 0.02, 0.6, rows=1, half=True)
    for x in (-0.5, -0.17, 0.17, 0.5):
        tuft(plant, (x, 0, 0.08), ["tuft0", "weeds"], 2, 0.36, 0.05, 0.4, 2, 0.01, 0.9, rows=1, half=True)


def joint_strip(plant):
    """Grass out of a paving joint: 1 m along x, a hand wide."""
    rng = plant.rng
    for x in np.linspace(-0.46, 0.46, 24) + rng.normal(0, 0.015, 24):
        thick = 0.55 + 0.45 * math.sin(x * 9 + 1) * math.cos(x * 4)
        tall = rng.uniform(0.08, 0.2) * (0.5 + 0.7 * thick)
        tuft(plant, (x, 0, rng.normal(0, 0.008)), ["tuft0", "tuft1", "tuft0", "weeds"], 4, tall, 0.012, 0.9, sway=0.004, wide=0.55,
             rows=2)
    for x in (-0.31, 0.12, 0.38):
        rosette(plant, (x, 0, 0.0), ["dandelion1", "dandelion0"], 6, 0.075, 0.3, (0.1, 0.5), rows=2)
    for lod, count, tall in ((1, 12, 0.17), (2, 6, 0.18)):
        for x in np.linspace(-0.44, 0.44, count):
            tuft(plant, (x, 0, 0), ["tuft0", "tuft1"], 2, tall, 0.02, 0.7, lod, 0.0, 0.75 if lod == 1 else 1.1, rows=1)


def dandelions(plant):
    rng = plant.rng
    for lod in (0, 1):
        plant.rng = np.random.default_rng(5)
        for x, z, size, heads in ((-0.12, 0.05, 0.17, 3), (0.14, -0.06, 0.15, 2), (0.05, 0.17, 0.11, 1), (-0.05, -0.17, 0.12, 1)):
            dandelion(plant, (x, 0, z), size, heads, lod=lod)
    plant.rng = rng
    for x, z in ((-0.12, 0.05), (0.14, -0.06)):
        rosette(plant, (x, 0, z), ["dandelion0"], 5, 0.2, 0.4, (0.2, 0.5), lod=2, rows=1)


# --- Flat things --------------------------------------------------------------


def moss(plant, cushions):
    """Domed cushions: a sheet that is high in the middle and meets the ground
    under its ragged edge."""
    rng = plant.rng
    for i, (x, z, size, high) in enumerate(cushions):
        for lod, n in ((0, 7), (1, 4), (2, 3)):
            turn = i * 1.3
            line = np.linspace(-0.5, 0.5, n)
            gx, gz = np.meshgrid(line, -line)
            r = np.hypot(gx, gz) * 2
            lump = 1 + 0.35 * np.sin(gx * 11 + i) * np.cos(gz * 9 + 2 * i)
            y = high * np.clip(1 - r**2 * 1.25, 0, 1) ** 0.8 * lump + 0.004 + i * 0.0015
            c, s = math.cos(turn), math.sin(turn)
            points = np.stack([x + (gx * c - gz * s) * size, y, z + (gx * s + gz * c) * size], -1)
            slope = np.stack([points[..., 0] - x, np.full_like(y, size * 0.9), points[..., 2] - z], -1)
            plant.grid(f"moss{i % 2}", points, slope, np.ones(3) * rng.uniform(0.85, 1.05), lod)


def lying_leaf(plant, tile, p, size, face, tint, lod=0):
    rng = plant.rng
    up = spin(unit(np.cross(unit(face), [0.2, 0.1, 0.9])), unit(face), rng.uniform(0, math.tau))
    face = unit(face)
    right = np.cross(up, face)
    curl = [rng.uniform(-0.05, 0.22) * size for _ in range(4)]
    corner = [p + (right * a + up * b) * size / 2 + face * c for (a, b), c in zip(((-1, -1), (1, -1), (-1, 1), (1, 1)), curl)]
    plant.grid(tile, [[corner[0], corner[1]], [corner[2], corner[3]]], np.broadcast_to(unit(face + UP * 0.6), (2, 2, 3)), tint, lod,
               flip=rng.random() < 0.5)


def leaf_tint(rng):
    warm = rng.uniform(-0.07, 0.07)
    return np.array([1 + warm, 1.0, 1 - warm]) * rng.uniform(0.7, 1.2)


def leaf_drift(plant):
    """Leaves blown against a wall: heaped at its foot, thinning out."""
    rng = plant.rng

    def heap(x):
        return (0.55 + 0.45 * math.cos(x * 2.1) + 0.18 * math.sin(x * 7 + 1)) * max(0, 1 - (abs(x) / 0.8) ** 4)

    def height(x, z):
        reach = 0.16 + 0.34 * heap(x)
        return 0.09 * heap(x) * max(0, 1 - z / reach) ** 1.4

    for lod, count, size in ((0, 11, 0.34), (1, 7, 0.46), (2, 4, 0.62)):
        for x in np.linspace(-0.6, 0.6, count):
            z = size * 0.36 + rng.uniform(-0.03, 0.05)
            slope = unit([0, 1, 0.16 * heap(x) / 0.35])
            c = np.array([x, height(x, z) * 0.75 + 0.018, z])
            up = unit(np.array([rng.normal(0, 0.3), 0.16 * heap(x) / 0.35, -1.0]))
            plant.card("litter0", c, up, slope, size, size, UP + OUTWARD * 0.3, 0.7, 0.05 if lod == 0 else 0,
                       np.ones(3) * rng.uniform(0.45, 0.7), lod, flip=rng.random() < 0.5)
    for i in range(230):
        x, z = float(np.clip(rng.normal(0, 0.4), -0.78, 0.78)), abs(rng.normal(0, 0.2)) * (1 - 0.4 * abs(rng.normal())) + 0.02
        z = abs(z)
        face = UP + np.array([rng.normal(0, 0.5), 0, rng.normal(0.25, 0.5)])
        p = np.array([x, height(x, z) + rng.uniform(0.006, 0.03), z])
        lying_leaf(plant, f"dead{rng.integers(6)}", p, rng.uniform(0.11, 0.18), face, leaf_tint(rng))
        if i % 5 == 0:
            lying_leaf(plant, f"dead{rng.integers(6)}", p, 0.16, UP + 0.3 * OUTWARD, leaf_tint(rng), 1)


def leaf_scatter(plant):
    rng = plant.rng
    for i in range(120):
        a, r = rng.uniform(0, math.tau), 0.75 * rng.random() ** 0.7
        r *= 0.8 + 0.2 * math.sin(3 * a)
        p = np.array([math.cos(a) * r, rng.uniform(0.004, 0.014), math.sin(a) * r])
        face = UP + rng.normal(0, 0.16, 3) * (1, 0, 1)
        lying_leaf(plant, f"dead{rng.integers(6)}", p, rng.uniform(0.08, 0.14), face, leaf_tint(rng))
        if i % 2 == 0:
            lying_leaf(plant, f"dead{rng.integers(6)}", p, 0.14, UP, leaf_tint(rng), 1)
        if i % 6 == 0:
            lying_leaf(plant, f"dead{rng.integers(6)}", p, 0.2, UP, leaf_tint(rng), 2)


def seaweed_hang(plant):
    """Wrack over a quay's edge: rooted on top, hanging in layers."""
    rng = plant.rng
    for lod, count, wide in ((0, 34, 1.0), (1, 14, 1.5), (2, 6, 2.4)):
        for i in range(count):
            x = -0.66 + 1.32 * (i * 0.618 % 1) + rng.normal(0, 0.02)
            long = rng.uniform(0.3, 1.0) * (0.72 + 0.28 * math.sin(x * 6 + 1)) * (1 - 0.4 * abs(x) / 0.75)
            w = 0.24 * wide * rng.uniform(0.8, 1.2)
            z = 0.025 + 0.085 * (i % 4) / 4 + rng.uniform(0, 0.02)
            back = rng.uniform(0.05, 0.16)
            line = [(0.02 + z * 0.3, -back), (0.03 + z * 0.4, -0.01), (-0.05, z)]
            line += [(-0.05 - (long - 0.05) * f, z + 0.02 * math.sin(f * 5 + i)) for f in (0.33, 0.66, 1.0)]
            line = line if lod == 0 else [line[0], line[1], line[2], line[-1]]
            f = np.linspace(1, 0, len(line))
            skew = rng.normal(0, 0.09)
            points = [[np.array([x + s * w / 2 * (0.8 + 0.2 * g) + skew * (1 - g), y, zz]) for s in (-1, 1)]
                      for (y, zz), g in zip(line, f)][::-1]
            normals = [[OUTWARD + UP * (0.25 if y < 0 else 1.2) + np.array([s * 0.35, 0, 0]) for s in (-1, 1)] for y, _ in line][::-1]
            plant.grid("wrack0" if i % 3 else "wrack1", points, normals, np.ones(3) * (0.55 + 0.5 * z / 0.12) * rng.uniform(0.85, 1.15), lod,
                       flip=rng.random() < 0.5)


def seaweed_washed(plant):
    rng = plant.rng
    for lod, count, scale in ((0, 34, 1.0), (1, 14, 1.4), (2, 6, 2.0)):
        for i in range(count):
            a = rng.uniform(0, math.tau)
            x, z = float(np.clip(rng.normal(0, 0.32), -0.6, 0.6)), float(np.clip(rng.normal(0, 0.12), -0.25, 0.25))
            d = np.array([math.cos(a), 0, math.sin(a) * 0.55])
            d = unit(d)
            side = np.array([-d[2], 0, d[0]])
            long, w = rng.uniform(0.32, 0.55) * scale, rng.uniform(0.16, 0.26) * scale
            rows = 4 if lod == 0 else 2
            points = []
            for k in range(rows + 1):
                q = np.array([x, 0, z]) + d * long * (k / rows - 0.5)
                heap = 0.11 * math.exp(-((q[0] / 0.4) ** 2) - (q[2] / 0.2) ** 2)
                lift = 0.012 + heap * (0.25 + 0.75 * i / count)
                points.append([q - side * w / 2 + UP * lift * rng.uniform(0.6, 1), q + side * w / 2 + UP * lift * rng.uniform(0.6, 1)])
            plant.grid("wrack0" if i % 2 else "wrack1", points, np.broadcast_to(UP, (rows + 1, 2, 3)),
                       np.ones(3) * (0.5 + 0.55 * i / count) * rng.uniform(0.85, 1.15), lod, flip=rng.random() < 0.5)


LEAVES, GROUND = "foliage_leaves", "foliage_ground"
SMALL = {"shadow": False, "reach": 45.0, "lods": (8.0, 20.0)}

# Name -> how it is grown, its atlas, and how it draws.
PLANTS = {
    "ivy_column_a": (lambda p: ivy_column(p, -0.25, 3.0), LEAVES, {}),
    "ivy_column_b": (lambda p: ivy_column(p, 0.35, 2.6), LEAVES, {}),
    "ivy_patch_a": (lambda p: ivy_patch(p, -0.3, 0.1, 1.0), LEAVES, {}),
    "ivy_patch_b": (lambda p: ivy_patch(p, 0.75, -0.55, 0.75), LEAVES, {}),
    "ivy_sheet": (ivy_sheet, LEAVES, {}),
    "ivy_curtain_a": (lambda p: ivy_curtain(p, (0.5, 1.1, 0.7, 1.5, 0.9, 1.25, 0.45, 0.8)), LEAVES, {}),
    "ivy_curtain_b": (lambda p: ivy_curtain(p, (0.9, 0.35, 0.6, 0.3, 0.75, 1.0, 1.4, 0.6)), LEAVES, {}),
    "ivy_corner": (ivy_corner, LEAVES, {}),
    "buddleia_small": (lambda p: buddleia(p, 0.8, 7, 9, 0.24, 4, True), LEAVES, {}),
    "buddleia_large": (lambda p: buddleia(p, 1.75, 12, 14, 0.36, 9), LEAVES, {}),
    "bramble_mound": (bramble, LEAVES, {}),
    "sycamore_sapling": (sapling, LEAVES, {}),
    "dry_grass_05": (lambda p: grass_clump(p, 0.5, 22, 0.07), GROUND, SMALL),
    "dry_grass_08": (lambda p: grass_clump(p, 0.8, 30, 0.12), GROUND, {"lods": (10.0, 24.0)}),
    "dry_grass_11": (lambda p: grass_clump(p, 1.1, 38, 0.17), GROUND, {"lods": (12.0, 26.0)}),
    "grass_tuft_a": (lambda p: grass_tuft(p, 0.16, 26, 0.035), GROUND, SMALL),
    "grass_tuft_b": (lambda p: grass_tuft(p, 0.15, 20, 0.03), GROUND, SMALL),
    "grass_tuft_c": (lambda p: grass_tuft(p, 0.11, 16, 0.03), GROUND, SMALL),
    "grass_stalks": (lambda p: grass_tuft(p, 0.16, 12, 0.02, 7), GROUND, SMALL),
    "weed_strip": (weed_strip, GROUND, SMALL),
    "joint_grass_strip": (joint_strip, GROUND, SMALL),
    "nettle_clump": (lambda p: nettles(p, 13, 0.85, 0.34), GROUND, {"lods": (9.0, 22.0)}),
    "dock_clump": (dock, GROUND, SMALL),
    "dandelions": (dandelions, GROUND, SMALL),
    "moss_patch_a": (lambda p: moss(p, ((0, 0, 0.62, 0.03),)), GROUND, SMALL),
    "moss_patch_b": (lambda p: moss(p, ((-0.2, 0.02, 0.72, 0.035), (0.26, -0.08, 0.58, 0.028), (0.12, 0.24, 0.4, 0.022))),
                     GROUND, SMALL),
    "leaf_drift": (leaf_drift, LEAVES, SMALL),
    "leaf_scatter": (leaf_scatter, LEAVES, SMALL),
    "seaweed_hang": (seaweed_hang, GROUND, {"lods": (20.0, 40.0)}),
    "seaweed_washed": (seaweed_washed, GROUND, SMALL),
}

MATERIAL = """[gd_resource type="ShaderMaterial" format=3]

[ext_resource type="Shader" path="res://shaders/foliage.gdshader" id="1"]
[ext_resource type="Texture2D" path="{albedo}" id="2"]
[ext_resource type="Texture2D" path="{normal}" id="3"]

[resource]
resource_name = "{name}"
shader = ExtResource("1")
shader_parameter/albedo_map = ExtResource("2")
shader_parameter/normal_map = ExtResource("3")
shader_parameter/roughness_value = {roughness}
shader_parameter/specular_value = {specular}
shader_parameter/normal_depth = {depth}
shader_parameter/through = Color({through}, 1)
"""

IMPORT_MODEL = """[remap]

importer="scene"
importer_version=1
type="PackedScene"

[params]

meshes/ensure_tangents=true
meshes/generate_lods=false
meshes/create_shadow_meshes=false
meshes/light_baking=0
meshes/force_disable_compression=true
import_script/path="res://tools/foliage_import.gd"
"""

IMPORT_TEXTURE = """[remap]

importer="texture"
type="CompressedTexture2D"

[params]

compress/mode=2
compress/high_quality={bc7}
compress/normal_map={normal}
mipmaps/generate=true
process/fix_alpha_border=false
detect_3d/compress_to=0
"""


def once(path: Path, text: str) -> None:
    """Godot rewrites .import files and adds ids to them: only start them off."""
    if not path.exists():
        path.write_text(text)


def atlases() -> None:
    tiles = {name: plant_atlas.compose(name, OUT) for name in plant_atlas.ATLASES}
    TILES.write_text(json.dumps(tiles, indent=1) + "\n")
    looks = {LEAVES: (0.62, 0.3, 0.8, "0.3, 0.36, 0.2"), GROUND: (0.8, 0.2, 0.7, "0.28, 0.31, 0.18")}
    base = "res://assets/props/overgrowth/"
    for name, (roughness, specular, depth, through) in looks.items():
        (OUT / f"{name}.tres").write_text(MATERIAL.format(
            name=name, albedo=f"{base}{name}_albedo.png", normal=f"{base}{name}_normal.png", roughness=roughness,
            specular=specular, depth=depth, through=through))
        once(OUT / f"{name}_albedo.png.import", IMPORT_TEXTURE.format(bc7="true", normal=0))
        once(OUT / f"{name}_normal.png.import", IMPORT_TEXTURE.format(bc7="false", normal=1))


def main() -> None:
    args = sys.argv[1:]
    missing = {n for n, p in PROPS.items() if p.generator == "build_plants"} ^ set(PLANTS)
    if missing:
        sys.exit(f"tools/prop_library.py and PLANTS disagree on {sorted(missing)}")
    OUT.mkdir(parents=True, exist_ok=True)
    if not args or args == ["--atlas"] or not TILES.exists():
        atlases()
    if args == ["--atlas"]:
        return
    tiles = json.loads(TILES.read_text())
    for name in args or PLANTS:
        grow, atlas, how = PLANTS[name]
        plant = Plant(name, tiles, atlas, **how)
        grow(plant)
        plant.write()
        once(OUT.parent / folder(name) / f"{name}.gltf.import", IMPORT_MODEL)


if __name__ == "__main__":
    main()
