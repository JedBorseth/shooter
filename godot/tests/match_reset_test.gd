extends SceneTree
## Headless test of how a match ends and the next one begins: a Hardpoint
## server on the testing arena with two bots and a short clock. The result
## stops everyone where they stand; the countdown after it finds everyone at
## their side's spawns with full magazines and nothing left of the last match,
## and holds them there until it starts.
## godot --headless --path godot --script res://tests/match_reset_test.gd

const IDS: Array[int] = [200, 201]

var _failures := 0
## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var server := (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	server.map_scene = load("res://scenes/main.tscn") as PackedScene
	server.map_name = "Arena"
	server.mode = "hardpoint"
	server.port = _port
	server.query_port = -1
	server.bots = IDS.size()
	server.bot_skill = "normal"
	server.time_limit_minutes = 5.0 / 60.0
	server.auto_start = true
	root.add_child(server)

	await _until(server, "countdown", 6)
	await _seconds(0.5)
	var spawns := _places(server)
	await _seconds(2.0)
	_check(_moved(server, spawns) < 0.1, "the countdown holds everyone at their spawn")
	await _until(server, "playing", 6)
	_check(_moved(server, spawns) < 0.1, "and the match starts them there")
	await _seconds(3.0)
	_check(_moved(server, spawns) > 2.0, "then they are off")

	# The match ends with a bot dead, a magazine part used, a cloud up, and the
	# hill in play.
	# An automatic, which keeps firing while the trigger is held.
	server.debug_arm(IDS[0], "m4")
	server.debug_fire(IDS[0], true)
	await _until(server, "ended", 6)
	var shooter := server.bot_status(IDS[0])
	_check(shooter.magazine < shooter.capacity, "one magazine is part used")
	server.debug_fire(IDS[0], false)
	server.debug_grenade(IDS[0], "smoke", Vector3(0, 0.5, 0), 0.1)
	await _seconds(1.0)
	_check(server.smoke_positions().size() == 1, "smoke hangs behind the results")
	var ended := _places(server)
	await _seconds(3.0)
	_check(_moved(server, ended) < 0.1, "the result stops everyone where they stand")
	server.debug_kill(IDS[1])
	await _seconds(6.0)
	_check(not server.player_alive(IDS[1]), "and nobody comes back during it")

	# The final killcam, if a kill ended it, adds to the results.
	await _until(server, "countdown", 30)
	await _seconds(0.2)
	_check(server.smoke_positions().is_empty(), "the next countdown has no smoke left")
	_check(_moved(server, spawns) < 1.0, "everyone is back at their spawn")
	for id: int in IDS:
		_check(server.player_alive(id), "%d is alive" % id)
		_check(server.player_health(id) >= 100.0, "%d is at full health" % id)
		var status := server.bot_status(id)
		_check(status.magazine == status.capacity, "%d has a full magazine" % id)
	_check(server.team_score(0) + server.team_score(1) == 0, "the score is level at nothing")
	server.queue_free()
	_finish()


func _places(server: NetServer) -> Array[Vector3]:
	var out: Array[Vector3] = []
	for id: int in IDS:
		out.append(server.player_position(id))
	return out


## The furthest anyone is from `places`, level with the ground.
func _moved(server: NetServer, places: Array[Vector3]) -> float:
	var most := 0.0
	var now := _places(server)
	for i in places.size():
		var by := now[i] - places[i]
		most = maxf(most, Vector2(by.x, by.z).length())
	return most


func _until(server: NetServer, phase: String, seconds: float) -> void:
	for i in int(seconds * Engine.physics_ticks_per_second):
		if server.match_phase() == phase:
			return
		await physics_frame
	_check(false, "the match reaches %s" % phase)


func _seconds(seconds: float) -> void:
	for i in int(seconds * Engine.physics_ticks_per_second):
		await physics_frame


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1


func _finish() -> void:
	print("match reset test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)
