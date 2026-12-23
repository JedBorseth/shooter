extends SceneTree
## Headless test of asking for the next match from the results
## (docs/modes.md): a dedicated server with five bots and three real clients in
## this process. More than half of the players who are people skip what is left
## of the results; bots have no say, an old "ready" from the lobby is not a
## vote, and one who leaves takes their vote, and their place in the count,
## with them.
## godot --headless --path godot --script res://tests/next_match_test.gd

const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")
const ARENA := "res://scenes/main.tscn"
const PEOPLE := 3
## Seven, with people taking the places of all but five of them.
const BOTS := 7
## Matches of a few seconds: only their end matters here.
const MINUTES := 0.05
## The results screen's own time (`rust/sim/src/tdm.rs`).
const RESULTS := 15.0

var _failures := 0
## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _server: NetServer
var _clients: Array[NetClient] = []
## A world for each client, so the copies of the map never meet.
var _views: Array[SubViewport] = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_start_server()
	for i in PEOPLE:
		_join("Person %d" % (i + 1))
	await _until(func() -> bool: return _clients.all(_is_in), 30.0)
	var here := _clients.map(func(c: NetClient) -> int: return c.roster().size())
	_check(_clients.all(_is_in), "everyone joins, each sees %s" % [here])
	_clients[0].set_ready(true)
	_clients[1].set_ready(true)
	await _seconds(1.0)
	_check(_phase() == "lobby", "the lobby waits for all of them, two of three ready")
	_clients[2].set_ready(true)
	await _until(func() -> bool: return _phase() == "countdown", 5.0)
	_check(_phase() == "countdown", "and starts with all three")

	await _results()
	_check(_votes() == 0, "being ready in the lobby is no vote for the next match")
	_clients[0].set_ready(true)
	await _seconds(1.5)
	_check(_phase() == "ended" and _votes() == 1, "one of three waits")
	_clients[0].set_ready(false)
	await _seconds(0.5)
	_clients[1].set_ready(true)
	await _seconds(1.0)
	_check(_phase() == "ended" and _votes() == 1, "a vote taken back does not count")
	_clients[2].set_ready(true)
	await _starts_early("two of three, with five bots, start the next match")

	await _results()
	_check(_votes() == 0, "the votes are gone by the next results")
	_clients[2].set_ready(true)
	await _seconds(0.5)
	await _leave(2)
	_check(_phase() == "ended" and _votes() == 0, "a voter who leaves takes the vote along")
	_clients[0].set_ready(true)
	await _seconds(1.0)
	_check(_phase() == "ended", "one of the two left is not enough")
	await _leave(1)
	await _starts_early("until the other leaves")

	await _results()
	var left := _left()
	await _until(func() -> bool: return _phase() == "countdown", left + 3.0)
	_check(left > RESULTS - 3.0, "nobody asking, the results have their own time: %.1f s" % left)
	_check(_phase() == "countdown", "and the next match comes by itself")
	await _typing_is_no_vote()
	for i in _views.size():
		_views[i].queue_free()
	_server.queue_free()
	for i in 5:
		await physics_frame
	print("Next match test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)


## The report's keys are off while a message is typed: a space is not a vote.
func _typing_is_no_vote() -> void:
	# Loaded here: it reaches autoloads, which a main script cannot preload.
	var hud := (load("res://scripts/net/tdm_hud.gd") as GDScript).new() as CanvasLayer
	var main := _views[0].get_child(0)
	hud.set(&"client", _clients[0])
	hud.set(&"player", main.get_node("Player"))
	main.add_child(hud)
	await _results()
	var report: Control = hud.get(&"_report")
	# After the final killcam, when there is one.
	await _until(func() -> bool: return report.is_visible_in_tree(), 14.0)
	_check(report.is_visible_in_tree(), "the report opens")
	hud.call(&"open_chat", false)
	await _press(&"jump")
	await _seconds(0.5)
	_check(_phase() == "ended" and _votes() == 0, "a space typed in chat asks for nothing")
	hud.call(&"_close_chat")
	# The server lets the final killcam's time run out first.
	var replay := maxf(_left() - RESULTS, 0.0)
	await _press(&"jump")
	await _until(func() -> bool: return _phase() == "countdown", replay + 1.5)
	_check(_phase() == "countdown", "jump asks once the chat is shut")
	hud.queue_free()


func _press(action: StringName) -> void:
	Input.action_press(action)
	await process_frame
	await process_frame
	Input.action_release(action)
	await _seconds(0.3)


func _start_server() -> void:
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	_server.map_scene = load(ARENA) as PackedScene
	_server.map_name = "Arena"
	_server.mode = "tdm"
	_server.port = _port
	_server.query_port = -1
	_server.bots = BOTS
	_server.bot_skill = "normal"
	_server.time_limit_minutes = MINUTES
	root.add_child(_server)
	for i in BOTS:
		_server.debug_bot_passive(200 + i, true)


func _join(player_name: String) -> void:
	var view := SubViewport.new()
	view.own_world_3d = true
	root.add_child(view)
	var main := (load(ARENA) as PackedScene).instantiate()
	for node_name in ["Targets", "Sentry"]:
		main.get_node(node_name).free()
	view.add_child(main)
	var client := NetClient.new()
	client.address = "127.0.0.1"
	client.port = _port
	client.player_path = main.get_node("Player").get_path()
	client.remote_player_scene = REMOTE_PLAYER_SCENE
	client.player_name = player_name
	main.add_child(client)
	_views.append(view)
	_clients.append(client)


## Client `i` leaves, and the first client hears of it.
func _leave(i: int) -> void:
	_views[i].queue_free()
	_views.remove_at(i)
	_clients.remove_at(i)
	await _until(func() -> bool: return _people() == _clients.size(), 10.0)
	_check(_people() == _clients.size(), "they left, %d still here" % _clients.size())


func _is_in(client: NetClient) -> bool:
	return client.is_joined() and client.roster().size() == BOTS + 1


## Waits for the match to end and its results to come up.
func _results() -> void:
	await _until(func() -> bool: return _phase() == "ended", 30.0)
	await _seconds(0.5)
	_check(_phase() == "ended", "the match ends")


func _starts_early(what: String) -> void:
	var left := _left()
	await _until(func() -> bool: return _phase() == "countdown", 1.5)
	_check(_phase() == "countdown" and left > 3.0, "%s, %.1f s early" % [what, left])


func _phase() -> String:
	return String(_clients[0].match_info().phase)


func _left() -> float:
	return float(_clients[0].match_info().seconds_left)


func _people() -> int:
	return _clients[0].roster().filter(func(e: Dictionary) -> bool: return not e.bot).size()


## The votes, as the first client sees them.
func _votes() -> int:
	var asks := func(e: Dictionary) -> bool: return not e.bot and e.get("ready", false)
	return _clients[0].roster().filter(asks).size()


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
