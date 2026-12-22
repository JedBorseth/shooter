extends Control
## The class screen, full screen: the class list, loadout, and editor
## (`class_menu.gd`) in the menus' frame. The title screen opens it from
## Classes; in a match `tdm_hud.gd` opens it (L, or D-pad up), and in a
## server's lobby it adds the two teams (`lobby_teams.gd`) and the Ready
## button on the right.

## Back out of the class list, or the class key: the owner puts us away.
signal closed

const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const ClassMenu := preload("res://scripts/net/class_menu.gd")
const LobbyTeams := preload("res://scripts/net/lobby_teams.gd")
const FooterKeys := preload("res://scripts/ui/footer_keys.gd")
const BLUR: Shader = preload("res://shaders/menu_blur.gdshader")

const TITLE := "Classes"
## Milliseconds after opening in which the same button closes it again.
const DOUBLE_TAP := 600

## The match being played; null on the title screen.
var client: NetClient
## A line at the footer's right end ("Applies from your next spawn.").
var status := "":
	set(value):
		if status != value:
			status = value
			if _status_label != null:
				_status_label.text = value
## The lobby's teams and Ready button show.
var ready_allowed := false:
	set(value):
		if ready_allowed != value:
			ready_allowed = value
			_refresh()

var class_menu: VBoxContainer
var ready_button: Button
var lobby_teams: Control

var _opened_at := 0
var _frame: ScreenFrame
var _status_label: Label
var _select: Button
var _back: Button


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	# The game behind it, blurred and darkened, so nothing under the menu
	# competes with it.
	var backdrop := ColorRect.new()
	var blur := ShaderMaterial.new()
	blur.shader = BLUR
	backdrop.material = blur
	backdrop.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(backdrop)
	_frame = ScreenFrame.new()
	_frame.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_frame.title = TITLE
	add_child(_frame)
	class_menu = ClassMenu.new()
	class_menu.client = client
	class_menu.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(class_menu)
	var stage := ScreenFrame.stage()
	add_child(stage)
	lobby_teams = LobbyTeams.new()
	lobby_teams.client = client
	lobby_teams.position = Vector2(ClassMenu.RIGHT - LobbyTeams.WIDTH, ClassMenu.TOP)
	stage.add_child(lobby_teams)
	ready_button = Button.new()
	ready_button.name = "Ready"
	ready_button.text = "READY"
	ready_button.position = Vector2(ClassMenu.RIGHT - LobbyTeams.WIDTH, ClassMenu.EDIT_Y)
	ready_button.size = Vector2(LobbyTeams.WIDTH, ClassMenu.ACTION.y)
	stage.add_child(ready_button)
	var footer := FooterKeys.footer(stage)
	_select = footer.prompt(&"ui_accept", "Equip")
	_select.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_back = footer.prompt(&"ui_cancel", "Back")
	_back.name = "Back"
	_back.pressed.connect(back)
	_status_label = footer.note(status)
	class_menu.view_changed.connect(_refresh)
	visibility_changed.connect(func() -> void: _opened_at = Time.get_ticks_msec())
	_refresh()
	if client == null:
		class_menu.focus_first()


## Esc or B: out of the items, then the editor, then the menu.
## Handled here first, so a text field cannot keep the key for itself.
func _input(event: InputEvent) -> void:
	if not is_visible_in_tree() or event.is_echo():
		return
	if event.is_action_pressed(&"ui_cancel") or event.is_action_pressed(&"pause"):
		get_viewport().set_input_as_handled()
		back()
	elif client != null and event is InputEventJoypadButton and _closes(event):
		get_viewport().set_input_as_handled()
		closed.emit()


## Whether the controller's class button puts the screen away again. It is
## D-pad up, which also moves up the list, so it closes the screen when it has
## nowhere to move (the top class) or comes straight after opening it.
func _closes(event: InputEvent) -> bool:
	if not event.is_action_pressed(&"loadout") or class_menu.editing():
		return false
	if not event.is_action(&"ui_up") or class_menu.at_top():
		return true
	return Time.get_ticks_msec() - _opened_at < DOUBLE_TAP


func back() -> void:
	if class_menu.editing():
		class_menu.close_editor()
	else:
		closed.emit()


## Matches the title, the lobby's side, and the prompts to what is open.
func _refresh() -> void:
	if class_menu == null or _back == null:
		return
	var editing: bool = class_menu.editing()
	_frame.title = class_menu.title_text() if editing else TITLE
	var lobby := ready_allowed and not editing
	lobby_teams.visible = lobby
	ready_button.visible = lobby
	class_menu.beside_teams = lobby
	_select.text = "Select" if editing else "Equip"
