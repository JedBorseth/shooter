extends Node3D
## Bullet impact: a burst of dust and grit shot straight out of the surface
## (`shaders/impact_jet.gdshader`, its own rendered flipbook per surface),
## fast grit flecks (`shaders/grit.gdshader`), chips of the surface (modelled
## chips, `assets/effects/chip.glb`, each surface its own shape: concrete
## spalls, wood splinters, glass shards that glint, dirt clods, tinted like
## the surface), a soft dust puff that hangs, and on metal a shower of
## sparks, chosen by the surface that was hit (`surface` metadata on the
## collider). On flesh: a spray of mist and droplets fanned out of the exit
## side, dark, lit blood droplets thrown out along the round and back toward
## the shooter, a red mist bursting back toward the shooter (drawn 45 cm
## toward the camera, in front of the arms and weapon, so the body neither
## hides it nor cuts it into patches), and a longer spray of mist out along
## the round. Near, these are small (a 0.4 m mist, as a Call of Duty hit
## puff at 5 to 10 m covers the wound and its exit, not the whole body); far
## off they are drawn bigger (`min_view`), so a hit at 30 m still reads.
## Pooled and reused by `CombatEffects` (`rust/game/src/effects.rs`), which
## also keeps the bullet holes and blood spatter; the sound plays from the
## shot tracer's pooled voices (`bullets.rs`), not from here.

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
## Seconds a surface's burst (`Jet`) plays, and a hit's blood spray.
const JET_LIFETIME := 0.7
const BLOOD_JET_LIFETIME := 0.42
## The least angle (radians) a surface's burst spans on screen, and how thin
## it may get there: past about 20 m it is drawn a little bigger, so rounds
## walking up a far wall still show where they land.
const JET_MIN_VIEW := 0.05
const JET_THIN_FLOOR := 0.75
## How bright dust raised in the shade is, against dust in the sun
## (`billows.gd` `sunlit_at`): the puffs take no shadows of their own.
const SHADE_SHARE := 0.88
## The blood spray's colour (lit, so brighter than the blood itself) and its
## size against the burst's quad.
const BLOOD_JET_COLOR := Color(0.34, 0.03, 0.022, 0.75)
const BLOOD_JET_SCALE := 0.34
## Metres the blood spray is drawn toward the camera: in front of the arms
## and weapon held out ahead of a chest hit, so the body never cuts its
## card into a red patch with the body's own outline.
const BLOOD_PULL := 0.45
## The least angle (radians) the blood spray spans on screen: past about
## 10 m it is drawn bigger, so a hit at 30 m still reads, as Call of Duty's
## hit puffs do.
const BLOOD_MIN_VIEW := 0.05
## Drawn bigger at range, the blood spray stays this dense (dust thins to
## 0.55), and this share of its red shows unlit, so a hit at 15 to 30 m
## reads as red in sun and shade, not a grey smudge.
const BLOOD_THIN_FLOOR := 0.9
const BLOOD_SELF_LIT := 0.35

## Per surface: spark colour and whether sparks fly (only metal: concrete,
## wood, dirt, and glass throw chips and dust, not sparks), dust colour,
## the colour of the chips knocked off (close to the surface's own, so a
## pale concrete wall sheds pale grey chips, not dark cubes), and dust amount.
## `jet` is the burst shot out of the surface (`shaders/impact_jet.gdshader`:
## 0 concrete, 1 wood, 2 dirt, 3 metal), drawn `jet_scale` times its quad;
## `grit` how many of the fast flecks fly (a share of the emitter's), in
## `grit_color`. As Modern Warfare's: grey dust and grit off concrete, pale
## fibrous dust and splinters off wood, a heavy spurt of soil off dirt, a
## shower of sparks and only a whiff of dust off metal, and glittering
## shards with a little white powder off glass.
const SURFACES := {
	"concrete":
	{
		"spark": Color(1, 0.75, 0.4),
		"dust": Color(0.72, 0.67, 0.58, 0.62),
		"sparks": false,
		"debris": Color(0.68, 0.63, 0.55),
		"chip": "Chip",
		"dust_scale": 1.0,
		"jet": 0,
		"jet_color": Color(0.76, 0.7, 0.6, 0.9),
		"jet_scale": 1.0,
		"grit": 1.0,
		"grit_color": Color(0.5, 0.46, 0.4),
	},
	"metal":
	{
		"spark": Color(1, 0.5, 0.16),
		"dust": Color(0.4, 0.4, 0.42, 0.3),
		"sparks": true,
		"debris": Color(0.3, 0.3, 0.32),
		"chip": "Chip",
		"dust_scale": 0.4,
		"jet": 3,
		"jet_color": Color(0.5, 0.49, 0.47, 0.5),
		"jet_scale": 0.55,
		"grit": 0.0,
		"grit_color": Color(0.2, 0.2, 0.2),
	},
	"wood":
	{
		"spark": Color(0.55, 0.4, 0.25),
		"dust": Color(0.7, 0.62, 0.5, 0.5),
		"sparks": false,
		"debris": Color(0.62, 0.48, 0.3),
		"chip": "ChipWood",
		"dust_scale": 1.2,
		"jet": 1,
		"jet_color": Color(0.76, 0.66, 0.52, 0.85),
		"jet_scale": 0.85,
		"grit": 0.6,
		"grit_color": Color(0.55, 0.42, 0.27),
	},
	"dirt":
	{
		"spark": Color(0.4, 0.33, 0.25),
		"dust": Color(0.52, 0.43, 0.32, 0.6),
		"sparks": false,
		"debris": Color(0.32, 0.26, 0.2),
		"chip": "ChipDirt",
		"dust_scale": 1.6,
		"jet": 2,
		"jet_color": Color(0.54, 0.44, 0.32, 0.9),
		"jet_scale": 0.85,
		"grit": 1.0,
		"grit_color": Color(0.3, 0.22, 0.14),
	},
	"glass":
	{
		"spark": Color(0.85, 0.92, 1.0),
		"dust": Color(0.78, 0.8, 0.82, 0.15),
		"sparks": false,
		"debris": Color(0.5, 0.58, 0.56),
		"chip": "ChipGlass",
		"dust_scale": 0.3,
		"jet": 0,
		"jet_color": Color(0.78, 0.8, 0.82, 0.3),
		"jet_scale": 0.6,
		"grit": 0.0,
		"grit_color": Color(0.8, 0.85, 0.88),
	},
}

## Glass shards: smooth and glossy, so they glint as they tumble; the other
## chips keep the scene's rough, vertex-coloured material.
static var _glass: StandardMaterial3D
## The puff's and the burst's materials as the scene has them; on High each
## is swapped for a copy that fades where it meets a wall or the floor
## (`SOFT_EDGE`, made by `billows.gd`).
static var _dust_base: ShaderMaterial
static var _jet_base: ShaderMaterial
var _rough: Material

@onready var _sparks: GPUParticles3D = $Sparks
@onready var _dust: GPUParticles3D = $Dust
@onready var _debris: GPUParticles3D = $Debris
@onready var _jet: GPUParticles3D = $Jet
@onready var _grit: GPUParticles3D = $Grit
@onready var _blood_exit: GPUParticles3D = $BloodExit
@onready var _blood_back: GPUParticles3D = $BloodBack
@onready var _mist: GPUParticles3D = $BloodMist
@onready var _spray: GPUParticles3D = $BloodSpray


func _ready() -> void:
	_debris.draw_pass_1 = EXPLOSION.chip_mesh()
	_rough = _debris.material_override
	if _dust_base == null:
		_dust_base = (_dust.draw_pass_1 as QuadMesh).material as ShaderMaterial
		_jet_base = (_jet.draw_pass_1 as QuadMesh).material as ShaderMaterial
	if _glass == null:
		_glass = StandardMaterial3D.new()
		_glass.vertex_color_use_as_albedo = true
		_glass.roughness = 0.06
		_glass.metallic_specular = 1.0
		# Dithered out right in front of the lens, like the rough chips.
		_glass.distance_fade_mode = BaseMaterial3D.DISTANCE_FADE_PIXEL_DITHER
		_glass.distance_fade_min_distance = 0.1
		_glass.distance_fade_max_distance = 0.35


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

	var soft := _quality() > 1
	(_dust.draw_pass_1 as QuadMesh).material = Billows.material(_dust_base, 1, soft, self)
	(_jet.draw_pass_1 as QuadMesh).material = Billows.material(_jet_base, 1, soft, self)
	for mist: GPUParticles3D in [_mist, _spray]:
		var mist_material := (mist.draw_pass_1 as QuadMesh).material as ShaderMaterial
		mist_material.set_shader_parameter(&"sun_direction", Billows.sun_toward(self))
	for mist: GPUParticles3D in [_mist, _spray]:
		mist.set_instance_shader_parameter(&"variant", 2.0)
	# Puffs drawn bigger at range are drawn round the hit.
	for emitter: GPUParticles3D in [_mist, _spray, _jet]:
		emitter.set_instance_shader_parameter(&"anchor", global_position)
	_dust.set_instance_shader_parameter(&"variant", 1.0 if surface in DIRT_PUFF else 0.0)
	for emitter: GPUParticles3D in [_blood_exit, _blood_back, _mist, _spray]:
		emitter.visible = flesh
		if flesh:
			emitter.restart()
	for emitter: GPUParticles3D in [_sparks, _dust, _debris, _jet, _grit]:
		emitter.visible = false
	if flesh:
		# The spray out of the exit side: a sharp cone of mist and droplets
		# along the round, gone in under half a second.
		# Three of them fanned out of the exit side, so from behind the round
		# (the shooter's view) the spray bursts out round the hit instead
		# of pointing away end-on; drawn toward the camera (`BLOOD_PULL`),
		# so the body does not hide it.
		_jet.visible = true
		_jet.lifetime = BLOOD_JET_LIFETIME
		_jet.amount_ratio = 1.0
		_jet.set_instance_shader_parameter(&"variant", 4.0)
		_jet.set_instance_shader_parameter(&"pull", BLOOD_PULL)
		_jet.set_instance_shader_parameter(&"min_view", BLOOD_MIN_VIEW)
		_jet.set_instance_shader_parameter(&"thin_floor", BLOOD_THIN_FLOOR)
		_jet.set_instance_shader_parameter(&"self_lit", BLOOD_SELF_LIT)
		var spray := _jet.process_material as ParticleProcessMaterial
		spray.spread = 25.0
		spray.color = BLOOD_JET_COLOR
		spray.scale_min = 0.85 * BLOOD_JET_SCALE
		spray.scale_max = 1.15 * BLOOD_JET_SCALE
		_jet.restart()
		return
	_jet.lifetime = JET_LIFETIME
	_jet.amount_ratio = 1.0 / 3.0
	_jet.set_instance_shader_parameter(&"pull", 0.04)
	_jet.set_instance_shader_parameter(&"min_view", JET_MIN_VIEW)
	_jet.set_instance_shader_parameter(&"thin_floor", JET_THIN_FLOOR)
	_jet.set_instance_shader_parameter(&"self_lit", 0.0)
	(_jet.process_material as ParticleProcessMaterial).spread = 6.0

	var look: Dictionary = SURFACES.get(surface, SURFACES["concrete"])
	(_sparks.draw_pass_1.surface_get_material(0) as ShaderMaterial).set_shader_parameter(
		&"color", look["spark"]
	)
	var sun := lerpf(SHADE_SHARE, 1.0, Billows.sunlit_at(self, global_position + up * 0.15))
	(_dust.process_material as ParticleProcessMaterial).color = _dimmed(look["dust"], sun)
	_dust.lifetime = DUST_LIFETIME[_quality()]
	_dust.amount_ratio = 1.0 if exit else clampf(float(look["dust_scale"]) / 1.6, 0.25, 1.0)
	_dust.visible = puff
	_jet.visible = puff
	_jet.set_instance_shader_parameter(&"variant", float(look["jet"]))
	(_jet.process_material as ParticleProcessMaterial).color = _dimmed(look["jet_color"], sun)
	var jet_scale := float(look["jet_scale"]) * (1.3 if exit else 1.0)
	(_jet.process_material as ParticleProcessMaterial).scale_min = 0.85 * jet_scale
	(_jet.process_material as ParticleProcessMaterial).scale_max = 1.15 * jet_scale
	_grit.visible = float(look["grit"]) > 0.0
	_grit.amount_ratio = float(look["grit"])
	(_grit.process_material as ParticleProcessMaterial).color = look["grit_color"]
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
	for emitter: GPUParticles3D in [_sparks, _dust, _debris, _jet, _grit]:
		if emitter.visible:
			emitter.restart()


## `color` at `share` of its brightness, its alpha kept.
static func _dimmed(color: Color, share: float) -> Color:
	return Color(color.r * share, color.g * share, color.b * share, color.a)


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
