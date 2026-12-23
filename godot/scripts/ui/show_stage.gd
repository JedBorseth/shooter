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
const Maps := preload("res://scripts/maps.gd")
## No picture is drawn wider than this: a menu's set needs no more.
const MOST_PIXELS := 2560.0

## Metres a second the rain falls.
const RAIN_SPEED := 8.0

## The map the set stands in: its picture hangs behind, and its weather is on
## the soldiers (`Maps.stage`). Set it before the set enters the tree.
var map := Maps.DEFAULT

## Draws once per `refresh` instead of every frame.
var still := false:
	set(value):
		still = value
		_choose_updates()

var viewport: SubViewport
var world: Node3D
var camera: Camera3D
var environment: Environment
var _backdrop: MeshInstance3D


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


## The map's picture far behind the set, `energy` as bright as it is
## painted. `hang_backdrop` keeps it filling the picture.
func backdrop(energy: float) -> MeshInstance3D:
	var look := StandardMaterial3D.new()
	look.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	look.disable_fog = true
	look.albedo_texture = Maps.backdrop(map)
	look.albedo_color = Color(energy, energy, energy)
	_backdrop = MeshInstance3D.new()
	_backdrop.name = "Backdrop"
	_backdrop.mesh = QuadMesh.new()
	_backdrop.material_override = look
	_backdrop.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	world.add_child(_backdrop)
	return _backdrop


## Hangs the backdrop `away` metres ahead of the camera as it stands now,
## `spare` times the size of what it sees there, so there is picture left
## where the camera drifts to.
func hang_backdrop(away: float, spare: float) -> void:
	if _backdrop == null or viewport.size.y == 0:
		return
	var picture := (_backdrop.material_override as StandardMaterial3D).albedo_texture
	var wide := picture.get_width() / float(picture.get_height())
	var seen := viewport.size.x / float(viewport.size.y)
	var tall := 2.0 * away * tan(deg_to_rad(camera.fov / 2.0)) * maxf(1.0, seen / wide) * spare
	(_backdrop.mesh as QuadMesh).size = Vector2(tall * wide, tall)
	_backdrop.transform = camera.transform.translated_local(Vector3(camera.h_offset, 0, -away))


## The map's own colour for `part` of its weather, or the rain's, `wet`.
func tint(part: String, wet: Color) -> Color:
	return Maps.stage(map).get(part, wet)


## Rain falling through a box of `half` extents round `at`, on a map with rain.
func rain(at: Vector3, half: Vector3, amount: int) -> void:
	if not Maps.stage(map).get("rain", true):
		return
	var drops := GPUParticles3D.new()
	drops.name = "Rain"
	drops.amount = amount
	drops.lifetime = half.y * 2.0 / RAIN_SPEED
	drops.preprocess = drops.lifetime
	drops.local_coords = true
	drops.visibility_aabb = AABB(-half, half * 2.0).grow(1.0)
	drops.transform_align = GPUParticles3D.TRANSFORM_ALIGN_Z_BILLBOARD_Y_TO_VELOCITY
	var fall := ParticleProcessMaterial.new()
	fall.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	fall.emission_box_extents = Vector3(half.x, 0.2, half.z)
	fall.emission_shape_offset = Vector3(0, half.y, 0)
	fall.direction = Vector3(0.1, -1, 0)
	fall.spread = 1.5
	fall.gravity = Vector3.ZERO
	fall.initial_velocity_min = RAIN_SPEED * 0.9
	fall.initial_velocity_max = RAIN_SPEED * 1.1
	fall.scale_min = 0.5
	fall.scale_max = 1.2
	drops.process_material = fall
	var streak := QuadMesh.new()
	streak.size = Vector2(0.0035, 0.2)
	var look := StandardMaterial3D.new()
	look.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	look.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	look.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	look.cull_mode = BaseMaterial3D.CULL_DISABLED
	look.disable_fog = true
	look.albedo_color = Color(0.7, 0.8, 0.92, 0.16)
	streak.material = look
	drops.draw_pass_1 = streak
	drops.position = at
	world.add_child(drops)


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


## Dark, damp concrete: it takes the lamps' colours and little else. Dry and
## dusty on a map without rain.
func damp_floor() -> StandardMaterial3D:
	const TEXTURES := "res://assets/textures/concrete_stained/%s.jpg"
	var floor_look := StandardMaterial3D.new()
	floor_look.albedo_color = tint("ground", Color(0.3, 0.31, 0.33))
	floor_look.albedo_texture = load(TEXTURES % "albedo") as Texture2D
	floor_look.normal_enabled = true
	floor_look.normal_texture = load(TEXTURES % "normal") as Texture2D
	floor_look.roughness = 0.5 if Maps.stage(map).get("rain", true) else 1.0
	floor_look.roughness_texture = load(TEXTURES % "orm") as Texture2D
	floor_look.roughness_texture_channel = BaseMaterial3D.TEXTURE_CHANNEL_GREEN
	floor_look.uv1_scale = Vector3(14, 14, 14)
	return floor_look
