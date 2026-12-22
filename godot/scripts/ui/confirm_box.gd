extends Control
## A yes-or-no question over the whole menu ("Leave the match?"): everything
## behind it dims, and No has focus, so a stray press never does the thing.
## Esc or B answers No. `ask` opens it with what Yes does.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")

const WIDTH := 560.0

var no_button: Button
var yes_button: Button

var _heading: Label
var _question: Label
var _action: Callable
var _return_focus: Control


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	var shade := ColorRect.new()
	shade.color = Color(0, 0, 0, 0.7)
	shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(shade)
	var centre := CenterContainer.new()
	centre.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	centre.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(centre)
	var panel := PanelContainer.new()
	panel.custom_minimum_size.x = WIDTH
	panel.add_theme_stylebox_override(
		&"panel", UiTheme.outlined(UiTheme.BG, UiTheme.LINE, 1, 32, 28)
	)
	centre.add_child(panel)
	var column := VBoxContainer.new()
	column.add_theme_constant_override(&"separation", 8)
	panel.add_child(column)
	_heading = Label.new()
	_heading.theme_type_variation = &"OptionInfoTitle"
	column.add_child(_heading)
	_question = Label.new()
	_question.theme_type_variation = &"HintLabel"
	_question.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	column.add_child(_question)
	var gap := Control.new()
	gap.custom_minimum_size.y = 14
	column.add_child(gap)
	var choices := HBoxContainer.new()
	choices.add_theme_constant_override(&"separation", 8)
	column.add_child(choices)
	no_button = _choice(choices, "NoButton", "NO")
	yes_button = _choice(choices, "YesButton", "YES")
	no_button.pressed.connect(dismiss)
	yes_button.pressed.connect(_accept)
	# The two choices reach each other in every direction and nothing else.
	for button: Button in [no_button, yes_button]:
		var other := button.get_path_to(yes_button if button == no_button else no_button)
		for side: Side in [SIDE_LEFT, SIDE_RIGHT]:
			button.set_focus_neighbor(side, other)
		for side: Side in [SIDE_TOP, SIDE_BOTTOM]:
			button.set_focus_neighbor(side, ^".")
		button.focus_next = other
		button.focus_previous = other


func _choice(row: HBoxContainer, node_name: String, words: String) -> Button:
	var button := Button.new()
	button.name = node_name
	button.text = words
	button.custom_minimum_size.y = 52
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	row.add_child(button)
	return button


## Asks `question` under `heading`; Yes runs `action`.
func ask(heading: String, question: String, action: Callable) -> void:
	_heading.text = heading.to_upper()
	_question.text = question
	_action = action
	_return_focus = get_viewport().gui_get_focus_owner()
	show()
	no_button.grab_focus()


## Closes without doing it, as No does.
func dismiss() -> void:
	if not visible:
		return
	hide()
	if _return_focus != null and is_instance_valid(_return_focus):
		_return_focus.grab_focus()


func _accept() -> void:
	dismiss()
	_action.call()
