class_name Rain
extends Node3D
## The rain over a map: falling drops near and far, splashes where they land,
## and drips from every roof edge (docs/art-direction.md "Rain").
##
## Everything here is drawn by the graphics card from a clock: each layer is
## one mesh of empty vertices whose shader places every drop, so a frame costs
## the processor a few parameters and no node, particle, or readback. What the
## map keeps dry comes from one image of it seen from above
## (tools/bake_rain_cover.py), which the world shaders read too: no drop falls,
## lands, or wets a floor under a roof.
##
## It is only for the eye. Nothing here touches the match, and the dedicated
## server frees it (scripts/breakwater.gd `prepare_server`).

const GraphicsQuality := preload("res://scripts/graphics.gd")
const Looks := preload("res://scripts/looks.gd")

const FALL := preload("res://shaders/rain_fall.gdshader")
const SHEET := preload("res://shaders/rain_sheet.gdshader")
const SPLASH := preload("res://shaders/rain_splash.gdshader")
const DRIP := preload("res://shaders/rain_drip.gdshader")
const WATER := preload("res://shaders/rain_water.gdshader")
const EVENT := preload("res://shaders/rain_event.gdshader")
const RIPPLES := preload("res://assets/textures/rain/ripples.png")

## How much of each layer the presets draw, Low to High: near drops, far
## cards, splashes, and the share of the drip points.
const DROPS: Array[int] = [4000, 8000, 12000]
const SHEETS: Array[int] = [300, 620, 900]
const SPLASHES: Array[int] = [260, 900, 1500]
const DRIPS: Array[float] = [0.0, 1.0, 1.0]

## The wind: its mean push (m/s, x and z) and how far gusts swing it. A wet
## onshore breeze off the sea to the north, never strong enough to hide a lane.
const WIND := Vector2(0.9, 1.7)
const GUST := 0.75
## The wind's carry wraps here: every box the drops wrap in divides it.
const WRAP := 48.0
## The eye's speed leans the rain; faster than this (m/s) is a cut or a
## respawn, not running.
const FASTEST_EYE := 16.0
## What rain does to a prop's material: how much darker, and the roughness it
## keeps.
const PROP_DARKER := 0.2
const PROP_GLOSS := 0.5
## Splashes from boots and bullets drawn at once (SLOTS in rain_event.gdshader),
## and how long the longest lasts, in seconds.
const SLOTS := 16
const EVENT_LIFE := 1.3
## Metres between a runner's wet footfalls, and the slowest pace (m/s) that
## throws water up.
const STRIDE := 1.25
const WADE_SPEED := 1.2
## Soldiers whose shoulders the rain lands on at once (BODIES in
## rain_splash.gdshader), and how near the eye they must be, in metres.
const BODIES := 8
const BODY_REACH := 24.0
## How far out `under_cover` listens for open sky, in metres.
const EAR_REACH := 2.0

## The map in play seen from above, for the static questions below.
static var _heights := PackedByteArray()
static var _tops := PackedByteArray()
static var _size := Vector2i.ZERO
static var _area := Rect2()
static var _water := PackedFloat32Array()

@export var map: RainMap

var _cover_texture: ImageTexture
var _top_texture: ImageTexture
var _fall: MeshInstance3D
var _sheet: MeshInstance3D
var _splash: MeshInstance3D
var _drip: MeshInstance3D
var _event: MeshInstance3D
var _events := PackedVector4Array()
var _sizes := PackedFloat32Array()
var _next_event := 0
var _last_event := -INF
var _bodies_shown := false
## Where each player was, and how far each has walked since the last footfall:
## node -> [position, metres].
var _walks: Dictionary = {}
var _settings: Node
var _preset := -1
var _carry := Vector2.ZERO
var _clock := 0.0
var _last_eye := Vector3.INF
var _eye_velocity := Vector3.ZERO


## How sheltered a point is: 0 under open sky, 1 well under a roof, between
## near a doorway or an eave. For the listener's ears (rain on a roof against
## rain in the open) and for what forms on the lens. 0 on a dry map; a few
## array reads.
static func under_cover(at: Vector3) -> float:
	if _heights.is_empty():
		return 0.0
	var sheltered := 0.0
	for offset: Vector2 in [Vector2.ZERO, Vector2.UP, Vector2.DOWN, Vector2.LEFT, Vector2.RIGHT]:
		var spot := Vector2(at.x, at.z) + offset * EAR_REACH
		sheltered += 0.2 if cover_height(spot) > at.y + 0.3 else 0.0
	return sheltered


## True while a map with rain is loaded.
static func is_raining() -> bool:
	return not _heights.is_empty()


## The height of what shelters the ground at `spot` (x, z): the ground's own
## height in the open.
static func cover_height(spot: Vector2) -> float:
	return _read(spot, 0, -1000.0)


## How much water lies at `spot` (x, z): 0 none, 0.5 the edge of a puddle.
static func pool_depth(spot: Vector2) -> float:
	return _read(spot, 2, 0.0)


## Whether something at `at` stands in water: a puddle under open sky, or a
## flooded crater.
static func in_water(at: Vector3) -> bool:
	var spot := Vector2(at.x, at.z)
	for i in range(0, _water.size(), 4):
		var middle := Vector2(_water[i], _water[i + 2])
		if absf(at.y - _water[i + 1]) < 0.4 and middle.distance_to(spot) < _water[i + 3] * 0.8:
			return true
	return pool_depth(spot) > 0.5 and absf(cover_height(spot) - at.y) < 0.25


## The height of the water that `in_water` found at `at`.
static func water_level(at: Vector3) -> float:
	var spot := Vector2(at.x, at.z)
	for i in range(0, _water.size(), 4):
		if Vector2(_water[i], _water[i + 2]).distance_to(spot) < _water[i + 3] * 0.8:
			return _water[i + 1]
	return cover_height(spot)


static func _read(spot: Vector2, byte: int, outside: float) -> float:
	var texel := Vector2i(((spot - _area.position) / _area.size * Vector2(_size)).floor())
	if texel.x < 0 or texel.y < 0 or texel.x >= _size.x or texel.y >= _size.y:
		return outside
	return _heights.decode_half((texel.y * _size.x + texel.x) * 4 + byte)


func _ready() -> void:
	add_to_group(&"rain")
	_load_map()
	if DisplayServer.get_name() == "headless":
		set_process(false)
		return
	add_to_group(&"struck")
	_events.resize(SLOTS)
	_events.fill(Vector4(0.0, 0.0, 0.0, -100.0))
	_sizes.resize(SLOTS)
	_fall = _layer("Fall", FALL)
	_sheet = _layer("Sheet", SHEET)
	_splash = _layer("Splash", SPLASH)
	_drip = _layer("Drip", DRIP)
	_event = _layer("Event", EVENT)
	_event.mesh = _quads(SLOTS * 2)
	_event.visible = false
	_fill_craters()
	_soak_props()
	_material(_splash).set_shader_parameter(&"rain_top", _top_texture)
	_material(_drip).set_shader_parameter(&"points", _drip_points())
	# By path: a test that names this class compiles before the autoloads exist.
	_settings = get_node(^"/root/Settings")
	_settings.connect(&"changed", _follow_preset)
	_follow_preset()


func _layer(title: String, shader: Shader) -> MeshInstance3D:
	var node := MeshInstance3D.new()
	var material := ShaderMaterial.new()
	material.shader = shader
	node.name = title
	node.material_override = material
	node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	node.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	# The shader puts the drops round the eye: never culled.
	node.custom_aabb = AABB(Vector3.ONE * -400.0, Vector3.ONE * 800.0)
	add_child(node)
	return node


func _exit_tree() -> void:
	# A dry map may load next: its static questions must not answer for this one.
	_heights = PackedByteArray()
	_tops = PackedByteArray()
	_water = PackedFloat32Array()


func _load_map() -> void:
	var folder := map.resource_path.get_base_dir()
	var cover := load(folder.path_join("rain_cover.png")) as Image
	var top := load(folder.path_join("rain_top.png")) as Image
	_size = cover.get_size()
	_area = map.area
	_heights = cover.get_data()
	_tops = top.get_data()
	_water = map.water
	# The PNGs' bytes are half floats: two a texel for the cover, one for the top.
	_cover_texture = ImageTexture.create_from_image(
		Image.create_from_data(_size.x, _size.y, false, Image.FORMAT_RGH, _heights)
	)
	_top_texture = ImageTexture.create_from_image(
		Image.create_from_data(_size.x, _size.y, false, Image.FORMAT_RH, _tops)
	)
	RenderingServer.global_shader_parameter_set(&"rain_cover", _cover_texture)
	RenderingServer.global_shader_parameter_set(&"rain_ripples", RIPPLES)
	RenderingServer.global_shader_parameter_set(
		&"rain_bounds",
		Vector4(_area.position.x, _area.position.y, 1.0 / _area.size.x, 1.0 / _area.size.y)
	)
	var scene := owner.scene_file_path if owner != null else ""
	RenderingServer.global_shader_parameter_set(&"rain_light", Looks.rain_light_for(scene))


## The drip points as a texture the shader reads by index.
func _drip_points() -> ImageTexture:
	var count := map.drips.size() / 5
	var texels := PackedFloat32Array()
	var wide := 64
	texels.resize(ceili(count / float(wide)) * wide * 4)
	for i in count:
		for k in 3:
			texels[i * 4 + k] = map.drips[i * 5 + k]
		texels[i * 4 + 3] = floorf(map.drips[i * 5 + 3] * 100.0) + minf(map.drips[i * 5 + 4], 0.99)
	return ImageTexture.create_from_image(
		Image.create_from_data(
			wide, texels.size() / 4 / wide, false, Image.FORMAT_RGBAF, texels.to_byte_array()
		)
	)


## The water standing in the map's craters: one mesh of level squares, which
## the shader trims to where the ground lies under them.
func _fill_craters() -> void:
	if map.water.is_empty():
		return
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	tool.set_normal(Vector3.UP)
	for i in range(0, map.water.size(), 4):
		var middle := Vector3(map.water[i], map.water[i + 1], map.water[i + 2])
		var r := map.water[i + 3]
		for corner: Vector2 in [
			Vector2(-r, -r),
			Vector2(r, -r),
			Vector2(r, r),
			Vector2(-r, -r),
			Vector2(r, r),
			Vector2(-r, r),
		]:
			tool.add_vertex(middle + Vector3(corner.x, 0.0, corner.y))
	var water := MeshInstance3D.new()
	water.name = "Water"
	water.mesh = tool.commit()
	var material := ShaderMaterial.new()
	material.shader = WATER
	water.material_override = material
	water.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	water.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	add_child(water)


## Props and crates have the engine's own material, not the world shader's:
## those that stand in the open get a darker, glossier copy of it, one for
## each material however many props share it.
func _soak_props() -> void:
	var soaked: Dictionary = {}
	for path: String in ["Props", "Dressing", "SiteCrates"]:
		var parent := get_node_or_null("../" + path)
		if parent == null:
			continue
		for node: Node in parent.find_children("*", "MeshInstance3D", true, false):
			var prop := node as MeshInstance3D
			var middle := prop.global_transform * prop.get_aabb().get_center()
			if prop.mesh == null or cover_height(Vector2(middle.x, middle.z)) > middle.y + 1.0:
				continue
			for i in prop.mesh.get_surface_count():
				var dry := prop.get_active_material(i) as BaseMaterial3D
				if dry == null or dry.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA:
					continue
				if not soaked.has(dry):
					var wet := dry.duplicate() as BaseMaterial3D
					wet.albedo_color = dry.albedo_color.darkened(PROP_DARKER)
					wet.roughness = dry.roughness * PROP_GLOSS
					soaked[dry] = wet
				prop.set_surface_override_material(i, soaked[dry])


## Hands the splash shader the heads of the soldiers near the eye who stand
## under open sky.
func _land_on_soldiers(eye: Vector3) -> void:
	var heads := PackedVector4Array()
	for node: Node in get_tree().get_nodes_in_group(&"soldiers"):
		var rig := node as Node3D
		if heads.size() >= BODIES or rig == null or not rig.is_visible_in_tree():
			continue
		if rig.global_position.distance_to(eye) > BODY_REACH:
			continue
		var head := _head_of(rig)
		if cover_height(Vector2(head.x, head.z)) <= head.y:
			heads.append(Vector4(head.x, head.y, head.z, 1.0))
	if heads.is_empty() and not _bodies_shown:
		return
	_bodies_shown = not heads.is_empty()
	heads.resize(BODIES)
	_material(_splash).set_shader_parameter(&"bodies", heads)


func _head_of(rig: Node3D) -> Vector3:
	if not rig.has_meta(&"rain_head"):
		var skeletons := rig.find_children("*", "Skeleton3D", true, false)
		var bone := -1
		if not skeletons.is_empty():
			for i in (skeletons[0] as Skeleton3D).get_bone_count():
				if (skeletons[0] as Skeleton3D).get_bone_name(i).to_lower().ends_with("head"):
					bone = i
					break
		rig.set_meta(&"rain_head", [skeletons[0] if bone >= 0 else null, bone])
	var found: Array = rig.get_meta(&"rain_head")
	if not is_instance_valid(found[0]):
		return rig.global_position + Vector3.UP * 1.6
	var skeleton := found[0] as Skeleton3D
	return (skeleton.global_transform * skeleton.get_bone_global_pose(found[1])).origin


## Water thrown up at `at`: 1 for a rifle round or a running boot.
func splash(at: Vector3, size := 1.0) -> void:
	_events[_next_event] = Vector4(at.x, at.y, at.z, _clock)
	_sizes[_next_event] = size
	_next_event = (_next_event + 1) % SLOTS
	_last_event = _clock
	_event.visible = true
	_material(_event).set_shader_parameter(&"events", _events)
	_material(_event).set_shader_parameter(&"sizes", _sizes)


## A round has struck the map (the `struck` group, rust/game/src/effects.rs).
func struck(at: Vector3, _normal: Vector3) -> void:
	if in_water(at):
		splash(Vector3(at.x, water_level(at), at.z), 1.0)


## Boots in the water: whoever walks through it splashes at every stride.
func _wade() -> void:
	for group: StringName in [&"players", &"soldiers"]:
		for node: Node in get_tree().get_nodes_in_group(group):
			var body := node as Node3D
			if body == null or not body.is_visible_in_tree():
				continue
			var at := body.global_position
			var walk: Array = _walks.get(body.get_instance_id(), [at, 0.0])
			var step := at - (walk[0] as Vector3)
			var pace := Vector2(step.x, step.z).length()
			var fast := pace > WADE_SPEED * get_process_delta_time() and pace < 1.0
			var walked: float = walk[1] + (pace if fast else 0.0)
			if walked > STRIDE:
				walked = 0.0
				if in_water(at):
					var side := Vector3(step.z, 0.0, -step.x).normalized() * 0.12
					side *= -1.0 if randf() < 0.5 else 1.0
					var foot := at + side
					splash(Vector3(foot.x, water_level(at), foot.z), 0.55)
			_walks[body.get_instance_id()] = [at, walked]


func _follow_preset() -> void:
	var preset := clampi(int(_settings.get(&"graphics_quality")), 0, DROPS.size() - 1)
	if preset == _preset:
		return
	_preset = preset
	_fall.mesh = _quads(DROPS[preset])
	_sheet.mesh = _quads(SHEETS[preset])
	_splash.mesh = _quads(SPLASHES[preset])
	_drip.mesh = _quads(int(map.drips.size() / 5 * DRIPS[preset]) * 2)


## A mesh of `count` quads of empty vertices: the shaders place them by index.
static func _quads(count: int) -> ArrayMesh:
	if count <= 0:
		return null
	var points := PackedVector3Array()
	points.resize(count * 6)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh


static func _material(node: MeshInstance3D) -> ShaderMaterial:
	return node.material_override as ShaderMaterial


func _process(delta: float) -> void:
	_blow(delta)
	if _event.visible:
		_material(_event).set_shader_parameter(&"clock", _clock)
		_event.visible = _clock - _last_event < EVENT_LIFE
	_wade()
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var eye := camera.global_position
	var velocity := (eye - _last_eye) / maxf(delta, 0.001)
	_last_eye = eye
	if velocity.length() > FASTEST_EYE:
		velocity = Vector3.ZERO
	_eye_velocity = _eye_velocity.lerp(velocity, 1.0 - exp(-delta * 12.0))
	_material(_fall).set_shader_parameter(&"eye_velocity", _eye_velocity)
	_land_on_soldiers(eye)


## Moves the wind on: a steady breeze with slow gusts over it, the same for
## everything that reads `world_wind`.
func _blow(delta: float) -> void:
	_clock += delta
	var gust := (
		sin(_clock * 0.37) * 0.5 + sin(_clock * 0.83 + 1.3) * 0.3 + sin(_clock * 1.9 + 4.0) * 0.2
	)
	var push := (WIND * (1.0 + GUST * gust)).rotated(sin(_clock * 0.21) * 0.25)
	_carry = (_carry + push * delta).posmod(WRAP)
	RenderingServer.global_shader_parameter_set(
		&"world_wind", Vector4(push.x, push.y, _carry.x, _carry.y)
	)
