extends SceneTree
## CPU benchmark: where a frame's CPU time goes on the client, and a tick's on
## the server, in a real match. Starts a dedicated server with bots in a
## background process (profiled through `SHOOTER_CPU_PROFILE`), joins it,
## plays for a while standing at the spawn, and prints each system's time per
## frame (client) and per tick (server). Needs a GPU and a display (or Xvfb):
##   tools/cpu_bench.sh [--map breakwater] [--mode tdm] [--bots 7] [--seconds 20]
## or directly:
##   godot --path godot --resolution 1920x1080 --audio-driver Dummy \
##     --script res://tests/cpu_bench.gd -- --map breakwater --bots 7 --out cpu.json
##
## Options (after `--`):
##   --map      a map id as `Net` takes it (default breakwater).
##   --mode     tdm, dom, ... (default tdm).
##   --bots     bots on the server (default 7: a 4v4 with this client).
##   --seconds  seconds measured once the match is playing (default 20).
##   --warmup   seconds played before measuring (default 5).
##   --play     1 to fight instead of standing still (bench_autoplay.gd), and
##              to start measuring the moment the match does, so the hitches of
##              every first shot, kill, blast, and respawn are in the numbers.
##   --preset   0 low, 1 medium (default), 2 high.
##   --scale    3D render scale (default 1). A small one takes the graphics
##              card out of the way, to see what the CPU alone allows.
##   --ablate   parts to take out in turn, to see what each costs
##              (bench_ablation.gd), such as shadows,hud,bodies.
##   --out      JSON results file (optional; a table always prints).
##
## It also reports frame pacing: percentiles of the frame time and each hitch,
## with what was in it (bench_hitches.gd).
##
## Frame pacing is wall time, what a player sees. Every other client time is
## the main thread's own CPU time, so other work on the machine adds nothing
## to it; "waiting" is the rest of a frame (the graphics driver, a disk, or a
## turn on the processor).
##
## Client systems are the Rust scopes (`CpuProfile`, rust/game/src/profile.rs)
## plus three totals timed here: the process step (from the tree's
## `process_frame` to the renderer's `frame_pre_draw`: every `_process`,
## GDScript and Rust, animation trees, and deferred calls), the physics step
## (from `physics_frame` to `process_frame`: `_physics_process` and the physics
## engine), and the renderer's own CPU time. Godot's TIME_PROCESS monitor is
## not used: it includes drawing and waiting on the display.

## Rust systems that run in the physics step, the rest run in the process
## step (see `profile::scope` calls in rust/game/src). Scopes under "body/"
## and "bots/" run inside others and are not summed.
const PHYSICS_SYSTEMS := [
	"client/net",
	"player (physics)",
	"ragdolls",
	"sentry",
]

const DEFERRED := "(deferred calls and skeleton updates)"

## Longest wait for the map to load and the match to start.
const JOIN_SECONDS := 180

const Autoplay := preload("res://tests/bench_autoplay.gd")
const Hitches := preload("res://tests/bench_hitches.gd")
const Ablation := preload("res://tests/bench_ablation.gd")

var _options := {
	"map": "breakwater",
	"mode": "tdm",
	"bots": "7",
	"seconds": "20",
	"warmup": "5",
	"play": "0",
	"preset": "1",
	"scale": "1",
	"ablate": "",
	"out": "",
}
var _port := 32000 + OS.get_process_id() % 20000
var _server_pid := -1
var _profile_path := ""

## Process time per subtree: label to total ms (see `_insert_markers`).
var _subtree_ms := {}
var _marks: Array = []
## Drawing the 2D pieces (the HUD's `_draw` calls), which run among the deferred
## calls: per item, total ms and redraws (see `_watch_drawing`).
var _drawn := {}
var _drawing := ""
var _drawing_from := 0.0
var _marking := false
var _last_process_ms := 0.0
var _last_physics_ms := 0.0
var _last_draw_ms := 0.0
## Physics ticks measured, and what their scripts took.
var _ticks := 0
var _scripts_ms := 0.0
var _tick_start := 0.0
var _frame_start := 0
var _process_start := 0.0
var _physics_start := 0.0
var _draw_start := 0.0
var _hitches: Hitches
var _ablation: Ablation
var _frame_subtrees := {}


func _initialize() -> void:
	physics_frame.connect(_on_physics_frame)
	process_frame.connect(_on_process_frame)
	RenderingServer.frame_pre_draw.connect(_on_pre_draw)
	RenderingServer.frame_post_draw.connect(_on_post_draw)
	_run.call_deferred()


## Timestamps for the steps: physics ticks (none, one, or several) run before
## each frame's process step, which ends where drawing begins.
func _on_physics_frame() -> void:
	if _physics_start == 0.0:
		_physics_start = CpuProfile.cpu_usec()


func _on_process_frame() -> void:
	if _marking:
		CpuProfile.end_frame()
	var now: float = CpuProfile.cpu_usec()
	_last_physics_ms = 0.0
	if _physics_start != 0.0:
		_last_physics_ms = (now - _physics_start) / 1000.0
		_physics_start = 0.0
	var wall := Time.get_ticks_usec()
	if _marking and _hitches != null:
		var ms := (wall - _frame_start) / 1000.0
		var cpu_ms := (now - _process_start) / 1000.0
		var parts := {
			"process": _last_process_ms,
			"draw": _last_draw_ms,
			"physics": _last_physics_ms,
			"other": cpu_ms - _last_process_ms - _last_draw_ms - _last_physics_ms,
			"waiting": ms - cpu_ms,
		}
		if _ablation != null:
			_ablation.frame(parts, _frame_subtrees.get(DEFERRED, 0.0))
		_hitches.frame(ms, cpu_ms, parts, CpuProfile.last_frame(), _frame_subtrees)
		_frame_subtrees = {}
	_frame_start = Time.get_ticks_usec()
	_process_start = CpuProfile.cpu_usec()


func _mark_tick(first: bool) -> void:
	var now: float = CpuProfile.cpu_usec()
	if first:
		_tick_start = now
		_ticks += 1
	else:
		_scripts_ms += (now - _tick_start) / 1000.0


func _on_pre_draw() -> void:
	var now: float = CpuProfile.cpu_usec()
	_close_drawing(now)
	if _process_start != 0.0:
		_last_process_ms = (now - _process_start) / 1000.0
	if _marking and not _marks.is_empty():
		var at := _process_start
		var label := "(before the first marker)"
		for mark: Array in _marks:
			_add_subtree(label, (mark[1] - at) / 1000.0)
			label = mark[0]
			at = mark[1]
		_add_subtree(label, (now - at) / 1000.0)
	_marks.clear()
	_draw_start = now


func _on_post_draw() -> void:
	_last_draw_ms = (CpuProfile.cpu_usec() - _draw_start) / 1000.0


func _add_subtree(label: String, ms: float) -> void:
	_subtree_ms[label] = _subtree_ms.get(label, 0.0) + ms
	_frame_subtrees[label] = _frame_subtrees.get(label, 0.0) + ms


func _mark(label: String) -> void:
	_marks.append([label, CpuProfile.cpu_usec()])


## Puts a marker before each child of the root (the autoloads and the map),
## of the map, and of each of the map's canvas layers (the HUD). Within a
## process priority, Godot processes nodes in tree order, so the time from one
## marker to the next is what the subtree after it cost: its scripts, Rust
## nodes, and animation trees.
func _insert_markers() -> void:
	for first: bool in [true, false]:
		var tick := TickMarker.new()
		tick.bench = self
		tick.first = first
		tick.process_physics_priority = -(1 << 30) if first else 1 << 30
		root.add_child(tick)
	var parents: Array[Node] = [root, current_scene]
	for node in current_scene.find_children("*", "CanvasLayer", true, false):
		parents.append(node)
	for parent in parents:
		var children := parent.get_children()
		for child in children:
			if child is Marker:
				continue
			var marker := Marker.new()
			marker.bench = self
			marker.label = str(root.get_path_to(child)).trim_prefix(str(current_scene.name) + "/")
			parent.add_child(marker)
			parent.move_child(marker, child.get_index())
	var last := Marker.new()
	last.bench = self
	last.label = "(nodes with a higher process priority)"
	root.add_child(last)
	# Runs after every node: what follows is deferred calls and skeleton
	# updates (the message queue), until drawing begins.
	var after := Marker.new()
	after.bench = self
	after.label = DEFERRED
	after.process_priority = 1 << 30
	root.add_child(after)


## A 2D item emits `draw` right before its `_draw` runs, and items redraw one
## after another, so the time from one signal to the next is what the first
## one's drawing cost.
func _watch_drawing() -> void:
	for item: CanvasItem in root.find_children("*", "CanvasItem", true, false):
		# First in line, so a piece drawn from its `draw` signal is counted under
		# its own name and not the item's before it.
		var others := item.draw.get_connections()
		for other: Dictionary in others:
			item.draw.disconnect(other.callable)
		item.draw.connect(_on_item_draw.bind(str(root.get_path_to(item))))
		for other: Dictionary in others:
			item.draw.connect(other.callable, other.flags)


func _on_item_draw(label: String) -> void:
	var now: float = CpuProfile.cpu_usec()
	_close_drawing(now)
	_drawing = label
	_drawing_from = now


func _close_drawing(now: float) -> void:
	if _drawing.is_empty():
		return
	var row: Array = _drawn.get_or_add(_drawing, [0.0, 0])
	row[0] += (now - _drawing_from) / 1000.0
	row[1] += 1
	_drawing = ""


func _print_drawing(frames: int) -> void:
	var labels := _drawn.keys().filter(func(l): return _drawn[l][0] / frames >= 0.01)
	labels.sort_custom(func(a, b): return _drawn[a][0] > _drawn[b][0])
	print("\n2D drawing by item, ms per frame and redraws per frame (0.01 ms and up)")
	for label: String in labels:
		print(
			(
				"  %-70s %6.3f  %5.2f"
				% [label.right(70), _drawn[label][0] / frames, _drawn[label][1] / float(frames)]
			)
		)


func _subtree_rows(frames: int) -> Dictionary:
	var rows := {}
	for label: String in _subtree_ms:
		rows[label] = _subtree_ms[label] / maxf(frames, 1.0)
	return rows


func _print_subtrees(frames: int) -> void:
	var rows := _subtree_rows(frames)
	var labels := rows.keys().filter(func(l): return rows[l] >= 0.02)
	labels.sort_custom(func(a, b): return rows[a] > rows[b])
	print("\nProcess step by subtree, ms per frame (0.02 ms and up)")
	for label: String in labels:
		print("  %-60s %6.3f" % [label.left(60), rows[label]])


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	for i in args.size():
		var key := args[i].trim_prefix("--")
		if _options.has(key) and i + 1 < args.size():
			_options[key] = args[i + 1]
	var settings: Node = root.get_node("Settings")
	settings.path = "user://cpu_bench_settings.cfg"
	settings.set_setting(&"vsync", false)
	settings.set_setting(&"max_fps", 0)
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	settings.set_graphics_preset(int(_options.preset))
	root.scaling_3d_scale = float(_options.scale)
	RenderingServer.viewport_set_measure_render_time(root.get_viewport_rid(), true)

	var map := String(_options.map)
	_profile_path = OS.get_user_data_dir().path_join("cpu-bench-server-%d.json" % _port)
	DirAccess.remove_absolute(_profile_path)
	OS.set_environment("SHOOTER_CPU_PROFILE", _profile_path)
	var server_args := PackedStringArray(
		[
			"--headless",
			"--path",
			ProjectSettings.globalize_path("res://"),
			"--",
			"--server",
			"--port",
			str(_port),
			"--query-port",
			"-1",
			"--map",
			map,
			"--mode",
			String(_options.mode),
			"--bots",
			String(_options.bots),
			"--bot-skill",
			"normal",
			"--score-limit",
			"0",
			"--time-limit",
			"30",
			"--auto-start",
		]
	)
	if not OS.has_feature("editor"):
		# An exported game holds its own project, and refuses `--path`.
		server_args.remove_at(server_args.find("--path") + 1)
		server_args.remove_at(server_args.find("--path"))
	_server_pid = OS.create_process(OS.get_executable_path(), server_args)
	OS.unset_environment("SHOOTER_CPU_PROFILE")
	var net := root.get_node("Net")
	var asked := Time.get_ticks_msec()
	net.join("127.0.0.1:%d" % _port, {"map": map, "name": "CPU bench"})
	var client: NetClient = null
	var give_up := Time.get_ticks_msec() + JOIN_SECONDS * 1000
	while Time.get_ticks_msec() < give_up:
		client = net.client()
		if client != null and client.is_joined() and client.match_info().phase == "playing":
			break
		await process_frame
	if client == null or not client.is_joined():
		push_error("cpu bench: could not join the server")
		_finish(1)
		return
	print("cpu bench: playing %.1f s after joining" % ((Time.get_ticks_msec() - asked) / 1000.0))
	var hud := current_scene.get_node_or_null("TdmHud")
	if hud != null and hud.has_method("_set_menu_open"):
		hud.call("_set_menu_open", false)
	var play := String(_options.play) == "1"
	if play:
		_start_playing(client)
	else:
		await _seconds(float(_options.warmup))

	_insert_markers()
	if not play:
		await _seconds(0.5)
	_watch_drawing()
	_drawn.clear()
	if not String(_options.ablate).is_empty():
		_ablation = Ablation.new(String(_options.ablate).split(","), self)
	_hitches = Hitches.new()
	_hitches.begin(self)
	_subtree_ms.clear()
	_ticks = 0
	_scripts_ms = 0.0
	_marking = true
	CpuProfile.set_enabled(true)
	CpuProfile.reset()
	var server_before := _read_server()
	var frames := 0
	var process_ms := 0.0
	var physics_ms := 0.0
	var render_ms := 0.0
	var gpu_ms := 0.0
	var process_frames := PackedFloat64Array()
	var physics_frames := PackedFloat64Array()
	var start := Time.get_ticks_usec()
	var end := start + int(float(_options.seconds) * 1e6)
	var vp := root.get_viewport_rid()
	while Time.get_ticks_usec() < end:
		await process_frame
		if not is_instance_valid(client) or not client.is_joined():
			push_error("cpu bench: the server dropped us; nothing measured")
			_finish(1)
			return
		frames += 1
		process_ms += _last_process_ms
		physics_ms += _last_physics_ms
		process_frames.append(_last_process_ms)
		physics_frames.append(_last_physics_ms)
		render_ms += RenderingServer.viewport_get_measured_render_time_cpu(vp)
		gpu_ms += RenderingServer.viewport_get_measured_render_time_gpu(vp)
	var wall_s := (Time.get_ticks_usec() - start) / 1e6
	var systems: Dictionary = CpuProfile.report()
	CpuProfile.set_enabled(false)
	_marking = false
	# Wait for the server's next write (every two seconds).
	await _seconds(2.2)
	var server_after := _read_server()

	var client_rows := {}
	var rust_in_process := 0.0
	for name: String in systems:
		var per_frame: float = float(systems[name].total_ms) / frames
		client_rows[name] = {
			"ms": per_frame,
			"median_ms": float(systems[name].median_ms),
			"p95_ms": float(systems[name].p95_ms),
			"max_ms": float(systems[name].max_ms),
			"calls_per_frame": float(systems[name].calls) / frames,
			"slow_calls": int(systems[name].slow_calls),
		}
		var nested := name.begins_with("body/") or name.begins_with("bots/")
		if not name in PHYSICS_SYSTEMS and not nested and not name.begins_with("server"):
			rust_in_process += per_frame
	var totals := {
		"process step, median": _median(process_frames),
		"physics step, median": _median(physics_frames),
		"process step": process_ms / frames,
		"physics step (per frame)": physics_ms / frames,
		"physics step, per tick: scripts": _scripts_ms / maxi(_ticks, 1),
		"physics step, per tick: engine": (physics_ms - _scripts_ms) / maxi(_ticks, 1),
		"render (CPU)": render_ms / frames,
		"GDScript, animation, engine (process step less Rust)":
		maxf(process_ms / frames - rust_in_process, 0.0),
	}
	var server_rows := _server_rows(server_before, server_after)
	_print_table(frames, wall_s, gpu_ms / frames, totals, client_rows, server_rows)
	_print_subtrees(frames)
	_print_drawing(frames)
	_hitches.print_report()
	if _ablation != null:
		_ablation.print_report()
	var out := String(_options.out)
	if not out.is_empty():
		var file := FileAccess.open(out, FileAccess.WRITE)
		(
			file
			. store_string(
				(
					JSON
					. stringify(
						{
							"map": map,
							"mode": _options.mode,
							"bots": int(_options.bots),
							"frames": frames,
							"seconds": wall_s,
							"gpu_ms": gpu_ms / frames,
							"client_totals": totals,
							"client_systems": client_rows,
							"server": server_rows,
							"subtrees": _subtree_rows(frames),
							"drawing": _drawn,
							"pacing": _hitches.summary(),
							"ablation": _ablation.report() if _ablation != null else {},
							"hitches": _hitches.hitches(),
						},
						"  "
					)
				)
			)
		)
		print("wrote ", out)
	_finish(0)


## Fights for the player, and notes what happens for the hitch report.
func _start_playing(client: NetClient) -> void:
	var player := current_scene.get_node("Player") as FpsPlayer
	var autoplay := Autoplay.new()
	autoplay.name = "Autoplay"
	autoplay.client = client
	autoplay.player = player
	autoplay.process_priority = -100
	current_scene.add_child(autoplay)
	var note := func(kind: String) -> void:
		if _hitches != null:
			_hitches.event(kind)
	var me := client.player_id()
	client.kill_reported.connect(
		func(killer: int, _victim: int, _weapon: String, _headshot: bool) -> void:
			note.call("kill" if killer == me else "other's kill")
	)
	client.killcam_started.connect(func(_info: Dictionary) -> void: note.call("killcam"))
	client.killcam_ended.connect(func() -> void: note.call("killcam end"))
	player.died.connect(func() -> void: note.call("death"))
	player.respawned.connect(func() -> void: note.call("respawn"))
	player.damaged.connect(
		func(_amount: float, _from: Vector3, _fall: bool) -> void: note.call("hurt")
	)
	player.hit_confirmed.connect(func(_killed: bool, _headshot: bool) -> void: note.call("hit"))
	var last := {"ammo": player.magazine(), "gun": String(player.weapon_key())}
	process_frame.connect(
		func() -> void:
			if not is_instance_valid(player):
				return
			var gun := String(player.weapon_key())
			if gun != last.gun:
				note.call("switch to %s" % gun)
			elif player.magazine() < last.ammo:
				note.call("shot")
			last.ammo = player.magazine()
			last.gun = gun
	)


func _median(values: PackedFloat64Array) -> float:
	if values.is_empty():
		return 0.0
	var sorted := values.duplicate()
	sorted.sort()
	return sorted[sorted.size() / 2]


func _read_server() -> Dictionary:
	if not FileAccess.file_exists(_profile_path):
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(_profile_path))
	return parsed if parsed is Dictionary else {}


## Each server system's time per tick over the measured window (the
## difference of two of the server's reports).
func _server_rows(before: Dictionary, after: Dictionary) -> Dictionary:
	if after.is_empty():
		return {}
	var ticks := float(after.ticks) - float(before.get("ticks", 0))
	if ticks <= 0:
		return {}
	var rows := {
		"_ticks": ticks,
		"_players": after.players,
		"_bots": after.bots,
		"_tick_budget_ms": 1000.0 / float(after.tick_rate),
	}
	var old: Dictionary = before.get("systems", {})
	for name: String in after.systems:
		var now: Dictionary = after.systems[name]
		var was: float = float(old[name].total_ms) if old.has(name) else 0.0
		rows[name] = {
			"ms": (float(now.total_ms) - was) / ticks,
			"median_ms": float(now.get("median_ms", 0.0)),
			"p95_ms": float(now.get("p95_ms", 0.0)),
			"max_ms": float(now.max_ms),
		}
	return rows


func _print_table(
	frames: int,
	wall_s: float,
	gpu: float,
	totals: Dictionary,
	client: Dictionary,
	server: Dictionary,
) -> void:
	print(
		(
			"\nCPU bench: %s %s, %s bots, %d frames in %.1f s (%.0f fps), GPU %.2f ms"
			% [_options.map, _options.mode, _options.bots, frames, wall_s, frames / wall_s, gpu]
		)
	)
	print("\nClient, ms per frame (mean, then median and 95th percentile over frames)")
	for name: String in totals:
		print("  %-44s %6.3f" % [name, totals[name]])
	var names := client.keys()
	names.sort_custom(func(a, b): return client[a].ms > client[b].ms)
	for name: String in names:
		print(
			(
				"  %-44s %6.3f  median %6.3f  p95 %6.3f  (%.1f calls, longest %.2f)"
				% [
					name,
					client[name].ms,
					client[name].median_ms,
					client[name].p95_ms,
					client[name].calls_per_frame,
					client[name].max_ms,
				]
			)
		)
	if server.is_empty():
		print("\nServer: no profile (is SHOOTER_CPU_PROFILE written?)")
		return
	print(
		(
			"\nServer, ms per tick (%d players, %d bots; budget %.2f ms)"
			% [server._players, server._bots, server._tick_budget_ms]
		)
	)
	var server_names := server.keys().filter(func(n): return not String(n).begins_with("_"))
	server_names.sort()
	for name: String in server_names:
		print(
			(
				"  %-44s %6.3f  median %6.3f  p95 %6.3f  (longest %.2f)"
				% [
					name,
					server[name].ms,
					server[name].median_ms,
					server[name].p95_ms,
					server[name].max_ms,
				]
			)
		)


func _finish(code: int) -> void:
	if _server_pid > 0:
		OS.kill(_server_pid)
	DirAccess.remove_absolute(_profile_path)
	quit(code)


func _seconds(seconds: float) -> void:
	var until := Time.get_ticks_usec() + int(seconds * 1e6)
	while Time.get_ticks_usec() < until:
		await process_frame


## Stamps the clock when the tree's process walk reaches it.
class Marker:
	extends Node
	var bench: Object
	var label := ""

	func _process(_delta: float) -> void:
		bench.call(&"_mark", label)


## Brackets the scripts of a physics tick (`first` runs before every node's
## `_physics_process`, the other after), to tell them from the physics engine.
class TickMarker:
	extends Node
	var bench: Object
	var first := false

	func _physics_process(_delta: float) -> void:
		if bench != null:
			bench.call(&"_mark_tick", first)
