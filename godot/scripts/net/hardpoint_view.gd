extends Node3D
## Hardpoint on the client, added by `Net` when joining a server. It shows
## nothing unless the server plays Hardpoint (`NetClient.hardpoint_info`).
##
## - In the world: the live zone's edge as a glowing outline on the ground (a
##   decal, so it follows ramps and steps) and a low wall of light that fades
##   upward, both in the holder's colour.
## - On screen, as Black Ops 3 marks its Hardpoint: a hexagon over the live
##   zone in the holder's colour (sand while unclaimed, flashing between the
##   sides while contested) with what to do over it (CAPTURE, DEFEND, ATTACK,
##   CONTESTED) and its distance under it, held at the screen's edge when the
##   zone is off screen; a row under the minimap with the zone's hexagon, the
##   time until it moves, and what is happening to it; and calls in the middle
##   of the screen when the zone comes online, changes hands, or is about to
##   move. In the last seconds before a move, a dim marker shows where it goes
##   next.

const Paint := preload("res://scripts/ui/hud_paint.gd")
const Marks := preload("res://scripts/ui/objective_marks.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const CONTESTED := Color("ffd34d")
const NEUTRAL := Color("e8eef2")
## Seconds before a move when the next zone is announced and marked.
const WARN_SECONDS := 10.0
## Height of the wall of light around the zone, in metres.
const WALL_HEIGHT := 1.4
## Seconds each call stays up.
const CALL_SECONDS := 2.6
const TeamColours := preload("res://scripts/ui/team_colours.gd")
const MatchBanner := preload("res://scripts/net/match_banner.gd")
const Redraw := preload("res://scripts/ui/redraw.gd")
const CALL_SOUND := preload("res://assets/audio/ui/hardpoint_call.ogg")
## How each call's chirp is pitched, so the news is heard without looking up:
## high for ours, low for theirs or lost, twice for contested, and plain for
## the zone moving.
const PITCH_GOOD := 1.12
const PITCH_BAD := 0.8
const REPEAT_AFTER := 0.16

const WALL_SHADER := """
shader_type spatial;
render_mode unshaded, cull_disabled, depth_draw_never, blend_add, shadows_disabled;
uniform vec4 tint : source_color = vec4(1.0);
uniform float pulse = 0.0;
void fragment() {
	// UV.y runs from the ground (0) to the top of the wall (1).
	float fade = pow(1.0 - UV.y, 2.2);
	float base = smoothstep(0.06, 0.0, UV.y);
	float bands = 0.5 + 0.5 * sin(UV.x * 2.4 - TIME * 2.0);
	float strength = fade * (0.45 + 0.15 * bands) + base * 0.9;
	ALBEDO = tint.rgb * strength * (1.0 + pulse * 0.6);
	ALPHA = 1.0;
}
"""

var client: NetClient
var player: FpsPlayer

## The zone the visuals were built for, and its holder.
var _built_zone := -1
var _built_holder := ""
var _was_running := false
## This frame's state (`_info`), for the marker and the strip.
var _now := {}
var _strip_redraw := Redraw.new()
var _warned_for := -1
var _last_active := -1
var _last_live := true
var _last_holder := "neutral"
var _pulse := 0.0
## Outline textures by zone index ([albedo, emission]); they depend only on
## the zone's size.
var _outlines := {}
var _held_outlines: Array[Decal] = []

var _walls: MeshInstance3D
var _wall_material: ShaderMaterial
var _decal: Decal
var _layer: CanvasLayer
var _marker: Control
var _strip: Control
## Zone calls ("HARDPOINT SECURED"), on the match banner.
var _call: Control
var _call_left := 0.0
var _sound: AudioStreamPlayer


func _ready() -> void:
	_wall_material = ShaderMaterial.new()
	var shader := Shader.new()
	shader.code = WALL_SHADER
	_wall_material.shader = shader
	_walls = MeshInstance3D.new()
	_walls.name = "ZoneWalls"
	_walls.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_walls.material_override = _wall_material
	add_child(_walls)
	_decal = Decal.new()
	_decal.name = "ZoneOutline"
	_decal.normal_fade = 0.35
	_decal.upper_fade = 0.05
	_decal.lower_fade = 0.05
	_decal.emission_energy = 1.6
	add_child(_decal)

	_layer = CanvasLayer.new()
	_layer.layer = 4
	add_child(_layer)
	_marker = Control.new()
	_marker.name = "ZoneMarker"
	_marker.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_marker.set_anchors_preset(Control.PRESET_FULL_RECT)
	_marker.draw.connect(_draw_markers)
	_layer.add_child(_marker)
	_strip = Control.new()
	_strip.name = "ZoneStrip"
	_strip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_strip.set_anchors_preset(Control.PRESET_FULL_RECT)
	_strip.draw.connect(_draw_strip)
	_layer.add_child(_strip)
	_call = Control.new()
	_call.name = "ZoneCall"
	_call.set_script(MatchBanner)
	_call.set_anchors_preset(Control.PRESET_FULL_RECT)
	_call.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_layer.add_child(_call)
	_sound = AudioStreamPlayer.new()
	_sound.stream = CALL_SOUND
	_sound.volume_db = -10.0
	_sound.bus = &"UI"
	add_child(_sound)
	_set_visible(false)


func _process(delta: float) -> void:
	var info := _info()
	_now = info
	var running := not info.is_empty()
	if running != _was_running:
		_was_running = running
		_set_visible(running)
		if running:
			_prepare_outlines(info.zones)
		if not running:
			_built_zone = -1
			_built_holder = ""
			_last_active = -1
			_outlines.clear()
			for held in _held_outlines:
				held.queue_free()
			_held_outlines.clear()
	if not running:
		return
	var zones: Array = info.zones
	var active: int = info.active
	var holder: String = info.holder
	if active != _built_zone:
		_build_zone(active, zones[active])
	if holder != _built_holder:
		_tint(holder)
	_announce(info)
	_pulse = maxf(_pulse - delta * 1.5, 0.0)
	_wall_material.set_shader_parameter("pulse", _pulse)
	_call_left -= delta
	_call.callout_alpha = clampf(_call_left / 0.5, 0.0, 1.0)
	if _call_left <= 0.0:
		_call.callout = ""
	_marker.queue_redraw()
	var strip := [active, holder, _hud_colour(holder), _in_zone(zones[active]), info.next]
	strip.append_array([ceili(float(info.seconds_to_move)), Marks.rows_shown(_strip)])
	_strip_redraw.when_changed(_strip, strip)


## The client's Hardpoint state, or empty when not playing Hardpoint.
func _info() -> Dictionary:
	if client == null or not is_instance_valid(client) or not client.is_joined():
		return {}
	var match_info := client.match_info()
	if match_info.mode != "hardpoint":
		return {}
	var info := client.hardpoint_info()
	var zones: Array = info.zones
	if zones.is_empty() or int(info.active) >= zones.size():
		return {}
	info["phase"] = match_info.phase
	return info


func _set_visible(on: bool) -> void:
	_walls.visible = on
	_decal.visible = on
	_layer.visible = on


static func holder_colour(holder: String) -> Color:
	match holder:
		"ally":
			return TeamColours.ally
		"enemy":
			return TeamColours.enemy
		"contested":
			return CONTESTED
	return NEUTRAL


# --- The zone in the world ----------------------------------------------------------


func _build_zone(index: int, zone: Dictionary) -> void:
	_built_zone = index
	var center: Vector3 = zone.center
	var size: Vector3 = zone.size
	var floor_y := center.y - size.y / 2.0
	_walls.mesh = _wall_mesh(center, size, floor_y)
	_pulse = 1.0

	# The outline decal covers the floor and whatever stands up to a couple of
	# metres above it, so ramps and steps inside the zone are outlined too.
	var height := minf(size.y, 3.0) + 0.6
	_decal.position = Vector3(center.x, floor_y - 0.4 + height / 2.0, center.z)
	_decal.size = Vector3(size.x, height, size.z)
	_decal.texture_albedo = _outlines[index][0]
	_decal.texture_emission = _outlines[index][1]
	_decal.albedo_mix = 0.8


## Every zone's outline, made as the match starts and held by a hidden decal
## each: the renderer packs its decal atlas again whenever a texture joins
## it, which would fall on the moment the zone moves.
func _prepare_outlines(zones: Array) -> void:
	for index in zones.size():
		_outlines[index] = _outline_textures(zones[index].size)
		var held := Decal.new()
		held.visible = false
		held.texture_albedo = _outlines[index][0]
		held.texture_emission = _outlines[index][1]
		add_child(held)
		_held_outlines.append(held)


func _tint(holder: String) -> void:
	_built_holder = holder
	var colour := holder_colour(holder)
	_wall_material.set_shader_parameter("tint", colour)
	_decal.modulate = colour
	_pulse = 1.0


## Four inward-facing strips around the zone's floor.
func _wall_mesh(center: Vector3, size: Vector3, floor_y: float) -> ArrayMesh:
	var hx := size.x / 2.0
	var hz := size.z / 2.0
	var corners := [
		Vector3(center.x - hx, floor_y, center.z - hz),
		Vector3(center.x + hx, floor_y, center.z - hz),
		Vector3(center.x + hx, floor_y, center.z + hz),
		Vector3(center.x - hx, floor_y, center.z + hz),
	]
	var tool := SurfaceTool.new()
	tool.begin(Mesh.PRIMITIVE_TRIANGLES)
	var along := 0.0
	for i in 4:
		var a: Vector3 = corners[i]
		var b: Vector3 = corners[(i + 1) % 4]
		var length := a.distance_to(b)
		var up := Vector3.UP * WALL_HEIGHT
		var quad := [
			[a, Vector2(along, 0)],
			[b, Vector2(along + length, 0)],
			[b + up, Vector2(along + length, 1)],
			[a + up, Vector2(along, 1)],
		]
		for index: int in [0, 1, 2, 0, 2, 3]:
			tool.set_uv(quad[index][1])
			tool.add_vertex(quad[index][0])
		along += length
	return tool.commit()


## A white border around a transparent middle, as wide in metres on every
## side, with a faint fill so the floor reads as inside: an albedo texture,
## and an emission texture that lights only the border (decal emission
## ignores the albedo's alpha, so it is black where the border is not).
## Drawn as nested rectangles, a pixel in at a time: filling it pixel by pixel
## held up the frame the zone moved in.
static func _outline_textures(size: Vector3) -> Array[ImageTexture]:
	var pixels_per_metre := 12.0
	var width := clampi(int(size.x * pixels_per_metre), 16, 512)
	var height := clampi(int(size.z * pixels_per_metre), 16, 512)
	var albedo := Image.create(width, height, false, Image.FORMAT_RGBA8)
	var emission := Image.create(width, height, false, Image.FORMAT_RGBA8)
	var border := 0.22
	var glow := 0.5
	for inset in range(0, (mini(width, height) + 1) / 2):
		var edge := inset / pixels_per_metre
		var alpha := 0.06
		var light := 0.0
		if edge < border:
			alpha = 0.95
			light = 1.0
		elif edge < border + glow:
			var t := (edge - border) / glow
			alpha = lerpf(0.35, 0.06, t)
			light = lerpf(0.3, 0.0, t)
		var inside := Rect2i(0, 0, width, height).grow(-inset)
		albedo.fill_rect(inside, Color(1, 1, 1, alpha))
		emission.fill_rect(inside, Color(light, light, light, 1.0))
		if edge >= border + glow:
			break
	return [ImageTexture.create_from_image(albedo), ImageTexture.create_from_image(emission)]


# --- Calls --------------------------------------------------------------------------


func _announce(info: Dictionary) -> void:
	var active: int = info.active
	var holder: String = info.holder
	var playing: bool = info.phase == "playing"
	if active != _last_active:
		if _last_active >= 0 and playing:
			_say("HARDPOINT ONLINE", NEUTRAL)
		_last_active = active
		_last_holder = holder
		_last_live = info.live
		_warned_for = -1
		return
	if info.live != _last_live:
		# The match's first zone goes live a while after the start.
		if info.live and playing:
			_say("HARDPOINT ONLINE", NEUTRAL)
		_last_live = info.live
	if holder != _last_holder:
		if playing:
			match holder:
				"ally":
					_say("WE HAVE THE HARDPOINT", TeamColours.ally, PITCH_GOOD)
				"enemy":
					_say("ENEMY HAS THE HARDPOINT", TeamColours.enemy, PITCH_BAD)
				"contested":
					_say("HARDPOINT CONTESTED", CONTESTED)
					get_tree().create_timer(REPEAT_AFTER).timeout.connect(_sound.play)
				"neutral":
					if _last_holder == "ally":
						_say("HARDPOINT LOST", TeamColours.enemy, PITCH_BAD)
		_last_holder = holder
	var left: float = info.seconds_to_move
	var warn: bool = info.live and left > 0.0 and left <= WARN_SECONDS
	if playing and warn and _warned_for != active:
		_warned_for = active
		_say("HARDPOINT MOVING IN %d" % int(ceil(left)), NEUTRAL)


func _say(text: String, colour: Color, pitch := 1.0) -> void:
	_call.callout = text
	_call.callout_colour = colour
	_call_left = CALL_SECONDS
	_pulse = 1.0
	_sound.pitch_scale = pitch
	if _sound.is_inside_tree():
		_sound.play()


# --- The marker and the strip ------------------------------------------------------


func _in_zone(zone: Dictionary) -> bool:
	if player == null or not is_instance_valid(player) or not player.is_alive():
		return false
	var d: Vector3 = (player.global_position - (zone.center as Vector3)).abs()
	var half: Vector3 = (zone.size as Vector3) / 2.0
	return d.x <= half.x and d.y <= half.y and d.z <= half.z


func _draw_markers() -> void:
	var info := _now
	if info.is_empty():
		return
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var zones: Array = info.zones
	var zone: Dictionary = zones[info.active]
	var holder: String = info.holder
	var left: float = info.seconds_to_move
	var marks: Array = []
	if info.live and left > 0.0 and left <= WARN_SECONDS and zones.size() > 1:
		marks.append(_mark(camera, zones[info.next], "NEXT", "neutral", 0.55))
	if not _in_zone(zone):
		var label := "CAPTURE" if info.live else "NEXT"
		match holder:
			"ally":
				label = "DEFEND"
			"enemy":
				label = "ATTACK"
			"contested":
				label = "CONTESTED"
		marks.append(_mark(camera, zone, label, holder, 1.0))
	var screen := get_viewport().get_visible_rect().size
	var dead := player != null and is_instance_valid(player) and not player.is_alive()
	Marks.draw_world(_marker, camera, marks, screen, camera.global_position, dead)


## The zone's hexagon fill on the HUD: the holder's colour, sand while
## unclaimed, and flashing between the sides twice a second while contested.
func _hud_colour(holder: String) -> Color:
	match holder:
		"ally":
			return TeamColours.ally
		"enemy":
			return TeamColours.enemy
		"contested":
			var flash := fmod(Time.get_ticks_msec() / 500.0, 1.0) < 0.5
			return TeamColours.ally if flash else TeamColours.enemy
	return UiTheme.NEUTRAL


## A hexagon over the zone with what to do and how far it is.
func _mark(
	camera: Camera3D, zone: Dictionary, label: String, holder: String, alpha: float
) -> Dictionary:
	var center: Vector3 = zone.center
	var size: Vector3 = zone.size
	return {
		"world": Vector3(center.x, center.y - size.y / 2.0 + 2.2, center.z),
		"fill": _hud_colour(holder),
		"glyph": "zone",
		"action": label,
		"distance": int(round(camera.global_position.distance_to(center))),
		"alpha": alpha,
	}


## Under the minimap: the zone's hexagon in the holder's colour, the time
## until it moves (yellow in the last seconds), and what is happening to it,
## on a dark plate that hugs them.
func _draw_strip() -> void:
	var info := _now
	if info.is_empty():
		return
	var zones: Array = info.zones
	var zone: Dictionary = zones[info.active]
	var holder: String = info.holder
	if not Marks.rows_shown(_strip):
		return
	var screen := get_viewport().get_visible_rect().size
	var ui := screen.y / 900.0
	_strip.draw_set_transform_matrix(Marks.row_slope(ui))
	var left: float = info.seconds_to_move
	var clock := ""
	if left >= 0.0:
		var seconds := int(ceil(left))
		clock = "%d:%02d" % [seconds / 60, seconds % 60]
	var status := ""
	if not info.live:
		status = "GOES LIVE"
	elif _in_zone(zone):
		match holder:
			"ally":
				status = "HOLDING"
			"contested":
				status = "CONTESTED"
			_:
				status = "CAPTURING"
	else:
		match holder:
			"ally":
				status = "SECURED"
			"enemy":
				status = "ENEMY HOLDS IT"
			"contested":
				status = "CONTESTED"
			_:
				status = "UNCLAIMED"
	var moving: bool = info.live and left > 0.0 and left <= WARN_SECONDS
	if moving and zones.size() > 1:
		var next: Dictionary = zones[info.next]
		status = "MOVING TO %s" % String(next.name).to_upper()
	var row_h := 26.0 * ui
	var top := 246.0 * ui
	var x := 44.0 * ui
	var clock_w := Paint.text_width(Paint.DISPLAY, clock, int(18 * ui))
	var status_w := Paint.text_width(Paint.LABEL, status, int(15 * ui), 1.0)
	var width := 34.0 * ui + clock_w + 14.0 * ui + status_w + 14.0 * ui
	Marks.row_plate(_strip, Rect2(x, top, width, row_h), x + width - 14.0 * ui, ui)
	var hex := Vector2(x + 15.0 * ui, top + row_h / 2.0)
	Marks.badge(_strip, hex, {"fill": _hud_colour(holder), "glyph": "zone"}, 11.5 * ui, ui)
	var baseline := top + row_h / 2.0 + 6.5 * ui
	Paint.text(
		_strip,
		Paint.DISPLAY,
		clock,
		Vector2(x + 34.0 * ui, baseline),
		int(18 * ui),
		UiTheme.READY if moving else UiTheme.TEXT
	)
	Paint.text(
		_strip,
		Paint.LABEL,
		status,
		Vector2(x + 48.0 * ui + clock_w, baseline - 1.0 * ui),
		int(15 * ui),
		Color(UiTheme.TEXT, 0.9),
		1.0
	)
