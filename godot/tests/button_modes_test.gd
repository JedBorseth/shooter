extends SceneTree
## Headless test of the button choices in a live match: hold to sprint, hold to
## crouch, and toggle aim (rust/game/src/button_modes.rs), and of a trigger
## tapped before the weapon can fire (`CombatState::pull`). Starts a dedicated
## server process, joins it through 30 ms each way with jitter and 2% loss, and
## checks that each button does what its setting says and that none of it makes
## the server correct the player.
## Run from the repo root: godot --headless --path godot --script res://tests/button_modes_test.gd

const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")
## Seconds of wall time the server process gets to start and let us join.
const JOIN_SECONDS := 90.0

## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _failures: PackedStringArray = []
var _server_pid := -1
var _client: NetClient
var _player: FpsPlayer


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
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
	_player.set("hold_sprint", true)
	_player.set("hold_crouch", true)
	_player.set("toggle_aim", true)
	var corrections := int(_client.stats().corrections)
	await _hold_sprint()
	await _hold_crouch()
	await _toggle_aim()
	await _tap_the_trigger()
	var made := int(_client.stats().corrections) - corrections
	_check(made == 0, "the server corrects none of it, %d corrections" % made)
	_check(
		_player.global_position.distance_to(_client.stats().server_position) < 0.01,
		"client and server agree on the position"
	)
	_finish()


func _hold_sprint() -> void:
	Input.action_press("move_forward")
	Input.action_press("sprint")
	await _seconds(0.8)
	_check(_player.movement_state() == "Sprinting", "holding sprint sprints")
	Input.action_press("fire")
	await _seconds(0.25)
	_check(_player.movement_state() == "Standing", "a shot ends the sprint")
	Input.action_release("fire")
	await _seconds(0.7)
	_check(_player.movement_state() == "Sprinting", "still held, it starts again after the shot")
	Input.action_release("sprint")
	await _seconds(0.4)
	_check(_player.movement_state() == "Standing", "letting go ends it")
	Input.action_release("move_forward")
	await _turn_back()


func _hold_crouch() -> void:
	Input.action_press("crouch")
	await _seconds(1.5)
	_check(_player.movement_state() == "Crouching", "holding crouch crouches, and never goes prone")
	Input.action_release("crouch")
	await _seconds(0.6)
	_check(_player.crouch_amount() < 0.1, "letting go stands up")
	await _tap("crouch")
	await _seconds(0.8)
	_check(_player.crouch_amount() < 0.1, "a quick tap ends standing")
	# A slide out of a sprint, both buttons held, then on at a run.
	Input.action_press("move_forward")
	Input.action_press("sprint")
	await _seconds(0.8)
	Input.action_press("crouch")
	await _seconds(0.25)
	_check(_player.movement_state() == "Sliding", "crouch in a sprint slides")
	await _seconds(1.2)
	Input.action_release("crouch")
	await _seconds(0.8)
	_check(_player.movement_state() == "Sprinting", "letting go of crouch runs on")
	Input.action_release("sprint")
	Input.action_release("move_forward")
	await _turn_back()


func _toggle_aim() -> void:
	await _tap("aim")
	await _seconds(0.6)
	_check(_player.ads_amount() > 0.99, "a tap raises the sights and they stay up")
	Input.action_press("fire")
	await _seconds(0.3)
	Input.action_release("fire")
	_check(_player.ads_amount() > 0.99, "through firing too")
	await _tap("aim")
	await _seconds(0.6)
	_check(_player.ads_amount() < 0.01, "a second tap lowers them")
	await _tap("aim")
	await _seconds(0.5)
	Input.action_press("move_forward")
	Input.action_press("sprint")
	await _seconds(0.6)
	_check(_player.movement_state() == "Sprinting", "a sprint lowers them and runs")
	Input.action_release("sprint")
	Input.action_release("move_forward")
	await _seconds(0.5)
	_check(_player.ads_amount() < 0.01, "and they stay down after it")
	await _tap("aim")
	await _seconds(0.5)
	var held := _player.weapon_key()
	await _tap("weapon_2")
	await _seconds(1.0)
	_check(_player.weapon_key() != held, "the weapon changes while aimed")
	_check(_player.ads_amount() < 0.01, "and that lowers the sights")


## A trigger tapped in a sprint fires one round once the weapon is up, and one
## tapped faster than the weapon fires loses no time.
func _tap_the_trigger() -> void:
	for slot in ["weapon_1", "weapon_2"]:
		await _tap(slot)
		await _seconds(1.6)
		Input.action_press("move_forward")
		Input.action_press("sprint")
		await _seconds(0.8)
		var rounds := _player.magazine()
		await _tap("fire")
		await _seconds(0.5)
		var key := _player.weapon_key()
		var fired := rounds - _player.magazine()
		_check(fired == 1, "%s: a tap in a sprint fires once, %d rounds" % [key, fired])
		_check(_player.movement_state() == "Sprinting", "%s: and the sprint goes on" % key)
		Input.action_release("sprint")
		Input.action_release("move_forward")
		await _turn_back()


func _tap(action: String) -> void:
	Input.action_press(action)
	await _seconds(0.05)
	Input.action_release(action)


## Back the way we came, so there is room for the next run.
func _turn_back() -> void:
	_player.look_by(PI, 0.0)
	await _seconds(0.5)


func _seconds(seconds: float) -> void:
	await create_timer(seconds).timeout


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures.append(description)


func _finish() -> void:
	if _server_pid > 0:
		OS.kill(_server_pid)
	print("button modes test: %d failure(s)" % _failures.size())
	quit(1 if not _failures.is_empty() else 0)
