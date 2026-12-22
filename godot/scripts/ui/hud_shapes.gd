extends RefCounted
## The few shapes the menus and HUD share beyond plates and text: the orange
## focus box, the rules round your own row, and a small pointer. `hud_paint.gd`
## has text, key caps, and icons; `objective_marks.gd` the objective badges.
##
## Load it with `preload`; everything here is static.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")


## The focus mark on a tile or row drawn by hand: the 2 px orange outline and
## light orange fill every focused control has (`UiTheme.focus_ring`).
static func focus_box(item: CanvasItem, rect: Rect2, alpha := 1.0) -> void:
	item.draw_rect(rect, Color(UiTheme.ACCENT, UiTheme.FOCUS_FILL * alpha))
	item.draw_rect(
		rect.grow(-UiTheme.FOCUS_WIDTH / 2.0),
		Color(UiTheme.ACCENT, alpha),
		false,
		UiTheme.FOCUS_WIDTH
	)


## Two thin rules along the top and bottom of a row: your own line on the
## scoreboard.
static func row_rules(item: CanvasItem, rect: Rect2, colour: Color, width := 2.0) -> void:
	item.draw_rect(Rect2(rect.position, Vector2(rect.size.x, width)), colour)
	item.draw_rect(Rect2(rect.position.x, rect.end.y - width, rect.size.x, width), colour)


## A small solid triangle pointing `direction` (a unit vector), centred on
## `at`, `size` pixels long: list markers, objective pointers, streak markers.
static func pointer(
	item: CanvasItem, at: Vector2, size: float, direction: Vector2, colour: Color
) -> void:
	var side := direction.orthogonal() * size * 0.5
	var tip := at + direction * size * 0.5
	var back := at - direction * size * 0.5
	item.draw_colored_polygon(PackedVector2Array([tip, back + side, back - side]), colour)
