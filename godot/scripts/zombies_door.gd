@tool
extends StaticBody3D
## A blocked gate in Zombies: a pile of debris, or a roll-up shutter pulled
## down. A player opens it for `price` points (the interact key, through
## `FpsPlayer`'s device prompts); the dedicated server decides who buys it,
## adds the zones behind it to the spawn rotation (`net/horde.rs`), and opens
## it on every client with `set_open`. Debris sinks into the floor with a
## rumble of rubble; a shutter rolls up with a rattle, as Black Ops' doors
## slide away.

const Audio := preload("res://scripts/zombies_audio.gd")
const SHUTTER := "res://assets/props/warehouse_photo/sectional_door.gltf"
## The debris model's own width (`door_barricade`), and the shutter's.
const DEBRIS_WIDTH := 8.4
const SHUTTER_WIDTH := 3.48

## Points to open it.
@export var price := 1000
## The zone this opens (spawn points with the same `zone` metadata), or
## several, comma-separated, for a door between two closed zones.
@export var zone := ""
## What the prompt calls it.
@export var description := "Clear the debris"
## "debris" or "shutter".
@export var kind := "debris":
	set(value):
		kind = value
		if is_inside_tree():
			_fit()
## The opening it fills, in metres.
@export var width := 8.0:
	set(value):
		width = value
		if is_inside_tree():
			_fit()

var _open := false


func _ready() -> void:
	_fit()
	if Engine.is_editor_hint():
		return
	# Interactable (layer 4) as well as solid.
	collision_layer |= 1 << 3
	# The price faces both sides of the gate: a one-sided label on each face,
	# so neither side reads it mirrored.
	var label := get_node_or_null("Price") as Label3D
	if label != null:
		label.text = str(price)
		var back := label.get_node_or_null("Back") as Label3D
		if back != null:
			back.text = label.text


## Sizes the block to the opening and shows debris or a shutter in it.
func _fit() -> void:
	var collision := get_node_or_null("Collision") as CollisionShape3D
	if collision != null and collision.shape is BoxShape3D:
		var box := (collision.shape as BoxShape3D).duplicate() as BoxShape3D
		box.size.x = width
		collision.shape = box
	var debris := get_node_or_null("Debris") as Node3D
	if debris == null:
		return
	var barricade := debris.get_node_or_null("Barricade") as Node3D
	if barricade != null:
		barricade.visible = kind != "shutter"
		barricade.scale = Vector3(width / DEBRIS_WIDTH, 1.0, 1.0)
	var shutter := debris.get_node_or_null("Shutter") as Node3D
	if kind == "shutter" and shutter == null:
		var scene := load(SHUTTER) as PackedScene
		if scene != null:
			shutter = scene.instantiate() as Node3D
			shutter.name = "Shutter"
			debris.add_child(shutter)
	if shutter != null:
		shutter.visible = kind == "shutter"
		shutter.scale = Vector3(width / SHUTTER_WIDTH, 1.0, 1.0)


func interact_prompt() -> String:
	if _open:
		return ""
	var wallet := get_tree().get_first_node_in_group("zombies_wallet")
	if wallet != null and int(wallet.points()) >= price:
		return "[{key}] %s: %d" % [description, price]
	return "%s: %d points" % [description, price]


## The server buys it; nothing happens here on a press.
func interact(_player: Node) -> void:
	pass


func is_open() -> bool:
	return _open


## Opens the door (falling away, or rolling up, with its sound when
## `animate`), or closes it again for a new game. The server and online
## clients call this.
func set_open(open: bool, animate: bool) -> void:
	if open == _open:
		return
	_open = open
	collision_layer = 0 if open else (1 | 1 << 3)
	collision_mask = 0
	var debris := get_node_or_null("Debris") as Node3D
	var label := get_node_or_null("Price") as Node3D
	if label != null:
		label.visible = not open
	if debris == null:
		return
	if not open:
		debris.position.y = 0.0
		debris.show()
		return
	if not animate:
		debris.hide()
		return
	var shutter := kind == "shutter"
	Audio.cue(self, "DoorOpen" if shutter else "DebrisClear")
	var tween := create_tween()
	if shutter:
		tween.tween_property(debris, "position:y", 3.4, 1.1).set_trans(Tween.TRANS_SINE)
	else:
		tween.tween_property(debris, "position:y", -3.0, 0.6).set_ease(Tween.EASE_IN)
	tween.tween_callback(debris.hide)
