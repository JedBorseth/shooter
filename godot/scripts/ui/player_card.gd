extends Control
## The player in the title screen's top right corner, where Black Ops 3's
## menus show who is playing: the name in your pale yellow. It reads
## `Settings.player_name` each time it draws; `refresh` redraws it.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")

const NAME_FONT: Font = preload("res://assets/fonts/BarlowCondensed-SemiBold.ttf")


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = Vector2(300, 64)
	Settings.changed.connect(refresh)


func refresh() -> void:
	queue_redraw()


func _draw() -> void:
	var name := Settings.player_name.strip_edges()
	if name.is_empty():
		name = "Player"
	HudPaint.text_right(self, NAME_FONT, name, Vector2(size.x, 26), 26, UiTheme.SELF)
