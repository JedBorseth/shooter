extends SceneTree
## Headless test of Zombies online: starts a dedicated Zombies server process,
## joins it from the Warehouse, and checks that
##
## - the map's director stops running its own game and mirrors the server's:
##   500 points and round 1;
## - the server's zombies are drawn here, with no body to bump into, and
##   their windows lose boards on this client too;
## - shooting a drawn zombie hits it on the server (lag compensation against
##   what this client drew), paying points;
## - standing still, the horde puts us down in last stand, and alone that
##   is game over.
## Run from the repo root:
## godot --headless --path godot --script res://tests/zombies_net_test.gd

## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _failures: PackedStringArray = []
var _server_pid := -1


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := PackedStringArray(
		[
			"--headless",
			"--path",
			ProjectSettings.globalize_path("res://"),
			"--",
			"--server",
			"--port",
			str(_port),
			"--query-port",
			"-1",
			"--map",
			"warehouse",
			"--mode",
			"zombies",
			"--auto-start",
		]
	)
	_server_pid = OS.create_process(OS.get_executable_path(), args)
	_check(_server_pid > 0, "server process starts")
	if _server_pid <= 0:
		_finish()
		return

	var main: Node = (load("res://scenes/warehouse.tscn") as PackedScene).instantiate()
	root.add_child(main)
	var player := main.get_node("Player") as FpsPlayer
	var director := main.get_node("Director")
	var client := NetClient.new()
	client.address = "127.0.0.1"
	client.port = _port
	client.player_path = player.get_path()
	client.remote_player_scene = load("res://scenes/remote_player.tscn")
	client.player_name = "Tester"
	main.add_child(client)

	var game_over := [false]
	director.game_over.connect(func(_round: int) -> void: game_over[0] = true)

	_check(await _wait_for(client.is_joined, 90.0), "client joins the server")
	if not client.is_joined():
		_finish()
		return
	_check(director.is_networked(), "the map's director mirrors the server")
	_check(
		await _wait_for(func() -> bool: return director.points() == 500, 5.0),
		"the server's 500 points show"
	)
	_check(
		await _wait_for(func() -> bool: return client.drawn_zombies() > 0, 30.0),
		"the server's zombies are drawn"
	)
	_check(director.round() == 1, "round 1, got %d" % director.round())
	_check(director.is_fighting(), "the round is on")
	var drawn: Array = director.zombies()
	_check(drawn.size() > 0, "the drawn zombies are the director's children")
	if drawn.size() > 0:
		var zombie := drawn[0] as CharacterBody3D
		_check(zombie.collision_layer == 0, "a drawn zombie has no body to bump into")
	_check(await _wait_for(_board_torn.bind(main), 20.0), "windows lose boards here too")
	_check(_board_tear_playing(main), "the drawn window plays its board tear cue")

	var paid := await _shoot_until_paid(player, director)
	_check(paid, "shooting a drawn zombie pays points (%d)" % director.points())

	_check(
		await _wait_for(func() -> bool: return player.is_downed(), 120.0),
		"the horde puts us down (last stand)"
	)
	_check(
		await _wait_for(func() -> bool: return director.last_stand_info()["downed"], 2.0),
		"the HUD knows we are down"
	)
	_check(await _wait_for(func() -> bool: return game_over[0], 5.0), "the HUD hears game over")
	_check(director.is_over(), "the director knows the game is over")
	_finish()


## Aims at a visible zombie and fires until the server awards hit points.
func _shoot_until_paid(player: FpsPlayer, director: Node) -> bool:
	var deadline := Time.get_ticks_msec() + 30000
	var shots := 0
	Input.action_press("aim")
	while not player.is_downed() and Time.get_ticks_msec() < deadline:
		var eye := player.global_position + Vector3.UP * 1.68
		var chest := _nearest_visible_chest(player, director, eye)
		if chest == Vector3.INF:
			await _wait_frames(30)
			continue
		var to := chest - eye
		player.set_look(atan2(-to.x, -to.z), atan2(to.y, Vector2(to.x, to.z).length()))
		var magazine := player.magazine()
		Input.action_press("fire")
		await _wait_frames(3)
		Input.action_release("fire")
		shots += int(player.magazine() < magazine)
		if await _wait_for(func() -> bool: return director.points() > 500, 0.2):
			Input.action_release("aim")
			return true
	Input.action_release("aim")
	print("Shots fired at visible zombies without payment: ", shots)
	return false


func _nearest_visible_chest(player: FpsPlayer, director: Node, eye: Vector3) -> Vector3:
	var space := player.get_world_3d().direct_space_state
	var best := Vector3.INF
	var best_distance := INF
	for zombie: Node3D in director.zombies():
		if not zombie.is_alive():
			continue
		var chest := _chest(zombie.get_node("Hitboxes") as HitboxRig)
		var distance := eye.distance_squared_to(chest)
		if distance >= best_distance:
			continue
		# A shot can pass through the player-only window blocker, but the
		# building and intact boards block the line of sight.
		var ray := PhysicsRayQueryParameters3D.create(eye, chest, 1 | (1 << 5))
		if space.intersect_ray(ray).is_empty():
			best = chest
			best_distance = distance
	return best


func _chest(hitboxes: HitboxRig) -> Vector3:
	var shapes := hitboxes.shapes()
	# Chest is after the head and neck, as in hitbox::CHEST_SHAPE.
	if shapes.size() <= 2:
		return Vector3.INF
	return (shapes[2][1] + shapes[2][2]) * 0.5


func _board_torn(main: Node) -> bool:
	for barrier in main.get_node("Barriers").get_children():
		if int(barrier.boards()) < 6:
			return true
	return false


func _board_tear_playing(main: Node) -> bool:
	for barrier in main.get_node("Barriers").get_children():
		var audio := barrier.get_node_or_null("BarrierTear") as AudioStreamPlayer3D
		if audio != null and audio.playing:
			return true
	return false


func _wait_frames(frames: int) -> void:
	for _i in frames:
		await physics_frame


func _wait_for(condition: Callable, seconds: float) -> bool:
	var end := Time.get_ticks_msec() + int(seconds * 1000.0)
	while Time.get_ticks_msec() < end:
		if condition.call():
			return true
		await physics_frame
	return bool(condition.call())


func _check(ok: bool, what: String) -> void:
	if ok:
		print("ok    ", what)
	else:
		_failures.append(what)
		push_error("FAIL  " + what)


func _finish() -> void:
	if _server_pid > 0:
		OS.kill(_server_pid)
	print("zombies net test: %d failure(s)" % _failures.size())
	for failure in _failures:
		print("  - " + failure)
	quit(1 if _failures.size() > 0 else 0)
