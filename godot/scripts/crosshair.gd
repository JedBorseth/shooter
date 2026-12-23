extends Control
## Crosshair and hit marker, drawn at the centre of the screen. The crosshair
## is four short ticks whose gap tracks the weapon's real spread cone, or, by
## the player's choice (`restyle`), ticks that hold still or a single dot; it
## fades out when aiming. Every stroke has a thin dark edge so
## it reads on a bright sky as well as a dark wall.
##
## The hit marker is an X of four short diagonal strokes round the crosshair,
## and says three things apart from each other in colour and in shape, so it
## reads without seeing colour too:
## - a hit is thin and white;
## - a headshot is yellow, heavier, and has a dot over it;
## - a kill is red and longer, with the dot over it when it was a headshot.

## What the crosshair is: ticks that open with the spread, ticks that hold
## still, or a dot.
enum Style { DYNAMIC, STATIC, DOT }

const Redraw := preload("res://scripts/ui/redraw.gd")
const STYLES: Array[String] = ["Dynamic", "Static", "Dot"]
## The colours offered: none near the red of an enemy under the crosshair.
const COLOUR_NAMES: Array[String] = ["White", "Green", "Cyan", "Yellow", "Pink"]
const COLOURS: Array[Color] = [
	Color(1, 1, 1, 0.88), Color("4dff5c"), Color("35e8ff"), Color("ffe83d"), Color("ff6fe0")
]
## A static crosshair's gap: about a rifle's standing spread.
const STATIC_GAP := 9.0
const DOT_RADIUS := 2.4
const EDGE := Color(0, 0, 0, 0.55)
const HIT := Color.WHITE
const HEADSHOT := Color("ffd028")
const KILL := Color("ff3a2c")
const ENEMY := Color(1.0, 0.3, 0.25)
## Seconds a marker holds, then fades; a kill's holds longer.
const HIT_HOLD := 0.16
const HIT_FADE := 0.08
const KILL_HOLD := 0.3
## A marker pops in this much oversized and settles over this many seconds:
## a hit's quick tick, a kill's heavier stamp. A kill's strokes also spread
## this share of their size apart as they fade.
const HIT_POP := 0.45
const HIT_SETTLE := 0.09
const KILL_POP := 0.9
const KILL_SETTLE := 0.13
const KILL_SPREAD := 0.35
## Where the strokes start from the centre, and how long they are.
const HIT_INNER := 8.0
const HIT_LENGTH := 10.0
const KILL_LENGTH := 14.0
## The headshot's dot: how far over the centre, and its radius.
const DOT_UP := 23.0
const DOT_R := 3.2

@export var length: float = 9.0
@export var thickness: float = 2.0
@export var min_gap: float = 5.0
@export var color: Color = Color(1, 1, 1, 0.88)

var gap: float = 8.0
## The crosshair is on an enemy (online, `NetClient.aiming_at_enemy`): it
## turns red, as Black Ops 2's does. Cold-Blooded enemies never turn it.
var enemy := false
var alpha: float = 1.0

var _style := Style.DYNAMIC
var _scale := 1.0
var _killed := false
var _headshot := false
var _hit_left := 0.0
## How long ago the last hit landed, for its brief grow.
var _hit_age := 1.0
var _redraw := Redraw.new()


## Takes on the player's crosshair settings.
func restyle(style: Style, colour: int, scale: float) -> void:
	_style = style
	_scale = scale
	color = COLOURS[colour]


func show_hit(killed: bool, headshot: bool) -> void:
	_killed = killed
	_headshot = headshot
	_hit_left = (KILL_HOLD if killed else HIT_HOLD) + HIT_FADE
	_hit_age = 0.0


func _process(delta: float) -> void:
	_hit_left = maxf(_hit_left - delta, 0.0)
	_hit_age += delta
	var cross := []
	if alpha > 0.01:
		cross = [snappedf(gap, 0.25), enemy, snappedf(alpha, 0.01), _style, _scale, color]
	var hit := [_hit_left, _hit_age, _killed, _headshot] if _hit_left > 0.0 else []
	_redraw.when_changed(self, [cross, hit])


func _draw() -> void:
	var centre := (size / 2.0).round()
	if alpha > 0.01:
		var c := Color(ENEMY if enemy else color, color.a * alpha)
		var edge := Color(EDGE, EDGE.a * alpha)
		if _style == Style.DOT:
			draw_circle(centre, DOT_RADIUS * _scale + 1.0, edge, true, -1.0, true)
			draw_circle(centre, DOT_RADIUS * _scale, c, true, -1.0, true)
		else:
			_draw_ticks(centre, c, edge)
	if _hit_left > 0.0:
		_draw_marker(centre)


func _draw_ticks(centre: Vector2, colour: Color, edge: Color) -> void:
	var reach := maxf(gap, min_gap) if _style == Style.DYNAMIC else STATIC_GAP * _scale
	for direction: Vector2 in [Vector2.RIGHT, Vector2.LEFT, Vector2.UP, Vector2.DOWN]:
		var from := centre + direction * reach
		_stroke(from, from + direction * length * _scale, colour, edge, thickness * _scale)


func _draw_marker(centre: Vector2) -> void:
	var fade := clampf(_hit_left / HIT_FADE, 0.0, 1.0)
	var colour := KILL if _killed else (HEADSHOT if _headshot else HIT)
	var edge := Color(EDGE, EDGE.a * fade)
	var width := 3.0 if _killed or _headshot else 2.0
	var reach := HIT_INNER + (KILL_LENGTH if _killed else HIT_LENGTH)
	# Each new hit lands oversized and heavy, and snaps down to its size.
	var settle := KILL_SETTLE if _killed else HIT_SETTLE
	var landing := pow(1.0 - clampf(_hit_age / settle, 0.0, 1.0), 2.0)
	var grow := 1.0 + (KILL_POP if _killed else HIT_POP) * landing
	if _killed:
		grow += KILL_SPREAD * (1.0 - fade)
	width *= 1.0 + 0.5 * landing
	for diagonal: Vector2 in [Vector2(1, 1), Vector2(-1, 1), Vector2(1, -1), Vector2(-1, -1)]:
		var d := diagonal.normalized() * grow
		_stroke(centre + d * HIT_INNER, centre + d * reach, Color(colour, fade), edge, width)
	if _headshot:
		var dot := centre + Vector2(0.0, -DOT_UP * grow)
		draw_circle(dot, DOT_R + 1.2, edge, true, -1.0, true)
		draw_circle(dot, DOT_R, Color(HEADSHOT, fade), true, -1.0, true)


## A line with a one-pixel dark edge around it.
func _stroke(from: Vector2, to: Vector2, colour: Color, edge: Color, width: float) -> void:
	var along := (to - from).normalized()
	draw_line(from - along, to + along, edge, width + 2.0)
	draw_line(from, to, colour, width)
