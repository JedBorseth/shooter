extends SceneTree
## The Zombies page uses the front-end menu and offers solo, host, and address entry.

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var title := (load("res://scenes/title_screen.tscn") as PackedScene).instantiate()
	root.add_child(title)
	current_scene = title
	await process_frame
	var menu := title.get_node("Margin/Layout/Menu")
	var entry := menu.get_node("Zombies") as Button
	var solo := menu.get_node("ZombiesSolo") as Button
	var coop := menu.get_node("ZombiesCoop") as Button
	var join := menu.get_node("JoinServer") as Button
	_check(entry.visible and not solo.visible and not coop.visible, "Zombies is a title entry")
	_check(not ResourceLoader.has_cached("res://scenes/warehouse.tscn"), "map loads on entry")
	entry.pressed.emit()
	_check(solo.visible and solo.has_focus(), "Zombies opens with Solo selected")
	_check(coop.visible and join.visible, "Zombies offers Host Co-op and Join by address")
	_check(not menu.get_node("LocalMatch").visible, "multiplayer setup is on the main page")
	title.call("_go_back")
	_check(entry.visible and entry.has_focus(), "Back returns focus to Zombies")
	quit(1 if _failures else 0)


func _check(ok: bool, description: String) -> void:
	if not ok:
		_failures += 1
		push_error(description)
