@tool
extends EditorScenePostImport
## Import script for the pieces of tools/build_lived_in.py: every surface takes
## the shared material its glTF material is named after, so the whole harbour's
## small things draw with a handful of materials. Pieces too small or thin for
## lightmap texels (imported without a second UV set) are lit by the lightmap's
## probes instead.

const FOLDER := "res://assets/props/harbour_life/%s.tres"


func _post_import(scene: Node) -> Object:
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		var mesh := instance.mesh as ArrayMesh
		for i in mesh.get_surface_count():
			var stand_in := mesh.surface_get_material(i)
			mesh.surface_set_material(i, load(FOLDER % stand_in.resource_name) as Material)
		if not mesh.surface_get_format(0) & Mesh.ARRAY_FORMAT_TEX_UV2:
			instance.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC
	return scene
