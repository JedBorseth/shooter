@tool
extends EditorScenePostImport
## Import script for The Big Cat (`assets/characters/big_cat/big_cat.glb`,
## built by `tools/build_big_cat.py`). Every surface multiplies its texture by
## the `CoatTint` colour attribute (cream, silver-grey, the dark lynx points,
## the matted and bloodied tufts), as the Blender material does; Godot's glTF
## importer turns that on for only some surfaces, so it is set here for all.

## A faint cool self-fill on the coat and fur (its own texture, emitted): the
## night's baked moonlight reaches a moving body only through the lightmap's
## probes, mostly from above, which left the front of a 3.8 m boss a black
## shape in moonlight and shade. Black Ops keeps its bosses' silhouettes
## readable in the dark; it is faint, a cool silver-grey under the moon, and
## firelight still carries the look.
const SELF_FILL := Color(0.055, 0.062, 0.075)
const SELF_FILL_ENERGY := 0.22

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
			if material.resource_name in ["BigCatCoat", "BigCatFurCards"]:
				material.emission_enabled = true
				material.emission = SELF_FILL
				material.emission_energy_multiplier = SELF_FILL_ENERGY
				material.emission_texture = material.albedo_texture
			if material.resource_name == "BigCatFurCards":
				material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
				material.alpha_scissor_threshold = CARD_CUTOFF
				material.cull_mode = BaseMaterial3D.CULL_DISABLED
				# Fur is a poor mirror: less of the plastic sheen a
				# dielectric's default specular gives it.
				material.metallic_specular = 0.3
	return scene
