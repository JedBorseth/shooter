extends SceneTree
## Headless test of the sounds a map places (`AmbientSound`, played by its
## `Soundscape`): nothing starts without a camera, as on the dedicated server;
## only loops in reach play, the nearest eight at most, on the Ambience bus; a
## loop walked away from fades and stops; one-shots come one at a time and only
## in reach; rain gives way to the sound of the roof overhead; and every sound
## Breakwater's scene places has its files.
## Run from the repo root: godot --headless --path godot --script res://tests/ambient_sound_test.gd

const AMBIENCE := "res://assets/audio/ambience/"
const LOOP_VOICES := 8
const ONE_SHOT_GAP := 2.5

var _step := 1.0 / Engine.physics_ticks_per_second
var _failures: PackedStringArray = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	await _check_loops()
	await _check_one_shots()
	await _check_rain()
	_check_breakwater()
	_finish()


func _check_loops() -> void:
	var level := Node3D.new()
	root.add_child(level)
	# Twelve along x, 1 m apart, and one far down the quay.
	for i in 12:
		_place(level, "harbour_lap_1", Vector3(i, 0, 0), 20.0)
	_place(level, "harbour_halyard_1", Vector3(100, 0, 0), 15.0)
	var scape := Soundscape.new()
	scape.outdoor = "harbour"
	scape.one_shots = false
	level.add_child(scape)
	await _seconds(1.0)
	_check(scape.emitters().is_empty() and scape.beds().is_empty(), "nothing starts with no camera")

	var camera := Camera3D.new()
	level.add_child(camera)
	camera.make_current()
	await _seconds(2.0)
	var loops := scape.emitters()
	_check(loops.size() == 13, "every placed loop is found, got %d" % loops.size())
	_check(_playing(loops) == range(LOOP_VOICES), "the nearest eight play: %s" % [_playing(loops)])
	for player: AudioStreamPlayer3D in loops.slice(0, LOOP_VOICES):
		_check(player.bus == &"Ambience", "a loop plays on Ambience, got %s" % player.bus)
		_check(
			is_equal_approx(player.volume_db, -20.0), "at its level, got %.1f" % player.volume_db
		)
		_check(player.max_distance == 20.0, "to its reach")

	camera.position = Vector3(100, 0, 0)
	await _seconds(0.4)
	_check(loops[0].playing and loops[0].volume_db < -20.0, "a loop left behind fades first")
	await _seconds(1.6)
	_check(_playing(loops) == [12], "then only the one in reach plays: %s" % [_playing(loops)])
	camera.position = Vector3(300, 0, 0)
	await _seconds(2.0)
	_check(_playing(loops).is_empty(), "none out of reach: %s" % [_playing(loops)])
	level.queue_free()
	await _seconds(0.1)


func _check_one_shots() -> void:
	var level := Node3D.new()
	root.add_child(level)
	var camera := Camera3D.new()
	level.add_child(camera)
	camera.make_current()
	# Far more often than any map would, to see them keep apart.
	for i in 4:
		var gull := _place(level, "harbour_gull", Vector3(0, 20, -20), 0.0)
		gull.every = Vector2(1.0, 2.0)
		gull.scatter = 10.0
	var away := _place(level, "harbour_timber", Vector3(200, 0, 0), 20.0)
	away.every = Vector2(1.0, 2.0)
	var scape := Soundscape.new()
	scape.outdoor = ""
	scape.indoor = ""
	scape.one_shots = false
	level.add_child(scape)
	var heard := 0
	var last := -100.0
	var closest := 100.0
	var farthest := 0.0
	for i in 40 * Engine.physics_ticks_per_second:
		await process_frame
		if scape.placed_heard() == heard:
			continue
		heard = scape.placed_heard()
		closest = minf(closest, i * _step - last)
		last = i * _step
		for voice: AudioStreamPlayer3D in scape.sparse_voices():
			if voice.playing:
				farthest = maxf(farthest, voice.global_position.distance_to(Vector3(0, 20, -20)))
				# Audio keeps wall-clock time, and the test runs faster than that.
				voice.stop()
	_check(heard >= 8, "one-shots play (%d in 40 s)" % heard)
	_check(closest >= ONE_SHOT_GAP - 0.05, "no two within %.1f s (%.2f)" % [ONE_SHOT_GAP, closest])
	_check(farthest > 0.5 and farthest <= 10.01, "scattered about their place (%.1f m)" % farthest)
	_check(scape.emitters().is_empty(), "a one-shot is not a loop")
	level.queue_free()
	await _seconds(0.1)

	# Alone, the one out of reach is never heard.
	level = Node3D.new()
	root.add_child(level)
	camera = Camera3D.new()
	level.add_child(camera)
	camera.make_current()
	_place(level, "harbour_timber", Vector3(200, 0, 0), 20.0).every = Vector2(1.0, 2.0)
	scape = Soundscape.new()
	scape.one_shots = false
	level.add_child(scape)
	await _seconds(10.0)
	_check(scape.placed_heard() == 0, "nothing from out of reach (%d)" % scape.placed_heard())
	level.queue_free()
	await _seconds(0.1)


## In the open the rain falls; under sheet metal it drums; under slates it is a
## mutter; half under a roof, some of each; a named room is metal whatever its
## collision says.
func _check_rain() -> void:
	var level := Node3D.new()
	root.add_child(level)
	var camera := Camera3D.new()
	level.add_child(camera)
	camera.make_current()
	_roof(level, Vector3(20, 3, 0), "metal")
	_roof(level, Vector3(40, 3, 0), "tile")
	_roof(level, Vector3(60, 3, 0), "concrete")
	var scape := Soundscape.new()
	scape.outdoor = ""
	scape.indoor = ""
	scape.one_shots = false
	scape.rain = "rain"
	scape.metal_roofs = [AABB(Vector3(57, -1, -3), Vector3(6, 5, 6))] as Array[AABB]
	level.add_child(scape)
	await _seconds(0.1)
	var beds := scape.rain_beds()
	_check(beds.size() == 3, "rain has its three beds, got %d" % beds.size())
	if beds.size() == 3:
		_check(beds[0].bus == &"Ambience (outdoor)", "walls muffle the rain outside")
		var open := await _rain_at(camera, beds, 0.0)
		_check(is_equal_approx(open[0], scape.rain_db), "in the open: %s" % [open])
		_check(open[1] <= -60.0 and open[2] <= -60.0, "no roof in the open: %s" % [open])
		var metal := await _rain_at(camera, beds, 20.0)
		_check(absf(metal[1] - scape.rain_metal_db) < 0.5, "under metal it drums: %s" % [metal])
		_check(metal[0] < open[0] - 5.0 and metal[2] < -50.0, "and little else: %s" % [metal])
		var slate := await _rain_at(camera, beds, 40.0)
		_check(absf(slate[2] - scape.rain_roof_db) < 0.5, "under slates: %s" % [slate])
		_check(slate[1] < -50.0, "slates do not drum: %s" % [slate])
		var edge := await _rain_at(camera, beds, 22.5)
		_check(edge[1] > -40.0 and edge[1] < metal[1] - 0.5, "at a roof's edge: %s" % [edge])
		var named := await _rain_at(camera, beds, 60.0)
		_check(absf(named[1] - scape.rain_metal_db) < 0.5, "a named room drums: %s" % [named])
	level.queue_free()
	await _seconds(0.1)


## The levels of the rain's beds after standing at `x` for a while.
func _rain_at(camera: Camera3D, beds: Array, x: float) -> Array:
	camera.position = Vector3(x, 0, 0)
	await _seconds(4.0)
	return beds.map(func(bed: AudioStreamPlayer) -> float: return bed.volume_db)


func _roof(level: Node3D, at: Vector3, surface: String) -> void:
	var body := StaticBody3D.new()
	body.set_meta("surface", surface)
	var shape := CollisionShape3D.new()
	shape.shape = BoxShape3D.new()
	shape.shape.size = Vector3(6, 0.2, 6)
	body.add_child(shape)
	level.add_child(body)
	body.position = at


## Reads the scene as text: loading the map takes far longer than this needs.
func _check_breakwater() -> void:
	var text := FileAccess.get_file_as_string("res://scenes/breakwater.tscn")
	var bed := RegEx.create_from_string('type="Soundscape"[^\\[]*?outdoor = "(\\w+)"').search(text)
	_check(bed != null and _has_files(bed.get_string(1)), "Breakwater's bed exists")
	var placed := RegEx.create_from_string(
		'name="(\\w+)" type="AmbientSound"[^\\[]*?\\nsound = "(\\w+)"'
	)
	var found := placed.search_all(text)
	_check(found.size() >= 20, "Breakwater places its sounds, got %d" % found.size())
	for hit in found:
		_check(
			_has_files(hit.get_string(2)), "%s has its %s" % [hit.get_string(1), hit.get_string(2)]
		)


func _has_files(sound: String) -> bool:
	return (
		ResourceLoader.exists(AMBIENCE + sound + ".ogg")
		or ResourceLoader.exists(AMBIENCE + sound + "_1.ogg")
	)


func _place(level: Node3D, sound: String, at: Vector3, reach: float) -> AmbientSound:
	var place := AmbientSound.new()
	place.sound = sound
	place.level_db = -20.0
	place.reach = reach
	level.add_child(place)
	place.position = at
	return place


func _playing(loops: Array) -> Array:
	return range(loops.size()).filter(func(i: int) -> bool: return loops[i].playing)


func _seconds(seconds: float) -> void:
	for i in roundi(seconds / _step):
		await process_frame


func _check(ok: bool, what: String) -> void:
	if ok:
		return
	_failures.append(what)
	print("FAIL: ", what)


func _finish() -> void:
	if _failures.is_empty():
		print("ambient sound test passed")
		quit(0)
	else:
		print("%d failures" % _failures.size())
		quit(1)
