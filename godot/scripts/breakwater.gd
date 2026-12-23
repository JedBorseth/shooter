extends Node3D
## Breakwater: a working harbour in the rain that has been shelled. The quay runs
## along the north, a trawler stands shored up in a sunken dock in the middle
## under a gantry crane, and Harbour Street runs along the south. The West and
## East sides are different places, balanced by walking times and sightlines
## (tools/breakwater_layout.py).

## Props no longer than this (metres) cast no sun shadow in the game: the sun
## is a glow behind the rain, and what grounds a prop is the sky's shade round
## its foot, which is in the lightmap. Drawing them into the shadow map cost a
## draw call each.
const SHADOWLESS := 2.6
## Props no longer than this hide at a distance, the small ones first: a mug at
## 16 m, a crate at 45.
const SMALL_PROP := 1.6
const NEAR_RANGE := 16.0
const RANGE_PER_METRE := 34.0
## Matches the map mesh's `_detail` chunks (tools/breakwater_import.gd).
const DETAIL_RANGE := 45.0
## The render layer no decal lands on (`effects.rs`, `NO_DECALS_LAYER`).
const NO_DECALS := 1 << 1

var _respawning := false


func _ready() -> void:
	_use_shadow_proxies()
	_keep_decals_off_stains()
	_quiet_small_props()


## The map's meshes (tools/build_breakwater_city.py) come with a shadow-only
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


## Stains and tyre tracks darken the ground under them (stain_mul.gdshader). A
## decal over one, a road patch or a bullet hole, would paint it black instead.
func _keep_decals_off_stains() -> void:
	var city := get_node_or_null("City")
	if city == null:
		return
	for node in city.find_children("*_stain", "MeshInstance3D", true, false):
		(node as MeshInstance3D).layers = NO_DECALS


## The library props and plants, placed by eye in
## scenes/breakwater/dressing_*.tscn: small ones cast no sun shadow and fade
## out at a distance, like the map's own detail. The editor leaves them alone,
## so the lightmap bake still sees their shadows.
func _quiet_small_props() -> void:
	for group: String in ["Props", "Dressing"]:
		var props := get_node_or_null(group)
		if props == null:
			continue
		for node in props.find_children("*", "MeshInstance3D", true, false):
			var mesh := node as MeshInstance3D
			var size := mesh.get_aabb().size * mesh.global_transform.basis.get_scale()
			var longest := maxf(size.x, maxf(size.y, size.z))
			if longest < SHADOWLESS:
				mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			if longest < SMALL_PROP:
				mesh.visibility_range_end = clampf(
					longest * RANGE_PER_METRE, NEAR_RANGE, DETAIL_RANGE
				)
				mesh.visibility_range_end_margin = 3.0


## Called by the dedicated server before it removes the local player.
func prepare_server() -> void:
	set_physics_process(false)
	set_process(false)
	# The rain is only a picture, drawn the same by every client.
	var rain := get_node_or_null("Rain")
	if rain != null:
		rain.free()


func _physics_process(_delta: float) -> void:
	# Offline, recover a player who escapes the playable space; online the
	# server respawns players.
	var player := get_node_or_null("Player") as Node3D
	if player == null or _respawning or Net.is_online():
		return
	if player.position.y < -20.0:
		_respawning = true
		get_tree().reload_current_scene.call_deferred()
