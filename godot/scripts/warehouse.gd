extends Node3D
## Vary the repeated stock when Warehouse is drawn, and set up the night.
##
## The moonlight is baked, shadows and all, into the lightmap (the moon is a
## static light in the bake): in the game it lights only what the lightmap
## does not cover, and without its shadow cascades, which over the whole plant
## would cost a third of a frame on Medium.
##
## The floor clutter (litter, rubble, broken pallets, trash) reads only up
## close: past CLUTTER_RANGE it is not drawn, which saves hundreds of draws
## from the catwalk.

## Set on Engine by tools that load and re-save a map
## (godot/tools/bake_map_meshes.gd): the game's changes must not be saved.
const KEEP := &"keep_baked_lights"
const DETAIL := "PhotoPass/Detail"
const CLUTTER := ["Litter", "Rubble", "BrokenPallet", "TrashBags"]
const CLUTTER_RANGE := 18.0


func _ready() -> void:
	if Engine.is_editor_hint() or Engine.has_meta(KEEP):
		return
	var moon := get_node_or_null("ZombiesLayout/Moon") as DirectionalLight3D
	if moon != null:
		moon.shadow_enabled = false
	_range_clutter()
	if DisplayServer.get_name() != "headless":
		PropVariation.apply([$PhotoPass/Stock, $PhotoPass/Machines] as Array[Node])


func _range_clutter() -> void:
	var detail := get_node_or_null(DETAIL)
	if detail == null:
		return
	for batch in detail.get_children():
		if not batch is MultiMeshInstance3D:
			continue
		var mm := batch as MultiMeshInstance3D
		var label := String(mm.name)
		if CLUTTER.any(func(prefix: String) -> bool: return label.begins_with(prefix)):
			mm.visibility_range_end = CLUTTER_RANGE
			mm.visibility_range_end_margin = 3.0
			mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
