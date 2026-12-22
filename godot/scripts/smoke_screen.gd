extends Node3D
## A smoke grenade's cloud. Everything about it is a function of its age, so
## every player sees the same cloud whether or not they watched it pop, and
## the age is the simulation's (`set_age`, called for every snapshot online).
##
## `Core` (`shaders/smoke_core.gdshader`) is all of it: per pixel, the smoke
## between the camera and what is behind it. A line through the cloud holds the
## same smoke from either end, so nobody sees out of a cloud that others cannot
## see into. The numbers are `shooter_sim::equipment`'s (`smoke_radius`,
## `smoke_density`, `smoke_depth`), as bots and aim assist use them, and the
## same on every graphics preset. Thin wisps outside that ball break up its
## outline and hide nobody (`smoke_fringe`, `smoke_skirt`). The same shader gives
## it its look: billows from a cloud simulated in Blender, lit by the light the
## cloud hangs in (`SmokeLight`, worked out as it pops).
##
## Pooled and placed by `CombatEffects.smoke` (`rust/game/src/effects.rs`).

const RADIUS := 5.0
const BLOOM := 2.0
const SECONDS := 16.0
const THIN := 3.0
const HEIGHT := 1.6
## Seconds over which the last of the smoke clears.
const CLEAR := 1.0
## Optical depth of a metre of the thickest smoke.
const DENSITY := 4.0
## Steps into the smoke that colour each pixel, per preset (Low, Medium, High).
const STEPS := [4, 6, 10]
## Directions the ground is looked at in for the skirt along it.
const SKIRT_LOOKS := 8
## Seconds a cloud the server dropped takes to fade.
const DISSIPATE := 0.5
## Online, an age further off than this is taken at once; less is eased in.
const RESYNC := 0.15

## Bumped by each `start`, so whoever started the cloud can tell whether the
## pool has since given it to another grenade.
var serial := 0

var _age := SECONDS
## Seconds left of a quick fade-out, or < 0.
var _dissipating := -1.0

var _light := SmokeLight.new()
var _material: ShaderMaterial

@onready var _core: MeshInstance3D = $Core


func _ready() -> void:
	# Its own: every cloud hangs in its own light.
	_material = (_core.mesh as SphereMesh).material.duplicate() as ShaderMaterial
	_core.material_override = _material
	set_process(false)


## Pops the cloud here on ground at height `ground_y`, `from_age` seconds into its
## life (a player who joins late sees it as it is now). Returns `serial`.
func start(from_age := 0.0, ground_y := -1000.0) -> int:
	serial += 1
	_age = from_age
	_dissipating = -1.0
	var centre := global_position + Vector3.UP * HEIGHT
	_light.begin(self, centre, RADIUS, ground_y)
	_material.set_shader_parameter(&"steps", STEPS[_quality()])
	_material.set_shader_parameter(&"skirt", float(_level(centre)))
	_material.set_shader_parameter(&"lit", _light.texture())
	_material.set_shader_parameter(&"lit_radius", RADIUS)
	_material.set_shader_parameter(&"sun_colour", SmokeLight.sun_colour(self))
	_material.set_shader_parameter(&"toward_sun", _light.toward_sun())
	_material.set_shader_parameter(&"sunlit", _light.sunlit())
	_core.set_instance_shader_parameter(&"centre", centre)
	visible = true
	set_process(true)
	_show()
	return serial


## Online: the cloud is `seconds` old in the simulation.
func set_age(seconds: float) -> void:
	if not hanging():
		return
	var off := seconds - _age
	_age = seconds if absf(off) > RESYNC else _age + off * 0.1


## Seconds since it popped (its whole life once it is gone).
func age() -> float:
	return _age if hanging() else SECONDS


## Fades the cloud out over half a second (the server dropped it).
func dissipate() -> void:
	if hanging() and _dissipating < 0.0:
		_dissipating = DISSIPATE


## Puts it away at once (`CombatEffects.clear`).
func clear() -> void:
	_stop()


## Whether the cloud is still there.
func hanging() -> bool:
	return is_processing()


## The cloud's radius now (`equipment::smoke_radius`).
func radius() -> float:
	if _age < 0.0 or _age >= SECONDS or not hanging():
		return 0.0
	var grow := clampf(_age / BLOOM, 0.0, 1.0)
	grow = 1.0 - (1.0 - grow) * (1.0 - grow)
	var thin := clampf((SECONDS - _age) / THIN, 0.0, 1.0)
	return RADIUS * grow * (0.4 + 0.6 * thin)


func _process(delta: float) -> void:
	_age += delta
	if _light.advance(self):
		_material.set_shader_parameter(&"sunlit", _light.sunlit())
	if _dissipating >= 0.0:
		_dissipating -= delta
		if _dissipating <= 0.0:
			_stop()
			return
	if _age >= SECONDS:
		_stop()
		return
	_show()


## Draws the cloud as it is at `_age`.
func _show() -> void:
	var r := maxf(radius(), 0.01)
	var thick := clampf((SECONDS - _age) / CLEAR, 0.0, 1.0)
	if _dissipating >= 0.0:
		thick *= _dissipating / DISSIPATE
	var middle := Vector3.UP * HEIGHT
	# Past the wisps round the ball: the sphere's flat faces cut inside it.
	_core.transform = Transform3D(Basis.from_scale(Vector3.ONE * r * 1.15), middle)
	# Drawn over every see-through thing in it or behind it (a flash, a
	# tracer), and under those in front of it.
	_core.sorting_offset = r
	_core.set_instance_shader_parameter(&"radius", r)
	_core.set_instance_shader_parameter(&"density", DENSITY * thick)
	_core.set_instance_shader_parameter(&"age", _age)


## Whether the ground runs on level past the foot of the cloud, or there is a
## ledge there that smoke lying along it would hang over.
func _level(centre: Vector3) -> bool:
	var space := get_world_3d().direct_space_state
	var ledges := 0
	for i in SKIRT_LOOKS:
		var out := Vector3.RIGHT.rotated(Vector3.UP, TAU * i / SKIRT_LOOKS) * RADIUS * 1.1
		var query := PhysicsRayQueryParameters3D.create(
			centre + out, centre + out + Vector3.DOWN * (HEIGHT + 4.0), 1
		)
		var hit := space.intersect_ray(query)
		ledges += int(not hit.is_empty() and hit.position.y < centre.y - HEIGHT - 0.4)
	return ledges < 2


func _stop() -> void:
	_dissipating = -1.0
	visible = false
	set_process(false)


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
