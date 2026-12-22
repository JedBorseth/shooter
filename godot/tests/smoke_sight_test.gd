extends SceneTree
## Headless test that smoke hides players by one rule, whoever asks: a server
## in this process with one bot, and us on it, facing each other across open
## ground. The bot's eyes and the enemy's red name under our crosshair both see
## through one thin cloud, and neither sees through two thin clouds in a row or
## through the middle of one.
## godot --headless --path godot --script res://tests/smoke_sight_test.gd

const PLAYER := preload("res://scenes/player.tscn")
const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")
const BOT := 200
const US_AT := Vector3(0, 0.1, 12)
const BOT_AT := Vector3(0, 0.1, -12)
## Of the smoke that hides (`equipment::SMOKE_OPAQUE`), what one thin cloud
## has on the line.
const THIN := 0.65
const OPAQUE := 2.3
## A cloud's age while it is full, and what it takes to get there.
const FULL := 3.0
const CLOUD_SECONDS := 16.0

var _failures := 0
## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _server: NetServer
var _client: NetClient
var _player: FpsPlayer


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var map := _map()
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	_server.map_scene = map
	_server.map_name = "Arena"
	_server.port = _port
	_server.query_port = -1
	_server.bots = 1
	_server.bot_skill = "normal"
	_server.auto_start = true
	root.add_child(_server)
	_server.visible = false

	var main := map.instantiate()
	main.get_node(^"Player").free()
	_player = PLAYER.instantiate() as FpsPlayer
	main.add_child(_player)
	root.add_child(main)
	_client = NetClient.new()
	_client.address = "127.0.0.1"
	_client.port = _port
	_client.player_path = _player.get_path()
	_client.remote_player_scene = REMOTE_PLAYER_SCENE
	main.add_child(_client)
	await _wait(
		func() -> bool: return _client.is_joined() and _client.match_info().phase == "playing", 30.0
	)
	_check(_client.remote_ids().size() == 1, "we play one bot")

	await _look([], true, "in the open")
	var side := _thin_offset()
	var left := Vector3(-side, 0.1, 5)
	var right := Vector3(side, 0.1, -5)
	await _look([left], true, "through one thin cloud")
	await _look([right], true, "through the other")
	await _look([left, right], false, "through both in a row")
	await _look([Vector3(0, 0.1, 0)], false, "through the middle of one")

	main.queue_free()
	_server.queue_free()
	_finish()


## With smoke popped at each of `clouds`, whether the bot sees us and we read
## its name, which should both be `seen`.
func _look(clouds: Array, seen: bool, what: String) -> void:
	for at: Vector3 in clouds:
		_server.debug_grenade(-1, "smoke", at, 0.02)
	_server.debug_bot_passive(BOT, true)
	# Apart, out of sight of each other, until the clouds are full.
	await _place(BOT_AT + Vector3(0, 0, 100))
	await _seconds(FULL)
	await _place(BOT_AT)
	# Free for several looks, but not long enough to walk round the smoke.
	_server.debug_bot_passive(BOT, false)
	var bot_saw := false
	var named := false
	for i in _ticks(0.25):
		await physics_frame
		bot_saw = bot_saw or _server.bot_status(BOT).sight == _client.player_id()
		named = named or _client.aiming_at_enemy()
	_server.debug_bot_passive(BOT, true)
	_check(bot_saw == seen, "%s the bot %s us" % [what, "sees" if seen else "does not see"])
	_check(named == seen, "%s its name %s" % [what, "shows" if seen else "does not show"])
	if not clouds.is_empty():
		await _seconds(CLOUD_SECONDS - FULL)
		_check(_server.smoke_positions().is_empty(), "the smoke is gone")


## Puts us and the bot in our places, the bot at `at`, face to face.
func _place(at: Vector3) -> void:
	_server.debug_teleport(_client.player_id(), US_AT)
	_server.debug_teleport(BOT, at)
	_server.debug_bot_face(BOT, US_AT)
	_player.set_look(0.0, -0.02)
	await _seconds(0.3)


## How far to the side of the line between us a cloud stands to be thin on it.
func _thin_offset() -> float:
	var off := 5.0
	while off > 0.0:
		var from := Vector3(0, 1.6, 12)
		var to := Vector3(0, 1.6, -12)
		if CombatEffects.smoke_depth(Vector3(off, 1.7, 0), 8.0, from, to) >= OPAQUE * THIN:
			break
		off -= 0.01
	return off


## Open ground.
func _map() -> PackedScene:
	var map := Node3D.new()
	map.name = "Arena"
	var body := StaticBody3D.new()
	body.collision_layer = 1
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(300, 1, 300)
	shape.shape = box
	shape.position = Vector3(0, -0.5, 0)
	body.add_child(shape)
	map.add_child(body)
	var start := Node3D.new()
	start.name = "Player"
	map.add_child(start)
	for node: Node in [body, shape, start]:
		node.owner = map
	var scene := PackedScene.new()
	scene.pack(map)
	map.free()
	return scene


func _wait(done: Callable, seconds: float) -> void:
	for i in _ticks(seconds):
		if done.call():
			return
		await physics_frame


func _seconds(seconds: float) -> void:
	for i in _ticks(seconds):
		await physics_frame


func _ticks(seconds: float) -> int:
	return int(seconds * Engine.physics_ticks_per_second)


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1


func _finish() -> void:
	print("smoke sight test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)
