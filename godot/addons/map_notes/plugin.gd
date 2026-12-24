@tool
extends EditorPlugin
## Notes on a map, pinned where they apply (docs/editor-mcp.md). Turn on "Add
## notes" above the 3D view, click a spot, and type what should change there;
## click a pin to edit or delete it. Every note is saved at once, with its
## place, the camera, and a picture of the view, to map_notes/<scene>.json at
## the top of the repository. The pins are never part of the scene.

const PIN_PIXELS := 18.0
const REACH := 400.0
## How far ahead a note goes when the click hits nothing solid (metres).
const IN_THE_AIR := 12.0
## The world's own collision, without the player-only blockers (layer 16).
const SOLID := 1

var _toggle: Button
var _dialog: ConfirmationDialog
var _text: TextEdit
var _pins: Node3D
var _scene := ""
var _notes: Array = []
## The note being written, and the picture taken as it was clicked.
var _open := {}
var _picture: Image


func _enter_tree() -> void:
	_toggle = Button.new()
	_toggle.text = "Add notes"
	_toggle.toggle_mode = true
	_toggle.toggled.connect(_show_state)
	_toggle.tooltip_text = "Click a spot in the 3D view to say what should change there."
	add_control_to_container(CONTAINER_SPATIAL_EDITOR_MENU, _toggle)
	_text = TextEdit.new()
	_text.custom_minimum_size = Vector2(460, 140)
	_text.placeholder_text = "What should change here?"
	_text.wrap_mode = TextEdit.LINE_WRAPPING_BOUNDARY
	_dialog = ConfirmationDialog.new()
	_dialog.title = "Map note"
	_dialog.ok_button_text = "Save note"
	_dialog.add_child(_text)
	_dialog.add_button("Delete", true, "delete")
	_dialog.confirmed.connect(_keep)
	_dialog.custom_action.connect(func(_action: StringName) -> void: _delete())
	EditorInterface.get_base_control().add_child(_dialog)
	set_input_event_forwarding_always_enabled()
	scene_changed.connect(_load)
	_load.call_deferred(EditorInterface.get_edited_scene_root())


## The editor's theme draws a pressed button almost like any other.
func _show_state(on: bool) -> void:
	_toggle.text = "● Adding notes: click a spot (press to stop)" if on else "Add notes"
	_toggle.modulate = Color(1.0, 0.9, 0.2) if on else Color.WHITE


func _exit_tree() -> void:
	remove_control_from_container(CONTAINER_SPATIAL_EDITOR_MENU, _toggle)
	_toggle.queue_free()
	_dialog.queue_free()
	if is_instance_valid(_pins):
		_pins.queue_free()


func _forward_3d_gui_input(camera: Camera3D, event: InputEvent) -> int:
	var click := event as InputEventMouseButton
	if not _toggle.button_pressed or _scene.is_empty() or click == null:
		return AFTER_GUI_INPUT_PASS
	if click.button_index != MOUSE_BUTTON_LEFT:
		return AFTER_GUI_INPUT_PASS
	if click.pressed:
		_picture = camera.get_viewport().get_texture().get_image()
		_open = _note_under(camera, click.position)
		if _open.is_empty():
			_open = _new_note(camera, click.position)
		_text.text = String(_open.text)
		_dialog.popup_centered()
		_text.grab_focus.call_deferred()
	return AFTER_GUI_INPUT_STOP


func _note_under(camera: Camera3D, at: Vector2) -> Dictionary:
	for note: Dictionary in _notes:
		var point := _vector(note.at)
		if camera.is_position_behind(point):
			continue
		if camera.unproject_position(point).distance_to(at) < PIN_PIXELS:
			return note
	return {}


func _new_note(camera: Camera3D, at: Vector2) -> Dictionary:
	var from := camera.project_ray_origin(at)
	var way := camera.project_ray_normal(at)
	var ray := PhysicsRayQueryParameters3D.create(from, from + way * REACH, SOLID)
	var hit := camera.get_world_3d().direct_space_state.intersect_ray(ray)
	var id := 1
	for note: Dictionary in _notes:
		id = maxi(id, int(note.id) + 1)
	return {
		"id": id,
		"text": "",
		"at": _numbers(hit.get("position", from + way * IN_THE_AIR)),
		"hit_solid": not hit.is_empty(),
		"camera": _numbers(camera.global_position),
		"looking": _numbers(way),
	}


func _keep() -> void:
	_open.text = _text.text.strip_edges()
	if String(_open.text).is_empty():
		return
	if not _notes.has(_open):
		_open.picture = "%s_%d.png" % [_scene, _open.id]
		_picture.save_png(_folder().path_join(_open.picture))
		_notes.append(_open)
	_save()


func _delete() -> void:
	if _notes.has(_open):
		_notes.erase(_open)
		DirAccess.remove_absolute(_folder().path_join(String(_open.picture)))
	_dialog.hide()
	_save()


func _save() -> void:
	var path := _folder().path_join(_scene + ".json")
	var file := FileAccess.open(path, FileAccess.WRITE)
	if file == null:
		push_error("map notes: cannot write %s" % path)
		return
	file.store_string(JSON.stringify(_notes, "\t") + "\n")
	file.close()
	_draw_pins()


func _load(root: Node) -> void:
	_notes = []
	_scene = ""
	if root is Node3D and not root.scene_file_path.is_empty():
		_scene = root.scene_file_path.get_file().get_basename()
		var path := _folder().path_join(_scene + ".json")
		if FileAccess.file_exists(path):
			var saved: Variant = JSON.parse_string(FileAccess.get_file_as_string(path))
			if saved is Array:
				_notes = saved
	_draw_pins()


func _draw_pins() -> void:
	if is_instance_valid(_pins):
		_pins.queue_free()
	var root := EditorInterface.get_edited_scene_root()
	if root == null or _scene.is_empty():
		return
	# Without an owner they are neither listed in the scene nor saved with it.
	_pins = Node3D.new()
	root.add_child(_pins, false, Node.INTERNAL_MODE_BACK)
	for note: Dictionary in _notes:
		var pin := Label3D.new()
		pin.text = "● %d  %s" % [note.id, String(note.text).left(48)]
		pin.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		pin.no_depth_test = true
		pin.fixed_size = true
		pin.pixel_size = 0.0008
		pin.font_size = 30
		pin.outline_size = 12
		pin.modulate = Color(1.0, 0.9, 0.2)
		pin.position = _vector(note.at)
		_pins.add_child(pin)


## map_notes/ at the top of the repository, outside the game's own files.
func _folder() -> String:
	var folder := ProjectSettings.globalize_path("res://").path_join("../map_notes").simplify_path()
	DirAccess.make_dir_recursive_absolute(folder)
	return folder


func _numbers(v: Vector3) -> Array:
	return [snappedf(v.x, 0.01), snappedf(v.y, 0.01), snappedf(v.z, 0.01)]


func _vector(v: Array) -> Vector3:
	return Vector3(v[0], v[1], v[2])
