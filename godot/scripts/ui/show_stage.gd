class_name ShowStage
extends TextureRect
## A small lit 3D set of its own, drawn as a picture in a menu: the soldier on
## the title page, the weapon in Create-a-Class, the winners' line-up. It has
## its own world, so nothing of a map or a match is in it.
##
## Size it like any control. It draws at the screen's own pixels, stops
## drawing while hidden (keeping its last picture), and draws a fixed set only
## when asked (`still`, `refresh`).

const SOLDIER := "res://scenes/characters/soldier.tscn"
const WEAPON := "res://scenes/weapons/%s_view.tscn"
## The weapons whose scene is not named after their key.
const WEAPON_FILES := {"m1911": "pistol"}
## No picture is drawn wider than this: a menu's set needs no more.
const MOST_PIXELS := 2560.0

## Draws once per `refresh` instead of every frame.
var still := false:
	set(value):
		still = value
		_choose_updates()

var viewport: SubViewport
var world: Node3D
var camera: Camera3D
var environment: Environment


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_SCALE
	viewport = SubViewport.new()
	viewport.name = "View"
	viewport.own_world_3d = true
	viewport.msaa_3d = Viewport.MSAA_4X
	viewport.positional_shadow_atlas_size = 2048
	viewport.audio_listener_enable_3d = false
	viewport.gui_disable_input = true
	add_child(viewport)
	world = Node3D.new()
	world.name = "Set"
	viewport.add_child(world)
	environment = Environment.new()
	environment.background_mode = Environment.BG_COLOR
	environment.background_color = Color(0.012, 0.015, 0.02)
	environment.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	environment.ambient_light_color = Color(0.5, 0.6, 0.75)
	environment.ambient_light_energy = 0.12
	environment.tonemap_mode = Environment.TONE_MAPPER_AGX
	var holder := WorldEnvironment.new()
	holder.environment = environment
	world.add_child(holder)
	camera = Camera3D.new()
	camera.near = 0.02
	camera.far = 60.0
	world.add_child(camera)


func _ready() -> void:
	texture = viewport.get_texture()
	resized.connect(_fit)
	visibility_changed.connect(_choose_updates)
	get_viewport().size_changed.connect(_fit)
	_fit()
	_choose_updates()


## Draws the set again, for a `still` one.
func refresh() -> void:
	if still and is_visible_in_tree():
		viewport.render_target_update_mode = SubViewport.UPDATE_ONCE


## A spotlight at `from` aimed at `to`.
func spot(
	from: Vector3, to: Vector3, colour: Color, energy: float, angle := 40.0, shadow := false
) -> SpotLight3D:
	var light := SpotLight3D.new()
	light.light_color = colour
	light.light_energy = energy
	light.spot_range = from.distance_to(to) * 2.5
	light.spot_angle = angle
	light.spot_attenuation = 1.0
	light.light_size = 0.25
	light.shadow_enabled = shadow
	light.shadow_blur = 1.6
	world.add_child(light)
	light.look_at_from_position(from, to)
	return light


## A soldier of `team` (0 ours, 1 theirs) standing at `at`, or null when the
## model is missing. `drive` it to pose it.
func soldier(team: int, at := Vector3.ZERO) -> SoldierRig:
	var scene := load(SOLDIER) as PackedScene
	if scene == null:
		return null
	var rig := scene.instantiate() as SoldierRig
	world.add_child(rig)
	rig.position = at
	rig.set_team_index(team)
	return rig


## Where weapon `key`'s scene is.
static func weapon_path(key: String) -> String:
	return WEAPON % WEAPON_FILES.get(key, key)


## Weapon `key`'s model, the large part of its scene: read this one in the
## background (`load_threaded_request`), and the scene is quick to load after.
## The whole scene is not read on a thread, because Godot 4.7 leaks an object
## for each ShaderMaterial read on one (the muzzle flash's).
static func weapon_model(key: String) -> String:
	var file: String = WEAPON_FILES.get(key, key)
	return "res://assets/weapons/%s/%s.glb" % [file, file]


## Weapon `key` as it is built, every part modelled, with `attachments` fitted;
## or null.
static func weapon(parent: Node3D, key: String, attachments: Array = []) -> Node3D:
	var path := weapon_path(key)
	if not ResourceLoader.exists(path):
		return null
	var view := (load(path) as PackedScene).instantiate() as Node3D
	# The standard materials: the first-person ones carry their own projection.
	view.set(&"world_model", true)
	parent.add_child(view)
	if not attachments.is_empty():
		view.call(&"apply_attachment", "+".join(PackedStringArray(attachments)))
	_show_parts(view)
	put_out_dot(view)
	return view


## Takes the lit dot out of a red dot sight on `view`: it is drawn for the eye
## behind it, and from the side it floats off the gun.
static func put_out_dot(view: Node) -> void:
	for sight: MeshInstance3D in view.find_children("SightMesh", "MeshInstance3D", true, false):
		for i in sight.mesh.get_surface_count() if sight.mesh != null else 0:
			var look := sight.mesh.surface_get_material(i) as ShaderMaterial
			if look == null or not look.shader.resource_path.ends_with("sight_dot.gdshader"):
				continue
			var clear := StandardMaterial3D.new()
			clear.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			clear.albedo_color = Color.TRANSPARENT
			sight.set_surface_override_material(i, clear)


## The box round everything of `node` that shows, in its parent's space.
static func bounds(node: Node3D) -> AABB:
	var box := AABB()
	var first := true
	for mesh: MeshInstance3D in node.find_children("*", "MeshInstance3D", true, false):
		if not mesh.is_visible_in_tree() or mesh.mesh == null or mesh.get_parent().name == "Muzzle":
			continue
		var part := mesh.global_transform * mesh.get_aabb()
		box = part if first else box.merge(part)
		first = false
	return box


## The parts in place of the one merged model soldiers carry.
static func _show_parts(view: Node3D) -> void:
	var mesh := view.get_node_or_null("Model/Mesh")
	if mesh == null or not mesh.has_node("World"):
		return
	for part: Node in mesh.get_children():
		if part is Node3D and part.name != "OpticRail":
			(part as Node3D).visible = (
				part.name not in ["World", "WorldBody", "WorldMagazine", "MagazineSpare"]
			)


func _choose_updates() -> void:
	if viewport == null:
		return
	if not is_visible_in_tree():
		viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	elif still:
		viewport.render_target_update_mode = SubViewport.UPDATE_ONCE
	else:
		viewport.render_target_update_mode = SubViewport.UPDATE_ALWAYS


func _fit() -> void:
	if not is_inside_tree():
		return
	var scale_to := get_viewport().get_stretch_transform().get_scale().x
	var wanted := size * maxf(scale_to, 0.1)
	if wanted.x > MOST_PIXELS:
		wanted *= MOST_PIXELS / wanted.x
	var pixels := Vector2i(maxi(int(wanted.x), 16), maxi(int(wanted.y), 16))
	if viewport.size != pixels:
		viewport.size = pixels
		refresh()


## Dark, damp concrete: it takes the lamps' colours and little else.
static func damp_floor() -> StandardMaterial3D:
	const TEXTURES := "res://assets/textures/concrete_stained/%s.jpg"
	var floor_look := StandardMaterial3D.new()
	floor_look.albedo_color = Color(0.3, 0.31, 0.33)
	floor_look.albedo_texture = load(TEXTURES % "albedo") as Texture2D
	floor_look.normal_enabled = true
	floor_look.normal_texture = load(TEXTURES % "normal") as Texture2D
	floor_look.roughness = 0.5
	floor_look.roughness_texture = load(TEXTURES % "orm") as Texture2D
	floor_look.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
	floor_look.uv1_scale = Vector3(14, 14, 14)
	return floor_look
