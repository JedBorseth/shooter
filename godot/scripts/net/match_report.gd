extends Control
## The after-action report, over the whole screen once the final killcam has
## played: the result and the score, the winning side's players lined up with
## their guns (`lineup_stage.gd`) and what each did best, both teams' figures
## side by side, and the keys for another match.
##
## `tdm_hud.gd` hands it `report`; it is drawn at the 1600x900 design size and
## scaled to the screen.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const Shapes := preload("res://scripts/ui/hud_shapes.gd")
const TeamColours := preload("res://scripts/ui/team_colours.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")
const Maps := preload("res://scripts/maps.gd")
const LINEUP := "res://scripts/net/lineup_stage.gd"

const LEFT := 64.0
const RIGHT := 1536.0
## The figures: two tables side by side.
const TABLE_TOP := 594.0
const TABLE_W := 728.0
const HEAD_H := 44.0
const ROW_H := 36.0
const NAME_W := 214.0
## The plates under the line-up.
const PLATE_Y := 488.0
const PLATE_W := 236.0
const FOOT_Y := 868.0
## Seconds for the result to land, and between each player's plate.
const LAND := 0.18
const STEP := 0.12

## `result` (what `MatchReport.build` returns): title, colour, reason, line,
## ours, theirs, limit; `best`: the line-up; `tables`: two sections.
var report := {}
## The prompts at the foot: [{"text", "key"}], and the clock at its right end.
var prompts: Array = []
var clock := ""

var _stage: ShowStage
var _paint: Control
var _age := 0.0
var _shown_for := 0
var _redraw := Redraw.new()


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_paint = Control.new()
	_paint.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_paint.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_paint.draw.connect(_draw_report)
	add_child(_paint)
	visibility_changed.connect(_on_shown)


## The map is covered, so nothing of it is drawn while the report is up.
func _on_shown() -> void:
	var up := is_visible_in_tree()
	get_viewport().disable_3d = up
	if up:
		_age = 0.0
		_shown_for = 0


func _exit_tree() -> void:
	get_viewport().disable_3d = false


func _process(delta: float) -> void:
	if not is_visible_in_tree() or report.is_empty():
		return
	_age += delta
	_line_up()
	var moving := minf(_age, 1.6)
	_redraw.when_changed(_paint, [size, report.hash(), prompts, clock, moving, _places()])


func _line_up() -> void:
	var best: Array = report.best
	var who := hash(best.map(func(b: Dictionary) -> Array: return [b.id, b.weapon]))
	if who == _shown_for:
		return
	_shown_for = who
	if _stage == null:
		_stage = (load(LINEUP) as GDScript).new() as ShowStage
		var scene := get_tree().current_scene
		_stage.map = Maps.of_scene(scene.scene_file_path if scene != null else "")
		_stage.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		add_child(_stage)
		move_child(_stage, 0)
	_stage.call(&"line_up", best, bool(report.best_ours), Color(report.best_colour))


## Where each of the line-up stands across the design's width.
func _places() -> Array:
	var out := []
	var scale := MatchPaint.design_scale(size)
	var origin := MatchPaint.design_origin(size)
	for i in (report.best as Array).size():
		var x: float = float(_stage.call(&"across", i)) * size.x if _stage != null else size.x / 2.0
		out.append(roundf((x - origin.x) / scale))
	return out


# --- What it says ------------------------------------------------------------------


## The report on a match from `info` (`NetClient.match_info`) and `roster`.
## `weapon_of` gives a player's weapon key by id.
static func build(info: Dictionary, roster: Array, weapon_of: Callable) -> Dictionary:
	var mine := int(info.my_team)
	var winner := int(info.winner)
	var won := winner >= 0 and winner == mine
	var scores: PackedInt32Array = info.scores
	# A draw lines up our own side.
	var side := winner if winner >= 0 else mine
	return {
		"title": "DRAW" if winner < 0 else ("VICTORY" if won else "DEFEAT"),
		"plate": MatchPaint.PLATE if winner < 0 else (UiTheme.VICTORY if won else UiTheme.DEFEAT),
		"mode": String(info.get("mode_name", "")),
		"ours": scores[mine] if scores.size() == 2 and mine >= 0 else 0,
		"theirs": scores[1 - mine] if scores.size() == 2 and mine >= 0 else 0,
		"best":
		lineup(roster.filter(func(e: Dictionary) -> bool: return e.team == side), weapon_of),
		"best_ours": side == mine,
		"best_colour": TeamColours.of(side == mine),
		"tables": [table(info, roster, mine), table(info, roster, 1 - mine)],
	}


## The line-up: `players` best first, each with a title: MVP for the best,
## then what each of the rest did more of than the others.
static func lineup(players: Array, weapon_of: Callable) -> Array:
	var order := players.duplicate()
	order.sort_custom(
		func(a: Dictionary, b: Dictionary) -> bool:
			return a.score > b.score if a.score != b.score else a.kills > b.kills
	)
	order = order.slice(0, 4)
	var titles := titles_for(order)
	var out := []
	for i in order.size():
		var p: Dictionary = order[i]
		(
			out
			. append(
				{
					"id": p.id,
					"name": p.name,
					"me": p.me,
					"title": titles[i],
					"line": "%d kills  ·  %s K/D" % [p.kills, ratio(p.kills, p.deaths)],
					"weapon": String(weapon_of.call(int(p.id))),
				}
			)
		)
	return out


## A title for each of `players`, best first: the best is the MVP, and each
## other takes a figure they truly lead the side in, the MVP counted too, or
## says where they placed.
static func titles_for(players: Array) -> Array:
	var titles := []
	titles.resize(players.size())
	titles.fill("")
	if players.is_empty():
		return titles
	titles[0] = "MVP"
	for i in range(1, players.size()):
		titles[i] = ["2ND", "3RD", "4TH"][mini(i, 3) - 1]
	var titled := [0]
	var awards := [
		["MOST ON OBJECTIVE", _objective],
		["MOST KILLS", func(p: Dictionary) -> float: return p.kills],
		["MOST DAMAGE", func(p: Dictionary) -> float: return p.get("damage", 0)],
		["BEST STREAK", func(p: Dictionary) -> float: return p.get("best_streak", 0)],
		["BEST AIM", func(p: Dictionary) -> float: return _accuracy(p)],
		["HEADHUNTER", func(p: Dictionary) -> float: return p.get("headshots", 0)],
	]
	for award: Array in awards:
		var most := 0.0
		var who := -1
		for i in players.size():
			var value := float((award[1] as Callable).call(players[i]))
			if value > most:
				most = value
				who = i
		if who >= 0 and who not in titled:
			titles[who] = award[0]
			titled.append(who)
	return titles


static func _objective(p: Dictionary) -> float:
	return (
		float(p.get("hill_seconds", 0))
		+ 30.0 * (int(p.get("captures", 0)) + int(p.get("defuses", 0)))
		+ 10.0 * int(p.get("defends", 0))
	)


static func _accuracy(p: Dictionary) -> float:
	var shots := int(p.get("shots", 0))
	return float(p.get("hits", 0)) / shots if shots > 0 else 0.0


## Kills over deaths, as a player reads it: kills themselves with no deaths.
static func ratio(kills: int, deaths: int) -> String:
	return "%.2f" % (float(kills) / maxi(deaths, 1))


## One team's figures: {"name", "colour", "score", "headings", "rows"}, each
## row {"cells", "me"}. The mode's own columns come after damage.
static func table(info: Dictionary, roster: Array, team: int) -> Dictionary:
	var mode := String(info.get("mode", ""))
	var headings := ["Score", "K", "D", "K/D", "Damage"]
	var extra: Array = (
		{"hardpoint": ["Hill"], "dom": ["Caps", "Def"], "snd": ["Plants", "Defuses"]}.get(mode, [])
	)
	headings.append_array(extra)
	headings.append_array(["Streak", "Acc"])
	var rows := []
	for p: Dictionary in roster:
		if p.team != team:
			continue
		var cells := [
			MatchPaint.number(p.score),
			str(p.kills),
			str(p.deaths),
			ratio(p.kills, p.deaths),
			MatchPaint.number(int(p.get("damage", 0))),
		]
		match mode:
			"hardpoint":
				var hill := int(p.get("hill_seconds", 0))
				cells.append("%d:%02d" % [hill / 60, hill % 60])
			"dom":
				cells.append(str(p.get("captures", 0)))
				cells.append(str(p.get("defends", 0)))
			"snd":
				cells.append(str(p.get("captures", 0)))
				cells.append(str(p.get("defuses", 0)))
		cells.append(str(p.get("best_streak", 0)))
		var fired := int(p.get("shots", 0)) > 0
		cells.append("%d%%" % roundi(_accuracy(p) * 100.0) if fired else "—")
		rows.append({"name": p.name, "cells": cells, "me": p.me})
	var ours := team == int(info.my_team)
	var scores: PackedInt32Array = info.scores
	return {
		"name": "YOUR TEAM" if ours else "ENEMY",
		"colour": TeamColours.of(ours),
		"score": MatchPaint.number(scores[team]) if scores.size() == 2 and team >= 0 else "",
		"headings": headings,
		"rows": rows,
	}


# --- Drawing -------------------------------------------------------------------------


func _draw_report() -> void:
	if report.is_empty():
		return
	var scale := MatchPaint.design_scale(size)
	var origin := MatchPaint.design_origin(size)
	# The picture falls away to dark under the figures.
	var from := origin.y + 430.0 * scale
	var to := origin.y + TABLE_TOP * scale
	var clear := Color(UiTheme.INK, 0.0)
	var dark := Color(UiTheme.INK, 0.9)
	_paint.draw_polygon(
		PackedVector2Array(
			[Vector2(0, from), Vector2(size.x, from), Vector2(size.x, to), Vector2(0, to)]
		),
		PackedColorArray([clear, clear, dark, dark])
	)
	_paint.draw_rect(Rect2(0, to, size.x, size.y - to), dark)
	_paint.draw_set_transform(origin, 0.0, Vector2(scale, scale))
	_draw_result()
	var places := _places()
	for i in places.size():
		_draw_player(report.best[i], float(places[i]), i)
	for i in 2:
		_draw_table(report.tables[i], LEFT if i == 0 else RIGHT - TABLE_W)
	_draw_foot()
	_paint.draw_set_transform(Vector2.ZERO)


## Top left the result on its colour, top right the score.
func _draw_result() -> void:
	var land := 1.0 - pow(1.0 - clampf(_age / LAND, 0.0, 1.0), 3.0)
	var word := String(report.title)
	var width := Paint.text_width(Paint.DISPLAY, word, 72) + 56.0
	var box := Rect2(LEFT - (1.0 - land) * 80.0, 48, width, 86)
	_paint.draw_rect(box, Color(report.plate, land))
	Paint.text(
		_paint,
		Paint.DISPLAY,
		word,
		Vector2(box.position.x + 26.0, 116),
		72,
		Color(UiTheme.TEXT, land),
		0.0,
		false
	)
	Paint.text(
		_paint,
		Paint.LABEL,
		String(report.mode).to_upper(),
		Vector2(box.end.x + 24.0, 86),
		26,
		Color(UiTheme.TEXT, land)
	)
	Paint.text(
		_paint,
		Paint.LABEL_LIGHT,
		String(report.get("reason", "")),
		Vector2(box.end.x + 24.0, 118),
		23,
		Color(UiTheme.TEXT_DIM, land)
	)
	var right := RIGHT
	right -= Paint.text_right(
		_paint, Paint.DISPLAY, str(report.theirs), Vector2(right, 118), 84, TeamColours.enemy
	)
	right -= 22.0
	_paint.draw_rect(Rect2(right - 14.0, 86, 14, 5), UiTheme.TEXT_DIM)
	Paint.text_right(
		_paint, Paint.DISPLAY, str(report.ours), Vector2(right - 36.0, 118), 84, TeamColours.ally
	)


## One of the line-up: a plate at their feet with their title, name, and line.
func _draw_player(who: Dictionary, x: float, index: int) -> void:
	var into := clampf((_age - 0.25 - index * STEP) / 0.2, 0.0, 1.0)
	if into <= 0.0:
		return
	var first := index == 0
	var width := PLATE_W + (28.0 if first else 0.0)
	var y := PLATE_Y + (1.0 - into) * 14.0
	var box := Rect2(x - width / 2.0, y, width, 74)
	_paint.draw_rect(box, Color(MatchPaint.PLATE, MatchPaint.PLATE.a * into))
	var colour: Color = report.best_colour
	_paint.draw_rect(Rect2(box.position, Vector2(width, 3)), Color(colour, into))
	var ink := MatchPaint.SELF_ROW if who.me else UiTheme.TEXT
	Paint.text_centred(
		_paint,
		Paint.LABEL,
		_fitted(String(who.name), width - 24.0, 28),
		Vector2(x, y + 34.0),
		28,
		Color(ink, into),
		0.0,
		false
	)
	Paint.text_centred(
		_paint,
		Paint.LABEL_LIGHT,
		String(who.line),
		Vector2(x, y + 60.0),
		20,
		Color(UiTheme.TEXT_DIM, into),
		0.0,
		false
	)
	var title := String(who.title)
	if title == "":
		return
	var size_of := 24 if first else 19
	var tag_w := Paint.text_width(Paint.DISPLAY, title, size_of) + 26.0
	var tag_h := size_of + 10.0
	var tag := Rect2(x - tag_w / 2.0, y - tag_h, tag_w, tag_h)
	var fill := UiTheme.READY if first else UiTheme.LABEL_BOX
	_paint.draw_rect(tag, Color(fill, into))
	Paint.text_centred(
		_paint,
		Paint.DISPLAY,
		title,
		Vector2(x, tag.end.y - 7.0),
		size_of,
		Color(UiTheme.READY_INK if first else UiTheme.LABEL_INK, into),
		0.0,
		false
	)


func _draw_table(section: Dictionary, left: float) -> void:
	var colour: Color = section.colour
	var head := Rect2(left, TABLE_TOP, TABLE_W, HEAD_H)
	_paint.draw_rect(head, Color(0.02, 0.026, 0.034, 0.94))
	_paint.draw_rect(Rect2(head.position, Vector2(TABLE_W, 3)), colour)
	Paint.text(
		_paint,
		Paint.DISPLAY,
		String(section.name),
		Vector2(left + 16.0, TABLE_TOP + 31.0),
		25,
		colour,
		0.0,
		false
	)
	var headings: Array = section.headings
	var pitch := (TABLE_W - NAME_W - 8.0) / headings.size()
	for i in headings.size():
		Paint.text_centred(
			_paint,
			Paint.LABEL_LIGHT,
			String(headings[i]),
			Vector2(left + NAME_W + (i + 0.5) * pitch, TABLE_TOP + 30.0),
			18,
			UiTheme.TEXT_DIM,
			0.0,
			false
		)
	var y := TABLE_TOP + HEAD_H + 1.0
	for row: Dictionary in section.rows:
		var box := Rect2(left, y, TABLE_W, ROW_H)
		_paint.draw_rect(box, Color(0.045, 0.054, 0.068, 0.9))
		_paint.draw_rect(Rect2(box.position, Vector2(3, ROW_H)), Color(colour, 0.85))
		if row.me:
			Shapes.row_rules(_paint, box, UiTheme.SELF)
		var ink := MatchPaint.SELF_ROW if row.me else UiTheme.TEXT
		Paint.text(
			_paint,
			Paint.LABEL,
			_fitted(String(row.name), NAME_W - 24.0, 22),
			Vector2(left + 16.0, y + 26.0),
			22,
			ink,
			0.0,
			false
		)
		for i in headings.size():
			Paint.text_centred(
				_paint,
				Paint.LABEL_LIGHT,
				String(row.cells[i]),
				Vector2(left + NAME_W + (i + 0.5) * pitch, y + 26.0),
				22,
				ink,
				0.0,
				false
			)
		y += ROW_H + 1.0


func _draw_foot() -> void:
	_paint.draw_rect(Rect2(LEFT, FOOT_Y - 40.0, RIGHT - LEFT, 1), UiTheme.LINE)
	var x := LEFT
	for prompt: Dictionary in prompts:
		x += Paint.key_cap(_paint, String(prompt.key), Vector2(x, FOOT_Y - 24.0), 30.0) + 11.0
		var ink := UiTheme.READY if bool(prompt.get("lit", false)) else UiTheme.TEXT
		x += Paint.text(_paint, Paint.LABEL, String(prompt.text), Vector2(x, FOOT_Y), 25, ink)
		x += 40.0
	Paint.text_right(_paint, Paint.LABEL_LIGHT, clock, Vector2(RIGHT, FOOT_Y), 23, UiTheme.TEXT_DIM)


## `text`, cut short to fit `width`.
static func _fitted(text: String, width: float, size_of: int) -> String:
	if Paint.text_width(Paint.LABEL, text, size_of) <= width:
		return text
	while text.length() > 1 and Paint.text_width(Paint.LABEL, text + "…", size_of) > width:
		text = text.left(-1)
	return text.strip_edges() + "…"
