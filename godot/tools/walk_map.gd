extends SceneTree
## Walks a map with the player's body, on foot only (no jumps, no mantles), from
## its spawn points, and says where that goes wrong:
##
## - pinch: narrow places on the ways people take between the spawns, hills,
##   flags and sites, the busiest and narrowest first, with what narrows them;
## - ledge: floor a jump up from where one can walk that nobody can walk onto;
## - unseen: collision with nothing drawn within reach of it, a wall of air;
## - ghost: things drawn large at body height that one walks straight through;
## - floating: props with nothing drawn under or beside them.
##
##   godot --headless --path godot --script res://tools/walk_map.gd
##
## WALK_OUT  folder for walk.json and walk.png (default user://walk). In the
##           picture north is up, 10 px to the metre: green floor has 3 m of
##           width or more, yellow 2, red 1; blue is a second level; black
##           cannot be walked; white is a pinch, magenta a ledge.
## WALK_MAP  a map id of scripts/maps.gd (default: the played one).

const Maps := preload("res://scripts/maps.gd")
const CELL := 0.25
const RADIUS := 0.35
const HEIGHT := 1.8
const STEP := 0.45  # body.rs, STEP_HEIGHT
const DROP := 0.7  # A longer fall is a drop, not a walk.
const JUMP := 1.25  # What a jump or a mantle gets over.
const WORLD := 1
const BODY := WORLD | 1 << 4  # and what stops players but not bullets
const SEEN := 1 << 19
const REACH := 12.0  # Metres past the spawn's bounds nobody looks.

var _space: PhysicsDirectSpaceState3D
var _nodes: Array[Vector3] = []
var _at := {}  # Vector2i -> node indices, one for each level
var _links: Array[PackedInt32Array] = []
var _wide := PackedFloat32Array()
var _busy := PackedFloat32Array()
var _body := CapsuleShape3D.new()
var _drawn: Array[MeshInstance3D] = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var out := OS.get_environment("WALK_OUT")
	if out == "":
		out = ProjectSettings.globalize_path("user://walk")
	DirAccess.make_dir_recursive_absolute(out)
	var id := OS.get_environment("WALK_MAP")
	var scene := (load(Maps.scene(id if id != "" else Maps.DEFAULT)) as PackedScene).instantiate()
	for gone in ["Player", "Targets", "Sentry", "Rain"]:
		if scene.has_node(gone):
			scene.get_node(gone).free()
	root.add_child(scene)
	current_scene = scene
	_body.radius = RADIUS - 0.01
	_body.height = HEIGHT - 0.02
	_see(scene)
	for i in 3:
		await physics_frame
	_space = root.world_3d.direct_space_state
	var marks := _marks(scene)
	_flood(marks.spawns)
	print("walked %d m2 of floor" % int(_nodes.size() * CELL * CELL))
	_measure()
	_travel(marks)
	var found := {
		"pinch": _pinches(),
		"ledge": _ledges(),
		"unseen": _unseen(),
		"ghost": _ghosts(),
		"floating": _floating(),
	}
	for kind: String in found:
		print("%s: %d" % [kind, found[kind].size()])
	_picture(found, out.path_join("walk.png"))
	var file := FileAccess.open(out.path_join("walk.json"), FileAccess.WRITE)
	file.store_string(JSON.stringify(found, " "))
	quit()


## Everything drawn, as shapes a ray can hit, on a layer of its own.
func _see(scene: Node) -> void:
	var shapes := {}
	for mesh: MeshInstance3D in scene.find_children("*", "MeshInstance3D", true, false):
		var name := String(mesh.name)
		if mesh.mesh == null or name.ends_with("_shadow") or name.ends_with("_stain"):
			continue
		if name.begins_with("far"):
			continue
		if not shapes.has(mesh.mesh):
			var shape := mesh.mesh.create_trimesh_shape()
			if shape != null:
				shape.backface_collision = true
			shapes[mesh.mesh] = shape
		if shapes[mesh.mesh] == null:
			continue
		var holder := CollisionShape3D.new()
		holder.shape = shapes[mesh.mesh]
		var body := StaticBody3D.new()
		body.collision_layer = SEEN
		body.collision_mask = 0
		body.add_child(holder)
		root.add_child(body)
		body.global_transform = mesh.global_transform
		body.set_meta(&"path", String(scene.get_path_to(mesh)))
		_drawn.append(mesh)


func _marks(scene: Node) -> Dictionary:
	var spawns: Array[Vector3] = []
	for point: Node3D in scene.get_node("SpawnPoints").get_children():
		spawns.append(point.global_position)
	var goals: Array[Vector3] = []
	for group: Node in scene.get_children():
		var name := String(group.name)
		if not ("Hardpoint" in name or "Flag" in name or "Dom" in name or "Charge" in name):
			continue
		for node: Node in [group] + group.get_children():
			if node is Node3D and (node as Node3D).global_position.length() > 0.5:
				goals.append((node as Node3D).global_position)
	print("%d spawns, %d goals" % [spawns.size(), goals.size()])
	return {"spawns": spawns, "goals": goals}


# --- Walking ---------------------------------------------------------------------------


## Where the body stands at (x, z) coming from height `y`, or null.
func _stand(x: float, z: float, y: float) -> Variant:
	var query := PhysicsShapeQueryParameters3D.new()
	query.shape = _body
	query.collision_mask = BODY
	var top := y + STEP + HEIGHT / 2.0 + 0.01
	query.transform = Transform3D(Basis.IDENTITY, Vector3(x, top, z))
	if not _space.intersect_shape(query, 1).is_empty():
		# No headroom to step: on the level, then.
		top = y + HEIGHT / 2.0 + 0.03
		query.transform.origin.y = top
		if not _space.intersect_shape(query, 1).is_empty():
			return null
	query.motion = Vector3(0, -(STEP + DROP), 0)
	var fall := _space.cast_motion(query)
	if fall[0] >= 1.0:
		return null
	var feet := top - (STEP + DROP) * fall[0] - HEIGHT / 2.0
	# A little to the side: a ray down the seam of two facets hits neither.
	var ray := PhysicsRayQueryParameters3D.create(
		Vector3(x + 0.013, feet + 0.3, z + 0.007), Vector3(x + 0.013, feet - 0.5, z + 0.007), WORLD
	)
	var hit := _space.intersect_ray(ray)
	if not hit.is_empty() and hit.normal.y < 0.64:  # 50 degrees, floor_max_angle
		return null
	return feet


func _flood(from: Array[Vector3]) -> void:
	var queue := PackedInt32Array()
	for spawn in from:
		var cell := Vector2i(roundi(spawn.x / CELL), roundi(spawn.z / CELL))
		var y: Variant = _stand(cell.x * CELL, cell.y * CELL, spawn.y)
		if y != null and _find(cell, y) < 0:
			queue.append(_add(cell, y))
	var head := 0
	while head < queue.size():
		var here := queue[head]
		head += 1
		var feet := _nodes[here]
		var cell := Vector2i(roundi(feet.x / CELL), roundi(feet.z / CELL))
		for way: Vector2i in [Vector2i.RIGHT, Vector2i.LEFT, Vector2i.UP, Vector2i.DOWN]:
			var next := cell + way
			var y: Variant = _stand(next.x * CELL, next.y * CELL, feet.y)
			if y == null:
				continue
			var there := _find(next, y)
			if there < 0:
				there = _add(next, y)
				queue.append(there)
			_links[here].append(there)


func _find(cell: Vector2i, y: float) -> int:
	for i: int in _at.get(cell, []):
		if absf(_nodes[i].y - y) < 0.4:
			return i
	return -1


func _add(cell: Vector2i, y: float) -> int:
	_nodes.append(Vector3(cell.x * CELL, y, cell.y * CELL))
	_links.append(PackedInt32Array())
	if not _at.has(cell):
		_at[cell] = []
	_at[cell].append(_nodes.size() - 1)
	return _nodes.size() - 1


## The width of the way at each place: twice the room to the nearest thing, and
## the body itself.
func _measure() -> void:
	_wide.resize(_nodes.size())
	_wide.fill(99.0)
	var queue := PackedInt32Array()
	for i in _nodes.size():
		if _links[i].size() < 4:
			_wide[i] = 0.0
			queue.append(i)
	var head := 0
	while head < queue.size():
		var here := queue[head]
		head += 1
		for there in _links[here]:
			var far := _wide[here] + CELL
			if far < _wide[there] - 0.01:
				_wide[there] = far
				queue.append(there)
	for i in _wide.size():
		_wide[i] = _wide[i] * 2.0 + RADIUS * 2.0


## Walks from everywhere that matters to everywhere else and counts who passes.
func _travel(marks: Dictionary) -> void:
	_busy.resize(_nodes.size())
	_busy.fill(0.0)
	var graph := AStar3D.new()
	graph.reserve_space(_nodes.size())
	for i in _nodes.size():
		# Players keep to the open: a tight place costs up to twice its length.
		graph.add_point(i, _nodes[i], 1.0 + clampf(1.5 - _wide[i] * 0.5, 0.0, 1.0))
	for i in _links.size():
		for there in _links[i]:
			graph.connect_points(i, there, true)
	var stops: Array[Vector3] = []
	stops.append_array(marks.goals)
	for i in range(0, marks.spawns.size(), 3):
		stops.append(marks.spawns[i])
	seed(7)
	for i in 60:
		stops.append(_nodes[randi() % _nodes.size()])
	var trips := 0
	for a in stops.size():
		for b in range(a + 1, stops.size()):
			if (a * 31 + b) % 3 != 0:
				continue
			trips += 1
			for i in graph.get_id_path(
				graph.get_closest_point(stops[a]), graph.get_closest_point(stops[b])
			):
				_busy[i] += 1.0
	for i in _busy.size():
		_busy[i] /= maxf(trips, 1.0) * 0.01
	print("%d trips" % trips)


# --- What is wrong ---------------------------------------------------------------------


## The narrowest place of each busy way, two metres apart at least.
func _pinches() -> Array:
	var order: Array = range(_nodes.size()).filter(
		func(i: int) -> bool: return _busy[i] >= 0.6 and _wide[i] < 2.3
	)
	order.sort_custom(
		func(a: int, b: int) -> bool: return _busy[a] / _wide[a] > _busy[b] / _wide[b]
	)
	var out := []
	for i: int in order:
		if out.any(
			func(p: Dictionary) -> bool:
				return Vector3(p.at[0], p.at[1], p.at[2]).distance_to(_nodes[i]) < 2.0
		):
			continue
		(
			out
			. append(
				{
					"at": _round(_nodes[i]),
					"width": snappedf(_wide[i], 0.1),
					"trips_percent": snappedf(_busy[i], 0.1),
					"between": _around(_nodes[i]),
				}
			)
		)
	return out


## What stands nearest on each side, at the shin and at the chest.
func _around(feet: Vector3) -> Array:
	var near := {}
	for i in 12:
		var way := Vector3.FORWARD.rotated(Vector3.UP, i * TAU / 12.0)
		for h: float in [0.55, 1.2]:
			var hit := _ray(feet + Vector3.UP * h, way * 2.0, SEEN)
			if not hit.is_empty():
				var what := _what(hit)
				var far: float = hit.position.distance_to(feet + Vector3.UP * h)
				near[what] = minf(near.get(what, 99.0), snappedf(far, 0.01))
	var names := near.keys()
	names.sort_custom(func(a: String, b: String) -> bool: return near[a] < near[b])
	return names.slice(0, 3).map(func(n: String) -> String: return "%s %.2f m" % [n, near[n]])


func _ledges() -> Array:
	var out := []
	for i in _nodes.size():
		if _links[i].size() >= 4:
			continue
		var feet := _nodes[i]
		for way: Vector3 in [Vector3.RIGHT, Vector3.LEFT, Vector3.FORWARD, Vector3.BACK]:
			for far: float in [0.5, 1.0]:
				var x := feet.x + way.x * far
				var z := feet.z + way.z * far
				var up: Variant = _stand(x, z, feet.y + JUMP - STEP)
				if up == null or up < feet.y + STEP:
					continue
				var cell := Vector2i(roundi(x / CELL), roundi(z / CELL))
				if _find(cell, up) >= 0 or not _roomy(Vector3(x, up, z)):
					continue
				var top := Vector3(x, up, z)
				if not out.any(func(p: Dictionary) -> bool: return _near(p, top, 1.5)):
					out.append({"at": _round(top), "above": snappedf(up - feet.y, 0.01)})
				break
	return out


## Whether there is floor round here to walk about on, not the top of a crate.
func _roomy(at: Vector3) -> bool:
	var held := 0
	for i in 8:
		var to := at + Vector3.FORWARD.rotated(Vector3.UP, i * TAU / 8.0)
		if _stand(to.x, to.z, at.y) != null:
			held += 1
	return held >= 4


func _unseen() -> Array:
	var out := []
	for i in _nodes.size():
		if _links[i].size() >= 4:
			continue
		var feet := _nodes[i]
		for way: Vector3 in [Vector3.RIGHT, Vector3.LEFT, Vector3.FORWARD, Vector3.BACK]:
			for h: float in [0.6, 1.1, 1.6]:
				var from := feet + Vector3.UP * h
				var wall := _ray(from, way * 0.9, WORLD)
				if wall.is_empty():
					continue
				var far: float = from.distance_to(wall.position)
				if not _ray(from, way * (far + 0.3), SEEN).is_empty():
					continue
				# Nor anything drawn just above, below or beside the line.
				var side := way.cross(Vector3.UP) * 0.25
				var drawn := false
				for off: Vector3 in [side, -side, Vector3.UP * 0.3, Vector3.DOWN * 0.3]:
					drawn = drawn or not _ray(from + off, way * (far + 0.45), SEEN).is_empty()
				if drawn:
					continue
				if not out.any(func(p: Dictionary) -> bool: return _near(p, wall.position, 1.2)):
					out.append({"at": _round(wall.position), "body": String(wall.collider.name)})
				break
	return out


func _ghosts() -> Array:
	var hits := {}
	for i in range(0, _nodes.size()):
		var feet := _nodes[i]
		for h: float in [0.6, 1.1, 1.6]:
			for way: Vector3 in [Vector3.RIGHT, Vector3.BACK]:
				var hit := _ray(feet + Vector3.UP * h - way * 0.125, way * 0.25, SEEN)
				if hit.is_empty():
					continue
				var what := _what(hit)
				if not hits.has(what):
					hits[what] = {"at": _round(hit.position), "places": 0}
				hits[what].places += 1
	var out := []
	for what: String in hits:
		if hits[what].places >= 3:
			out.append({"what": what, "at": hits[what].at, "places": hits[what].places})
	out.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a.places > b.places)
	return out


## Props whose lowest parts have nothing drawn under them, nor anything at
## their sides or over them to hang from.
func _floating() -> Array:
	var out := []
	for mesh in _drawn:
		var path := String(current_scene.get_path_to(mesh))
		if not (path.begins_with("Dressing") or path.begins_with("Props")):
			continue
		var own: Array[RID] = []
		var box := mesh.global_transform * mesh.get_aabb()
		if box.size.length() < 0.12:
			continue
		var gap := _gap(mesh, box)
		if gap > 0.05:
			(
				out
				. append(
					{
						"what": path,
						"at": _round(box.get_center()),
						"bottom": snappedf(box.position.y, 0.01),
						"gap": snappedf(gap, 0.01),
					}
				)
			)
	return out


func _gap(mesh: MeshInstance3D, box: AABB) -> float:
	var points := mesh.mesh.get_faces()
	var low := box.position.y
	var least := 9.0
	var step := maxi(points.size() / 3000, 1)
	var tried := 0
	for i in range(0, points.size(), step):
		var p := mesh.global_transform * points[i]
		# Touching anything else at all, on any side, holds it up.
		if p.y < low + 0.08 or i % (step * 12) == 0:
			tried += 1
			if tried > 260:
				break
			for way: Vector3 in [
				Vector3.DOWN, Vector3.RIGHT, Vector3.LEFT, Vector3.FORWARD, Vector3.BACK, Vector3.UP
			]:
				var far := 1.5 if way == Vector3.DOWN else 0.1
				var from := p - way * 0.04
				var other := _other(from, way * (far + 0.04), mesh)
				if other >= 0.0:
					least = minf(least, maxf(other - 0.04, 0.0))
			if least < 0.03:
				return 0.0
	return least


## How far along `way` something other than `mesh` is drawn, or -1.
func _other(from: Vector3, way: Vector3, mesh: MeshInstance3D) -> float:
	var at := from
	var left := way.length()
	var unit := way / left
	for i in 6:
		var hit := _ray(at, unit * left, SEEN)
		if hit.is_empty():
			return -1.0
		if _what(hit) != String(current_scene.get_path_to(mesh)):
			return from.distance_to(hit.position)
		var gone: float = at.distance_to(hit.position) + 0.003
		at += unit * gone
		left -= gone
		if left <= 0.0:
			return -1.0
	return -1.0


# --- Helpers ---------------------------------------------------------------------------


func _ray(from: Vector3, way: Vector3, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(from, from + way, mask)
	query.hit_from_inside = false
	return _space.intersect_ray(query)


func _what(hit: Dictionary) -> String:
	return String(hit.collider.get_meta(&"path", String(hit.collider.name)))


func _near(found: Dictionary, at: Vector3, far: float) -> bool:
	return Vector3(found.at[0], found.at[1], found.at[2]).distance_to(at) < far


func _round(p: Vector3) -> Array:
	return [snappedf(p.x, 0.01), snappedf(p.y, 0.01), snappedf(p.z, 0.01)]


func _picture(found: Dictionary, path: String) -> void:
	const SCALE := 10.0
	var low := Vector2(INF, INF)
	var high := -low
	for p in _nodes:
		low = low.min(Vector2(p.x, p.z))
		high = high.max(Vector2(p.x, p.z))
	low -= Vector2(2, 2)
	high += Vector2(2, 2)
	var size := Vector2i((high - low) * SCALE)
	var image := Image.create(size.x, size.y, false, Image.FORMAT_RGB8)
	var order := range(_nodes.size())
	order.sort_custom(func(a: int, b: int) -> bool: return _nodes[a].y < _nodes[b].y)
	for i: int in order:
		var p := _nodes[i]
		var wide := clampf((_wide[i] - 0.7) / 2.3, 0.0, 1.0)
		var tint := Color(1, 0.15, 0.1).lerp(Color(1, 0.9, 0.1), minf(wide * 2.0, 1.0))
		tint = tint.lerp(Color(0.1, 0.65, 0.25), maxf(wide * 2.0 - 1.0, 0.0))
		tint = tint.darkened(0.45 - 0.45 * minf(_busy[i] / 4.0, 1.0))
		if p.y > 2.0:
			tint = tint.lerp(Color(0.2, 0.4, 1.0), 0.45)
		image.fill_rect(Rect2i(Vector2i((Vector2(p.x, p.z) - low) * SCALE), Vector2i(3, 3)), tint)
	for spot: Dictionary in found.pinch.slice(0, 40):
		_dot(image, (Vector2(spot.at[0], spot.at[2]) - low) * SCALE, Color.WHITE)
	for spot: Dictionary in found.ledge:
		_dot(image, (Vector2(spot.at[0], spot.at[2]) - low) * SCALE, Color.MAGENTA)
	image.save_png(path)
	print("picture: x from %.1f, z from %.1f, %d px a metre" % [low.x, low.y, int(SCALE)])


func _dot(image: Image, at: Vector2, tint: Color) -> void:
	image.fill_rect(Rect2i(Vector2i(at) - Vector2i(3, 3), Vector2i(7, 7)), tint)
