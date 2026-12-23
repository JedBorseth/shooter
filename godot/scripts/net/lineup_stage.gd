extends ShowStage
## The after-action report's picture: the winning side's players stood in a
## row with the guns they carried, the best of them a step ahead in the
## middle, on the ground of the map they played, in its weather.
## `line_up` them, then `feet` says where each stands in the picture,
## for the words under them.

const FOV := 26.0
const EYE := Vector3(0, 1.32, -6.4)
const AIM := Vector3(0, 0.98, 0)
## Where each stands, best first, for a line-up of one to four: x, and how far
## back. The best is a step ahead.
const PLACES := [
	[Vector2(0, -0.5)],
	[Vector2(-0.7, -0.4), Vector2(0.75, 0.1)],
	[Vector2(0, -0.5), Vector2(-1.4, 0.1), Vector2(1.4, 0.1)],
	[Vector2(-0.62, -0.35), Vector2(0.64, 0.0), Vector2(-1.86, 0.2), Vector2(1.88, 0.2)],
]
## Degrees each turns in, for each metre from the middle.
const TURN := 9.0
## Weapons for a player whose own is not known.
const SPARE := ["m4", "ak47", "pdw9", "m870"]
const PUSH := 0.5
## The map behind them: how far past the middle, how much larger than the
## picture (it is seen from nearer as the camera pushes in), how bright.
const MAP_AWAY := 18.0
const MAP_SPARE := 1.02
const MAP_ENERGY := 0.8
const PUSH_SECONDS := 9.0

var _rigs: Array[SoldierRig] = []
var _keys: Array[String] = []
var _places: Array[Vector3] = []
var _age := 0.0


func _ready() -> void:
	super()
	camera.fov = FOV
	environment.ambient_light_energy = 0.14
	environment.fog_enabled = true
	environment.fog_light_color = tint("fog", Color(0.1, 0.13, 0.17))
	environment.fog_light_energy = 0.6
	environment.fog_density = 0.03
	environment.glow_enabled = true
	environment.glow_intensity = 0.15
	environment.ssao_enabled = true
	var ground := MeshInstance3D.new()
	var plane := PlaneMesh.new()
	plane.size = Vector2(40, 40)
	ground.mesh = plane
	ground.material_override = damp_floor()
	world.add_child(ground)
	backdrop(MAP_ENERGY)
	rain(Vector3(0, 1.8, 0.4), Vector3(4.5, 2.2, 4.0), 600)


## Stands `players` ({"weapon": key}) in their places, best first, on our side
## (`ours`) or the enemy's. `glow` is the side's colour, for the light behind.
func line_up(players: Array, ours: bool, glow: Color) -> void:
	_age = 0.0
	for rig in _rigs:
		rig.queue_free()
	_rigs.clear()
	_keys.clear()
	_places.clear()
	var count := mini(players.size(), PLACES.size())
	for i in count:
		# Best on the left of the middle as we see them: the camera looks along +Z.
		var place: Vector2 = PLACES[count - 1][i]
		_places.append(Vector3(-place.x, 0, place.y))
		var rig := soldier(0 if ours else 1, _places[i])
		if rig == null:
			return
		_rigs.append(rig)
		var key := String(players[i].get("weapon", ""))
		_keys.append(key if key != "" else SPARE[i % SPARE.size()])
	if _rigs.size() == 1 and world.has_node(^"Lamps"):
		return
	if not world.has_node(^"Lamps"):
		var mark := Node3D.new()
		mark.name = "Lamps"
		world.add_child(mark)
		for x: float in [-2.4, 0.0, 2.4]:
			spot(Vector3(x, 3.6, 3.0), Vector3(x * 0.8, 1.2, 0), glow, 9.0, 34.0, x == 0.0)
		spot(
			Vector3(-2.2, 3.2, -4.6),
			Vector3(0, 1.2, 0),
			tint("key", Color(1.0, 0.94, 0.86)),
			9.0,
			34.0,
			true
		)
		spot(Vector3(3.4, 2.2, -4.0), Vector3(0, 1.1, 0), Color(0.6, 0.75, 1.0), 3.0, 40.0)
	for i in 3:
		_pose(0.5)
	_aim_camera()


func _process(delta: float) -> void:
	if not is_visible_in_tree() or _rigs.is_empty():
		return
	_age += delta
	_pose(delta)
	_aim_camera()


func _aim_camera() -> void:
	camera.look_at_from_position(EYE, AIM)
	hang_backdrop(MAP_AWAY, MAP_SPARE)
	var near := PUSH * (1.0 - pow(1.0 - clampf(_age / PUSH_SECONDS, 0.0, 1.0), 2.0))
	camera.look_at_from_position(EYE + Vector3(0, 0, near), AIM)


## The middle of player `index`'s feet, from 0 to 1 across the picture.
func across(index: int) -> float:
	if index >= _rigs.size() or viewport.size.x == 0:
		return 0.5
	return camera.unproject_position(_places[index]).x / float(viewport.size.x)


func _pose(delta: float) -> void:
	for i in _rigs.size():
		var yaw := deg_to_rad(TURN * -_places[i].x)
		_rigs[i].drive({"weapon": _keys[i], "yaw": yaw, "pitch": -0.1}, delta)
