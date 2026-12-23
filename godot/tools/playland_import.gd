@tool
extends EditorScenePostImport
## Import script for Playland's meshes (assets/maps/playland/park.gltf, written
## by tools/build_playland.py): each surface's placeholder material is swapped
## for the one of that name in materials/playland/. The `far_*` chunks (the
## lake, trees, and rides past the fence) cast no shadow.

const MATERIALS := "res://materials/playland/%s.tres"


func _post_import(scene: Node) -> Object:
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		var instance := node as MeshInstance3D
		var mesh := instance.mesh as ArrayMesh
		for i in mesh.get_surface_count():
			mesh.surface_set_material(
				i, load(MATERIALS % mesh.surface_get_material(i).resource_name) as Material
			)
		if instance.name.begins_with("far"):
			instance.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return scene
