extends Control
## The match bar, top centre: everything about the match in one place, as the
## current ranked Call of Duty HUDs keep it. Our score, the clock, and their
## score side by side, each score with a thin bar filling toward the limit,
## and the objective on a row under them:
##
## - Hardpoint: who holds the hill and how long it stays there, then where it
##   goes next in the last seconds;
## - Domination: the three flags in their owners' colours, with a ring round
##   one being captured, and in a circle a bar for that flag;
## - Search and Destroy: a figure for every player still alive on each side,
##   and between them our job or the bomb's state.
##
## `tdm_hud.gd` hands it the whole picture as one dictionary (`show_match`),
## and it redraws only when that changes.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const TeamColours := preload("res://scripts/ui/team_colours.gd")
const Marks := preload("res://scripts/ui/objective_marks.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")

const TOP := 20.0
const CLOCK_W := 112.0
const SCORE_W := 92.0
const GAP := 2.0
const BAR_H := 48.0
const ROW_H := 36.0
const WIDTH := CLOCK_W + SCORE_W * 2.0 + GAP * 2.0
## How far down the bar and its objective row reach (design pixels), for the
## calls and medals under it.
const FOOT := TOP + BAR_H + GAP + ROW_H
## The clock turns red for the last seconds.
const URGENT_SECONDS := 30
const PLATE := Color(0.02, 0.026, 0.034, 0.74)

## What is shown; see `show_match`.
var _match := {}
var _redraw := Redraw.new()


## Shows `state`, redrawing only when it differs from what is up:
## - "clock": String, "urgent": bool (red), "quiet": bool (dim: not the match
##   running), "paused": bool (dim behind a pause mark: a held hill);
## - "ours", "theirs": int, "limit": int (0 for none);
## - "objective": {} for none, or one of
##   {"kind": "hill", "fill": Color, "words": String, "time": String,
##   "warn": bool};
##   {"kind": "flags", "half": 1 or 2, "flags": Array of markers
##   (`Marks.badge`), "capture": {"words", "progress", "colour"} or {}};
##   {"kind": "round", "ours": [alive, total], "theirs": [alive, total],
##   "words": String, "colour": Color, "site": String}.
func show_match(state: Dictionary) -> void:
	_match = state
	_redraw.when_changed(self, [state])


## What is shown now (tests).
func shown() -> Dictionary:
	return _match


func _draw() -> void:
	if _match.is_empty():
		return
	var middle := roundf(size.x / 2.0)
	var left := middle - WIDTH / 2.0
	_draw_score(Rect2(left, TOP, SCORE_W, BAR_H), int(_match.ours), true)
	_draw_score(Rect2(middle + CLOCK_W / 2.0 + GAP, TOP, SCORE_W, BAR_H), int(_match.theirs), false)
	_draw_clock(Rect2(middle - CLOCK_W / 2.0, TOP, CLOCK_W, BAR_H))
	var objective: Dictionary = _match.get("objective", {})
	if objective.is_empty():
		return
	var row := Rect2(left, TOP + BAR_H + GAP, WIDTH, ROW_H)
	draw_rect(row, PLATE)
	match String(objective.kind):
		"hill":
			_draw_hill(row, objective)
		"flags":
			_draw_flags(row, objective)
		"round":
			_draw_round(row, objective)


## A side's score on a plate in its colour, with a bar along the foot filling
## toward the limit, ours and theirs both from the clock outward.
func _draw_score(rect: Rect2, score: int, ours: bool) -> void:
	var colour := TeamColours.of(ours)
	draw_rect(rect, Color(colour.darkened(0.68), 0.88))
	Paint.text_centred(
		self,
		Paint.DISPLAY,
		str(score),
		Vector2(rect.get_center().x, rect.position.y + 35.0),
		34,
		UiTheme.TEXT,
		0.0,
		false
	)
	var track := Rect2(rect.position.x, rect.end.y - 4.0, rect.size.x, 4.0)
	draw_rect(track, Color(0, 0, 0, 0.45))
	var limit := int(_match.get("limit", 0))
	var share := 1.0 if limit <= 0 else clampf(float(score) / limit, 0.0, 1.0)
	var width := roundf(track.size.x * share)
	var x := track.end.x - width if ours else track.position.x
	draw_rect(Rect2(x, track.position.y, width, track.size.y), colour)


func _draw_clock(rect: Rect2) -> void:
	draw_rect(rect, PLATE)
	var colour := UiTheme.TEXT
	if _match.get("urgent", false):
		colour = UiTheme.HARM.lightened(0.2)
	elif _match.get("quiet", false) or _match.get("paused", false):
		colour = UiTheme.TEXT_FAINT
	var words := String(_match.clock)
	var digits := words.contains(":")
	var middle := rect.get_center().x
	if _match.get("paused", false):
		# The pause mark stands before the digits.
		middle += 8.0
		var left := middle - Paint.text_width(Paint.DISPLAY, words, 34) / 2.0 - 16.0
		for i in 2:
			draw_rect(Rect2(left + i * 6.0, rect.position.y + 16.0, 3.0, 16.0), UiTheme.TEXT)
	Paint.text_centred(
		self,
		Paint.DISPLAY if digits else Paint.LABEL,
		words,
		Vector2(middle, rect.position.y + (36.0 if digits else 31.0)),
		34 if digits else 20,
		colour,
		0.0,
		false
	)


## The hill's marker in its holder's colour and what is happening to it on the
## left, and how long it stays on the right.
func _draw_hill(row: Rect2, objective: Dictionary) -> void:
	var baseline := row.position.y + 25.0
	Marks.badge(
		self,
		Vector2(row.position.x + 21.0, row.get_center().y),
		{"fill": objective.fill, "glyph": "zone"},
		12.0,
		1.0
	)
	var colour := UiTheme.READY if objective.get("warn", false) else UiTheme.TEXT
	Paint.text(
		self,
		Paint.LABEL,
		String(objective.words),
		Vector2(row.position.x + 42.0, baseline),
		20,
		colour,
		0.0,
		false
	)
	Paint.text_right(
		self,
		Paint.DISPLAY,
		String(objective.time),
		Vector2(row.end.x - 12.0, baseline + 1.0),
		25,
		colour,
		0.0,
		false
	)


func _draw_flags(row: Rect2, objective: Dictionary) -> void:
	var flags: Array = objective.flags
	var pitch := 58.0
	var x := row.get_center().x - pitch * (flags.size() - 1) / 2.0
	for flag: Dictionary in flags:
		Marks.badge(self, Vector2(x, row.get_center().y), flag, 14.0, 1.0)
		x += pitch
	Paint.text(
		self,
		Paint.LABEL,
		"HALF %d" % int(objective.half),
		Vector2(row.position.x + 10.0, row.position.y + 24.0),
		17,
		UiTheme.TEXT_DIM,
		0.0,
		false
	)
	var capture: Dictionary = objective.get("capture", {})
	if capture.is_empty():
		return
	# The flag we stand in: a row of its own that fills with the capture.
	var bar := Rect2(row.position.x, row.end.y + GAP, row.size.x, 28.0)
	draw_rect(bar, PLATE)
	var colour: Color = capture.colour
	draw_rect(
		Rect2(bar.position, Vector2(bar.size.x * float(capture.progress), bar.size.y)),
		Color(colour.darkened(0.45), 0.9)
	)
	Paint.text_centred(
		self,
		Paint.LABEL,
		String(capture.words),
		Vector2(bar.get_center().x, bar.position.y + 21.0),
		19,
		UiTheme.TEXT
	)


## The players left on each side, ours on the left, and the bomb between.
func _draw_round(row: Rect2, objective: Dictionary) -> void:
	_draw_alive(row, objective.ours, true)
	_draw_alive(row, objective.theirs, false)
	var words := String(objective.words)
	var colour: Color = objective.colour
	var middle := row.get_center()
	var baseline := row.position.y + 25.0
	var site := String(objective.get("site", ""))
	if site == "":
		Paint.text_centred(
			self, Paint.LABEL, words, Vector2(middle.x, baseline), 19, colour, 0.0, false
		)
		return
	# The planted site's marker beside the word.
	var width := Paint.text_width(Paint.LABEL, words, 19) + 32.0
	Marks.badge(
		self,
		Vector2(middle.x - width / 2.0 + 12.0, middle.y),
		{"fill": UiTheme.HARM, "letter": site},
		12.0,
		1.0
	)
	Paint.text(
		self,
		Paint.LABEL,
		words,
		Vector2(middle.x - width / 2.0 + 32.0, baseline),
		19,
		colour,
		0.0,
		false
	)


## A figure per player on a side, counted from the clock outward: solid while
## alive, a faint outline once out of the round.
func _draw_alive(row: Rect2, count: Array, ours: bool) -> void:
	var colour := TeamColours.of(ours)
	var direction := -1.0 if ours else 1.0
	var pitch := 20.0
	var x := row.get_center().x + direction * (CLOCK_W / 2.0 + 15.0)
	for i in int(count[1]):
		var at := Vector2(x + direction * pitch * i, row.get_center().y)
		_figure(at, colour if i < int(count[0]) else Color(1, 1, 1, 0.18))


## Head and shoulders, 14 by 20 pixels.
func _figure(at: Vector2, colour: Color) -> void:
	draw_circle(at + Vector2(0, -5.5), 4.2, colour, true, -1.0, true)
	draw_colored_polygon(
		PackedVector2Array(
			[
				at + Vector2(-7.0, 10.0),
				at + Vector2(-7.0, 4.0),
				at + Vector2(-4.0, 0.5),
				at + Vector2(4.0, 0.5),
				at + Vector2(7.0, 4.0),
				at + Vector2(7.0, 10.0),
			]
		),
		colour
	)
