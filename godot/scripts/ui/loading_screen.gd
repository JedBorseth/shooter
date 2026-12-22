extends Control
## The screen a match shows while its map loads and the game connects: the
## map's picture, softened and darkened, the mode's name with what wins it, and
## a thin loading bar over a tip.
##
## The title screen shows it while a match's map loads, `net_status.gd` until
## the server lets us in, and Join Server while it loads a server's map. Set
## `mode` and `map` (keys: "hardpoint", "breakwater"), then `progress` (0 to 1,
## or -1 to creep along on its own) and `status` as it goes.

## The cancel prompt was clicked.
signal cancel_requested

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")
const BLUR_SHADER := preload("res://shaders/loading_backdrop.gdshader")

const MODE_NAMES := {
	"tdm": "Team Deathmatch",
	"hardpoint": "Hardpoint",
	"dom": "Domination",
	"snd": "Search and Destroy",
}
const MAP_NAMES := {"breakwater": "Breakwater", "arena": "Testing Area"}
const MAP_PICTURES := {
	"breakwater": "res://assets/ui/maps/breakwater.jpg",
	"arena": "res://assets/ui/maps/arena.jpg",
}
## Tips under the bar, one picked per screen.
const TIPS := [
	"Sprint, then crouch to slide into cover without slowing down.",
	"Jump at a ledge to climb over it: you mantle anything up to chest height.",
	"Headshots kill faster with every gun: aim for the head.",
	"Firing without a suppressor puts a red dot on the enemy minimap.",
	"Smoke blocks sight lines: throw it at where they watch from.",
	"Reloading before the magazine is empty is quicker than from empty.",
	"Hold crouch to go prone.",
]
## What wins each mode, under its name.
const OBJECTIVES := {
	"tdm": "Kill enemy players.",
	"dom": "Capture and hold A, B, and C.",
	"hardpoint": "Hold the hill to score. It moves every 60 seconds.",
	"snd": "One life a round. Plant the bomb, or stop the plant.",
}
## Heights over the screen's foot: the mode's name, the bar, the line under it.
const TITLE_UP := 236.0
const BAR_UP := 132.0
const FOOT_UP := 56.0
## How long the bar takes to fill once loading is done, then the fade out.
const FILL_OUT := 0.15
const FADE_OUT := 0.3

## "hardpoint", "snd", "dom": which mode, or "" when not known yet.
var mode := "":
	set(value):
		mode = value
		queue_redraw()
## "breakwater" or "arena".
var map := "breakwater":
	set(value):
		map = value
		_set_picture()
		queue_redraw()
## Loading progress from 0 to 1, or -1 to creep toward the end on its own.
var progress := -1.0
## A short line above the bar's right end ("Joining the local match").
var status := "":
	set(value):
		status = value
		queue_redraw()
## The key that cancels, shown at the foot ("" shows none).
var cancel_action := &""

var _shown := 0.0
var _tip := ""
## Where the cancel prompt was drawn, for clicks.
var _cancel_rect := Rect2()
var _backdrop: TextureRect


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_tip = TIPS[randi() % TIPS.size()]
	_backdrop = TextureRect.new()
	_backdrop.name = "Backdrop"
	_backdrop.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_backdrop.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_backdrop.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_backdrop.show_behind_parent = true
	var material := ShaderMaterial.new()
	material.shader = BLUR_SHADER
	_backdrop.material = material
	add_child(_backdrop)
	_set_picture()
	resized.connect(queue_redraw)


func _gui_input(event: InputEvent) -> void:
	var click := event as InputEventMouseButton
	if click != null and click.pressed and _cancel_rect.grow(6).has_point(click.position):
		accept_event()
		cancel_requested.emit()


## Fills the bar, then fades the screen out and frees it.
func finish() -> void:
	progress = 1.0
	var tween := create_tween()
	tween.tween_property(self, "_shown", 1.0, FILL_OUT).set_ease(Tween.EASE_OUT)
	tween.tween_property(self, "modulate:a", 0.0, FADE_OUT)
	tween.tween_callback(queue_free)


func _set_picture() -> void:
	if _backdrop == null:
		return
	_backdrop.texture = load(MAP_PICTURES.get(map, MAP_PICTURES.breakwater)) as Texture2D


func _process(delta: float) -> void:
	var target := progress
	if target < 0.0:
		# No real progress to show: creep toward 90% and slow as it gets close.
		target = minf(_shown + (0.9 - _shown) * delta * 0.12, 0.9)
	_shown = move_toward(_shown, target, delta * 1.6)
	queue_redraw()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(UiTheme.INK, 0.42))
	var clear := Color(UiTheme.INK, 0.0)
	var dark := Color(UiTheme.INK, 0.92)
	var middle := size.y * 0.45
	draw_polygon(
		PackedVector2Array([Vector2(0, middle), Vector2(size.x, middle), size, Vector2(0, size.y)]),
		PackedColorArray([clear, clear, dark, dark])
	)
	var left := (size.x - ScreenFrame.WIDTH) / 2.0 + ScreenFrame.MARGIN_X
	var right := size.x - left
	_draw_title(left)
	_draw_bar(left, right)
	_draw_foot(left, right)


func _draw_title(left: float) -> void:
	var y := size.y - TITLE_UP
	var map_name: String = MAP_NAMES.get(map, map.capitalize())
	var title: String = MODE_NAMES.get(mode, "")
	if title.is_empty():
		HudPaint.text(
			self, HudPaint.DISPLAY, map_name.to_upper(), Vector2(left - 3.0, y), 76, UiTheme.TEXT
		)
		return
	HudPaint.text(
		self, HudPaint.LABEL, map_name.to_upper(), Vector2(left, y - 74.0), 24, UiTheme.TEXT_DIM
	)
	HudPaint.text(
		self, HudPaint.DISPLAY, title.to_upper(), Vector2(left - 3.0, y), 76, UiTheme.TEXT
	)
	HudPaint.text(
		self,
		HudPaint.LABEL_LIGHT,
		OBJECTIVES.get(mode, ""),
		Vector2(left, y + 40.0),
		24,
		Color(UiTheme.TEXT, 0.9)
	)


func _draw_bar(left: float, right: float) -> void:
	var y := size.y - BAR_UP
	draw_rect(Rect2(left, y, right - left, 4), Color(1, 1, 1, 0.18))
	draw_rect(Rect2(left, y, (right - left) * clampf(_shown, 0.0, 1.0), 4), UiTheme.TEXT)


func _draw_foot(left: float, right: float) -> void:
	var y := size.y - BAR_UP + 36.0
	HudPaint.text(self, HudPaint.LABEL_LIGHT, _tip, Vector2(left, y), 20, UiTheme.TEXT_DIM)
	if not status.is_empty():
		HudPaint.text_right(
			self, HudPaint.LABEL_LIGHT, status, Vector2(right, y), 20, UiTheme.TEXT_DIM
		)
	if cancel_action == &"":
		return
	var key := Settings.key_label(cancel_action, Settings.menu_controller)
	if not key.contains(":"):
		key = key.to_upper()
	var at := Vector2(left, size.y - FOOT_UP)
	var cap := HudPaint.key_cap(self, key, at, 24.0)
	var word := HudPaint.text(
		self, HudPaint.LABEL_LIGHT, "Cancel", at + Vector2(cap + 10, 18.5), 19, UiTheme.TEXT
	)
	_cancel_rect = Rect2(at, Vector2(cap + 10 + word, 24))
