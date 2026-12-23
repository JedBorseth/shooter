extends ShowStage
## The title page's backdrop: a soldier standing in the dark with the gun of
## your class, lit from behind and to one side, dust in the light, and the
## camera drifting slowly.
##
## The soldier stands `side` of the picture's height right of its middle, so
## the menu has the left on any shape of screen.

const FOV := 24.0
## Where the camera looks, and from how far.
const AIM := Vector3(0, 1.27, 0)
const BACK := 4.1
## How far the camera drifts, and how long a swing takes.
const DRIFT := Vector2(0.16, 0.045)
const DRIFT_SECONDS := 17.0
const FADE := 0.9

## Turned from the camera a little, toward the menu.
const TURNED := deg_to_rad(-40.0)

var side := 0.44

var _rig: SoldierRig
var _key := ""
var _time := 0.0


func _ready() -> void:
	super()
	camera.fov = FOV
	environment.fog_enabled = true
	environment.fog_light_color = Color(0.075, 0.11, 0.155)
	environment.fog_light_energy = 0.8
	environment.fog_density = 0.075
	environment.glow_enabled = true
	environment.glow_intensity = 0.5
	environment.glow_bloom = 0.04
	environment.ssao_enabled = true
	_build_set()
	modulate = Color.BLACK
	create_tween().tween_property(self, "modulate", Color.WHITE, FADE)


## Puts `key` in the soldier's hands, with `attachments`.
func carry(key: String, attachments: Array) -> void:
	if _rig == null:
		_rig = soldier(0)
		if _rig == null:
			return
	_key = key if key != "" else "m1911"
	_pose(0.0)
	# The rig puts the weapon in its hands on the next frames.
	for i in 2:
		_pose(1.0)
	var held := _rig.weapon_node()
	if held != null:
		held.call(&"apply_attachment", "+".join(PackedStringArray(attachments)))
		put_out_dot(held)


func _process(delta: float) -> void:
	if not is_visible_in_tree():
		return
	_time += delta
	_pose(delta)
	var swing := _time / DRIFT_SECONDS * TAU
	var eye := AIM + Vector3(sin(swing) * DRIFT.x, 0.1 + sin(swing * 0.61) * DRIFT.y, -BACK)
	camera.look_at_from_position(eye, AIM)
	# Shifting the lens, not the aim, keeps the soldier upright at the side.
	camera.h_offset = -side * 2.0 * BACK * tan(deg_to_rad(FOV / 2.0))


func _pose(delta: float) -> void:
	if _rig == null or _key == "":
		return
	_rig.drive({"weapon": _key, "yaw": TURNED, "pitch": -0.16}, delta)


func _build_set() -> void:
	# A warm lamp behind one shoulder, a cool one behind the other, and a soft
	# key from the front: the outline first, then the face and the gun.
	spot(Vector3(-2.0, 3.2, 3.4), Vector3(0, 1.2, 0), Color(1.0, 0.62, 0.32), 20.0, 30.0, true)
	spot(Vector3(2.6, 2.6, 3.0), Vector3(0, 1.2, 0), Color(0.42, 0.66, 1.0), 24.0, 34.0)
	spot(Vector3(-3.0, 3.0, -2.4), Vector3(0, 1.25, 0), Color(0.86, 0.92, 1.0), 9.0, 26.0, true)
	_build_haze()
	var dust := GPUParticles3D.new()
	dust.amount = 220
	dust.lifetime = 14.0
	dust.preprocess = 14.0
	var drift := ParticleProcessMaterial.new()
	drift.emission_shape = ParticleProcessMaterial.EMISSION_SHAPE_BOX
	drift.emission_box_extents = Vector3(3.0, 1.4, 2.2)
	drift.gravity = Vector3(0.012, 0.006, 0)
	drift.initial_velocity_min = 0.01
	drift.initial_velocity_max = 0.05
	drift.spread = 180.0
	drift.scale_min = 0.4
	drift.scale_max = 1.3
	dust.process_material = drift
	var mote := QuadMesh.new()
	mote.size = Vector2(0.0065, 0.0065)
	var look := StandardMaterial3D.new()
	look.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	look.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	look.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	look.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	look.albedo_color = Color(1.0, 0.85, 0.65, 0.35)
	look.albedo_texture = _round_dot()
	mote.material = look
	dust.draw_pass_1 = mote
	dust.position = Vector3(0, 1.4, 0)
	world.add_child(dust)


## Lit haze behind the soldier, so they stand out from the dark: warm low on
## the menu's side, cool high on the other.
func _build_haze() -> void:
	for puff: Array in [
		[Vector3(-0.6, 1.0, 5.0), 6.0, Color(0.62, 0.3, 0.13, 0.2)],
		[Vector3(-2.6, 2.4, 4.5), 5.6, Color(0.16, 0.3, 0.5, 0.34)],
	]:
		var sheet := MeshInstance3D.new()
		var quad := QuadMesh.new()
		quad.size = Vector2.ONE * float(puff[1])
		var look := StandardMaterial3D.new()
		look.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		look.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		look.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
		look.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
		look.disable_fog = true
		look.albedo_color = puff[2]
		look.albedo_texture = _round_dot()
		quad.material = look
		sheet.mesh = quad
		sheet.position = puff[0]
		world.add_child(sheet)


static func _round_dot() -> GradientTexture2D:
	var fade := Gradient.new()
	fade.offsets = PackedFloat32Array([0.0, 0.45, 1.0])
	fade.colors = PackedColorArray([Color.WHITE, Color(1, 1, 1, 0.3), Color(1, 1, 1, 0)])
	var dot := GradientTexture2D.new()
	dot.gradient = fade
	dot.width = 128
	dot.height = 128
	dot.fill = GradientTexture2D.FILL_RADIAL
	dot.fill_from = Vector2(0.5, 0.5)
	dot.fill_to = Vector2(1.0, 0.5)
	return dot
