extends SceneTree
## Real-time playthrough using the title screen and its dedicated processes.
## The server driver skips breaks and clears waves after the clients see them.
## The co-op friend starts separately and uses the actual Join Server page.

const TITLE := "res://scenes/title_screen.tscn"
const BOOTSTRAP := "res://tests/zombies_playthrough_bootstrap.gd"
const MENU := "Margin/Layout/Menu/"
const FRIEND_STORAGE := "user://zombies_playthrough_servers.cfg"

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
			await _host(net)
	print("Zombies playthrough (%s): %d failure(s)" % [role, _failures])
	quit(1 if _failures else 0)


func _host(net: Node) -> void:
	net.set_script(load(BOOTSTRAP))
	change_scene_to_file(TITLE)
	await scene_changed
	_press("Zombies")
	_press("ZombiesSolo")
	if _check(await _joined(net), "Solo joins from the title screen"):
		_check(net.is_local_match(), "Solo owns a pausable server")
		await _observe_match(net.client(), "Solo")
	net.leave()
	await scene_changed

	_check((current_scene.get_node(MENU + "ZombiesCoop") as Button).visible, "Back to Zombies")
	_press("ZombiesCoop")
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
				await _wait_for(func() -> bool: return client.remote_ids().size() == 1, 45),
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
	net.stop_local_server()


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


func _observe_match(client: NetClient, label: String) -> void:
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
	_check(_cue_loaded(hud, "RoundStart"), label + " plays the round-start sting")
	_check(
		await _wait_for(func() -> bool: return _cue_loaded(hud, "RoundEnd"), 25),
		label + " plays the round-end sting"
	)
	_check(
		await _wait_for(func() -> bool: return director.hound_round(), 8),
		label + " enters a hound round"
	)
	_check(
		await _wait_for(func() -> bool: return hud.is_boss_bar_showing(), 32),
		label + " sees the Big Cat's health bar"
	)
	_check(
		await _wait_for(
			func() -> bool: return director.round() == 12 and client.drawn_zombies() > 0, 60
		),
		label + " sees a round-12 horde"
	)
	_check(await _wait_for(hud.is_game_over_shown, 15), label + " shows the game-over results")
	_check(_cue_loaded(hud, "GameOver"), label + " plays the game-over sting")
	_check(
		await _wait_for(
			func() -> bool: return director.round() == 1 and not hud.is_game_over_shown(), 35
		),
		label + " restarts on round 1 and clears the results"
	)
	_check(director.points() == 500, label + " resets points on restart")


func _drive_server() -> void:
	if not _check(
		await _wait_for(func() -> bool: return current_scene is NetServer, 40), "Server loads"
	):
		return
	var server := current_scene as NetServer
	server.zombies_harmless = true
	if not await _clear_round(server, 1, 50):
		return

	server.debug_next_hound_round(5)
	server.debug_skip_zombie_break_to(5)
	if not await _clear_round(server, 5, 30):
		return

	server.debug_skip_zombie_break_to(8)
	if not _check(
		await _wait_for(func() -> bool: return server.big_cat_state().has("id"), 22),
		"The Big Cat arrives in round 8"
	):
		return
	await create_timer(3).timeout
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
	for id in server.player_ids():
		server.debug_down(id)
	# Keep the real server running through the results and the next round 1.
	await _wait_for(func() -> bool: return server.zombies_round() == 1, 35)
	await create_timer(10).timeout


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


func _press(button: String) -> void:
	(current_scene.get_node(MENU + button) as Button).pressed.emit()


func _joined(net: Node) -> bool:
	return await _wait_for(
		func() -> bool: return net.client() != null and net.client().is_joined(), 60
	)


func _cue_loaded(hud: Node, cue: String) -> bool:
	var audio := hud.get_node_or_null(cue) as AudioStreamPlayer
	return audio != null and audio.stream != null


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
