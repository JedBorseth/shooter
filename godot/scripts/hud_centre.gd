extends Control
## The little that shows low in the middle of the screen: the reload prompt when
## the magazine runs low, and under it what the interact key does here, each on
## a dark plate that hugs it; and the death card while dead. `hud.gd` sets what
## to show; this draws it when it changes.
##
## Prompts show their key as a cap ("[F] Take M870" draws an F cap, then the
## text).

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Glyphs := preload("res://scripts/ui/glyphs.gd")
const DeathCard := preload("res://scripts/net/death_card.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")

const PLATE := Color(0.02, 0.026, 0.034, 0.66)
const TEXT_SIZE := 23
## How far under the crosshair the two prompts sit: under the score as well
## (`score_feed.gd`), so the middle of the screen stays clear to fight in.
const WARNING_Y := 256.0
const PROMPT_Y := 298.0

## Under the crosshair: {"text", "key", "colour"} or empty.
var warning := {}
var prompt := {}
## The death card: shown while `dead`. `killer` is empty when we don't know
## who it was.
var dead := false
var killer := ""
var killer_colour := TeamColours.enemy
var killer_weapon := ""
## The kill feed's name for what killed us ("Knife", "Frag", …), for kills
## without a gun's silhouette.
var killer_cause := ""
## We killed ourselves (`killer` is our own name).
var killer_self := false
## What the killer had left of their health (-1 when not known), and how far
## off they were in metres (below 0 when not known).
var killer_health := -1
var killer_metres := -1.0
## The last damage we took was a fall: with no killer, the card says so.
var fell := false
var respawn_left := 0.0
var respawn_total := 0.0

var _dead_for := 0.0
## What was drawn last: [warning, prompt, dead].
var _redraw := Redraw.new()


func _process(delta: float) -> void:
	_dead_for = _dead_for + delta if dead else 0.0
	# The card's respawn bar runs; everything else holds still.
	_redraw.when_changed(self, [warning, prompt, _dead_for if dead else -1.0])


func _draw() -> void:
	var middle := size / 2.0
	if not warning.is_empty():
		draw_prompt(self, warning, middle.x, middle.y + WARNING_Y, TEXT_SIZE)
	if not prompt.is_empty():
		draw_prompt(self, prompt, middle.x, middle.y + PROMPT_Y, TEXT_SIZE)
	if dead:
		_draw_death(Vector2(middle.x, size.y * 0.68))


## A prompt row centred on `centre_x` on a dark plate that hugs it: an
## optional key cap, then the text (mode views use it for theirs).
static func draw_prompt(
	item: CanvasItem, row: Dictionary, centre_x: float, baseline: float, text_size: int
) -> void:
	var width := prompt_width(row, text_size)
	var cap_h := text_size + 7.0
	var plate := Rect2(
		centre_x - width / 2.0 - 12.0, baseline - cap_h - 1.0, width + 24.0, cap_h + 10.0
	)
	item.draw_rect(plate, PLATE)
	Paint.prompt(item, row, centre_x, baseline, text_size, 1.0, false)


## How wide `Paint.prompt` draws a row: its caps and words, 9 px apart.
static func prompt_width(row: Dictionary, text_size: int) -> float:
	var cap_h := text_size + 7.0
	var widths: Array[float] = []
	if String(row.get("key", "")) != "":
		widths.append(Paint.cap_width(String(row.key), cap_h))
	for part: Array in Glyphs.segments(String(row.text)):
		var piece: String = part[1] if part[0] else String(part[1]).strip_edges()
		if piece == "":
			continue
		widths.append(
			(
				Paint.cap_width(piece, cap_h)
				if part[0]
				else Paint.text_width(Paint.LABEL, piece, text_size)
			)
		)
	var total := 0.0
	for width in widths:
		total += width
	return total + 9.0 * maxi(widths.size() - 1, 0)


func _draw_death(at: Vector2) -> void:
	var state := {
		"killer": killer,
		"colour": killer_colour,
		"weapon": killer_weapon,
		"cause": killer_cause,
		"self": killer_self,
		"fell": fell,
		"health": killer_health,
		"metres": killer_metres,
		"left": respawn_left,
		"total": respawn_total,
		"age": _dead_for,
	}
	DeathCard.draw(self, size, at, state)
