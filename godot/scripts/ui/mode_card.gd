extends Button
## A mode on the title screen: its name and what wins it, beside the map from
## above with the mode's hills, sites, or flags on it. Pressing it plays the
## mode. Focus is the orange outline every control has; the map comes up out of
## the dark with it.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")
const MapPlan := preload("res://scripts/ui/map_plan.gd")

const PAD := 26.0
const OUTLINE := 4.0
## The plan's share of the card, at its right.
const PLAN_W := 210.0

var title := ""
var line := ""
var mode := ""
var map := ""


func _ready() -> void:
	theme_type_variation = &"PromptButton"
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	focus_entered.connect(queue_redraw)
	focus_exited.connect(queue_redraw)
	mouse_entered.connect(queue_redraw)
	mouse_exited.connect(queue_redraw)


func _draw() -> void:
	var rect := Rect2(Vector2.ZERO, size)
	var lit := has_focus()
	draw_rect(rect, Color(UiTheme.INK, 0.62))
	if lit:
		HudPaint.fade(self, rect, Color(UiTheme.ACCENT, 0.42))
	elif is_hovered():
		HudPaint.fade(self, rect, Color(UiTheme.TEXT, 0.1))
	var box := Rect2(size.x - PLAN_W - 14.0, 9.0, PLAN_W, size.y - 18.0)
	var drawn := MapPlan.ground(self, map, box, Color(1.3, 1.3, 1.34, 1.0 if lit else 0.45))
	if lit:
		MapPlan.objectives(self, map, drawn, mode, 0.56)
	HudPaint.text(
		self,
		HudPaint.DISPLAY,
		title.to_upper(),
		Vector2(PAD - 2.0, size.y / 2.0 + 6.0),
		50,
		UiTheme.TEXT if lit else UiTheme.TEXT_VALUE,
		0.0,
		false
	)
	HudPaint.text(
		self,
		HudPaint.LABEL,
		line,
		Vector2(PAD, size.y / 2.0 + 38.0),
		21,
		Color(UiTheme.TEXT, 0.92 if lit else 0.62),
		0.0,
		false
	)
	if lit:
		draw_rect(rect.grow(-OUTLINE / 2.0), UiTheme.ACCENT, false, OUTLINE)
