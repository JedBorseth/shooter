extends SceneTree
## Screenshots of the zombie and hound bodies in Warehouse's night lighting,
## for the character art: each zombie body close up, a zombie and a hound at
## 2, 6, and 15 m by a fire, in moonlight, and in shade, idle, walking,
## running, attacking, and dying, and a horde. Drawn as the client draws the
## server's (`Zombie.net_apply`, `Hound.net_apply`). Needs a GPU and a display
## (or Xvfb):
##   CAPTURE_DIR=/path/to/out godot --path godot --resolution 1600x900 \
##     --audio-driver Dummy --script res://tests/capture_zombie_characters.gd
## CAPTURE_PRESET picks the graphics preset (0 Low, 1 Medium, 2 High; default
## 1). CAPTURE_SETS limits the sets (comma-separated: bodies, heads, gore,
## zombie, hound, horde, scout, bigcat, zones; all but scout, bigcat, and
## zones by default). `heads` shoots each body's face three times, each a new
## zombie with its own head shape mix and hair; `gore` shoots each body with
## all its gore on (the open chest, the torn-off jaw, the lost forearm).
## `bigcat` shoots the Big Cat by a fire, in moonlight, in the Stock Hall's
## shade with the power off and on, and its face; `zones` stands zombies
## ahead of the player's eye in every zone, with the power off and on.

const ZOMBIE := preload("res://scenes/zombies/zombie.tscn")
const HOUND := preload("res://scenes/zombies/hound.tscn")
const BIG_CAT := preload("res://scenes/zombies/big_cat.tscn")
const BODIES := 5
## Part groups hidden to show all of a body's gore (tools/blender_gore.py):
## the face coverings, the cloth over the chest wound, the lower jaw, the
## forearm, the shoulder, the scalp, and the jaw's second tear (hanging).
const ALL_GORE := (
	(1 << 1) | (1 << 2) | (1 << 6) | (1 << 7) | (1 << 9) | (1 << 11) | (1 << 12) | (1 << 14)
)
## The same with the jaw hanging off one hinge instead of torn off.
const HANGING_JAW := (ALL_GORE & ~(1 << 11)) | (1 << 8)

## Stages: where the subject stands and the direction (yaw, radians, 0 looks
## from +Z toward -Z) the camera looks along. "fire" is lit by the start
## room's burning barrel, "moon" is out in the Field away from the fires
## (on the Field's ground: past its fence there is no floor to fall on, so a
## body dying there sank through), "shade" is the Stock Hall's dark racking.
const STAGES := {
	"fire": [Vector3(28.0, 0.0, -16.0), 1.18],
	"moon": [Vector3(2.0, 0.05, -31.0), 1.57],
	"shade": [Vector3(20.0, 0.0, 10.0), 1.57],
}
const DISTANCES := [2.0, 6.0, 15.0]
## The Big Cat's stages: where it stands and the yaw the camera looks along
## (as `STAGES`). "fire" is the Field's burning sedan, "moon" the open Field,
## "shade" the Stock Hall's racking under the roof.
const CAT_STAGES := {
	"fire": [Vector3(-24.0, 0.05, -26.0), -0.64],
	"moon": [Vector3(2.0, 0.05, -31.0), 1.57],
	"shade": [Vector3(20.0, 0.0, 12.0), 1.57],
}
## One eye per zone, as the map viewer names them: where the player's feet
## stand and the heading looked along (degrees, 0 is -Z, 90 is +X).
const ZONE_VIEWS := {
	"office": [Vector3(36.5, 0.0, -13.8), -40.0],
	"production": [Vector3(12.0, 0.0, -13.0), -90.0],
	"hall_aisle": [Vector3(34.0, 0.0, 16.0), -90.0],
	"hall_breach": [Vector3(13.0, 0.0, 12.0), 0.0],
	"hall_west": [Vector3(-12.0, 0.0, 6.0), 180.0],
	"hall_south": [Vector3(2.0, 0.0, 28.0), 90.0],
	"docks": [Vector3(32.0, -1.25, 40.0), -90.0],
	"field_west": [Vector3(-28.0, 0.05, -40.0), 90.0],
	"field_north": [Vector3(6.0, 0.05, -34.0), -90.0],
}

var _out := OS.get_environment("CAPTURE_DIR")
var _sets := OS.get_environment("CAPTURE_SETS")
var _camera: Camera3D
var _arena: Node3D
## The next zombie's seed (`SoldierRig.seed`: its garment colours, face,
## gore, and stride phase). Each set starts from its own, so every run, on
## every preset, draws the same zombies: a capture compared with an earlier
## one shows what changed, not a new roll of colours (an audit once read a
## charcoal jacket as a Medium regression; it was another zombie's colours).
var _seed := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if _out.is_empty():
		push_error("Set CAPTURE_DIR to an output directory.")
		quit(1)
		return
	DirAccess.make_dir_recursive_absolute(_out)
	var settings: Node = root.get_node("Settings")
	settings.path = "user://capture_zombie_characters.cfg"
	var preset := OS.get_environment("CAPTURE_PRESET")
	settings.set_graphics_preset(int(preset) if not preset.is_empty() else 1)
	_arena = (load("res://scenes/warehouse.tscn") as PackedScene).instantiate()
	root.add_child(_arena)
	current_scene = _arena
	var director := _arena.get_node_or_null("Director")
	if director != null:
		director.set_physics_process(false)
	var player := _arena.get_node("Player") as FpsPlayer
	player.set_input_enabled(false)
	_hide_hud(root)
	_camera = Camera3D.new()
	_arena.add_child(_camera)
	_camera.make_current()
	_camera.fov = 50.0
	await _frames(30)
	if _wants("scout", false):
		await _scout()
	if _wants("bodies"):
		await _bodies()
	if _wants("heads"):
		await _heads()
	if _wants("gore"):
		await _gore()
	if _wants("zombie"):
		await _zombie_states()
	if _wants("hound"):
		await _hound_states()
	if _wants("horde"):
		await _horde()
	if _wants("perf", false):
		await _perf()
	# Zones first: the Big Cat's last stage turns the power on.
	if _wants("zones", false):
		await _zones()
	if _wants("bigcat", false):
		await _big_cat()
	settings.reset_to_defaults()
	DirAccess.remove_absolute(
		ProjectSettings.globalize_path("user://capture_zombie_characters.cfg")
	)
	quit(0)


## Turns the power on at once: the drinks and the high-bays it brings on.
func _power_on() -> void:
	var machines := _arena.get_node_or_null("DrinkMachines")
	if machines != null:
		for machine: Node in machines.get_children():
			machine.call("set_powered", true)
	for lights: Node in _arena.find_children("PowerLights", "", true, false):
		lights.call("set_powered", true, Vector3.ZERO, false)


func _hide_hud(node: Node) -> void:
	for child in node.get_children():
		if child is CanvasLayer:
			# The HUD shows itself again; move it off screen as well.
			(child as CanvasLayer).visible = false
			(child as CanvasLayer).offset = Vector2(-100000, -100000)
		elif child is Control:
			(child as Control).visible = false
		# Layers nest (the crosshair draws on its own over the HUD).
		_hide_hud(child)


func _wants(section: String, default := true) -> bool:
	if _sets.is_empty():
		return default
	return section in _sets.split(",")


## The floor under `at` (the map's collision).
func _floor(at: Vector3) -> Vector3:
	var space := _arena.get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.create(at + Vector3.UP * 3.0, at + Vector3.DOWN * 6.0)
	query.collision_mask = 1
	var hit := space.intersect_ray(query)
	return hit.position if not hit.is_empty() else at


## Whether nothing stands between `a` and `b` (every collision layer).
func _clear(a: Vector3, b: Vector3) -> bool:
	var query := PhysicsRayQueryParameters3D.create(a, b)
	query.collision_mask = 0xFFFFFFFF
	query.hit_back_faces = true
	var hit := _arena.get_world_3d().direct_space_state.intersect_ray(query)
	return hit.is_empty() or (hit.position - b).length() < 0.3 or hit.collider is CharacterBody3D


## Looks along `yaw` (or the nearest clear direction to it) at `target`
## from `distance` away, at eye height.
func _frame(target: Vector3, yaw: float, distance: float, height := 1.55) -> void:
	if distance > 3.0:
		for turn: float in [0.0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.2, -1.2]:
			var b := Vector3(sin(yaw + turn), 0, cos(yaw + turn))
			if _clear(target + Vector3.UP * 1.0, target + b * distance + Vector3.UP * height):
				yaw += turn
				break
	var back := Vector3(sin(yaw), 0, cos(yaw))
	var look := target + Vector3.UP * (1.0 if distance > 3.0 else 1.25)
	_camera.fov = 50.0 if distance > 3.0 else 40.0
	_camera.global_position = target + back * distance + Vector3.UP * height
	_camera.look_at(look)


## Open distance (m) from `at` along each of 16 directions, at eye height.
func _free(at: Vector3) -> String:
	var space := _arena.get_world_3d().direct_space_state
	var out := []
	for k in 16:
		var yaw := k * TAU / 16.0
		var back := Vector3(sin(yaw), 0, cos(yaw))
		var from := at + Vector3.UP * 1.5
		var query := PhysicsRayQueryParameters3D.create(from, from + back * 30.0)
		var hit := space.intersect_ray(query)
		out.append(
			"%.2f:%.0f" % [yaw, (hit.position - from).length() if not hit.is_empty() else 30.0]
		)
	return " ".join(out)


func _scout() -> void:
	for spot: Vector3 in [
		Vector3(30.6, 0, -18.4),
		Vector3(28.0, 0, -16.0),
		Vector3(23.0, 0, -15.0),
		Vector3(23.0, 0, -28.0),
		Vector3(-36.0, 0, -42.0),
		Vector3(-20.0, 0, -40.0),
		Vector3(-15.0, 0, -28.0),
		Vector3(4.0, 0, 18.0),
		Vector3(20.0, 0, 10.0),
		Vector3(0.0, 0, 10.0),
		Vector3(-5.0, 0, 25.0),
	]:
		print("FREE ", spot, " floor ", _floor(spot), " ", _free(_floor(spot)))
	for stage: String in STAGES:
		var at := _floor(STAGES[stage][0])
		for k in 4:
			_frame(at, STAGES[stage][1] + k * PI * 0.5, 6.0)
			await _shot("scout_%s_%d" % [stage, k])
		_camera.global_position = at + Vector3(0, 25, 0.01)
		_camera.look_at(at)
		await _shot("scout_%s_top" % stage)


func _zombie(at: Vector3, yaw: float, body := -1, hidden := -1) -> Zombie:
	var zombie := ZOMBIE.instantiate() as Zombie
	zombie.get_node("Soldier").set("seed", _seed)
	_seed += 1
	if body >= 0:
		zombie.get_node("Soldier").set("body", body)
	if hidden >= 0:
		zombie.get_node("Soldier").set("hidden", hidden)
	_arena.add_child(zombie)
	# Yaw 0 faces -Z; the camera looks along `yaw`, so face it.
	zombie.net_apply(at, yaw + PI, Vector3.ZERO, false)
	return zombie


## Where the zombie's head is now.
func _head(zombie: Node3D) -> Vector3:
	return _bone(zombie, "Head", Vector3.UP * 0.08)


## Where `bone` of the first skeleton under `node` is now.
func _bone(node: Node, bone_name: String, offset := Vector3.ZERO) -> Vector3:
	for found in node.find_children("*", "Skeleton3D", true, false):
		var skeleton := found as Skeleton3D
		var bone := skeleton.find_bone(bone_name)
		if bone >= 0:
			return skeleton.global_transform * (skeleton.get_bone_global_pose(bone).origin + offset)
	return (node as Node3D).global_position + Vector3.UP


## Moves `zombie` on the spot at `speed` for `frames` frames.
func _move(zombie: Zombie, speed: float, frames: int) -> void:
	var ahead := Vector3(-sin(zombie.facing()), 0, -cos(zombie.facing()))
	for f in frames:
		zombie.net_apply(
			zombie.global_position, zombie.facing(), ahead * speed, speed > 0.0 and speed < 2.5
		)
		await process_frame


## Every body, front and three-quarter, close by the fire, then the faces.
func _bodies() -> void:
	_seed = 100
	var stage: Array = STAGES["fire"]
	var at := _floor(stage[0])
	var yaw: float = stage[1]
	for body in BODIES:
		var zombie := _zombie(at, yaw, body)
		await _move(zombie, 0.0, 20)
		_frame(at, yaw, 2.4)
		await _shot("body%d_front" % body)
		_frame(at, yaw + 0.8, 2.4)
		await _shot("body%d_three_quarter" % body)
		_frame(at, yaw + PI, 2.4)
		await _shot("body%d_back" % body)
		var ahead := Vector3(sin(yaw), 0, cos(yaw))
		var head := _head(zombie)
		_camera.fov = 35.0
		# The hunched head looks down: look up into the face from below.
		_camera.global_position = head + ahead * 0.8 + Vector3.DOWN * 0.3
		_camera.look_at(head + Vector3.DOWN * 0.08)
		await _shot("body%d_face" % body)
		zombie.free()
		await _frames(2)


## Each body's face three times over, front and side: each a new zombie, so a
## new face (its own mix of the body's head shapes) and its own hair.
func _heads() -> void:
	_seed = 200
	var stage: Array = STAGES["fire"]
	var at := _floor(stage[0])
	var yaw: float = stage[1]
	var ahead := Vector3(sin(yaw), 0, cos(yaw))
	var side := Vector3(cos(yaw), 0, -sin(yaw))
	_camera.fov = 35.0
	for body in BODIES:
		for k in 3:
			var zombie := _zombie(at, yaw, body)
			await _move(zombie, 0.0, 20)
			var head := _head(zombie)
			_camera.global_position = head + ahead * 0.75 + Vector3.DOWN * 0.25
			_camera.look_at(head + Vector3.DOWN * 0.08)
			await _shot("head%d_%d_front" % [body, k])
			_camera.global_position = head + (ahead * 0.45 + side * 0.6) + Vector3.UP * 0.05
			_camera.look_at(head + Vector3.DOWN * 0.06)
			await _shot("head%d_%d_side" % [body, k])
			zombie.free()
			await _frames(2)
	_camera.fov = 50.0


## Each body with all its gore: front, three-quarter from each side, and the
## face from below.
func _gore() -> void:
	_seed = 300
	var stage: Array = STAGES["fire"]
	var at := _floor(stage[0])
	var yaw: float = stage[1]
	for body in BODIES:
		var zombie := _zombie(at, yaw, body, ALL_GORE)
		await _move(zombie, 0.0, 20)
		_frame(at, yaw, 2.2)
		await _shot("gore%d_front" % body)
		_frame(at, yaw + 0.8, 2.2)
		await _shot("gore%d_left" % body)
		_frame(at, yaw - 0.8, 2.2)
		await _shot("gore%d_right" % body)
		var ahead := Vector3(sin(yaw), 0, cos(yaw))
		var head := _head(zombie)
		_camera.fov = 35.0
		_camera.global_position = head + ahead * 0.8 + Vector3.DOWN * 0.3
		_camera.look_at(head + Vector3.DOWN * 0.1)
		await _shot("gore%d_face" % body)
		# The scalp and shoulders from above, a little in front.
		_camera.global_position = head + ahead * 0.25 + Vector3.UP * 0.6
		_camera.look_at(head)
		await _shot("gore%d_scalp" % body)
		_camera.fov = 50.0
		zombie.free()
		await _frames(2)
		zombie = _zombie(at, yaw, body, HANGING_JAW)
		await _move(zombie, 0.0, 20)
		head = _head(zombie)
		_camera.fov = 35.0
		_camera.global_position = head + ahead * 0.8 + Vector3.DOWN * 0.3
		_camera.look_at(head + Vector3.DOWN * 0.1)
		await _shot("gore%d_jaw2" % body)
		_camera.fov = 50.0
		zombie.free()
		await _frames(2)


func _zombie_states() -> void:
	_seed = 400
	for stage: String in STAGES:
		var at := _floor(STAGES[stage][0])
		var yaw: float = STAGES[stage][1]
		# Facing the camera.
		var zombie := _zombie(at, yaw, 0)
		for d: float in DISTANCES:
			await _move(zombie, 0.0, 20)
			_frame(at, yaw, d)
			await _shot("zombie_%s_%dm_idle" % [stage, int(d)])
			await _move(zombie, 1.4, 25)
			await _shot("zombie_%s_%dm_walk" % [stage, int(d)])
			await _move(zombie, 5.5, 25)
			await _shot("zombie_%s_%dm_run" % [stage, int(d)])
		_frame(at, yaw + 1.1, 2.6)
		await _move(zombie, 0.0, 15)
		zombie.net_swing()
		# The lunge: rearing back, the hit (0.45 s), the backhand.
		await _seconds(0.2)
		await _shot("zombie_%s_attack_windup" % stage)
		await _seconds(0.23)
		await _shot("zombie_%s_attack" % stage)
		await _seconds(0.17)
		await _shot("zombie_%s_attack_follow" % stage)
		await _seconds(0.6)
		# A heavy hit staggers it.
		zombie.react_to_hit(Vector3(-sin(yaw), 0, -cos(yaw)), false, at, 2, 12.0)
		await _seconds(0.12)
		await _shot("zombie_%s_stagger" % stage)
		await _seconds(0.25)
		await _shot("zombie_%s_stagger_late" % stage)
		await _seconds(0.5)
		var hit := Vector3(-sin(yaw), 0, -cos(yaw))
		# The rig leaves the zombie for the corpse yard as it falls.
		var rig := zombie.get_node("Soldier")
		zombie.net_die(hit, 1, 2.0)
		await _seconds(0.25)
		var hips := _bone(rig, "Hips")
		_frame(hips, yaw + 1.1, 3.2, 1.0)
		_camera.look_at(hips + Vector3.UP * 0.3)
		await _shot("zombie_%s_dying" % stage)
		await _seconds(1.8)
		hips = _bone(rig, "Hips")
		_frame(Vector3(hips.x, at.y, hips.z), yaw + 1.1, 2.6, 1.6)
		_camera.look_at(hips)
		await _shot("zombie_%s_dead" % stage)
		for corpse in _arena.get_tree().get_nodes_in_group("zombies"):
			corpse.queue_free()
		await _frames(2)


func _hound(at: Vector3, yaw: float) -> Node3D:
	var hound := HOUND.instantiate() as Node3D
	_arena.add_child(hound)
	hound.call("net_apply", at, yaw + PI, Vector3.ZERO)
	hound.set_meta("yaw", yaw + PI)
	return hound


## Runs `hound` on the spot toward the camera that looks along `yaw`.
func _hound_move(hound: Node3D, yaw: float, speed: float, frames: int) -> void:
	var ahead := Vector3(sin(yaw), 0, cos(yaw))
	for f in frames:
		hound.call("net_apply", hound.global_position, yaw + PI, ahead * speed)
		await process_frame


func _hound_states() -> void:
	for stage: String in STAGES:
		var at := _floor(STAGES[stage][0])
		var yaw: float = STAGES[stage][1]
		var hound := _hound(at, yaw)
		for d: float in DISTANCES:
			await _hound_move(hound, yaw, 0.0, 20)
			_frame(at, yaw, d, 1.2 if d < 3.0 else 1.55)
			_camera.look_at(at + Vector3.UP * 0.55)
			await _shot("hound_%s_%dm_idle" % [stage, int(d)])
			await _hound_move(hound, yaw, 6.2, 17)
			await _shot("hound_%s_%dm_run" % [stage, int(d)])
		# Side on, galloping, then a bite, then its death.
		_frame(at, yaw + PI * 0.5, 2.4, 1.0)
		_camera.look_at(at + Vector3.UP * 0.5)
		await _hound_move(hound, yaw, 6.2, 13)
		await _shot("hound_%s_side_run" % stage)
		await _hound_move(hound, yaw, 0.0, 10)
		hound.call("net_swing")
		await _frames(5)
		_frame(at, yaw + 0.6, 1.8, 0.9)
		_camera.look_at(at + Vector3.UP * 0.6)
		await _shot("hound_%s_bite" % stage)
		await _seconds(0.5)
		_camera.fov = 35.0
		var ahead := Vector3(sin(yaw), 0, cos(yaw))
		_camera.global_position = at + ahead * 1.1 + Vector3.UP * 0.8
		_camera.look_at(at + Vector3.UP * 0.7 - ahead * 0.6)
		await _shot("hound_%s_head" % stage)
		hound.call("net_die")
		await _seconds(0.2)
		_frame(at, yaw, 2.4, 1.1)
		_camera.look_at(at + Vector3.UP * 0.4)
		await _shot("hound_%s_dying" % stage)
		await _seconds(1.0)
		if is_instance_valid(hound):
			hound.queue_free()
		await _frames(2)


## A horde of 24 walking at the camera by the fire and in the Field, and a
## pack of hounds among them.
func _horde() -> void:
	# The same scatter every run.
	seed(1234)
	for stage: String in ["fire", "moon"]:
		var at := _floor(STAGES[stage][0])
		var yaw: float = STAGES[stage][1]
		var ahead := Vector3(sin(yaw), 0, cos(yaw))
		var side := ahead.cross(Vector3.UP)
		var zombies: Array[Zombie] = []
		_seed = 500 if stage == "fire" else 550
		for i in 24:
			var row := i / 6
			var spot := at - ahead * (row * 1.6 + randf() * 0.6) + side * ((i % 6) - 2.5) * 1.1
			var zombie := _zombie(_floor(spot), yaw + randf_range(-0.3, 0.3))
			zombies.append(zombie)
		for f in 45:
			for i in zombies.size():
				var zombie := zombies[i]
				# Each its own share of the gait's speed, as the server's
				# (shooter_sim::zombies::chase::SPEED_JITTER, 8% either way):
				# at one speed for all, the horde strode in step. A third run.
				var jitter := 1.0 + 0.08 * (float(i * 7 % 17) / 8.0 - 1.0)
				var speed := (1.4 if i % 3 != 0 else 4.0) * jitter
				var dir := Vector3(-sin(zombie.facing()), 0, -cos(zombie.facing()))
				zombie.net_apply(zombie.global_position, zombie.facing(), dir * speed, speed < 2.5)
			await process_frame
		_frame(at, yaw, 4.0, 1.6)
		_camera.fov = 60.0
		_camera.look_at(at - ahead * 3.0 + Vector3.UP * 1.0)
		await _shot("horde_%s_near" % stage)
		_frame(at, yaw, 12.0, 1.8)
		_camera.fov = 50.0
		_camera.look_at(at - ahead * 3.0 + Vector3.UP * 0.8)
		await _shot("horde_%s_far" % stage)
		for zombie in zombies:
			zombie.queue_free()
		await _frames(3)


## GPU and frame time (ms) with 24 zombies and 4 hounds on screen by the
## fire and in the Field, against the same views empty: the horde's cost.
func _perf() -> void:
	_seed = 600
	var viewport := root.get_viewport().get_viewport_rid()
	RenderingServer.viewport_set_measure_render_time(viewport, true)
	var rows := []
	for stage: String in ["fire", "moon"]:
		var at := _floor(STAGES[stage][0])
		var yaw: float = STAGES[stage][1]
		var ahead := Vector3(sin(yaw), 0, cos(yaw))
		var side := ahead.cross(Vector3.UP)
		_frame(at, yaw, 4.0, 1.6)
		_camera.fov = 70.0
		_camera.look_at(at - ahead * 3.0 + Vector3.UP * 1.0)
		var empty := await _measure(viewport, 240)
		var bodies: Array[Node3D] = []
		for i in 24:
			var spot := at - ahead * ((i / 6) * 1.6 + (i % 2) * 0.5) + side * ((i % 6) - 2.5) * 1.1
			bodies.append(_zombie(_floor(spot), yaw + (i % 5 - 2) * 0.1))
		for i in 4:
			var spot := at - ahead * 1.0 + side * (i - 1.5) * 1.6
			bodies.append(_hound(_floor(spot), yaw))
		for f in 60:
			_walk_all(bodies)
			await process_frame
		var full := await _measure(viewport, 240, bodies)
		rows.append(
			(
				"%s: empty gpu %.2f (p95 %.2f) frame %.2f | horde gpu %.2f (p95 %.2f) frame %.2f"
				% [stage, empty[0], empty[1], empty[2], full[0], full[1], full[2]]
			)
		)
		for body in bodies:
			body.queue_free()
		await _frames(5)
	for row: String in rows:
		print("PERF ", row)


func _walk_all(bodies: Array[Node3D]) -> void:
	for body in bodies:
		if body is Zombie:
			var zombie := body as Zombie
			var dir := Vector3(-sin(zombie.facing()), 0, -cos(zombie.facing()))
			zombie.net_apply(zombie.global_position, zombie.facing(), dir * 1.4, true)
		else:
			body.call("net_apply", body.global_position, body.get_meta("yaw", 0.0), Vector3.ZERO)


## Mean and 95th percentile GPU time and mean frame time over `count` frames.
func _measure(viewport: RID, count: int, bodies: Array[Node3D] = []) -> Array:
	var gpu := []
	var frame := 0.0
	for i in 30 + count:
		_walk_all(bodies)
		var t := Time.get_ticks_usec()
		await RenderingServer.frame_post_draw
		if i >= 30:
			gpu.append(RenderingServer.viewport_get_measured_render_time_gpu(viewport))
			frame += (Time.get_ticks_usec() - t) / 1000.0
	gpu.sort()
	var mean := 0.0
	for g: float in gpu:
		mean += g
	return [mean / gpu.size(), gpu[int(gpu.size() * 0.95)], frame / count]


func _shot(name: String) -> void:
	_hide_hud(root)
	await process_frame
	await process_frame
	await RenderingServer.frame_post_draw
	var path := _out.path_join(name + ".png")
	root.get_viewport().get_texture().get_image().save_png(path)
	print("saved ", path)


func _frames(count: int) -> void:
	for i in count:
		await process_frame


func _seconds(s: float) -> void:
	var until := Time.get_ticks_msec() + int(s * 1000.0)
	while Time.get_ticks_msec() < until:
		await process_frame


## The Big Cat at 10 and 18 m by a fire, in moonlight, and in shade, front
## and three-quarter, then in shade with the power on, and its face.
func _big_cat() -> void:
	var cat := BIG_CAT.instantiate() as Node3D
	_arena.add_child(cat)
	var stages := CAT_STAGES.duplicate()
	stages["power"] = CAT_STAGES["shade"]
	for stage: String in ["fire", "moon", "shade", "power"]:
		if stage == "power":
			_power_on()
			await _seconds(0.5)
		var at := _floor(stages[stage][0])
		var yaw: float = stages[stage][1]
		cat.call("net_apply", at, yaw + PI, Vector3.ZERO, 2, 1.0, 1.0)
		await _frames(20)
		for d: float in [10.0, 18.0]:
			_frame(at, yaw, d, 1.68)
			_camera.fov = 50.0
			_camera.look_at(at + Vector3.UP * 2.6)
			await _shot("bigcat_%s_%dm" % [stage, int(d)])
		cat.call("net_apply", at, yaw + PI + 0.75, Vector3.ZERO, 2, 1.0, 1.0)
		await _frames(10)
		_frame(at, yaw, 11.0, 1.68)
		_camera.fov = 50.0
		_camera.look_at(at + Vector3.UP * 2.4)
		await _shot("bigcat_%s_three_quarter" % stage)
		if stage == "fire":
			cat.call("net_apply", at, yaw + PI, Vector3.ZERO, 2, 1.0, 1.0)
			await _frames(10)
			var head := _bone(cat, "head")
			var back := Vector3(sin(yaw), 0, cos(yaw))
			_camera.fov = 40.0
			_camera.global_position = head + back * 5.0 + Vector3.DOWN * 1.2
			_camera.look_at(head + Vector3.DOWN * 0.4)
			await _shot("bigcat_fire_face")
	cat.queue_free()
	await _frames(3)


## In every zone, power off then on: the view from the player's eye with a
## zombie walking in at 6, 12 and 20 m ahead.
func _zones() -> void:
	_seed = 700
	for power: String in ["off", "on"]:
		if power == "on":
			_power_on()
			await _seconds(0.5)
		for zone: String in ZONE_VIEWS:
			var feet: Vector3 = ZONE_VIEWS[zone][0]
			var heading := deg_to_rad(ZONE_VIEWS[zone][1])
			var ahead := Vector3(sin(heading), 0, -cos(heading))
			var side := ahead.cross(Vector3.UP)
			var zombies: Array[Node3D] = []
			for i in 3:
				var d: float = [6.0, 12.0, 20.0][i]
				var spot := _floor(feet + ahead * d + side * (i - 1) * 1.4 + Vector3.UP * 0.5)
				zombies.append(_zombie(spot, atan2(-ahead.x, -ahead.z)))
			for f in 30:
				_walk_all(zombies)
				await process_frame
			_camera.fov = 59.0
			_camera.global_position = feet + Vector3.UP * 1.68
			_camera.look_at(_camera.global_position + ahead)
			await _shot("zone_%s_power_%s" % [zone, power])
			for zombie in zombies:
				zombie.queue_free()
			await _frames(2)
