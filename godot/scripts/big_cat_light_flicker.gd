extends Node
## Briefly flickers the map's lights when The Big Cat arrives, then restores
## every light's exact original energy. Follows Black Ops' Panzer/Brutus
## arrival atmosphere without touching lightmaps or adding new lights.

const DURATION := 1.4

var _age := 0.0
## Entries of {"light": Light3D, "energy": float, "phase": float}.
var _lights: Array[Dictionary] = []


func _ready() -> void:
	var root := get_tree().current_scene if get_tree() != null else null
	if root == null:
		queue_free()
		return
	var idx := 0
	for node: Node in root.find_children("*", "Light3D", true, false):
		var light := node as Light3D
		if light == null or not light.visible:
			continue
		if light.is_in_group(&"big_cat_vfx"):
			continue
		_lights.append({"light": light, "energy": light.light_energy, "phase": float(idx) * 1.7})
		idx += 1
	if _lights.is_empty():
		queue_free()


func _process(delta: float) -> void:
	_age += delta
	if _age >= DURATION:
		_restore()
		queue_free()
		return
	var envelope := sin(clampf(_age / DURATION, 0.0, 1.0) * PI)
	for entry in _lights:
		var light: Light3D = entry["light"]
		if not is_instance_valid(light):
			continue
		var base_energy: float = entry["energy"]
		var phase: float = entry["phase"]
		var dip := 0.5 + 0.5 * sin(_age * 37.0 + phase) * sin(_age * 19.0 + phase * 0.5)
		var factor := lerpf(1.0, 0.25 + 0.75 * dip, envelope * 0.85)
		light.light_energy = base_energy * factor


func _exit_tree() -> void:
	_restore()


func _restore() -> void:
	for entry in _lights:
		var light: Light3D = entry["light"]
		if is_instance_valid(light):
			light.light_energy = float(entry["energy"])
	_lights.clear()
