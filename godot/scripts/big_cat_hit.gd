extends Node3D
## Hit effect on The Big Cat, pooled and reused on the boss node:
## - body hits: dark red blood droplets + blood mist (matching #502 `impact.tscn`)
##   plus tumbling lynx-point cream/grey fur tufts;
## - fur clump shed / mask tear: larger burst of matted fur tufts + mist;
## - weak-spot hits (exposed head/eyes): bright icy-cyan/white electrical-bone
##   sparks + crisp flash so players immediately read weak-spot hits.

const Billows := preload("res://scripts/billows.gd")

const LIFETIME := 1.4
const FLASH_TIME := 0.1
const DETAIL := {
	&"FurTufts": [8, 14, 22],
	&"BloodDrops": [8, 12, 18],
	&"BloodMist": [2, 3, 4],
	&"WeakSparks": [12, 22, 32],
}

var _age := LIFETIME
var _flash_left := 0.0

@onready var _fur: GPUParticles3D = $FurTufts
@onready var _blood_drops: GPUParticles3D = $BloodDrops
@onready var _blood_mist: GPUParticles3D = $BloodMist
@onready var _weak_sparks: GPUParticles3D = $WeakSparks
@onready var _flash: OmniLight3D = $WeakFlash


func _ready() -> void:
	_flash.add_to_group(&"big_cat_vfx")
	_flash.visible = false
	visible = false
	set_process(false)


func busy() -> bool:
	return _age < LIFETIME


## Plays the hit burst along `normal`. `weak_spot` fires the icy spark/crunch
## burst; `heavy_fur` bursts extra matted fur clumps (mask tear / fur tier shed).
func setup(normal: Vector3, weak_spot := false, heavy_fur := false) -> void:
	var up := normal.normalized() if normal.length_squared() > 0.0 else Vector3.UP
	var reference := Vector3.UP if absf(up.dot(Vector3.UP)) < 0.99 else Vector3.FORWARD
	var x := reference.cross(up).normalized()
	global_basis = Basis(x, up, x.cross(up))

	var quality := _quality()
	var mist_mat := (_blood_mist.draw_pass_1 as QuadMesh).material as ShaderMaterial
	mist_mat.set_shader_parameter(&"sun_direction", Billows.sun_toward(self))
	_blood_mist.set_instance_shader_parameter(&"variant", 2.0)

	var fur_mult := 1.6 if heavy_fur else 1.0
	for emitter_name: StringName in DETAIL:
		var emitter := get_node(NodePath(emitter_name)) as GPUParticles3D
		var count := float(DETAIL[emitter_name][quality])
		if emitter_name == &"FurTufts":
			count *= fur_mult
		emitter.amount_ratio = clampf(count / float(emitter.amount), 0.1, 1.0)

	visible = true
	_age = 0.0
	_fur.visible = true
	_fur.restart()
	_blood_drops.visible = true
	_blood_drops.restart()
	_blood_mist.visible = true
	_blood_mist.restart()

	_weak_sparks.visible = weak_spot or heavy_fur
	if _weak_sparks.visible:
		var spark_mat := _weak_sparks.draw_pass_1.surface_get_material(0) as ShaderMaterial
		spark_mat.set_shader_parameter(
			&"color", Color(0.55, 0.92, 1.0, 1.0) if weak_spot else Color(1.0, 0.88, 0.72, 1.0)
		)
		_weak_sparks.restart()
		_flash.visible = quality > 0
		_flash.light_color = Color(0.55, 0.92, 1.0) if weak_spot else Color(1.0, 0.85, 0.7)
		_flash.light_energy = 7.0 if weak_spot else 4.0
		_flash_left = FLASH_TIME
	else:
		_flash.visible = false
		_flash_left = 0.0
	set_process(true)


func _process(delta: float) -> void:
	_age += delta
	if _flash_left > 0.0:
		_flash_left = maxf(_flash_left - delta, 0.0)
		var t := _flash_left / FLASH_TIME
		_flash.light_energy = 7.0 * t * t
		if _flash_left <= 0.0:
			_flash.visible = false
	if _age >= LIFETIME:
		visible = false
		set_process(false)


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
