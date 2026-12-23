extends SceneTree
## Headless test of what a client knows about its match (`match_info`, which
## the HUD reads): a dedicated server and a real client in this process, with
## three passive bots, two a side. In each ranked mode:
##
## - Hardpoint: the clock says it is paused, and stands still, while one team
##   holds the hill;
## - Domination: the half and our home flag, before and after halftime;
## - Search and Destroy: attack or defend, switched each round, and how many a
##   side are alive.
##
## And in each, before the match: a full clock, no score, and nothing held,
## whoever stands on the first hill or a flag.
## godot --headless --path godot --script res://tests/match_facts_test.gd

const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")
const ScoreBlock := preload("res://scripts/net/score_block.gd")
const MatchState := preload("res://scripts/net/match_state.gd")
const BOTS := 3
const BOT_IDS := [200, 201, 202]

var _failures := 0
## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _server: NetServer
var _client: NetClient
## The client's own world, so the two copies of the map never meet.
var _view: SubViewport


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	await _pause_mark()
	if await _start("hardpoint", "main", "Arena"):
		await _hardpoint()
	await _stop()
	if await _start("dom", "main", "Arena"):
		await _domination()
	await _stop()
	if await _start("snd", "breakwater", "Breakwater"):
		await _search()
	await _stop()
	print("Match facts test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)


## The match bar draws again when only the pause changes.
func _pause_mark() -> void:
	var block: Control = ScoreBlock.new()
	var state := {"clock": "3:12", "paused": false, "ours": 0, "theirs": 0}
	root.add_child(block)
	block.show_match(state)
	await process_frame
	await process_frame
	var running: int = block.get("_redraw").get("_drawn")
	block.show_match(state.merged({"paused": true}, true))
	await process_frame
	await process_frame
	_check(block.get("_redraw").get("_drawn") != running, "a paused clock is drawn again")
	block.queue_free()


## What the match bar says before the start, with a bot on the first hill.
func _countdown(mode: String) -> void:
	var clocks := {"hardpoint": "5:00", "dom": "6:00", "snd": "1:30"}
	if mode == "hardpoint":
		var hill: Vector3 = _server.zone_floors()[_server.active_zone()]
		_server.debug_teleport(BOT_IDS[0], hill + Vector3(0, 0.1, 0))
		await _seconds(0.5)
	var bar := MatchState.bar(_client, null)
	_check(_client.match_info().phase == "countdown", "%s: before the match" % mode)
	_check(bar.clock == clocks[mode], "%s: the clock is full, got %s" % [mode, bar.clock])
	_check(bar.ours == 0 and bar.theirs == 0, "%s: nobody has scored" % mode)
	var objective: Dictionary = bar.objective
	match mode:
		"hardpoint":
			_check(
				String(objective.words).begins_with("FIRST: ") and objective.time == "",
				"the first hill is named, got %s" % objective.words
			)
			_check(MatchState.hardpoint(_client).holder == "neutral", "and nobody holds it")
		"dom":
			for flag: Dictionary in MatchState.domination(_client).flags:
				_check(flag.owner == "neutral", "flag %s is nobody's" % flag.name)


func _hardpoint() -> void:
	var info := _client.match_info()
	_check(info.half == 0 and info.side == "", "Hardpoint has no halves and no sides")
	_check(not info.paused, "the clock runs before the first hill")
	var hill: Vector3 = _server.zone_floors()[_server.active_zone()] + Vector3(0, 0.1, 0)
	for id: int in BOT_IDS:
		_server.debug_teleport(id, hill + Vector3(9, 0, 0))
	await _until(func() -> bool: return _client.hardpoint_info().live, 20.0)
	_server.debug_teleport(BOT_IDS[0], hill)
	await _until(func() -> bool: return _client.match_info().paused, 3.0)
	info = _client.match_info()
	_check(info.paused, "the clock is paused while one team holds the hill")
	var left: float = info.seconds_left
	await _seconds(2.0)
	_check(is_equal_approx(_client.match_info().seconds_left, left), "and stands still")
	_server.debug_teleport(BOT_IDS[0], hill + Vector3(9, 0, 0))
	await _until(func() -> bool: return not _client.match_info().paused, 3.0)
	await _seconds(1.0)
	info = _client.match_info()
	_check(not info.paused and info.seconds_left < left, "an empty hill lets it run")


func _domination() -> void:
	var info := _client.match_info()
	var first := "A" if info.my_team == 0 else "C"
	_check(info.half == 1, "the first half, got %d" % info.half)
	_check(info.side == first, "our home flag is %s, got %s" % [first, info.side])
	_server.debug_match_time_left(0.5)
	await _until(func() -> bool: return _client.match_info().half == 2, 5.0)
	info = _client.match_info()
	_check(info.half == 2 and info.phase == "playing", "then the second half")
	_check(info.side == ("C" if first == "A" else "A"), "from the other side, got %s" % info.side)


func _search() -> void:
	await _until(func() -> bool: return _client.round_info().phase == "live", 15.0)
	var info := _client.match_info()
	var attacking: bool = _server.attackers() == info.my_team
	_check(info.side == ("attack" if attacking else "defend"), "our side: %s" % info.side)
	_check(Array(info.alive) == [2, 2], "everyone is alive, got %s" % [info.alive])
	var enemies := BOT_IDS.filter(
		func(id: int) -> bool: return _server.player_team(id) != info.my_team
	)
	var them: int = 1 - int(info.my_team)
	_server.debug_kill(enemies[0])
	await _until(func() -> bool: return _client.match_info().alive[them] == 1, 2.0)
	info = _client.match_info()
	_check(info.alive[them] == 1 and info.alive[1 - them] == 2, "one enemy down: %s" % [info.alive])
	_check(Array(info.players) == [2, 2], "still two a side")
	_server.debug_kill(enemies[1])
	await _until(func() -> bool: return _client.round_info().number == 2, 20.0)
	await _until(func() -> bool: return _client.round_info().phase == "live", 15.0)
	info = _client.match_info()
	_check(info.side == ("defend" if attacking else "attack"), "the sides switch: %s" % info.side)
	_check(Array(info.alive) == [2, 2], "and everyone is back, got %s" % [info.alive])


## Starts a server and a client on it, and waits for the match to be on.
func _start(mode: String, map: String, map_name: String) -> bool:
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	_server.map_scene = load("res://scenes/%s.tscn" % map) as PackedScene
	_server.map_name = map_name
	_server.mode = mode
	_server.port = _port
	_server.query_port = -1
	_server.bots = BOTS
	_server.bot_skill = "normal"
	root.add_child(_server)
	for id: int in BOT_IDS:
		_server.debug_bot_passive(id, true)
	_view = SubViewport.new()
	_view.own_world_3d = true
	root.add_child(_view)
	var main := (load("res://scenes/main.tscn") as PackedScene).instantiate()
	for node_name in ["Targets", "Sentry"]:
		main.get_node(node_name).free()
	_view.add_child(main)
	_client = NetClient.new()
	_client.address = "127.0.0.1"
	_client.port = _port
	_client.player_path = main.get_node("Player").get_path()
	_client.remote_player_scene = REMOTE_PLAYER_SCENE
	_client.player_name = "Reader"
	main.add_child(_client)
	await _until(
		func() -> bool: return _client.is_joined() and _client.roster().size() == BOTS + 1, 30.0
	)
	_check(_client.is_joined(), "%s: the client joins" % mode)
	if not _client.is_joined():
		return false
	_client.set_ready(true)
	await _until(func() -> bool: return _client.match_info().phase == "countdown", 20.0)
	await _countdown(mode)
	await _until(func() -> bool: return _client.match_info().phase == "playing", 20.0)
	var info := _client.match_info()
	_check(info.phase == "playing", "%s: the match starts" % mode)
	_check(Array(info.players) == [2, 2], "%s: two a side, got %s" % [mode, info.players])
	return info.phase == "playing"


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
