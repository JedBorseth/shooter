extends CanvasLayer
## Search and Destroy HUD, added by `Net` beside the match HUD (which keeps
## the match bar with who is alive, the kill feed, the scoreboard, and the class
## menu). It stays hidden in other modes. It shows:
##
## - the round banners: the freeze before each round, and the round's result;
## - spectating: once we die, a camera follows a living teammate over the
##   shoulder until the next round, with their name and the key for the next
##   teammate in the lower centre. Fire switches to the next teammate.

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const MenuStyle := preload("res://scripts/ui/menu_style.gd")
const MatchBanner := preload("res://scripts/net/match_banner.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const HudCentre := preload("res://scripts/hud_centre.gd")
const MatchResults := preload("res://scripts/net/match_results.gd")

## Seconds after dying before the camera moves to a teammate.
const SPECTATE_DELAY := 1.5
## Over-the-shoulder offset from a teammate's eyes: back, right, and up.
const SHOULDER := Vector3(0.55, 0.3, 2.3)
## Keep the camera this far in front of walls behind the teammate.
const WALL_MARGIN := 0.25
const WORLD_LAYER := 1

var client: NetClient
var player: FpsPlayer

var _root: Control
## Round banners (`match_banner.gd`).
var _overlay: Control
## The spectating plate, drawn.
var _plate: Control
## Who we watch, and the line under their name ("" while not spectating).
var _watching := ""
var _watch_hint := ""
var _camera: Camera3D
var _dead_for := 0.0
## The name tag hidden over the teammate we watch.
var _hidden_tag: GeometryInstance3D
## Player id being spectated, or -1.
var _target := -1


func _ready() -> void:
	layer = 5
	_build()


func _exit_tree() -> void:
	_stop_spectating()


func _process(delta: float) -> void:
	if client != null and is_instance_valid(client) and client.in_killcam():
		# The round winning kill plays for everyone, the dead included.
		_root.visible = false
		_stop_spectating()
		return
	var on := _active()
	_root.visible = on
	if player != null and is_instance_valid(player):
		# One life a round: the player HUD's respawn timer does not apply.
		player.set("auto_respawn", not on)
	if not on:
		_stop_spectating()
		return
	var info := client.match_info()
	var round := client.round_info()
	var playing: bool = info.phase == "playing"
	var has_round: bool = round.number > 0
	_update_banner(round, playing)
	var shown := [_watching, _watch_hint]
	_update_spectating(delta, playing and has_round)
	if shown != [_watching, _watch_hint]:
		_plate.queue_redraw()


func _active() -> bool:
	return (
		client != null
		and is_instance_valid(client)
		and client.is_joined()
		and client.match_info().mode == "snd"
	)


func _update_banner(round: Dictionary, playing: bool) -> void:
	_overlay.title = ""
	_overlay.detail = ""
	_overlay.colour = MenuStyle.TEXT
	_overlay.countdown = 0.0
	_overlay.strip = {}
	if playing:
		match String(round.phase):
			"freeze":
				# The round's countdown, as the match's (`match_banner.gd`).
				_overlay.countdown = maxf(float(round.seconds_left), 0.01)
				_overlay.countdown_mode = (
					"Round %d  ·  %s" % [round.number, "Attack" if round.attacking else "Defend"]
				)
				_overlay.countdown_objective = (
					"Plant the bomb at A or B"
					if round.attacking
					else "Stop the plant, or defuse the bomb"
				)
			"over":
				var won: bool = round.winner == client.match_info().my_team
				_overlay.title = "ROUND WON" if won else "ROUND LOST"
				_overlay.colour = TeamColours.of(won)
				# The rounds won either side, under the banner at the top.
				_overlay.strip = MatchResults.strip(client.match_info())
				_overlay.detail = _reason_text(round, won)


func _reason_text(round: Dictionary, won: bool) -> String:
	match String(round.reason):
		"time":
			return "Time ran out" + ("" if won else " on the attack")
		"detonated":
			return "The bomb went off"
		"defused":
			return "The bomb was defused"
	return "Enemies eliminated" if won else "Your team was eliminated"


# --- The spectating plate ------------------------------------------------------


## In the lower centre, clear of the watched player's fight: who we watch, and
## the key for the next one.
func _draw_plate() -> void:
	if _watching == "" and _watch_hint == "":
		return
	var centre_x := roundf(_plate.size.x / 2.0)
	var top := _plate.size.y - 132.0
	var name := _watching if _watching != "" else "Back next round"
	var width := maxf(260.0, Paint.text_width(Paint.LABEL, name, 26) + 48.0)
	var plate := Rect2(centre_x - width / 2.0, top, width, 64.0)
	_plate.draw_rect(plate, Color(0.02, 0.026, 0.034, 0.8))
	Paint.text_centred(
		_plate,
		Paint.LABEL,
		"SPECTATING",
		Vector2(centre_x, top + 22.0),
		17,
		UiTheme.TEXT_DIM,
		0.0,
		false
	)
	Paint.text_centred(
		_plate,
		Paint.LABEL,
		name,
		Vector2(centre_x, top + 51.0),
		26,
		TeamColours.ally if _watching != "" else UiTheme.TEXT,
		0.0,
		false
	)
	if _watch_hint.strip_edges() != "":
		HudCentre.draw_prompt(_plate, {"text": _watch_hint}, centre_x, plate.end.y + 32.0, 18)


# --- Spectating -----------------------------------------------------------------


func _update_spectating(delta: float, in_round: bool) -> void:
	var dead := player != null and is_instance_valid(player) and not player.is_alive()
	_dead_for = _dead_for + delta if dead and in_round else 0.0
	_overlay.hint = ""
	_watching = ""
	_watch_hint = ""
	if _dead_for < SPECTATE_DELAY:
		_stop_spectating()
		return
	var teammates := _living_teammates()
	if teammates.is_empty():
		_stop_spectating()
		_watch_hint = " "
		return
	if not teammates.has(_target) or Input.is_action_just_pressed(&"fire"):
		var at := teammates.find(_target)
		_target = teammates[(at + 1) % teammates.size()]
	var remote := client.remote_player(_target)
	if remote == null:
		return
	_hide_tag(remote)
	_follow(remote, delta)
	_watching = client.name_of(_target)
	_watch_hint = "[%s] Next teammate" % Settings.prompt_key(&"fire")


## Ids of living teammates in a stable order.
func _living_teammates() -> Array[int]:
	var ids: Array[int] = []
	var my_team: int = client.match_info().my_team
	for id in client.remote_ids():
		if client.team_of(id) != my_team:
			continue
		var remote := client.remote_player(id)
		if remote != null and remote.is_alive():
			ids.append(id)
	ids.sort()
	return ids


func _follow(remote: RemotePlayer, delta: float) -> void:
	if _camera == null:
		_camera = Camera3D.new()
		_camera.name = "SpectatorCamera"
		_camera.fov = 75.0
		player.get_parent().add_child(_camera)
		_camera.top_level = true
		_camera.global_position = remote.feet() + Vector3.UP * 2.0
	if not _camera.current:
		_camera.make_current()
		_set_player_hud(false)
	var angles := remote.view_angles()
	var basis := Basis.from_euler(Vector3(angles.y, angles.x, 0.0))
	var eye := remote.feet() + Vector3.UP * remote.eye_height()
	var wanted := eye + basis.x * SHOULDER.x + Vector3.UP * SHOULDER.y + basis.z * SHOULDER.z
	# Pull in front of any wall between the teammate's head and the camera.
	var space := _camera.get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.create(eye, wanted, WORLD_LAYER)
	var hit := space.intersect_ray(query)
	if not hit.is_empty():
		var hit_at: Vector3 = hit.position
		wanted = hit_at + (eye - hit_at).normalized() * WALL_MARGIN
	var blend := 1.0 - exp(-14.0 * delta)
	_camera.global_position = _camera.global_position.lerp(wanted, blend)
	_camera.global_basis = _camera.global_basis.slerp(basis, blend).orthonormalized()


## Hides the name over the teammate we watch (the camera rides their
## shoulder, so it would fill the screen), and shows the last one's again.
func _hide_tag(remote: Node) -> void:
	var tag := remote.get_node_or_null(^"Name") as GeometryInstance3D
	if tag == _hidden_tag:
		return
	_show_tag()
	_hidden_tag = tag
	if tag != null:
		tag.transparency = 1.0


func _show_tag() -> void:
	if _hidden_tag != null and is_instance_valid(_hidden_tag):
		_hidden_tag.transparency = 0.0
	_hidden_tag = null


func _stop_spectating() -> void:
	_show_tag()
	_target = -1
	if _camera == null:
		return
	if is_instance_valid(_camera):
		if _camera.current and player != null and is_instance_valid(player):
			var own := player.get_node_or_null("Camera") as Camera3D
			if own != null:
				own.make_current()
		_camera.queue_free()
	_camera = null
	_set_player_hud(true)


## Shows or hides the local player's own HUD (crosshair, ammo, health).
func _set_player_hud(visible_now: bool) -> void:
	if player == null or not is_instance_valid(player):
		return
	var hud := player.get_parent().get_node_or_null("HUD") as CanvasLayer
	if hud != null:
		hud.visible = visible_now


# --- Layout ----------------------------------------------------------------------


func _build() -> void:
	_root = Control.new()
	_root.set_anchors_preset(Control.PRESET_FULL_RECT)
	_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_root)

	_plate = Control.new()
	_plate.set_anchors_preset(Control.PRESET_FULL_RECT)
	_plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_plate.draw.connect(_draw_plate)
	_root.add_child(_plate)

	_overlay = Control.new()
	_overlay.set_script(MatchBanner)
	_overlay.set_anchors_preset(Control.PRESET_FULL_RECT)
	_overlay.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_root.add_child(_overlay)
