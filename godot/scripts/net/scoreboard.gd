extends Control
## The scoreboard, held open with Tab (Back on a gamepad) and shown at the end
## of a match: the mode, its goal, and the clock along the top, then a block
## per team, ours first, with the team's score and name in its colour over the
## column names and a row per player.
##
## Our row is yellow with rules along its top and bottom; players out of the
## round (Search and Destroy) are faded with a skull. The last column is a
## ping meter. `tdm_hud.gd` fills `title`, `clock`, `top`, and `sections`, and
## the board draws only when one of them changes.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Shapes := preload("res://scripts/ui/hud_shapes.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")

## The panel at the 1600x900 design size, centred.
const WIDTH := 1160.0
const HEADER_H := 46.0
const TEAM_H := 58.0
const ROW_H := 38.0
const ROW_PITCH := 39.0
const TEAM_GAP := 10.0
const COLUMN_W := 116.0
const PING_W := 76.0
## The board's plates: near solid, so the scene never prints through a row.
const HEADER_FILL := Color(0.02, 0.026, 0.034, 0.94)
const ROW_FILL := Color(0.045, 0.054, 0.068, 0.9)
## Where the panel's top sits when held open, and under the result banner.
const TOP := 176.0
const FADE := 0.1

## The number columns' face: the row font with tabular figures, so digits
## and grouping commas line up from row to row.
static var _figures_font: FontVariation

var title := ""
var clock := ""
## The panel's top at the design size (lower under the result banner).
var top := TOP
## Each section: {"name", "score" (String, may be empty), "colour", "headings":
## Array[String] (the first is the name column, unused), "rows": Array of
## {"cells": Array[String], "me": bool, "faint": bool (out of the round),
## "tag": String}}.
var sections: Array = []

var _age := 0.0
var _left := (MatchPaint.DESIGN.x - WIDTH) / 2.0
## What the last picture was drawn from.
var _drawn := []


static func _figures() -> Font:
	if _figures_font == null:
		_figures_font = FontVariation.new()
		_figures_font.base_font = Paint.LABEL_LIGHT
		var tnum := TextServerManager.get_primary_interface().name_to_tag("tnum")
		_figures_font.opentype_features = {tnum: 1}
	return _figures_font


## "7 / 8 ready": how many of `roster` are ready for the match. Bots are
## always ready, so they count, as the lobby's READY tags show them; the match
## starts when the count is full.
static func ready_count(roster: Array) -> String:
	var ready := 0
	for entry: Dictionary in roster:
		if entry.bot or entry.get("ready", false):
			ready += 1
	return "%d / %d ready" % [ready, roster.size()]


func _ready() -> void:
	visibility_changed.connect(func() -> void: _age = 0.0)


func _process(delta: float) -> void:
	if not visible:
		return
	_age += delta
	modulate.a = clampf(_age / FADE, 0.0, 1.0)
	var state := [size, title, clock, top, sections.hash()]
	if state != _drawn:
		_drawn = state
		queue_redraw()


func _draw() -> void:
	if sections.is_empty():
		return
	var scale := MatchPaint.design_scale(size)
	draw_set_transform(MatchPaint.design_origin(size), 0.0, Vector2(scale, scale))
	_draw_header()
	var y := top + HEADER_H + 2.0
	for section: Dictionary in sections:
		var columns := _columns(section.headings)
		_draw_team(section, columns, y)
		y += TEAM_H + 1.0
		for row: Dictionary in section.rows:
			_draw_row(row, section, Rect2(_left, y, WIDTH, ROW_H), columns)
			y += ROW_PITCH
		y += TEAM_GAP
	draw_set_transform(Vector2.ZERO)


## The middle and width of every column after the name, from the right.
func _columns(headings: Array) -> Array[Vector2]:
	var out: Array[Vector2] = []
	var right := _left + WIDTH
	for i in range(headings.size() - 1, 0, -1):
		var width := PING_W if String(headings[i]) == "Ping" else COLUMN_W
		out.push_front(Vector2(right - width / 2.0, width))
		right -= width
	return out


func _draw_header() -> void:
	draw_rect(Rect2(_left, top, WIDTH, HEADER_H), HEADER_FILL)
	var baseline := top + 32.0
	# The mode, then its goal or round after the dot, dimmer.
	var parts := title.split("  ·  ", true, 1)
	var x := _left + 18.0
	x += Paint.text(
		self, Paint.DISPLAY, parts[0], Vector2(x, baseline), 26, UiTheme.TEXT, 0.0, false
	)
	if parts.size() > 1:
		Paint.text(
			self,
			Paint.LABEL_LIGHT,
			parts[1],
			Vector2(x + 18.0, baseline),
			22,
			UiTheme.TEXT_DIM,
			0.0,
			false
		)
	if clock != "":
		Paint.text_right(
			self, Paint.DISPLAY, clock, Vector2(_left + WIDTH - 18.0, baseline), 26, UiTheme.TEXT
		)


func _draw_team(section: Dictionary, columns: Array[Vector2], y: float) -> void:
	var colour: Color = section.colour
	var rect := Rect2(_left, y, WIDTH, TEAM_H)
	draw_rect(rect, HEADER_FILL)
	draw_rect(Rect2(rect.position, Vector2(WIDTH, 3.0)), colour)
	var x := _left + 18.0
	var baseline := y + 44.0
	var score := String(section.get("score", ""))
	if score != "":
		x += Paint.text(
			self, Paint.DISPLAY, score, Vector2(x, baseline), 46, UiTheme.TEXT, 0.0, false
		)
		x += 16.0
	Paint.text(
		self, Paint.LABEL, String(section.name), Vector2(x, baseline), 28, colour, 0.0, false
	)
	for i in columns.size():
		Paint.text_centred(
			self,
			Paint.LABEL_LIGHT,
			String(section.headings[i + 1]),
			Vector2(columns[i].x, baseline),
			18,
			UiTheme.TEXT_DIM,
			0.0,
			false
		)


func _draw_row(row: Dictionary, section: Dictionary, rect: Rect2, columns: Array[Vector2]) -> void:
	var me: bool = row.get("me", false)
	var out: bool = row.get("faint", false)
	draw_rect(rect, ROW_FILL)
	draw_rect(Rect2(rect.position, Vector2(3.0, rect.size.y)), Color(section.colour, 0.85))
	if me:
		Shapes.row_rules(self, rect, UiTheme.SELF)
	var ink := MatchPaint.SELF_ROW if me else UiTheme.TEXT
	if out:
		ink = Color(ink, 0.45)
	var baseline := rect.position.y + 27.0
	var x := rect.position.x + 18.0
	x += Paint.text(
		self, Paint.LABEL, String(row.cells[0]), Vector2(x, baseline), 22, ink, 0.0, false
	)
	if out:
		MatchPaint.skull(self, Vector2(x + 20.0, rect.get_center().y), 18.0, UiTheme.TEXT_DIM)
		x += 28.0
	var tag := String(row.get("tag", ""))
	if tag != "":
		Paint.text(
			self,
			Paint.LABEL_LIGHT,
			tag,
			Vector2(x + 10.0, baseline),
			17,
			UiTheme.TEXT_FAINT,
			0.0,
			false
		)
	for i in columns.size():
		var cell := String(row.cells[i + 1])
		if String(section.headings[i + 1]) == "Ping":
			var ping := int(cell) if cell.is_valid_int() else -1
			var at := Vector2(columns[i].x - 10.0, baseline - 1.0)
			MatchPaint.ping_bars(self, at, ping, 0.5 if out else 1.0, 0.2)
			continue
		Paint.text_centred(
			self, _figures(), cell, Vector2(columns[i].x, baseline), 22, ink, 0.0, false
		)
