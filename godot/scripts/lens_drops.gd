extends MeshInstance2D
## Raindrops on the lens (scripts/lens.gd adds it to its canvas, so on High it
## shares the copy of the screen the sharpening already takes).
##
## The owner asked for rain on the player's screen. A few small beads land
## round the edges of the picture while the player stands under open sky, bend
## the scene behind them, sit a moment, and run down or dry. None lands near
## the middle, where the sights and the target are; looking up or running
## brings more; aiming down sights lets few land and fades the rest; and under
## a roof (scripts/rain.gd `under_cover`) none lands and those there dry within
## DRY_TIME. On a dry map this node stays hidden and costs nothing.

const REFRACTING := preload("res://shaders/lens_drops.gdshader")
const PLAIN := preload("res://shaders/lens_drops_lite.gdshader")

## The most beads at once (SLOTS in lens_drops.gdshaderinc).
const SLOTS := 26
## Beads landing a second in the open at rest, and what looking straight up
## and a full sprint add.
const RATE := 3.4
const LOOK_UP_RATE := 9.0
const RUN_RATE := 3.5
const RUN_SPEED := 6.0
## The share of beads still landing, and how strongly they show, fully aimed.
const AIM_RATE := 0.15
const AIM_STRENGTH := 0.25
## No bead lands or runs closer to the middle than this, in screen heights.
const CLEAR_MIDDLE := 0.3
## A bead's life in the open, and the longest it lasts under a roof, in seconds.
const LIFE := Vector2(2.5, 6.0)
const DRY_TIME := 1.8
## Radii in screen heights: most beads are the small end.
const SIZE := Vector2(0.004, 0.018)

## Each bead: x and y in screen heights from the middle, radius, and strength.
var beads := PackedVector4Array()
## How far each has run, as the length of the tail above it (screen heights).
var tails := PackedFloat32Array()
var _age := PackedFloat32Array()
var _life := PackedFloat32Array()
var _runs_at := PackedFloat32Array()
var _due := 0.0
var _material := ShaderMaterial.new()
var _rng := RandomNumberGenerator.new()


func _init() -> void:
	name = "Drops"
	visible = false
	material = _material
	beads.resize(SLOTS)
	tails.resize(SLOTS)
	_age.resize(SLOTS)
	_life.resize(SLOTS)
	_runs_at.resize(SLOTS)
	mesh = _quads()


## Low draws the beads without reading the screen, so without a copy of it.
func configure(preset: int) -> void:
	_material.shader = PLAIN if preset == 0 else REFRACTING


static func _quads() -> ArrayMesh:
	var points := PackedVector3Array()
	points.resize(SLOTS * 6)
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = points
	var quads := ArrayMesh.new()
	quads.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return quads


func count() -> int:
	var alive := 0
	for bead: Vector4 in beads:
		alive += 1 if bead.w > 0.0 else 0
	return alive


func clear() -> void:
	beads.fill(Vector4.ZERO)
	_due = 0.0
	visible = false


## Beads landing a second for a view: `open` 1 under open sky to 0 under a
## roof, `up` the sine of its pitch, `speed` in m/s, `aim` 0 to 1.
static func rate(open: float, up: float, speed: float, aim: float) -> float:
	if open < 0.5:
		return 0.0
	var landing := RATE + LOOK_UP_RATE * maxf(up, 0.0)
	landing += RUN_RATE * clampf(speed / RUN_SPEED, 0.0, 1.0)
	return landing * open * lerpf(1.0, AIM_RATE, aim)


## Moves every bead on by `delta` seconds and lands new ones on a screen of
## `size` pixels.
func advance(delta: float, open: float, up: float, speed: float, aim: float, size: Vector2) -> void:
	var half_width := size.x / size.y * 0.5
	_due += rate(open, up, speed, aim) * delta
	var shown := false
	for i in SLOTS:
		var bead := beads[i]
		if bead.w <= 0.0:
			if _due >= 1.0:
				_due -= 1.0
				_land(i, half_width)
				shown = true
			continue
		_age[i] += delta * (1.0 if open >= 0.5 else maxf(1.0, _life[i] / DRY_TIME))
		var left := 1.0 - _age[i] / _life[i]
		if left <= 0.0:
			beads[i] = Vector4.ZERO
			continue
		if _age[i] > _runs_at[i]:
			# It lets go: in little rushes, thinning as it leaves water behind.
			var rush := 0.5 + 0.5 * sin(_age[i] * 7.0 + float(i) * 2.1)
			var run := (0.05 + 0.32 * rush * rush) * delta * bead.z / SIZE.y
			bead.y += run
			bead.x += sin(_age[i] * 5.0 + float(i)) * run * 0.12
			tails[i] = minf(tails[i] + run, 0.09)
			bead.z = maxf(bead.z - run * 0.02, SIZE.x * 0.6)
		bead.w = smoothstep(0.0, 0.3, left) * lerpf(1.0, AIM_STRENGTH, aim)
		beads[i] = bead
		shown = true
	_due = minf(_due, 2.0)
	visible = shown
	if shown:
		_material.set_shader_parameter(&"beads", beads)
		_material.set_shader_parameter(&"tails", tails)
		_material.set_shader_parameter(&"screen", size)


func _land(i: int, half_width: float) -> void:
	var at := Vector2.ZERO
	for attempt in 8:
		at = Vector2(_rng.randf_range(-half_width, half_width), _rng.randf_range(-0.5, 0.5))
		# More toward the edges, never in the middle.
		if at.length() > lerpf(CLEAR_MIDDLE, 0.75, _rng.randf()):
			break
		at = Vector2(half_width * 0.9 * (1.0 if at.x > 0.0 else -1.0), at.y)
	var size := lerpf(SIZE.x, SIZE.y, pow(_rng.randf(), 2.2))
	beads[i] = Vector4(at.x, at.y, size, 0.01)
	tails[i] = 0.0
	_age[i] = 0.0
	_life[i] = _rng.randf_range(LIFE.x, LIFE.y)
	# The heavy ones run, unless their way down would cross the middle.
	var runs := size > SIZE.y * 0.5 and (absf(at.x) > CLEAR_MIDDLE + 0.04 or at.y > 0.0)
	_runs_at[i] = _rng.randf_range(0.4, 2.0) if runs else INF
