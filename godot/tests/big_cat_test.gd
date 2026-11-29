extends SceneTree
## Headless integration test for The Big Cat boss client view, placeholder
## rig, sockets, animations, hitboxes, visual effects, light flicker, and
## HUD boss health bar. Exits non-zero on failure.

const BOSS_SCENE := preload("res://scenes/zombies/big_cat.tscn")
const BOSS_BAR := preload("res://scripts/ui/boss_health_bar.gd")
const LIGHT_FLICKER := preload("res://scripts/big_cat_light_flicker.gd")

var _failures: PackedStringArray = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var arena := Node3D.new()
	arena.name = "BigCatTestArena"
	root.add_child(arena)
	current_scene = arena

	var cam := Camera3D.new()
	cam.position = Vector3(0.0, 2.5, 10.0)
	arena.add_child(cam)
	cam.make_current()

	var lamp := OmniLight3D.new()
	lamp.name = "TestLamp"
	lamp.light_energy = 3.5
	arena.add_child(lamp)

	var boss: Node3D = BOSS_SCENE.instantiate()
	arena.add_child(boss)
	await _frames(2)

	_check(boss.get_class() == "BigCat", "BigCat Rust class instantiated")
	_check(boss.is_alive(), "boss starts alive")
	var expected_placeholder := not ResourceLoader.exists(
		"res://assets/characters/big_cat/big_cat.glb"
	)
	_check(
		boss.using_placeholder() == expected_placeholder,
		"model selection matches presence of big_cat.glb"
	)

	var model: Node = boss.get_node("Model")
	for socket_name: String in ["head", "weak_spot", "eye_L", "eye_R", "paw_FL", "paw_FR"]:
		_check(
			model.find_child(socket_name, true, false) != null,
			"socket '%s' present on rig" % socket_name
		)
	var anim := model.find_child("AnimationPlayer", true, false) as AnimationPlayer
	_check(anim != null, "AnimationPlayer present on rig")
	if anim != null:
		for clip: String in ["idle", "walk", "run", "swipe", "pounce", "roar", "hit", "death"]:
			_check(anim.has_animation(clip), "animation '%s' present" % clip)

	# Arriving hides the model until touchdown.
	boss.net_apply(Vector3.ZERO, 0.0, Vector3.ZERO, 0, 1.0, 1.0)
	_check(not (model as Node3D).visible, "boss hidden during arrival lightning strike")

	# Arrival strike + roar.
	boss.on_arrival(Vector3.ZERO)
	boss.net_apply(Vector3.ZERO, 0.0, Vector3.ZERO, 1, 1.0, 1.0)
	await _frames(2)
	_check((model as Node3D).visible, "boss visible on arrival roar")
	_check(String(boss.current_animation()) == "roar", "arrival roar plays roar animation")

	# Giant four-legged hitboxes posed at boss scale.
	var hitboxes: Node = boss.get_node("Hitboxes")
	var shapes: Array = hitboxes.call(&"shapes")
	_check(shapes.size() == 13, "BigCat exposes 13 hit zones, got %d" % shapes.size())
	if shapes.size() > 1:
		var head: Array = shapes[0]
		_check(String(head[0]) == "head", "index 0 is head weak spot")
		var head_pos: Vector3 = head[1]
		var head_r: float = float(head[3])
		_check(
			head_pos.y > 3.0 and head_r > 0.5,
			"head hitbox matches 3.8 m giant scale (y=%.2f, r=%.2f)" % [head_pos.y, head_r]
		)
		var snout_body: Node = hitboxes.get_child(1)
		_check(
			String(snout_body.get_meta(&"hit_zone", "")) == "head",
			"snout hitbox body updates hit_zone metadata to head"
		)

	# Walk, run, swipe telegraph & strike, pounce, roar shockwave, hit, death.
	boss.net_apply(Vector3.ZERO, 0.0, Vector3(0.0, 0.0, -3.2), 3, 1.0, 1.0)
	await _frames(3)
	_check(String(boss.current_animation()) == "walk", "walk action plays walk")

	boss.net_apply(Vector3.ZERO, 0.0, Vector3(0.0, 0.0, -6.6), 4, 1.0, 1.0)
	await _frames(3)
	_check(String(boss.current_animation()) == "run", "run action plays run")

	boss.net_apply(Vector3.ZERO, 0.0, Vector3.ZERO, 5, 0.95, 0.8)
	_check(String(boss.current_animation()) == "swipe", "swipe windup plays swipe")
	await _frames(4)
	var swipe_t := anim.current_animation_position if anim != null else 0.0
	boss.net_apply(Vector3.ZERO, 0.0, Vector3.ZERO, 6, 0.95, 0.8)
	_check(
		anim == null or anim.current_animation_position >= swipe_t,
		"swipe act continues windup clip without resetting"
	)
	await _frames(3)

	boss.net_apply(Vector3.ZERO, 0.0, Vector3.ZERO, 7, 0.9, 0.5)
	_check(String(boss.current_animation()) == "pounce", "pounce windup plays pounce")
	await _frames(4)
	var pounce_t := anim.current_animation_position if anim != null else 0.0
	boss.net_apply(Vector3.ZERO, 0.0, Vector3.ZERO, 8, 0.9, 0.5)
	_check(
		anim == null or anim.current_animation_position >= pounce_t,
		"pounce flight continues windup clip without resetting"
	)
	boss.on_pounce_land()
	await _frames(2)

	boss.net_apply(Vector3.ZERO, 0.0, Vector3.ZERO, 9, 0.8, 0.0)
	_check(String(boss.current_animation()) == "roar", "roar windup plays roar")
	await _frames(4)
	var roar_t := anim.current_animation_position if anim != null else 0.0
	boss.net_apply(Vector3.ZERO, 0.0, Vector3.ZERO, 10, 0.8, 0.0)
	_check(String(boss.current_animation()) == "roar", "roar act plays roar")
	_check(
		anim == null or anim.current_animation_position >= roar_t,
		"roar act continues windup clip without resetting"
	)
	await _frames(2)
	_check(
		arena.find_child("BigCatShockwave", true, false) != null,
		"yowl spawns BigCatShockwave effect"
	)

	boss.on_hit(Vector3(0.0, 3.0, -1.5), Vector3.FORWARD, false, false, 0)
	boss.on_hit(Vector3(0.0, 3.65, -2.75), Vector3.FORWARD, true, true, 1)
	boss.on_barrier_smash()
	await _frames(3)

	# Light flicker restores exact original energy after duration.
	var flicker := LIGHT_FLICKER.new()
	arena.add_child(flicker)
	await _frames(4)
	flicker.queue_free()
	await _frames(2)
	_check(
		absf(lamp.light_energy - 3.5) < 0.01,
		"light flicker restores original light energy (got %.3f)" % lamp.light_energy
	)

	# Boss HUD health bar.
	var layer := CanvasLayer.new()
	arena.add_child(layer)
	var bar: Control = BOSS_BAR.new()
	layer.add_child(bar)
	bar.call(&"set_boss", "The Big Cat", 0.65, 0.4, true)
	bar.call(&"notify_hit", true)
	await _frames(8)
	_check(bool(bar.call(&"is_showing")), "boss health bar shows while boss is active")
	bar.call(&"set_boss", "The Big Cat", 0.0, 0.0, false)
	await _frames(45)
	_check(not bool(bar.call(&"is_showing")), "boss health bar fades out after death")

	# Boss death spawns collapse burst and disables alive flag.
	boss.net_die()
	await _frames(2)
	_check(not boss.is_alive(), "boss marked dead on net_die")
	_check(arena.find_child("BigCatDeath", true, false) != null, "death spawns BigCatDeath burst")

	_finish()


func _frames(count: int) -> void:
	for _i in range(count):
		await process_frame


func _check(condition: bool, message: String) -> void:
	if not condition:
		_failures.append(message)


func _finish() -> void:
	if _failures.is_empty():
		print("PASS big_cat_test")
		quit(0)
	else:
		for f in _failures:
			printerr("FAIL big_cat_test: ", f)
		quit(1)
