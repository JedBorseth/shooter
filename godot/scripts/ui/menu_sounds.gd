extends Node
## Autoload `MenuSounds`: every menu's sounds, on every screen. Moving onto an
## item ticks, choosing it throws a switch, going back lets the switch go, and
## taking a class or an item puts a gun in your hands. Nothing registers: a
## button sounds because it is a button. One with meta `sound` names its own
## (`&"equip"`), or none (`&""`).
##
## `MenuFocus` gives the pointed-at button the focus, so the mouse, the keys, and
## a controller all tick the same way: on the focus moving. Focus a menu moves
## by itself (opening on its first item) is silent.

## Loaded, not preloaded: an autoload compiles before a fresh checkout has
## imported them.
const PATH := "res://assets/audio/ui/%s.ogg"
const SOUNDS: Array[StringName] = [&"hover", &"click", &"back", &"equip"]
const LEVEL_DB := -4.0
## The words that take you out of somewhere.
const WAYS_OUT: Array[String] = ["back", "cancel", "close", "leave match", "quit", "no", "stay"]
const DIRECTIONS: Array[StringName] = [
	&"ui_up", &"ui_down", &"ui_left", &"ui_right", &"ui_focus_next", &"ui_focus_prev"
]
## The focus moved because of the player this soon after their input (ms).
const MOVED_WITHIN := 90
## One sound does not repeat faster than this (ms).
const REPEAT_MS := 40

## The last sounds played, newest last (tests).
var played: Array[StringName] = []

var _voices := {}
var _last_at := {}
var _moved_at := -MOVED_WITHIN


func _ready() -> void:
	# The pause menu pauses the tree.
	process_mode = Node.PROCESS_MODE_ALWAYS
	for sound in SOUNDS:
		var voice := AudioStreamPlayer.new()
		if ResourceLoader.exists(PATH % sound):
			voice.stream = load(PATH % sound)
		voice.bus = &"UI"
		voice.volume_db = LEVEL_DB
		voice.max_polyphony = 3
		add_child(voice)
		_voices[sound] = voice
	get_tree().node_added.connect(_on_node_added)
	get_viewport().gui_focus_changed.connect(_on_focus_changed)


func _input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		_moved_at = Time.get_ticks_msec()
		return
	if event.is_action_pressed(&"ui_cancel") and Input.mouse_mode == Input.MOUSE_MODE_VISIBLE:
		play(&"back")
		return
	for action in DIRECTIONS:
		if event.is_action_pressed(action, true):
			_moved_at = Time.get_ticks_msec()
			return


func play(sound: StringName) -> void:
	# A footer's Back button and its key are one press.
	var now := Time.get_ticks_msec()
	if not _voices.has(sound) or now - int(_last_at.get(sound, -REPEAT_MS)) < REPEAT_MS:
		return
	_last_at[sound] = now
	(_voices[sound] as AudioStreamPlayer).play()
	played.append(sound)
	if played.size() > 16:
		played.pop_front()


## What pressing `button` sounds like.
static func sound_of(button: BaseButton) -> StringName:
	if button.has_meta(&"sound"):
		return button.get_meta(&"sound")
	var words := button as Button
	var said := words.text.strip_edges().to_lower() if words != null else ""
	return &"back" if said in WAYS_OUT else &"click"


func _on_node_added(node: Node) -> void:
	var button := node as BaseButton
	if button != null and not button.pressed.is_connected(_on_pressed.bind(button)):
		button.pressed.connect(_on_pressed.bind(button))


func _on_pressed(button: BaseButton) -> void:
	play(sound_of(button))


func _on_focus_changed(_control: Control) -> void:
	# A held direction repeats without a new event (`menu_focus.gd`).
	var held := DIRECTIONS.any(
		func(action: StringName) -> bool: return Input.is_action_pressed(action)
	)
	if held or Time.get_ticks_msec() - _moved_at < MOVED_WITHIN:
		play(&"hover")
