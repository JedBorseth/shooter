extends SceneTree
## Real-time playthrough using the title screen and its dedicated processes.
## The server driver skips breaks and clears waves after the clients see them.
## The co-op friend starts separately and uses the actual Join Server page.

const TITLE := "res://scenes/title_screen.tscn"
const BOOTSTRAP := "res://tests/zombies_playthrough_bootstrap.gd"
const MENU := "Margin/Layout/Menu/"
const FRIEND_STORAGE := "user://zombies_playthrough_servers.cfg"
const DRINKS := {"bulwark": 2500, "quickload": 3000, "hair_trigger": 2000, "long_stride": 2000}

var _failures := 0
var _friend_pid := -1


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var net := root.get_node("Net")
	var role: String = net.parse_args(OS.get_cmdline_user_args()).get("playthrough-role", "")
	match role:
		"server":
			await _drive_server()
		"friend":
			await _friend(net)
		_:
			await _host(net, role == "coop")
	print("Zombies playthrough (%s): %d failure(s)" % [role, _failures])
	quit(1 if _failures else 0)


func _host(net: Node, shared: bool) -> void:
	net.set_script(load(BOOTSTRAP))
	change_scene_to_file(TITLE)
	await scene_changed
	_press("Zombies")
	_press("ZombiesCoop" if shared else "ZombiesSolo")
	if shared:
		await _host_coop(net)
	elif _check(await _joined(net), "Solo joins from the title screen"):
		_check(net.is_local_match(), "Solo owns a pausable server")
		await _observe_match(net.client(), "Solo", OS.get_environment("CAPTURE_DIR"))
		net.leave()
		await scene_changed
		var coop := current_scene.get_node(MENU + "ZombiesCoop") as Button
		_check(coop.visible, "Leaving Solo returns to Zombies")
	net.stop_local_server()


func _host_coop(net: Node) -> void:
	if _check(await _joined(net), "Host Co-op joins from the title screen"):
		_check(not net.is_local_match(), "Co-op owns a shared server")
		var client: NetClient = net.client()
		_check(client.match_info()["phase"] == "lobby", "Co-op waits in the lobby")
		_friend_pid = (
			OS
			. create_process(
				OS.get_executable_path(),
				PackedStringArray(
					[
						"--headless",
						"--path",
						ProjectSettings.globalize_path("res://"),
						"--script",
						"res://tests/zombies_playthrough_test.gd",
						"--",
						"--playthrough-role",
						"friend",
					]
				)
			)
		)
		if _check(_friend_pid > 0, "The friend process starts"):
			if _check(
				await _wait_for(func() -> bool: return client.roster().size() == 2, 45),
				"The host sees the friend in the lobby"
			):
				client.set_ready(true)
				await _observe_match(client, "Co-op host")
			_check(
				await _wait_for(func() -> bool: return not OS.is_process_running(_friend_pid), 10),
				"The friend finishes"
			)
			_check(OS.get_process_exit_code(_friend_pid) == 0, "The friend's checks pass")
			if OS.is_process_running(_friend_pid):
				OS.kill(_friend_pid)


func _friend(net: Node) -> void:
	load("res://scripts/join_server.gd").storage_path = FRIEND_STORAGE
	change_scene_to_file(TITLE)
	await scene_changed
	_press("Zombies")
	_press("JoinServer")
	await process_frame
	var join: Control = current_scene.get_node("JoinServer")
	var address := join.get_node("%Address") as LineEdit
	address.text = "127.0.0.1:27027"
	address.text_changed.emit(address.text)
	(join.get_node("%Connect") as Button).pressed.emit()
	if _check(await _joined(net), "Friend joins from the Zombies page by address"):
		var client: NetClient = net.client()
		_check(client.match_info()["phase"] == "lobby", "Host alone cannot start co-op")
		client.set_ready(true)
		await _observe_match(client, "Co-op friend")
	DirAccess.remove_absolute(ProjectSettings.globalize_path(FRIEND_STORAGE))


func _observe_match(client: NetClient, label: String, captures := "") -> void:
	var director := current_scene.get_node("Director")
	var hud := current_scene.get_node("HUD/Zombies")
	if not _check(
		await _wait_for(
			func() -> bool: return director.is_fighting() and director.round() == 1, 30
		),
		label + " starts in round 1"
	):
		return
	_check(director.points() == 500, label + " starts with 500 points")
	await process_frame
	_check((hud.get_node("Points") as Label).text == "500", label + " shows the score")
	_check(hud.get_node("RoundArt").get_child_count() == 1, label + " shows the round-1 tally")
	_check(_playing_cue(hud, "RoundStart") != null, label + " plays the round-start sting")
	_check(
		await _wait_for(func() -> bool: return _playing_cue(hud, "RoundEnd") != null, 25),
		label + " plays the round-end sting"
	)
	_check(
		await _wait_for(func() -> bool: return director.hound_round(), 8),
		label + " enters a hound round"
	)
	_check(director.power_on(), label + " receives the switch state")
	_check(_cue_loaded(hud, "Power"), label + " hears the power")
	var lights := get_first_node_in_group("zombies_power_lights")
	_check(lights != null and lights.is_powered(), label + " energizes Warehouse's lights")
	var jingles := {}
	for machine in current_scene.get_node("DrinkMachines").get_children():
		var jingle := machine.get_node_or_null("PerkJingle") as AudioStreamPlayer3D
		if jingle != null and jingle.stream != null:
			jingles[machine.drink] = true
	var expected := PackedStringArray(DRINKS.keys())
	expected.append("second_wind")
	for drink: String in expected:
		_check(jingles.has(drink), label + " receives the " + drink + " jingle cue")
	await _observe_hound_setup(hud, label)
	await _observe_hound_arrival(director, label)
	var held := 1 if label == "Co-op friend" else 4
	var shown: PackedStringArray = hud.get_node("Drinks").held()
	_check(shown.size() == held, label + " shows its %d purchased drink badges" % held)
	_check(
		await _wait_for(func() -> bool: return hud.is_boss_bar_showing(), 65),
		label + " sees the Big Cat's health bar"
	)
	_check(
		await _wait_for(
			func() -> bool: return _playing_world_cue(director, "SfxArrivalSting") != null, 1
		),
		label + " plays the Big Cat's arrival sting"
	)
	_check(
		current_scene.get_node_or_null("BigCatArrival") != null,
		label + " shows the Big Cat's arrival effect"
	)
	_check(
		(hud.get_node("BannerIcon") as TextureRect).texture == null,
		label + " clears the previous power-up icon from the boss banner"
	)
	if not captures.is_empty():
		await _capture_boss(director, captures)
	_check(
		await _wait_for(
			func() -> bool: return director.round() == 12 and client.drawn_zombies() > 0, 60
		),
		label + " sees a round-12 horde"
	)
	_check(hud.get_node("RoundArt").get_child_count() == 2, label + " draws both round digits")
	if not captures.is_empty():
		var player := current_scene.get_node("Player") as FpsPlayer
		player.set_look(0, -0.08)
		await _wait_for(func() -> bool: return _nearby_zombies(player, director) >= 3, 9)
		await _capture(captures, "round-12")
	if not _check(
		await _wait_for(hud.is_game_over_shown, 15), label + " shows the game-over results"
	):
		return
	_check(_playing_cue(hud, "GameOver") != null, label + " plays the game-over sting")
	_check(
		(
			(hud.get_node("LastStand") as Label).text.is_empty()
			and not (hud.get_node("ReviveBar") as ProgressBar).visible
		),
		label + " clears the last-stand readout from the results"
	)
	var summary := hud.get_node("Results").find_child("Summary", true, false) as Label
	_check(
		(
			(
				"KILLS  %d     HEADSHOTS  %d     POINTS  %d"
				% [director.kills(), director.headshots(), director.points()]
			)
			in summary.text
		),
		label + " shows its final kills, headshots, and points"
	)
	_check(
		await _wait_for(func() -> bool: return hud.get_node("Drinks").held().is_empty(), 2),
		label + " loses its drink badges on down"
	)
	if not captures.is_empty():
		await _capture(captures, "game-over")
	_check(
		await _wait_for(
			func() -> bool: return director.round() == 1 and not hud.is_game_over_shown(), 35
		),
		label + " restarts on round 1 and clears the results"
	)
	_check(director.points() == 500, label + " resets points on restart")
	_check(not director.power_on(), label + " resets the power switch")


func _observe_hound_arrival(director: Node, label: String) -> void:
	var started := await _wait_for(
		func() -> bool: return _playing_world_cue(director, "HoundArrival") != null, 12
	)
	if not _check(started, label + " plays the hound lightning cue"):
		return
	var lightning: WeakRef = weakref(_playing_world_cue(director, "HoundArrival"))
	_check(
		await _wait_for(
			func() -> bool: return _playing_world_cue(director, "HoundGrowl") != null, 5
		),
		label + " plays the first hound's growl"
	)
	await create_timer(0.8).timeout
	var cue := lightning.get_ref() as AudioStreamPlayer3D
	_check(cue != null and cue.playing, label + " keeps playing thunder after the flash")


func _observe_hound_setup(hud: Node, label: String) -> void:
	var icons := hud.get_node("PowerUpIcons")
	_check(
		await _wait_for(func() -> bool: return icons.get_child_count() == 3, 6),
		label + " shows all three timed power-up icons"
	)
	_check(_cue_loaded(hud, "PowerUpPickup"), label + " receives the power-up pickup cue")
	var doors := current_scene.get_node("Doors")
	for index in doors.get_child_count():
		var door := doors.get_child(index)
		var cue := "DoorOpen" if door.kind == "shutter" else "DebrisClear"
		_check(_cue_loaded(door, cue), "%s plays door %s's cue" % [label, door.name])
	var trap := current_scene.get_node("Traps").get_child(0)
	_check(_cue_loaded(trap, "FenceZap"), label + " receives the trap zap cue")
	var window := current_scene.get_node("Barriers").get_child(0)
	_check(_cue_loaded(window, "BarrierRebuild"), label + " receives the board repair cue")


func _drive_server() -> void:
	if not _check(
		await _wait_for(func() -> bool: return current_scene is NetServer, 40), "Server loads"
	):
		return
	var server := current_scene as NetServer
	server.zombies_harmless = true
	if not await _first_round(server):
		return

	server.debug_next_hound_round(5)
	server.debug_skip_zombie_break_to(5)
	await _set_up_hound_round(server)
	if not await _clear_round(server, 5, 50):
		return

	server.debug_skip_zombie_break_to(8)
	if not _check(
		await _wait_for(func() -> bool: return server.big_cat_state().has("id"), 22),
		"The Big Cat arrives in round 8"
	):
		return
	await create_timer(6).timeout
	var cat_id: int = server.big_cat_state()["id"]
	server.debug_hurt_zombie(server.player_ids()[0], cat_id, 1.0e6, true)
	if not await _clear_round(server, 8, 50):
		return

	server.debug_skip_zombie_break_to(12)
	if not _check(
		await _wait_for(
			func() -> bool: return server.zombies_round() == 12 and server.zombie_count() >= 6, 15
		),
		"Round 12 builds a live horde"
	):
		return
	var feet := server.player_position(server.player_ids()[0])
	var enemies := server.zombies_alive()
	for i in mini(6, enemies.size()):
		var offset := Vector3(float(i % 3) - 1.0, 0, -5.0 - float(i / 3))
		server.debug_place_zombie(int(enemies[i]["id"]), feet + offset)
	await create_timer(3).timeout
	for id in server.player_ids():
		server.debug_down(id)
	# The host owns this process and cleans it up after both clients see the reset.
	await create_timer(45).timeout


func _set_up_hound_round(server: NetServer) -> void:
	await create_timer(0.5).timeout
	var buyer := server.player_ids()[0]
	for door in server.door_count():
		server.debug_use(buyer, "door", door, true)
	server.debug_use(buyer, "trap", 0, true)
	server.debug_set_boards(0, 0)
	await physics_frame
	server.debug_use(buyer, "window", 0, true)
	for kind in ["insta_kill", "double_points", "fire_sale"]:
		server.debug_drop_power_up(kind, server.player_position(buyer))
		await create_timer(0.2).timeout
	# Keep the first hound in a snapshot long enough to see and hear it.
	await _wait_for(func() -> bool: return server.zombie_count() > 0, 14)
	await create_timer(0.5).timeout


func _first_round(server: NetServer) -> bool:
	if not _check(
		await _wait_for(
			func() -> bool:
				return server.zombies_round() == 1 and server.zombies_phase() == "fighting",
			50
		),
		"Server starts the first fight"
	):
		return false
	await create_timer(1).timeout
	var survivors := server.player_ids()
	if survivors.size() == 1:
		await _solo_second_wind(server, survivors[0])
		_check_power_and_drinks(server)
	else:
		await _coop_second_wind(server, survivors[0], survivors[1])
		_check_power_and_drinks(server, true)
	return _failures == 0 and await _clear_round(server, 1, 25)


func _solo_second_wind(server: NetServer, buyer: int) -> void:
	server.debug_use(buyer, "drink", server.drink_machine_for("second_wind"), true)
	_check(server.player_points(buyer) == 0, "Solo buys Second Wind for 500 before power")
	var started := Time.get_ticks_msec()
	server.debug_down(buyer)
	_check(server.player_downed(buyer), "Solo enters last stand with Second Wind")
	_check(
		await _wait_for(func() -> bool: return not server.player_downed(buyer), 14),
		"Solo gets up without a teammate"
	)
	var elapsed := Time.get_ticks_msec() - started
	_check(elapsed >= 9500 and elapsed <= 13000, "Solo self-revives in about 10 s")
	_check(server.player_drinks(buyer).is_empty(), "Second Wind is lost on down")


func _coop_second_wind(server: NetServer, host: int, friend: int) -> void:
	server.debug_add_points(friend, 1000)
	var machine := server.drink_machine_for("second_wind")
	server.debug_use(friend, "drink", machine, true)
	_check(server.player_points(friend) == 1500, "Co-op requires power for Second Wind")
	server.debug_use(host, "power", 0, true)
	server.debug_use(friend, "drink", machine, true)
	_check(server.player_points(friend) == 0, "Co-op pays 1500 for Second Wind")
	server.debug_down(host)
	server.debug_teleport(friend, server.player_position(host) + Vector3(1, 0, 0))
	# Measure authoritative simulation ticks. A process frame can run more
	# than one physics step after loading or during CI scheduling pauses.
	var started := server.server_tick()
	server.debug_interact(friend, true)
	_check(
		await _wait_for(func() -> bool: return not server.player_downed(host), 5),
		"Second Wind revives a teammate"
	)
	server.debug_interact(friend, false)
	var elapsed := float(server.server_tick() - started) / Engine.physics_ticks_per_second
	_check(elapsed >= 1.45 and elapsed <= 1.65, "Co-op revive takes 1.5 s (%.2f)" % elapsed)


func _check_power_and_drinks(server: NetServer, already_powered := false) -> void:
	var buyer := server.player_ids()[0]
	server.debug_add_points(buyer, 20000)
	var total: int = server.player_points(buyer)
	if not already_powered:
		_check(not server.power_on(), "The switch starts off")
		server.debug_use(buyer, "drink", server.drink_machine_for("bulwark"), true)
		_check(server.player_points(buyer) == total, "Unpowered Bulwark does not charge")
		server.debug_use(buyer, "power", 0, true)
	_check(server.power_on() and server.player_points(buyer) == total, "Power is free")
	for drink: String in DRINKS:
		total -= DRINKS[drink]
		server.debug_use(buyer, "drink", server.drink_machine_for(drink), true)
		_check(server.player_drinks(buyer).has(drink), "Server grants " + drink)
		_check(
			server.player_points(buyer) == total, "Server charges the documented price for " + drink
		)
	server.debug_use(buyer, "drink", server.drink_machine_for("second_wind"), true)
	_check(server.player_points(buyer) == total, "The fifth drink doesn't charge")


func _clear_round(server: NetServer, round_number: int, seconds: float) -> bool:
	var started := func() -> bool:
		return server.zombies_round() == round_number and server.zombies_phase() == "fighting"
	if not _check(await _wait_for(started, seconds), "Server starts round %d" % round_number):
		return false
	var deadline := Time.get_ticks_msec() + int(seconds * 1000)
	while started.call() and Time.get_ticks_msec() < deadline:
		for enemy: Dictionary in server.zombies_alive():
			server.debug_hurt_zombie(server.player_ids()[0], int(enemy["id"]), 1.0e6, true)
		await physics_frame
	var cleared := server.zombies_phase() == "break" and server.zombies_round() == round_number + 1
	if cleared:
		# Give the round-end event time to reach both clients before skipping.
		await create_timer(0.5).timeout
	return _check(cleared, "Server clears round %d" % round_number)


func _nearby_zombies(player: FpsPlayer, director: Node) -> int:
	var count := 0
	for enemy: Node3D in director.zombies():
		var distance := enemy.global_position.distance_to(player.global_position)
		if enemy.is_alive() and distance < 7 and enemy.global_position.z < player.global_position.z:
			count += 1
	return count


func _capture_boss(director: Node, path: String) -> void:
	for child in director.get_children():
		if child.get_class() != "BigCat":
			continue
		var cat := child as Node3D
		var model := cat.get_node("Model") as Node3D
		if not await _wait_for(func() -> bool: return model.visible, 3):
			return
		var focus := cat.global_position + Vector3.UP * 1.8
		var from := _boss_camera_position(cat, focus)
		var previous := root.get_camera_3d()
		var camera := Camera3D.new()
		current_scene.add_child(camera)
		camera.make_current()
		camera.global_position = from
		camera.look_at(focus)
		await _capture(path, "big-cat")
		previous.make_current()
		camera.queue_free()
		return


func _boss_camera_position(cat: Node3D, focus: Vector3) -> Vector3:
	var space := cat.get_world_3d().direct_space_state
	for yaw: float in [-0.6, 0.6, -1.4, 1.4, -2.5, 2.5, PI]:
		var offset := Vector3(0, 2.6, -6).rotated(Vector3.UP, yaw)
		var from := cat.to_global(offset)
		var ray := PhysicsRayQueryParameters3D.create(focus, from, 1)
		if space.intersect_ray(ray).is_empty():
			return from
	return cat.to_global(Vector3(2.8, 2.8, -3.8))


func _capture(path: String, name: String) -> void:
	DirAccess.make_dir_recursive_absolute(path)
	await RenderingServer.frame_post_draw
	var filename := path.path_join(name + ".png")
	_check(root.get_texture().get_image().save_png(filename) == OK, "Capture " + filename)


func _press(button: String) -> void:
	(current_scene.get_node(MENU + button) as Button).pressed.emit()


func _joined(net: Node) -> bool:
	return await _wait_for(
		func() -> bool: return net.client() != null and net.client().is_joined(), 60
	)


func _cue_loaded(hud: Node, cue: String) -> bool:
	var audio := hud.get_node_or_null(cue)
	return (audio is AudioStreamPlayer or audio is AudioStreamPlayer3D) and audio.stream != null


func _playing_cue(parent: Node, cue: String) -> Node:
	var audio := parent.get_node_or_null(cue)
	if (audio is AudioStreamPlayer or audio is AudioStreamPlayer3D) and audio.playing:
		return audio
	return null


func _playing_world_cue(director: Node, cue: String) -> Node:
	for actor in director.get_children():
		var audio := _playing_cue(actor, cue)
		if audio != null:
			return audio
	return null


func _wait_for(condition: Callable, seconds: float) -> bool:
	var deadline := Time.get_ticks_msec() + int(seconds * 1000)
	while Time.get_ticks_msec() < deadline:
		if condition.call():
			return true
		await process_frame
	return bool(condition.call())


func _check(ok: bool, description: String) -> bool:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
	return ok
