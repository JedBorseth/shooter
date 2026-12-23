class_name RainMap
extends Resource
## Where a map's rain falls and gathers, written by tools/bake_rain_cover.py
## beside the two height images scripts/rain.gd loads with it.

## What it was baked from (the tool's --check).
@export var source := ""
## The ground the images cover: x and z of the corner, and the size, in metres.
@export var area := Rect2()
## Points water drips from: x, y, z, how far it falls (m), a seed from 0 to 1.
@export var drips := PackedFloat32Array()
## Water standing in craters: x, surface height, z, radius.
@export var water := PackedFloat32Array()
