extends SceneTree
## MatchStings against a scripted client: the match start, halftime and
## overtime (each with its own sting, or a stand-in until it exists), the
## result, and the next match's start.
## godot --headless --path godot --script res://tests/match_stings_test.gd


class FakeClient:
	extends Node
	var info := {
		"mode": "dom",
		"phase": "countdown",
		"period": "regulation",
		"seconds_left": 600.0,
		"winner": -1,
		"my_team": 0,
	}

	func match_info() -> Dictionary:
		return info


var _failures := 0
var _seen := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var client := FakeClient.new()
	root.add_child(client)
	var stings := MatchStings.new()
	stings.client = client
	root.add_child(stings)
	await _frames()

	client.info.phase = "playing"
	await _frames()
	_expect(stings, "match_start", "the match going live")

	client.info.period = "second_half"
	await _frames()
	_expect(stings, _or("halftime", "round_start"), "halftime")
	client.info.period = "overtime"
	await _frames()
	_expect(stings, _or("overtime", "time_warning"), "overtime")

	client.info.phase = "ended"
	client.info.winner = 0
	await _frames()
	_expect(stings, "win", "winning")
	client.info.phase = "countdown"
	await _frames()
	client.info.phase = "playing"
	client.info.period = "regulation"
	await _frames()
	_expect(stings, "match_start", "the next match going live")

	print("match stings test: %d failure(s)" % _failures)
	quit(1 if _failures else 0)


func _frames() -> void:
	for i in 2:
		await process_frame


func _or(sting: String, stand_in: String) -> String:
	return sting if ResourceLoader.exists(MatchStings.STINGS % sting) else stand_in


func _expect(stings: MatchStings, sting: String, what: String) -> void:
	var new := stings.played.slice(_seen)
	_seen = stings.played.size()
	_check(new.size() == 1 and new[0] == sting, "%s plays %s (played %s)" % [what, sting, new])


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
