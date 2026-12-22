extends RefCounted
## The line round a hill or a flag's circle: a decal, so it follows ramps and
## steps, in the holder's colour. It lies flat and stays off soldiers and the
## gun, as the current Call of Duty games mark their objectives: a player on
## the far side of it is as clear as anywhere else.
##
## Load it with `preload`; everything here is static.

## The line's width in metres, and the soft edge inside it.
const LINE := 0.14
const GLOW := 0.35
## How strong the soft edge is where it meets the line.
const GLOW_ALPHA := 0.28
const PIXELS_PER_METRE := 20.0
## The render layer the level draws on. Soldiers and the gun are on their own
## (`effects.rs`, `NO_DECALS_LAYER`).
const GROUND_LAYERS := 1


## A decal for a box or circle `size` metres across, reaching from a little
## under `floor_at` to `height` over it. `textures` is from `box` or `ring`.
static func decal(
	name: String, floor_at: Vector3, size: Vector2, height: float, textures: Array
) -> Decal:
	var mark := Decal.new()
	mark.name = name
	mark.cull_mask = GROUND_LAYERS
	mark.normal_fade = 0.35
	mark.upper_fade = 0.05
	mark.lower_fade = 0.05
	mark.emission_energy = 0.7
	mark.albedo_mix = 0.9
	place(mark, floor_at, size, height, textures)
	return mark


static func place(
	mark: Decal, floor_at: Vector3, size: Vector2, height: float, textures: Array
) -> void:
	mark.position = floor_at + Vector3.UP * (height / 2.0 - 0.4)
	mark.size = Vector3(size.x, height, size.y)
	mark.texture_albedo = textures[0]
	mark.texture_emission = textures[1]


## [albedo, emission] for a box `size` metres across: the line all round and a
## soft edge inside it, the middle left clear. (Emission ignores the albedo's
## alpha, so its own texture is black off the line.)
static func box(size: Vector2) -> Array:
	var pixels := Vector2i(
		clampi(int(size.x * PIXELS_PER_METRE), 16, 512),
		clampi(int(size.y * PIXELS_PER_METRE), 16, 512)
	)
	var per_metre := Vector2(pixels) / size
	var albedo := Image.create(pixels.x, pixels.y, false, Image.FORMAT_RGBA8)
	var light := Image.create(pixels.x, pixels.y, false, Image.FORMAT_RGBA8)
	albedo.fill(Color(1, 1, 1, 0.95))
	light.fill(Color.WHITE)
	var steps := 6
	for step in steps + 1:
		var inset := Vector2i((per_metre * (LINE + GLOW * step / steps)).round())
		var inside := Rect2i(Vector2i.ZERO, pixels).grow_individual(
			-inset.x, -inset.y, -inset.x, -inset.y
		)
		if not inside.has_area():
			break
		albedo.fill_rect(inside, Color(1, 1, 1, GLOW_ALPHA * (1.0 - float(step) / steps)))
		light.fill_rect(inside, Color.BLACK)
	return [ImageTexture.create_from_image(albedo), ImageTexture.create_from_image(light)]


## As `box`, for a circle `radius` metres round.
static func ring(radius: float) -> Array:
	var line := 1.0 - LINE / radius
	var glow := line - GLOW / radius
	return [
		_radial(
			[0.0, glow, line, line + 0.004, 0.992, 1.0],
			[0.0, 0.0, GLOW_ALPHA, 0.95, 0.95, 0.0].map(
				func(alpha: float) -> Color: return Color(1, 1, 1, alpha)
			)
		),
		_radial(
			[0.0, line, line + 0.004, 0.992, 1.0],
			[Color.BLACK, Color.BLACK, Color.WHITE, Color.WHITE, Color.BLACK]
		),
	]


static func _radial(offsets: Array, colours: Array) -> GradientTexture2D:
	var gradient := Gradient.new()
	gradient.offsets = PackedFloat32Array(offsets)
	gradient.colors = PackedColorArray(colours)
	var texture := GradientTexture2D.new()
	texture.gradient = gradient
	texture.fill = GradientTexture2D.FILL_RADIAL
	texture.fill_from = Vector2(0.5, 0.5)
	texture.fill_to = Vector2(1.0, 0.5)
	texture.width = 256
	texture.height = 256
	return texture
