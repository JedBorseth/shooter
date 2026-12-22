extends Button
## A mode on the title screen: its picture, its name, and what wins it.
## Pressing it plays the mode. Focus is the orange outline every control has,
## without the tint inside it: the picture comes up to full brightness instead.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")

const PAD := 24.0
## The dark foot the words sit on, and the fade above it.
const FOOT := 104.0
const FADE := 90.0
const UNFOCUSED := Color(0.62, 0.64, 0.68)
const OUTLINE := 4.0

var title := ""
var line := ""
var picture: Texture2D


func _ready() -> void:
	theme_type_variation = &"PromptButton"
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	focus_entered.connect(queue_redraw)
	focus_exited.connect(queue_redraw)


func _draw() -> void:
	var rect := Rect2(Vector2.ZERO, size)
	var lit := has_focus()
	if picture != null:
		var shown := Vector2(picture.get_size())
		var fit := maxf(size.x / shown.x, size.y / shown.y)
		var crop := size / fit
		var region := Rect2((shown - crop) / 2.0, crop)
		draw_texture_rect_region(picture, rect, region, Color.WHITE if lit else UNFOCUSED)
	var foot := Rect2(0, size.y - FOOT, size.x, FOOT)
	draw_rect(foot, Color(UiTheme.INK, 0.86))
	var clear := Color(UiTheme.INK, 0.0)
	var dark := Color(UiTheme.INK, 0.86)
	draw_polygon(
		PackedVector2Array(
			[
				Vector2(0, foot.position.y - FADE),
				Vector2(size.x, foot.position.y - FADE),
				Vector2(size.x, foot.position.y),
				Vector2(0, foot.position.y),
			]
		),
		PackedColorArray([clear, clear, dark, dark])
	)
	HudPaint.text(
		self,
		HudPaint.DISPLAY,
		title.to_upper(),
		Vector2(PAD, foot.position.y + 40.0),
		44,
		UiTheme.TEXT,
		0.0,
		false
	)
	HudPaint.text(
		self,
		HudPaint.LABEL_LIGHT,
		line,
		Vector2(PAD, foot.position.y + 74.0),
		21,
		Color(UiTheme.TEXT, 0.86),
		0.0,
		false
	)
	if lit:
		draw_rect(rect.grow(-OUTLINE / 2.0), UiTheme.ACCENT, false, OUTLINE)
