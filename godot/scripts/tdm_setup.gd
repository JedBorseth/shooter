extends Control
## Local match setup on the title screen: your name and how well the bots
## play. Everything else about a match (its clock, its limits, the team size)
## is the mode's own rules, the same for everyone. Bots fill the empty places.
## Start runs a local dedicated server and joins it (`Net.start_local_match`).
## UI only: it loads no gameplay. Set `mode`, and `picks` to restore earlier
## choices, before adding it to the tree; `chosen_picks` reads them back. The
## title screen's lobby keeps them and starts a match from them with
## `options_for` without opening the panel.
##
## It is a panel on the right of the title screen, laid out as Black Ops 2's
## custom game rules with Black Ops 3's rows: a list of rule rows on the left
## (each value between arrows, a star when it is off its default) and Start;
## on the right the map's picture with its name on a light plate, and a
## description of the focused row under a light title plate with its default
## in yellow.

signal back_requested
signal start_requested(options: Dictionary)

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const RuleRow := preload("res://scripts/ui/rule_row.gd")
## The map every match is played on: [name, id, picture].
const MAP := ["Breakwater", "breakwater", "res://assets/ui/maps/breakwater.jpg"]
const BOT_SKILLS := [["Easy", "easy"], ["Normal", "normal"], ["Hard", "hard"]]
## Bots in a local match: with you, six a side.
const BOTS := 11
## The index each row starts on.
const DEFAULT_PICKS := {"bot_skill": 1}
const MODE_NAMES := {
	"hardpoint": "Hardpoint",
	"snd": "Search and Destroy",
	"dom": "Domination",
}
## What each mode is, shown while Start has focus.
const DETAILS := {
	"hardpoint": "Hold the live zone to score a point a second; it moves every minute.",
	"snd":
	(
		"One life each round. The attackers plant the charge at A or B, or wipe out the"
		+ " defenders; the defenders stop the plant, defuse the charge, or run out the clock."
	),
	"dom":
	(
		"Take flags A, B, and C and hold them: every 5 seconds each flag scores a point."
		+ " The teams swap sides at halftime."
	),
}
## Where the panel sits on the 1600x900 screen: right of the title menu,
## between the header and the footer band.
const PANEL_LEFT := 600.0
const PANEL_TOP := 140.0
const PANEL_BOTTOM := 78.0
const SIDE_WIDTH := 344.0
## Seconds the panel takes to slide in, and how far it slides.
const PUSH_TIME := 0.2
const PUSH_SLIDE := 24.0

## "hardpoint", "snd", or "dom".
var mode := "hardpoint"
## Each row's starting index by key (`DEFAULT_PICKS`); missing keys start
## on their default.
var picks := {}

var _name: LineEdit
var _bot_skill: RuleRow
var _start: Button
var _picture: TextureRect
var _map_title: Label
## The rules column.
var _rules: VBoxContainer
## The description of the focused row.
var _about_title: Label
var _about_default: Label
var _about_text: Label


func _ready() -> void:
	# Offsets too: anchors alone leave a new Control zero-sized, which pins
	# the panel to the top-left corner.
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	# Only the panel takes the mouse: the title menu beside it stays usable.
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_build()
	get_viewport().gui_focus_changed.connect(_describe)
	_start.grab_focus.call_deferred()
	# Push in: fade up while sliding in from the right.
	modulate.a = 0.0
	position.x = PUSH_SLIDE
	var tween := create_tween().set_parallel().set_ease(Tween.EASE_OUT)
	tween.set_trans(Tween.TRANS_CUBIC)
	tween.tween_property(self, "modulate:a", 1.0, PUSH_TIME)
	tween.tween_property(self, "position:x", 0.0, PUSH_TIME)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed(&"ui_cancel"):
		get_viewport().set_input_as_handled()
		back_requested.emit()


## The chosen match, as `Net.start_local_match` takes it.
func options() -> Dictionary:
	return options_for(mode, chosen_picks())


## Each row's chosen index, by its `DEFAULT_PICKS` key.
func chosen_picks() -> Dictionary:
	return {"bot_skill": _bot_skill.selected}


## The match `Net.start_local_match` takes for `for_mode` with the rows on
## `chosen` (`DEFAULT_PICKS` keys).
static func options_for(for_mode: String, chosen: Dictionary) -> Dictionary:
	var skill: int = chosen.get("bot_skill", DEFAULT_PICKS.bot_skill)
	return {"mode": for_mode, "map": MAP[1], "bots": BOTS, "bot_skill": BOT_SKILLS[skill][1]}


## The match in a line, as the lobby shows it: "6v6  ·  Normal Bots".
static func summary(chosen: Dictionary) -> String:
	var skill: int = chosen.get("bot_skill", DEFAULT_PICKS.bot_skill)
	var side := (BOTS + 1) / 2
	return "%dv%d  ·  %s Bots" % [side, side, BOT_SKILLS[skill][0]]


func _on_start() -> void:
	var name := _name.text.strip_edges()
	if name != "":
		Settings.set_setting(&"player_name", name)
	start_requested.emit(options())


func _build() -> void:
	var card := PanelContainer.new()
	card.name = "Card"
	# Right of the title menu, from under the header to above the footer
	# band, the same size on every page so Start never moves.
	card.anchor_right = 1.0
	card.anchor_bottom = 1.0
	card.offset_left = PANEL_LEFT
	card.offset_top = PANEL_TOP
	card.offset_right = -64
	card.offset_bottom = -PANEL_BOTTOM
	card.theme_type_variation = &"FrontPanel"
	add_child(card)
	var body := HBoxContainer.new()
	body.add_theme_constant_override("separation", 22)
	card.add_child(body)
	_rules = VBoxContainer.new()
	_rules.name = "Rules"
	_rules.add_theme_constant_override("separation", 5)
	_rules.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.add_child(_rules)
	_build_side(body)
	_build_rows()
	_map_title.text = MAP[0]
	_picture.texture = load(MAP[2]) as Texture2D
	var spacer := Control.new()
	spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	spacer.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_rules.add_child(spacer)
	_build_actions()


## The right column: the map's picture with its name on a light plate, then
## the focused row's title, default, and description.
func _build_side(body: HBoxContainer) -> void:
	var side := VBoxContainer.new()
	side.name = "About"
	side.custom_minimum_size = Vector2(SIDE_WIDTH, 0)
	side.add_theme_constant_override("separation", 8)
	body.add_child(side)
	var frame := Control.new()
	frame.custom_minimum_size = Vector2(SIDE_WIDTH, SIDE_WIDTH * 9.0 / 16.0)
	frame.clip_contents = true
	side.add_child(frame)
	_picture = TextureRect.new()
	_picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_picture.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	frame.add_child(_picture)
	var fade := TextureRect.new()
	var gradient := Gradient.new()
	gradient.set_color(0, Color(0, 0, 0, 0.0))
	gradient.set_color(1, Color(0, 0, 0, 0.75))
	var fade_texture := GradientTexture2D.new()
	fade_texture.gradient = gradient
	fade_texture.fill_from = Vector2(0, 0.45)
	fade_texture.fill_to = Vector2(0, 1)
	fade.texture = fade_texture
	fade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	fade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	frame.add_child(fade)
	frame.draw.connect(
		func() -> void:
			frame.draw_rect(Rect2(Vector2.ZERO, frame.size).grow(-0.5), UiTheme.LINE, false, 1.0)
	)
	var caption := VBoxContainer.new()
	caption.add_theme_constant_override("separation", 2)
	caption.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
	caption.offset_left = 12
	caption.offset_bottom = -10
	caption.grow_vertical = Control.GROW_DIRECTION_BEGIN
	frame.add_child(caption)
	_map_title = Label.new()
	_map_title.theme_type_variation = &"LabelPlate"
	_map_title.uppercase = true
	_map_title.add_theme_font_size_override("font_size", 19)
	_map_title.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	caption.add_child(_map_title)
	var mode_line := Label.new()
	mode_line.text = String(MODE_NAMES[mode]).to_upper()
	mode_line.theme_type_variation = &"Eyebrow"
	mode_line.add_theme_color_override("font_color", UiTheme.TEXT)
	caption.add_child(mode_line)

	var gap := Control.new()
	gap.custom_minimum_size = Vector2(0, 10)
	side.add_child(gap)
	_about_title = Label.new()
	_about_title.name = "AboutTitle"
	_about_title.theme_type_variation = &"LabelPlate"
	_about_title.uppercase = true
	_about_title.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	side.add_child(_about_title)
	_about_default = Label.new()
	_about_default.theme_type_variation = &"ReadyLabel"
	_about_default.add_theme_font_size_override("font_size", 18)
	side.add_child(_about_default)
	_about_text = Label.new()
	_about_text.theme_type_variation = &"HintLabel"
	_about_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_about_text.custom_minimum_size = Vector2(SIDE_WIDTH, 0)
	side.add_child(_about_text)


func _build_rows() -> void:
	_name = LineEdit.new()
	_name.name = "Name"
	_name.text = Settings.player_name
	_name.max_length = 16
	_name.placeholder_text = "Player"
	_name.alignment = HORIZONTAL_ALIGNMENT_CENTER
	_name.set_meta(&"title", "Player Name")
	_name.set_meta(&"description", "Your name in the match, up to 16 letters.")
	_field_row("Player Name", _name)
	var skills := BOT_SKILLS.map(func(s: Array) -> String: return s[0])
	_bot_skill = _row("Bot Skill", skills, "bot_skill", "How well the bots play, on both teams.")


## A rule row on `items` for the `DEFAULT_PICKS` key `pick`: it starts on the
## kept choice, starred off its default.
func _row(label_text: String, items: Array, pick: String, description: String) -> RuleRow:
	var row := RuleRow.new()
	row.name = label_text.replace(" ", "")
	row.label_text = label_text
	var default_index: int = DEFAULT_PICKS[pick]
	row.setup(items, int(picks.get(pick, default_index)), default_index)
	row.set_meta(&"description", description)
	row.set_meta(&"default", items[default_index])
	row.item_selected.connect(func(_index: int) -> void: _describe(row))
	_rules.add_child(row)
	return row


## A row whose value is a text field: the name box, then the field in the
## value box's place.
func _field_row(label_text: String, field: Control) -> void:
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation", int(RuleRow.GAP))
	line.custom_minimum_size = Vector2(0, RuleRow.HEIGHT)
	_rules.add_child(line)
	var plate := PanelContainer.new()
	plate.theme_type_variation = &"SettingRow"
	plate.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	# The name starts where every rule row's name starts, past the star column.
	var box := (plate.get_theme_stylebox(&"panel", &"SettingRow") as StyleBox).duplicate()
	box.content_margin_left = RuleRow.NAME_X
	plate.add_theme_stylebox_override("panel", box)
	line.add_child(plate)
	var label := Label.new()
	label.text = label_text
	label.theme_type_variation = &"SettingName"
	label.add_theme_font_size_override("font_size", RuleRow.NAME_SIZE)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	plate.add_child(label)
	field.custom_minimum_size = Vector2(_value_width(), RuleRow.HEIGHT)
	field.add_theme_color_override("font_color", UiTheme.TEXT_VALUE)
	field.focus_entered.connect(field.add_theme_color_override.bind("font_color", UiTheme.TEXT))
	field.focus_exited.connect(
		field.add_theme_color_override.bind("font_color", UiTheme.TEXT_VALUE)
	)
	line.add_child(field)


## The value box's width in a row of the rules column.
func _value_width() -> float:
	return clampf((936.0 - 48.0 - 22.0 - SIDE_WIDTH) * 0.44, 150.0, 240.0)


## Start along the foot of the rules column (Esc or B goes back).
func _build_actions() -> void:
	_start = Button.new()
	_start.name = "Start"
	_start.text = "START MATCH"
	_start.theme_type_variation = &"FrontAction"
	_start.custom_minimum_size = Vector2(0, 50)
	_start.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	_start.set_meta(&"title", String(MODE_NAMES[mode]))
	_start.set_meta(&"description", _detail())
	_start.pressed.connect(_on_start)
	_rules.add_child(_start)


## Fills the description with the focused control's title, default, and text.
func _describe(control: Control) -> void:
	if _about_title == null or control == null or not is_ancestor_of(control):
		return
	if not control.has_meta(&"description"):
		return
	var title := ""
	if control.has_meta(&"title"):
		title = String(control.get_meta(&"title"))
	elif control is RuleRow:
		title = (control as RuleRow).label_text
	else:
		title = (control as Button).text if control is Button else ""
	_about_title.text = title
	_about_title.visible = not title.is_empty()
	var default := String(control.get_meta(&"default", ""))
	_about_default.text = "" if default.is_empty() else "Default: %s" % default
	_about_default.visible = not default.is_empty()
	var text := String(control.get_meta(&"description"))
	_about_text.text = text


func _detail() -> String:
	return String(DETAILS[mode]) + " Bots fill the empty places."
