extends RefCounted
## The matches the title screen can start: the three ranked modes, on
## which map, how well the bots play, and the options `Net.start_local_match` takes for them.
##
## Load it with `preload`; everything here is static.

const Maps := preload("res://scripts/maps.gd")
## Each mode in menu order: its id, its name, and what wins it.
const MODES: Array[Dictionary] = [
	{
		"id": "hardpoint",
		"name": "Hardpoint",
		"line": "Hold the hill to score. It moves every 60 seconds.",
	},
	{
		"id": "snd",
		"name": "Search and Destroy",
		"line": "One life a round. Plant the bomb, or stop the plant.",
	},
	{
		"id": "dom",
		"name": "Domination",
		"line": "Capture and hold flags A, B, and C.",
	},
]
## Bot difficulty as `Settings.bot_skill` counts it: [name, the server's name].
const BOT_SKILLS := [["Easy", "easy"], ["Normal", "normal"], ["Hard", "hard"]]
## `Settings.map_choice` when the maps take turns, a match each.
const ROTATE := "rotate"
## Bots in a local match: with you, four a side.
const BOTS := 7


## The match `Net.start_local_match` takes for `mode` on `map` against bots of
## `skill` (an index into BOT_SKILLS).
static func options(mode: String, map: String, skill: int) -> Dictionary:
	return {"mode": mode, "map": map, "bots": BOTS, "bot_skill": BOT_SKILLS[skill][1]}


## The choices of map in menu order, each [id, name]: every map in the
## rotation, then the rotation itself.
static func map_choices() -> Array:
	var choices := Maps.ROTATION.map(func(id: String) -> Array: return [id, Maps.display_name(id)])
	choices.append([ROTATE, "Rotate"])
	return choices


## The map the next match is on, for `choice` (a map's id or ROTATE) when the
## last one was on `last`: the one chosen, else the one after `last`, and the
## first for a player who has played none.
static func next_map(choice: String, last: String) -> String:
	if Maps.ROTATION.has(choice):
		return choice
	return Maps.ROTATION[(Maps.ROTATION.find(last) + 1) % Maps.ROTATION.size()]


## `mode` if it is one of MODES, else the first.
static func known(mode: String) -> String:
	for entry: Dictionary in MODES:
		if entry.id == mode:
			return mode
	return MODES[0].id


## The mode after `mode` in menu order, round to the first again.
static func after(mode: String) -> String:
	for i in MODES.size():
		if MODES[i].id == mode:
			return MODES[(i + 1) % MODES.size()].id
	return MODES[0].id


static func mode_name(mode: String) -> String:
	for entry: Dictionary in MODES:
		if entry.id == mode:
			return entry.name
	return ""
