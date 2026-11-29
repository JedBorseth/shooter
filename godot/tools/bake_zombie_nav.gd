extends SceneTree
## Bakes Warehouse's Zombies navigation mesh as the server does at map load
## and writes it as the sim tests' fixture
## (rust/sim/tests/data/warehouse.navsoup), with the windows, doors, zombie
## spawns, and hound spots the tests link and walk. Run it again whenever
## Warehouse's collision or Zombies layout changes:
##   godot --headless --path godot --script res://tools/bake_zombie_nav.gd

const MAP := "res://scenes/warehouse.tscn"
const OUT := "res://../rust/sim/tests/data/warehouse.navsoup"
## The nodes the dedicated server strips from a map before it runs it.
const CLIENT_ONLY := ["Player", "HUD", "PauseMenu", "Targets", "Sentry", "Director"]


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var map := (load(MAP) as PackedScene).instantiate()
	for node_name: String in CLIENT_ONLY:
		var node := map.get_node_or_null(node_name)
		if node != null:
			node.free()
	root.add_child(map)
	await physics_frame
	await physics_frame
	var debug: Node = ClassDB.instantiate("ZombieNavDebug")
	map.add_child(debug)
	var path := ProjectSettings.globalize_path(OUT)
	if not debug.call("save_soup", map, path):
		push_error("bake_zombie_nav: the bake failed")
		quit(1)
		return
	var text := FileAccess.get_file_as_string(path)
	var header := (
		"# Warehouse's Zombies layout baked by godot/tools/bake_zombie_nav.gd"
		+ " (ZombieNavDebug.save_soup, as the server bakes it).\n"
	)
	var lines := text.split("\n", true, 1)
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(lines[0] + "\n" + header + (lines[1] if lines.size() > 1 else ""))
	file.close()
	print("bake_zombie_nav: wrote ", path)
	quit(0)
