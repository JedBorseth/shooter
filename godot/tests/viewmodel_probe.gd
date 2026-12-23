extends RefCounted
## Plays the first-person view through a scenario and measures it each frame,
## for viewmodel_clip_audit.gd and viewmodel_clip_test.gd: triangles of the
## weapon or the arms that cross the viewmodel's near plane inside the view,
## and how far the wrists bend.

## The viewmodel's vertical field of view at the hip, and the widest screen
## measured (21:9).
const FOV := 55.0
const ASPECT := 21.0 / 9.0

var _tree: SceneTree
var _player: FpsPlayer
var _camera: Camera3D
var _rig: Node3D
var _arms: MeshInstance3D
var _skeleton: Skeleton3D
## Triangle corners by mesh, in the mesh's own space.
var _faces := {}
## The arms' triangles by the bone that carries them, in that bone's space.
var _sleeves := {}
var _worst := {}
var _measuring := false
var _frame := 0


func set_up(tree: SceneTree) -> void:
	_tree = tree
	var main: Node = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	tree.root.add_child(main)
	_player = main.get_node("Player") as FpsPlayer
	_player.camera_motion = true
	_camera = _player.get_node("Camera") as Camera3D
	_rig = _camera.get_node("Viewmodel") as Node3D
	main.get_node("Sentry").set("enabled", false)
	await _sixtieths(30)
	var arms := _rig.find_child("GeneralSkeleton", true, false)
	_skeleton = arms as Skeleton3D
	_arms = _rig.find_child("ArmsFP", true, false) as MeshInstance3D
	_split_arms()
	_skeleton.skeleton_updated.connect(_on_posed)


func draw(weapon: String) -> void:
	release()
	if weapon == "m1911":
		await _tap("weapon_2")
	else:
		_player.give_weapon(weapon)
	await _sixtieths(100)


## Plays `scenario` and returns the worst it saw: `holes` (frames with a
## surface cut open in view), `part` and `at` (the worst such frame),
## `wrist` (degrees, the furthest the right and left bent in view).
func play(scenario: String) -> Dictionary:
	release()
	_player.refill_all_ammo()
	_player.teleport(Vector3(0, 0.05, 20), 0.0)
	_player.set_look(0.0, 0.0)
	await _sixtieths(20)
	_worst = {
		"frames": 0,
		"holes": 0,
		"part": "",
		"cut": 0,
		"at": 0,
		"wrist": [0.0, 0.0],
		"wrist_at": [0, 0]
	}
	_frame = 0
	var words := scenario.split("_")
	if "empty" in words:
		_player.debug_empty_magazine()
	elif "reload" in words:
		await _tap("fire")
		await _sixtieths(60)
	if "crouch" in words:
		await _tap("crouch")
		await _sixtieths(20)
	if "prone" in words or "crawl" in words:
		_measuring = true
		await _tap("prone")
		await _sixtieths(50)
	if "ads" in words:
		_measuring = true
		Input.action_press("aim")
		await _sixtieths(25)
	_measuring = true
	if "crawl" in words or "move" in words or "slide" in words:
		Input.action_press("move_forward")
	if "climb" in words:
		await _climb()
	if "slide" in words:
		await _tap("sprint")
		await _sixtieths(40)
		await _tap("crouch")
	if "reload" in words:
		await _tap("reload")
	var guard := 0
	while guard < 30 or ("reload" in words and _player.is_reloading() and guard < 90):
		guard += 1
		if "jump" in words and guard % 7 == 1:
			await _tap("jump")
		await _sixtieths(4)
	_measuring = false
	release()
	if "crouch" in words or "slide" in words:
		await _tap("crouch")
	if "prone" in words or "crawl" in words:
		await _tap("prone")
	await _sixtieths(50)
	return _worst


## Walks into a wall 1.2 m tall and climbs it.
func _climb() -> void:
	var wall := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(4.0, 1.2, 3.0)
	shape.shape = box
	wall.add_child(shape)
	_tree.root.add_child(wall)
	wall.global_position = _player.global_position + Vector3(0, 0.55, -3.5)
	Input.action_press("move_forward")
	await _sixtieths(24)
	await _tap("jump")
	await _sixtieths(60)
	wall.queue_free()


func release() -> void:
	for action in ["fire", "aim", "move_forward", "sprint", "jump", "reload"]:
		Input.action_release(action)


static func describe(worst: Dictionary) -> String:
	return (
		"%3d/%3d frames cut open%s, wrists right %3.0f (f%d) left %3.0f (f%d)"
		% [
			worst.holes,
			worst.frames,
			" (%s, %d triangles, f%d)" % [worst.part, worst.cut, worst.at] if worst.holes else "",
			worst.wrist[0],
			worst.wrist_at[0],
			worst.wrist[1],
			worst.wrist_at[1]
		]
	)


## Sorts the arms' triangles by the bone that carries most of each, so a pose
## is a handful of moves instead of a skinned mesh.
func _split_arms() -> void:
	var binds := {}
	for i in _arms.skin.get_bind_count():
		var bone := _arms.skin.get_bind_bone(i)
		if bone < 0:
			bone = _skeleton.find_bone(_arms.skin.get_bind_name(i))
		binds[i] = [bone, _arms.skin.get_bind_pose(i)]
	for surface in _arms.mesh.get_surface_count():
		var arrays := _arms.mesh.surface_get_arrays(surface)
		var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
		var bones: PackedInt32Array = arrays[Mesh.ARRAY_BONES]
		var weights: PackedFloat32Array = arrays[Mesh.ARRAY_WEIGHTS]
		var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
		var per := bones.size() / vertices.size()
		for t in range(0, indices.size(), 3):
			var at := indices[t] * per
			var most := 0
			for k in per:
				if weights[at + k] > weights[at + most]:
					most = k
			var bind: Array = binds[bones[at + most]]
			var faces: PackedVector3Array = _sleeves.get(bind[0], PackedVector3Array())
			for corner in 3:
				faces.append(bind[1] * vertices[indices[t + corner]])
			_sleeves[bind[0]] = faces


## Every pose the arms take, once the hands are on the weapon.
func _on_posed() -> void:
	if not _measuring:
		return
	_frame += 1
	_bend(0, "Right")
	_bend(1, "Left")
	# Every third frame is enough for the surfaces: 20 a second.
	if _frame % 3 != 0:
		return
	_worst.frames += 1
	var near: float = _rig.near_plane()
	var cut := 0
	var part := ""
	var to_camera := _camera.global_transform.affine_inverse()
	for view in _rig.get_children():
		if not (view is WeaponView and view.visible):
			continue
		for node: MeshInstance3D in view.find_children("*", "MeshInstance3D", true, false):
			if not node.is_visible_in_tree() or node.name.begins_with("Flash"):
				continue
			var n := _cut(node.mesh, to_camera * node.global_transform, near)
			if n > 0:
				part += "%s " % node.name
				cut += n
	if _arms.is_visible_in_tree():
		var n := 0
		for bone: int in _sleeves:
			var pose := _skeleton.global_transform * _skeleton.get_bone_global_pose(bone)
			# Nothing on a bone reaches further from it than a forearm.
			if (to_camera * pose.origin).length() < 0.45:
				n += _cut_faces(_sleeves[bone], to_camera * pose, near)
		if n > 0:
			part += "arms "
			cut += n
	if cut > 0:
		_worst.holes += 1
		if cut > _worst.cut:
			_worst.cut = cut
			_worst.part = part.strip_edges()
			_worst.at = _frame


## The angle between the forearm and the hand, while the wrist is on screen.
func _bend(side: int, prefix: String) -> void:
	var pose := func(bone: String) -> Transform3D:
		return _skeleton.get_bone_global_pose(_skeleton.find_bone(prefix + bone))
	var elbow: Transform3D = pose.call("LowerArm")
	var hand: Transform3D = pose.call("Hand")
	var to_eye := _camera.global_transform.affine_inverse() * _skeleton.global_transform
	var wrist := to_eye * hand.origin
	var tall := -wrist.z * tan(deg_to_rad(FOV * 0.5))
	if wrist.z > 0.0 or absf(wrist.y) > tall or absf(wrist.x) > tall * ASPECT:
		return
	var forearm := (hand.origin - elbow.origin).normalized()
	var bend := rad_to_deg(forearm.angle_to(hand.basis.y.normalized()))
	if bend > _worst.wrist[side]:
		_worst.wrist[side] = bend
		_worst.wrist_at[side] = _frame


func _cut(mesh: Mesh, to_eye: Transform3D, near: float) -> int:
	if mesh == null:
		return 0
	# Most parts are nowhere near the eye.
	var box := to_eye * mesh.get_aabb()
	var half := near * tan(deg_to_rad(FOV * 0.5))
	var window := AABB(
		Vector3(-half * ASPECT, -half, -near - 1e-4), Vector3(half * ASPECT, half, 1e-4) * 2.0
	)
	if not box.intersects(window):
		return 0
	if not _faces.has(mesh):
		_faces[mesh] = mesh.get_faces()
	return _cut_faces(_faces[mesh], to_eye, near)


## How many triangles cross the near plane inside the view.
func _cut_faces(faces: PackedVector3Array, to_eye: Transform3D, near: float) -> int:
	var half := near * tan(deg_to_rad(FOV * 0.5))
	var wide := half * ASPECT
	var points := to_eye * faces
	var count := 0
	for i in range(0, points.size(), 3):
		var a := points[i]
		# Far more triangles are out of reach than not.
		if a.z < -near - 0.06 or a.z > 0.06:
			continue
		var b := points[i + 1]
		var c := points[i + 2]
		var over := int(a.z > -near) + int(b.z > -near) + int(c.z > -near)
		if over == 0 or over == 3:
			continue
		var ends: Array[Vector2] = []
		for edge: Array in [[a, b], [b, c], [c, a]]:
			var p: Vector3 = edge[0]
			var q: Vector3 = edge[1]
			if (p.z > -near) != (q.z > -near):
				var at := p.lerp(q, (-near - p.z) / (q.z - p.z))
				ends.append(Vector2(at.x, at.y))
		if _crosses(ends[0], ends[1], wide, half):
			count += 1
	return count


## Whether the segment from `p` to `q` meets the rectangle `wide` by `half`
## (half extents) about the middle of the view.
func _crosses(p: Vector2, q: Vector2, wide: float, half: float) -> bool:
	var t0 := 0.0
	var t1 := 1.0
	var d := q - p
	for axis in 2:
		var limit := wide if axis == 0 else half
		if absf(d[axis]) < 1e-9:
			if absf(p[axis]) > limit:
				return false
			continue
		var enter := (-limit - p[axis]) / d[axis]
		var leave := (limit - p[axis]) / d[axis]
		t0 = maxf(t0, minf(enter, leave))
		t1 = minf(t1, maxf(enter, leave))
	return t0 <= t1


func _tap(action: String) -> void:
	Input.action_press(action)
	await _sixtieths(2)
	Input.action_release(action)


func _sixtieths(count: int) -> void:
	for i in count * Engine.physics_ticks_per_second / 60:
		await _tree.physics_frame
