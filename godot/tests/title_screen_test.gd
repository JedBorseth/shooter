extends SceneTree
## The title screen: one page with the three modes, bot difficulty, and four
## buttons; it remembers the last mode and difficulty; the pages it opens come
## back to it; and the menu loads no gameplay.
## godot --headless --path godot --script res://tests/title_screen_test.gd

const HudShapes := preload("res://scripts/ui/hud_shapes.gd")
const MatchOptions := preload("res://scripts/match_options.gd")

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var narrow := HudShapes.banner_points(Rect2(790, 200, 20, 64), 10.0)
	_check(
		Geometry2D.triangulate_polygon(narrow).size() == 6,
		"the match banner can draw the narrow diamond at the start of its reveal"
	)
	var settings := root.get_node("Settings")
	settings.set("last_mode", "hardpoint")
	settings.set("bot_skill", 1)
	var launch_scene: String = ProjectSettings.get_setting("application/run/main_scene")
	_check(launch_scene == "res://scenes/title_screen.tscn", "launch scene is the title screen")
	var error := change_scene_to_file(launch_scene)
	_check(error == OK, "title screen loads")
	await process_frame
	await process_frame
	if current_scene == null:
		_finish()
		return
	_check_page(current_scene)
	_check_idle(current_scene)
	await _check_children(current_scene)
	_check_options()
	await _check_memory(settings)
	_finish()


func _check_page(title: Node) -> void:
	var stage := title.get_node("Stage")
	var build_label := (stage.get_node("Footer/Note") as Label).text
	_check(
		not GameBuild.build().is_empty() and GameBuild.build() in build_label,
		"the title screen shows the build, got %s" % build_label
	)
	var cards: Dictionary = title.get("cards")
	_check(
		cards.keys() == ["hardpoint", "snd", "dom"],
		"the three modes are cards: %s" % [cards.keys()]
	)
	for mode: String in cards:
		_check(cards[mode].get("picture") != null, "the %s card has its picture" % mode)
	_check(cards["hardpoint"].has_focus(), "Hardpoint has focus on a first launch")
	var skills: Array = title.get("skills")
	_check(
		skills.map(func(b: Button) -> String: return b.text) == ["EASY", "NORMAL", "HARD"],
		"bots play Easy, Normal, or Hard"
	)
	_check(skills[1].button_pressed, "Normal is chosen on a first launch")
	var links: Dictionary = title.get("links")
	_check(
		links.keys() == ["join", "classes", "settings", "quit"],
		"then Join Server, Classes, Settings, and Quit"
	)
	var buttons := stage.find_children("*", "Button", true, false).filter(
		func(b: Button) -> bool: return b.focus_mode != Control.FOCUS_NONE
	)
	_check(buttons.size() == 3 + 3 + 4, "the page holds no other item, got %d" % buttons.size())
	var last := 0.0
	for button: Button in buttons:
		last = maxf(last, button.get_global_rect().end.y)
	_check(last <= 900.0, "every button fits on a 900 px screen")


## The menu loads no gameplay and does no work while idle.
func _check_idle(title: Node) -> void:
	for path: String in [
		"res://scenes/main.tscn",
		"res://scenes/player.tscn",
		"res://scenes/props/target_dummy.tscn",
		"res://scenes/weapons/m4_view.tscn",
		"res://scenes/breakwater.tscn",
		"res://scenes/join_server.tscn",
	]:
		_check(not ResourceLoader.has_cached(path), "menu does not load %s" % path)
	_check(
		title.find_children("*", "Node3D", true, false).is_empty(),
		"menu contains no 3D gameplay nodes"
	)
	_check(not title.is_processing(), "the menu does no work while idle")


## Settings, Classes, and Join Server each open in one press, cover the page,
## and give focus back on Back, with one press of Escape.
func _check_children(title: Node) -> void:
	for page: Array in [["settings", "PauseMenu"], ["classes", "Classes"], ["join", "JoinServer"]]:
		var link: Button = title.get("links")[page[0]]
		link.pressed.emit()
		await process_frame
		await process_frame
		var child := title.get_node_or_null(page[1])
		_check(child != null, "%s opens in one press" % link.text)
		_check(not title.get_node("Stage").visible, "and covers the title page")
		_check(not paused, "without pausing the scene tree")
		if child == null:
			continue
		if page[0] == "settings":
			_check(child.get_node("%SettingsPage").visible, "Settings goes straight to its tabs")
			_check(not child.get_node("%MainPage").visible, "with no pause actions")
		_cancel()
		await process_frame
		await process_frame
		_check(title.get_node_or_null(page[1]) == null, "one Back closes %s" % link.text)
		_check(title.get_node("Stage").visible, "and shows the title page")
		_check(link.has_focus(), "with focus back on %s" % link.text)
		_check(Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "and the cursor still free")


## What a card starts: ranked 4v4 on Breakwater.
func _check_options() -> void:
	var expected := {"mode": "snd", "map": "breakwater", "bots": 7, "bot_skill": "hard"}
	var options := MatchOptions.options("snd", 2)
	_check(options == expected, "a card starts 4v4 with the chosen bots, got %s" % options)


## The last mode and difficulty come back on the next launch.
func _check_memory(settings: Node) -> void:
	settings.set("last_mode", "dom")
	(current_scene.get("skills")[2] as Button).pressed.emit()
	_check(settings.get("bot_skill") == 2, "picking Hard is remembered")
	change_scene_to_file("res://scenes/title_screen.tscn")
	await process_frame
	await process_frame
	_check(current_scene.get("cards")["dom"].has_focus(), "the last mode played has focus")
	_check(current_scene.get("skills")[2].button_pressed, "the last difficulty is chosen")
	settings.set("last_mode", "a mode that is gone")
	change_scene_to_file("res://scenes/title_screen.tscn")
	await process_frame
	await process_frame
	_check(
		current_scene.get("cards")["hardpoint"].has_focus(),
		"an unknown mode falls back to Hardpoint"
	)
	settings.set("last_mode", "hardpoint")
	settings.call("set_setting", &"bot_skill", 1)


## Presses and releases Back (Escape, or B on a pad).
func _cancel() -> void:
	for pressed in [true, false]:
		var event := InputEventAction.new()
		event.action = &"ui_cancel"
		event.pressed = pressed
		root.push_input(event)


func _check(condition: bool, label: String) -> void:
	print("%s %s" % ["PASS" if condition else "FAIL", label])
	if not condition:
		_failures += 1


func _finish() -> void:
	print("title screen test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)
