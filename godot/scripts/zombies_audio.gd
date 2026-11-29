extends RefCounted
## Zombies' sound hooks. Every cue names an Ogg under
## `res://assets/audio/zombies/` (the table below); a stem ending in `_N` is
## a set of variations (`_1`, `_2`, ...), one picked at random each time. A
## cue can also be given a stream by hand: a player node of the cue's name
## under the machine, with its `stream` set, wins over the file. A missing
## file is never an error: the cue is silent until its file lands.

const DIRECTORY := "res://assets/audio/zombies/"

## Cue -> file stem under DIRECTORY.
const SOUNDS := {
	# Music stings (HUD).
	"RoundStart": "music/round_start",
	"RoundEnd": "music/round_end",
	"GameOver": "music/game_over",
	# Points (HUD).
	"Purchase": "points/purchase",
	"Denied": "points/denied",
	# Drinking, in first person (HUD): cap off, gulps, the bottle tossed.
	"DrinkCap": "world/drink_cap",
	"DrinkGulp": "world/drink_gulp",
	"DrinkSmash": "world/drink_smash",
	# Power-ups: the token (positional) and the team's pickups (HUD).
	"PowerUpSpawn": "powerups/spawn",
	"PowerUpLoop": "powerups/loop",
	"PowerUpPickup": "powerups/pickup",
	"PowerUpExpire": "powerups/expire",
	"Nuke": "powerups/nuke",
	# The mystery crate.
	"CrateOpen": "crate/lid_open",
	"CrateSpin": "crate/spin",
	"CrateReveal": "crate/reveal",
	"CrateClose": "crate/lid_close",
	"CrateLaugh": "crate/laugh",
	"CrateThud": "crate/thud",
	# Windows, doors, power.
	"BarrierTear": "barriers/board_tear_N",
	"BarrierRebuild": "barriers/board_nail_N",
	"DebrisClear": "world/rubble",
	"DoorOpen": "world/door",
	"Lever": "world/lever",
	"Power": "world/power",
	# Hounds.
	"HoundGrowl": "hounds/growl_N",
	"HoundBark": "hounds/bark_N",
	"HoundArrival": "hounds/lightning",
	# Machines and last stand.
	"FenceZap": "world/fence_zap",
	"ForgeWork": "world/forge_whir",
	"ForgeDone": "world/forge_ding",
	"LastStandDown": "world/last_stand_down",
	"LastStandRevive": "world/last_stand_revive",
}

## The perk jingle of drink `key` ("bulwark", "second_wind", ...).
const JINGLE := "perks/jingle_%s"


## The stream for file stem `stem` (or null when none of its files exist).
static func stream(stem: String, looping := false) -> AudioStream:
	if stem.ends_with("_N"):
		var base := DIRECTORY + stem.trim_suffix("_N") + "_%d.ogg"
		var random := AudioStreamRandomizer.new()
		random.random_pitch = 1.04
		var i := 1
		while ResourceLoader.exists(base % i):
			random.add_stream(-1, load(base % i) as AudioStream)
			i += 1
		return random if random.streams_count > 0 else null
	var path := DIRECTORY + stem + ".ogg"
	if not ResourceLoader.exists(path):
		return null
	var ogg := load(path) as AudioStreamOggVorbis
	if ogg == null:
		return load(path) as AudioStream
	if looping:
		ogg = ogg.duplicate() as AudioStreamOggVorbis
		ogg.loop = true
	return ogg


## Plays cue `cue_name` at `parent` (a positional player, made on first use).
## `stem` overrides the table (the perk jingles).
static func cue(
	parent: Node3D, cue_name: String, stem := "", looping := false
) -> AudioStreamPlayer3D:
	var player := parent.get_node_or_null(cue_name) as AudioStreamPlayer3D
	if player == null:
		player = AudioStreamPlayer3D.new()
		player.name = cue_name
		player.bus = &"Effects"
		player.unit_size = 6.0
		parent.add_child(player)
	if player.stream == null:
		player.stream = stream(stem if not stem.is_empty() else SOUNDS.get(cue_name, ""), looping)
	if player.stream != null and player.is_inside_tree():
		player.play()
	return player


## Plays cue `cue_name` flat, on the UI bus (the HUD's stings).
static func ui(parent: Node, cue_name: String) -> AudioStreamPlayer:
	var player := parent.get_node_or_null(cue_name) as AudioStreamPlayer
	if player == null:
		player = AudioStreamPlayer.new()
		player.name = cue_name
		player.bus = &"UI"
		parent.add_child(player)
	if player.stream == null:
		player.stream = stream(SOUNDS.get(cue_name, ""))
	if player.stream != null and player.is_inside_tree():
		player.play()
	return player
