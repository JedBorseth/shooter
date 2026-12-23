extends Node3D
## Look-development stage for the harbour materials (tools/harbour_looks.py):
## every look on a wall panel, floor slab, or roof slope beside a 1.8 m post,
## long stretches that show tiling, and a closed room, under Breakwater's own
## sun, sky, exposure, and grade. Capture it with tests/capture_view.gd:
##   CAPTURE_MAP=res://tests/harbour_lookdev.tscn
##
## Rows run along +x from x = 0, SPACING metres apart. The sun shines toward -z,
## so panels face +z: stand at larger z and look along heading 0.
##   z = 0     WALLS       4 x 3 m panels
##   z = -40   TRIM        4 x 3 m panels
##   z = -76   FLOORS      4 x 4 m slabs, 12 cm proud of the ground
##   z = -112  ROOFS       4 x 4 m slopes at 30 degrees
##   z = -160  STRETCHES   12 x 6 m walls, 24 m apart, each behind a
##                         20 x 20 m floor: judge repeats from 15 to 20 m
##   x = -30   ROOM        6 x 5 x 3 m, centred on z = 0

const MATERIALS := "res://materials/harbour/%s.tres"
## Settings and scripts/looks.gd key a map's exposure, grade, and sun by its
## scene path: this stage borrows Breakwater's.
const LIT_AS := "res://scenes/breakwater.tscn"
const SPACING := 5.0
const WALLS: Array[String] = [
	"brick_warehouse",
	"brick_painted",
	"render_white",
	"blockwork_painted",
	"concrete_wall",
	"cladding_sage",
	"cladding_oxide",
	"cladding_grey",
	"corrugated_rusty",
	"tiles_white",
	"plaster_painted_light",
	"plaster_dado",
]
const TRIM: Array[String] = [
	"steel_painted_dark",
	"steel_painted_yellow",
	"steel_galv",
	"rust_heavy",
	"timber_weathered",
	"timber_painted_blue",
	"sandstone_trim",
	"kerb_stone",
	"ceiling_panel",
]
const FLOORS: Array[String] = [
	"quay_concrete",
	"asphalt_worn",
	"setts",
	"gravel_yard",
	"slipway_concrete",
	"kerb_stone",
	"floor_concrete_sealed",
	"floor_vinyl",
	"floor_timber",
	"timber_weathered",
	"crater_soil",
	"crater_rubble",
	"asphalt_broken",
	"concrete_cracked",
]
const ROOFS: Array[String] = [
	"roof_sheet", "roof_slate", "roof_felt", "roof_sheet_x", "roof_slate_x"
]
## Wall look, and the floor in front of it.
const STRETCHES: Array = [
	["brick_warehouse", "setts"],
	["brick_painted", "asphalt_worn"],
	["render_white", "quay_concrete"],
	["concrete_wall", "gravel_yard"],
	["cladding_sage", "slipway_concrete"],
	["cladding_oxide", "asphalt_broken"],
	["cladding_grey", "concrete_cracked"],
	["corrugated_rusty", "crater_soil"],
	["rust_heavy", "crater_rubble"],
	["blockwork_painted", "floor_concrete_sealed"],
	["plaster_painted_light", "floor_vinyl"],
	["plaster_dado", "floor_timber"],
	["steel_painted_yellow", "roof_felt"],
	["steel_painted_dark", "roof_sheet"],
	["timber_painted_blue", "roof_slate"],
	["timber_weathered", "timber_weathered"],
]


func _enter_tree() -> void:
	# Before the children enter, when Settings adopts the environment and sun.
	scene_file_path = LIT_AS


func _ready() -> void:
	_box(Vector3(900, 0.2, 500), Vector3(150, -0.1, 0), _material("asphalt_worn"))
	for i in WALLS.size():
		_panel(WALLS[i], Vector3(i * SPACING, 0, 0))
	for i in TRIM.size():
		_panel(TRIM[i], Vector3(i * SPACING, 0, -40))
	for i in FLOORS.size():
		var at := Vector3(i * SPACING, 0, -76)
		_box(Vector3(4, 0.24, 4), at, _material(FLOORS[i]))
		_post(at + Vector3(2.3, 0, 1.0))
		_label(FLOORS[i], at + Vector3(0, 0.35, -2.0))
	for i in ROOFS.size():
		_roof(ROOFS[i], Vector3(i * SPACING, 0, -112))
	for i in STRETCHES.size():
		var at := Vector3(i * 24.0, 0, -160)
		_box(Vector3(12, 6, 0.4), at + Vector3(0, 3, 0), _material(STRETCHES[i][0]))
		_box(Vector3(20, 0.1, 20), at + Vector3(0, 0, 10.2), _material(STRETCHES[i][1]))
		_post(at + Vector3(4, 0.05, 1.5))
	_room(Vector3(-30, 0, 0))


func _panel(look: String, at: Vector3) -> void:
	_box(Vector3(4, 3, 0.3), at + Vector3(0, 1.5, 0), _material(look))
	_post(at + Vector3(2.4, 0, 0.6))
	_label(look, at + Vector3(0, 3.25, 0))


func _roof(look: String, at: Vector3) -> void:
	var slope := _box(Vector3(4, 0.12, 4), at + Vector3(0, 1.4, 0), _material(look))
	if look.ends_with("_x"):
		slope.rotation.z = deg_to_rad(-30)
	else:
		slope.rotation.x = deg_to_rad(30)
	_post(at + Vector3(2.4, 0, 2.2))
	_label(look, at + Vector3(0, 2.9, -1.8))


## Office walls on two sides (painted plaster over a green dado), painted
## blockwork, and fish-market tiles; half vinyl, half timber underfoot.
func _room(at: Vector3) -> void:
	const W := 6.0
	const D := 5.0
	const H := 3.0
	const T := 0.2
	const DADO := 1.2
	for z: float in [-1.0, 1.0]:
		var wall := at + Vector3(0, 0, z * (D + T) / 2.0)
		_box(Vector3(W, DADO, T), wall + Vector3(0, DADO / 2.0, 0), _material("plaster_dado"))
		_box(
			Vector3(W, H - DADO, T),
			wall + Vector3(0, (H + DADO) / 2.0, 0),
			_material("plaster_painted_light")
		)
		_box(
			Vector3(W, 0.05, 0.03),
			wall + Vector3(0, DADO, -z * (T / 2.0 + 0.015)),
			_material("steel_painted_dark")
		)
	var side := Vector3(T, H, D + T * 2.0)
	_box(side, at + Vector3(-(W + T) / 2.0, H / 2.0, 0), _material("blockwork_painted"))
	_box(side, at + Vector3((W + T) / 2.0, H / 2.0, 0), _material("tiles_white"))
	_box(
		Vector3(W + T * 2.0, T, D + T * 2.0),
		at + Vector3(0, H + T / 2.0, 0),
		_material("ceiling_panel")
	)
	_box(Vector3(W / 2.0, 0.06, D), at + Vector3(-W / 4.0, 0.03, 0), _material("floor_vinyl"))
	_box(Vector3(W / 2.0, 0.06, D), at + Vector3(W / 4.0, 0.03, 0), _material("floor_timber"))
	_post(at + Vector3(1.8, 0.06, -1.6))
	var tube := StandardMaterial3D.new()
	tube.emission_enabled = true
	tube.emission = Color(1.0, 0.97, 0.9)
	tube.emission_energy_multiplier = 4.0
	_box(Vector3(1.2, 0.06, 0.3), at + Vector3(0, H - 0.03, 0), tube)
	var light := OmniLight3D.new()
	light.position = at + Vector3(0, H - 0.45, 0)
	light.light_color = Color(1.0, 0.95, 0.86)
	light.light_energy = 3.0
	light.omni_range = 8.0
	light.shadow_enabled = true
	add_child(light)
	# No lightmap here: a probe stands in for the light the room bounces about.
	var probe := ReflectionProbe.new()
	probe.position = at + Vector3(0, H / 2.0, 0)
	probe.size = Vector3(W + 0.1, H + 0.1, D + 0.1)
	probe.interior = true
	probe.box_projection = true
	probe.ambient_mode = ReflectionProbe.AMBIENT_COLOR
	probe.ambient_color = Color(1.0, 0.95, 0.87)
	probe.ambient_color_energy = 1.0
	add_child(probe)


func _material(look: String) -> Material:
	return load(MATERIALS % look)


func _box(size: Vector3, at: Vector3, material: Material) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	var node := MeshInstance3D.new()
	node.mesh = mesh
	node.material_override = material
	node.position = at
	add_child(node)
	return node


## A 1.8 m post, banded every 30 cm.
func _post(at: Vector3) -> void:
	for i in 6:
		var band := StandardMaterial3D.new()
		band.albedo_color = Color(0.75, 0.75, 0.72) if i % 2 == 0 else Color(0.35, 0.09, 0.07)
		band.roughness = 0.7
		_box(Vector3(0.1, 0.3, 0.1), at + Vector3(0, 0.15 + i * 0.3, 0), band)


func _label(text: String, at: Vector3) -> void:
	var label := Label3D.new()
	label.text = text
	label.font_size = 48
	label.pixel_size = 0.005
	label.outline_size = 12
	label.position = at
	add_child(label)
