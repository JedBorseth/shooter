extends SceneTree
## Headless test of the match's calls (`net/match_calls.gd`): which one shows
## when several come at once, the calls worked out from the match state (the
## lead, the end in sight, the last thirty seconds, match point, the last
## player alive), and the signals sound listens to.
## godot --headless --path godot --script res://tests/match_calls_test.gd

var _failures := 0
var _calls: MatchCalls
## The signals as they came: [name, argument].
var _heard: Array = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_check_queue()
	_check_count()
	_check_score()
	_check_clock()
	_check_rounds()
	_check_result()
	_calls.free()
	print("Match calls test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)


func _fresh() -> void:
	if _calls != null:
		_calls.free()
	_calls = MatchCalls.new()
	root.add_child(_calls)
	_heard.clear()
	_calls.called.connect(func(e: StringName, side: String) -> void: _heard.append([e, side]))
	_calls.counted.connect(func(n: int) -> void: _heard.append([&"counted", n]))
	_calls.released.connect(func() -> void: _heard.append([&"released", 0]))
	_calls.concluded.connect(func(r: StringName) -> void: _heard.append([&"concluded", r]))


## A match being played, ours being team 1.
func _info(changes := {}) -> Dictionary:
	var info := {
		"mode": "hardpoint",
		"phase": "playing",
		"my_team": 1,
		"winner": -1,
		"scores": PackedInt32Array([0, 0]),
		"score_limit": 250,
		"seconds_left": 200.0,
		"alive": [4, 4],
		"players": [4, 4],
	}
	return info.merged(changes, true)


func _follow(seconds: float, info: Dictionary, round := {}, alive := true) -> void:
	for i in maxi(roundi(seconds * 10.0), 1):
		_calls.follow(0.1, info, round, alive)


func _events() -> Array:
	return _calls.made.map(func(c: Array) -> StringName: return c[0])


func _check_queue() -> void:
	_fresh()
	var playing := _info()
	_follow(0.1, playing)
	_calls.say(&"hill_captured", "HILL CAPTURED", "", "ours")
	_calls.say(&"bomb_planted", "BOMB PLANTED", "", "theirs")
	_check(
		_events() == [&"hill_captured", &"bomb_planted"],
		"a more important call cuts in at once: %s" % [_events()]
	)
	_follow(1.0, playing)
	_calls.say(&"flag_neutral", "B NEUTRAL", "", "", {"letter": "B"})
	_calls.say(&"flag_taken", "B TAKEN", "", "theirs", {"letter": "B"})
	_calls.say(&"flag_captured", "A CAPTURED", "", "ours", {"letter": "A"})
	_check(_events().size() == 2, "lesser ones wait their turn")
	_follow(6.0, playing)
	_check(
		_events().slice(2) == [&"flag_taken", &"flag_captured"],
		"newer news of a flag replaces the old, another flag's does not: %s" % [_events()]
	)
	_fresh()
	_follow(0.1, playing)
	_calls.say(&"hill_captured", "HILL CAPTURED", "", "ours")
	_calls.say(&"hill_lost", "HILL LOST", "", "theirs")
	_check(_events() == [&"hill_captured", &"hill_lost"], "the hill is not both at once")
	_fresh()
	_follow(0.1, playing)
	_calls.say(&"halftime", "HALFTIME")
	_calls.say(&"lead_taken", "LEAD TAKEN", "", "ours")
	_calls.set("_clock", float(_calls.get("_clock")) + MatchCalls.PATIENCE + 0.1)
	_follow(4.0, playing)
	_check(_events() == [&"halftime"], "a call that waited too long is dropped, not late")
	_check(_heard.size() == 1, "and each call is heard once")


func _check_count() -> void:
	_fresh()
	for left: float in [7.0, 5.0, 4.6, 4.0, 3.0, 2.0, 1.0, 0.4]:
		_follow(0.1, _info({"phase": "countdown", "seconds_left": left}))
	_follow(1.0, _info())
	_check(
		(
			_heard
			== [
				[&"counted", 5],
				[&"counted", 4],
				[&"counted", 3],
				[&"counted", 2],
				[&"counted", 1],
				[&"released", 0],
			]
		),
		"the countdown is heard number by number, then the start: %s" % [_heard]
	)
	_fresh()
	_follow(0.1, _info({"phase": "countdown", "seconds_left": 2.0}))
	_follow(0.1, _info({"phase": "lobby", "seconds_left": 0.0}))
	_check(_heard == [[&"counted", 2]], "a countdown called off starts nothing: %s" % [_heard])


func _check_score() -> void:
	_fresh()
	_follow(0.5, _info())
	_follow(0.5, _info({"scores": PackedInt32Array([0, 5])}))
	_check(_events().is_empty(), "the first points are no lead to call")
	_follow(1.0, _info({"scores": PackedInt32Array([8, 5])}))
	_check(_heard == [[&"lead_lost", "theirs"]], "falling behind is called: %s" % [_heard])
	_follow(1.0, _info({"scores": PackedInt32Array([8, 9])}))
	_check(_heard.size() == 1, "two sides trading points are not called each time")
	_follow(MatchCalls.LEAD_GAP, _info({"scores": PackedInt32Array([8, 12])}))
	_check(_heard.back() == [&"lead_taken", "ours"], "a lead that stands is: %s" % [_heard])
	_fresh()
	_follow(0.1, _info({"scores": PackedInt32Array([100, 220])}))
	_follow(1.0, _info({"scores": PackedInt32Array([100, 226])}))
	_follow(3.0, _info({"scores": PackedInt32Array([100, 230])}))
	_check(_heard == [[&"closing", "ours"]], "the end in sight is called once: %s" % [_heard])
	_check(String(_calls.made[0][2]) == "24 TO WIN", "with the points short: %s" % [_calls.made])


func _check_clock() -> void:
	_fresh()
	_follow(0.1, _info({"seconds_left": 31.0}))
	_follow(0.1, _info({"seconds_left": 29.9}))
	_follow(3.0, _info({"seconds_left": 20.0}))
	_check(_events() == [&"final_seconds"], "thirty seconds are called once: %s" % [_events()])
	_fresh()
	_follow(1.0, _info({"seconds_left": 12.0}))
	_check(_events().is_empty(), "and not to one who joins after them")


func _check_rounds() -> void:
	_fresh()
	var snd := {
		"mode": "snd", "score_limit": 6, "scores": PackedInt32Array([5, 4]), "seconds_left": 90.0
	}
	var freeze := {"phase": "freeze", "number": 10, "seconds_left": 7.0}
	var live := {"phase": "live", "number": 10, "seconds_left": 60.0}
	_follow(3.0, _info(snd), freeze)
	_check(_heard == [[&"match_point", "theirs"]], "their match point is called: %s" % [_heard])
	_follow(0.2, _info(snd), live)
	_heard.clear()
	_follow(0.2, _info(snd.merged({"alive": [2, 1]})), live)
	_check(_heard == [[&"last_alive", "ours"]], "the last of us alive is told: %s" % [_heard])
	_follow(3.0, _info(snd.merged({"alive": [1, 1]})), live)
	_check(_events().back() == &"last_enemy", "and when one enemy is left")
	_heard.clear()
	_follow(0.1, _info(snd), freeze.merged({"number": 11}, true))
	_follow(0.2, _info(snd), live)
	_follow(3.0, _info(snd.merged({"alive": [3, 1]})), live, false)
	_check(
		_heard.all(func(h: Array) -> bool: return h[0] != &"last_alive"),
		"one who is dead is not told they are the last alive: %s" % [_heard]
	)


func _check_result() -> void:
	for result: Array in [[1, &"victory"], [0, &"defeat"], [-1, &"draw"]]:
		_fresh()
		_follow(0.1, _info())
		_follow(1.0, _info({"phase": "ended", "winner": result[0]}))
		_check(_heard == [[&"concluded", result[1]]], "the end is heard once: %s" % [_heard])
	_fresh()
	_follow(1.0, _info({"phase": "ended", "winner": 1}))
	_check(_heard.is_empty(), "joining on the results is no result")


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_failures += 1
