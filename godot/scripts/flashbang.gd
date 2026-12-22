extends Node3D
## A flashbang going off, built like a real stun grenade's pop:
## - its own burst, rendered in Blender (`shaders/flash_burst.gdshader`,
##   `assets/textures/effects/flash_burst_{a,b}.png`): a white-hot core that
##   flares and dies within a tenth of a second, a spray of thin bright rays
##   of burning filler, and a ball of grey smoke bursting out round them,
##   inside a wide white glow for the bloom;
## - a spray of thin white sparks that arc and fall;
## - a hard flash of light that lights the walls round it for a fifth of a
##   second;
## - a puff of grey smoke (billows from the smoke grenade's flipbook,
##   `shaders/smoke_screen.gdshader`) that takes over from the burst's smoke,
##   swells, and hangs for four or five seconds;
## - the spent canister (`assets/equipment/flash/flash.glb`) kicked up off
##   the ground by the blast, tumbling, bouncing and coming to rest, a wisp
##   of smoke curling out of it for a few seconds.
## Pooled and placed by `CombatEffects.flash_pop` (`rust/game/src/effects.rs`);
## the bang plays from whoever calls it. What it does to eyes and ears is the
## player's (`FpsPlayer`, `flash_overlay.gd`).

## Seconds the burst's flipbook plays over, and the seconds over which its
## smoke then fades into the puff.
const BURST_TIME := 0.35
const BURST_FADE := 0.3
## Seconds the glow and the light take to fade, and the light's peak: short
## and held under the bloom's white-out, so the first frame shows the core
## and its rays rather than a white sheet.
const HALO_TIME := 0.07
const LIGHT_TIME := 0.16
const LIGHT_ENERGY := 34.0
## Sparks per preset (Low, Medium, High).
const SPARKS := [14, 22, 32]
## The canister's kick: speed up (metres a second), across, and its spin
## (radians a second); how much speed it keeps off a bounce.
const KICK_UP := Vector2(2.6, 3.6)
const KICK_ACROSS := 1.1
const KICK_SPIN := 14.0
const BOUNCE := 0.3
const GRAVITY := 9.8
## Seconds the canister smokes after the pop.
const WISP_TIME := 3.0
## Seconds until everything has played out (the canister lies there till
## then).
const LIFETIME := 7.0
const Billows := preload("res://scripts/billows.gd")

var _age := LIFETIME
var _halo_material: StandardMaterial3D
var _puff_material: ShaderMaterial
var _ground_y := -1000.0
var _velocity := Vector3.ZERO
var _spin := Vector3.ZERO
var _resting := false

@onready var _burst: MeshInstance3D = $Burst
@onready var _halo: MeshInstance3D = $Halo
@onready var _sparks: GPUParticles3D = $Sparks
@onready var _puff: GPUParticles3D = $Puff
@onready var _light: OmniLight3D = $Light
@onready var _canister: Node3D = $Canister
@onready var _wisp: GPUParticles3D = $Wisp


func _ready() -> void:
	_halo_material = (_halo.mesh as QuadMesh).material as StandardMaterial3D
	set_process(false)


## Plays the flash on ground at height `ground_y`.
func setup(ground_y := -1000.0) -> void:
	var quality := _quality()
	_sparks.amount_ratio = float(SPARKS[quality]) / float(_sparks.amount)
	var puff_mesh := _puff.draw_pass_1 as QuadMesh
	if _puff_material == null:
		_puff_material = puff_mesh.material as ShaderMaterial
	var puff := Billows.material(_puff_material, quality, false, self)
	puff_mesh.material = puff
	(_wisp.draw_pass_1 as QuadMesh).material = puff
	for emitter: GPUParticles3D in [_puff, _wisp]:
		emitter.set_instance_shader_parameter(&"ground_y", ground_y)
	_puff.set_instance_shader_parameter(&"centre", global_position + Vector3.UP * 0.5)
	var burst := (_burst.mesh as QuadMesh).material as ShaderMaterial
	burst.set_shader_parameter(&"sun_direction", Billows.sun_toward(self))
	for emitter: GPUParticles3D in [_sparks, _puff]:
		emitter.restart()
		emitter.emitting = true
	# The canister lies where the grenade stopped and is kicked up.
	_ground_y = ground_y if ground_y > -999.0 else global_position.y - 0.05
	_canister.position = Vector3(0.0, maxf(_ground_y - global_position.y + 0.035, -0.2), 0.0)
	_canister.rotation = Vector3(PI / 2.0, randf() * TAU, 0.0)
	var across := Vector2.from_angle(randf() * TAU) * randf_range(0.3, 1.0) * KICK_ACROSS
	_velocity = Vector3(across.x, randf_range(KICK_UP.x, KICK_UP.y), across.y)
	_spin = Vector3(randf_range(-1, 1), randf_range(-1, 1), randf_range(-1, 1)) * KICK_SPIN
	_resting = false
	_canister.visible = true
	_wisp.global_position = _canister.global_position
	_wisp.restart()
	_wisp.emitting = true
	_age = 0.0
	_burst.visible = true
	_halo.visible = true
	_light.visible = true
	visible = true
	_fade()
	set_process(true)


## Puts it away at once (`CombatEffects.clear`).
func clear() -> void:
	_canister.visible = false
	set_process(false)
	visible = false


## Whether it is still playing.
func playing() -> bool:
	return is_processing()


func _process(delta: float) -> void:
	_age += delta
	if _age >= LIFETIME:
		visible = false
		_canister.visible = false
		set_process(false)
		return
	_kick(delta)
	_fade()


## Throws the canister along its kick, bouncing it on the ground until it
## lies still.
func _kick(delta: float) -> void:
	if not _resting:
		_velocity.y -= GRAVITY * delta
		var at := _canister.global_position + _velocity * delta
		_canister.rotation += _spin * delta
		if at.y < _ground_y + 0.035 and _velocity.y < 0.0:
			at.y = _ground_y + 0.035
			_velocity = Vector3(_velocity.x * 0.5, -_velocity.y * BOUNCE, _velocity.z * 0.5)
			_spin *= 0.5
			if _velocity.y < 0.6:
				# Settle on its side.
				_resting = true
				_canister.rotation = Vector3(PI / 2.0, _canister.rotation.y, 0.0)
		_canister.global_position = at
	_wisp.global_position = _canister.global_position
	if _wisp.emitting and _age > WISP_TIME:
		_wisp.emitting = false


func _fade() -> void:
	var progress := _age / BURST_TIME
	var shown := 1.0 - clampf((_age - BURST_TIME) / BURST_FADE, 0.0, 1.0)
	_burst.visible = shown > 0.0
	if _burst.visible:
		_burst.set_instance_shader_parameter(&"progress", minf(progress, 1.0))
		_burst.set_instance_shader_parameter(&"shown", shown)
	var halo := 1.0 - _age / HALO_TIME
	_halo.visible = halo > 0.0
	if _halo.visible:
		_halo_material.albedo_color = Color(1.6, 1.6, 1.68) * halo * halo
		_halo.scale = Vector3.ONE * (0.7 + 0.5 * (1.0 - halo))
	var light := 1.0 - _age / LIGHT_TIME
	_light.visible = light > 0.0
	_light.light_energy = LIGHT_ENERGY * light * light


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
