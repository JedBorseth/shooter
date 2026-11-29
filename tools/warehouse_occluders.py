"""Give Warehouse occluders: the hall's solid walls hide what is behind them.

    python3 tools/warehouse_occluders.py

The plant is a big shed of stock, machines, and clutter, drawn in over a
thousand draw calls a view on Medium; from inside, the yards and docks are
behind solid tilt-up walls, and from outside the hall's contents are. Godot's
occlusion culling (on in project.godot) skips whatever an occluder hides.

Writes the `Occluders` node (an OccluderInstance3D, before `SpawnPoints`)
from the shell's Cyclops wall blocks: one quad down the middle of each solid
wall block, the length and height of the block. The walls are already split
round every door, window, and breach, so the openings stay open. Run it
again after the shell changes.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "godot/scenes/warehouse.tscn"
# A block is a wall when it is this thin across and at least this tall.
THIN = 0.8
TALL = 2.0
# Shrink each quad a little at its ends and top, so a wall never hides
# something that pokes past its edge.
INSET = 0.05


def fmt(v: float) -> str:
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def wall_boxes(scene: str) -> list[tuple[str, list[float], list[float]]]:
    """The shell's wall blocks: (name, min corner, max corner) in world space."""
    blocks = re.split(r"\n(?=\[)", scene)
    subs = {}
    for b in blocks:
        m = re.match(r'\[sub_resource type="Resource" id="([^"]+)"\]', b)
        if m:
            subs[m.group(1)] = b
    out = []
    for b in blocks:
        if not b.startswith("[node") or 'parent="Shell"' not in b.split("\n", 1)[0]:
            continue
        name = re.search(r'name="([^"]+)"', b).group(1)
        t = re.search(r"transform = Transform3D\(([^)]*)\)", b)
        mv = re.search(r'mesh_vector_data = SubResource\("([^"]+)"\)', b)
        if not (t and mv):
            continue
        tr = [float(x) for x in t.group(1).split(",")]
        pos = re.search(r'"position": SubResource\("([^"]+)"\)', subs[mv.group(1)]).group(1)
        data = [float(x) for x in re.search(r"data = PackedFloat32Array\(([^)]*)\)", subs[pos]).group(1).split(",")]
        pts = []
        for i in range(0, len(data), 3):
            x, y, z = data[i : i + 3]
            pts.append((
                tr[0] * x + tr[1] * y + tr[2] * z + tr[9],
                tr[3] * x + tr[4] * y + tr[5] * z + tr[10],
                tr[6] * x + tr[7] * y + tr[8] * z + tr[11],
            ))
        lo = [min(p[i] for p in pts) for i in range(3)]
        hi = [max(p[i] for p in pts) for i in range(3)]
        size = [hi[i] - lo[i] for i in range(3)]
        if size[1] >= TALL and min(size[0], size[2]) <= THIN and max(size[0], size[2]) > 1.0:
            out.append((name, lo, hi))
    return out


def quads(walls) -> tuple[list[tuple[float, float, float]], list[int]]:
    verts: list[tuple[float, float, float]] = []
    idx: list[int] = []
    for _, lo, hi in walls:
        y0, y1 = lo[1] + INSET, hi[1] - INSET
        if hi[0] - lo[0] < hi[2] - lo[2]:  # runs along z
            x = (lo[0] + hi[0]) / 2
            a, b = lo[2] + INSET, hi[2] - INSET
            corners = [(x, y0, a), (x, y0, b), (x, y1, b), (x, y1, a)]
        else:  # runs along x
            z = (lo[2] + hi[2]) / 2
            a, b = lo[0] + INSET, hi[0] - INSET
            corners = [(a, y0, z), (b, y0, z), (b, y1, z), (a, y1, z)]
        n = len(verts)
        verts += corners
        # Both windings, so it occludes from either side.
        idx += [n, n + 1, n + 2, n, n + 2, n + 3, n, n + 2, n + 1, n, n + 3, n + 2]
    return verts, idx


def main() -> None:
    scene = SCENE.read_text()
    blocks = re.split(r"\n(?=\[)", scene)
    keep = [
        b for b in blocks
        if not b.startswith('[sub_resource type="ArrayOccluder3D" id="wo_walls"]')
        and not b.startswith('[node name="Occluders" type="OccluderInstance3D" parent="."')
    ]
    scene = "\n".join(keep)
    walls = wall_boxes(scene)
    verts, idx = quads(walls)
    sub = (
        '[sub_resource type="ArrayOccluder3D" id="wo_walls"]\n'
        "vertices = PackedVector3Array(" + ", ".join(fmt(c) for v in verts for c in v) + ")\n"
        "indices = PackedInt32Array(" + ", ".join(str(i) for i in idx) + ")"
    )
    node = '[node name="Occluders" type="OccluderInstance3D" parent="."]\noccluder = SubResource("wo_walls")'
    first_node = scene.index("\n[node ")
    scene = scene[:first_node] + "\n\n" + sub + "\n" + scene[first_node:]
    anchor = scene.index('[node name="SpawnPoints"')
    scene = scene[:anchor] + node + "\n\n" + scene[anchor:]
    scene = re.sub(r"\n{3,}", "\n\n", scene)
    SCENE.write_text(scene)
    print(f"{len(walls)} wall occluders written to {SCENE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
