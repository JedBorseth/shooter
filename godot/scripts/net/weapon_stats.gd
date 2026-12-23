extends RefCounted
## A weapon's stat bars for the Create-a-Class item detail, as Black Ops 3's
## weapon select shows them: damage, fire rate, range, handling, and
## mobility, each 0 to 1. Damage (a shot's damage up close, every pellet
## counted, against 100 health) and range (where damage stops falling, against
## 80 m) are on fixed scales, so one big-hitting gun does not shrink the rest;
## the others run between the best and worst gun (the launcher left out). Read
## from the same definitions the game plays (`res://data/weapons/*.ron`,
## see `rust/sim/src/weapon/def.rs`), so the bars always match the guns.
##
## Load it with `preload`; everything here is static.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const DIR := "res://data/weapons/"
## Height of one bar's row.
const ROW := 28.0
const BAR_H := 8.0
## Fields on a fixed scale: the value that fills the bar.
const FIXED := {"damage": 100.0, "falloff_end": 80.0}
## Left out of the bounds: not a gun.
const NOT_GUNS := ["rl4"]
## [label, field, higher is better] for each bar.
const BARS := [
	["DAMAGE", "damage", true],
	["FIRE RATE", "rpm", true],
	["RANGE", "falloff_end", true],
	["HANDLING", "ads_time", false],
	["MOBILITY", "move_scale", true],
]

static var _raw := {}
static var _bounds := {}


## [[label, value 0 to 1], ...] for weapon `key`, or [] if it has no file.
static func bars(key: String) -> Array:
	_load_all()
	var raw: Dictionary = _raw.get(key, {})
	if raw.is_empty():
		return []
	var out := []
	for bar: Array in BARS:
		var field: String = bar[1]
		var span: Vector2 = _bounds[field]
		var value := inverse_lerp(span.x, span.y, float(raw[field])) if span.y > span.x else 1.0
		if FIXED.has(field):
			value = float(raw[field]) / float(FIXED[field])
		if not bar[2]:
			value = 1.0 - value
		# Never empty: the worst weapon still shows a sliver.
		out.append([bar[0], lerpf(0.12, 1.0, clampf(value, 0.0, 1.0))])
	return out


## Draws `stats` (from `bars`) at `at`, a label and a bar `width` long each.
## With `base` (another weapon's), what changes from it shows in green (gained)
## or red (lost).
static func draw(
	item: CanvasItem, at: Vector2, width: float, stats: Array, base: Array = []
) -> void:
	for i in stats.size():
		var y := at.y + i * ROW
		Paint.text(
			item, Paint.LABEL, String(stats[i][0]), Vector2(at.x, y + 13.0), 18, UiTheme.TEXT_VALUE
		)
		var bar := Rect2(at.x + 104.0, y + 3.0, width, BAR_H)
		item.draw_rect(bar, Color(1, 1, 1, 0.14))
		var value := float(stats[i][1])
		var was := float(base[i][1]) if i < base.size() else value
		var low := width * minf(value, was)
		var high := width * maxf(value, was)
		item.draw_rect(Rect2(bar.position, Vector2(low, BAR_H)), UiTheme.TEXT)
		if not is_equal_approx(value, was):
			item.draw_rect(
				Rect2(bar.position + Vector2(low, 0), Vector2(high - low, BAR_H)),
				UiTheme.GOOD if value > was else UiTheme.HARM
			)


static func _load_all() -> void:
	if not _raw.is_empty():
		return
	var dir := DirAccess.open(DIR)
	if dir == null:
		return
	for file in dir.get_files():
		if file.get_extension() != "ron":
			continue
		var raw := _read(FileAccess.get_file_as_string(DIR + file))
		if raw.size() == BARS.size():
			_raw[file.get_basename()] = raw
	for bar: Array in BARS:
		var field: String = bar[1]
		var low := INF
		var high := -INF
		for key: String in _raw:
			if key in NOT_GUNS:
				continue
			var raw: Dictionary = _raw[key]
			low = minf(low, raw[field])
			high = maxf(high, raw[field])
		_bounds[field] = Vector2(low, high)


## The few numbers the bars need, by regular expression (the files are RON).
static func _read(text: String) -> Dictionary:
	var out := {}
	var patterns := {
		"damage": "damage:\\s*\\(near:\\s*([0-9.]+)",
		"rpm": "rounds_per_minute:\\s*([0-9.]+)",
		"falloff_end": "falloff_end:\\s*([0-9.]+)",
		"ads_time": "ads_time:\\s*([0-9.]+)",
		"move_scale": "\\n\\s*move_scale:\\s*([0-9.]+)",
	}
	for field: String in patterns:
		var regex := RegEx.create_from_string(patterns[field])
		var found := regex.search(text)
		if found != null:
			out[field] = float(found.get_string(1))
	# Fire rate as fired: a bolt or pump's cycle caps it, and a burst gun's
	# pause after each burst slows it.
	if out.has("rpm"):
		var cycle := RegEx.create_from_string("cycle_time:\\s*([0-9.]+)").search(text)
		if cycle != null and float(cycle.get_string(1)) > 0.0:
			out.rpm = minf(float(out.rpm), 60.0 / float(cycle.get_string(1)))
		var burst := (
			RegEx
			. create_from_string("Burst\\(rounds:\\s*([0-9]+),\\s*delay:\\s*([0-9.]+)")
			. search(text)
		)
		if burst != null:
			var rounds := float(burst.get_string(1))
			out.rpm = rounds * 60.0 / (rounds * 60.0 / float(out.rpm) + float(burst.get_string(2)))
	# Pellet guns state damage per pellet: count the pellets in.
	var pellets := RegEx.create_from_string("pellets:\\s*([0-9]+)").search(text)
	if pellets != null and out.has("damage"):
		out.damage = float(out.damage) * float(pellets.get_string(1))
	return out
