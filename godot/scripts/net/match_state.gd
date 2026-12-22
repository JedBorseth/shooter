extends RefCounted
## What the match bar shows (`score_block.gd`), read from the client: the
## score, the clock, and the mode's objective. The markers in the world take
## their colours from here too, so the bar, the world, and the minimap always
## agree.
##
## Before a match starts nobody holds anything and the clock is full, whatever
## the server's bodies are standing on: `hardpoint` and `domination` say so for
## every piece that shows them.
##
## Load it with `preload`; everything here is static.

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const ScoreBlock := preload("res://scripts/net/score_block.gd")

## Seconds before the hill moves when the next one is named.
const HILL_WARN := 10.0


## The match bar's state (`ScoreBlock.show_match`), or empty with no match on.
static func bar(client: NetClient, player: FpsPlayer) -> Dictionary:
	var info := client.match_info()
	var phase := String(info.phase)
	var scores: PackedInt32Array = info.scores
	var mine := int(info.my_team)
	if mine < 0 or scores.size() != 2:
		return {}
	var clock := clock_text(
		phase, float(info["length" if phase == "countdown" else "seconds_left"])
	)
	var urgent := phase == "playing" and float(info.seconds_left) < ScoreBlock.URGENT_SECONDS
	var quiet := false
	var objective := {}
	var before := not started(phase)
	if before:
		scores = PackedInt32Array([0, 0])
	if phase in ["playing", "countdown"]:
		match String(info.mode):
			"hardpoint":
				objective = _hill(hardpoint(client), before)
			"dom":
				objective = _flags(domination(client), player)
				if not objective.is_empty():
					objective.half = int(info.half)
			"snd" when not before:
				var round := client.round_info()
				# The round's own clock, and red only while it can run out.
				if String(round.phase) != "":
					clock = clock_text(phase, float(round.seconds_left))
				quiet = String(round.phase) != "live"
				urgent = not quiet and float(round.seconds_left) < ScoreBlock.URGENT_SECONDS
				objective = _round(client, info)
	return {
		"clock": clock,
		"urgent": urgent and not quiet and not info.paused,
		"quiet": quiet,
		"paused": phase == "playing" and bool(info.paused),
		"ours": scores[mine],
		"theirs": scores[1 - mine],
		"limit": int(info.score_limit),
		"objective": objective,
	}


## How far the player is into aiming, for markers that keep out of the way.
static func aim(player: FpsPlayer) -> float:
	if player == null or not is_instance_valid(player) or not player.is_alive():
		return 0.0
	return player.ads_amount()


static func clock_text(phase: String, seconds_left: float) -> String:
	match phase:
		"lobby":
			return "WARM-UP"
		"ended":
			return ""
	return minutes(seconds_left)


static func minutes(seconds_left: float) -> String:
	var seconds := int(ceil(maxf(seconds_left, 0.0)))
	return "%d:%02d" % [seconds / 60, seconds % 60]


## Whether the match is under way, or over: only then does anyone hold
## anything.
static func started(phase: String) -> bool:
	return phase in ["playing", "ended"]


# --- Hardpoint -------------------------------------------------------------------


## `NetClient.hardpoint_info`, with the hill nobody's before the match.
static func hardpoint(client: NetClient) -> Dictionary:
	var info := client.hardpoint_info()
	if not started(String(client.match_info().phase)):
		info.holder = "neutral"
		info.live = false
		info.seconds_to_move = -1.0
	return info


static func _hill(info: Dictionary, before: bool) -> Dictionary:
	var zones: Array = info.get("zones", [])
	if zones.is_empty() or int(info.active) >= zones.size():
		return {}
	var left := float(info.seconds_to_move)
	var live := bool(info.live)
	var words := ""
	if before:
		words = "FIRST: %s" % String((zones[int(info.active)] as Dictionary).name).to_upper()
	elif not live:
		words = "OPENS IN"
	elif hill_moving(info):
		words = "NEXT: %s" % String((zones[int(info.next)] as Dictionary).name).to_upper()
	else:
		match String(info.holder):
			"ally":
				words = "OURS"
			"enemy":
				words = "ENEMY HOLDS"
			"contested":
				words = "CONTESTED"
			_:
				words = "OPEN HILL"
	return {
		"kind": "hill",
		"fill": hill_colour(String(info.holder)),
		"words": words,
		"time": minutes(left) if left >= 0.0 else "",
		"warn": live and hill_moving(info),
	}


## Whether the hill is about to move, so the next one is named and marked.
static func hill_moving(info: Dictionary) -> bool:
	var left := float(info.seconds_to_move)
	return bool(info.live) and left > 0.0 and left <= HILL_WARN and (info.zones as Array).size() > 1


## The hill's marker: its holder's colour, sand while nobody holds it, and
## flashing between the sides twice a second while contested.
static func hill_colour(holder: String) -> Color:
	return _flashing() if holder == "contested" else side_colour(holder)


## A side's colour, sand for neither.
static func side_colour(side: String) -> Color:
	match side:
		"ally":
			return TeamColours.ally
		"enemy":
			return TeamColours.enemy
	return UiTheme.NEUTRAL


## Both sides' colours in turn. On the wall clock, so every marker of a
## contest flashes in step.
static func _flashing() -> Color:
	return TeamColours.of(Time.get_ticks_msec() % 500 < 250)


# --- Domination --------------------------------------------------------------------


## `NetClient.domination_info`, with every flag nobody's before the match.
static func domination(client: NetClient) -> Dictionary:
	var info := client.domination_info()
	if not started(String(client.match_info().phase)):
		for flag: Dictionary in info.get("flags", []):
			flag.owner = "neutral"
			flag.claim = "neutral"
			flag.contested = false
			flag.progress = 0.0
	return info


static func _flags(info: Dictionary, player: FpsPlayer) -> Dictionary:
	var flags: Array = info.get("flags", [])
	if flags.is_empty():
		return {}
	var here := standing_in(flags, player)
	return {
		"kind": "flags",
		"flags": flags.map(flag_marker),
		"capture": _capture(flags[here]) if here >= 0 else {},
	}


## A flag's marker (`Marks.badge`): its letter, its owner's colour, flashing
## while contested, and a ring for a capture under way in the capturing side's
## colour.
static func flag_marker(flag: Dictionary) -> Dictionary:
	var marker := {
		"fill": _flashing() if flag.contested else side_colour(flag.owner),
		"letter": String(flag.name),
	}
	var progress := float(flag.progress)
	if progress > 0.0 and flag.claim != "neutral":
		marker.progress = snappedf(progress, 0.01)
		marker.progress_colour = side_colour(flag.claim)
	return marker


## What is happening to the flag we stand in, or nothing once it is ours and
## quiet.
static func _capture(flag: Dictionary) -> Dictionary:
	var letter := String(flag.name)
	var side := String(flag.claim)
	var words := ""
	if flag.contested:
		words = "%s CONTESTED" % letter
	elif side == "ally":
		# An enemy's flag goes neutral first, then takes a whole capture.
		words = ("NEUTRALISING %s" if flag.owner == "enemy" else "CAPTURING %s") % letter
	elif side == "enemy":
		words = "LOSING %s" % letter
	else:
		return {}
	return {
		"words": words,
		"progress": snappedf(float(flag.progress), 0.01),
		"colour": side_colour(side),
	}


## The flag the living local player stands in, or -1.
static func standing_in(flags: Array, player: FpsPlayer) -> int:
	if player == null or not is_instance_valid(player) or not player.is_alive():
		return -1
	var feet := player.global_position
	for i in flags.size():
		var flag: Dictionary = flags[i]
		var center: Vector3 = flag.center
		var height := feet.y - float(flag.floor)
		var across := Vector2(feet.x - center.x, feet.z - center.z).length()
		if height >= -0.5 and height <= 4.0 and across <= float(flag.radius):
			return i
	return -1


# --- Search and Destroy ----------------------------------------------------------


static func _round(client: NetClient, info: Dictionary) -> Dictionary:
	var mine := int(info.my_team)
	var charge := client.charge_info()
	var status := String(charge.get("status", ""))
	var attacking: bool = info.side == "attack"
	var words := "ATTACK" if attacking else "DEFEND"
	var colour := UiTheme.TEXT
	var site := ""
	match status:
		"planted":
			words = "BOMB"
			colour = UiTheme.HARM.lightened(0.25)
			var sites: Array = charge.get("sites", [])
			var index := int(charge.get("site", -1))
			if index >= 0 and index < sites.size():
				site = String((sites[index] as Dictionary).name)
		"defused":
			words = "DEFUSED"
		"dropped":
			if attacking:
				words = "BOMB DOWN"
				colour = UiTheme.READY
		"carried":
			if attacking and charge.get("carrying", false):
				words = "BOMB"
				colour = UiTheme.READY
	return {
		"kind": "round",
		"ours": [info.alive[mine], info.players[mine]],
		"theirs": [info.alive[1 - mine], info.players[1 - mine]],
		"words": words,
		"colour": colour,
		"site": site,
	}
