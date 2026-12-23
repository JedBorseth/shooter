extends RefCounted
## Every map there is, in one place: its name, scene, picture, and a line on
## where it is. The menus, the loading screen, `Net`, and the dedicated server
## all read it. To play another map, add it here, render its minimap
## (`tools/build_minimaps.gd`), and set `PLAYED`.
##
## Load it with `preload`; everything here is static.

const MinimapData := preload("res://scripts/net/minimap_data.gd")
const MINIMAP := "res://assets/minimaps/%s.png"

## The map matches are played on.
const PLAYED := "breakwater"
## By id. `server_name`, where it is not the name, is what a server answers
## queries with.
const MAPS := {
	"breakwater":
	{
		"name": "Breakwater",
		"place": "Bombed fishing harbour",
		"scene": "res://scenes/breakwater.tscn",
		"picture": "res://assets/ui/maps/breakwater.jpg",
	},
	"playland":
	{
		"name": "Playland",
		"place": "Roller coaster park",
		"scene": "res://scenes/playland.tscn",
		"picture": "res://assets/ui/maps/playland.jpg",
	},
	"arena":
	{
		"name": "Testing Area",
		"server_name": "Arena",
		"place": "Weapons range",
		"scene": "res://scenes/main.tscn",
		"picture": "res://assets/ui/maps/arena.jpg",
	},
}


## The id of the map called `text`: an id, or the name a server answers with,
## in any case. "" when there is no such map.
static func find(text: String) -> String:
	var key := text.to_lower()
	if MAPS.has(key):
		return key
	for id: String in MAPS:
		if server_name(id).to_lower() == key:
			return id
	return ""


## `id`'s scene path, or "".
static func scene(id: String) -> String:
	return String(MAPS[id].scene) if MAPS.has(id) else ""


static func display_name(id: String) -> String:
	return String(MAPS[id].name) if MAPS.has(id) else id.capitalize()


static func server_name(id: String) -> String:
	return String(MAPS[id].get("server_name", MAPS[id].name)) if MAPS.has(id) else id


## A few words on where it is, or "".
static func place(id: String) -> String:
	return String(MAPS[id].place) if MAPS.has(id) else ""


## The map's picture, or the played map's for one that has none.
static func picture(id: String) -> Texture2D:
	var known := id if MAPS.has(id) else PLAYED
	return load(MAPS[known].picture) as Texture2D


## The map's plan from above, or null when none has been rendered.
static func plan(id: String) -> Texture2D:
	var path := MINIMAP % id
	return load(path) as Texture2D if ResourceLoader.exists(path) else null


## The plan's square and what is on it (`minimap_data.gd`): `centre`, `width`,
## and, once rendered with them, `hills`, `flags`, `sites`, and `spawns`.
static func plan_data(id: String) -> Dictionary:
	return MinimapData.MAPS.get(id, {})


## Where `point` (x, z in metres) sits on the plan of `id`, from 0 to 1 across
## and down.
static func on_plan(id: String, point: Vector2) -> Vector2:
	var data := plan_data(id)
	if data.is_empty():
		return Vector2(0.5, 0.5)
	return (point - (data.centre as Vector2)) / float(data.width) + Vector2(0.5, 0.5)
