extends SceneTree
## Headless test of Warehouse's Zombies layout (tools/warehouse_zombies_layout.py),
## on the map's real collision:
##
## - every machine, wall weapon, crate spot, door, and window has standing
##   room in front of it and overlaps nothing solid;
## - with every door open, a player can walk from the start to all of them;
## - with the doors shut, the start room is sealed: no other zone is
##   reachable, and each door alone opens its own zones;
## - a zombie can walk from each window's spawn to the window, and climb
##   through it into the room once its boards are gone;
## - every zone has its windows or spawns, a hound spot, and something to buy,
##   and the crate has spots in three zones or more.
## godot --headless --path godot --script res://tests/zombies_layout_test.gd

const LEVEL := "res://scenes/warehouse.tscn"
const CELL := 0.5
const X := [-36.0, 45.0]
const Z := [-38.5, 43.0]
## What a player collides with (`body::PLAYER_COLLISION_MASK`).
const PLAYER_MASK := 1 | 1 << 4 | 1 << 6
## What a zombie collides with, but window boards (`horde::build_body`).
const ZOMBIE_MASK := 1 | 1 << 5
## Highest step between neighbouring cells a player walks up.
const STEP := 0.55
## A point in each zone, to tell which zone a cell is in.
const ZONE_PROBES := {
	"": Vector3(30.0, 0.0, -10.0),
	"production": Vector3(0.0, 0.0, -15.0),
	"hall": Vector3(0.0, 0.0, 20.0),
	"docks": Vector3(0.0, -1.25, 38.5),
	"field": Vector3(-25.0, 0.0, -30.0),
}

var _failures := 0
var _space: PhysicsDirectSpaceState3D
var _scene: Node3D
var _nx := 0
var _nz := 0
var _floor := PackedFloat32Array()
var _fits := PackedByteArray()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_scene = (load(LEVEL) as PackedScene).instantiate() as Node3D
	for n in ["Player", "HUD", "PauseMenu", "Director"]:
		var node := _scene.get_node_or_null(n)
		if node != null:
			_scene.remove_child(node)
			node.free()
	root.add_child(_scene)
	for i in 3:
		await physics_frame
	_space = _scene.get_world_3d().direct_space_state

	_check_counts()
	_check_clearance()

	# Every door open: sample the floor once, then shut them in the flood.
	var doors: Array[Node3D] = []
	for door: Node3D in _scene.get_node("Doors").get_children():
		doors.append(door)
		door.call("set_open", true, false)
	for i in 2:
		await physics_frame
	_sample()
	var door_cells := {}
	for i in doors.size():
		for k in _cells_in(doors[i]):
			door_cells[k] = i
	var start := (_scene.get_node("SpawnPoints").get_child(0) as Node3D).global_position

	var all_doors: Array[int] = []
	for i in doors.size():
		all_doors.append(i)
	var everything := _flood(start, door_cells, all_doors)
	print(
		(
			"cells %d fitting %d, reached with every door open %d"
			% [_fits.size(), _all_fitting().size(), everything.size()]
		)
	)
	for target: Dictionary in _use_points():
		_check(
			everything.has(_key_near(target.at, everything)),
			"%s can be reached with every door open" % target.name
		)

	var sealed := _flood(start, door_cells, [])
	for zone: String in ZONE_PROBES:
		var reached := sealed.has(_key_near(ZONE_PROBES[zone], sealed, 1.5))
		_check(
			reached == (zone == ""),
			(
				'with the doors shut, zone "%s" %s'
				% [zone, "is reachable" if zone == "" else "is sealed off"]
			)
		)
	# Each door from the start room opens only its own zones.
	for i in doors.size():
		var opened := _flood(start, door_cells, [i])
		if opened.size() == sealed.size():
			continue  # Not reachable from the start alone (a deeper door).
		var zones: PackedStringArray = String(doors[i].get("zone")).split(",")
		for zone: String in ZONE_PROBES:
			if zone == "":
				continue
			var reached := opened.has(_key_near(ZONE_PROBES[zone], opened, 1.5))
			_check(
				reached == zones.has(zone),
				(
					'door %s %s zone "%s"'
					% [doors[i].name, "opens" if zones.has(zone) else "keeps shut", zone]
				)
			)

	_check_windows()
	_finish()


## The plan: what each zone holds.
func _check_counts() -> void:
	var zones := {}
	for zone: String in ZONE_PROBES:
		zones[zone] = {"spawns": 0, "hounds": 0, "buy": 0}
	for spawn: Node3D in _scene.get_node("Spawns").get_children():
		zones[String(spawn.get_meta("zone", ""))].spawns += 1
	for hound: Node3D in _scene.get_node("HoundSpawns").get_children():
		zones[String(hound.get_meta("zone", ""))].hounds += 1
	var windows := 0
	for spawn: Node3D in _scene.get_node("Spawns").get_children():
		if spawn.has_meta("barrier") and String(spawn.get_meta("zone", "")) == "":
			windows += 1
	_check(windows >= 4, "the start room has 4 windows or more, got %d" % windows)
	for node: Node3D in _buyables():
		zones[_zone_of(node.global_position)].buy += 1
	for zone: String in zones:
		var z: Dictionary = zones[zone]
		_check(z.spawns > 0, 'zone "%s" has zombie spawns (%d)' % [zone, z.spawns])
		_check(z.hounds > 0, 'zone "%s" has a hound spot (%d)' % [zone, z.hounds])
		_check(z.buy > 0, 'zone "%s" has something to buy (%d)' % [zone, z.buy])
	var crate_zones := {}
	for crate: Node3D in _scene.get_node("MysteryCrates").get_children():
		crate_zones[_zone_of(crate.global_position)] = true
	_check(
		crate_zones.size() >= 3,
		"the crate has spots in 3 zones or more, got %d" % crate_zones.size()
	)
	_check(
		_zone_of(_scene.get_node("MysteryCrates").get_child(0).global_position) == "",
		"the crate starts in the start room"
	)
	var start_weapons := 0
	for rack: Node3D in _scene.get_node("WallWeapons").get_children():
		if _zone_of(rack.global_position) == "":
			start_weapons += 1
	_check(start_weapons >= 2, "the start room has two wall weapons, got %d" % start_weapons)
	_check(
		_zone_of((_scene.get_node("DrinkMachines/SecondWind") as Node3D).global_position) == "",
		"Second Wind is in the start room"
	)
	var prices: Array[int] = []
	for door: Node in _scene.get_node("Doors").get_children():
		prices.append(int(door.get("price")))
	prices.sort()
	_check(
		prices[0] == 750 and prices[-1] >= 1500,
		"doors rise in price from 750, got %s" % str(prices)
	)


## Every machine and rack: nothing solid inside it, room to stand in front.
func _check_clearance() -> void:
	for node: Node3D in _buyables() + _scene.get_node("Barriers").get_children():
		var own := _own_shapes(node)
		var hit := false
		for shape: CollisionShape3D in own:
			var query := PhysicsShapeQueryParameters3D.new()
			query.shape = shape.shape
			query.transform = shape.global_transform
			query.collision_mask = 1
			query.margin = -0.04
			query.exclude = _rids(node)
			for result: Dictionary in _space.intersect_shape(query, 8):
				var other := result.collider as Node
				if other != null and not _is_shell(other):
					hit = true
					printerr("   %s overlaps %s" % [node.name, _scene.get_path_to(other)])
		_check(not hit, "%s overlaps nothing" % node.name)
	for target: Dictionary in _use_points():
		_check(_stands(target.at, _rids(target.node)), "there is room to stand at %s" % target.name)


## Each window: its spawn stands on floor, the walk to the window is clear,
## and the climb through (boards gone) is clear.
func _check_windows() -> void:
	for spawn: Node3D in _scene.get_node("Spawns").get_children():
		if not spawn.has_meta("barrier"):
			var down := PhysicsRayQueryParameters3D.create(
				spawn.global_position + Vector3.UP, spawn.global_position + Vector3.DOWN * 2.0, 1
			)
			_check(
				not _space.intersect_ray(down).is_empty(), "spawn %s stands on floor" % spawn.name
			)
			continue
		var barrier := spawn.get_node(spawn.get_meta("barrier")) as Node3D
		var via: Vector3 = spawn.get_meta("via")
		var capsule := CapsuleShape3D.new()
		capsule.radius = 0.28
		capsule.height = 1.6
		var query := PhysicsShapeQueryParameters3D.new()
		query.shape = capsule
		query.collision_mask = ZOMBIE_MASK
		query.exclude = _rids(barrier)
		var from := spawn.global_position + Vector3.UP * 0.95
		var to := Vector3(via.x, from.y + (via.y - spawn.global_position.y), via.z)
		query.transform = Transform3D(Basis(), from)
		query.motion = to - from
		var free: PackedFloat32Array = _space.cast_motion(query)
		_check(
			free.size() == 2 and free[0] >= 0.999,
			(
				"a zombie walks from %s's spawn through its window (%.0f%%)"
				% [spawn.name, (free[0] if free.size() else 0.0) * 100.0]
			)
		)


## Wall weapons, drinks, crate spots, the power switch, the forge, the
## fence's switch, and the doors.
func _buyables() -> Array[Node3D]:
	var out: Array[Node3D] = []
	for group in ["WallWeapons", "DrinkMachines", "MysteryCrates", "Doors", "Traps"]:
		for node: Node3D in _scene.get_node(group).get_children():
			out.append(node)
	out.append(_scene.get_node("PowerSwitch") as Node3D)
	out.append(_scene.get_node("Forge") as Node3D)
	return out


## Where a player stands to use each thing: 1 m in front of it (a door's
## front is the side it is bought from; a window's is the room).
func _use_points() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for node: Node3D in _buyables() + _scene.get_node("Barriers").get_children():
		var ahead := 1.0
		if node.get_parent().name == "Traps":
			continue  # The fence: its switch stands beside the gate.
		if node.get_parent().name == "Doors" or node.get_parent().name == "Barriers":
			ahead = 1.3
		if node.name == "Forge":
			ahead = 1.6
		var forward := node.global_transform.basis.z.normalized()
		forward.y = 0.0
		out.append(
			{
				"name": node.name,
				"node": node,
				"at": node.global_position + forward.normalized() * ahead
			}
		)
	return out


func _zone_of(at: Vector3) -> String:
	# The layout's zone lines (tools/warehouse_zombies_layout.py).
	if at.y < -0.6 or at.z > 33.3:
		return "docks"
	if at.z < -26.3 or at.x < -16.9:
		return "field"
	if at.z > -0.5:
		return "hall"
	return "" if at.x > 17.15 else "production"


func _own_shapes(node: Node) -> Array[CollisionShape3D]:
	var out: Array[CollisionShape3D] = []
	for child in node.get_children():
		if child is CollisionShape3D and not child.disabled:
			out.append(child)
	return out


func _rids(node: Node) -> Array[RID]:
	var out: Array[RID] = []
	if node is CollisionObject3D:
		out.append((node as CollisionObject3D).get_rid())
	for child in node.find_children("*", "CollisionObject3D", true, false):
		out.append((child as CollisionObject3D).get_rid())
	return out


## The building's floors and walls (Cyclops blocks), which machines stand on
## and back onto.
func _is_shell(node: Node) -> bool:
	return (
		_scene.get_node("Shell").is_ancestor_of(node)
		or _scene.get_node("PhotoPass/Patches").is_ancestor_of(node)
	)


## Whether a standing player fits at `at` (feet on the floor below it).
func _stands(at: Vector3, exclude: Array[RID]) -> bool:
	var down := PhysicsRayQueryParameters3D.create(
		at + Vector3.UP * 1.2, at + Vector3.DOWN * 1.5, 1
	)
	down.exclude = exclude
	var hit := _space.intersect_ray(down)
	if hit.is_empty():
		return false
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.3
	capsule.height = 1.5
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = capsule
	query.collision_mask = PLAYER_MASK
	query.exclude = exclude
	query.transform = Transform3D(Basis(), (hit.position as Vector3) + Vector3.UP * 0.9)
	return _space.intersect_shape(query, 1).is_empty()


## The floor and whether a player fits, cell by cell (as warehouse_grid.gd).
func _sample() -> void:
	_nx = int((X[1] - X[0]) / CELL)
	_nz = int((Z[1] - Z[0]) / CELL)
	_floor.resize(_nx * _nz)
	_fits.resize(_nx * _nz)
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.25
	capsule.height = 1.3
	var body := PhysicsShapeQueryParameters3D.new()
	body.shape = capsule
	body.collision_mask = PLAYER_MASK
	for i in _nz:
		for j in _nx:
			var k := i * _nx + j
			var x: float = X[0] + (j + 0.5) * CELL
			var z: float = Z[0] + (i + 0.5) * CELL
			var surfaces := []
			var from := 8.8
			for n in 5:
				var ray := PhysicsRayQueryParameters3D.create(
					Vector3(x, from, z), Vector3(x, -4.0, z), PLAYER_MASK
				)
				var hit := _space.intersect_ray(ray)
				if hit.is_empty():
					break
				surfaces.append(hit.position.y)
				from = hit.position.y - 0.02
			_floor[k] = -99.0
			_fits[k] = 0
			for n in range(surfaces.size() - 1, -1, -1):
				body.transform = Transform3D(
					Basis(), Vector3(x, surfaces[n] + 0.25 + 0.65 + 0.1, z)
				)
				if _space.intersect_shape(body, 1).is_empty():
					_floor[k] = surfaces[n]
					_fits[k] = 1
					break


## Cells inside a door's opening.
func _cells_in(door: Node3D) -> Array[int]:
	var out: Array[int] = []
	var width: float = door.get("width")
	var basis := door.global_transform.basis.orthonormalized()
	for s in range(-int(width / CELL), int(width / CELL) + 1):
		for d in [-0.3, 0.0, 0.3]:
			var at: Vector3 = door.global_position + basis.x * (s * CELL * 0.5) + basis.z * d
			var k := _key(at)
			if k >= 0:
				out.append(k)
	return out


func _key(at: Vector3) -> int:
	var j := int((at.x - X[0]) / CELL)
	var i := int((at.z - Z[0]) / CELL)
	if j < 0 or i < 0 or j >= _nx or i >= _nz:
		return -1
	return i * _nx + j


## The reached cell nearest `at` within `reach` metres (or -1).
func _key_near(at: Vector3, reached: Dictionary, reach := 0.75) -> int:
	var steps := int(reach / CELL)
	for r in steps + 1:
		for di in range(-r, r + 1):
			for dj in range(-r, r + 1):
				var k := _key(at + Vector3(dj * CELL, 0.0, di * CELL))
				if k >= 0 and reached.has(k):
					return k
	return -1


## The cells a player reaches from `start` with only doors `open` open.
func _flood(start: Vector3, door_cells: Dictionary, open: Array) -> Dictionary:
	var reached := {}
	var first := _key_near(start, _all_fitting(), 1.0)
	if first < 0:
		return reached
	var queue: Array[int] = [first]
	reached[first] = true
	while not queue.is_empty():
		var k: int = queue.pop_back()
		var i := k / _nx
		var j := k % _nx
		for step: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
			var ni := i + step.y
			var nj := j + step.x
			if ni < 0 or nj < 0 or ni >= _nz or nj >= _nx:
				continue
			var n := ni * _nx + nj
			if reached.has(n) or _fits[n] == 0 or absf(_floor[n] - _floor[k]) > STEP:
				continue
			if door_cells.has(n) and not open.has(door_cells[n]):
				continue
			reached[n] = true
			queue.append(n)
	return reached


func _all_fitting() -> Dictionary:
	var out := {}
	for k in _fits.size():
		if _fits[k]:
			out[k] = true
	return out


func _check(ok: bool, what: String) -> void:
	if ok:
		print("PASS ", what)
	else:
		_failures += 1
		push_error("FAIL " + what)


func _finish() -> void:
	print("zombies layout test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)
