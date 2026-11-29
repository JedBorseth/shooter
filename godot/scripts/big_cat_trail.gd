extends MeshInstance3D
## Lightweight world-space ribbon trail for The Big Cat's glowing icy-blue eyes
## (`eye_L`/`eye_R`) and paw swipe arcs (`paw_FL`/`paw_FR`).
##
## Samples its parent socket's world position into a tiny ring buffer and builds
## a camera-facing triangle strip via `ImmediateMesh` (about 24 triangles),
## hiding itself when empty so idle trails cost nothing.

@export var trail_color := Color(0.38, 0.86, 1.0, 0.85)
@export var energy := 2.4
@export var width := 0.1
@export var lifetime := 0.28
@export var max_points := 14
@export var min_step := 0.04
@export var emitting := true

var _mesh: ImmediateMesh
var _material: StandardMaterial3D
## Each entry: [position: Vector3, age: float].
var _points: Array = []


func _ready() -> void:
	top_level = true
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_mesh = ImmediateMesh.new()
	mesh = _mesh
	_material = StandardMaterial3D.new()
	_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_material.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_material.cull_mode = BaseMaterial3D.CULL_DISABLED
	_material.no_depth_test = false
	_material.vertex_color_use_as_albedo = true
	material_override = _material


func clear_trail() -> void:
	_points.clear()
	if _mesh != null:
		_mesh.clear_surfaces()
	visible = false


func _process(delta: float) -> void:
	var dt := delta
	var i := _points.size() - 1
	while i >= 0:
		var entry: Array = _points[i]
		entry[1] = float(entry[1]) + dt
		if float(entry[1]) >= lifetime:
			_points.remove_at(i)
		i -= 1

	var parent := get_parent() as Node3D
	if emitting and parent != null and parent.is_inside_tree():
		var pos := parent.global_position
		if _points.is_empty() or pos.distance_to(_points[0][0] as Vector3) >= min_step:
			_points.push_front([pos, 0.0])
			while _points.size() > max_points:
				_points.pop_back()

	_rebuild()


func _rebuild() -> void:
	if _mesh == null:
		return
	_mesh.clear_surfaces()
	if _points.size() < 2:
		visible = false
		return
	visible = true
	var camera := get_viewport().get_camera_3d() if get_viewport() != null else null
	var cam_pos := camera.global_position if camera != null else Vector3(0.0, 2.0, 5.0)
	_mesh.surface_begin(Mesh.PRIMITIVE_TRIANGLE_STRIP)
	var count := _points.size()
	for idx in range(count):
		var pos: Vector3 = _points[idx][0]
		var age: float = _points[idx][1]
		var life := clampf(1.0 - age / maxf(lifetime, 0.01), 0.0, 1.0)
		var prev_pos: Vector3 = _points[maxi(idx - 1, 0)][0]
		var next_pos: Vector3 = _points[mini(idx + 1, count - 1)][0]
		var tangent := (prev_pos - next_pos).normalized()
		if tangent.length_squared() < 1e-4:
			tangent = Vector3.UP
		var to_cam := (cam_pos - pos).normalized()
		var side := tangent.cross(to_cam)
		if side.length_squared() < 1e-4:
			side = Vector3.RIGHT
		else:
			side = side.normalized()
		var half := width * 0.5 * life
		var col := Color(
			trail_color.r * energy * life,
			trail_color.g * energy * life,
			trail_color.b * energy * life,
			trail_color.a * life * life
		)
		_mesh.surface_set_color(col)
		_mesh.surface_add_vertex(pos - side * half)
		_mesh.surface_set_color(col)
		_mesh.surface_add_vertex(pos + side * half)
	_mesh.surface_end()
