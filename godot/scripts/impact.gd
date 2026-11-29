extends Node3D
## Bullet impact: chips of the surface (modelled chips,
## `assets/effects/chip.glb`, each surface its own shape: concrete spalls,
## wood splinters, glass shards that glint, dirt clods, tinted like the
## surface), a soft dust puff, and
## on metal a few short sparks, chosen by the surface that was hit (`surface`
## metadata on the collider). On flesh:
## dark, lit blood droplets thrown out along the round and back toward the
## shooter, a red mist bursting back toward the shooter (drawn a quarter of a
## metre toward the camera, so the body does not hide it), and a longer
## spray of mist out along the round. Pooled and reused by `CombatEffects`
## (`rust/game/src/effects.rs`), which also keeps the bullet holes and blood
## spatter; the sound plays from the shot tracer's pooled voices
## (`bullets.rs`), not from here.

## Shares the explosion's chip mesh.
const EXPLOSION := preload("res://scripts/explosion.gd")
const Billows := preload("res://scripts/billows.gd")
## The puff each surface raises (`shaders/impact_dust.gdshader`): 0 fine
## dust, 1 a clumpier dirt burst; flesh raises 2, a blood mist.
const DIRT_PUFF := ["dirt"]
## Seconds the dust hangs per preset (Low, Medium, High): on High it drifts
## and thins for longer, as Modern Warfare's does; Low and Medium keep it
## short, since lingering puffs add fill in a firefight.
const DUST_LIFETIME := [1.4, 1.4, 2.4]

## Per surface: spark colour and whether sparks fly (only metal: concrete,
## wood, dirt, and glass throw chips and dust, not sparks), dust colour,
## the colour of the chips knocked off (close to the surface's own, so a
## pale concrete wall sheds pale grey chips, not dark cubes), and dust amount.
const SURFACES := {
	"concrete":
	{
		"spark": Color(1, 0.75, 0.4),
		"dust": Color(0.62, 0.59, 0.54, 0.6),
		"sparks": false,
		"debris": Color(0.6, 0.58, 0.54),
		"chip": "Chip",
		"dust_scale": 1.0
	},
	"metal":
	{
		"spark": Color(1, 0.8, 0.5),
		"dust": Color(0.4, 0.4, 0.42, 0.3),
		"sparks": true,
		"debris": Color(0.3, 0.3, 0.32),
		"chip": "Chip",
		"dust_scale": 0.4
	},
	"wood":
	{
		"spark": Color(0.55, 0.4, 0.25),
		"dust": Color(0.62, 0.55, 0.45, 0.6),
		"sparks": false,
		"debris": Color(0.62, 0.48, 0.3),
		"chip": "ChipWood",
		"dust_scale": 1.2
	},
	"dirt":
	{
		"spark": Color(0.4, 0.33, 0.25),
		"dust": Color(0.42, 0.35, 0.27, 0.7),
		"sparks": false,
		"debris": Color(0.32, 0.26, 0.2),
		"chip": "ChipDirt",
		"dust_scale": 1.6
	},
	"glass":
	{
		"spark": Color(0.85, 0.92, 1.0),
		"dust": Color(0.8, 0.85, 0.9, 0.25),
		"sparks": false,
		"debris": Color(0.5, 0.58, 0.56),
		"chip": "ChipGlass",
		"dust_scale": 0.3
	},
}

## Glass shards: smooth and glossy, so they glint as they tumble; the other
## chips keep the scene's rough, vertex-coloured material.
static var _glass: StandardMaterial3D
var _rough: Material

@onready var _sparks: GPUParticles3D = $Sparks
@onready var _dust: GPUParticles3D = $Dust
@onready var _debris: GPUParticles3D = $Debris
@onready var _blood_exit: GPUParticles3D = $BloodExit
@onready var _blood_back: GPUParticles3D = $BloodBack
@onready var _mist: GPUParticles3D = $BloodMist
@onready var _spray: GPUParticles3D = $BloodSpray


func _ready() -> void:
	_debris.draw_pass_1 = EXPLOSION.chip_mesh()
	_rough = _debris.material_override
	if _glass == null:
		_glass = StandardMaterial3D.new()
		_glass.vertex_color_use_as_albedo = true
		_glass.roughness = 0.06
		_glass.metallic_specular = 1.0


## Plays the impact for `surface` (an impact look) on a surface facing
## `normal`. Flesh bleeds along `direction`, the round's travel, when given.
## `puff` raises dust (shotguns raise it for only some pellets). Chips land
## and rest on the floor at height `floor_y`. An `exit` (a round leaving the
## far side of cover) throws a bigger, faster spray along the round.
func setup(
	normal: Vector3,
	surface: String = "concrete",
	direction := Vector3.ZERO,
	puff := true,
	floor_y := -1000.0,
	exit := false
) -> void:
	var flesh := surface == "flesh"
	# Point local +Y along the surface normal (particles fly out), or for
	# flesh along the round, so blood leaves the far side.
	var up := normal.normalized()
	if flesh and direction.length_squared() > 0.0:
		up = direction.normalized()
	var reference := Vector3.UP if absf(up.dot(Vector3.UP)) < 0.99 else Vector3.FORWARD
	var x := reference.cross(up).normalized()
	global_basis = Basis(x, up, x.cross(up))

	var dust_material := (_dust.draw_pass_1 as QuadMesh).material as ShaderMaterial
	dust_material.set_shader_parameter(&"sun_direction", Billows.sun_toward(self))
	for mist: GPUParticles3D in [_mist, _spray]:
		var mist_material := (mist.draw_pass_1 as QuadMesh).material as ShaderMaterial
		mist_material.set_shader_parameter(&"sun_direction", Billows.sun_toward(self))
	for mist: GPUParticles3D in [_mist, _spray]:
		mist.set_instance_shader_parameter(&"variant", 2.0)
	_dust.set_instance_shader_parameter(&"variant", 1.0 if surface in DIRT_PUFF else 0.0)
	for emitter: GPUParticles3D in [_blood_exit, _blood_back, _mist, _spray]:
		emitter.visible = flesh
		if flesh:
			emitter.restart()
	_sparks.visible = false
	_dust.visible = false
	_debris.visible = false
	if flesh:
		return

	var look: Dictionary = SURFACES.get(surface, SURFACES["concrete"])
	(_sparks.draw_pass_1.surface_get_material(0) as ShaderMaterial).set_shader_parameter(
		&"color", look["spark"]
	)
	(_dust.process_material as ParticleProcessMaterial).color = look["dust"]
	_dust.lifetime = DUST_LIFETIME[_quality()]
	_dust.amount_ratio = 1.0 if exit else clampf(float(look["dust_scale"]) / 1.6, 0.25, 1.0)
	_dust.visible = puff
	var debris := _debris.process_material as ShaderMaterial
	debris.set_shader_parameter(&"floor_y", floor_y)
	debris.set_shader_parameter(&"base_color", look["debris"])
	_debris.draw_pass_1 = EXPLOSION.chip_mesh(look["chip"])
	_debris.material_override = _glass if surface == "glass" else _rough
	debris.set_shader_parameter(&"spread_degrees", 30.0 if exit else 50.0)
	debris.set_shader_parameter(&"speed_max", 7.0 if exit else 4.5)
	_debris.amount_ratio = 1.0 if exit else 0.7
	# Metal rings and sparks; it does not chip.
	_debris.visible = surface != "metal"
	_sparks.visible = look["sparks"]
	for emitter: GPUParticles3D in [_sparks, _dust, _debris]:
		if emitter.visible:
			emitter.restart()


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
