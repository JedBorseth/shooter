class_name MatchIntro
extends CanvasLayer
## The match's opening, in the countdown before it: you and your squad from the
## front at the spawn, then over your shoulder to where you are headed, then
## into your eyes, while a card says the mode, the map, your side, and what
## wins it. A spawn with a wall close in front goes without the first shot.
##
## It costs no time: it plays only while the countdown holds everyone still,
## is over well before the start, and moving, aiming, or firing ends it at
## once. Looking round turns the shot with you. The card stays until the start.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const TeamColours := preload("res://scripts/ui/team_colours.gd")
const MatchResults := preload("res://scripts/net/match_results.gd")
const Maps := preload("res://scripts/maps.gd")
const SOLDIER := "res://scenes/characters/soldier.tscn"
const GROUP := &"match_intro"

## Seconds of the squad from the front, of the move in over the shoulder, then
## of the drop into our eyes.
const FRONT := 1.6
const MOVE := 1.25
const DROP := 0.55
## The drop's length when the player ends it early.
const CUT := 0.16
## It does not start with less than this of the countdown left (joining late).
const LEAST := 3.4
## Where the shot starts and where the move ends, from our eyes: right, up,
## and back in metres.
## On the left, so we stand right of the card.
const FROM := Vector3(-0.95, 0.24, 2.7)
const TO := Vector3(-0.6, 0.08, 1.5)
const FOV := 52.0
## The shot from the front: from our eyes, right, up, and back (so ahead), how
## far it slides, its lens, and the least room it takes.
const AHEAD := Vector3(-0.7, -0.3, -4.3)
const SLIDE := 0.45
const FRONT_FOV := 50.0
const ROOM := 2.3
## Teammates this near are in the shot with us.
const SQUAD := 9.0
## Kept off walls by this much.
const CLEAR := 0.25
## Our own soldier goes once the camera is this near the head.
const NEAR := 0.75
## Turned this far (degrees) by the mouse or stick, the player wants the view.
const TURNED := 25.0
const SKIPS := [
	&"fire", &"aim", &"move_forward", &"move_back", &"move_left", &"move_right", &"jump"
]
## The bars top and bottom, and the card, at the design size.
const BAR := 62.0
const CARD := Vector2(96.0, 640.0)

var client: NetClient
var player: FpsPlayer
## The map's id, for its name and place.
var map := ""

var _canvas: Control
var _camera: Camera3D
var _body: SoldierRig
var _age := -1.0
## Seconds the front shot has (0 without room for it), and what it looks at.
var _front := 0.0
var _front_aim := Vector3.ZERO
var _drop_at := FRONT + MOVE
var _drop_for := DROP
var _yaw := 0.0
var _phase := ""
## How far in the bars and the card are (0 to 1).
var _bars := 0.0
var _card := 0.0
var _info := {}


func _init() -> void:
	layer = 4
	add_to_group(GROUP)


func _ready() -> void:
	_canvas = Control.new()
	_canvas.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.draw.connect(_draw_card)
	add_child(_canvas)


func _exit_tree() -> void:
	_finish()


## Whether the camera is still outside our eyes: the HUD waits for it.
func playing() -> bool:
	return _age >= 0.0


## Whether one is on in this tree.
static func on(node: Node) -> bool:
	var intro := node.get_tree().get_first_node_in_group(GROUP) as MatchIntro
	return intro != null and intro.playing()


## Whether it is on its shot from the front, which looks away from the fight:
## the objectives' markers wait for it.
static func from_front(node: Node) -> bool:
	var intro := node.get_tree().get_first_node_in_group(GROUP) as MatchIntro
	return intro != null and intro.playing() and intro._age < minf(intro._front, intro._drop_at)


func _process(delta: float) -> void:
	if client == null or not is_instance_valid(client) or not client.is_joined():
		return
	var info := client.match_info()
	var phase := String(info.phase)
	if phase != _phase:
		_phase = phase
		if phase == "countdown" and float(info.seconds_left) >= LEAST and _can_play():
			_info = info
			_start()
	if playing():
		_step(delta)
	var card_up := phase == "countdown" and not _info.is_empty()
	var before := [_bars, _card]
	_bars = move_toward(_bars, 1.0 if playing() and _age < _drop_at else 0.0, delta / 0.3)
	_card = move_toward(_card, 1.0 if card_up else 0.0, delta / 0.25)
	if before != [_bars, _card]:
		_canvas.queue_redraw()


func _can_play() -> bool:
	return player != null and is_instance_valid(player) and player.is_alive()


func _start() -> void:
	_age = 0.0
	_front = 0.0
	_drop_for = DROP
	_yaw = player.view_yaw()
	_set_front()
	_drop_at = _front + MOVE
	_camera = Camera3D.new()
	_camera.name = "IntroCamera"
	_camera.near = 0.05
	_camera.far = _eyes().far
	player.get_parent().add_child(_camera)
	_body = (load(SOLDIER) as PackedScene).instantiate() as SoldierRig
	_body.name = "IntroBody"
	player.get_parent().add_child(_body)
	_body.set_team_index(0)
	# The first-person arms are drawn for our own eyes only.
	_eyes().visible = false
	_step(0.0)
	_camera.make_current()
	var calls := MatchCalls.of(self)
	if calls != null:
		calls.intro_started.emit()


func _eyes() -> Camera3D:
	return player.get_node(^"Camera") as Camera3D


func _step(delta: float) -> void:
	if not is_instance_valid(player) or not is_instance_valid(_camera):
		_finish()
		return
	_age += delta
	if _phase != "countdown" or not player.is_alive():
		_finish()
		return
	if _age < _drop_at and _age > 0.2 and _wanted():
		_drop_at = _age
		_drop_for = CUT
	var into := clampf((_age - _drop_at) / _drop_for, 0.0, 1.0)
	if into >= 1.0:
		_finish()
		return
	_body.global_position = player.global_position
	_body.drive(
		{"weapon": player.weapon_key(), "yaw": player.view_yaw(), "pitch": -0.08, "turn": 0.0},
		delta
	)
	var eyes := _eyes().global_transform
	if _age < minf(_front, _drop_at):
		_shoot_front(eyes.origin)
		return
	# Slow in, over the shoulder, on the way the player looks.
	var along := ease(clampf((_age - _front) / MOVE, 0.0, 1.0), -1.6)
	var level := Basis(Vector3.UP, player.view_yaw())
	var stand := eyes.origin + _clear(eyes.origin, level * FROM.lerp(TO, along))
	var shot := Transform3D(level, stand)
	# Looking past the shoulder at what the player looks at.
	shot = shot.looking_at(eyes.origin - level.z * 14.0 + Vector3.DOWN * 0.4)
	var drop := into * into * (3.0 - 2.0 * into)
	_camera.global_transform = shot.interpolate_with(eyes, drop)
	_camera.fov = lerpf(FOV, _eyes().fov, drop)
	_body.visible = _camera.global_position.distance_to(eyes.origin) > NEAR


## Whether there is room for the shot from the front, and where it looks: at us,
## clear of the card on the left, with the squad on the side that has room.
func _set_front() -> void:
	var eye := _eyes().global_position
	var offset := Basis(Vector3.UP, _yaw) * AHEAD
	_front = FRONT if _clear(eye, offset).length() >= ROOM else 0.0
	_front_aim = eye + Vector3.DOWN * 0.3
	var squad := Vector3.ZERO
	var mates := _mates()
	for feet in mates:
		squad += feet
	var count := mates.size()
	# From the front, our right is the picture's left.
	var right := Basis(Vector3.UP, _yaw).x
	var on_left := count > 0 and (squad / count - player.global_position).dot(right) > 0.0
	_front_aim += right * (1.15 if on_left else 0.1)


## Where the teammates near enough to be in the shot stand.
func _mates() -> Array[Vector3]:
	var out: Array[Vector3] = []
	for id in client.remote_ids():
		var mate := client.remote_player(id)
		if mate == null or client.team_of(id) != client.team_of(client.player_id()):
			continue
		if mate.feet().distance_to(player.global_position) <= SQUAD:
			out.append(mate.feet())
	return out


func _shoot_front(eye: Vector3) -> void:
	var along := _age / FRONT
	var level := Basis(Vector3.UP, _yaw)
	var stand := eye + _clear(eye, level * (AHEAD + Vector3(SLIDE * along, 0, 0)))
	_camera.look_at_from_position(stand, _front_aim)
	_camera.fov = FRONT_FOV
	_body.visible = true


## The player asks for their own view: moving, aiming, firing, or turning.
func _wanted() -> bool:
	if absf(angle_difference(_yaw, player.view_yaw())) > deg_to_rad(TURNED):
		return true
	return SKIPS.any(func(action: StringName) -> bool: return Input.is_action_pressed(action))


## `offset` from `eye`, drawn in to stay on this side of any wall.
func _clear(eye: Vector3, offset: Vector3) -> Vector3:
	var space := player.get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.create(eye, eye + offset * 1.1, 1)
	query.exclude = [player.get_rid()]
	var hit := space.intersect_ray(query)
	if hit.is_empty():
		return offset
	var reach := maxf(eye.distance_to(hit.position) - CLEAR, 0.0)
	return offset.normalized() * minf(reach, offset.length())


func _finish() -> void:
	if _age < 0.0:
		return
	_age = -1.0
	if is_instance_valid(player):
		_eyes().visible = true
		if _eyes().is_inside_tree():
			_eyes().make_current()
	if is_instance_valid(_camera):
		_camera.queue_free()
	if is_instance_valid(_body):
		_body.queue_free()


# --- The card ------------------------------------------------------------------------


## The bars, and lower left the map, the mode, and what to do.
func _draw_card() -> void:
	var view := _canvas.size
	var scale := MatchPaint.design_scale(view)
	var bar := BAR * scale * smoothstep(0.0, 1.0, _bars)
	if bar > 0.0:
		_canvas.draw_rect(Rect2(0, 0, view.x, bar), Color.BLACK)
		_canvas.draw_rect(Rect2(0, view.y - bar, view.x, bar), Color.BLACK)
	if _card <= 0.0 or _info.is_empty():
		return
	var alpha := _card
	var slide := (1.0 - ease(_card, 0.3)) * -60.0
	_canvas.draw_set_transform(MatchPaint.design_origin(view), 0.0, Vector2(scale, scale))
	var at := CARD + Vector2(slide, 0)
	var mode := String(_info.get("mode_name", "")).to_upper()
	var width := maxf(Paint.text_width(Paint.DISPLAY, mode, 84) + 150.0, 620.0)
	Paint.fade(
		_canvas, Rect2(at.x - 28.0, at.y - 40.0, width, 196.0), Color(UiTheme.INK, 0.72 * alpha)
	)
	_canvas.draw_rect(Rect2(at.x - 28.0, at.y - 40.0, 5.0, 196.0), Color(UiTheme.TEXT, alpha))
	var white := Color(UiTheme.TEXT, alpha)
	var dim := Color(UiTheme.TEXT_DIM, alpha)
	var name := Maps.display_name(map).to_upper()
	var x := Paint.text(_canvas, Paint.DISPLAY, name, at, 30, white)
	var place := Maps.place(map).to_upper()
	if place != "":
		Paint.text(_canvas, Paint.LABEL_LIGHT, place, at + Vector2(x + 14.0, 0), 24, dim)
	Paint.text(_canvas, Paint.DISPLAY, mode, at + Vector2(-3, 82), 84, white)
	var line := at + Vector2(0, 126)
	var side := side_words(_info)
	if side != "":
		var drawn := Paint.text(
			_canvas, Paint.DISPLAY, side, line, 27, Color(TeamColours.ally, alpha)
		)
		line.x += drawn + 16.0
	Paint.text(_canvas, Paint.LABEL, MatchResults.objective(_info), line, 25, white)
	_canvas.draw_set_transform(Vector2.ZERO)


## "ATTACKING" or "DEFENDING", or "" in a mode without sides.
static func side_words(info: Dictionary) -> String:
	if String(info.get("mode", "")) != "snd":
		return ""
	# The first round is not on yet, so nobody has said: the first team always
	# starts on the attack (`shooter_sim::snd::RoundState::first`).
	return "ATTACKING" if int(info.get("my_team", -1)) == 0 else "DEFENDING"
