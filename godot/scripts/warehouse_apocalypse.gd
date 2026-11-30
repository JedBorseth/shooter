extends Node3D
## Apocalyptic atmosphere controller for Warehouse Zombies:
## - drifting ash and cinders across the play space (camera-local volume so
##   every zone gets dense ash for one small particle emitter);
## - occasional distant horizon explosions and sky flashes (visual only, no
##   dynamic sky cubemap redraws);
## - MultiMesh scatter batches for singed office paper, charred rubble chunks,
##   and dead exterior weeds (hundreds of pieces in 3 draw calls, scaled down
##   on Low);
## - night-time material overrides that kill leftover daytime glazing glow,
##   unpowered LED fixture glow (restored when power turns on), daylight
##   BreachSun, and green Field vegetation.

const GraphicsQuality := preload("res://scripts/graphics.gd")
const CONTAINER_RUST := preload("res://materials/warehouse/container_rust.tres")
const WEATHERED_CAP := preload("res://materials/warehouse/weathered_cap_board.tres")
const ASH_SHADER := preload("res://shaders/ash_flake.gdshader")
const HORIZON_FLASH_SHADER := preload("res://shaders/horizon_flash.gdshader")
const FIREBALL_TEX := preload("res://assets/textures/effects/fireball_a.png")
const PAPER_SCENE := "res://assets/props/warehouse_apocalypse/scattered_paper_sheet.gltf"
const CHUNK_SCENE := "res://assets/props/warehouse_apocalypse/charred_debris_chunk.gltf"
const WEED_SCENE := "res://assets/props/warehouse_field/field_weed.gltf"
## Fire-dried versions of the Field's CC0 leaf and grass photos, the leaves
## with crinkle normal maps (tools/warehouse_dead_foliage.py): swapped in for the
## green ones, since multiplying green leaves by brown left them black at
## night. Drawn by DEAD_FOLIAGE_SHADER, which bends each card's normal up so
## a clump doesn't read as a pile of flat grey facets.
const DEAD_FOLIAGE := {
	"weed_plant_02": "res://assets/props/warehouse_field/textures/weed_plant_02_dead",
	"grass_medium_01": "res://assets/props/warehouse_field/textures/grass_medium_01_dead",
	"shrub_sorrel_01": "res://assets/props/warehouse_field/textures/shrub_sorrel_01_dead",
}
const DEAD_FOLIAGE_SHADER := preload("res://shaders/warehouse_dead_foliage.gdshader")
## Pine needles with no dried photo: drained and turned rust brown.
const DEAD_NEEDLES := "pine_sapling_small_twig"

## Horizon flash positions (far beyond the perimeter fence, visual only).
const HORIZON_SITES: Array[Vector3] = [
	Vector3(-155.0, -2.0, -145.0),
	Vector3(20.0, -2.0, -185.0),
	Vector3(165.0, -2.0, -110.0),
	Vector3(180.0, -2.0, 95.0),
	Vector3(-35.0, -2.0, 175.0),
	Vector3(-170.0, -2.0, 45.0),
]

## Paper scatter zones: [x0, x1, z0, z1, y, count].
const PAPER_ZONES: Array = [
	[18.5, 42.5, -24.5, -2.5, 0.0, 56],
	[-15.5, 15.5, -24.5, -2.5, 0.0, 44],
	[-15.5, 42.0, 1.5, 31.0, 0.0, 62],
	[-15.0, 41.0, 34.5, 41.5, -1.25, 22],
]

## Charred rubble chunk clusters: [cx, y, cz, radius, count].
const CHUNK_CLUSTERS: Array = [
	[10.2, 0.0, 2.5, 5.2, 48],
	[14.0, 0.0, 5.0, 4.5, 34],
	[21.5, 0.0, -16.2, 2.6, 20],
	[39.2, 0.0, -17.2, 2.0, 14],
	[-9.5, 0.0, -19.2, 2.6, 20],
	[-15.0, 0.0, -8.5, 3.0, 24],
	[31.0, 0.0, 17.8, 2.6, 18],
	[10.0, -1.25, 38.5, 2.8, 18],
	[-11.0, -1.25, 37.5, 2.6, 16],
	[-8.5, 0.05, -36.0, 3.5, 22],
	[-30.8, 0.05, -31.0, 3.2, 18],
	[-23.5, 0.05, -11.5, 3.0, 18],
]

## Dead exterior weed patches around Docks & Substation Pad: [x0, x1, z0, z1, y, count].
const WEED_PATCHES: Array = [
	[-16.5, 43.0, 41.5, 42.8, -1.25, 36],
	[-16.8, -14.0, 34.0, 42.0, -1.25, 14],
	[38.0, 43.8, 34.0, 42.0, -1.25, 14],
	[17.5, 43.5, -36.5, -27.5, 0.0, 32],
]

var _ash: GPUParticles3D
var _flashes: Array[MeshInstance3D] = []
var _flash_mats: Array[ShaderMaterial] = []
var _flash_state: Array[Dictionary] = []
var _next_flash := 2.8
var _rng := RandomNumberGenerator.new()
var _scatter_batches: Array[MultiMeshInstance3D] = []
var _fixture_led_mats: Array[StandardMaterial3D] = []
var _power_lights: Node
var _last_powered := false
## Dead copies of the Field's foliage materials (_dead_foliage), by original.
var _dead_cache := {}


func _ready() -> void:
	if Engine.is_editor_hint() or DisplayServer.get_name() == "headless":
		set_process(false)
		return
	_rng.seed = 90421
	_apply_night_overrides()
	_build_ash()
	_build_horizon_flashes()
	_build_scatter_batches()

	var settings := get_node_or_null("/root/Settings")
	if settings != null:
		settings.connect(&"changed", _apply_preset.bind(settings))
		_apply_preset(settings)

	_power_lights = get_node_or_null("../PowerLights")


func _process(delta: float) -> void:
	# Track active camera so a single compact ash emitter covers the whole map.
	if _ash != null:
		var cam := get_viewport().get_camera_3d()
		if cam != null:
			var pos := cam.global_position
			_ash.global_position = Vector3(pos.x, maxf(pos.y + 3.2, 4.5), pos.z)

	# Sync high-bay LED fixture panels with Zombies power switch state.
	if _power_lights != null:
		var powered: bool = bool(_power_lights.call("is_powered"))
		if powered != _last_powered:
			_last_powered = powered
			_set_fixture_emissive(powered)

	# Update occasional distant horizon flashes / explosions.
	_update_horizon_flashes(delta)


func _apply_preset(settings: Node) -> void:
	var low: bool = settings.get("graphics_quality") == GraphicsQuality.Preset.LOW
	var med: bool = settings.get("graphics_quality") == GraphicsQuality.Preset.MEDIUM
	if _ash != null:
		_ash.amount_ratio = 0.45 if low else (0.75 if med else 1.0)
	for batch in _scatter_batches:
		if batch.multimesh == null:
			continue
		batch.multimesh.visible_instance_count = (
			ceili(batch.multimesh.instance_count * 0.4) if low else -1
		)
		batch.visibility_range_end = 22.0 if low else (30.0 if med else 42.0)


func _apply_night_overrides() -> void:
	var scene := get_tree().current_scene
	if scene == null:
		scene = get_parent().get_parent()
	if scene == null:
		return

	# Ensure daytime BreachSun never activates on High.
	var breach_sun := scene.get_node_or_null("PhotoPass/Effects/BreachSun") as DirectionalLight3D
	if breach_sun != null:
		breach_sun.remove_from_group(GraphicsQuality.HIGH_ONLY)
		breach_sun.visible = false
		breach_sun.light_energy = 0.0

	# Turn off leftover daytime high-bays in PhotoPass/Lighting (PowerLights takes over
	# when power is thrown; drops 2 overlapping live SpotLight3Ds from the hall).
	for name in ["HighBay09", "HighBay53"]:
		var hb := scene.get_node_or_null("PhotoPass/Lighting/" + name) as SpotLight3D
		if hb != null:
			hb.shadow_enabled = false
			hb.visible = false
			hb.light_energy = 0.0

	# Drop dynamic shadow map on the dangling tube light in Production (saves ~175 shadow draws).
	var dangle := scene.get_node_or_null("PhotoPass/Effects/Dangle22")
	if dangle != null:
		for light_node in dangle.find_children("*", "Light3D", true, false):
			(light_node as Light3D).shadow_enabled = false

	# Override bright blue-white "Daylight glazing" (emissive 5.7) on upper windows.
	var night_glass := StandardMaterial3D.new()
	night_glass.albedo_color = Color(0.05, 0.035, 0.03)
	night_glass.roughness = 0.32
	night_glass.metallic = 0.15
	night_glass.emission_enabled = true
	night_glass.emission = Color(0.18, 0.055, 0.018)
	night_glass.emission_energy_multiplier = 0.35
	var structure := scene.get_node_or_null("PhotoPass/Structure")
	if structure != null:
		for child in structure.get_children():
			if not child.name.begins_with("Window"):
				continue
			for mesh_node in child.find_children("*", "MeshInstance3D", true, false):
				var mi := mesh_node as MeshInstance3D
				if mi.mesh == null:
					continue
				for s in mi.mesh.get_surface_count():
					var mat := mi.mesh.surface_get_material(s)
					if mat != null and mat.resource_name == "Daylight glazing":
						mi.set_surface_override_material(s, night_glass)

	# Override blazing white LED panels on unpowered ceiling fixtures (18.0 -> off until power).
	var lighting := scene.get_node_or_null("PhotoPass/Lighting")
	if lighting != null:
		for fname in ["Fixtures0", "Fixtures1", "Fixtures2"]:
			var mmi := lighting.get_node_or_null(fname) as MultiMeshInstance3D
			if mmi == null or mmi.multimesh == null or mmi.multimesh.mesh == null:
				continue
			var mesh := mmi.multimesh.mesh
			for s in mesh.get_surface_count():
				var mat := mesh.surface_get_material(s) as StandardMaterial3D
				if mat != null and mat.resource_name == "LED panel":
					var copy := mat.duplicate() as StandardMaterial3D
					copy.albedo_color = Color(0.16, 0.15, 0.14)
					copy.emission = Color(0.95, 0.85, 0.72)
					copy.emission_energy_multiplier = 0.0
					mesh.surface_set_material(s, copy)
					_fixture_led_mats.append(copy)

	# Broken hanging high-bays: their LED panels dead (a grey frosted
	# diffuser, unlit), their housings sooted. A black panel inside a clean
	# bright housing, lit from below by the fires, read as a lit white outline
	# floating in the dark; the diffuser takes the fires' light as the rim does.
	var dead_led := StandardMaterial3D.new()
	dead_led.resource_name = "LED panel, dead"
	dead_led.albedo_color = Color(0.3, 0.29, 0.27)
	dead_led.roughness = 0.6
	var sooted := StandardMaterial3D.new()
	sooted.resource_name = "Fixture housing, sooted"
	sooted.albedo_color = Color(0.1, 0.095, 0.09)
	sooted.metallic = 0.35
	sooted.roughness = 0.72
	var apoc_props := get_node_or_null("Props")
	if apoc_props != null:
		for child in apoc_props.get_children():
			if not child.name.begins_with("BrokenFixture"):
				continue
			for mesh_node in child.find_children("*", "MeshInstance3D", true, false):
				var mi := mesh_node as MeshInstance3D
				if mi.mesh == null:
					continue
				# The lightmap was baked with the panel lit (the glTF's
				# emission 18): lit from the probes instead.
				mi.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC
				for s in mi.mesh.get_surface_count():
					var mat := mi.mesh.surface_get_material(s)
					if mat == null:
						continue
					if mat.resource_name == "LED panel":
						mi.set_surface_override_material(s, dead_led)
					elif mat.resource_name == "Fixture housing":
						mi.set_surface_override_material(s, sooted)

	# Tint Field grass/weed/shrub/sapling materials to dead scorched dry-brown tones,
	# and soot-darken the stark white Field guard hut & bright dirt mound.
	var dead_tint := Color(0.32, 0.25, 0.18)
	var soot_tint := Color(0.38, 0.35, 0.32)
	var detail := scene.get_node_or_null("PhotoPass/Detail")
	if detail != null:
		for node in detail.find_children("*", "GeometryInstance3D", true, false):
			var p_lower := str(detail.get_path_to(node)).to_lower()
			if (
				"grass" in p_lower
				or "weed" in p_lower
				or "shrub" in p_lower
				or "sapling" in p_lower
				or "clump" in p_lower
			):
				_tint_foliage_node(node, dead_tint)
			elif "guardhut" in p_lower or "dirtmound" in p_lower:
				_tint_foliage_node(node, soot_tint)
	# Carton stacks left outdoors: deferred, after scripts/warehouse.gd's
	# PropVariation (it runs when the whole map is ready and would put its
	# own tinted board back).
	_weather_outdoor_stacks.call_deferred(scene)
	# The Field's rusted container: rust where containers rust through, not
	# the scan's islands tiled edge to edge (shaders/warehouse_container_rust).
	var container := (
		scene.get_node_or_null(
			"PhotoPass/Detail/FieldRustedContainer/field_container_rust2/field_container_rust"
		)
		as MeshInstance3D
	)
	if container != null and container.mesh != null:
		for s in container.mesh.get_surface_count():
			var mat := container.mesh.surface_get_material(s)
			if mat != null and mat.resource_name == "Faded blue with exposed rust":
				container.set_surface_override_material(s, CONTAINER_RUST)


## Carton stacks left outdoors (the substation pad, the dock apron): their
## clean cap boards (or, on an opened load, the top liner) soaked, sooted and
## ash-dusted, not a plain tan slab.
func _weather_outdoor_stacks(scene: Node) -> void:
	var stock := scene.get_node_or_null("PhotoPass/Stock")
	if stock != null:
		for child in stock.get_children():
			var spot := (child as Node3D).global_position if child is Node3D else Vector3.ZERO
			if not child.name.begins_with("StackSingle") or not _outdoors(spot):
				continue
			for mesh_node in child.find_children("*", "MeshInstance3D", true, false):
				var mi := mesh_node as MeshInstance3D
				if mi.mesh == null:
					continue
				for s in mi.mesh.get_surface_count():
					var mat := mi.mesh.surface_get_material(s)
					# The top liner too: an opened load has no cap board
					# (PropVariation), and its sheets' liner is its top.
					if mat != null and mat.resource_name in ["Cap board", "Kraft liner"]:
						mi.set_surface_override_material(s, WEATHERED_CAP)


## Outside the hall's walls: the Field and substation pad north of it (z
## below -26), the dock apron south of it (a metre down).
static func _outdoors(spot: Vector3) -> bool:
	return spot.z < -26.0 or spot.y < -1.0


func _tint_foliage_node(node: Node, tint: Color) -> void:
	if node is MultiMeshInstance3D:
		var mmi := node as MultiMeshInstance3D
		if mmi.multimesh == null or mmi.multimesh.mesh == null:
			return
		var mesh := mmi.multimesh.mesh
		for s in mesh.get_surface_count():
			var mat := mesh.surface_get_material(s) as StandardMaterial3D
			if mat != null:
				mesh.surface_set_material(s, _dead_foliage(mat, tint))
	elif node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh == null:
			return
		for s in mi.mesh.get_surface_count():
			var mat := mi.get_active_material(s) as StandardMaterial3D
			if mat != null:
				mi.set_surface_override_material(s, _dead_foliage(mat, tint))


## A dead copy of a foliage material: the dried photo and its crinkle where
## there is one, drained
## rust-brown pine needles, else the plain tint. Materials are shared between
## the Field's batches, so each is made once (_dead_cache).
func _dead_foliage(mat: StandardMaterial3D, tint: Color) -> Material:
	if _dead_cache.has(mat):
		return _dead_cache[mat]
	var path := mat.albedo_texture.resource_path if mat.albedo_texture != null else ""
	var dead: Material = null
	for key: String in DEAD_FOLIAGE:
		if key in path or key in mat.resource_name:
			dead = _dead_shader(
				load(DEAD_FOLIAGE[key] + ".png") as Texture2D,
				(
					load(DEAD_FOLIAGE[key] + "_normal.png") as Texture2D
					if ResourceLoader.exists(DEAD_FOLIAGE[key] + "_normal.png")
					else null
				),
				0.0,
				Color(1.0, 1.0, 1.0)
			)
	if dead == null and DEAD_NEEDLES in mat.resource_name and mat.albedo_texture != null:
		dead = _dead_shader(mat.albedo_texture, null, 0.85, Color(0.62, 0.4, 0.22))
	if dead == null:
		var copy := mat.duplicate() as StandardMaterial3D
		copy.albedo_color = copy.albedo_color * tint
		dead = copy
	_dead_cache[mat] = dead
	# A batch sharing a mesh another batch already killed passes its dead copy
	# back in: tint it once, not once per batch.
	_dead_cache[dead] = dead
	return dead


func _dead_shader(
	albedo: Texture2D, normal: Texture2D, drain: float, tint: Color
) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	sm.shader = DEAD_FOLIAGE_SHADER
	sm.set_shader_parameter(&"albedo_tex", albedo)
	sm.set_shader_parameter(&"use_normal_map", normal != null)
	if normal != null:
		sm.set_shader_parameter(&"normal_tex", normal)
	sm.set_shader_parameter(&"drain", drain)
	sm.set_shader_parameter(&"tint", tint)
	return sm


func _set_fixture_emissive(powered: bool) -> void:
	for mat in _fixture_led_mats:
		mat.albedo_color = Color(0.92, 0.94, 0.98) if powered else Color(0.16, 0.15, 0.14)
		mat.emission_energy_multiplier = 4.5 if powered else 0.0


func _build_ash() -> void:
	var p := GPUParticles3D.new()
	p.name = "FallingAsh"
	p.amount = 120
	p.lifetime = 6.5
	p.preprocess = 6.5
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.visibility_aabb = AABB(Vector3(-18.0, -10.0, -18.0), Vector3(36.0, 14.0, 36.0))
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = Vector3(13.0, 3.2, 13.0)
	pm.direction = Vector3(0.35, -1.0, 0.18)
	pm.spread = 28.0
	pm.initial_velocity_min = 0.45
	pm.initial_velocity_max = 1.15
	pm.gravity = Vector3(0.12, -0.18, 0.05)
	pm.scale_min = 0.018
	pm.scale_max = 0.042
	var grad := Gradient.new()
	grad.offsets = PackedFloat32Array([0.0, 0.12, 0.82, 1.0])
	grad.colors = PackedColorArray(
		[
			Color(1.0, 1.0, 1.0, 0.0),
			Color(1.0, 1.0, 1.0, 0.8),
			Color(1.0, 1.0, 1.0, 0.72),
			Color(1.0, 1.0, 1.0, 0.0),
		]
	)
	var gtex := GradientTexture1D.new()
	gtex.gradient = grad
	pm.color_ramp = gtex
	p.process_material = pm
	var quad := QuadMesh.new()
	quad.size = Vector2(1.0, 1.0)
	var mat := ShaderMaterial.new()
	mat.shader = ASH_SHADER
	quad.material = mat
	p.draw_pass_1 = quad
	p.add_to_group(GraphicsQuality.AMBIENT_PUFFS)
	add_child(p)
	_ash = p


func _build_horizon_flashes() -> void:
	for i in HORIZON_SITES.size():
		var mi := MeshInstance3D.new()
		mi.name = "HorizonFlash%d" % i
		mi.position = HORIZON_SITES[i]
		var quad := QuadMesh.new()
		quad.size = Vector2(46.0, 32.0)
		var mat := ShaderMaterial.new()
		mat.shader = HORIZON_FLASH_SHADER
		mat.set_shader_parameter(&"fireball_tex", FIREBALL_TEX)
		mat.set_shader_parameter(&"intensity", 0.0)
		mat.set_shader_parameter(&"progress", 0.0)
		quad.material = mat
		mi.mesh = quad
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.visible = false
		add_child(mi)
		_flashes.append(mi)
		_flash_mats.append(mat)
		_flash_state.append({"age": -1.0, "dur": 1.6, "peak": 1.0})


func _update_horizon_flashes(delta: float) -> void:
	_next_flash -= delta
	if _next_flash <= 0.0:
		var idx := _rng.randi_range(0, _flashes.size() - 1)
		_flash_state[idx]["age"] = 0.0
		_flash_state[idx]["dur"] = _rng.randf_range(1.2, 2.4)
		_flash_state[idx]["peak"] = _rng.randf_range(0.75, 1.55)
		_flashes[idx].visible = true
		_next_flash = _rng.randf_range(4.5, 11.0)

	for i in _flashes.size():
		var st: Dictionary = _flash_state[i]
		var age: float = st["age"]
		if age < 0.0:
			continue
		age += delta
		var dur: float = st["dur"]
		if age >= dur:
			st["age"] = -1.0
			_flashes[i].visible = false
			continue
		st["age"] = age
		var t := age / dur
		# Fast bright ignition spike followed by slow smoky afterglow decay.
		var env := (t / 0.12) if t < 0.12 else pow(maxf(0.0, 1.0 - (t - 0.12) / 0.88), 2.1)
		_flash_mats[i].set_shader_parameter(&"intensity", env * float(st["peak"]))
		_flash_mats[i].set_shader_parameter(&"progress", t)


func _build_scatter_batches() -> void:
	# 1. Scattered singed office papers (1 draw call).
	var paper_xforms: Array[Transform3D] = []
	for z in PAPER_ZONES:
		var x0: float = z[0]
		var x1: float = z[1]
		var z0: float = z[2]
		var z1: float = z[3]
		var y: float = z[4]
		var count: int = z[5]
		for i in count:
			var px := _rng.randf_range(x0, x1)
			var pz := _rng.randf_range(z0, z1)
			var yaw := _rng.randf_range(0.0, TAU)
			var sc := _rng.randf_range(0.85, 1.35)
			var basis := Basis(Vector3.UP, yaw).scaled(Vector3(sc, 1.0, sc))
			paper_xforms.append(Transform3D(basis, Vector3(px, y + 0.004, pz)))
	_make_scatter_batch("ScatteredPapers", PAPER_SCENE, paper_xforms, Color.WHITE)

	# 2. Charred wood/rubble debris chunks around fires & breach (1 draw call).
	var chunk_xforms: Array[Transform3D] = []
	for cl in CHUNK_CLUSTERS:
		var cx: float = cl[0]
		var cy: float = cl[1]
		var cz: float = cl[2]
		var rad: float = cl[3]
		var count: int = cl[4]
		for i in count:
			var ang := _rng.randf_range(0.0, TAU)
			var dist := rad * sqrt(_rng.randf())
			var px := cx + cos(ang) * dist
			var pz := cz + sin(ang) * dist
			var rot := Basis.from_euler(
				Vector3(
					_rng.randf_range(-0.2, 0.2),
					_rng.randf_range(0.0, TAU),
					_rng.randf_range(-0.2, 0.2)
				)
			)
			var sx := _rng.randf_range(0.65, 1.65)
			var sy := _rng.randf_range(0.55, 1.35)
			var sz := _rng.randf_range(0.65, 1.5)
			chunk_xforms.append(Transform3D(rot.scaled(Vector3(sx, sy, sz)), Vector3(px, cy, pz)))
	_make_scatter_batch("CharredDebrisScatter", CHUNK_SCENE, chunk_xforms, Color.WHITE)

	# 3. Dead exterior weeds around Docks & Substation Pad (1 draw call).
	var weed_xforms: Array[Transform3D] = []
	for wp in WEED_PATCHES:
		var x0: float = wp[0]
		var x1: float = wp[1]
		var z0: float = wp[2]
		var z1: float = wp[3]
		var y: float = wp[4]
		var count: int = wp[5]
		for i in count:
			var px := _rng.randf_range(x0, x1)
			var pz := _rng.randf_range(z0, z1)
			var yaw := _rng.randf_range(0.0, TAU)
			var sc := _rng.randf_range(0.65, 1.25)
			var basis := Basis(Vector3.UP, yaw).scaled(Vector3.ONE * sc)
			weed_xforms.append(Transform3D(basis, Vector3(px, y, pz)))
	_make_scatter_batch("DeadWeedsScatter", WEED_SCENE, weed_xforms, Color(0.28, 0.22, 0.15))


func _make_scatter_batch(
	batch_name: String, scene_path: String, xforms: Array[Transform3D], tint: Color
) -> void:
	if xforms.is_empty() or not ResourceLoader.exists(scene_path):
		return
	var packed := load(scene_path) as PackedScene
	if packed == null:
		return
	var inst := packed.instantiate()
	var found := inst.find_children("*", "MeshInstance3D", true, false)
	var src_mesh: Mesh = null
	if not found.is_empty():
		src_mesh = (found[0] as MeshInstance3D).mesh
	inst.free()
	if src_mesh == null:
		return
	var mesh := src_mesh.duplicate() as Mesh
	if tint != Color.WHITE:
		for s in mesh.get_surface_count():
			var mat := mesh.surface_get_material(s) as StandardMaterial3D
			if mat != null:
				mesh.surface_set_material(s, _dead_foliage(mat, tint))
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	# Shuffle so cutting instance count on Low keeps uniform map coverage.
	for i in range(xforms.size() - 1, 0, -1):
		var j := _rng.randi_range(0, i)
		var tmp := xforms[i]
		xforms[i] = xforms[j]
		xforms[j] = tmp
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i])
	var mmi := MultiMeshInstance3D.new()
	mmi.name = batch_name
	mmi.multimesh = mm
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mmi.visibility_range_end = 42.0
	mmi.visibility_range_end_margin = 6.0
	mmi.visibility_range_fade_mode = GeometryInstance3D.VISIBILITY_RANGE_FADE_SELF
	add_child(mmi)
	_scatter_batches.append(mmi)
