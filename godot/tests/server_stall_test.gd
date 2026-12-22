extends SceneTree
## Headless test of what a hiccup costs (docs/netcode.md, "Stalls"): starts a
## dedicated server process, joins it through 30 ms each way with jitter and
## 2% loss, freezes the server for 0.2, 0.6 and 2 seconds while the player
## keeps walking, and checks after each that
##
## - the inputs waiting on the server drain back to where they were within two
##   seconds, instead of making every later shot arrive late;
## - the player is not pulled back: every input the client played is run;
## - ENet, which takes the freeze for a congested network, drops nothing of
##   what it is asked to send.
##
## A client that freezes instead must recover the same way, and a network that
## drops everything for a moment must not leave the other players drawn further
## in the past than the server rewinds.
## Freezing a process takes `kill`, so Windows skips the test.
## Run from the repo root: godot --headless --path godot --script res://tests/server_stall_test.gd

const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")
## Seconds of wall time the server process gets to start and let us join.
const JOIN_SECONDS := 90.0
## Seconds the queue gets to drain, and how far above its usual depth it may
## then be.
const DRAIN_SECONDS := 2.0
const DRAIN_SLACK := 6
## The furthest in the past other players may be drawn (ms, `MAX_DELAY`), and
## the furthest two seconds after an outage on this link.
const LONGEST_VIEW_DELAY := 121.0
const SETTLED_VIEW_DELAY := 100.0

## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _failures: PackedStringArray = []
var _server_pid := -1
var _client: NetClient
var _player: FpsPlayer


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if OS.get_name() == "Windows":
		print("server stall test: skipped, no way to freeze a process here")
		quit(0)
		return
	var args := PackedStringArray(
		["--headless", "--path", ProjectSettings.globalize_path("res://")]
	)
	args.append_array(["--", "--server", "--map", "arena", "--port", str(_port)])
	args.append_array(["--query-port", "-1", "--auto-start"])
	_server_pid = OS.create_process(OS.get_executable_path(), args)
	var main: Node = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	root.add_child(main)
	for node_name in ["Targets", "Sentry"]:
		main.get_node(node_name).free()
	_player = main.get_node("Player") as FpsPlayer
	_client = NetClient.new()
	_client.address = "127.0.0.1"
	_client.port = _port
	_client.player_path = _player.get_path()
	_client.remote_player_scene = REMOTE_PLAYER_SCENE
	_client.player_name = "Tester"
	_client.latency_ms = 30.0
	_client.jitter_ms = 5.0
	_client.loss_percent = 2.0
	main.add_child(_client)
	var deadline := Time.get_ticks_msec() + int(JOIN_SECONDS * 1000.0)
	while Time.get_ticks_msec() < deadline:
		if _client.is_joined() and _client.match_info().phase == "playing":
			break
		await physics_frame
	_check(_client.is_joined(), "client joins the server")
	if not _client.is_joined():
		_finish()
		return
	await _seconds(2.0)
	var usual := await _standing(1.0)
	print("server stall: %d inputs on their way normally" % usual)
	for stall: float in [0.2, 0.6, 2.0]:
		await _stall(stall, usual)
	# This game freezes: the engine plays a few of the missed ticks and drops
	# the rest, so there is nothing to drain.
	OS.delay_msec(600)
	await _seconds(DRAIN_SECONDS)
	var after := await _standing(0.5)
	_check(after <= usual + DRAIN_SLACK, "a frozen game leaves no backlog, %d inputs" % after)
	await _long_freeze()
	for outage: float in [0.2, 0.4, 1.0]:
		await _outage(outage)
	_finish()


## The network drops every packet for `seconds`.
func _outage(seconds: float) -> void:
	var loss := _client.loss_percent
	_client.loss_percent = 100.0
	await _seconds(seconds)
	_client.loss_percent = loss
	var longest := 0.0
	var settled := INF
	var from := Time.get_ticks_msec()
	while Time.get_ticks_msec() - from < 2500:
		await physics_frame
		var delay := float(_client.stats().interp_delay_ms)
		longest = maxf(longest, delay)
		if Time.get_ticks_msec() - from > 2000:
			settled = minf(settled, delay)
	print(
		"server stall: %.1f s outage, view delay %.0f, then %.0f ms" % [seconds, longest, settled]
	)
	_check(
		longest < LONGEST_VIEW_DELAY,
		"%.1f s outage: others stay inside the rewind, %.0f ms back" % [seconds, longest]
	)
	_check(
		settled < SETTLED_VIEW_DELAY,
		"%.1f s outage: and are back within two seconds, %.0f ms back" % [seconds, settled]
	)


## This game freezes for longer than the second of snapshots both ends keep,
## then gets all it missed at once and, through the jitter, out of order. Some
## build on a snapshot that is gone by then, but never one that is news: it
## is back in step within a round trip or so.
func _long_freeze() -> void:
	Input.action_press("move_forward")
	await _seconds(0.3)
	var corrections := int(_client.stats().corrections)
	OS.delay_msec(3000)
	var thawed := Time.get_ticks_msec()
	Input.action_release("move_forward")
	while Time.get_ticks_msec() - thawed < 5000:
		await physics_frame
		var now := _client.stats()
		if _player.global_position.distance_to(now.server_position) < 0.01:
			break
	var took := Time.get_ticks_msec() - thawed
	var stats := _client.stats()
	print(
		(
			"server stall: 3 s frozen, in step after %d ms, %d late snapshots, %d corrections"
			% [took, stats.late_snapshots, int(stats.corrections) - corrections]
		)
	)
	_check(took < 1000, "a game frozen for 3 s is back in step at once, %d ms" % took)
	_check(int(stats.decode_errors) == 0, "every snapshot that is news decodes")


func _stall(seconds: float, usual: int) -> void:
	var from := _player.global_position
	var corrections := int(_client.stats().corrections)
	Input.action_press("move_forward")
	await _seconds(0.3)
	OS.execute("kill", ["-STOP", str(_server_pid)])
	await _seconds(seconds)
	OS.execute("kill", ["-CONT", str(_server_pid)])
	await _seconds(0.05)
	var peak := int(_client.stats().pending_inputs)
	var share := float(_client.stats().send_share)
	Input.action_release("move_forward")
	await _seconds(DRAIN_SECONDS - 0.05)
	var after := await _standing(0.5)
	var stats := _client.stats()
	print("server stall: %.1f s, %d inputs waiting, then %d" % [seconds, peak, after])
	_check(
		after <= usual + DRAIN_SLACK,
		"%.1f s: the backlog is gone within two seconds, %d inputs" % [seconds, after]
	)
	_check(
		_player.global_position.distance_to(from) > 1.0,
		"%.1f s: the player keeps walking" % seconds
	)
	share = minf(share, float(stats.send_share))
	_check(share == 1.0, "%.1f s: every input packet is sent, %.2f of them" % [seconds, share])
	var made := int(stats.corrections) - corrections
	_check(made == 0, "%.1f s: nothing pulls the player back, %d corrections" % [seconds, made])
	_check(
		_player.global_position.distance_to(stats.server_position) < 0.01,
		"%.1f s: client and server agree on the position" % seconds
	)
	# Back again, so there is room for the next walk.
	_player.look_by(PI, 0.0)
	await _seconds(0.2)


## The fewest inputs unacknowledged at any tick for `seconds`: the backlog
## that stands, whatever hitches a busy machine adds on top.
func _standing(seconds: float) -> int:
	var fewest := 9999
	var until := Time.get_ticks_msec() + int(seconds * 1000.0)
	while Time.get_ticks_msec() < until:
		await physics_frame
		fewest = mini(fewest, int(_client.stats().get("pending_inputs", 0)))
	return fewest


func _seconds(seconds: float) -> void:
	await create_timer(seconds).timeout


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures.append(description)


func _finish() -> void:
	if _server_pid > 0:
		OS.kill(_server_pid)
	print("server stall test: %d failure(s)" % _failures.size())
	quit(1 if not _failures.is_empty() else 0)
