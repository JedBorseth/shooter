extends SceneTree
## Headless test for the rain (docs/art-direction.md "Rain"): a wet map has it
## and a dry one does not, the cover map knows roofs, open ground, and water,
## no drop lands on the lens indoors or near the crosshair, the presets switch
## the wet surfaces, and the dedicated server throws the rain away. That the
## cover map is current is tools/test_breakwater_layout.py's to check.
## Run from the repo root: godot --headless --path godot --script res://tests/rain_test.gd

const GraphicsQuality := preload("res://scripts/graphics.gd")
const LensDrops := preload("res://scripts/lens_drops.gd")
const Looks := preload("res://scripts/looks.gd")
const WET_MAP := "res://scenes/breakwater.tscn"
const DRY_MAP := "res://scenes/main.tscn"
const SCREEN := Vector2(1920.0, 1080.0)

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_check_lens_rate()
	_check_lens_beads()
	_check_presets()
	await _check_maps()
	print("rain test: %d failure(s)" % _failures)
	for i in 4:
		await process_frame
	quit(1 if _failures else 0)


func _check_lens_rate() -> void:
	var rest := LensDrops.rate(1.0, 0.0, 0.0, 0.0)
	_check(rest > 0.0, "drops land on the lens in the open")
	_check(is_zero_approx(LensDrops.rate(0.0, 1.0, 6.0, 0.0)), "and none under a roof")
	_check(LensDrops.rate(1.0, 0.7, 0.0, 0.0) > rest * 1.5, "looking up brings more")
	_check(LensDrops.rate(1.0, 0.0, 6.0, 0.0) > rest * 1.5, "so does a sprint")
	_check(LensDrops.rate(1.0, 0.0, 0.0, 1.0) < rest * 0.25, "aiming brings far fewer")


func _check_lens_beads() -> void:
	var lens := LensDrops.new()
	var nearest := INF
	for i in 60 * 40:
		lens.advance(1.0 / 60.0, 1.0, 0.8, 6.0, 0.0, SCREEN)
		for bead: Vector4 in lens.beads:
			if bead.w > 0.0:
				nearest = minf(nearest, Vector2(bead.x, bead.y).length() - bead.z)
	_check(lens.count() > 5, "a soaked lens carries several beads (%d)" % lens.count())
	_check(nearest > 0.2, "none comes near the crosshair (%.2f screen heights)" % nearest)
	var strongest := 0.0
	for i in 30:
		lens.advance(1.0 / 60.0, 1.0, 0.0, 0.0, 1.0, SCREEN)
	for bead: Vector4 in lens.beads:
		strongest = maxf(strongest, bead.w)
	_check(strongest <= LensDrops.AIM_STRENGTH + 0.01, "aiming down sights fades them")
	for i in ceili(60 * (LensDrops.DRY_TIME + 0.2)):
		lens.advance(1.0 / 60.0, 0.0, 0.8, 6.0, 0.0, SCREEN)
	_check(lens.count() == 0 and not lens.visible, "and under a roof the lens dries in seconds")
	lens.free()


func _check_presets() -> void:
	for level: int in [1, 2, 0]:
		GraphicsQuality.set_world_wet(level)
		for path: String in GraphicsQuality.WORLD_SHADER_PATHS:
			_check(
				(load(path) as Shader).code.contains("#define WORLD_WET %d\n" % level),
				"%s compiles at wet level %d" % [path, level]
			)
	for layer: Array in [Rain.DROPS, Rain.SHEETS, Rain.SPLASHES]:
		_check(layer[0] > 0, "it still rains on Low")
		_check(layer[0] < layer[1] and layer[1] < layer[2], "and harder on each better preset")


func _check_maps() -> void:
	_check(Looks.wetness_for(WET_MAP) > 0.5, "Breakwater is wet")
	_check(is_zero_approx(Looks.wetness_for(DRY_MAP)), "the Testing Area is dry")
	var dry: Node = (load(DRY_MAP) as PackedScene).instantiate()
	_check(dry.get_node_or_null("Rain") == null, "and has no rain")
	dry.free()
	_check(not Rain.is_raining(), "nothing rains before a wet map loads")
	_check(is_zero_approx(Rain.under_cover(Vector3.ZERO)), "a dry map shelters nobody")

	var scene: Node = (load(WET_MAP) as PackedScene).instantiate()
	var rain := scene.get_node("Rain") as Rain
	scene.remove_child(rain)
	rain.owner = null
	root.add_child(rain)
	await process_frame
	_check(Rain.is_raining(), "it rains on Breakwater")
	_check_cover(rain.map)
	rain.free()
	_check(not Rain.is_raining(), "and stops when the map is left")

	var served: Node = (load(WET_MAP) as PackedScene).instantiate()
	served.call("prepare_server")
	_check(served.get_node_or_null("Rain") == null, "the dedicated server frees the rain")
	served.free()
	scene.free()


func _check_cover(map: RainMap) -> void:
	var sheltered := 0
	var open := 0
	var pools := 0
	for x in range(int(map.area.position.x) + 1, int(map.area.end.x)):
		for z in range(int(map.area.position.y) + 1, int(map.area.end.y)):
			var cover := Rain.under_cover(Vector3(x, 0.1, z))
			sheltered += 1 if cover > 0.99 else 0
			open += 1 if cover < 0.01 else 0
			pools += 1 if Rain.pool_depth(Vector2(x, z)) > 0.5 else 0
	_check(sheltered > 500, "the map has dry ground under its roofs (%d m2)" % sheltered)
	_check(open > 1000, "and open ground (%d m2)" % open)
	_check(pools > 100, "with puddles on it (%d m2)" % pools)
	_check(Rain.under_cover(Vector3(-24.0, 0.2, -15.0)) > 0.9, "the fish market is dry inside")
	_check(Rain.under_cover(Vector3(-34.0, 0.1, -5.0)) < 0.1, "the lane beside it is not")
	_check(map.drips.size() > 0 and map.drips.size() % 5 == 0, "eaves drip")
	_check(map.water.size() > 0 and map.water.size() % 4 == 0, "craters hold water")
	for i in range(0, map.water.size(), 4):
		var at := Vector3(map.water[i], map.water[i + 1], map.water[i + 2])
		_check(Rain.in_water(at), "crater %d is flooded" % (i / 4))
		_check(is_equal_approx(Rain.water_level(at), at.y), "to its own level")


func _check(ok: bool, what: String) -> void:
	if not ok:
		_failures += 1
		printerr("FAIL: ", what)
