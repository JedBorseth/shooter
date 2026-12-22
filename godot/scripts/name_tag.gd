extends Label3D
## A teammate's name over their head (`scenes/remote_player.tscn`; `RemotePlayer`
## sets the name and whether it shows). It is in the HUD's own colour for our
## side, dims with distance, and gets out of the way of a shot: it fades as it
## nears the crosshair, and further out while we aim.

const TeamColours := preload("res://scripts/ui/team_colours.gd")

## Metres over which a name dims from full to `FAR_ALPHA`.
const NEAR := 12.0
const FAR := 45.0
const FAR_ALPHA := 0.55
## Radians from the crosshair a name starts to fade, and is gone by, from the
## hip and while aiming.
const FADE_HIP := Vector2(0.03, 0.1)
const FADE_AIM := Vector2(0.12, 0.26)
## What is left of it on the crosshair from the hip.
const FADE_LEFT := 0.25

var _player: FpsPlayer


func _process(_delta: float) -> void:
	if not visible:
		return
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	if _player == null or not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group(&"players") as FpsPlayer
	var aim := 0.0
	if _player != null and _player.is_alive():
		aim = _player.ads_amount()
	var to := global_position - camera.global_position
	var away := to.length()
	var angle := (-camera.global_basis.z).angle_to(to)
	var fade := FADE_HIP.lerp(FADE_AIM, aim)
	var alpha := lerpf(FADE_LEFT * (1.0 - aim), 1.0, smoothstep(fade.x, fade.y, angle))
	alpha *= remap(clampf(away, NEAR, FAR), NEAR, FAR, 1.0, FAR_ALPHA)
	# Whole percents: a still view changes nothing.
	alpha = snappedf(alpha, 0.01)
	var colour := Color(TeamColours.ally, alpha)
	if modulate != colour:
		modulate = colour
		outline_modulate = Color(0.0, 0.0, 0.0, 0.75 * alpha)
