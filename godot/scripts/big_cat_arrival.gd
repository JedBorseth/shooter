extends Node3D
## The Big Cat's arrival effect: 1.5 s crackling icy-blue light and rising fog
## buildup (`shooter_sim::big_cat::STRIKE_SECONDS`), followed by a jagged sky
## lightning bolt, an expanding cold fog/dust ring, camera shake, and a flicker
## of the map's lights. Matches `explosion.tscn` (#499) billows and stays within
## the performance budget (one shadowless light, preset-scaled particles).

const Billows := preload("res://scripts/billows.gd")
const LightFlicker := preload("res://scripts/big_cat_light_flicker.gd")

const GLOW := Color(0.52, 0.86, 1.0)
## Matches `shooter_sim::big_cat::STRIKE_SECONDS`.
const CRACKLE_SECONDS := 1.5
const BOLT_SECONDS := 0.45
const TOTAL_SECONDS := 5.5
const SHAKE_RADIUS := 36.0
const DETAIL := {
	&"FogBuildup": [4, 7, 10],
	&"FogRing": [6, 9, 12],
	&"Sparks": [10, 18, 28],
}

static var _billow_hard: ShaderMaterial

var _age := 0.0
var _struck := false

@onready var _light: OmniLight3D = $Flash
@onready var _bolt: MeshInstance3D = $Bolt
@onready var _fog_buildup: GPUParticles3D = $FogBuildup
@onready var _fog_ring: GPUParticles3D = $FogRing
@onready var _sparks: GPUParticles3D = $Sparks


func _ready() -> void:
	_light.add_to_group(&"big_cat_vfx")
	var quality := _quality()
	_soften_billows(quality > 1)
	for emitter_name: StringName in DETAIL:
		var emitter := get_node(NodePath(emitter_name)) as GPUParticles3D
		emitter.amount_ratio = float(DETAIL[emitter_name][quality]) / float(emitter.amount)
	for emitter: GPUParticles3D in [_fog_buildup, _fog_ring]:
		emitter.set_instance_shader_parameter(&"ground_y", global_position.y - 0.2)
	_bolt.visible = false
	_light.light_color = GLOW
	_light.light_energy = 0.0
	_fog_buildup.restart()


func _process(delta: float) -> void:
	_age += delta
	if _age < CRACKLE_SECONDS:
		var build := _age / CRACKLE_SECONDS
		var flicker := 0.5 + 0.5 * sin(_age * 51.0) * sin(_age * 29.0)
		_light.omni_range = lerpf(7.0, 12.0, build)
		_light.light_energy = build * 4.0 * flicker
		return
	if not _struck:
		_struck = true
		_trigger_strike()
	var since := _age - CRACKLE_SECONDS
	if since < BOLT_SECONDS:
		var t := since / BOLT_SECONDS
		_bolt.visible = t < 0.65 and fmod(t * 7.0, 1.0) < 0.78
		_light.omni_range = 20.0
		_light.light_energy = 22.0 * (1.0 - t) * (1.0 - t)
	else:
		_bolt.visible = false
		_light.visible = false
	if _age >= TOTAL_SECONDS:
		queue_free()


func _trigger_strike() -> void:
	_bolt.visible = true
	_fog_ring.restart()
	_sparks.restart()
	_shake_local_camera(1.15)
	if get_tree() != null and get_tree().current_scene != null:
		var flicker := LightFlicker.new()
		flicker.name = "BigCatLightFlicker"
		get_tree().current_scene.add_child(flicker)


func _shake_local_camera(peak: float) -> void:
	if get_tree() == null:
		return
	var effects := get_tree().get_first_node_in_group(&"combat_effects")
	if effects == null:
		return
	var player := effects.get_parent()
	if player == null or not player.has_method(&"blast_shake"):
		return
	var camera := get_viewport().get_camera_3d() if get_viewport() != null else null
	var dist := camera.global_position.distance_to(global_position) if camera != null else 0.0
	var falloff := clampf(1.0 - (dist - 4.0) / (SHAKE_RADIUS - 4.0), 0.15, 1.0)
	player.call_deferred(&"blast_shake", peak * falloff * falloff)


func _soften_billows(soft: bool) -> void:
	var quad := _fog_ring.draw_pass_1 as QuadMesh
	if _billow_hard == null:
		_billow_hard = quad.material as ShaderMaterial
	var mat := Billows.material(_billow_hard, 2 if soft else 1, soft, self)
	quad.material = mat
	(_fog_buildup.draw_pass_1 as QuadMesh).material = mat


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
