extends Button
## One drawn button of the class screen (`class_menu.gd` builds them):
##
## - `ROW`: a class in the list, with a white tick on the one in use;
## - `WEAPON`: the big primary or secondary tile: the weapon's silhouette with
##   its name bottom left;
## - `SLOT`: a small square tile: an attachment, a perk's icon, a grenade, or
##   a faint plus when empty; a slot that needs a wildcard is darker, with a
##   small grey lock;
## - `WILDCARD`: a wildcard's name on a wide tile;
## - `CARD`: an item in the item picker: its art, its name bottom left, a
##   white tick when chosen, and, greyed out, why it cannot be taken.
##
## All of them take the focus box every control has. The slot being edited
## while focus is in the item list keeps a grey frame: marked, but plainly not
## a second focus. The button keeps its `text` (what it is, as tests and
## screen readers see it) but draws its own face.

enum Kind { ROW, WEAPON, SLOT, WILDCARD, CARD }

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Shapes := preload("res://scripts/ui/hud_shapes.gd")

## Line icons for the grenades, by key.
const GRENADE_ICONS := {
	"frag": preload("res://assets/ui/loadout/frag.svg"),
	"flash": preload("res://assets/ui/loadout/flash.svg"),
	"smoke": preload("res://assets/ui/loadout/smoke.svg"),
}
## The frame round the slot being edited while focus is in the items.
const EDITING_FRAME := Color("a0a2a8")

var kind := Kind.SLOT
## The name drawn on the face.
var title := ""
## A small caps line over the name on a tile ("EXTRA PERK").
var caption := ""
## A weapon key for its silhouette, a perk icon, or "frag" / "flash" /
## "smoke" for a drawn grenade.
var weapon := ""
var art: Texture2D
var grenade := ""
## How many (grenades), shown as "×2" when more than one.
var count := 0
## In use: the equipped class, or the chosen item.
var chosen := false
## Empty slot: a faint plus (a "None" card: a short dash).
var empty := false
## Why a disabled card cannot be taken ("SLOTS FULL"), top right.
var note := ""
## A slot of a class that cannot be changed: empty shows no add mark.
var read_only := false
## A slot this class cannot fill without a wildcard: darker, with a lock.
var closed := false
## A slot this weapon has no use for: darker and blank.
var blocked := false
## The slot whose items the picker shows while focus is in the picker.
var editing := false:
	set(value):
		if editing != value:
			editing = value
			queue_redraw()


func _ready() -> void:
	focus_mode = Control.FOCUS_ALL
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	for state: StringName in [
		&"normal", &"hover", &"pressed", &"disabled", &"focus", &"hover_pressed"
	]:
		add_theme_stylebox_override(state, StyleBoxEmpty.new())
	for colour: StringName in [
		&"font_color",
		&"font_hover_color",
		&"font_pressed_color",
		&"font_focus_color",
		&"font_disabled_color",
		&"font_hover_pressed_color",
		&"icon_normal_color",
		&"icon_hover_color",
		&"icon_pressed_color",
		&"icon_focus_color",
		&"icon_disabled_color",
		&"icon_hover_pressed_color",
	]:
		add_theme_color_override(colour, Color.TRANSPARENT)
	clip_text = true
	focus_entered.connect(queue_redraw)
	focus_exited.connect(queue_redraw)
	# One focus, as in Black Ops 3: pointing at a tile focuses it.
	mouse_entered.connect(_take_focus)


## The slot being edited, shown while focus is elsewhere (in its items).
func _edited() -> bool:
	return editing and not has_focus()


func _take_focus() -> void:
	if focus_mode != Control.FOCUS_NONE and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE:
		grab_focus()


func _draw() -> void:
	match kind:
		Kind.ROW:
			_draw_row()
		Kind.WILDCARD:
			_draw_wildcard()
		_:
			_draw_tile()
	if has_focus():
		Shapes.focus_box(self, Rect2(Vector2.ZERO, size))
	elif editing:
		draw_rect(Rect2(Vector2.ZERO, size).grow(-1.0), EDITING_FRAME, false, 2.0)


func _draw_row() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), UiTheme.PLATE_CHOSEN if chosen else UiTheme.PLATE)
	Paint.text(
		self,
		Paint.LABEL,
		_fitted(title, 23, size.x - 56.0),
		Vector2(16, size.y / 2.0 + 8.0),
		23,
		UiTheme.TEXT if chosen or has_focus() else UiTheme.TEXT_VALUE,
		0.0,
		false
	)
	if chosen:
		_tick(Vector2(size.x - 32.0, size.y / 2.0 - 7.0), 16.0, UiTheme.TEXT)


func _draw_tile() -> void:
	var rect := Rect2(Vector2.ZERO, size)
	var alpha := 0.45 if disabled else 1.0
	var spare := closed or blocked
	draw_rect(rect, Color(UiTheme.TILE, 0.45) if spare else Color(UiTheme.TILE, 0.96))
	if blocked:
		return
	if closed:
		_draw_lock(rect.get_center(), Color(UiTheme.TEXT_DIM, 0.5))
		return
	var ink := Color(UiTheme.TEXT, alpha)
	if empty:
		_draw_empty(rect, alpha)
	else:
		_draw_art(rect, alpha)
	if count > 1 and kind != Kind.CARD:
		Paint.text_right(self, Paint.LABEL, "×%d" % count, Vector2(size.x - 6.0, 20.0), 17, ink)
	if title != "":
		var name_size: int = {Kind.WEAPON: 24, Kind.CARD: 20}.get(kind, 16)
		var pad := 6.0 if kind == Kind.SLOT else 10.0
		var name := _fitted(title, name_size, size.x - pad * 2.0)
		var bottom := size.y - (7.0 if kind == Kind.SLOT else 10.0)
		Paint.text(self, Paint.LABEL, name, Vector2(pad, bottom), name_size, ink)
	if chosen and kind == Kind.CARD:
		_tick(Vector2(size.x - 28.0, 10.0), 18.0, UiTheme.TEXT)
	if note != "":
		(
			Paint
			. text_right(
				self,
				Paint.LABEL,
				note.to_upper(),
				Vector2(size.x - 9.0, 21.0),
				16,
				UiTheme.TEXT_DIM,
			)
		)


## An empty slot's mark: a faint plus; on a picker card ("None"), a dash.
func _draw_empty(rect: Rect2, alpha: float) -> void:
	if read_only:
		return
	var at := rect.get_center()
	if kind == Kind.CARD:
		at.y -= 6.0
	var arm := 7.0 if kind == Kind.SLOT else 10.0
	var ink := Color(1, 1, 1, 0.25 * alpha)
	draw_rect(Rect2(at.x - arm, at.y - 1.0, arm * 2.0, 2.0), ink)
	if kind != Kind.CARD:
		draw_rect(Rect2(at.x - 1.0, at.y - arm, 2.0, arm * 2.0), ink)


## `text`, cut short with "…" to fit `width` at `font_size`.
func _fitted(text: String, font_size: int, width: float) -> String:
	if Paint.text_width(Paint.LABEL, text, font_size) <= width:
		return text
	var cut := text
	while cut.length() > 1 and Paint.text_width(Paint.LABEL, cut + "…", font_size) > width:
		cut = cut.left(-1)
	return cut + "…"


## The item's art: a weapon silhouette, a perk icon, or a drawn grenade,
## centred in the space above the name.
func _draw_art(rect: Rect2, alpha: float) -> void:
	var space := Rect2(
		rect.position + Vector2(8, 8), rect.size - Vector2(16, 30 if title != "" else 16)
	)
	if kind == Kind.CARD:
		# A 22 px band along the top keeps the note and the tick
		# off the art; the name plate takes the bottom.
		space = Rect2(rect.position + Vector2(10, 22), rect.size - Vector2(20, 22 + 28))
	elif kind == Kind.SLOT and title != "":
		space = Rect2(rect.position + Vector2(10, 8), rect.size - Vector2(20, 30))
	var tint := Color(1, 1, 1, 0.92 * alpha)
	if weapon != "" and Paint.weapon_icon(weapon) != null:
		var icon := Paint.weapon_icon(weapon)
		var scale := minf(space.size.x / icon.get_width(), space.size.y / icon.get_height())
		var drawn := Vector2(icon.get_width(), icon.get_height()) * scale
		draw_texture_rect(icon, Rect2(space.get_center() - drawn / 2.0, drawn), false, tint)
	elif art != null or _grenade_icon() != null:
		var icon: Texture2D = art if art != null else _grenade_icon()
		var side := minf(space.size.x, space.size.y) * (1.0 if kind == Kind.CARD else 0.86)
		draw_texture_rect(
			icon,
			Rect2(space.get_center() - Vector2(side, side) / 2.0, Vector2(side, side)),
			false,
			tint
		)


func _draw_wildcard() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(UiTheme.TILE, 0.96))
	if empty:
		_draw_empty(Rect2(Vector2.ZERO, size), 1.0)
		return
	Paint.text_centred(
		self,
		Paint.LABEL,
		_fitted(title, 18, size.x - 12.0),
		Vector2(size.x / 2.0, size.y / 2.0 + 6.0),
		18,
		UiTheme.TEXT
	)


## The line icon for `grenade` ("frag", "flash", "smoke"), or null.
func _grenade_icon() -> Texture2D:
	return GRENADE_ICONS.get(grenade) as Texture2D


## A tick mark, `width` wide, its box's top left at `at`.
func _tick(at: Vector2, width: float, colour: Color) -> void:
	var points := PackedVector2Array(
		[
			at + Vector2(0, width * 0.45),
			at + Vector2(width * 0.38, width * 0.8),
			at + Vector2(width, 0)
		]
	)
	draw_polyline(points, colour, 2.0, true)


## A small padlock centred on `at`.
func _draw_lock(at: Vector2, colour: Color) -> void:
	draw_rect(Rect2(at.x - 6.0, at.y - 1.0, 12.0, 9.0), colour)
	draw_arc(at + Vector2(0, -2), 4.0, PI, TAU, 10, colour, 2.0)
