extends SceneTree
## Respawns in a bot match on Breakwater (rust/sim/src/spawn_area.rs), on the
## running server: nobody comes back in an enemy's sight or beside one, each
## team spawns in one area at a time, the areas follow the hill when it moves,
## and in Domination they flip when the teams have traded home flags. The
## spawns once never moved in 2,285 of them.
## godot --headless --path godot --script res://tests/spawn_areas_test.gd

const SERVER_SCENE := "res://scenes/server.tscn"
const BREAKWATER := "res://scenes/breakwater.tscn"
const FIRST_BOT := 200
const BOTS := 8
## Two hills and most of a third.
const HARDPOINT_SECONDS := 165
const MIN_ENEMY_DISTANCE := 8.0
## A standing player's eyes, and the chest and head an enemy could see.
const EYE := 1.62
const BODY: Array[float] = [1.0, 1.6]

var _port := 30000 + OS.get_process_id() % 20000
var _failures := 0
## Spawn point position -> its area's name.
var _areas := {}


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	await _hardpoint()
	await _domination()
	print("spawn areas test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)


func _start(mode: String) -> NetServer:
	var server := (load(SERVER_SCENE) as PackedScene).instantiate() as NetServer
	server.map_scene = load(BREAKWATER) as PackedScene
	server.mode = mode
	server.port = _port
	server.query_port = -1
	server.bots = BOTS
	server.bot_skill = "hard"
	server.auto_start = true
	root.add_child(server)
	for i in 5:
		await physics_frame
	_areas.clear()
	for point: Node3D in server.find_child("SpawnPoints", true, false).get_children():
		_areas[point.global_position] = String(point.get_meta("area"))
	for i in 60 * Engine.physics_ticks_per_second:
		await physics_frame
		if server.match_phase() == "playing":
			break
	_check(server.match_phase() == "playing", "the %s match starts" % mode)
	return server


func _area_at(position: Vector3) -> String:
	var best: Vector3 = _areas.keys()[0]
	for at: Vector3 in _areas:
		if at.distance_to(position) < best.distance_to(position):
			best = at
	return _areas[best] if best.distance_to(position) < 1.0 else ""


func _hardpoint() -> void:
	var server := await _start("hp")
	var space := server.get_world_3d().direct_space_state
	var alive := {}
	var spawns := 0
	var seen := 0
	var close := 0
	var off_area := 0
	# For each team, each spawn's hill and area, in order.
	var history := [[], []]
	for i in HARDPOINT_SECONDS * Engine.physics_ticks_per_second:
		await physics_frame
		for id: int in server.player_ids():
			var now := server.player_alive(id)
			if now and alive.get(id, true) == false:
				spawns += 1
				var at := server.player_position(id)
				var team := server.player_team(id)
				var area := _area_at(at)
				off_area += 1 if area.is_empty() else 0
				history[team].append([server.active_zone(), area])
				for other: int in server.player_ids():
					if server.player_team(other) == team or not server.player_alive(other):
						continue
					var enemy := server.player_position(other)
					close += 1 if enemy.distance_to(at) < MIN_ENEMY_DISTANCE else 0
					seen += 1 if _sees(space, enemy, at) else 0
			alive[id] = now
	print("spawn areas: %d Hardpoint respawns, %s" % [spawns, history])
	_check(spawns >= 20, "enough respawns to judge, %d" % spawns)
	_check(off_area == 0, "every respawn is at a spawn point, %d are not" % off_area)
	_check(close == 0, "nobody respawns within 8 m of an enemy, %d did" % close)
	_check(seen == 0, "nobody respawns in an enemy's sight, %d did" % seen)
	for team in 2:
		var areas := {}
		var moves := 0
		var last: Array = []
		for spawn: Array in history[team]:
			areas[spawn[1]] = true
			# On one hill a team moves only when pushed out.
			if last and last[0] == spawn[0] and last[1] != spawn[1]:
				moves += 1
			last = spawn
		_check(areas.size() >= 2, "team %d's spawns follow the hill: %s" % [team, areas.keys()])
		_check(
			moves <= maxi(2, history[team].size() / 5),
			(
				"team %d's spawns hold: %d of %d moved within a hill"
				% [team, moves, history[team].size()]
			)
		)
	server.queue_free()
	await physics_frame


## Whether a player with their feet at `from` can see one at `at`.
func _sees(space: PhysicsDirectSpaceState3D, from: Vector3, at: Vector3) -> bool:
	for height in BODY:
		var query := PhysicsRayQueryParameters3D.create(
			from + Vector3.UP * EYE, at + Vector3.UP * height, 1
		)
		if space.intersect_ray(query).is_empty():
			return true
	return false


func _domination() -> void:
	var server := await _start("dom")
	var ids := server.player_ids()
	var floors := server.dom_flag_floors()
	for id in ids:
		server.debug_bot_passive(id, true)
	_check(await _side_after_kill(server, 0) == "west", "team 0 starts on the west side")
	# Each team takes the other's home flag.
	var held := [[], []]
	for id in ids:
		held[server.player_team(id)].append(id)
	for i in 40 * Engine.physics_ticks_per_second:
		if server.dom_flag_owner(2) == 0 and server.dom_flag_owner(0) == 1:
			break
		for team in 2:
			for id: int in held[team]:
				server.debug_teleport(id, floors[2 if team == 0 else 0] + Vector3.UP * 0.1)
		await physics_frame
	_check(server.dom_flag_owner(2) == 0 and server.dom_flag_owner(0) == 1, "the home flags trade")
	_check(await _side_after_kill(server, 0) == "east", "team 0 now spawns behind flag C")
	_check(await _side_after_kill(server, 1) == "west", "team 1 now spawns behind flag A")
	server.queue_free()
	await physics_frame


## Kills one of `team` and returns the side of the map they come back on.
func _side_after_kill(server: NetServer, team: int) -> String:
	for id in server.player_ids():
		if server.player_team(id) != team or not server.player_alive(id):
			continue
		server.debug_kill(id)
		for i in 15 * Engine.physics_ticks_per_second:
			await physics_frame
			if i > 10 and server.player_alive(id):
				return _area_at(server.player_position(id)).get_slice(" ", 0)
	return ""


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
