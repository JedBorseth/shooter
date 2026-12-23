extends Node3D
## Saffron: an original border market town on a dry riverbed, late in the
## afternoon, an hour after it was evacuated. A souk, a caravanserai, and a
## river road run between the bus depot (Blue, west) and the school (Red,
## east) (tools/saffron_layout.py).

## Props no longer than this (metres) cast no sun shadow in the game and hide
## beyond DETAIL_RANGE: drums, cans, downpipe lengths, wall boxes. Their
## shadows are in the lightmap; drawing them into every shadow cascade cost a
## draw call each.
const SMALL_PROP := 1.3
## Matches the map mesh's `_detail` chunks (tools/saffron_import.gd).
const DETAIL_RANGE := 45.0

var _respawning := false


func _ready() -> void:
	_use_shadow_proxies()
	_quiet_small_props()
	get_tree().node_added.connect(_light_by_probes)
	for node in find_children("*", "MeshInstance3D", true, false):
		_light_by_probes(node)


func _exit_tree() -> void:
	get_tree().node_added.disconnect(_light_by_probes)


## Soldiers and the first-person gun are imported without baked light, so they
## take the open sky's, and stood pale blue in a warm room. Here they take it
## from the lightmap's probes, which stand in every room (tools/build_saffron.py).
func _light_by_probes(node: Node) -> void:
	var mesh := node as MeshInstance3D
	if mesh == null or mesh.gi_mode != GeometryInstance3D.GI_MODE_DISABLED or mesh.get_script():
		return
	var above := mesh.get_parent()
	while above != null and above != self:
		if above is SoldierRig or above is FpsPlayer:
			mesh.gi_mode = GeometryInstance3D.GI_MODE_DYNAMIC
			return
		above = above.get_parent()


## The map's meshes (tools/build_saffron_city.py) come with a shadow-only
## twin per chunk. In the game the twins cast the shadows and the real meshes
## do not; the editor keeps the real meshes casting, so the lightmap bake sees
## them.
func _use_shadow_proxies() -> void:
	var city := get_node_or_null("City")
	if city == null:
		return
	for node in city.find_children("*", "MeshInstance3D", true, false):
		var mesh := node as MeshInstance3D
		if mesh.name.ends_with("_shadow"):
			mesh.visible = true
		elif not mesh.name.ends_with("_detail"):
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF


## The library props (tools/saffron_layout.py `prop`): small ones cast no
## sun shadow and fade out at a distance, like the map's own detail. The
## editor leaves them alone, so the lightmap bake still sees their shadows.
func _quiet_small_props() -> void:
	var props := get_node_or_null("Props")
	if props == null:
		return
	for node in props.find_children("*", "MeshInstance3D", true, false):
		var mesh := node as MeshInstance3D
		var size := mesh.get_aabb().size * mesh.global_transform.basis.get_scale()
		if maxf(size.x, maxf(size.y, size.z)) < SMALL_PROP:
			mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			mesh.visibility_range_end = DETAIL_RANGE
			mesh.visibility_range_end_margin = 4.0


## Called by the dedicated server before it removes the local player.
func prepare_server() -> void:
	set_physics_process(false)
	set_process(false)


func _physics_process(_delta: float) -> void:
	# Offline, recover a player who escapes the playable space; online the
	# server respawns players.
	var player := get_node_or_null("Player") as Node3D
	if player == null or _respawning or Net.is_online():
		return
	if player.position.y < -20.0:
		_respawning = true
		get_tree().reload_current_scene.call_deferred()
