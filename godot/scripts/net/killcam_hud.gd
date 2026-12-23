extends CanvasLayer
## The killcam's overlay, added by `Net` beside the match HUD. Ranked play has
## no killcam on a death; the kill that ends a round or the match plays for
## everyone. While the client plays it (`NetClient.killcam_info`), the rest of
## the HUD steps aside and this draws three things, leaving the middle of the
## replay clear:
##
## - black bars along the top and foot, closing in as it starts, so it reads as
##   a replay and not as play;
## - the title, top centre: FINAL KILL or ROUND WINNING KILL, with the side
##   that won under it, and a thin line that fills as the replay plays;
## - across the bottom, one card: the killer, the weapon that did it (with its
##   attachment, and a headshot named), and the victim, each player with their
##   side's colour, our own name in yellow.

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const DeathCard := preload("res://scripts/net/death_card.gd")

## The card at the 1600x900 design size: a half for each player either side of
## the weapon.
const CARD_TOP := 804.0
const CARD_H := 92.0
const NAME_W := 330.0
const WEAPON_W := 300.0
const TITLE_Y := 50.0
const ARRIVE := 0.15
## The bars' height at the design size, and the seconds they take to close.
const LETTERBOX := 100.0
const CLOSE := 0.35

var client: NetClient
var player: FpsPlayer
## Info to draw without a client (captures), as `killcam_info` gives it.
var preview := {}

var _canvas: Control
var _info := {}
var _age := 0.0


func _ready() -> void:
	layer = 6
	_canvas = Control.new()
	_canvas.name = "KillcamCanvas"
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.draw.connect(_draw_overlay)
	add_child(_canvas)
	if client != null:
		client.killcam_started.connect(_on_started)


func _process(delta: float) -> void:
	if client != null and is_instance_valid(client):
		_info = client.killcam_info()
	else:
		_info = preview
	_canvas.visible = not _info.is_empty()
	if _canvas.visible:
		_age += delta
		_canvas.queue_redraw()
	else:
		_age = 0.0


func _on_started(_started: Dictionary) -> void:
	_age = 0.0


func _title() -> String:
	return "FINAL KILL" if _info.get("kind", "") == "final" else "ROUND WINNING KILL"


## The team that won the match (or the round, in Search and Destroy), or -1
## for a draw. Not always the killer's: a clock can run out on the leaders.
func _winner() -> int:
	if client == null:
		return int(_info.get("winner_team", _team_of(int(_info.get("killer", -1)))))
	var match_info := client.match_info()
	if String(match_info.get("mode", "")) == "snd":
		return int(client.round_info().get("winner", -1))
	return int(match_info.get("winner", -1))


## The colour we see player `id` in: ours, or the enemy's.
func _colour_of(id: int) -> Color:
	var team := _team_of(id)
	return TeamColours.of(_is_me(id) or (team >= 0 and team == _my_team()))


func _my_team() -> int:
	if client == null:
		return int(_info.get("my_team", -1))
	return int(client.match_info().get("my_team", -1))


## Player `id`'s team: the killcam's own fields first, then the roster.
func _team_of(id: int) -> int:
	if id == int(_info.get("killer", -2)) and _info.has("killer_team"):
		return int(_info.killer_team)
	if id == int(_info.get("victim", -2)) and _info.has("victim_team"):
		return int(_info.victim_team)
	return client.team_of(id) if client != null else -1


func _is_me(id: int) -> bool:
	if client == null:
		return id == int(_info.get("me", -2))
	return id == client.player_id()


func _draw_overlay() -> void:
	var view := _canvas.size
	var scale := MatchPaint.design_scale(view)
	_canvas.draw_set_transform(MatchPaint.design_origin(view), 0.0, Vector2(scale, scale))
	var closed := 1.0 - pow(1.0 - clampf(_age / CLOSE, 0.0, 1.0), 3.0)
	_draw_bars(closed)
	var alpha := clampf(_age / ARRIVE, 0.0, 1.0)
	_draw_title(alpha)
	_draw_card(alpha)
	_canvas.draw_set_transform(Vector2.ZERO)


## The bars, across the whole window whatever its shape.
func _draw_bars(closed: float) -> void:
	var view := _canvas.size
	# Down to the design's own edge on a taller screen, so the title and the card
	# sit inside them on any shape.
	var tall := (
		(LETTERBOX * MatchPaint.design_scale(view) + MatchPaint.design_origin(view).y) * closed
	)
	_canvas.draw_set_transform(Vector2.ZERO)
	_canvas.draw_rect(Rect2(0, 0, view.x, tall), Color.BLACK)
	_canvas.draw_rect(Rect2(0, view.y - tall, view.x, tall), Color.BLACK)
	var scale := MatchPaint.design_scale(view)
	_canvas.draw_set_transform(MatchPaint.design_origin(view), 0.0, Vector2(scale, scale))


func _draw_title(alpha: float) -> void:
	var winner := _winner()
	var ours := winner >= 0 and winner == _my_team()
	var rule := TeamColours.of(ours) if winner >= 0 else UiTheme.TEXT_DIM
	var rect := MatchPaint.banner(
		_canvas, Vector2(800, TITLE_Y), _title(), MatchPaint.PLATE, Color(rule, 0.35), alpha, 46
	)
	# The rule along the plate's foot fills as the replay plays.
	var progress := clampf(float(_info.get("progress", 0.0)), 0.0, 1.0)
	_canvas.draw_rect(
		Rect2(rect.position.x, rect.end.y - 4.0, rect.size.x * progress, 4.0), Color(rule, alpha)
	)
	if winner < 0:
		return
	var text := "Your team won" if ours else "Enemy team won"
	if String(_info.get("kind", "")) == "round":
		text += " the round"
	MatchPaint.reason_plate(_canvas, Vector2(800, rect.end.y), text, alpha)


## Killer, weapon, victim.
func _draw_card(alpha: float) -> void:
	var weapon_box := Rect2(800.0 - WEAPON_W / 2.0, CARD_TOP, WEAPON_W, CARD_H)
	var left := Rect2(weapon_box.position.x - NAME_W, CARD_TOP, NAME_W, CARD_H)
	var right := Rect2(weapon_box.end.x, CARD_TOP, NAME_W, CARD_H)
	_canvas.draw_rect(
		Rect2(left.position, Vector2(right.end.x - left.position.x, CARD_H)),
		Color(MatchPaint.PLATE, MatchPaint.PLATE.a * alpha)
	)
	_draw_name(left, int(_info.get("killer", -1)), "KILLER", "killer_name", alpha, false)
	_draw_name(right, int(_info.get("victim", -1)), "VICTIM", "victim_name", alpha, true)
	_draw_weapon(weapon_box, alpha)


## A player: their side's colour down the card's outer edge, what they were,
## and their name, shrunk to fit if it is long.
func _draw_name(
	box: Rect2, id: int, label: String, key: String, alpha: float, right_side: bool
) -> void:
	var edge := box.end.x - 5.0 if right_side else box.position.x
	_canvas.draw_rect(Rect2(edge, box.position.y, 5.0, box.size.y), Color(_colour_of(id), alpha))
	var name := String(_info.get(key, ""))
	if name == "":
		name = "Unknown"
	var size := 36
	while size > 20 and Paint.text_width(Paint.LABEL, name, size) > box.size.x - 40.0:
		size -= 2
	var ink := Color(MatchPaint.SELF_ROW if _is_me(id) else UiTheme.TEXT, alpha)
	var dim := Color(UiTheme.TEXT_DIM, alpha)
	var over := box.position.y + 28.0
	var under := box.position.y + 70.0
	if right_side:
		var x := box.end.x - 24.0
		Paint.text_right(_canvas, Paint.LABEL_LIGHT, label, Vector2(x, over), 18, dim, 0.0, false)
		Paint.text_right(_canvas, Paint.LABEL, name, Vector2(x, under), size, ink, 0.0, false)
	else:
		var x := box.position.x + 24.0
		Paint.text(_canvas, Paint.LABEL_LIGHT, label, Vector2(x, over), 18, dim, 0.0, false)
		Paint.text(_canvas, Paint.LABEL, name, Vector2(x, under), size, ink, 0.0, false)


## The weapon's silhouette (or for a knife, grenade, or bomb kill the death
## card's drawn mark) over its name.
func _draw_weapon(box: Rect2, alpha: float) -> void:
	var weapon := String(_info.get("weapon", ""))
	if weapon == "":
		return
	var how := DeathCard.how_killed(_weapon_key(weapon), weapon, false)
	var middle := box.get_center().x
	var tint := Color(DeathCard.MARK_TINT, alpha)
	var mark_y := box.position.y + 32.0
	if how.icon != null:
		var icon: Texture2D = how.icon
		var ratio := float(icon.get_width()) / icon.get_height()
		var height := minf(34.0, (box.size.x - 40.0) / ratio)
		Paint.weapon(
			_canvas, String(how.key), Vector2(middle + height * ratio / 2.0, mark_y), height, tint
		)
	else:
		DeathCard.cause_mark(_canvas, String(how.glyph), Vector2(middle, mark_y), tint)
	var name := "Bomb" if weapon == "Charge" else weapon
	var attachment := String(_info.get("attachment", ""))
	if attachment != "":
		name += " + " + attachment
	if bool(_info.get("headshot", false)):
		name += "  ·  Headshot"
	Paint.text_centred(
		_canvas,
		Paint.LABEL_LIGHT,
		name,
		Vector2(middle, box.position.y + 76.0),
		20,
		Color(UiTheme.TEXT, alpha),
		0.0,
		false
	)


## The silhouette key for a weapon's display name ("AK-47" is `ak47`).
func _weapon_key(weapon_name: String) -> String:
	var base := weapon_name.get_slice(" ", 0)
	if base == "M1911":
		return "m1911"
	for weapon: Dictionary in NetClient.loadout_weapons():
		if String(weapon.name).get_slice(" ", 0) == base:
			return String(weapon.key).get_slice("+", 0)
	return ""
