extends SceneTree
## Headless test for the graded picture: the per-map looks and their colour
## look-up tables (scripts/looks.gd), how `GraphicsQuality` adopts a map's
## environment (stale metadata from old scenes, tools that opt out, the colour
## draining with health), the lens pass's settings (scripts/lens.gd), the
## bloom and lens dirt every graded map shares, how wet each map is and how
## the presets scale world surface detail, and the contact shadows under
## characters (scripts/grounding.gd).
## Needs no Rust extension. Exits non-zero on failure.
## Run from the repo root: godot --headless --path godot --script res://tests/graphics_test.gd

const GraphicsQuality := preload("res://scripts/graphics.gd")
const Looks := preload("res://scripts/looks.gd")
const Lens := preload("res://scripts/lens.gd")
const LensDirt := preload("res://scripts/lens_dirt.gd")
const Grounding := preload("res://scripts/grounding.gd")
const GroundMark := preload("res://scripts/net/ground_mark.gd")
const DamageOverlay := preload("res://scripts/damage_overlay.gd")
const EyeAdaptation := preload("res://scripts/eye_adaptation.gd")
const ViewmodelLight := preload("res://scripts/viewmodel_light.gd")
const TEST_PATH := "user://graphics_test.cfg"

var _failures: PackedStringArray = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var settings: Node = root.get_node_or_null("Settings")
	_check(settings != null, "Settings autoload is registered")
	if settings == null:
		_finish()
		return
	settings.path = TEST_PATH
	settings.reset_to_defaults()

	_check_grades()
	_check_table_sampling()
	_check_looks()
	_check_stale_metadata()
	_check_live_gi()
	_check_tools_opt_out()
	_check_vitality()
	_check_lens(settings)
	_check_damage_vignette()
	_check_eye_adaptation(settings)
	_check_viewmodel_key()
	_check_bloom_and_dirt()
	_check_world_surfaces()
	await _check_grounding()
	await _check_first_person_key()

	settings.reset_to_defaults()
	DirAccess.remove_absolute(ProjectSettings.globalize_path(TEST_PATH))
	_finish()


func _check_grades() -> void:
	var grey := Color(0.4, 0.4, 0.4)
	var same := Looks.graded(grey, {})
	_check(same.is_equal_approx(grey), "an empty grade changes nothing")
	var shade := Color(0.12, 0.12, 0.12)
	var lifted := Looks.graded(shade, {"lift": 0.3})
	_check(lifted.g > shade.g + 0.01, "lift opens up shade")
	_check(
		Looks.graded(Color(0.45, 0.45, 0.45), {"lift": 0.3}).is_equal_approx(
			Color(0.45, 0.45, 0.45)
		),
		"lift leaves the pivot alone"
	)
	for scene: String in Looks.MAPS:
		var grade: Dictionary = Looks.MAPS[scene].get("grade", {})
		var black := Looks.graded(Color(0, 0, 0), grade)
		var white := Looks.graded(Color(1, 1, 1), grade)
		_check(black.r + black.g + black.b < 0.01, "%s: black stays black" % scene)
		_check(
			absf(white.r - white.g) < 0.02 and absf(white.b - white.g) < 0.02 and white.g > 0.97,
			"%s: white stays white, with no cast" % scene
		)
		# Brightness must rise all the way up, or gradients would band or invert.
		var rising := true
		var last := -1.0
		for i in 65:
			var v := i / 64.0
			var out := Looks.graded(Color(v, v, v), grade)
			var luma := out.r * 0.2126 + out.g * 0.7152 + out.b * 0.0722
			if luma < last - 0.0001:
				rising = false
			last = luma
		_check(rising, "%s: the grade never darkens a brighter grey" % scene)
		var red := Looks.graded(Color(0.8, 0.2, 0.2), grade)
		_check(red.r > red.g and red.r > red.b, "%s: red is still red" % scene)
		var dark := Looks.graded(Color(0.04, 0.04, 0.04), grade)
		_check(dark.g > 0.004, "%s: deep shadows darken but do not clip to black" % scene)
		var hot := Looks.graded(Color(1.0, 0.75, 0.1), grade)
		_check(
			hot.r <= 1.0001 and hot.r > hot.g and hot.g > hot.b,
			"%s: a bright saturated colour fits the range and keeps its hue" % scene
		)


## The renderer reads the table at texel centres (see Looks.texel_input).
func _check_table_sampling() -> void:
	var size := Looks.LUT_SIZE
	_check(is_equal_approx(Looks.texel_input(0), 0.5 / size), "the first texel is half a step in")
	_check(is_equal_approx(Looks.texel_input(size - 1), 1.0), "the last texel is white")
	var slices := Looks.lut_slices({})
	_check(slices.size() == size, "the table has one slice per step of blue")
	var worst := 0.0
	for index: int in [1, size / 2, size - 2]:
		var texel := slices[index].get_pixel(index, index)
		var expected := (index + 0.5) / size
		worst = maxf(worst, absf(texel.r - expected))
		worst = maxf(worst, absf(texel.g - expected))
		worst = maxf(worst, absf(texel.b - expected))
	_check(worst < 0.003, "an empty grade's table is the identity at texel centres")


func _check_looks() -> void:
	for scene: String in Looks.MAPS:
		_check(ResourceLoader.exists(scene), "%s: the map with this look exists" % scene)
		var env := Environment.new()
		for property: String in Looks.MAPS[scene].get("env", {}):
			_check(property in env, "%s: %s is an Environment property" % [scene, property])
		_check(Looks.apply(env, scene), "%s: the look applies" % scene)
		var lut := env.adjustment_color_correction as Texture3D
		_check(
			lut != null and lut.get_width() == Looks.LUT_SIZE and lut.get_depth() == Looks.LUT_SIZE,
			"%s: the grade is a %d-cubed look-up table" % [scene, Looks.LUT_SIZE]
		)
		_check(Looks.lut_for(scene) == lut, "%s: the table is built once" % scene)
		if Looks.MAPS[scene].get("env", {}).has("glow_bloom"):
			_check(is_zero_approx(env.glow_bloom), "%s: bloom lifts only what is bright" % scene)
		var sun := DirectionalLight3D.new()
		var sun_look: Dictionary = Looks.MAPS[scene].get("sun", {})
		for property: String in sun_look:
			_check(property in sun, "%s: %s is a DirectionalLight3D property" % [scene, property])
		_check(
			Looks.apply_sun(sun, scene) != sun_look.is_empty(), "%s: the sun look applies" % scene
		)
		for property: String in sun_look:
			var value: Variant = sun.get(property)
			var wanted: Variant = sun_look[property]
			_check(
				value.is_equal_approx(wanted) if value is Color else is_equal_approx(value, wanted),
				"%s: the sun's %s is set" % [scene, property]
			)
		sun.free()
	var hard := Environment.new()
	Looks.apply(hard, "res://scenes/main.tscn")
	_check(
		hard.tonemap_mode == Environment.TONE_MAPPER_ACES,
		"the Testing Area's hard daylight uses the filmic curve"
	)
	var plain_sun := DirectionalLight3D.new()
	plain_sun.light_energy = 1.7
	_check(
		not Looks.apply_sun(plain_sun, "res://scenes/unlisted.tscn"),
		"an unlisted map's sun has no look"
	)
	_check(is_equal_approx(plain_sun.light_energy, 1.7), "and keeps its authored strength")
	plain_sun.free()
	var plain := Environment.new()
	plain.glow_bloom = 0.04
	_check(not Looks.apply(plain, "res://scenes/unlisted.tscn"), "an unlisted map has no look")
	_check(
		is_equal_approx(plain.glow_bloom, 0.04) and plain.adjustment_color_correction == null,
		"an unlisted map keeps its authored environment"
	)


## Scenes saved by an older bake tool carry the authored values as metadata,
## next to properties that were saved with the Medium preset applied.
func _check_stale_metadata() -> void:
	var env := Environment.new()
	env.volumetric_fog_enabled = false
	env.set_meta(&"_graphics_authored", {"ssao": false, "glow": true, "volumetric_fog": true})
	env.glow_enabled = true
	var world := WorldEnvironment.new()
	world.environment = env
	var sun := DirectionalLight3D.new()
	sun.directional_shadow_max_distance = 72.0
	sun.set_meta(&"_graphics_authored", {"shadow_distance": 90.0})
	root.add_child(world)
	root.add_child(sun)
	_check(
		is_equal_approx(sun.directional_shadow_max_distance, 72.0),
		"Medium shadows reach 80% of the distance the old metadata recorded"
	)
	_check(
		not env.has_meta(&"_graphics_authored") and not sun.has_meta(&"_graphics_authored"),
		"the old metadata is removed, so it is never saved again"
	)
	var settings: Node = root.get_node("Settings")
	settings.set_graphics_preset(2)
	_check(env.volumetric_fog_enabled, "High restores the fog the old metadata recorded")
	_check(is_equal_approx(sun.directional_shadow_max_distance, 90.0), "High shadows at full range")
	settings.set_graphics_preset(1)
	world.free()
	sun.free()


## SDFGI, SSIL, and screen-space reflections cost several milliseconds each
## on the reference card: Low and Medium switch them off, High keeps what the
## map authored.
func _check_live_gi() -> void:
	var env := Environment.new()
	env.sdfgi_enabled = true
	env.ssil_enabled = true
	env.ssr_enabled = true
	var world := WorldEnvironment.new()
	world.environment = env
	root.add_child(world)
	_check(
		not env.sdfgi_enabled and not env.ssil_enabled and not env.ssr_enabled,
		"Medium switches off live GI and screen-space reflections"
	)
	var settings: Node = root.get_node("Settings")
	settings.set_graphics_preset(2)
	_check(
		env.sdfgi_enabled and env.ssil_enabled and env.ssr_enabled,
		"High keeps the live GI and reflections the map authored"
	)
	settings.set_graphics_preset(0)
	_check(not env.sdfgi_enabled, "Low switches off SDFGI")
	settings.set_graphics_preset(1)
	world.free()
	# A map's live extras whose light is also baked show on High only.
	var probe := ReflectionProbe.new()
	probe.add_to_group(GraphicsQuality.HIGH_ONLY, true)
	root.add_child(probe)
	_check(not probe.visible, "a High-only node is hidden on Medium")
	settings.set_graphics_preset(2)
	_check(probe.visible, "and shown on High")
	settings.set_graphics_preset(1)
	probe.free()


func _check_tools_opt_out() -> void:
	GraphicsQuality.managed = false
	var env := Environment.new()
	env.ssao_enabled = true
	env.volumetric_fog_enabled = true
	var world := WorldEnvironment.new()
	world.environment = env
	var sun := DirectionalLight3D.new()
	sun.directional_shadow_max_distance = 100.0
	root.add_child(world)
	root.add_child(sun)
	_check(
		(
			env.volumetric_fog_enabled
			and is_equal_approx(sun.directional_shadow_max_distance, 100.0)
			and not world.is_in_group(&"graphics_adopted")
		),
		"a tool that turns management off keeps the authored values"
	)
	GraphicsQuality.managed = true
	world.free()
	sun.free()


func _check_vitality() -> void:
	var env := Environment.new()
	env.adjustment_enabled = true
	env.adjustment_saturation = 0.9
	env.adjustment_contrast = 1.05
	var world := WorldEnvironment.new()
	world.environment = env
	root.add_child(world)
	var plain_env := Environment.new()
	var plain := WorldEnvironment.new()
	plain.environment = plain_env
	root.add_child(plain)

	GraphicsQuality.set_vitality(self, 0.0)
	_check(env.adjustment_saturation < 0.25, "no health drains the colour")
	_check(env.adjustment_contrast > 1.05, "and hardens the contrast")
	_check(
		plain_env.adjustment_enabled and plain_env.adjustment_saturation < 0.3,
		"a map without adjustments still drains"
	)
	GraphicsQuality.set_vitality(self, 0.5)
	_check(
		env.adjustment_saturation > 0.3 and env.adjustment_saturation < 0.9,
		"half way drains part of the colour"
	)
	GraphicsQuality.set_vitality(self, 1.0)
	_check(
		(
			is_equal_approx(env.adjustment_saturation, 0.9)
			and is_equal_approx(env.adjustment_contrast, 1.05)
		),
		"full health restores the map's own saturation and contrast"
	)
	_check(
		(
			plain_env.adjustment_enabled
			and is_equal_approx(plain_env.adjustment_saturation, 1.0)
			and is_equal_approx(plain_env.adjustment_contrast, 1.0)
			and is_equal_approx(plain_env.adjustment_brightness, 1.0)
		),
		"and leaves a plain map's adjustments on at neutral values"
	)
	world.free()
	plain.free()

	_check(is_equal_approx(Lens.vitality_at(1.0), 1.0), "full health keeps all the colour")
	_check(is_equal_approx(Lens.vitality_at(Lens.DRAIN_START), 1.0), "the drain starts below 70%")
	_check(is_zero_approx(Lens.vitality_at(Lens.DRAIN_END)), "the colour is gone at 10%")
	_check(Lens.vitality_at(0.4) > 0.2 and Lens.vitality_at(0.4) < 0.8, "and fades in between")


func _check_lens(settings: Node) -> void:
	_check(not settings.lens_effects, "lens effects are off by default")
	_check(not settings.motion_blur, "and so is motion blur")
	var lens := Lens.new()
	root.add_child(lens)
	var material: ShaderMaterial = lens.get_child(0).material
	lens.configure(GraphicsQuality.Preset.LOW, true)
	_check(
		(
			lens._mode == Lens.Mode.MOMENTS
			and is_zero_approx(material.get_shader_parameter(&"vignette"))
			and is_zero_approx(material.get_shader_parameter(&"grain"))
		),
		"Low draws the lens only for suppression and death, with no standing vignette or grain"
	)
	lens.configure(GraphicsQuality.Preset.MEDIUM, true)
	_check(material.shader == Lens.LITE, "Medium uses the lens that does not read the screen")
	_check(
		is_equal_approx(material.get_shader_parameter(&"vignette"), Lens.VIGNETTE),
		"with the vignette on"
	)
	lens._use_shader(true)
	_check(
		(
			material.shader == Lens.LITE_SUN
			and is_equal_approx(material.get_shader_parameter(&"vignette"), Lens.VIGNETTE)
		),
		"with the sun in view, Medium switches to the lens with the flare and keeps its settings"
	)
	lens._use_shader(false)
	_check(material.shader == Lens.LITE, "and back once the sun is gone")
	lens.configure(GraphicsQuality.Preset.HIGH, false)
	_check(material.shader == Lens.FULL, "High sharpens")
	_check(
		(
			is_zero_approx(material.get_shader_parameter(&"vignette"))
			and is_zero_approx(material.get_shader_parameter(&"grain"))
			and material.get_shader_parameter(&"sharpen") > 0.0
		),
		"turning lens effects off removes the vignette and grain and keeps sharpening"
	)
	_check(not LensDirt._dirty, "and cleans the glass the bloom shines through")
	var glass := LensDirt.clean().get_data()
	_check(
		(
			glass.size() == LensDirt.build().get_data().size()
			and glass.count(glass[0]) == glass.size()
			and absf(glass[0] / 255.0 - LensDirt.CLEAN) < 0.01
		),
		"clean glass is as bright as the dirt map's clean parts, all over and in every mipmap"
	)
	lens.suppress(0.8)
	lens._process(0.1)
	_check(not lens.get_child(0).visible, "the lens is hidden outside a 3D scene")
	lens.free()

	settings.set_setting(&"lens_effects", false)
	settings.save_settings()
	settings.lens_effects = true
	settings.load_settings()
	_check(not settings.lens_effects, "the lens effects setting round-trips")


## The hurt vignette: nothing at full health, deeper as health drops, and a
## heartbeat that only beats when health is low.
func _check_damage_vignette() -> void:
	_check(is_zero_approx(DamageOverlay.vignette_at(1.0, 0.08)), "full health shows no vignette")
	_check(
		DamageOverlay.vignette_at(0.5, 0.5) > 0.1 and DamageOverlay.vignette_at(0.5, 0.5) < 0.5,
		"half health shows some"
	)
	var calm := absf(DamageOverlay.vignette_at(0.5, 0.08) - DamageOverlay.vignette_at(0.5, 0.6))
	_check(calm < 0.001, "the heart does not beat at half health")
	var beat := DamageOverlay.vignette_at(0.15, 0.08) - DamageOverlay.vignette_at(0.15, 0.6)
	_check(beat > 0.1, "at low health each heartbeat deepens the vignette")
	_check(DamageOverlay.vignette_at(0.0, 0.08) <= 1.0, "and it never passes full strength")


## Eye adaptation opens up in covered shade, holds in open sun, closes down
## into the sun, and only ever scales the exposure each map was graded at.
func _check_eye_adaptation(settings: Node) -> void:
	for scene: String in Looks.MAPS:
		var limits := Looks.adaptation_for(scene)
		if limits.is_empty():
			continue
		var reference: float = limits["reference"]
		var brighter: float = limits["brighter"]
		var darker: float = limits["darker"]
		_check(
			is_zero_approx(EyeAdaptation.target_stops(reference, reference, 0.0, brighter, darker)),
			"%s: the light the map was graded at keeps the graded exposure" % scene
		)
		var covered := EyeAdaptation.light_level(0.0, 0.0)
		var opened := EyeAdaptation.target_stops(covered, reference, 0.0, brighter, darker)
		_check(opened > 0.0, "%s: covered shade opens up" % scene)
		_check(opened <= brighter + 0.001, "%s: by no more than its limit" % scene)
		_check(
			EyeAdaptation.target_stops(1.0, reference, 1.0, brighter, darker) >= -darker - 0.001,
			"%s: looking into the sun closes down no further than its limit" % scene
		)
	_check(
		is_equal_approx(EyeAdaptation.light_level(1.0, 1.0), 1.0),
		"open sky in sunlight is full light"
	)
	_check(
		EyeAdaptation.light_level(0.0, 1.0) < EyeAdaptation.light_level(1.0, 1.0),
		"covered is darker than open"
	)
	_check(
		(
			EyeAdaptation.target_stops(1.0, 1.0, 1.0, 0.8, 0.5)
			< EyeAdaptation.target_stops(1.0, 1.0, 0.0, 0.8, 0.5)
		),
		"looking into the sun closes the eye down"
	)
	_check(
		Looks.adaptation_for("res://scenes/unlisted.tscn").is_empty(),
		"an unlisted map does not adapt"
	)
	var scene_path: String = Looks.MAPS.keys()[0]
	var map := Node3D.new()
	map.scene_file_path = scene_path
	var world := WorldEnvironment.new()
	world.environment = Environment.new()
	map.add_child(world)
	world.owner = map
	root.add_child(map)
	var graded := world.environment.tonemap_exposure
	_check(
		GraphicsQuality.map_scene() == scene_path,
		"the map in play is the one whose environment arrived"
	)
	GraphicsQuality.set_adaptation(self, 1.0)
	_check(
		is_equal_approx(world.environment.tonemap_exposure, graded * 2.0),
		"a stop of adaptation doubles the graded exposure"
	)
	settings.set_graphics_preset(GraphicsQuality.Preset.LOW)
	_check(
		is_equal_approx(world.environment.tonemap_exposure, graded * 2.0),
		"a preset change keeps the adaptation"
	)
	GraphicsQuality.set_adaptation(self, 0.0)
	_check(
		is_equal_approx(world.environment.tonemap_exposure, graded), "and it returns to the grade"
	)
	settings.set_graphics_preset(GraphicsQuality.Preset.MEDIUM)
	map.free()


## The first-person key light grows as the player turns into the sun, always
## comes from above the horizon, and in shade becomes the sky: from above,
## strongest under open sky, weaker under a roof.
func _check_viewmodel_key() -> void:
	_check(
		ViewmodelLight.key_strength(1.0, 1.0) > ViewmodelLight.key_strength(-1.0, 1.0),
		"the key is stronger facing into the sun"
	)
	_check(is_zero_approx(ViewmodelLight.key_strength(1.0, 0.0)), "the sun has no part in shade")
	var key := ViewmodelLight.key_direction(Vector3(0, 0.05, -1).normalized(), Vector3.FORWARD)
	_check(key.y >= ViewmodelLight.MIN_HEIGHT - 0.001, "a low sun still keys from above")
	_check(key.z > 0.0, "a sun in front keys the weapon from the player's side")
	_check(is_zero_approx(ViewmodelLight.sky_strength(1.0, 1.0)), "no sky fill in sunlight")
	_check(
		ViewmodelLight.sky_strength(0.0, 1.0) > ViewmodelLight.sky_strength(0.0, 0.0),
		"the sky fills more under open sky than under a roof"
	)
	_check(ViewmodelLight.sky_strength(0.0, 0.0) > 0.0, "and a little under a roof")
	var open_shade := ViewmodelLight.studio(Color.WHITE, 1.0, Color.WHITE, 2.0, 0.0, 1.0)
	var roofed := ViewmodelLight.studio(Color.WHITE, 1.0, Color.WHITE, 2.0, 0.0, 0.0)
	var sunlit := ViewmodelLight.studio(Color.WHITE, 1.0, Color.WHITE, 2.0, 1.0, 1.0)
	_check(
		roofed.r < open_shade.r and open_shade.r < sunlit.r,
		"the studio highlights dim under a roof and brighten in the sun"
	)
	_check(
		roofed.r > 0.0 and is_zero_approx(roofed.a), "a roof hides the sky but not the highlights"
	)
	_check(is_equal_approx(open_shade.a, 1.0), "open sky overhead")
	var sky := ViewmodelLight.sky_direction(Vector3.FORWARD)
	_check(sky.y > 0.7 and sky.z < 0.0, "the sky fills from above and ahead")
	var shaded := ViewmodelLight.blend(key, Color.ORANGE, 0.0, sky, Color.SKY_BLUE, 1.0)
	_check(
		shaded[0].is_equal_approx(sky) and shaded[1] == Color.SKY_BLUE and shaded[2] == 1.0,
		"in shade the key is the sky's alone"
	)
	var half: Array = ViewmodelLight.blend(key, Color.ORANGE, 1.0, sky, Color.SKY_BLUE, 1.0)
	_check(
		is_equal_approx(half[2], 2.0) and is_equal_approx(half[0].length(), 1.0),
		"stepping into shade the key blends the two, its strength the sum"
	)


## Every graded map gets the shared bloom: only what is brighter than white
## blooms, added like light through a lens, and lit up by the lens dirt.
func _check_bloom_and_dirt() -> void:
	for scene: String in Looks.MAPS:
		var env := Environment.new()
		Looks.apply(env, scene)
		_check(
			env.glow_blend_mode == Environment.GLOW_BLEND_MODE_ADDITIVE,
			"%s: bloom adds light" % scene
		)
		_check(env.glow_hdr_threshold >= 0.8, "%s: only bright pixels bloom" % scene)
		_check(env.glow_map == LensDirt.texture(), "%s: the bloom lights the lens dirt" % scene)
		var flare := Looks.flare_for(scene)
		_check(flare >= 0.0 and flare <= 1.0, "%s: the sun flare is a strength" % scene)
	_check(is_zero_approx(Looks.flare_for("res://scenes/unlisted.tscn")), "no flare by default")
	var dirt := LensDirt.build()
	_check(
		dirt.get_width() == LensDirt.WIDTH and dirt.get_height() == LensDirt.HEIGHT,
		"the lens dirt map has its size"
	)
	_check(dirt.get_data() == LensDirt.build().get_data(), "the lens dirt is the same every build")
	# Clean glass keeps most of the bloom; the dirt only adds to it.
	var lowest := 1.0
	var highest := 0.0
	for y in range(0, dirt.get_height(), 4):
		for x in range(0, dirt.get_width(), 4):
			var value := dirt.get_pixel(x, y).r
			lowest = minf(lowest, value)
			highest = maxf(highest, value)
	_check(absf(lowest - LensDirt.CLEAN) < 0.01, "clean glass is the dimmest part of the dirt")
	_check(highest > LensDirt.CLEAN + 0.1, "the dirt has smudges brighter than clean glass")


## How wet each map is, and how much surface detail each preset draws.
func _check_world_surfaces() -> void:
	_check(is_zero_approx(Looks.wetness_for("res://scenes/main.tscn")), "the Testing Area is dry")
	_check(
		is_zero_approx(Looks.wetness_for("res://scenes/unlisted.tscn")), "maps are dry by default"
	)
	var details: Array[int] = []
	for preset: Dictionary in GraphicsQuality.PRESETS:
		details.append(preset["world_detail"])
	_check(details == [0, 0, 1], "surface detail on High only")
	var wet: Array[int] = []
	for preset: Dictionary in GraphicsQuality.PRESETS:
		wet.append(preset["wet"])
	_check(wet == [1, 2, 2], "plain wet surfaces on Low, rings and reflections from Medium up")
	GraphicsQuality.set_world_detail(1)
	_check(GraphicsQuality.world_detail() == 1, "the world shader compiles its detail in")
	for path: String in GraphicsQuality.WORLD_SHADER_PATHS:
		_check(
			(load(path) as Shader).code.contains("#define WORLD_DETAIL 1\n"),
			"%s: by rewriting its WORLD_DETAIL line" % path
		)
	GraphicsQuality.set_world_detail(0)
	_check(GraphicsQuality.world_detail() == 0, "and out again")
	for level: int in [1, 2]:
		GraphicsQuality.set_world_wet(level)
		_check(
			GraphicsQuality.world_wet() == level and GraphicsQuality.world_detail() == 0,
			"a wet map compiles in wet surfaces (level %d), and only those" % level
		)
	GraphicsQuality.set_world_wet(0)
	_check(GraphicsQuality.world_wet() == 0, "a dry map leaves them out")
	var soft: Array[bool] = []
	for preset: Dictionary in GraphicsQuality.PRESETS:
		soft.append(preset["soft_smoke"])
	_check(soft == [false, false, true], "soft gun smoke on High only")
	GraphicsQuality.set_soft_smoke(true)
	_check(GraphicsQuality.soft_smoke(), "the smoke shader compiles its soft edge in")
	GraphicsQuality.set_soft_smoke(false)
	_check(not GraphicsQuality.soft_smoke(), "and out again")
	for name: StringName in [&"world_wetness", &"world_detail_normal", &"world_wear"]:
		_check(
			ProjectSettings.has_setting("shader_globals/%s" % name),
			"the world shader's global %s is declared" % name
		)
	# Per-material detail strength (tools/world_detail.py DETAIL).
	var strengths := {}
	for path: String in [
		"res://materials/models/tread_plate_0.tres",
		"res://materials/models/concrete_smooth_0.tres",
		"res://materials/models/concrete_stained_0.tres",
		"res://materials/models/painted_metal_0.tres",
	]:
		var detail: Variant = (load(path) as ShaderMaterial).get_shader_parameter(&"detail")
		strengths[path.get_file().get_basename()] = 1.0 if detail == null else float(detail)
	_check(is_zero_approx(strengths["tread_plate_0"]), "tread plate takes no close-up detail")
	_check(
		strengths["painted_metal_0"] < 0.5 and strengths["concrete_smooth_0"] > 0.5,
		"paint takes less close-up detail than concrete"
	)
	_check(strengths["concrete_stained_0"] > 1.0, "rough concrete takes the most")


## One contact shadow per character: a flat patch laid on the ground.
## The first-person arms take the first-person key (a copy of the character
## shader compiled with it); soldiers in the world keep the plain shader.
func _check_first_person_key() -> void:
	var main: Node = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	root.add_child(main)
	await process_frame
	await process_frame
	var player := main.get_node("Player")
	var keyed := 0
	var plain := 0
	for node: Node in main.find_children("*", "MeshInstance3D", true, false):
		var mesh := node as MeshInstance3D
		for surface in mesh.get_surface_override_material_count():
			var material := mesh.get_surface_override_material(surface) as ShaderMaterial
			if material == null or material.shader == null:
				continue
			var code := material.shader.code
			if not "UV2.x * 16.0" in code:
				continue
			var own := player.is_ancestor_of(mesh) and mesh.name == "ArmsFP"
			if own:
				_check("#define VIEWMODEL_KEY" in code, "the first-person arms take the key")
				keyed += 1
			elif not "#define VIEWMODEL_KEY" in code:
				plain += 1
			else:
				_check(false, "%s draws with the first-person key" % mesh.get_path())
	_check(keyed > 0, "the first-person arms draw with the character shader")
	_check(plain > 0, "soldiers in the world draw without the key")
	main.queue_free()
	await process_frame


func _check_grounding() -> void:
	var floor := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(4, 0.2, 4)
	shape.shape = box
	floor.add_child(shape)
	floor.position = Vector3(0, -0.1, 0)
	floor.collision_layer = Grounding.WORLD_LAYER
	root.add_child(floor)
	var rig := Node3D.new()
	root.add_child(rig)
	await physics_frame
	await physics_frame
	Grounding.attach(rig)
	Grounding.attach(rig)
	var patches := rig.find_children("ContactShadow", "", false, false)
	_check(patches.size() == 1, "a character gets one contact shadow")
	var patch := patches[0] as MeshInstance3D if patches.size() == 1 else null
	_check(patch != null, "the contact shadow is a mesh, not a decal")
	if patch != null:
		_check(
			patch.cast_shadow == GeometryInstance3D.SHADOW_CASTING_SETTING_OFF,
			"the contact shadow casts no shadow of its own"
		)
		_check(
			patch.layers & GroundMark.GROUND_LAYERS == 0,
			"no decal lands on the contact shadow: it would turn black"
		)
		_check(
			patch.visible and absf(patch.global_position.y - Grounding.LIFT) < 0.01,
			"the patch lies on the ground under the feet"
		)
		_check(
			is_equal_approx(patch.get_instance_shader_parameter(&"shown"), 1.0),
			"with the feet on the ground, the patch shows in full"
		)
		rig.position = Vector3(0, 0.5, 0)
		patch._place()
		var shown: float = patch.get_instance_shader_parameter(&"shown")
		_check(
			shown < 1.0 and shown > 0.0 and absf(patch.global_position.y - Grounding.LIFT) < 0.01,
			"a jump fades the patch, which stays on the ground"
		)
		rig.position = Vector3.ZERO
		rig.rotation.y = PI / 2
		patch._place()
		var along := -patch.global_basis.z
		_check(
			along.normalized().dot(-rig.global_basis.z) > 0.99,
			"the patch turns to face the way the body faces"
		)
		var standing := Grounding.footprint(0.0, 0.0)
		var crouching := Grounding.footprint(1.0, 0.0)
		var sliding := Grounding.footprint(0.0, 1.0)
		_check(
			crouching["length"] > standing["length"] and sliding["length"] > crouching["length"],
			"the patch lengthens as the body gets low"
		)
		_check(
			sliding["ahead"] < 0.0 and sliding["darkness"] > standing["darkness"],
			"a slide lays a darker patch out behind the feet"
		)
		_check(
			absf(along.length() - float(standing["length"])) < 0.01,
			"standing, the patch is the standing footprint"
		)
		await _check_sun(rig, patch)
		rig.position = Vector3(10, 0, 0)
		patch._place()
		_check(not patch.visible, "with no ground under the feet, there is no patch")
		_check(patch.visibility_range_end > 0.0, "far contact shadows are not drawn")
	rig.free()
	floor.free()


## In direct sun the patch fades to a core; under a roof it is full.
func _check_sun(rig: Node3D, patch: MeshInstance3D) -> void:
	var sun := DirectionalLight3D.new()
	sun.shadow_enabled = true
	root.add_child(sun)
	sun.add_to_group(&"graphics_adopted")
	sun.look_at(Vector3(-1, -2, -1))
	rig.position = Vector3.ZERO
	for i in 30:
		patch._place()
	_check(patch.get_instance_shader_parameter(&"sunlit") > 0.95, "in open sun the patch knows it")
	var roof := StaticBody3D.new()
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(30, 0.2, 30)
	shape.shape = box
	roof.add_child(shape)
	roof.position = Vector3(0, 3, 0)
	roof.collision_layer = Grounding.WORLD_LAYER
	root.add_child(roof)
	await physics_frame
	patch._place()
	patch._place()
	var easing: float = patch.get_instance_shader_parameter(&"sunlit")
	_check(easing < 0.95 and easing > 0.05, "stepping into shade fades the patch back in")
	for i in 30:
		patch._place()
	_check(patch.get_instance_shader_parameter(&"sunlit") < 0.05, "in shade the patch is full")
	roof.free()
	sun.free()


func _check(condition: bool, label: String) -> void:
	print("%s %s" % ["PASS" if condition else "FAIL", label])
	if not condition:
		_failures.append(label)


func _finish() -> void:
	print("graphics test: %d failure(s)" % _failures.size())
	quit(1 if _failures.size() > 0 else 0)
