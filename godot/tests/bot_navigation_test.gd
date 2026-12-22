extends SceneTree
## Headless bot navigation test: bakes the bots' navigation mesh on Breakwater
## the way the dedicated server does, and checks that rooms behind its narrow
## doorways join the rest of the mesh, on both halves of the half-turn map.
## With 0.25 m voxels and a 0.4 m agent the bake once shut one mirrored room's
## inner door and not its twin's, so bots that wandered into that room never
## found a way out, and one team lost every objective mode. Every raised floor
## must join it too: the rack deck's stair once ended inside a booth, and a
## plan chest shut the control house's stair head. The bots must also find
## places to stand in every Hardpoint zone, however late the engine puts the
## mesh on its map: on a busy machine they once looked too early, found none,
## and walked to random points of the zones all match.
## godot --headless --path godot --script res://tests/bot_navigation_test.gd

const SERVER_SCENE := "res://scenes/server.tscn"
const BREAKWATER := "res://scenes/breakwater.tscn"
## Points inside the control house's two ground-floor rooms, which open only
## through 1.6 m doors, each with its twin ((x, z) -> (-x, -z)), and a point
## in the middle of the map.
const ROOMS := [
	Vector3(-27.0, 0.2, -20.5),
	Vector3(27.0, 0.2, 20.5),
	Vector3(-27.0, 0.2, -8.0),
	Vector3(27.0, 0.2, 8.0),
]
## Raised floors a player can hold: both ends of the rack deck, the control
## house's two upper rooms, and the workshop's roof deck, with their twins.
const RAISED := [
	Vector3(-4.9, 3.7, 3.5),
	Vector3(4.9, 3.7, -3.5),
	Vector3(-27.0, 3.9, -7.0),
	Vector3(27.0, 3.9, 7.0),
	Vector3(-24.5, 3.9, -22.0),
	Vector3(24.5, 3.9, 22.0),
	Vector3(-28.0, 4.5, 15.0),
	Vector3(28.0, 4.5, -15.0),
]
const MIDDLE := Vector3(0.0, 0.3, 0.0)

var _port := 30000 + OS.get_process_id() % 20000
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var server := (load(SERVER_SCENE) as PackedScene).instantiate() as NetServer
	server.map_scene = load(BREAKWATER) as PackedScene
	server.port = _port
	server.query_port = -1
	server.bots = 1
	server.bot_skill = "normal"
	server.mode = "hardpoint"
	root.add_child(server)
	for i in 30:
		await physics_frame
		if server.has_bot_navigation():
			break
	_check(server.has_bot_navigation(), "the navigation mesh bakes")
	var region := server.find_child("BotNavigation", true, false) as NavigationRegion3D
	if region:
		var map := region.get_world_3d().navigation_map
		# The map syncs its regions on the physics frames after they join.
		for i in 240:
			await physics_frame
			if NavigationServer3D.map_get_path(map, ROOMS[0], MIDDLE, true).size() > 0:
				break
		for room: Vector3 in ROOMS + RAISED:
			var path := NavigationServer3D.map_get_path(map, room, MIDDLE, true)
			var end: Vector3 = path[path.size() - 1] if path.size() > 0 else room
			_check(
				end.distance_to(MIDDLE) < 1.0,
				"a path leads from the floor at %s to the middle (ends at %s)" % [room, end]
			)
	for i in 1200:
		if not server.bot_zone_spots().is_empty():
			break
		await physics_frame
	var spots := server.bot_zone_spots()
	_check(spots.size() == 5, "the bots looked for places to stand in all five zones")
	for i in spots.size():
		_check(spots[i] > 0, "zone %d has places to stand (%d)" % [i, spots[i]])
	for i in 60:
		if server.bot_overlooks().size() == 5:
			break
		await physics_frame
	var overlooks := server.bot_overlooks()
	_check(overlooks.size() == 5, "the bots looked for places over all five zones")
	_check(
		Array(overlooks).any(func(count: int) -> bool: return count > 0),
		"a raised floor watches the way in to a zone (%s)" % overlooks
	)
	server.queue_free()
	print("bot navigation test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
