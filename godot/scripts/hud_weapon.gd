extends Control
## The weapon cluster, bottom right: one dark plate with the tactical and lethal
## grenades and their counts, the magazine big over a bar that empties with it,
## and the reserve beside it; over the plate the weapon's silhouette and name,
## and once you have two kills without dying, the streak. Low on ammo the
## magazine turns red; with nothing left in reserve, so does the reserve; both
## dim while reloading.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")

const PLATE := Color(0.02, 0.026, 0.034, 0.66)
const PLATE_H := 80.0
## Where the magazine's digits end and the reserve's start, from the right.
const SPLIT := 84.0
## The grenade slots, from the left.
const SLOT_W := 62.0
## The bar along the plate's foot, and the silhouette over it.
const BAR_H := 5.0
const GUN_H := 44.0
const GUN_W := 170.0
## Kills without dying before the streak shows.
const STREAK_FROM := 2

var player: FpsPlayer

## What is drawn now: [name, magazine, reserve, low, reloading, lethals,
## tacticals, whether the tactical is a smoke, weapon key, magazine size,
## kill streak].
var _shown: Array = []
var _redraw := Redraw.new()


func _process(_delta: float) -> void:
	if player == null:
		return
	var magazine := player.magazine()
	_shown = [
		Paint.split_weapon_name(player.weapon_key(), player.weapon_name())[0],
		magazine,
		player.reserve(),
		magazine <= player.low_ammo_threshold(),
		player.is_reloading(),
		player.lethals(),
		player.tacticals(),
		player.tactical_key() == "smoke",
		player.weapon_key(),
		player.magazine_size(),
		player.kill_streak(),
	]
	_redraw.when_changed(self, _shown)


func _draw() -> void:
	if _shown.is_empty():
		return
	var plate := Rect2(0.0, size.y - PLATE_H, size.x, PLATE_H)
	draw_rect(plate, PLATE)
	_draw_gun(plate.position.y - 10.0)
	var reserve: int = _shown[2]
	var magazine_colour := UiTheme.HARM.lightened(0.15) if _shown[3] else UiTheme.TEXT
	var reserve_colour := UiTheme.HARM.lightened(0.15) if reserve == 0 else UiTheme.TEXT_VALUE
	if _shown[4]:
		magazine_colour = UiTheme.TEXT_FAINT
		reserve_colour = UiTheme.TEXT_FAINT
	# How full the magazine is, along the foot under its number.
	var full := clampf(float(_shown[1]) / maxi(int(_shown[9]), 1), 0.0, 1.0)
	var bar := Rect2(SLOT_W * 2.0 + 18.0, plate.end.y - BAR_H, 0, BAR_H)
	bar.size.x = plate.end.x - bar.position.x
	draw_rect(bar, Color(1, 1, 1, 0.14))
	draw_rect(Rect2(bar.position, Vector2(bar.size.x * full, BAR_H)), magazine_colour)
	var baseline := plate.end.y - 20.0
	Paint.text_right(
		self,
		Paint.DISPLAY,
		str(_shown[1]),
		Vector2(size.x - SPLIT, baseline),
		66,
		magazine_colour,
		0.0,
		false
	)
	Paint.text(
		self,
		Paint.DISPLAY,
		str(reserve),
		Vector2(size.x - SPLIT + 13.0, baseline),
		34,
		reserve_colour,
		0.0,
		false
	)
	_draw_slot(Rect2(plate.position + Vector2(8, 0), Vector2(SLOT_W, PLATE_H)), true)
	_draw_slot(Rect2(plate.position + Vector2(8 + SLOT_W, 0), Vector2(SLOT_W, PLATE_H)), false)


## The weapon's name at the right, its silhouette left of it, and the streak at
## the plate's left end, all standing on `foot`.
func _draw_gun(foot: float) -> void:
	var name := String(_shown[0])
	var width := Paint.text_right(
		self, Paint.DISPLAY, name, Vector2(size.x - 2.0, foot), 28, UiTheme.TEXT
	)
	var icon := Paint.weapon_icon(String(_shown[8]))
	if icon != null:
		var tall := minf(GUN_H, GUN_W * icon.get_height() / icon.get_width())
		Paint.weapon(
			self,
			String(_shown[8]),
			Vector2(size.x - width - 16.0, foot - 12.0),
			tall,
			Color(1.2, 1.2, 1.22, 0.95)
		)
	var streak: int = _shown[10]
	if streak < STREAK_FROM:
		return
	var number := str(streak)
	var tag := Rect2(0, foot - 25.0, Paint.text_width(Paint.DISPLAY, number, 24) + 16.0, 28.0)
	draw_rect(tag, UiTheme.READY)
	Paint.text(
		self,
		Paint.DISPLAY,
		number,
		tag.position + Vector2(8.0, 22.5),
		24,
		UiTheme.READY_INK,
		0.0,
		false
	)
	Paint.text(self, Paint.LABEL, "STREAK", Vector2(tag.end.x + 8.0, foot - 3.0), 18, UiTheme.TEXT)


## A grenade and how many are left; faint with none.
func _draw_slot(slot: Rect2, tactical: bool) -> void:
	var count: int = _shown[6] if tactical else _shown[5]
	var colour := UiTheme.TEXT if count > 0 else Color(1, 1, 1, 0.2)
	var centre := slot.get_center() + Vector2(-5.0, 0.0)
	if tactical:
		Paint.canister(self, centre, 33.0, colour, _shown[7])
	else:
		Paint.grenade(self, centre, 33.0, colour)
	if count > 0:
		Paint.text_right(
			self,
			Paint.LABEL,
			str(count),
			slot.end - Vector2(5.0, 14.0),
			22,
			UiTheme.TEXT,
			0.0,
			false
		)
