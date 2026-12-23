extends Control
## The title screen: one page. The three modes as cards, the map, bot
## difficulty, and Join Server, Classes, Settings, and Quit down the left; your
## soldier with the gun of your class on the right (`ui/hero_stage.gd`), who
## arrives a moment after the page does. Pressing a mode starts a match against
## bots at once; the mode played last has focus, and the map and difficulty
## chosen last still are, so Enter at launch plays the same again. The cards
## and the backdrop show the map the next match is on.
##
## Join Server, Classes, and Settings take the whole screen and come back
## here. Never preload a map, the player, or the soldier, or make one a scene
## dependency: the page is up before anything 3D is read.

const FooterKeys := preload("res://scripts/ui/footer_keys.gd")
const LoadingScreen := preload("res://scripts/ui/loading_screen.gd")
const MatchOptions := preload("res://scripts/match_options.gd")
const Maps := preload("res://scripts/maps.gd")
const ModeCard := preload("res://scripts/ui/mode_card.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")

const JOIN_PATH := "res://scenes/join_server.tscn"
const SETTINGS_PATH := "res://scenes/ui/pause_menu.tscn"
## Loaded when opened: it reads every weapon's data.
const CLASSES_PATH := "res://scripts/net/match_menu.gd"
## The soldier's set, loaded once the page is up.
## Frames the page has to itself before the soldier is asked for.
const HERO_AFTER := 3
const HERO_PATH := "res://scripts/ui/hero_stage.gd"

const BackgroundReader := preload("res://scripts/ui/background_reader.gd")
const NAME := "SHOOTER"
const LEFT := ScreenFrame.MARGIN_X
const RIGHT := ScreenFrame.WIDTH - ScreenFrame.MARGIN_X
## One column: the cards, then three rows of buttons.
const COLUMN := 640.0
const CARD := Vector2(COLUMN, 108.0)
const CARD_TOP := 196.0
const CARD_GAP := 8.0
const MAP_TOP := 584.0
const SKILL_TOP := 678.0
const LINK_TOP := 762.0
const STRIP_HEIGHT := 52.0
const STRIP_GAP := 8.0

## The mode cards by mode id, the map buttons by what they choose, the
## difficulty buttons in order, and the rest by what they open
## ("join", "classes", "settings", "quit").
var cards := {}
var maps := {}
var skills: Array[Button] = []
var links := {}

var _stage: Control
var _message: Label
var _loading_screen: Control
## The soldier's set once it is up, what reads its models, and the plate that
## says what they carry.
var _hero: ShowStage
var _reader := BackgroundReader.new()
## Frames until the soldier is asked for.
var _hero_in := 0
var _plate: Control
## Join Server, Classes, or Settings while one is open.
var _page: Node


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	set_process(false)
	_stage = ScreenFrame.stage()
	add_child(_stage)
	_build()
	_focus_last_mode()
	# From a local match's report: straight on to the next one.
	if Net.next_mode != "":
		var mode := Net.next_mode
		Net.next_mode = ""
		play(mode)
		return
	_call_hero.call_deferred()
	var message := Net.join_message
	Net.join_message = ""
	# Back from a server (left, or the connection failed): straight to Join.
	if Net.return_to_join:
		Net.return_to_join = false
		open_join(message)
	else:
		_message.text = message


func _build() -> void:
	var wordmark := Label.new()
	wordmark.name = "Wordmark"
	wordmark.text = NAME
	wordmark.theme_type_variation = &"Wordmark"
	wordmark.position = Vector2(LEFT - 6.0, 26.0)
	_stage.add_child(wordmark)
	# Why the last match ended, when it failed.
	_message = Label.new()
	_message.name = "Message"
	_message.theme_type_variation = &"HintLabel"
	_message.add_theme_color_override(&"font_color", UiTheme.TEXT)
	_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_message.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_message.position = Vector2(LEFT + COLUMN + 40.0, 72.0)
	_message.size = Vector2(RIGHT - LEFT - COLUMN - 40.0, 48.0)
	_stage.add_child(_message)

	for i in MatchOptions.MODES.size():
		var mode: Dictionary = MatchOptions.MODES[i]
		var card: Button = ModeCard.new()
		card.name = String(mode.id).capitalize()
		card.title = mode.name
		card.line = mode.line
		card.mode = mode.id
		card.position = Vector2(LEFT, CARD_TOP + i * (CARD.y + CARD_GAP))
		card.size = CARD
		card.pressed.connect(play.bind(String(mode.id)))
		_stage.add_child(card)
		cards[mode.id] = card

	var choices := MatchOptions.map_choices()
	var row := _segments("MAP", choices.map(func(c: Array) -> String: return c[1]), MAP_TOP)
	for i in choices.size():
		var choice: String = choices[i][0]
		maps[choice] = row[i]
		row[i].pressed.connect(_choose_map.bind(choice))
	(maps[_map_choice()] as Button).button_pressed = true
	_show_map()

	var names := MatchOptions.BOT_SKILLS.map(func(s: Array) -> String: return s[0])
	skills = _segments("BOT DIFFICULTY", names, SKILL_TOP)
	for i in skills.size():
		skills[i].button_pressed = i == Settings.bot_skill
		skills[i].pressed.connect(Settings.set_setting.bind(&"bot_skill", i))
	var actions := {
		"join": ["Join Server", open_join],
		"classes": ["Classes", open_classes],
		"settings": ["Settings", open_settings],
		"quit": ["Quit", get_tree().quit],
	}
	var width := (COLUMN - STRIP_GAP * (actions.size() - 1)) / actions.size()
	for key: String in actions:
		var button := _strip_button(actions[key][0], LINK_TOP, links.size(), width)
		button.pressed.connect(actions[key][1])
		links[key] = button
	_wire_focus()

	var footer := FooterKeys.footer(_stage)
	footer.prompt(&"ui_accept", "Select").pressed.connect(_press_focused)
	footer.note("Build %s" % GameBuild.label())


## A row of buttons at `top` under `heading`, one of which is chosen.
func _segments(heading: String, names: Array, top: float) -> Array[Button]:
	var label := Label.new()
	label.text = heading
	label.theme_type_variation = &"SectionHeader"
	label.position = Vector2(LEFT, top - 30.0)
	_stage.add_child(label)
	var group := ButtonGroup.new()
	var width := (COLUMN - STRIP_GAP * (names.size() - 1)) / names.size()
	var row: Array[Button] = []
	for i in names.size():
		var button := _strip_button(names[i], top, i, width)
		button.theme_type_variation = &"SegmentButton"
		button.toggle_mode = true
		button.button_group = group
		row.append(button)
	return row


func _strip_button(words: String, top: float, index: int, width: float) -> Button:
	var button := Button.new()
	button.name = words.to_pascal_case()
	button.text = words.to_upper()
	button.position = Vector2(LEFT + index * (width + STRIP_GAP), top)
	button.size = Vector2(width, STRIP_HEIGHT)
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	_stage.add_child(button)
	return button


## Left and right run along a row and stop at its ends; up and down go through
## the cards, the chosen map, the chosen difficulty, and the links.
func _wire_focus() -> void:
	for row: Array in [maps.values(), skills, links.values()]:
		for i in row.size():
			var button: Button = row[i]
			button.focus_neighbor_left = button.get_path_to(row[maxi(i - 1, 0)])
			button.focus_neighbor_right = button.get_path_to(row[mini(i + 1, row.size() - 1)])
	var list: Array = cards.values()
	for i in list.size():
		var card: Button = list[i]
		card.focus_neighbor_left = ^"."
		card.focus_neighbor_right = ^"."
		card.focus_neighbor_top = card.get_path_to(list[maxi(i - 1, 0)])
		if i + 1 < list.size():
			card.focus_neighbor_bottom = card.get_path_to(list[i + 1])
	_wire_chosen()
	for button: Button in maps.values():
		button.focus_neighbor_top = button.get_path_to(list.back())
		button.pressed.connect(_wire_chosen)
	for button in skills:
		button.focus_neighbor_bottom = button.get_path_to(links["join"])
		button.pressed.connect(_wire_chosen)
	for button: Button in links.values():
		button.focus_neighbor_bottom = ^"."


## Up or down onto the maps or the difficulties lands on the one in use, not on
## the first.
func _wire_chosen() -> void:
	var map: Button = maps[_map_choice()]
	var skill := skills[clampi(Settings.bot_skill, 0, skills.size() - 1)]
	var last: Button = cards.values().back()
	last.focus_neighbor_bottom = last.get_path_to(map)
	for button: Button in maps.values():
		button.focus_neighbor_bottom = button.get_path_to(skill)
	for button in skills:
		button.focus_neighbor_top = button.get_path_to(map)
	for button: Button in links.values():
		button.focus_neighbor_top = button.get_path_to(skill)


# --- The map -----------------------------------------------------------------------


## The choice in use: a map's id, or the rotation for one that is gone.
func _map_choice() -> String:
	return Settings.map_choice if maps.has(Settings.map_choice) else MatchOptions.ROTATE


func _next_map() -> String:
	return MatchOptions.next_map(Settings.map_choice, Settings.last_map)


func _choose_map(choice: String) -> void:
	var before := _next_map()
	Settings.set_setting(&"map_choice", choice)
	if _next_map() == before:
		return
	_show_map()
	# The soldier stands in the map too. Their models are read already.
	if _hero != null:
		_hero.queue_free()
		_hero = null
		_plate.queue_free()
		_call_hero()


## The map the next match is on, on the cards and behind the page.
func _show_map() -> void:
	var map := _next_map()
	($Background as TextureRect).texture = Maps.backdrop(map)
	for card: Button in cards.values():
		card.map = map
		card.queue_redraw()


# --- The soldier -------------------------------------------------------------------


## Has the soldier and the gun read in the background, then stands them up. The
## page first: it draws before anything else is asked for.
func _call_hero() -> void:
	_hero_in = HERO_AFTER
	set_process(true)


func _read_hero() -> void:
	var carried := String(ClassStore.selected().get("primary", ""))
	if carried == "":
		carried = String(ClassStore.selected().get("secondary", "m1911"))
	_reader.ask([ShowStage.SOLDIER, ShowStage.weapon_model(carried)])


## Only until the soldier stands.
func _process(_delta: float) -> void:
	if _loading_screen != null:
		set_process(false)
		return
	if _hero_in > 0:
		_hero_in -= 1
		if _hero_in == 0:
			_read_hero()
		return
	if not _reader.poll():
		return
	set_process(false)
	_stand_hero()
	_reader.done()


func _exit_tree() -> void:
	_reader.done()


func _stand_hero() -> void:
	_hero = (load(HERO_PATH) as GDScript).new() as ShowStage
	_hero.name = "Hero"
	_hero.map = _next_map()
	_hero.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_hero)
	move_child(_hero, $Background.get_index() + 1)
	_plate = Control.new()
	_plate.name = "Carried"
	_plate.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_plate.draw.connect(_draw_plate)
	_stage.add_child(_plate)
	_stage.move_child(_plate, 0)
	_dress_hero()


## The soldier with the class in use now.
func _dress_hero() -> void:
	if _hero == null:
		return
	var carried := ClassStore.selected()
	var slot := "primary" if String(carried.get("primary", "")) != "" else "secondary"
	_hero.call(
		&"carry", String(carried.get(slot, "")), Array(carried.get(slot + "_attachments", []))
	)
	$Frame.shade = 0.0
	_plate.queue_redraw()


## Lower right: the class in use and its gun. And the dark the column sits on.
func _draw_plate() -> void:
	var edge := (_stage.size.x - get_viewport_rect().size.x) / 2.0
	HudPaint.fade(_plate, Rect2(edge, 0, 1060.0 - edge, _plate.size.y), Color(UiTheme.INK, 0.9))
	var carried := ClassStore.selected()
	var slot := "primary" if String(carried.get("primary", "")) != "" else "secondary"
	var key := String(carried.get(slot, ""))
	var gun := ""
	for weapon: Dictionary in NetClient.loadout_weapons():
		if String(weapon.key) == key:
			gun = String(weapon.name)
	var foot := _plate.size.y - ScreenFrame.FOOTER_HEIGHT - 34.0
	HudPaint.text_right(
		_plate, HudPaint.DISPLAY, gun.to_upper(), Vector2(RIGHT, foot), 46, UiTheme.TEXT
	)
	HudPaint.text_right(
		_plate,
		HudPaint.LABEL,
		String(carried.get("name", "")).to_upper(),
		Vector2(RIGHT, foot - 46.0),
		22,
		UiTheme.TEXT_VALUE
	)


func _focus_last_mode() -> void:
	(cards[MatchOptions.known(Settings.last_mode)] as Button).grab_focus()


## The footer's Select, for the mouse: presses whatever has focus.
func _press_focused() -> void:
	var focused := get_viewport().gui_get_focus_owner() as BaseButton
	if focused != null and _page == null:
		if focused.toggle_mode:
			focused.button_pressed = true
		focused.pressed.emit()


## Starts a match of `mode` against bots and remembers it for next time.
func play(mode: String) -> void:
	if _loading_screen != null:
		return
	var map := _next_map()
	Settings.set_setting(&"last_mode", mode)
	Settings.set_setting(&"last_map", map)
	Settings.flush()
	var options := MatchOptions.options(mode, map, Settings.bot_skill)
	_show_loading(mode, map)
	# Let the loading screen draw before the map loads.
	for i in 3:
		await get_tree().process_frame
	Net.start_local_match(options)


## Covers the menu with the loading screen for `mode` on `map`. Nothing under
## it draws or takes input.
func _show_loading(mode: String, map: String) -> void:
	_loading_screen = LoadingScreen.new()
	_loading_screen.name = "LoadingScreen"
	_loading_screen.set("map", map)
	_loading_screen.set("mode", mode)
	_loading_screen.set("status", "Starting the match")
	_show_home(false)
	# The match needs the memory, and the soldier is behind the picture.
	if _hero != null:
		_hero.queue_free()
		_hero = null
	add_child(_loading_screen)


## Hides this page while another covers it.
func _show_home(shown: bool) -> void:
	$Frame.visible = shown
	_stage.visible = shown


func open_settings() -> void:
	var menu := (load(SETTINGS_PATH) as PackedScene).instantiate()
	menu.title_menu = true
	_open_page(menu, "settings", menu.closed)
	menu.open_options()


func open_classes() -> void:
	var menu: Control = (load(CLASSES_PATH) as GDScript).new()
	menu.name = "Classes"
	_open_page(menu, "classes", menu.closed)


## Opens Join Server; `message` says why a join failed.
func open_join(message := "") -> void:
	var join := (load(JOIN_PATH) as PackedScene).instantiate()
	_open_page(join, "join", join.back_requested)
	if message != "":
		join.show_error(message)


## Shows `page` in place of this one until `closed` fires, then focuses the
## button that opened it.
func _open_page(page: Node, link: String, closed: Signal) -> void:
	if _page != null or _loading_screen != null:
		page.free()
		return
	_page = page
	_message.text = ""
	_show_home(false)
	add_child(page)
	closed.connect(
		func() -> void:
			_page = null
			page.queue_free()
			_show_home(true)
			_dress_hero()
			(links[link] as Button).grab_focus(),
		CONNECT_ONE_SHOT
	)
