extends Control
## The title screen: one page. The three modes as cards, bot difficulty, and
## Join Server, Classes, Settings, and Quit. Pressing a mode starts a match
## against bots at once; the mode played last has focus and the difficulty
## played last is chosen, so Enter at launch plays the same match again.
##
## Join Server, Classes, and Settings take the whole screen and come back
## here. Never preload a map or make one a scene dependency: launch is UI only.

const FooterKeys := preload("res://scripts/ui/footer_keys.gd")
const LoadingScreen := preload("res://scripts/ui/loading_screen.gd")
const MatchOptions := preload("res://scripts/match_options.gd")
const ModeCard := preload("res://scripts/ui/mode_card.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")

const JOIN_PATH := "res://scenes/join_server.tscn"
const SETTINGS_PATH := "res://scenes/ui/pause_menu.tscn"
## Loaded when opened: it reads every weapon's data.
const CLASSES_PATH := "res://scripts/net/match_menu.gd"

const NAME := "SHOOTER"
const LEFT := ScreenFrame.MARGIN_X
const RIGHT := ScreenFrame.WIDTH - ScreenFrame.MARGIN_X
## Three cards across, then a strip of buttons on the same columns.
const GAP := 16.0
const CARD := Vector2((RIGHT - LEFT - GAP * 2.0) / 3.0, 540.0)
const CARD_TOP := 142.0
const STRIP_TOP := 744.0
const STRIP_HEIGHT := 56.0
const STRIP_GAP := 8.0

## The mode cards by mode id, the difficulty buttons in order, and the rest by
## what they open ("join", "classes", "settings", "quit").
var cards := {}
var skills: Array[Button] = []
var links := {}

var _stage: Control
var _message: Label
var _loading_screen: Control
## Join Server, Classes, or Settings while one is open.
var _page: Node


func _ready() -> void:
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	_stage = ScreenFrame.stage()
	add_child(_stage)
	_build()
	_focus_last_mode()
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
	wordmark.position = Vector2(LEFT - 3.0, 36.0)
	_stage.add_child(wordmark)
	# Why the last match ended, when it failed.
	_message = Label.new()
	_message.name = "Message"
	_message.theme_type_variation = &"HintLabel"
	_message.add_theme_color_override(&"font_color", UiTheme.TEXT)
	_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_message.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_message.position = Vector2(LEFT + 400.0, 72.0)
	_message.size = Vector2(RIGHT - LEFT - 400.0, 48.0)
	_stage.add_child(_message)

	for i in MatchOptions.MODES.size():
		var mode: Dictionary = MatchOptions.MODES[i]
		var card: Button = ModeCard.new()
		card.name = String(mode.id).capitalize()
		card.title = mode.name
		card.line = mode.line
		card.picture = load(mode.picture) as Texture2D
		card.position = Vector2(LEFT + i * (CARD.x + GAP), CARD_TOP)
		card.size = CARD
		card.pressed.connect(play.bind(String(mode.id)))
		_stage.add_child(card)
		cards[mode.id] = card

	var heading := Label.new()
	heading.text = "BOT DIFFICULTY"
	heading.theme_type_variation = &"SectionHeader"
	heading.position = Vector2(LEFT, STRIP_TOP - 32.0)
	_stage.add_child(heading)
	var group := ButtonGroup.new()
	var count := MatchOptions.BOT_SKILLS.size()
	var width := (CARD.x - STRIP_GAP * (count - 1)) / count
	for i in count:
		var button := _strip_button(MatchOptions.BOT_SKILLS[i][0], LEFT, i, width)
		button.theme_type_variation = &"SegmentButton"
		button.toggle_mode = true
		button.button_group = group
		button.button_pressed = i == Settings.bot_skill
		button.pressed.connect(Settings.set_setting.bind(&"bot_skill", i))
		skills.append(button)
	var left := LEFT + CARD.x + GAP
	var actions := {
		"join": ["Join Server", open_join],
		"classes": ["Classes", open_classes],
		"settings": ["Settings", open_settings],
		"quit": ["Quit", get_tree().quit],
	}
	width = (RIGHT - left - STRIP_GAP * (actions.size() - 1)) / actions.size()
	for key: String in actions:
		var button := _strip_button(actions[key][0], left, links.size(), width)
		button.pressed.connect(actions[key][1])
		links[key] = button
	_wire_focus()

	var footer := FooterKeys.footer(_stage)
	footer.prompt(&"ui_accept", "Select").pressed.connect(_press_focused)
	footer.note("Build %s" % GameBuild.label())


func _strip_button(words: String, left: float, index: int, width: float) -> Button:
	var button := Button.new()
	button.name = words.to_pascal_case()
	button.text = words.to_upper()
	button.position = Vector2(left + index * (width + STRIP_GAP), STRIP_TOP)
	button.size = Vector2(width, STRIP_HEIGHT)
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	_stage.add_child(button)
	return button


## Left and right run along a row and stop at its ends; down from a card
## reaches what is under it.
func _wire_focus() -> void:
	var strip: Array[Button] = skills.duplicate()
	strip.append_array(links.values())
	for row: Array in [cards.values(), strip]:
		for i in row.size():
			var button: Button = row[i]
			button.focus_neighbor_left = button.get_path_to(row[maxi(i - 1, 0)])
			button.focus_neighbor_right = button.get_path_to(row[mini(i + 1, row.size() - 1)])
	var under: Array = [skills[0], links["join"], links["settings"]]
	for i in cards.size():
		var card: Button = cards.values()[i]
		card.focus_neighbor_bottom = card.get_path_to(under[i])
		card.focus_neighbor_top = ^"."
	for button in strip:
		button.focus_neighbor_bottom = ^"."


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
	Settings.set_setting(&"last_mode", mode)
	Settings.flush()
	var options := MatchOptions.options(mode, Settings.bot_skill)
	_show_loading(mode, String(options.map))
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
			(links[link] as Button).grab_focus(),
		CONNECT_ONE_SHOT
	)
