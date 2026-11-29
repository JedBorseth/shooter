extends SceneTree
## Real-time test of The Big Cat on the Warehouse: runs a Zombies server in
## this process (in a world of its own) with a scripted bot holding the game
## open, and checks that
##
## - it is scheduled for round 8, 10 to 15 s in, and the next for round 12 or
##   13 (alone);
## - its lightning strikes mid-round, it cannot be hit until it lands, and
##   the round keeps spawning zombies while it lives (it is not one of them);
## - a client joining mid-fight draws it from the model, landed, with the
##   HUD's boss bar up;
## - its body's fur takes a tenth of a bullet, the masked head the same,
##   tearing the mask pays 100, the bare head (the weak spot) takes the full
##   hit, a frag at least half, and hits on it pay nothing;
## - the kill pays the killer 750, drops a Max Ammo where it falls, plays
##   its death on the client, and it is gone after the collapse.
## godot --headless --path godot --script res://tests/big_cat_net_test.gd

const BOT := 200
## Loaded at run time: a preload compiles the map's scripts before the
## autoloads they name exist.
const WAREHOUSE_PATH := "res://scenes/warehouse.tscn"
const TEST_DROP := Vector3(0, 100, 0)

var _port := 30000 + OS.get_process_id() % 20000
var _failures := 0
var _server: NetServer
var _warehouse: PackedScene


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_warehouse = load(WAREHOUSE_PATH) as PackedScene
	# The server's map lives in its own physics world, out of the client's way.
	var world := SubViewport.new()
	world.own_world_3d = true
	world.size = Vector2i(64, 64)
	world.render_target_update_mode = SubViewport.UPDATE_DISABLED
	root.add_child(world)
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	_server.map_scene = _warehouse
	_server.map_name = "Warehouse"
	_server.port = _port
	_server.query_port = -1
	_server.bots = 1
	_server.mode = "zombies"
	_server.auto_start = true
	_server.zombies_harmless = true
	world.add_child(_server)
	_check(
		await _wait_for(func() -> bool: return _server.match_phase() == "playing", 20.0),
		"the game starts"
	)
	_server.debug_bot_passive(BOT, true)
	_server.debug_skip_zombie_break_to(8)
	_check(
		await _wait_for(func() -> bool: return _server.zombies_phase() == "fighting", 5.0),
		"round 8 is on"
	)
	_check(_server.zombies_round() == 8, "round 8, got %d" % _server.zombies_round())
	# Age this token during the boss arrival so the joining client should
	# see a blinking drop instead of a new one.
	var dropped_at := _server.server_tick()
	_server.debug_drop_power_up("double_points", TEST_DROP)
	var state: Dictionary = _server.big_cat_state()
	var due := float(state.get("due_in", -1.0))
	_check(due > 8.0 and due <= 15.0, "it is due 10 to 15 s into round 8 (%.1f s left)" % due)
	var next := int(state.get("next_round", 0))
	_check(next == 12 or next == 13, "the next comes 4 or 5 rounds on, alone (%d)" % next)

	_check(await _wait_for(_cat_in_play, 17.0), "its lightning strikes mid-round")
	state = _server.big_cat_state()
	var id := int(state.get("id", -1))
	_check(not bool(state.get("targetable", true)), "it cannot be hit before it lands")
	_check(int(state.get("action", -1)) == 0, "it is arriving")
	_check(
		await _wait_for(func() -> bool: return bool(_server.big_cat_state()["targetable"]), 2.5),
		"it lands"
	)
	_check(_server.zombies_phase() == "fighting", "the round goes on")
	_check(
		not _zombie_ids().has(id),
		"it is not one of the round's zombies (they count down the round)"
	)
	_check(
		float(_server.big_cat_state()["max_health"]) == 5000.0,
		"5000 health on its first appearance, alone"
	)
	var seen := _zombie_ids()
	_check(
		await _wait_for(func() -> bool: return _new_zombie(seen), 20.0),
		"the round keeps spawning zombies while it lives"
	)

	# A player joins mid-fight, after the drop enters its blink window.
	await _wait_for(func() -> bool: return _server.server_tick() - dropped_at >= 16 * 120, 22)
	var main: Node = _warehouse.instantiate()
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
	_check(await _wait_for(client.is_joined, 60.0), "a client joins mid-fight")
	_check(
		not _server.player_alive(client.player_id()),
		"the joining survivor watches until the next round"
	)
	var drawn := [null]
	_check(
		await _wait_for(func() -> bool: return _drawn_cat(director, drawn), 10.0),
		"the joining client draws The Big Cat"
	)
	var cat: Node3D = drawn[0]
	if cat != null:
		_check((cat.get_node("Model") as Node3D).visible, "it is drawn landed, not mid-strike")
		_check(
			cat.get_node("Model").find_child("AnimationPlayer", true, false) != null,
			"from big_cat.glb, with its animations"
		)
		var shapes: Array = (cat.get_node("Hitboxes") as HitboxRig).shapes()
		_check(shapes.size() == 13, "its hit zones are posed (%d)" % shapes.size())
		var server_feet: Vector3 = _server.big_cat_state()["position"]
		_check(
			cat.global_position.distance_to(server_feet) < 4.0,
			(
				"drawn where the server has it (%.1f m off)"
				% cat.global_position.distance_to(server_feet)
			)
		)
	var hud := main.get_node("HUD/Zombies")
	_check(
		await _wait_for(func() -> bool: return bool(hud.is_boss_bar_showing()), 3.0),
		"the HUD's boss bar is up"
	)
	var boss_bar := hud.get_node("BossBar") as Control
	_check(boss_bar.size.x > 0.0 and boss_bar.size.y > 0.0, "the boss bar has a drawable area")

	await _check_old_drop(director, hud, dropped_at)
	await _check_boss_swipe(id)
	await _damage(id)
	if cat != null:
		_check(
			await _wait_for(func() -> bool: return float(cat.health_fraction()) < 0.99, 2.0),
			"the client's bar follows its health (%.2f)" % float(cat.health_fraction())
		)
	await _kill(id, director)
	if cat != null and is_instance_valid(cat):
		_check(
			await _wait_for(func() -> bool: return not cat.is_alive(), 3.0),
			"the client plays its death"
		)
	_check(
		await _wait_for(func() -> bool: return not bool(hud.is_boss_bar_showing()), 3.0),
		"the boss bar goes"
	)
	_check(
		await _wait_for(func() -> bool: return not _cat_in_play(), 6.0),
		"it is gone after its collapse"
	)
	await _check_joiner_spawns(client, player)
	_finish()


func _check_joiner_spawns(client: NetClient, player: FpsPlayer) -> void:
	var deadline := Time.get_ticks_msec() + 45_000
	while _server.zombies_round() == 8 and Time.get_ticks_msec() < deadline:
		for zombie: Dictionary in _server.zombies_alive():
			_server.debug_kill_zombie(int(zombie["id"]))
		await physics_frame
	_check(_server.zombies_round() == 9, "the round advances after clearing the horde")
	_server.debug_skip_zombie_break()
	_check(
		await _wait_for(
			func() -> bool: return _server.player_alive(client.player_id()) and player.is_alive(),
			8.0
		),
		"the joining survivor spawns for the next fight"
	)
	_check(
		_server.player_points(client.player_id()) == 1500, "the round-9 spawn grants 1500 points"
	)


func _check_old_drop(director: Node, hud: Node, dropped_at: int) -> void:
	var token: Node3D
	var deadline := Time.get_ticks_msec() + 3 * 1000
	while token == null and Time.get_ticks_msec() < deadline:
		for child in director.get_children():
			var view := child as Node3D
			if view != null and view.global_position.distance_to(TEST_DROP) < 2.0:
				token = view
				break
		await process_frame
	_check(token != null, "the joining client receives the old power-up")
	if token == null:
		return
	var drop: WeakRef = weakref(token)
	var blinking := func() -> bool:
		var view := drop.get_ref() as Node3D
		return view != null and not view.visible
	_check(await _wait_for(blinking, 1.1), "the old power-up already blinks on the joining client")
	_check(
		await _wait_for(func() -> bool: return drop.get_ref() == null, 13.0),
		"the old drop expires on the client"
	)
	var lived := float(_server.server_tick() - dropped_at) / 120.0
	_check(lived >= 26.4 and lived <= 27.0, "the drop lasts about 26.5 s (%.2f)" % lived)
	var expire := hud.get_node_or_null("PowerUpExpire") as AudioStreamPlayer
	_check(expire != null and expire.playing, "the client plays the expiry cue")


func _check_boss_swipe(id: int) -> void:
	# In the Field, clear of the ordinary zombies and the indoor dividers.
	var at := Vector3(-26, 0.05, -32)
	var yaw := float(_server.big_cat_state()["yaw"])
	var forward := Vector3(-sin(yaw), 0, -cos(yaw))
	_server.debug_place_zombie(id, at)
	_server.debug_teleport(BOT, at + 2.8 * forward)
	var before := _server.player_health(BOT)
	_server.zombies_harmless = false
	_check(
		await _wait_for(func() -> bool: return _server.player_health(BOT) < before, 8),
		"The Big Cat's attack hits the survivor"
	)
	var damage := before - _server.player_health(BOT)
	_check(is_equal_approx(damage, 75.0), "the swipe takes 75 health (%.1f)" % damage)
	_server.zombies_harmless = true


## The fur, the mask, and the weak spot.
func _damage(id: int) -> void:
	var points := _server.player_points(BOT)
	var health := _health()
	# A frag on its back: at least half its damage gets through the fur.
	var back: Vector3 = _server.big_cat_state()["position"] + Vector3.UP * 4.2
	_server.debug_blast_zombies(BOT, back)
	var blasted := health - _health()
	_check(blasted >= 50.0, "a frag on its back hurts it (%.0f)" % blasted)
	points = _server.player_points(BOT)
	health = _health()
	_server.debug_hurt_zombie(BOT, id, 100.0, false)
	var body := health - _health()
	_check(absf(body - 10.0) < 0.01, "the fur takes a tenth of a bullet (%.1f)" % body)
	_check(_server.player_points(BOT) == points, "hits on it pay nothing")
	health = _health()
	_server.debug_hurt_zombie(BOT, id, 100.0, true)
	var masked := health - _health()
	_check(absf(masked - 10.0) < 0.01, "the fur mask takes a tenth too (%.1f)" % masked)
	# Tear the mask: a tenth of its full health into the head.
	var tear := float(_server.big_cat_state()["max_health"]) * 0.1 * 10.0
	_server.debug_hurt_zombie(BOT, id, tear, true)
	_check(not bool(_server.big_cat_state()["masked"]), "enough into the head tears the mask")
	_check(
		_server.player_points(BOT) == points + _doubled(100),
		"tearing the mask pays 100 (%d)" % (_server.player_points(BOT) - points)
	)
	health = _health()
	_server.debug_hurt_zombie(BOT, id, 100.0, true)
	var weak := health - _health()
	_check(absf(weak - 100.0) < 0.01, "the bare head takes the whole hit (%.1f)" % weak)
	_check(weak > body * 5.0, "the weak spot takes far more than the body")


## The kill and its rewards.
func _kill(id: int, director: Node) -> void:
	var points := _server.player_points(BOT)
	var before := String(_server.power_ups()["kinds"]).count("max_ammo")
	var before_nodes := director.get_children()
	# Kill it at the height of a pounce over a known clear spawn on Warehouse.
	var spawn := director.get_node("../HoundSpawns/Office0") as Marker3D
	var floor_spot := spawn.global_position
	_server.debug_place_zombie(id, floor_spot + Vector3.UP * 4.0)
	_server.debug_hurt_zombie(BOT, id, 1.0e6, true)
	var state: Dictionary = _server.big_cat_state()
	_check(float(state.get("health", 1.0)) == 0.0, "the kill takes its last health")
	_check(int(state.get("action", -1)) == 13, "it collapses")
	_check(
		_server.player_points(BOT) == points + _doubled(750),
		"the kill pays its killer 250 and the team 500 (%d)" % (_server.player_points(BOT) - points)
	)
	var after := String(_server.power_ups()["kinds"]).count("max_ammo")
	_check(after == before + 1, "it drops a Max Ammo (%s)" % _server.power_ups()["kinds"])
	_check(
		await _wait_for(
			func() -> bool: return _drop_on_floor(director, before_nodes, floor_spot), 3.0
		),
		"the client draws the new Max Ammo within reach on the floor"
	)


func _drop_on_floor(director: Node, previous: Array[Node], floor_spot: Vector3) -> bool:
	for node in director.get_children():
		if previous.has(node) or not node is Node3D:
			continue
		var script := node.get_script() as Script
		if script == null or script.resource_path != "res://scripts/zombies_power_up.gd":
			continue
		if node.get("kind") == "max_ammo":
			return node.global_position.distance_to(floor_spot + Vector3.UP * 0.9) < 1.0
	return false


func _doubled(points: int) -> int:
	return points * (2 if float(_server.power_ups()["double_points"]) > 0.0 else 1)


func _health() -> float:
	return float(_server.big_cat_state().get("health", 0.0))


func _cat_in_play() -> bool:
	return _server.big_cat_state().has("id")


func _zombie_ids() -> Array:
	var ids := []
	for zombie: Dictionary in _server.zombies_alive():
		ids.append(int(zombie["id"]))
	return ids


func _new_zombie(seen: Array) -> bool:
	for zombie_id: int in _zombie_ids():
		if not seen.has(zombie_id):
			return true
	return false


func _drawn_cat(director: Node, out: Array) -> bool:
	for child in director.get_children():
		if child.get_class() == "BigCat":
			out[0] = child
			return true
	return false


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
		_failures += 1
		push_error("FAIL  " + what)


func _finish() -> void:
	print("big cat net test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)
