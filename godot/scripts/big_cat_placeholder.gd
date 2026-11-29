extends Node3D
## Temporary placeholder rig for The Big Cat boss until Codex's Blender glTF
## (`res://assets/characters/big_cat/big_cat.glb`) merges.
##
## Exposes the exact same socket nodes (`head`, `eye_L`, `eye_R`, `paw_FL`,
## `paw_FR`) and `AnimationPlayer` clip names (`idle`, `walk`, `run`, `swipe`,
## `pounce`, `roar`, `hit`, `death`) so `BigCat` (`rust/game/src/big_cat.rs`)
## switches seamlessly to the final glb the moment it exists.

const CREAM := Color(0.84, 0.80, 0.74)
const LYNX_POINT := Color(0.36, 0.34, 0.33)
const EYE_ICE := Color(0.45, 0.88, 1.0)


func _ready() -> void:
	_build_body()
	_build_animations()


func _build_body() -> void:
	var cream_mat := StandardMaterial3D.new()
	cream_mat.albedo_color = CREAM
	cream_mat.roughness = 0.92
	var point_mat := StandardMaterial3D.new()
	point_mat.albedo_color = LYNX_POINT
	point_mat.roughness = 0.9
	var eye_mat := StandardMaterial3D.new()
	eye_mat.albedo_color = EYE_ICE
	eye_mat.emission_enabled = true
	eye_mat.emission = EYE_ICE
	eye_mat.emission_energy_multiplier = 3.2

	var body := Node3D.new()
	body.name = "BodyPivot"
	body.position = Vector3(0.0, 2.95, 0.0)
	add_child(body)

	var torso := _capsule(1.12, 4.8, cream_mat)
	torso.name = "Torso"
	torso.rotation.x = PI * 0.5
	body.add_child(torso)

	var ruff := _sphere(1.22, cream_mat)
	ruff.name = "Ruff"
	ruff.position = Vector3(0.0, 0.2, -1.7)
	body.add_child(ruff)

	var tail := _capsule(0.24, 3.2, point_mat)
	tail.name = "Tail"
	tail.position = Vector3(0.0, 0.5, 3.3)
	tail.rotation.x = deg_to_rad(55.0)
	body.add_child(tail)

	# Head weak spot socket (~3.65 m high, 2.75 m forward along -Z).
	var head := Node3D.new()
	head.name = "head"
	head.position = Vector3(0.0, 0.7, -2.75)
	body.add_child(head)

	var weak_spot := Node3D.new()
	weak_spot.name = "weak_spot"
	weak_spot.position = Vector3(0.0, 0.25, -0.58)
	head.add_child(weak_spot)

	var skull := _sphere(0.72, cream_mat)
	skull.name = "Skull"
	head.add_child(skull)

	var muzzle := _box(Vector3(0.72, 0.52, 0.7), point_mat)
	muzzle.name = "Muzzle"
	muzzle.position = Vector3(0.0, -0.18, -0.55)
	head.add_child(muzzle)

	for side: float in [-1.0, 1.0]:
		var ear := _prism(Vector3(0.36, 0.55, 0.25), point_mat)
		ear.name = "EarL" if side < 0.0 else "EarR"
		ear.position = Vector3(side * 0.44, 0.72, 0.08)
		ear.rotation.z = -side * 0.22
		head.add_child(ear)

		var eye_socket := Node3D.new()
		eye_socket.name = "eye_L" if side < 0.0 else "eye_R"
		eye_socket.position = Vector3(side * 0.28, 0.14, -0.66)
		head.add_child(eye_socket)
		var eye_mesh := _sphere(0.11, eye_mat)
		eye_mesh.name = "EyeMesh"
		eye_socket.add_child(eye_mesh)

	# Four legs with front paw sockets.
	var legs := [
		["LegFL", Vector3(-0.85, 2.65, -1.65), true, "paw_FL"],
		["LegFR", Vector3(0.85, 2.65, -1.65), true, "paw_FR"],
		["LegHL", Vector3(-0.90, 2.55, 1.95), false, ""],
		["LegHR", Vector3(0.90, 2.55, 1.95), false, ""],
	]
	for spec: Array in legs:
		var leg := Node3D.new()
		leg.name = String(spec[0])
		leg.position = spec[1] as Vector3
		add_child(leg)
		var upper := _capsule(0.42, 1.55, cream_mat)
		upper.position = Vector3(0.0, -0.75, 0.0)
		leg.add_child(upper)
		var lower := _capsule(0.33, 1.45, point_mat)
		lower.position = Vector3(0.0, -1.9, 0.0)
		leg.add_child(lower)
		var paw_name := String(spec[3])
		if paw_name != "":
			var paw := Node3D.new()
			paw.name = paw_name
			paw.position = Vector3(0.0, -2.45, -0.25)
			leg.add_child(paw)
			var paw_mesh := _box(Vector3(0.68, 0.34, 0.85), point_mat)
			paw.add_child(paw_mesh)


func _build_animations() -> void:
	var player := AnimationPlayer.new()
	player.name = "AnimationPlayer"
	add_child(player)
	var lib := AnimationLibrary.new()
	lib.add_animation(&"idle", _make_idle())
	lib.add_animation(&"walk", _make_gait(1.2, 0.35, 0.08))
	lib.add_animation(&"run", _make_gait(0.8, 0.65, 0.18))
	lib.add_animation(&"swipe", _make_swipe())
	lib.add_animation(&"pounce", _make_pounce())
	lib.add_animation(&"roar", _make_roar())
	lib.add_animation(&"hit", _make_hit())
	lib.add_animation(&"death", _make_death())
	player.add_animation_library(&"", lib)


func _make_idle() -> Animation:
	var a := Animation.new()
	a.length = 3.2
	a.loop_mode = Animation.LOOP_LINEAR
	_pos_track(
		a,
		^"BodyPivot:position",
		[
			[0.0, Vector3(0.0, 2.95, 0.0)],
			[1.6, Vector3(0.0, 3.04, 0.0)],
			[3.2, Vector3(0.0, 2.95, 0.0)],
		]
	)
	return a


func _make_gait(length: float, swing: float, bob: float) -> Animation:
	var a := Animation.new()
	a.length = length
	a.loop_mode = Animation.LOOP_LINEAR
	var half := length * 0.5
	_pos_track(
		a,
		^"BodyPivot:position",
		[
			[0.0, Vector3(0.0, 2.95, 0.0)],
			[half * 0.5, Vector3(0.0, 2.95 + bob, 0.0)],
			[half, Vector3(0.0, 2.95, 0.0)],
			[half * 1.5, Vector3(0.0, 2.95 + bob, 0.0)],
			[length, Vector3(0.0, 2.95, 0.0)],
		]
	)
	_rot_x_track(a, ^"LegFL:rotation:x", [[0.0, swing], [half, -swing], [length, swing]])
	_rot_x_track(a, ^"LegFR:rotation:x", [[0.0, -swing], [half, swing], [length, -swing]])
	_rot_x_track(a, ^"LegHL:rotation:x", [[0.0, -swing], [half, swing], [length, -swing]])
	_rot_x_track(a, ^"LegHR:rotation:x", [[0.0, swing], [half, -swing], [length, swing]])
	return a


func _make_swipe() -> Animation:
	var a := Animation.new()
	a.length = 1.55
	_rot_x_track(a, ^"LegFL:rotation:x", [[0.0, 0.0], [0.7, -1.35], [0.95, 0.95], [1.55, 0.0]])
	_pos_track(
		a,
		^"BodyPivot:position",
		[
			[0.0, Vector3(0.0, 2.95, 0.0)],
			[0.7, Vector3(0.0, 3.35, 0.3)],
			[0.95, Vector3(0.0, 2.85, -0.35)],
			[1.55, Vector3(0.0, 2.95, 0.0)],
		]
	)
	return a


func _make_pounce() -> Animation:
	var a := Animation.new()
	a.length = 2.9
	_pos_track(
		a,
		^"BodyPivot:position",
		[
			[0.0, Vector3(0.0, 2.95, 0.0)],
			[1.1, Vector3(0.0, 2.1, 0.45)],
			[1.9, Vector3(0.0, 3.2, -0.4)],
			[2.9, Vector3(0.0, 2.95, 0.0)],
		]
	)
	_rot_x_track(a, ^"BodyPivot:rotation:x", [[0.0, 0.0], [1.1, 0.22], [1.9, -0.25], [2.9, 0.0]])
	return a


func _make_roar() -> Animation:
	var a := Animation.new()
	a.length = 2.6
	_pos_track(
		a,
		^"BodyPivot:position",
		[
			[0.0, Vector3(0.0, 2.95, 0.0)],
			[0.8, Vector3(0.0, 3.45, 0.25)],
			[2.2, Vector3(0.0, 3.35, 0.1)],
			[2.6, Vector3(0.0, 2.95, 0.0)],
		]
	)
	_rot_x_track(a, ^"BodyPivot:rotation:x", [[0.0, 0.0], [0.8, 0.28], [2.2, 0.18], [2.6, 0.0]])
	return a


func _make_hit() -> Animation:
	var a := Animation.new()
	a.length = 0.5
	_pos_track(
		a,
		^"BodyPivot:position",
		[
			[0.0, Vector3(0.0, 2.95, 0.0)],
			[0.14, Vector3(0.0, 2.75, 0.45)],
			[0.5, Vector3(0.0, 2.95, 0.0)],
		]
	)
	return a


func _make_death() -> Animation:
	var a := Animation.new()
	a.length = 4.0
	_pos_track(
		a,
		^"BodyPivot:position",
		[
			[0.0, Vector3(0.0, 2.95, 0.0)],
			[1.6, Vector3(0.0, 1.05, 0.3)],
			[4.0, Vector3(0.0, 0.9, 0.3)],
		]
	)
	_rot_z_track(a, ^"BodyPivot:rotation:z", [[0.0, 0.0], [1.6, 1.35], [4.0, 1.48]])
	return a


func _pos_track(anim: Animation, path: NodePath, keys: Array) -> void:
	var track := anim.add_track(Animation.TYPE_VALUE)
	anim.track_set_path(track, path)
	for pair: Array in keys:
		anim.track_insert_key(track, float(pair[0]), pair[1])


func _rot_x_track(anim: Animation, path: NodePath, keys: Array) -> void:
	var track := anim.add_track(Animation.TYPE_VALUE)
	anim.track_set_path(track, path)
	for pair: Array in keys:
		anim.track_insert_key(track, float(pair[0]), float(pair[1]))


func _rot_z_track(anim: Animation, path: NodePath, keys: Array) -> void:
	_rot_x_track(anim, path, keys)


func _capsule(radius: float, height: float, mat: Material) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var shape := CapsuleMesh.new()
	shape.radius = radius
	shape.height = height
	shape.material = mat
	m.mesh = shape
	return m


func _sphere(radius: float, mat: Material) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var shape := SphereMesh.new()
	shape.radius = radius
	shape.height = radius * 2.0
	shape.material = mat
	m.mesh = shape
	return m


func _box(box_size: Vector3, mat: Material) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var shape := BoxMesh.new()
	shape.size = box_size
	shape.material = mat
	m.mesh = shape
	return m


func _prism(prism_size: Vector3, mat: Material) -> MeshInstance3D:
	var m := MeshInstance3D.new()
	var shape := PrismMesh.new()
	shape.size = prism_size
	shape.material = mat
	m.mesh = shape
	return m
