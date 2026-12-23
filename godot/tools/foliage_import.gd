@tool
extends EditorScenePostImport
## Import script for the plants of tools/build_plants.py: puts the shared
## foliage material on, and turns the hand-built detail levels in the vertices
## into the mesh's LODs. Godot's own simplifier collapses
## leaf cards into holes, so far levels are fewer, larger cards instead.
##
## In the file each vertex's UV2.x is its detail level plus its wind sway, and
## UV2.y how fast the cut-off falls per mipmap (shaders/foliage.gdshader). The
## node's extras say from what distances the levels show, whether it casts a
## shadow, and how far it draws.

## A LOD's edge length for each metre of distance it should start at: what one
## pixel covers at 1 m on a 1920 pixel wide picture with the game's lens.
const PIXEL := 0.00118


func _post_import(scene: Node) -> Object:
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		var told: Dictionary = instance.get_meta(&"extras", {})
		var source := instance.mesh as ArrayMesh
		var arrays := source.surface_get_arrays(0)
		var lods := _levels(arrays, told)
		var mesh := ArrayMesh.new()
		mesh.resource_name = source.resource_name
		mesh.add_surface_from_arrays(
			Mesh.PRIMITIVE_TRIANGLES, arrays, [], lods, Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES
		)
		mesh.surface_set_material(0, load(told["material"]) as Material)
		instance.mesh = mesh
		instance.remove_meta(&"extras")
		# Lit by the lightmap's probes: cards are too fine for lightmap texels.
		instance.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC
		if not told["shadow"]:
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		if float(told["range"]) > 0.0:
			instance.visibility_range_end = told["range"]
			instance.visibility_range_end_margin = 4.0
	return scene


## Sorts the triangles by their detail level: the first stays the mesh's own
## index, the others are returned as its LODs.
func _levels(arrays: Array, told: Dictionary) -> Dictionary:
	var info: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV2]
	var index: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
	var levels: Array[PackedInt32Array] = [
		PackedInt32Array(), PackedInt32Array(), PackedInt32Array()
	]
	for i in range(0, index.size(), 3):
		var level := int(info[index[i]].x + 0.001)
		levels[level].append_array(index.slice(i, i + 3))
	for i in info.size():
		info[i].x = maxf(fposmod(info[i].x + 0.001, 1.0) - 0.001, 0.0)
	arrays[Mesh.ARRAY_TEX_UV2] = info
	arrays[Mesh.ARRAY_INDEX] = levels[0]
	var lods := {}
	var starts: Array = told["lods"]
	for i in starts.size():
		if not levels[i + 1].is_empty():
			lods[float(starts[i]) * PIXEL] = levels[i + 1]
	return lods
