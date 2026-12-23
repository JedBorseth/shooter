extends RefCounted
## The death card, drawn by `hud_centre.gd` in the lower middle while we are
## dead, over a screen that dims a little: who killed us, their side's colour
## down the card's left edge, how much health they had left as a bar and a
## number, and how, as the weapon's silhouette over its name and how far off
## they were. A kill without a gun has a drawn mark instead (a knife, grenades as
## Create-a-Class's line icons, the bomb). Killing yourself reads Yourself in
## your yellow; a fall reads Fall damage; a death we were told nothing about,
## Unknown. The bar along the card's foot fills until the respawn, with the
## seconds left under it.
##
## Load it with `preload`; everything here is static.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")

const CARD_H := 108.0
## The killer's health bar, over the card's foot.
const HEALTH := Vector2(190.0, 8.0)
const MIN_W := 420.0
## How far the world dims behind the card.
const DIM := 0.35
## The box a weapon's silhouette fits in on the card (a long launcher
## shrinks rather than widening the card), and the width a drawn mark takes
## in its place.
const ICON_H := 40.0
const ICON_MAX_W := 176.0
const GLYPH_W := 72.0
## The light grey every mark and silhouette is drawn in (the silhouettes'
## own grey), so drawn marks match the guns beside them.
const MARK_TINT := Color(0.8, 0.8, 0.82)
## How far each mark reaches right of its centre, to right-align it (the
## grenade line icons are padded inside their boxes).
const GLYPH_HALF := {
	"knife": 37.0,
	"frag": 8.5,
	"flash": 13.5,
	"smoke": 15.0,
	"charge": 21.0,
	"fall": 15.0,
	"skull": 13.0
}
## Equipment drawn as Create-a-Class draws it: the same line icons.
const EQUIPMENT_ICONS := {
	"frag": preload("res://assets/ui/loadout/frag.svg"),
	"flash": preload("res://assets/ui/loadout/flash.svg"),
	"smoke": preload("res://assets/ui/loadout/smoke.svg"),
}


## Draws the death card over `item`'s `size`, the card's middle at `at`.
## `state`: {"killer", "colour", "weapon" (silhouette key), "cause" (the kill
## feed's name for what killed us: "Knife", "Frag", "Charge", …), "self" (we
## killed ourselves), "fell" (the last hurt was a fall), "left", "total",
## "age" (seconds dead), "health" (what the killer had left, or below 0) and
## "metres" (how far off they were, or below 0)}.
static func draw(item: CanvasItem, size: Vector2, at: Vector2, state: Dictionary) -> void:
	var alpha := clampf(float(state.get("age", 0.0)) / 0.2, 0.0, 1.0)
	item.draw_rect(Rect2(Vector2.ZERO, size), Color(0, 0, 0, DIM * alpha))
	var killer := String(state.get("killer", ""))
	var colour: Color = state.get("colour", UiTheme.TEXT)
	var how := how_killed(
		String(state.get("weapon", "")),
		String(state.get("cause", "")),
		killer == "" and bool(state.get("fell", false))
	)
	var label := "KILLED BY"
	var ink := UiTheme.TEXT
	if killer == "":
		# No one to name: a fall, or a death we were not told about.
		killer = "Fall damage" if how.glyph == "fall" else "Unknown"
		colour = UiTheme.TEXT_DIM
	elif bool(state.get("self", false)):
		killer = "Yourself"
		ink = MatchPaint.SELF_ROW
	var metres := float(state.get("metres", -1.0))
	if metres >= 0.0 and String(how.name) != "":
		how.name += "  ·  %d m" % roundi(metres)
	var card := _card(item, at, [label, killer, ink, colour], how, alpha)
	var health := int(state.get("health", -1))
	if health >= 0:
		_draw_health(item, card, health, colour, alpha)
	var total := float(state.get("total", 0.0))
	if total <= 0.0:
		return
	var left := float(state.get("left", 0.0))
	var progress := clampf(1.0 - left / total, 0.0, 1.0)
	var bar := Rect2(card.position.x, card.end.y, card.size.x, 4.0)
	item.draw_rect(bar, Color(0.1, 0.11, 0.13, 0.9 * alpha))
	item.draw_rect(
		Rect2(bar.position, Vector2(bar.size.x * progress, bar.size.y)), Color(UiTheme.TEXT, alpha)
	)
	var text := "Respawn in %d" % ceili(maxf(left, 0.0))
	MatchPaint.reason_plate(item, Vector2(at.x, bar.end.y + 8.0), text, alpha)


## What the killer had left: a bar in their side's colour and the number, or
## that you traded.
static func _draw_health(
	item: CanvasItem, card: Rect2, health: int, colour: Color, alpha: float
) -> void:
	var at := Vector2(card.position.x + 24.0, card.end.y - 20.0)
	if health == 0:
		Paint.text(
			item,
			Paint.LABEL,
			"ALSO KILLED",
			at + Vector2(0, 9.0),
			18,
			Color(UiTheme.TEXT_DIM, alpha),
			0.0,
			false
		)
		return
	var full := clampf(health / 100.0, 0.0, 1.0)
	item.draw_rect(Rect2(at, HEALTH), Color(1, 1, 1, 0.16 * alpha))
	item.draw_rect(Rect2(at, Vector2(HEALTH.x * full, HEALTH.y)), Color(colour, alpha))
	Paint.text(
		item,
		Paint.LABEL,
		"%d HP" % health,
		at + Vector2(HEALTH.x + 12.0, 10.0),
		20,
		Color(UiTheme.TEXT_VALUE, alpha),
		0.0,
		false
	)


## The card itself; returns its rect. `who` is [label, name, name colour,
## side colour]; `how` is from `how_killed`.
static func _card(
	item: CanvasItem, at: Vector2, who: Array, how: Dictionary, alpha: float
) -> Rect2:
	var icon: Texture2D = how.icon
	var name_w := Paint.text_width(Paint.LABEL, String(who[1]), 40)
	# A fixed box for what did it (a silhouette's, or a drawn mark's), so
	# the card holds its width for every cause and grows only for a long name.
	var right_w := ICON_MAX_W if icon != null else GLYPH_W
	var icon_h := ICON_H
	if icon != null:
		icon_h = minf(ICON_H, ICON_MAX_W * icon.get_height() / icon.get_width())
	var width := maxf(24.0 + name_w + 32.0 + right_w + 20.0, MIN_W)
	var card := Rect2(at.x - width / 2.0, at.y - CARD_H / 2.0, width, CARD_H)
	item.draw_rect(card, Color(MatchPaint.PLATE, 0.92 * alpha))
	item.draw_rect(Rect2(card.position, Vector2(4, card.size.y)), Color(who[3], alpha))
	var x := card.position.x + 24.0
	var dim := Color(UiTheme.TEXT_DIM, alpha)
	Paint.text(
		item,
		Paint.LABEL_LIGHT,
		String(who[0]),
		Vector2(x, card.position.y + 27.0),
		18,
		dim,
		0.0,
		false
	)
	Paint.text(
		item,
		Paint.LABEL,
		String(who[1]),
		Vector2(x, card.position.y + 67.0),
		40,
		Color(who[2], alpha),
		0.0,
		false
	)
	var right := card.end.x - 20.0
	var tint := Color(MARK_TINT, alpha)
	# With no name under it, the mark sits in the card's middle.
	var mark_y := at.y - 14.0 if String(how.name) != "" else at.y
	if icon != null:
		Paint.weapon(item, String(how.key), Vector2(right, mark_y), icon_h, tint)
	else:
		# Its right edge on the caption's, as a silhouette's is.
		var half: float = GLYPH_HALF.get(String(how.glyph), GLYPH_W / 2.0)
		cause_mark(item, String(how.glyph), Vector2(right - half, mark_y), tint)
	Paint.text_right(
		item,
		Paint.LABEL_LIGHT,
		String(how.name),
		Vector2(right, card.end.y - 11.0),
		20,
		dim,
		0.0,
		false
	)
	return card


## How we died, for the card's right side (and the killcam's weapon row):
## {"key" (silhouette key), "icon" (its texture, or null), "glyph" (a drawn
## mark when there is no silhouette: "knife", "frag", "flash", "smoke",
## "charge", "fall", or "skull"), "name"}. `weapon` is a silhouette key or
## "", `cause` the kill feed's name for it.
static func how_killed(weapon: String, cause: String, fell: bool) -> Dictionary:
	var lower := cause.to_lower()
	if lower.begins_with("rocket"):
		weapon = "rl4"
	var icon := Paint.weapon_icon(weapon) if weapon != "" else null
	if icon != null:
		# The launcher is no loadout weapon, so it is named here.
		var name := "RL-4" if weapon == "rl4" else _weapon_name(weapon)
		return {"key": weapon, "icon": icon, "glyph": "", "name": name if name != "" else cause}
	var how := {
		"key": "", "icon": null, "glyph": "skull", "name": cause if cause != "" else "Other"
	}
	if fell:
		how.glyph = "fall"
		how.name = "World"
	elif lower.contains("knife") or lower.contains("melee"):
		how.glyph = "knife"
	elif lower.contains("frag") or lower.contains("grenade"):
		how.glyph = "frag"
	elif lower.contains("flash"):
		how.glyph = "flash"
	elif lower.contains("smoke"):
		how.glyph = "smoke"
	elif lower.contains("charge"):
		# The rules call the bomb a charge; players call it the bomb.
		how.glyph = "charge"
		how.name = "Bomb"
	return how


## A drawn mark about `ICON_H` tall, centred on `at`, for a kill without a
## gun's silhouette: the knife as the kill feed draws it, grenades as
## Create-a-Class's line icons.
static func cause_mark(item: CanvasItem, kind: String, at: Vector2, colour: Color) -> void:
	match kind:
		"knife":
			_knife(item, at, colour)
		"frag", "flash", "smoke":
			var side := 45.0
			var box := Rect2(at - Vector2(side, side) / 2.0, Vector2(side, side))
			item.draw_texture_rect(EQUIPMENT_ICONS[kind], box, false, colour)
		"charge":
			# A strapped block with a detonator on top and its wire.
			item.draw_rect(Rect2(at + Vector2(-21, -5), Vector2(38, 16)), colour)
			var strap := Color(0, 0, 0, 0.45 * colour.a)
			for x: float in [-14.0, 7.0]:
				item.draw_rect(Rect2(at + Vector2(x, -5), Vector2(2.5, 16)), strap)
			item.draw_rect(Rect2(at + Vector2(-7, -12), Vector2(8, 7)), colour)
			item.draw_rect(Rect2(at + Vector2(-5, -14), Vector2(4, 2)), colour)
			var wire := PackedVector2Array(
				[
					at + Vector2(1, -9),
					at + Vector2(9, -13),
					at + Vector2(17, -12),
					at + Vector2(21, -7)
				]
			)
			item.draw_polyline(wire, colour, 1.6, true)
		"fall":
			# Two solid chevrons pointing down over a ground bar.
			for dy: float in [-12.0, -3.0]:
				(
					item
					. draw_colored_polygon(
						PackedVector2Array(
							[
								at + Vector2(-12, dy),
								at + Vector2(-8, dy),
								at + Vector2(0, dy + 6),
								at + Vector2(8, dy),
								at + Vector2(12, dy),
								at + Vector2(0, dy + 10),
							]
						),
						colour
					)
				)
			item.draw_rect(Rect2(at + Vector2(-15, 10), Vector2(30, 3)), colour)
		_:
			MatchPaint.skull(item, at, 33.0, colour)


## A combat knife in profile pointing right, about 74 px long, centred on
## `at`: a clip-point blade with a fuller, a crossguard, a grip with finger
## grooves, and a rounded pommel.
static func _knife(item: CanvasItem, at: Vector2, colour: Color) -> void:
	var blade := PackedVector2Array(
		[
			at + Vector2(-4, -5),
			at + Vector2(18, -5),
			at + Vector2(37, -1),
			at + Vector2(32, 1.5),
			at + Vector2(24, 4),
			at + Vector2(14, 5.5),
			at + Vector2(-4, 5.5),
		]
	)
	item.draw_colored_polygon(blade, colour)
	var dark := Color(0, 0, 0, 0.45 * colour.a)
	item.draw_line(at + Vector2(-1, -1.5), at + Vector2(16, -1.5), dark, 1.5, true)
	var guard := PackedVector2Array(
		[at + Vector2(-9, -9), at + Vector2(-5, -10), at + Vector2(-5, 10), at + Vector2(-8, 12)]
	)
	item.draw_colored_polygon(guard, colour)
	var grip := PackedVector2Array(
		[
			at + Vector2(-31, -5),
			at + Vector2(-9, -5),
			at + Vector2(-9, 5),
			at + Vector2(-12, 6),
			at + Vector2(-15, 4.5),
			at + Vector2(-18, 6),
			at + Vector2(-21, 4.5),
			at + Vector2(-24, 6),
			at + Vector2(-27, 4.5),
			at + Vector2(-31, 5.5),
		]
	)
	item.draw_colored_polygon(grip, colour)
	for x: float in [-25.0, -17.0]:
		item.draw_line(at + Vector2(x, -5), at + Vector2(x + 3, 3), dark, 1.2, true)
	var pommel := PackedVector2Array(
		[
			at + Vector2(-31, -6.5),
			at + Vector2(-35, -5.5),
			at + Vector2(-37, 0),
			at + Vector2(-35, 5.5),
			at + Vector2(-31, 6.5),
		]
	)
	item.draw_colored_polygon(pommel, colour)


## A weapon's name from its silhouette key ("ak47" is "AK-47"), or "".
static func _weapon_name(key: String) -> String:
	if key == "":
		return ""
	for weapon: Dictionary in NetClient.loadout_weapons():
		if String(weapon.key).get_slice("+", 0) == key:
			return String(weapon.name).get_slice(" ", 0)
	return ""
