extends Node3D
## Vary the repeated stock when Warehouse is drawn.


func _ready() -> void:
	if DisplayServer.get_name() != "headless":
		PropVariation.apply([$PhotoPass/Stock, $PhotoPass/Machines] as Array[Node])
