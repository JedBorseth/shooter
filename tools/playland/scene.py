"""Playland's materials and its scene, godot/scenes/playland.tscn: collision, and the
markers the game reads (docs/maps.md)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point

import prop_library
import world_detail

REPO = Path(__file__).resolve().parent.parent.parent
MATERIALS = REPO / "godot/materials/playland"
OUT = REPO / "godot/scenes/playland.tscn"

# --- Materials -------------------------------------------------------------------------------
# Each takes its colour from the mesh. name: (texture set or None, metres a tile, parameters). The sets
# are tools/park_surfaces.py's: pale, to be multiplied.
LOOKS = {
    # Underfoot.
    "pavers": ("park_pavers", 1.8, {"normal_strength": 1.0, "variation": 0.1}),                      # hexagons
    "herringbone": ("park_herringbone", 2.4, {"normal_strength": 1.0, "variation": 0.1}),            # clay blocks
    "paving": ("park_resin", 2.0, {"normal_strength": 0.9, "variation": 0.08, "anti_tile": 0.8}),    # smooth resin, any colour
    "asphalt": ("park_asphalt", 2.4, {"normal_strength": 1.0, "variation": 0.14, "anti_tile": 0.8}),
    "concrete": ("park_concrete", 3.0, {"normal_strength": 0.9, "variation": 0.1, "grime": 0.15, "anti_tile": 0.7}),
    "tiles": ("park_tiles", 1.2, {"normal_strength": 0.8, "variation": 0.04}),
    "planks": ("park_planks", 1.9, {"normal_strength": 1.0, "variation": 0.1}),
    "carpet": ("park_carpet", 0.8, {"normal_strength": 0.8, "variation": 0.08, "specular": 0.2}),
    # Walls and roofs.
    "plaster": ("park_plaster", 2.4, {"normal_strength": 0.9, "variation": 0.05, "grime": 0.12, "anti_tile": 0.6}),
    "brick": ("park_brick", 2.4, {"normal_strength": 0.9, "variation": 0.08, "grime": 0.12}),
    "boards": ("park_boards", 2.4, {"normal_strength": 1.0, "variation": 0.04, "grime": 0.1}),
    "sheet": ("park_sheet", 2.0, {"normal_strength": 0.9, "variation": 0.05, "grime": 0.08}),
    "roofing": ("park_roofing", 2.4, {"normal_strength": 0.9, "variation": 0.08}),
    "paint": ("park_paint", 1.0, {"normal_strength": 0.6, "variation": 0.03, "grime": 0.03}),
    "canvas": ("park_canvas", 1.0, {"normal_strength": 0.7, "variation": 0.05, "specular": 0.3}),
    # Ground that grows.
    "soil": ("park_soil", 1.6, {"normal_strength": 1.2, "variation": 0.2, "specular": 0.2, "anti_tile": 0.8}),
    "rock": ("park_rock", 3.6, {"normal_strength": 1.2, "variation": 0.18, "specular": 0.35, "anti_tile": 0.5}),
    "woods": ("park_grass", 17.0, {"normal_strength": 1.6, "variation": 0.3, "specular": 0.05, "anti_tile": 1.0}),   # far trees
    "grass": ("park_grass", 2.6, {"normal_strength": 0.8, "variation": 0.22, "specular": 0.15, "anti_tile": 1.0}),
}
TINT = 0.88  # under the midday sun a white wall keeps its texture
STANDARD = {
    "chrome": "metallic = 0.95\nroughness = 0.22",
    "glow": "shading_mode = 0",
}
# Materials with a shader of their own (godot/shaders/park_*.gdshader).
SHADERS = {
    "glass": "",            # see-through: put something behind it
    "window": "",           # a pane on a solid wall, with a lit room painted behind it
    "water": 'shader_parameter/waves = SubResource("Waves")',
}
WAVES = """[sub_resource type="FastNoiseLite" id="Noise"]
frequency = 0.02
fractal_octaves = 3

[sub_resource type="NoiseTexture2D" id="Waves"]
width = 256
height = 256
seamless = true
as_normal_map = true
bump_strength = 6.0
noise = SubResource("Noise")

"""


def write_materials():
    MATERIALS.mkdir(parents=True, exist_ok=True)
    for name, (texture, tile, params) in LOOKS.items():
        params = {"metallic_scale": 0, "grime": 0.0, **params}
        lines = ['[gd_resource type="ShaderMaterial" format=3]', "", '[ext_resource type="Shader" path="res://shaders/world.gdshader" id="1_shader"]']
        lines += [f'[ext_resource type="Texture2D" path="res://assets/textures/{texture}/{k}.jpg" id="{i}_{k}"]'
                  for i, k in enumerate(("albedo", "normal", "orm"), 2)]
        lines += ["", "[resource]", 'shader = ExtResource("1_shader")', f"shader_parameter/tint = Color({TINT}, {TINT}, {TINT}, 1)", "shader_parameter/textured = true"]
        lines += [f'shader_parameter/{k}_tex = ExtResource("{i}_{k}")' for i, k in enumerate(("albedo", "normal", "orm"), 2)]
        lines += [f"shader_parameter/tile_size = {tile:g}", *(f"shader_parameter/{k} = {v:g}" for k, v in params.items()),
                  "shader_parameter/use_vertex_color = true"]
        (MATERIALS / f"{name}.tres").write_text("\n".join(lines) + "\n")
    for name, text in STANDARD.items():
        (MATERIALS / f"{name}.tres").write_text(
            f'[gd_resource type="StandardMaterial3D" format=3]\n\n[resource]\nvertex_color_use_as_albedo = true\n{text}\n')
    for name, text in SHADERS.items():
        (MATERIALS / f"{name}.tres").write_text(
            f'[gd_resource type="ShaderMaterial" format=3]\n\n[ext_resource type="Shader" path="res://shaders/park_{name}.gdshader" id="1_shader"]\n\n'
            f'{WAVES if "Waves" in text else ""}[resource]\nshader = ExtResource("1_shader")\n{text}'.rstrip() + "\n")
    world_detail.apply_folder(MATERIALS)


# --- Markers ----------------------------------------------------------------------------------------
# Spawn areas: the middle of the front line, the way it faces (degrees, 0 east, 90 south), and how
# many points. The first is where a match starts; the others a team falls back to.
SPAWNS = {
    "west": {"gate": ((-41.0, -2.5), -5, 8), "lakeside": ((-35.0, -27.0), 35, 7), "midway": ((-27.0, 32.0), -15, 7)},
    "east": {"gate": ((41.5, 2.5), 180, 8), "lakeside": ((35.0, -31.0), 160, 7), "midway": ((33.0, 28.5), 195, 7)},
}
# Hardpoint, in rotation order: name, label, centre, size (docs/maps.md: 0.3 m under the floor).
HILLS = [
    ("P1_Carousel", "Carousel", (0.0, 1.4, 9.2), (12.0, 3.4, 5.6)),
    ("P2_BumperCars", "Bumper Cars", (-23.5, 1.5, -20.0), (13.0, 3.4, 9.6)),
    ("P3_Comet", "Comet Deck", (20.0, 4.4, -17.6), (9.0, 3.4, 6.0)),
    ("P4_Workshop", "Workshop", (25.5, 1.4, 17.5), (12.0, 3.4, 8.0)),
    ("P5_Arcade", "Arcade", (-28.5, 1.4, 17.2), (6.4, 3.4, 13.0)),
]
SITES = [
    ("SiteA", "A", (25.0, 1.6, -30.5), (6.6, 3.6, 4.6), (25.0, 0.0, -31.8), 0.0),
    ("SiteB", "B", (9.0, 1.6, 28.0), (6.6, 3.6, 4.6), (9.0, 0.0, 28.0), 0.0),
]
TARGETS = [("EastWalk", (34.0, 1.5), 1.2), ("Midway", (24.0, 30.0), 1.6), ("Court", (9.5, 6.0), 1.4)]
# Rooms: name, centre, size, then room size, damping, wetness, and delay (ms) of the reverb.
ROOMS = [
    ("ArcadeHall", (-28.0, 3.1, 17.2), (8.0, 6.0, 14.4), 0.6, 0.35, 0.28, 14),
    ("ArcadeDown", (-19.0, 1.5, 17.8), (9.0, 2.9, 14.4), 0.4, 0.6, 0.2, 9),
    ("ArcadeUp", (-19.0, 4.7, 17.8), (9.0, 3.0, 14.4), 0.45, 0.55, 0.2, 11),
    ("Workshop", (25.5, 2.3, 18.5), (17.4, 4.6, 12.4), 0.65, 0.25, 0.3, 18),
    ("BumperCars", (-23.5, 1.8, -20.0), (16.4, 3.5, 12.4), 0.5, 0.4, 0.2, 12),
]


def number(v):
    v = round(float(v), 4)
    return str(int(v)) if v == int(v) else repr(v)


def vec(*v):
    return f"Vector3({', '.join(map(number, v))})"


def spawn_marks(middle, heading, count, free):
    """`count` points: a line abreast of four across the heading, and more behind it."""
    a = math.radians(heading)
    ahead, side = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    marks = []
    for row in range(5):
        for step in (-0.5, 0.5, -1.5, 1.5, -2.5, 2.5):
            p = np.array(middle) - ahead * 2.3 * row + side * 2.3 * step
            if len(marks) < count and free.contains(Point(*p)) and (row or len(marks) < 4):
                marks.append((p[0], p[1]))
    if len(marks) < count:
        raise SystemExit(f"spawns at {middle}: room for {len(marks)} of {count}")
    return [(x, z, -math.pi / 2 - a) for x, z in marks]


def write(colliders, plan, free, props, lamps):
    """`free` is the ground a spawn point may stand on."""
    subs, nodes = [], []

    def node(name, kind, parent, instance=None, **props):
        head = f'[node name="{name}"' + (f' type="{kind}"' if kind else "") + f' parent="{parent}"' + (f' instance=ExtResource("{instance}")' if instance else "") + "]"
        nodes.append("\n".join([head, *(f"{k.replace('__', '/')} = {v}" for k, v in props.items())]))

    node("Collision", "Node3D", ".")
    for surface in sorted({s for s, _ in colliders}):
        body = surface.capitalize()
        # "body" stops players and grenades, not bullets (rust/game/src/target.rs, BODY_LAYER).
        node(body, "StaticBody3D", "Collision", **({"collision_layer": 16} if surface == "body" else {}), metadata__surface=f'"{surface}"')
        for i, points in enumerate(p for s, p in colliders if s == surface):
            points = np.unique(np.round(points, 3), axis=0)
            subs.append(f'[sub_resource type="ConvexPolygonShape3D" id="{body}{i}"]\npoints = PackedVector3Array({", ".join(number(v) for v in points.ravel())})')
            node(f"S{i}", "CollisionShape3D", f"Collision/{body}", shape=f'SubResource("{body}{i}")')

    node("SpawnPoints", "Node3D", ".")
    starts = []
    for team, (side, areas) in enumerate(SPAWNS.items()):
        marks = [(name, *m) for name, (middle, heading, count) in areas.items() for m in spawn_marks(middle, heading, count, free)]
        starts.append(marks[0])
        for i, (name, x, z, yaw) in enumerate(marks):
            node(f"Team{team}_{i:02d}", "Marker3D", "SpawnPoints", position=vec(x, .05, z), rotation=vec(0, yaw, 0),
                 metadata__team=team, metadata__area=f'"{side} {name}"')
    node("Spawns", "Node3D", ".")
    for name, (_, x, z, yaw) in zip(("West", "East"), starts):
        node(name, "Marker3D", "Spawns", position=vec(x, .05, z), rotation=vec(0, yaw, 0))
    node("Flags", "Node3D", ".")
    for team, (x, z) in enumerate(((-37.5, 2.0), (37.5, 2.5))):
        node(f"Team{team}", "Marker3D", "Flags", position=vec(x, 0, z), metadata__team=team)
    node("Hardpoints", "Node3D", ".")
    for name, label, at, size in HILLS:
        node(name, "Marker3D", "Hardpoints", position=vec(*at), metadata__size=vec(*size), metadata__label=f'"{label}"')
    node("DominationFlags", "Node3D", ".")
    for name, (x, z) in plan.FLAGS.items():
        node(f"Flag{name}", "Marker3D", "DominationFlags", position=vec(x, 0, z), metadata__radius="3.0", metadata__label=f'"{name}"')
    node("ChargeSites", "Node3D", ".")
    node("SiteCrates", "Node3D", ".")
    subs.append('[sub_resource type="BoxShape3D" id="SiteCrate"]\nsize = Vector3(1.16, 0.89, 0.76)')
    for name, label, at, size, crate, yaw in SITES:
        node(name, "Marker3D", "ChargeSites", position=vec(*at), metadata__size=vec(*size), metadata__label=f'"{label}"')
        node(name, "StaticBody3D", "SiteCrates", position=vec(*crate), rotation=vec(0, yaw, 0), metadata__surface='"metal"')
        node("Crate", None, f"SiteCrates/{name}", instance=f"site_{label.lower()}")
        node("Shape", "CollisionShape3D", f"SiteCrates/{name}", position=vec(0, .445, 0), shape='SubResource("SiteCrate")')
    node("BotLanes", "Node3D", ".")
    for name, points in plan.LANES.items():
        node(name.capitalize(), "Node3D", "BotLanes")
        line = LineString(points)
        for i, (x, z) in enumerate(line.coords):
            node(f"P{i}", "Marker3D", f"BotLanes/{name.capitalize()}", position=vec(x, .05, z))
    node("Targets", "Node3D", ".")
    for name, (x, z), yaw in TARGETS:
        node(name, None, "Targets", instance="dummy", position=vec(x, 0, z), rotation=vec(0, yaw, 0))
    node("ReverbZones", "Node3D", ".")
    for name, at, size, room, damping, wet, delay in ROOMS:
        node(name, "ReverbZone", "ReverbZones", position=vec(*at), size=vec(*size), room_size=room, damping=damping, wet=wet, predelay_ms=number(delay))
    node("Soundscape", "Soundscape", ".", outdoor='"town"', outdoor_db="-18.0", indoor_db="-20.0")
    _, x, z, yaw = starts[0]
    node("Player", None, ".", instance="player", position=vec(x, .05, z), rotation=vec(0, yaw, 0))
    node("HUD", None, ".", instance="hud")
    node("PauseMenu", None, ".", instance="pause", player_path='NodePath("../Player")')

    node("Dressing", "Node3D", ".")
    for name in sorted({p[0] for p in props}):
        node(name.capitalize(), "Node3D", "Dressing")
    for i, (area, name, x, y, z, yaw, scale) in enumerate(props):
        extra = {"scale": vec(scale, scale, scale)} if scale != 1 else {}
        node(f"{name}_{i}", None, f"Dressing/{area.capitalize()}", instance=f"p_{name}", position=vec(x, y, z), rotation=vec(0, math.radians(yaw), 0), **extra)

    node("Lamps", "Node3D", ".")
    for i, (area, x, y, z, colour, energy, reach) in enumerate(lamps):
        node(f"{area}_{i}", "OmniLight3D", "Lamps", position=vec(x, y, z), light_color=f"Color({', '.join(map(number, colour))}, 1)",
             light_energy=number(energy), omni_range=number(reach), distance_fade_enabled="true", distance_fade_begin="28.0", distance_fade_length="8.0")

    scenes = {"player": "scenes/player.tscn", "park": "assets/maps/playland/park.gltf", "dummy": "scenes/props/target_dummy.tscn",
              "pause": "scenes/ui/pause_menu.tscn", "hud": "scenes/ui/hud.tscn",
              **{f"site_{k}": f"assets/models/charge_site_{k}/charge_site_{k}.gltf" for k in "ab"}}
    ext = [f'[ext_resource type="PackedScene" path="res://{p}" id="{k}"]' for k, p in scenes.items()]
    ext += [f'[ext_resource type="PackedScene" path="{prop_library.res_path(n)}" id="p_{n}"]' for n in sorted({p[1] for p in props})]
    ext += ['[ext_resource type="Script" path="res://scripts/playland.gd" id="level"]',
            '[ext_resource type="Texture2D" path="res://assets/skies/range_day.hdr" id="sky"]']
    # Bright midday. scripts/looks.gd grades it in the game.
    env = """[sub_resource type="PanoramaSkyMaterial" id="SkyMat"]
panorama = ExtResource("sky")

[sub_resource type="Sky" id="Sky"]
sky_material = SubResource("SkyMat")

[sub_resource type="Environment" id="Env"]
background_mode = 2
sky = SubResource("Sky")
sky_rotation = Vector3(0, 1.576, 0)
ambient_light_source = 3
ambient_light_energy = 2.1
reflected_light_source = 2
tonemap_mode = 3
tonemap_white = 8.0
tonemap_exposure = 0.72
ssao_enabled = true
glow_enabled = true
fog_enabled = true
fog_light_color = Color(0.68, 0.83, 1, 1)
fog_density = 0.0012
fog_sky_affect = 0.0"""
    root = """[node name="Playland" type="Node3D"]
script = ExtResource("level")

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("Env")

[node name="Sun" type="DirectionalLight3D" parent="."]
transform = Transform3D(0.8253356, -0.41894627, 0.37855667, 0, 0.670436, 0.7419673, -0.5646425, -0.61237204, 0.5533347, 0, 0, 0)
light_color = Color(1, 0.96, 0.9, 1)
light_energy = 2.6
shadow_enabled = true
shadow_blur = 1.2
directional_shadow_max_distance = 100.0

[node name="Park" parent="." instance=ExtResource("park")]"""
    OUT.write_text("\n\n".join(["[gd_scene format=3]", "\n".join(ext), "\n\n".join(subs), env, root, *nodes]) + "\n")
