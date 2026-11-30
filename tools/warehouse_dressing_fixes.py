#!/usr/bin/env python3
"""Fixes to Warehouse's photo-pass dressing (godot/scenes/warehouse.tscn).

The photo pass was laid out by hand in the editor, and some of it never met
anything:

- The nine vertical conduit drops in the PipeConduit0 multimesh stopped
  0.4 m above the slab, 15 cm off the wall, so their lower ends hung in the
  air. Each now comes down the wall onto a disconnect box at switch height
  (the junction_box model, whose own riser it meets), the way a drop is
  wired in a real plant.
- The HangerRods0 multimesh hung 401 threaded rods from the roof deck to
  random heights with nothing on them: thin bright streaks across the hall.
  Removed; the high-bays keep their own chains and the trays their hangers.

Idempotent: run it again and nothing changes. Then bake the lightmap
(tools/bake_lightmaps.sh res://scenes/warehouse.tscn).

    python3 tools/warehouse_dressing_fixes.py
"""

from __future__ import annotations

import re
from pathlib import Path

SCENE = Path(__file__).resolve().parent.parent / "godot/scenes/warehouse.tscn"
JUNCTION_BOX = "res://assets/props/warehouse_photo/junction_box.gltf"

# The junction_box model: its back is 0.123 m behind its origin, its riser
# (0.022 m round, like the conduit) stands at local (-0.035, y, -0.053) and
# tops out 3.4 m above the origin.
BOX_BACK = 0.123
RISER = (-0.035, -0.053)
RISER_TOP = 3.4
BOX_Y = 1.2
CONDUIT_TOP = 8.2

# Inner wall faces: (axis, coordinate, inward normal) by the conduit's wall.
WALLS = {
    "north": ("z", -26.0, (0.0, 0.0, 1.0)),
    "east": ("x", 44.0, (-1.0, 0.0, 0.0)),
    "west": ("x", -16.8, (1.0, 0.0, 0.0)),
}
# Conduit drop instance -> (wall, position along the wall, box height). The
# start room's pair came down across a window opening (x 25.75 to 27.85); they
# now run down the solid wall beside it, their boxes above the graffiti.
DROPS = {
    2: ("north", 28.25, 2.45), 3: ("north", 28.75, 2.45), 4: ("north", 39.0, BOX_Y),
    5: ("east", -7.5, BOX_Y), 6: ("east", 12.0, BOX_Y), 10: ("east", 22.0, BOX_Y),
    7: ("west", 18.5, BOX_Y), 8: ("west", 26.0, BOX_Y), 9: ("west", 27.0, BOX_Y),
}


def _fmt(v: float) -> str:
    if abs(v) < 5e-7:
        v = 0.0
    s = f"{v:.6g}"
    return "0" if s in ("-0", "") else s


def _box(wall: str, along: float, box_y: float = BOX_Y):
    """The disconnect box's basis rows and origin, and its riser's x, z."""
    axis, face, n = WALLS[wall]
    nx, _, nz = n
    lx = (nz, 0.0, -nx)  # up x n: the box's local +x in the world
    if axis == "z":
        origin = (along, box_y, face + nz * BOX_BACK)
    else:
        origin = (face + nx * BOX_BACK, box_y, along)
    rows = ((lx[0], 0.0, nx), (0.0, 1.0, 0.0), (lx[2], 0.0, nz))
    rx = origin[0] + lx[0] * RISER[0] + nx * RISER[1]
    rz = origin[2] + lx[2] * RISER[0] + nz * RISER[1]
    return rows, origin, (rx, rz)


def _multimesh_buffer(text: str, node: str) -> tuple[str, list[float], tuple[int, int]]:
    mid = re.search(rf'\[node name="{node}"[^\n]*\n(?:[^\n]*\n)?multimesh = SubResource\("([^"]+)"\)', text).group(1)
    block = re.search(rf'\[sub_resource type="MultiMesh" id="{mid}"\]\n(?:[^\[][^\n]*\n)*', text)
    m = re.search(r"buffer = PackedFloat32Array\(([^)]*)\)", block.group(0))
    start = block.start() + m.start(1)
    return mid, [float(x) for x in m.group(1).split(",")], (start, start + len(m.group(1)))


def fix_conduits(text: str) -> str:
    _mid, buf, (a, b) = _multimesh_buffer(text, "PipeConduit0")
    for i, (wall, along, box_y) in DROPS.items():
        bottom = box_y + RISER_TOP - 0.1  # overlaps the riser's top a little
        _rows, _origin, (rx, rz) = _box(wall, along, box_y)
        r = buf[i * 12:(i + 1) * 12]
        # Local +x (the pipe's length) runs straight up, CONDUIT_TOP - bottom long.
        r[0], r[4], r[8] = 0.0, CONDUIT_TOP - bottom, 0.0
        r[3], r[7], r[11] = rx, bottom, rz
        buf[i * 12:(i + 1) * 12] = r
    return text[:a] + ", ".join(_fmt(v) for v in buf) + text[b:]


def add_boxes(text: str) -> str:
    text = re.sub(r'\[node name="ConduitBox\d+"[^\n]*\]\n(?:[^\[\n][^\n]*\n)*\n?', "", text)
    ext = re.search(rf'\[ext_resource type="PackedScene"[^\n]*path="{re.escape(JUNCTION_BOX)}" id="([^"]+)"\]', text)
    nodes = []
    for k, (wall, along, box_y) in enumerate(DROPS.values()):
        rows, origin, _riser = _box(wall, along, box_y)
        vals = [v for row in rows for v in row] + list(origin)
        nodes.append(
            f'[node name="ConduitBox{k}" parent="PhotoPass/Detail" instance=ExtResource("{ext.group(1)}")]\n'
            f"transform = Transform3D({', '.join(_fmt(v) for v in vals)})\n\n"
        )
    anchor = text.index('[node name="JunctionBox')
    return text[:anchor] + "".join(nodes) + text[anchor:]


def drop_hanger_rods(text: str) -> str:
    return re.sub(r'\[node name="HangerRods0"[^\n]*\]\n(?:[^\[\n][^\n]*\n)*\n?', "", text)


def main() -> None:
    text = SCENE.read_text()
    text = drop_hanger_rods(add_boxes(fix_conduits(text)))
    SCENE.write_text(text)
    print(f"wrote {SCENE}: {len(DROPS)} conduit drops onto disconnect boxes, hanger rods removed")


if __name__ == "__main__":
    main()
