extends SceneTree
## Walks a player over every map: from both teams' start spawns to every
## Hardpoint hill, bomb site and Domination flag, up every stair, and out of
## every spawn point, with the game's own player and no jumping. The bots'
## navigation mesh gives the route; the player has to be able to walk it. A
## Hardpoint hill once could not be reached: both the stairs up to it ran into
## walls, and nothing noticed.
## godot --headless --path godot --script res://tests/map_routes_test.gd

const SERVER_SCENE := "res://scenes/server.tscn"
## By map: every stair, foot to head, and ways the bots do not use, walked in a
## straight line from point to point (Breakwater's ramp and gangplank).
const MAPS := {
	"res://scenes/breakwater.tscn":
	{
		"stairs":
		{
			"the net loft's stair": [Vector3(-32.0, 0.2, 9.6), Vector3(-32.0, 3.8, 17.6)],
			"the harbour office's stair": [Vector3(-9.0, 0.2, -27.0), Vector3(-1.2, 3.8, -27.0)],
			"the boat shed's stair": [Vector3(32.7, 0.2, 12.4), Vector3(31.0, 3.2, 4.6)],
			"the cold store's platform steps":
			[Vector3(17.6, 0.0, -25.3), Vector3(21.4, 1.1, -25.3)],
		},
		"climbs":
		{
			"down into the dock by the ramp": [Vector3(12.8, 0.0, -2.0), Vector3(6.6, -1.2, -2.0)],
			"up the rock bank from Market Lane onto the trawler":
			[Vector3(-14.5, 0.0, -1.4), Vector3(-6.6, 2.3, -1.35), Vector3(-0.8, 2.4, -1.1)],
			"up the slope and the plank from the terrace onto the trawler":
			[Vector3(9.8, 1.2, 6.0), Vector3(7.7, 1.25, 4.4), Vector3(2.0, 2.4, -1.2)],
		},
	},
	"res://scenes/saffron.tscn":
	{
		"stairs":
		{
			"the hotel's stair": [Vector3(-21.25, 0.15, -17.3), Vector3(-21.3, 3.8, -25.7)],
			"the police post's stair": [Vector3(21.25, 0.15, 16.8), Vector3(21.3, 3.8, 23.9)],
			"the caravanserai's west stair": [Vector3(-2.6, 0.0, 9.7), Vector3(-9.8, 3.8, 9.5)],
			"the caravanserai's east stair": [Vector3(3.3, 0.0, -10.8), Vector3(9.8, 3.8, -10.6)],
		},
		"climbs": {},
	},
}
## Slower than this over the whole route means the player was held up.
const MIN_SPEED := 2.5
## How far out of each spawn point to walk, in metres; the rest of the way is
## the first point's.
const WAY_OUT := 6.0
## Sprint while the next waypoint is further than this.
const SPRINT_OVER := 3.0
## Within this of a waypoint, across the floor, the player has reached it.
const REACHED := 0.45
## And this far above or below the last one.
const REACHED_HEIGHT := 0.6

var _port := 30000 + OS.get_process_id() % 20000
var _failures := 0
var _map := RID()
var _player: FpsPlayer


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	for path: String in MAPS:
		print("-- %s" % path)
		await _check_map(path)
		_port += 1
	print("map routes test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)


func _check_map(path: String) -> void:
	var server := (load(SERVER_SCENE) as PackedScene).instantiate() as NetServer
	server.map_scene = load(path) as PackedScene
	server.port = _port
	server.query_port = -1
	server.bots = 1
	server.bot_skill = "normal"
	root.add_child(server)
	for i in 600:
		await physics_frame
		if server.has_bot_navigation():
			break
	var region := server.find_child("BotNavigation", true, false) as NavigationRegion3D
	_check(region != null, "the navigation mesh bakes")
	if region:
		var mesh := region.navigation_mesh
		server.queue_free()
		await physics_frame
		await _walk_everywhere(path, mesh)


func _walk_everywhere(path: String, mesh: NavigationMesh) -> void:
	var level := (load(path) as PackedScene).instantiate() as Node3D
	# The practice targets of offline play stand in the way; no match has them.
	level.get_node("Targets").free()
	root.add_child(level)
	current_scene = level
	_player = level.get_node("Player") as FpsPlayer
	var region := NavigationRegion3D.new()
	region.navigation_mesh = mesh
	level.add_child(region)
	_map = region.get_navigation_map()
	NavigationServer3D.map_set_cell_size(_map, mesh.cell_size)
	NavigationServer3D.map_set_cell_height(_map, mesh.cell_height)
	var spawns := {0: [], 1: []}
	for point: Node3D in level.get_node("SpawnPoints").get_children():
		spawns[int(point.get_meta("team"))].append(point.global_position)
	for i in 240:
		await physics_frame
		if _route(spawns[0][0], spawns[1][0]).size() > 1:
			break
	for team: int in spawns:
		var from: Vector3 = spawns[team][0]
		var side: String = ["Blue", "Red"][team]
		for group: String in ["Hardpoints", "ChargeSites", "DominationFlags"]:
			for place: Node3D in level.get_node(group).get_children():
				await _walk(from, _floor_of(place), "%s spawn to %s" % [side, place.name])
		for i in range(1, spawns[team].size()):
			var out := "out of %s spawn point %d" % [side, i]
			await _walk(spawns[team][i], spawns[team][0], out, WAY_OUT)
	var stairs: Dictionary = MAPS[path]["stairs"]
	for stair: String in stairs:
		var ends: Array = stairs[stair]
		await _walk(ends[0], ends[1], "up " + stair)
	var climbs: Dictionary = MAPS[path]["climbs"]
	for climb: String in climbs:
		await _follow(PackedVector3Array(climbs[climb]), climb)
	level.queue_free()
	for i in 4:
		await physics_frame


## Somewhere to stand in an objective: the navigation mesh's nearest point to
## the middle of its floor.
func _floor_of(place: Node3D) -> Vector3:
	var size: Vector3 = place.get_meta("size", Vector3.ZERO)
	return place.global_position - Vector3.UP * size.y / 2.0


func _route(from: Vector3, to: Vector3) -> PackedVector3Array:
	return NavigationServer3D.map_get_path(_map, from, to, true)


## Walks the route from `from` to `to`, or the first `most` metres of it.
func _walk(from: Vector3, to: Vector3, what: String, most := INF) -> void:
	var route := _route(from, to)
	if route.size() < 2 or route[-1].distance_to(to) > 1.5:
		var end: Vector3 = route[-1] if route.size() else from
		_check(false, "%s: no way on foot, the route ends at %s" % [what, end])
		return
	var length := 0.0
	for i in range(1, route.size()):
		length += route[i - 1].distance_to(route[i])
		if length >= most:
			route.resize(i + 1)
			break
	await _follow(route, what)


## Has the player walk a route from its first point to its last.
func _follow(route: PackedVector3Array, what: String) -> void:
	var length := 0.0
	for i in range(1, route.size()):
		length += route[i - 1].distance_to(route[i])
	_player.teleport(route[0] + Vector3.UP * 0.05, 0.0)
	Input.action_press("move_forward")
	var next := 1
	var ticks := 0
	var limit := int((length / MIN_SPEED + 1.5) * Engine.physics_ticks_per_second)
	while next < route.size() and ticks < limit:
		var to_next := route[next] - _player.global_position
		var flat := Vector2(to_next.x, to_next.z)
		var last := next == route.size() - 1
		if flat.length() < REACHED and (not last or absf(to_next.y) < REACHED_HEIGHT):
			next += 1
			continue
		_player.set_look(atan2(-flat.x, -flat.y), 0.0)
		# Sprinting saves time on the straights; round the corners it overshoots.
		if flat.length() > SPRINT_OVER:
			Input.action_press("sprint")
		else:
			Input.action_release("sprint")
		await physics_frame
		ticks += 1
	Input.action_release("sprint")
	Input.action_release("move_forward")
	var seconds := float(ticks) / Engine.physics_ticks_per_second
	_check(
		next == route.size(),
		(
			"%s: %.0f m in %.1f s%s"
			% [
				what,
				length,
				seconds,
				"" if next == route.size() else ", stuck at %s" % _player.global_position
			]
		)
	)


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
