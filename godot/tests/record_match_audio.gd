extends SceneTree
## Records what a player hears in a real match: starts a dedicated server with
## bots, joins it, runs toward the fight (the nearest enemy, or the live zone),
## fires at who it meets, and writes one WAV per bus and the final mix, with
## a log of how many sounds were playing at once and `events.csv`: when each
## sound began (seconds into the WAVs), its bus, file, level, and distance.
##
##   godot --headless --path godot --script res://tests/record_match_audio.gd -- \
##       --out DIR [--mode hardpoint] [--bots 7] [--seconds 90]
##
## `tools/audio_bench.py match DIR` turns the recording into numbers.

const Stems := preload("res://tests/audio_stems.gd")

var _options := {"map": "breakwater", "mode": "hardpoint", "bots": "7", "seconds": "90", "out": ""}
var _port := 32000 + OS.get_process_id() % 20000
var _server_pid := -1
var _client: NetClient
var _player: FpsPlayer
var _yaw := 0.0
var _turn_left := 0.0
var _stuck := 0.0
var _players := {}
var _events: PackedStringArray = ["second,bus,sound,db,distance"]


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	for i in args.size() - 1:
		var key := args[i].trim_prefix("--")
		if _options.has(key):
			_options[key] = args[i + 1]
	var out := String(_options.out)
	DirAccess.make_dir_recursive_absolute(out)
	root.get_node("Settings").path = "user://record_match_settings.cfg"
	Engine.max_fps = 120
	_server_pid = OS.create_process(OS.get_executable_path(), _server_args())
	var net := root.get_node("Net")
	net.join("127.0.0.1:%d" % _port, {"map": _options.map, "name": "Recorder"})
	var until := Time.get_ticks_msec() + 120000
	while Time.get_ticks_msec() < until:
		_client = net.client()
		if _client != null and _client.is_joined() and _client.match_info().phase == "playing":
			break
		await process_frame
	if _client == null or not _client.is_joined():
		push_error("record match: could not join the server")
		_finish(1)
		return
	var hud := current_scene.get_node_or_null("TdmHud")
	if hud != null and hud.has_method("_set_menu_open"):
		hud.call("_set_menu_open", false)
	_player = get_first_node_in_group(&"players") as FpsPlayer
	var stems := Stems.new()
	await _seconds(3.0)
	stems.start()
	node_added.connect(_watch)
	for node in root.find_children("*", "", true, false):
		_watch(node)
	var most := {}
	var busiest := 0
	var end := Time.get_ticks_msec() + int(float(_options.seconds) * 1000)
	while Time.get_ticks_msec() < end:
		_drive(root.get_process_delta_time())
		busiest = maxi(busiest, _count_playing(most, stems.recorded()))
		await process_frame
	stems.save(out.path_join("match"))
	var file := FileAccess.open(out.path_join("levels.json"), FileAccess.WRITE)
	file.store_string(JSON.stringify(stems.levels()))
	file.close()
	file = FileAccess.open(out.path_join("events.csv"), FileAccess.WRITE)
	file.store_string("\n".join(_events) + "\n")
	file.close()
	print("most players sounding at once: %d" % busiest)
	var names := most.keys()
	names.sort_custom(func(a, b): return most[a] > most[b])
	for name: String in names:
		print("  %-40s %d" % [name, most[name]])
	print("scene: %s" % JSON.stringify(_client.match_info()))
	_finish(0)


## Runs toward the nearest living enemy, sliding along walls, and fires at
## anyone in sight within 40 m.
func _drive(dt: float) -> void:
	if not _player.is_alive():
		Input.action_release("fire")
		return
	var eye := _player.global_position + Vector3.UP * 1.6
	var goal := Vector3.INF
	for id in _client.remote_ids():
		var other := _client.remote_player(id)
		if other == null or other.get_meta("friendly", false) or not other.visible:
			continue
		if other.global_position.distance_to(eye) < goal.distance_to(eye):
			goal = other.global_position
	var seen := false
	if goal != Vector3.INF:
		var query := PhysicsRayQueryParameters3D.create(eye, goal + Vector3.UP * 1.3, 1)
		seen = (
			goal.distance_to(eye) < 40.0
			and current_scene.get_world_3d().direct_space_state.intersect_ray(query).is_empty()
		)
		var to := goal - eye
		if _turn_left <= 0.0:
			_yaw = atan2(-to.x, -to.z)
	_turn_left -= dt
	_stuck = _stuck + dt if _player.horizontal_speed() < 1.0 else 0.0
	if _stuck > 0.4:
		_yaw += [1.2, -1.2, 2.4][randi() % 3]
		_turn_left = randf_range(0.6, 1.8)
		_stuck = 0.0
		Input.action_press("jump")
	else:
		Input.action_release("jump")
	_player.set_look(_yaw, 0.0)
	Input.action_press("move_forward")
	for action: String in ["fire", "sprint"]:
		if (action == "fire") == seen:
			Input.action_press(action)
		else:
			Input.action_release(action)


func _watch(node: Node) -> void:
	if node is AudioStreamPlayer or node is AudioStreamPlayer3D:
		_players[node] = -1.0


## Counts the sounds playing, and logs those that began since the last frame,
## `second` into the recording.
func _count_playing(most: Dictionary, second: float) -> int:
	var total := 0
	var by_name := {}
	var gone := []
	for node: Variant in _players:
		if not is_instance_valid(node):
			gone.append(node)
			continue
		var at: float = node.get_playback_position() if node.playing else -1.0
		if at >= 0.0:
			total += 1
			by_name[String(node.name)] = by_name.get(String(node.name), 0) + 1
			# The position can step back a mix's length without starting again.
			if _players[node] < 0.0 or at < _players[node] - 0.12:
				_events.append(_event(node, second - at))
		_players[node] = at
	for node: Variant in gone:
		_players.erase(node)
	for name: String in by_name:
		most[name] = maxi(most.get(name, 0), by_name[name])
	return total


func _event(player: Node, second: float) -> String:
	var stream: AudioStream = player.get("stream")
	if stream is AudioStreamRandomizer and stream.streams_count > 0:
		stream = stream.get_stream(0)
	var path := stream.resource_path if stream != null else ""
	var away := 0.0
	if player is AudioStreamPlayer3D:
		away = player.global_position.distance_to(_player.global_position)
	return (
		"%.3f,%s,%s,%.1f,%.1f"
		% [
			second,
			player.get("bus"),
			path.trim_prefix("res://assets/audio/") if path != "" else String(player.name),
			player.get("volume_db"),
			away,
		]
	)


func _server_args() -> PackedStringArray:
	var line := (
		"--headless --path %s -- --server --port %d --query-port -1 --map %s --mode %s --bots %s"
		+ " --bot-skill hard --time-limit 30 --auto-start"
	)
	var values := [
		ProjectSettings.globalize_path("res://"),
		_port,
		_options.map,
		_options.mode,
		_options.bots,
	]
	return PackedStringArray((line % values).split(" "))


func _finish(code: int) -> void:
	if _server_pid > 0:
		OS.kill(_server_pid)
	quit(code)


func _seconds(seconds: float) -> void:
	var until := Time.get_ticks_msec() + int(seconds * 1000)
	while Time.get_ticks_msec() < until:
		await process_frame
