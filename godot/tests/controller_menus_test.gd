extends SceneTree
## Every menu works with a controller alone: the D-pad and left stick move
## focus (a held direction repeats), A presses, B goes back, LB/RB switch tabs,
## and a press with nothing focused finds focus instead of being lost. Moving
## and choosing sound (`MenuSounds`); a menu opening on its first item does not.
## godot --headless --path godot --script res://tests/controller_menus_test.gd

var _failures := 0
var _title: Control


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	root.get_node("Settings").set("last_mode", "hardpoint")
	change_scene_to_file("res://scenes/title_screen.tscn")
	await _frames(3)
	_title = current_scene as Control
	_check(_focused() == _card("hardpoint"), "the title screen starts on the last mode")
	await _title_navigation()
	await _lost_focus()
	await _options()
	await _classes()
	await _classes_in_match()
	await _join_server()
	await _pause_menu()
	await _captured_mouse()
	_finish()


func _title_navigation() -> void:
	var sounds: Array[StringName] = root.get_node("MenuSounds").get("played")
	_check(sounds.is_empty(), "a screen opens on its first item in silence (%s)" % [sounds])
	await _press(JOY_BUTTON_DPAD_DOWN)
	_check(_focused() == _card("snd"), "D-pad down moves to the next mode")
	_check(sounds == [&"hover"], "with one tick (%s)" % [sounds])
	await _press(JOY_BUTTON_DPAD_UP)
	_check(_focused() == _card("hardpoint"), "D-pad up moves back")
	await _press(JOY_BUTTON_DPAD_UP)
	_check(_focused() == _card("hardpoint"), "and stops at the top of the list")
	await _tilt(0.8)
	await _tilt(1.0)
	_check(_focused() == _card("snd"), "a stick tilt moves once, however far it goes")
	await _tilt(0.0)
	await _tilt(-1.0)
	await _tilt(0.0)
	_check(_focused() == _card("hardpoint"), "the stick moves up too")
	# Every control on the page can be reached: down the cards to the map in
	# use, along it, down to the difficulty in use, along it, and down again to
	# the links.
	var settings := root.get_node("Settings")
	var skill: int = settings.get("bot_skill")
	var maps: Array = current_scene.get("maps").values()
	for i in 3:
		await _press(JOY_BUTTON_DPAD_DOWN)
	_check(
		_focused() == current_scene.get("maps")[settings.get("map_choice")],
		"down from the last mode reaches the map in use"
	)
	(maps[0] as Control).grab_focus()
	for i in range(1, maps.size()):
		await _press(JOY_BUTTON_DPAD_RIGHT)
		_check(_focused() == maps[i], "right along the row reaches %s" % maps[i].name)
	await _press(JOY_BUTTON_DPAD_RIGHT)
	_check(_focused() == maps.back(), "and stops at its end")
	await _press(JOY_BUTTON_DPAD_DOWN)
	_check(_focused() == _skill(skill), "down from the map reaches the difficulty in use")
	_skill(0).grab_focus()
	for i: int in [1, 2]:
		await _press(JOY_BUTTON_DPAD_RIGHT)
		_check(_focused() == _skill(i), "right along the row reaches %s" % _skill(i).name)
	await _press(JOY_BUTTON_DPAD_RIGHT)
	_check(_focused() == _skill(2), "and stops at its end")
	await _press(JOY_BUTTON_DPAD_DOWN)
	_check(_focused() == _link("join"), "down from the difficulty reaches the buttons")
	for link: String in ["classes", "settings", "quit"]:
		await _press(JOY_BUTTON_DPAD_RIGHT)
		_check(_focused() == _link(link), "right along the row reaches %s" % _link(link).name)
	await _press(JOY_BUTTON_DPAD_UP)
	_check(_focused() == _skill(skill), "up from the buttons returns to the difficulty")
	_skill(2).grab_focus()
	await _press(JOY_BUTTON_A)
	_check(settings.get("bot_skill") == 2, "A on Hard sets the bots to Hard")
	_check(sounds[-1] == &"click", "with a click (%s)" % [sounds])
	_skill(skill).grab_focus()
	await _press(JOY_BUTTON_A)
	_check(settings.get("bot_skill") == skill, "and back")
	# Held, a direction repeats like a held key.
	_link("join").grab_focus()
	var reached := []
	var follow := func(control: Control) -> void: reached.append(control)
	root.gui_focus_changed.connect(follow)
	_pad(JOY_BUTTON_DPAD_RIGHT, true)
	await create_timer(0.7).timeout
	_pad(JOY_BUTTON_DPAD_RIGHT, false)
	await _frames(2)
	root.gui_focus_changed.disconnect(follow)
	_check(reached.size() >= 3, "holding the D-pad repeats (%d steps in 0.7 s)" % reached.size())
	var after_release := _focused()
	await create_timer(0.3).timeout
	_check(_focused() == after_release, "the repeat stops on release")
	_card("hardpoint").grab_focus()


## A click (or a freed button) can leave nothing focused; the next press finds
## focus again without acting on it.
func _lost_focus() -> void:
	_link("join").grab_focus()
	root.gui_release_focus()
	await _press(JOY_BUTTON_DPAD_DOWN)
	_check(_focused() == _link("join"), "with no focus, the D-pad refocuses where it was")
	root.gui_release_focus()
	await _press(JOY_BUTTON_A)
	_check(_focused() == _link("join"), "with no focus, A refocuses")
	_check(_title.get_node_or_null("JoinServer") == null, "that A press opens nothing")
	_link("classes").grab_focus()
	_link("classes").hide()
	await _frames(1)
	await _press(JOY_BUTTON_DPAD_DOWN)
	var near := _focused()
	_check(
		near in [_link("join"), _link("settings"), _skill(1)],
		"when that control is gone, the nearest one takes focus (got %s)" % _name(near)
	)
	_link("classes").show()
	# A row rebuilt under focus: focus moves to its replacement without a press.
	var row := HBoxContainer.new()
	row.position = Vector2(900, 400)
	_title.add_child(row)
	for i in 3:
		var chip := Button.new()
		chip.text = "Chip %d" % i
		chip.custom_minimum_size = Vector2(120, 40)
		row.add_child(chip)
	await _frames(1)
	(row.get_child(1) as Button).grab_focus()
	for chip in row.get_children():
		chip.queue_free()
	for i in 3:
		var chip := Button.new()
		chip.name = "New%d" % i
		chip.custom_minimum_size = Vector2(120, 40)
		row.add_child(chip)
	await _frames(3)
	_check(_name(_focused()) == "New1", "a freed control hands focus to its replacement")
	row.queue_free()
	_card("hardpoint").grab_focus()


func _options() -> void:
	var options := _link("settings")
	options.grab_focus()
	await _press(JOY_BUTTON_A)
	var menu := _title.get_node_or_null("PauseMenu")
	if menu == null:
		for child in _title.get_children():
			if child is CanvasLayer:
				menu = child
	_check(menu != null and menu.is_open(), "A opens Settings")
	if menu == null:
		return
	var tabs := menu.find_child("OptionsTabs", true, false) as TabBar
	_check(_focused() == tabs, "Settings starts on the tabs")
	await _press(JOY_BUTTON_RIGHT_SHOULDER)
	_check(tabs.current_tab == 1, "RB opens the next tab")
	await _press(JOY_BUTTON_LEFT_SHOULDER)
	_check(tabs.current_tab == 0, "LB opens the previous tab")
	await _press(JOY_BUTTON_DPAD_DOWN)
	var device := _focused()
	_check(
		device is OptionButton and device.name == "InputDevice",
		"down moves from the tabs to the first setting, the input device"
	)
	for row: String in ["sprint", "crouch", "aim"]:
		await _press(JOY_BUTTON_DPAD_DOWN)
		var choice := _focused() as OptionButton
		_check(
			choice != null and choice == menu.get("_choices")[StringName(row + "_mode")],
			"then hold or toggle for %s" % row
		)
	await _press(JOY_BUTTON_DPAD_DOWN)
	var slider := _focused() as HSlider
	_check(slider != null, "down again reaches the first slider")
	if slider != null:
		var before := slider.value
		await _press(JOY_BUTTON_DPAD_RIGHT)
		_check(slider.value > before, "right raises a slider")
		await _press(JOY_BUTTON_DPAD_LEFT)
		_check(is_equal_approx(slider.value, before), "left lowers it back")
	# Reach a toggle and flip it with A, then flip it back.
	var toggle: CheckButton = null
	for i in 6:
		await _press(JOY_BUTTON_DPAD_DOWN)
		if _focused() is CheckButton:
			toggle = _focused()
			break
	_check(toggle != null, "down reaches a toggle")
	if toggle != null:
		var was := toggle.button_pressed
		await _press(JOY_BUTTON_A)
		_check(toggle.button_pressed != was, "A flips a toggle")
		await _press(JOY_BUTTON_A)
	await _press(JOY_BUTTON_B)
	await _frames(1)
	_check(not is_instance_valid(menu) or not menu.is_open(), "B closes Settings")
	_check(_focused() == options, "focus returns to Settings")


## Classes from the title: the pad moves through it, and B leaves.
func _classes() -> void:
	_link("classes").grab_focus()
	await _press(JOY_BUTTON_A)
	await _frames(3)
	var classes := _title.get_node_or_null("Classes")
	_check(classes != null, "A opens Classes")
	if classes == null:
		return
	_check(_focused() != null and classes.is_ancestor_of(_focused()), "focus starts inside Classes")
	var start := _focused()
	await _press(JOY_BUTTON_DPAD_DOWN)
	_check(_focused() != start and classes.is_ancestor_of(_focused()), "down moves along the list")
	await _press(JOY_BUTTON_B)
	await _frames(2)
	_check(_title.get_node_or_null("Classes") == null, "B leaves Classes")
	_check(_focused() == _link("classes"), "focus returns to Classes")


## In a match D-pad up opens the class screen, so it closes it too: straight
## after opening it, or with the top class focused.
func _classes_in_match() -> void:
	var settings := root.get_node("Settings")
	settings.call("play_with", true)
	var menu: Control = load("res://scripts/net/match_menu.gd").new()
	menu.client = NetClient.new()
	var closed := []
	menu.closed.connect(func() -> void: closed.append(true))
	var layer := CanvasLayer.new()
	layer.layer = 9
	root.add_child(layer)
	layer.add_child(menu)
	await _frames(2)
	var list: Array = menu.class_menu.get("_class_buttons").values()
	(list[2] as Button).grab_focus()
	menu.hide()
	menu.show()
	(list[2] as Button).grab_focus()
	await _press(JOY_BUTTON_DPAD_UP)
	_check(closed.size() == 1, "a second D-pad up closes the class screen it opened")
	OS.delay_msec(700)
	await _press(JOY_BUTTON_DPAD_UP)
	_check(closed.size() == 1 and _focused() == list[1], "later it moves up the list")
	await _press(JOY_BUTTON_DPAD_UP)
	_check(closed.size() == 1 and _focused() == list[0], "to the top class")
	await _press(JOY_BUTTON_DPAD_UP)
	_check(closed.size() == 2, "and from there it closes the screen")
	var client: NetClient = menu.client
	layer.queue_free()
	await _frames(2)
	client.free()
	settings.call("play_with", false)
	_link("classes").grab_focus()


func _join_server() -> void:
	var storage := "user://controller_test_servers.cfg"
	DirAccess.remove_absolute(ProjectSettings.globalize_path(storage))
	load("res://scripts/join_server.gd").storage_path = storage
	_link("join").grab_focus()
	await _press(JOY_BUTTON_A)
	await _frames(2)
	var join := _title.get_node_or_null("JoinServer")
	_check(join != null, "A opens Join Server")
	if join == null:
		return
	_check(_name(_focused()) == "Address", "Join Server starts on the address")
	await _press(JOY_BUTTON_DPAD_RIGHT)
	_check(_name(_focused()) == "Connect", "right moves to Connect")
	await _press(JOY_BUTTON_B)
	await _frames(2)
	_check(_title.get_node_or_null("JoinServer") == null, "B leaves Join Server")
	_check(_focused() == _link("join"), "focus returns to Join Server")


## The in-match pause menu, on its own: Menu opens it, B backs out of Settings
## and then resumes.
func _pause_menu() -> void:
	var menu := (load("res://scenes/ui/pause_menu.tscn") as PackedScene).instantiate()
	root.add_child(menu)
	await _frames(1)
	await _press(JOY_BUTTON_START)
	_check(menu.is_open(), "Menu opens the pause menu")
	_check(_name(_focused()) == "ResumeButton", "the pause menu starts on Resume")
	await _press(JOY_BUTTON_DPAD_DOWN)
	_check(_name(_focused()) == "SettingsButton", "down reaches Settings")
	await _press(JOY_BUTTON_A)
	_check(_name(_focused()) == "OptionsTabs", "A opens Settings")
	await _press(JOY_BUTTON_B)
	_check(menu.is_open() and _name(_focused()) == "SettingsButton", "B backs out of Settings")
	await _press(JOY_BUTTON_B)
	_check(not menu.is_open(), "B resumes")
	_check(not paused, "resuming unpauses")
	menu.queue_free()
	await _frames(1)


## In play the mouse is captured, and A is jump: it must not find focus.
func _captured_mouse() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		print("SKIP captured-mouse check: this display cannot capture the mouse")
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		return
	root.gui_release_focus()
	await _press(JOY_BUTTON_A)
	_check(_focused() == null, "with the mouse captured, A finds no focus")
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE


func _card(mode: String) -> Button:
	return _title.get("cards")[mode] as Button


func _skill(index: int) -> Button:
	return _title.get("skills")[index] as Button


func _link(link: String) -> Button:
	return _title.get("links")[link] as Button


func _focused() -> Control:
	return root.gui_get_focus_owner()


func _name(control: Control) -> String:
	return "<none>" if control == null else String(control.name)


func _pad(button: JoyButton, pressed: bool) -> void:
	var event := InputEventJoypadButton.new()
	event.button_index = button
	event.pressed = pressed
	Input.parse_input_event(event)


func _press(button: JoyButton) -> void:
	_pad(button, true)
	await _frames(1)
	_pad(button, false)
	await _frames(1)


## The left stick's vertical axis, -1 (up) to 1 (down).
func _tilt(value: float) -> void:
	var event := InputEventJoypadMotion.new()
	event.axis = JOY_AXIS_LEFT_Y
	event.axis_value = value
	Input.parse_input_event(event)
	await _frames(1)


func _frames(count: int) -> void:
	for i in count:
		await process_frame


func _check(condition: bool, label: String) -> void:
	print("%s %s" % ["PASS" if condition else "FAIL", label])
	if not condition:
		_failures += 1


func _finish() -> void:
	print("controller menus test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)
