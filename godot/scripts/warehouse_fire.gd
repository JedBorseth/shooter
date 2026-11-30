extends Node3D
## A burning apocalyptic fire for Warehouse: upright flipbook flames
## (`shaders/map_fire_flame.gdshader`), a rising column of the smoke grenade's
## Blender-rendered six-way billows lit by the fire under it
## (`shaders/warehouse_plume.gdshader`, as the roof breach's plume), drifting
## embers (`shaders/spark.gdshader`), an optional High-only heat shimmer
## (`shaders/heat_haze.gdshader`), and a shadowless flickering warm OmniLight3D.
##
## Preset kinds: "barrel", "debris", "vehicle", "roof_breach", "distant".
## Everything is cosmetic and scales down on Low/Medium via GraphicsQuality.

const GraphicsQuality := preload("res://scripts/graphics.gd")
const FLAME_SHADER := preload("res://shaders/map_fire_flame.gdshader")
const PLUME_SHADER := preload("res://shaders/warehouse_plume.gdshader")
const CLOUD_A := preload("res://assets/textures/effects/smoke_cloud_a.png")
const CLOUD_B := preload("res://assets/textures/effects/smoke_cloud_b.png")
const SPARK_SHADER := preload("res://shaders/spark.gdshader")
const HEAT_SHADER := preload("res://shaders/heat_haze.gdshader")
const FLAME_TEX := preload("res://assets/textures/zombies/flame_apocalypse_8x4.png")

## Preset specs: flame footprint, sizes, counts, smoke height, light params.
const SPECS := {
	"barrel":
	{
		"box": Vector3(0.16, 0.04, 0.16),
		"flame_count": 5,
		"flame_size": Vector2(0.68, 1.38),
		"flame_scale": Vector2(0.9, 1.32),
		"smoke_count": 3,
		"smoke_rise": 0.9,
		"smoke_life": 4.6,
		"smoke_size": Vector2(0.48, 1.45),
		"smoke_opacity": 0.66,
		"ember_count": 5,
		"light_energy": 3.8,
		"light_range": 9.5,
		"light_y": 0.7,
		"heat": false,
	},
	"debris":
	{
		"box": Vector3(0.65, 0.08, 0.55),
		"flame_count": 7,
		"flame_size": Vector2(0.98, 1.88),
		"flame_scale": Vector2(0.9, 1.42),
		"smoke_count": 4,
		"smoke_rise": 1.15,
		"smoke_life": 5.6,
		"smoke_size": Vector2(0.72, 2.05),
		"smoke_opacity": 0.72,
		"ember_count": 6,
		"light_energy": 4.8,
		"light_range": 12.0,
		"light_y": 0.95,
		"heat": true,
	},
	"vehicle":
	{
		"box": Vector3(0.95, 0.12, 0.55),
		"flame_count": 8,
		"flame_size": Vector2(1.18, 2.28),
		"flame_scale": Vector2(0.94, 1.45),
		"smoke_count": 5,
		"smoke_rise": 1.4,
		"smoke_life": 6.8,
		"smoke_size": Vector2(0.95, 2.85),
		"smoke_opacity": 0.8,
		"ember_count": 7,
		"light_energy": 5.6,
		"light_range": 14.0,
		"light_y": 1.2,
		"heat": true,
	},
	"roof_breach":
	# Along the breach's torn rim (the node's x runs along the edge): set
	# back on the deck, the deck cut every flame off in a straight line
	{
		# seen from the floor below.
		"box": Vector3(1.6, 0.1, 0.25),
		"flame_count": 8,
		"flame_size": Vector2(1.28, 2.52),
		"flame_scale": Vector2(0.94, 1.48),
		"smoke_count": 5,
		"smoke_rise": 1.65,
		"smoke_life": 6.2,
		"smoke_size": Vector2(1.05, 3.0),
		"smoke_opacity": 0.76,
		"ember_count": 6,
		"light_energy": 5.0,
		"light_range": 13.0,
		"light_y": 0.9,
		"heat": true,
	},
	"distant":
	{
		"box": Vector3(3.2, 0.2, 1.6),
		# Many smaller flames along a burning wreck, not four big cards: at
		# 60 to 80 m four cards merged into one white blob.
		"flame_count": 10,
		"flame_size": Vector2(1.5, 3.2),
		"flame_scale": Vector2(0.9, 1.45),
		"smoke_count": 3,
		"smoke_rise": 2.3,
		"smoke_life": 9.5,
		"smoke_size": Vector2(2.0, 5.4),
		"smoke_opacity": 0.78,
		"ember_count": 0,
		"light_energy": 0.0,
		"light_range": 1.0,
		"light_y": 1.5,
		"heat": false,
	},
}

## Flame brightness for the far fires beyond the fence (near ones use 3.6).
const DISTANT_FLAME_ENERGY := 1.4
## How far a live fire light reaches below High, of its full range.
const MEDIUM_REACH := 0.6
## Barrels keep High's reach on every preset. Their light is short already
## (9.5 m), they burn where the fighting is (the start room, the pad, the
## hall), and cut to 60% (5.7 m) a zombie six metres off the start room's
## barrel stood black on Medium, only its eyes lit, while High lit its face.
const BARREL_REACH := 0.9
## How far it reaches on High: the haze's glow round each fire
## (scripts/warehouse_atmosphere.gd) and its baked light carry the far edge.
const HIGH_REACH := 0.9

static var _flame_mat: ShaderMaterial
static var _ember_mat: ShaderMaterial
static var _heat_mat: ShaderMaterial
static var _noise_tex: NoiseTexture2D

@export var kind := "barrel"
@export var use_light := true
@export var light_energy_scale := 1.0
@export var keep_light_on_low := true

var _light: OmniLight3D
var _flames: GPUParticles3D
var _base_energy := 0.0
var _base_range := 1.0
var _phase := 0.0
var _flicker := 0.5
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	if DisplayServer.get_name() == "headless":
		set_process(false)
		return
	_ensure_shared_materials()
	var spec: Dictionary = SPECS.get(kind, SPECS["barrel"])
	_rng.seed = hash(get_path())
	_phase = _rng.randf_range(0.0, TAU * 10.0)

	_add_flames(spec)
	_add_smoke(spec)
	if use_light and int(spec["ember_count"]) > 0:
		_add_embers(spec)
	if bool(spec["heat"]):
		_add_heat_haze(spec)
	if use_light and float(spec["light_energy"]) > 0.01:
		_add_light(spec)
	else:
		set_process(false)

	var settings := get_node_or_null("/root/Settings")
	if settings != null:
		settings.connect(&"changed", _apply_preset.bind(settings))
		_apply_preset(settings)


func _process(delta: float) -> void:
	if _light == null or not _light.visible:
		return
	_phase += delta
	_flicker = lerpf(_flicker, _rng.randf(), clampf(delta * 14.0, 0.0, 1.0))
	var wobble := (
		0.82 + 0.11 * sin(_phase * 11.3) + 0.07 * sin(_phase * 23.7 + 1.1) + 0.14 * (_flicker - 0.5)
	)
	_light.light_energy = _base_energy * wobble


func _apply_preset(settings: Node) -> void:
	var preset: int = settings.get("graphics_quality")
	if _light != null:
		var show_light := keep_light_on_low or preset != GraphicsQuality.Preset.LOW
		_light.visible = show_light
		# Below High the live light reaches 60% as far, on High 90%. With its
		# steep falloff the outer part carried only a few percent of its
		# light, and on the GTX 1060 a fire's reach is what its clustered
		# lighting costs (the catwalk view lies inside three of them).
		var reach := MEDIUM_REACH
		if preset == GraphicsQuality.Preset.HIGH:
			reach = HIGH_REACH
		elif kind == "barrel":
			reach = BARREL_REACH
		_light.omni_range = _base_range * reach
	if _flames != null:
		_flames.amount_ratio = 0.65 if preset == GraphicsQuality.Preset.LOW else 1.0


func _add_flames(spec: Dictionary) -> void:
	var p := GPUParticles3D.new()
	p.name = "Flames"
	p.amount = int(spec["flame_count"])
	p.lifetime = 0.85
	p.preprocess = 1.8
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var fsize: Vector2 = spec["flame_size"]
	var extent := maxf(fsize.x, fsize.y) * 2.0 + 1.5
	p.visibility_aabb = AABB(
		Vector3(-extent, -0.5, -extent), Vector3(extent * 2.0, extent * 2.5, extent * 2.0)
	)
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = spec["box"]
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 10.0
	pm.initial_velocity_min = 0.15
	pm.initial_velocity_max = 0.45
	pm.gravity = Vector3(0.08, 0.35, 0.04)
	var fscale: Vector2 = spec["flame_scale"]
	pm.scale_min = fscale.x
	pm.scale_max = fscale.y
	var curve := Curve.new()
	curve.add_point(Vector2(0.0, 0.65))
	curve.add_point(Vector2(0.35, 1.0))
	curve.add_point(Vector2(1.0, 0.35))
	var ctex := CurveTexture.new()
	ctex.curve = curve
	pm.scale_curve = ctex
	var grad := Gradient.new()
	grad.offsets = PackedFloat32Array([0.0, 0.18, 0.72, 1.0])
	grad.colors = PackedColorArray(
		[
			Color(1.0, 0.9, 0.7, 0.0),
			Color(1.0, 0.82, 0.55, 1.0),
			Color(1.0, 0.52, 0.22, 0.85),
			Color(0.8, 0.22, 0.05, 0.0),
		]
	)
	var gtex := GradientTexture1D.new()
	gtex.gradient = grad
	pm.color_ramp = gtex
	p.process_material = pm
	var quad := QuadMesh.new()
	quad.size = fsize
	quad.material = _flame_mat
	if kind == "distant":
		# Seen from 60 m and more the flames are small on screen and bloom
		# together: dimmer, so they stay orange instead of clipping white.
		var far := _flame_mat.duplicate() as ShaderMaterial
		far.set_shader_parameter(&"energy", DISTANT_FLAME_ENERGY)
		quad.material = far
	p.draw_pass_1 = quad
	p.visibility_range_end = 280.0 if kind == "distant" else 52.0
	p.visibility_range_end_margin = 20.0 if kind == "distant" else 6.0
	if kind == "distant":
		p.add_to_group(GraphicsQuality.AMBIENT_PUFFS)
	add_child(p)
	_flames = p


func _add_smoke(spec: Dictionary) -> void:
	var p := GPUParticles3D.new()
	p.name = "Smoke"
	p.position = Vector3(0.0, (spec["flame_size"] as Vector2).y * 0.45, 0.0)
	p.amount = int(spec["smoke_count"])
	var life: float = spec["smoke_life"]
	p.lifetime = life
	p.preprocess = life
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var srange: Vector2 = spec["smoke_size"]
	var rise: float = spec["smoke_rise"]
	var h := rise * life * 0.95 + srange.y
	var w := srange.y * 2.4 + 2.0
	p.visibility_aabb = AABB(Vector3(-w, -1.0, -w), Vector3(w * 2.0, h + 2.0, w * 2.0))
	var pm := ParticleProcessMaterial.new()
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = (spec["box"] as Vector3) * 0.7
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 11.0
	pm.initial_velocity_min = rise * 0.8
	pm.initial_velocity_max = rise * 1.2
	pm.gravity = Vector3(0.14, 0.08, 0.06)
	pm.damping_min = rise * 0.05
	pm.damping_max = rise * 0.08
	pm.angle_min = -180.0
	pm.angle_max = 180.0
	pm.angular_velocity_min = -14.0
	pm.angular_velocity_max = 14.0
	pm.scale_min = srange.x
	pm.scale_max = srange.x * 1.25
	var grow := Curve.new()
	grow.max_value = srange.y / maxf(srange.x, 0.1)
	grow.add_point(Vector2(0.0, 1.0))
	grow.add_point(Vector2(1.0, grow.max_value))
	var grow_tex := CurveTexture.new()
	grow_tex.curve = grow
	pm.scale_curve = grow_tex
	# A quarter more puffs, overlapping: a few soft puffs read as discs.
	p.amount = int(ceilf(int(spec["smoke_count"]) * 1.25))
	var opacity: float = spec["smoke_opacity"]
	var grad := Gradient.new()
	grad.offsets = PackedFloat32Array([0.0, 0.12, 0.55, 1.0])
	grad.colors = PackedColorArray(
		[
			Color(1, 1, 1, 0.0),
			Color(1, 1, 1, opacity),
			Color(1, 1, 1, opacity * 0.7),
			Color(1, 1, 1, 0.0),
		]
	)
	var gtex := GradientTexture1D.new()
	gtex.gradient = grad
	pm.color_ramp = gtex
	p.process_material = pm
	var mat := ShaderMaterial.new()
	mat.shader = PLUME_SHADER
	mat.set_shader_parameter(&"flipbook", CLOUD_A)
	mat.set_shader_parameter(&"flipbook_b", CLOUD_B)
	# Burning stock, tyres and paint: brown-grey smoke, lit by the fire.
	mat.set_shader_parameter(&"tint", Color(0.3, 0.27, 0.25))
	# Thinner than the breach's stockpile plume: a barrel's smoke is wispy.
	mat.set_shader_parameter(&"opacity", 0.75)
	mat.set_shader_parameter(&"sun_direction", Vector3(0.0, -1.0, 0.0))
	# Lit from below by its own flames, fading over a couple of metres.
	mat.set_shader_parameter(&"fire_base_y", global_position.y + p.position.y)
	mat.set_shader_parameter(&"fire_glow", 0.9)
	mat.set_shader_parameter(&"fire_falloff", srange.y * 0.9)
	mat.set_shader_parameter(&"variation", 0.35)
	var quad := QuadMesh.new()
	# The billows fill less of their card than the old puffs did.
	quad.size = Vector2(1.6, 1.6)
	quad.material = mat
	p.draw_pass_1 = quad
	p.visibility_range_end = 280.0 if kind == "distant" else 48.0
	p.visibility_range_end_margin = 20.0 if kind == "distant" else 6.0
	p.add_to_group(GraphicsQuality.AMBIENT_PUFFS)
	add_child(p)


func _add_embers(spec: Dictionary) -> void:
	var p := GPUParticles3D.new()
	p.name = "Embers"
	p.position = Vector3(0.0, 0.35, 0.0)
	p.amount = int(spec["ember_count"])
	p.lifetime = 2.2
	p.preprocess = 2.2
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.visibility_aabb = AABB(Vector3(-4.0, -0.5, -4.0), Vector3(8.0, 9.0, 8.0))
	var pm := ParticleProcessMaterial.new()
	pm.particle_flag_align_y = true
	pm.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	pm.emission_box_extents = (spec["box"] as Vector3) * 1.2
	pm.direction = Vector3(0, 1, 0)
	pm.spread = 28.0
	pm.initial_velocity_min = 1.1
	pm.initial_velocity_max = 2.6
	pm.gravity = Vector3(0.35, 0.35, 0.15)
	pm.damping_min = 0.35
	pm.damping_max = 0.75
	pm.scale_min = 0.6
	pm.scale_max = 1.25
	p.process_material = pm
	var quad := QuadMesh.new()
	quad.size = Vector2(0.018, 0.055)
	quad.material = _ember_mat
	p.draw_pass_1 = quad
	p.visibility_range_end = 22.0
	p.visibility_range_end_margin = 4.0
	p.add_to_group(GraphicsQuality.AMBIENT_PUFFS)
	add_child(p)


func _add_heat_haze(spec: Dictionary) -> void:
	var haze := MeshInstance3D.new()
	haze.name = "HeatHaze"
	var fsize: Vector2 = spec["flame_size"]
	haze.position = Vector3(0.0, fsize.y * 0.95, 0.0)
	var quad := QuadMesh.new()
	quad.size = Vector2(fsize.x * 1.4, fsize.y * 1.05)
	quad.material = _heat_mat
	haze.mesh = quad
	haze.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	haze.add_to_group(GraphicsQuality.HIGH_ONLY)
	add_child(haze)


func _add_light(spec: Dictionary) -> void:
	var light := OmniLight3D.new()
	light.name = "FireLight"
	light.position = Vector3(0.0, float(spec["light_y"]), 0.0)
	light.light_color = Color(1.0, 0.48, 0.16)
	_base_energy = float(spec["light_energy"]) * light_energy_scale
	light.light_energy = _base_energy
	light.light_volumetric_fog_energy = 1.6
	light.light_specular = 0.45
	# Direct light is live; static indirect bounce is baked via BakedFireLights.
	light.light_bake_mode = Light3D.BAKE_DISABLED
	light.shadow_enabled = false
	light.omni_range = float(spec["light_range"])
	_base_range = light.omni_range
	light.omni_attenuation = 1.35
	light.distance_fade_enabled = true
	light.distance_fade_begin = 18.0
	light.distance_fade_length = 6.0
	add_child(light)
	_light = light


static func _ensure_shared_materials() -> void:
	if _flame_mat != null:
		return
	_flame_mat = ShaderMaterial.new()
	_flame_mat.render_priority = 2
	_flame_mat.shader = FLAME_SHADER
	_flame_mat.set_shader_parameter(&"flipbook", FLAME_TEX)
	_flame_mat.set_shader_parameter(&"energy", 3.6)

	var noise := FastNoiseLite.new()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.frequency = 0.025
	noise.fractal_octaves = 3
	_noise_tex = NoiseTexture2D.new()
	_noise_tex.width = 128
	_noise_tex.height = 128
	_noise_tex.seamless = true
	_noise_tex.noise = noise

	_ember_mat = ShaderMaterial.new()
	_ember_mat.render_priority = 1
	_ember_mat.shader = SPARK_SHADER
	_ember_mat.set_shader_parameter(&"color", Color(1.0, 0.48, 0.14))
	_ember_mat.set_shader_parameter(&"energy", 3.6)

	_heat_mat = ShaderMaterial.new()
	_heat_mat.render_priority = 3
	_heat_mat.shader = HEAT_SHADER
	_heat_mat.set_shader_parameter(&"noise_tex", _noise_tex)
	_heat_mat.set_shader_parameter(&"strength", 0.005)
