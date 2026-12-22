extends SceneTree
## Headless test of what a smoke grenade's cloud hides: where the simulation
## says it blocks sight (`equipment::smoke_blocks`), the picture shows none of
## what is behind; where it does not, no less than the light that gets through.
##
## Nothing draws in a headless run, so this runs the shaders' own rule, the
## functions in `shaders/smoke_depth.gdshaderinc`, by turning their source into
## GDScript, against the simulation's, over random lines through clouds of
## every age, and checks that the shaders that draw the cloud use them.
## Run from the repo root:
##   godot --headless --path godot --script res://tests/smoke_rule_test.gd

const CLOUD := preload("res://scenes/effects/smoke_screen.tscn")
const RULE := "res://shaders/smoke_depth.gdshaderinc"
const LINES := 4000
## Ages through growing, hanging, thinning, and clearing.
const AGES: Array[float] = [0.05, 0.3, 1.0, 2.0, 8.0, 13.5, 14.8, 15.3, 15.7, 15.95]
## Lines this near the threshold may fall either side of it: the simulation
## counts in 32 bits, this test in 64.
const ROUNDING := 1e-3

var _failures: PackedStringArray = []


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var rule := _translated(FileAccess.get_file_as_string(RULE))
	_check(rule != null, "the shaders' rule reads as GDScript")
	if rule == null:
		_finish()
		return
	_check_lines(rule)
	_check_ramp(rule)
	_check_wisps(rule)
	_check_shaders()
	_finish()


## The shaders' sum is the simulation's, opaque exactly where it blocks sight,
## and the point that hides what is behind it is where it starts to.
func _check_lines(rule: Object) -> void:
	var cloud := CLOUD.instantiate() as Node3D
	root.add_child(cloud)
	cloud.global_position = Vector3(20, 0.1, -7)
	var centre: Vector3 = cloud.global_position + Vector3.UP * cloud.HEIGHT
	var core := cloud.get_node("Core") as MeshInstance3D
	var random := RandomNumberGenerator.new()
	random.seed = 7
	var blocked := 0
	var open := 0
	var wrong := {"sum": 0, "leaks": 0, "hides": 0, "wall": 0}
	for age in AGES:
		cloud.start(age, 0.0)
		var radius: float = core.get_instance_shader_parameter(&"radius")
		var density: float = core.get_instance_shader_parameter(&"density")
		for i in LINES:
			var eye := centre + _within(random, radius * 2.5)
			var to := centre + _within(random, radius * (1.0 if i % 2 == 0 else 2.5))
			var ray := (to - eye).normalized()
			var mid := (centre - eye).dot(ray)
			var off := eye + ray * mid - centre
			var smoke: float = rule.smoke_along(off, mid, eye.distance_to(to), radius, density)
			var simulated: float = CombatEffects.smoke_depth(centre, age, eye, to)
			if absf(smoke - simulated) > ROUNDING:
				wrong["sum"] += 1
			if absf(simulated - rule.SMOKE_OPAQUE) < ROUNDING:
				continue
			var cover: float = rule.smoke_cover(smoke, random.randf())
			var reach: float = rule.smoke_reach(off, mid, radius, density)
			var walled := reach >= 0.0 and reach < eye.distance_to(to)
			if CombatEffects.smoke_blocks(centre, age, eye, to):
				blocked += 1
				wrong["leaks"] += int(cover != 1.0)
				# Just past where sight is blocked, the core alone hides it.
				wrong["wall"] += int(not walled and simulated > rule.SMOKE_OPAQUE + 0.05)
			else:
				open += 1
				wrong["hides"] += int(cover >= 1.0)
				wrong["wall"] += int(walled)
	_check(blocked > 5000 and open > 5000, "%d lines blocked, %d open" % [blocked, open])
	_check(wrong["sum"] == 0, "the picture's sum is the simulation's (%d off)" % wrong["sum"])
	_check(wrong["leaks"] == 0, "nothing shows where sight is blocked (%d do)" % wrong["leaks"])
	_check(wrong["hides"] == 0, "something shows where it is not (%d hidden)" % wrong["hides"])
	_check(wrong["wall"] == 0, "depth is written where sight is blocked (%d off)" % wrong["wall"])
	cloud.free()


## Below the threshold the smoke covers no more than the light it stops, until
## the last of the way, and never jumps.
func _check_ramp(rule: Object) -> void:
	for lobes: float in [0.0, 0.5, 1.0]:
		var last := 0.0
		var steepest := 0.0
		var most := 0.0
		for i in range(1, 2400):
			var smoke := i * 0.001
			var cover: float = rule.smoke_cover(smoke, lobes)
			steepest = maxf(steepest, absf(cover - last))
			if smoke < rule.SMOKE_OPAQUE * rule.SMOKE_CLOSING:
				most = maxf(most, cover - (1.0 - exp(-smoke)))
			_check(cover >= last, "thicker smoke never shows more (at %.3f)" % smoke)
			last = cover
		_check(steepest < 0.005, "smoke closes without a jump (%.4f)" % steepest)
		_check(most < 1e-6, "smoke that can be seen through hides no more than its light")


## The wisps outside the ball cover no more than a third of anything, are the
## same from either end of a line, and stop short of whoever stands before them.
func _check_wisps(rule: Object) -> void:
	var random := RandomNumberGenerator.new()
	random.seed = 11
	var most := 0.0
	var apart := 0.0
	var early := 0.0
	var drawn := [0, 0]
	for i in LINES * 4:
		var radius := random.randf_range(1.0, 5.0)
		var foot := -1.6
		var a := _within(random, radius * 2.5)
		var b := _within(random, radius * 2.5)
		a.y = maxf(a.y, foot + 0.05)
		b.y = maxf(b.y, foot)
		var lobe := random.randf()
		var there := _wisps(rule, a, b, radius, foot, lobe)
		var back := _wisps(rule, b, a, radius, foot, lobe)
		for k in 2:
			most = maxf(most, there[k])
			apart = maxf(apart, absf(there[k] - back[k]))
			drawn[k] += int(there[k] > 0.05)
		# Someone on the near side of all of it, seen from further out.
		var near := a.normalized() * radius * 1.4
		var before := _wisps(rule, near * 1.5, near, radius, foot, lobe)
		early = maxf(early, maxf(before[0], before[1]))
	_check(drawn.min() > 200, "lines pass the wisps and the skirt (%s)" % [drawn])
	_check(most <= 0.35 + 1e-6, "wisps hide a third at most (%.3f)" % most)
	_check(apart < 1e-3, "and as much from either end (%.5f apart)" % apart)
	_check(early == 0.0, "and nothing in front of them (%.3f)" % early)


## What the wisps round the ball, and the skirt, cover between two points about
## the cloud's middle.
func _wisps(rule: Object, eye: Vector3, to: Vector3, r: float, foot: float, lobe: float) -> Array:
	var ray := (to - eye).normalized()
	var mid := -eye.dot(ray)
	var off := eye + ray * mid
	var reach := eye.distance_to(to)
	var miss := off.length()
	if miss >= r * rule.SMOKE_WIDEST:
		return [0.0, 0.0]
	var low: float = rule.smoke_skirt_end(-1.0, miss, off.y, ray.y, r, foot)
	var high: float = rule.smoke_skirt_end(1.0, miss, off.y, ray.y, r, foot)
	var ground := off + ray * (low + high) * 0.5
	var away := Vector2(ground.x, ground.z).length()
	return [
		rule.smoke_fringe(miss, mid, reach, r, lobe),
		rule.smoke_skirt(low, high, away, mid, reach, r, foot, lobe),
	]


## The shaders that draw the cloud take their opacity and depth from the rule.
func _check_shaders() -> void:
	var core := _code("res://shaders/smoke_core.gdshader")
	_check(core.count("ALPHA =") == 1, "the core sets its opacity once")
	_check(
		(
			core.contains("cover = smoke_cover(smoke, lobes);")
			and core.contains("ALPHA = max(cover, wisps);")
			and core.count("cover =") == 1
		),
		"the core covers by the rule, and its wisps never add to that"
	)
	_check(
		core.count("wisps = ") == 3 and core.contains("wisps = smoke_fringe("),
		"nothing but the rule's wisps lies outside the ball"
	)
	_check(
		core.contains("smoke = smoke_along(off, mid, reach, radius, density);"),
		"the core adds up the whole of the smoke"
	)
	var wall := _code("res://shaders/smoke_wall.gdshader")
	_check(
		wall.contains("reach = smoke_reach(off, mid, radius, density);"),
		"the wall stands where the rule blocks sight"
	)
	var cloud := CLOUD.instantiate()
	var mesh := (cloud.get_node("Core") as MeshInstance3D).mesh as SphereMesh
	var next := (mesh.material as ShaderMaterial).next_pass as ShaderMaterial
	_check(
		next != null and next.shader.resource_path.ends_with("smoke_wall.gdshader"),
		"the cloud draws its wall"
	)
	cloud.free()


func _within(random: RandomNumberGenerator, reach: float) -> Vector3:
	return (
		Vector3(random.randf_range(-1, 1), random.randf_range(-1, 1), random.randf_range(-1, 1))
		* reach
	)


## A shader's source without its comments.
func _code(path: String) -> String:
	return RegEx.create_from_string("//[^\\n]*").sub(FileAccess.get_file_as_string(path), "", true)


## Shader functions of numbers and vectors as an object with the same ones.
func _translated(source: String) -> Object:
	var changes: Array[Array] = [
		["//[^\\n]*", ""],
		["const float (\\w+) = ", "const $1 := "],
		["(?m)^float (\\w+)\\((.*)\\) \\{", "func $1($2) -> float:"],
		["vec3 (\\w+)([,)])", "$1: Vector3$2"],
		["float (\\w+)([,)])", "$1: float$2"],
		["for \\(int (\\w+) = 0; \\w+ < (\\d+); \\w+\\+\\+\\) \\{", "for $1 in $2:"],
		["\\} else \\{", "else:"],
		["if \\((.*)\\) \\{", "if $1:"],
		["(?m)^\\t*\\}$", ""],
		["float (\\w+) = ", "var $1: float = "],
		["\\|\\|", "or"],
		["&&", "and"],
		[";", ""],
	]
	for change in changes:
		source = RegEx.create_from_string(change[0]).sub(source, change[1], true)
	var script := GDScript.new()
	script.source_code = (
		(
			"extends RefCounted\n%s\n"
			+ "func dot(a: Vector3, b: Vector3) -> float:\n\treturn a.dot(b)\n"
			+ "func mix(a: float, b: float, t: float) -> float:\n\treturn lerpf(a, b, t)\n"
		)
		% source
	)
	return script.new() if script.reload() == OK else null


func _check(ok: bool, what: String) -> void:
	if not ok:
		_failures.append(what)
		print("FAIL: ", what)


func _finish() -> void:
	print("smoke rule test: %d failure(s)" % _failures.size())
	quit(1 if _failures.size() > 0 else 0)
