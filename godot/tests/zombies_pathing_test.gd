extends SceneTree
## Zombies walking Warehouse's navigation mesh on the dedicated server, with
## the real bodies and physics: runs one in this process with a scripted bot
## standing in for a player, holds the rounds so only the test spawns, and
## checks that
##
## - the map bakes a mesh at load, and every window and door gets its link;
## - with only the office side shutter bought, zombies from the start room's
##   and Production's windows tear in and reach the player in the start
##   room, and zombies from the Stock Hall's windows tear in but never come
##   through the shut dispatch shutter or line gate;
## - with every door bought and every window bare, a zombie from every spawn
##   reaches the player in each zone in turn, and hounds from every hound
##   spot reach them too, none stuck for more than 2 s on the way;
## - a horde of 24 zombies and 8 hounds keeps its minds and paths under
##   1 ms a server tick and all of it under 5 ms (it prints the costs).
## godot --headless --path godot --script res://tests/zombies_pathing_test.gd

const BOT := 200
## A walker within this of the player (metres, flat) has reached them: the
## test kills it before its swing lands.
const REACH := 2.4
## No more than this long (seconds) without making 0.4 m.
const STUCK_SECONDS := 2.0
const RUN := 4.6
## The Stock Hall's dividing line (z), which the shut doors stand on.
const HALL_LINE_Z := -0.5

var _port := 30000 + OS.get_process_id() % 20000
var _failures := 0
var _server: NetServer
var _stand := Vector3.ZERO


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	_server.map_scene = load("res://scenes/warehouse.tscn") as PackedScene
	_server.map_name = "Warehouse"
	_server.port = _port
	_server.query_port = -1
	_server.bots = 1
	_server.mode = "zombies"
	_server.auto_start = true
	_server.zombies_harmless = true
	root.add_child(_server)
	_server.debug_hold_zombie_rounds(true)
	_check(
		await _wait_for(func() -> bool: return _server.match_phase() == "playing", 15.0),
		"the game starts"
	)
	_server.debug_hold_zombie_rounds(true)
	_server.debug_bot_passive(BOT, true)

	var nav: Dictionary = _server.zombie_nav()
	_check(int(nav.get("polygons", 0)) > 1500, "Warehouse bakes a mesh: %s" % nav)
	_check(
		not (nav.get("window_links", [false]) as Array).has(false),
		"every window has its link: %s" % [nav.get("window_links")]
	)
	_check(
		not (nav.get("door_links", [false]) as Array).has(false),
		"every door has its link: %s" % [nav.get("door_links")]
	)

	var spawns: Array[Dictionary] = _server.zombie_spawn_points()
	var spots: Array[Dictionary] = _server.hound_spots()
	_check(spawns.size() == 15, "15 zombie spawns, got %d" % spawns.size())

	await _shut_doors(spawns, spots)
	for i in _server.door_count():
		_server.debug_open_door(i)
	for i in _server.window_count():
		_server.debug_set_boards(i, 0)
	for zone: String in ["", "production", "hall", "docks", "field"]:
		await _every_spawn_to(_spot_in(spots, zone), zone, spawns)
	await _hounds(spots)
	await _big_cat(spots)
	await _cost(spawns, spots)
	_finish()


## Only the office side shutter (door 0) bought, every window boarded: the
## start room's and Production's zombies tear in and get to the player in
## the start room; the Stock Hall's stay south of its line.
func _shut_doors(spawns: Array[Dictionary], spots: Array[Dictionary]) -> void:
	_check(_server.debug_open_door(0), "the office side shutter opens")
	_stand_at(_spot_in(spots, ""))
	var walkers := {}
	var kept_out := {}
	for i in spawns.size():
		var window := int(spawns[i]["window"])
		if window < 0:
			continue
		var id := _server.debug_spawn_zombie(i, RUN)
		if window >= 6:
			kept_out[id] = true
		else:
			walkers[id] = "window %d" % window
	var crossed := []
	var seconds := 45.0
	var result := await _chase(walkers, seconds, kept_out, crossed)
	_check(
		(result["reached"] as Array).size() == walkers.size(),
		(
			"with the start room's doors shut but one, its and Production's zombies tear in and"
			+ (
				" reach the player (%d of %d; stuck %s, missing %s)"
				% [
					(result["reached"] as Array).size(),
					walkers.size(),
					result["stuck"],
					result["missing"]
				]
			)
		)
	)
	_check((result["stuck"] as Array).is_empty(), "none stuck: %s" % [result["stuck"]])
	_check(crossed.is_empty(), "no zombie comes through a shut door: %s" % [crossed])
	var torn := true
	for w in range(6, 9):
		torn = torn and _server.window_boards(w) == 0
	_check(torn, "the Stock Hall's zombies tore their windows down")
	_kill_all()


## A zombie from every spawn after the player standing at `at` in `zone`.
func _every_spawn_to(at: Vector3, zone: String, spawns: Array[Dictionary]) -> void:
	_stand_at(at)
	var walkers := {}
	for i in spawns.size():
		walkers[_server.debug_spawn_zombie(i, RUN)] = "spawn %d (%s)" % [i, spawns[i]["zone"]]
	var result := await _chase(walkers, 70.0, {}, [])
	var name := "the start room" if zone.is_empty() else zone
	_check(
		(result["reached"] as Array).size() == walkers.size(),
		(
			"a zombie from every spawn reaches the player in %s (%d of %d in %.1f s; missing %s)"
			% [
				name,
				(result["reached"] as Array).size(),
				walkers.size(),
				result["seconds"],
				result["missing"]
			]
		)
	)
	_check(
		(result["stuck"] as Array).is_empty(),
		"none stuck on the way to %s: %s" % [name, result["stuck"]]
	)
	_kill_all()


func _hounds(spots: Array[Dictionary]) -> void:
	_stand_at(_spot_in(spots, "hall"))
	var walkers := {}
	for spot in spots:
		walkers[_server.debug_spawn_hound(spot["position"])] = "hound from %s" % spot["position"]
	var result := await _chase(walkers, 40.0, {}, [])
	_check(
		(result["reached"] as Array).size() == walkers.size(),
		"a hound from every spot reaches the player (missing %s)" % [result["missing"]]
	)
	_check((result["stuck"] as Array).is_empty(), "no hound stuck: %s" % [result["stuck"]])
	_kill_all()


## The Big Cat walks the navigation mesh between zones (from the Field to the
## Stock Hall, and from the Docks to the start room) without getting stuck.
func _big_cat(spots: Array[Dictionary]) -> void:
	for leg in [["field", "hall"], ["docks", ""]]:
		var from := _spot_in(spots, leg[0])
		var to := _spot_in(spots, leg[1])
		_stand_at(to)
		var id := _server.debug_spawn_big_cat(from)
		_check(id >= 0, "The Big Cat spawns in %s" % leg[0])
		var reached := false
		var stuck := ""
		var anchor_pos := from
		var anchor_clock := 0.0
		var dt := 1.0 / Engine.physics_ticks_per_second
		var clock := 0.0
		var frames := int(45.0 * Engine.physics_ticks_per_second)
		for _frame in frames:
			_server.debug_teleport(BOT, _stand)
			var state: Dictionary = _server.big_cat_state()
			if not state.has("id"):
				break
			var p: Vector3 = state["position"]
			var action := int(state["action"])
			if _flat(p, _stand) < 4.5 and absf(p.y - _stand.y) < 2.0:
				reached = true
				break
			# Ignore arrival lightning / arrival roar / attack windups / pounce.
			if action < 2 or action > 4:
				anchor_pos = p
				anchor_clock = clock
			elif p.distance_to(anchor_pos) > 0.4:
				anchor_pos = p
				anchor_clock = clock
			elif clock - anchor_clock > STUCK_SECONDS:
				stuck = "Big Cat stuck at %s, path %s" % [p, state.get("path", [])]
				break
			clock += dt
			await physics_frame
		var dst := "the start room" if String(leg[1]).is_empty() else String(leg[1])
		_check(
			reached, "The Big Cat walks from %s to %s (%.1f s; %s)" % [leg[0], dst, clock, stuck]
		)
		_check(stuck.is_empty(), "The Big Cat does not get stuck: %s" % stuck)
		if id >= 0:
			_server.debug_kill_zombie(id)
	_kill_all()


## 24 zombies, 8 hounds, and The Big Cat after the player for 10 s, each
## zombie or hound that gets to them killed and sent again from a spawn, so
## the horde stays full.
func _cost(spawns: Array[Dictionary], spots: Array[Dictionary]) -> void:
	_stand_at(_spot_in(spots, "hall"))
	for i in 24:
		_server.debug_spawn_zombie(i % spawns.size(), [1.4, 2.8, 4.6][i % 3])
	for i in 8:
		_server.debug_spawn_hound(spots[i % spots.size()]["position"])
	var cat_id := _server.debug_spawn_big_cat(_spot_in(spots, "field"))
	var frames := int(12.0 * Engine.physics_ticks_per_second)
	var n := 0
	for frame in frames:
		_server.debug_teleport(BOT, _stand)
		for z: Dictionary in _server.zombies_alive():
			var p: Vector3 = z["position"]
			if _flat(p, _stand) < REACH:
				_server.debug_kill_zombie(int(z["id"]))
				if bool(z["hound"]):
					_server.debug_spawn_hound(spots[n % spots.size()]["position"])
				else:
					_server.debug_spawn_zombie(n % spawns.size(), RUN)
				n += 1
		await physics_frame
	var cost := _server.horde_cost()
	var cat_alive := _server.big_cat_state().has("id")
	print(
		(
			(
				"horde of %d + Big Cat (24 zombies, 8 hounds, 1 boss): %.0f us a tick on average,"
				+ " worst %.0f us; their minds and paths %.0f us on average, worst %.0f us"
			)
			% [_server.zombie_count(), cost.x, cost.y, cost.z, cost.w]
		)
	)
	_check(_server.zombie_count() >= 30, "the horde stayed full: %d" % _server.zombie_count())
	_check(cat_alive, "The Big Cat stayed active during the cost benchmark")
	# The bodies' physics is most of it; the pathing is held to a small
	# share of the 8.3 ms tick.
	_check(cost.z < 1000.0, "minds and paths cost under 1 ms a tick: %.0f us" % cost.z)
	_check(cost.x < 3000.0, "the horde costs under 3 ms a tick: %.0f us" % cost.x)
	if cat_id >= 0:
		_server.debug_kill_zombie(cat_id)
	_kill_all()


## Steps the game until every walker in `walkers` (id -> what it is) has got
## to the player or `seconds` pass. A walker in `kept_out` is never to reach
## the start room or Production (north of the hall line): any that does is
## added to `crossed`. Returns "reached" and "stuck" (descriptions),
## "missing" (those that never got there), and "seconds" taken.
func _chase(
	walkers: Dictionary, seconds: float, kept_out: Dictionary, crossed: Array
) -> Dictionary:
	var reached := []
	var stuck := []
	var anchor := {}
	var frames := int(seconds * Engine.physics_ticks_per_second)
	var dt := 1.0 / Engine.physics_ticks_per_second
	var clock := 0.0
	for frame in frames:
		_server.debug_teleport(BOT, _stand)
		var alive := {}
		for z: Dictionary in _server.zombies_alive():
			alive[int(z["id"])] = z
		var left := 0
		for id: int in walkers:
			if not alive.has(id) or kept_out.has(id):
				if kept_out.has(id) and alive.has(id):
					var at: Vector3 = alive[id]["position"]
					if at.z < HALL_LINE_Z and not crossed.has(id):
						crossed.append(id)
				continue
			var p: Vector3 = alive[id]["position"]
			if _flat(p, _stand) < REACH and absf(p.y - _stand.y) < 1.5:
				reached.append(walkers[id])
				_server.debug_kill_zombie(id)
				continue
			left += 1
			# Stuck: under 0.4 m made in 2 s, unless tearing at a boarded
			# window (it stands there for each board).
			var mark: Array = anchor.get(id, [p, clock])
			if p.distance_to(mark[0]) > 0.4:
				anchor[id] = [p, clock]
			elif clock - float(mark[1]) > STUCK_SECONDS:
				if _tearing(p):
					anchor[id] = [p, clock]
				else:
					stuck.append("%s at %s, path %s" % [walkers[id], p, alive[id]["path"]])
					anchor[id] = [p, clock]
			else:
				anchor[id] = mark
		if left == 0:
			break
		clock += dt
		await physics_frame
	var missing := []
	for id: int in walkers:
		if not kept_out.has(id) and not reached.has(walkers[id]):
			missing.append(walkers[id])
	return {"reached": reached, "stuck": stuck, "missing": missing, "seconds": clock}


## Whether `at` is by a window that still has boards up.
func _tearing(at: Vector3) -> bool:
	var spawns: Array[Dictionary] = _server.zombie_spawn_points()
	for s in spawns:
		var w := int(s["window"])
		if w >= 0 and _server.window_boards(w) > 0 and _flat(at, s["position"]) < 6.0:
			return true
	return false


func _spot_in(spots: Array[Dictionary], zone: String) -> Vector3:
	for spot in spots:
		if String(spot["zone"]) == zone:
			return spot["position"]
	push_error("no hound spot in zone '%s'" % zone)
	return Vector3.ZERO


func _stand_at(at: Vector3) -> void:
	_stand = at + Vector3.UP * 0.05
	_server.debug_teleport(BOT, _stand)


func _kill_all() -> void:
	for z: Dictionary in _server.zombies_alive():
		_server.debug_kill_zombie(int(z["id"]))


static func _flat(a: Vector3, b: Vector3) -> float:
	return Vector2(a.x - b.x, a.z - b.z).length()


func _wait_for(condition: Callable, seconds: float) -> bool:
	var frames := int(seconds * Engine.physics_ticks_per_second)
	for _i in frames:
		if condition.call():
			return true
		await physics_frame
	return bool(condition.call())


func _check(ok: bool, what: String) -> void:
	if ok:
		print("ok    ", what)
	else:
		_failures += 1
		push_error("FAIL  " + what)


func _finish() -> void:
	if _failures == 0:
		print("zombies_pathing_test: all checks passed")
	_server.queue_free()
	quit(1 if _failures > 0 else 0)
