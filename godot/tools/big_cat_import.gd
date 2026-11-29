@tool
extends EditorScenePostImport
## Import script for The Big Cat (`assets/characters/big_cat/big_cat.glb`,
## built by `tools/build_big_cat.py`). Every surface multiplies its texture by
## the `CoatTint` colour attribute (cream, silver-grey, the dark lynx points,
## the matted and bloodied tufts), as the Blender material does; Godot's glTF
## importer turns that on for only some surfaces, so it is set here for all.

## The fur cards' alpha cut, as the Blender material's (`clip` in
## `make_materials`).
const CARD_CUTOFF := 0.24


func _post_import(scene: Node) -> Object:
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		var mesh := (node as MeshInstance3D).mesh
		if mesh == null:
			continue
		for i in mesh.get_surface_count():
			var material := mesh.surface_get_material(i) as BaseMaterial3D
			if material == null:
				continue
			material.vertex_color_use_as_albedo = true
			# The tint is authored in linear colour, as glTF stores it.
			material.vertex_color_is_srgb = false
			if material.resource_name == "BigCatFurCards":
				material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
				material.alpha_scissor_threshold = CARD_CUTOFF
				material.cull_mode = BaseMaterial3D.CULL_DISABLED
				# Fur is a poor mirror: less of the plastic sheen a
				# dielectric's default specular gives it.
				material.metallic_specular = 0.3
	return scene
