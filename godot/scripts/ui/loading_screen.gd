extends Control
## The screen a match shows while its map loads and the game connects: the
## map's name over its picture, the mode and what wins it on the left, the map
## from above with the mode's objectives on it on the right, and a loading bar
## over tips that change as it fills.
##
## The title screen shows it while a match's map loads, `net_status.gd` until
## the server lets us in, and Join Server while it loads a server's map. Set
## `mode` and `map` (keys: "hardpoint", and an id of `maps.gd`), then
## `progress` (0 to 1, or -1 to creep along on its own) and `status` as it goes.

## The cancel prompt was clicked.
signal cancel_requested

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")
const Maps := preload("res://scripts/maps.gd")
const MapPlan := preload("res://scripts/ui/map_plan.gd")
const BLUR_SHADER := preload("res://shaders/loading_backdrop.gdshader")

const MODE_NAMES := {
	"tdm": "Team Deathmatch",
	"hardpoint": "Hardpoint",
	"dom": "Domination",
	"snd": "Search and Destroy",
}
## Tips over the bar, a different one every few seconds.
const TIPS := [
	"Sprint, then crouch to slide into cover without slowing down.",
	"Jump at a ledge to climb over it: you mantle anything up to chest height.",
	"Headshots kill faster with every gun: aim for the head.",
	"Firing without a suppressor puts a red dot on the enemy minimap.",
	"Smoke blocks sight lines: throw it at where they watch from.",
	"Reloading before the magazine is empty is quicker than from empty.",
	"Hold crouch to go prone.",
]
const TIP_SECONDS := 5.5
## Each mode: what to do in a line, and its rules as [figure, what it counts].
const OBJECTIVES := {
	"tdm": "Kill enemy players.",
	"dom": "Capture and hold A, B, and C.",
	"hardpoint": "Hold the hill to score. It moves every 60 seconds.",
	"snd": "One life a round. Plant the bomb, or stop the plant.",
}
const RULES := {
	"tdm": [["75", "kills to win"], ["10:00", "match clock"]],
	"hardpoint": [["250", "points to win"], ["60 s", "on each hill"], ["1", "point a second held"]],
	"dom": [["2", "halves, sides swap"], ["3", "flags to hold"], ["1", "point a flag, every 5 s"]],
	"snd": [["6", "rounds to win"], ["1", "life a round"], ["45 s", "fuse on the bomb"]],
}
## Down from the top: the map's name, the mode, and its rules.
const NAME_Y := 196.0
const MODE_Y := 322.0
const RULES_Y := 448.0
## The plan's box on the right.
const PLAN := Rect2(884, 92, 652, 640)
## Heights over the screen's foot: the bar, and the line under it.
const BAR_UP := 112.0
const FOOT_UP := 56.0
## How long the bar takes to fill once loading is done, then the fade out.
const FILL_OUT := 0.15
const FADE_OUT := 0.3

## "hardpoint", "snd", "dom": which mode, or "" when not known yet.
var mode := "":
	set(value):
		mode = value
		queue_redraw()
## The map's id.
var map := Maps.DEFAULT:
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
## The key that cancels, shown at the foot ("" shows none).
var cancel_action := &""

var _shown := 0.0
var _tip := 0
var _tip_age := 0.0
## Where the cancel prompt was drawn, for clicks.
var _cancel_rect := Rect2()
var _backdrop: TextureRect
## Over the still picture, so the plan is not drawn again with the bar.
var _moving: Control


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	_tip = randi() % TIPS.size()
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
	_moving = Control.new()
	_moving.name = "Moving"
	_moving.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_moving.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_moving.draw.connect(_draw_moving)
	add_child(_moving)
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
	_backdrop.texture = Maps.picture(map)


func _process(delta: float) -> void:
	var target := progress
	if target < 0.0:
		# No real progress to show: creep toward 90% and slow as it gets close.
		target = minf(_shown + (0.9 - _shown) * delta * 0.12, 0.9)
	_shown = move_toward(_shown, target, delta * 1.6)
	_tip_age += delta
	if _tip_age >= TIP_SECONDS:
		_tip_age = 0.0
		_tip = (_tip + 1) % TIPS.size()
	_moving.queue_redraw()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(UiTheme.INK, 0.5))
	var clear := Color(UiTheme.INK, 0.0)
	var dark := Color(UiTheme.INK, 0.94)
	var middle := size.y * 0.5
	draw_polygon(
		PackedVector2Array([Vector2(0, middle), Vector2(size.x, middle), size, Vector2(0, size.y)]),
		PackedColorArray([clear, clear, dark, dark])
	)
	var left := (size.x - ScreenFrame.WIDTH) / 2.0
	HudPaint.fade(self, Rect2(0, 0, left + 1000.0, size.y), Color(UiTheme.INK, 0.72))
	_draw_plan(left)
	_draw_title(left + ScreenFrame.MARGIN_X)


## The map's name large, where it is, then the mode with its objective and its
## rules as figures.
func _draw_title(left: float) -> void:
	var map_name := Maps.display_name(map).to_upper()
	HudPaint.text(self, HudPaint.DISPLAY, map_name, Vector2(left - 5.0, NAME_Y), 132, UiTheme.TEXT)
	var place := Maps.place(map).to_upper()
	if place != "":
		HudPaint.text(
			self, HudPaint.LABEL, place, Vector2(left, NAME_Y - 118.0), 25, UiTheme.TEXT_VALUE
		)
	var title: String = MODE_NAMES.get(mode, "")
	if title.is_empty():
		return
	draw_rect(Rect2(left, MODE_Y - 66.0, 72, 5), UiTheme.TEXT)
	HudPaint.text(
		self, HudPaint.DISPLAY, title.to_upper(), Vector2(left - 2.0, MODE_Y), 58, UiTheme.TEXT
	)
	HudPaint.text(
		self,
		HudPaint.LABEL,
		OBJECTIVES.get(mode, ""),
		Vector2(left, MODE_Y + 40.0),
		26,
		Color(UiTheme.TEXT, 0.92)
	)
	var y := RULES_Y
	for rule: Array in RULES.get(mode, []):
		HudPaint.text(self, HudPaint.DISPLAY, rule[0], Vector2(left, y), 38, UiTheme.TEXT)
		HudPaint.text(
			self,
			HudPaint.LABEL_LIGHT,
			rule[1],
			Vector2(left + 118.0, y - 2.0),
			25,
			UiTheme.TEXT_VALUE
		)
		y += 48.0


func _draw_plan(left: float) -> void:
	var box := PLAN
	box.position.x += left
	var drawn := MapPlan.ground(self, map, box, Color(0.74, 0.78, 0.84, 0.94))
	MapPlan.starts(self, map, drawn, 1.2)
	MapPlan.objectives(self, map, drawn, mode, 1.25, true)


## The bar, the tip, and the status: all that moves while it loads.
func _draw_moving() -> void:
	var left := (size.x - ScreenFrame.WIDTH) / 2.0 + ScreenFrame.MARGIN_X
	var right := size.x - left
	var y := size.y - BAR_UP
	_moving.draw_rect(Rect2(left, y, right - left, 5), Color(1, 1, 1, 0.18))
	_moving.draw_rect(Rect2(left, y, (right - left) * clampf(_shown, 0.0, 1.0), 5), UiTheme.TEXT)
	var fade := minf(_tip_age, TIP_SECONDS - _tip_age) / 0.3
	HudPaint.text(
		_moving,
		HudPaint.LABEL,
		TIPS[_tip],
		Vector2(left, y - 20.0),
		24,
		Color(UiTheme.TEXT, clampf(fade, 0.0, 1.0))
	)
	if not status.is_empty():
		HudPaint.text_right(
			_moving, HudPaint.LABEL_LIGHT, status, Vector2(right, y - 20.0), 22, UiTheme.TEXT_DIM
		)
	if cancel_action == &"":
		return
	var key := Settings.key_label(cancel_action, Settings.menu_controller)
	if not key.contains(":"):
		key = key.to_upper()
	var at := Vector2(left, size.y - FOOT_UP - 20.0)
	var cap := HudPaint.key_cap(_moving, key, at, 24.0)
	var word := HudPaint.text(
		_moving, HudPaint.LABEL_LIGHT, "Cancel", at + Vector2(cap + 10, 18.5), 19, UiTheme.TEXT
	)
	_cancel_rect = Rect2(at, Vector2(cap + 10 + word, 24))
