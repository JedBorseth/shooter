extends SceneTree
## The title screen's pages, the three modes and their setup, and that the menu
## loads no gameplay.
## godot --headless --path godot --script res://tests/title_screen_test.gd

const HudShapes := preload("res://scripts/ui/hud_shapes.gd")

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var narrow := HudShapes.banner_points(Rect2(790, 200, 20, 64), 10.0)
	_check(
		Geometry2D.triangulate_polygon(narrow).size() == 6,
		"the match banner can draw the narrow diamond at the start of its reveal"
	)
	var launch_scene: String = ProjectSettings.get_setting("application/run/main_scene")
	_check(launch_scene == "res://scenes/title_screen.tscn", "launch scene is the title screen")
	var error := change_scene_to_file(launch_scene)
	_check(error == OK, "title screen loads")
	await process_frame
	await process_frame
	var title := current_scene
	if title == null:
		_finish()
		return
	var build_label := (title.get_node("Margin/Layout/Footer/Build") as Label).text
	_check(
		not GameBuild.build().is_empty() and GameBuild.build() in build_label,
		"the title screen shows the build, got %s" % build_label
	)
	var menu := title.get_node("Margin/Layout/Menu")
	var shown := func() -> Array:
		return menu.get_children().filter(
			func(node: Node) -> bool: return node is Button and node.visible
		)
	_check(
		(
			(shown.call() as Array).map(func(b: Button) -> String: return b.name)
			== ["LocalMatch", "JoinServer", "Options", "Quit"]
		),
		"the Multiplayer page lists Local Match, Join Server, Options, and Quit"
	)
	_check(
		(
			menu.get_children().filter(func(node: Node) -> bool: return node is Button).size()
			== 4 + 3 + 3
		),
		"the menu holds no other item: four on the first page, three in the lobby, three modes"
	)
	_check(
		(title.get_node("%Quit") as Control).get_global_rect().end.y <= 900.0,
		"every menu button fits on a 900 px screen"
	)
	_check(
		(menu.get_node("LocalMatch") as Button).has_focus(),
		"Local Match has keyboard focus at launch"
	)
	_check(
		String(title.get_node("Margin/Layout/MapCard").get("_header")).ends_with("OBJECTIVE"),
		"the map card names the lobby mode's kind"
	)
	_check(
		(
			title.get_node("Margin/Layout/Status").text
			== "Play any mode against bots on this machine."
		),
		"the status describes the focused route"
	)
	_check(not (menu.get_node("JoinServer") as Button).disabled, "Join Server is available")
	var options_button := title.get_node("%Options") as Button
	_check(not options_button.disabled, "Options is available on the main menu")
	options_button.pressed.emit()
	await process_frame
	var options_menu: CanvasLayer = title.get_node_or_null("PauseMenu")
	_check(
		options_menu != null and options_menu.is_open(),
		"Options opens directly from the title screen"
	)
	_check(not paused, "title options never pause the scene tree")
	if options_menu != null:
		_check(
			options_menu.get_node("%SettingsPage").visible, "title options goes straight to tabs"
		)
		_check(not options_menu.get_node("%MainPage").visible, "title options has no pause actions")
		options_menu.get_node("%BackButton").pressed.emit()
		await process_frame
		_check(options_button.has_focus(), "Back returns focus to Options")
		_check(Input.mouse_mode == Input.MOUSE_MODE_VISIBLE, "Back keeps the menu cursor free")
	# Local Match opens the lobby: Start Game, Game Mode, Setup Game.
	(menu.get_node("LocalMatch") as Button).pressed.emit()
	await process_frame
	_check(
		(
			(shown.call() as Array).map(func(b: Button) -> String: return b.name)
			== ["StartGame", "GameMode", "SetupGame"]
		),
		"Local Match opens the lobby"
	)
	_check((menu.get_node("StartGame") as Button).has_focus(), "the lobby focuses Start Game")
	_check(title.get_node("Frame").get("title") == "Local Match", "the header names the lobby")
	_check(
		title.get_node("Margin/Layout/Footer/BackPrompt").visible, "the lobby's footer offers Back"
	)
	_check(
		title.get_node("Margin/Layout/Status").text == "6v6  ·  Normal Bots",
		"Start Game describes the lobby's match"
	)
	(menu.get_node("GameMode") as Button).pressed.emit()
	await process_frame
	var routes: Array = shown.call()
	_check(
		(
			routes.map(func(b: Button) -> String: return b.name)
			== ["Hardpoint", "SearchAndDestroy", "Domination"]
		),
		"Game Mode lists the three modes"
	)
	var hardpoint := menu.get_node("Hardpoint") as Button
	_check(hardpoint.has_focus(), "the mode list focuses the lobby's mode")
	_check(
		hardpoint.theme_type_variation == &"FrontMenuItemCurrent",
		"the lobby's mode wears the plate"
	)
	_cancel()
	await process_frame
	_check(
		(menu.get_node("GameMode") as Button).has_focus(),
		"Back leaves the mode list for the lobby, on Game Mode"
	)
	_cancel()
	await process_frame
	_check(
		(menu.get_node("LocalMatch") as Button).has_focus(),
		"Back leaves the lobby for the Multiplayer page, on Local Match"
	)
	_cancel()
	await process_frame
	_check(
		(menu.get_node("LocalMatch") as Button).has_focus(), "Back on the Multiplayer page stays"
	)
	var setup_game := menu.get_node("SetupGame") as Button
	var setup := await _setup_for(menu, hardpoint)
	_check(setup != null, "Hardpoint opens its setup")
	_check(title.get_node("Margin").visible, "the setup is a card beside the menu")
	_check(
		setup_game.theme_type_variation == &"FrontMenuItemCurrent",
		"Setup Game wears the plate while its panel is open"
	)
	if setup != null:
		var options: Dictionary = setup.options()
		_check(
			(
				options
				== {"mode": "hardpoint", "map": "breakwater", "bots": 11, "bot_skill": "normal"}
			),
			"the default local match is Hardpoint on Breakwater with normal bots, got %s" % options
		)
		_check(
			(
				(setup.get("_map_title") as Label).text == "Breakwater"
				and (setup.get("_picture") as TextureRect).texture != null
			),
			"the card shows Breakwater and its picture"
		)
		var skill := setup.find_child("BotSkill", true, false)
		_check(skill.call("item_count") == 3, "bots play Easy, Normal, or Hard")
		skill.call("choose", 2)
		_check(setup.options()["bot_skill"] == "hard", "the bot skill changes")
		setup.back_requested.emit()
		await process_frame
		_check(title.get_node_or_null("TdmSetup") == null, "Back closes the setup")
		_check(setup_game.has_focus(), "Back returns focus to Setup Game")
		_check(
			setup_game.theme_type_variation == &"FrontMenuItem",
			"closing the setup clears the plate"
		)
		(menu.get_node("StartGame") as Button).grab_focus()
		await process_frame
		_check(
			title.get_node("Margin/Layout/Status").text == "6v6  ·  Hard Bots",
			"the lobby keeps the skill chosen in its setup"
		)
		var card := title.get_node("Margin/Layout/MapCard")
		_check(
			(
				String(card.get("_title")) == "Breakwater"
				and String(card.get("_subtitle")) == "Hardpoint"
			),
			"the lobby's card shows the map and the mode"
		)
		setup_game.pressed.emit()
		await process_frame
		skill = title.get_node("TdmSetup").find_child("BotSkill", true, false)
		_check(
			skill.get("selected") == 2 and skill.get("default_index") == 1,
			"reopened, the setup keeps the choice and its starred default"
		)
	title.call("_open_setup", "dom")
	await process_frame
	var cards := title.get_children().filter(
		func(node: Node) -> bool: return node.name == "TdmSetup"
	)
	_check(
		cards.size() == 1 and cards[0].get("mode") == "dom",
		"opening another mode's setup replaces the open card"
	)
	cards[0].back_requested.emit()
	await process_frame
	for entry: Array in [["SearchAndDestroy", "snd"], ["Domination", "dom"]]:
		setup = await _setup_for(menu, menu.get_node(entry[0]) as Button)
		_check(setup != null, "%s opens its setup" % entry[0])
		if setup == null:
			continue
		_check(setup.options()["mode"] == entry[1], "and starts %s" % entry[1])
		setup.back_requested.emit()
		await process_frame
		_check(setup_game.has_focus(), "Back returns focus to Setup Game")
	for i in 5:
		await process_frame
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
	# Leaving a local match returns to the lobby, with its mode and rules.
	var net := root.get_node("Net")
	net.set("lobby", {"mode": "dom", "picks": {"dom": {"bot_skill": 0}}})
	net.set("return_to_lobby", true)
	change_scene_to_file("res://scenes/title_screen.tscn")
	await process_frame
	await process_frame
	var back := current_scene
	_check(
		(back.get_node("Margin/Layout/Menu/StartGame") as Button).has_focus(),
		"a local match's end returns to the lobby on Start Game"
	)
	_check(not net.get("return_to_lobby"), "the title screen clears the return flag")
	_check(
		(back.get_node("Margin/Layout/Status") as Label).text == "6v6  ·  Easy Bots",
		"the lobby keeps its mode and rules through a match"
	)
	_finish()


## Opens `mode_button`'s setup the way a player does: Local Match if on the
## Multiplayer page, Game Mode, the mode (back to the lobby), Setup Game.
func _setup_for(menu: Node, mode_button: Button) -> Node:
	if not (menu.get_node("GameMode") as Button).visible:
		(menu.get_node("LocalMatch") as Button).pressed.emit()
		await process_frame
	(menu.get_node("GameMode") as Button).pressed.emit()
	await process_frame
	mode_button.pressed.emit()
	await process_frame
	_check(
		(menu.get_node("StartGame") as Button).has_focus(),
		"choosing %s returns to the lobby on Start Game" % mode_button.text
	)
	(menu.get_node("SetupGame") as Button).pressed.emit()
	await process_frame
	return current_scene.get_node_or_null("TdmSetup")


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
