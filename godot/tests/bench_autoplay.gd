extends Node
## Plays a match for the CPU benchmark (`cpu_bench.gd -- --play 1`): runs at the
## nearest enemy round what is in the way, shoots at what it sees, throws
## grenades, switches weapons, and reloads, through the same input actions a
## person's keys press. It is no good at the game; it is there so the frames a
## fight stutters on happen while the bench is timing.
##
## It thinks ten times a second and turns its view every frame, so it adds
## almost nothing to the frame it is measured in.

const THINK_SECONDS := 0.1
const EYE := Vector3.UP * 1.5
const WORLD_LAYER := 1
## Headings tried around the straight line to the enemy, in radians.
const HEADINGS: Array[float] = [0.0, 0.5, -0.5, 1.0, -1.0, 1.6, -1.6, 2.3, -2.3]
const FIRE_RANGE := 45.0
## Radians a second the view turns at most.
const TURN_RATE := 9.0

var client: NetClient
var player: FpsPlayer

var _think := 0.0
var _clock := 0.0
var _yaw := 0.0
var _pitch := 0.0
var _want_yaw := 0.0
var _want_pitch := 0.0
var _held := {}
var _taps: Array[StringName] = []
var _last_at := Vector3.ZERO
var _stuck := 0.0
var _detour := 0.0
var _detour_side := 1.0
var _next_swap := 6.0
var _next_throw := 3.0
var _lethal_next := true


func _process(delta: float) -> void:
	_clock += delta
	for action in _taps:
		_send(action, false)
	_taps.clear()
	if not player.is_alive():
		for action: StringName in _held.keys():
			_hold(action, false)
		return
	_think -= delta
	if _think <= 0.0:
		_think = THINK_SECONDS
		_decide()
	var step := TURN_RATE * delta
	_yaw = player.view_yaw()
	_yaw += clampf(angle_difference(_yaw, _want_yaw), -step, step)
	_pitch = move_toward(_pitch, _want_pitch, step)
	player.set_look(_yaw, _pitch)


func _decide() -> void:
	var feet := player.global_position
	var enemy := _nearest_enemy(feet)
	var goal := enemy.global_position if enemy != null else Vector3.ZERO
	var space := player.get_world_3d().direct_space_state
	var to := goal - feet
	var sees := (
		enemy != null and to.length() < FIRE_RANGE and _clear(space, feet + EYE, goal + EYE * 0.8)
	)
	# Stuck on something the rays miss: hop, and go round it for a while.
	_stuck = _stuck + THINK_SECONDS if feet.distance_to(_last_at) < 0.15 else 0.0
	_last_at = feet
	if _stuck > 0.5:
		_stuck = 0.0
		_detour = 1.2
		_detour_side = -_detour_side
		_tap(&"jump")
	_detour = maxf(_detour - THINK_SECONDS, 0.0)

	var heading := atan2(-to.x, -to.z)
	if sees:
		var aim := goal + Vector3.UP * 1.1 - (feet + EYE)
		_want_yaw = heading + sin(_clock * 3.0) * 0.02
		_want_pitch = atan2(aim.y, Vector2(aim.x, aim.z).length())
		_hold(&"sprint", false)
		_hold(&"aim", true)
		_hold(&"move_forward", to.length() > 12.0)
		_hold(&"move_left", sin(_clock * 1.7) > 0.3)
		_hold(&"move_right", sin(_clock * 1.7) < -0.3)
		# Bursts, so every weapon fires whatever its fire mode is.
		_hold(&"fire", fmod(_clock, 0.6) < 0.4)
	else:
		if _detour > 0.0:
			heading += 1.4 * _detour_side
		_want_yaw = _open_heading(space, feet, heading)
		_want_pitch = 0.0
		for action: StringName in [&"aim", &"fire", &"move_left", &"move_right"]:
			_hold(action, false)
		_hold(&"move_forward", true)
		_hold(&"sprint", true)
	if player.magazine() == 0:
		_tap(&"reload")
	if _clock > _next_swap:
		_next_swap = _clock + 7.0
		_tap(&"weapon_next")
	if _clock > _next_throw and enemy != null and to.length() < 35.0:
		_next_throw = _clock + 6.0
		_want_pitch = 0.25
		_tap(&"lethal" if _lethal_next else &"tactical")
		_lethal_next = not _lethal_next


func _nearest_enemy(feet: Vector3) -> Node3D:
	var best: Node3D = null
	var nearest := INF
	for id in client.remote_ids():
		var other: Node3D = client.remote_player(id)
		if other == null or other.get_meta(&"friendly", true):
			continue
		var soldier := other.get_node_or_null(^"Soldier") as Node3D
		if soldier == null or not soldier.visible:
			continue
		var away := feet.distance_squared_to(other.global_position)
		if away < nearest:
			nearest = away
			best = other
	return best


## The heading nearest `wanted` with three metres of room in front of the knees.
func _open_heading(space: PhysicsDirectSpaceState3D, feet: Vector3, wanted: float) -> float:
	var from := feet + Vector3.UP * 0.9
	for turn in HEADINGS:
		var yaw := wanted + turn
		if _clear(space, from, from + Vector3(-sin(yaw), 0.0, -cos(yaw)) * 3.0):
			return yaw
	return wanted + PI


func _clear(space: PhysicsDirectSpaceState3D, from: Vector3, to: Vector3) -> bool:
	var query := PhysicsRayQueryParameters3D.create(from, to, WORLD_LAYER)
	query.exclude = [player.get_rid()]
	return space.intersect_ray(query).is_empty()


func _hold(action: StringName, down: bool) -> void:
	if _held.get(action, false) == down:
		return
	_held[action] = down
	_send(action, down)


func _tap(action: StringName) -> void:
	_send(action, true)
	_taps.append(action)


func _send(action: StringName, down: bool) -> void:
	var event := InputEventAction.new()
	event.action = action
	event.pressed = down
	Input.parse_input_event(event)
