extends SceneTree
## Audio bench: plays one sound source at a time through the game's own mixer
## (buses, occlusion, distance rules, panning) and records it, so how loud,
## bright, and wide a thing is in play can be measured instead of guessed:
## another player's steps by distance and side, a teammate's, your own, steps
## under your own gunfire, suppressed and open shots, handling, a frag.
##
##   godot --headless --path godot --script res://tests/audio_bench.gd -- --out DIR [--only a,b]
##
## Every gun at every range (`gun_*`) and in your own hands (`mine_*`) takes a
## quarter of an hour, so those run only when `--only` names them.
##
## It writes `<case>.<bus>.wav` per case and `levels.json` (the bus faders).
## `tools/audio_bench.py DIR` turns them into numbers.

const PLAYER_SCENE := preload("res://scenes/player.tscn")
const REMOTE_SCENE := preload("res://scenes/remote_player.tscn")
const Stems := preload("res://tests/audio_stems.gd")
## The listener stands here, facing -Z.
const HOME := Vector3(0, 0.05, 0)
const GUNS: PackedStringArray = [
	"m4",
	"ak47",
	"kr12",
	"br3",
	"dm7",
	"m40",
	"lsw6",
	"pdw9",
	"cq10",
	"m1911",
	"bp9",
	"m870",
	"sg12"
]
const GUN_RANGES: Array[int] = [5, 10, 20, 35, 50, 75, 100, 150]

var _out := ""
var _only: PackedStringArray = []
var _stems: Stems
var _level: Node3D
var _player: FpsPlayer
var _remote: RemotePlayer
var _shots := 0
var _wounded := false


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	for i in args.size() - 1:
		if args[i] == "--out":
			_out = args[i + 1]
		elif args[i] == "--only":
			_only = args[i + 1].split(",")
	if _out.is_empty():
		push_error("audio bench: --out DIR")
		quit(1)
		return
	DirAccess.make_dir_recursive_absolute(_out)
	root.get_node("Settings").path = "user://audio_bench_settings.cfg"
	Engine.max_fps = 120
	_level = Node3D.new()
	root.add_child(_level)
	_solid(Vector3(0, -0.5, 0), Vector3(600, 1, 600))
	_player = PLAYER_SCENE.instantiate()
	_player.position = HOME
	_level.add_child(_player)
	# The HUD plays the hit markers. Loaded here: its scripts name autoloads, which
	# do not exist yet when this one compiles.
	var hud: Node = (load("res://scenes/ui/hud.tscn") as PackedScene).instantiate()
	hud.set("player_path", NodePath("../Player"))
	_player.name = "Player"
	_level.add_child(hud)
	await _seconds(0.5)
	_stems = Stems.new()
	await _all()
	var file := FileAccess.open(_out.path_join("levels.json"), FileAccess.WRITE)
	file.store_string(JSON.stringify(_stems.levels()))
	file.close()
	quit(0)


func _all() -> void:
	for d: int in [3, 5, 10, 15, 20, 25, 30]:
		await _steps("enemy_sprint_%02dm" % d, Vector3(0, 0, -d), 7.4, true, 0, false)
	for d: int in [5, 10, 15, 20]:
		await _steps("enemy_walk_%02dm" % d, Vector3(0, 0, -d), 5.0, false, 0, false)
	for d: int in [3, 6]:
		await _steps("enemy_crouch_%02dm" % d, Vector3(0, 0, -d), 2.6, false, 1, false)
	for d: int in [3, 5, 10, 15]:
		await _steps("friendly_sprint_%02dm" % d, Vector3(0, 0, -d), 7.4, true, 0, true)
	for side: Array in [
		["left", Vector3(-8, 0, 0)],
		["right", Vector3(8, 0, 0)],
		["right30", Vector3(4, 0, -6.93)],
		["behind", Vector3(0, 0, 8)],
		["ahead", Vector3(0, 0, -8)],
		["above", Vector3(0, 4.5, -6.6)],
		["below", Vector3(0, -4.5, -6.6)],
	]:
		await _steps("enemy_%s_08m" % side[0], side[1], 7.4, true, 0, false)
	var wall := _solid(Vector3(0, 2, -4), Vector3(40, 6, 0.3))
	await _steps("enemy_wall_08m", Vector3(0, 0, -8), 7.4, true, 0, false)
	await _shoot("enemy_m4_wall_08m", "m4", 8, false)
	wall.queue_free()
	var plate := _solid(Vector3(0, -0.08, -8), Vector3(5, 0.2, 5))
	plate.set_meta("surface", "metal")
	await _steps("enemy_metal_08m", Vector3(0, 0.02, -8), 7.4, true, 0, false)
	plate.queue_free()
	await _own_steps("own_sprint", true)
	await _own_steps("own_walk", false)
	for d: int in [5, 10, 20]:
		await _under_fire("enemy_sprint_%02dm_under_fire" % d, d)
		await _hurt("enemy_sprint_%02dm_hurt" % d, d, false)
		await _hurt("enemy_sprint_%02dm_hurt_under_fire" % d, d, true)
	for d: int in [5, 20, 50, 100]:
		for gun: String in ["m4", "m4+suppressor", "pdw9", "ak47"]:
			await _shoot("enemy_%s_%03dm" % [gun.replace("+suppressor", "_sup"), d], gun, d, false)
	await _own_fire("own_m4", "m4")
	await _own_fire("own_m4_sup", "m4+suppressor")
	var steel := _solid(HOME + Vector3(0, 1.5, -2), Vector3(6, 4, 0.2))
	steel.set_meta("surface", "metal")
	await _own_fire("own_m4_steel_02m", "m4")
	steel.queue_free()
	for gun: String in ["m4", "ak47", "m870", "m40", "m1911"]:
		await _own_reload("own_reload_" + gun, gun)
	await _own_moves("own_slide", ["sprint"], "crouch")
	await _own_moves("own_jump", [], "jump")
	await _markers("own_hits", false)
	await _markers("own_hits_under_fire", true)
	await _handling("enemy_reload_05m", "m4", true)
	await _handling("enemy_switch_05m", "m4", false)
	await _shoot("enemy_m40_05m", "m40", 5, true)
	for d: int in [3, 5, 10, 15, 25, 40, 80]:
		await _frag("frag_%02dm" % d, d)
	for gun in GUNS:
		for d in GUN_RANGES:
			await _shoot("gun_%s_%03dm" % [gun, d], gun, d, true)
		# The player always has the M1911, so being given one does not draw it.
		if gun != "m1911":
			await _own_shots("mine_" + gun, gun)


## Whether to run `case`.
func _wanted(case: String) -> bool:
	if _only.is_empty():
		return not case.begins_with("gun_") and not case.begins_with("mine_")
	for prefix in _only:
		if case.begins_with(prefix):
			return true
	return false


func _record(case: String, body: Callable) -> void:
	if not _wanted(case):
		return
	await _seconds(0.6)
	_stems.start()
	await body.call()
	_stems.save(_out.path_join(case))
	print("recorded ", case)


func _spawn(friendly: bool) -> void:
	_remote = REMOTE_SCENE.instantiate()
	_level.add_child(_remote)
	if friendly:
		_remote.set_friendly(true)
	_shots = 0


func _despawn() -> void:
	await _seconds(0.3)
	_remote.queue_free()
	await process_frame


## Someone running round a circle of 1.5 m about `at` for 4 s, relative to the
## listener's feet: a steady distance and side at a real speed.
func _steps(
	case: String, at: Vector3, speed: float, sprinting: bool, stance: int, friendly: bool
) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	var floor_body := _solid(at + Vector3(0, -0.1, 0), Vector3(5, 0.2, 5)) if at.y != 0.0 else null
	_spawn(friendly)
	if _wounded:
		# Health comes back 4 s after a hit, as the recording ends.
		_player.take_damage(80.0, HOME + Vector3.BACK * 5.0)
	var state := {"t": 0.0}
	var tick := func(dt: float) -> void:
		state.t += dt
		var a: float = state.t * speed / 1.5
		var feet := at + Vector3(cos(a), 0, sin(a)) * 1.5
		_remote.apply_test_sample(feet, stance, sprinting, true, 0, false, dt)
	await _tick_for(0.5, tick)
	await _record(case, func() -> void: await _tick_for(4.0, tick))
	await _despawn()
	if floor_body != null:
		floor_body.queue_free()


func _tick_for(seconds: float, tick: Callable) -> void:
	var left := seconds
	while left > 0.0:
		var dt := root.get_process_delta_time()
		tick.call(dt)
		left -= dt
		await process_frame


func _own_steps(case: String, sprint: bool) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	Input.action_press("move_forward")
	if sprint:
		Input.action_press("sprint")
	await _seconds(0.8)
	await _record(case, func() -> void: await _seconds(4.0))
	Input.action_release("move_forward")
	Input.action_release("sprint")
	await _seconds(3.0)


## An enemy sprinting `distance` away, out of the line of fire, while the
## player empties an M4.
func _under_fire(case: String, distance: float) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	_player.give_weapon("m4")
	await _seconds(1.5)
	# A magazine lasts 2.4 s of the 4, and a reload would leave the steps alone.
	process_frame.connect(_player.refill_all_ammo)
	Input.action_press("fire")
	await _steps(case, Vector3(0.7, 0, -0.7) * distance, 7.4, true, 0, false)
	Input.action_release("fire")
	process_frame.disconnect(_player.refill_all_ammo)
	await _seconds(3.0)


## The same enemy while the player is nearly dead, so the heart races and the
## breath gasps; `firing` empties the M4 over it too.
func _hurt(case: String, distance: float, firing: bool) -> void:
	if not _wanted(case):
		return
	_wounded = true
	if firing:
		await _under_fire(case, distance)
	else:
		await _steps(case, Vector3(0.7, 0, -0.7) * distance, 7.4, true, 0, false)
	_wounded = false
	await _seconds(6.0)


func _own_fire(case: String, weapon: String) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	_player.give_weapon(weapon)
	await _seconds(1.5)
	await _record(
		case,
		func() -> void:
			Input.action_press("fire")
			await _seconds(1.0)
			Input.action_release("fire")
			await _seconds(1.5)
	)


## The player's own reload, from an empty gun.
func _own_reload(case: String, weapon: String) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	_player.give_weapon(weapon)
	await _seconds(1.5)
	Input.action_press("fire")
	await _seconds(0.4)
	Input.action_release("fire")
	await _seconds(2.5)
	await _record(
		case,
		func() -> void:
			Input.action_press("reload")
			await _seconds(0.1)
			Input.action_release("reload")
			await _seconds(3.4)
	)


## The player running, then `action`: a slide out of a sprint, or a jump and
## its landing.
func _own_moves(case: String, held: Array, action: String) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	for name: String in ["move_forward"] + held:
		Input.action_press(name)
	await _seconds(1.5)
	await _record(
		case,
		func() -> void:
			await _seconds(0.3)
			Input.action_press(action)
			await _seconds(0.1)
			Input.action_release(action)
			await _seconds(1.6)
	)
	for name: String in ["move_forward"] + held:
		Input.action_release(name)
	await _seconds(2.0)


## Hits as the HUD marks them, a hit, a headshot, a kill, and a headshot kill a
## half second apart, quiet or while an M4 empties.
func _markers(case: String, firing: bool) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	_player.give_weapon("m4")
	await _seconds(1.5)
	process_frame.connect(_player.refill_all_ammo)
	await _record(
		case,
		func() -> void:
			if firing:
				Input.action_press("fire")
			for i in 8:
				await _seconds(0.5)
				_player.hit_confirmed.emit(i % 4 >= 2, i % 2 == 1)
			await _seconds(0.5)
			Input.action_release("fire")
	)
	process_frame.disconnect(_player.refill_all_ammo)
	await _seconds(1.0)


## Three single shots of the player's own gun.
func _own_shots(case: String, weapon: String) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	_player.give_weapon(weapon)
	await _seconds(1.5)
	await _record(
		case,
		func() -> void:
			for i in 3:
				Input.action_press("fire")
				await _seconds(0.03)
				Input.action_release("fire")
				await _seconds(1.5)
	)


## Ten rounds at 600 a minute (four slow ones, if asked) from `distance`.
func _shoot(case: String, weapon: String, distance: float, slow: bool) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	_spawn(false)
	var gap := 1.3 if slow else 0.1
	var rounds := 4 if slow else 10
	var state := {"t": 0.0}
	var tick := func(dt: float) -> void:
		state.t += dt
		var fired := clampi(ceili((state.t - 0.5) / gap), 0, rounds)
		var sample := {
			"feet": Vector3(0, 0, -distance), "yaw": PI, "weapon": weapon, "shots_fired": fired
		}
		_remote.apply_test_state(sample, dt)
	await _tick_for(0.4, tick)
	await _record(case, func() -> void: await _tick_for(1.8 + gap * rounds, tick))
	await _despawn()


## A reload (2.1 s), or a switch to the pistol and back, 5 m ahead.
func _handling(case: String, weapon: String, reload: bool) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	_spawn(false)
	var state := {"t": 0.0}
	var tick := func(dt: float) -> void:
		state.t += dt
		var sample := {"feet": Vector3(0, 0, -5), "weapon": weapon}
		if reload:
			sample.reloading = state.t > 0.5 and state.t < 2.6
			sample.reload_empty = true
			sample.reload_progress = clampf((state.t - 0.5) / 2.1, 0.0, 1.0)
		elif state.t > 1.0 and state.t < 2.0:
			sample.weapon = "m1911"
		_remote.apply_test_state(sample, dt)
	await _tick_for(0.4, tick)
	await _record(case, func() -> void: await _tick_for(3.0, tick))
	await _despawn()


func _frag(case: String, distance: float) -> void:
	if not _wanted(case):
		return
	_player.teleport(HOME, 0.0)
	await _record(
		case,
		func() -> void:
			var blast: Node3D = load("res://scenes/equipment/frag_blast.tscn").instantiate()
			blast.position = Vector3(0, 0.1, -distance)
			_level.add_child(blast)
			await _seconds(3.0)
	)


func _solid(center: Vector3, size: Vector3) -> StaticBody3D:
	var body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	shape.shape = box
	body.add_child(shape)
	_level.add_child(body)
	body.global_position = center
	return body


func _seconds(seconds: float) -> void:
	var until := Time.get_ticks_usec() + int(seconds * 1e6)
	while Time.get_ticks_usec() < until:
		await process_frame
