extends Node
## Networking entry points (autoload `Net`).
##
## From the command line, after `--`:
##
##   --server [--port N] [--bots N] [--bot-skill easy|normal|hard] [--bot-damage]
##            [--name NAME]
##            [--query-port N] [--map NAME]
##            [--mode hardpoint|snd|dom|tdm] [--rounds N]
##            [--score-limit N] [--time-limit MINUTES] [--auto-start]
##            [--exit-when-empty]
##                                    run as a dedicated server (use with --headless);
##                                    with --bot-skill the bots play the match; without
##                                    it they are scripted targets, and --bot-damage
##                                    lets their bursts hurt players.
##                                    Joining games see NAME, and ask UDP port
##                                    N+1 (or --query-port) for the map first.
##                                    Hardpoint to N points (250), Search and
##                                    Destroy to N rounds (6), Domination to the
##                                    most points after two halves; MINUTES (the
##                                    mode's own) set the match or half clock; "tdm" (Team
##                                    Deathmatch) and the arena map are for
##                                    tests. --auto-start skips the lobby's
##                                    ready-up.
##                                    --exit-when-empty stops the server once
##                                    its last player is gone (local matches:
##                                    a game that crashes cannot stop it).
##   --connect HOST[:PORT] [--lag MS] [--jitter MS] [--loss PERCENT]
##                                    join a server; lag, jitter, and loss are
##                                    simulated in each direction for testing
##
## A dedicated server export (feature "dedicated_server") always runs as a server.
## With no options the game starts at the title screen.
##
## From the menus: the Join screen calls `join`, and leaving a server or
## losing the connection calls `leave`, which returns to the Join screen.
## The title screen calls `start_local_match`, which runs a dedicated
## server in a background process and joins it; leaving stops that server.

const SERVER_SCENE := "res://scenes/server.tscn"
const ARENA_SCENE := "res://scenes/main.tscn"
const TITLE_SCENE := "res://scenes/title_screen.tscn"
const REMOTE_PLAYER_SCENE := "res://scenes/remote_player.tscn"
const OVERLAY_SCRIPT := "res://scripts/net/net_overlay.gd"
const STATUS_SCRIPT := "res://scripts/net/net_status.gd"
const TDM_HUD_SCRIPT := "res://scripts/net/tdm_hud.gd"
const MINIMAP_SCRIPT := "res://scripts/net/minimap.gd"
const HARDPOINT_VIEW_SCRIPT := "res://scripts/net/hardpoint_view.gd"
const DOMINATION_VIEW_SCRIPT := "res://scripts/net/domination_view.gd"
const SND_HUD_SCRIPT := "res://scripts/net/snd_hud.gd"
const KILLCAM_HUD_SCRIPT := "res://scripts/net/killcam_hud.gd"
const SND_VIEW_SCRIPT := "res://scripts/net/snd_view.gd"
const SCAVENGER_VIEW_SCRIPT := "res://scripts/net/scavenger_view.gd"
const MatchWarmup := preload("res://scripts/net/match_warmup.gd")
const Maps := preload("res://scripts/maps.gd")
const DEFAULT_PORT := 27015
## Port of the server `start_local_match` runs, away from the default so it
## does not clash with a server already running on this machine.
const LOCAL_PORT := 27035
## `--exit-when-empty`: seconds without a player before the server stops, once
## one has joined, and before the first one has (a slow machine loads the map).
const EMPTY_SECONDS := 5
const FIRST_JOIN_SECONDS := 180
const OFFLINE_ONLY_NODES := ["Targets", "Sentry"]

## Set by `leave` after a server that is not our own: the title screen opens
## the Join screen, then clears it. `join_message` (why we left, or "") shows
## there, or on the title screen after a local match.
var return_to_join := false
var join_message := ""
## Set by `play_next`: the mode the title screen starts at once.
var next_mode := ""

var _client: NetClient
## Reads and rehearses what a match needs behind the loading screen.
var _warmup: MatchWarmup
## Process id of the server `start_local_match` started, or -1.
var _local_server_pid := -1
var _local_pause_file := ""


func _ready() -> void:
	var options := parse_args(OS.get_cmdline_user_args())
	if OS.has_feature("dedicated_server") or options.has("server"):
		_start_server.call_deferred(options)
	elif options.has("connect"):
		join.call_deferred(String(options["connect"]), options)


## Parses `--key value` and `--flag` pairs into a dictionary.
static func parse_args(args: PackedStringArray) -> Dictionary:
	var options := {}
	var i := 0
	while i < args.size():
		var arg := args[i]
		if arg.begins_with("--"):
			var key := arg.substr(2)
			if i + 1 < args.size() and not args[i + 1].begins_with("--"):
				options[key] = args[i + 1]
				i += 1
			else:
				options[key] = ""
		i += 1
	return options


## Whether this game is connected, or connecting, to a server.
func is_online() -> bool:
	return _client != null and is_instance_valid(_client)


## The client of the current server, or null offline.
func client() -> NetClient:
	return _client if is_online() else null


## Joins the server at `target` (HOST or HOST:PORT). Loads the map named by
## `options.map` (`Maps.DEFAULT` without it) first unless a map is already the
## current scene; pass `arena` if it is preloaded. `options` may also set
## `name` (shown while connecting) and the link simulation (`lag`, `jitter`,
## `loss`).
func join(target: String, options: Dictionary = {}, arena: PackedScene = null) -> void:
	print("net join: target=", target, " map=", options.get("map", Maps.DEFAULT))
	var tree := get_tree()
	var main := tree.current_scene
	if main == null or main.get_node_or_null("Player") == null:
		var scene := (
			arena if arena != null else load(map_path(String(options.get("map", Maps.DEFAULT))))
			as PackedScene
		)
		if tree.change_scene_to_packed(scene) != OK:
			push_error("Net.join: cannot load the arena")
			return
		await tree.scene_changed
		main = tree.current_scene
	var player := main.get_node_or_null("Player") as FpsPlayer
	if player == null:
		push_error("Net.join needs the arena's Player")
		return
	# Practice targets and the sentry are offline-only: the sentry would hurt
	# the player without the server knowing. Online, other players are the targets.
	for node_name in OFFLINE_ONLY_NODES:
		var node := main.get_node_or_null(node_name)
		if node != null:
			node.queue_free()
	var status := _show_status(main, player, target, options)
	if MatchWarmup.wanted():
		if _warmup == null:
			_warmup = MatchWarmup.new()
			_warmup.name = "MatchWarmup"
			add_child(_warmup)
		await _warmup.run(main, player, Callable(status, &"show_progress"))
		if not is_instance_valid(main) or not main.is_inside_tree():
			return
	print("net join: scene ready; attaching client")
	_attach_client(main, player, status, target, options)


## Starts a dedicated server in a background process with `options` (`mode`,
## "hardpoint", "snd", "dom", or "tdm"; `map`, `bots`, `bot_skill`,
## `score_limit` and `time_limit` in minutes (0 for the mode's own),
## `rounds_to_win`, `name`, `auto_start` to skip the ready-up) and joins it.
## The server pauses with the pause menu and answers no queries.
func start_local_match(options: Dictionary) -> void:
	stop_local_server()
	_local_pause_file = OS.get_user_data_dir().path_join("local-pause-%d" % OS.get_process_id())
	DirAccess.remove_absolute(_local_pause_file)
	var map := String(options.get("map", Maps.DEFAULT))
	var port := LOCAL_PORT
	var server_name := String(options.get("name", "Local match"))
	var args := local_server_args(options, port, _local_pause_file)
	_local_server_pid = OS.create_process(OS.get_executable_path(), args)
	if _local_server_pid <= 0:
		push_error("Net.start_local_match: cannot start the server process")
		return
	join(
		"127.0.0.1:%d" % port,
		{"map": map, "name": server_name, "mode": String(options.get("mode", "hardpoint"))}
	)


## The command line for the server process `start_local_match` starts on
## `port` (`pause_file`: the server's pause flag).
func local_server_args(options: Dictionary, port: int, pause_file: String) -> PackedStringArray:
	var map := String(options.get("map", Maps.DEFAULT))
	var server_name := String(options.get("name", "Local match"))
	var server_log := OS.get_user_data_dir().path_join("logs/local-server.log")
	var args := PackedStringArray(["--headless", "--log-file", server_log])
	if OS.has_feature("editor"):
		args.append_array(["--path", ProjectSettings.globalize_path("res://")])
	(
		args
		. append_array(
			[
				"--",
				"--server",
				"--port",
				str(port),
				"--name",
				server_name,
				"--map",
				map,
				"--bots",
				str(int(options.get("bots", 0))),
				"--bot-skill",
				String(options.get("bot_skill", "normal")),
				"--mode",
				String(options.get("mode", "hardpoint")),
				"--score-limit",
				str(int(options.get("score_limit", 0))),
				"--time-limit",
				str(float(options.get("time_limit", 0))),
				"--rounds",
				str(int(options.get("rounds_to_win", 6))),
			]
		)
	)
	# Nobody else joins it: it pauses, and answers no queries.
	args.append_array(["--query-port", "-1", "--pause-file", pause_file, "--exit-when-empty"])
	if bool(options.get("auto_start", false)):
		args.append("--auto-start")
	return args


## Stops the server `start_local_match` started, if it is still running.
func stop_local_server() -> void:
	if _local_server_pid > 0:
		OS.kill(_local_server_pid)
	_local_server_pid = -1
	if not _local_pause_file.is_empty():
		DirAccess.remove_absolute(_local_pause_file)
	_local_pause_file = ""


## Only matches launched by this client may pause their dedicated process.
func is_local_match() -> bool:
	return _local_server_pid > 0


func set_local_paused(value: bool) -> void:
	if not is_local_match():
		return
	if value:
		var file := FileAccess.open(_local_pause_file, FileAccess.WRITE)
		if file != null:
			file.close()
	else:
		DirAccess.remove_absolute(_local_pause_file)


func _notification(what: int) -> void:
	if what == NOTIFICATION_WM_CLOSE_REQUEST or what == NOTIFICATION_PREDELETE:
		stop_local_server()


## Leaves the server (if any) and returns to the Join screen, which shows
## `message` (empty when the player left on purpose). A local match returns
## to the title screen instead, and its server stops.
func leave(message := "") -> void:
	get_tree().paused = false
	if is_online():
		_client.queue_free()
	_client = null
	var local := _local_server_pid > 0
	stop_local_server()
	return_to_join = not local
	join_message = message
	Settings.flush()
	get_tree().change_scene_to_file(TITLE_SCENE)


## From a local match's report: ends it and starts one of `mode`, through the
## title screen's own loading screen.
func play_next(mode: String) -> void:
	next_mode = mode
	leave()


## Only known local map scenes can be selected by a server's answer.
## Takes a map id ("breakwater") or the name queries answer with ("Breakwater").
static func map_path(map_name: String) -> String:
	return Maps.scene(Maps.find(map_name))


func _start_server(options: Dictionary) -> void:
	var tree := get_tree()
	var selected_map := String(options.get("map", Maps.DEFAULT))
	var scene_path := map_path(selected_map)
	if scene_path.is_empty():
		push_error("Unknown server map: %s" % selected_map)
		tree.quit(1)
		return
	var server := (load(SERVER_SCENE) as PackedScene).instantiate() as NetServer
	server.map_scene = load(scene_path) as PackedScene
	server.map_name = Maps.server_name(Maps.find(selected_map))
	server.port = int(options.get("port", DEFAULT_PORT))
	server.bots = int(options.get("bots", 0))
	server.bots_deal_damage = options.has("bot-damage")
	server.bot_skill = String(options.get("bot-skill", ""))
	if String(options.get("name", "")) != "":
		server.server_name = options["name"]
	server.query_port = int(options.get("query-port", 0))
	# 0 (or none) keeps the mode's own limits.
	if options.has("score-limit"):
		server.score_limit = maxi(int(options["score-limit"]), 0)
	if options.has("time-limit"):
		server.time_limit_minutes = maxf(float(options["time-limit"]), 0.0)
	server.mode = String(options.get("mode", "hardpoint"))
	if options.has("rounds"):
		server.rounds_to_win = maxi(int(options["rounds"]), 1)
	server.auto_start = options.has("auto-start")
	server.pause_file = String(options.get("pause-file", ""))
	if not server.pause_file.is_empty():
		server.process_mode = Node.PROCESS_MODE_ALWAYS
	var previous := tree.current_scene
	tree.root.add_child(server)
	tree.current_scene = server
	if previous != null:
		previous.queue_free()
	if options.has("exit-when-empty"):
		_exit_when_empty(server)


## Stops the server once nobody is left to play on it. The game that started
## a local match stops it on the way out, but not when it crashes or is killed.
func _exit_when_empty(server: NetServer) -> void:
	var empty := 0
	while is_instance_valid(server):
		await get_tree().create_timer(1.0).timeout
		if not is_instance_valid(server):
			return
		empty = empty + 1 if server.client_count() == 0 else 0
		var limit := EMPTY_SECONDS if server.joined_count() > 0 else FIRST_JOIN_SECONDS
		if empty >= limit:
			print("server: nobody is playing; stopping")
			get_tree().quit()
			return


## The loading screen, up until the server accepts us; it watches the client
## once `_attach_client` gives it one.
func _show_status(
	main: Node, player: FpsPlayer, target: String, options: Dictionary
) -> CanvasLayer:
	var status := CanvasLayer.new()
	status.name = "NetStatus"
	status.set_script(load(STATUS_SCRIPT))
	status.set("player", player)
	status.set("port", _port_of(target))
	var address := "%s:%d" % [_host_of(target), _port_of(target)]
	status.set("server_label", String(options.get("name", address)))
	status.set("mode", String(options.get("mode", "")))
	status.set("map", Maps.find(String(options.get("map", Maps.DEFAULT))))
	main.add_child(status)
	return status


static func _host_of(target: String) -> String:
	return target.get_slice(":", 0) if target != "" else "127.0.0.1"


static func _port_of(target: String) -> int:
	return int(target.get_slice(":", 1)) if target.contains(":") else DEFAULT_PORT


func _attach_client(
	main: Node, player: FpsPlayer, status: CanvasLayer, target: String, options: Dictionary
) -> void:
	# The server owns ammo online: no T refill, and none in the controls legend.
	player.allow_refill = false

	var client := NetClient.new()
	client.name = "NetClient"
	if is_local_match():
		client.process_mode = Node.PROCESS_MODE_ALWAYS
	client.address = _host_of(target)
	client.port = _port_of(target)
	client.player_path = player.get_path()
	client.remote_player_scene = load(REMOTE_PLAYER_SCENE)
	client.player_name = Settings.player_name
	client.set_class(ClassStore.selected())
	client.latency_ms = float(options.get("lag", 0))
	client.jitter_ms = float(options.get("jitter", 0))
	client.loss_percent = float(options.get("loss", 0))
	main.add_child(client)
	_client = client

	var layer := CanvasLayer.new()
	layer.name = "NetOverlay"
	var overlay := Label.new()
	overlay.set_script(load(OVERLAY_SCRIPT))
	overlay.set("client", client)
	layer.add_child(overlay)
	main.add_child(layer)

	status.set("client", client)
	var tdm_hud := CanvasLayer.new()
	tdm_hud.name = "TdmHud"
	tdm_hud.set_script(load(TDM_HUD_SCRIPT))
	tdm_hud.set("client", client)
	tdm_hud.set("player", player)
	main.add_child(tdm_hud)
	# The minimap, top left.
	var minimap := Control.new()
	minimap.name = "Minimap"
	minimap.set_script(load(MINIMAP_SCRIPT))
	minimap.set("client", client)
	minimap.set("player", player)
	tdm_hud.add_child(minimap)
	# The corner pieces follow the HUD size and opacity settings.
	Settings.fit_hud(minimap)
	Settings.fit_hud(tdm_hud.get("_feed"))
	Settings.fit_hud(tdm_hud.find_child("ScoreBlock", true, false))
	# Under the match HUD's own pieces, so its menus and scoreboard cover it.
	tdm_hud.move_child(minimap, 0)
	# Match stings: start, result, time warning, and rounds.
	var stings := MatchStings.new()
	stings.client = client
	main.add_child(stings)
	# Voices: battle chatter, the squad radio, and command.
	var voices := VoiceLines.new()
	voices.name = "VoiceLines"
	voices.client = client
	voices.player = player
	main.add_child(voices)

	# The calls of the match, and its opening shot.
	var calls := MatchCalls.new()
	calls.name = "MatchCalls"
	calls.client = client
	calls.player = player
	main.add_child(calls)
	var intro := MatchIntro.new()
	intro.name = "MatchIntro"
	intro.client = client
	intro.player = player
	intro.map = Maps.find(String(options.get("map", Maps.DEFAULT)))
	main.add_child(intro)

	# The live zone, its marker, and the calls; it shows nothing outside Hardpoint.
	var hardpoint := Node3D.new()
	hardpoint.name = "HardpointView"
	hardpoint.set_script(load(HARDPOINT_VIEW_SCRIPT))
	hardpoint.set("client", client)
	hardpoint.set("player", player)
	main.add_child(hardpoint)
	# The flags' circles, their markers, and the calls; idle outside Domination.
	var domination := Node3D.new()
	domination.name = "DominationView"
	domination.set_script(load(DOMINATION_VIEW_SCRIPT))
	domination.set("client", client)
	domination.set("player", player)
	main.add_child(domination)
	# Rounds, who is left alive, and spectating; idle outside Search and Destroy.
	var snd_hud := CanvasLayer.new()
	snd_hud.name = "SndHud"
	snd_hud.set_script(load(SND_HUD_SCRIPT))
	snd_hud.set("client", client)
	snd_hud.set("player", player)
	main.add_child(snd_hud)
	# The killcam's title, killer card, and skip prompt; idle until one plays.
	var killcam_hud := CanvasLayer.new()
	killcam_hud.name = "KillcamHud"
	killcam_hud.set_script(load(KILLCAM_HUD_SCRIPT))
	killcam_hud.set("client", client)
	killcam_hud.set("player", player)
	main.add_child(killcam_hud)
	# The charge, its sites' markers, and the plant and defuse prompts.
	var snd_view := Node3D.new()
	snd_view.name = "SndView"
	snd_view.set_script(load(SND_VIEW_SCRIPT))
	snd_view.set("client", client)
	snd_view.set("player", player)
	main.add_child(snd_view)
	# Scavenger's packs, for a player with the perk.
	var scavenger_view := Node3D.new()
	scavenger_view.name = "ScavengerView"
	scavenger_view.set_script(load(SCAVENGER_VIEW_SCRIPT))
	scavenger_view.set("client", client)
	scavenger_view.set("player", player)
	main.add_child(scavenger_view)
