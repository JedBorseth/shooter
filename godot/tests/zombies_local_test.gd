extends SceneTree
## Tests Solo and Host Co-op from the title screen using real server processes.

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var net: Node = root.get_node("Net")
	var title: Control = (load("res://scenes/title_screen.tscn") as PackedScene).instantiate()
	root.add_child(title)
	current_scene = title
	await process_frame
	(title.get_node("Margin/Layout/Menu/Zombies") as Button).pressed.emit()
	await process_frame
	(title.get_node("Margin/Layout/Menu/ZombiesSolo") as Button).pressed.emit()
	var deadline := Time.get_ticks_msec() + 90000
	while Time.get_ticks_msec() < deadline:
		if net.client() != null and net.client().is_joined():
			break
		await process_frame
	var client: NetClient = net.client()
	_check(client != null and client.is_joined(), "Solo joins a local dedicated server")
	if client == null or not client.is_joined():
		return _finish()
	_check(client.match_info()["mode"] == "zombies", "the server runs Zombies")
	_check(net.is_local_match(), "a solo server is private and pauses")
	_check(current_scene.get_node_or_null("Director") != null, "on Warehouse")
	deadline = Time.get_ticks_msec() + 20000
	while client.match_info()["phase"] != "playing" and Time.get_ticks_msec() < deadline:
		await process_frame
	_check(client.match_info()["phase"] == "playing", "solo skips the ready-up")
	var director := current_scene.get_node("Director")
	_check(director.is_networked() and director.points() == 500, "the HUD mirrors the server")
	net.leave()
	await process_frame
	await process_frame
	_check(not net.is_online() and not net.is_local_match(), "leaving stops the local server")

	# The Zombies page is restored after leaving. Host a shared game from it.
	var returned := current_scene.get_node("Margin/Layout/Menu/ZombiesCoop") as Button
	_check(returned.visible, "leaving Solo returns to Zombies")
	returned.pressed.emit()
	deadline = Time.get_ticks_msec() + 90000
	while Time.get_ticks_msec() < deadline:
		if net.client() != null and net.client().is_joined():
			break
		await process_frame
	client = net.client()
	_check(client != null and client.is_joined(), "a shared Zombies server can be joined")
	_check(not net.is_local_match(), "a shared server never pauses")
	if client != null and client.is_joined():
		var query := ServerQuery.new()
		root.add_child(query)
		var answers := []
		query.finished.connect(func(info: Dictionary) -> void: answers.append(info))
		_check(query.ask("127.0.0.1:27027"), "ask the co-op server by address")
		var query_deadline := Time.get_ticks_msec() + 5000
		while answers.is_empty() and Time.get_ticks_msec() < query_deadline:
			await process_frame
		var answer: Dictionary = answers[0] if not answers.is_empty() else {}
		_check(answer.get("map") == "Warehouse", "the address query identifies Warehouse")
		_check(answer.get("max_players") == 4, "the server advertises four-player co-op")
		query.queue_free()
		_check(
			client.match_info()["phase"] == "lobby", "a shared game waits for everyone to ready up"
		)
		client.set_ready(true)
		deadline = Time.get_ticks_msec() + 20000
		while client.match_info()["phase"] != "playing" and Time.get_ticks_msec() < deadline:
			await process_frame
		_check(client.match_info()["phase"] == "playing", "ready, the game starts")
	_finish()


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1


func _finish() -> void:
	paused = false
	root.get_node("Net").stop_local_server()
	print("Zombies local test: %d failure(s)" % _failures)
	quit(1 if _failures else 0)
