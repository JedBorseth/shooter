extends SceneTree
## Headless killcam test: starts a dedicated server process with one bot at
## hard skill, joins it, and faces the bot until it kills us. The first death
## plays no killcam (ranked play has none): we respawn on the mode's delay.
## The kill that ends the match replays for everyone as the final killcam,
## from the bot's eyes (the camera at its eye, its live body hidden, a card
## naming it and the side that won), and everything the replay drew is gone
## afterwards, the guns its bodies dropped included.
## Run from the repo root: godot --headless --path godot --script res://tests/killcam_test.gd

const REMOTE_PLAYER_SCENE := preload("res://scenes/remote_player.tscn")
## Seconds of wall time the server process gets to start and let us join.
const JOIN_SECONDS := 90.0
## Seconds to wait for the bot to kill us.
const DEATH_WAIT := 70
## Seconds of wall time the whole test may take, under the CI's 300 s limit:
## past it the test fails and says so rather than being killed.
const WHOLE_TEST := 260.0
## Seconds unfound before we draw the bot with shots (`_wait_for_death`).
const LURE_AFTER := 8

## A port per process, so test runs in parallel on one machine don't meet.
var _port := 30000 + OS.get_process_id() % 20000
var _failures: PackedStringArray = []
var _server_pid := -1


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_watch_the_clock()
	var snd := OS.get_cmdline_user_args().has("--snd")
	var args := PackedStringArray(
		[
			"--headless",
			"--path",
			ProjectSettings.globalize_path("res://"),
			"--",
			"--server",
			"--map",
			"arena",
			"--port",
			str(_port),
			"--query-port",
			"-1",
			"--bots",
			"1",
			"--bot-skill",
			"hard",
			"--auto-start",
			# The bot's second kill ends the match: the final killcam.
			"--score-limit",
			"2",
		]
	)
	if snd:
		# The bot wiping out our one-player team wins it the round, and the
		# round winning kill replays for everyone. Enough rounds that the
		# match goes on after it, even if the bot won one while we loaded.
		args.append_array(["--mode", "snd", "--rounds", "6"])
	else:
		args.append_array(["--mode", "tdm"])
	_server_pid = OS.create_process(OS.get_executable_path(), args)
	_check(_server_pid > 0, "server process starts")
	if _server_pid <= 0:
		_finish()
		return

	var main: Node = (load("res://scenes/main.tscn") as PackedScene).instantiate()
	root.add_child(main)
	for node_name in ["Targets", "Sentry"]:
		main.get_node(node_name).free()
	var player := main.get_node("Player") as FpsPlayer
	var client := NetClient.new()
	client.address = "127.0.0.1"
	client.port = _port
	client.player_path = player.get_path()
	client.remote_player_scene = REMOTE_PLAYER_SCENE
	client.player_name = "Tester"
	main.add_child(client)
	# The overlay, as the game's net bootstrap adds it.
	var hud := CanvasLayer.new()
	hud.set_script(load("res://scripts/net/killcam_hud.gd"))
	hud.set("client", client)
	hud.set("player", player)
	main.add_child(hud)

	await _wait_until(
		func() -> bool: return client.is_joined() and client.stats().snapshots > 30, JOIN_SECONDS
	)
	_check(client.is_joined(), "client joins the server")
	if not client.is_joined():
		_finish()
		return
	await _wait_until(
		func() -> bool: return String(client.match_info().get("phase", "")) == "playing", 30.0
	)
	_check(String(client.match_info().get("phase", "")) == "playing", "the match starts")

	if snd:
		await _round_winning_kill(player, client)
		_finish()
		return
	await _plain_death(player, client)
	await _final_killcam(main, player, client, hud)
	_finish()


## Search and Destroy: the kill that wins the round replays for everyone once it is over, and the
## next round waits for it.
func _round_winning_kill(player: FpsPlayer, client: NetClient) -> void:
	await _wait_until(
		func() -> bool:
			return String(client.round_info().get("phase", "")) == "live" and player.is_alive(),
		60.0
	)
	var died := await _wait_for_death(player, client)
	_check(died, "round: the bot kills us")
	if not died:
		return
	var death_at := Time.get_ticks_msec()
	var info := {}
	for i in 4 * Engine.physics_ticks_per_second:
		if client.in_killcam():
			info = client.killcam_info()
			break
		await physics_frame
	var lead := (Time.get_ticks_msec() - death_at) / 1000.0
	_check(
		String(info.get("kind", "")) == "round", "round: the round winning kill plays: %s" % info
	)
	_check(lead < 1.6, "round: it starts after the short lead, %.2f s" % lead)
	var next_round := false
	var capture := OS.get_environment("KILLCAM_CAPTURE")
	for i in 15 * Engine.physics_ticks_per_second:
		if not client.in_killcam():
			break
		if capture != "" and i % 120 == 60:
			var image := root.get_viewport().get_texture().get_image()
			image.save_png(capture.path_join("round_%d.png" % (i / 120)))
		if String(client.round_info().get("phase", "")) == "freeze":
			next_round = true
		await physics_frame
	var length := (Time.get_ticks_msec() - death_at) / 1000.0
	_check(not next_round, "round: the next round waits for it")
	_check(length > 9.5, "round: it plays out, %.2f s after the kill" % length)


## The kill that ends the match plays for everyone as the final killcam:
## after a short lead, from 5 s before the kill,
## slowed around it, not skippable, with the match HUD out of the way until
## it has played, and the results shown after it.
func _final_killcam(main: Node, player: FpsPlayer, client: NetClient, hud: CanvasLayer) -> void:
	var died := await _wait_for_death(player, client)
	_check(died, "final: the bot's second kill")
	if not died:
		return
	var death_at := Time.get_ticks_msec()
	for i in 4 * Engine.physics_ticks_per_second:
		if client.in_killcam():
			break
		await physics_frame
	var lead := (Time.get_ticks_msec() - death_at) / 1000.0
	# The replay runs on game time, which falls behind the wall clock on a
	# loaded machine.
	var started := Engine.get_physics_frames()
	var info := client.killcam_info()
	_check(String(info.get("kind", "")) == "final", "final: the final killcam plays, %s" % info)
	_check(lead > 0.7 and lead < 1.6, "final: it starts after a short lead, %.2f s" % lead)
	_check(String(client.match_info().get("phase", "")) == "ended", "final: the match is over")
	var won: int = client.match_info().winner
	_check(
		won >= 0 and won != client.team_of(client.player_id()) and hud.call("_winner") == won,
		"final: the overlay names the match's winner"
	)
	await _replayed_bodies(main, player, client)
	Input.action_press("interact")
	await _ticks(2)
	Input.action_release("interact")
	_check(client.in_killcam(), "final: the use key does not skip it")
	var replay_guns := 0
	# Replay speed over quarter-second windows: progress runs over 7 s.
	var slowest := 10.0
	var last_progress := 0.0
	var window_at := Time.get_ticks_msec()
	var window_progress := float(client.killcam_info().get("progress", 0.0))
	for i in 15 * Engine.physics_ticks_per_second:
		if not client.in_killcam():
			break
		last_progress = float(client.killcam_info().get("progress", last_progress))
		var now := Time.get_ticks_msec()
		var capture := OS.get_environment("KILLCAM_CAPTURE")
		if capture != "" and i % 240 == 120:
			var image := root.get_viewport().get_texture().get_image()
			image.save_png(capture.path_join("final_%d.png" % (i / 240)))
		if now - window_at >= 250:
			if last_progress < 0.99:
				var speed := (last_progress - window_progress) * 7.0 / ((now - window_at) / 1000.0)
				slowest = minf(slowest, speed)
			window_at = now
			window_progress = last_progress
		replay_guns = maxi(replay_guns, _replay_guns())
		await physics_frame
	_check(replay_guns > 0, "final: our body in the replay drops its gun")
	var length := float(Engine.get_physics_frames() - started) / Engine.physics_ticks_per_second
	_check(
		length > 9.0 and length < 11.5,
		"final: 7 s of replay, slowed around the kill, then held, took %.2f s" % length
	)
	_check(slowest < 0.5, "final: it slows down around the kill, slowest %.2f" % slowest)
	_check(last_progress >= 0.99, "final: it plays to the end")
	_check(main.get_node_or_null("Killcam") == null, "final: the replay is taken away")
	_check(_replay_guns() == 0, "final: the guns the replay dropped go with it")
	var live := client.remote_player(int(info.get("killer", -1)))
	_check(live != null and live.visible, "final: the live bot shows again")
	_check(not player.in_killcam(), "final: our own view is back")
	_check(
		String(client.match_info().get("phase", "")) == "ended",
		"final: the results are still up after it"
	)


## A death that ends nothing: no killcam, and we respawn on the mode's delay
## (3 s in the test mode).
func _plain_death(player: FpsPlayer, client: NetClient) -> void:
	var died := await _wait_for_death(player, client)
	_check(died, "death: the bot kills us")
	if not died:
		return
	# Timed on the match clock, which the server's ticks run: on a loaded
	# machine they fall behind the wall clock.
	var died_at := float(client.match_info().seconds_left)
	var seen := [false]
	await _wait_until(
		func() -> bool:
			seen[0] = seen[0] or client.in_killcam()
			return player.is_alive(),
		20.0
	)
	var wait := died_at - float(client.match_info().seconds_left)
	_check(not seen[0], "death: no killcam plays")
	_check(
		player.is_alive() and wait > 2.5 and wait < 3.8,
		"death: we respawn on the mode's delay, %.2f s" % wait
	)


## The replay draws its own copies of the players, seen from the killer's eye,
## while the live ones hide.
func _replayed_bodies(main: Node, player: FpsPlayer, client: NetClient) -> void:
	var info := client.killcam_info()
	var killer := int(info.get("killer", -1))
	_check(killer >= 200, "final: the bot is the killer, got %d" % killer)
	_check(String(info.get("weapon", "")) != "", "final: the card names the weapon")
	_check(String(info.get("killer_name", "")) != "", "final: the card names the killer")
	_check(player.in_killcam(), "final: the player shows the killer's view")
	await _ticks(30)
	var copy := main.get_node_or_null("Killcam/KillcamPlayer%d" % killer) as RemotePlayer
	_check(copy != null, "final: the replay draws its own copy of the killer")
	var live := client.remote_player(killer)
	_check(live != null and not live.visible, "final: the live bot hides under the replay")
	if copy != null:
		var camera := player.get_node("Camera") as Camera3D
		var eye := copy.feet() + Vector3.UP * copy.eye_height()
		var off := camera.global_position.distance_to(eye)
		_check(off < 0.2, "final: the camera is at the killer's eye, %.2f m away" % off)
		_check(not copy.soldier().visible, "final: the killer's own body hides")
	var me := main.get_node_or_null("Killcam/KillcamPlayer%d" % client.player_id())
	_check(me != null, "final: the replay draws us too")


## Guns lying that a killcam's replay dropped.
func _replay_guns() -> int:
	var yard := get_first_node_in_group(&"corpse_yard")
	return 0 if yard == null else int(yard.call(&"replay_weapon_count"))


## Faces the bot until it kills us; false if it does not in DEATH_WAIT.
## A bot that has not found us in LURE_AFTER seconds may be roaming the far
## side of the map, so we fire a round into the sky every couple of seconds:
## an unsuppressed shot shows on the bot's minimap and it comes to look
## (Black Ops 2's `bot_update_patrol`), rather than the test waiting on
## where the bot happens to wander.
func _wait_for_death(player: FpsPlayer, client: NetClient) -> bool:
	var ids := client.remote_ids()
	var rate := Engine.physics_ticks_per_second
	var died := false
	var until := Time.get_ticks_msec() + DEATH_WAIT * 1000
	var i := -1
	while Time.get_ticks_msec() < until:
		i += 1
		if not player.is_alive():
			died = true
			break
		var luring := i >= LURE_AFTER * rate
		if ids.size() > 0:
			var bot := client.remote_player(ids[0])
			if bot != null:
				var to := bot.feet() - player.global_position
				player.set_look(atan2(-to.x, -to.z), 1.2 if luring else 0.0)
		var firing := luring and i % (2 * rate) < 2
		if firing != Input.is_action_pressed("fire"):
			if firing:
				Input.action_press("fire")
			else:
				Input.action_release("fire")
		await physics_frame
	Input.action_release("fire")
	return died


## Waits up to `seconds` of wall time for `done`. The server is another
## process on the wall clock, and on a loaded machine it takes a while to
## load the map and bake its navigation, so these waits are long ceilings
## that end as soon as `done` holds.
func _wait_until(done: Callable, seconds: float) -> bool:
	var until := Time.get_ticks_msec() + int(seconds * 1000.0)
	while not done.call():
		if Time.get_ticks_msec() >= until:
			return false
		await physics_frame
	return true


func _ticks(count: int) -> void:
	for i in count:
		await physics_frame


func _check(condition: bool, label: String) -> void:
	print("%s %s" % ["PASS" if condition else "FAIL", label])
	if not condition:
		_failures.append(label)


## Ends the test on the wall clock: a SceneTreeTimer runs slow on a machine
## that cannot keep up its frames.
func _watch_the_clock() -> void:
	var until := Time.get_ticks_msec() + int(WHOLE_TEST * 1000.0)
	while Time.get_ticks_msec() < until:
		await process_frame
	_check(false, "the test finishes in %.0f s" % WHOLE_TEST)
	_finish()


func _finish() -> void:
	if _server_pid > 0:
		OS.kill(_server_pid)
	print("killcam test: %d failure(s)" % _failures.size())
	for failure in _failures:
		print("  - " + failure)
	quit(1 if _failures.size() > 0 else 0)
