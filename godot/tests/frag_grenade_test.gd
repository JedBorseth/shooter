extends SceneTree
## Headless frag grenade test, in the arena: the lethal key brings a grenade
## up in the support hand and throws it; it flies out without its pin,
## bounces back off a wall, and goes off after its fuse; a grenade cooked too
## long goes off in the hand, killing the thrower and a dummy beside them but
## not one behind a wall; the count drops with each throw and refills on
## respawn. Exits non-zero on failure.
## Run from the repo root: godot --headless --path godot --script res://tests/frag_grenade_test.gd

const DUMMY_SCENE := preload("res://scenes/props/target_dummy.tscn")
## Open floor in the arena.
const SPOT := Vector3(0, 0.05, 20)

var _failures: PackedStringArray = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var main: Node = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	# Ranked play restricts the flashbang; its behaviour is still tested.
	main.get_node("Player").set("starting_tactical", "flash")
	root.add_child(main)
	var player := main.get_node("Player") as FpsPlayer
	_check(player != null, "Player node is an FpsPlayer (Rust extension loaded)")
	if player == null:
		_finish()
		return
	await _sixtieths(30)
	await _until_ready(player)
	await _throw_and_bounce(main, player)
	await _cook_off(main, player)
	await _flashbang(main, player)
	await _smoke(player)
	_finish()


func _throw_and_bounce(main: Node, player: FpsPlayer) -> void:
	player.teleport(SPOT, 0.0)
	player.set_look(0.0, 0.0)
	await _sixtieths(10)
	_check(player.lethals() == 1, "one frag at spawn, got %d" % player.lethals())
	# A wall 4 m ahead, across the throw.
	var wall := _wall(main, SPOT + Vector3(0, 1.5, -4.0), Vector3(6, 3, 0.4))
	var held := player.find_child("HeldGrenade", true, false) as Node3D
	_check(held != null and not held.visible, "the support hand's grenade is put away")
	await _tap("lethal")
	_check(player.lethals() == 0, "the press takes the frag from the pouch")
	await _sixtieths(14)
	_check(held != null and held.visible, "the support hand brings the grenade up")
	await _sixtieths(16)
	_check(held != null and not held.visible, "and lets it go")
	var grenades := get_nodes_in_group(&"grenades")
	_check(grenades.size() == 1, "one grenade is drawn after the throw, got %d" % grenades.size())
	if grenades.size() == 1:
		var pin := (grenades[0] as Node).find_child("Pin", true, false) as Node3D
		_check(pin != null and not pin.visible, "the thrown grenade has no pin")
	var events := _foley_events(player)
	_check(events.count("pin") == 1, "the pin is heard once, got %d" % events.count("pin"))
	_check(events.count("spoon") == 1, "and the spoon, got %d" % events.count("spoon"))
	_check(events.find("pin") < events.find("spoon"), "in that order")
	# Off the wall, then the floor: each contact starts a voice.
	var bounces := 0
	var ringing := {}
	for i in 60:
		await _sixtieths(1)
		for voice: AudioStreamPlayer3D in main.find_children(
			"Bounce*", "AudioStreamPlayer3D", true, false
		):
			if voice.playing and not ringing.get(voice, false):
				bounces += 1
			ringing[voice] = voice.playing
	_check(bounces >= 2 and bounces <= 8, "its bounces are heard, %d of them" % bounces)
	grenades = get_nodes_in_group(&"grenades")
	var at := Vector3.INF
	if grenades.size() == 1:
		at = (grenades[0] as Node3D).global_position
		_check(at.z > SPOT.z - 3.8, "it bounced back off the wall, at z %.2f" % at.z)
		_check(at.y < SPOT.y + 1.0, "and fell to the floor, at y %.2f" % at.y)
	else:
		_check(false, "the grenade is still live 1.5 s after the throw")
	# Out of the blast's way, then let the fuse run out.
	player.teleport(SPOT + Vector3(20, 0, 0), 0.0)
	await _sixtieths(150)
	_check(get_nodes_in_group(&"grenades").is_empty(), "the grenade went off after its fuse")
	var blast := _effect_near(at, "explosion.tscn")
	_check(blast != null, "the explosion plays where the grenade went off, not at the map's origin")
	_check(player.is_alive(), "the thrower, 20 m away, is unhurt")
	await _tap("lethal")
	_check(get_nodes_in_group(&"grenades").is_empty(), "no frag left to throw")
	wall.queue_free()


func _cook_off(main: Node, player: FpsPlayer) -> void:
	player.teleport(SPOT, 0.0)
	player.set_look(0.0, 0.0)
	await _sixtieths(10)
	# Back to one frag: the refill key does not give grenades, a respawn does.
	player.take_damage(500.0, SPOT)
	await _sixtieths(200)
	_check(player.is_alive(), "respawned")
	_check(player.lethals() == 1, "a frag again after respawning, got %d" % player.lethals())
	player.teleport(SPOT, 0.0)
	await _sixtieths(10)
	var beside := DUMMY_SCENE.instantiate() as TargetDummy
	main.add_child(beside)
	beside.global_position = SPOT + Vector3(2.0, 0, 0)
	var hidden := DUMMY_SCENE.instantiate() as TargetDummy
	main.add_child(hidden)
	hidden.global_position = SPOT + Vector3(-3.5, 0, 0)
	var wall := _wall(main, SPOT + Vector3(-2.0, 1.5, 0), Vector3(0.4, 3.2, 4))
	await _sixtieths(5)
	Input.action_press("lethal")
	await _sixtieths(120)
	_check(player.is_alive(), "still holding it after 2 s")
	await _sixtieths(90)
	Input.action_release("lethal")
	_check(not player.is_alive(), "a grenade held past its fuse kills the thrower")
	_check(beside.health() == 0.0, "and a dummy 2 m away, %.0f left" % beside.health())
	_check(hidden.health() == 100.0, "but not one behind a wall, %.0f left" % hidden.health())
	beside.queue_free()
	hidden.queue_free()
	wall.queue_free()
	await _sixtieths(200)


## A flashbang thrown a few metres ahead whites the screen out; one behind
## a wall does nothing.
func _flashbang(main: Node, player: FpsPlayer) -> void:
	player.teleport(SPOT, 0.0)
	player.set_look(0.0, -0.9)
	await _sixtieths(10)
	_check(player.tacticals() == 1, "one flashbang at spawn, got %d" % player.tacticals())
	await _tap("tactical")
	await _sixtieths(30)
	player.set_look(0.0, -0.3)
	_check(player.lethals() == 1, "the tactical leaves the frag in the pouch")
	await _sixtieths(100)
	_check(player.is_alive(), "a flashbang hurts no one")
	_check(player.flash_level() > 0.5, "it whites the screen out, %.2f" % player.flash_level())
	await _sixtieths(300)
	_check(player.flash_level() == 0.0, "and the white clears")
	# Behind a wall: nothing.
	player.take_damage(500.0, SPOT)
	await _sixtieths(200)
	player.teleport(SPOT, 0.0)
	player.set_look(PI, -0.9)
	await _sixtieths(10)
	await _tap("tactical")
	await _sixtieths(30)
	var wall := _wall(main, SPOT + Vector3(0, 1.5, 1.2), Vector3(6, 3, 0.4))
	player.set_look(PI, 0.0)
	await _sixtieths(100)
	_check(player.flash_level() == 0.0, "a flash behind a wall leaves the eyes alone")
	wall.queue_free()
	await _sixtieths(30)


## A smoke grenade pops into a cloud.
func _smoke(player: FpsPlayer) -> void:
	player.set("starting_tactical", "smoke")
	player.take_damage(500.0, SPOT)
	await _sixtieths(200)
	player.teleport(SPOT, 0.0)
	player.set_look(0.0, -0.6)
	await _sixtieths(10)
	_check(player.tactical_key() == "smoke", "a smoke grenade this life")
	await _tap("tactical")
	await _sixtieths(120)
	var clouds := get_nodes_in_group(&"smoke")
	_check(clouds.size() == 1, "it pops into a cloud")
	var effects := get_first_node_in_group(&"combat_effects")
	_check(effects.smokes_hanging() == 1, "the pooled cloud hangs")
	if clouds.size() == 1:
		var at := (clouds[0] as Node3D).global_position
		var cloud := _effect_near(at, "smoke_screen.tscn")
		_check(cloud != null and cloud.radius() > 2.0, "where the grenade popped, growing")
		clouds[0].dissipate()
		await _sixtieths(60)
		_check(effects.smokes_hanging() == 0, "a dropped cloud fades away")


## The combat effects' pooled effect from `scene` (a file name) within 3 m of
## `at` (a grenade can roll on after it was last seen), if one is showing.
func _effect_near(at: Vector3, scene: String) -> Node3D:
	var effects := get_first_node_in_group(&"combat_effects")
	if effects == null:
		return null
	for child in effects.get_children():
		var node := child as Node3D
		if (
			node != null
			and node.visible
			and node.scene_file_path.ends_with(scene)
			and node.global_position.distance_to(at) < 3.0
		):
			return node
	return null


## Every handling sound the player's weapons have played.
func _foley_events(player: FpsPlayer) -> Array:
	var events := []
	for foley in player.find_children("*", "WeaponFoley", true, false):
		for event in foley.events_heard():
			events.append(String(event))
	return events


## A solid box of `size` centred at `at`, on the world layer.
func _wall(main: Node, at: Vector3, size: Vector3) -> StaticBody3D:
	var body := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	shape.shape = box
	body.add_child(shape)
	main.add_child(body)
	body.global_position = at
	return body


func _tap(action: String) -> void:
	# Held across ticks: a press and release inside one tick is only caught through input events.
	Input.action_press(action)
	await _sixtieths(2)
	Input.action_release(action)


## Waits `count` sixtieths of a second of physics time, whatever the tick rate.
func _sixtieths(count: int) -> void:
	for i in count * Engine.physics_ticks_per_second / 60:
		await physics_frame


func _check(condition: bool, label: String) -> void:
	print("%s %s" % ["PASS" if condition else "FAIL", label])
	if not condition:
		_failures.append(label)


func _finish() -> void:
	print("frag grenade test: %d failure(s)" % _failures.size())
	quit(1 if _failures.size() > 0 else 0)


## Waits until the weapon in hand is up: the game's first draw, and a
## pickup, is a first raise.
func _until_ready(player: FpsPlayer) -> void:
	for i in 600:
		if player.weapon_ready():
			return
		await physics_frame
