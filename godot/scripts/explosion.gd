extends Node3D
## An explosion (a frag grenade's, or anything else's), built like a frag going
## off on dirt or concrete rather than a fuel fireball:
## - a white-hot, ragged star for the first eighth of a second
##   (`shaders/blast_flash.gdshader`) over a fireball that tumbles, burns down
##   from yellow through orange to red and ends as soot, all in about a third
##   of a second (`shaders/explosion.gdshader`);
## - jets of dark soil thrown up out of the ground in a fan
##   (`shaders/dirt_burst.gdshader`, a Blender-rendered six-way flipbook lit
##   by the sun), fanning into plumes that tear into clods and thin to dust;
## - a brown-grey column of dust and smoke that rises 3 to 6 m and thins as it
##   drifts, a ring of dust punched out along the ground in the first few
##   tenths of a second (one rendered ring seen side-on,
##   `shaders/dust_ring.gdshader`, with a few billows for depth), and a wide,
##   faint haze (billows from the smoke grenade's flipbook). A frag is not a
##   smoke grenade: a player behind the blast shows through again after about
##   1.5 seconds, and the last of the haze is gone in five;
## - chips of rubble and fist-sized clods of dirt (`assets/effects/chip.glb`)
##   thrown high on arcs, the clods shedding dust behind them as they fly,
##   landing and resting on the floor;
## - a fan of hot sparks (40 on High, 26 on Medium) and a flash of light that
##   starts white-hot, cools to orange and lights the ground and walls round it
##   for about a third of a second.
## The dust and smoke take the sun only where the sun reaches the blast
## (`Billows.sunlit`), so a grenade in the shade doesn't glow. Fewer quads,
## chips and sparks on Medium and Low (`DETAIL`).
## Pooled and placed by `CombatEffects.explosion` (`rust/game/src/effects.rs`),
## which also leaves the scorch mark and shakes the camera; the bang plays
## from whoever calls it.

## Seconds the flash takes to fade, and its peak energy.
const FLASH_TIME := 0.32
const FLASH_ENERGY := 34.0
## The flash's light at the bang and as it dies: white-hot, then the
## fireball's orange.
const FLASH_HOT := Color(1.0, 0.86, 0.68)
const FLASH_COOL := Color(1.0, 0.5, 0.2)
## Seconds the white-hot star over the opening frames takes to fade
## (`shaders/blast_flash.gdshader`), and its peak strength.
const GLARE_TIME := 0.12
const GLARE_STRENGTH := 1.0
const CHIP_MODEL := "res://assets/effects/chip.glb"
const Billows := preload("res://scripts/billows.gd")
## Per preset (Low, Medium, High): dirt jets, dust billows rising, dust
## billows rolled along the ground, lingering haze, chips, clods, and the
## clods' dust puffs. The large, soft quads cost per pixel they cover, so Low
## draws fewer of them.
const DETAIL := {
	&"Dirt": [5, 6, 9],
	&"Column": [5, 6, 7],
	&"Ring": [3, 4, 5],
	&"Haze": [1, 2, 3],
	&"Sparks": [14, 26, 40],
	&"Debris": [24, 30, 48],
	&"Clods": [8, 12, 14],
	&"ClodTrail": [0, 32, 64],
}

## The chip meshes, by node name in the model, each taken once and shared by
## every explosion and impact.
static var _chips: Dictionary[String, Mesh] = {}
## The dust billows' material in its hard-edged form (Low and Medium) and
## soft-edged form (High: faded where they meet a wall), shared by every
## explosion.
static var _billows_hard: ShaderMaterial
## The haze's thinner billows, likewise.
static var _haze_hard: ShaderMaterial

var _flash_left := 0.0

@onready var _emitters: Array[GPUParticles3D] = [
	$Fireball, $Core, $Dirt, $Column, $Ring, $RingSheet, $Haze, $Debris, $Clods, $Sparks
]
@onready var _flash: OmniLight3D = $Flash
@onready var _glare: MeshInstance3D = $Glare


## The mesh debris chips draw: the one in `chip.glb`, loaded on first use.
## A chip from the model: `Chip` (rubble), `ChipWood`, `ChipGlass` or
## `ChipDirt`.
static func chip_mesh(chip_name := "Chip") -> Mesh:
	if _chips.is_empty():
		var scene := load(CHIP_MODEL) as PackedScene
		if scene != null:
			var root := scene.instantiate()
			for node: Node in root.find_children("*", "MeshInstance3D", true, false):
				_chips[String(node.name)] = (node as MeshInstance3D).mesh
			root.free()
	return _chips.get(chip_name, _chips.get("Chip"))


## Plays the explosion on a surface facing `normal` (up for the ground), with
## chips landing on the floor at height `floor_y`, at `size` times a frag's.
func setup(normal: Vector3 = Vector3.UP, floor_y := -1000.0, size := 1.0) -> void:
	var up := normal.normalized() if normal.length_squared() > 0.0 else Vector3.UP
	# Smoke rises and dust spreads along the ground whatever the surface, so
	# only lean the burst a little toward a wall's normal.
	up = (up * 0.4 + Vector3.UP * 0.6).normalized()
	var reference := Vector3.FORWARD if absf(up.dot(Vector3.FORWARD)) < 0.99 else Vector3.RIGHT
	var x := reference.cross(up).normalized()
	global_basis = Basis(x, up, x.cross(up)).scaled(Vector3.ONE * size)
	for chips: GPUParticles3D in [$Debris, $Clods]:
		(chips.process_material as ShaderMaterial).set_shader_parameter(&"floor_y", floor_y)
	# Dirt and dust fade in above the ground the blast went off on (or just
	# below the blast when there is no floor under it).
	var ground := floor_y if floor_y > -999.0 else global_position.y - 0.3
	var sun := Billows.sunlit(self, global_position)
	for emitter: GPUParticles3D in [$Dirt, $Column, $Ring, $RingSheet, $Haze, $ClodTrail]:
		emitter.set_instance_shader_parameter(&"ground_y", ground)
		emitter.set_instance_shader_parameter(&"sun_lit", sun)
	var quality := _quality()
	_soften_billows(quality > 1)
	for emitter_name: StringName in DETAIL:
		var emitter := get_node(NodePath(emitter_name)) as GPUParticles3D
		emitter.amount_ratio = float(DETAIL[emitter_name][quality]) / float(emitter.amount)
	for emitter in _emitters:
		emitter.restart()
	# The clods' trail emits only what the clods hand it, but must be on.
	$ClodTrail.emitting = true
	_flash.visible = true
	_flash.light_energy = FLASH_ENERGY
	_flash.light_color = FLASH_HOT
	_flash_left = FLASH_TIME
	_glare.visible = true
	_glare.scale = Vector3.ONE * 0.8
	_glare.set_instance_shader_parameter(&"seed", randf())
	_glare.set_instance_shader_parameter(&"strength", GLARE_STRENGTH)
	set_process(true)


func _ready() -> void:
	$Debris.draw_pass_1 = chip_mesh()
	$Clods.draw_pass_1 = chip_mesh("ChipDirt")
	set_process(false)


## Gives the column and ring their billows for the preset: on High lit per
## pixel through the six-way flipbook and soft-edged (faded where they meet
## a wall: that reads the depth buffer for every pixel of the big billows,
## about 0.3 ms on Medium in the firefight, so it is High only).
func _soften_billows(soft: bool) -> void:
	var column_mesh := $Column.draw_pass_1 as QuadMesh
	if _billows_hard == null:
		_billows_hard = column_mesh.material as ShaderMaterial
	var material := Billows.material(_billows_hard, 2 if soft else 1, soft, self)
	column_mesh.material = material
	for emitter: GPUParticles3D in [$Ring, $ClodTrail]:
		(emitter.draw_pass_1 as QuadMesh).material = material
	var haze_mesh := $Haze.draw_pass_1 as QuadMesh
	if _haze_hard == null:
		_haze_hard = haze_mesh.material as ShaderMaterial
	haze_mesh.material = Billows.material(_haze_hard, 2 if soft else 1, soft, self)
	for sheet: GPUParticles3D in [$Dirt, $RingSheet]:
		var lit := (sheet.draw_pass_1 as QuadMesh).material as ShaderMaterial
		lit.set_shader_parameter(&"sun_direction", Billows.sun_toward(self))


func _quality() -> int:
	var settings := get_node_or_null(^"/root/Settings")
	if settings == null:
		return 1
	return clampi(int(settings.get(&"graphics_quality")), 0, 2)


func _process(delta: float) -> void:
	_flash_left -= delta
	if _flash_left <= 0.0:
		_flash.visible = false
		_glare.visible = false
		set_process(false)
		return
	var t := _flash_left / FLASH_TIME
	_flash.light_energy = FLASH_ENERGY * t * t * t
	_flash.light_color = FLASH_COOL.lerp(FLASH_HOT, t * t)
	var glare := 1.0 - (FLASH_TIME - _flash_left) / GLARE_TIME
	_glare.visible = glare > 0.0
	if _glare.visible:
		_glare.set_instance_shader_parameter(&"strength", GLARE_STRENGTH * glare * glare)
		_glare.scale = Vector3.ONE * (0.8 + 0.5 * (1.0 - glare))
