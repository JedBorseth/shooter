extends Container
## One row of the Settings screen: the setting's name on the left and its
## value in a column to the right: a slider and its number, a check box with On
## or Off, a drop-down's choice, a key binding with the controller button
## beside it, or a text field. The focused row (keyboard, controller, or the
## mouse over it) takes the focus box every control has.
##
## `pause_menu.gd` builds the rows; the control in each row is a real
## Slider, CheckButton, OptionButton, Button, or LineEdit, so focus,
## navigation, and input work as they always have. The row only draws.

signal hovered

enum Kind { SLIDER, TOGGLE, CHOICE, BIND, TEXT }

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")
const HudShapes := preload("res://scripts/ui/hud_shapes.gd")

const WIDTH := 860.0
const HEIGHT := 44.0
const LABEL_X := 16.0
## Where the value column starts, from the row's left edge.
const VALUE_X := 440.0
const BOX := 20.0
const SLIDER_W := 260.0
## The key binding's cell; the controller button sits right of it.
const BIND_W := 230.0
const TEXT_SIZE := 21
## A locked row's name, and how faint its value and slider draw.
const MUTED := Color("7d838c")
## How far right of the list's edge an item's text starts.
const LIST_TEXT_X := 15.0
const VALUE_FONT: Font = preload("res://assets/fonts/BarlowCondensed-Medium.ttf")

var kind := Kind.SLIDER
var control: Control
var name_label: Label
## The number beside a slider.
var value_label: Label
## The controller button beside a key binding.
var extra: Control
## While a binding waits for a key: a white outline round its cell.
var waiting := false:
	set(value):
		waiting = value
		queue_redraw()
## A row in a section that is locked out of play: its name reads grey.
var muted := false:
	set(value):
		muted = value
		_colour_name()


## Puts `label` and `the_control` (and a slider's `value` or a binding's
## controller cell `side`) in the row.
func setup(
	row_kind: Kind, label: String, the_control: Control, value: Label = null, side: Control = null
) -> void:
	kind = row_kind
	custom_minimum_size = Vector2(WIDTH, HEIGHT)
	size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	mouse_filter = Control.MOUSE_FILTER_STOP
	name_label = Label.new()
	name_label.text = label
	name_label.theme_type_variation = &"SettingName"
	name_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	name_label.clip_text = true
	name_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(name_label)
	control = the_control
	control.size_flags_vertical = Control.SIZE_FILL
	control.size_flags_horizontal = Control.SIZE_FILL
	add_child(control)
	_quiet_control()
	value_label = value
	if value_label != null:
		value_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		value_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(value_label)
	extra = side
	if extra != null:
		extra.mouse_filter = Control.MOUSE_FILTER_IGNORE
		add_child(extra)
	control.focus_entered.connect(_set_lit.bind(true))
	control.focus_exited.connect(_set_lit.bind(false))
	control.gui_input.connect(_on_input)
	gui_input.connect(_on_input)
	if control is BaseButton:
		(control as BaseButton).toggled.connect(func(_on: bool) -> void: queue_redraw())
	_colour_name()


func is_lit() -> bool:
	return control != null and control.has_focus()


func _notification(what: int) -> void:
	if what != NOTIFICATION_SORT_CHILDREN or control == null:
		return
	var h := size.y
	fit_child_in_rect(name_label, Rect2(LABEL_X, 0, VALUE_X - LABEL_X - 8.0, h))
	match kind:
		Kind.SLIDER:
			fit_child_in_rect(control, Rect2(VALUE_X, 0, SLIDER_W, h))
		Kind.TEXT:
			fit_child_in_rect(control, Rect2(VALUE_X, 0, size.x - VALUE_X - 12.0, h))
		_:
			fit_child_in_rect(control, Rect2(Vector2.ZERO, size))
	if value_label != null:
		var x := VALUE_X + SLIDER_W + 18.0
		fit_child_in_rect(value_label, Rect2(x, 0, size.x - x - 12.0, h))
	if extra != null:
		var x := VALUE_X + BIND_W
		fit_child_in_rect(extra, Rect2(x, 0, size.x - x - 8.0, h))


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), UiTheme.PLATE)
	if kind == Kind.TOGGLE:
		_draw_box()
	elif kind == Kind.BIND:
		_draw_binding()
	if is_lit():
		HudShapes.focus_box(self, Rect2(Vector2.ZERO, size))


## The check box in the value column, filled when on, and On or Off beside it.
func _draw_box() -> void:
	var box := Rect2(VALUE_X, (size.y - BOX) / 2.0, BOX, BOX)
	var on := (control as BaseButton).button_pressed
	var ink := _value_ink()
	draw_rect(box.grow(-1.0), ink, false, 2.0)
	if on:
		draw_rect(box.grow(-5.0), ink)
	HudPaint.text(
		self,
		VALUE_FONT,
		"On" if on else "Off",
		Vector2(box.end.x + 12.0, _baseline()),
		TEXT_SIZE,
		ink
	)


func _baseline() -> float:
	return size.y / 2.0 + TEXT_SIZE * 0.36


func _value_ink() -> Color:
	return UiTheme.TEXT if is_lit() else (MUTED if muted else UiTheme.TEXT_VALUE)


## The key in caps; while it waits for one, an outline round the cell.
func _draw_binding() -> void:
	var cell := Rect2(VALUE_X, 0, BIND_W, size.y)
	if waiting:
		draw_rect(cell.grow_individual(8, -6, 0, -6), UiTheme.TEXT, false, 2.0)
	HudPaint.text(
		self,
		VALUE_FONT,
		(control as Button).text.to_upper(),
		Vector2(cell.position.x, _baseline()),
		TEXT_SIZE,
		UiTheme.TEXT if waiting else _value_ink(),
		0.0,
		false
	)


func _set_lit(on: bool) -> void:
	if value_label != null:
		value_label.add_theme_color_override(
			&"font_color", UiTheme.TEXT if on else UiTheme.TEXT_VALUE
		)
	if kind == Kind.TEXT:
		control.add_theme_color_override(&"font_color", UiTheme.TEXT if on else UiTheme.TEXT_VALUE)
		if on:
			(control as LineEdit).caret_column = (control as LineEdit).text.length()
	_colour_name()


## A muted row (its device locked out of play) reads dim, label, value, and
## slider alike, until it takes focus.
func _colour_name() -> void:
	if name_label == null:
		return
	var dim := muted and not is_lit()
	name_label.add_theme_color_override(&"font_color", MUTED if dim else UiTheme.TEXT)
	# One grey for everything on a locked row: white drawn through it reads
	# as that grey.
	if kind == Kind.SLIDER:
		control.modulate = MUTED if dim else Color.WHITE
	elif kind == Kind.CHOICE:
		control.modulate = MUTED if dim else Color.WHITE
		control.add_theme_color_override(&"font_color", Color.WHITE if dim else UiTheme.TEXT_VALUE)
	if value_label != null:
		value_label.add_theme_color_override(&"font_color", MUTED if dim else UiTheme.TEXT_VALUE)
	queue_redraw()


## The mouse moving over the row asks the menu to focus it, so hover and
## focus are one and the same.
func _on_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and not is_lit():
		hovered.emit()


## The row draws the focus and the check box itself, so the control inside
## shows none of its own chrome.
func _quiet_control() -> void:
	var none := StyleBoxEmpty.new()
	match kind:
		Kind.TOGGLE:
			var blank := ImageTexture.create_from_image(
				Image.create(1, 1, false, Image.FORMAT_RGBA8)
			)
			for icon: StringName in [
				&"checked", &"unchecked", &"checked_disabled", &"unchecked_disabled"
			]:
				control.add_theme_icon_override(icon, blank)
			_no_styles(none)
		Kind.CHOICE:
			var value := StyleBoxEmpty.new()
			value.content_margin_left = VALUE_X
			value.content_margin_right = 16.0
			for state: StringName in [
				&"normal", &"hover", &"pressed", &"hover_pressed", &"disabled"
			]:
				control.add_theme_stylebox_override(state, value)
			control.add_theme_stylebox_override(&"focus", none)
			control.add_theme_constant_override(&"arrow_margin", 14)
			_quiet_list((control as OptionButton).get_popup())
		Kind.BIND:
			_no_styles(none)
			for colour: StringName in [
				&"font_color",
				&"font_hover_color",
				&"font_focus_color",
				&"font_pressed_color",
				&"font_hover_pressed_color",
			]:
				control.add_theme_color_override(colour, Color.TRANSPARENT)
		Kind.SLIDER:
			control.add_theme_stylebox_override(&"focus", none)
		Kind.TEXT:
			# A name field: the value in grey like any other, a caret while typing.
			for state: StringName in [&"normal", &"focus", &"read_only"]:
				control.add_theme_stylebox_override(state, none)
			control.add_theme_color_override(&"font_color", UiTheme.TEXT_VALUE)
			control.add_theme_font_override(&"font", VALUE_FONT)
			control.add_theme_font_size_override(&"font_size", TEXT_SIZE)
			control.add_theme_color_override(&"caret_color", UiTheme.TEXT)
			control.add_theme_constant_override(&"caret_width", 2)


func _no_styles(none: StyleBox) -> void:
	for state: StringName in [
		&"normal", &"hover", &"pressed", &"hover_pressed", &"disabled", &"focus"
	]:
		control.add_theme_stylebox_override(state, none)


## A drop-down's list opens under the value column, as wide as it, with no
## radio dots; the item under the cursor or focus takes the focus box.
func _quiet_list(popup: PopupMenu) -> void:
	var blank := ImageTexture.create_from_image(Image.create(1, 1, false, Image.FORMAT_RGBA8))
	for icon: StringName in [&"radio_checked", &"radio_unchecked", &"checked", &"unchecked"]:
		popup.add_theme_icon_override(icon, blank)
	popup.add_theme_constant_override(&"item_start_padding", 0)
	popup.add_theme_constant_override(&"h_separation", 0)
	popup.add_theme_stylebox_override(
		&"panel", UiTheme.outlined(UiTheme.BG, UiTheme.LINE_HI, 1, 0.0, 4.0)
	)
	popup.add_theme_constant_override(&"v_separation", 14)
	popup.visibility_changed.connect(_place_list.bind(popup))


func _place_list(popup: PopupMenu) -> void:
	if not popup.visible:
		return
	var scale := get_global_transform_with_canvas().get_scale().x
	# The items' text lines up with the value on the row.
	var left := int(get_global_transform_with_canvas().origin.x + (VALUE_X - LIST_TEXT_X) * scale)
	popup.position.x = left
	popup.size.x = int((size.x - VALUE_X + LIST_TEXT_X) * scale)
