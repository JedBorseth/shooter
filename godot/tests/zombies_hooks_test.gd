extends SceneTree
## Headless test of Zombies' sound and art hooks: the sound table names
## the shipped files (`scripts/zombies_audio.gd`), every stream imports,
## a cue whose file is missing is silent and raises no error, and the
## machines carry their optional-art decals, hidden while the art is missing.
## godot --headless --path godot --script res://tests/zombies_hooks_test.gd

const Audio := preload("res://scripts/zombies_audio.gd")

## Every file under assets/audio/zombies/ a hook plays ("_N": numbered).
const FILES := [
	"music/round_start",
	"music/round_end",
	"music/game_over",
	"world/drink_cap",
	"world/drink_gulp",
	"world/drink_smash",
	"crate/lid_open",
	"crate/spin",
	"crate/reveal",
	"crate/lid_close",
	"crate/laugh",
	"crate/thud",
	"powerups/spawn",
	"powerups/loop",
	"powerups/pickup",
	"powerups/expire",
	"powerups/nuke",
	"points/purchase",
	"points/denied",
	"barriers/board_tear_N",
	"barriers/board_nail_N",
	"world/rubble",
	"world/door",
	"world/lever",
	"world/power",
	"hounds/growl_N",
	"hounds/bark_N",
	"hounds/lightning",
	"world/fence_zap",
	"world/forge_whir",
	"world/forge_ding",
	"world/last_stand_down",
	"world/last_stand_revive",
]
const DRINKS := ["bulwark", "second_wind", "quickload", "hair_trigger", "long_stride"]

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var stems: Array = Audio.SOUNDS.values()
	for file: String in FILES:
		_check(stems.has(file), "the sound table plays %s.ogg" % file)
		_check(Audio.stream(file) != null, "Godot imports %s" % file)
	for stem: String in stems:
		_check(FILES.has(stem), "%s is one of the Zombies audio files" % stem)
	_check(Audio.JINGLE % "bulwark" == "perks/jingle_bulwark", "jingles are perks/jingle_<drink>")

	# A cue with no file is silent, and nothing breaks.
	var holder := Node3D.new()
	root.add_child(holder)
	for cue: String in Audio.SOUNDS:
		var sound := Audio.cue(holder, cue)
		_check(sound.playing, "%s starts playback with its shipped stream" % cue)
		sound.stop()
	var player := Audio.cue(holder, "NoSuchCue", "world/no_such_sound")
	_check(player != null and player.stream == null, "a missing file leaves the cue silent")
	_check(not player.playing, "and it does not play")
	var flat := Audio.ui(holder, "NoSuchCue2")
	_check(flat != null and flat.stream == null, "a missing HUD cue is silent too")

	for key: String in DRINKS:
		var jingle := Audio.cue(holder, "Jingle_" + key, Audio.JINGLE % key)
		_check(jingle.playing, "the %s jingle starts playback" % key)
		jingle.stop()
		var machine := (
			(load("res://scenes/zombies/drink_machine.tscn") as PackedScene).instantiate()
		)
		machine.set("drink", key)
		root.add_child(machine)
		await process_frame
		var decals := machine.find_children("*", "Decal", true, false)
		_check(decals.size() == 2, "the %s machine has a panel and a header decal" % key)
		for decal: Decal in decals:
			var has_art: bool = decal.call("has_art")
			_check(decal.visible == has_art, "%s shows only with its art" % decal.name)
		_check(
			machine.find_children("*", "MeshInstance3D", true, false).size() > 0,
			"the %s machine builds its cabinet" % key
		)
		machine.queue_free()

	var door := (load("res://scenes/zombies/door.tscn") as PackedScene).instantiate()
	door.set("kind", "shutter")
	door.set("width", 3.6)
	root.add_child(door)
	await process_frame
	var shape := (door.get_node("Collision") as CollisionShape3D).shape as BoxShape3D
	_check(is_equal_approx(shape.size.x, 3.6), "a door's block is as wide as its opening")
	_check(door.get_node_or_null("Debris/Shutter") != null, "a shutter door shows a shutter")
	_check(not (door.get_node("Debris/Barricade") as Node3D).visible, "and no debris")
	print("zombies hooks test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)


func _check(ok: bool, what: String) -> void:
	if ok:
		print("PASS ", what)
	else:
		_failures += 1
		push_error("FAIL " + what)
