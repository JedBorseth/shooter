extends SceneTree
## MatchStings against a scripted match, through the real `MatchCalls`: the
## intro, the countdown's ticks, the start, calls and which of them are heard,
## halftime, the last ten seconds, the result, the report, and Search and
## Destroy's rounds.
## godot --headless --path godot --script res://tests/match_stings_test.gd


class FakeClient:
	extends Node
	var info := {
		"mode": "dom",
		"phase": "countdown",
		"period": "regulation",
		"seconds_left": 12.0,
		"winner": -1,
		"my_team": 0,
		"scores": PackedInt32Array([0, 0]),
		"score_limit": 200,
		"alive": [4, 4],
		"players": [4, 4],
	}
	var round := {"phase": "freeze", "number": 1, "winner": -1, "seconds_left": 8.0}

	func match_info() -> Dictionary:
		return info

	func round_info() -> Dictionary:
		return round


var _failures := 0
var _seen := 0
var _heard := 0
var _client := FakeClient.new()
var _calls := MatchCalls.new()
var _stings := MatchStings.new()


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.add_child(_client)
	root.add_child(_calls)
	_stings.client = _client
	root.add_child(_stings)
	await _step()
	_calls.intro_started.emit()
	_expect_cues(["intro"], "the intro")
	await _match()
	await _hill()
	await _ending()
	await _rounds()
	_files()
	print("match stings test: %d failure(s)" % _failures)
	quit(1 if _failures else 0)


func _match() -> void:
	for left: float in [6.2, 5.0, 4.4, 3.9, 3.1, 2.5, 1.7, 0.8]:
		_client.info.seconds_left = left
		await _step()
	_expect_cues(
		["count", "count", "count", "count", "count_last"], "a countdown's last five seconds"
	)
	_client.info.phase = "playing"
	_client.info.seconds_left = 600.0
	await _step()
	_expect(["match_start"], "the match going live")
	_client.info.period = "second_half"
	await _step()
	_expect(["halftime"], "halftime")


## The hill changing hands is quiet for a while after any call; news is not.
func _hill() -> void:
	_calls.clear()
	_calls.say(&"hill_captured", "HILL CAPTURED", "", "ours")
	_expect_cues(["objective_ours"], "taking the hill")
	_calls.clear()
	_calls.say(&"hill_taken", "ENEMY HAS THE HILL", "", "theirs")
	_expect_cues([], "losing it in the same breath")
	_calls.clear()
	_calls.say(&"hill_moving", "HILL MOVES IN 10")
	_expect_cues(["objective_note"], "the hill about to move")
	_stings.set("_quiet", 0.0)
	_calls.clear()
	_calls.say(&"hill_taken", "ENEMY HAS THE HILL", "", "theirs")
	_expect_cues(["objective_theirs"], "the enemy taking it later")
	_calls.clear()


func _ending() -> void:
	for left: float in [30.4, 29.5]:
		_client.info.seconds_left = left
		await _step()
	_expect(["time_warning"], "30 seconds left")
	_expect_cues([], "30 seconds left, beside its sting")
	for left: float in [10.0, 9.5, 8.7]:
		_client.info.seconds_left = left
		await _step()
	_expect_cues(["clock", "clock"], "the last ten seconds")
	for result: Array in [[0, "win"], [1, "loss"], [-1, "draw"]]:
		_client.info.phase = "playing"
		await _step()
		_client.info.phase = "ended"
		_client.info.winner = result[0]
		await _step()
		_expect([result[1]], "winner %d for team 0" % result[0])
	_seen_cues()
	_calls.report_opened.emit()
	_expect_cues(["report"], "the report opening")


func _rounds() -> void:
	_client.info.merge({"mode": "snd", "phase": "countdown", "score_limit": 6}, true)
	_client.info.seconds_left = 3.0
	await _step()
	_client.info.phase = "playing"
	await _step()
	_client.round.seconds_left = 1.0
	await _step()
	_seen_cues()
	_client.round.merge({"phase": "live", "seconds_left": 90.0}, true)
	await _step()
	_expect(["match_start"], "the first round going live")
	_client.round.merge({"phase": "over", "winner": 0}, true)
	await _step()
	_expect(["round_win"], "winning it")
	_client.round.merge({"phase": "freeze", "number": 2, "seconds_left": 2.0}, true)
	await _step()
	_client.round.merge({"phase": "live", "seconds_left": 90.0}, true)
	await _step()
	_expect(["round_start"], "the second round going live")
	_client.round.merge({"phase": "over", "winner": 1}, true)
	await _step()
	_expect(["round_loss"], "losing it")
	_expect_cues(["count"], "the freeze before it")


## Every call is heard, or has a sting of its own, and every sound is there.
func _files() -> void:
	var sounds: Array = MatchStings.CALLS.values() + MatchStings.BIG_CALLS.values()
	sounds += MatchStings.RESULTS.values()
	sounds += ["intro", "report", "count", "count_last", "clock", "match_start", "round_start"]
	sounds += ["round_win", "round_loss", "charge_planted"]
	for sound: String in sounds:
		if not ResourceLoader.exists(MatchStings.STINGS % sound):
			_check(false, "%s exists" % sound)
	for event: StringName in MatchCalls.CALLS:
		if event in [&"bomb_planted", &"bomb_defused"]:
			continue
		if not (MatchStings.CALLS.has(event) or MatchStings.BIG_CALLS.has(event)):
			_check(false, "the call %s is heard" % event)


## A frame of the match: what the client says, then the calls it makes.
func _step() -> void:
	await process_frame
	var round := _client.round if _client.info.mode == "snd" else {}
	_calls.follow(0.1, _client.info, round, true)
	await process_frame


func _seen_cues() -> Array:
	var new := _stings.cues.slice(_heard)
	_heard = _stings.cues.size()
	return Array(new)


func _expect_cues(cues: Array, what: String) -> void:
	var new := _seen_cues()
	_check(new == cues, "%s sounds %s (heard %s)" % [what, cues, new])


func _expect(stings: Array, what: String) -> void:
	var new := Array(_stings.played.slice(_seen))
	_seen = _stings.played.size()
	_check(new == stings, "%s plays %s (played %s)" % [what, stings, new])


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
