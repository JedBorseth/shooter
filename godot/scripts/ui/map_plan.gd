extends RefCounted
## A map seen from above with a mode on it: the plan the minimap uses, what
## the mode is played for (the hills in their order, the flags, the bomb
## sites), and where each side starts. The loading screen draws it large and
## the title page's mode cards small, both from `maps.gd`, so a new map brings
## its own.
##
## Load it with `preload`; everything here is static.

const Maps := preload("res://scripts/maps.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Marks := preload("res://scripts/ui/objective_marks.gd")
const TeamColours := preload("res://scripts/ui/team_colours.gd")

static var _used := {}
## The plans drawn so far: a drawn picture must outlive its frame.
static var _plans := {}


static func _plan(map: String) -> Texture2D:
	if not _plans.has(map):
		_plans[map] = Maps.plan(map)
	return _plans[map]


## The part of the plan's picture with a map on it, in pixels.
static func used(map: String) -> Rect2:
	if not _used.has(map):
		_used[map] = used_of(_plan(map))
	return _used[map]


## The part of `plan` with anything on it. Empty for one without a picture: the
## dedicated server's build carries placeholders, and it passes through the
## title screen on its way up.
static func used_of(plan: Texture2D) -> Rect2:
	var image := plan.get_image() if plan != null else null
	if image == null:
		return Rect2()
	if image.is_compressed():
		image.decompress()
	return Rect2(image.get_used_rect())


## Draws `map` filling as much of `box` as its shape allows, in its middle, and
## returns the square of ground it covers as {"rect", "region"}. `tint` colours
## the plan.
static func ground(item: CanvasItem, map: String, box: Rect2, tint := Color.WHITE) -> Dictionary:
	var plan := _plan(map)
	var region := used(map)
	if plan == null or not region.has_area():
		return {}
	var fit := minf(box.size.x / region.size.x, box.size.y / region.size.y)
	var drawn := region.size * fit
	var rect := Rect2(box.get_center() - drawn / 2.0, drawn)
	item.draw_texture_rect_region(plan, rect, region, tint)
	return {"rect": rect, "region": region, "fit": fit, "pixels": Vector2(plan.get_size())}


## Where `at` (x, z in metres) is in the drawn plan.
static func spot(map: String, drawn: Dictionary, at: Vector2) -> Vector2:
	var pixel: Vector2 = Maps.on_plan(map, at) * (drawn.pixels as Vector2)
	return (drawn.rect as Rect2).position + (pixel - (drawn.region as Rect2).position) * drawn.fit


## Marks what `mode` is played for on a plan `ground` drew. `size` scales the
## badges (1 is a badge 20 px from middle to corner); `names` writes the hills'
## names beside them.
static func objectives(
	item: CanvasItem, map: String, drawn: Dictionary, mode: String, size := 1.0, names := false
) -> void:
	if drawn.is_empty():
		return
	var data := Maps.plan_data(map)
	var radius := 20.0 * size
	match mode:
		"hardpoint":
			var hills: Array = data.get("hills", [])
			# From the last, so the first lies on top.
			for i in range(hills.size() - 1, -1, -1):
				_hill(item, map, drawn, hills[i], i, radius, size, names)
		"dom":
			for flag: Array in data.get("flags", []):
				var at := spot(map, drawn, Vector2(flag[1], flag[2]))
				Marks.badge(item, at, {"fill": UiTheme.NEUTRAL, "letter": flag[0]}, radius, size)
		"snd":
			for site: Array in data.get("sites", []):
				var at := spot(map, drawn, Vector2(site[1], site[2]))
				Marks.badge(item, at, {"fill": UiTheme.NEUTRAL, "letter": site[0]}, radius, size)


static func _hill(
	item: CanvasItem,
	map: String,
	drawn: Dictionary,
	hill: Array,
	index: int,
	radius: float,
	size: float,
	names: bool
) -> void:
	var middle := Vector2(hill[1], hill[2])
	var half := Vector2(hill[3], hill[4]) / 2.0
	var from := spot(map, drawn, middle - half)
	var box := Rect2(from, spot(map, drawn, middle + half) - from)
	var first := index == 0
	var fill := UiTheme.NEUTRAL if first else Color(UiTheme.TEXT, 0.75)
	item.draw_rect(box, Color(fill, 0.3 if first else 0.16))
	item.draw_rect(box, Color(fill, 0.95 if first else 0.5), false, maxf(2.0 * size, 1.0))
	var look := {"letter": str(index + 1), "fill": UiTheme.NEUTRAL if first else Color("59616c")}
	Marks.badge(item, box.get_center(), look, radius * (1.0 if first else 0.82), size)
	if names:
		var word := String(hill[0])
		var tall := int(17 * size)
		var foot := box.get_center() + Vector2(0, radius + 20.0 * size)
		var wide := Paint.text_width(Paint.LABEL, word, tall) + 14.0 * size
		var plate := Rect2(foot.x - wide / 2.0, foot.y - 16.0 * size, wide, 22.0 * size)
		item.draw_rect(plate, Color(UiTheme.INK, 0.82))
		var ink := UiTheme.TEXT if first else UiTheme.TEXT_VALUE
		Paint.text_centred(item, Paint.LABEL, word, foot, tall, ink, 0.0, false)


## Each side's start: an arrow on its colour, pointing in.
static func starts(item: CanvasItem, map: String, drawn: Dictionary, size := 1.0) -> void:
	var spawns: Array = Maps.plan_data(map).get("spawns", [])
	if drawn.is_empty() or spawns.size() != 2:
		return
	var middle := (drawn.rect as Rect2).get_center()
	for i in 2:
		var at := spot(map, drawn, Vector2(spawns[i][0], spawns[i][1]))
		var way := (middle - at).normalized()
		var across := way.orthogonal()
		var points := PackedVector2Array(
			[
				at + way * 16.0 * size,
				at - way * 10.0 * size + across * 12.0 * size,
				at - way * 4.0 * size,
				at - way * 10.0 * size - across * 12.0 * size,
			]
		)
		item.draw_colored_polygon(points, Color(UiTheme.TEXT, 0.95))
