#!/usr/bin/env python3
"""Lays out Warehouse for Zombies: rewrites the Zombies part of
godot/scenes/warehouse.tscn from the plan below.

What it writes (everything after the scene's `SpawnPoints` node, plus a few
edits above it):

- the start room's window openings, cut into the north wall's Cyclops block;
- the dividers between zones: pallet walls (stretch-wrapped stacks and pallet
  racks from the Warehouse prop set), each piece solid to bullets and
  grenades, with a clip along the whole line that stops players and zombies
  but not bullets;
- the doors (debris piles and roll-up shutters) with their prices and zones;
- the windows, the zombie and hound spawns, the wall weapons, the drinks, the
  power switch, the forge, the mystery crate's spots, and the electric fence;
- the night lighting's live lights (the work lights that flicker before the
  power, and the high-bays the power switch brings on).

Stock (stacks, rolls, bales) and pallet racks that stand where a divider, a
door, or a machine goes are removed. Structure, machines, and the yards are
never touched.

It is idempotent: run it again after changing the plan. Then bake the
lightmap (tools/bake_lightmaps.sh res://scenes/warehouse.tscn) and run
godot/tests/zombies_layout_test.gd.

    python3 tools/warehouse_zombies_layout.py [--plan out.png]

The zones and their prices are listed in docs/zombies.md.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warehouse_apocalypse_layout as apoc  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCENE = ROOT / "godot/scenes/warehouse.tscn"
PROPS = "res://assets/props/warehouse_photo/"

HALL_Y = 0.0
DOCK_Y = -1.25

# ---------------------------------------------------------------------------
# The plan
# ---------------------------------------------------------------------------

# Zones: "" is the start room (always open). A door opens the zones it names.
ZONES = {
    "": "Shift Office (start)",
    "production": "Production",
    "hall": "Stock Hall",
    "docks": "Docks",
    "field": "The Field",
}

# New openings in the north wall (x centre, width, height): the start room's
# windows onto the substation pad, which players never reach.
NORTH_WALL_OPENINGS = [(19.0, 2.0, 2.75), (26.8, 2.0, 2.75), (30.6, 2.0, 2.75), (34.2, 2.0, 2.75)]


@dataclass
class Gap:
    """A door's opening in a divider: its centre along the line and width."""

    at: float
    width: float


@dataclass
class Divider:
    name: str
    # "x" runs along x at a fixed z; "z" runs along z at a fixed x.
    axis: str
    fixed: float
    start: float
    end: float
    gaps: list[Gap] = field(default_factory=list)


DIVIDERS = [
    # The start room's west side, onto Production.
    Divider("OfficeWest", "z", 17.15, -26.0, -0.7, [Gap(-7.6, 3.6)]),
    # The line across the hall: Production and the start room to the north,
    # the Stock Hall to the south.
    Divider("HallLine", "x", -0.5, -16.8, 44.0, [Gap(4.0, 4.4), Gap(36.0, 3.6)]),
]


@dataclass
class Door:
    name: str
    x: float
    y: float
    z: float
    yaw: float  # degrees; the side players buy it from faces +z rotated by yaw
    zone: str
    price: int
    kind: str  # "debris" or "shutter"
    width: float  # the opening it fills
    description: str


DOORS = [
    Door("OfficeSideDoor", 17.15, HALL_Y, -7.6, 90, "production", 750, "shutter", 3.6, "Open the shutter"),
    Door("DispatchShutter", 36.0, HALL_Y, -0.5, 180, "hall", 1000, "shutter", 3.6, "Open the shutter"),
    Door("LineGate", 4.0, HALL_Y, -0.5, 180, "production,hall", 1000, "debris", 4.4, "Clear the debris"),
    Door("DockRamp", 18.5, HALL_Y, 33.2, 180, "docks", 1250, "debris", 4.0, "Clear the debris"),
    Door("FieldGate", 11.0, HALL_Y, -26.2, 0, "field", 1500, "debris", 5.0, "Clear the debris"),
    Door("TruckBreach", -17.0, HALL_Y, -13.78, 90, "field", 1500, "debris", 1.7, "Clear the debris"),
]


@dataclass
class Window:
    name: str
    x: float
    z: float
    yaw: float  # the barrier faces the zombies' side rotated from -z... see below
    width: float
    height: float
    zone: str
    spawn: tuple[float, float, float]
    via: tuple[float, float, float]
    floor: float = HALL_Y


# A window's boards face the room (local +z points inside). `yaw` turns +z
# to face into the room: 0 = south (+z), 180 = north, 90 = east, -90 = west.
WINDOWS = [
    # Start room: four onto the substation pad.
    Window("PadWest", 19.0, -26.2, 0, 2.0, 2.75, "", (19.0, 0.0, -29.6), (19.0, 0.0, -24.9)),
    Window("PadStair", 26.8, -26.2, 0, 2.0, 2.75, "", (26.8, 0.0, -29.6), (26.8, 0.0, -24.9)),
    Window("PadMiddle", 30.6, -26.2, 0, 2.0, 2.75, "", (30.6, 0.0, -29.6), (30.6, 0.0, -24.9)),
    Window("PadEast", 34.2, -26.2, 0, 2.0, 2.75, "", (34.2, 0.0, -29.6), (34.2, 0.0, -24.9)),
    # Production: two from the Field.
    Window("Receiving", -12.0, -26.2, 0, 3.0, 2.75, "production", (-12.0, 0.05, -29.8), (-12.0, 0.0, -24.7)),
    Window("WestPersonnel", -17.0, -21.5, 90, 3.0, 3.4, "production", (-21.0, 0.05, -21.5), (-15.4, 0.0, -21.5)),
    # Stock Hall: three from the docks (a personnel door and two trailers).
    Window("BayOne", -13.25, 33.2, 180, 2.5, 2.75, "hall", (-13.25, -0.05, 37.0), (-13.25, 0.0, 31.4)),
    Window("TrailerWest", -4.25, 33.2, 180, 2.5, 2.7, "hall", (-4.25, 0.0, 36.0), (-4.25, 0.0, 31.4)),
    Window("TrailerEast", 33.95, 33.2, 180, 2.5, 2.7, "hall", (33.95, 0.0, 36.0), (33.95, 0.0, 31.4)),
]

# Ground spawns: zombies that walk in from the open yards once a zone opens.
GROUND_SPAWNS = [
    ("DockWest", (-10.0, DOCK_Y, 41.0), "docks"),
    ("DockMiddle", (6.0, DOCK_Y, 41.5), "docks"),
    ("DockEast", (41.0, DOCK_Y, 40.5), "docks"),
    ("FieldNorthWest", (-32.0, 0.05, -35.0), "field"),
    ("FieldNorth", (5.0, 0.05, -35.5), "field"),
    ("FieldWest", (-32.0, 0.05, -11.0), "field"),
]

# Hound spots, every zone.
HOUND_SPOTS = [
    ("Office0", (36.5, HALL_Y, -10.0), ""),
    ("Office1", (18.8, HALL_Y, -12.5), ""),
    ("Production0", (12.0, HALL_Y, -20.0), "production"),
    ("Production1", (-10.0, HALL_Y, -6.0), "production"),
    ("Hall0", (-1.0, HALL_Y, 30.0), "hall"),
    ("Hall1", (26.0, HALL_Y, 10.5), "hall"),
    ("Hall2", (-6.0, HALL_Y, 12.0), "hall"),
    ("Docks0", (0.0, DOCK_Y, 38.0), "docks"),
    ("Docks1", (28.0, DOCK_Y, 38.0), "docks"),
    ("Field0", (-26.0, 0.05, -32.0), "field"),
    ("Field1", (5.0, 0.05, -32.0), "field"),
    ("Field2", (-28.0, 0.05, -15.0), "field"),
]

# Wall weapons: (name, weapon, model, price, x, y, z, yaw).
WALL_WEAPONS = [
    ("Shotgun", "m870", "m870/m870.glb", 500, 24.6, HALL_Y, -21.25, 0),
    ("Marksman", "dm7", "dm7/dm7.glb", 500, 43.7, HALL_Y, -6.5, -90),
    ("SMG", "pdw9", "pdw9/pdw9.glb", 1000, -7.0, HALL_Y, -25.75, 0),
    ("Rifle", "ak47", "ak47/ak47.glb", 1200, -16.55, HALL_Y, 1.8, 90),
    ("BurstRifle", "kr12", "kr12/kr12.glb", 1200, -2.0, HALL_Y, -26.65, 180),
    ("AutoShotgun", "sg12", "sg12/sg12.glb", 1500, 12.0, DOCK_Y, 33.65, 0),
]

# Drinks: (key, x, y, z, yaw), one or two a zone.
DRINKS = [
    ("second_wind", 43.45, HALL_Y, -13.0, -90),
    ("quickload", 5.0, HALL_Y, -25.45, 0),
    ("bulwark", -16.25, HALL_Y, 8.0, 90),
    ("hair_trigger", 26.0, DOCK_Y, 33.9, 0),
    ("long_stride", -33.0, 0.05, -18.0, 90),
]

# The mystery crate's spots; the first is where it starts.
CRATES = [
    ("Office", 23.5, HALL_Y, -2.5, 180),
    ("Hall", 0.5, HALL_Y, 29.5, 0),
    ("Docks", 2.0, DOCK_Y, 39.0, 180),
    ("Field", -26.0, 0.05, -33.5, 0),
]

POWER_SWITCH = (-34.6, 0.05, -24.0, 90)
FORGE = (-15.6, DOCK_Y, 39.5, 90)
# The electric fence across the top of the dock ramp (x scale fits 4 m).
FENCE = ("DockFence", 18.5, HALL_Y, 31.0, 180, 0.5)

PLAYER_STARTS = [(36.5, -13.8, -90), (38.5, -14.2, -90), (36.5, -8.2, -90), (38.5, -8.6, -90)]

# Live lights. Work lights are dim flickering amber emergency lamps on from
# the start (shadowless; firelight carries the primary warm mood); power lights
# come on with the power, from the switch outwards.
# Work lights: the survivors' LED floods on tripods (Poly Haven's flood
# lights), (x, z, yaw): yaw 0 faces +z, 90 faces +x. Their cold light is the
# counterpoint to the fires; it is baked with its shadows.
WORK_LIGHTS = [
    (2.0, -9.5, -90.0),
    (-13.5, -1.5, 150.0),
    (40.5, 19.5, -90.0),
    (37.0, -2.2, 215.0),
]
WORK_LIGHT_MODEL = "res://assets/props/work_lights/work_light_tripod.gltf"
# The flood heads' height and reach forward of the tripod's centre, and how
# far they tilt down.
WORK_LIGHT_HEAD = (1.58, 0.4)
WORK_LIGHT_TILT = 18.0
POWER_LIGHTS = [
    (37.0, 8.0, -6.0),
    (22.0, 8.0, -12.0),
    (8.0, 8.0, -18.0),
    (-8.0, 8.0, -18.0),
    (-8.0, 8.0, -6.0),
    (8.0, 8.0, -6.0),
    (-8.0, 8.0, 8.0),
    (20.0, 8.0, 6.0),
    (34.0, 8.0, 12.0),
    (-8.0, 8.0, 20.0),
    (6.0, 8.0, 27.0),
    (28.0, 8.0, 26.0),
]

# The chalk outline drawn on the wall over each wall weapon, by its class
# (optional art: assets/textures/zombies/chalk_outline_<class>.png).
CHALK = {"m870": "shotgun", "sg12": "shotgun", "dm7": "sniper_rifle", "pdw9": "smg", "ak47": "rifle", "kr12": "rifle", "m1911": "pistol"}

# Grime and blood (optional art): (art, x, y, z, facing) where facing is the
# way the decal projects: "down" onto the floor, or "-z", "+x", ... onto a wall.
DECALS = [
    ("grime_wall_decal_1", 22.8, 2.2, -25.9, "-z", 2.6),
    ("grime_wall_decal_2", 43.9, 2.4, -3.5, "+x", 3.0),
    ("grime_wall_decal_1", -16.7, 2.0, 18.0, "-x", 3.0),
    ("blood_smear_decal_1", 19.0, 0.0, -24.4, "down", 1.6),
    ("blood_smear_decal_2", -12.0, 0.0, -24.4, "down", 1.8),
    ("blood_smear_decal_3", 33.9, 0.0, 31.4, "down", 1.6),
    ("blood_smear_decal_2", 30.6, 0.0, -24.6, "down", 1.4),
]

# Night: dim smoky moonlight over the yards and through the roof's breach and
# windows, baked with its shadows (static: it costs nothing at runtime, and
# moving things take it from the lightmap's probes), dark but readable, as
# Black Ops' night maps keep a cool floor of moonlight under the fires.
# The day's high-bays go out of the bake except for a few very dim deep-amber
# lamps, letting the baked firelights dominate the warm bounce.
MOON = dict(color="Color(0.55, 0.64, 0.84, 1)", energy=0.7, pitch=-38.0, yaw=-60.0)
# Cool moonlight spilling into the halls through the smoke-holed roof and the
# high glazing: wide, soft, baked spots under the roof where the fires do not
# reach, so a zombie's silhouette and the floor ahead read everywhere.
MOON_SPILL = dict(color="Color(0.5, 0.6, 0.84, 1)", energy=4.0, range=20.0, angle=75.0, attenuation=0.5, height=7.6)
MOON_SPILLS = [
    # Production.
    (0.0, -12.0), (-12.0, -5.0), (9.0, -21.0), (-12.0, -21.0), (-2.0, -22.0), (-3.0, -4.0),
    # The start room (clear of the office block's roof).
    (29.0, -5.0), (31.0, -14.0),
    # The Stock Hall, round its two fires.
    (-10.0, 8.0), (-6.0, 22.0), (1.0, 18.0), (18.0, 28.0), (38.0, 5.0), (21.0, 14.0), (40.0, 28.0),
    (8.0, 29.0), (28.0, 23.0), (-12.0, 30.0),
]
NIGHT_LAMP_EVERY = 4
NIGHT_LAMP = dict(color="Color(1, 0.5, 0.2, 1)", energy=1.6)

# Divider pieces (model, width along the line, depth, height); the wall
# uses them in turn.
PIECES = [
    ("stack_wide_a", 2.55, 1.62, 4.02),
    ("pallet_rack_orange", 2.7, 1.1, 3.2),
    ("stack_tall_b", 2.32, 1.64, 2.67),
    ("stack_wide_b", 2.9, 1.9, 2.28),
    ("stack_wide_c", 2.28, 1.53, 2.91),
    ("stack_double", 1.6, 1.38, 2.22),
    ("pallet_rack_orange", 2.7, 1.1, 3.2),
    ("stack_wide_bowed", 2.68, 1.67, 2.9),
]
CLIP_HEIGHT = 5.0
CLIP_THICKNESS = 0.3
# Clip layers: zombies' barrier layer (6) and the player-only blocker (7),
# so bullets and grenades go through where the props have a gap.
CLIP_LAYER = (1 << 5) | (1 << 6)

# The scene's top-level nodes this script writes (all after SpawnPoints).
TAIL_ROOTS = (
    "SpawnPoints", "ZombiesLayout", "Doors", "Barriers", "WindowBlockers", "Spawns", "HoundSpawns",
    "WallWeapons", "DrinkMachines", "PowerSwitch", "Forge", "MysteryCrates", "Traps", "Director",
)

# ---------------------------------------------------------------------------
# Scene text handling
# ---------------------------------------------------------------------------


@dataclass
class Block:
    kind: str  # "header", "ext", "sub", "node", "conn", "editable"
    text: str
    id: str = ""
    path: str = ""  # node path relative to the root ("." for the root)


def parse(src: str) -> list[Block]:
    blocks = []
    for chunk in re.split(r"\n(?=\[)", src):
        head = chunk.split("\n", 1)[0]
        if head.startswith("[gd_scene"):
            blocks.append(Block("header", chunk))
        elif head.startswith("[ext_resource"):
            blocks.append(Block("ext", chunk, re.search(r' id="([^"]+)"', head).group(1)))
        elif head.startswith("[sub_resource"):
            blocks.append(Block("sub", chunk, re.search(r' id="([^"]+)"', head).group(1)))
        elif head.startswith("[node"):
            name = re.search(r'name="([^"]+)"', head).group(1)
            parent = re.search(r'parent="([^"]*)"', head)
            if parent is None:
                path = "."
            elif parent.group(1) == ".":
                path = name
            else:
                path = parent.group(1) + "/" + name
            blocks.append(Block("node", chunk, path=path))
        else:
            blocks.append(Block("other", chunk))
    return blocks


def fmt(v: float) -> str:
    if abs(v) < 5e-7:
        v = 0.0
    s = f"{v:.6f}".rstrip("0").rstrip(".")
    return s if s not in ("-0", "") else "0"


def transform(x, y, z, yaw=0.0, sx=1.0, sy=1.0, sz=1.0) -> str:
    """A Transform3D (rows of the basis, then the origin) for a yaw in
    degrees (turning +z towards +x) and a scale along local axes."""
    a = math.radians(yaw)
    c, s = math.cos(a), math.sin(a)
    # Basis columns: x' = (c, 0, -s) * sx, y' = (0, 1, 0) * sy, z' = (s, 0, c) * sz
    rows = [
        (c * sx, 0.0, s * sz),
        (0.0, sy, 0.0),
        (-s * sx, 0.0, c * sz),
    ]
    vals = [v for row in rows for v in row] + [x, y, z]
    return "Transform3D(" + ", ".join(fmt(v) for v in vals) + ")"


# ---------------------------------------------------------------------------
# Collision footprints of existing nodes (to find what is in the way)
# ---------------------------------------------------------------------------


def mat_of(block_text: str):
    m = re.search(r"\ntransform = Transform3D\(([^)]*)\)", block_text)
    if not m:
        p = re.search(r"\nposition = Vector3\(([^)]*)\)", block_text)
        o = [float(v) for v in p.group(1).split(",")] if p else [0.0, 0.0, 0.0]
        return [[1, 0, 0, o[0]], [0, 1, 0, o[1]], [0, 0, 1, o[2]]]
    v = [float(x) for x in m.group(1).split(",")]
    return [[v[0], v[1], v[2], v[9]], [v[3], v[4], v[5], v[10]], [v[6], v[7], v[8], v[11]]]


def mul(a, b):
    out = []
    for i in range(3):
        row = []
        for j in range(4):
            val = sum(a[i][k] * b[k][j] for k in range(3))
            if j == 3:
                val += a[i][3]
            row.append(val)
        out.append(row)
    return out


def apply(m, p):
    return [m[i][0] * p[0] + m[i][1] * p[1] + m[i][2] * p[2] + m[i][3] for i in range(3)]


def footprints(blocks: list[Block]) -> dict[str, list[tuple[float, float, float, float, float, float]]]:
    """World AABBs (x0, x1, y0, y1, z0, z1) of every box collision shape,
    keyed by the node path of each shape."""
    sizes = {}
    for b in blocks:
        if b.kind == "sub" and 'type="BoxShape3D"' in b.text:
            m = re.search(r"size = Vector3\(([^)]*)\)", b.text)
            sizes[b.id] = [float(v) for v in m.group(1).split(",")] if m else [1.0, 1.0, 1.0]
    mats = {}
    nodes = {b.path: b for b in blocks if b.kind == "node"}

    def world(path):
        if path in mats:
            return mats[path]
        b = nodes[path]
        local = mat_of(b.text)
        if path == ".":
            mats[path] = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, 0]]
            return mats[path]
        parent = path.rsplit("/", 1)[0] if "/" in path else "."
        mats[path] = mul(world(parent), local)
        return mats[path]

    out = {}
    for path, b in nodes.items():
        m = re.search(r'\nshape = SubResource\("([^"]+)"\)', b.text)
        if not m or m.group(1) not in sizes:
            continue
        w = world(path)
        h = [s / 2 for s in sizes[m.group(1)]]
        pts = [apply(w, [sx * h[0], sy * h[1], sz * h[2]]) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)]
        xs, ys, zs = zip(*pts)
        out[path] = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
    return out, world


def overlaps(a, b, pad=0.0):
    return a[0] < b[1] + pad and b[0] < a[1] + pad and a[4] < b[5] + pad and b[4] < a[5] + pad


# ---------------------------------------------------------------------------
# Building
# ---------------------------------------------------------------------------


class Builder:
    def __init__(self, blocks: list[Block]):
        self.blocks = blocks
        self.exts: list[str] = []
        self.subs: list[str] = []
        self.nodes: list[str] = []
        self.ext_ids: dict[str, str] = {}
        # Resources the rest of the scene (the photo pass) uses under ids
        # this script owns: each keeps its id, and new numbers skip them, so
        # a change in what this script declares never repoints them.
        self.pinned: dict[str, str] = {}
        paths = {blk.id: re.search(r'path="([^"]+)"', blk.text).group(1)
                 for blk in blocks if blk.kind == "ext" and blk.id.startswith("zl_")}
        self.pinned_kind = {paths[blk.id]: re.search(r'type="([^"]+)"', blk.text).group(1)
                            for blk in blocks if blk.kind == "ext" and blk.id.startswith("zl_")}
        for blk in blocks:
            if blk.kind == "node" and not blk.path.startswith(TAIL_ROOTS):
                for rid in re.findall(r'ExtResource\("(zl_[^"]+)"\)', blk.text):
                    if rid in paths:
                        self.pinned[paths[rid]] = rid
        self.next_n = 1
        self.sub_n = 0
        # Everything the new layout occupies, to clear stock and racks from.
        self.claims: list[tuple[float, float, float, float, float, float]] = []

    def ext(self, kind: str, path: str, rid: str = "") -> str:
        """Declares an external resource. Ids are numbered in order, and the
        rest of the scene (the photo pass) reuses some of them, so a new
        resource takes a named `rid` rather than shifting the numbers."""
        if path not in self.ext_ids:
            if path in self.pinned:
                rid = self.pinned[path]
            elif not rid:
                taken = set(self.pinned.values())
                while "zl_%d" % self.next_n in taken:
                    self.next_n += 1
                rid = "zl_%d" % self.next_n
                self.next_n += 1
            self.ext_ids[path] = rid
            self.exts.append(f'[ext_resource type="{kind}" path="{path}" id="{rid}"]')
        return self.ext_ids[path]

    def box(self, size) -> str:
        self.sub_n += 1
        rid = "zl_box_%d" % self.sub_n
        self.subs.append(f'[sub_resource type="BoxShape3D" id="{rid}"]\nsize = Vector3({fmt(size[0])}, {fmt(size[1])}, {fmt(size[2])})')
        return rid

    def node(self, name, parent, typ=None, instance=None, props: list[str] | None = None, meta: dict | None = None):
        head = f'[node name="{name}"'
        if typ:
            head += f' type="{typ}"'
        head += f' parent="{parent}"'
        if instance:
            head += f' instance=ExtResource("{instance}")'
        head += "]"
        lines = [head] + (props or [])
        for k, v in (meta or {}).items():
            lines.append(f"metadata/{k} = {v}")
        self.nodes.append("\n".join(lines))

    def claim(self, x0, x1, z0, z1, y0=-2.0, y1=6.0):
        self.claims.append((min(x0, x1), max(x0, x1), y0, y1, min(z0, z1), max(z0, z1)))


def rotated_extent(yaw, w, d):
    """Half extents along x and z of a w (local x) by d (local z) footprint."""
    a = math.radians(yaw)
    c, s = abs(math.cos(a)), abs(math.sin(a))
    return (w * c + d * s) / 2, (w * s + d * c) / 2


def build(blocks: list[Block]) -> tuple[str, list[str]]:
    b = Builder(blocks)
    report: list[str] = []
    shapes, world = footprints(blocks)

    # Kept obstacles: anything with collision that this layout never removes
    # (structure, machines but racks, the shell, the office and rooms).
    def removable(path: str) -> bool:
        if path.startswith("PhotoPass/Stock/DeliveryTruck"):
            return False
        return path.startswith("PhotoPass/Stock/") or path.startswith("PhotoPass/Machines/PalletRackOrange")

    kept = {p: a for p, a in shapes.items() if not removable(p) and not p.startswith(("Barriers", "WindowBlockers", "Doors", "WallWeapons", "DrinkMachines", "PowerSwitch", "Forge", "MysteryCrates", "Traps", "Zombies", "Boundary"))}

    def blocked(area) -> list[str]:
        return [p for p, a in kept.items() if overlaps(a, area) and a[3] > area[2] + 0.15 and a[2] < area[3]]

    root = "ZombiesLayout"
    b.node("SpawnPoints", ".", "Node3D")
    for i, (x, z, yaw) in enumerate(PLAYER_STARTS):
        b.node(f"Survivor{i}", "SpawnPoints", "Marker3D", props=[f"transform = {transform(x, 0.05, z, yaw)}"])
    b.node(root, ".", "Node3D")

    # --- Dividers ---------------------------------------------------------
    b.node("Dividers", root, "Node3D")
    for div in DIVIDERS:
        parent = f"{root}/Dividers"
        b.node(div.name, parent, "Node3D")
        parent = f"{parent}/{div.name}"
        yaw = 0 if div.axis == "x" else 90
        # The clip, in runs between the gaps.
        runs = []
        cursor = div.start
        for gap in sorted(div.gaps, key=lambda g: g.at):
            runs.append((cursor, gap.at - gap.width / 2))
            cursor = gap.at + gap.width / 2
        runs.append((cursor, div.end))
        for i, (a, c) in enumerate(runs):
            length = c - a
            if length <= 0.05:
                continue
            mid = (a + c) / 2
            x, z = (mid, div.fixed) if div.axis == "x" else (div.fixed, mid)
            shape = b.box((length, CLIP_HEIGHT, CLIP_THICKNESS))
            b.node(f"Clip{i}", parent, "StaticBody3D", props=[
                f"transform = {transform(x, CLIP_HEIGHT / 2, z, yaw)}",
                f"collision_layer = {CLIP_LAYER}",
                "collision_mask = 0",
            ])
            b.node("Shape", f"{parent}/Clip{i}", "CollisionShape3D", props=[f'shape = SubResource("{shape}")'])
            # Pieces along the run: the next in turn where it fits, else the
            # widest that does; a kept obstacle (a column, a machine) fills
            # its own stretch.
            n = 0
            k = 0
            t = a + 0.04
            covered = []
            while t < c - 0.5:
                order = [PIECES[(k + j + len(div.name)) % len(PIECES)] for j in range(len(PIECES))]
                order = order[:1] + sorted(order[1:], key=lambda p: -p[1])
                placed = None
                for model, w, d, h in order:
                    if t + w > c + 0.04:
                        continue
                    centre = t + w / 2
                    px, pz = (centre, div.fixed) if div.axis == "x" else (div.fixed, centre)
                    hx, hz = rotated_extent(yaw, w, d)
                    area = (px - hx, px + hx, 0.1, h, pz - hz, pz + hz)
                    if not blocked(area):
                        placed = (model, w, d, h, px, pz, area)
                        break
                if placed is None:
                    t += 0.1
                    continue
                model, w, d, h, px, pz, area = placed
                k += 1
                b.claim(area[0], area[1], area[4], area[5])
                jitter = ((n * 37) % 7 - 3) * 0.6
                name = f"Piece{i}_{n}"
                ext = b.ext("PackedScene", PROPS + model + ".gltf")
                shape = b.box((w * 0.98, h, d * 0.9))
                b.node(name, parent, "StaticBody3D", props=[f"transform = {transform(px, 0.0, pz, yaw + jitter)}"], meta={"surface": '"cardboard"'})
                b.node("Model", f"{parent}/{name}", instance=ext)
                b.node("Shape", f"{parent}/{name}", "CollisionShape3D", props=[
                    f"transform = {transform(0, h / 2, 0)}",
                    f'shape = SubResource("{shape}")',
                ])
                covered.append((t, t + w))
                n += 1
                t += w + 0.04
            # Stretches neither a piece nor a kept obstacle covers.
            for p, o in kept.items():
                if o[3] < 1.0:
                    continue
                lo, hi = (o[0], o[1]) if div.axis == "x" else (o[4], o[5])
                across = (o[4], o[5]) if div.axis == "x" else (o[0], o[1])
                if across[0] < div.fixed + 0.3 and across[1] > div.fixed - 0.3:
                    covered.append((lo, hi))
            covered.sort()
            cursor_open = a
            holes = []
            for lo, hi in covered:
                if lo - cursor_open > 0.3:
                    holes.append((cursor_open, lo))
                cursor_open = max(cursor_open, hi)
            if c - cursor_open > 0.3:
                holes.append((cursor_open, c))
            # Plug what is left with a pallet tower turned endways (1.08 m
            # along the line), nudged in from a gap's edge.
            for lo, hi in holes:
                centre = (lo + hi) / 2
                if hi >= c - 0.01 and c < div.end:
                    centre = hi - 0.56
                if lo <= a + 0.01 and a > div.start:
                    centre = lo + 0.56
                px, pz = (centre, div.fixed) if div.axis == "x" else (div.fixed, centre)
                name = f"Plug{i}_{len(holes)}_{int(centre * 10)}"
                ext = b.ext("PackedScene", PROPS + "pallet_tower_tall.gltf")
                shape = b.box((1.25, 2.96, 1.05))
                b.node(name, parent, "StaticBody3D", props=[f"transform = {transform(px, 0.0, pz, yaw + 90)}"], meta={"surface": '"wood"'})
                b.node("Model", f"{parent}/{name}", instance=ext)
                b.node("Shape", f"{parent}/{name}", "CollisionShape3D", props=[
                    f"transform = {transform(0, 1.48, 0)}",
                    f'shape = SubResource("{shape}")',
                ])
                report.append(f"  plugged {div.name} {lo:.2f}..{hi:.2f}")
            report.append(f"divider {div.name} run {i}: {n} pieces over {length:.1f} m")
            span = (a, c)
            if div.axis == "x":
                b.claim(span[0], span[1], div.fixed - 0.5, div.fixed + 0.5)
            else:
                b.claim(div.fixed - 0.5, div.fixed + 0.5, span[0], span[1])

    # --- Doors --------------------------------------------------------------
    door_scene = b.ext("PackedScene", "res://scenes/zombies/door.tscn")
    b.node("Doors", ".", "Node3D")
    for d in DOORS:
        b.node(d.name, "Doors", instance=door_scene, props=[
            f"transform = {transform(d.x, d.y, d.z, d.yaw)}",
            f"width = {fmt(d.width)}",
            "collision_layer = 9",
            f"price = {d.price}",
            f'zone = "{d.zone}"',
            f'kind = "{d.kind}"',
            f'description = "{d.description}"',
        ])
        hx, hz = rotated_extent(d.yaw, d.width, 5.0)
        b.claim(d.x - hx, d.x + hx, d.z - hz, d.z + hz)

    # --- Windows ------------------------------------------------------------
    barrier_scene = b.ext("PackedScene", "res://scenes/zombies/barrier.tscn")
    b.node("Barriers", ".", "Node3D")
    b.node("WindowBlockers", ".", "Node3D")
    block_shape = b.box((2.0, 4.0, 0.4))
    for w in WINDOWS:
        sx, sy = w.width / 2.0, w.height / 2.2
        b.node(w.name, "Barriers", instance=barrier_scene, props=[
            f"transform = {transform(w.x, w.floor, w.z, w.yaw, sx=sx, sy=sy)}",
            "collision_layer = 40",
            "collision_mask = 0",
        ])
        b.node(w.name, "WindowBlockers", "StaticBody3D", props=[
            f"transform = {transform(w.x, w.floor + 1.9, w.z, w.yaw, sx=sx)}",
            "collision_layer = 64",
            "collision_mask = 0",
        ])
        b.node("Shape", f"WindowBlockers/{w.name}", "CollisionShape3D", props=[f'shape = SubResource("{block_shape}")'])
        # Room for zombies to climb in: clear the inside apron.
        a = math.radians(w.yaw)
        ix, iz = math.sin(a), math.cos(a)
        cx, cz = w.x + ix * 1.6, w.z + iz * 1.6
        hx, hz = rotated_extent(w.yaw, w.width + 0.6, 3.0)
        b.claim(cx - hx, cx + hx, cz - hz, cz + hz)

    # --- Spawns -------------------------------------------------------------
    b.node("Spawns", ".", "Node3D")
    for w in WINDOWS:
        meta = {
            "via": "Vector3(%s, %s, %s)" % tuple(fmt(v) for v in w.via),
            "barrier": f'NodePath("../../Barriers/{w.name}")',
        }
        if w.zone:
            meta = {"zone": f'"{w.zone}"', **meta}
        b.node(w.name, "Spawns", "Marker3D", props=[f"transform = {transform(*w.spawn)}"], meta=meta)
    for name, pos, zone in GROUND_SPAWNS:
        b.node(name, "Spawns", "Marker3D", props=[f"transform = {transform(*pos)}"], meta={"zone": f'"{zone}"'})
    b.node("HoundSpawns", ".", "Node3D")
    for name, pos, zone in HOUND_SPOTS:
        meta = {"zone": f'"{zone}"'} if zone else None
        b.node(name, "HoundSpawns", "Marker3D", props=[f"transform = {transform(*pos)}"], meta=meta)

    # --- Wall weapons -------------------------------------------------------
    rack = b.ext("PackedScene", "res://scenes/props/weapon_rack.tscn")
    art_decal = b.ext("Script", "res://scripts/zombies_art_decal.gd")
    b.node("WallWeapons", ".", "Node3D")
    for name, weapon, model, price, x, y, z, yaw in WALL_WEAPONS:
        display = b.ext("PackedScene", "res://assets/weapons/" + model)
        b.node(name, "WallWeapons", instance=rack, props=[
            f"transform = {transform(x, y, z, yaw)}",
            f'weapon = "{weapon}"',
            f'display_model = ExtResource("{display}")',
            "display_scale = 0.15",
            f"price = {price}",
            "collision_layer = 9",
        ])
        claim_front(b, x, z, yaw, 1.6, 0.6, 1.6)
        b.node("Chalk", f"WallWeapons/{name}", "Decal", props=[
            f"transform = {decal_transform(0.0, 1.95, -0.3, '-z')}",
            "visible = false",
            "size = Vector3(1.7, 0.9, 0.9)",
            f'script = ExtResource("{art_decal}")',
            f'art = "chalk_outline_{CHALK.get(weapon, "rifle")}"',
        ])

    # --- Drinks -------------------------------------------------------------
    machine = b.ext("PackedScene", "res://scenes/zombies/drink_machine.tscn")
    b.node("DrinkMachines", ".", "Node3D")
    for key, x, y, z, yaw in DRINKS:
        name = "".join(p.capitalize() for p in key.split("_"))
        b.node(name, "DrinkMachines", instance=machine, props=[f"transform = {transform(x, y, z, yaw)}", f'drink = "{key}"'])
        claim_front(b, x, z, yaw, 1.3, 1.0, 1.8)

    # --- Power, forge, crates, fence -----------------------------------------
    x, y, z, yaw = POWER_SWITCH
    b.node("PowerSwitch", ".", instance=b.ext("PackedScene", "res://scenes/zombies/power_switch.tscn"), props=[f"transform = {transform(x, y, z, yaw)}"])
    claim_front(b, x, z, yaw, 1.4, 0.9, 1.8)
    x, y, z, yaw = FORGE
    b.node("Forge", ".", instance=b.ext("PackedScene", "res://scenes/zombies/forge.tscn"), props=[f"transform = {transform(x, y, z, yaw)}"])
    claim_front(b, x, z, yaw, 2.4, 1.8, 1.8)
    crate = b.ext("PackedScene", "res://scenes/zombies/mystery_crate.tscn")
    b.node("MysteryCrates", ".", "Node3D")
    for name, x, y, z, yaw in CRATES:
        b.node(name, "MysteryCrates", instance=crate, props=[f"transform = {transform(x, y, z, yaw)}"])
        claim_front(b, x, z, yaw, 2.0, 0.9, 1.8)
    trap = b.ext("PackedScene", "res://scenes/zombies/electric_trap.tscn")
    b.node("Traps", ".", "Node3D")
    name, x, y, z, yaw, sx = FENCE
    b.node(name, "Traps", instance=trap, props=[f"transform = {transform(x, y, z, yaw, sx=sx)}"])

    b.node("Decals", root, "Node3D")
    for i, (art, x, y, z, facing, size) in enumerate(DECALS):
        b.node(f"Decal{i}", f"{root}/Decals", "Decal", props=[
            f"transform = {decal_transform(x, y, z, facing)}",
            "visible = false",
            f"size = Vector3({fmt(size)}, 0.8, {fmt(size)})",
            f'script = ExtResource("{art_decal}")',
            f'art = "{art}"',
        ])

    # --- Lights -------------------------------------------------------------
    a, yw = math.radians(MOON["pitch"]), math.radians(MOON["yaw"])
    # A light shines down its -z: aim it by yaw, then pitch.
    cy, sy_, cp, sp = math.cos(yw), math.sin(yw), math.cos(a), math.sin(a)
    rows = [(cy, sy_ * sp, sy_ * cp), (0.0, cp, -sp), (-sy_, cy * sp, cy * cp)]
    moon = "Transform3D(" + ", ".join(fmt(v) for r in rows for v in r) + ", 0, 30, 0)"
    b.node("Moon", root, "DirectionalLight3D", props=[
        f"transform = {moon}",
        f"light_color = {MOON['color']}",
        f"light_energy = {MOON['energy']}",
        "light_angular_distance = 0.5",
        # Static: baked with its shadows. A dynamic light bakes only its
        # bounce, and scripts/warehouse.gd draws it live without shadows.
        "light_bake_mode = 1",
        "shadow_enabled = true",
        "sky_mode = 0",
    ])
    # Bake-only: freed in the game (scripts/baked_lights.gd), so they cost no
    # frame time; moving things take their light from the lightmap's probes.
    baked = b.ext("Script", "res://scripts/baked_lights.gd")
    b.node("MoonSpill", root, "Node3D", props=[f'script = ExtResource("{baked}")'])
    for i, (x, z) in enumerate(MOON_SPILLS):
        b.node(f"Spill{i}", f"{root}/MoonSpill", "SpotLight3D", props=[
            f"transform = Transform3D(1, 0, 0, 0, 0, 1, 0, -1, 0, {fmt(x)}, {fmt(MOON_SPILL['height'])}, {fmt(z)})",
            f"light_color = {MOON_SPILL['color']}",
            f"light_energy = {fmt(MOON_SPILL['energy'])}",
            "light_specular = 0.0",
            "light_bake_mode = 1",
            "shadow_enabled = true",
            f"spot_range = {fmt(MOON_SPILL['range'])}",
            f"spot_angle = {fmt(MOON_SPILL['angle'])}",
            f"spot_attenuation = {fmt(MOON_SPILL['attenuation'])}",
            "spot_angle_attenuation = 0.6",
        ])
    # Declared here, as before, so the numbered ids the photo pass shares
    # (warehouse_fx, baked_lights) stay put.
    b.ext("Script", "res://scripts/warehouse_fx.gd")
    apoc.emit(b, root, art_decal, report)
    tripod = b.ext("PackedScene", WORK_LIGHT_MODEL, rid="zl_tripod")
    b.node("WorkLights", root, "Node3D")
    b.node("Floods", f"{root}/WorkLights", "Node3D", props=[f'script = ExtResource("{baked}")'])
    for i, (x, z, yaw) in enumerate(WORK_LIGHTS):
        b.node(f"Tripod{i}", f"{root}/WorkLights", instance=tripod, props=[f"transform = {transform(x, HALL_Y, z, yaw)}"])
        a, t = math.radians(yaw), math.radians(WORK_LIGHT_TILT)
        up, ahead = WORK_LIGHT_HEAD
        f = (math.sin(a), 0.0, math.cos(a))
        d = (f[0] * math.cos(t), -math.sin(t), f[2] * math.cos(t))  # the beam
        # A light shines down its -z: basis z = -d, x = up x z, y = z x x.
        zx, zy, zz = -d[0], -d[1], -d[2]
        xx, xy, xz = zz, 0.0, -zx
        n = math.hypot(xx, xz)
        xx, xz = xx / n, xz / n
        yx, yy, yz = zy * xz - zz * xy, zz * xx - zx * xz, zx * xy - zy * xx
        basis = ", ".join(fmt(v) for v in (xx, yx, zx, xy, yy, zy, xz, yz, zz))
        hx, hz = x + f[0] * ahead, z + f[2] * ahead
        b.node(f"Flood{i}", f"{root}/WorkLights/Floods", "SpotLight3D", props=[
            f"transform = Transform3D({basis}, {fmt(hx)}, {fmt(HALL_Y + up)}, {fmt(hz)})",
            "light_color = Color(0.82, 0.9, 1, 1)",
            "light_energy = 5.0",
            "light_size = 0.25",
            "light_specular = 0.35",
            "light_bake_mode = 1",
            "shadow_enabled = true",
            "spot_range = 22.0",
            "spot_angle = 42.0",
            "spot_attenuation = 1.0",
        ])
    power_lights = b.ext("Script", "res://scripts/zombies_power_lights.gd")
    b.node("PowerLights", root, "Node3D", props=[f'script = ExtResource("{power_lights}")'])
    for i, (x, y, z) in enumerate(POWER_LIGHTS):
        b.node(f"HighBay{i}", f"{root}/PowerLights", "SpotLight3D", props=[
            f"transform = Transform3D(1, 0, 0, 0, 0, 1, 0, -1, 0, {fmt(x)}, {fmt(y)}, {fmt(z)})",
            "visible = false",
            "light_color = Color(0.86, 0.93, 1, 1)",
            "light_energy = 9.0",
            "light_volumetric_fog_energy = 0.9",
            "light_specular = 0.5",
            "light_bake_mode = 0",
            "spot_range = 14.0",
            "spot_angle = 64.0",
            "spot_attenuation = 0.9",
            "distance_fade_enabled = true",
            "distance_fade_begin = 50.0",
            "distance_fade_length = 10.0",
        ])

    # --- Director (unchanged) ------------------------------------------------
    b.node("Director", ".", "ZombieDirector", props=[
        f'zombie_scene = ExtResource("{b.ext("PackedScene", "res://scenes/zombies/zombie.tscn")}")',
        f'power_up_scene = ExtResource("{b.ext("PackedScene", "res://scenes/zombies/power_up.tscn")}")',
    ])

    # --- Remove what is in the way --------------------------------------------
    doomed = set()
    for path, area in shapes.items():
        if not removable(path):
            continue
        if any(overlaps(area, c) for c in b.claims):
            top = "/".join(path.split("/")[:3])
            doomed.add(top)
    report.append(f"removed {len(doomed)} stock pieces and racks in the way: " + ", ".join(sorted(p.split("/")[-1] for p in doomed)))

    # --- Write ----------------------------------------------------------------
    # Old Zombies resources go unless something kept still uses them (the
    # HUD's script sits above the part rewritten here).
    kept_text = "\n".join(
        blk.text for blk in blocks if blk.kind == "node" and not blk.path.startswith(TAIL_ROOTS)
    )
    out = []
    tail_started = False
    for blk in blocks:
        if blk.kind == "ext" and blk.id.startswith("zl_"):
            continue
        if blk.kind == "ext" and blk.id.startswith("zm_") and f'ExtResource("{blk.id}")' not in kept_text:
            continue
        if blk.kind == "sub" and (blk.id.startswith("zl_") or blk.id.startswith("Shape_zm_")):
            continue
        if blk.kind == "node":
            if blk.path == "SpawnPoints":
                tail_started = True
            if tail_started:
                continue
            if any(blk.path == d or blk.path.startswith(d + "/") for d in doomed):
                continue
        out.append(blk)
    # Resources the rest of the scene still uses but this layout no longer
    # declares keep their ids too.
    for path in b.pinned:
        b.ext(b.pinned_kind[path], path)
    text = []
    inserted_ext = inserted_sub = False
    last_ext = max(i for i, blk in enumerate(out) if blk.kind == "ext")
    last_sub = max(i for i, blk in enumerate(out) if blk.kind == "sub")
    for i, blk in enumerate(out):
        text.append(blk.text.rstrip("\n"))
        if i == last_ext:
            text.extend(b.exts)
        if i == last_sub:
            text.extend(b.subs)
    text.extend(b.nodes)
    scene = "\n\n".join(t.strip("\n") for t in text) + "\n"
    scene = re.sub(r"\n{3,}", "\n\n", scene)
    scene = cut_north_wall(scene)
    scene = night_lamps(scene)
    scene = apocalypse_scene_tweaks(scene)
    return scene, report


def decal_transform(x, y, z, facing: str) -> str:
    """A decal (which projects down its -y) at x, y, z projecting `facing`."""
    rows = {
        "down": "1, 0, 0, 0, 1, 0, 0, 0, 1",
        "-z": "1, 0, 0, 0, 0, -1, 0, 1, 0",
        "+z": "1, 0, 0, 0, 0, 1, 0, -1, 0",
        "+x": "0, -1, 0, 1, 0, 0, 0, 0, 1",
        "-x": "0, 1, 0, -1, 0, 0, 0, 0, 1",
    }[facing]
    return f"Transform3D({rows}, {fmt(x)}, {fmt(y)}, {fmt(z)})"


def night_lamps(scene: str) -> str:
    """Takes the day's bake-only high-bays out of the bake, but for one in
    NIGHT_LAMP_EVERY, which stays as a dim sodium night lamp."""
    count = [0]

    def lamp(m):
        block = m.group(0)
        name = m.group(1)
        if name.startswith("HighBay") and count.__setitem__(0, count[0] + 1) is None and count[0] % NIGHT_LAMP_EVERY == 1:
            block = re.sub(r"light_color = Color\([^)]*\)", f"light_color = {NIGHT_LAMP['color']}", block)
            block = re.sub(r"light_energy = [0-9.]+", f"light_energy = {NIGHT_LAMP['energy']}", block)
            return re.sub(r"light_bake_mode = \d", "light_bake_mode = 1", block)
        return re.sub(r"light_bake_mode = \d", "light_bake_mode = 0", block)

    return re.sub(r'\[node name="(\w+)" type="(?:Spot|Omni)Light3D" parent="PhotoPass/Lighting/BakedLights"[^\n]*\]\n(?:[^\[\n][^\n]*\n)*', lamp, scene)


def apocalypse_scene_tweaks(scene: str) -> str:
    """Removes daylight holdovers so Warehouse stays dark, smoky, and firelit
    both in the baked lightmap and on every graphics preset."""
    # Disable daylight BreachSun so High never floods the exterior with sun.
    def kill_breach_sun(m):
        block = m.group(0)
        block = re.sub(r' groups=\["graphics_high_only"\]', "", block)
        block = re.sub(r"light_energy = [0-9.]+", "light_energy = 0.0", block)
        block = re.sub(r"light_bake_mode = \d", "light_bake_mode = 0", block)
        block = re.sub(r"shadow_enabled = true", "shadow_enabled = false", block)
        return block

    scene = re.sub(
        r'\[node name="BreachSun" type="DirectionalLight3D"[^\n]*\]\n(?:[^\[\n][^\n]*\n)*',
        kill_breach_sun,
        scene,
    )

    # Dim leftover daytime HighBay09/53 and disable their expensive shadow maps.
    def dim_highbay(m):
        block = m.group(0)
        block = re.sub(r"light_color = Color\([^)]*\)", "light_color = Color(1, 0.56, 0.24, 1)", block)
        block = re.sub(r"light_energy = [0-9.]+", "light_energy = 2.4", block)
        block = re.sub(r"shadow_enabled = true", "shadow_enabled = false", block)
        return block

    scene = re.sub(
        r'\[node name="HighBay(?:09|53)" type="SpotLight3D" parent="PhotoPass/Lighting"[^\n]*\]\n(?:[^\[\n][^\n]*\n)*',
        dim_highbay,
        scene,
    )

    # Tint BreachHaze FogMaterial to smoky warm amber-charcoal.
    def tint_haze(m):
        block = m.group(0)
        block = re.sub(r"density = [0-9.]+", "density = 0.045", block)
        block = re.sub(r"albedo = Color\([^)]*\)", "albedo = Color(0.28, 0.16, 0.1, 1)", block)
        return block

    scene = re.sub(
        r'\[sub_resource type="FogMaterial" id="FogMaterial_3tvoq"\]\n(?:[^\[\n][^\n]*\n)*',
        tint_haze,
        scene,
    )

    # Start unpowered LED panels dark in scene too (warehouse_apocalypse.gd restores on power).
    def dim_led(m):
        block = m.group(0)
        block = re.sub(r"emission_energy_multiplier = [0-9.]+", "emission_energy_multiplier = 0.0", block)
        return block

    scene = re.sub(
        r'\[sub_resource type="StandardMaterial3D" id="StandardMaterial3D_0ldau"\]\n(?:[^\[\n][^\n]*\n)*',
        dim_led,
        scene,
    )
    return scene


def claim_front(b: Builder, x, z, yaw, width, depth, front):
    """Claims a machine's footprint and the floor in front of it."""
    a = math.radians(yaw)
    fx, fz = math.sin(a), math.cos(a)
    cx, cz = x + fx * front / 2, z + fz * front / 2
    hx, hz = rotated_extent(yaw, width, depth + front)
    b.claim(cx - hx, cx + hx, cz - hz, cz + hz)


# ---------------------------------------------------------------------------
# The north wall's openings
# ---------------------------------------------------------------------------


def cut_north_wall(scene: str) -> str:
    """Splits the north wall's east block (HallNorth05, x 13.5 to 44.4) into
    solid pieces and lintels over the start room's windows. Cyclops blocks
    here are boxes from their origin to the size held in their position data;
    the wall shader is world-space, so the pieces need no UVs. The pieces
    share the original block's other data, so a later run can cut again from
    the first piece."""
    m = re.search(r'\[node name="HallNorth05" type="Node3D" parent="Shell"[^\n]*\]\ntransform = Transform3D\(([^)]*)\)\n(script = [^\n]*)\nmesh_vector_data = SubResource\("([^"]+)"\)\n(materials = [^\n]*)\n', scene)
    if m:
        anchor = m.group(0)
        script_line, mvd_id, materials = m.group(2), m.group(3), m.group(4)
    else:
        m = re.search(r'\[node name="HallNorth05w0" type="Node3D" parent="Shell"[^\n]*\]\ntransform = [^\n]*\n(script = [^\n]*)\nmesh_vector_data = SubResource\("([^"]+)"\)\n(materials = [^\n]*)\n', scene)
        if not m:
            sys.exit("HallNorth05 not found")
        anchor = m.group(0)
        script_line, mvd_id, materials = m.group(1), m.group(2), m.group(3)
    mvd = re.search(r'\[sub_resource type="Resource" id="%s"\]\n(.*?)(?=\n\n\[)' % re.escape(mvd_id), scene, re.S).group(1)
    pos_id = re.search(r'"position": SubResource\("([^"]+)"\)', mvd).group(1)
    template = mvd.replace(f'SubResource("{pos_id}")', "SubResource(\"@POS@\")")
    # Drop the block (or the pieces of an earlier cut) and their data.
    scene = scene.replace(anchor, "@WALL@\n", 1)
    scene = re.sub(r'\[node name="HallNorth05(?:[wl]\d+)?" type="Node3D" parent="Shell"[^\n]*\]\n(?:[^\[\n][^\n]*\n)*\n?', "", scene)
    scene = re.sub(r'\[sub_resource type="Resource" id="zw_[^"]+"\]\n(?:[^\[\n][^\n]*\n?)*\n?', "", scene)
    x0, x1 = 13.5, 44.4
    y_top, depth, z0 = 9.45, 0.4, -26.4
    pieces = []  # (x start, x end, y start)
    cursor = x0
    for cx, w, h in NORTH_WALL_OPENINGS:
        a, c = cx - w / 2, cx + w / 2
        pieces.append((cursor, a, 0.0))
        pieces.append((a, c, h))
        cursor = c
    pieces.append((cursor, x1, 0.0))
    subs = []
    nodes = []
    for i, (a, c, y0) in enumerate(pieces):
        kind = "l" if y0 > 0 else "w"
        sx, sy = c - a, y_top - y0
        pid, rid = f"zw_pos_{i}", f"zw_mvd_{i}"
        pts = []
        # The original box's vertex order.
        for px, py, pz in [(0, sy, 0), (0, sy, depth), (0, 0, depth), (0, 0, 0), (sx, sy, 0), (sx, sy, depth), (sx, 0, depth), (sx, 0, 0)]:
            pts += [px, py, pz]
        subs.append(f'[sub_resource type="Resource" id="{pid}"]\nscript = ExtResource("3_pchrb")\ndata = PackedFloat32Array({", ".join(fmt(v) for v in pts)})\ndata_type = 6\nstride = 3')
        subs.append(f'[sub_resource type="Resource" id="{rid}"]\n' + template.replace("@POS@", pid))
        name = "HallNorth05" + ("w0" if i == 0 else f"{kind}{i}")
        nodes.append(
            f'[node name="{name}" type="Node3D" parent="Shell"]\n'
            f"transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {fmt(a)}, {fmt(y0)}, {fmt(z0)})\n"
            f'{script_line}\nmesh_vector_data = SubResource("{rid}")\n{materials}\n'
        )
    scene = scene.replace("@WALL@\n", "\n".join(nodes), 1)
    # The data goes before the first node; the old block's own data stays
    # (unused) until the editor next saves the scene.
    first_node = scene.index("\n[node ")
    scene = scene[:first_node] + "\n\n" + "\n\n".join(subs) + "\n" + scene[first_node:]
    return re.sub(r"\n{3,}", "\n\n", scene)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    src = SCENE.read_text()
    scene, report = build(parse(src))
    for line in report:
        print(line)
    if not args.dry_run:
        SCENE.write_text(scene)
        print(f"wrote {SCENE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
