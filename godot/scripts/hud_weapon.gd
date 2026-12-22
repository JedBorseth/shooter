extends Control
## The weapon cluster, bottom right: one dark plate with the tactical and lethal
## grenades and their counts, the magazine big, and the reserve beside it, and
## the weapon's name over it. Low on ammo the magazine turns red; with nothing
## left in reserve, so does the reserve; both dim while reloading.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")

const PLATE := Color(0.02, 0.026, 0.034, 0.66)
const PLATE_H := 64.0
## Where the magazine's digits end and the reserve's start, from the right.
const SPLIT := 74.0
## The grenade slots, from the left.
const SLOT_W := 52.0

var player: FpsPlayer

## What is drawn now: [name, magazine, reserve, low, reloading, lethals,
## tacticals, whether the tactical is a smoke].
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
	]
	_redraw.when_changed(self, _shown)


func _draw() -> void:
	if _shown.is_empty():
		return
	var plate := Rect2(0.0, size.y - PLATE_H, size.x, PLATE_H)
	draw_rect(plate, PLATE)
	Paint.text_right(
		self,
		Paint.LABEL,
		String(_shown[0]),
		Vector2(size.x - 2.0, plate.position.y - 9.0),
		21,
		UiTheme.TEXT
	)
	var reserve: int = _shown[2]
	var magazine_colour := UiTheme.HARM.lightened(0.15) if _shown[3] else UiTheme.TEXT
	var reserve_colour := UiTheme.HARM.lightened(0.15) if reserve == 0 else UiTheme.TEXT_DIM
	if _shown[4]:
		magazine_colour = UiTheme.TEXT_FAINT
		reserve_colour = UiTheme.TEXT_FAINT
	var baseline := plate.end.y - 14.0
	Paint.text_right(
		self,
		Paint.DISPLAY,
		str(_shown[1]),
		Vector2(size.x - SPLIT, baseline),
		50,
		magazine_colour,
		0.0,
		false
	)
	Paint.text(
		self,
		Paint.DISPLAY,
		str(reserve),
		Vector2(size.x - SPLIT + 12.0, baseline),
		27,
		reserve_colour,
		0.0,
		false
	)
	_draw_slot(Rect2(plate.position + Vector2(8, 0), Vector2(SLOT_W, PLATE_H)), true)
	_draw_slot(Rect2(plate.position + Vector2(8 + SLOT_W, 0), Vector2(SLOT_W, PLATE_H)), false)


## A grenade and how many are left; faint with none.
func _draw_slot(slot: Rect2, tactical: bool) -> void:
	var count: int = _shown[6] if tactical else _shown[5]
	var colour := UiTheme.TEXT if count > 0 else Color(1, 1, 1, 0.2)
	var centre := slot.get_center() + Vector2(-5.0, 0.0)
	if tactical:
		Paint.canister(self, centre, 27.0, colour, _shown[7])
	else:
		Paint.grenade(self, centre, 27.0, colour)
	if count > 0:
		Paint.text_right(
			self,
			Paint.LABEL,
			str(count),
			slot.end - Vector2(5.0, 11.0),
			18,
			UiTheme.TEXT,
			0.0,
			false
		)
