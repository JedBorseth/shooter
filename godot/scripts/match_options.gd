extends RefCounted
## The matches the title screen can start: the three ranked modes, how well
## the bots play, and the options `Net.start_local_match` takes for them.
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
## Bots in a local match: with you, four a side.
const BOTS := 7


## The match `Net.start_local_match` takes for `mode` against bots of `skill`
## (an index into BOT_SKILLS).
static func options(mode: String, skill: int) -> Dictionary:
	return {"mode": mode, "map": Maps.PLAYED, "bots": BOTS, "bot_skill": BOT_SKILLS[skill][1]}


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
