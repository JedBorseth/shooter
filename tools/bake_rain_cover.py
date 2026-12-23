#!/usr/bin/env python3
"""Bake what the rain on Breakwater knows about the map, seen from above.

    python3 tools/bake_rain_cover.py           # after build_breakwater.py; about 5 s, no GPU
    python3 tools/bake_rain_cover.py --check   # exit 1 if the files are stale (CI)

It draws the map's own meshes (the city mesh, the props the layout places, and
the props dressed by hand in godot/scenes/breakwater/dressing_*.tscn) from
straight above into three files in godot/assets/maps/breakwater/:

rain_cover.png  Two 16-bit floats per texel, packed in the PNG's four bytes:
                the height of what shelters the ground there (roofs, girders,
                containers; nothing narrower than MIN_COVER, so a rail or a
                cable draws no dry line under it), and how much water lies
                there (0 none, POOL_EDGE the edge of a puddle, 1 deep).
rain_top.png    One 16-bit float per texel: the first thing a falling drop
                hits, rails and cables included. Splashes land on it.
rain_map.tres   Where the map lies (scripts/rain_map.gd), the points along
                roof edges, container edges, girders, and drainpipe shoes
                that water drips from, the water standing in craters, and a
                hash of what it was all baked from.

scripts/rain.gd loads them. The world shaders, the rain, and the splashes read
the same texture, so a roof that keeps the rain off also keeps its floor dry.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "tools"))

GODOT = REPO / "godot"
OUT = GODOT / "assets/maps/breakwater"
CITY = OUT / "city.gltf"
CITY_HASH = OUT / "city.hash"
DRESSING = GODOT / "scenes/breakwater"
RAIN_MAP = OUT / "rain_map.tres"

# The baked rectangle (x0, z0, x1, z1): the map and a margin of the quays round it.
AREA = (-52.0, -46.0, 52.0, 46.0)
TEXEL = 0.125
FINE = 2  # drawn this many times finer, keeping the highest, so thin rails count
OPEN = -2.2  # where nothing was drawn: the sea
MIN_COVER = 3  # texels: narrower things shelter nothing
POOL_EDGE = 0.5
# Drips: the least drop a roof edge needs, and the share of edge texels that drip.
DRIP_FALL = 1.2
DRIP_SHARE = 0.42
MAX_DRIPS = 3600


def source_hash() -> str:
    """What the bake reads, without reading any mesh: cheap enough for CI."""
    import breakwater_layout as L

    if not L.PARTS:
        L.build()
    digest = hashlib.sha256(Path(__file__).read_bytes())
    digest.update(CITY_HASH.read_bytes())
    digest.update(json.dumps([L.PROPS, list(L.CRATERS)], default=list, separators=(",", ":")).encode())
    for path in sorted(DRESSING.glob("dressing_*.tscn")):
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


def baked_hash() -> str:
    found = re.search(r'^source = "(\w+)"', RAIN_MAP.read_text(), re.M) if RAIN_MAP.exists() else None
    return found.group(1) if found else ""


# --- Meshes ---------------------------------------------------------------------------
def load_gltf(path: Path):
    """[(node name, material names, vertices, triangles)] in the file's space."""
    import numpy as np

    doc = json.loads(path.read_text())
    blobs = [(path.parent / b["uri"]).read_bytes() for b in doc["buffers"]]
    kinds = {5121: np.uint8, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
    widths = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def read(i):
        a = doc["accessors"][i]
        view = doc["bufferViews"][a["bufferView"]]
        kind, n = np.dtype(kinds[a["componentType"]]), widths[a["type"]]
        start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
        stride = view.get("byteStride", kind.itemsize * n)
        blob = blobs[view["buffer"]]
        if stride == kind.itemsize * n:
            return np.frombuffer(blob, kind, a["count"] * n, start).reshape(-1, n)
        rows = np.lib.stride_tricks.as_strided(
            np.frombuffer(blob, np.uint8, offset=start), (a["count"], kind.itemsize * n), (stride, 1))
        return np.ascontiguousarray(rows).view(kind).reshape(-1, n)

    def local(node):
        if "matrix" in node:
            return np.array(node["matrix"], float).reshape(4, 4).T
        m = np.eye(4)
        x, y, z, w = node.get("rotation", (0, 0, 0, 1))
        m[:3, :3] = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                              [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                              [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        m[:3, :3] *= np.array(node.get("scale", (1, 1, 1)))
        m[:3, 3] = node.get("translation", (0, 0, 0))
        return m

    out = []

    def visit(i, parent):
        node = doc["nodes"][i]
        m = parent @ local(node)
        if "mesh" in node:
            for p in doc["meshes"][node["mesh"]]["primitives"]:
                verts = read(p["attributes"]["POSITION"]).astype(float) @ m[:3, :3].T + m[:3, 3]
                tris = read(p["indices"]).reshape(-1, 3) if "indices" in p else np.arange(len(verts)).reshape(-1, 3)
                look = doc["materials"][p["material"]].get("name", "") if "material" in p else ""
                out.append((node.get("name", ""), look, verts, tris))
        for child in node.get("children", ()):
            visit(child, m)

    for root in doc["scenes"][doc.get("scene", 0)]["nodes"]:
        visit(root, np.eye(4))
    return out


def placed_models():
    """(glTF path, 3x4 transform) of every prop the layout and the dressing place."""
    import breakwater_layout as L
    import numpy as np
    import prop_library

    for model, (x, y, z), yaw, scale in L.PROPS:
        c, s = math.cos(yaw) * scale, math.sin(yaw) * scale
        yield GODOT / prop_library.res_path(model).removeprefix("res://"), np.array(
            [[c, 0, s, x], [0, scale, 0, y], [-s, 0, c, z]])
    for path in sorted(DRESSING.glob("dressing_*.tscn")):
        text = path.read_text()
        files = dict(re.findall(r'\[ext_resource type="PackedScene"[^\]]*path="res://([^"]+)"[^\]]*id="([^"]+)"', text))
        files = {key: name for name, key in files.items()}
        for body in re.split(r"\n(?=\[node )", text)[1:]:
            used = re.search(r'instance=ExtResource\("([^"]+)"\)', body.split("\n", 1)[0])
            if not used or not files.get(used.group(1), "").endswith(".gltf"):
                continue
            placed = re.search(r"^transform = Transform3D\(([^)]+)\)", body, re.M)
            m = np.eye(4)[:3]
            if placed:
                v = [float(n) for n in placed.group(1).split(",")]
                m = np.array([[v[0], v[1], v[2], v[9]], [v[3], v[4], v[5], v[10]], [v[6], v[7], v[8], v[11]]])
            yield GODOT / files[used.group(1)], m


# --- Drawing --------------------------------------------------------------------------
def draw(height, triangles, texel):
    """Raises `height` to the triangles (n, 3, 3), seen from above."""
    import numpy as np

    rows, cols = height.shape
    p = triangles.copy()
    p[..., 0] = (p[..., 0] - AREA[0]) / texel - 0.5
    p[..., 2] = (p[..., 2] - AREA[1]) / texel - 0.5
    lo = np.ceil(p[..., [0, 2]].min(1) - 1e-6).astype(int)
    hi = np.floor(p[..., [0, 2]].max(1) + 1e-6).astype(int)
    lo = np.maximum(lo, 0)
    hi = np.minimum(hi, [cols - 1, rows - 1])
    span = hi - lo + 1
    keep = (span > 0).all(1)
    p, lo, span = p[keep], lo[keep], span[keep]
    a, b, c = p[:, 0], p[:, 1], p[:, 2]
    det = (b[:, 0] - a[:, 0]) * (c[:, 2] - a[:, 2]) - (c[:, 0] - a[:, 0]) * (b[:, 2] - a[:, 2])
    keep = np.abs(det) > 1e-9  # upright faces cover nothing
    a, b, c, det, lo, span = a[keep], b[keep], c[keep], det[keep], lo[keep], span[keep]
    count = span[:, 0] * span[:, 1]
    order = np.argsort(count)
    flat = height.ravel()
    at = 0
    while at < len(order):
        # As many triangles as fit a few million samples at once.
        total = np.cumsum(count[order[at:at + 400000]])
        take = max(1, int(np.searchsorted(total, 6_000_000)))
        ids = order[at:at + take]
        at += take
        which = np.repeat(ids, count[ids])
        first = np.repeat(np.cumsum(count[ids]) - count[ids], count[ids])
        k = np.arange(len(which)) - first
        x = lo[which, 0] + k % span[which, 0]
        z = lo[which, 1] + k // span[which, 0]
        dx, dz = x - a[which, 0], z - a[which, 2]
        u = (dx * (c[which, 2] - a[which, 2]) - dz * (c[which, 0] - a[which, 0])) / det[which]
        v = (dz * (b[which, 0] - a[which, 0]) - dx * (b[which, 2] - a[which, 2])) / det[which]
        inside = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001)
        which, x, z, u, v = which[inside], x[inside], z[inside], u[inside], v[inside]
        y = a[which, 1] * (1 - u - v) + b[which, 1] * u + c[which, 1] * v
        np.maximum.at(flat, z * cols + x, y)


def around(field, size, pick):
    """The `pick` (np.min or np.max) of each texel's size x size neighbourhood."""
    import numpy as np

    r = size // 2
    for axis in (0, 1):
        pad = [(r, r) if k == axis else (0, 0) for k in (0, 1)]
        padded = np.pad(field, pad, mode="edge")
        field = pick(np.lib.stride_tricks.sliding_window_view(padded, size, axis=axis), axis=-1)
    return field


def soft(cover):
    """The cover as the shaders read it: each edge drawn in by two texels (rain
    slants in under it) and then smoothed, so the line between wet and dry
    runs along a roof and not along the texel grid."""
    import numpy as np

    field = around(cover, 5, np.min)
    for _ in range(2):
        for axis in (0, 1):
            field = (np.roll(field, 2, axis) + 4 * np.roll(field, 1, axis) + 6 * field
                     + 4 * np.roll(field, -1, axis) + np.roll(field, -2, axis)) / 16
    # Slopes and kerbs keep their own height: only real edges move.
    return np.where(np.abs(cover - field) < 0.12, cover, field)


def noise(shape, metres, seed):
    """Smooth value noise, 0 to 1, one feature every `metres`."""
    import numpy as np

    rng = np.random.default_rng(seed)
    rows, cols = shape
    z, x = np.arange(rows) * TEXEL / metres, np.arange(cols) * TEXEL / metres
    grid = rng.random((int(z[-1]) + 3, int(x[-1]) + 3))
    i, k = z.astype(int), x.astype(int)
    fz, fx = (z - i)[:, None], (x - k)[None, :]
    fz, fx = fz * fz * (3 - 2 * fz), fx * fx * (3 - 2 * fx)
    i, k = i[:, None], k[None, :]
    return ((grid[i, k] * (1 - fx) + grid[i, k + 1] * fx) * (1 - fz)
            + (grid[i + 1, k] * (1 - fx) + grid[i + 1, k + 1] * fx) * fz)


def pools(cover, craters):
    """How much water lies on each texel: the low patches of a gently uneven
    ground, the foot of kerbs and walls where run-off stops, and the sunken
    dock's lowest corner. Slopes and the sea hold none."""
    import numpy as np

    import breakwater_layout as L

    shape = cover.shape
    relief = 0.5 * noise(shape, 3.7, 3) + 0.32 * noise(shape, 1.5, 4) + 0.18 * noise(shape, 0.6, 5)
    wet = (relief - 0.5) * 2.0 + 0.3
    # Water stands against whatever steps up beside it.
    step = around(cover, 9, np.max) - cover
    near = around(cover, 5, np.max) - cover
    wet += 0.1 * (step > 0.08) + 0.12 * (near > 0.08)
    # The dock drains to its south-west corner and has nowhere to go from there.
    rows, cols = shape
    x = AREA[0] + (np.arange(cols)[None, :] + 0.5) * TEXEL
    z = AREA[1] + (np.arange(rows)[:, None] + 0.5) * TEXEL
    x0, x1, z0, z1 = L.BASIN
    corner = np.hypot((x - x0) / 9.0, (z - z1) / 11.0)
    dock = (np.abs(cover - L.DOCK) < 0.12) & (x > x0) & (x < x1) & (z > z0) & (z < z1)
    wet = np.where(dock, np.maximum(wet, 1.25 - corner * 1.05 + (relief - 0.5) * 0.9), wet)
    # Level ground only: what lies within 25 cm at much the same height.
    flat = around(cover, 3, np.max) - around(cover, 3, np.min)
    lip = near > 0.08
    wet = np.where((flat > 0.05) & ~lip, 0.0, wet)
    for cx, cz, r, _depth in craters:
        d = np.hypot(x - cx, z - cz)
        wet = np.where(d < r * 1.02, 0.0, wet)
    wet[cover < -1.6] = 0.0
    wet = np.clip(wet, 0.0, 1.0)
    # Soften the texel grid.
    for axis in (0, 1):
        wet = (np.roll(wet, 1, axis) + 2 * wet + np.roll(wet, -1, axis)) / 4
    return wet


def drips(top, cover):
    """(x, y, z, fall, seed) of points along edges that water drips from."""
    import numpy as np

    rng = np.random.default_rng(11)
    found = []
    rows, cols = top.shape
    clumps = noise(top.shape, 0.45, 9)
    for dz, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        low = np.roll(cover, (-2 * dz, -2 * dx), (0, 1))
        beside = np.roll(cover, (-dz, -dx), (0, 1))
        edge = (cover - low > DRIP_FALL) & (cover - beside > DRIP_FALL) & (top > -1.0) & (low > -1.6)
        # Roofs carry far more water to an edge than a rail or a beam does.
        edge &= clumps > 1.0 - DRIP_SHARE
        edge[:4], edge[-4:], edge[:, :4], edge[:, -4:] = False, False, False, False
        for z, x in np.argwhere(edge):
            wx = AREA[0] + (x + 0.5 + dx * 0.72 + (rng.random() - 0.5) * abs(dz)) * TEXEL
            wz = AREA[1] + (z + 0.5 + dz * 0.72 + (rng.random() - 0.5) * abs(dx)) * TEXEL
            if abs(wx) < 45 and abs(wz) < 41:
                found.append((wx, float(cover[z, x]) - 0.03, wz, float(cover[z, x] - low[z, x]), rng.random()))
    order = rng.permutation(len(found))[:MAX_DRIPS]
    return [found[i] for i in sorted(order)], len(found)


def main() -> None:
    if "--check" in sys.argv:
        if baked_hash() != source_hash():
            raise SystemExit("the rain's cover map is stale: run python3 tools/bake_rain_cover.py")
        print("the rain's cover map is current")
        return

    import breakwater_layout as L
    import numpy as np
    from PIL import Image

    source = source_hash()
    texel = TEXEL / FINE
    cols, rows = round((AREA[2] - AREA[0]) / texel), round((AREA[3] - AREA[1]) / texel)
    fine = np.full((rows, cols), OPEN, dtype=np.float64)
    total = 0

    def add(verts, tris):
        nonlocal total
        total += len(tris)
        draw(fine, verts[tris], texel)

    for name, look, verts, tris in load_gltf(CITY):
        if not name.endswith(("_shadow", "_stain")) and look != "sea":
            add(verts, tris)
    models, shoes = {}, []
    for path, m in placed_models():
        if path not in models:
            models[path] = load_gltf(path)
        if path.stem == "drainpipe_shoe":
            shoes.append(tuple(m @ np.array([0.0, 0.0, 0.12, 1.0])))
        for _name, _look, verts, tris in models[path]:
            add(verts @ m[:, :3].T + m[:, 3], tris)

    top = fine.reshape(rows // FINE, FINE, cols // FINE, FINE).max((1, 3))
    # What is narrower than MIN_COVER texels shelters nothing: a grey opening.
    cover = around(around(top, MIN_COVER, np.min), MIN_COVER, np.max)
    # ...but ground beside a drop keeps its own height (a kerb is not a rail).
    cover = np.where(top - cover < 0.06, top, cover)
    craters = L.CRATERS
    pool = pools(cover, craters)
    # Coarse steps pack small, and the texture's own filter smooths them.
    packed = np.stack([np.round(soft(cover) * 64) / 64, np.round(pool * 64) / 64], -1).astype(np.float16)
    size = (packed.shape[1], packed.shape[0])
    Image.frombytes("RGBA", size, packed.tobytes()).save(OUT / "rain_cover.png", optimize=True)
    halves = top.astype(np.float16)
    Image.frombytes("LA", size, halves.tobytes()).save(OUT / "rain_top.png", optimize=True)

    points, all_points = drips(top, cover)
    # Drainpipes let go of their roof's water at the shoe: a handful of quick
    # drips from its mouth (a seed near 0 is the quickest).
    for x, y, z in shoes:
        points += [(x + 0.03 * math.cos(k * 2.4), y + 0.16, z + 0.03 * math.sin(k * 2.4), 0.16, k * 0.012)
                   for k in range(8)]
    # Water stands in a crater to about a third of its depth.
    water = [(x, -depth * 0.62, z, r * 0.86) for x, z, r, depth in craters]

    def floats(rows_):
        return "PackedFloat32Array(%s)" % ", ".join(f"{v:.3f}".rstrip("0").rstrip(".") for row in rows_ for v in row)

    RAIN_MAP.write_text(
        '[gd_resource type="Resource" script_class="RainMap" format=3]\n\n'
        '[ext_resource type="Script" path="res://scripts/rain_map.gd" id="1"]\n\n'
        "[resource]\nscript = ExtResource(\"1\")\n"
        f'source = "{source}"\n'
        f"area = Rect2({AREA[0]:g}, {AREA[1]:g}, {AREA[2] - AREA[0]:g}, {AREA[3] - AREA[1]:g})\n"
        f"drips = {floats(points)}\nwater = {floats(water)}\n")
    share = float((pool > POOL_EDGE)[cover > -1.6].mean())
    print(f"rain cover: {size[0]} x {size[1]} texels from {total} triangles, {len(points)} of {all_points} drips, "
          f"{len(shoes)} spouts, {len(water)} craters, puddles on {share:.0%}, source {source}")
    if "--debug" in sys.argv:
        out = Path(sys.argv[sys.argv.index("--debug") + 1])
        shade = np.clip((cover + 3) / 14, 0, 1)
        picture = np.stack([shade, shade, np.maximum(shade * 0.7, np.where(pool > POOL_EDGE, 1.0, 0))], -1)
        for x, _y, z, _f, _s in points:
            picture[int((z - AREA[1]) / TEXEL), int((x - AREA[0]) / TEXEL)] = (1, 0, 0)
        Image.fromarray((picture * 255).astype(np.uint8)).save(out)


if __name__ == "__main__":
    main()
