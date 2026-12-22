extends RefCounted
## Drawn pieces for the screens around a match: the flat plates that hold a
## result, a call, and the reason under it, big numerals, ping bars, and the
## small skull for a player sitting out a round. Text, key caps, and icons are
## in `hud_paint.gd`; the focus box in `hud_shapes.gd`.
##
## Everything is drawn at the 1600x900 design size; callers scale with
## `design_scale` and `CanvasItem.draw_set_transform`.
##
## Load it with `preload`; everything here is static.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")
const HudShapes := preload("res://scripts/ui/hud_shapes.gd")

const DESIGN := Vector2(1600, 900)
## Your own row's text on the scoreboard: a muted "you" yellow.
const SELF_ROW := Color("d8c878")
## The dark plate behind words over the world.
const PLATE := Color(0.02, 0.026, 0.034, 0.84)
const PING_WARN := Color("e8c840")


## How much to scale the 1600x900 design to fill `view` (by height, so wide
## screens keep the layout and gain margin), and where its origin goes.
static func design_scale(view: Vector2) -> float:
	return minf(view.x / DESIGN.x, view.y / DESIGN.y)


static func design_origin(view: Vector2) -> Vector2:
	var scale := design_scale(view)
	return (view - DESIGN * scale) / 2.0


## A score with a comma every three digits ("1,030"): every
## number on the scoreboard, the result strip, the match report, and the
## pause card goes through this, so they all read alike.
static func number(value: int) -> String:
	var digits := str(absi(value))
	var out := ""
	while digits.length() > 3:
		out = "," + digits.right(3) + out
		digits = digits.left(digits.length() - 3)
	return ("-" if value < 0 else "") + digits + out


## `word` on a flat plate in `fill`, centred on `centre`, with a rule in `rule`
## along its foot. It fades in over a tenth of a second and stays put: a call
## is read once, out of the corner of the eye. Returns the plate's rect.
static func banner(
	item: CanvasItem,
	centre: Vector2,
	word: String,
	fill: Color,
	rule: Color,
	alpha := 1.0,
	text_size := 46
) -> Rect2:
	var height := roundf(text_size * 1.4)
	var width := roundf(HudPaint.text_width(HudPaint.DISPLAY, word, text_size) + text_size * 1.6)
	var rect := Rect2(centre - Vector2(width, height) / 2.0, Vector2(width, height))
	item.draw_rect(rect, Color(fill, fill.a * alpha))
	item.draw_rect(
		Rect2(rect.position.x, rect.end.y - 4.0, width, 4.0), Color(rule, rule.a * alpha)
	)
	big_word(item, word, centre, text_size, Color(UiTheme.TEXT, alpha))
	return rect


## A big word or number centred on `centre`, both ways.
static func big_word(
	item: CanvasItem, word: String, centre: Vector2, size: int, colour: Color, shadow := false
) -> void:
	HudPaint.text_centred(
		item,
		HudPaint.DISPLAY,
		word,
		centre + Vector2(0, HudPaint.DISPLAY.get_ascent(size) * 0.36),
		size,
		colour,
		0.0,
		shadow
	)


## The plate under a banner with why ("Score limit reached"), its top centred
## on `top`.
static func reason_plate(item: CanvasItem, top: Vector2, text: String, alpha := 1.0) -> void:
	var size := 22
	var width := roundf(HudPaint.text_width(HudPaint.LABEL, text, size) + 36.0)
	item.draw_rect(Rect2(top.x - width / 2.0, top.y, width, 36.0), Color(PLATE, PLATE.a * alpha))
	HudPaint.text_centred(
		item,
		HudPaint.LABEL,
		text,
		Vector2(top.x, top.y + 26.0),
		size,
		Color(UiTheme.TEXT, alpha),
		0.0,
		false
	)


## Five signal bars for a ping, bottom left at `at` (20 x 16): green, then
## yellow and red as the ping climbs. A negative ping (a bot) is full.
## `empty` is the unlit bars' white.
static func ping_bars(
	item: CanvasItem, at: Vector2, ping: int, alpha := 1.0, empty := 0.16
) -> void:
	var lit := 5
	var colour := UiTheme.GOOD
	if ping >= 0:
		lit = (
			5
			if ping < 60
			else (4 if ping < 90 else (3 if ping < 130 else (2 if ping < 200 else 1)))
		)
		if ping >= 200:
			colour = UiTheme.HARM
		elif ping >= 130:
			colour = PING_WARN
	for i in 5:
		var h := 4.0 + i * 3.0
		var bar := Rect2(at.x + i * 4.0, at.y - h, 3.0, h)
		item.draw_rect(bar, Color(colour, alpha) if i < lit else Color(1, 1, 1, empty * alpha))


## A small skull, centred on `centre`, for a player out of the round.
static func skull(item: CanvasItem, centre: Vector2, size: float, colour: Color) -> void:
	var r := size * 0.42
	item.draw_circle(centre - Vector2(0, size * 0.08), r, colour)
	item.draw_rect(Rect2(centre.x - r * 0.62, centre.y + r * 0.35, r * 1.24, r * 0.7), colour)
	var hole := Color(0, 0, 0, 0.85 * colour.a)
	for side: float in [-1.0, 1.0]:
		item.draw_circle(centre + Vector2(side * r * 0.42, -size * 0.06), r * 0.26, hole)
	for i in 2:
		var x := centre.x - r * 0.2 + i * r * 0.4
		item.draw_rect(Rect2(x - 0.5, centre.y + r * 0.55, 1.0, r * 0.5), hole)
