extends Node3D
## The high-bays the Zombies power switch brings on. Its SpotLight3D children
## start dark; when the power comes on they strike up one after another,
## outwards from the switch, each stuttering before it holds (a high-bay's
## driver warming up), as Black Ops' maps light up zone by zone. A new game
## puts them out again. `scripts/zombies_power_switch.gd` calls
## `set_powered` on the group.

const GROUP := &"zombies_power_lights"
## Seconds per metre between the switch and each lamp coming on.
const SPREAD := 0.035
## The blinks before a lamp holds: (seconds on, seconds off).
const STUTTER: Array[Vector2] = [Vector2(0.06, 0.12), Vector2(0.05, 0.3), Vector2(0.1, 0.08)]

var _powered := false


func _ready() -> void:
	add_to_group(GROUP)
	for light: Node in get_children():
		if light is Light3D:
			light.set_meta(&"energy", light.light_energy)
			light.visible = false


## Turns the lamps on (spreading out from `origin`) or off.
func set_powered(on: bool, origin := Vector3.ZERO, animate := true) -> void:
	if on == _powered:
		return
	_powered = on
	for light: Node in get_children():
		if not light is Light3D:
			continue
		var lamp := light as Light3D
		if not on or not animate:
			lamp.visible = on
			continue
		var delay := lamp.global_position.distance_to(origin) * SPREAD
		var tween := create_tween()
		tween.tween_interval(delay)
		for blink: Vector2 in STUTTER:
			tween.tween_callback(lamp.set_visible.bind(true))
			tween.tween_interval(blink.x)
			tween.tween_callback(lamp.set_visible.bind(false))
			tween.tween_interval(blink.y)
		tween.tween_callback(lamp.set_visible.bind(true))


func is_powered() -> bool:
	return _powered
