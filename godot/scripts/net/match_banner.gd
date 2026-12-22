extends Control
## Match announcements in the upper middle, over the world. Mode HUDs set the
## fields each frame, and it draws only when one changes or moves:
##
## - the countdown before a match or round: the mode (or round and side), the
##   objective, and the seconds as one big number;
## - the title: VICTORY on green, DEFEAT on crimson, round results in their
##   side's colour, with why ("Time limit reached") on a plate under it;
## - after a round or match, the score across the middle: our side's name and
##   score, theirs, and the goal under them;
## - calls (halftime) under the match bar, or under the title while one shows;
## - a prompt hint in the lower third ("[L] Pick a class").
##
## Drawn at the 1600x900 design size and scaled to the screen.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")

## The team strip, at the design size: two halves either side of the middle.
const STRIP_TOP := 410.0
const STRIP_H := 88.0
const HALF_W := 330.0
## Where the title's middle sits: the match bar's place, as the bar steps
## aside for every result.
const TITLE_Y := 82.0
## Under the death card and its respawn count, at any HUD size.
const HINT_Y := 756.0
## Where a call's plate sits, under the match bar and its objective row.
const CALL_Y := 160.0
## Seconds a title, a call, or the strip takes to arrive, and how long the
## scores take to count up.
const ARRIVE := 0.12
const COUNT := 0.5

## The main banner, and a smaller call below it.
var title := ""
var detail := ""
## The rule along the foot of the title's plate.
var colour := UiTheme.TEXT
## The title plate's fill; clear for the dark plate.
var plate := Color.TRANSPARENT
## A small line at the foot of the screen ("Next match in 12").
var footnote := ""
var callout := ""
var callout_detail := ""
var callout_colour := UiTheme.TEXT
## 0 to 1; calls fade out on their own clock.
var callout_alpha := 1.0
## A prompt in the lower third: "[KEY] text", or empty.
var hint := ""
var hint_colour := UiTheme.TEXT
## Seconds left on a countdown (0 for none), with the mode or round above
## the number and the objective under it.
var countdown := 0.0
var countdown_mode := ""
var countdown_objective := ""
## The team strip after a match: {"left": side, "right": side, "goal"
## ("First to 250", optional)}, each side {"name", "score": int, "team": int,
## "colour"}; empty for none.
var strip := {}

var _title_age := 0.0
var _shown_title := ""
var _callout_age := 0.0
var _shown_callout := ""
var _strip_age := 0.0
## The foot of the title and the call at the top (design units; 0 with
## neither), for the medals and markers that keep clear of them.
var _foot := 0.0
## Everything the last picture was drawn from.
var _redraw := Redraw.new()


func _enter_tree() -> void:
	add_to_group(&"top_centre")


## How far down the title and the call at the top reach on screen (pixels; 0
## with neither showing).
func top_taken() -> float:
	if _foot <= 0.0:
		return 0.0
	var scale := MatchPaint.design_scale(size)
	var origin := MatchPaint.design_origin(size)
	return (get_global_transform_with_canvas() * (origin + Vector2(0.0, _foot * scale))).y


func _process(delta: float) -> void:
	if title != _shown_title:
		_shown_title = title
		_title_age = 0.0
	_title_age += delta
	if callout != _shown_callout:
		_shown_callout = callout
		_callout_age = 0.0
	_callout_age += delta
	_strip_age = _strip_age + delta if not strip.is_empty() else 0.0
	_redraw.when_changed(self, _state())


## What the picture depends on, with each clock held once its part has
## arrived, so a still banner is not redrawn.
func _state() -> Array:
	return [
		size,
		_under_board(),
		[title, detail, colour, plate, footnote],
		minf(_title_age, ARRIVE) if title != "" else 0.0,
		[callout, callout_detail, callout_colour, callout_alpha],
		minf(_callout_age, ARRIVE) if callout != "" else 0.0,
		[hint, hint_colour, countdown_mode, countdown_objective],
		# The number holds still between its arrival and its last 150 ms.
		_count_look() if countdown > 0.0 else Vector3.ZERO,
		strip.hash(),
		minf(_strip_age, ARRIVE + COUNT),
	]


func _draw() -> void:
	_foot = 0.0
	# A held scoreboard on a layer above covers the mode's calls; its plates
	# are see-through, so they would show through it.
	if _under_board():
		return
	var scale := MatchPaint.design_scale(size)
	draw_set_transform(MatchPaint.design_origin(size), 0.0, Vector2(scale, scale))
	if countdown > 0.0:
		_draw_countdown()
	if not strip.is_empty():
		_draw_strip()
	if title != "":
		_draw_title()
	if callout != "":
		_draw_callout()
	if hint != "":
		Paint.prompt(self, Paint.split_key(hint, hint_colour), 800.0, HINT_Y, 20)
	draw_set_transform(Vector2.ZERO)


func _under_board() -> bool:
	var board := get_tree().get_first_node_in_group(&"scoreboard") as CanvasItem
	if board == null or not board.is_visible_in_tree():
		return false
	var mine := get_canvas_layer_node()
	var theirs := board.get_canvas_layer_node()
	return mine != null and theirs != null and mine.layer < theirs.layer


func _draw_title() -> void:
	var alpha := clampf(_title_age / ARRIVE, 0.0, 1.0)
	var fill := plate if plate.a > 0.0 else MatchPaint.PLATE
	var rule := colour if plate.a <= 0.0 else fill.lightened(0.3)
	var centre := Vector2(800, TITLE_Y)
	var rect := MatchPaint.banner(self, centre, title, fill, rule, alpha, 54)
	var below := rect.end.y + 8.0
	if detail != "":
		MatchPaint.reason_plate(self, Vector2(800, below), detail, alpha)
		below += 44.0
	_foot = maxf(_foot, below)
	if footnote != "":
		# A fixed width, so the plate holds still as the seconds tick.
		var width := maxf(Paint.text_width(Paint.LABEL, footnote, 20) + 32.0, 200.0)
		draw_rect(
			Rect2(800.0 - width / 2.0, 852.0, width, 34.0),
			Color(MatchPaint.PLATE, MatchPaint.PLATE.a * alpha)
		)
		Paint.text_centred(
			self,
			Paint.LABEL,
			footnote,
			Vector2(800, 876.0),
			20,
			Color(UiTheme.TEXT, alpha),
			0.0,
			false
		)


func _draw_callout() -> void:
	var alpha := callout_alpha * clampf(_callout_age / ARRIVE, 0.0, 1.0)
	if alpha <= 0.0:
		return
	var y := maxf(CALL_Y, _foot + 34.0)
	var rect := MatchPaint.banner(
		self, Vector2(800, y), callout, MatchPaint.PLATE, callout_colour, alpha, 34
	)
	_foot = rect.end.y + 8.0
	if callout_detail != "":
		MatchPaint.reason_plate(self, Vector2(800, rect.end.y), callout_detail, alpha)
		_foot += 36.0


## The countdown's number, its size, and its alpha: each second lands a little
## large, settles, and fades as the next is due.
func _count_look() -> Vector3:
	var number := ceilf(countdown)
	var shown := number - countdown
	var pop := lerpf(1.25, 1.0, 1.0 - pow(1.0 - clampf(shown / 0.2, 0.0, 1.0), 3.0))
	return Vector3(number, pop, clampf((1.0 - shown) / 0.15, 0.0, 1.0))


func _draw_countdown() -> void:
	var look := _count_look()
	var centre := Vector2(800, 236)
	# The mode or round over the objective, on one plate.
	var width := maxf(
		Paint.text_width(Paint.DISPLAY, countdown_mode.to_upper(), 30),
		Paint.text_width(Paint.LABEL_LIGHT, countdown_objective, 22)
	)
	var rect := Rect2(centre.x - width / 2.0 - 28.0, centre.y - 46.0, width + 56.0, 88.0)
	draw_rect(rect, MatchPaint.PLATE)
	Paint.text_centred(
		self,
		Paint.DISPLAY,
		countdown_mode.to_upper(),
		centre - Vector2(0, 10),
		30,
		UiTheme.TEXT,
		0.0,
		false
	)
	Paint.text_centred(
		self,
		Paint.LABEL_LIGHT,
		countdown_objective,
		centre + Vector2(0, 24),
		22,
		UiTheme.TEXT_DIM,
		0.0,
		false
	)
	MatchPaint.big_word(
		self,
		str(int(look.x)),
		Vector2(centre.x, rect.end.y + 74.0),
		int(roundf(112.0 * look.y)),
		Color(UiTheme.TEXT, look.z),
		true
	)


## The score across the middle: our name and score on the left half, theirs
## on the right, each half with its side's colour along its top, and the goal
## under them.
func _draw_strip() -> void:
	var alpha := clampf(_strip_age / ARRIVE, 0.0, 1.0)
	var count := 1.0 - pow(1.0 - clampf((_strip_age - ARRIVE) / COUNT, 0.0, 1.0), 3.0)
	var middle := STRIP_TOP + STRIP_H / 2.0
	for side: float in [-1.0, 1.0]:
		var entry: Dictionary = strip.get("left" if side < 0.0 else "right", {})
		if entry.is_empty():
			continue
		var team_colour: Color = entry.get("colour", UiTheme.TEXT)
		var half := Rect2(800.0 if side > 0.0 else 800.0 - HALF_W, STRIP_TOP, HALF_W, STRIP_H)
		half = half.grow_side(SIDE_LEFT if side > 0.0 else SIDE_RIGHT, -1.0)
		draw_rect(half, Color(MatchPaint.PLATE, MatchPaint.PLATE.a * alpha))
		draw_rect(
			Rect2(half.position, Vector2(half.size.x, 4.0)),
			Color(team_colour, team_colour.a * alpha)
		)
		var score := MatchPaint.number(roundi(float(entry.get("score", 0)) * count))
		MatchPaint.big_word(
			self, score, Vector2(800.0 + side * 72.0, middle + 2.0), 60, Color(UiTheme.TEXT, alpha)
		)
		Paint.text_centred(
			self,
			Paint.LABEL,
			String(entry.get("name", "")),
			Vector2(800.0 + side * 226.0, middle + 11.0),
			28,
			Color(team_colour, alpha),
			0.0,
			false
		)
	var goal := String(strip.get("goal", ""))
	if goal != "":
		MatchPaint.reason_plate(self, Vector2(800, STRIP_TOP + STRIP_H + 2.0), goal, alpha)
