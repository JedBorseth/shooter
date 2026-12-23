extends SceneTree
## Captures every front-end screen for design review: the title screen with a
## mode, a difficulty, a button, and the other map focused; Join Server with recent servers
## and with an error; Classes and Settings as the title opens them; the
## loading screen; and the connecting screen a join shows.
## Needs a GPU and a display (or Xvfb):
##   CAPTURE_DIR=/path/to/out godot --path godot --resolution 1600x900 \
##     --audio-driver Dummy --script res://tests/capture_front_end.gd

const STORAGE := "user://capture_front_end_servers.cfg"

var _out := OS.get_environment("CAPTURE_DIR")


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if _out.is_empty():
		push_error("Set CAPTURE_DIR to an output directory.")
		quit(1)
		return
	DirAccess.make_dir_recursive_absolute(_out)
	# The pointer out of the way: pointing at a button focuses it.
	Input.warp_mouse(Vector2.ZERO)
	await _title()
	await _join()
	await _connecting()
	quit()


func _title() -> void:
	var title := await _open("res://scenes/title_screen.tscn")
	# The soldier behind the page loads after it: wait for them to stand.
	for i in 900:
		await process_frame
		if title.get("_hero") != null and (title.get("_hero") as Control).visible:
			break
	await _seconds(1.2)
	await _shot("fe_01_title")
	(title.get("cards")["dom"] as Control).grab_focus()
	await _seconds(0.2)
	await _shot("fe_02_title_domination")
	(title.get("skills")[2] as Control).grab_focus()
	await _seconds(0.2)
	await _shot("fe_03_title_difficulty")
	(title.get("links")["settings"] as Control).grab_focus()
	await _seconds(0.2)
	await _shot("fe_04_title_settings")
	(title.get("maps")["saffron"] as Button).pressed.emit()
	(title.get("maps")["saffron"] as Button).button_pressed = true
	(title.get("maps")["saffron"] as Control).grab_focus()
	await _seconds(2.0)
	await _shot("fe_04b_title_saffron")
	title.call("open_classes")
	await _seconds(0.6)
	await _shot("fe_05_classes")
	title.get_node("Classes").emit_signal("closed")
	await _frames(5)
	title.call("open_settings")
	await _seconds(0.4)
	await _shot("fe_06_settings")
	title.get_node("PauseMenu").call("close")
	await _frames(5)
	title.call("_show_loading", "hardpoint", "breakwater")
	await _seconds(1.2)
	await _shot("fe_07_loading")
	title.get("_loading_screen").queue_free()
	title.set("_loading_screen", null)
	title.call("_show_home", true)
	await _frames(3)


func _join() -> void:
	var config := ConfigFile.new()
	config.set_value(
		"servers", "recent", PackedStringArray(["203.0.113.7:27015", "play.example.com"])
	)
	config.save(STORAGE)
	load("res://scripts/join_server.gd").storage_path = STORAGE
	var title := current_scene
	title.call("open_join")
	await _seconds(0.6)
	await _shot("fe_08_join_server")
	var join := title.get_node("JoinServer")
	join.call(
		"show_error",
		"No answer from 203.0.113.7:27015. Check the address, and that UDP port 27015 is open."
	)
	await _frames(5)
	await _shot("fe_09_join_server_error")
	join.emit_signal("back_requested")
	await _frames(5)
	DirAccess.remove_absolute(ProjectSettings.globalize_path(STORAGE))


## A join to an address nobody answers on: the connecting screen stays up.
func _connecting() -> void:
	var net := root.get_node("Net")
	net.call(
		"join", "127.0.0.1:9", {"map": "breakwater", "name": "203.0.113.7:27015", "mode": "dom"}
	)
	for i in 600:
		await process_frame
		if root.find_children("NetStatus", "CanvasLayer", true, false).size() > 0:
			break
	await _seconds(2.5)
	await _shot("fe_10_connecting")
	net.call("leave", "")
	await _seconds(1.0)


func _open(path: String) -> Node:
	change_scene_to_file(path)
	await process_frame
	await process_frame
	return current_scene


func _shot(name: String) -> void:
	await process_frame
	await RenderingServer.frame_post_draw
	var path := _out.path_join(name + ".png")
	root.get_viewport().get_texture().get_image().save_png(path)
	print("saved ", path)


func _frames(count: int) -> void:
	for i in count:
		await process_frame


func _seconds(seconds: float) -> void:
	await create_timer(seconds).timeout
