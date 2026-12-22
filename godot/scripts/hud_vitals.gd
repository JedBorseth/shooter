extends Control
## Health, bottom left: the number and a bar on a dark plate. A hit leaves a
## pale trail on the bar that drains after a moment, so you can read how much
## it took. Hurt badly, the number and the bar turn red.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")

## Below this share of health the bar turns red.
const HURT := 0.35
## Seconds the trail of a hit holds before it drains.
const TRAIL_HOLD := 0.45
const PLATE := Color(0.02, 0.026, 0.034, 0.66)
const NUMBER_W := 66.0
const BAR_H := 12.0

var player: FpsPlayer

var _trail := 1.0
var _trail_hold := 0.0
var _ratio := 1.0
var _redraw := Redraw.new()
var _number := ""


func _process(delta: float) -> void:
	if player == null:
		return
	var ratio := clampf(player.health() / maxf(player.max_health(), 1.0), 0.0, 1.0)
	if ratio < _ratio:
		_trail_hold = TRAIL_HOLD
	_trail_hold = maxf(_trail_hold - delta, 0.0)
	var trail := maxf(_trail, ratio)
	if _trail_hold <= 0.0:
		trail = move_toward(trail, ratio, delta * 0.6)
	var number := str(ceili(player.health()))
	_ratio = ratio
	_trail = trail
	_number = number
	_redraw.when_changed(self, [ratio, trail, number])


func _draw() -> void:
	if player == null:
		return
	draw_rect(Rect2(Vector2.ZERO, size), PLATE)
	var colour := UiTheme.HARM.lightened(0.15) if _ratio < HURT else UiTheme.TEXT
	Paint.text_centred(
		self,
		Paint.DISPLAY,
		_number,
		Vector2(NUMBER_W / 2.0 + 2.0, size.y / 2.0 + 11.0),
		31,
		colour,
		0.0,
		false
	)
	var track := Rect2(NUMBER_W, (size.y - BAR_H) / 2.0, size.x - NUMBER_W - 14.0, BAR_H)
	draw_rect(track, Color(1, 1, 1, 0.16))
	draw_rect(
		Rect2(track.position, Vector2(track.size.x * _trail, BAR_H)), Color(UiTheme.HARM, 0.75)
	)
	draw_rect(Rect2(track.position, Vector2(track.size.x * _ratio, BAR_H)), colour)
