extends SceneTree
## Screenshots of `--zombie-nav-debug` on Warehouse: a dedicated server runs
## in this process with the drawing on, every door bought, and a zombie from
## every spawn after a player in the Stock Hall, seen from overhead (the
## server's own debug camera) and from up close. Needs a GPU and a display:
##   CAPTURE_DIR=/path/to/out godot --path godot --resolution 1600x900 \
##     --audio-driver Dummy --script res://tests/capture_zombies_nav.gd

const BOT := 200

var _out := OS.get_environment("CAPTURE_DIR")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if _out.is_empty():
		push_error("Set CAPTURE_DIR to an output directory.")
		quit(1)
		return
	DirAccess.make_dir_recursive_absolute(_out)
	var server := (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	server.map_scene = load("res://scenes/warehouse.tscn") as PackedScene
	server.map_name = "Warehouse"
	server.port = 30000 + OS.get_process_id() % 20000
	server.query_port = -1
	server.bots = 1
	server.mode = "zombies"
	server.auto_start = true
	server.zombies_harmless = true
	server.zombie_nav_debug = true
	root.add_child(server)
	server.debug_hold_zombie_rounds(true)
	while server.match_phase() != "playing":
		await physics_frame
	server.debug_hold_zombie_rounds(true)
	server.debug_bot_passive(BOT, true)
	# Doors 0 to 4 bought; the truck breach (5) stays shut, so one link
	# draws red.
	for i in 5:
		server.debug_open_door(i)
	var stand := Vector3(-1.0, 0.05, 20.0)
	var spawns: Array[Dictionary] = server.zombie_spawn_points()
	for i in spawns.size():
		server.debug_spawn_zombie(i, 2.8)
	server.debug_spawn_big_cat(Vector3(-26.0, 0.05, -32.0))
	for frame in 5 * Engine.physics_ticks_per_second:
		server.debug_teleport(BOT, stand)
		await physics_frame
	await _shot("zombies_nav_overhead")
	var camera := Camera3D.new()
	server.add_child(camera)
	camera.fov = 70.0
	camera.look_at_from_position(Vector3(14.0, 14.0, 44.0), Vector3(4.0, 0.0, 24.0))
	camera.make_current()
	for frame in Engine.physics_ticks_per_second:
		server.debug_teleport(BOT, stand)
		await physics_frame
	await _shot("zombies_nav_hall")
	camera.look_at_from_position(Vector3(30.0, 12.0, -36.0), Vector3(24.0, 0.0, -18.0))
	await _frames(4)
	await _shot("zombies_nav_office")
	server.queue_free()
	quit(0)


func _shot(name: String) -> void:
	await process_frame
	await RenderingServer.frame_post_draw
	var path := _out.path_join(name + ".png")
	root.get_viewport().get_texture().get_image().save_png(path)
	print("saved ", path)


func _frames(count: int) -> void:
	for i in count:
		await process_frame
