extends CanvasLayer
## Match HUD, added by `Net` when joining a server:
##
## - the match bar, top centre (`score_block.gd`, from `match_state.gd`): both
##   scores, the clock, and the mode's objective;
## - the kill feed, bottom left above health (`kill_feed.gd`): killer, the
##   weapon's silhouette, a headshot mark, and victim, in team colours. A kill
##   on us names the killer on the HUD's death card;
## - the scoreboard (`scoreboard.gd`), held open with Tab (Back on a gamepad):
##   a section per team;
## - after a match, the report (`match_report.gd`): the winners lined up, both
##   teams' figures, and the keys for a rematch or the next mode;
## - the countdown and results banners, and the loadout hint under the death
##   card (`match_banner.gd`);
## - chat, bottom left: Enter to talk to everyone, Y to your team;
## - the class screen (L, or D-pad up; `match_menu.gd`), which also holds the
##   Ready button in a server's lobby and opens by itself when we join one. A
##   match on this machine has nobody to wait for, so it is ready at once. A
##   new class applies from the next spawn (in Search and Destroy, at once
##   during a round's freeze).
##
## Hardpoint's own pieces (the zone, its marker, and the calls) are in
## `hardpoint_view.gd`; here it adds a TIME column (seconds on the hill) to
## the scoreboard. Domination's pieces are in `domination_view.gd`; here it
## adds CAPS and DEF columns. Search and Destroy
## adds its round HUD beside this one (`snd_hud.gd`).

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const MenuStyle := preload("res://scripts/ui/menu_style.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const ScoreBlock := preload("res://scripts/net/score_block.gd")
const KillFeed := preload("res://scripts/net/kill_feed.gd")
const MatchBanner := preload("res://scripts/net/match_banner.gd")
const MatchResults := preload("res://scripts/net/match_results.gd")
const Scoreboard := preload("res://scripts/net/scoreboard.gd")
const MatchMenu := preload("res://scripts/net/match_menu.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const MatchState := preload("res://scripts/net/match_state.gd")
const MatchReport := preload("res://scripts/net/match_report.gd")
const MatchOptions := preload("res://scripts/match_options.gd")
const Maps := preload("res://scripts/maps.gd")

## Seconds the result banner shows with the team strip before the report.
const STRIP_SECONDS := 3.4
## Seconds between reads of the match for the bar. Its clock counts whole
## seconds, so ten a second is as fresh as it can look.
const BAR_EVERY := 0.1
## Seconds a chat line stays up, and how many show at once.
const CHAT_SECONDS := 10.0
const CHAT_LINES := 6

var client: NetClient
var player: FpsPlayer

var _root: Control
## The match bar (top centre), the banners and hint, the kill feed (bottom
## left), and the scoreboard: drawn pieces in `scripts/net/`.
var _score: Control
var _bar_in := 0.0
var _overlay: Control
var _feed: Control
var _board: Control
## The after-action report (`match_report.gd`).
var _report: Control
var _menu: Control
var _menu_layer: CanvasLayer
## Create-a-Class: the class list and editor (`class_menu.gd`).
var _class_menu: VBoxContainer
## Seconds of results seen (outside the final killcam), for the team strip.
var _results_age := 0.0
## A killcam has played since the last match was on: the report comes next.
var _replayed := false
var _ready_button: Button
var _is_ready := false
var _chat_log: VBoxContainer
var _chat_input: LineEdit
## The message being typed goes to our team only.
var _chat_team := false
var _opened_for_lobby := false
## "hardpoint", "snd", "dom", or "tdm", as the server last said.
var _mode := ""
## The match phase last seen, to clear the feed when a match starts.
var _phase := ""


func _ready() -> void:
	layer = 5
	_build()
	if client == null:
		return
	client.kill_reported.connect(_on_kill)
	client.chat_received.connect(_on_chat)
	client.match_changed.connect(_refresh_board)
	client.roster_changed.connect(_refresh_board)
	client.scoreboard_changed.connect(_refresh_board)


func _unhandled_input(event: InputEvent) -> void:
	if not _joined():
		return
	if not _chat_input.visible and not _menu.visible:
		for action: StringName in [&"chat", &"team_chat"]:
			if event.is_action_pressed(action):
				get_viewport().set_input_as_handled()
				open_chat(action == &"team_chat")
				return
	# In the menu the D-pad moves focus, so only the keyboard's key closes it.
	if event.is_action_pressed(&"loadout") and not (_menu.visible and _from_pad(event)):
		get_viewport().set_input_as_handled()
		_set_menu_open(not _menu.visible)


static func _from_pad(event: InputEvent) -> bool:
	return event is InputEventJoypadButton or event is InputEventJoypadMotion


func _process(delta: float) -> void:
	# A killcam has its own overlay; the match HUD comes back after it (the
	# results board after the final killcam, as in Call of Duty).
	_root.visible = _joined() and not client.in_killcam()
	_menu_layer.visible = _root.visible
	_replayed = _replayed or (_joined() and client.in_killcam())
	if not _root.visible:
		return
	var info := client.match_info()
	var phase: String = info.phase
	if info.mode != _mode:
		_mode = info.mode
		_refresh_board()
	if phase != _phase:
		# Nothing from the warm-up or the last match carries into this one.
		if phase == "countdown" or phase == "playing":
			_feed.clear()
		_phase = phase
	var snd: bool = info.mode == "snd"
	# The match bar steps aside for the scoreboard, the results, and a round's
	# result, which all show the score themselves.
	var board_up := (
		phase == "ended" or (Input.is_action_pressed(&"scoreboard") and not _menu.visible)
	)
	var round_over: bool = snd and phase == "playing" and client.round_info().phase == "over"
	_score.visible = not board_up and not round_over and not MatchIntro.on(self)
	_bar_in -= delta
	if _bar_in <= 0.0:
		_bar_in = BAR_EVERY
		_score.show_match(MatchState.bar(client, player))
	_update_banner(phase, info)
	_age_chat(delta)

	if phase == "lobby" and not _opened_for_lobby:
		_opened_for_lobby = true
		if Net.is_local_match():
			# Nobody to wait for: the title screen's Play goes straight in.
			_toggle_ready()
		else:
			_set_menu_open(true)
	_menu.ready_allowed = phase == "lobby"

	var results := phase == "ended"
	if not results:
		_results_age = 0.0
		_replayed = false
	else:
		_results_age += delta
	# After a match: the result banner and the team strip, the final killcam
	# (as Black Ops 3 orders them), then the report over the whole screen.
	# Without a killcam the banner has a few seconds first.
	var strip_stage := results and _results_age < STRIP_SECONDS and not _replayed
	var held := Input.is_action_pressed(&"scoreboard") and not _menu.visible and not results
	_board.visible = held
	_show_report(results and not strip_stage and not _menu.visible, info)
	# The header: the mode and its goal ("First to 250 points"), or the round.
	_board.title = String(info.get("mode_name", "")).to_upper()
	if snd and phase == "playing":
		_board.title += "  ·  Round %d" % int(client.round_info().get("number", 0))
	elif phase == "playing" and int(info.half) > 0:
		_board.title += "  ·  %s half" % ("First" if info.half == 1 else "Second")
	elif int(info.score_limit) > 0:
		var goal: String = {"snd": "rounds", "tdm": "kills"}.get(info.mode, "points")
		_board.title += "  ·  First to %d %s" % [info.score_limit, goal]
	_board.clock = String(_score.shown().get("clock", ""))

	_overlay.strip = MatchResults.strip(info) if strip_stage and not held else {}

	var alive := player == null or not is_instance_valid(player) or player.is_alive()
	# Search and Destroy's own HUD says what to do while dead in a match.
	var dead_hint := not alive and not snd
	var show_hint := not _menu.visible and not _board.visible and (phase == "lobby" or dead_hint)
	var key := Settings.prompt_key(&"loadout")
	_overlay.hint = ""
	if phase == "lobby":
		if show_hint and not Net.is_local_match():
			_overlay.hint = (
				"[%s] Pick a class and ready  ·  %s"
				% [key, Scoreboard.ready_count(client.roster())]
			)
		_menu.status = ""
	else:
		if show_hint:
			_overlay.hint = "[%s] Pick a class for your next spawn" % key
		if snd:
			_menu.status = "Applies at once before a round starts, otherwise next round."
		else:
			_menu.status = "Applies from your next spawn."


func _joined() -> bool:
	return client != null and is_instance_valid(client) and client.is_joined()


func _update_banner(phase: String, info: Dictionary) -> void:
	MatchResults.fill(_overlay, phase, info, _we_won(info))
	# The opening card says the mode and what to do (`match_intro.gd`).
	_overlay.countdown_mode = ""
	_overlay.countdown_objective = ""
	_overlay.go = String(info.mode) != "snd"


## Whether the match's winner is our team.
func _we_won(info: Dictionary) -> bool:
	return info.winner >= 0 and info.winner == info.my_team


# --- Kill feed ---------------------------------------------------------------


## The kill feed's lines, oldest first (tests).
func feed_lines() -> PackedStringArray:
	return _feed.lines()


func _on_kill(killer: int, victim: int, weapon: String, headshot: bool) -> void:
	var parts := []
	if killer != victim and killer >= 0:
		parts.append([client.name_of(killer), _name_colour(killer)])
	var key := _weapon_key(weapon)
	parts.append({"icon": key, "name": "Bomb" if weapon == "Charge" else weapon})
	if headshot:
		parts.append({"headshot": true})
	parts.append([client.name_of(victim), _name_colour(victim)])
	var me := client.player_id()
	_feed.add(parts, killer == me or victim == me)
	if killer == me and client.team_of(victim) != client.team_of(me):
		var hud := _player_hud()
		if hud != null:
			hud.name_kill(client.name_of(victim), headshot)
	if victim == me and killer >= 0:
		# Killing yourself names you (the card writes it in your yellow) on
		# your side's colour, as the killcam's card shows you.
		_name_killer(killer, _team_colour(killer), key, weapon)


## Tells the shared HUD's death card who killed us.
func _name_killer(killer: int, colour: Color, weapon_key: String, cause: String) -> void:
	var hud := _player_hud()
	if hud == null:
		return
	var me := killer == client.player_id()
	hud.set_killer(client.name_of(killer), colour, weapon_key, cause, me)
	# How much was left of them, and from how far: not for a kill on yourself.
	var how := client.last_death()
	if not me and int(how.get("killer", -1)) == killer:
		hud.set_killer_left(int(how.health), float(how.distance))


## The player's own HUD (`hud.gd`), or null.
func _player_hud() -> Node:
	if player == null or not is_instance_valid(player):
		return null
	var hud := player.get_parent().get_node_or_null("HUD")
	return hud if hud != null and hud.has_method("set_killer") else null


## The HUD key for a weapon's display name ("AK-47 Ext. Mag" is `ak47`), or
## "" for one without a silhouette.
func _weapon_key(weapon_name: String) -> String:
	var base := weapon_name.get_slice(" ", 0)
	if base == "M1911":
		return "m1911"
	for weapon: Dictionary in NetClient.loadout_weapons():
		if String(weapon.name).get_slice(" ", 0) == base:
			return String(weapon.key).get_slice("+", 0)
	return ""


## A name's colour in the kill feed: ours yellow, as Black Ops 3 marks you,
## everyone else in their side's colour.
func _name_colour(id: int) -> Color:
	return MenuStyle.UiTheme.SELF if id == client.player_id() else _team_colour(id)


func _team_colour(id: int) -> Color:
	return TeamColours.of(client.team_of(id) == client.match_info().my_team)


# --- The report ----------------------------------------------------------------


## The report and its keys: jump asks for a rematch (it starts once more than
## half have), and in a match on this machine reload plays the next mode, on
## the next map when the maps take turns.
func _show_report(up: bool, info: Dictionary) -> void:
	if up and not _report.visible:
		_fill_report()
		var calls := MatchCalls.of(self)
		if calls != null:
			calls.report_opened.emit()
	# The scoreboard is part of it, and the banner over it is not wanted.
	_report.visible = up
	_overlay.visible = not up
	if not up:
		return
	var local := Net.is_local_match()
	var ready := _ready_votes()
	var asked: bool = client.roster().any(
		func(e: Dictionary) -> bool: return e.me and e.get("ready", false)
	)
	# Typing a message presses the same keys.
	var typing := _chat_input.visible
	if not typing and Input.is_action_just_pressed(&"jump"):
		client.set_ready(not asked)
	elif not typing and local and Input.is_action_just_pressed(&"reload"):
		_play_next(info)
		return
	var words := "Rematch" if local else "Next match  %d / %d" % [ready.x, ready.y / 2 + 1]
	var prompts := [{"key": Settings.prompt_key(&"jump"), "text": words, "lit": asked}]
	if local:
		var next := MatchOptions.mode_name(MatchOptions.after(String(info.mode)))
		var map := MatchOptions.next_map(Settings.map_choice, Settings.last_map)
		var words_next := "%s on %s" % [next, Maps.display_name(map)]
		prompts.append({"key": Settings.prompt_key(&"reload"), "text": words_next})
	_report.prompts = prompts
	var left := int(ceil(info.seconds_left))
	_report.clock = "Next match in %d:%02d" % [left / 60, left % 60]


## How many players have asked for the next match, of how many (bots never do).
func _ready_votes() -> Vector2i:
	var votes := Vector2i.ZERO
	for entry: Dictionary in client.roster():
		if not entry.bot:
			votes += Vector2i(1 if entry.get("ready", false) else 0, 1)
	return votes


func _play_next(info: Dictionary) -> void:
	Net.play_next(MatchOptions.after(String(info.mode)))


func _fill_report() -> void:
	var info := client.match_info()
	var report := MatchReport.build(info, client.roster(), _weapon_held)
	report.reason = MatchResults.reason(info)
	_report.report = report


## The key of the weapon player `id` carries, or "".
func _weapon_held(id: int) -> String:
	if id == client.player_id():
		return String(player.weapon_key()) if is_instance_valid(player) else ""
	var remote := client.remote_player(id)
	if remote == null or remote.soldier() == null:
		return ""
	var held: Node3D = remote.soldier().weapon_node()
	return String(held.get(&"weapon")) if held != null else ""


# --- Scoreboard ----------------------------------------------------------------


func _refresh_board() -> void:
	if client == null or not is_instance_valid(client):
		return
	if _report.visible:
		_fill_report()
	var info := client.match_info()
	var my_team: int = info.my_team
	var hardpoint: bool = info.mode == "hardpoint"
	var dom: bool = info.mode == "dom"
	var snd: bool = info.mode == "snd"
	var headings := ["Name", "Score", "Kills", "Deaths", "K/D"]
	if snd:
		# Plants ride in the captures column.
		headings.append_array(["Plants", "Defuses"])
	if hardpoint:
		headings.append("Time")
	if dom:
		headings.append_array(["Captures", "Defends"])
	headings.append_array(["Damage", "Ping"])
	# Our team on top.
	var order := [my_team, 1 - my_team] if my_team >= 0 else [0, 1]
	var scores: PackedInt32Array = info.scores
	var sections := []
	for team: int in order:
		var rows := []
		for entry: Dictionary in client.roster():
			if entry.team != team:
				continue
			# Score, kills, and deaths first, then the mode's own columns.
			var cells := [
				entry.name,
				MatchPaint.number(entry.score),
				str(entry.kills),
				str(entry.deaths),
				MatchReport.ratio(entry.kills, entry.deaths),
			]
			if snd:
				cells.append(str(entry.get("captures", 0)))
				cells.append(str(entry.get("defuses", 0)))
			if dom:
				cells.append(str(entry.get("captures", 0)))
				cells.append(str(entry.get("defends", 0)))
			if hardpoint:
				var hill := int(entry.get("hill_seconds", 0))
				cells.append("%d:%02d" % [hill / 60, hill % 60])
			cells.append(MatchPaint.number(int(entry.get("damage", 0))))
			cells.append("—" if entry.bot else str(entry.ping))
			(
				rows
				. append(
					{
						"cells": cells,
						"me": entry.me,
						# In Search and Destroy the dead sit out the round.
						"faint": snd and not entry.alive,
						# "Bot 3" needs no tag saying so, as in the lobby.
						"tag": "Bot" if entry.bot and not entry.name.begins_with("Bot") else "",
					}
				)
			)
		(
			sections
			. append(
				{
					"name": "Your team" if team == my_team else "Enemy",
					"score": MatchPaint.number(scores[team]) if scores.size() == 2 else "",
					"colour": TeamColours.of(team == my_team),
					"headings": headings,
					"rows": rows,
				}
			)
		)
	_board.sections = sections


# --- Loadout and ready ------------------------------------------------------------


func _set_menu_open(open: bool) -> void:
	_menu.visible = open
	if open:
		_class_menu.show_list()
	if player != null and is_instance_valid(player):
		player.set_input_enabled(not open)
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if open else Input.MOUSE_MODE_CAPTURED
	if open:
		_class_menu.focus_first()


func _toggle_ready() -> void:
	_is_ready = not _is_ready
	client.set_ready(_is_ready)
	_ready_button.text = "NOT READY" if _is_ready else "READY"
	if _is_ready:
		_set_menu_open(false)


# --- Layout ----------------------------------------------------------------------


func _build() -> void:
	_root = Control.new()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)
	_build_score_bar()
	_build_banners()
	_build_feed()
	_build_chat()
	_build_board()
	_build_menu()


func _build_score_bar() -> void:
	_score = _full_rect(ScoreBlock)
	_score.name = "ScoreBlock"


## A full-screen drawn piece that lets the mouse through.
func _full_rect(script: GDScript) -> Control:
	var piece := Control.new()
	piece.set_script(script)
	piece.set_anchors_preset(Control.PRESET_FULL_RECT)
	piece.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(piece)
	return piece


func _build_banners() -> void:
	_overlay = _full_rect(MatchBanner)


func _build_feed() -> void:
	# Bottom left, above health.
	_feed = Control.new()
	_feed.set_script(KillFeed)
	_feed.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
	_feed.position = Vector2(40, -112 - 150)
	_feed.size = Vector2(560, 150)
	_feed.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_feed)


# --- Chat ------------------------------------------------------------------------


func _build_chat() -> void:
	var box := VBoxContainer.new()
	box.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
	# Above the kill feed, under the minimap.
	box.position = Vector2(40, -480)
	box.custom_minimum_size = Vector2(520, 0)
	box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(box)
	_chat_log = VBoxContainer.new()
	_chat_log.add_theme_constant_override("separation", 2)
	_chat_log.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(_chat_log)
	_chat_input = LineEdit.new()
	_chat_input.max_length = 120
	_chat_input.custom_minimum_size = Vector2(520, 36)
	_chat_input.visible = false
	MenuStyle.style_line_edit(_chat_input)
	_chat_input.text_submitted.connect(_send_chat)
	_chat_input.gui_input.connect(_on_chat_key)
	box.add_child(_chat_input)


## Starts typing a message: to everyone, or with `team`, to our team.
func open_chat(team: bool) -> void:
	_chat_team = team
	_chat_input.placeholder_text = "Team message" if team else "Message everyone"
	_chat_input.text = ""
	_chat_input.visible = true
	_chat_input.grab_focus.call_deferred()
	if player != null and is_instance_valid(player):
		player.set_input_enabled(false)
	# Show the recent lines while typing.
	for line in _chat_log.get_children():
		line.modulate.a = 1.0


func _close_chat() -> void:
	_chat_input.visible = false
	_chat_input.release_focus()
	if player != null and is_instance_valid(player) and not _menu.visible:
		player.set_input_enabled(true)


func _send_chat(text: String) -> void:
	if text.strip_edges() != "":
		client.send_chat(text, _chat_team)
	_close_chat()


func _on_chat_key(event: InputEvent) -> void:
	if event.is_action_pressed(&"ui_cancel"):
		_chat_input.accept_event()
		_close_chat()


## Whether a message is being typed (tests).
func is_chatting() -> bool:
	return _chat_input.visible


## The chat lines on screen, oldest first (tests).
func chat_lines() -> PackedStringArray:
	var lines := PackedStringArray()
	for line: Label in _chat_log.get_children():
		lines.append(line.text)
	return lines


func _on_chat(from: int, name: String, text: String, team: bool) -> void:
	var line := Label.new()
	line.text = "%s%s:  %s" % ["[TEAM] " if team else "", name, text]
	line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	line.custom_minimum_size.x = 520
	var ours := from == client.player_id() or team
	var colour := TeamColours.ally if ours else Color.WHITE
	line.add_theme_color_override("font_color", colour)
	line.add_theme_font_size_override("font_size", 18)
	line.add_theme_constant_override("outline_size", 6)
	line.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.85))
	line.set_meta(&"left", CHAT_SECONDS)
	_chat_log.add_child(line)
	while _chat_log.get_child_count() > CHAT_LINES:
		var oldest := _chat_log.get_child(0)
		_chat_log.remove_child(oldest)
		oldest.queue_free()


func _age_chat(delta: float) -> void:
	for line in _chat_log.get_children():
		var left: float = float(line.get_meta(&"left", 0.0)) - delta
		line.set_meta(&"left", left)
		# Kept (dimmed out) for the chat history while typing.
		line.modulate.a = 1.0 if _chat_input.visible else clampf(left / 0.8, 0.0, 1.0)


func _build_board() -> void:
	_board = _full_rect(Scoreboard)
	# Banners on lower layers hide under it (`match_banner.gd`).
	_board.add_to_group(&"scoreboard")
	_board.visible = false
	_report = MatchReport.new()
	_report.name = "MatchReport"
	_report.visible = false
	_root.add_child(_report)


func _build_menu() -> void:
	# On its own layer, over every mode's HUD and under the pause menu.
	_menu_layer = CanvasLayer.new()
	_menu_layer.name = "MenuLayer"
	_menu_layer.layer = 9
	add_child(_menu_layer)
	_menu = MatchMenu.new()
	_menu.client = client
	_menu.visible = false
	_menu_layer.add_child(_menu)
	_class_menu = _menu.class_menu
	_ready_button = _menu.ready_button
	_ready_button.pressed.connect(_toggle_ready)
	_menu.closed.connect(_set_menu_open.bind(false))
