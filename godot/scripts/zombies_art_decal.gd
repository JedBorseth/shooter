@tool
extends Decal
## A decal that shows a piece of Zombies art only when its file is in the
## project (`assets/textures/zombies/<art>.png`, with `<art>_normal.png` or
## `normal_art` for its normal map). Without the file it hides, so the map
## looks as it did before the art landed.

const DIRECTORY := "res://assets/textures/zombies/"

## The albedo's file name, without the directory or ".png".
@export var art := "":
	set(value):
		art = value
		_load()
## The normal map's file name, if not `<art>_normal`.
@export var normal_art := "":
	set(value):
		normal_art = value
		_load()


func _ready() -> void:
	_load()


func _load() -> void:
	var path := DIRECTORY + art + ".png"
	if art.is_empty() or not ResourceLoader.exists(path):
		texture_albedo = null
		visible = false
		return
	texture_albedo = load(path) as Texture2D
	var normal := (
		DIRECTORY + (normal_art if not normal_art.is_empty() else art + "_normal") + ".png"
	)
	texture_normal = load(normal) as Texture2D if ResourceLoader.exists(normal) else null
	visible = true


## Whether the art was found (tests).
func has_art() -> bool:
	return texture_albedo != null
