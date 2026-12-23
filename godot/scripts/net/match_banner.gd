extends Control
## Match announcements in the upper middle, over the world. Mode HUDs set the
## fields each frame, and it draws only when one changes or moves:
##
## - the countdown before a match or round: the round, side, and objective
##   (a match has its opening card for those, `match_intro.gd`), the seconds
##   as one big number that lands with weight, and GO as control unlocks;
## - a match's result across the screen (`slam`): VICTORY on green, DEFEAT on
##   crimson, and why, over the final score;
## - a round's result at the top in its side's colour, with why ("Time limit
##   reached") on a plate under it, and the rounds won across the middle;
## - a prompt hint in the lower third ("[L] Pick a class").
##
## Drawn at the 1600x900 design size and scaled to the screen.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")

## The team strip, at the design size: two halves either side of the middle.
const STRIP_TOP := 462.0
const STRIP_H := 112.0
const HALF_W := 360.0
## Where the title's middle sits: the match bar's place, as the bar steps
## aside for every result.
const TITLE_Y := 82.0
## Under the death card and its respawn count, at any HUD size.
const HINT_Y := 756.0
## Seconds a title or the strip takes to arrive, and how long the
## scores take to count up.
const ARRIVE := 0.12
const COUNT := 0.5
## Seconds a title takes to land from large to size, and GO stays up.
const LAND := 0.2
const GO_SECONDS := 0.65
## A match's result: the band's middle and height, and the word's size.
const SLAM_Y := 292.0
const SLAM_H := 200.0
const SLAM_WORD := 168
## The countdown's number: its middle and its size.
const NUMBER_Y := 232.0
const NUMBER := 132

var title := ""
var detail := ""
## The rule along the foot of the title's plate.
var colour := UiTheme.TEXT
## The title plate's fill; clear for the dark plate.
var plate := Color.TRANSPARENT
## The title is a match's result: across the screen, not on a plate at the top.
var slam := false
## A small line at the foot of the screen ("Next match in 12").
var footnote := ""
## A prompt in the lower third: "[KEY] text", or empty.
var hint := ""
var hint_colour := UiTheme.TEXT
## Seconds left on a countdown (0 for none), with the mode or round above
## the number and the objective under it.
var countdown := 0.0
var countdown_mode := ""
var countdown_objective := ""
## Whether GO follows it (a match of rounds goes on to its first round's).
var go := true
## The team strip after a match: {"left": side, "right": side, "goal"
## ("First to 250", optional)}, each side {"name", "score": int, "team": int,
## "colour"}; empty for none.
var strip := {}

var _title_age := 0.0
var _shown_title := ""
## Seconds since the countdown ended (negative while none has).
var _go_age := -1.0
var _last_count := 0.0
var _strip_age := 0.0
## The foot of the title at the top (design units; 0 with none), for the
## medals and markers that keep clear of it.
var _foot := 0.0
## Everything the last picture was drawn from.
var _redraw := Redraw.new()


func _enter_tree() -> void:
	add_to_group(&"top_centre")


## How far down the title at the top reaches on screen (pixels; 0 with none
## showing).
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
	_age_go(delta)
	_strip_age = _strip_age + delta if not strip.is_empty() else 0.0
	_redraw.when_changed(self, _state())


## What the picture depends on, with each clock held once its part has
## arrived, so a still banner is not redrawn.
func _state() -> Array:
	return [
		size,
		_under_board(),
		[title, detail, colour, plate, footnote, slam],
		minf(_title_age, LAND + COUNT) if title != "" else 0.0,
		_go_age,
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
	elif _go_age >= 0.0:
		_draw_go()
	if not strip.is_empty():
		_draw_strip()
	if title != "":
		if slam:
			_draw_slam()
		else:
			_draw_title()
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


## GO follows a countdown that ran out, not one that was called off.
func _age_go(delta: float) -> void:
	if countdown > 0.0:
		_go_age = -1.0
	elif _last_count > 0.0 and _last_count < 0.6 and title == "" and go:
		_go_age = 0.0
	elif _go_age >= 0.0:
		_go_age += delta
		if _go_age >= GO_SECONDS:
			_go_age = -1.0
	_last_count = countdown


## A match's result: a band across the screen in the result's colour, the
## word landing on it, and why it ended.
func _draw_slam() -> void:
	var land := 1.0 - pow(1.0 - clampf(_title_age / LAND, 0.0, 1.0), 3.0)
	var alpha := clampf(_title_age / ARRIVE, 0.0, 1.0)
	var fill := plate if plate.a > 0.0 else UiTheme.BANNER
	# Past the design's sides, so the band runs off any shape of screen.
	var reach := 1400.0 * land
	var band := Rect2(800.0 - reach, SLAM_Y - SLAM_H / 2.0, reach * 2.0, SLAM_H)
	draw_rect(band, Color(UiTheme.INK, 0.72 * alpha))
	var core := Rect2(800.0 - reach * 0.55, band.position.y, reach * 0.55, SLAM_H)
	Paint.fade(self, core, Color(fill, 0.9 * alpha), true)
	core.position.x = 800.0
	Paint.fade(self, core, Color(fill, 0.9 * alpha))
	var line := fill.lightened(0.35)
	for y: float in [band.position.y, band.end.y - 3.0]:
		draw_rect(Rect2(band.position.x, y, band.size.x, 3.0), Color(line, alpha))
	# Large to size, and past it a touch, so it hits.
	var hit := clampf((_title_age - LAND) / 0.12, 0.0, 1.0)
	var big := lerpf(1.7, 1.0, land) - 0.03 * sin(hit * PI)
	var scale := MatchPaint.design_scale(size)
	var origin := MatchPaint.design_origin(size)
	draw_set_transform(origin + Vector2(800, SLAM_Y - 4.0) * scale, 0.0, Vector2.ONE * big * scale)
	MatchPaint.big_word(self, title, Vector2.ZERO, SLAM_WORD, Color(UiTheme.TEXT, alpha), true)
	draw_set_transform(origin, 0.0, Vector2(scale, scale))
	if detail != "":
		MatchPaint.reason_plate(self, Vector2(800, band.end.y + 8.0), detail, alpha)
	_draw_footnote(alpha)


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
	_draw_footnote(alpha)


func _draw_footnote(alpha: float) -> void:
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


## The countdown's number, its size, and its alpha: each second lands a little
## large, settles, and fades as the next is due.
func _count_look() -> Vector3:
	var number := ceilf(countdown)
	var shown := number - countdown
	var pop := lerpf(1.7, 1.0, 1.0 - pow(1.0 - clampf(shown / 0.2, 0.0, 1.0), 3.0))
	return Vector3(number, pop, clampf((1.0 - shown) / 0.15, 0.0, 1.0))


func _draw_countdown() -> void:
	var look := _count_look()
	var last := look.x <= 3.0
	if countdown_mode == "":
		Paint.text_centred(
			self, Paint.DISPLAY, "MATCH BEGINS IN", Vector2(800, 150), 34, UiTheme.TEXT
		)
	else:
		_draw_orders()
	var middle := Vector2(800, NUMBER_Y if countdown_mode == "" else NUMBER_Y + 32.0)
	# Each second throws a line out from under its number.
	var shown := look.x - countdown
	var out := 1.0 - pow(1.0 - clampf(shown / 0.45, 0.0, 1.0), 3.0)
	var foot := middle.y + 62.0
	var faint := (1.0 - out) * 0.9
	draw_rect(
		Rect2(800.0 - 190.0 * out, foot, 380.0 * out, 3.0),
		Color(UiTheme.READY if last else UiTheme.TEXT, faint)
	)
	_scaled_word(
		str(int(look.x)),
		middle,
		NUMBER,
		look.y,
		Color(UiTheme.READY if last else UiTheme.TEXT, look.z)
	)


## The round and side over the objective, on one plate over the number.
func _draw_orders() -> void:
	var centre := Vector2(800, 156)
	var width := maxf(
		Paint.text_width(Paint.DISPLAY, countdown_mode.to_upper(), 36),
		Paint.text_width(Paint.LABEL, countdown_objective, 24)
	)
	var rect := Rect2(centre.x - width / 2.0 - 90.0, centre.y - 46.0, width + 180.0, 90.0)
	Paint.band(self, rect, 0.62)
	Paint.text_centred(
		self,
		Paint.DISPLAY,
		countdown_mode.to_upper(),
		centre - Vector2(0, 6),
		36,
		UiTheme.TEXT,
		0.0,
		false
	)
	Paint.text_centred(
		self,
		Paint.LABEL,
		countdown_objective,
		centre + Vector2(0, 28),
		24,
		UiTheme.TEXT_VALUE,
		0.0,
		false
	)


## GO, where the numbers were: it lands, opens a little, and is gone.
func _draw_go() -> void:
	var land := 1.0 - pow(1.0 - clampf(_go_age / 0.1, 0.0, 1.0), 3.0)
	var leave := clampf((_go_age - 0.3) / (GO_SECONDS - 0.3), 0.0, 1.0)
	var big := lerpf(1.6, 1.0, land) + leave * 0.18
	_scaled_word("GO", Vector2(800, NUMBER_Y), NUMBER, big, Color(UiTheme.READY, 1.0 - leave))


## `word` at `size_of`, grown about its middle by the transform, so the type is
## not laid out again at every size on the way.
func _scaled_word(word: String, middle: Vector2, size_of: int, grown: float, ink: Color) -> void:
	var scale := MatchPaint.design_scale(size)
	var origin := MatchPaint.design_origin(size)
	draw_set_transform(origin + middle * scale, 0.0, Vector2.ONE * grown * scale)
	MatchPaint.big_word(self, word, Vector2.ZERO, size_of, ink, true)
	draw_set_transform(origin, 0.0, Vector2(scale, scale))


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
			self, score, Vector2(800.0 + side * 96.0, middle + 2.0), 84, Color(UiTheme.TEXT, alpha)
		)
		Paint.text_centred(
			self,
			Paint.LABEL,
			String(entry.get("name", "")),
			Vector2(800.0 + side * 262.0, middle + 11.0),
			28,
			Color(team_colour, alpha),
			0.0,
			false
		)
	var goal := String(strip.get("goal", ""))
	if goal != "":
		MatchPaint.reason_plate(self, Vector2(800, STRIP_TOP + STRIP_H + 2.0), goal, alpha)
