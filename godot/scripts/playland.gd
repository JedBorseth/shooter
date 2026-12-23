extends Node3D
## Playland: a roller coaster park shut mid-season, on a clear midday. The
## carousel turns the fight in the middle, Lakeside runs along the north under
## the Comet, and the Midway's game stalls along the south
## (tools/build_playland.py; docs/maps.md). This is the map's plain version.

var _respawning := false


## Called by the dedicated server before it removes the local player.
func prepare_server() -> void:
	set_physics_process(false)


func _physics_process(_delta: float) -> void:
	# Offline, recover a player who escapes the playable space; online the
	# server respawns players.
	var player := get_node_or_null("Player") as Node3D
	if player == null or _respawning or Net.is_online():
		return
	if player.position.y < -20.0:
		_respawning = true
		get_tree().reload_current_scene.call_deferred()
