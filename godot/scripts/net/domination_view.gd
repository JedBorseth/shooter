extends Node3D
## Domination on the client, added by `Net` when joining a server. It shows
## nothing unless the server plays Domination (`NetClient.domination_info`).
##
## - In the world: each flag's circle as a line on the ground in the owner's
##   colour (white while neutral), and nothing standing up from it.
## - On screen: a lettered hexagon over each flag in its owner's colour (sand
##   while neutral; flashing between the two sides while contested) with
##   CAPTURE or DEFEND over it, its distance under it, and a ring filling round
##   it with a capture under way, held at the screen's edge when the flag is
##   off screen (the flag we stand in has none). The match bar has the three
##   flags and the capture we are in (`match_state.gd`).
## - Calls in the middle of the screen with a short sting until there is an
##   announcer: "WE TOOK B", "WE LOST B" (it went neutral), "ENEMY TOOK B",
##   and "B NEUTRALISED". The match HUD calls halftime, when the teams swap
##   sides (the second half).
##
## The server decides everything; this only draws what it says.

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const GroundMark := preload("res://scripts/net/ground_mark.gd")
const MatchState := preload("res://scripts/net/match_state.gd")
const Marks := preload("res://scripts/ui/objective_marks.gd")
const MatchBanner := preload("res://scripts/net/match_banner.gd")
const CALL_SOUND := preload("res://assets/audio/ui/hardpoint_call.ogg")
const CONTESTED := Color("ffd34d")
const NEUTRAL := UiTheme.TEXT
## How high over a flag's floor its marker floats, in metres.
const MARKER_LIFT := 2.6
const CALL_SECONDS := 2.6
var client: NetClient
var player: FpsPlayer
## Calls made, in order (tests).
var calls: PackedStringArray = []

var _was_running := false
## Each flag's line on the ground.
var _lines: Array[Decal] = []
## The flags' circles the world pieces were built for.
var _built_for: Array = []
## Owners as last seen, for the calls; empty until the first state.
var _last_owners: Array = []
var _last_swapped := false

var _layer: CanvasLayer
var _overlay: Control
var _call: Control
var _call_left := 0.0
var _sound: AudioStreamPlayer


func _ready() -> void:
	_layer = CanvasLayer.new()
	_layer.layer = 4
	add_child(_layer)
	_overlay = Control.new()
	_overlay.name = "DominationOverlay"
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	_overlay.draw.connect(_draw_overlay)
	_layer.add_child(_overlay)
	_call = Control.new()
	_call.name = "DominationCall"
	_call.set_script(MatchBanner)
	_call.set_anchors_preset(Control.PRESET_FULL_RECT)
	_call.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_layer.add_child(_call)
	_sound = AudioStreamPlayer.new()
	_sound.stream = CALL_SOUND
	_sound.volume_db = -9.0
	_sound.bus = &"UI"
	add_child(_sound)
	_set_shown(false)


func _process(delta: float) -> void:
	var info := _info()
	var running := not info.is_empty()
	if running != _was_running:
		_was_running = running
		_set_shown(running)
		if not running:
			_clear_world()
			_last_owners = []
	if not running:
		return
	# A killcam has the screen to itself.
	_layer.visible = not client.in_killcam()
	var flags: Array = info.flags
	if flags.map(func(f: Dictionary) -> Vector3: return f.center) != _built_for:
		_build_world(flags)
	for i in flags.size():
		_lines[i].modulate = flag_colour(flags[i])
	_announce(info)
	_call_left = maxf(_call_left - delta, 0.0)
	_call.callout_alpha = clampf(_call_left / 0.5, 0.0, 1.0)
	if _call_left <= 0.0:
		_call.callout = ""
	_overlay.queue_redraw()


## The client's Domination state with `phase` and `my_team` added, or empty
## when not playing Domination.
func _info() -> Dictionary:
	if client == null or not is_instance_valid(client) or not client.is_joined():
		return {}
	var match_info := client.match_info()
	if match_info.mode != "dom":
		return {}
	var info := MatchState.domination(client)
	if (info.flags as Array).is_empty():
		return {}
	info["phase"] = match_info.phase
	return info


func _set_shown(on: bool) -> void:
	_layer.visible = on
	for line in _lines:
		line.visible = on


## The colour a flag shows: its owner's, or the contest's yellow.
static func flag_colour(flag: Dictionary) -> Color:
	if flag.contested:
		return CONTESTED
	return side_colour(flag.owner)


static func side_colour(side: String) -> Color:
	match side:
		"ally":
			return TeamColours.ally
		"enemy":
			return TeamColours.enemy
	return NEUTRAL


# --- The circles in the world ---------------------------------------------------


func _clear_world() -> void:
	for line in _lines:
		line.queue_free()
	_lines.clear()
	_built_for = []


func _build_world(flags: Array) -> void:
	_clear_world()
	_built_for = flags.map(func(f: Dictionary) -> Vector3: return f.center)
	for flag: Dictionary in flags:
		var center: Vector3 = flag.center
		var radius: float = flag.radius
		# Tall enough for ramps and steps inside the circle.
		var line := GroundMark.decal(
			"FlagLine%s" % flag.name,
			Vector3(center.x, float(flag.floor), center.z),
			Vector2.ONE * radius * 2.0,
			3.0,
			GroundMark.ring(radius)
		)
		add_child(line)
		_lines.append(line)
	_set_shown(_was_running)


# --- Calls --------------------------------------------------------------------------


func _announce(info: Dictionary) -> void:
	var flags: Array = info.flags
	var owners: Array = flags.map(func(f: Dictionary) -> String: return f.owner)
	var playing: bool = info.phase == "playing"
	if _last_owners.size() == owners.size() and playing:
		for i in owners.size():
			var was: String = _last_owners[i]
			var now: String = owners[i]
			if was == now or info.swapped != _last_swapped:
				continue
			var letter: String = flags[i].name
			if now == "ally":
				_say("WE TOOK %s" % letter, "", TeamColours.ally)
			elif now == "enemy":
				_say("ENEMY TOOK %s" % letter, "", TeamColours.enemy, 0.85)
			elif was == "ally":
				_say("WE LOST %s" % letter, "", TeamColours.enemy, 0.85)
			else:
				_say("%s NEUTRALISED" % letter, "", TeamColours.ally)
	_last_owners = owners
	_last_swapped = info.swapped


func _say(text: String, sub: String, colour: Color, pitch := 1.0) -> void:
	calls.append(text)
	_call.callout = text
	_call.callout_detail = sub
	_call.callout_colour = colour
	_call_left = CALL_SECONDS
	_sound.pitch_scale = pitch
	if _sound.is_inside_tree():
		_sound.play()


# --- The overlay ----------------------------------------------------------------


func _draw_overlay() -> void:
	var info := _info()
	if info.is_empty():
		return
	var flags: Array = info.flags
	var here := MatchState.standing_in(flags, player)
	var size := _overlay.size
	var camera := get_viewport().get_camera_3d()
	if camera != null:
		var marks: Array = []
		for i in flags.size():
			if i == here:
				continue
			var flag: Dictionary = flags[i]
			var center: Vector3 = flag.center
			var world := Vector3(center.x, float(flag.floor) + MARKER_LIFT, center.z)
			var mark := MatchState.flag_marker(flag)
			mark.world = world
			mark.action = "DEFEND" if flag.owner == "ally" else "CAPTURE"
			mark.distance = int(round(_eye(camera).distance_to(world)))
			marks.append(mark)
		Marks.draw_world(
			_overlay, camera, marks, size, _eye(camera), _dead(), MatchState.aim(player)
		)


func _dead() -> bool:
	return player != null and is_instance_valid(player) and not player.is_alive()


## Where distances are measured from: the player, or the camera.
func _eye(camera: Camera3D) -> Vector3:
	if player != null and is_instance_valid(player):
		return player.global_position
	return camera.global_position
