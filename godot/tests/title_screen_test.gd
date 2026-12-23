extends SceneTree
## The title screen: one page with the three modes on the map's plan, the map,
## bot difficulty, and four buttons; it remembers the last mode, map, and
## difficulty, and the maps take turns; the pages it opens come back to it; the
## page is up before the soldier behind it is read, and no map or match is.
## godot --headless --path godot --script res://tests/title_screen_test.gd

const MatchOptions := preload("res://scripts/match_options.gd")
const Maps := preload("res://scripts/maps.gd")

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var settings := root.get_node("Settings")
	settings.set("last_mode", "hardpoint")
	settings.set("bot_skill", 1)
	settings.set("map_choice", MatchOptions.ROTATE)
	settings.set("last_map", "")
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
	_check_backdrops()
	await _check_hero(current_scene)
	await _check_children(current_scene)
	_check_options()
	_check_rotation()
	await _check_maps(settings)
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
	_check(Maps.plan(Maps.DEFAULT) != null, "the map played has a plan to draw")
	var data := Maps.plan_data(Maps.DEFAULT)
	var marks := {"hardpoint": "hills", "snd": "sites", "dom": "flags"}
	for mode: String in cards:
		_check(
			cards[mode].get("map") == Maps.DEFAULT and not data.get(marks[mode], []).is_empty(),
			"the %s card shows the map with its %s" % [mode, marks[mode]]
		)
	_check(cards["hardpoint"].has_focus(), "Hardpoint has focus on a first launch")
	var maps: Dictionary = title.get("maps")
	_check(
		maps.keys() == ["breakwater", "saffron", MatchOptions.ROTATE],
		"both maps, or a turn each: %s" % [maps.keys()]
	)
	_check(maps[MatchOptions.ROTATE].button_pressed, "the maps take turns on a first launch")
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
	_check(buttons.size() == 3 + 3 + 3 + 4, "the page holds no other item, got %d" % buttons.size())
	var last := 0.0
	for button: Button in buttons:
		last = maxf(last, button.get_global_rect().end.y)
	_check(
		last <= 900.0 - ScreenFrame.FOOTER_HEIGHT,
		"every button fits over the footer of a 900 px screen"
	)


## The menus' soldiers stand in the map played next, or the one just played.
func _check_backdrops() -> void:
	for id: String in Maps.MAPS:
		_check(Maps.backdrop(id) != null, "%s has a backdrop" % id)
		_check(Maps.of_scene(Maps.scene(id)) == id, "%s is known by its scene" % id)
	_check(Maps.of_scene("") == Maps.DEFAULT, "no scene: the default map")


## The page is up before anything heavy is read for it.
func _check_idle(title: Node) -> void:
	for path: String in [
		"res://scenes/main.tscn",
		"res://scenes/player.tscn",
		"res://scenes/props/target_dummy.tscn",
		"res://scenes/weapons/m4_view.tscn",
		"res://scenes/breakwater.tscn",
		"res://scenes/saffron.tscn",
		"res://scenes/join_server.tscn",
	]:
		_check(not ResourceLoader.has_cached(path), "menu does not load %s" % path)
	_check(
		title.find_children("*", "Node3D", true, false).is_empty(),
		"the page is up before the soldier behind it"
	)


## The soldier comes in the background with the class's gun; then the page does
## no more work, and still no map, player, or match is loaded.
func _check_hero(title: Node) -> void:
	for i in 1200:
		if title.get("_hero") != null:
			break
		await process_frame
	var hero := title.get("_hero") as ShowStage
	_check(hero != null, "the soldier stands behind the page")
	if hero == null:
		return
	_check(hero.world.has_node(^"Backdrop"), "in front of the map")
	_check(not hero.world.find_children("*", "SoldierRig", true, false).is_empty(), "in person")
	var carried := ClassStore.selected()
	var slot := "primary" if String(carried.get("primary", "")) != "" else "secondary"
	_check(hero.get("_key") == carried.get(slot), "with your class's gun, %s" % carried.get(slot))
	_check(not title.is_processing(), "the page does no work once they stand")
	_check(title.get("cards")["hardpoint"].has_focus(), "and focus stays where it was")
	for path: String in [
		"res://scenes/player.tscn", "res://scenes/main.tscn", Maps.scene(Maps.DEFAULT)
	]:
		_check(not ResourceLoader.has_cached(path), "without %s" % path)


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


## What a card starts: ranked 4v4 on the map given.
func _check_options() -> void:
	var expected := {"mode": "snd", "map": "saffron", "bots": 7, "bot_skill": "hard"}
	var options := MatchOptions.options("snd", "saffron", 2)
	_check(options == expected, "a card starts 4v4 with the chosen bots, got %s" % options)


## One map stays; the rotation goes round them all from the last one played.
func _check_rotation() -> void:
	for id: String in Maps.ROTATION:
		_check(MatchOptions.next_map(id, id) == id, "%s chosen is played again" % id)
	var last := ""
	var played: Array[String] = []
	for i in Maps.ROTATION.size() + 1:
		last = MatchOptions.next_map(MatchOptions.ROTATE, last)
		played.append(last)
	_check(played == Maps.ROTATION + [Maps.ROTATION[0]], "the maps take turns: %s" % [played])
	_check(
		MatchOptions.next_map("a map that is gone", "arena") == Maps.ROTATION[0],
		"an unknown map falls back to the first"
	)


## Choosing a map puts it on the cards and behind the soldier, and is
## remembered; focus goes through the row.
func _check_maps(settings: Node) -> void:
	var title := current_scene
	var maps: Dictionary = title.get("maps")
	(maps["saffron"] as Button).button_pressed = true
	(maps["saffron"] as Button).pressed.emit()
	_check(settings.get("map_choice") == "saffron", "picking Saffron is remembered")
	for card: Button in title.get("cards").values():
		_check(card.get("map") == "saffron", "and the %s card shows it" % card.get("mode"))
	var picture := (title.get_node("Background") as TextureRect).texture
	_check(picture == Maps.backdrop("saffron"), "and so does the backdrop")
	for i in 1200:
		if title.get("_hero") != null:
			break
		await process_frame
	var hero := title.get("_hero") as ShowStage
	_check(hero != null and hero.map == "saffron", "and the soldier stands in it")
	var below: Control = title.get("cards")["dom"].get_node(
		title.get("cards")["dom"].focus_neighbor_bottom
	)
	_check(below == maps["saffron"], "down from the cards lands on the map chosen")
	_check(
		below.get_node(below.focus_neighbor_bottom) == title.get("skills")[settings.bot_skill],
		"and on to the difficulty chosen"
	)
	settings.call("set_setting", &"last_map", "breakwater")
	settings.call("set_setting", &"map_choice", MatchOptions.ROTATE)
	change_scene_to_file("res://scenes/title_screen.tscn")
	await process_frame
	await process_frame
	_check(
		current_scene.get("cards")["dom"].get("map") == "saffron",
		"after a match on Breakwater the maps' turn is Saffron's"
	)
	settings.call("set_setting", &"last_map", "")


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
