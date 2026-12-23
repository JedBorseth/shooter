extends Control
## One call of the match (`match_calls.gd`) under the match bar: a soft dark
## band, the objective's badge, the word large with a rule in its side's
## colour under it, and a small line of detail. It lands large and settles,
## holds, and lets go; it never comes down to the middle of the screen.
##
## Drawn at the 1600x900 design size and scaled to the screen.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const TeamColours := preload("res://scripts/ui/team_colours.gd")
const Marks := preload("res://scripts/ui/objective_marks.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")

## The word's middle, its size, and the band behind it.
const Y := 180.0
const WORD := 50
const BAND_H := 62.0
const DETAIL_SIZE := 23
const BADGE := 24.0
## Seconds to land, for the rule to run out from the middle, and to let go.
const LAND := 0.14
const RUN := 0.28
const LEAVE := 0.22
## How large the word lands.
const LARGE := 1.5

var _call := {}
var _age := 0.0
var _redraw := Redraw.new()


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_to_group(&"top_centre")


func show_call(entry: Dictionary) -> void:
	_call = entry
	_age = 0.0


func clear() -> void:
	_call = {}


## The word on screen, or "" (tests).
func word() -> String:
	return String(_call.get("word", ""))


## How far down the call reaches on screen (pixels; 0 with none up), for the
## medals and markers that keep clear of it.
func top_taken() -> float:
	if _call.is_empty() or _under_board():
		return 0.0
	var foot := Y + BAND_H / 2.0 + (34.0 if String(_call.detail) != "" else 6.0)
	var scale := MatchPaint.design_scale(size)
	return (
		(
			get_global_transform_with_canvas()
			* (MatchPaint.design_origin(size) + Vector2(0, foot * scale))
		)
		. y
	)


func _process(delta: float) -> void:
	if not _call.is_empty():
		_age += delta
		if _age >= float(_call.seconds) + LEAVE:
			_call = {}
	var moving := 0.0
	if not _call.is_empty():
		# Still between landing and letting go.
		moving = minf(_age, RUN) + maxf(_age - float(_call.seconds), 0.0)
	_redraw.when_changed(self, [_call.hash(), moving, _under_board()])


## A held scoreboard, or the results, covers the top of the screen.
func _under_board() -> bool:
	var board := get_tree().get_first_node_in_group(&"scoreboard") as CanvasItem
	return board != null and board.is_visible_in_tree()


func _draw() -> void:
	if _call.is_empty() or _under_board():
		return
	var scale := MatchPaint.design_scale(size)
	var origin := MatchPaint.design_origin(size)
	var alpha := clampf(_age / (LAND * 0.6), 0.0, 1.0)
	alpha *= 1.0 - clampf((_age - float(_call.seconds)) / LEAVE, 0.0, 1.0)
	var land := 1.0 - pow(1.0 - clampf(_age / LAND, 0.0, 1.0), 3.0)
	var run := 1.0 - pow(1.0 - clampf(_age / RUN, 0.0, 1.0), 3.0)
	var side := String(_call.side)
	var colour := UiTheme.TEXT if side == "" else TeamColours.of(side == "ours")
	var text := String(_call.word)
	var mark: Dictionary = _call.mark
	var width := Paint.text_width(Paint.DISPLAY, text, WORD)
	var badge := BADGE * 2.0 + 16.0 if not mark.is_empty() else 0.0
	draw_set_transform(origin, 0.0, Vector2(scale, scale))
	var half := (width + badge) / 2.0 + 110.0
	Paint.band(self, Rect2(800.0 - half, Y - BAND_H / 2.0, half * 2.0, BAND_H), 0.55 * alpha)
	var reach := (width + badge) / 2.0 * run
	var foot := Y + BAND_H / 2.0
	draw_rect(Rect2(800.0 - reach, foot - 3.0, reach * 2.0, 3.0), Color(colour, alpha))
	var detail := String(_call.detail)
	if detail != "":
		var line := Paint.text_width(Paint.LABEL, detail, DETAIL_SIZE) / 2.0 + 56.0
		Paint.band(self, Rect2(800.0 - line, foot, line * 2.0, 32.0), 0.4 * alpha * run)
		Paint.text_centred(
			self,
			Paint.LABEL,
			detail,
			Vector2(800, foot + 24.0),
			DETAIL_SIZE,
			Color(UiTheme.TEXT, 0.92 * alpha * run)
		)
	# The word and its badge land together, from large to size.
	var big := lerpf(LARGE, 1.0, land) * scale
	draw_set_transform(origin + Vector2(800, Y) * scale, 0.0, Vector2(big, big))
	var ink := UiTheme.TEXT if side != "theirs" else colour.lerp(Color.WHITE, 0.45)
	MatchPaint.big_word(self, text, Vector2(badge / 2.0, -1), WORD, Color(ink, alpha), true)
	if not mark.is_empty():
		var look := mark.duplicate()
		look.fill = UiTheme.NEUTRAL if side == "" else colour
		look.alpha = alpha
		Marks.badge(self, Vector2(-(width + badge) / 2.0 + BADGE, 0), look, BADGE, 1.3)
	draw_set_transform(Vector2.ZERO)
