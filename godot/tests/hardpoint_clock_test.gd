extends SceneTree
## Headless Hardpoint clock test (the ranked rules): a dedicated server on the
## testing arena with two passive bots and a 20-second clock. The first zone
## is dead for 15 s. While one team holds it alone the match clock stands
## still; empty or contested, the clock runs; and a contested zone at 0:00
## does not play on: the team ahead wins.
## godot --headless --path godot --script res://tests/hardpoint_clock_test.gd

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
	server.bots = 2
	server.bot_skill = "normal"
	server.time_limit_minutes = 20.0 / 60.0
	server.auto_start = true
	root.add_child(server)
	for i in 6 * Engine.physics_ticks_per_second:
		await physics_frame
		if server.match_phase() == "playing":
			break
	_check(server.match_phase() == "playing", "the match starts")
	var ids := [200, 201]
	for id: int in ids:
		server.debug_bot_passive(id, true)
	var blue: int = ids[0] if server.player_team(ids[0]) == 0 else ids[1]
	var red: int = ids[1] if blue == ids[0] else ids[0]
	var zone: Vector3 = server.zone_floors()[server.active_zone()]
	var hill := zone + Vector3(0, 0.1, 0)
	var away := zone + Vector3(9, 0, 0)

	# Standing on the first zone before it is live scores nothing.
	server.debug_teleport(blue, hill)
	server.debug_teleport(red, away)
	await _seconds(14.0)
	_check(server.team_score(0) == 0, "the first zone is dead for its first 15 s")
	_check(not server.match_paused(), "and the clock runs")

	# Held: points come in and the clock stands still.
	await _seconds(1.5)
	_check(server.match_paused(), "holding the zone stops the clock")
	var left := server.match_time_left()
	await _seconds(6.0)
	_check(
		is_equal_approx(server.match_time_left(), left),
		"it stands still while held, %.2f s to %.2f s" % [left, server.match_time_left()]
	)
	_check(server.team_score(0) >= 5, "a point a second, got %d" % server.team_score(0))

	# Empty: it runs on.
	server.debug_teleport(blue, away)
	await _seconds(1.0)
	_check(server.match_time_left() < left - 0.8, "an empty zone lets it run")

	# Contested: it runs out, and the match ends there, with the lead.
	server.debug_teleport(blue, hill)
	server.debug_teleport(red, hill + Vector3(0.8, 0, 0))
	var score := server.team_score(0)
	for i in 8 * Engine.physics_ticks_per_second:
		await physics_frame
		if server.match_phase() == "ended":
			break
	_check(server.match_phase() == "ended", "a contested zone does not hold the match open")
	_check(server.team_score(0) <= score + 1, "nor does it score")
	_check(server.match_winner() == 0, "the team ahead wins, got %d" % server.match_winner())
	server.queue_free()
	_finish()


func _seconds(seconds: float) -> void:
	for i in int(seconds * Engine.physics_ticks_per_second):
		await physics_frame


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1


func _finish() -> void:
	print("hardpoint clock test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)
