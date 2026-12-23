extends RefCounted
## Every map there is, in one place: its name, scene, picture, and a line on
## where it is. The menus, the loading screen, `Net`, and the dedicated server
## all read it. To add a map to the game, give it an entry here, render its
## minimap (`tools/build_minimaps.gd`), and put it in `ROTATION`.
##
## Load it with `preload`; everything here is static.

const MinimapData := preload("res://scripts/net/minimap_data.gd")
const MINIMAP := "res://assets/minimaps/%s.png"

## The maps matches are played on, in the order they take turns.
const ROTATION: Array[String] = ["breakwater", "saffron"]
## The map where none is named: a server's, a join's, a test's.
const DEFAULT := "breakwater"
## By id. `server_name`, where it is not the name, is what a server answers
## queries with. `backdrop` is the map out of focus behind the soldiers in the
## menus (tools/build_title_backdrop.py), and `stage` the weather they stand in
## where it is not the rain (`ui/show_stage.gd`).
const MAPS := {
	"breakwater":
	{
		"name": "Breakwater",
		"place": "Bombed fishing harbour",
		"scene": "res://scenes/breakwater.tscn",
		"picture": "res://assets/ui/maps/breakwater.jpg",
		"backdrop": "res://assets/ui/title_backdrop.jpg",
	},
	"saffron":
	{
		"name": "Saffron",
		"place": "Border market town",
		"scene": "res://scenes/saffron.tscn",
		"picture": "res://assets/ui/maps/saffron.jpg",
		"backdrop": "res://assets/ui/title_backdrop_saffron.jpg",
		"stage":
		{
			"rain": false,
			"fog": Color(0.3, 0.24, 0.17),
			"ambient": Color(0.92, 0.84, 0.74),
			"sky": Color(0.72, 0.82, 1.0),
			"key": Color(1.0, 0.88, 0.7),
			"ground": Color(0.5, 0.42, 0.33),
		},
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


## The id of the map whose scene is at `path`, or the default one's.
static func of_scene(path: String) -> String:
	for id: String in MAPS:
		if MAPS[id].scene == path:
			return id
	return DEFAULT


## `id`'s backdrop for the menus' soldiers, or the default map's.
static func backdrop(id: String) -> Texture2D:
	var known: Dictionary = MAPS.get(id, {})
	return load(known.get("backdrop", MAPS[DEFAULT].backdrop)) as Texture2D


## The weather `id`'s soldiers stand in, in the menus: {} for rain.
static func stage(id: String) -> Dictionary:
	var known: Dictionary = MAPS.get(id, {})
	return known.get("stage", {}) if known.has("backdrop") else MAPS[DEFAULT].get("stage", {})


## The map's picture, or the default map's for one that has none.
static func picture(id: String) -> Texture2D:
	var known := id if MAPS.has(id) else DEFAULT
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
