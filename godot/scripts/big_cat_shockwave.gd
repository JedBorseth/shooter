extends Node3D
## Expanding ground-hugging shockwave ring and radial dust burst for The Big
## Cat's slowing yowl (`ROAR_RADIUS = 9.0 m`).

const Billows := preload("res://scripts/billows.gd")

const RING_DURATION := 0.65
const TOTAL_DURATION := 2.6
## Matches `shooter_sim::big_cat::ROAR_RADIUS` (diameter 18 m).
const MAX_DIAMETER := 18.0
const DETAIL := {
	&"DustRing": [6, 10, 14],
}

static var _billow_hard: ShaderMaterial

var _age := 0.0

@onready var _ring: MeshInstance3D = $Ring
@onready var _dust: GPUParticles3D = $DustRing


func _ready() -> void:
	var quality := _quality()
	var quad := _dust.draw_pass_1 as QuadMesh
	if _billow_hard == null:
		_billow_hard = quad.material as ShaderMaterial
	quad.material = Billows.material(_billow_hard, 2 if quality > 1 else 1, quality > 1, self)
	_dust.amount_ratio = float(DETAIL[&"DustRing"][quality]) / float(_dust.amount)
	_dust.set_instance_shader_parameter(&"ground_y", global_position.y - 0.1)
	_ring.scale = Vector3(MAX_DIAMETER, 1.0, MAX_DIAMETER)
	_set_progress(0.0)
	_dust.restart()
	_shake_local_camera(0.45)


func _process(delta: float) -> void:
	_age += delta
	if _age <= RING_DURATION:
		var t := clampf(_age / RING_DURATION, 0.0, 1.0)
		_set_progress(1.0 - pow(1.0 - t, 1.6))
	else:
		_ring.visible = false
	if _age >= TOTAL_DURATION:
		queue_free()


func _set_progress(progress: float) -> void:
	var mat := _ring.material_override as ShaderMaterial
	if mat != null:
		mat.set_shader_parameter(&"progress", progress)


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
	if dist > 16.0:
		return
	var falloff := clampf(1.0 - dist / 16.0, 0.0, 1.0)
	player.call_deferred(&"blast_shake", peak * falloff * falloff)


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
