@tool
extends RefCounted
## Dresses a map by eye in the editor: puts library props, plants and decals
## into an area's own scene (scenes/<map>/dressing_<area>.tscn), dropped onto
## what is under them or set against the wall in front of them. The generated
## map (tools/build_breakwater.py) instances every one of those scenes and never
## writes them. Run from tools/map_edit.py or the editor bridge:
##
##   var d = load("res://tools/dress.gd").new("street")
##   d.put("wooden_barrel", -12.4, 25.1, 30)           # on the ground at x, z, turned 30 degrees
##   d.wall("wall_hose", Vector3(-9, 1.2, 26), 0)      # from here, look north; fix it to the wall it hits
##   d.decal("runoff_brown", Vector3(-9, 3, 26), 0, 1.4)  # the same for a decal, 1.4 m wide
##   d.save()
##
## Headings are compass degrees as in godot_render_view: 0 = north (-Z), 90 =
## east (+X). Dressing is only seen: whatever a player could walk into needs a
## `blocker` in the area's own module (tools/harbour/).

const CATALOG := "res://assets/props/catalog.json"
const DECALS := "res://assets/textures/decals/"

static var _props: Dictionary = {}
static var _triangles: Dictionary = {}

var area: String
var root: Node3D
var map: Node3D
var _path: String


func _init(p_area: String) -> void:
	area = p_area
	map = EditorInterface.get_edited_scene_root() as Node3D
	assert(map != null, "Open the map's scene first")
	_path = "res://scenes/%s/dressing_%s.tscn" % [String(map.name).to_lower(), area]
	var holder := map.get_node_or_null("Dressing") as Node3D
	if holder == null:
		holder = Node3D.new()
		holder.name = "Dressing"
		map.add_child(holder)
	root = holder.get_node_or_null(area.to_pascal_case()) as Node3D
	if root == null:
		if ResourceLoader.exists(_path):
			root = (load(_path) as PackedScene).instantiate() as Node3D
		else:
			root = Node3D.new()
		root.name = area.to_pascal_case()
		holder.add_child(root)


## Every prop's name -> catalog entry.
static func props() -> Dictionary:
	if _props.is_empty():
		var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(CATALOG))
		_props = data["props"]
	return _props


static func facing(heading: float) -> Vector3:
	var h := deg_to_rad(heading)
	return Vector3(sin(h), 0.0, -cos(h))


## Puts `prop` at x, z on the first surface under `from_y` (the ground; pass a
## height just over a table, a deck or an upper floor to stand it there), its
## front (+Z) toward `heading`. `tilt` lays it to the slope under it (a crater's
## side). Options: scale, tint (nothing), sink (metres into the surface), pitch
## and roll in degrees, name.
func put(prop: String, x: float, z: float, heading := 180.0, from_y := 2.0, opts := {}) -> Node3D:
	var hit := ray(Vector3(x, from_y, z), Vector3.DOWN, from_y + 4.0)
	if hit.is_empty():
		push_warning("dress: nothing under %s at %.2f, %.2f" % [prop, x, z])
		return null
	var node := at(prop, hit["position"] - Vector3.UP * float(opts.get("sink", 0.0)), heading, opts)
	if node != null and opts.get("tilt", false):
		var n: Vector3 = hit["normal"]
		if n.dot(Vector3.UP) < 0.9999:
			node.basis = Basis(Quaternion(Vector3.UP, n)) * node.basis
	return node


## Fixes `prop` to the wall that `from`, looking along `heading`, looks at: its
## back (-Z, as wall props are built) on the wall, `out` metres off it.
func wall(prop: String, from: Vector3, heading: float, opts := {}) -> Node3D:
	var hit := ray(from, facing(heading), 12.0)
	if hit.is_empty():
		push_warning("dress: no wall in front of %s from %s" % [prop, from])
		return null
	var n: Vector3 = hit["normal"]
	return at(prop, hit["position"] + n * float(opts.get("out", 0.0)), rad_to_deg(atan2(n.x, -n.z)), opts)


## Puts `prop` exactly at `position`, its front (+Z) toward `heading`.
func at(prop: String, position: Vector3, heading := 180.0, opts := {}) -> Node3D:
	if not props().has(prop):
		push_error("dress: no prop named %s" % prop)
		return null
	var node := (load(props()[prop]["path"]) as PackedScene).instantiate() as Node3D
	node.name = opts.get("name", prop)
	root.add_child(node, true)
	node.owner = root
	node.position = position
	node.rotation = Vector3(deg_to_rad(opts.get("pitch", 0.0)), PI - deg_to_rad(heading), deg_to_rad(opts.get("roll", 0.0)))
	node.scale = Vector3.ONE * float(opts.get("scale", 1.0))
	return node


## Projects a decal onto the surface `from` looks at along `heading` (or down,
## with heading null): `width` metres across, its height from the picture's
## shape unless `height` is given. Options: height, spin (degrees), alpha, tint,
## depth.
func decal(texture: String, from: Vector3, heading: Variant, width: float, opts := {}) -> Decal:
	var dir := Vector3.DOWN if heading == null else facing(heading)
	var hit := ray(from, dir, 12.0)
	if hit.is_empty():
		push_warning("dress: nothing for the decal %s from %s" % [texture, from])
		return null
	var albedo := load(DECALS + texture + "_albedo.png") as Texture2D
	if albedo == null:
		push_error("dress: no decal named %s" % texture)
		return null
	var node := Decal.new()
	node.name = opts.get("name", texture)
	root.add_child(node, true)
	node.owner = root
	var height: float = opts.get("height", width * albedo.get_height() / albedo.get_width())
	var n: Vector3 = hit["normal"]
	node.size = Vector3(width, opts.get("depth", 0.25), height)
	node.texture_albedo = albedo
	for slot: Array in [["normal", Decal.TEXTURE_NORMAL], ["orm", Decal.TEXTURE_ORM]]:
		var path := DECALS + texture + "_%s.png" % slot[0]
		if ResourceLoader.exists(path):
			node.set_texture(slot[1], load(path))
	# A decal projects down its own -Y; its picture's top is toward -Z.
	var up := Vector3.UP if absf(n.y) < 0.9 else Vector3.FORWARD
	var x := up.cross(n).normalized()
	node.basis = Basis(x, n, x.cross(n)) * Basis(Vector3.UP, deg_to_rad(opts.get("spin", 0.0)))
	node.position = hit["position"]
	var tint: Color = opts.get("tint", Color.WHITE)
	node.modulate = Color(tint.r, tint.g, tint.b, opts.get("alpha", 1.0))
	node.normal_fade = 0.4
	node.cull_mask = 1
	node.distance_fade_enabled = true
	node.distance_fade_begin = opts.get("fade", 28.0)
	node.distance_fade_length = 6.0
	return node


## The nearest surface of the map along a ray: {position, normal, node}, or
## empty. Dressing of every area counts, so things can stand on things.
func ray(from: Vector3, dir: Vector3, reach := 50.0) -> Dictionary:
	var to := from + dir.normalized() * reach
	var best := {}
	var nearest := reach
	for node: Node in map.find_children("*", "MeshInstance3D", true, false):
		var mesh := node as MeshInstance3D
		if String(mesh.name).ends_with("_shadow") or String(mesh.name).ends_with("_stain") or mesh.mesh == null:
			continue
		var inverse := mesh.global_transform.affine_inverse()
		var a := inverse * from
		var b := inverse * to
		if not mesh.get_aabb().grow(0.01).intersects_segment(a, b):
			continue
		var key := mesh.mesh.get_instance_id()
		if not _triangles.has(key):
			_triangles[key] = mesh.mesh.generate_triangle_mesh()
		var hit: Dictionary = (_triangles[key] as TriangleMesh).intersect_segment(a, b)
		if hit.is_empty():
			continue
		var point: Vector3 = mesh.global_transform * (hit["position"] as Vector3)
		var distance := from.distance_to(point)
		if distance < nearest:
			nearest = distance
			var normal := (inverse.basis.transposed() * (hit["normal"] as Vector3)).normalized()
			best = {"position": point, "normal": normal if normal.dot(dir) < 0.0 else -normal, "node": mesh}
	return best


## Removes the area's nodes whose names match `pattern` (`barrel*`).
func remove(pattern: String) -> int:
	var count := 0
	for child in root.get_children():
		if String(child.name).match(pattern):
			root.remove_child(child)
			child.queue_free()
			count += 1
	return count


## Name and place of everything in the area within `radius` of x, z.
func near(x: float, z: float, radius := 3.0) -> Array:
	var out := []
	for child: Node3D in root.get_children():
		if Vector2(child.position.x - x, child.position.z - z).length() <= radius:
			out.append("%s (%.2f, %.2f, %.2f)" % [child.name, child.position.x, child.position.y, child.position.z])
	return out


## Writes the area's scene.
func save() -> String:
	DirAccess.make_dir_recursive_absolute(_path.get_base_dir())
	root.scene_file_path = ""
	root.owner = null
	var packed := PackedScene.new()
	var error := packed.pack(root)
	if error == OK:
		error = ResourceSaver.save(packed, _path)
	return "%s: %d nodes, %s" % [_path, root.get_child_count(), error_string(error)]
