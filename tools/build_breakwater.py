#!/usr/bin/env python3
"""Generate godot/scenes/breakwater.tscn from tools/breakwater_layout.py.

The layout describes the map once (see its docstring for the lanes); this
writes the scene: collision boxes and hulls grouped by surface, occluders, the mesh that
tools/build_breakwater_city.py builds in Blender, props, decals, baked-only
lights, spawns, flags, bot lanes, objectives for every mode, practice
targets, reverb zones, and the rainy late-morning sky. It refuses a layout that
fails the checks in tools/breakwater_checks.py (which CI also runs), and
stamps the layout's hash into the scene so CI can tell a stale scene.

Edit the layout, not the scene, then rebuild everything and bake (the bake
needs a GPU, or Xvfb on a machine with one):

    blender -b --python tools/build_breakwater_city.py
    python3 tools/build_breakwater.py
    tools/bake_lightmaps.sh res://scenes/breakwater.tscn

A change that moves only markers (spawns, objectives, bot lanes) or collision
leaves the light as it was: `python3 tools/build_breakwater.py --keep-bake`
keeps the lightmap, and refuses if the mesh or a baked light has changed.
"""

from __future__ import annotations

import math
import re
import sys
from pathlib import Path

repo = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(repo / "tools"))

import breakwater_checks as checks  # noqa: E402
import breakwater_layout as L  # noqa: E402
import prop_library  # noqa: E402
import world_detail  # noqa: E402
from harbour import sound  # noqa: E402

L.build()

out = repo / "godot/scenes/breakwater.tscn"
PI = math.pi
# An overcast sky: it turns so the brightest cloud (35 degrees up, 12 degrees
# round from the image's centre) sits due south, behind the Sun node.
SKY_YAW = -0.21
SUN_PITCH = -0.72


def f(v: float) -> str:
    v = round(v, 4)
    if v == int(v):
        return str(int(v))
    return repr(v)


def vec(x, y, z) -> str:
    return f"Vector3({f(x)}, {f(y)}, {f(z)})"


nodes: list[str] = []
subs: list[str] = []


def node(name, type_, parent, props=None, instance=None):
    head = f'[node name="{name}"'
    if type_:
        head += f' type="{type_}"'
    head += f' parent="{parent}"'
    if instance:
        head += f' instance=ExtResource("{instance}")'
    head += "]"
    lines = [head] + [f"{k} = {v}" for k, v in (props or {}).items()]
    nodes.append("\n".join(lines))


# --- Collision ---------------------------------------------------------------------
box_shapes: dict[tuple, str] = {}


def box_shape(size) -> str:
    key = tuple(round(s, 4) for s in size)
    if key not in box_shapes:
        sid = f"Box{len(box_shapes)}"
        box_shapes[key] = sid
        subs.append(f'[sub_resource type="BoxShape3D" id="{sid}"]\nsize = {vec(*key)}')
    return box_shapes[key]


node("Collision", "Node3D", ".")
by_surface: dict[str, list] = {}
for kind, surface, geo in L.COLLIDERS:
    by_surface.setdefault(surface, []).append((kind, geo))
hull_count = 0
for surface, items in sorted(by_surface.items()):
    body = surface.capitalize()
    props = {"metadata/surface": f'"{surface}"'}
    if surface == "body":  # stops players, not bullets (target.rs, BODY_LAYER)
        props["collision_layer"] = 16
    node(body, "StaticBody3D", "Collision", props)
    for i, (kind, geo) in enumerate(items):
        if kind == "box":
            x0, x1, y0, y1, z0, z1 = geo
            sid = box_shape((x1 - x0, y1 - y0, z1 - z0))
            node(f"S{i}", "CollisionShape3D", f"Collision/{body}", {
                "position": vec((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), "shape": f'SubResource("{sid}")'})
        else:
            sid = f"Hull{hull_count}"
            hull_count += 1
            pts = ", ".join(f"{f(x)}, {f(y)}, {f(z)}" for x, y, z in geo)
            subs.append(f'[sub_resource type="ConvexPolygonShape3D" id="{sid}"]\npoints = PackedVector3Array({pts})')
            node(f"S{i}", "CollisionShape3D", f"Collision/{body}", {"shape": f'SubResource("{sid}")'})


# --- Occluders --------------------------------------------------------------------
# The big solid walls, as one occluder mesh: a quad down the middle of each.
def occluder_quads():
    quads = []
    for kind, surface, geo in L.COLLIDERS:
        if kind != "box" or surface != "concrete":
            continue
        x0, x1, y0, y1, z0, z1 = geo
        dx, dz, h = x1 - x0, z1 - z0, y1 - y0
        if h < 2.8 or min(dx, dz) > 0.5 or max(dx, dz) * h < 8.0:
            continue
        y0, y1 = y0 + 0.05, y1 - 0.05
        if dx >= dz:
            zc = (z0 + z1) / 2
            quads.append([(x0 + 0.05, y0, zc), (x1 - 0.05, y0, zc), (x1 - 0.05, y1, zc), (x0 + 0.05, y1, zc)])
        else:
            xc = (x0 + x1) / 2
            quads.append([(xc, y0, z0 + 0.05), (xc, y0, z1 - 0.05), (xc, y1, z1 - 0.05), (xc, y1, z0 + 0.05)])
    return quads


quads = occluder_quads()
verts = [v for q in quads for v in q]
indices = [i for k in range(len(quads)) for i in (4 * k, 4 * k + 1, 4 * k + 2, 4 * k, 4 * k + 2, 4 * k + 3)]
subs.append('[sub_resource type="ArrayOccluder3D" id="Occluders"]\n'
            f'vertices = PackedVector3Array({", ".join(f"{f(x)}, {f(y)}, {f(z)}" for x, y, z in verts)})\n'
            f'indices = PackedInt32Array({", ".join(str(i) for i in indices)})')
node("Occluders", "OccluderInstance3D", ".", {"occluder": 'SubResource("Occluders")'})

# --- The map mesh, props, decals ---------------------------------------------------------
node("City", None, ".", instance="2_city")
node("Props", "Node3D", ".")
props_used = set()
for i, (model, (x, y, z), yaw, scale) in enumerate(L.PROPS):
    props_used.add(model)
    p = {"position": vec(x, y, z)}
    if yaw:
        p["rotation"] = vec(0, yaw, 0)
    if scale != 1.0:
        p["scale"] = vec(scale, scale, scale)
    node(f"{model}{i}", None, "Props", p, instance=f"p_{model}")

node("Decals", "Node3D", ".")
decals_used = set()
for i, d in enumerate(L.DECALS):
    decals_used.add(d["texture"])
    p = {"position": vec(*d["pos"])}
    if d["yaw"] or d["pitch"]:
        p["rotation"] = vec(d["pitch"], d["yaw"], 0)
    p["size"] = vec(*d["size"])
    p["texture_albedo"] = f'ExtResource("d_{d["texture"]}_albedo")'
    p["texture_normal"] = f'ExtResource("d_{d["texture"]}_normal")'
    if (repo / f"godot/assets/textures/decals/{d['texture']}_orm.png").exists():
        p["texture_orm"] = f'ExtResource("d_{d["texture"]}_orm")'
    p["modulate"] = "Color(%s)" % ", ".join(f(c) for c in d["modulate"])
    p["normal_fade"] = "0.3"
    p["cull_mask"] = "1"
    node(f"{d['texture']}{i}", "Decal", "Decals", p)

# What is placed by eye in the editor (godot/tools/dress.gd): a scene per area.
node("Dressing", "Node3D", ".")
dressing = sorted(repo.glob("godot/scenes/breakwater/dressing_*.tscn"))
for path in dressing:
    node(path.stem.removeprefix("dressing_").title().replace("_", ""), None, "Dressing", instance=path.stem)

node("Effects", "Node3D", ".")
effects_used = set()
for i, (scene, pos) in enumerate(L.EFFECTS):
    effects_used.add(scene)
    node(f"{scene}{i}", None, "Effects", {"position": vec(*pos)}, instance=f"fx_{scene}")

# --- Lights ---------------------------------------------------------------------
# Static and baked only: the node's script removes them in the game.
# Rooms must be bright enough to pick a man out of the shade: the harbour's
# timber, brick, and soot give back little light, so a lamp's downward cone alone
# left the walls black. Each lamp's weak omni fill is lifted, reaches the walls,
# hangs clear of its shade, and is stopped by floors and walls.
CONE = 1.5  # times a lamp's energy
FILL, FILL_REACH, FILL_DROP = 2.7, 2.4, 0.5
node("BakedLights", "Node3D", ".", {"script": 'ExtResource("22_baked")'})
for i, light in enumerate(L.LIGHTS):
    if light["kind"] == "spot":
        light = {**light, "energy": light["energy"] * CONE}
    elif not light["shadow"] and light["range"] > 3.0:
        x, y, z = light["pos"]
        light = {**light, "pos": (x, y - FILL_DROP, z), "energy": light["energy"] * FILL,
                 "range": min(light["range"] * FILL_REACH, 14.0), "shadow": True}
    color = "Color(%s, 1)" % ", ".join(f(c) for c in light["color"])
    p = {"position": vec(*light["pos"])}
    if light["kind"] == "spot":
        p["rotation"] = vec(light["pitch"], light["yaw"], 0)
        p.update({"light_color": color, "light_energy": f(light["energy"]), "light_bake_mode": "1",
                  "shadow_enabled": "true" if light["shadow"] else "false", "spot_range": f(light["range"]),
                  "spot_angle": f(light["angle"]), "light_size": f(light["size"])})
        node(f"Spot{i}", "SpotLight3D", "BakedLights", p)
    else:
        p.update({"light_color": color, "light_energy": f(light["energy"]), "light_bake_mode": "1",
                  "shadow_enabled": "true" if light["shadow"] else "false", "omni_range": f(light["range"]),
                  "light_size": f(light["size"])})
        node(f"Omni{i}", "OmniLight3D", "BakedLights", p)

# --- Markers -------------------------------------------------------------------
# Spawns: team 0 (Blue) on the west side, team 1 (Red) on the east. The area
# names tie each side's points into groups (server: map_spawns,
# spawn_area::Director).
node("SpawnPoints", "Node3D", ".")
for team, side in enumerate(L.SIDES):
    for i, (area, x, z, yaw) in enumerate(L.spawn_marks(team)):
        node(f"Team{team}_{i:02d}", "Marker3D", "SpawnPoints", {
            "position": vec(x, L.STREET + 0.05, z), "rotation": vec(0, yaw, 0),
            "metadata/team": str(team), "metadata/area": f'"{side} {area}"'})

# Capture the Flag: each team's flag stands in its own yard.
node("Flags", "Node3D", ".")
for team, (fx, fz) in enumerate(L.FLAGS):
    node(f"Team{team}", "Marker3D", "Flags", {"position": vec(fx, 0, fz), "metadata/team": str(team)})

# Hardpoint rotates through these zones (server: map_zones).
node("Hardpoints", "Node3D", ".")
for name, label, (x, y, z), size in L.HARDPOINTS:
    node(name, "Marker3D", "Hardpoints", {
        "position": vec(x, y, z), "metadata/size": vec(*size), "metadata/label": f'"{label}"'})

# Search and Destroy's charge sites (server: map_charge_sites), with their
# marker crates (set dressing in every other mode).
node("ChargeSites", "Node3D", ".")
for name, label, (x, y, z), size, _crate, _yaw in L.CHARGE_SITES:
    node(name, "Marker3D", "ChargeSites", {
        "position": vec(x, y, z), "metadata/size": vec(*size), "metadata/label": f'"{label}"'})
node("DominationFlags", "Node3D", ".")
for name, label, (x, y, z), radius in L.DOM_FLAGS:
    node(name, "Marker3D", "DominationFlags", {
        "position": vec(x, y, z), "metadata/radius": f"{radius:.2f}", "metadata/label": f'"{label}"'})
node("SiteCrates", "Node3D", ".")
crate_size, crate_mid = L.CHARGE_CRATE
subs.append(f'[sub_resource type="BoxShape3D" id="SiteCrate"]\nsize = {vec(*crate_size)}')
for name, label, _zone, _size, (x, y, z), yaw in L.CHARGE_SITES:
    p = {"position": vec(x, y, z)}
    if yaw:
        p["rotation"] = vec(0, yaw, 0)
    node(name, "StaticBody3D", "SiteCrates", {**p, "metadata/surface": '"metal"'})
    node("Crate", None, f"SiteCrates/{name}", {}, instance=f"site_{label.lower()}")
    node("Shape", "CollisionShape3D", f"SiteCrates/{name}", {
        "position": vec(0, crate_mid, 0), "shape": 'SubResource("SiteCrate")'})

node("Spawns", "Node3D", ".")
x0, _, z0 = L.spawn_points(0)[0]
for team, name in enumerate(("West", "East")):
    x, _, z = L.spawn_points(team)[0]
    node(name, "Marker3D", "Spawns", {"position": vec(x, 0.05, z), "rotation": vec(0, L.spawn_marks(team)[0][3], 0)})

# Lanes for bots to follow (rust/game/src/net/bots.rs), each from west to east.
node("BotLanes", "Node3D", ".")
for lane, points in L.BOT_LANES:
    node(lane, "Node3D", "BotLanes")
    for i, (x, z) in enumerate(points):
        node(f"P{i}", "Marker3D", f"BotLanes/{lane}", {"position": vec(x, 0.05, z)})

# Practice targets for offline play, on Red's half (the server removes them).
node("Targets", "Node3D", ".")
for name, pos, ry, weapon, extra in L.TARGETS:
    p = {"position": vec(*pos)}
    if ry:
        p["rotation"] = vec(0, ry, 0)
    p["weapon"] = f'"{weapon}"'
    p.update(extra)
    node(name, None, "Targets", p, instance="4_dummy")

# Reverb zones: the rooms' acoustics (rust/game/src/acoustics.rs).
node("ReverbZones", "Node3D", ".")


def reverb_zone(name, pos, size, room, damping, wet, predelay):
    node(name, "ReverbZone", "ReverbZones", {
        "position": vec(*pos), "size": vec(*size), "room_size": f(room),
        "damping": f(damping), "wet": f(wet), "predelay_ms": f(predelay)})


for name, pos, size, *settings in L.REVERB_ROOMS:
    reverb_zone(name, pos, size, *settings)

# Ambience (rust/game/src/ambience.rs): the harbour's bed and the rain outside,
# room tone in the reverb zones, and the docks' own sounds from where tools/harbour/sound.py
# puts them.
sound.check()
node("Soundscape", "Soundscape", ".", {
    "outdoor": f'"{sound.BED}"', "outdoor_db": f(sound.BED_DB), "indoor_db": f(sound.INDOOR_DB),
    "rain": f'"{sound.RAIN}"', "rain_db": f(sound.RAIN_DB), "rain_metal_db": f(sound.RAIN_METAL_DB),
    "rain_roof_db": f(sound.RAIN_ROOF_DB), "metal_roofs": "Array[AABB]([%s])" % ", ".join(
        "AABB(%s)" % ", ".join(f(v) for v in room) for room in sound.METAL_ROOFS)})
node("AmbientSounds", "Node3D", ".")
for s in sound.AMBIENT:
    p = {"position": vec(*s["at"]), "sound": f'"{s["sound"]}"', "level_db": f(s["level_db"]), "reach": f(s["reach"])}
    if s["every"]:
        p["every"] = f"Vector2({f(s['every'][0])}, {f(s['every'][1])})"
    if s["scatter"]:
        p["scatter"] = f(s["scatter"])
    node(s["name"], "AmbientSound", "AmbientSounds", p)

# The rain, over what tools/bake_rain_cover.py saw of the map from above.
node("Rain", "Node3D", ".", {"script": 'ExtResource("rain")', "map": 'ExtResource("rain_map")'})

# The player, HUD, and pause menu.
node("Player", None, ".", {"position": vec(x0, 0.05, z0), "rotation": vec(0, -PI / 2, 0)}, instance="1_player")
node("HUD", None, ".", instance="19_hud")
node("PauseMenu", None, ".", {"player_path": 'NodePath("../Player")'}, instance="5_pause")

# The mesh build wrote the map's materials: give them their sets' parameters.
world_detail.apply_folder(repo / "godot/materials/breakwater")

# --- Checks ----------------------------------------------------------------------
# --draft writes the scene without the checks, to look at work in progress.
HIDDEN = (0, 0) if "--draft" in sys.argv else checks.run_all()
if "--draft" not in sys.argv:
    # The bake needs the mesh unwrapped; tools/map_edit.py turns that off for drafts.
    settings = repo / "godot/assets/maps/breakwater/city.gltf.import"
    settings.write_text(settings.read_text().replace("meshes/light_baking=1", "meshes/light_baking=2"))

# --- Resources ----------------------------------------------------------------------
ext = [
    '[ext_resource type="PackedScene" path="res://scenes/player.tscn" id="1_player"]',
    '[ext_resource type="PackedScene" path="res://assets/maps/breakwater/city.gltf" id="2_city"]',
    '[ext_resource type="PackedScene" path="res://scenes/props/target_dummy.tscn" id="4_dummy"]',
    '[ext_resource type="PackedScene" path="res://scenes/ui/pause_menu.tscn" id="5_pause"]',
    '[ext_resource type="PackedScene" path="res://scenes/ui/hud.tscn" id="19_hud"]',
    '[ext_resource type="Script" path="res://scripts/breakwater.gd" id="20_level"]',
    '[ext_resource type="Texture2D" path="res://assets/skies/breakwater_rain.hdr" id="21_sky"]',
    '[ext_resource type="Script" path="res://scripts/baked_lights.gd" id="22_baked"]',
    '[ext_resource type="Script" path="res://scripts/rain.gd" id="rain"]',
    '[ext_resource type="Resource" path="res://assets/maps/breakwater/rain_map.tres" id="rain_map"]',
]
ext += [f'[ext_resource type="PackedScene" path="res://assets/models/charge_site_{k}/charge_site_{k}.gltf" '
        f'id="site_{k}"]' for k in ("a", "b")]
# A kit's pieces (gutters, fences) share their kit's folder.
ext += [f'[ext_resource type="PackedScene" path="{prop_library.res_path(n)}" id="p_{n}"]'
        for n in sorted(props_used)]
ext += [f'[ext_resource type="PackedScene" path="res://scenes/breakwater/{p.name}" id="{p.stem}"]' for p in dressing]
ext += [f'[ext_resource type="PackedScene" path="res://scenes/effects/{n}.tscn" id="fx_{n}"]'
        for n in sorted(effects_used)]
ext += [f'[ext_resource type="Texture2D" path="res://assets/textures/decals/{n}_{k}.png" id="d_{n}_{k}"]'
        for n in sorted(decals_used) for k in ("albedo", "normal", "orm")
        if (repo / f"godot/assets/textures/decals/{n}_{k}.png").exists()]

# A wet late morning: low, broken cloud, the light nearly all the sky's, and rain
# haze over the far quay. scripts/looks.gd grades
# it in the game; these values are for the editor, which has no look-up table.
env = f"""[sub_resource type="PanoramaSkyMaterial" id="SkyMat"]
panorama = ExtResource("21_sky")
energy_multiplier = 1.0

[sub_resource type="Sky" id="Sky"]
sky_material = SubResource("SkyMat")
radiance_size = 2

[sub_resource type="Environment" id="Env"]
background_mode = 2
sky = SubResource("Sky")
sky_rotation = Vector3(0, {f(SKY_YAW)}, 0)
ambient_light_source = 3
ambient_light_sky_contribution = 1.0
ambient_light_energy = 0.9
reflected_light_source = 2
tonemap_mode = 3
tonemap_white = 6.0
tonemap_exposure = 0.56
ssao_enabled = true
ssao_radius = 1.4
ssao_intensity = 1.7
glow_enabled = true
glow_intensity = 0.45
glow_bloom = 0.03
glow_hdr_threshold = 1.25
glow_blend_mode = 1
fog_enabled = true
fog_mode = 1
fog_light_color = Color(0.52, 0.66, 0.82, 1)
fog_light_energy = 0.42
fog_sun_scatter = 0.0
fog_density = 0.8
fog_depth_begin = 28.0
fog_depth_end = 170.0
fog_depth_curve = 0.85
fog_aerial_perspective = 0.0
fog_sky_affect = 0.0
adjustment_enabled = true
adjustment_contrast = 1.1
adjustment_saturation = 1.12"""

root = f"""[node name="Breakwater" type="Node3D"]
script = ExtResource("20_level")
metadata/layout_hash = "{checks.layout_hash()}"

[node name="WorldEnvironment" type="WorldEnvironment" parent="."]
environment = SubResource("Env")

[node name="LightmapGI" type="LightmapGI" parent="."]
quality = 2
bounces = 4
bounce_indirect_energy = 1.7
texel_scale = 1.3
environment_mode = 1
max_texture_size = 4096

[node name="Sun" type="DirectionalLight3D" parent="."]
rotation = Vector3({f(SUN_PITCH)}, 0, 0)
light_color = Color(1, 0.87, 0.68, 1)
light_energy = 1.15
light_indirect_energy = 1.5
shadow_enabled = true
shadow_blur = 2.5
directional_shadow_mode = 1
directional_shadow_max_distance = 60.0"""

if "--keep-bake" in sys.argv:
    # The lights as the baked scene has them, against the ones about to be written.
    def lights(scene: str) -> list[str]:
        return sorted(re.findall(r'\[node name="((?:Spot|Omni)\d+)"', scene))

    old = out.read_text()
    same = checks.MESH_HASH.read_text() == checks.BAKE_HASH.read_text() == checks.mesh_hash() + "\n"
    if not same or lights(old) != lights("\n".join(nodes)) or "light_data" not in old:
        raise SystemExit("--keep-bake: the mesh or the lights changed since the last bake; bake again")
    ext.insert(0, '[ext_resource type="LightmapGIData" path="res://scenes/breakwater.lmbake" id="0_bake"]')
    root = root.replace("max_texture_size = 4096", 'max_texture_size = 4096\nlight_data = ExtResource("0_bake")')

text = "\n\n".join(["[gd_scene format=3]", "\n".join(ext), "\n\n".join(subs), env, root, *nodes]) + "\n"
out.write_text(text)
print(f"wrote {out} ({len(nodes)} nodes, {len(L.COLLIDERS)} collision shapes, {len(L.PROPS)} props; "
      f"of {len(L.spawn_points())} spawns a side, {HIDDEN[0]} hide from our own high ground and {HIDDEN[1]} from an "
      f"enemy inside our half)")
