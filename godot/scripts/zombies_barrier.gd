extends StaticBody3D
## A boarded-up window in Warehouse. Zombies that spawn outside it
## tear the boards off one at a time, then climb through; a player holding
## the interact key puts them back, for points. The dedicated server owns
## the boards (`net/horde.rs`): it sets them with `set_boards`, and clients
## show its count with `show_boards`.
##
## The boards collide on the "barriers" layer, which only the server's
## zombies collide with; bullets pass between them. A separate blocker in
## the window keeps players inside.

const Audio := preload("res://scripts/zombies_audio.gd")

const BOARDS := 6
const BARRIER_LAYER := 1 << 5
const INTERACT_LAYER := 1 << 3
const BOARDS_ART := "res://assets/textures/zombies/barrier_boards_albedo.png"
const BOARDS_NORMAL := "res://assets/textures/zombies/barrier_boards_normal.png"

var _boards := BOARDS
var _rest: Array[Transform3D] = []
@onready var _planks: Array[Node] = $Boards.get_children()


func _ready() -> void:
	collision_layer = BARRIER_LAYER | INTERACT_LAYER
	collision_mask = 0
	for plank: Node3D in _planks:
		_rest.append(plank.transform)
	_dress_boards()


## Puts the painted board art on the planks when it is in the project
## (`assets/textures/zombies/barrier_boards_*.png`); else they keep their own.
func _dress_boards() -> void:
	if not ResourceLoader.exists(BOARDS_ART):
		return
	var material := StandardMaterial3D.new()
	material.albedo_texture = load(BOARDS_ART) as Texture2D
	if ResourceLoader.exists(BOARDS_NORMAL):
		material.normal_enabled = true
		material.normal_texture = load(BOARDS_NORMAL) as Texture2D
	material.roughness = 0.85
	for plank: Node in _planks:
		for mesh: MeshInstance3D in plank.find_children("*", "MeshInstance3D", true, false):
			for surface in mesh.get_surface_override_material_count():
				var current := mesh.mesh.surface_get_material(surface)
				# The planks' material is shared (`materials/models/planks_*.tres`).
				if current != null and current.resource_path.get_file().begins_with("planks"):
					mesh.set_surface_override_material(surface, material)


## Boards still up.
func boards() -> int:
	return _boards


## A board comes off. Returns false when none are left.
func tear() -> bool:
	if _boards <= 0:
		return false
	_boards -= 1
	var plank := _planks[_boards] as Node3D
	var tween := create_tween()
	tween.tween_property(plank, "position", plank.position + Vector3(0, -0.9, -0.6), 0.25)
	tween.parallel().tween_property(plank, "rotation:z", plank.rotation.z + 0.9, 0.25)
	tween.tween_callback(plank.hide)
	Audio.cue(self, "BarrierTear")
	_update_collision()
	return true


func interact_prompt() -> String:
	return "Hold [{key}] to rebuild the barrier" if _boards < BOARDS else ""


## The server rebuilds while use is held; nothing happens here on a press.
func interact(_player: Node) -> void:
	pass


## Puts up exactly `count` boards at once, with no sound (the server, and a
## new game).
func set_boards(count: int) -> void:
	_boards = clampi(count, 0, BOARDS)
	for i in _planks.size():
		var plank := _planks[i] as Node3D
		plank.transform = _rest[i]
		plank.visible = i < _boards
	_update_collision()


## Online: shows the server's count, tearing boards off or putting them
## back one at a time with their sounds.
func show_boards(count: int) -> void:
	count = clampi(count, 0, BOARDS)
	while _boards > count:
		tear()
	while _boards < count:
		var plank := _planks[_boards] as Node3D
		plank.transform = _rest[_boards]
		plank.show()
		_boards += 1
		Audio.cue(self, "BarrierRebuild")
	_update_collision()


func _update_collision() -> void:
	# Still interactable once bare, so the player can start rebuilding.
	collision_layer = (BARRIER_LAYER if _boards > 0 else 0) | INTERACT_LAYER
