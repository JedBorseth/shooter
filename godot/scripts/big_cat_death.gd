extends Node3D
## Big death collapse burst for The Big Cat: massive lynx-point fur cloud, dark
## blood spray, wide rolling ground dust cloud, and a dying icy-blue flash.

const Billows := preload("res://scripts/billows.gd")

const FLASH_TIME := 0.9
const TOTAL_DURATION := 5.5
const DETAIL := {
	&"FurBurst": [28, 48, 72],
	&"BloodBurst": [16, 26, 40],
	&"DustCloud": [8, 12, 16],
}

static var _billow_hard: ShaderMaterial

var _age := 0.0

@onready var _fur: GPUParticles3D = $FurBurst
@onready var _blood: GPUParticles3D = $BloodBurst
@onready var _dust: GPUParticles3D = $DustCloud
@onready var _flash: OmniLight3D = $DeathFlash


func _ready() -> void:
	_flash.add_to_group(&"big_cat_vfx")
	var quality := _quality()
	var quad := _dust.draw_pass_1 as QuadMesh
	if _billow_hard == null:
		_billow_hard = quad.material as ShaderMaterial
	quad.material = Billows.material(_billow_hard, 2 if quality > 1 else 1, quality > 1, self)
	_dust.set_instance_shader_parameter(&"ground_y", global_position.y - 0.15)
	for emitter_name: StringName in DETAIL:
		var emitter := get_node(NodePath(emitter_name)) as GPUParticles3D
		emitter.amount_ratio = float(DETAIL[emitter_name][quality]) / float(emitter.amount)
	_fur.restart()
	_blood.restart()
	_dust.restart()
	_flash.visible = quality > 0
	_flash.light_energy = 10.0
	_shake_local_camera(0.95)


func _process(delta: float) -> void:
	_age += delta
	if _flash.visible:
		if _age >= FLASH_TIME:
			_flash.visible = false
		else:
			var t := 1.0 - _age / FLASH_TIME
			_flash.light_energy = 10.0 * t * t
	if _age >= TOTAL_DURATION:
		queue_free()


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
	var falloff := clampf(1.0 - (dist - 4.0) / 28.0, 0.15, 1.0)
	player.call_deferred(&"blast_shake", peak * falloff * falloff)


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
