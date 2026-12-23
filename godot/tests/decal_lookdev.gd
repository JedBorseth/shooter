extends Node3D
## Look-development stage for the harbour decals (HARBOUR_DECALS in
## tools/decal_library.py): every one at its real size on a surface it is meant
## for, under Breakwater's own sun, sky, exposure, and grade. Capture it with
## tests/capture_view.gd:
##   CAPTURE_MAP=res://tests/decal_lookdev.tscn
##
## Rows start at x = 0 and run along +x; the sun shines toward -z, so walls face
## +z: stand at larger z and look along heading 0.
##   z = 0     WALLS[0]   render       z = -16   WALLS[1]  brick
##   z = -32   WALLS[2]   concrete     z = -48   WALLS[3]  brick, cladding
##   z = -72, -96, -120   GROUNDS      quay, asphalt, setts (24 x 14 m slabs)
##   x = -30, z = 0       CORNER       layers used together, as on a map

const MATERIALS := "res://materials/harbour/%s.tres"
const CATALOG := "res://assets/textures/decals/catalog.json"
## Settings and scripts/looks.gd key a map's exposure, grade, and sun by its
## scene path: this stage borrows Breakwater's.
const LIT_AS := "res://scenes/breakwater.tscn"
const HIGH := 5.0
## Overlapping decals are drawn in order of distance, which changes as the
## camera moves. A sorting offset this far apart keeps the listed order.
const LAYER := 100.0

## [wall look, ground look, length, [[decal, x of its middle, y of its middle], ...]].
## A y of 0 stands the decal's lower edge on the ground. An "open:top" decal hangs
## from y, under a sill as wide as itself.
const WALLS: Array = [
	[
		"render_white",
		"setts",
		28.0,
		[
			["plaster_fall_wide", 1.2, 1.5],
			["plaster_fall_tall", 2.8, 1.7],
			["plaster_fall_foot", 4.6, 0.0],
			["plaster_fall_small", 4.6, 1.7],
			["crack_diagonal", 6.5, 1.6],
			["crack_vertical", 7.7, 1.5],
			["crack_branching", 9.0, 1.6],
			["crack_crazing", 10.7, 1.5],
			["spall_render", 12.2, 1.6],
			["water_run_sill", 14.0, 2.4],
			["rust_streak_bolt", 15.4, 1.7],
			["rust_streak_bracket", 16.2, 1.7],
			["soot_plume", 17.9, 2.4],
			["soot_ground_flash", 20.6, 0.0],
			["stencil_no_lights", 23.0, 1.7],
			["rising_damp_mossy", 25.8, 0.0],
			["salt_bloom_patch", 25.6, 1.8],
			["algae_run_parapet", 2.2, 4.6],
			["water_run_parapet", 9.0, 4.8],
		]
	],
	[
		"brick_warehouse",
		"asphalt_worn",
		28.0,
		[
			["ghost_sign_chandler", 2.6, 3.9],
			["ghost_sign_cold_store", 7.6, 3.9],
			["ghost_sign_anchor", 11.2, 3.6],
			["salt_bloom_patch", 1.2, 1.5],
			["salt_bloom_tideline", 3.6, 1.2],
			["spall_brick", 5.7, 1.6],
			["rust_streak_rail", 8.0, 2.0],
			["rising_damp_dark", 10.6, 0.0],
			["soot_burst", 14.4, 1.8],
			["blast_hole", 17.8, 1.9],
			["rust_wash_gutter", 20.6, 3.6],
			["algae_run_downpipe", 22.0, 3.4],
			["plaster_fall_small", 21.4, 1.4],
			["crack_diagonal", 23.4, 1.6],
			["stencil_shed_2", 25.0, 1.7],
			["poster_remnants", 26.6, 1.6],
		]
	],
	[
		"concrete_wall",
		"quay_concrete",
		28.0,
		[
			["spall_concrete", 1.4, 1.5],
			["shrapnel_burst", 3.8, 1.6],
			["shrapnel_sweep", 6.6, 1.5],
			["grime_patch", 9.2, 1.7],
			["algae_run_parapet", 11.8, 4.6],
			["algae_run_downpipe", 13.8, 2.6],
			["water_run_parapet", 16.2, 4.4],
			["rust_streak_rail", 16.2, 1.9],
			["stencil_bay_4", 18.4, 1.7],
			["stencil_keep_clear", 20.2, 1.6],
			["crack_vertical", 21.6, 1.5],
			["rust_streak_bracket", 22.3, 1.8],
			["soot_burst", 24.2, 1.7],
			["salt_bloom_tideline", 26.4, 1.2],
		]
	],
	[
		"brick_warehouse",
		"setts",
		14.0,
		[
			["poster_dance", 0.8, 1.6],
			["poster_regatta", 1.6, 1.6],
			["notice_evacuation", 2.4, 1.6],
			["notice_auction", 3.1, 1.6],
			["notice_tides", 3.7, 1.6],
			["notice_crew", 4.2, 1.6],
			["poster_remnants", 5.2, 1.6],
			["sign_deep_water", 6.4, 1.7],
			["sign_hard_hats", 7.1, 1.7],
			["sign_no_mooring", 7.9, 1.7],
			["stencil_keep_clear", 9.6, 1.6],
			["plaster_fall_wide", 11.6, 1.6],
		]
	],
]
## Beside the last wall.
const CLADDING: Array = [
	"cladding_sage",
	"quay_concrete",
	12.0,
	[
		["stencil_bay_4", 0.9, 1.8],
		["stencil_shed_2", 2.2, 1.8],
		["rust_streak_rail", 4.2, 2.2],
		["rust_wash_gutter", 6.4, 3.4],
		["rust_streak_bracket", 7.6, 2.2],
		["algae_run_downpipe", 8.6, 2.6],
		["sign_hard_hats", 9.4, 1.7],
		["sign_no_mooring", 10.4, 1.7],
	]
]
## [ground look, z, [[decal, x, z towards the viewer], ...]].
const GROUNDS: Array = [
	[
		"quay_concrete",
		-72.0,
		[
			["scorch_ring_large", 3.0, -3.6],
			["scorch_ring_small", 7.4, -4.4],
			["scorch_ring_oval", 11.6, -4.0],
			["ground_crack_star", 16.0, -4.6],
			["ground_crack_wide", 20.4, -4.2],
			["rubble_brick", 1.8, 1.0],
			["rubble_concrete", 4.8, 1.0],
			["rubble_wall_foot", 8.0, 1.0],
			["ground_crack_corner", 11.0, 1.0],
			["puddle_margin", 14.0, 1.0],
			["fish_wash", 17.4, 1.0],
			["fish_box_marks", 20.4, 1.0],
			["oil_drips", 1.4, 4.4],
			["oil_spill_old", 3.6, 4.4],
			["moss_joint", 6.4, 4.4],
			["moss_wall_foot", 9.4, 4.4],
			["tyre_mud_track", 12.0, 4.4],
			["marking_double_yellow", 13.4, 4.4],
		]
	],
	[
		"asphalt_worn",
		-96.0,
		[
			["tyre_skid_pair", 1.8, -3.0],
			["scorch_ring_large", 6.2, -3.4],
			["marking_keep_clear", 10.6, -4.0],
			["marking_double_yellow", 12.8, -3.4],
			["asphalt_patch_square", 14.6, -4.4],
			["asphalt_patch_trench", 17.6, -4.4],
			["tar_crack_seal", 21.2, -4.4],
			["oil_drips", 1.4, 2.4],
			["oil_spill_old", 3.6, 2.4],
			["puddle_margin", 6.4, 2.4],
			["tyre_mud_track", 8.6, 2.4],
			["rubble_brick", 10.8, 2.4],
			["ground_crack_star", 14.0, 2.4],
			["scorch_ring_small", 17.4, 2.4],
			["rubble_concrete", 20.6, 2.4],
		]
	],
	[
		"setts",
		-120.0,
		[
			["fish_wash", 2.2, -3.0],
			["fish_box_marks", 5.2, -3.0],
			["scorch_ring_oval", 9.2, -3.2],
			["rubble_brick", 13.4, -3.0],
			["rubble_wall_foot", 16.8, -3.0],
			["puddle_margin", 20.4, -3.0],
			["moss_wall_foot", 1.8, 2.0],
			["oil_drips", 4.6, 2.0],
			["tyre_mud_track", 6.8, 2.0],
		]
	],
]

var _catalog: Dictionary


func _enter_tree() -> void:
	# Before the children enter, when Settings adopts the environment and sun.
	scene_file_path = LIT_AS


func _ready() -> void:
	_catalog = JSON.parse_string(FileAccess.get_file_as_string(CATALOG)).decals
	_box(Vector3(400, 0.2, 400), Vector3(0, -0.12, 0), "asphalt_worn")
	for i in WALLS.size():
		_wall(WALLS[i], Vector3(0, 0, -16.0 * i))
	_wall(CLADDING, Vector3(16, 0, -48))
	for ground: Array in GROUNDS:
		var at := Vector3(0, 0, ground[1])
		_box(Vector3(24, 0.1, 14), at + Vector3(12, -0.05, 0), ground[0])
		for spot: Array in ground[2]:
			_lay(spot[0], at + Vector3(spot[1], 0, spot[2]), 0.0)
			var front: float = spot[2] + _size(spot[0]).y / 2.0 + 0.12
			_label(spot[0], at + Vector3(spot[1], 0.02, front), true)
	_corner(Vector3(-30, 0, 0))


func _wall(row: Array, at: Vector3) -> void:
	var length: float = row[2]
	_box(Vector3(length, HIGH, 0.4), at + Vector3(length / 2.0, HIGH / 2.0, -0.2), row[0])
	_box(Vector3(length, 0.1, 8), at + Vector3(length / 2.0, -0.05, 4), row[1])
	for spot: Array in row[3]:
		var size := _size(spot[0])
		var y: float = spot[2]
		if y == 0.0:
			y = size.y / 2.0
		if _catalog[spot[0]].tags.has("open:top"):
			var sill := at + Vector3(spot[1], y + 0.035, 0.06)
			_box(Vector3(size.x, 0.07, 0.16), sill, "sandstone_trim")
			y -= size.y / 2.0
		_hang(spot[0], at + Vector3(spot[1], y, 0))
		var under := y - size.y / 2.0 - 0.07 if spot[2] != 0.0 else size.y + 0.1
		_label(spot[0], at + Vector3(spot[1], under, 0.01), false)
		if spot[0] == "soot_plume":
			# The burnt-out window it licks up from.
			var opening := at + Vector3(spot[1], y - size.y / 2.0 - 0.5, 0.0)
			_box(Vector3(1.25, 1.0, 0.02), opening, "steel_painted_dark")
	_post(at + Vector3(length + 0.3, 0, 0.3))


## A shelled corner: several layers on one wall and the ground before it.
func _corner(at: Vector3) -> void:
	_box(Vector3(9, HIGH, 0.4), at + Vector3(4.5, HIGH / 2.0, -0.2), "render_white")
	_box(Vector3(0.4, HIGH, 7), at + Vector3(-0.2, HIGH / 2.0, 3.1), "brick_warehouse")
	_box(Vector3(12, 0.1, 10), at + Vector3(6, -0.05, 5), "quay_concrete")
	_box(Vector3(1.6, 0.08, 0.18), at + Vector3(6.2, 3.04, 0.07), "sandstone_trim")
	var layer := 0.0
	for spot: Array in [
		["rising_damp_dark", 2.4, 0.6],
		["rising_damp_mossy", 6.6, 0.5],
		["water_run_parapet", 2.6, 4.1],
		["water_run_sill", 6.2, 2.4],
		["plaster_fall_wide", 1.9, 1.9],
		["shrapnel_burst", 3.4, 1.7],
		["crack_branching", 4.2, 3.0],
		["crack_vertical", 7.7, 2.2],
		["plaster_fall_foot", 7.0, 0.45],
		["spall_render", 6.2, 1.5],
		["notice_evacuation", 4.7, 1.65],
		["rust_streak_bracket", 8.4, 3.2],
	]:
		_hang(spot[0], at + Vector3(spot[1], spot[2], 0))
		layer += 1.0
		(get_child(-1) as Decal).sorting_offset = layer * LAYER
	layer = 0.0
	for spot: Array in [
		["moss_wall_foot", 1.4, 0.2, 0.0],
		["rubble_wall_foot", 2.8, 0.5, 0.0],
		["scorch_ring_large", 5.2, 4.2, 40.0],
		["ground_crack_star", 5.2, 4.2, 0.0],
		["rubble_concrete", 4.0, 3.0, 70.0],
		["puddle_margin", 2.0, 5.6, 0.0],
	]:
		_lay(spot[0], at + Vector3(spot[1], 0, spot[2]), deg_to_rad(spot[3]))
		layer += 1.0
		(get_child(-1) as Decal).sorting_offset = layer * LAYER
	_post(at + Vector3(8.7, 0, 0.6))


func _size(key: String) -> Vector2:
	var size: Array = _catalog[key].size
	return Vector2(size[0], size[1])


## On a wall that faces +z, the picture's top up.
func _hang(key: String, at: Vector3) -> void:
	_decal(key, 0.3).transform = Transform3D(Basis(Vector3.RIGHT, PI / 2.0), at)


## On the ground, the picture's top toward -z before the turn.
func _lay(key: String, at: Vector3, turn: float) -> void:
	_decal(key, 0.4).transform = Transform3D(Basis(Vector3.UP, turn), at)


func _decal(key: String, depth: float) -> Decal:
	var decal := Decal.new()
	var textures: Dictionary = _catalog[key].textures
	decal.size = Vector3(_size(key).x, depth, _size(key).y)
	decal.texture_albedo = load(textures.albedo)
	if textures.has("normal"):
		decal.texture_normal = load(textures.normal)
	if textures.has("orm"):
		decal.texture_orm = load(textures.orm)
	decal.normal_fade = 0.4
	add_child(decal)
	return decal


func _box(size: Vector3, at: Vector3, look: String) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = load(MATERIALS % look)
	node.position = at
	add_child(node)


## A 1.8 m post, banded every 30 cm.
func _post(at: Vector3) -> void:
	for i in 6:
		var band := StandardMaterial3D.new()
		band.albedo_color = Color(0.75, 0.75, 0.72) if i % 2 == 0 else Color(0.35, 0.09, 0.07)
		var mesh := BoxMesh.new()
		mesh.size = Vector3(0.1, 0.3, 0.1)
		mesh.material = band
		var node := MeshInstance3D.new()
		node.mesh = mesh
		node.position = at + Vector3(0, 0.15 + i * 0.3, 0)
		add_child(node)


func _label(text: String, at: Vector3, flat: bool) -> void:
	var label := Label3D.new()
	label.text = text
	label.font_size = 32
	label.pixel_size = 0.0025
	label.outline_size = 10
	label.position = at
	if flat:
		label.rotation.x = -PI / 2.0
	add_child(label)
