@tool
extends EditorScenePostImport
## Import script for Saffron's meshes (assets/maps/saffron/city.gltf, written
## by tools/build_saffron_city.py): each surface's placeholder material is
## swapped for the shared material of that name in materials/saffron/ (or a
## look in materials/world/). `*_detail` chunks cast no shadow, are hidden
## beyond 45 m, and take light from the lightmap's probes; `*_shadow` chunks
## are shadow-only proxies (see scripts/saffron.gd). The `far_*` chunks (the
## town and hills beyond the boundary, one per quadrant so each culls on its
## own) take the sky's ambient light and cast no shadow.
##
## The lit chunks bring their own lightmap UVs (tools/saffron_unwrap.py), so
## every machine that imports them reads a committed lightmap the same way;
## Godot's own unwrap differs between platforms. Their lightmap sizes are in
## city.lightmap.json beside the mesh.

const SIZES := "res://assets/maps/saffron/city.lightmap.json"
const DETAIL_RANGE := 45.0
## Beyond the boundary, `far_*_detail` draws this far.
const FAR_DETAIL_RANGE := 90.0


func _post_import(scene: Node) -> Object:
	var cache := {}
	var sizes: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(SIZES))
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		var mesh := instance.mesh as ArrayMesh
		if mesh == null:
			continue
		for i in mesh.get_surface_count():
			var placeholder := mesh.surface_get_material(i)
			var key := placeholder.resource_name if placeholder != null else ""
			if not cache.has(key):
				cache[key] = _material(key)
			if cache[key] != null:
				mesh.surface_set_material(i, cache[key])
		var chunk := String(instance.name)
		if chunk.begins_with("far"):
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			# Lit by the sky's ambient light, not the lightmap's probes: past
			# the bake's bounds the probes read black, so far walls in shade
			# came out as black slabs.
			instance.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			if chunk.ends_with("_detail"):
				instance.visibility_range_end = FAR_DETAIL_RANGE
				instance.visibility_range_end_margin = 10.0
		elif chunk.ends_with("_shadow"):
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
			instance.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
			instance.visible = false
		elif chunk.ends_with("_detail"):
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			instance.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC
			instance.visibility_range_end = DETAIL_RANGE
			instance.visibility_range_end_margin = 4.0
		else:
			instance.gi_mode = GeometryInstance3D.GI_MODE_STATIC
			if not sizes.has(chunk):
				push_error("saffron_import: no lightmap size for %s" % chunk)
				continue
			mesh.lightmap_size_hint = Vector2i(int(sizes[chunk][0]), int(sizes[chunk][1]))
	return scene


func _material(key: String) -> Material:
	for folder: String in ["res://materials/saffron/", "res://materials/world/"]:
		var path: String = folder + key + ".tres"
		if ResourceLoader.exists(path):
			return load(path) as Material
	push_warning("saffron_import: no material named %s" % key)
	return null
