extends Node3D
## Hardpoint on the client, added by `Net` when joining a server. It shows
## nothing unless the server plays Hardpoint (`NetClient.hardpoint_info`).
##
## - In the world: the live hill's edge as a line on the ground in the
##   holder's colour, and nothing standing up from it, so it never covers a
##   player, a floor, or the gun.
## - On screen: a hexagon over the live hill in the holder's colour with what
##   to do over it (CAPTURE, DEFEND, ATTACK, CONTESTED) and its distance under
##   it, held at the screen's edge when the hill is off screen, and a dim one
##   over the next hill in the last seconds before a move; and calls when a
##   hill opens, changes hands, or is about to move. The match bar has the
##   hill's holder and time (`match_state.gd`).

const Marks := preload("res://scripts/ui/objective_marks.gd")
const MatchState := preload("res://scripts/net/match_state.gd")
const GroundMark := preload("res://scripts/net/ground_mark.gd")
const CONTESTED := Color("ffd34d")
const NEUTRAL := Color("e8eef2")
const TeamColours := preload("res://scripts/ui/team_colours.gd")
const CALL_SOUND := preload("res://assets/audio/ui/hardpoint_call.ogg")
## How each call's chirp is pitched, so the news is heard without looking up:
## high for ours, low for theirs or lost, twice for contested, and plain for
## the zone moving.
const PITCH_GOOD := 1.12
const PITCH_BAD := 0.8
const REPEAT_AFTER := 0.16
## Seconds after a call in which the zone changing hands is written but not
## heard, so a fight for the hill does not chirp over itself (or over the call
## that the hill is moving, which always plays).
const HOLDER_QUIET := 4.0
## Seconds between two written calls that the hill is contested.
const CONTEST_GAP := 10.0

var client: NetClient
var player: FpsPlayer

## The zone whose line shows.
var _built_zone := -1
var _was_running := false
var _warned_for := -1
var _last_active := -1
var _last_holder := "neutral"
## Who last held it alone, or "neutral".
var _last_owner := "neutral"
## When a contest may next be written (milliseconds).
var _contest_after := 0
## Whether the hill is open, as last seen (the match's first opens a while
## after the start).
var _last_live := true

## Every hill's line on the ground, by zone; only the live one shows.
var _lines: Array[Decal] = []
var _layer: CanvasLayer
var _marker: Control
var _sound: AudioStreamPlayer
var _quiet_until := 0


func _ready() -> void:
	_layer = CanvasLayer.new()
	_layer.layer = 4
	add_child(_layer)
	_marker = Control.new()
	_marker.name = "ZoneMarker"
	_marker.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_marker.set_anchors_preset(Control.PRESET_FULL_RECT)
	_marker.draw.connect(_draw_markers)
	_layer.add_child(_marker)
	_sound = AudioStreamPlayer.new()
	_sound.stream = CALL_SOUND
	_sound.volume_db = -10.0
	_sound.bus = &"UI"
	add_child(_sound)
	_set_visible(false)


func _process(_delta: float) -> void:
	var info := _info()
	var running := not info.is_empty()
	if running != _was_running:
		_was_running = running
		_set_visible(running)
		if running:
			_build_lines(info.zones)
		else:
			_clear_lines()
			_last_active = -1
	if not running:
		return
	# A killcam, or the match's result, has the screen to itself.
	_layer.visible = not (
		client.in_killcam() or info.phase == "ended" or MatchIntro.from_front(self)
	)
	var zones: Array = info.zones
	var active: int = info.active
	var holder: String = info.holder
	if active != _built_zone:
		_built_zone = active
		for i in _lines.size():
			_lines[i].visible = i == active
	# Every frame: the colours can change mid-match (the team palettes).
	_lines[active].modulate = holder_colour(holder)
	_announce(info)
	_marker.queue_redraw()


## The client's Hardpoint state, or empty when not playing Hardpoint.
func _info() -> Dictionary:
	if client == null or not is_instance_valid(client) or not client.is_joined():
		return {}
	var match_info := client.match_info()
	if match_info.mode != "hardpoint":
		return {}
	var info := MatchState.hardpoint(client)
	var zones: Array = info.zones
	if zones.is_empty() or int(info.active) >= zones.size():
		return {}
	info["phase"] = match_info.phase
	return info


func _set_visible(on: bool) -> void:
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


## Draws every hill's line as the match starts, hidden until its turn: the
## renderer packs its decal atlas again whenever a texture joins it, which
## would fall on the moment the hill moves.
func _build_lines(zones: Array) -> void:
	_clear_lines()
	for zone: Dictionary in zones:
		var center: Vector3 = zone.center
		var size: Vector3 = zone.size
		var across := Vector2(size.x, size.z)
		var line := (
			GroundMark
			. decal(
				"HillLine",
				Vector3(center.x, center.y - size.y / 2.0, center.z),
				across,
				# Tall enough for the ramps and steps inside the hill.
				minf(size.y, 3.0) + 0.6,
				GroundMark.box(across)
			)
		)
		line.visible = false
		add_child(line, true)
		_lines.append(line)


func _clear_lines() -> void:
	for line in _lines:
		line.queue_free()
	_lines.clear()
	_built_zone = -1


# --- Calls --------------------------------------------------------------------------


func _announce(info: Dictionary) -> void:
	var active: int = info.active
	var holder: String = info.holder
	var playing: bool = info.phase == "playing"
	var live: bool = info.live
	var here := String((info.zones[active] as Dictionary).name)
	if active != _last_active:
		if _last_active >= 0 and playing:
			_say(&"hill_new", "NEW HILL", here)
		_last_active = active
		_last_holder = holder
		_last_owner = "neutral"
		_last_live = live
		_warned_for = -1
		return
	if live != _last_live:
		_last_live = live
		if live and playing:
			_say(&"hill_open", "HILL OPEN", here)
	if holder != _last_holder:
		if playing:
			_announce_holder(holder, here)
		_last_holder = holder
		if holder != "contested":
			_last_owner = holder
	var left: float = info.seconds_to_move
	if playing and MatchState.hill_moving(info) and _warned_for != active:
		_warned_for = active
		var next := String((info.zones[info.next] as Dictionary).name)
		_say(&"hill_moving", "HILL MOVES IN %d" % int(ceil(left)), "Next: %s" % next)


## The hill changing hands. A contest won by whoever held it is no news: only
## a new owner, or none, is.
func _announce_holder(holder: String, here: String) -> void:
	match holder:
		"ally" when _last_owner != "ally":
			_say(&"hill_captured", "HILL CAPTURED", here, "ours", PITCH_GOOD, true)
		"enemy" when _last_owner != "enemy":
			_say(&"hill_taken", "ENEMY HAS THE HILL", here, "theirs", PITCH_BAD, true)
		"neutral" when _last_owner == "ally":
			_say(&"hill_lost", "HILL LOST", here, "theirs", PITCH_BAD, true)
		"contested":
			# Written once in a while (the match bar flashes all through the
			# fight), and only when somebody held it.
			var now := Time.get_ticks_msec()
			if _last_owner != "neutral" and now >= _contest_after:
				_contest_after = now + int(CONTEST_GAP * 1000.0)
				_call(
					&"hill_contested",
					"HILL CONTESTED",
					"",
					"theirs" if _last_owner == "ally" else "ours"
				)
			if _chirp(1.0, true):
				get_tree().create_timer(REPEAT_AFTER).timeout.connect(_sound.play)


## Calls `event` and chirps. `holder` for the zone changing hands
## (`HOLDER_QUIET`).
func _say(
	event: StringName, text: String, detail := "", side := "", pitch := 1.0, holder := false
) -> void:
	_call(event, text, detail, side)
	_chirp(pitch, holder)


func _call(event: StringName, text: String, detail: String, side: String) -> void:
	var calls := MatchCalls.of(self)
	if calls != null:
		calls.say(event, text, detail, side, {"glyph": "zone"})


## Whether it played.
func _chirp(pitch: float, holder := false) -> bool:
	var now := Time.get_ticks_msec()
	if not _sound.is_inside_tree() or (holder and now < _quiet_until):
		return false
	_quiet_until = now + int(HOLDER_QUIET * 1000.0)
	_sound.pitch_scale = pitch
	_sound.play()
	return true


# --- The marker --------------------------------------------------------------------


func _in_zone(zone: Dictionary) -> bool:
	if player == null or not is_instance_valid(player) or not player.is_alive():
		return false
	var d: Vector3 = (player.global_position - (zone.center as Vector3)).abs()
	var half: Vector3 = (zone.size as Vector3) / 2.0
	return d.x <= half.x and d.y <= half.y and d.z <= half.z


func _draw_markers() -> void:
	var info := _info()
	if info.is_empty():
		return
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	var zones: Array = info.zones
	var zone: Dictionary = zones[info.active]
	var holder: String = info.holder
	var marks: Array = []
	if MatchState.hill_moving(info):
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
	Marks.draw_world(
		_marker, camera, marks, screen, camera.global_position, dead, MatchState.aim(player)
	)


## A hexagon over the zone with what to do and how far it is.
func _mark(
	camera: Camera3D, zone: Dictionary, label: String, holder: String, alpha: float
) -> Dictionary:
	var center: Vector3 = zone.center
	var size: Vector3 = zone.size
	return {
		"world": Vector3(center.x, center.y - size.y / 2.0 + 2.2, center.z),
		"fill": MatchState.hill_colour(holder),
		"glyph": "zone",
		"action": label,
		"distance": int(round(camera.global_position.distance_to(center))),
		"alpha": alpha,
	}
