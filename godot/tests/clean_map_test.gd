extends SceneTree
## Headless test that a fight leaves nothing for the next one: a Search and
## Destroy server in this process with passive bots, and us on it. Marks,
## blood, scorches, brass, magazines, bodies, dropped guns, and smoke lie about
## until the round is over, and are all gone when the next round's freeze
## starts, and again when the next match counts down. The bodies and guns are
## put by for the next deaths, not freed.
## godot --headless --path godot --script res://tests/clean_map_test.gd

const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")
const KINDS := ["holes", "scorches", "cases", "bodies", "guns", "smoke"]

var _failures := 0
## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _server: NetServer
var _client: NetClient
var _player: FpsPlayer


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	var arena := load("res://scenes/main.tscn") as PackedScene
	_server.map_scene = arena
	_server.map_name = "Arena"
	_server.mode = "snd"
	_server.port = _port
	_server.query_port = -1
	_server.bots = 5
	_server.rounds_to_win = 2
	_server.auto_start = true
	root.add_child(_server)
	_server.visible = false
	_hold_bots()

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

	# We lose the first round and win the next two, which wins the match.
	for number in [1, 2, 3]:
		await _until("live", number, 60.0)
		_hold_bots()
		var made: Array = CorpseYard.in_scene(self).spare_nodes()
		await _end_round(number > 1)
		if number < 3:
			await _until("freeze", number + 1, 1.0)
			await _nothing_left("round %d" % (number + 1), made)
		else:
			await _wait(func() -> bool: return _phase() == "countdown", 60.0)
			await _nothing_left("the next match", made)

	main.queue_free()
	_server.queue_free()
	_finish()


## Kills a side (the others' if we are to `win`), then keeps leaving some of
## everything about until the round or the match gives way to the next.
func _end_round(win: bool) -> void:
	var team: int = _client.match_info().my_team
	var losers: Array[int] = []
	var winners: Array[int] = []
	for id in _server.player_ids():
		var ours := id == _client.player_id() or _client.team_of(id) == team
		(winners if ours == win else losers).append(id)
	for id in losers:
		_server.debug_kill(id)
	var most := {}
	for second in 60:
		if second == 5:
			for id in winners:
				_server.debug_kill(id)
		_strew()
		await _wait(_next_started, 1.0)
		if _next_started():
			break
		var left := _left()
		for kind: String in KINDS:
			most[kind] = maxi(most.get(kind, 0), left[kind])
	_check(most.values().min() > 0, "the fight left some of everything, %s" % [most])


func _next_started() -> bool:
	return _client.round_info().get("phase") == "freeze" or _phase() == "countdown"


func _phase() -> String:
	return _client.match_info().phase


## Marks, brass, smoke, and blasts about us.
func _strew() -> void:
	var effects := get_first_node_in_group(&"combat_effects") as CombatEffects
	var at := _player.global_position
	for i in 6:
		effects.impact(at + Vector3(i, 0.0, 2.0), Vector3.UP, "concrete", true)
		effects.throw_test_case("Case556", at + Vector3.UP, Vector3.RIGHT)
	effects.explosion(at + Vector3(3, 0.1, 3), Vector3.UP, 1.0)
	effects.charge_explosion(at + Vector3(-3, 0.1, 3))
	_server.debug_grenade(_server.player_ids()[0], "smoke", at + Vector3(0, 0.5, 4), 0.1)


## Nothing lies about, now that `what` has started, or a moment later when the
## others are drawn at their spawns too. The bodies and guns put by before the
## fight (`made`) are still there for the next.
func _nothing_left(what: String, made: Array) -> void:
	for wait: float in [0.0, 0.1, 1.0]:
		if wait > 0.0:
			await _seconds(wait)
		var left := _left()
		_check(left.values().max() == 0, "%s starts clean, %.1f s in, %s" % [what, wait, left])
	var spares: Array = CorpseYard.in_scene(self).spare_nodes()
	_check(
		spares.size() >= made.size() and spares.size() > 0,
		"%d bodies and guns are put by, %d before" % [spares.size(), made.size()]
	)
	_check(
		spares.all(func(spare: Node3D) -> bool: return not spare.visible),
		"all of them out of sight"
	)
	for id in _client.remote_ids():
		var soldier := _client.remote_player(id).soldier()
		_check(soldier.visible and not soldier.is_ragdoll(), "%d stands at their spawn" % id)


## How many of each kind of leftover the map has.
func _left() -> Dictionary:
	var effects := get_first_node_in_group(&"combat_effects") as CombatEffects
	var yard := CorpseYard.in_scene(self)
	var hanging := 0
	for cloud in get_nodes_in_group(&"smoke"):
		hanging += int(cloud.radius() > 0.0)
	var left := [
		effects.holes_kept(),
		effects.scorches_kept(),
		effects.cases_kept(),
		yard.corpse_count(),
		yard.weapon_count(),
		hanging,
	]
	var out := {}
	for i in KINDS.size():
		out[KINDS[i]] = int(left[i])
	return out


func _hold_bots() -> void:
	for id in _server.player_ids():
		_server.debug_bot_passive(id, true)


func _until(phase: String, number: int, seconds: float) -> void:
	await _wait(
		func() -> bool:
			return (
				_client.round_info().get("phase") == phase and _client.round_info().number == number
			),
		seconds
	)
	var round := _client.round_info()
	_check(round.get("phase") == phase and round.number == number, "round %d: %s" % [number, phase])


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
	print("clean map test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)
