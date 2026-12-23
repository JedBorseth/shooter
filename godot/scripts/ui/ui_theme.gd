extends RefCounted
## The game's one UI theme, built in code: colour tokens, the type stack, and a
## style for every Control the menus and HUD use. The `UiThemeLoader` autoload
## merges it into Godot's default theme at startup, so every Control (including
## ones under a CanvasLayer) picks it up without a `theme` property.
##
## Look: a current ranked Call of Duty menu, in our own art. Flat near-black
## surfaces, one condensed typeface, and three rules that hold on every screen:
## - orange means focus and nothing else: a 2 px outline over a light fill of
##   the same orange, the same on a button, a row, a tab, and a tile;
## - white means chosen: the open tab, the picked difficulty, the class in use;
## - cyan and red mean the two teams, and yellow means you, in a match only.
## Titles and numerals are Barlow Condensed Bold, labels Barlow Condensed
## SemiBold, sentences Barlow. Nothing is set under 16 px at 1600x900.
## docs/art-direction.md has the reference.
##
## Load it with `preload`; everything here is static.

# --- Colour tokens ---------------------------------------------------------------

## Full-screen menu base and the darkest ink.
const INK := Color("07090c")
## Panels and tiles on menus.
const BG := Color("0e1216")
const PLATE := Color(0.105, 0.122, 0.145, 0.9)
const PLATE_STRONG := Color(0.03, 0.037, 0.047, 0.9)
const PLATE_HOVER := Color(0.16, 0.18, 0.21, 0.92)
const PLATE_CHOSEN := Color(0.2, 0.22, 0.25, 0.94)
## An empty loadout or item tile.
const TILE := Color("1b2026")
## 1 px borders and rules.
const LINE := Color("2c323a")
const LINE_HI := Color("3e4a58")
const HAIRLINE := Color(0.62, 0.66, 0.72, 0.22)
const TEXT := Color("f4f6f8")
const TEXT_DIM := Color("a4a9b1")
const TEXT_FAINT := Color("7d838c")
## Values in settings rows.
const TEXT_VALUE := Color("c3c7cd")
## Focus, and only focus. One orange for the whole UI.
const ACCENT := Color("f85a08")
const ACCENT_HOT := Color("ff6a1e")
## How strongly the focus fill tints what is under it.
const FOCUS_FILL := 0.24
const FOCUS_WIDTH := 2
## Yellow: you, and ready to use. In a match only.
const READY := Color("f8d808")
const READY_INK := Color("2a1a00")
## You: your name in lists and your arrow on the minimap.
const SELF := Color("e0f070")
## White plate with dark type: the chosen one of a few, and team names.
const LABEL_BOX := Color("e8ecee")
const LABEL_INK := Color("0a0c0e")
const ALLY := Color("7fd8d6")
const ENEMY := Color("e83a2c")
## Enemy names in the kill feed: a lighter salmon that reads on any sky.
const ENEMY_NAME := Color("f88070")
## Neutral, unclaimed objectives.
const NEUTRAL := Color("f8b464")
## Result banners.
const VICTORY := Color("2c6e0c")
const DEFEAT := Color("a00a20")
const BANNER := Color(0.23, 0.243, 0.267, 0.86)
## Damage, warnings, and errors.
const HARM := Color("e83a2c")
const GOOD := Color("6cc070")

# --- Type --------------------------------------------------------------------

const FONT_DIR := "res://assets/fonts/"
## Barlow Condensed: titles and big numerals in Bold; buttons, tabs, and labels
## in SemiBold; values and rows in Medium.
const DISPLAY := FONT_DIR + "BarlowCondensed-Bold.ttf"
const LABEL := FONT_DIR + "BarlowCondensed-SemiBold.ttf"
const LABEL_LIGHT := FONT_DIR + "BarlowCondensed-Medium.ttf"
## Barlow for sentences and longer text.
const BODY := FONT_DIR + "Barlow-Medium.ttf"

## Font sizes at the 1600x900 design resolution.
const SIZE_BODY := 18
const SIZE_LABEL := 18
const SIZE_BUTTON := 24


static func font(path: String) -> Font:
	return load(path) as Font


## A caps label face with a little letter-spacing, for eyebrows and section heads.
static func tracked(path: String, spacing := 1) -> FontVariation:
	var variation := FontVariation.new()
	variation.base_font = font(path)
	variation.spacing_glyph = spacing
	return variation


# --- Style boxes ---------------------------------------------------------------


static func plate(color := PLATE, margin_x := 18.0, margin_y := 10.0) -> StyleBoxFlat:
	var style := StyleBoxFlat.new()
	style.bg_color = color
	style.content_margin_left = margin_x
	style.content_margin_right = margin_x
	style.content_margin_top = margin_y
	style.content_margin_bottom = margin_y
	return style


## A plate with a border, for hairlines and keylines.
static func outlined(
	color: Color, border: Color, width := 1, margin_x := 18.0, margin_y := 10.0
) -> StyleBoxFlat:
	var style := plate(color, margin_x, margin_y)
	style.border_color = border
	style.set_border_width_all(width)
	return style


## The focus mark, over the control's own plate: a 2 px orange outline and a
## light orange fill. `HudShapes.focus_box` draws the same for drawn controls.
static func focus_ring() -> StyleBoxFlat:
	return outlined(Color(ACCENT, FOCUS_FILL), ACCENT, FOCUS_WIDTH, 0.0, 0.0)


static func _empty() -> StyleBoxEmpty:
	return StyleBoxEmpty.new()


static func _line(color: Color, thickness := 1) -> StyleBoxLine:
	var style := StyleBoxLine.new()
	style.color = color
	style.thickness = thickness
	return style


## A solid rectangle as a texture, for slider grabbers.
static func _block(size: Vector2i, color: Color) -> Texture2D:
	var image := Image.create(size.x, size.y, false, Image.FORMAT_RGBA8)
	image.fill(color)
	return ImageTexture.create_from_image(image)


## A small down chevron for drop-downs.
static func _chevron(color: Color) -> Texture2D:
	var image := Image.create(14, 9, false, Image.FORMAT_RGBA8)
	image.fill(Color.TRANSPARENT)
	for x in 14:
		var y := int(6.5 - absf(x - 6.5))
		image.set_pixel(x, y, color)
		image.set_pixel(x, y + 1, color)
	return ImageTexture.create_from_image(image)


# --- Theme -----------------------------------------------------------------------


static func build() -> Theme:
	var theme := Theme.new()
	theme.default_font = font(BODY)
	theme.default_font_size = SIZE_BODY
	_labels(theme)
	_buttons(theme)
	_inputs(theme)
	_containers(theme)
	_settings_types(theme)
	return theme


## A Label variation in `face` at `size`.
static func _label(
	theme: Theme, name: StringName, face: Font, size: int, colour: Color = TEXT
) -> void:
	_variation(theme, name, &"Label")
	theme.set_font(&"font", name, face)
	theme.set_font_size(&"font_size", name, size)
	theme.set_color(&"font_color", name, colour)


static func _labels(theme: Theme) -> void:
	theme.set_color(&"font_color", &"Label", TEXT)
	theme.set_color(&"font_shadow_color", &"Label", Color(0, 0, 0, 0))
	_label(theme, &"Wordmark", tracked(DISPLAY, 4), 116)
	_label(theme, &"Heading", font(DISPLAY), 30)
	_label(theme, &"SectionHeader", tracked(LABEL, 1), SIZE_LABEL, TEXT_DIM)
	_label(theme, &"HintLabel", font(BODY), 18, TEXT_DIM)
	_label(theme, &"FaintLabel", font(LABEL_LIGHT), 16, TEXT_FAINT)
	# A key or button name in a prompt ("ESC Back"): a 1 px box, white type.
	_label(theme, &"KeyCap", font(LABEL), 16)
	theme.set_stylebox(&"normal", &"KeyCap", outlined(Color(0, 0, 0, 0.4), TEXT_DIM, 1, 7.0, 1.0))
	# The word beside it, for prompts that are not buttons.
	_label(theme, &"FooterHint", font(LABEL_LIGHT), 19)
	theme.set_stylebox(&"panel", &"TooltipPanel", outlined(BG, LINE, 1, 10.0, 6.0))
	theme.set_color(&"font_color", &"TooltipLabel", TEXT)


static func _button_styles(
	theme: Theme, type: StringName, normal: StyleBox, hover: StyleBox, pressed: StyleBox
) -> void:
	theme.set_stylebox(&"normal", type, normal)
	theme.set_stylebox(&"hover", type, hover)
	theme.set_stylebox(&"pressed", type, pressed)
	theme.set_stylebox(&"hover_pressed", type, pressed)
	theme.set_stylebox(&"focus", type, focus_ring())
	var disabled := normal.duplicate() as StyleBox
	if disabled is StyleBoxFlat:
		(disabled as StyleBoxFlat).bg_color.a *= 0.5
	theme.set_stylebox(&"disabled", type, disabled)


static func _button_colors(theme: Theme, type: StringName, text: Color, chosen: Color) -> void:
	theme.set_color(&"font_color", type, text)
	theme.set_color(&"font_hover_color", type, TEXT)
	theme.set_color(&"font_focus_color", type, TEXT)
	theme.set_color(&"font_pressed_color", type, chosen)
	theme.set_color(&"font_hover_pressed_color", type, chosen)
	theme.set_color(&"font_disabled_color", type, TEXT_FAINT)
	theme.set_color(&"icon_normal_color", type, text)
	theme.set_color(&"icon_hover_color", type, TEXT)
	theme.set_color(&"icon_pressed_color", type, chosen)
	theme.set_color(&"icon_focus_color", type, TEXT)


static func _buttons(theme: Theme) -> void:
	# Every button is the same flat plate; only its size and margins differ.
	theme.set_font(&"font", &"Button", font(LABEL))
	theme.set_font_size(&"font_size", &"Button", SIZE_BUTTON)
	theme.set_constant(&"h_separation", &"Button", 10)
	_button_styles(
		theme,
		&"Button",
		plate(PLATE, 20.0, 8.0),
		plate(PLATE_HOVER, 20.0, 8.0),
		plate(PLATE_CHOSEN, 20.0, 8.0)
	)
	_button_colors(theme, &"Button", TEXT, TEXT)

	# One of a few choices side by side (bot difficulty): the chosen one is white.
	_variation(theme, &"SegmentButton", &"Button")
	_button_styles(
		theme,
		&"SegmentButton",
		plate(PLATE, 20.0, 6.0),
		plate(PLATE_HOVER, 20.0, 6.0),
		plate(LABEL_BOX, 20.0, 6.0)
	)
	_button_colors(theme, &"SegmentButton", TEXT_DIM, LABEL_INK)

	# A small button beside a row ("Forget").
	_variation(theme, &"QuietButton", &"Button")
	theme.set_font_size(&"font_size", &"QuietButton", 19)
	_button_styles(
		theme,
		&"QuietButton",
		plate(PLATE, 14.0, 5.0),
		plate(PLATE_HOVER, 14.0, 5.0),
		plate(PLATE_CHOSEN, 14.0, 5.0)
	)
	_button_colors(theme, &"QuietButton", TEXT_DIM, TEXT)

	# A footer prompt you can click: the words after a key cap.
	_variation(theme, &"PromptButton", &"Button")
	theme.set_font(&"font", &"PromptButton", font(LABEL_LIGHT))
	theme.set_font_size(&"font_size", &"PromptButton", 19)
	for state: StringName in [&"normal", &"hover", &"pressed", &"hover_pressed", &"disabled"]:
		theme.set_stylebox(state, &"PromptButton", _empty())
	theme.set_stylebox(&"focus", &"PromptButton", _empty())
	_button_colors(theme, &"PromptButton", Color(TEXT, 0.9), TEXT)

	# Check box.
	theme.set_font(&"font", &"CheckButton", font(LABEL))
	theme.set_font_size(&"font_size", &"CheckButton", 20)
	for state: StringName in [&"normal", &"hover", &"pressed", &"hover_pressed", &"disabled"]:
		theme.set_stylebox(state, &"CheckButton", _empty())
	theme.set_stylebox(&"focus", &"CheckButton", focus_ring())
	_button_colors(theme, &"CheckButton", TEXT, TEXT)


static func _inputs(theme: Theme) -> void:
	theme.set_font(&"font", &"LineEdit", font(LABEL_LIGHT))
	theme.set_font_size(&"font_size", &"LineEdit", 22)
	theme.set_stylebox(&"normal", &"LineEdit", plate(PLATE, 20.0, 6.0))
	theme.set_stylebox(&"focus", &"LineEdit", focus_ring())
	theme.set_stylebox(&"read_only", &"LineEdit", plate(PLATE, 20.0, 6.0))
	theme.set_color(&"font_color", &"LineEdit", TEXT)
	theme.set_color(&"font_placeholder_color", &"LineEdit", TEXT_FAINT)
	theme.set_color(&"caret_color", &"LineEdit", TEXT)
	theme.set_color(&"selection_color", &"LineEdit", Color(ACCENT, 0.35))

	theme.set_font(&"font", &"OptionButton", font(LABEL_LIGHT))
	theme.set_font_size(&"font_size", &"OptionButton", 21)
	_button_styles(
		theme,
		&"OptionButton",
		plate(PLATE, 12.0, 5.0),
		plate(PLATE_HOVER, 12.0, 5.0),
		plate(PLATE_CHOSEN, 12.0, 5.0)
	)
	_button_colors(theme, &"OptionButton", TEXT_VALUE, TEXT)
	theme.set_icon(&"arrow", &"OptionButton", _chevron(TEXT))

	theme.set_stylebox(&"panel", &"PopupMenu", outlined(BG, LINE, 1, 4.0, 4.0))
	theme.set_stylebox(&"hover", &"PopupMenu", focus_ring())
	theme.set_font(&"font", &"PopupMenu", font(LABEL_LIGHT))
	theme.set_font_size(&"font_size", &"PopupMenu", 21)
	theme.set_color(&"font_color", &"PopupMenu", TEXT_VALUE)
	theme.set_color(&"font_hover_color", &"PopupMenu", TEXT)
	theme.set_constant(&"v_separation", &"PopupMenu", 8)

	var bar_fill := plate(TEXT, 0.0, 0.0)
	theme.set_stylebox(&"background", &"ProgressBar", plate(Color(1, 1, 1, 0.15), 0.0, 0.0))
	theme.set_stylebox(&"fill", &"ProgressBar", bar_fill)
	theme.set_color(&"font_color", &"ProgressBar", TEXT)


static func _containers(theme: Theme) -> void:
	theme.set_stylebox(&"panel", &"PanelContainer", plate(PLATE_STRONG, 24.0, 20.0))
	theme.set_stylebox(&"panel", &"Panel", plate(PLATE, 0.0, 0.0))
	theme.set_stylebox(&"separator", &"HSeparator", _line(LINE))
	theme.set_constant(&"separation", &"HSeparator", 12)
	theme.set_stylebox(&"separator", &"VSeparator", _line(LINE))

	var scroll := plate(Color(1, 1, 1, 0.05), 2.0, 2.0)
	var grabber := plate(Color(1, 1, 1, 0.35), 2.0, 2.0)
	var grabber_hot := plate(Color(1, 1, 1, 0.7), 2.0, 2.0)
	for bar: StringName in [&"VScrollBar", &"HScrollBar"]:
		theme.set_stylebox(&"scroll", bar, scroll)
		theme.set_stylebox(&"scroll_focus", bar, scroll)
		theme.set_stylebox(&"grabber", bar, grabber)
		theme.set_stylebox(&"grabber_highlight", bar, grabber_hot)
		theme.set_stylebox(&"grabber_pressed", bar, grabber_hot)


## The Settings screen (`option_row.gd` draws its rows): the tab strip, the
## slider, section names, and the description pane.
static func _settings_types(theme: Theme) -> void:
	_variation(theme, &"OptionTabs", &"TabBar")
	theme.set_font(&"font", &"OptionTabs", font(LABEL))
	theme.set_font_size(&"font_size", &"OptionTabs", 23)
	var closed := plate(Color.TRANSPARENT, 24.0, 8.0)
	var open := plate(PLATE, 24.0, 8.0)
	open.border_color = TEXT
	open.border_width_bottom = 3
	theme.set_stylebox(&"tab_unselected", &"OptionTabs", closed)
	theme.set_stylebox(&"tab_hovered", &"OptionTabs", plate(PLATE_HOVER, 24.0, 8.0))
	theme.set_stylebox(&"tab_selected", &"OptionTabs", open)
	theme.set_stylebox(&"tab_focus", &"OptionTabs", focus_ring())
	theme.set_color(&"font_unselected_color", &"OptionTabs", TEXT_DIM)
	theme.set_color(&"font_hovered_color", &"OptionTabs", TEXT)
	theme.set_color(&"font_selected_color", &"OptionTabs", TEXT)
	theme.set_constant(&"h_separation", &"OptionTabs", 4)
	theme.set_constant(&"tab_separation", &"OptionTabs", 4)
	# The blank end tabs that hold the previous and next tab keys.
	_variation(theme, &"OptionTabStub", &"Button")
	for state: StringName in [&"normal", &"hover", &"pressed", &"hover_pressed", &"focus"]:
		theme.set_stylebox(state, &"OptionTabStub", _empty())

	# A slider: a thin track, white up to the value, and a slim white thumb.
	_variation(theme, &"OptionSlider", &"HSlider")
	theme.set_stylebox(&"slider", &"OptionSlider", plate(Color(1, 1, 1, 0.22), 0.0, 1.5))
	for state: StringName in [&"grabber_area", &"grabber_area_highlight"]:
		theme.set_stylebox(state, &"OptionSlider", plate(TEXT, 0.0, 1.5))
	theme.set_stylebox(&"focus", &"OptionSlider", _empty())
	for state: StringName in [&"grabber", &"grabber_highlight"]:
		theme.set_icon(state, &"OptionSlider", _block(Vector2i(6, 18), TEXT))
	theme.set_icon(&"grabber_disabled", &"OptionSlider", _block(Vector2i(6, 18), TEXT_FAINT))
	theme.set_icon(&"tick", &"OptionSlider", _block(Vector2i(1, 5), Color(1, 1, 1, 0.3)))

	_label(theme, &"SettingName", font(LABEL_LIGHT), 21)
	_label(theme, &"ValueLabel", font(LABEL_LIGHT), 21, TEXT_VALUE)
	# Section names over a group of rows ("Controller"), and the grey tag
	# beside one whose device is locked out of play.
	_label(theme, &"OptionHeading", font(LABEL), 20, TEXT_DIM)
	_label(theme, &"OptionLock", font(LABEL), 16, TEXT_DIM)
	_label(theme, &"OptionNote", font(LABEL_LIGHT), 19, TEXT_DIM)
	# The description pane: the setting's name, then what it does.
	_label(theme, &"OptionInfoTitle", font(DISPLAY), 32)
	_label(theme, &"OptionInfoText", font(BODY), 19, Color(TEXT, 0.8))
	theme.set_constant(&"line_spacing", &"OptionInfoText", 5)


static func _variation(theme: Theme, name: StringName, base: StringName) -> void:
	theme.set_type_variation(name, base)
