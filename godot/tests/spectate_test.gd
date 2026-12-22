extends SceneTree
## Headless test of watching a teammate after dying in Search and Destroy: a
## server in this process with passive bots, and us on it. Dead, we see through
## a living teammate's eyes (the camera at their eye, their body hidden), fire
## steps to the next one, a watched teammate's death moves us on, and a round's
## killcam comes and goes between.
## godot --headless --path godot --script res://tests/spectate_test.gd

const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")

var _failures := 0
## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _player: FpsPlayer
var _client: NetClient


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var server := (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	var arena := load("res://scenes/main.tscn") as PackedScene
	server.map_scene = arena
	server.map_name = "Arena"
	server.mode = "snd"
	server.port = _port
	server.query_port = -1
	server.bots = 5
	server.bot_skill = "normal"
	server.auto_start = true
	root.add_child(server)
	server.visible = false
	for id in server.player_ids():
		server.debug_bot_passive(id, true)

	var main := arena.instantiate()
	root.add_child(main)
	for node_name in ["Targets", "Sentry"]:
		main.get_node(node_name).free()
	_player = main.get_node("Player") as FpsPlayer
	_client = NetClient.new()
	_client.address = "127.0.0.1"
	_client.port = _port
	_client.player_path = _player.get_path()
	_client.remote_player_scene = REMOTE_PLAYER_SCENE
	main.add_child(_client)
	var hud := CanvasLayer.new()
	hud.set_script(load("res://scripts/net/snd_hud.gd"))
	hud.set("client", _client)
	hud.set("player", _player)
	main.add_child(hud)

	await _wait(
		func() -> bool: return _client.is_joined() and _client.round_info().phase == "live", 30.0
	)
	for id in server.player_ids():
		server.debug_bot_passive(id, true)
	_check(_player.is_alive(), "we play the round")
	var mates: Array[int] = []
	for id in _client.remote_ids():
		if _client.team_of(id) == _client.match_info().my_team:
			mates.append(id)
	_check(mates.size() == 2, "with two teammates, got %d" % mates.size())

	server.debug_kill(_client.player_id())
	await _seconds(1.0)
	_check(_client.spectated() == -1, "our own death shows first")
	await _seconds(1.5)
	var first := _client.spectated()
	_check(mates.has(first), "then a teammate's view, got %d" % first)
	_through_the_eyes_of(first)
	for id in _client.remote_ids():
		if id != first:
			_check(_client.remote_player(id).soldier().visible, "%d is still drawn" % id)

	Input.action_press(&"fire")
	await _seconds(0.1)
	Input.action_release(&"fire")
	await _seconds(0.3)
	var second := _client.spectated()
	_check(mates.has(second) and second != first, "fire steps to the other, got %d" % second)
	_through_the_eyes_of(second)
	_check(_client.remote_player(first).soldier().visible, "the first one's body shows again")

	server.debug_kill(second)
	await _seconds(0.5)
	_check(_client.spectated() == first, "a watched teammate's death moves us on")

	# The next round: our own eyes and hands again.
	server.debug_kill(first)
	await _wait(
		func() -> bool: return _client.round_info().number == 2 and _player.is_alive(), 30.0
	)
	await _seconds(0.2)
	_check(_client.spectated() == -1 and not _player.in_killcam(), "alive, we see for ourselves")
	var camera := _player.get_node(^"Camera") as Camera3D
	var off := camera.global_position.distance_to(_player.global_position)
	_check(off < 2.0, "from our own body, %.2f m" % off)
	await _killcam_between(server, main)
	main.queue_free()
	server.queue_free()
	_finish()


## The killcam that ends a round takes over from the teammate we watch, plays
## with its own players, and leaves spectating as it was for the next round.
func _killcam_between(server: NetServer, main: Node) -> void:
	await _wait(func() -> bool: return _client.round_info().phase == "live", 30.0)
	server.debug_kill(_client.player_id())
	await _seconds(2.0)
	var watched := _client.spectated()
	_check(watched >= 0, "round two: a teammate's view again")
	_through_the_eyes_of(watched)
	for id in server.player_ids():
		server.debug_bot_passive(id, false)
	await _wait(func() -> bool: return _client.in_killcam(), 120.0)
	_check(_client.in_killcam(), "the round's last kill replays")
	_check(_client.spectated() == -1, "it takes over from the teammate's view")
	_check(_player.in_killcam(), "through the killer's eyes")
	var cast := main.get_node_or_null(^"Killcam")
	_check(cast != null, "drawn with the killcams' own players")
	await _wait(func() -> bool: return not _client.in_killcam(), 30.0)
	_check(main.get_node_or_null(^"KillcamCast") == cast, "who are kept for the next one")
	for id in server.player_ids():
		server.debug_bot_passive(id, true)
	await _wait(func() -> bool: return _client.round_info().phase == "live", 30.0)
	_check(_player.is_alive() and not _player.in_killcam(), "round three: our own eyes")
	for id in _client.remote_ids():
		var remote := _client.remote_player(id)
		_check(remote.visible and remote.soldier().visible, "%d is drawn again" % id)
	server.debug_kill(_client.player_id())
	await _seconds(2.0)
	watched = _client.spectated()
	_check(watched >= 0, "and dead, a teammate's view")
	_through_the_eyes_of(watched)


func _through_the_eyes_of(id: int) -> void:
	var remote := _client.remote_player(id)
	if remote == null:
		_check(false, "the watched teammate is there")
		return
	var camera := root.get_camera_3d()
	var eye := remote.feet() + Vector3.UP * remote.eye_height()
	var off := camera.global_position.distance_to(eye)
	_check(off < 0.2, "the camera is at their eye, %.2f m away" % off)
	_check(_player.in_killcam(), "with their weapon in hand")
	_check(not remote.soldier().visible, "their own body hides")


func _wait(done: Callable, seconds: float) -> void:
	for i in int(seconds * Engine.physics_ticks_per_second):
		if done.call():
			return
		await physics_frame


func _seconds(seconds: float) -> void:
	for i in int(seconds * Engine.physics_ticks_per_second):
		await physics_frame


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1


func _finish() -> void:
	print("spectate test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)
