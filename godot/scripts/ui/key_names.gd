extends RefCounted
## What keyboard keys and mouse buttons are called in prompts and menus.
## `Settings.key_label` asks it; controller buttons and mouse images are in
## `glyphs.gd`. Load it with `preload`; everything here is static.

## Keys whose full names crowd a key cap, shortened as keyboards print them.
const KEY_SHORT_NAMES := {
	"Escape": "Esc",
	"Control": "Ctrl",
	"PageUp": "PgUp",
	"PageDown": "PgDn",
	"BackSpace": "Backspace",
	"CapsLock": "Caps",
}

const MOUSE_BUTTON_NAMES := {
	MOUSE_BUTTON_LEFT: "LMB",
	MOUSE_BUTTON_RIGHT: "RMB",
	MOUSE_BUTTON_MIDDLE: "MMB",
	MOUSE_BUTTON_WHEEL_UP: "Wheel up",
	MOUSE_BUTTON_WHEEL_DOWN: "Wheel down",
	MOUSE_BUTTON_XBUTTON1: "Mouse 4",
	MOUSE_BUTTON_XBUTTON2: "Mouse 5",
}

## Key labels by physical key (`_printed_key`).
static var _printed_keys: Dictionary[Key, Key] = {}


## A keyboard or mouse event's name.
static func of(event: InputEvent) -> String:
	if event is InputEventMouseButton:
		var button := (event as InputEventMouseButton).button_index
		return MOUSE_BUTTON_NAMES.get(button, "Mouse %d" % button)
	if event is InputEventKey:
		var key := event as InputEventKey
		var code := key.physical_keycode if key.physical_keycode != KEY_NONE else key.keycode
		if DisplayServer.get_name() != "headless" and key.physical_keycode != KEY_NONE:
			var label := _printed_key(key.physical_keycode)
			if label != KEY_NONE:
				code = label
		var name := OS.get_keycode_string(code)
		return KEY_SHORT_NAMES.get(name, name)
	return "?"


## Asks again from now on: the player may have changed keyboard layout.
static func forget() -> void:
	_printed_keys.clear()


## What the player's keyboard layout prints on a physical key. Prompts ask every
## frame, and on X11 each question is a round trip to the display server (tens
## of milliseconds in a bad frame), so answers are kept until the window is
## focused again: a player changes layout outside the game.
static func _printed_key(physical: Key) -> Key:
	if not _printed_keys.has(physical):
		_printed_keys[physical] = DisplayServer.keyboard_get_label_from_physical(physical)
	return _printed_keys[physical]
