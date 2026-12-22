@tool
class_name ScreenFrame
extends Control
## The frame every full-screen menu sits in: an even dark shade over whatever
## is behind it, the screen's title top left, and a footer band for the button
## prompts. Add it as the first child of a full-screen menu, anchored to the
## full rect; it draws behind the menu's own controls and takes no input.
##
## Everything on a menu lines up on one 1600 px wide column (`stage`), centred
## on the screen, so a wide monitor shows more backdrop and never pulls the
## header, the content, and the footer apart.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")

## The width every menu is laid out at, and its side margins.
const WIDTH := 1600.0
const MARGIN_X := 64.0
## The title's baseline and size.
const TITLE_Y := 82.0
const TITLE_SIZE := 52
const FOOTER_HEIGHT := 56.0

## The screen title, drawn in caps ("Settings" draws "SETTINGS").
@export var title := "":
	set(value):
		if title != value:
			title = value
			queue_redraw()
@export var show_footer := true:
	set(value):
		show_footer = value
		queue_redraw()
## How dark the scene behind gets.
@export_range(0.0, 1.0) var shade := 0.86:
	set(value):
		shade = value
		queue_redraw()


## A control over the menu column: 1600 wide, centred, as tall as the screen.
static func stage() -> Control:
	var control := Control.new()
	control.name = "Stage"
	control.anchor_left = 0.5
	control.anchor_right = 0.5
	control.anchor_bottom = 1.0
	control.offset_left = -WIDTH / 2.0
	control.offset_right = WIDTH / 2.0
	control.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return control


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	resized.connect(queue_redraw)


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(UiTheme.INK, shade))
	if not title.is_empty():
		var left := (size.x - WIDTH) / 2.0 + MARGIN_X
		HudPaint.text(
			self,
			HudPaint.DISPLAY,
			title.to_upper(),
			Vector2(left - 2.0, TITLE_Y),
			TITLE_SIZE,
			UiTheme.TEXT,
			0.0,
			false
		)
	if show_footer:
		var top := size.y - FOOTER_HEIGHT
		draw_rect(Rect2(0, top, size.x, FOOTER_HEIGHT), Color(UiTheme.INK, 0.7))
		draw_rect(Rect2(0, top, size.x, 1), UiTheme.LINE)
