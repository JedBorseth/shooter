extends RefCounted
## Finds what a part of the picture or the client costs, inside one run of the
## CPU benchmark (`cpu_bench.gd -- --ablate shadows,hud`): turns the part off
## for half a second, back on for half a second, and so on through the list,
## and compares each stretch without it with the stretches either side. Runs
## differ from one another by more than most parts cost; neighbouring half
## seconds of one run differ far less.

## How long a part stays off, and how much of each stretch is thrown away
## while the change settles.
const STRETCH_USEC := 500_000
const SETTLE_USEC := 100_000

const PARTS: Array[String] = [
	"cpu", "process", "deferred", "physics", "draw", "other", "ms", "gpu", "calls"
]

var _names: PackedStringArray
var _tree: SceneTree
var _scene: Node
var _stretches: Array[Dictionary] = []
var _until := 0
var _settled := 0
var _sums := {}
var _frames := 0
var _undo: Array[Callable] = []
var _current := ""
var _turn := 0


func _init(names: PackedStringArray, tree: SceneTree) -> void:
	_names = names
	_tree = tree
	_scene = tree.current_scene


## Counts a finished frame, and turns the next part off or back on when the
## stretch is over.
func frame(parts: Dictionary, deferred_ms: float) -> void:
	var now := Time.get_ticks_usec()
	if now >= _until:
		if _frames > 0:
			for key: String in _sums:
				_sums[key] /= _frames
			_stretches.append({"name": _current, "at": now, "sums": _sums})
		for undo in _undo:
			undo.call()
		_undo.clear()
		_current = ""
		if _turn % 2 == 1:
			_current = _names[(_turn / 2) % _names.size()]
			_take_out(_current)
		_turn += 1
		_sums = {}
		_frames = 0
		_settled = now + SETTLE_USEC
		_until = now + STRETCH_USEC
		return
	if now < _settled:
		return
	var vp := _tree.root.get_viewport_rid()
	var row := {
		"cpu": parts.process + parts.draw + parts.physics + parts.other,
		"process": parts.process,
		"deferred": deferred_ms,
		"physics": parts.physics,
		"draw": parts.draw,
		"other": parts.other,
		"ms": parts.process + parts.draw + parts.physics + parts.other + parts.waiting,
		"gpu": RenderingServer.viewport_get_measured_render_time_gpu(vp),
		"calls":
		float(
			RenderingServer.get_rendering_info(
				RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME
			)
		),
	}
	for key: String in row:
		_sums[key] = _sums.get(key, 0.0) + row[key]
	_frames += 1


## Part name to [mean saving, its standard error] per column, over the
## stretches it was out for.
func report() -> Dictionary:
	var found := {}
	for i in range(1, _stretches.size() - 1):
		var out := _stretches[i]
		if out.name == "" or _stretches[i - 1].name != "" or _stretches[i + 1].name != "":
			continue
		var rows: Dictionary = found.get_or_add(out.name, {})
		for key in PARTS:
			var beside: float = (_stretches[i - 1].sums[key] + _stretches[i + 1].sums[key]) / 2.0
			rows.get_or_add(key, []).append(beside - out.sums[key])
	var result := {}
	for name: String in found:
		result[name] = {"stretches": found[name].cpu.size()}
		for key in PARTS:
			result[name][key] = _mean_and_error(found[name][key])
	var base := {}
	for key in PARTS:
		var all := []
		for s in _stretches:
			if s.name == "":
				all.append(s.sums[key])
		base[key] = _mean_and_error(all)
	result["(nothing out)"] = base
	return result


func print_report() -> void:
	var rows := report()
	print("\nWhat each part costs, ms per frame (± standard error), and draw calls")
	print("  %-16s" % "part", "".join(PackedStringArray(PARTS.map(func(p): return "%16s" % p))))
	for name: String in rows:
		var line := "  %-16s" % name
		for key in PARTS:
			var cell: Array = rows[name][key]
			var form := "%9.0f ±%5.0f" if key == "calls" else "%9.3f ±%5.3f"
			line += form % cell
		print(line)


func _mean_and_error(values: Array) -> Array:
	var mean := 0.0
	for v: float in values:
		mean += v / values.size()
	var spread := 0.0
	for v: float in values:
		spread += (v - mean) ** 2
	return [mean, sqrt(spread / maxf(values.size() - 1, 1.0) / maxi(values.size(), 1))]


func _change(object: Object, property: StringName, value: Variant) -> void:
	if object == null:
		return
	var old: Variant = object.get(property)
	object.set(property, value)
	_undo.append(
		func() -> void:
			if is_instance_valid(object):
				object.set(property, old)
	)


func _hide(path: String) -> void:
	_change(_scene.get_node_or_null(path), &"visible", false)


func _take_out(name: String) -> void:
	var env: Environment = _tree.root.get_world_3d().environment
	if env == null:
		var node := _scene.get_node_or_null("WorldEnvironment")
		env = node.environment if node != null else null
	match name:
		"control":
			pass
		"hud":
			for layer in _scene.find_children("*", "CanvasLayer", true, false):
				_change(layer, &"visible", false)
		"minimap":
			_hide("TdmHud/Minimap")
		"zone":
			for layer in _scene.get_node("HardpointView").find_children(
				"*", "CanvasLayer", true, false
			):
				_change(layer, &"visible", false)
		"bodies":
			for node in _scene.get_children():
				if node.name.begins_with("Remote"):
					_change(node, &"visible", false)
		"viewmodel":
			_hide("Player/Camera/Viewmodel")
		"dust":
			_hide("Player/AmbientDust")
		"effects":
			_hide("Player/CombatEffects")
			_hide("Effects")
			_hide("Decals")
			_hide("CorpseYard")
		"combat":
			_hide("Player/CombatEffects")
		"marks":
			_hide("Effects")
			_hide("Decals")
		"corpses":
			_hide("CorpseYard")
		"props":
			_hide("Props")
		"map":
			_hide("Breakwater")
		"city":
			_hide("City")
		"shadows":
			_change(_scene.get_node_or_null("Sun"), &"shadow_enabled", false)
		"splits2":
			_change(
				_scene.get_node_or_null("Sun"),
				&"directional_shadow_mode",
				DirectionalLight3D.SHADOW_PARALLEL_2_SPLITS
			)
		"zonewalls":
			_hide("HardpointView")
		"zonedecal":
			_hide("HardpointView/ZoneOutline")
		"sun":
			_hide("Sun")
		"occlusion":
			_change(_tree.root, &"use_occlusion_culling", false)
		"ssao":
			_change(env, &"ssao_enabled", false)
		"glow":
			_change(env, &"glow_enabled", false)
		"fog":
			_change(env, &"fog_enabled", false)
		"smaa":
			_change(_tree.root, &"screen_space_aa", Viewport.SCREEN_SPACE_AA_DISABLED)
		"fxaa":
			_change(_tree.root, &"screen_space_aa", Viewport.SCREEN_SPACE_AA_FXAA)
		"world3d":
			_change(_tree.root, &"disable_3d", true)
		_:
			push_error("cpu bench: no part called " + name)
