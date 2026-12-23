extends SceneTree
## Headless bot navigation test: bakes the bots' navigation mesh on every
## map the way the dedicated server does, and checks that every room behind a narrow
## doorway joins the rest of the mesh. With 0.25 m voxels and a 0.4 m agent the
## bake once shut one room's inner door, so bots that wandered into that room
## never found a way out, and one team lost every objective mode. Every raised
## floor must join it too: a stair once ended inside a booth, and a plan chest
## shut another's head. The bots must also find
## places to stand in every Hardpoint zone, however late the engine puts the
## mesh on its map: on a busy machine they once looked too early, found none,
## and walked to random points of the zones all match.
## godot --headless --path godot --script res://tests/bot_navigation_test.gd

const SERVER_SCENE := "res://scenes/server.tscn"
## By map: a point in every room, away from its furniture; raised floors a
## player can hold (Breakwater: the upper floors of the harbour office and the
## net loft, the boat shed's gallery, the cold store's platform, and the terrace
## on the hard; Saffron: the upper rooms of the hotel and the police post, and
## the courtyard's two galleries); and a point in the middle of the map.
const MAPS := {
	"res://scenes/breakwater.tscn":
	{
		"rooms":
		[
			Vector3(-28.0, 0.2, -13.0),
			Vector3(-18.0, 0.2, -20.0),
			Vector3(-5.0, 0.2, -18.0),
			Vector3(6.0, 0.2, -22.0),
			Vector3(20.0, 0.2, -12.0),
			Vector3(31.0, 0.2, -8.0),
			Vector3(-20.0, 0.2, 5.0),
			Vector3(-20.0, 0.2, 14.0),
			Vector3(21.0, 0.2, 7.5),
			Vector3(-5.0, 0.2, 14.0),
			Vector3(5.0, 0.2, 17.0),
			Vector3(5.8, -1.2, -8.0),
		],
		"raised":
		[
			Vector3(6.0, 3.9, -18.0),
			Vector3(-20.0, 3.9, 8.0),
			Vector3(22.0, 3.3, 4.6),
			Vector3(25.0, 1.2, -25.3),
			Vector3(12.0, 1.3, 6.5),
		],
		"middle": Vector3(-1.4, 0.1, 6.8),
	},
	"res://scenes/saffron.tscn":
	{
		"rooms":
		[
			Vector3(-30.0, 0.35, -16.0),
			Vector3(30.0, 0.35, 15.5),
			Vector3(-22.5, 0.35, 12.0),
			Vector3(22.5, 0.35, -11.5),
			Vector3(-20.0, 0.35, 21.5),
			Vector3(32.0, 0.35, -17.5),
			Vector3(-9.5, 0.35, -30.0),
			Vector3(8.0, 0.35, -34.0),
			Vector3(-9.0, 0.35, -14.0),
			Vector3(-3.0, 0.35, 26.0),
			Vector3(12.5, 0.35, 18.0),
		],
		"raised":
		[
			Vector3(-30.0, 3.95, -10.0),
			Vector3(30.0, 3.95, 10.0),
			Vector3(-9.8, 3.95, 0.0),
			Vector3(9.8, 3.95, 0.0),
		],
		"middle": Vector3(1.5, 0.2, -4.5),
	},
}

var _port := 30000 + OS.get_process_id() % 20000
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for path: String in MAPS:
		print("-- %s" % path)
		await _check_map(path)
		_port += 1
	print("bot navigation test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)


func _check_map(path: String) -> void:
	var rooms: Array = MAPS[path]["rooms"]
	var raised: Array = MAPS[path]["raised"]
	var middle: Vector3 = MAPS[path]["middle"]
	var server := (load(SERVER_SCENE) as PackedScene).instantiate() as NetServer
	server.map_scene = load(path) as PackedScene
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
			if NavigationServer3D.map_get_path(map, rooms[0], middle, true).size() > 0:
				break
		for room: Vector3 in rooms + raised:
			var way := NavigationServer3D.map_get_path(map, room, middle, true)
			var end: Vector3 = way[way.size() - 1] if way.size() > 0 else room
			_check(
				end.distance_to(middle) < 1.0,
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
	for i in 4:
		await process_frame


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
