extends Control
## The items for one slot of the class editor: the slot's name, a grid of cards
## (`loadout_tile.gd`: the item's art, its name, a tick on the chosen ones),
## and under it the focused item: its name, what it does, why it is greyed out,
## and for a weapon its stat bars, with the difference from the equipped weapon
## in green or red. `class_menu.gd` fills it with `show_entries`.

signal picked(index: int)
## The detail turned to entry `index`: focus, or the pointer, is on its card.
signal shown(index: int)

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const LoadoutTile := preload("res://scripts/net/loadout_tile.gd")
const WeaponStats := preload("res://scripts/net/weapon_stats.gd")

const COLUMNS := 5
const GAP := 8.0
const WIDTH := 976.0
const CARD := Vector2((WIDTH - GAP * (COLUMNS - 1)) / COLUMNS, 108)
## The first row of cards, level with the loadout's first row.
const TOP := 24.0
const PICTURE_X := 456.0

var _heading := ""
var _entries: Array = []
var _cards: Array[Button] = []
## The entry the detail shows.
var _shown := -1
var _detail_top := 0.0


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Shows `entries` under `heading`. Each entry: {"text" (the button's text),
## "title", "chosen", "disabled", and optionally "weapon", "art",
## "grenade", "count", "caption", "summary", "stats" ([[label, 0..1]]),
## "note" and "reason" (why it is disabled)}.
func show_entries(heading: String, entries: Array) -> void:
	_heading = heading
	_entries = entries
	for child in get_children():
		remove_child(child)
		child.queue_free()
	_cards.clear()
	_shown = -1
	for i in entries.size():
		var entry: Dictionary = entries[i]
		var card: Button = LoadoutTile.new()
		card.kind = LoadoutTile.Kind.CARD
		card.position = Vector2(
			(i % COLUMNS) * (CARD.x + GAP), TOP + (i / COLUMNS) * (CARD.y + GAP)
		)
		card.size = CARD
		card.custom_minimum_size = CARD
		card.text = String(entry.text)
		card.title = String(entry.get("title", entry.text))
		card.chosen = bool(entry.get("chosen", false))
		card.disabled = bool(entry.get("disabled", false))
		card.weapon = String(entry.get("weapon", ""))
		card.art = entry.get("art") as Texture2D
		card.icon = card.art
		card.grenade = String(entry.get("grenade", ""))
		card.count = int(entry.get("count", 0))
		card.caption = String(entry.get("caption", ""))
		card.empty = bool(entry.get("empty", false))
		card.note = String(entry.get("note", ""))
		card.focus_entered.connect(_show.bind(i))
		card.mouse_entered.connect(_show.bind(i))
		card.set_meta(&"sound", &"equip")
		card.pressed.connect(picked.emit.bind(i))
		add_child(card)
		_cards.append(card)
	var rows := ceili(entries.size() / float(COLUMNS))
	_detail_top = TOP + rows * (CARD.y + GAP) + 44.0
	var first := entries.find_custom(
		func(e: Dictionary) -> bool: return bool(e.get("chosen", false))
	)
	_show(maxi(first, 0))


## The card for entry `index`, or null.
func card(index: int) -> Button:
	return _cards[index] if index >= 0 and index < _cards.size() else null


## The chosen card (or the first), for focus to land on.
func landing() -> Button:
	for i in _cards.size():
		if bool(_entries[i].get("chosen", false)) and not _cards[i].disabled:
			return _cards[i]
	for button in _cards:
		if not button.disabled:
			return button
	return null


func _show(index: int) -> void:
	_shown = index
	queue_redraw()
	shown.emit(index)


## Where a picture of the item goes: right of its words and bars, from under
## the cards.
func picture_rect() -> Rect2:
	return Rect2(PICTURE_X, _detail_top - 40.0, WIDTH - PICTURE_X, 330.0)


func _draw() -> void:
	Paint.text(self, Paint.LABEL, _heading.to_upper(), Vector2(0, TOP - 7.0), 16, UiTheme.TEXT_DIM)
	if _shown < 0 or _shown >= _entries.size():
		return
	var entry: Dictionary = _entries[_shown]
	var y := _detail_top
	Paint.text(
		self,
		Paint.DISPLAY,
		String(entry.get("title", entry.text)).to_upper(),
		Vector2(0, y),
		36,
		UiTheme.TEXT
	)
	y += 32.0
	for line: Array in [["summary", UiTheme.TEXT], ["reason", UiTheme.TEXT_DIM]]:
		var words := String(entry.get(line[0], ""))
		if words != "":
			y = Paint.paragraph(self, words, Vector2(0, y), PICTURE_X - 24.0, line[1])
	var stats: Array = entry.get("stats", [])
	if not stats.is_empty():
		WeaponStats.draw(self, Vector2(0, y + 6.0), 300.0, stats, _chosen_stats())


## The chosen entry's stat bars (the equipped weapon), or [].
func _chosen_stats() -> Array:
	for entry: Dictionary in _entries:
		if bool(entry.get("chosen", false)):
			return entry.get("stats", [])
	return []
