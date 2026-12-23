extends SceneTree
## Headless test of the world's own sounds: outdoors, gusts and creaks play now
## and then; a map with a distant battle hears far bursts, and one without hears
## none; the town preset has its own beds, rooms, and placed sounds.
## Run from the repo root: godot --headless --path godot --script res://tests/world_audio_test.gd

var _failures: PackedStringArray = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	await _check_world()
	await _check_town()
	_finish()


func _check_world() -> void:
	var level := Node3D.new()
	root.add_child(level)
	var camera := Camera3D.new()
	level.add_child(camera)
	camera.make_current()
	var battle := Soundscape.new()
	battle.distant_battle = true
	level.add_child(battle)
	var quiet := Soundscape.new()
	quiet.outdoor = ""
	quiet.indoor = ""
	level.add_child(quiet)
	await _seconds(45.0)
	_check(
		battle.one_shots_heard() >= 2, "gusts and creaks outdoors (%d)" % battle.one_shots_heard()
	)
	_check(battle.battle_heard() >= 5, "a distant battle (%d sounds)" % battle.battle_heard())
	_check(quiet.battle_heard() == 0, "no battle on a map without one")
	var player := battle.get_node("DistantBattle") as AudioStreamPlayer3D
	_check(
		player.global_position.length() > 200.0,
		"the battle is far beyond the map (%.0f m)" % player.global_position.length()
	)
	level.queue_free()
	await _seconds(0.1)


## A map picks the town with `preset`, names a room's bed on its reverb zone,
## and puts a radio where its marker is.
func _check_town() -> void:
	var level := Node3D.new()
	root.add_child(level)
	var camera := Camera3D.new()
	level.add_child(camera)
	camera.make_current()
	var shop := ReverbZone.new()
	shop.size = Vector3(8, 4, 8)
	shop.bed = "town_tile"
	shop.position = Vector3(50, 0, 0)
	level.add_child(shop)
	var radio := Marker3D.new()
	radio.add_to_group("sound_radio")
	level.add_child(radio)
	var town := Soundscape.new()
	town.preset = "town"
	level.add_child(town)
	await _seconds(60.0)
	var beds := town.beds()
	_check(
		(
			beds.size() == 2
			and beds[0].stream.resource_path.ends_with("/town.ogg")
			and beds[1].stream.resource_path.ends_with("/town_plaster.ogg")
		),
		"the town's own beds, outdoors and in"
	)
	_check(town.one_shots_heard() >= 4, "the town moves (%d sounds)" % town.one_shots_heard())
	_check(
		town.emitters().size() == 1 and town.emitters()[0].get_parent() == radio,
		"a radio plays from its marker"
	)
	_check(town.room_bed().name == "", "no room's bed in the street")
	camera.position = Vector3(50, 1, 0)
	await _seconds(4.0)
	var room := town.room_bed()
	_check(
		room.name == "town_tile" and room.level > 0.95,
		"the tiled shop has its own air (%s %.2f)" % [room.name, room.level]
	)
	_check(
		beds[1].volume_db < -40.0, "in place of the plaster room's (%.0f dB)" % beds[1].volume_db
	)
	camera.position = Vector3.ZERO
	await _seconds(4.0)
	_check(town.room_bed().level < 0.05 and town.indoors() < 0.05, "back in the street")
	level.queue_free()
	await _seconds(0.1)
	for sound: String in ["town_courtyard", "town_awning", "town_flies"]:
		_check(
			ResourceLoader.exists("res://assets/audio/ambience/%s.ogg" % sound), sound + " exists"
		)


func _seconds(seconds: float) -> void:
	for i in maxi(1, int(seconds * Engine.physics_ticks_per_second)):
		await process_frame


func _check(condition: bool, message: String) -> void:
	if condition:
		print("PASS ", message)
	else:
		_failures.append(message)
		print("FAIL ", message)


func _finish() -> void:
	print("world audio test: %d failure(s)" % _failures.size())
	quit(0 if _failures.is_empty() else 1)
