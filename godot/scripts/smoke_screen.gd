extends Node3D
## A smoke grenade's cloud. Everything about it is a function of its age, so
## every player sees the same cloud whether or not they watched it pop, and
## the age is the simulation's (`set_age`, called for every snapshot online).
##
## Two parts:
## - `Core` (`shaders/smoke_core.gdshader`) blocks sight: per pixel, the smoke
##   between the camera and what is behind it. A line through the cloud holds
##   the same smoke from either end, so nobody sees out of a cloud that others
##   cannot see into. The numbers are `shooter_sim::equipment`'s
##   (`smoke_radius`, `smoke_density`, `smoke_depth`), as bots and aim assist
##   use them, and the same on every graphics preset.
## - `Billows` give it its look: billows of the Blender-rendered six-way smoke
##   flipbook (`shaders/smoke_screen.gdshader`, lit per pixel on High through
##   `billows.gd`), lit by the scene as one round bank, each its own shade and
##   thickness, the rim broken into wisps. They draw over the core, only where
##   it already hides what is behind (`SMOKE_CORE`), and fade out as the
##   camera goes in: the core covers the screen there, and full-screen billows
##   were nearly all the cloud's cost.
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
## Per preset (Low, Medium, High): billows and their size in metres. Their
## total area is about the same. Those on the cloud's far side, behind the
## rest, are not drawn (`FAR_SIDE`): shares of the radius past the middle from
## which one starts to fade, and is gone.
const BILLOWS := [12, 15, 18]
const BILLOW_SIZE := [3.7, 3.4, 3.2]
const FAR_SIDE := [0.3, 0.6]
## Billows sit within this share of the cloud's radius, so their edges end
## about where the core does.
const SPREAD := 0.8
## Seconds a cloud the server dropped takes to fade.
const DISSIPATE := 0.5
## Online, an age further off than this is taken at once; less is eased in.
const RESYNC := 0.15
const Billows := preload("res://scripts/billows.gd")

## Bumped by each `start`, so whoever started the cloud can tell whether the
## pool has since given it to another grenade.
var serial := 0

var _age := SECONDS
## Seconds left of a quick fade-out, or < 0.
var _dissipating := -1.0
var _base_material: ShaderMaterial
## The preset this cloud was started on.
var _drawn_quality := 1
## Per billow: which way it lies from the middle and how far (0 to 1), and its
## size, starting angle, slow turn, and seed.
var _places: Array[Vector3] = []
var _looks: Array[Color] = []

@onready var _core: MeshInstance3D = $Core
@onready var _billows: MultiMeshInstance3D = $Billows


func _ready() -> void:
	# Its own, not shared with the pool's other clouds.
	_billows.multimesh = _billows.multimesh.duplicate() as MultiMesh
	_billows.multimesh.instance_count = BILLOWS[2]
	# One cloud for everyone: the same billows in every game.
	var rng := RandomNumberGenerator.new()
	rng.seed = 20
	for i in BILLOWS[2]:
		# Spread evenly round the ball (the R2 sequence: height and turn never
		# fall into step, which would leave gaps), pushed out from the middle.
		var y := 1.0 - 2.0 * fposmod((i + 0.5) * 0.7548777, 1.0)
		var turn := i * 0.5698403 * TAU + rng.randf_range(-0.3, 0.3)
		var flat := sqrt(1.0 - y * y)
		var out := lerpf(0.45, 1.0, sqrt(rng.randf()))
		_places.append(Vector3(cos(turn) * flat, y * 0.85, sin(turn) * flat) * out)
		_looks.append(
			Color(
				rng.randf_range(0.85, 1.15),
				rng.randf_range(-PI, PI),
				rng.randf_range(-0.05, 0.05),
				rng.randf_range(0.0, TAU)
			)
		)
	set_process(false)


## Pops the cloud here on ground at height `ground_y`, `from_age` seconds into its
## life (a player who joins late sees it as it is now). Returns `serial`.
func start(from_age := 0.0, ground_y := -1000.0) -> int:
	serial += 1
	var quality := _quality()
	_age = from_age
	_dissipating = -1.0
	_drawn_quality = quality
	var mesh := _billows.multimesh.mesh as QuadMesh
	if _base_material == null:
		_base_material = mesh.material as ShaderMaterial
	var material := Billows.material(_base_material, quality, false, self, true)
	_billows.material_override = material
	material.set_shader_parameter(&"size_scale", BILLOW_SIZE[quality] / 2.7)
	_billows.set_instance_shader_parameter(&"ground_y", ground_y)
	var centre := global_position + Vector3.UP * HEIGHT
	_billows.set_instance_shader_parameter(&"centre", centre)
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


## Where billow `i` is now, about the cloud's foot.
func billow(i: int) -> Transform3D:
	var look := _looks[i]
	var r := maxf(radius(), 0.01)
	var place := _places[i].rotated(Vector3.UP, _age * look.b)
	var size := look.r * lerpf(0.35, 1.0, r / RADIUS)
	return Transform3D(
		Basis.from_scale(Vector3.ONE * size), Vector3.UP * HEIGHT + place * SPREAD * r
	)


func _process(delta: float) -> void:
	_age += delta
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
	# A little over the radius: the sphere's flat faces cut inside it.
	_core.transform = Transform3D(Basis.from_scale(Vector3.ONE * r * 1.03), middle)
	_core.set_instance_shader_parameter(&"radius", r)
	_core.set_instance_shader_parameter(&"density", DENSITY * thick)
	_core.set_instance_shader_parameter(&"age", _age)

	var camera := get_viewport().get_camera_3d()
	var inside := 0.0
	if camera != null:
		var away := camera.global_position.distance_to(global_position + middle)
		inside = 1.0 - smoothstep(0.8, 1.15, away / r)
	_billows.visible = inside < 0.99
	if not _billows.visible:
		return
	_billows.transparency = 1.0 - (1.0 - inside) * thick
	_billows.set_instance_shader_parameter(&"radius", r)
	# Far ones first: a multimesh draws its instances in order.
	var eye := to_local(camera.global_position) if camera != null else Vector3.UP * 100.0
	var toward := (eye - middle).normalized()
	var multimesh := _billows.multimesh
	var born := clampf(_age * 4.0, 0.0, 1.0)
	var order: Array[Vector2] = []
	var at: Array[Transform3D] = []
	for i in BILLOWS[_drawn_quality]:
		at.append(billow(i))
		order.append(Vector2((at[i].origin - middle).dot(toward), i))
	order.sort()
	var slot := 0
	for entry in order:
		var shown := 1.0 - smoothstep(FAR_SIDE[0], FAR_SIDE[1], -entry.x / r)
		if shown <= 0.0:
			continue
		var i := int(entry.y)
		var look := _looks[i]
		multimesh.set_instance_transform(slot, at[i])
		multimesh.set_instance_color(slot, Color(1.0, 1.0, 1.0, born * shown))
		multimesh.set_instance_custom_data(
			slot, Color(look.g + _age * look.b, _age / SECONDS, look.a, SECONDS)
		)
		slot += 1
	multimesh.visible_instance_count = slot


func _stop() -> void:
	_dissipating = -1.0
	visible = false
	set_process(false)


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)
