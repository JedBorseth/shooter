extends Node3D
## Vary the repeated stock when Warehouse is drawn, and drop the moon's live
## shadow: the moonlight is baked, shadows and all, into the lightmap, and its
## shadow cascades over the whole plant would cost about a third of a frame on
## Medium for the few moving things it would shade.


func _ready() -> void:
	if Engine.is_editor_hint():
		return
	var moon := get_node_or_null("ZombiesLayout/Moon") as DirectionalLight3D
	if moon != null:
		moon.shadow_enabled = false
	if DisplayServer.get_name() != "headless":
		PropVariation.apply([$PhotoPass/Stock, $PhotoPass/Machines] as Array[Node])
