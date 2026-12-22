extends HBoxContainer
## A menu's footer prompts: key caps with what each does ("ENTER Select",
## "ESC Back"), left to right in the frame's footer band. The caps follow the
## device used last (`Settings.menu_controller`): the keyboard key, or the
## controller button's glyph, as Call of Duty's menus swap their button hints
## the moment a controller is touched.
##
## Make one with `footer`, which places it on a `ScreenFrame` stage, or add it
## to a scene and `bind` cap Labels that are already there.

const Glyphs := preload("res://scripts/ui/glyphs.gd")

## Height of a glyph in the footer; the button fills three quarters of it,
## about a key cap's height.
const GLYPH_SIZE := 32.0

## [cap Label, glyph TextureRect, action] for each bound cap.
var _caps: Array = []


## A footer on `stage` (`ScreenFrame.stage`), inside the frame's footer band.
static func footer(stage: Control) -> HBoxContainer:
	var bar: HBoxContainer = (load("res://scripts/ui/footer_keys.gd") as GDScript).new()
	bar.name = "Footer"
	bar.set_anchors_preset(Control.PRESET_BOTTOM_WIDE)
	bar.offset_left = ScreenFrame.MARGIN_X
	bar.offset_right = -ScreenFrame.MARGIN_X
	bar.offset_top = -ScreenFrame.FOOTER_HEIGHT
	bar.offset_bottom = 0.0
	bar.add_theme_constant_override(&"separation", 28)
	stage.add_child(bar)
	return bar


func _ready() -> void:
	Settings.prompts_changed.connect(refresh)
	refresh()


## Adds "`action`'s key, `words`" and returns the words as a button, for the
## mouse. It never takes focus: the key itself does the same.
func prompt(action: StringName, words: String) -> Button:
	var group := HBoxContainer.new()
	group.name = words.to_pascal_case().validate_node_name()
	group.add_theme_constant_override(&"separation", 10)
	add_child(group)
	var cap := Label.new()
	cap.name = "Key"
	cap.theme_type_variation = &"KeyCap"
	cap.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	cap.text = Settings.key_label(action, false).to_upper()
	group.add_child(cap)
	bind(cap, action)
	var button := Button.new()
	button.name = "Word"
	button.text = words
	button.focus_mode = Control.FOCUS_NONE
	button.theme_type_variation = &"PromptButton"
	button.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	group.add_child(button)
	return button


## A quiet line at the footer's right end (the build).
func note(words: String) -> Label:
	var gap := Control.new()
	gap.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	gap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(gap)
	var label := Label.new()
	label.name = "Note"
	label.text = words
	label.theme_type_variation = &"FaintLabel"
	label.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	add_child(label)
	return label


## Shows `action`'s controller glyph beside `cap`, in its place, while the
## controller is the device used last.
func bind(cap: Label, action: StringName) -> void:
	var icon := TextureRect.new()
	icon.name = cap.name + "Glyph"
	icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	icon.custom_minimum_size = Vector2(GLYPH_SIZE, GLYPH_SIZE)
	icon.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	cap.add_sibling(icon)
	_caps.append([cap, icon, action])
	refresh()


func refresh() -> void:
	for entry: Array in _caps:
		var key: String = Settings.key_label(entry[2], Settings.menu_controller)
		var glyph: Texture2D = Glyphs.texture(key) if Glyphs.is_pad(key) else null
		(entry[1] as TextureRect).texture = glyph
		(entry[1] as TextureRect).visible = glyph != null
		(entry[0] as Label).visible = glyph == null
