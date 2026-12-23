extends ShowStage
## One weapon side on under studio lights, muzzle to the left, for
## Create-a-Class: `present` a weapon and its attachments. A weapon not read
## from disk yet is read in the background, the last one staying up until then.
## It turns a little and settles when the weapon changes, and draws nothing
## between changes.

const BackgroundReader := preload("res://scripts/ui/background_reader.gd")
const FOV := 18.0
## The share of the width the longest weapon fills, and that length in metres:
## a pistol shows smaller than a sniper rifle, but not at a tenth its size.
const LONGEST := 1.2
const FILL := 0.94
const SHORTEST := 0.62
## How it stands: turned a little toward us, and down.
const REST := Vector2(deg_to_rad(11.0), deg_to_rad(-6.0))
const TURN_IN := deg_to_rad(16.0)
const SETTLE := 0.45
const SETTLE_FRAMES := 3

var _pivot: Node3D
var _key := ""
var _fitted: Array = []
var _tween: Tween
var _turned := false
var _settling := 0
var _reader := BackgroundReader.new()


func _ready() -> void:
	super()
	still = true
	viewport.transparent_bg = true
	environment.background_mode = Environment.BG_CLEAR_COLOR
	environment.ambient_light_energy = 0.8
	environment.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	environment.sky = _softboxes()
	environment.ssao_enabled = true
	camera.fov = FOV
	_pivot = Node3D.new()
	world.add_child(_pivot)
	# The key from above and behind the camera, a cool edge along the top, and
	# a warm one under the muzzle.
	spot(Vector3(-0.8, 1.7, 2.0), Vector3.ZERO, Color(1.0, 0.96, 0.9), 16.0, 30.0, true)
	spot(Vector3(0.6, 1.6, -1.5), Vector3.ZERO, Color(0.62, 0.78, 1.0), 22.0, 38.0)
	spot(Vector3(-1.7, -0.5, 0.9), Vector3.ZERO, Color(1.0, 0.66, 0.38), 3.5, 38.0)
	set_process(false)
	if _key != "":
		_fetch(false)


## Shows weapon `key` with `attachments`; "" clears it.
func present(key: String, attachments: Array) -> void:
	if key == _key and attachments == _fitted:
		return
	var turned := key != _key
	_key = key
	_fitted = attachments.duplicate()
	if is_node_ready():
		_fetch(turned)


func _fetch(turned: bool) -> void:
	_turned = turned
	var path := weapon_model(_key)
	if _key == "" or ResourceLoader.has_cached(path) or not ResourceLoader.exists(path):
		_show(turned)
		return
	_reader.ask([path])
	_settling = 0
	set_process(true)


## Only while a weapon is being read, or its first pictures are drawn.
func _process(_delta: float) -> void:
	if _settling > 0:
		_settling -= 1
		if _settling == 0:
			set_process(false)
			still = _tween == null or not _tween.is_running()
		return
	if not _reader.poll():
		return
	set_process(false)
	_show(_turned)
	_reader.done()


func _exit_tree() -> void:
	_reader.done()


func _show(turned: bool) -> void:
	for child in _pivot.get_children():
		_pivot.remove_child(child)
		child.queue_free()
	if _key == "":
		refresh()
		return
	_pivot.rotation = Vector3.ZERO
	var gun := weapon(_pivot, _key, _fitted)
	if gun == null:
		refresh()
		return
	var box := bounds(gun)
	gun.position -= box.get_center()
	# Muzzle (-Z) to the left as the camera sees it.
	_pivot.rotation = Vector3(0, PI / 2.0, 0)
	var length := maxf(box.size.z, SHORTEST)
	var across := lerpf(length, LONGEST, 0.35) / FILL
	var shape := size.x / maxf(size.y, 1.0)
	var tall := maxf(across / shape, box.size.y * 1.12)
	camera.look_at_from_position(
		Vector3(0, 0, tall / 2.0 / tan(deg_to_rad(FOV / 2.0))), Vector3.ZERO
	)
	if _tween != null:
		_tween.kill()
	_turn(REST.x)
	if turned and is_visible_in_tree():
		still = false
		_tween = create_tween()
		(
			_tween
			. tween_method(_turn, REST.x + TURN_IN, REST.x, SETTLE)
			. set_trans(Tween.TRANS_CUBIC)
			. set_ease(Tween.EASE_OUT)
		)
		_tween.tween_callback(func() -> void: still = true)
	else:
		_settle_picture()


## A new model's materials need a frame or two before the picture is right.
func _settle_picture() -> void:
	still = false
	_settling = SETTLE_FRAMES
	set_process(true)


func _turn(angle: float) -> void:
	_pivot.rotation = Vector3(0, PI / 2.0 + angle, 0)
	_pivot.rotate_x(-REST.y)


## What the metal reflects: a dark room with a bright strip overhead.
static func _softboxes() -> Sky:
	var look := ProceduralSkyMaterial.new()
	look.sky_top_color = Color(0.95, 0.97, 1.0)
	look.sky_horizon_color = Color(0.1, 0.12, 0.15)
	look.sky_curve = 0.35
	look.ground_bottom_color = Color(0.02, 0.02, 0.025)
	look.ground_horizon_color = Color(0.07, 0.07, 0.08)
	look.sun_angle_max = 0.0
	var sky := Sky.new()
	sky.sky_material = look
	sky.radiance_size = Sky.RADIANCE_SIZE_128
	return sky
