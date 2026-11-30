extends SceneTree
## Writes the meshes of the rebuilt rubble scatter
## (`assets/props/warehouse_photo/rubble_scatter.gltf`, from
## tools/warehouse_rubble.py) to text mesh resources beside it, for
## Warehouse's scatter multimeshes (tools/warehouse_rubble_apply.py):
##   godot --headless --path godot --script ../tools/warehouse_rubble_meshes.gd

const SOURCE := "res://assets/props/warehouse_photo/rubble_scatter.gltf"
const OUT := "res://assets/props/warehouse_photo/rubble_scatter_meshes/"


func _init() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT))
	var scene := (load(SOURCE) as PackedScene).instantiate()
	for node in scene.find_children("*", "MeshInstance3D", true, false):
		var mesh := (node as MeshInstance3D).mesh
		var file := OUT + String(node.name).to_snake_case().replace(".", "_") + ".tres"
		mesh.resource_name = "rubble_scatter_" + String(node.name).replace(".", "_")
		var err := ResourceSaver.save(mesh, file)
		print("rubble mesh ", node.name, " -> ", file, " ", err)
	scene.free()
	quit()
