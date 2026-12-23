extends SceneTree
## Measures the first-person weapon and arms against the eye: plays every
## weapon through reloads, jumps, aiming, and the crawl, and on each frame
## looks for a surface cut open by the viewmodel's near plane inside the view
## (the player sees into the gun or the sleeve through the hole), and for a
## wrist bent past what a person's does. Prints one line per
## weapon and scenario.
## Headless, no GPU needed:
##   godot --headless --fixed-fps 60 --path godot \
##     --script res://tests/viewmodel_clip_audit.gd
## WEAPONS=m4,ak47 and SCENARIOS=crawl,reload_jump run only some.

const Probe := preload("res://tests/viewmodel_probe.gd")

const WEAPONS := [
	"m4",
	"ak47",
	"br3",
	"m40",
	"m870",
	"lsw6",
	"pdw9",
	"m1911",
	"cq10",
	"bp9",
	"kr12",
	"dm7",
	"sg12",
	"rl4"
]
const SCENARIOS := [
	"idle",
	"move",
	"jump",
	"ads",
	"ads_jump",
	"reload",
	"reload_empty",
	"reload_jump",
	"reload_empty_jump",
	"reload_ads",
	"reload_ads_jump",
	"reload_crouch",
	"reload_prone",
	"prone",
	"crawl",
	"slide",
	"climb"
]


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var probe := Probe.new()
	await probe.set_up(self)
	var weapons: Array = _list("WEAPONS", WEAPONS)
	var scenarios: Array = _list("SCENARIOS", SCENARIOS)
	for weapon: String in weapons:
		await probe.draw(weapon)
		for scenario: String in scenarios:
			var worst: Dictionary = await probe.play(scenario)
			print("audit %-6s %-18s %s" % [weapon, scenario, Probe.describe(worst)])
	quit()


func _list(variable: String, all: Array) -> Array:
	var only := OS.get_environment(variable)
	return all if only.is_empty() else Array(only.split(","))
