extends SceneTree
## Headless test that the match's opening (`net/match_intro.gd`) costs the
## player nothing: with a server and a real client in this process it plays in
## the countdown, is back in the player's own eyes before the start, ends at
## once for one who moves, and leaves nothing behind.
## godot --headless --path godot --script res://tests/match_intro_test.gd

const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")
const ARENA := "res://scenes/main.tscn"
const BOTS := 3

var _failures := 0
## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _server: NetServer
var _client: NetClient
var _player: FpsPlayer
var _intro: MatchIntro
## The client's own world, so the two copies of the map never meet.
var _view: SubViewport


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_check_sides()
	await _start()
	await _until(func() -> bool: return _intro.playing(), 5.0)
	var left := _left()
	_check(_intro.playing() and _phase() == "countdown", "it plays in the countdown")
	_check(_camera() == "IntroCamera", "through its own camera, got %s" % _camera())
	_check(MatchIntro.on(_player), "and the HUD can tell")
	await _until(func() -> bool: return not _intro.playing(), 10.0)
	_check(_phase() == "countdown", "it is over before the start")
	_check(_left() > 0.8, "with time to look round, %.2f s of %.2f s left" % [_left(), left])
	_check_back("then")
	await _until(func() -> bool: return _phase() == "playing", 10.0)
	_check(not _intro.playing(), "the match starts in the player's eyes")
	var from := _player.global_position
	Input.action_press(&"move_forward")
	await _seconds(0.5)
	Input.action_release(&"move_forward")
	_check(_player.global_position.distance_to(from) > 0.5, "who can move at once")
	await _stop()

	await _start()
	await _until(func() -> bool: return _intro.playing(), 5.0)
	await _seconds(0.5)
	Input.action_press(&"move_forward")
	await _seconds(0.3)
	_check(not _intro.playing() and _phase() == "countdown", "asking to move ends it at once")
	_check_back("skipped")
	Input.action_release(&"move_forward")
	await _seconds(0.5)
	_check(not _intro.playing(), "and it does not come back")
	await _stop()
	print("Match intro test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)


func _check_sides() -> void:
	_check(MatchIntro.side_words({"mode": "tdm", "my_team": 0}) == "", "no sides, no words")
	_check(MatchIntro.side_words({"mode": "snd", "my_team": 0}) == "ATTACKING", "team 1 attacks")
	_check(MatchIntro.side_words({"mode": "snd", "my_team": 1}) == "DEFENDING", "team 2 defends")


func _check_back(when: String) -> void:
	_check(_camera() == "Camera", "%s the view is the player's own, got %s" % [when, _camera()])
	_check((_player.get_node(^"Camera") as Camera3D).visible, "%s the arms are drawn again" % when)
	_check(not MatchIntro.on(_player), "%s the HUD may show" % when)


func _camera() -> String:
	var camera := _view.get_camera_3d()
	return String(camera.name) if camera != null else "none"


func _phase() -> String:
	return String(_client.match_info().phase)


func _left() -> float:
	return float(_client.match_info().seconds_left)


func _start() -> void:
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	_server.map_scene = load(ARENA) as PackedScene
	_server.map_name = "Arena"
	_server.mode = "tdm"
	_server.port = _port
	_server.query_port = -1
	_server.bots = BOTS
	_server.bot_skill = "normal"
	root.add_child(_server)
	_view = SubViewport.new()
	_view.own_world_3d = true
	root.add_child(_view)
	var main := (load(ARENA) as PackedScene).instantiate()
	for node_name in ["Targets", "Sentry"]:
		main.get_node(node_name).free()
	_view.add_child(main)
	_player = main.get_node("Player") as FpsPlayer
	_client = NetClient.new()
	_client.address = "127.0.0.1"
	_client.port = _port
	_client.player_path = _player.get_path()
	_client.remote_player_scene = REMOTE_PLAYER_SCENE
	_client.player_name = "Starter"
	main.add_child(_client)
	_intro = MatchIntro.new()
	_intro.client = _client
	_intro.player = _player
	_intro.map = "arena"
	main.add_child(_intro)
	await _until(
		func() -> bool: return _client.is_joined() and _client.roster().size() == BOTS + 1, 30.0
	)
	_check(_client.is_joined() and not _intro.playing(), "the client joins, no opening yet")
	_client.set_ready(true)


func _stop() -> void:
	_view.queue_free()
	_server.queue_free()
	for i in 5:
		await physics_frame


## Waits for `condition` for at most `seconds` of game time.
func _until(condition: Callable, seconds: float) -> void:
	for i in int(seconds * Engine.physics_ticks_per_second):
		if condition.call():
			return
		await physics_frame


func _seconds(seconds: float) -> void:
	for i in int(seconds * Engine.physics_ticks_per_second):
		await physics_frame


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_failures += 1
