@tool
extends EditorPlugin
## Bakes lightmaps without a person at the editor. When the editor starts with
## BAKE_LIGHTMAPS set to a comma list of scene paths, this opens each scene,
## selects its LightmapGI node, presses the editor's own "Bake Lightmaps"
## button, saves the scene, and quits. Without the variable it does nothing.
## Run it through tools/bake_lightmaps.sh, which needs a GPU (or Xvfb with one).

const BAKE_SETTINGS := "rendering/lightmapping/bake_performance/"
## macOS kills a GPU job that runs too long, and all the lamp light of a region
## is one job: with 250 lamps, whole 256-pixel squares of the atlas came out dark
## or as garbage, others each time. At 64 none do, and two bakes are the same to
## the byte. More rays a pass keep the bounces as quick as in larger regions. (Not
## saved to project.godot: tools/bake_lightmaps.sh puts that back.)
const SMALL_STEPS := {
	"region_size": 64,
	"max_rays_per_pass": 256,
	"max_rays_per_probe_pass": 16,
}


func _enter_tree() -> void:
	var scenes := OS.get_environment("BAKE_LIGHTMAPS")
	if scenes.is_empty():
		return
	_bake_all.call_deferred(scenes.split(",", false))


var _reimports := 0


func _bake_all(scenes: PackedStringArray) -> void:
	EditorInterface.get_resource_filesystem().resources_reimported.connect(
		func(_paths: PackedStringArray) -> void: _reimports += 1
	)
	# Let the editor finish starting and scanning the file system.
	await _frames(30)
	while EditorInterface.get_resource_filesystem().is_scanning():
		await _frames(5)
	var failures := 0
	for path in scenes:
		if not await _bake(path.strip_edges()):
			failures += 1
	print("lightmap baker: done, %d failure(s)" % failures)
	EditorInterface.get_editor_main_screen().get_tree().quit(1 if failures > 0 else 0)


func _bake(path: String) -> bool:
	print("lightmap baker: ", path)
	EditorInterface.open_scene_from_path(path)
	var root: Node = null
	# A big map takes a while to open the first time after its meshes change.
	for i in 600:
		await _frames(5)
		root = EditorInterface.get_edited_scene_root()
		# A big map can be the edited scene before it is in the
		# editor's tree; baking then finds no world to bake in.
		if root != null and root.scene_file_path == path and root.is_inside_tree():
			break
		# The editor can open the scene in a tab but stay on another (the
		# project's main scene, or one restored from the last session):
		# asking for an open scene again switches to its tab.
		if path in EditorInterface.get_open_scenes():
			EditorInterface.open_scene_from_path(path)
	if root == null or root.scene_file_path != path or not root.is_inside_tree():
		push_error("lightmap baker: could not open %s" % path)
		return false
	# Opening a scene can make the editor re-import textures it has just
	# found used in 3D (mipmaps, VRAM compression). Baking while that settles
	# found nodes outside the tree ("!is_inside_tree" from get_global_transform),
	# baked them at the origin, and saved a lightmap 90% black. Wait for the
	# re-imports to stop, then reopen the scene so every node is the live one.
	var seen := -1
	while seen != _reimports or EditorInterface.get_resource_filesystem().is_scanning():
		seen = _reimports
		await _frames(120)
	if _reimports > 0:
		print("lightmap baker: %d re-import(s) while opening; reloading the scene" % _reimports)
		EditorInterface.reload_scene_from_path(path)
		for i in 600:
			await _frames(5)
			root = EditorInterface.get_edited_scene_root()
			if root != null and root.scene_file_path == path and root.is_inside_tree():
				break
			# The reload can leave another tab current: ask for the scene again.
			if i % 40 == 39:
				EditorInterface.open_scene_from_path(path)
		if root == null or root.scene_file_path != path or not root.is_inside_tree():
			push_error("lightmap baker: could not reopen %s" % path)
			return false
		await _frames(30)
	var lightmaps := root.find_children("*", "LightmapGI", true, false)
	if lightmaps.is_empty():
		push_error("lightmap baker: %s has no LightmapGI" % path)
		return false
	var lightmap := lightmaps[0] as LightmapGI
	# Without existing data the editor asks where to save it; give it a file.
	var data_path := path.get_basename() + ".lmbake"
	if lightmap.light_data == null or lightmap.light_data.resource_path.is_empty():
		if not FileAccess.file_exists(data_path):
			ResourceSaver.save(LightmapGIData.new(), data_path)
		lightmap.light_data = load(data_path) as LightmapGIData
	var selection := EditorInterface.get_selection()
	selection.clear()
	selection.add_node(lightmaps[0])
	EditorInterface.edit_node(lightmaps[0])
	await _frames(10)
	var button := _find_bake_button(EditorInterface.get_base_control())
	if button == null:
		push_error("lightmap baker: no Bake Lightmaps button")
		return false
	if OS.get_name() == "macOS":
		for setting: String in SMALL_STEPS:
			ProjectSettings.set_setting(BAKE_SETTINGS + setting, SMALL_STEPS[setting])
	var started := Time.get_ticks_msec()
	var before := _texture_count(lightmap)
	button.pressed.emit()
	# The bake may run on a thread behind a progress dialog; wait for its textures.
	for i in 1200:
		await _frames(5)
		if (
			_texture_count(lightmap) > 0 and _texture_count(lightmap) != before
			or i > 4 and before > 0
		):
			break
	await _frames(30)
	print("lightmap baker: baked in %.1f s" % ((Time.get_ticks_msec() - started) / 1000.0))
	if _texture_count(lightmap) == 0:
		push_error("lightmap baker: the bake produced no textures for %s" % path)
		return false
	EditorInterface.save_scene()
	await _frames(10)
	return true


func _texture_count(lightmap: LightmapGI) -> int:
	if lightmap.light_data == null:
		return 0
	return lightmap.light_data.lightmap_textures.size()


func _find_bake_button(node: Node) -> Button:
	if node is Button and (node as Button).text.strip_edges() == "Bake Lightmaps":
		return node
	for child in node.get_children():
		var found := _find_bake_button(child)
		if found != null:
			return found
	return null


func _frames(count: int) -> void:
	for i in count:
		await get_tree().process_frame
