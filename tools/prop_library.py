"""The prop library: every Poly Haven model the maps can place, and how each
one is cut from its source. Plain Python, so Blender (tools/build_props.py)
and the catalog writer (tools/prop_catalog.py) both import it.

A prop is a `Prop`:

- `asset`: the Poly Haven model's id (https://polyhaven.com/a/<asset>).
- `keep`: the source objects to keep, joined into one mesh. Entries are
  exact object names or shell patterns (`flood_lights_wall_*`); empty keeps
  everything. `blender -b --python tools/build_props.py -- --inspect <asset>`
  lists an asset's objects with their triangles and sizes.
- `tris`: the triangle budget; a collapse decimate cuts anything above it
  (the textures carry the fine detail). Props are 0.2k to 6k, and the
  largest structural pieces (a crane's girder, a rock shelf) up to 8k.
- `tags`: what it is and where it fits, for searching the catalog.
- `kit`: the folder it is written to. A prop on its own has its own folder
  (`props/<name>/<name>.gltf`); the pieces of a modular kit (gutters, ducts,
  fences) share their kit's folder and its one texture set
  (`props/<kit>/<name>.gltf`).
- `height`: the real height in metres, for the few sources authored at the
  wrong scale (the prop is scaled evenly to it); 0 keeps the source's size.
- `origin`: where the origin goes. Empty is the bottom centre, for props that
  stand on a floor. Kit pieces that must line up use `"pivot"` (the source
  object's own pivot, which its author put at the joint) or a point in the
  source scene (Blender axes, metres).
- `joins`: how a kit piece meets its neighbours, in Godot axes (x right, y up,
  z towards the viewer) from its origin. It is copied into the catalog.
- `flat`: merge faces in one plane before decimating, for walls whose tiling
  brick must stay straight.
- `poses`: lay the parts out as a group instead of where the source has them:
  (part, (x, y, z), (rx, ry, rz) in degrees, scale) each, Blender axes, z from
  the part's own base. A part can come twice.
- `colour`, `chroma`: rebalance the colour map to this mean linear albedo and
  keep this share of its own hues, so scans of brown rock match the harbour's
  grey (the `rock` set in tools/harbour_looks.py).
- `contrast`: exponent on that map's brightness about its mean.
- `grain`: how much of the `rock` set's fine colour and relief to lay over the
  source's maps, for sets whose shared map is soft from a step away.
- `maps`: the source's texture resolution, "1k" or "2k" (for big pieces and
  sets that share one map).
- `generator`: the tool in tools/ that makes the prop, for those that are not
  a Poly Haven model cut by tools/build_props.py. Its `asset` is then the
  ambientCG or Poly Haven scan it shows most (`bladder_wrack` is drawn by
  tools/plant_atlas.py itself).

See-through parts (wire mesh, crate holes, grilles) become alpha cut-outs with
the source's separate alpha map packed in; glass stays blended.

Every prop is CC0. tools/prop_catalog.py writes godot/assets/props/catalog.json
(path, size, triangles, tags, source, and authors of each) and checks the
library against this table; credit new sources in godot/assets/CREDITS.md.
"""

from __future__ import annotations

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Prop:
    asset: str
    keep: tuple[str, ...] = ()
    tris: int = 3000
    tags: tuple[str, ...] = ()
    kit: str = ""
    height: float = 0.0
    origin: str | tuple[float, float, float] = ""
    joins: str = ""
    flat: bool = False
    generator: str = ""
    poses: tuple[tuple, ...] = ()
    colour: tuple[float, float, float] | None = None
    chroma: float = 1.0
    contrast: float = 1.0
    grain: float = 0.0
    maps: str = "1k"


def _p(asset, keep=(), tris=3000, tags=(), kit="", height=0.0, origin="", joins="", flat=False, generator="", **more):
    return Prop(asset, tuple(keep), tris, tuple(tags), kit, height, origin, joins, flat, generator, **more)


PROPS: dict[str, Prop] = {
    # The first set (November 2026), placed in Slamcity, Breakwater, and the
    # Testing Area.
    "barrier": _p("concrete_road_barrier_02", tris=2500, tags=("street", "cover", "concrete")),
    "barrel_red": _p("Barrel_01", tris=2700, tags=("industrial", "barrel")),
    "barrel_blue": _p("Barrel_02", tris=2700, tags=("industrial", "barrel")),
    "barrel_steel": _p("barrel_03", tris=1500, tags=("industrial", "barrel")),
    "crate": _p("wooden_crate_02", tris=900, tags=("storage", "crate", "wood")),
    "military_crate": _p("wooden_military_crate", tris=3000, tags=("military", "crate", "wood")),
    "cardboard_box": _p("cardboard_box_01", tris=1500, tags=("storage", "box")),
    "tyre": _p("old_tyre", tris=2900, tags=("street", "junk")),
    "trash_can": _p(
        "metal_trash_can",
        ["metal_trash_can", "metal_trash_can_handle_left", "metal_trash_can_handle_right"],
        1500,
        ("street", "bin"),
    ),
    "aircon": _p("exterior_aircon_unit", ["exterior_aircon_unit"], 2000, ("wall", "roof", "building")),
    "hydrant": _p(
        "fire_hydrant",
        ["fire_hydrant", "fire_hydrant_cap_01", "fire_hydrant_cap_02", "fire_hydrant_cap_03"],
        3000,
        ("street",),
    ),
    "shutter_door": _p("rollershutter_door", ["rollershutter_door"], 1200, ("wall", "building", "door")),
    "street_lamp": _p("street_lamp_01", tris=2500, tags=("street", "light")),
    "utility_box": _p("utility_box_01", tris=4500, tags=("street", "electrical")),
    "covered_car": _p("covered_car", tris=6000, tags=("street", "vehicle", "cover")),
    "security_light": _p("security_light", tris=2500, tags=("wall", "light")),
    # Batch 1 (November 2026): street clutter.
    "fire_barrel": _p("barrel_stove", tris=2500, tags=("street", "alley", "barrel", "junk")),
    "trash_bag": _p("trashbag", tris=1500, tags=("street", "alley", "junk")),
    "milk_crate": _p("plastic_crate_01", tris=3000, tags=("street", "storage", "crate", "plastic")),
    "produce_crate": _p("plastic_crate_02", tris=2500, tags=("market", "storage", "crate", "plastic")),
    "plastic_crate": _p("plastic_crate_03", tris=3000, tags=("market", "storage", "crate", "plastic")),
    "storage_tote": _p("industrial_pastic_container", tris=2500, tags=("storage", "plastic", "industrial")),
    "cement_bag": _p("cement_bag", tris=900, tags=("construction", "storage")),
    "wheel_rim": _p("rusted_wheel_rim_01", tris=2000, tags=("street", "junk", "garage")),
    "wheel_rim_b": _p("rusted_wheel_rim_02", tris=2000, tags=("street", "junk", "garage")),
    "utility_cabinet": _p("utility_box_02", tris=3000, tags=("street", "electrical")),
    "barrier_b": _p("concrete_road_barrier", tris=3000, tags=("street", "cover", "concrete")),
    "bench_seat": _p("painted_wooden_bench", tris=700, tags=("interior", "seating", "wood")),
    "picnic_table": _p("wooden_picnic_table", tris=2500, tags=("street", "seating", "table", "wood")),
    "cafe_set": _p("outdoor_table_chair_set_01", tris=3500, tags=("street", "seating", "table")),
    "plastic_chair": _p("plastic_monobloc_chair_01", tris=1500, tags=("street", "interior", "seating")),
    "wet_floor_sign": _p("WetFloorSign_01", tris=300, tags=("interior", "sign")),
    "security_camera": _p("security_camera_01", tris=2500, tags=("wall", "electrical")),
    "wall_lamp": _p("industrial_wall_lamp", tris=1500, tags=("wall", "light", "industrial")),
    "caged_light": _p("caged_hanging_light", tris=3000, tags=("ceiling", "light", "industrial")),
    "fluorescent_light": _p(
        "mounted_fluorescent_lights", ["mounted_fluorescent_lights_a"], 1500, ("ceiling", "light", "interior")
    ),
    "power_box": _p("power_box_01", tris=3000, tags=("wall", "electrical", "industrial")),
    # Batch 1: industrial, workshop, and construction.
    "generator": _p("portable_generator", tris=4000, tags=("construction", "industrial", "machine")),
    "compressor": _p("old_military_compressor", tris=5000, tags=("industrial", "workshop", "machine")),
    "welding_cart": _p("portable_welding_cart", tris=4000, tags=("workshop", "industrial")),
    "propane_tank": _p("propane_tank", tris=2500, tags=("industrial", "gas")),
    "gas_bottle": _p("small_lpg_tank", tris=2500, tags=("industrial", "gas", "interior")),
    "jerrycan": _p("metal_jerrycan_green", tris=2000, tags=("military", "fuel", "garage")),
    "fuel_can": _p("plastic_jerrycan", tris=2000, tags=("garage", "fuel")),
    "hand_truck": _p("hand_truck", tris=2500, tags=("industrial", "storage", "warehouse")),
    "ladder": _p("ladder_sectioned_01", tris=3000, tags=("construction", "industrial")),
    "tool_cart": _p("tool_cart", tris=4000, tags=("workshop", "industrial", "garage")),
    "storage_cart": _p("industrial_storage_cart", tris=3000, tags=("workshop", "industrial")),
    "tool_chest": _p("metal_tool_chest", tris=3000, tags=("workshop", "garage")),
    "toolbox": _p("metal_toolbox", tris=2500, tags=("workshop", "garage")),
    # The source is authored about 12 times too large; real units are 1.8 m.
    "steel_shelves": _p(
        "steel_frame_shelves_01", tris=2000, tags=("interior", "storage", "shelves"), height=1.8
    ),
    "metal_rack": _p("worn_metal_rack", tris=2500, tags=("interior", "storage", "shelves", "industrial")),
    "fire_extinguisher": _p("korean_fire_extinguisher_01", tris=2500, tags=("interior", "wall", "industrial")),
    # Batch 1: interiors and military.
    "office_desk": _p("metal_office_desk", tris=3000, tags=("interior", "office", "table")),
    "bar_stool": _p("metal_stool_01", tris=2000, tags=("interior", "seating", "diner")),
    "cash_register": _p("CashRegister_01", tris=3000, tags=("interior", "shop", "counter")),
    "tv": _p("Television_01", tris=2000, tags=("interior", "electrical")),
    "microwave": _p("vintage_microwave", tris=2500, tags=("interior", "kitchen", "electrical")),
    "boombox": _p("boombox", tris=2500, tags=("interior", "street", "electrical")),
    "ammo_box": _p("ammo_box", tris=2000, tags=("military", "storage")),
    "field_crate": _p(
        "old_military_crate", ["old_military_crate_*_a"], 4000, ("military", "crate", "storage")
    ),
    # Batch 1: modular kits, one texture set per kit.
    "shutter_window": _p(
        "rollershutter_window_01", ["rollershutter_window_01"], 600, ("wall", "building", "window"), "shutter_window"
    ),
    "shutter_window_graffiti": _p(
        "rollershutter_window_01",
        ["rollershutter_window_01_graffiti"],
        600,
        ("wall", "building", "window"),
        "shutter_window",
    ),
    "work_light_tripod": _p(
        "flood_lights", ["flood_lights_standing_double_a_*"], 5000, ("construction", "light"), "work_lights"
    ),
    "work_light_single": _p(
        "flood_lights", ["flood_lights_standing_single_*"], 4000, ("construction", "light"), "work_lights"
    ),
    "work_light_floor": _p(
        "flood_lights", ["flood_lights_floor_double_a_*"], 4000, ("construction", "light"), "work_lights"
    ),
    "work_light_wall": _p("flood_lights", ["flood_lights_wall_*"], 2000, ("wall", "light"), "work_lights"),
    "street_bench": _p(
        "modular_street_seating",
        [
            "arm_rest_01",
            "arm_rest_02",
            "back_support_l",
            "back_support_r",
            "seat",
            "seat_back",
            "crossbar",
            "suspended_support_01",
            "legs_single",
            "legs_double",
        ],
        4000,
        ("street", "seating"),
        "street_bench",
    ),
    "fence_panel": _p(
        "modular_chainlink_fence", ["modular_chainlink_fence"], 3100, ("fence", "street", "kit"), "chainlink_fence"
    ),
    "fence_panel_double": _p(
        "modular_chainlink_fence",
        ["modular_chainlink_fence_double"],
        3100,
        ("fence", "street", "kit"),
        "chainlink_fence",
    ),
    "fence_post": _p(
        "modular_chainlink_fence", ["modular_chainlink_fence_post"], 1200, ("fence", "street", "kit"), "chainlink_fence"
    ),
    "fence_end_post": _p(
        "modular_chainlink_fence", ["modular_chainlink_fence_end_01"], 2000, ("fence", "street", "kit"), "chainlink_fence"
    ),
    "fence_corner_post": _p(
        "modular_chainlink_fence",
        ["modular_chainlink_fence_start_01_corner_01"],
        2000,
        ("fence", "street", "kit"),
        "chainlink_fence",
    ),
    "fence_gate": _p(
        "modular_chainlink_fence",
        [
            "modular_chainlink_fence_door_frame",
            "modular_chainlink_fence_door_gate",
            "modular_chainlink_fence_door_latch",
        ],
        5000,
        ("fence", "street", "door", "kit"),
        "chainlink_fence",
    ),
    "drainpipe": _p(
        "modular_metal_gutter", ["modular_metal_gutter_section"], 900, ("wall", "building", "kit"), "gutter"
    ),
    "drainpipe_bend": _p(
        "modular_metal_gutter", ["modular_metal_gutter_bend"], 1500, ("wall", "building", "kit"), "gutter"
    ),
    "drainpipe_shoe": _p(
        "modular_metal_gutter", ["modular_metal_gutter_outlet"], 1400, ("wall", "building", "kit"), "gutter"
    ),
    "drainpipe_funnel": _p(
        "modular_metal_gutter", ["modular_metal_gutter_funnel"], 1900, ("wall", "building", "kit"), "gutter"
    ),
    "drainpipe_bracket": _p(
        "modular_metal_gutter", ["modular_metal_gutter_bracing"], 1500, ("wall", "building", "kit"), "gutter"
    ),
    "roof_gutter": _p("modular_metal_gutter", ["modular_metal_gutter"], 800, ("roof", "building", "kit"), "gutter"),
    "roof_gutter_corner": _p(
        "modular_metal_gutter", ["modular_metal_gutter_corner"], 900, ("roof", "building", "kit"), "gutter"
    ),
    "duct_long": _p(
        "modular_airduct_circular_01",
        ["modular_airduct_circular_triple"],
        600,
        ("wall", "ceiling", "industrial", "kit"),
        "air_duct",
    ),
    "duct_short": _p(
        "modular_airduct_circular_01",
        ["modular_airduct_circular_single"],
        600,
        ("wall", "ceiling", "industrial", "kit"),
        "air_duct",
    ),
    "duct_bend": _p(
        "modular_airduct_circular_01",
        ["modular_airduct_circular_bend_half"],
        600,
        ("wall", "ceiling", "industrial", "kit"),
        "air_duct",
    ),
    "duct_fan": _p(
        "modular_airduct_circular_01",
        ["modular_airduct_circular_fan"],
        2000,
        ("wall", "roof", "industrial", "kit"),
        "air_duct",
    ),
    "duct_bracket": _p(
        "modular_airduct_circular_01",
        ["modular_airduct_circular_brace", "modular_airduct_circular_brace_extention*"],
        900,
        ("wall", "ceiling", "industrial", "kit"),
        "air_duct",
    ),
    "duct_vent": _p(
        "modular_airduct_circular_01",
        ["modular_airduct_rectangular_vent_fan"],
        2000,
        ("wall", "roof", "industrial", "kit"),
        "air_duct",
    ),
}

# The industrial pipe kit's eight pieces (straights, elbows, and a valve).
for _i in range(1, 9):
    PROPS[f"pipe_{_i:02d}"] = _p(
        "modular_industrial_pipes_01",
        [f"modular_industrial_pipes_01_pipe{_i:02d}"],
        2000,
        ("wall", "industrial", "pipe", "kit"),
        "industrial_pipes",
    )

# The harbour set (December 2026), for the Breakwater rewrite. Every prop here
# is tagged "harbour".


def _harbour(asset, tris, *tags, keep=(), **more):
    return _p(asset, keep, tris, (*tags, "harbour"), **more)


# The harbour's bedrock: the mean of the `rock` and `rock_lichen` sets.
ROCK_GREY = (0.060, 0.066, 0.071)

PROPS |= {
    # The water and the quay.
    "lifebuoy": _harbour("lifebuoy", 1800, "wall", "quay", "marine"),
    "life_jacket": _harbour("life_jacket", 1500, "quay", "marine", "storage"),
    "sea_marker": _harbour("lateral_sea_marker", 4000, "water", "marine", "landmark"),
    "ocean_buoy": _harbour("ocean_buoy", 4000, "water", "quay", "marine", "landmark"),
    "shore_rocks": _harbour("coast_land_rocks_02", 8000, "shore", "rock", colour=ROCK_GREY, chroma=0.2),
    "rubber_boots": _harbour("rubber_boots", 1800, "interior", "marine", "market", keep=["rubber_boots_dirt*"]),
    "wooden_bucket": _harbour("wooden_bucket_01", 1200, "market", "storage", "wood"),
    "wooden_barrel": _harbour(
        "wooden_barrels_01", 3500, "storage", "barrel", "wood", keep=["wooden_barrels_01_barrel01"]
    ),
    "rope_chest": _harbour("wooden_crate_01", 1800, "storage", "crate", "wood"),
    "lidded_bin": _harbour("plastic_container", 1500, "storage", "plastic", "market"),
    "manhole_cover": _harbour("water_manhole_cover", 3500, "street", "ground"),
    # The boat shed and the workshops.
    "drill_press": _harbour("drill_press_01", 6000, "workshop", "machine"),
    # The importer adds a stray Icosphere (a bone's display shape); keep the vice.
    "bench_vice": _harbour("bench_vice_01", 1500, "workshop", keep=["bench_vice_*"]),
    "sledgehammer": _harbour("sledgehammer_01", 700, "workshop", "tool"),
    "pipe_wrench": _harbour("pipe_wrench", 900, "workshop", "tool"),
    "workshop_shelves": _harbour("steel_frame_shelves_03", 2500, "interior", "storage", "shelves", "office"),
    "wall_hose": _harbour("garden_hose_wall_mounted_01", 5000, "wall", "market", "quay"),
    "pendant_lamp": _harbour("hanging_industrial_lamp", 5000, "ceiling", "light", "industrial"),
    "caged_sconce": _harbour(
        "industrial_caged_sconce", 2000, "wall", "light", "industrial", keep=["industrial_caged_sconce_a"]
    ),
    # The harbour office.
    "wooden_table": _harbour("wooden_table_02", 200, "interior", "office", "table", "wood"),
    "desk_lamp": _harbour("desk_lamp_arm_01", 2500, "interior", "office", "light"),
    "radio_set": _harbour("vintage_radio_transceiver", 7000, "interior", "office", "electrical"),
    "clipboard": _harbour("clipboard", 800, "interior", "office"),
    "wall_clock": _harbour("wall_clock", 900, "interior", "wall", "office"),
    "fire_alarm": _harbour("fire_alarm", 2800, "interior", "wall"),
}

# Weeds and grass for cracks and verges, one texture set per plant. The grass
# keeps its source triangles: a collapse decimate eats whole blades.
for _name, _asset, _part, _tris in (
    ("weed_a", "weed_plant_02", "a", 900),
    ("weed_b", "weed_plant_02", "b", 700),
    ("weed_c", "weed_plant_02", "d", 600),
    ("grass_tuft_a", "grass_medium_01", "mid_c", 1500),
    ("grass_tuft_b", "grass_medium_01", "small_a", 850),
    ("grass_tuft_c", "grass_medium_01", "small_b", 700),
    ("grass_stalks", "grass_medium_01", "tall_a", 300),
):
    PROPS[_name] = _harbour(
        _asset, _tris, "ground", "plant", keep=[f"{_asset}_{_part}_LOD0"], kit="weeds" if "weed" in _name else "grass"
    )

# The overhead crane. All three pieces share one origin: midway between the
# runway rails, at mid height of the rail pair.
_CRANE = "Same origin for girder, winch, and rails. "
for _name, _part, _tris, _origin, _joins in (
    (
        "crane_girder",
        "overhead_crane",
        8000,
        (0, 0, -0.404),
        "Spans x between the two rails; slide it along z on the rails.",
    ),
    (
        "crane_winch",
        "overhead_crane_winch",
        8000,
        (0, 0, -0.404),
        "Hangs from the girder; slide it along x, up to 3.5 m each way. The hook hangs 3.5 m below the origin.",
    ),
    (
        "crane_rails",
        "overhead_crane_rails",
        100,
        (0, 0.955, -0.404),
        "Both runway rails, 12.5 m apart; repeats every 4 m along +z.",
    ),
):
    PROPS[_name] = _harbour(
        "overhead_crane", _tris, "industrial", "ceiling", "machine", "landmark", "kit",
        keep=[_part], kit="overhead_crane", origin=_origin, joins=_CRANE + _joins,
    )

# The brick factory front: 3 m bays of outer skin (single-sided faces, open at
# the back, so stand them against a wall or box).
_BAY = (
    "3 x 3 m bay: x -3 to 0, outer face at z 0, opening set back to -z; the origin is the bottom right corner "
    "seen from outside. Repeats every 3 m in x and y. "
)
_TRIM = "3 m run: x -3 to 0, back at z 0 on the wall face. "
_CORNER = "Stands on the outer corner at (-3, 0, 0), 3 m along x and 3 m back along -z. "
_INNER = "Fills an inner corner at (0, 0, -3), 3 m along x and 3 m along z. "
_PIER = "Centred on the joint between two bays, back at z 0. "
for _name, _parts, _tris, _joins in (
    ("brick_wall", ["wall_standard_standard_01"], 100, _BAY + "Plain."),
    ("brick_corner", ["wall_standard_corner_large_01"], 200, _CORNER + "3 m tall."),
    ("brick_corner_inner", ["wall_standard_corner_large_02"], 200, _INNER + "3 m tall."),
    ("brick_window_wide", ["wall_window_centered_large_01", "window_centered_large_01"], 1800, _BAY + "Square head."),
    ("brick_window_arched", ["wall_window_centered_large_02", "window_centered_large_02"], 1800, _BAY + "Arched head."),
    ("brick_window", ["wall_window_centered_medium_01", "window_centered_medium_01"], 1500, _BAY + "Square head."),
    ("brick_window_pair", ["wall_window_centered_double_01", "window_centered_double_01"], 1900, _BAY + "Two lights."),
    ("brick_window_high", ["wall_window_centered_large_03", "window_centered_large_03"], 1400, _BAY + "High strip."),
    ("brick_window_blind", ["wall_window_centered_large_05"], 1000, _BAY + "Arch bricked up."),
    (
        "brick_tall_window_sill",
        ["wall_window_tall_large_01", "window_tall_large_01"],
        1900,
        _BAY + "Bottom of a tall window: the glass runs out of the top into tall_window_mid or _arch.",
    ),
    (
        "brick_tall_window_mid",
        ["wall_window_tall_large_02", "window_tall_large_02"],
        2100,
        _BAY + "Middle of a tall window; stacks on _sill or itself.",
    ),
    (
        "brick_tall_window_arch",
        ["wall_window_tall_large_04", "window_tall_large_04"],
        2300,
        _BAY + "Arched top of a tall window; stacks on _sill or _mid.",
    ),
    ("brick_doorway", ["wall_door_centered_small_01"], 400, _BAY + "Open doorway for facade_door."),
    ("brick_doorway_wide", ["wall_door_centered_large_01"], 400, _BAY + "Open doorway for facade_door_wide."),
    (
        "brick_loading_bay",
        ["wall_door_garage_centered_01"],
        700,
        "Two bays wide: x -6 to 0, 3 m tall, outer face at z 0. Open; loading_shutter closes it.",
    ),
    ("facade_door", ["door_centered_small_01"], 700, "Same origin as brick_doorway."),
    ("facade_door_wide", ["door_centered_large_01"], 700, "Same origin as brick_doorway_wide."),
    ("loading_shutter", ["door_garage_centered_01"], 500, "Same origin as brick_loading_bay."),
    ("brick_pier", ["wall_pier_standard_01"], 200, _PIER + "3 m tall pilaster; stacks every 3 m."),
    ("brick_pier_foot", ["dado_pier_pedestal_01"], 150, _PIER + "Stands at the foot of brick_pier."),
    ("brick_pier_cap", ["crown_pier_pedestal_01"], 320, _PIER + "Sits on top of brick_pier, in line with stone_crown."),
    ("stone_plinth", ["base_standard_standard_01"], 100, _TRIM + "0.75 m course under the first bay."),
    ("stone_plinth_corner", ["base_standard_corner_large_01"], 100, _CORNER + "Goes under brick_corner."),
    ("stone_crown", ["crown_standard_standard_01"], 100, _TRIM + "Parapet course on top of the last bay."),
    ("stone_crown_corner", ["crown_standard_corner_large_01"], 200, _CORNER + "Goes on brick_corner."),
    ("stone_crown_corner_inner", ["crown_standard_corner_large_02"], 200, _INNER + "Goes on brick_corner_inner."),
    ("stone_cornice", ["cornice01_standard_standard_01"], 100, _TRIM + "String course between storeys."),
    ("stone_cornice_corner", ["cornice01_standard_corner_large_01"], 200, _CORNER + "String course."),
):
    PROPS[_name] = _harbour(
        "modular_factory_facade", _tris, "wall", "building", "kit",
        *(["window"] if "window" in _name else ["door"] if "door" in _name or "loading" in _name else []),
        keep=_parts, kit="brick_facade", origin="pivot", joins=_joins, flat=True,
    )

# Galvanised 10 cm pipes and 6 cm thin pipes: slimmer than the rusty 21 cm
# pieces of industrial_pipes, and made to measure.
_UP = "Runs up from the open end at the origin"
for _name, _part, _tris, _joins in (
    ("steel_pipe_200", "pipe_200cm", 300, _UP + " to y 2.0."),
    ("steel_pipe_100", "pipe_100cm", 150, _UP + " to y 1.0."),
    ("steel_pipe_40", "pipe_40cm", 100, _UP + " to y 0.4."),
    ("steel_pipe_bend", "pipe_turn_short", 600, _UP + ", turns to +x: ends at (0.10, 0.10, 0)."),
    ("steel_pipe_tee", "pipe_junction_t", 300, "Open ends at the origin (down) and (-0.10, 0.10, 0), (0.10, 0.10, 0)."),
    ("steel_pipe_offset", "pipe_s_curve_2", 800, _UP + ", steps aside: ends at (0.20, 0.30, 0)."),
    ("steel_pipe_clamp", "pipe_support", 280, "Wall at the origin; the pipe's axis is 0.10 m out along +z."),
    ("steel_pipe_valve", "pipe_valve_large", 3000, _UP + " to y 0.5; hand wheel towards +z."),
    ("steel_pipe_valve_blue", "pipe_valve_small_1", 1800, _UP + " to y 0.4; hand wheel towards +z."),
    ("steel_pipe_valve_red", "pipe_valve_small_2", 1800, _UP + " to y 0.4; hand wheel towards +z."),
    ("steel_pipe_reducer", "pipe_to_thin", 340, "10 cm end at the origin, 6 cm end at y 0.05."),
    ("thin_pipe_200", "pipe_thin_200cm", 300, "Runs along +x from the origin to x 2.0."),
    ("thin_pipe_100", "pipe_thin_100cm", 150, "Runs along +x from the origin to x 1.0."),
    ("thin_pipe_bend", "pipe_thin_turn_short", 500, _UP + ", turns to +x: ends at (0.10, 0.10, 0)."),
    ("thin_pipe_clamp", "pipe_thin_support", 280, "Wall at the origin; the pipe's axis is 0.10 m out along +z."),
    ("thin_pipe_valve", "pipe_thin_valve_2", 1000, _UP + " to y 0.2; red lever."),
):
    PROPS[_name] = _harbour(
        "modular_pipes", _tris, "wall", "industrial", "pipe", "kit",
        keep=[f"{_part}_metal"], kit="steel_pipes", origin="pivot", joins=_joins,
    )

# The iron fire escape. Every piece shares one origin: the middle of a deck at
# the wall, at deck height. Decks are 4 m apart.
_DECK = "Origin: the deck's middle at the wall (z 0), at deck height. "
for _name, _part, _tris, _origin, _joins in (
    ("fire_escape_deck", "platform_bottom", 1000, (0, 0.767, -2.876), "Closed deck, the lowest one."),
    ("fire_escape_deck_open", "platform_middle", 1300, (0, 0.767, 4.124), "Deck with the stair hatch; 4 m above the last."),
    ("fire_escape_rail", "railing_bottom", 1100, (0, 0.767, -1.876), "Rail of fire_escape_deck, with the ladder's gap."),
    ("fire_escape_rail_open", "railing_middle", 1000, (0, 0.767, 5.124), "Rail of fire_escape_deck_open."),
    ("fire_escape_hatch_rail", "platform_railing", 750, (0, 0.767, 5.124), "Hand rail round the hatch of the open deck."),
    ("fire_escape_stairs", "stairs", 3500, (0, 0.767, -0.876), "Place at the lower deck; reaches the open deck 4 m up."),
    (
        "fire_escape_ladder",
        "ladder_bottom",
        700,
        (1.93, 0.767, 3.344),
        "Place at the lowest deck: it hangs in the rail's gap, 5.5 m down; raise it for a lower deck.",
    ),
):
    PROPS[_name] = _harbour(
        "modular_fire_escape", _tris, "wall", "building", "stairs", "kit",
        keep=[f"modular_fire_escape_{_part}"], kit="fire_escape", origin=_origin, joins=_DECK + _joins,
    )

# Surface wiring for inside walls. Backs at z 0, facing +z.
_RUN = "Back on the wall at z 0. "
for _name, _part, _tris, _joins in (
    ("cable_run", "cable_straight_long", 700, "One cable, y 0 to 0.6; repeats every 0.6 m."),
    ("cable_bend", "cable_turn_short", 512, "One cable, up from the origin and off to +x: ends at (0.1, 0.1)."),
    ("cable_run_double", "cable_double_alt_long", 1100, "Two cables on steel clips, y 0 to 0.6; repeats every 0.6 m."),
    ("cable_bend_double", "cable_double_turn_short", 892, "Two cables, up from the origin and off to +x."),
    ("cable_box_tee", "cable_box_3way", 1000, "Junction box: cables at y 0, y 0.2, and x 0.1 (y 0.1)."),
    ("cable_box_cross", "cable_box_4way", 1200, "Junction box: cables at y 0, y 0.2, and x -0.1 and 0.1 (y 0.1)."),
    ("cable_knife_switch", "cable_switch", 2000, "Rusty lever switch; hangs down from a cable at the origin."),
    ("cable_socket", "cable_plug_covered", 900, "Covered socket; hangs down from a cable at the origin."),
    ("cable_light_switch", "cable_lightswitch", 700, "Light switch; its cable comes in at the origin from below."),
):
    PROPS[_name] = _harbour(
        "modular_electric_cables", _tris, "wall", "electrical", "interior", "kit",
        keep=[_part], kit="wall_cables", origin="pivot", joins=_RUN + _joins,
    )

# The old timber pier, for the water's edge. The origin is on the walking
# surface, midway across, at a section's start; piles go down about 3.5 m.
_PIER_RUN = "Origin on the deck (y 0), midway across. "
for _name, _part, _tris, _origin, _joins in (
    ("pier_section_a", "section_01", 6000, (0.02, 2.79, 2.65), "Runs 2.9 m along +z; repeats every 2.9 m."),
    ("pier_section_b", "section_02", 5000, (0.02, 5.69, 2.65), "Runs 2.9 m along +z; repeats every 2.9 m."),
    ("pier_section_c", "section_03", 5000, (0.02, 8.58, 2.65), "Runs 2.9 m along +z; repeats every 2.9 m."),
    (
        "pier_end_broken",
        "section_04",
        5000,
        (0.02, 8.58, 2.65),
        "The collapsed end: same origin as the first section, runs the other way, along -z, and drops 1.5 m.",
    ),
    ("pier_gallows", "section_05", 4000, (0.02, 5.69, 2.65), "Rope frame over the deck at a section's start."),
    ("pier_planks", "planks", 2000, (0.02, -1.18, 2.65), "Loose deck, 2.2 m along +z, no piles."),
    ("pier_piles", "poles", 1000, (0.02, -4.06, 2.65), "Four bare piles, 2.2 x 2.9 m, to carry pier_planks or stand alone."),
):
    PROPS[_name] = _harbour(
        "modular_wooden_pier", _tris, "water", "quay", "marine", "wood", "kit",
        keep=[f"modular_wooden_pier_{_part}"], kit="wooden_pier", origin=_origin, joins=_PIER_RUN + _joins,
    )


# The overgrowth (tools/build_plants.py): plants grown from CC0 leaf scans, all
# on two shared atlases, one material each, with their own levels of detail.
_FOOT = "Origin on the ground at the wall, back (z 0) on it: dress.wall from just above the ground. "
_GROUND = "Origin on the ground in its middle, any way round. "
for _name, _asset, _tris, _where, _joins in (
    ("ivy_column_a", "LeafSet017", 1800, "wall", _FOOT + "Leans left."),
    ("ivy_column_b", "LeafSet017", 1800, "wall", _FOOT + "Leans right."),
    ("ivy_patch_a", "LeafSet017", 2600, "wall", _FOOT + "Fans out both ways."),
    ("ivy_patch_b", "LeafSet017", 2600, "wall", _FOOT + "Rises to the left from its right end."),
    ("ivy_sheet", "LeafSet017", 5000, "wall", _FOOT + "Overlap two, or finish its sides with columns."),
    ("ivy_curtain_a", "LeafSet017", 1800, "wall", "Origin on the wall's top edge, facing +z: hangs down it and runs 0.35 m back over the top."),
    ("ivy_curtain_b", "LeafSet017", 1800, "wall", "As ivy_curtain_a, longest at its right end."),
    ("ivy_corner", "LeafSet017", 3000, "wall", "Origin on the ground at an outside corner: one arm on the +z wall towards -x, the other on the +x wall towards -z."),
    ("buddleia_small", "LeafSet013", 1200, "wall", "Rooted at its origin, back (z 0) on a wall: in a crack at any height, or at the foot."),
    ("buddleia_large", "LeafSet013", 1800, "ground", _GROUND),
    ("bramble_mound", "LeafSet014", 2600, "ground", _GROUND + "2 m along x."),
    ("sycamore_sapling", "LeafSet010", 4000, "ground", _GROUND),
    ("dry_grass_05", "Foliage002", 600, "ground", _GROUND),
    ("dry_grass_08", "Foliage002", 600, "ground", _GROUND),
    ("dry_grass_11", "Foliage002", 700, "ground", _GROUND),
    ("weed_strip", "Foliage001", 1200, "ground", "Origin on the ground at the wall, back (z 0) on it; repeats every 1.4 m along x."),
    ("joint_grass_strip", "Foliage001", 800, "ground", "Runs 1 m along x on a joint or gutter; repeats every 0.95 m."),
    ("nettle_clump", "nettle_plant", 1400, "ground", _GROUND),
    ("dock_clump", "weed_plant_02", 600, "ground", _GROUND),
    ("dandelions", "dandelion_01", 500, "ground", _GROUND),
    ("moss_patch_a", "Moss002", 300, "ground", _GROUND + "Lies flat; pitch it for a slope or a roof."),
    ("moss_patch_b", "Moss002", 300, "ground", _GROUND + "Lies flat; pitch it for a slope or a roof."),
    ("leaf_drift", "LeafSet028", 700, "ground", "Origin on the ground at the wall, heaped against it (z 0); 1.5 m along x."),
    ("leaf_scatter", "LeafSet028", 400, "ground", _GROUND),
    ("seaweed_hang", "bladder_wrack", 400, "wall", "Origin on the quay's top edge, facing the water (+z): hangs 0.9 m down it."),
    ("seaweed_washed", "bladder_wrack", 400, "ground", _GROUND + "1.4 m along x."),
):
    PROPS[_name] = _harbour(
        _asset, _tris, "plant", _where, "overgrown", kit="overgrowth", origin="joint", joins=_joins.strip(),
        generator="build_plants",
    )


# Loose rock to dress the bedrock (materials/harbour/rock_*.tres), all scans,
# closed underneath, so they can be sunk or tilted any way.


def _rock(asset, tris, *tags, chroma=0.12, sunk=None, maps="2k", **more):
    if sunk:  # (part, depth, scale): bedded a little way into the ground
        part, depth, scale = sunk
        more |= {"poses": ((part, (0, 0, -depth), (0, 0, 0), scale),), "origin": (0, 0, 0), "joins": _SUNK}
    if asset.startswith("rock_moss_set"):
        more = {"contrast": 0.7, "grain": 1.0, **more}
    return _harbour(asset, tris, "rock", "shore", *tags, colour=ROCK_GREY, chroma=chroma, maps=maps, **more)


_SUNK = "The ground is at the origin; its foot runs on below, to bed it in a slope or uneven ground."
_A, _B = "rock_moss_set_01_rock", "rock_moss_set_02_rock"
PROPS |= {
    "rock_boulder_a": _rock("rock_moss_set_02", 4000, "cover", sunk=(_B + "11", 0.2, 1.0), kit="grey_rocks"),
    "rock_boulder_b": _rock("rock_moss_set_02", 4000, "cover", sunk=(_B + "13", 0.14, 1.0), kit="grey_rocks"),
    "rock_boulder_c": _rock("namaqualand_boulder_04", 4500, "cover", sunk=("boulder_04", 0.14, 0.87)),
    "rock_boulder_d": _rock("rock_moss_set_02", 3000, sunk=(_B + "07", 0.08, 1.0), kit="grey_rocks"),
    "rock_boulder_e": _rock("boulder_01", 4500, "cover", sunk=("boulder_01", 0.12, 1.0)),
    "rock_boulder_f": _rock("namaqualand_boulder_06", 2500, maps="1k", sunk=("namaqualand_boulder_06", 0.08, 1.0)),
    "rock_boulder_g": _rock("namaqualand_boulders_01", 1200, maps="1k", sunk=("namaqualand_rocks_01_b", 0.02, 1.0)),
    # Split blocks still sitting together; open underneath, so keep it level.
    "rock_split": _rock("namaqualand_boulder_02", 5000),
    # Groups, laid out to sit against a slope (its foot along -z, seen from +z).
    "rock_cluster": _rock(
        "rock_moss_set_02", 7000, "cover", kit="grey_rocks", origin=(0, 0, 0), joins=_SUNK,
        poses=((_B + "10", (-0.75, 0.1, -0.05), (0, 0, 12), 1.0), (_B + "12", (0.95, 0.3, -0.08), (0, 0, 200), 1.05),
               (_B + "08", (0.35, -0.75, -0.1), (0, 0, 75), 0.95), (_B + "09", (-1.55, -0.75, -0.12), (8, 0, 160), 0.7)),
    ),
    "rock_ledge": _rock(
        "rock_moss_set_01", 8000, "cover", origin=(0, 0, 0), joins=_SUNK,
        poses=((_A + "01", (-0.85, 0.25, -0.15), (0, 0, 95), 0.7), (_A + "05", (0.95, 0.15, -0.1), (0, 0, 80), 0.74),
               (_A + "06", (0.15, -0.5, -0.3), (0, 0, 40), 0.52)),
    ),
}


# Broken quay concrete (tools/build_quay_rubble.py): 0.35 m deck with its bars,
# a lump of the dock wall under its coping, and loose chunks.
for _name, _tris, _more in (
    ("quay_slab_a", 4000, ("cover",)),
    ("quay_slab_b", 3000, ()),
    ("quay_slab_c", 2000, ()),
    ("quay_wall_lump", 4500, ("cover",)),
    ("quay_chunks", 3500, ("ground",)),
):
    PROPS[_name] = _harbour(
        "concrete_wall_008", _tris, "rock", "concrete", "rubble", *_more, generator="build_quay_rubble", maps="2k"
    )


# The four library grasses, regrown: the scan's blades are 2 mm wide, under a
# pixel from 1.5 m away, so they broke into dots. Same names and places, about the same sizes.
for _name in ("grass_tuft_a", "grass_tuft_b", "grass_tuft_c", "grass_stalks"):
    PROPS[_name] = replace(PROPS[_name], asset="Foliage001", keep=(), tris=300, generator="build_plants")


# Three treads of jointed bedrock, 0.35 m each, to walk up onto the outcrop.
PROPS["rock_steps"] = _harbour(
    "rock_face_03", 5000, "rock", "shore", "ledge", generator="build_quay_rubble", origin=(0, 0, 0),
    joins="Climbs towards -z in treads 0.35, 0.71 and 1.06 m above the origin's ground; 0.27 m of foot runs on below.",
    maps="2k",
)


# The lived-in harbour (tools/build_lived_in.py): what people left where they
# used it. Modelled here, so `asset` is the scan (or this repository's own
# drawing) each shows most; a batch shares one atlas and one material.
def _lived(tris, asset, *tags, hangs=""):
    more = {"origin": "wall", "joins": f"Its back is at the origin's plane, to go flat on a wall; {hangs}."} if hangs else {}
    return _p(asset, (), tris, ("lived_in", *tags, "harbour"), "harbour_life", generator="build_lived_in", **more)


PROPS |= {
    "nets_heap": _lived(8000, "harbour_ropes", "nets", "quay", "marine", "storage", "ground"),
    "net_hanging": _lived(5600, "harbour_ropes", "nets", "wall", "quay", "marine", hangs="the head rope is at the origin and the net falls 1.9 m below it"),
    "lobster_pot": _lived(2100, "stained_pine", "quay", "marine", "storage", "wood"),
    "lobster_pot_orange": _lived(2100, "stained_pine", "quay", "marine", "storage", "wood"),
    "lobster_pot_stack": _lived(8000, "stained_pine", "quay", "marine", "storage", "wood", "cover"),
    "rope_coil_large": _lived(3600, "harbour_ropes", "rope", "quay", "marine", "ground"),
    "rope_coil_hung": _lived(5700, "harbour_ropes", "rope", "wall", "workshop", "marine", hangs="the peg is at the origin and the hank falls 0.75 m below it"),
    "fish_box": _lived(1300, "lived_in_looks", "crate", "market", "quay", "storage", "plastic"),
    "fish_box_orange": _lived(1300, "lived_in_looks", "crate", "market", "quay", "storage", "plastic"),
    "fish_box_stack": _lived(6200, "lived_in_looks", "crate", "market", "quay", "storage", "plastic", "cover"),
    "fender_tyre_chain": _lived(5400, "old_tyre", "quay", "wall", "marine", hangs="its ring bolts are at the origin and the tyre hangs 1.4 m below it"),
    "wood_chair_a": _lived(1300, "painted_wooden_chair_02", "seating", "pub", "office", "interior", "wood"),
    "wood_chair_b": _lived(1300, "wood_table_worn", "seating", "pub", "office", "interior", "wood"),
    "stool": _lived(1300, "wooden_stool_01", "seating", "pub", "workshop", "interior", "wood"),
    "bottles_row": _lived(2500, "lived_in_looks", "shelf", "pub", "interior", "glass"),
    "glasses_row": _lived(1000, "lived_in_looks", "shelf", "pub", "interior", "glass"),
    "crate_of_bottles": _lived(2400, "stained_pine", "crate", "pub", "storage", "wood"),
    "mug_and_plate": _lived(1200, "lived_in_looks", "table", "pub", "office", "interior"),
    "kettle": _lived(1200, "lived_in_looks", "table", "pub", "office", "interior"),
    "oilskin_coats": _lived(5600, "terlenka", "wall", "pub", "office", "interior", "cloth", hangs="the rail's middle is at the origin and the coats fall 1.05 m below it"),
    "framed_pictures": _lived(800, "simons_town_harbour", "wall", "pub", "office", "interior", hangs="the middle of the group of four is at the origin"),
    "books_row": _lived(800, "book_pattern", "shelf", "office", "interior"),
    "ledger_open": _lived(300, "lived_in_prints", "table", "office", "market", "interior"),
    "newspaper_stack": _lived(600, "lived_in_prints", "ground", "shelf", "shop", "interior"),
}


# Out of the same tool: indoors (its second atlas), then the quay (its third).
PROPS |= {
    "iron_stove": _lived(2500, "green_metal_rust", "pub", "office", "workshop", "interior", "metal"),
    "oil_lantern": _lived(2100, "Lantern_01", "light", "table", "pub", "workshop", "interior", "metal"),
    "candle_bottle": _lived(1700, "lived_in_looks", "light", "table", "pub", "interior", "glass"),
    "ashtray": _lived(600, "lived_in_looks", "table", "pub", "office", "interior"),
    "cards_and_coins": _lived(1000, "lived_in_prints", "table", "pub", "interior"),
    "chart_table": _lived(1400, "wood_table_worn", "table", "office", "interior", "wood"),
    "pigeonhole_rack": _lived(1500, "wood_table_worn", "shelf", "wall", "office", "interior", "wood", hangs="its foot is at the origin and it stands 0.74 m tall, on a shelf, a desk or two brackets"),
    "filing_cabinet": _lived(1500, "green_metal_rust", "storage", "office", "interior", "metal", "cover"),
    "settle_bench": _lived(1200, "wood_table_worn", "seating", "pub", "interior", "wood", "cover"),
    "pub_table": _lived(1400, "wood_table_worn", "table", "pub", "interior", "wood"),
    "cloth_table": _lived(1800, "gingham_check", "table", "pub", "interior", "cloth"),
    "dartboard_case": _lived(1300, "dartboard", "wall", "pub", "interior", "wood", hangs="the bull is at the origin: 1.73 m over the floor"),
    "tea_urn": _lived(1100, "lived_in_looks", "table", "pub", "market", "interior", "metal"),
    "curtains_pair": _lived(2300, "floral_jacquard", "wall", "pub", "office", "shop", "interior", "cloth", hangs="the rod's middle is at the origin, for a window 1.5 m wide and 1.3 m high under it"),
    "coat_stand": _lived(2700, "wood_table_worn", "pub", "office", "interior", "wood"),
    "broom_and_mop": _lived(2500, "wooden_broom", "workshop", "market", "storage", "interior", "wood", hangs="they stand on the ground at the origin and lean back to the wall"),
    "bucket_mop": _lived(1600, "lived_in_looks", "ground", "market", "pub", "interior", "metal"),
    "coal_scuttle": _lived(1300, "green_metal_rust", "ground", "pub", "office", "interior", "metal"),
    "wellingtons_row": _lived(4700, "rubber_boots", "ground", "pub", "workshop", "market", "interior"),
    "sack_pile": _lived(4100, "hessian_380", "storage", "market", "quay", "cloth", "cover"),
    "oars_leaning": _lived(1000, "stained_pine", "boat", "marine", "quay", "wood", hangs="they stand on the ground at the origin and lean back to the wall"),
    "boat_hook": _lived(300, "stained_pine", "boat", "marine", "quay", "wood", hangs="it stands on the ground at the origin and leans back to the wall"),
    "fishing_floats_string": _lived(5200, "lived_in_looks", "nets", "wall", "marine", "pub", "glass", hangs="the hook is at the origin and the floats fall 1.4 m below it"),
    "washing_line": _lived(3700, "rough_linen", "street", "yard", "cloth"),
    "life_ring_board": _lived(2500, "lived_in_looks", "wall", "quay", "marine", "sign", hangs="the board's middle is at the origin"),
    "anchor_old": _lived(1500, "rust_coarse_01", "quay", "marine", "ground", "metal"),
    "chain_heap": _lived(5600, "rust_coarse_01", "quay", "marine", "ground", "metal"),
    "tarp_over_pile": _lived(4500, "terlenka", "quay", "yard", "storage", "cloth", "cover"),
    "bicycle_leaning": _lived(3800, "green_metal_rust", "street", "vehicle", "metal", hangs="it stands on the ground at the origin and leans back to the wall"),
    "handcart": _lived(5500, "stained_pine", "quay", "market", "street", "vehicle", "wood", "cover"),
    "gull_standing": _lived(2200, "lived_in_looks", "bird", "quay", "shore"),
    "gull_perched": _lived(2200, "lived_in_looks", "bird", "quay", "roof"),
}

# Playland, the amusement park: scans that suit a park's stalls, workshop, and flower beds. What a
# park has that nobody scans is modelled by tools/build_park_props.py.
PROPS |= {
    "chalkboard_stand": _p("standing_chalkboard_01", (), 1200, ("park", "shop", "street", "sign", "wood")),
    "rubber_duck": _p("rubber_duck_toy", (), 900, ("park", "game", "toy")),
    "megaphone": _p("Megaphone_01", (), 1500, ("park", "electrical")),
    "football": _p("football", ("football_inflated",), 700, ("park", "game", "toy")),
    "baseball": _p("baseball_01", (), 300, ("park", "game", "toy")),
    "planter_box": _p("planter_box_01", (), 1800, ("park", "plant", "street", "wood")),
    "planter_box_long": _p("planter_box_02", (), 2000, ("park", "plant", "street", "wood")),
    "gazania_bloom": _p("flower_gazania", ("flower_gazania_d_LOD0",), 1400, ("park", "plant", "ground"), "gazania"),
    "gazania_clump": _p("flower_gazania", ("flower_gazania_h_LOD0",), 3600, ("park", "plant", "ground"), "gazania"),
    "lantern_wall": _p("street_lamp_02", (), 4000, ("park", "light", "wall", "street")),
    "ceiling_fan": _p("ceiling_fan", (), 4000, ("park", "ceiling", "interior", "electrical")),
    "globe_lamp": _p("modern_ceiling_lamp_01", (), 1600, ("park", "ceiling", "light", "interior")),
    "iron_gate_left": _p("large_iron_gate", ("large_iron_gate_left_door",), 5000, ("park", "fence", "metal", "kit"), "iron_gate"),
    "iron_gate_right": _p("large_iron_gate", ("large_iron_gate_right_door",), 5000, ("park", "fence", "metal", "kit"), "iron_gate"),
    "spray_cans": _p("spray_paint_bottles_02", (), 1600, ("park", "workshop", "tool")),
    "spray_cans_new": _p("spray_paint_bottles", (), 1400, ("park", "workshop", "tool")),
    "cordless_drill": _p("Drill_01", (), 1200, ("park", "workshop", "tool")),
    "round_stool": _p("metal_stool_02", (), 1800, ("park", "workshop", "seating", "metal")),
    "payphone": _p("korean_public_payphone_01", (), 3500, ("park", "wall", "electrical", "street")),
    "treasure_chest": _p("treasure_chest", (), 5000, ("park", "storage", "wood")),
    "ship_cannon": _p("cannon_01", ("cannon_01_*",), 6000, ("park", "landmark", "metal")),
    "blue_table": _p("painted_wooden_table", (), 600, ("park", "table", "wood")),
    "push_broom": _p("plastic_broom", (), 2200, ("park", "workshop", "tool")),
    "garden_gnome": _p("garden_gnome", (), 2500, ("park", "toy", "ground")),
    "coffee_cart": _p("CoffeeCart_01", (), 6000, ("park", "shop", "table")),
    "potted_plant": _p("potted_plant_02", ("potted_plant_02_leaves", "potted_plant_02_pot"), 6000, ("park", "plant", "interior")),
}


def _park(tris, *tags, asset="park_props", **more):
    """A piece of tools/build_park_props.py. `asset` is the Poly Haven scan it shows most, or
    "park_props" for paint of our own."""
    return _p(asset, (), tris, ("park", *tags), "playland", generator="build_park_props", **more)


PROPS |= {
    # tools/park_props/rides.py (with horses.py and dodgems.py); the train in rides_b.py; from swing_seat on, and the paint, in rides_c.py
    "carousel_horse_white": _park(9900, "landmark", asset="horse_statue_01"),
    "carousel_horse_bay": _park(9900, "landmark", asset="horse_statue_01"),
    "carousel_horse_black": _park(9900, "landmark", asset="horse_statue_01"),
    "carousel_horse_palomino": _park(9900, "landmark", asset="horse_statue_01"),
    "bumper_car_red": _park(7000, "vehicle", "cover"),
    "bumper_car_blue": _park(7000, "vehicle", "cover"),
    "bumper_car_yellow": _park(7000, "vehicle", "cover"),
    "bumper_car_green": _park(7000, "vehicle", "cover"),
    "bumper_car_pink": _park(7000, "vehicle", "cover"),
    "bumper_car_primer": _park(5600, "vehicle", "workshop", "cover"),
    "bumper_chassis": _park(3100, "vehicle", "workshop"),
    "bumper_ring": _park(800, "workshop"),
    "paint_tins": _park(3300, "workshop"),
    "spray_gun_hose": _park(2300, "workshop"),
    "coaster_lead": _park(11000, "vehicle", "cover"),
    "coaster_car": _park(10700, "vehicle", "cover"),
    "swing_seat": _park(800, "seating"),
    "teacup": _park(4100, "landmark"),
    # tools/park_props/street.py and street_b.py
    "hot_dog_cart": _park(8500, "shop", "cover"),
    "popcorn_cart": _park(8000, "shop", "cover"),
    "ice_cream_cart": _park(7500, "shop", "cover"),
    "parasol_table": _park(3500, "table", "cover"),
    "food_tray": _park(1500, "table"),
    "food_litter": _park(2500, "ground"),
    "menu_board": _park(600, "sign", "wall", origin="wall", joins="Its back is at the origin's plane, to go flat on a wall; its foot is at the origin."),
    "park_bench": _park(2200, "seating", "street"),
    "park_bin_red": _park(1500, "street"),
    "park_bin_blue": _park(1500, "street"),
    "park_lamp": _park(3000, "light", "street"),
    "queue_rail": _park(900, "fence"),
    "queue_post": _park(800, "fence"),
    "ticket_booth": _park(6000, "shop", "cover"),
    "park_map": _park(1500, "sign", "street"),
    "direction_sign": _park(1500, "sign", "street"),
    "photo_board": _park(900, "sign", "street"),
    "drinks_vending": _park(1500, "shop", "cover"),
    "balloon_bunch": _park(3000, "toy"),
    "pushchair": _park(3500, "street"),
    "flower_tub": _park(4500, "plant", "street"),
    # tools/park_props/games.py
    "teddy_brown": _park(2600, "toy"),
    "teddy_pink": _park(2600, "toy"),
    "teddy_blue": _park(2600, "toy"),
    "teddy_yellow": _park(2600, "toy"),
    "teddy_giant": _park(5000, "toy"),
    "milk_bottles": _park(2400, "game"),
    "ring_bottles": _park(5500, "game"),
    "duck_trough": _park(5000, "game", "cover"),
    "balloon_board": _park(5000, "game", "wall", origin="pivot", joins="its back against a wall at z = 0, its foot at y = 0"),
    "hoop_board": _park(2000, "game", "wall", origin="pivot", joins="its back against a wall at z = 0, its foot at y = 0"),
    "high_striker": _park(3000, "game", "landmark"),
    "prize_wheel": _park(2500, "game"),
    "prize_shelf": _park(15000, "game", "wall"),
    "arcade_cabinet_a": _park(2000, "game", "cover"),
    "arcade_cabinet_b": _park(2000, "game", "cover"),
    "arcade_cabinet_c": _park(2000, "game", "cover"),
    "arcade_racer": _park(4500, "game", "cover"),
    "claw_machine": _park(10000, "game", "cover"),
    "change_machine": _park(900, "game"),
    "air_hockey": _park(2500, "game", "cover"),
    "skee_ball": _park(3500, "game", "cover"),
    "pinball": _park(3500, "game", "cover"),
    "prize_counter": _park(8000, "shop", "cover"),
}


def folder(name: str) -> str:
    """The prop's folder under godot/assets/props."""
    return PROPS[name].kit or name


def res_path(name: str) -> str:
    """The prop's scene path, for instancing it in a map."""
    return f"res://assets/props/{folder(name)}/{name}.gltf"
