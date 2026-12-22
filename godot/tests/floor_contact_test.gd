extends SceneTree
## Headless test that players on the ground stand on it: twelve bots play on
## Breakwater, and nobody runs or stands a centimetre or two over the floor.
## A body used to hang there after rolling off an edge. The server kept it up
## and a client's replay dropped it, so every snapshot corrected the client,
## for as long as that life stayed on open ground (docs/netcode.md,
## "Corrections").
## godot --headless --path godot --script res://tests/floor_contact_test.gd

const SERVER_SCENE := "res://scenes/server.tscn"
const BREAKWATER := "res://scenes/breakwater.tscn"
const BOTS := 12
const SECONDS := 40
## Ticks at one height before a body counts as standing or running level.
const LEVEL_TICKS := 12
## Clearance a body may keep over the floor: the engine's collision margin
## and Jolt's slop.
const CLEARANCE := 0.006

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var server := (load(SERVER_SCENE) as PackedScene).instantiate() as NetServer
	server.map_scene = load(BREAKWATER) as PackedScene
	server.map_name = "Breakwater"
	server.port = 30000 + OS.get_process_id() % 20000
	server.query_port = -1
	server.bots = BOTS
	server.bot_skill = "hard"
	server.auto_start = true
	root.add_child(server)
	await physics_frame
	await physics_frame

	var query := PhysicsShapeQueryParameters3D.new()
	var capsule := CapsuleShape3D.new()
	capsule.radius = 0.35
	# As low as a prone body, so every stance fits.
	capsule.height = 0.72
	query.shape = capsule
	query.collision_mask = 1
	query.motion = Vector3.DOWN * 0.4
	var height := {}
	var level := {}
	var checked := 0
	var hanging := {}
	for i in SECONDS * Engine.physics_ticks_per_second:
		await physics_frame
		var space := server.get_world_3d().direct_space_state
		for id in range(200, 200 + BOTS):
			if not server.player_alive(id):
				continue
			var feet: Vector3 = server.player_position(id)
			level[id] = int(level.get(id, 0)) + 1 if feet.y == height.get(id) else 0
			height[id] = feet.y
			if level[id] < LEVEL_TICKS or i % 4 != 0:
				continue
			checked += 1
			query.transform = Transform3D(Basis(), feet + Vector3.UP * (0.36 + 0.002))
			_clear_walls(space, query)
			var gap := space.cast_motion(query)[0] * 0.4 - 0.002
			if gap > CLEARANCE:
				hanging[id] = "%.1f cm over the floor at %s" % [gap * 100.0, feet]
	print("floor contact: %d checks, hanging %s" % [checked, hanging])
	_check(checked > 5000, "the bots run about, %d checks" % checked)
	_check(hanging.is_empty(), "nobody on the ground hangs over it, got %s" % [hanging])
	print("floor contact test: %d failure(s)" % _failures)
	server.queue_free()
	for i in 4:
		await process_frame
	quit(1 if _failures > 0 else 0)


## Moves the query a millimetre off a wall the body is flush against: a cast
## leaves out a collider it starts out touching, and here that wall and the
## floor are one.
func _clear_walls(space: PhysicsDirectSpaceState3D, query: PhysicsShapeQueryParameters3D) -> void:
	for i in 2:
		var normal: Vector3 = space.get_rest_info(query).get("normal", Vector3.ZERO)
		if absf(normal.y) > 0.1 or normal == Vector3.ZERO:
			return
		query.transform.origin += Vector3(normal.x, 0.0, normal.z).normalized() * 0.001


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
