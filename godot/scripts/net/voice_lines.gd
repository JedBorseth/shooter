class_name VoiceLines
extends Node
## Voices, on the Voice bus: battle chatter and the squad radio.
##
## Battle chatter is decided by the server (`rust/sim/src/chatter.rs`) and
## arrives as `voice_said`. A line is heard where its speaker stands, out of
## their mouth (yours from inside your head), so an enemy's callout near you
## tells you where they are, as in Call of Duty. A teammate too far away to
## hear calls the fight-changing lines over the squad radio instead: band
## limited, with the key's click and squelch before it and a walkie-talkie's
## release after it (`tools/build_voice_lines.py`).
##
## Command speaks over the radio too, to you alone: time running out, your
## team holding every flag, and a 10-kill streak.
##
## The radio carries one transmission at a time. Command cuts a teammate off;
## a teammate's call that would talk over another is dropped, as a stale
## callout is worse than none. Nothing is heard during a killcam.

const WORLD := "res://assets/audio/voice/%s.ogg"
const RADIO := "res://assets/audio/voice/radio_%s.ogg"
const BUS := &"Voice"
## Subtitles: what each line says.
const TEXT := {
	"on_me": "On me, on me!",
	"reloading": "I'm just gonna reload my gun really quick here, hold on.",
	"frag_out": "Hey, I'm just gonna throw a grenade in.",
	"flashbang_out": "Flashbang out!",
	"grenade_warning": "F***ing grenade!",
	"taking_fire": "He's on me!",
	"hit_hard": "Oh no, he cracked me!",
	"enemy_down": "I got one!",
	"time_almost_up": "Game's almost over guys, time limit's about to end.",
	"all_flags": "You're triple capping 'em, you're dominating, keep going!",
	"streak_10": "Hey soldier, you're on a 10 spree, nice work!",
}
## A teammate's lines heard over the radio when they are too far away to hear.
const RADIO_CHATTER: Array[String] = ["on_me", "taking_fire", "hit_hard", "enemy_down"]
## A teammate further than this (metres) is on the radio; nearer, in the world.
const RADIO_RANGE := 12.0
## A voice in the world: full level within `VOICE_UNIT` metres, then falling
## off by inverse distance (-6 dB per doubling), silent past `VOICE_RANGE`.
const VOICE_UNIT := 5.0
const VOICE_RANGE := 40.0
## Levels, dB: your own voice, a teammate's and an enemy's in the world, and
## the radio.
const OWN_DB := -3.0
const WORLD_DB := 2.0
const ENEMY_DB := 0.0
const RADIO_DB := -1.0
## At most this many players talk at once in the world (your own voice
## aside), and a line just heard from anyone is not heard again for
## `SAME_LINE_GAP` seconds: four soldiers in one fight call it once, not four
## times over each other. A grenade warning is always heard.
const MOST_AT_ONCE := 1
const SAME_LINE_GAP := 6.0
## Seconds of quiet the radio keeps after a teammate's transmission, and
## before the same line comes over it again from anyone.
const RADIO_GAP := 3.0
const RADIO_REPEAT := 8.0
## Seconds left when command calls time (the match stings' warning, and the
## line after its sting).
const TIME_CALL_AT := 30.0
const TIME_CALL_DELAY := 1.2
## The streak command calls.
const STREAK_CALL := 10

var client: Node
var player: Node
## Lines played, as "world:<key>", "own:<key>", or "radio:<key>" (tests).
var played: PackedStringArray = []

var _own: AudioStreamPlayer
var _radio: AudioStreamPlayer
var _voices := {}
## When each speaker's line in the world ends, and when each line was last
## heard in it (seconds, `_now`).
var _talking := {}
var _heard := {}
var _streams := {}
## The radio: whether command is on it, when it falls quiet, and when each
## line last went over it (seconds, `_now`).
var _radio_command := false
var _radio_until := -INF
var _radio_last := {}
var _now := 0.0
## Command calls waiting to go out: [key, at].
var _pending: Array = []
var _seconds_left := INF
var _all_flags := false
var _streak := 0


func _ready() -> void:
	_own = AudioStreamPlayer.new()
	_own.name = "OwnVoice"
	_own.bus = BUS
	_own.volume_db = OWN_DB
	add_child(_own)
	_radio = AudioStreamPlayer.new()
	_radio.name = "Radio"
	_radio.bus = BUS
	_radio.volume_db = RADIO_DB
	add_child(_radio)
	if client != null and client.has_signal("voice_said"):
		client.voice_said.connect(_on_said)
	if client != null and client.has_signal("domination_changed"):
		client.domination_changed.connect(_follow_flags)


func _process(delta: float) -> void:
	_now += delta
	if client == null or not client.has_method("match_info"):
		return
	var info: Dictionary = client.match_info()
	_follow_clock(info)
	_follow_streak()
	while not _pending.is_empty() and _pending[0][1] <= _now:
		var call: Array = _pending.pop_front()
		command(call[0])


## Player `by` said `key` (the server's `voice_said`).
func _on_said(by: int, key: String) -> void:
	if _in_killcam():
		return
	if by == _me():
		_play_own(key)
		return
	var speaker: Node3D = client.remote_player(by) if client.has_method("remote_player") else null
	if speaker == null or not is_instance_valid(speaker):
		return
	var ally := _team_of(by) == _my_team()
	var far := _distance_to(speaker) > RADIO_RANGE
	if ally and far:
		if key in RADIO_CHATTER:
			_transmit(key, false, by)
		return
	_play_world(by, speaker, key, WORLD_DB if ally else ENEMY_DB)


## Command speaks: over the radio, cutting off a teammate.
func command(key: String) -> void:
	if _in_killcam():
		return
	_transmit(key, true, -1)


func _play_own(key: String) -> void:
	var stream := _stream(WORLD % key)
	if stream == null:
		return
	_own.stream = stream
	_own.play()
	played.append("own:" + key)
	_caption(_name_of(_me()), key)


func _play_world(by: int, speaker: Node3D, key: String, volume_db: float) -> void:
	var stream := _stream(WORLD % key)
	if stream == null:
		return
	if key != "grenade_warning":
		if _now < float(_heard.get(key, -INF)) + SAME_LINE_GAP:
			return
		var talking := 0
		for other: int in _talking:
			talking += 1 if other != by and _now < float(_talking[other]) else 0
		if talking >= MOST_AT_ONCE:
			return
	_heard[key] = _now
	_talking[by] = _now + stream.get_length()
	var voice: AudioStreamPlayer3D = _voices.get(by)
	if voice == null or not is_instance_valid(voice) or voice.get_parent() != speaker:
		voice = AudioStreamPlayer3D.new()
		voice.name = "Voice"
		voice.bus = BUS
		voice.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
		voice.unit_size = VOICE_UNIT
		voice.max_distance = VOICE_RANGE
		# From the mouth.
		voice.position = Vector3.UP * 1.6
		speaker.add_child(voice)
		_voices[by] = voice
	voice.volume_db = volume_db
	# One line at a time from one mouth: a new one cuts the last off.
	voice.stream = stream
	voice.play()
	played.append("world:" + key)
	_caption(_name_of(by), key)


## Puts `key` on the radio. Command (`command`) cuts a teammate off and waits
## for other command; a teammate's call is dropped if the radio is busy or
## the same call just went over it.
func _transmit(key: String, from_command: bool, by: int) -> void:
	var stream := _stream(RADIO % key)
	if stream == null:
		return
	if _now < _radio_until:
		if not from_command or _radio_command:
			if from_command:
				_wait(key, _radio_until - _now + 0.3)
			return
	elif not from_command:
		if _now < _radio_until + RADIO_GAP:
			return
		if _now < float(_radio_last.get(key, -INF)) + RADIO_REPEAT:
			return
	_radio.stream = stream
	_radio.play()
	# Timed by the recording, not the player, so it holds with any audio driver.
	_radio_until = _now + stream.get_length()
	_radio_command = from_command
	_radio_last[key] = _now
	played.append("radio:" + key)
	_caption("Command" if from_command else _name_of(by), key)


## Command calls time when the match itself is nearly over: Hardpoint's
## clock, or Domination's second half (its first ends in halftime, not the
## match). Search and Destroy's clock is a round's.
func _follow_clock(info: Dictionary) -> void:
	if info.get("phase", "") != "playing":
		_seconds_left = INF
		return
	var left: float = info.get("seconds_left", INF)
	var mode: String = info.get("mode", "")
	var final_period: bool = mode != "dom" or info.get("period", "") == "second_half"
	if mode != "snd" and final_period and _seconds_left > TIME_CALL_AT and left <= TIME_CALL_AT:
		_wait("time_almost_up", TIME_CALL_DELAY)
	_seconds_left = left


## Command cheers your team onto every flag (Domination), once each time.
func _follow_flags() -> void:
	if not client.has_method("domination_info"):
		return
	var flags: Array = client.domination_info().get("flags", [])
	var all := flags.size() >= 3
	for flag: Dictionary in flags:
		all = all and flag.get("owner", "") == "ally"
	var phase: String = client.match_info().get("phase", "")
	if all and not _all_flags and phase == "playing":
		command("all_flags")
	_all_flags = all


## Command calls your 10-kill streak.
func _follow_streak() -> void:
	if player == null or not is_instance_valid(player) or not player.has_method("kill_streak"):
		return
	var streak: int = player.kill_streak()
	if _streak < STREAK_CALL and streak >= STREAK_CALL:
		command("streak_10")
	_streak = streak


## Command calls `key` in `seconds`.
func _wait(key: String, seconds: float) -> void:
	_pending.append([key, _now + seconds])
	_pending.sort_custom(func(a: Array, b: Array) -> bool: return a[1] < b[1])


func _stream(path: String) -> AudioStream:
	if not _streams.has(path):
		_streams[path] = load(path) if ResourceLoader.exists(path) else null
	return _streams[path]


func _caption(speaker: String, key: String) -> void:
	# A global class compiles before the autoloads exist: find Settings at run time.
	var settings := get_node_or_null(^"/root/Settings")
	if settings != null and TEXT.has(key):
		settings.caption(speaker, TEXT[key])


func _distance_to(node: Node3D) -> float:
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return INF
	return camera.global_position.distance_to(node.global_position)


func _in_killcam() -> bool:
	return client != null and client.has_method("in_killcam") and client.in_killcam()


func _me() -> int:
	return client.player_id() if client.has_method("player_id") else -1


func _team_of(id: int) -> int:
	return client.team_of(id) if client.has_method("team_of") else -1


func _my_team() -> int:
	return _team_of(_me())


func _name_of(id: int) -> String:
	return String(client.name_of(id)) if client.has_method("name_of") else ""
