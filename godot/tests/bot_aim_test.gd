extends SceneTree
## Headless test of how well bots shoot, against a target that stands still
## and never fights back: runs a Team Deathmatch server in this process on
## the plain test scene with one bot a side. A bot at every skill hits it at
## close range but misses more than it hits, harder bots hit more, a bot does
## not see an enemy past its skill's range, and one lying prone in the open is
## seen and shot like any other.
## godot --headless --path godot --script res://tests/bot_aim_test.gd

const SHOOTER := 200
const TARGET := 201
const SHOOTER_AT := Vector3(0.0, 0.1, 20.0)
const SECONDS := 12

var _port := 30000 + OS.get_process_id() % 20000
var _failures := 0
var _server: NetServer


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	_server.map_scene = load("res://scenes/main.tscn") as PackedScene
	_server.map_name = "Arena"
	_server.port = _port
	_server.query_port = -1
	_server.bots = 2
	_server.bot_skill = "normal"
	_server.auto_start = true
	root.add_child(_server)
	for i in 30 * Engine.physics_ticks_per_second:
		await physics_frame
		if _server.match_phase() == "playing":
			break
	var rates := {}
	for skill: String in ["easy", "normal", "hard"]:
		var near: Dictionary = await _shoot(skill, 12.0, false)
		_check(near.shots >= 15, "%s: it shoots, %d shots" % [skill, near.shots])
		var prone: Dictionary = await _shoot(skill, 12.0, true)
		_check(prone.down, "%s: the target lies prone" % skill)
		_check(
			prone.shots >= 15 and prone.hits >= 1,
			"%s: a prone target is shot too, %d of %d" % [skill, prone.hits, prone.shots]
		)
		# Both targets together, for enough shots to judge by.
		var rate: float = float(near.hits + prone.hits) / maxf(near.shots + prone.shots, 1.0)
		rates[skill] = rate
		_check(
			rate > 0.05 and rate < 0.5,
			"%s: at 12 m it hits, but misses more, %.0f%%" % [skill, rate * 100.0]
		)
	_check(
		rates.easy < rates.hard,
		"Hard hits more than Easy, %.0f%% to %.0f%%" % [rates.hard * 100.0, rates.easy * 100.0]
	)
	var far: Dictionary = await _shoot("easy", 32.0, false)
	_check(far.first == 0, "an Easy bot does not shoot at 32 m, %d shots" % far.first)
	print("bot aim test: %d failure(s)" % _failures)
	_server.queue_free()
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)


## Has a bot at `skill` shoot at the target, `distance` metres down the open
## middle of the scene, for SECONDS: the shots and hits,
## the shots in the first two seconds (before it walks closer), and whether
## the target was down.
func _shoot(skill: String, distance: float, prone: bool) -> Dictionary:
	_server.debug_bot_skill(SHOOTER, skill)
	_server.debug_bot_passive(TARGET, true)
	_server.debug_prone(TARGET, prone)
	var target := SHOOTER_AT + Vector3.FORWARD * distance
	var before: Dictionary = _server.player_stats(SHOOTER)
	var first := 0
	var down := false
	for i in SECONDS * Engine.physics_ticks_per_second:
		# Both held where they are: only the aim is measured.
		if i % 12 == 0:
			_server.debug_teleport(SHOOTER, SHOOTER_AT)
			_server.debug_teleport(TARGET, target)
		if i % 240 == 0:
			_server.debug_arm(SHOOTER, "m4")
			_server.debug_bot_face(SHOOTER, target)
		await physics_frame
		down = down or _server.bot_status(TARGET).get("stance", "") == "Prone"
		if i == 2 * Engine.physics_ticks_per_second:
			first = int(_server.player_stats(SHOOTER).shots) - int(before.shots)
	_server.debug_prone(TARGET, false)
	var after: Dictionary = _server.player_stats(SHOOTER)
	var shots := int(after.shots) - int(before.shots)
	var hits := int(after.hits) - int(before.hits)
	return {"shots": shots, "hits": hits, "first": first, "down": down}


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
