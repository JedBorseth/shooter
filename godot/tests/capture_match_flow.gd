extends SceneTree
## Captures the screens around the action in a match, filled with made-up
## data over a still of the game, for design review: the match bar in each
## mode, the scoreboard in team and round modes, the countdown, the result
## with the team strip, the after-action report, the calls, the medals, the
## death card, and the killcams. Fast: no match runs.
## Needs a GPU and a display (or Xvfb). BACKDROP is a 1600x900 still (a
## `clean` capture from `capture_ui.gd`); without it a dark fill stands in.
##   CAPTURE_DIR=/path/to/out BACKDROP=/path/to/still.png godot --path godot \
##     --resolution 1600x900 --audio-driver Dummy --script res://tests/capture_match_flow.gd

const Scoreboard := preload("res://scripts/net/scoreboard.gd")
const ScoreBlock := preload("res://scripts/net/score_block.gd")
const MatchBanner := preload("res://scripts/net/match_banner.gd")
const MatchSplash := preload("res://scripts/net/match_splash.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const TeamColours := preload("res://scripts/ui/team_colours.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")

const NAMES := ["Hollis", "Bot 2", "Player", "Marlow"]
const ENEMIES := ["Bot 1", "Okafor", "Lindqvist", "Reyes"]

var _out := OS.get_environment("CAPTURE_DIR")
var _layer: CanvasLayer


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if _out.is_empty():
		push_error("Set CAPTURE_DIR to an output directory.")
		quit(1)
		return
	DirAccess.make_dir_recursive_absolute(_out)
	_layer = CanvasLayer.new()
	root.add_child(_layer)
	_backdrop()
	await _bars()
	await _boards()
	await _banners()
	await _results()
	await _deaths()
	quit(0)


func _backdrop() -> void:
	var still := OS.get_environment("BACKDROP")
	var rect := TextureRect.new()
	rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	if still != "" and FileAccess.file_exists(still):
		rect.texture = ImageTexture.create_from_image(Image.load_from_file(still))
	_layer.add_child(rect)


func _piece(script: GDScript) -> Control:
	var piece := Control.new()
	piece.set_script(script)
	piece.set_anchors_preset(Control.PRESET_FULL_RECT)
	piece.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_layer.add_child(piece)
	return piece


func _team_rows(names: Array, me: int, out: Array, wide: bool) -> Array:
	var rows := []
	for i in names.size():
		var bot := String(names[i]).begins_with("Bot")
		var kd := "%.2f" % (float(24 - i * 4) / (11 + i))
		var cells := [names[i], str(3450 - i * 610), str(24 - i * 4), str(11 + i), kd]
		if wide:
			cells.append(str((7 - i) % 3))
			cells.append(str(i % 2))
		else:
			cells.append("1:%02d" % (48 - i * 11))
		cells.append(MatchPaint.number(2860 - i * 540))
		cells.append("—" if bot else str([24, 61, 142, 230][i]))
		rows.append({"cells": cells, "me": i == me, "faint": i in out, "tag": ""})
	return rows


func _sections(wide: bool, out_ours: Array, out_theirs: Array) -> Array:
	var headings := ["Name", "Score", "Kills", "Deaths", "K/D", "Time", "Damage", "Ping"]
	if wide:
		headings = [
			"Name", "Score", "Kills", "Deaths", "K/D", "Plants", "Defuses", "Damage", "Ping"
		]
	return [
		{
			"name": "Your team",
			"score": "4" if wide else "212",
			"colour": TeamColours.ally,
			"headings": headings,
			"rows": _team_rows(NAMES, 2, out_ours, wide),
		},
		{
			"name": "Enemy",
			"score": "3" if wide else "187",
			"colour": TeamColours.enemy,
			"headings": headings,
			"rows": _team_rows(ENEMIES, -1, out_theirs, wide),
		},
	]


## The match bar in each mode's states.
func _bars() -> void:
	var bar: Control = _piece(ScoreBlock)
	var state := {
		"clock": "3:12",
		"urgent": false,
		"quiet": false,
		"paused": false,
		"ours": 148,
		"theirs": 121,
		"limit": 250,
		"objective": {},
	}
	var mine := TeamColours.ally
	var theirs := TeamColours.enemy
	var hills := {
		"bar_01_hill_open": ["Open", Color(1, 1, 1, 0.2), "0:48", false],
		"bar_02_hill_held": ["Holding", mine, "0:33", false],
		"bar_03_hill_next": ["Next: Tank Farm", theirs, "0:08", true],
	}
	for name: String in hills:
		var hill: Array = hills[name]
		state.objective = {
			"kind": "hill", "words": hill[0], "fill": hill[1], "time": hill[2], "warn": hill[3]
		}
		state.paused = name == "bar_02_hill_held"
		bar.show_match(state.duplicate(true))
		await _shot(name)
	state.objective = {
		"kind": "round",
		"ours": [3, 4],
		"theirs": [2, 4],
		"words": "Attack",
		"colour": UiTheme.TEXT,
		"site": "",
	}
	state.ours = 4
	state.theirs = 3
	state.limit = 6
	state.clock = "1:07"
	bar.show_match(state.duplicate(true))
	await _shot("bar_04_round")
	state.clock = "0:21"
	state.urgent = true
	state.objective.words = "Bomb"
	state.objective.site = "B"
	state.objective.colour = theirs
	bar.show_match(state.duplicate(true))
	await _shot("bar_05_round_planted")
	bar.queue_free()


func _boards() -> void:
	var board: Control = _piece(Scoreboard)
	board.title = "HARDPOINT  ·  First to 250 points"
	board.clock = "3:12"
	board.sections = _sections(false, [], [])
	await _seconds(0.6)
	await _shot("board_01_hardpoint")
	board.title = "SEARCH AND DESTROY  ·  Round 8"
	board.clock = "1:07"
	board.sections = _sections(true, [1], [0, 2])
	await _frames(3)
	await _shot("board_02_snd")
	board.queue_free()


func _banners() -> void:
	var banner: Control = _piece(MatchBanner)
	banner.countdown = 2.6
	banner.countdown_mode = ""
	await _frames(3)
	await _shot("banner_01_countdown")
	banner.countdown = 4.4
	banner.countdown_mode = "Round 3  ·  Attack"
	banner.countdown_objective = "Plant the bomb at A or B"
	await _frames(2)
	await _shot("banner_02_round_countdown")
	banner.countdown = 0.0
	banner.title = "ROUND WON"
	banner.detail = "Enemies eliminated"
	banner.colour = TeamColours.ally
	banner.strip = {
		"goal": "First to 6 rounds",
		"left": {"name": "Your team", "score": 3, "colour": TeamColours.ally},
		"right": {"name": "Enemy", "score": 2, "colour": TeamColours.enemy},
	}
	await _seconds(1.0)
	await _shot("banner_03_round_won")
	banner.title = "ROUND LOST"
	banner.detail = "The bomb went off"
	banner.colour = TeamColours.enemy
	await _seconds(1.0)
	await _shot("banner_04_round_lost")
	banner.queue_free()
	await _calls()
	# A medal, its name, and the points by the crosshair.
	var feed := Control.new()
	var sound := AudioStreamPlayer.new()
	sound.name = "MedalSound"
	feed.add_child(sound)
	feed.set_script(load("res://scripts/score_feed.gd"))
	feed.set_anchors_preset(Control.PRESET_FULL_RECT)
	_layer.add_child(feed)
	await _frames(2)
	feed.call("name_kill", "Lindqvist", true)
	feed.call("add_award", 100, "Kill", false)
	feed.call("add_award", 25, "Headshot", false)
	feed.call("add_award", 50, "Double Kill", true)
	await _seconds(0.5)
	await _shot("medal_01_double_kill")
	feed.queue_free()


## A few of the match's calls under the match bar.
func _calls() -> void:
	var splash: Control = _piece(MatchSplash)
	var zone := {"glyph": "zone"}
	var calls := {
		"call_01_captured": ["HILL CAPTURED", "Loading Rack", "ours", zone],
		"call_02_flag_lost": ["FLAG LOST", "Bravo", "theirs", {"letter": "B"}],
		"call_03_planted": ["BOMB PLANTED", "Defend it", "ours", {"letter": "A"}],
		"call_04_match_point": ["MATCH POINT", "Winner takes it", "", {}],
		"call_05_last_alive": ["LAST ALIVE", "1 on 3", "ours", {}],
		"call_06_halftime": ["HALFTIME", "Switching sides", "", {}],
	}
	for name: String in calls:
		var call: Array = calls[name]
		(
			splash
			. call(
				"show_call",
				{
					"word": call[0],
					"detail": call[1],
					"side": call[2],
					"mark": call[3],
					"seconds": 3.0,
				}
			)
		)
		await _seconds(0.5)
		await _shot(name)
	splash.queue_free()


func _results() -> void:
	var banner: Control = _piece(MatchBanner)
	var strip := {
		"goal": "First to 250",
		"left": {"name": "Your team", "score": 250, "colour": TeamColours.ally},
		"right": {"name": "Enemy", "score": 187, "colour": TeamColours.enemy},
	}
	banner.slam = true
	banner.title = "VICTORY"
	banner.plate = UiTheme.VICTORY
	banner.colour = TeamColours.ally
	banner.detail = "Score limit reached"
	banner.footnote = "Next match  0:24"
	banner.strip = strip
	await _seconds(1.4)
	await _shot("result_01_victory")
	banner.title = "DEFEAT"
	banner.plate = UiTheme.DEFEAT
	banner.colour = TeamColours.enemy
	banner.detail = "Time limit reached"
	strip = strip.duplicate(true)
	strip.left.score = 137
	strip.right.score = 152
	banner.strip = strip
	await _seconds(1.0)
	await _shot("result_02_defeat")
	banner.queue_free()
	await _report()


func _report() -> void:
	# Loaded here: it reaches autoloads, which a main script cannot preload.
	var script := load("res://scripts/net/match_report.gd") as GDScript
	var roster := []
	for i in 8:
		var bot: bool = i % 3 == 1
		var ours: bool = i < 4
		var place := i % 4
		(
			roster
			. append(
				{
					"id": i,
					"name": (NAMES if ours else ENEMIES)[place],
					"team": 0 if ours else 1,
					"me": i == 2,
					"bot": bot,
					"score": [3450, 2230, 2840, 1620][place] - (0 if ours else 400),
					"kills": [24, 16, 20, 11][place],
					"deaths": [11, 14, 12, 17][place],
					"damage": [2410, 1980, 2630, 1240][place],
					"best_streak": [7, 4, 5, 3][place],
					"shots": 400,
					"hits": [112, 96, 124, 71][place],
					"headshots": [6, 2, 4, 1][place],
					"hill_seconds": [48, 37, 26, 81][place],
				}
			)
		)
	var info := {
		"mode": "hardpoint",
		"mode_name": "Hardpoint",
		"my_team": 0,
		"winner": 0,
		"scores": PackedInt32Array([250, 187]),
		"score_limit": 250,
	}
	var guns := ["m4", "pdw9", "ak47", "m870", "br3", "cq10", "ak47", "m40"]
	for won: bool in [true, false]:
		info.winner = 0 if won else 1
		info.scores = PackedInt32Array([250, 187] if won else [187, 250])
		var report: Control = _piece(script)
		var made: Dictionary = script.call(
			"build", info, roster, func(id: int) -> String: return guns[id]
		)
		made.reason = "Score limit reached"
		report.set("report", made)
		(
			report
			. set(
				"prompts",
				[
					{"key": "SPACE", "text": "Rematch", "lit": won},
					{"key": "R", "text": "Play Search and Destroy"},
				]
			)
		)
		report.set("clock", "Next match in 0:12")
		await _seconds(2.4)
		await _shot("report_01_victory" if won else "report_02_defeat")
		report.queue_free()
		await _frames(2)


## The death card, then the killcams: the match's last kill, and a round's.
func _deaths() -> void:
	for child in _layer.get_children():
		if not child is TextureRect:
			child.queue_free()
	# Loaded here: they reach autoloads, which a main script cannot preload.
	var card: Control = _piece(load("res://scripts/hud_centre.gd"))
	card.dead = true
	card.killer = "Okafor"
	card.killer_colour = TeamColours.enemy
	card.killer_weapon = "ak47"
	card.killer_health = 34
	card.killer_metres = 21.4
	card.respawn_total = 5.0
	card.respawn_left = 2.4
	await _seconds(0.6)
	await _shot("death_01_card")
	card.queue_free()
	var cam := CanvasLayer.new()
	cam.set_script(load("res://scripts/net/killcam_hud.gd"))
	root.add_child(cam)
	(
		cam
		. set(
			"preview",
			{
				"kind": "final",
				"killer": 1,
				"me": 1,
				"killer_name": "Player",
				"killer_team": 0,
				"victim_team": 1,
				"my_team": 0,
				"victim": 7,
				"victim_name": "Okafor",
				"weapon": "M4A1",
				"attachment": "",
				"progress": 0.7,
			}
		)
	)
	await _seconds(0.8)
	await _shot("killcam_01_final")
	cam.set("preview", {})
	await _frames(2)
	(
		cam
		. set(
			"preview",
			{
				"kind": "round",
				"killer": 7,
				"me": 1,
				"killer_name": "Okafor",
				"killer_team": 1,
				"victim_team": 0,
				"my_team": 0,
				"victim": 3,
				"victim_name": "Hollis",
				"weapon": "PDW-9",
				"attachment": "Ext. Mag",
				"progress": 0.2,
			}
		)
	)
	await _seconds(0.8)
	await _shot("killcam_02_round")
	cam.queue_free()


func _frames(count: int) -> void:
	for i in count:
		await process_frame


func _seconds(seconds: float) -> void:
	await create_timer(seconds).timeout


func _shot(name: String) -> void:
	await process_frame
	await RenderingServer.frame_post_draw
	root.get_viewport().get_texture().get_image().save_png(_out.path_join(name + ".png"))
	print("saved ", name)
