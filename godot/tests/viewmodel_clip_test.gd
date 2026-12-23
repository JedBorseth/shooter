extends SceneTree
## Headless test that the first-person weapon and arms stay out of the
## player's eye and bend as a person's do: the guns whose receivers sit closest
## to the eye reload while aiming, standing and jumping, with nothing cut open
## by the near plane, and the crawl and a climb plant the support hand without
## folding the wrist. viewmodel_clip_audit.gd plays every weapon through more.
## Run from the repo root:
##   godot --headless --path godot --script res://tests/viewmodel_clip_test.gd

const Probe := preload("res://tests/viewmodel_probe.gd")

const RELOADS := ["m4", "ak47", "pdw9", "cq10", "lsw6"]
## The furthest a planted hand's wrist may bend (degrees). It folded to 90.
const MOST_BEND := 70.0

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var probe := Probe.new()
	await probe.set_up(self)
	for weapon: String in RELOADS:
		await probe.draw(weapon)
		var worst: Dictionary = await probe.play("reload_ads_jump")
		_check(
			worst.frames > 20 and worst.holes == 0,
			"%s reloads aimed, jumping: %s" % [weapon, Probe.describe(worst)]
		)
	await probe.draw("m4")
	for scenario: String in ["crawl", "climb", "reload_jump"]:
		var worst: Dictionary = await probe.play(scenario)
		_check(worst.holes == 0, "m4 %s: %s" % [scenario, Probe.describe(worst)])
		if scenario != "reload_jump":
			_check(
				worst.wrist[1] > 0.0 and worst.wrist[1] <= MOST_BEND,
				"m4 %s: the support wrist bends %.0f degrees" % [scenario, worst.wrist[1]]
			)
	print("viewmodel clip test: %d failure(s)" % _failures)
	quit(1 if _failures else 0)


func _check(ok: bool, description: String) -> void:
	print("%s %s" % ["PASS" if ok else "FAIL", description])
	if not ok:
		_failures += 1
