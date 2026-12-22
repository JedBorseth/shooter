extends RefCounted
## Frame pacing for the CPU benchmark (`cpu_bench.gd`): keeps every frame's
## time, and for each frame a player would feel, what was in it.
##
## A frame runs from one `process_frame` to the next: the process step, drawing
## (culling, recording commands, and waiting on the display), and the next
## frame's physics ticks. A hitch is a frame at least twice the median of the
## frames around it and HITCH_MS longer: at 144 fps, one that drops a refresh.

## How much longer than its neighbours a frame has to be to count.
const HITCH_MS := 4.0
## Frames on each side the median is taken over.
const NEIGHBOURS := 60

const COMPILES := {
	"draw": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW,
	"surface": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE,
	"mesh": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH,
	"canvas": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_CANVAS,
	"specialization": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION,
}

## Wall time and main-thread CPU time of every frame, in ms, and one record
## beside each. The wall time is what a player sees; the CPU time is the game's
## share of it, and holds still when the machine is busy with other work.
var _ms := PackedFloat64Array()
var _cpu_ms := PackedFloat64Array()
var _records: Array[Dictionary] = []
var _events: Array[String] = []
var _seen := {}
var _scenes := {}
var _compiles := {}
var _first_compiles := {}
var _memory := 0
var _start := 0


func begin(tree: SceneTree) -> void:
	_start = Time.get_ticks_usec()
	_memory = OS.get_static_memory_usage()
	_compiles = _count_compiles()
	_first_compiles = _compiles
	tree.node_added.connect(_on_node_added)


## Notes something that happened in the frame now under way. The first of each
## kind is marked, since that is the one that loads and compiles things.
func event(kind: String) -> void:
	_events.append(kind if _seen.has(kind) else "first " + kind)
	_seen[kind] = true


## Closes a frame that took `ms`, `cpu_ms` of it work on the main thread.
## `parts` is where its time went, in ms.
func frame(
	ms: float, cpu_ms: float, parts: Dictionary, systems: Dictionary, subtrees: Dictionary
) -> void:
	var compiles := _count_compiles()
	var compiled := {}
	for kind: String in compiles:
		if compiles[kind] > _compiles[kind]:
			compiled[kind] = compiles[kind] - _compiles[kind]
	_compiles = compiles
	var memory := OS.get_static_memory_usage()
	_ms.append(ms)
	_cpu_ms.append(cpu_ms)
	(
		_records
		. append(
			{
				"at": (Time.get_ticks_usec() - _start) / 1e6,
				"ms": ms,
				"cpu_ms": cpu_ms,
				"parts": parts,
				"systems": systems,
				"subtrees": subtrees,
				"compiled": compiled,
				"allocated_kb": (memory - _memory) / 1024,
				"scenes": _scenes,
				"events": _events,
			}
		)
	)
	_memory = memory
	_events = []
	_scenes = {}


func _on_node_added(node: Node) -> void:
	if not node.scene_file_path.is_empty():
		var key := node.scene_file_path.get_file()
		_scenes[key] = _scenes.get(key, 0) + 1


func _count_compiles() -> Dictionary:
	var counts := {}
	for kind: String in COMPILES:
		counts[kind] = RenderingServer.get_rendering_info(COMPILES[kind])
	return counts


## The frames a player would feel, longest first; with `by_cpu`, the ones
## whose own work on the main thread is a hitch.
func hitches(by_cpu := false) -> Array[Dictionary]:
	var times := _cpu_ms if by_cpu else _ms
	var key := "cpu_ms" if by_cpu else "ms"
	var usual_key := "usual_cpu_ms" if by_cpu else "usual_ms"
	var found: Array[Dictionary] = []
	for i in times.size():
		var around := times.slice(maxi(i - NEIGHBOURS, 0), i + NEIGHBOURS + 1)
		around.sort()
		var usual := around[around.size() / 2]
		if times[i] > usual * 2.0 and times[i] > usual + HITCH_MS:
			var record := _records[i]
			record[usual_key] = usual
			found.append(record)
	found.sort_custom(func(a, b): return a[key] - a[usual_key] > b[key] - b[usual_key])
	return found


## Percentiles of the frame time, and how uneven it is: `step_ms` is the mean
## change from one frame to the next, `lost_ms_per_minute` what hitches cost.
func summary() -> Dictionary:
	var sorted := _ms.duplicate()
	sorted.sort()
	var at := func(p: float) -> float: return sorted[int((sorted.size() - 1) * p)]
	var cpu := _cpu_ms.duplicate()
	cpu.sort()
	var cpu_at := func(p: float) -> float: return cpu[int((cpu.size() - 1) * p)]
	var cpu_lost := 0.0
	var cpu_found := hitches(true)
	for hitch in cpu_found:
		cpu_lost += hitch.cpu_ms - hitch.usual_cpu_ms
	var step := 0.0
	var total := 0.0
	var over := {"6.94": 0, "16.7": 0, "33.3": 0, "100": 0}
	for i in _ms.size():
		total += _ms[i]
		if i > 0:
			step += absf(_ms[i] - _ms[i - 1])
		for limit: String in over:
			if _ms[i] > float(limit):
				over[limit] += 1
	var lost := 0.0
	var found := hitches()
	for hitch in found:
		lost += hitch.ms - hitch.usual_ms
	var minutes := total / 60000.0
	var compiled := {}
	for kind: String in _compiles:
		compiled[kind] = _compiles[kind] - _first_compiles[kind]
	var parts := {}
	for record in _records:
		for part: String in record.parts:
			parts[part] = parts.get(part, 0.0) + record.parts[part] / _records.size()
	return {
		"parts": parts,
		"frames": _ms.size(),
		"median_ms": at.call(0.5),
		"p95_ms": at.call(0.95),
		"p99_ms": at.call(0.99),
		"p999_ms": at.call(0.999),
		"worst_ms": at.call(1.0),
		"step_ms": step / maxf(_ms.size() - 1, 1.0),
		"frames_over_ms": over,
		"hitches": found.size(),
		"hitches_per_minute": found.size() / minutes,
		"lost_ms_per_minute": lost / minutes,
		"pipelines_compiled": compiled,
		"cpu":
		{
			"median_ms": cpu_at.call(0.5),
			"p95_ms": cpu_at.call(0.95),
			"p99_ms": cpu_at.call(0.99),
			"p999_ms": cpu_at.call(0.999),
			"worst_ms": cpu_at.call(1.0),
			"hitches": cpu_found.size(),
			"hitches_per_minute": cpu_found.size() / minutes,
			"lost_ms_per_minute": cpu_lost / minutes,
		},
	}


func print_report() -> void:
	var s := summary()
	print("\nFrame pacing, ms per frame (wall clock)")
	print(
		(
			"  median %.2f  p95 %.2f  p99 %.2f  p99.9 %.2f  worst %.1f  step to step %.2f"
			% [s.median_ms, s.p95_ms, s.p99_ms, s.p999_ms, s.worst_ms, s.step_ms]
		)
	)
	print(
		(
			"  %d hitches (%.1f a minute, %.0f ms lost a minute), frames over the limit: %s"
			% [s.hitches, s.hitches_per_minute, s.lost_ms_per_minute, s.frames_over_ms]
		)
	)
	print("  pipelines compiled while playing: ", s.pipelines_compiled)
	print("  mean frame by part: ", _largest(s.parts, 9, 0.0))
	print("Main thread's CPU time per frame, ms")
	print(
		(
			"  median %.2f  p95 %.2f  p99 %.2f  p99.9 %.2f  worst %.1f"
			% [s.cpu.median_ms, s.cpu.p95_ms, s.cpu.p99_ms, s.cpu.p999_ms, s.cpu.worst_ms]
		)
	)
	print(
		(
			"  %d hitches of its own (%.1f a minute, %.0f ms lost a minute)"
			% [s.cpu.hitches, s.cpu.hitches_per_minute, s.cpu.lost_ms_per_minute]
		)
	)
	_print_hitches("Hitches, longest first", hitches().slice(0, 15), "ms", "usual_ms")
	_print_hitches(
		"Hitches by the main thread's CPU time, longest first",
		hitches(true).slice(0, 25),
		"cpu_ms",
		"usual_cpu_ms"
	)


func _print_hitches(title: String, found: Array, key: String, usual_key: String) -> void:
	print("\n", title)
	for hitch: Dictionary in found:
		print(
			(
				"  %6.1f ms (usually %.1f) at %5.1f s  %s"
				% [hitch[key], hitch[usual_key], hitch.at, _largest(hitch.parts, 4, 0.5)]
			)
		)
		for line: Array in [
			["events", ", ".join(PackedStringArray(hitch.events))],
			["systems", _largest(hitch.systems, 5, 0.8)],
			["subtrees", _largest(hitch.subtrees, 4, 0.8)],
			["scenes", str(hitch.scenes) if not hitch.scenes.is_empty() else ""],
			["compiled", str(hitch.compiled) if not hitch.compiled.is_empty() else ""],
			["allocated", "%d KB" % hitch.allocated_kb if hitch.allocated_kb > 512 else ""],
		]:
			if line[1] != "":
				print("            %s: %s" % line)


## The largest entries of `costs` of at least `least` ms, as text.
static func _largest(costs: Dictionary, count: int, least: float) -> String:
	var names := costs.keys().filter(func(n): return costs[n] >= least)
	names.sort_custom(func(a, b): return costs[a] > costs[b])
	var parts := PackedStringArray()
	for name: String in names.slice(0, count):
		parts.append("%s %.1f" % [name, costs[name]])
	return ", ".join(parts)
