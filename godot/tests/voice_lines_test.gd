extends SceneTree
## VoiceLines against a scripted client: your own callouts from inside your
## head, a near teammate's and an enemy's from where they stand, a far
## teammate's fight calls over the radio (and nothing else of theirs), one
## transmission at a time with command cutting in, command calling time only
## when the match itself is ending, every flag, and a 10-kill streak, nothing
## during a killcam, and every line's recordings in place.
## godot --headless --path godot --script res://tests/voice_lines_test.gd


class FakeClient:
	extends Node
	signal voice_said(by: int, line: String)
	signal domination_changed

	var info := {
		"mode": "dom",
		"phase": "playing",
		"period": "regulation",
		"seconds_left": 120.0,
		"my_team": 0,
	}
	var flags: Array = []
	var killcam := false
	var remotes := {}
	var teams := {1: 0, 2: 0, 3: 0, 200: 1, 201: 1}

	func match_info() -> Dictionary:
		return info

	func domination_info() -> Dictionary:
		return {"flags": flags}

	func player_id() -> int:
		return 1

	func team_of(id: int) -> int:
		return teams.get(id, -1)

	func name_of(id: int) -> String:
		return "player %d" % id

	func remote_player(id: int) -> Node3D:
		return remotes.get(id)

	func in_killcam() -> bool:
		return killcam


class FakePlayer:
	extends Node
	var streak := 0

	func kill_streak() -> int:
		return streak


var _failures := 0
var _seen := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_check_files()

	var camera := Camera3D.new()
	root.add_child(camera)
	camera.make_current()
	var client := FakeClient.new()
	root.add_child(client)
	# A teammate beside us, a teammate across the map, an enemy close by.
	for id: int in [2, 3, 200, 201]:
		var body := Node3D.new()
		root.add_child(body)
		client.remotes[id] = body
	client.remotes[2].position = Vector3(4, 0, 0)
	client.remotes[3].position = Vector3(60, 0, 0)
	client.remotes[200].position = Vector3(0, 0, -12)
	client.remotes[201].position = Vector3(0, 0, 8)
	var player := FakePlayer.new()
	root.add_child(player)
	var voices := VoiceLines.new()
	voices.client = client
	voices.player = player
	root.add_child(voices)
	await _frames(2)

	client.voice_said.emit(1, "reloading")
	_expect(voices, ["own:reloading"], "our own reload is heard from inside")
	client.voice_said.emit(2, "frag_out")
	_expect(voices, ["world:frag_out"], "a teammate beside us is heard where they stand")
	var mouth: AudioStreamPlayer3D = client.remotes[2].get_node_or_null("Voice")
	_check(mouth != null and mouth.bus == VoiceLines.BUS, "from their mouth, on the Voice bus")
	client.voice_said.emit(200, "enemy_down")
	_expect(voices, [], "one other voice at a time: a second is not heard")
	client.voice_said.emit(201, "grenade_warning")
	_expect(voices, ["world:grenade_warning"], "but a grenade warning always is")
	await _wait(voices, 2.5)
	client.voice_said.emit(200, "enemy_down")
	_expect(voices, ["world:enemy_down"], "an enemy near us is heard where they stand")
	await _wait(voices, 1.0)
	client.voice_said.emit(2, "enemy_down")
	_expect(voices, [], "a line just heard is not heard again")
	client.voice_said.emit(2, "on_me")
	_expect(voices, ["world:on_me"], "another line is")
	client.voice_said.emit(3, "reloading")
	_expect(voices, [], "a far teammate's reload is not radioed")
	client.voice_said.emit(3, "taking_fire")
	_expect(voices, ["radio:taking_fire"], "a far teammate's fight call comes over the radio")
	client.voice_said.emit(3, "enemy_down")
	_expect(voices, [], "a call that would talk over the radio is dropped")

	# Command: time in Domination's first half is halftime, not the end.
	client.info.seconds_left = 29.0
	await _wait(voices, VoiceLines.TIME_CALL_DELAY + 0.2)
	_expect(voices, [], "no time call at the end of the first half")
	client.info.seconds_left = 120.0
	client.info.period = "second_half"
	await _frames(2)
	client.info.seconds_left = 29.0
	await _wait(voices, VoiceLines.TIME_CALL_DELAY + 0.2)
	_expect(voices, ["radio:time_almost_up"], "command calls time in the second half")
	# Command waits for command: the next call comes once this one is done.
	client.flags = [{"owner": "ally"}, {"owner": "ally"}, {"owner": "ally"}]
	client.domination_changed.emit()
	_expect(voices, [], "command does not talk over command")
	await _wait(voices, 5.0)
	_expect(voices, ["radio:all_flags"], "it goes out once the radio is clear")
	await _wait(voices, 6.0)

	client.flags[2] = {"owner": "enemy"}
	client.domination_changed.emit()
	_expect(voices, [], "two flags are not all of them")
	client.flags[2] = {"owner": "ally"}
	client.domination_changed.emit()
	client.domination_changed.emit()
	_expect(voices, ["radio:all_flags"], "every flag again is called again, once")
	await _wait(voices, 6.0)

	player.streak = 9
	await _frames(2)
	player.streak = 10
	await _frames(2)
	_expect(voices, ["radio:streak_10"], "a 10-kill streak is called")

	client.killcam = true
	client.voice_said.emit(2, "on_me")
	client.voice_said.emit(1, "hit_hard")
	_expect(voices, [], "nothing during a killcam")

	print("voice lines test: %d failure(s)" % _failures)
	quit(1 if _failures else 0)


## Every line the server can say has its dry recording, and the radio one
## when a teammate radios it; command's lines have their radio recording.
func _check_files() -> void:
	for key: String in VoiceLines.TEXT:
		var radio_only := key in ["time_almost_up", "all_flags", "streak_10"]
		if not radio_only:
			_check(ResourceLoader.exists(VoiceLines.WORLD % key), "%s is recorded" % key)
		if radio_only or key in VoiceLines.RADIO_CHATTER:
			_check(ResourceLoader.exists(VoiceLines.RADIO % key), "%s has a radio take" % key)
	_check(
		ResourceLoader.exists("res://assets/audio/voice/jump_effort.ogg"),
		"the jump's effort is recorded"
	)


func _frames(count: int) -> void:
	for i in count:
		await process_frame


## Waits until `seconds` have passed on the voices' own clock.
func _wait(voices: VoiceLines, seconds: float) -> void:
	var end: float = voices._now + seconds
	while voices._now < end:
		await process_frame


func _expect(voices: VoiceLines, lines: Array, what: String) -> void:
	var new := voices.played.slice(_seen)
	_seen = voices.played.size()
	_check(Array(new) == lines, "%s (played %s)" % [what, new])


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
