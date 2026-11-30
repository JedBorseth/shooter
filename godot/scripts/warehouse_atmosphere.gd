extends Node3D
## Warehouse's smoky night air, built when the map loads:
## - a soft glow in the haze round every fire (shaders/warehouse_glow_haze.gdshader),
##   all of them in one MultiMesh draw;
## - moonlight shafts falling through the smoke in the roof's breach
##   (shaders/warehouse_light_shaft.gdshader), laid along the moon's own
##   direction so they land where the lightmap's moonlit patch is.
## High also draws real volumetric fog (the map's Environment); these cards
## are what Medium has instead, and they stay on High for the shafts, which
## the unshadowed live moon cannot draw in the fog. Low draws neither.
## Cosmetic only: no collision, no gameplay.

const GraphicsQuality := preload("res://scripts/graphics.gd")
const GLOW_SHADER := preload("res://shaders/warehouse_glow_haze.gdshader")
const SHAFT_SHADER := preload("res://shaders/warehouse_light_shaft.gdshader")

const FIRES := "../ZombiesLayout/Apocalypse/Fires"
const FLOODS := "../ZombiesLayout/WorkLights/Floods"
const TRIPODS := "../ZombiesLayout/WorkLights"
const MOON := "../ZombiesLayout/Moon"

## Glow per fire kind (scripts/warehouse_fire.gd): radius in metres, height of
## its centre over the fire, strength.
const GLOW := {
	"barrel": [2.2, 0.9, 0.16],
	"debris": [3.0, 1.1, 0.2],
	"vehicle": [3.6, 1.3, 0.22],
	"roof_breach": [3.4, 1.0, 0.1],
	"distant": [8.0, 2.6, 0.16],
}
const GLOW_COLOUR := Color(1.0, 0.42, 0.13)
## The survivors' LED floods: a cold glow in the haze round each lamp head
## (radius, strength), and how bright their LED faces are (the glTF's
## emission is 1, which reads as grey paint at night).
const FLOOD_GLOW := [1.5, 0.3]
const FLOOD_COLOUR := Color(0.82, 0.9, 1.0)
const FLOOD_FACE_ENERGY := 14.0

## The roof's breach: where the shafts start (world x/z), the deck's height,
## and the floor they fall to.
const BREACH_BEAMS: Array = [
	# [x, z, width]; the hole spans x 7.5..19.5, z -2.5..9.5.
	[9.8, 0.8, 2.6],
	[13.2, 4.0, 3.6],
	[17.0, 1.5, 2.4],
	[11.5, 7.5, 2.2],
	[16.2, 7.0, 2.0],
]
const ROOF_Y := 9.3
const SHAFT_ENERGY := 0.08
const FLOOR_Y := 0.0

var _glow: MultiMeshInstance3D
var _shafts: MeshInstance3D


func _ready() -> void:
	if Engine.is_editor_hint() or DisplayServer.get_name() == "headless":
		return
	# The live moon has no shadow (scripts/warehouse.gd), so in High's
	# volumetric fog it would light the smoke inside the hall as brightly as
	# outside: only the fires light the fog.
	var moon := get_node_or_null(MOON) as DirectionalLight3D
	if moon != null:
		moon.light_volumetric_fog_energy = 0.0
	_build_glow()
	_build_shafts()
	_light_lamp_faces()
	var settings := get_node_or_null("/root/Settings")
	if settings != null:
		settings.connect(&"changed", _apply_preset.bind(settings))
		_apply_preset(settings)


func _apply_preset(settings: Node) -> void:
	var low: bool = settings.get("graphics_quality") == GraphicsQuality.Preset.LOW
	if _glow != null:
		_glow.visible = not low
	if _shafts != null:
		_shafts.visible = not low


func _build_glow() -> void:
	var fires := get_node_or_null(FIRES)
	if fires == null:
		return
	var spots: Array[Array] = []
	for fire in fires.get_children():
		if not fire is Node3D:
			continue
		var kind := String(fire.get("kind")) if fire.get("kind") != null else "barrel"
		var spec: Array = GLOW.get(kind, GLOW["barrel"])
		var base := (fire as Node3D).global_position
		# A barrel's fire sits on its rim; the others on what burns.
		var ground := base.y - (0.85 if kind == "barrel" else 0.12)
		spots.append([base + Vector3(0, spec[1], 0), spec[0], spec[2], ground, GLOW_COLOUR, 1.0])
	var floods := get_node_or_null(FLOODS)
	if floods != null:
		for flood in floods.get_children():
			if flood is Node3D:
				var head := (flood as Node3D).global_transform
				# Just in front of the lamp face; the floods stand on the slab.
				var at := head.origin - head.basis.z * 0.35
				spots.append([at, FLOOD_GLOW[0], FLOOD_GLOW[1], 0.0, FLOOD_COLOUR, 0.0])
	if spots.is_empty():
		return
	var quad := QuadMesh.new()
	quad.size = Vector2(2.0, 2.0)
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = quad
	mm.instance_count = spots.size()
	var rng := RandomNumberGenerator.new()
	rng.seed = 5113
	for i in spots.size():
		var radius: float = spots[i][1]
		var basis := Basis.from_scale(Vector3(radius, radius * 1.15, 1.0))
		mm.set_instance_transform(i, Transform3D(basis, spots[i][0]))
		var c: Color = spots[i][4]
		c.a = spots[i][2]
		mm.set_instance_color(i, c)
		# x: flicker phase, y: the ground's height, z: how much it flickers.
		var custom := Color(rng.randf() * 100.0, spots[i][3], spots[i][5], 0)
		mm.set_instance_custom_data(i, custom)
	var mat := ShaderMaterial.new()
	mat.shader = GLOW_SHADER
	_glow = MultiMeshInstance3D.new()
	_glow.name = "FireGlowHaze"
	_glow.multimesh = mm
	_glow.material_override = mat
	_glow.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_glow.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	add_child(_glow)
	# The MultiMesh's bounds come from its instances, but the cards are
	# turned to the camera in the shader: grow them so none is culled early.
	_glow.custom_aabb = AABB(Vector3(-400, -50, -400), Vector3(800, 150, 800))


func _build_shafts() -> void:
	var moon := get_node_or_null(MOON) as DirectionalLight3D
	var down := Vector3(0.68, -0.62, -0.39)
	if moon != null:
		down = -moon.global_basis.z
	down = down.normalized()
	if down.y > -0.2:
		return
	var length := (ROOF_Y - FLOOR_Y) / -down.y
	# One sheet per beam; the shader turns it about the beam's axis to face
	# the camera, so the vertices here sit on the axis and UV.x picks the edge.
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var widest := 0.0
	for i in BREACH_BEAMS.size():
		var beam: Array = BREACH_BEAMS[i]
		var top := Vector3(beam[0], ROOF_Y, beam[1])
		var foot := top + down * length
		var width: float = beam[2]
		widest = maxf(widest, width)
		var seed := i * 0.37
		var corners := [[top, 0.0, 0.0], [top, 1.0, 0.0], [foot, 1.0, 1.0], [foot, 0.0, 1.0]]
		for k: int in [0, 1, 2, 0, 2, 3]:
			st.set_uv(Vector2(corners[k][1], corners[k][2]))
			st.set_uv2(Vector2(width, seed))
			st.set_normal(Vector3.UP)
			st.add_vertex(corners[k][0])
	var noise := FastNoiseLite.new()
	noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	noise.frequency = 0.04
	noise.fractal_octaves = 3
	var tex := NoiseTexture2D.new()
	tex.width = 128
	tex.height = 128
	tex.seamless = true
	tex.generate_mipmaps = true
	tex.noise = noise
	var mat := ShaderMaterial.new()
	mat.shader = SHAFT_SHADER
	mat.set_shader_parameter(&"noise", tex)
	mat.set_shader_parameter(&"axis", down)
	mat.set_shader_parameter(&"energy", SHAFT_ENERGY)
	if moon != null:
		mat.set_shader_parameter(&"tint", moon.light_color)
	_shafts = MeshInstance3D.new()
	_shafts.name = "BreachMoonShafts"
	_shafts.mesh = st.commit()
	_shafts.material_override = mat
	# The sheets swing out by half their width in the shader.
	_shafts.extra_cull_margin = widest
	_shafts.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_shafts.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
	add_child(_shafts)


## Lights the LED faces of the floods' tripods (their light itself is baked).
func _light_lamp_faces() -> void:
	var rig := get_node_or_null(TRIPODS)
	if rig == null:
		return
	for tripod in rig.get_children():
		if not String(tripod.name).begins_with("Tripod"):
			continue
		for mesh: MeshInstance3D in tripod.find_children("*", "MeshInstance3D", true, false):
			for surface in mesh.mesh.get_surface_count():
				var mat := mesh.get_active_material(surface) as StandardMaterial3D
				if mat == null or not mat.emission_enabled:
					continue
				var lit := mat.duplicate() as StandardMaterial3D
				lit.emission_energy_multiplier = FLOOD_FACE_ENERGY
				mesh.set_surface_override_material(surface, lit)
