class_name MatchStings
extends Node
## What the match says without words: the intro, the countdown's last five
## seconds, the start, every call as it lands on the screen, and the result. It
## hears them from `MatchCalls` (its signals), so a sound is always on its
## picture. Two moments have no call, and are read from the client: a Search
## and Destroy round's result, and the clock over a match's last ten seconds.
##
## The sounds are one family in one key, so they are learned like a language:
## ours climbs onto D, theirs falls away from it, a contested point rocks beside
## it (`tools/sfx/match.py`). The match HUD adds one of these.

const STINGS := "res://assets/audio/ui/%s.ogg"
## Subtitles for stings no banner already announces: [speaker, text].
const CAPTIONS := {
	"time_warning": ["Time warning", "30 seconds left"],
}
## The sound of each call, by the event's name.
const CALLS := {
	&"hill_captured": "objective_ours",
	&"hill_taken": "objective_theirs",
	&"hill_lost": "objective_lost",
	&"hill_contested": "objective_contested",
	&"hill_new": "objective_new",
	&"hill_open": "objective_new",
	&"hill_moving": "objective_note",
	&"flag_captured": "objective_ours",
	&"flag_taken": "objective_theirs",
	&"flag_lost": "objective_lost",
	&"flag_neutral": "objective_note",
	&"bomb_dropped": "objective_note",
	&"bomb_recovered": "objective_note",
	&"bomb_yours": "objective_new",
	&"lead_taken": "lead",
	&"lead_lost": "lead_lost",
	&"closing": "match_point",
	&"match_point": "match_point",
	&"last_alive": "match_point",
	&"last_enemy": "lead",
}
## The calls big enough for a sting.
const BIG_CALLS := {&"halftime": "halftime", &"final_seconds": "time_warning"}
const RESULTS := {&"victory": "win", &"defeat": "loss", &"draw": "draw"}
## The hill changing hands, and the seconds after any call in which it is shown
## but not heard: a fight flips it every couple of seconds, and the call that the
## hill is moving has to stand out.
const HOLDER_CALLS: Array[StringName] = [
	&"hill_captured", &"hill_taken", &"hill_lost", &"hill_contested"
]
const HOLDER_QUIET := 4.0
## Seconds left when the clock starts ticking.
const CLOCK_FROM := 10
## Levels (dB): the big stings, the calls, and the ticks.
const STING_DB := -6.0
const CALL_DB := -8.0
const TICK_DB := -9.0

var client: Node
## Stings played, by name, in order (tests).
var played: PackedStringArray = []
## Calls and ticks played, by name, in order (tests).
var cues: PackedStringArray = []

var _round_phase := ""
## The last whole second the clock ticked on.
var _tick := -1
## Seconds left in which the hill changing hands is not heard.
var _quiet := 0.0
var _calls: MatchCalls
var _player: AudioStreamPlayer
## Calls and ticks have voices of their own: neither cuts a sting off.
var _caller: AudioStreamPlayer
var _ticker: AudioStreamPlayer


func _ready() -> void:
	_player = _voice(STING_DB)
	_caller = _voice(CALL_DB)
	_caller.max_polyphony = 2
	_ticker = _voice(TICK_DB)


## Hears `calls` from now on.
func follow(calls: MatchCalls) -> void:
	_calls = calls
	calls.called.connect(_on_called)
	calls.counted.connect(
		func(second: int) -> void: cue(_ticker, "count_last" if second == 1 else "count")
	)
	calls.released.connect(_on_released)
	calls.concluded.connect(func(result: StringName) -> void: play(RESULTS[result]))
	calls.intro_started.connect(func() -> void: cue(_caller, "intro"))
	calls.report_opened.connect(func() -> void: cue(_caller, "report"))


## Plays a call's sound. One without a sound here has a sting of its own at that
## moment (the bomb going down, a round's result).
func _on_called(event: StringName, _side: String) -> void:
	if BIG_CALLS.has(event):
		play(BIG_CALLS[event])
		return
	if not CALLS.has(event) or (event in HOLDER_CALLS and _quiet > 0.0):
		return
	_quiet = HOLDER_QUIET
	cue(_caller, CALLS[event])


## Weapons free: a match's start, or a later round's.
func _on_released() -> void:
	var round := _round()
	play("round_start" if int(round.get("number", 1)) > 1 else "match_start")


func cue(voice: AudioStreamPlayer, sound: String) -> void:
	var path := STINGS % sound
	if not ResourceLoader.exists(path):
		return
	voice.stream = load(path)
	voice.play()
	cues.append(sound)


func _voice(level: float) -> AudioStreamPlayer:
	var player := AudioStreamPlayer.new()
	player.bus = &"UI"
	player.volume_db = level
	add_child(player)
	return player


func _process(delta: float) -> void:
	_quiet -= delta
	if _calls == null:
		var calls := MatchCalls.of(self)
		if calls != null:
			follow(calls)
	if client == null or not client.has_method("match_info"):
		return
	_follow_clock(client.match_info())
	_follow_round()


## Ticks a match's last seconds.
func _follow_clock(info: Dictionary) -> void:
	var left := -1.0
	if info.get("phase", "") == "playing" and info.get("mode", "") != "snd":
		left = info.get("seconds_left", -1.0)
	var second := ceili(left)
	if second == _tick:
		return
	_tick = second
	if second >= 1 and second <= CLOCK_FROM:
		cue(_ticker, "clock")


func _follow_round() -> void:
	var round := _round()
	var phase: String = round.get("phase", "")
	if phase == _round_phase:
		return
	if phase == "over" and _round_phase == "live":
		var ours: bool = round.get("winner", -1) == client.match_info().get("my_team", -2)
		play("round_win" if ours else "round_loss")
	_round_phase = phase


## Search and Destroy's round, or empty.
func _round() -> Dictionary:
	if client == null or not client.has_method("round_info"):
		return {}
	return client.round_info() if client.match_info().get("mode", "") == "snd" else {}


func play(sting: String) -> void:
	var path := STINGS % sting
	if not ResourceLoader.exists(path):
		return
	_player.stream = load(path)
	_player.play()
	played.append(sting)
	# A global class compiles before the autoloads exist: find Settings at run time.
	var settings := get_node_or_null(^"/root/Settings")
	if CAPTIONS.has(sting) and settings != null:
		settings.caption(CAPTIONS[sting][0], CAPTIONS[sting][1])
