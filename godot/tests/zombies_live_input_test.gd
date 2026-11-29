extends SceneTree
## Live client input checks for Warehouse racks, the knife, and drink effects.
## The server and the client have separate physics worlds and talk over UDP.

const WAREHOUSE := "res://scenes/warehouse.tscn"
const PRICES := {"m870": 500, "dm7": 500, "pdw9": 1000, "ak47": 1200, "kr12": 1200, "sg12": 1500}

var _server: NetServer
var _player: FpsPlayer
var _id: int
var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var warehouse := load(WAREHOUSE) as PackedScene
	var server_world := SubViewport.new()
	server_world.own_world_3d = true
	server_world.render_target_update_mode = SubViewport.UPDATE_DISABLED
	root.add_child(server_world)
	_server = (load("res://scenes/server.tscn") as PackedScene).instantiate() as NetServer
	_server.map_scene = warehouse
	_server.map_name = "Warehouse"
	_server.mode = "zombies"
	_server.port = 30000 + OS.get_process_id() % 20000
	_server.query_port = -1
	_server.auto_start = true
	_server.zombies_harmless = true
	server_world.add_child(_server)

	var map := warehouse.instantiate()
	root.add_child(map)
	_player = map.get_node("Player") as FpsPlayer
	var client := NetClient.new()
	client.address = "127.0.0.1"
	client.port = _server.port
	client.player_path = _player.get_path()
	client.remote_player_scene = load("res://scenes/remote_player.tscn")
	client.player_name = "Rack Tester"
	map.add_child(client)
	if _check(await _wait_for(client.is_joined, 30), "the client joins Warehouse"):
		_id = client.player_id()
		var director := map.get_node("Director") as ZombieDirector
		if _check(await _wait_for(director.is_fighting, 20), "the first fight starts"):
			await _knife(map)
			await _wall_racks(map, director)
			await _drink_effects(map)
	print("Zombies live input test: %d failure(s)" % _failures)
	quit(1 if _failures else 0)


func _knife(map: Node) -> void:
	var at := (map.get_node("HoundSpawns/Office0") as Marker3D).global_position
	if not await _stand_at(at):
		return
	var id := _server.debug_spawn_zombie(0, 0.0)
	_server.debug_place_zombie(id, at + Vector3(0, 0, -1.3))
	_server.debug_hurt_zombie(_id, id, 149.0, false)
	var points := _server.player_points(_id)
	_look_at(at + Vector3(0, 1, -1.3))
	await create_timer(0.2).timeout
	await _tap("melee")
	_check(
		await _wait_for(func() -> bool: return _server.player_points(_id) == points + 130, 2),
		"a live knife kill awards 130 points"
	)


func _wall_racks(map: Node, director: ZombieDirector) -> void:
	_server.debug_add_points(_id, 20000)
	for door in _server.door_count():
		_server.debug_open_door(door)
	var racks := map.get_node("WallWeapons")
	_check(racks.get_child_count() == PRICES.size(), "Warehouse has all six weapon racks")
	for rack: WeaponPickup in racks.get_children():
		await _buy_weapon_and_ammo(rack, director)


func _buy_weapon_and_ammo(rack: WeaponPickup, director: ZombieDirector) -> void:
	var key: String = rack.get("weapon")
	var price: int = PRICES[key]
	var feet := rack.to_global(Vector3(0, 0.05, 1.0))
	if not await _stand_at(feet):
		return
	_look_at((rack.get_node("Shape") as CollisionShape3D).global_position)
	if not _check(
		await _wait_for(func() -> bool: return _player.interact_prompt().ends_with(str(price)), 2),
		"%s shows its %d-point weapon prompt" % [key, price]
	):
		return
	var points := director.points()
	await _tap("interact")
	_check(
		await _wait_for(
			func() -> bool:
				return director.points() == points - price and _server.player_weapon(_id) == key,
			2
		),
		"Use buys %s for %d" % [key, price]
	)

	_server.debug_empty_pockets(_id)
	_check(
		await _wait_for(func() -> bool: return _player.reserve() == 0, 2), "empty %s reserve" % key
	)
	points = director.points()
	var ammo_price := price >> 1
	_check(
		_player.interact_prompt().ends_with("ammo: %d" % ammo_price),
		"%s shows its half-price ammo prompt" % key
	)
	await _tap("interact")
	_check(
		await _wait_for(
			func() -> bool:
				return director.points() == points - ammo_price and _player.reserve() > 0,
			2
		),
		"Use refills %s reserve for %d" % [key, ammo_price]
	)


func _drink_effects(map: Node) -> void:
	_server.debug_hold_zombie_rounds(true)
	for zombie: Dictionary in _server.zombies_alive():
		_server.debug_kill_zombie(int(zombie["id"]))

	var at := (map.get_node("HoundSpawns/Field0") as Marker3D).global_position
	_server.debug_arm(_id, "ak47")
	var fire := await _fire_ticks()
	var reload := await _reload_ticks()
	var walk := await _walk_distance(at)

	_server.debug_use(_id, "power", 0, true)
	for drink in ["bulwark", "quickload", "hair_trigger", "long_stride"]:
		_server.debug_use(_id, "drink", _server.drink_machine_for(drink), true)
	_check(
		await _wait_for(
			func() -> bool: return _player.zombie_drinks().size() == 4 and _player.weapon_ready(), 4
		),
		"the client receives all four drinks and finishes the bottle"
	)

	var faster_fire := await _fire_ticks()
	var faster_reload := await _reload_ticks()
	var faster_walk := await _walk_distance(at)
	_check(walk > 1.0 and absf(faster_walk / walk - 1.07) < 0.025, "Long Stride adds 7% walk speed")
	_check(
		fire > 0 and absf(float(faster_fire) / fire - 0.75) < 0.07, "Hair Trigger shortens shots"
	)
	_check(
		reload > 0 and absf(float(faster_reload) / reload - 0.5) < 0.06,
		"Quickload halves the reload"
	)
	print(
		(
			"Walk %.3f -> %.3f m; fire %d -> %d ticks; reload %d -> %d ticks"
			% [walk, faster_walk, fire, faster_fire, reload, faster_reload]
		)
	)
	await _bulwark(at)


func _walk_distance(at: Vector3) -> float:
	if not await _stand_at(at):
		return 0.0
	_player.set_look(-PI / 2, 0)
	Input.action_press("move_forward")
	for tick in 30:
		await physics_frame
	var started := _player.global_position.x
	for tick in 45:
		await physics_frame
	var distance := _player.global_position.x - started
	Input.action_release("move_forward")
	await create_timer(0.2).timeout
	return distance


func _fire_ticks() -> int:
	_check(
		await _wait_for(
			func() -> bool: return _player.weapon_key() == "ak47" and _player.weapon_ready(), 4
		),
		"the AK-47 is ready for the fire rate trial"
	)
	var magazine := _player.magazine()
	Input.action_press("fire")
	var fired := await _wait_for(func() -> bool: return _player.magazine() <= magazine - 1, 2)
	var began := Engine.get_physics_frames()
	var burst := await _wait_for(func() -> bool: return _player.magazine() <= magazine - 7, 2)
	Input.action_release("fire")
	_check(fired and burst, "the client fires seven rounds")
	return Engine.get_physics_frames() - began


func _reload_ticks() -> int:
	Input.action_press("reload")
	_check(await _wait_for(_player.is_reloading, 2), "the client starts reloading")
	var began := Engine.get_physics_frames()
	Input.action_release("reload")
	_check(
		await _wait_for(func() -> bool: return _player.magazine() == _player.magazine_size(), 4),
		"the magazine is full after reload"
	)
	return Engine.get_physics_frames() - began


func _bulwark(at: Vector3) -> void:
	if not await _stand_at(at):
		return
	var enemy := _server.debug_spawn_zombie(0, 0.0)
	_server.debug_place_zombie(enemy, at + Vector3(0, 0, -1.0))
	_server.zombies_harmless = false
	for worst_health in [80, 60, 40, 20]:
		var took_hit := func() -> bool: return _server.player_health(_id) <= worst_health
		if not _check(await _wait_for(took_hit, 3), "a zombie swing reaches the survivor"):
			return
		var health := _server.player_health(_id)
		_check(is_equal_approx(health, worst_health), "Bulwark leaves %.0f health" % health)
		_check(not _server.player_downed(_id), "still standing after a swing")
	_check(
		await _wait_for(func() -> bool: return _server.player_downed(_id), 3),
		"Bulwark goes down on the fifth swing"
	)


func _stand_at(at: Vector3) -> bool:
	_server.debug_teleport(_id, at)
	return _check(
		await _wait_for(func() -> bool: return _player.global_position.distance_to(at) < 0.2, 3),
		"the survivor reaches %s" % at
	)


func _look_at(target: Vector3) -> void:
	var delta := target - (_player.global_position + Vector3.UP * 1.68)
	_player.set_look(atan2(-delta.x, -delta.z), atan2(delta.y, Vector2(delta.x, delta.z).length()))


func _tap(action: String) -> void:
	Input.action_press(action)
	await create_timer(0.08).timeout
	Input.action_release(action)


func _wait_for(condition: Callable, seconds: float) -> bool:
	var stop := Time.get_ticks_msec() + int(seconds * 1000)
	while Time.get_ticks_msec() < stop:
		if condition.call():
			return true
		await physics_frame
	return bool(condition.call())


func _check(ok: bool, what: String) -> bool:
	print("%s %s" % ["PASS" if ok else "FAIL", what])
	if not ok:
		_failures += 1
	return ok
