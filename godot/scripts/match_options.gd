extends RefCounted
## The matches the title screen can start: the three ranked modes, how well
## the bots play, and the options `Net.start_local_match` takes for them.
##
## Load it with `preload`; everything here is static.

## Each mode in menu order: its id, its name, what wins it, and its picture.
const MODES: Array[Dictionary] = [
	{
		"id": "hardpoint",
		"name": "Hardpoint",
		"line": "Hold the hill to score. It moves every 60 seconds.",
		"picture": "res://assets/ui/maps/hardpoint.jpg",
	},
	{
		"id": "snd",
		"name": "Search and Destroy",
		"line": "One life a round. Plant the bomb, or stop the plant.",
		"picture": "res://assets/ui/maps/snd.jpg",
	},
	{
		"id": "dom",
		"name": "Domination",
		"line": "Capture and hold flags A, B, and C.",
		"picture": "res://assets/ui/maps/dom.jpg",
	},
]
## Bot difficulty as `Settings.bot_skill` counts it: [name, the server's name].
const BOT_SKILLS := [["Easy", "easy"], ["Normal", "normal"], ["Hard", "hard"]]
## Bots in a local match: with you, four a side.
const BOTS := 7
const MAP := "breakwater"


## The match `Net.start_local_match` takes for `mode` against bots of `skill`
## (an index into BOT_SKILLS).
static func options(mode: String, skill: int) -> Dictionary:
	return {"mode": mode, "map": MAP, "bots": BOTS, "bot_skill": BOT_SKILLS[skill][1]}


## `mode` if it is one of MODES, else the first.
static func known(mode: String) -> String:
	for entry: Dictionary in MODES:
		if entry.id == mode:
			return mode
	return MODES[0].id
