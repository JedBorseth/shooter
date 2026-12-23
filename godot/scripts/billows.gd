extends RefCounted
## Shared set-up for the smoke billows (`shaders/smoke_screen.gdshader`): the
## flashbang's puff and the frag's dust.
##
## - `material(base, quality, soft, from)` gives the billows' material for a
##   preset: on High a copy whose shader lights every pixel through the
##   six-way blend (`SIXWAY_PIXEL`), and optionally fades where the billows
##   meet a wall (`SOFT_EDGE`). Copies are made once and shared.
## - Every material it hands out knows where the sun is (`sun_direction`),
##   for the per-vertex six-way of Low and Medium: the first visible
##   directional light in the scene, looked up once per map.
## - `sunlit(from, at)` is how much of that sun reaches a spot.

## How far to look for something between the dust and the sun (metres).
const SUN_REACH := 60.0
## The strength of a clear map's sun: under a weaker one (an overcast sky's)
## the dust, whose brightness is painted for clear sun, is dimmed to match.
const CLEAR_SUN := 2.0
## Where it looks from, about the blast (metres): over it and out where the
## dust ring runs.
const SUN_PROBES: Array[Vector3] = [
	Vector3(0, 1, 0),
	Vector3(0, 3.5, 0),
	Vector3(2.5, 1, 0),
	Vector3(-2.5, 1, 0),
	Vector3(0, 1, 2.5),
	Vector3(0, 1, -2.5)
]

static var _variants: Dictionary = {}
static var _sun_light: WeakRef
static var _sun_strength := 1.0
static var _sun := Vector3(0.35, 0.8, 0.45)


static func material(
	base: ShaderMaterial, quality: int, soft := false, from: Node = null
) -> ShaderMaterial:
	var pixel := quality >= 2
	var chosen := base
	if pixel or soft:
		var key := "%d:%s:%s" % [base.get_instance_id(), pixel, soft]
		if not _variants.has(key) or not is_instance_valid(_variants[key]):
			var copy := base.duplicate() as ShaderMaterial
			var code := base.shader.code
			if pixel:
				code = code.replace("#define SIXWAY_PIXEL 0\n", "#define SIXWAY_PIXEL 1\n")
			if soft:
				code = code.replace("#define SOFT_EDGE 0\n", "#define SOFT_EDGE 1\n")
			var shader := Shader.new()
			shader.code = code
			copy.shader = shader
			_variants[key] = copy
		chosen = _variants[key]
	if from != null:
		chosen.set_shader_parameter(&"sun_direction", sun_toward(from))
	return chosen


## The direction toward the sun in the map `from` is in (straight up and a
## little ahead without one).
static func sun_toward(from: Node) -> Vector3:
	var light: DirectionalLight3D = _sun_light.get_ref() if _sun_light != null else null
	if light == null or not light.is_inside_tree():
		light = null
		if from.is_inside_tree():
			for node: Node in from.get_tree().root.find_children(
				"*", "DirectionalLight3D", true, false
			):
				if (node as DirectionalLight3D).visible:
					light = node
					break
		_sun_light = weakref(light) if light != null else null
	if light != null:
		# A directional light shines along its -Z.
		_sun = light.global_basis.z.normalized()
		_sun_strength = clampf(light.light_energy / CLEAR_SUN, 0.0, 1.0)
	return _sun


## How much of the sun (0 to 1) reaches the air round and over `at`: the
## billows take no shadows, so dust raised under a roof or in a building's
## shade is dimmed by this instead (`sun_lit`).
static func sunlit(from: Node3D, at: Vector3) -> float:
	if not from.is_inside_tree():
		return 1.0
	var share := 0.0
	for offset: Vector3 in SUN_PROBES:
		share += sunlit_at(from, at + offset) / SUN_PROBES.size()
	return share


## How much sun the point `at` gets: 0 in shade, 1 in a clear map's sun, less
## under an overcast sky.
static func sunlit_at(from: Node3D, at: Vector3) -> float:
	if not from.is_inside_tree():
		return 1.0
	var ray := PhysicsRayQueryParameters3D.create(at, at + sun_toward(from) * SUN_REACH)
	var open := from.get_world_3d().direct_space_state.intersect_ray(ray).is_empty()
	return _sun_strength if open else 0.0
