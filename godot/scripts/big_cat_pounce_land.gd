extends Node3D
## Heavy ground impact dust ring, rising billows, rubble chips (`chip.glb`), and
## camera shake when The Big Cat lands from a pounce.

const Billows := preload("res://scripts/billows.gd")
const Explosion := preload("res://scripts/explosion.gd")

const TOTAL_DURATION := 4.5
const SHAKE_RADIUS := 22.0
const DETAIL := {
	&"DustRing": [6, 10, 14],
	&"DustPlume": [4, 6, 8],
	&"Debris": [12, 20, 32],
}

static var _billow_hard: ShaderMaterial

var _age := 0.0

@onready var _ring: GPUParticles3D = $DustRing
@onready var _plume: GPUParticles3D = $DustPlume
@onready var _debris: GPUParticles3D = $Debris


func _ready() -> void:
	var quality := _quality()
	var quad := _ring.draw_pass_1 as QuadMesh
	if _billow_hard == null:
		_billow_hard = quad.material as ShaderMaterial
	var mat := Billows.material(_billow_hard, 2 if quality > 1 else 1, quality > 1, self)
	quad.material = mat
	(_plume.draw_pass_1 as QuadMesh).material = mat
	_debris.draw_pass_1 = Explosion.chip_mesh()
	var debris_mat := _debris.process_material as ShaderMaterial
	debris_mat.set_shader_parameter(&"floor_y", global_position.y)
	for emitter_name: StringName in DETAIL:
		var emitter := get_node(NodePath(emitter_name)) as GPUParticles3D
		emitter.amount_ratio = float(DETAIL[emitter_name][quality]) / float(emitter.amount)
	for emitter: GPUParticles3D in [_ring, _plume]:
		emitter.set_instance_shader_parameter(&"ground_y", global_position.y - 0.15)
	_ring.restart()
	_plume.restart()
	_debris.restart()
	_shake_local_camera(0.85)


func _process(delta: float) -> void:
	_age += delta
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
	if dist > SHAKE_RADIUS:
		return
	var falloff := clampf(1.0 - (dist - 3.0) / (SHAKE_RADIUS - 3.0), 0.0, 1.0)
	player.call_deferred(&"blast_shake", peak * falloff * falloff)


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
