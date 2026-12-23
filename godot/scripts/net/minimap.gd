extends Control
## The minimap, top left: a window onto the map's plan
## (`assets/minimaps/<map>.png`, from `tools/build_minimaps.gd`), centred on
## us.
##
## Call of Duty's minimap (Black Ops 2 and every game since): it turns with
## the player so they always face up (Settings `minimap_rotates`; off holds
## north up and turns our arrow instead, as Modern Warfare 2019's option
## does). Past the edge of the map there is no plan, only a faint shade over
## the world, so a spawn by the edge is not half a black box. The plan is
## dark, with the ground a shade lighter than what blocks it, so the marks are
## the brightest things on it. On it:
##
## - N, E, S and W round its frame, turning with it;
## - us, a yellow arrow in the middle;
## - teammates, cyan chevrons pointing where they look;
## - the mode's objectives as hexagons: the live
##   Hardpoint, Domination's lettered flags, and Search and Destroy's sites
##   and charge, in their holder's colour. One out of the window is held at
##   its edge, as Call of Duty holds objective icons;
## - enemies only where the server reveals them (`NetClient.radar_blips`):
##   red diamonds where they fired an unsuppressed weapon, fading out
##   (`shooter_sim::radar`).
## It hides during killcams and on maps without a plan. `Net`
## adds it to the match HUD.

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Marks := preload("res://scripts/ui/objective_marks.gd")
const Stamps := preload("res://scripts/ui/stamps.gd")
const MatchState := preload("res://scripts/net/match_state.gd")
const MinimapData := preload("res://scripts/net/minimap_data.gd")
const SHADER := preload("res://shaders/minimap.gdshader")
const PLANS := "res://assets/minimaps/%s.png"

## The map window's size in pixels, and the whole piece's top-left corner.
const WINDOW := Vector2(280.0, 212.0)
const CORNER := Vector2(40.0, 40.0)
## Scale: pixels per metre (the window shows about 64 by 48 metres).
const PIXELS_PER_METRE := 4.4
## Our arrow's half length; teammates' chevrons are smaller.
const ARROW := 9.5
## Your arrow: the game's one "you" yellow.
const SELF_ARROW := UiTheme.SELF
const FRAME := Color(1, 1, 1, 0.22)
const CORNER_LINE := Color(1, 1, 1, 0.75)
const CORNER_ARM := 16.0
## The compass points, clockwise. The map's north is -z.
const COMPASS: Array[String] = ["N", "E", "S", "W"]
## An objective's hexagon, centre to corner.
const MARK_R := 17.0

var client: NetClient
var player: FpsPlayer

var _map_key := ""
var _plan: Control
var _icons: Control
## What moves on the map, bottom to top: enemies, teammates, objectives, and
## us with the ring round us.
var _blips: Stamps
var _mates: Stamps
var _marks: Stamps
var _us: Stamps
var _material: ShaderMaterial
## Centre (x, z) and width in metres of the plan.
var _centre := Vector2.ZERO
var _width := 1.0
## Where we stand (x, z), and the turn applied to the world (our yaw, or 0).
var _here := Vector2.ZERO
var _turn := 0.0
## Our yaw, or the watched teammate's while spectating.
var _yaw := 0.0
var _watching := false
## The objective under our arrow, drawn as a hollow ring: [point, letter,
## colour], or empty.
var _ring_mark: Array = []


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	position = CORNER
	size = WINDOW
	_plan = Control.new()
	_plan.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_plan.size = WINDOW
	_material = ShaderMaterial.new()
	_material.shader = SHADER
	_material.set_shader_parameter(&"aspect", WINDOW.y / WINDOW.x)
	_plan.material = _material
	_plan.draw.connect(_draw_plan)
	add_child(_plan)
	_icons = Control.new()
	_icons.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_icons.size = size
	_icons.draw.connect(_place_icons)
	add_child(_icons)
	_blips = _layer()
	_mates = _layer()
	_marks = _layer()
	_us = _layer()
	visible = false


func _layer() -> Stamps:
	var layer := Node2D.new()
	_icons.add_child(layer)
	return Stamps.new(layer)


## Whether the current map has a plan to show.
func has_plan() -> bool:
	return _map_key != ""


func _process(_delta: float) -> void:
	if client == null or not is_instance_valid(client) or player == null:
		visible = false
		return
	_find_plan()
	var ended: bool = client.match_info().phase == "ended"
	# Held scoreboard: the board takes the screen, as in Black Ops 3.
	var board := Input.is_action_pressed(&"scoreboard")
	visible = (
		has_plan()
		and not client.in_killcam()
		and not ended
		and not board
		and not MatchIntro.on(self)
	)
	if not visible:
		return
	var feet := player.global_position
	var yaw := player.view_yaw()
	# Dead and watching a teammate (Search and Destroy): centre on the
	# eyes we see through, as the arrow.
	var camera := get_viewport().get_camera_3d()
	_watching = not player.is_alive() and camera != null and player.in_killcam()
	if _watching:
		feet = camera.global_position
		var ahead := -camera.global_basis.z
		yaw = atan2(-ahead.x, -ahead.z)
	_here = Vector2(feet.x, feet.z)
	_yaw = yaw
	var settings := get_node_or_null(^"/root/Settings")
	var rotates: bool = settings == null or bool(settings.get(&"minimap_rotates"))
	_turn = yaw if rotates else 0.0
	_material.set_shader_parameter(&"centre", (_here - _centre) / _width + Vector2(0.5, 0.5))
	_material.set_shader_parameter(&"span", WINDOW.x / PIXELS_PER_METRE / _width)
	_material.set_shader_parameter(&"turn", -_turn)
	# The plan moves by its shader alone, and the marks by their place.
	_icons.queue_redraw()


func _find_plan() -> void:
	var scene := get_tree().current_scene
	if scene == null:
		return
	var key := key_for(scene.scene_file_path)
	if key == _map_key:
		return
	_map_key = ""
	if key == "" or not ResourceLoader.exists(PLANS % key):
		return
	var entry: Dictionary = MinimapData.MAPS[key]
	_centre = entry.centre
	_width = entry.width
	var plan := load(PLANS % key) as Texture2D
	_material.set_shader_parameter(&"plan", plan)
	_map_key = key


## The minimap key of a map scene, or "" for a map without a plan.
static func key_for(scene_path: String) -> String:
	for key: String in MinimapData.MAPS:
		if MinimapData.MAPS[key].scene == scene_path:
			return key
	return ""


func _draw_plan() -> void:
	_plan.draw_rect(Rect2(Vector2.ZERO, WINDOW), Color.WHITE)


## A world point (x, z) as a point in the window.
func to_window(world: Vector2) -> Vector2:
	var d := (world - _here) * PIXELS_PER_METRE
	var c := cos(_turn)
	var s := sin(_turn)
	return WINDOW / 2.0 + Vector2(c * d.x - s * d.y, s * d.x + c * d.y)


## A world yaw as an angle in the window, for arrows (0 points up).
func window_angle(yaw: float) -> float:
	return _turn - yaw


## Puts everything that moves in its place, as `_icons` draws: once the whole
## frame has moved.
func _place_icons() -> void:
	if not visible:
		return
	_draw_frame()
	var my_team := client.team_of(client.player_id())
	_blips.start()
	for blip: Dictionary in client.radar_blips():
		var p: Vector3 = blip.position
		var dot := to_window(Vector2(p.x, p.z))
		if _inside(dot):
			_blips.put([TeamColours.enemy], Transform2D(0.0, dot), float(blip.alpha), _diamond)
	_blips.finish()
	_mates.start()
	for id in client.remote_ids():
		var remote := client.remote_player(id)
		if remote == null or not remote.is_alive():
			continue
		if client.team_of(id) != my_team:
			continue
		var feet := remote.feet()
		var at := to_window(Vector2(feet.x, feet.z))
		if _inside(at):
			# Dimmed by our arrow, so a crowd at the spawn stays one arrow.
			var by_us := at.distance_to(WINDOW / 2.0) < 20.0
			var turned := Transform2D(window_angle(remote.view_angles().x), at)
			_mates.put([TeamColours.ally], turned, 0.5 if by_us else 1.0, _chevron)
	_mates.finish()
	# Objectives over the player marks, so no dot covers a letter.
	_marks.start()
	_place_objectives()
	_marks.finish()
	_us.start()
	if _arrow_shown():
		_us.put(["arrow"], Transform2D(window_angle(_yaw), WINDOW / 2.0), 1.0, _arrow)
	if not _ring_mark.is_empty():
		var look := _ring_mark.slice(1)
		_us.put(look, Transform2D(0.0, WINDOW / 2.0), 1.0, _ring.bindv(look))
	_us.finish()


## The window's frame: a fine line with heavier corners, and the compass
## points riding its edge as the map turns.
func _draw_frame() -> void:
	var box := Rect2(Vector2.ZERO, WINDOW)
	_icons.draw_rect(box, FRAME, false, 1.0)
	for corner: Vector2 in [Vector2.ZERO, Vector2.RIGHT, Vector2.DOWN, Vector2.ONE]:
		var at := corner * WINDOW
		var inward := Vector2.ONE - corner * 2.0
		_icons.draw_line(at, at + Vector2(CORNER_ARM * inward.x, 0), CORNER_LINE, 2.5)
		_icons.draw_line(at, at + Vector2(0, CORNER_ARM * inward.y), CORNER_LINE, 2.5)
	for i in COMPASS.size():
		var at := compass_point(i * PI / 2.0 + _turn)
		var ink := UiTheme.TEXT if i == 0 else UiTheme.TEXT_DIM
		_icons.draw_rect(
			Rect2(at - Vector2(9, 9), Vector2(18, 18)), Color(0.02, 0.026, 0.034, 0.86)
		)
		Paint.text_centred(_icons, Paint.LABEL, COMPASS[i], at + Vector2(0, 6), 17, ink, 0.0, false)


## Where a bearing (clockwise from the window's top) meets the window's edge.
static func compass_point(angle: float) -> Vector2:
	var way := Vector2(sin(angle), -cos(angle))
	var half := WINDOW / 2.0
	var reach := minf(half.x / maxf(absf(way.x), 0.0001), half.y / maxf(absf(way.y), 0.0001))
	return half + way * reach


## The objective under our arrow: a hollow ring round the arrow in its
## colour, so the arrow does not erase it, and what it is in a small tag at
## the ring's top right (its letter, or a zone's glyph).
func _ring(item: CanvasItem, letter: String, colour: Color) -> void:
	var ring := Marks.hex_points(Vector2.ZERO, 16.0)
	ring.append(ring[0])
	item.draw_polyline(ring, Color(0, 0, 0, 0.6), 4.5, true)
	item.draw_polyline(ring, colour, 2.2, true)
	var tag := Vector2(18.0, -18.0)
	item.draw_circle(tag, 10.0, Color(0, 0, 0, 0.8), true, -1.0, true)
	if letter != "":
		Paint.text_centred(item, Paint.LABEL, letter, tag + Vector2(0, 6.0), 16, colour, 0.0, false)
	else:
		Marks.glyph(item, "zone", tag, 0.55, colour)


func _arrow_shown() -> bool:
	return player.is_alive() or _watching


func _inside(at: Vector2) -> bool:
	return Rect2(Vector2.ZERO, WINDOW).grow(-3.0).has_point(at)


## A point held inside the window's edge, for objectives out of view.
func _held(at: Vector2) -> Vector2:
	var margin := Vector2.ONE * (MARK_R + 4.0)
	return at.clamp(margin, WINDOW - margin)


## Our arrow: a solid notched arrowhead with a dark rim.
func _arrow(item: CanvasItem) -> void:
	item.draw_colored_polygon(_arrow_points(ARROW + 2.0), Color(0, 0, 0, 0.7))
	item.draw_colored_polygon(_arrow_points(ARROW), SELF_ARROW)


## A teammate: an open chevron in their colour, with a dark rim.
func _chevron(item: CanvasItem) -> void:
	var points := _arrow_points(ARROW - 3.5)
	item.draw_colored_polygon(points, Color(0, 0, 0, 0.45))
	points.append(points[0])
	item.draw_polyline(points, Color(0, 0, 0, 0.6), 3.6, true)
	item.draw_polyline(points, TeamColours.ally, 1.8, true)


## An arrowhead round the origin, pointing up.
func _arrow_points(length: float) -> PackedVector2Array:
	return PackedVector2Array(
		[
			Vector2(0, -length),
			Vector2(length * 0.78, length * 0.82),
			Vector2(0, length * 0.3),
			Vector2(-length * 0.78, length * 0.82),
		]
	)


## An enemy the radar shows: a small red diamond.
func _diamond(item: CanvasItem) -> void:
	var points := PackedVector2Array([Vector2.UP, Vector2.RIGHT, Vector2.DOWN, Vector2.LEFT])
	item.draw_colored_polygon(
		Transform2D.IDENTITY.scaled(Vector2.ONE * 7.0) * points, Color(0, 0, 0, 0.7)
	)
	item.draw_colored_polygon(
		Transform2D.IDENTITY.scaled(Vector2.ONE * 5.0) * points, TeamColours.enemy
	)


func _place_objectives() -> void:
	_ring_mark = []
	# Each: [point, letter, colour]; drawn after spreading any held at
	# the edge so none sits on another.
	var marks: Array = []
	var hardpoint := MatchState.hardpoint(client)
	var zones: Array = hardpoint.get("zones", [])
	if not zones.is_empty():
		var zone: Dictionary = zones[int(hardpoint.active)]
		var c: Vector3 = zone.center
		(
			marks
			. append(
				[
					_held(to_window(Vector2(c.x, c.z))),
					"",
					MatchState.hill_colour(String(hardpoint.holder)),
				]
			)
		)
	for flag: Dictionary in MatchState.domination(client).get("flags", []):
		var c: Vector3 = flag.center
		marks.append(
			[
				_held(to_window(Vector2(c.x, c.z))),
				String(flag.name),
				MatchState.flag_marker(flag).fill
			]
		)
	var charge := client.charge_info()
	for site: Dictionary in charge.get("sites", []):
		var c: Vector3 = site.center
		marks.append([_held(to_window(Vector2(c.x, c.z))), String(site.name), UiTheme.NEUTRAL])
	_spread(marks)
	for mark: Array in marks:
		var at: Vector2 = mark[0]
		if _arrow_shown() and at.distance_to(WINDOW / 2.0) < 12.0:
			# Under our arrow: drawn as a hollow ring over the arrow and the
			# teammates by it (`_ring`), so it reads clearly.
			_ring_mark = mark
			continue
		var look := mark.slice(1)
		_marks.put(look, Transform2D(0.0, at), 1.0, _hex.bindv(look))
	if charge.get("has_position", false) and String(charge.status) != "carried":
		var c: Vector3 = charge.position
		var at := _held(to_window(Vector2(c.x, c.z)))
		_marks.put(["charge"], Transform2D(0.0, at), 1.0, _charge)


## The charge, lying or planted: a small bright box with a dark rim.
func _charge(item: CanvasItem) -> void:
	var box := Rect2(-5.0, -3.5, 10.0, 7.0)
	item.draw_rect(box.grow(1.0), Color(0, 0, 0, 0.6))
	item.draw_rect(box, UiTheme.NEUTRAL)


## Pushes markers apart until none overlaps another (those held at the
## window's edge pile up there), keeping them inside the window.
func _spread(marks: Array) -> void:
	var spacing := MARK_R * 2.0 + 2.0
	for _pass in 4:
		for i in marks.size():
			for j in range(i + 1, marks.size()):
				var a: Vector2 = marks[i][0]
				var b: Vector2 = marks[j][0]
				var gap := a.distance_to(b)
				if gap >= spacing:
					continue
				var push := (b - a).normalized() if gap > 0.01 else Vector2.RIGHT
				var move := push * (spacing - gap) / 2.0
				marks[i][0] = _held(a - move)
				marks[j][0] = _held(b + move)


## An objective: a pointy-topped hexagon in its holder's colour with a light
## rim, and its letter (or a zone's chevrons).
func _hex(item: CanvasItem, letter: String, colour: Color) -> void:
	var marker := {"fill": colour}
	if letter != "":
		marker.letter = letter
	else:
		marker.glyph = "zone"
	Marks.badge(item, Vector2.ZERO, marker, MARK_R, 0.8)
