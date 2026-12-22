extends CanvasLayer
## Watches which input device is used (made by the `Settings` autoload).
##
## Under Automatic it hands play to the device in use. In a menu any press
## does. In a match only a button, key, or trigger does, and only once the
## device that plays has been still for `STILL`, so neither a drifting stick
## nor a bumped mouse or controller takes over a fight.
##
## It also shows a short notice low in the middle of the screen, clear of the
## match bar and the crosshair: when a controller connects or disconnects, and
## when someone plays with a device they locked out, so a dead keyboard or
## controller never looks like a bug.

const UiTheme := preload("res://scripts/ui/ui_theme.gd")

## Seconds a notice stays up, then fades.
const SHOW_TIME := 4.5
## Seconds before locked-device input is mentioned again.
const LOCKED_REPEAT := 20.0
## Milliseconds the playing device must have been still before the other one
## takes over in a match.
const STILL := 1000
## Where the notice's foot sits, over the menus' footer (900 px tall).
const FOOT := 830.0
## A stick or trigger pushed this far is a press, and one that has moved this
## much since it was last counted is in use: drift does neither.
const PUSHED := 0.6
const MOVED := 0.15
## A mouse that moves less than this many pixels at once is only jittering.
const JITTER := 3.0

## The `Settings` autoload, which makes this node. Held here rather than named,
## because the autoload's name does not resolve in a script it preloads.
var settings: Node
## Tests: act as in a match, for a display that cannot capture the mouse.
var pretend_play := false
var _panel: PanelContainer
var _label: Label
var _tween: Tween
var _locked_cooldown := 0.0
## When keyboard and mouse, and a controller, were last used (`Time` ms).
var _used: Array[int] = [-STILL, -STILL]
## Each pushed axis as last counted, by "device:axis".
var _axes := {}


func _ready() -> void:
	layer = 20
	process_mode = Node.PROCESS_MODE_ALWAYS
	_panel = PanelContainer.new()
	_panel.add_theme_stylebox_override(&"panel", UiTheme.plate(UiTheme.PLATE_STRONG, 22.0, 12.0))
	_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_panel.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	_panel.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_panel.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_panel.offset_top = FOOT - 900.0
	_panel.offset_bottom = FOOT - 900.0
	_label = Label.new()
	_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_label.add_theme_font_size_override(&"font_size", UiTheme.SIZE_BODY)
	_panel.add_child(_label)
	add_child(_panel)
	_panel.modulate.a = 0.0
	_panel.hide()
	Input.joy_connection_changed.connect(_on_joy_changed)


func _process(delta: float) -> void:
	_locked_cooldown = maxf(_locked_cooldown - delta, 0.0)


## Shows `text` for a few seconds.
func show_notice(text: String) -> void:
	_label.text = text
	_panel.reset_size()
	_panel.show()
	if _tween != null:
		_tween.kill()
	_tween = create_tween()
	_tween.tween_property(_panel, ^"modulate:a", 1.0, 0.15)
	_tween.tween_interval(SHOW_TIME)
	_tween.tween_property(_panel, ^"modulate:a", 0.0, 0.4)
	_tween.tween_callback(_panel.hide)


## The text shown now, or "" (tests).
func current_text() -> String:
	return _label.text if _panel.visible else ""


func _on_joy_changed(device: int, connected: bool) -> void:
	if settings == null:
		return
	var automatic: bool = settings.input_device == settings.InputDevice.AUTO
	if connected and automatic:
		show_notice("%s connected. Press a button on it to play." % Input.get_joy_name(device))
	elif connected and not settings.uses_controller():
		show_notice(
			(
				(
					"%s connected. To play with it, set Input device to Controller"
					+ " in Settings > Controls."
				)
				% Input.get_joy_name(device)
			)
		)
	elif not connected and settings.uses_controller() and Input.get_connected_joypads().is_empty():
		show_notice(
			(
				"Controller disconnected. Reconnect it%s to keep playing."
				% (", or press a key," if automatic else "")
			)
		)


## Every deliberate press tells `Settings` which device was used last, so menu
## hints follow it, and under Automatic may hand play to it. Play with a
## locked-out device (in game, not in menus) gets a reminder.
func _input(event: InputEvent) -> void:
	if settings == null:
		return
	var pad: bool = settings.is_controller_event(event)
	# Asked before this event counts as use itself.
	var free := Time.get_ticks_msec() - _used[int(not pad)] >= STILL
	if _in_use(event):
		_used[int(pad)] = Time.get_ticks_msec()
	if not _deliberate(event):
		return
	settings.note_device(pad, event.device if pad else -1)
	if pad == settings.uses_controller():
		return
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and not pretend_play:
		settings.play_with(pad)
	elif _shared(event):
		return
	elif settings.input_device != settings.InputDevice.AUTO:
		_remind()
	elif free and not _is_stick(event) and not _holding():
		settings.play_with(pad)
		# The press that took over should do its job too: it was read before
		# its button was bound, so it is sent again.
		get_viewport().set_input_as_handled()
		Input.parse_input_event(event.duplicate())


## Whether the device that plays holds a button or key down now. Its sticks do
## not count: a controller put down can rest on one.
func _holding() -> bool:
	if not settings.uses_controller():
		return InputMap.get_actions().any(
			func(action: StringName) -> bool:
				return not action.begins_with("ui_") and Input.is_action_pressed(action)
		)
	for pad in Input.get_connected_joypads():
		for button in JOY_BUTTON_SDL_MAX:
			if Input.is_joy_button_pressed(pad, button):
				return true
	return false


func _remind() -> void:
	if _locked_cooldown > 0.0:
		return
	_locked_cooldown = LOCKED_REPEAT
	show_notice(
		(
			(
				"Input device is Controller, so keyboard and mouse are off."
				if settings.uses_controller()
				else "Input device is Keyboard & mouse, so the controller is off."
			)
			+ " Change it in Settings > Controls."
		)
	)


## Whether `event` shows its device in someone's hands: a press, a held key's
## repeat, a stick or trigger on the move, or a real mouse movement.
func _in_use(event: InputEvent) -> bool:
	if event is InputEventJoypadMotion:
		var motion := event as InputEventJoypadMotion
		var axis := "%d:%d" % [motion.device, motion.axis]
		if absf(motion.axis_value - float(_axes.get(axis, 0.0))) < MOVED:
			return false
		_axes[axis] = motion.axis_value
		return absf(motion.axis_value) > PUSHED
	if event is InputEventMouseMotion:
		return (event as InputEventMouseMotion).relative.length() >= JITTER
	return event.is_pressed()


## A stick, whose push alone never takes over a match: one lying on a desk
## can be held over by its own weight. Triggers can.
static func _is_stick(event: InputEvent) -> bool:
	return event is InputEventJoypadMotion and (event as InputEventJoypadMotion).axis < 4


## A press, not stick drift, a key release, or a nudge of the mouse.
static func _deliberate(event: InputEvent) -> bool:
	if event is InputEventJoypadMotion:
		return absf((event as InputEventJoypadMotion).axis_value) > PUSHED
	if event is InputEventJoypadButton or event is InputEventKey or event is InputEventMouseButton:
		return event.is_pressed() and not event.is_echo()
	return false


## Pause and chat work on either device, so they are not "locked" input.
func _shared(event: InputEvent) -> bool:
	for action: StringName in settings.SHARED_ACTIONS:
		if InputMap.has_action(action) and event.is_action(action):
			return true
	return false
