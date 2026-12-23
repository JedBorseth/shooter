extends ShowStage
## The title page's backdrop: a soldier standing in the next match's map and
## weather with the gun of your class, the map behind them out of focus, and the
## camera drifting slowly, so the two slide past each other.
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
## How far behind the camera's aim the map hangs, how much larger than the
## picture it is (the drift's room), and how bright.
const MAP_AWAY := 14.0
const MAP_SPARE := 1.1
const MAP_ENERGY := 1.0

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
	environment.fog_light_color = tint("fog", Color(0.16, 0.19, 0.22))
	environment.fog_light_energy = 0.8
	environment.fog_density = 0.02
	environment.glow_enabled = true
	environment.glow_intensity = 0.5
	environment.glow_bloom = 0.04
	environment.ssao_enabled = true
	_build_set()
	# Over the page's own still of the same place.
	modulate = Color.TRANSPARENT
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
	var drift := Vector2(sin(swing) * DRIFT.x, sin(swing * 0.61) * DRIFT.y)
	_look_from(Vector2.ZERO)
	hang_backdrop(MAP_AWAY, MAP_SPARE)
	_look_from(drift)


func _look_from(drift: Vector2) -> void:
	camera.look_at_from_position(AIM + Vector3(drift.x, 0.1 + drift.y, -BACK), AIM)
	# Shifting the lens, not the aim, keeps the soldier upright at the side.
	camera.h_offset = -side * 2.0 * BACK * tan(deg_to_rad(FOV / 2.0))


func _pose(delta: float) -> void:
	if _rig == null or _key == "":
		return
	_rig.drive({"weapon": _key, "yaw": TURNED, "pitch": -0.16}, delta)


func _build_set() -> void:
	backdrop(MAP_ENERGY)
	environment.ambient_light_color = tint("ambient", Color(0.72, 0.8, 0.9))
	environment.ambient_light_energy = 0.3
	# The grey sky over one shoulder, a yard lamp behind the other, and a soft
	# key from the front: the outline first, then the face and the gun.
	spot(
		Vector3(2.6, 3.4, 3.0),
		Vector3(0, 1.2, 0),
		tint("sky", Color(0.74, 0.86, 1.0)),
		22.0,
		34.0,
		true
	)
	spot(Vector3(-2.2, 2.6, 3.2), Vector3(0, 1.2, 0), Color(1.0, 0.7, 0.42), 9.0, 30.0)
	spot(
		Vector3(-3.0, 3.0, -2.4),
		Vector3(0, 1.25, 0),
		tint("key", Color(0.86, 0.92, 1.0)),
		9.0,
		26.0,
		true
	)
	rain(Vector3(0.6, 1.4, 1.6), Vector3(3.6, 1.8, 3.4), 500)
