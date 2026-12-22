extends RefCounted
## Reads settings files saved by older builds, for `Settings.load_settings`.
## Load it with `preload`; everything here is static.

## The file's version, under [file]. A file without one is from before 2.
const VERSION := 3

## Defaults that changed in version 2, with the old one: a file from before the change
## holds the old default whether or not the player ever looked at it, so it
## moves to the new one.
const OLD_DEFAULTS := {
	&"fullscreen": false,
	&"vsync": true,
	&"lens_effects": true,
}

## Look speed saved by builds before it became a level, as a multiplier.
const STICK_SENSITIVITY := &"stick_sensitivity"
## Mouse sensitivity saved by builds that briefly made it a level too.
const MOUSE_LEVEL := &"mouse_sensitivity_level"


static func stamp(config: ConfigFile) -> void:
	config.set_value("file", "version", VERSION)


## Brings `settings`, just read from `config`, up to date.
static func apply(settings: Node, config: ConfigFile) -> void:
	_sensitivity(settings, config)
	var version: Variant = config.get_value("file", "version", 0)
	var from: int = version if version is int else 0
	if from < 3:
		# Before Automatic, a controller found plugged in at the first launch
		# was saved as if the player had picked it.
		settings.input_device = settings.InputDevice.AUTO
	if from >= 2:
		return
	for key: StringName in OLD_DEFAULTS:
		if settings.get(key) == OLD_DEFAULTS[key]:
			settings.set(key, settings.DEFAULTS[key])


## Look speed saved as a multiplier becomes the nearest level, and mouse
## sensitivity saved as a level becomes its multiplier. Either old default
## becomes the current default.
static func _sensitivity(settings: Node, config: ConfigFile) -> void:
	# `get_value` with a null default errors when the key is missing, so
	# each old key is read only when it is there.
	if (
		not config.has_section_key("gamepad", &"stick_sensitivity_level")
		and config.has_section_key("gamepad", STICK_SENSITIVITY)
	):
		var old: Variant = config.get_value("gamepad", STICK_SENSITIVITY)
		if (old is int or old is float) and not is_nan(float(old)):
			settings.stick_sensitivity_level = (
				settings.DEFAULTS[&"stick_sensitivity_level"]
				if is_equal_approx(float(old), 1.0)
				else settings.sensitivity_level(float(old))
			)
	if (
		not config.has_section_key("controls", &"mouse_sensitivity")
		and config.has_section_key("controls", MOUSE_LEVEL)
	):
		var level: Variant = config.get_value("controls", MOUSE_LEVEL)
		if level is int and level in settings.SENSITIVITY_LEVEL_OPTIONS:
			settings.mouse_sensitivity = (
				settings.DEFAULTS[&"mouse_sensitivity"]
				if level == 7
				else settings.sensitivity_scale(level)
			)
