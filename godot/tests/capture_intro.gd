extends SceneTree
## Captures the match's opening (`net/match_intro.gd`) from every start spawn
## of a map, each side's squad standing on its own points: the shot from the
## front, the one over the shoulder, and the drop into the player's eyes. No
## match runs, so a sheet of a whole map takes seconds. Look at it after
## moving a map's spawns or what stands behind and in front of them.
## Needs a GPU and a display (or Xvfb):
##   CAPTURE_DIR=/path/to/out godot --path godot --resolution 1600x900 \
##     --audio-driver Dummy --script res://tests/capture_intro.gd
##
## CAPTURE_MAP     a map id of scripts/maps.gd (default: the played one).
## CAPTURE_TEAM    0 or 1 for one side only (default: both).
## CAPTURE_PRESET  low, medium, or high (default high).

const Maps := preload("res://scripts/maps.gd")
const PRESETS := {"low": 0, "medium": 1, "high": 2}
const SQUAD := 4
const WEAPONS := ["m4", "ak47", "pdw9", "m870"]
## Seconds into the opening each picture is taken, where the front shot plays.
const TIMES := {"front_a": 0.05, "front_b": 1.5, "shoulder": 2.6, "drop": 3.1}

var _out := OS.get_environment("CAPTURE_DIR")


## The opening with a squad that is placed, not joined.
class Placed:
	extends MatchIntro
	var mates: Array[Vector3] = []

	func _mates() -> Array[Vector3]:
		return mates


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	if _out.is_empty():
		push_error("Set CAPTURE_DIR to an output directory.")
		quit(1)
		return
	DirAccess.make_dir_recursive_absolute(_out)
	var settings := root.get_node("Settings")
	settings.path = "user://capture_intro_settings_%d.cfg" % OS.get_process_id()
	settings.set_graphics_preset(PRESETS.get(OS.get_environment("CAPTURE_PRESET"), 2))
	var map := OS.get_environment("CAPTURE_MAP")
	if map == "":
		map = Maps.DEFAULT
	var scene := (load(Maps.scene(map)) as PackedScene).instantiate()
	root.add_child(scene)
	current_scene = scene
	for extra in ["Sentry", "Targets"]:
		if scene.has_node(extra):
			scene.get_node(extra).free()
	var player := scene.get_node("Player") as FpsPlayer
	for i in 60:
		await process_frame
	for layer: CanvasLayer in root.find_children("*", "CanvasLayer", true, false):
		layer.visible = false
	var only := OS.get_environment("CAPTURE_TEAM")
	for team in 2:
		if only != "" and int(only) != team:
			continue
		var spots: Array[Node3D] = []
		for point: Node3D in scene.get_node("SpawnPoints").get_children():
			if int(point.get_meta("team", -1)) == team and spots.size() < SQUAD:
				spots.append(point)
		await _squad(scene, player, map, team, spots)
	DirAccess.remove_absolute(ProjectSettings.globalize_path(settings.path))
	quit()


func _squad(scene: Node, player: FpsPlayer, map: String, team: int, spots: Array[Node3D]) -> void:
	var rigs: Array[SoldierRig] = []
	for spot in spots:
		var rig := (load(MatchIntro.SOLDIER) as PackedScene).instantiate() as SoldierRig
		scene.add_child(rig)
		rig.global_position = spot.global_position
		rig.set_team_index(0)
		rigs.append(rig)
	for slot in spots.size():
		player.global_position = spots[slot].global_position
		player.set_look(spots[slot].global_rotation.y, 0.0)
		for i in 20:
			await physics_frame
		var intro := Placed.new()
		intro.client = NetClient.new()
		intro.player = player
		intro.map = map
		for other in spots.size():
			rigs[other].visible = other != slot
			if other != slot and rigs[other].global_position.distance_to(player.position) < 9.0:
				intro.mates.append(rigs[other].global_position)
		scene.add_child(intro)
		intro.set_process(false)
		intro._phase = "countdown"
		intro._info = {
			"mode": "hardpoint",
			"mode_name": "Hardpoint",
			"score_limit": 250,
			"time_limit": 300.0,
			"my_team": team,
		}
		intro._bars = 1.0
		intro._card = 1.0
		intro._start()
		var front := intro._front > 0.0
		print("team %d slot %d: %s" % [team, slot, "all shots" if front else "no room in front"])
		for shot: String in TIMES:
			var at: float = TIMES[shot] - (0.0 if front else MatchIntro.FRONT)
			if at < 0.0:
				continue
			intro._step(at - intro._age)
			for i in 12:
				intro._step(0.0)
				for other in spots.size():
					(
						rigs[other]
						. drive(
							{
								"weapon": WEAPONS[other],
								"yaw": spots[other].global_rotation.y,
								"pitch": -0.08,
							},
							1.0 / 60.0
						)
					)
				await process_frame
			await RenderingServer.frame_post_draw
			var name := "%s_team%d_%d_%s.png" % [map, team, slot, shot]
			root.get_texture().get_image().save_png(_out.path_join(name))
		var client := intro.client
		intro.free()
		client.free()
	for rig in rigs:
		rig.queue_free()
	await process_frame
