extends SceneTree
## Photographs Saffron's models in the map's light: a sheet per group from
## what tools/saffron_studio.py built. For looking at models while they are
## made; nothing in the game uses it. Needs a GPU and a display:
##   STUDIO=<the studio's OUT_DIR> CAPTURE_DIR=<out> godot --path godot \
##     --resolution 1920x1080 --audio-driver Dummy \
##     --script res://tests/capture_saffron_models.gd
## Optional: ONLY (names, comma separated), SHEET (the sheet's file name),
## COLUMNS (default 4), YAW and PITCH (degrees, the camera's side and height),
## GROUND=0 (no yard under it), CLOSE (closer than framing the whole, for
## example 2), and VIEWS for exact cameras in the first model:
## "name:x,y,z,yaw,pitch[,fov];..." (degrees).

## The light tools/saffron_looks.py recommends for the map.
const SUN_AZIMUTH := 38.0
const SUN_ELEVATION := 28.3
const WALLED: Array[String] = [
	"window",
	"mashrabiya",
	"iron_balcony",
	"cornice",
	"vigas",
	"rain_spout",
	"brick_patch",
	"buttress",
	"tile_dado",
	"bougainvillea",
	"shop_sign",
	"blade_sign",
	"vertical_sign",
	"marquee",
	"posters",
	"wall_paint",
	"wall_cables",
	"ac_unit",
	"meters",
	"washbasin",
	"notice_board",
	"wall_lamp",
	"tool_wall",
	"cinema_screen",
]

var _studio := OS.get_environment("STUDIO")
var _out := OS.get_environment("CAPTURE_DIR")
var _materials := {}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	DirAccess.make_dir_recursive_absolute(_out)
	var index: Dictionary = JSON.parse_string(
		FileAccess.get_file_as_string(_studio.path_join("index.json"))
	)
	var stage := _stage()
	root.add_child(stage)
	var camera := Camera3D.new()
	camera.fov = 40.0
	stage.add_child(camera)
	camera.make_current()
	var only := OS.get_environment("ONLY").split(",", false)
	var tiles: Array[Image] = []
	for key: String in index:
		var entry: Dictionary = index[key]
		if not only.is_empty() and entry["name"] not in only and key not in only:
			continue
		var model := _load(key)
		stage.add_child(model)
		var views := OS.get_environment("VIEWS")
		if not views.is_empty():
			for view: String in views.split(";", false):
				var bits := view.split(":")
				var n := bits[1].split_floats(",")
				camera.position = Vector3(n[0], n[1], n[2])
				camera.rotation_degrees = Vector3(n[4], n[3], 0)
				camera.fov = n[5] if n.size() > 5 else 65.0
				(await _shot()).save_png(_out.path_join(bits[0] + ".png"))
			quit()
			return
		tiles.append(await _picture(model, key, entry, camera))
		model.queue_free()
		await process_frame
	_sheet(tiles)
	quit()


func _picture(model: Node3D, key: String, entry: Dictionary, camera: Camera3D) -> Image:
	var size: Array = entry["size"]
	var low := Vector3(size[0][0], size[1][0], size[2][0])
	var high := Vector3(size[0][1], size[1][1], size[2][1])
	# Things that hang on walls get a wall behind them.
	var on_wall: bool = entry["name"] in WALLED
	model.position.y = -low.y + 0.5 if low.y < -0.02 else 0.0
	var centre := (low + high) * 0.5 + model.position
	var radius := (high - low).length() * 0.5
	var yaw := deg_to_rad(float(OS.get_environment("YAW")) if OS.has_environment("YAW") else 28.0)
	var pitch := deg_to_rad(
		float(OS.get_environment("PITCH")) if OS.has_environment("PITCH") else 10.0
	)
	var close := float(OS.get_environment("CLOSE")) if OS.has_environment("CLOSE") else 1.0
	var dir := Vector3(sin(yaw) * cos(pitch), sin(pitch), cos(yaw) * cos(pitch))
	var dist := maxf(radius / tan(deg_to_rad(camera.fov * 0.5)) * 0.92 / close, 0.6)
	var eye := centre + dir * dist
	eye.y = maxf(eye.y, 0.15)
	camera.look_at_from_position(eye, centre)
	var label := Label.new()
	label.text = (
		"%s  %s\n%d tris (far %s)"
		% [key, JSON.stringify(entry["params"]), entry["triangles"], entry["coarse"]]
	)
	label.position = Vector2(12, 8)
	label.add_theme_font_size_override("font_size", 26)
	label.add_theme_constant_override("outline_size", 8)
	root.add_child(label)
	var wall: Node3D
	if on_wall:
		wall = _wall()
		wall.position.z += minf(low.z, 0.0)
		root.add_child(wall)
	var image := await _shot()
	label.queue_free()
	if wall != null:
		wall.queue_free()
	return image


func _wall() -> Node3D:
	var wall := MeshInstance3D.new()
	var box := BoxMesh.new()
	box.size = Vector3(14, 9, 0.3)
	var material := StandardMaterial3D.new()
	material.albedo_color = Color(0.72, 0.6, 0.45)
	material.roughness = 0.95
	box.material = material
	wall.mesh = box
	wall.position = Vector3(0, 4.5, -0.15)
	return wall


func _shot() -> Image:
	for i in 6:
		await process_frame
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()


func _sheet(tiles: Array[Image]) -> void:
	if tiles.is_empty():
		return
	var columns := int(OS.get_environment("COLUMNS")) if OS.has_environment("COLUMNS") else 4
	columns = mini(columns, tiles.size())
	var tile := Vector2i(1920 / columns, 0)
	tile.y = tile.x * tiles[0].get_height() / tiles[0].get_width()
	var rows := ceili(tiles.size() / float(columns))
	var sheet := Image.create_empty(tile.x * columns, tile.y * rows, false, tiles[0].get_format())
	for i in tiles.size():
		tiles[i].resize(tile.x, tile.y, Image.INTERPOLATE_LANCZOS)
		sheet.blit_rect(
			tiles[i], Rect2i(Vector2i.ZERO, tile), Vector2i(i % columns, i / columns) * tile
		)
	var name := OS.get_environment("SHEET")
	var path := _out.path_join((name if not name.is_empty() else "sheet") + ".png")
	sheet.save_png(path)
	print("saved ", path)


func _load(key: String) -> Node3D:
	var document := GLTFDocument.new()
	var state := GLTFState.new()
	document.append_from_file(_studio.path_join("models/%s.glb" % key), state)
	var scene := document.generate_scene(state) as Node3D
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		for i in instance.mesh.get_surface_count():
			var material := instance.mesh.surface_get_material(i)
			instance.set_surface_override_material(i, _material(material.resource_name))
	return scene


func _material(name: String) -> Material:
	if not _materials.has(name):
		var path := _studio.path_join("materials/%s.tres" % name)
		_materials[name] = load(path) if FileAccess.file_exists(path) else null
		if _materials[name] == null:
			push_warning("no material " + name)
	return _materials[name]


## The map's sun, sky and grade over a dusty yard.
func _stage() -> Node3D:
	var looks := load("res://scripts/looks.gd")
	var stage := Node3D.new()
	var env := Environment.new()
	var recipe: Dictionary = JSON.parse_string(
		FileAccess.get_file_as_string("res://tests/data/saffron_light.json")
	)
	env.background_mode = Environment.BG_SKY
	var sky := Sky.new()
	var panorama := PanoramaSkyMaterial.new()
	panorama.panorama = load("res://assets/skies/saffron_day.hdr")
	panorama.energy_multiplier = recipe["sky_energy"]
	sky.sky_material = panorama
	env.sky = sky
	var azimuth := deg_to_rad(SUN_AZIMUTH)
	# The sky image's own sun is `sky_sun` degrees round from its centre.
	env.sky_rotation = Vector3(0, azimuth + deg_to_rad(180.0 + float(recipe["sky_sun"])), 0)
	if recipe.has("sky") and ResourceLoader.exists(recipe["sky"]["horizon"]):
		looks._apply_sky(env, recipe["sky"])
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ssao_enabled = true
	for key: String in looks.BLOOM:
		env.set(key, looks.BLOOM[key])
	env.glow_enabled = true
	env.fog_enabled = true
	for key: String in recipe["env"]:
		var value: Variant = recipe["env"][key]
		env.set(key, Color(value[0], value[1], value[2]) if value is Array else value)
	var grade: Dictionary = recipe["grade"].duplicate()
	for key: String in ["shadows", "highlights"]:
		grade[key] = Color(grade[key][0], grade[key][1], grade[key][2])
	env.adjustment_enabled = true
	env.adjustment_color_correction = looks.build_lut(grade)
	var sun := DirectionalLight3D.new()
	sun.rotation = Vector3(-deg_to_rad(SUN_ELEVATION), azimuth, 0)
	sun.light_energy = recipe["sun_energy"]
	var tint: Array = recipe["sun_color"]
	sun.light_color = Color(tint[0], tint[1], tint[2])
	sun.light_angular_distance = 0.5
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 90.0
	sun.shadow_blur = 0.8
	stage.add_child(sun)
	var world := WorldEnvironment.new()
	world.environment = env
	stage.add_child(world)
	# Bounce off the ground and the houses opposite, which the map's lightmap
	# gives it and a bare stage lacks.
	var bounce := DirectionalLight3D.new()
	bounce.rotation = Vector3(deg_to_rad(38.0), azimuth + PI * 0.9, 0)
	bounce.light_energy = recipe["bounce"]
	bounce.light_color = Color(1.0, 0.82, 0.6)
	bounce.light_specular = 0.0
	stage.add_child(bounce)
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(120, 120)
	plane.material = _material("saf_sand_0")
	if plane.material == null:
		var dirt := StandardMaterial3D.new()
		dirt.albedo_color = Color(0.5, 0.41, 0.3)
		plane.material = dirt
	ground.mesh = plane
	ground.position.y = -0.002
	if OS.get_environment("GROUND") != "0":
		stage.add_child(ground)
	var smooth := OS.get_environment("CAPTURE_AA") != "0"
	if smooth:
		root.msaa_3d = Viewport.MSAA_4X
	return stage
