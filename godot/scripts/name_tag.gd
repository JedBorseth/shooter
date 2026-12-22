extends Label3D
## A player's name over their head (`scenes/remote_player.tscn`; `RemotePlayer`
## sets the name and whether it shows): a teammate's always, an enemy's only
## while we aim at them, in that side's HUD colour.
##
## Only teammates close by are named. Further off, or behind a nearer
## teammate's name, a small arrowhead in the same colour marks them, so a team
## down a lane is a few small marks and not a pile of words. Both keep off the
## objective markers, dim with distance, and get out of the way of a shot: they
## fade as they near the crosshair, and further out while we aim.

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const HudPaint := preload("res://scripts/ui/hud_paint.gd")
const Marks := preload("res://scripts/ui/objective_marks.gd")

## Metres within which a teammate is named, and past which only marked.
const NAMED := 16.0
const MARKED := 18.0
## Metres over which it dims from full to `FAR_ALPHA`.
const NEAR := 12.0
const FAR := 45.0
const FAR_ALPHA := 0.6
## Radians from the crosshair a name starts to fade, and is gone by, from the
## hip and while aiming.
const FADE_HIP := Vector2(0.05, 0.13)
const FADE_AIM := Vector2(0.14, 0.28)
## What is left of it on the crosshair from the hip.
const FADE_LEFT := 0.15
## An enemy's name, right over the crosshair, while aiming.
const ENEMY_AIM := 0.6
## How much of the way it fades a second.
const EASE := 6.0
## The arrowhead's picture, drawn once for everyone, and its size against the
## name's letters.
const ARROW := Vector2i(80, 56)
const ARROW_SCALE := 0.5

## Names on screen last frame and so far in this one: [who, box, metres].
static var _names: Array[Array] = []
static var _names_next: Array[Array] = []
static var _names_in := -1
static var _arrow_picture: Texture2D

var _player: FpsPlayer
var _arrow: Sprite3D
var _far := false
var _alpha := 0.0
## The name's size on the font's scale, and the name it was measured for.
var _measured := Vector2.ZERO
var _measured_text := ""


func _ready() -> void:
	font = HudPaint.LABEL


func _process(delta: float) -> void:
	if not visible:
		_alpha = 0.0
		return
	var camera := get_viewport().get_camera_3d()
	if camera == null:
		return
	if _player == null or not is_instance_valid(_player):
		_player = get_tree().get_first_node_in_group(&"players") as FpsPlayer
	var aim := 0.0
	if _player != null and _player.is_alive():
		aim = _player.ads_amount()
	var away := global_position.distance_to(camera.global_position)
	var friend: bool = get_parent().get_meta(&"friendly", true)
	var alpha := lerpf(1.0, ENEMY_AIM, aim)
	var named := true
	if friend:
		_far = away > (NAMED if _far else MARKED)
		var box := _box(camera)
		named = not _far and not _behind_another(box, away)
		alpha = 0.0 if Marks.covers(box) else _faded(camera, away, aim)
	# In steps, so a still view changes nothing.
	_alpha = move_toward(_alpha, snappedf(alpha, 0.05), delta * EASE)
	_show(Color(TeamColours.of(friend), _alpha), named)


## How strong it is by its distance and how near the crosshair it is.
func _faded(camera: Camera3D, away: float, aim: float) -> float:
	var angle := (-camera.global_basis.z).angle_to(global_position - camera.global_position)
	var fade := FADE_HIP.lerp(FADE_AIM, aim)
	var near := lerpf(FADE_LEFT * (1.0 - aim), 1.0, smoothstep(fade.x, fade.y, angle))
	return near * remap(clampf(away, NEAR, FAR), NEAR, FAR, 1.0, FAR_ALPHA)


## The name's box on screen, in pixels (the arrowhead's while it is far).
func _box(camera: Camera3D) -> Rect2:
	if _measured_text != text:
		_measured_text = text
		var size := font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size)
		_measured = Vector2(size.x, font_size) * pixel_size
	var screen := get_viewport().get_visible_rect().size
	# A fixed-size label is drawn as if a metre from the eye.
	var scale := camera.get_camera_projection().y.y * screen.y / 2.0
	var box := (Vector2.ONE * font_size * pixel_size * 0.5 if _far else _measured) * scale
	return Rect2(HudPaint.screen_point(camera, global_position) - box / 2.0, box)


## Whether a nearer teammate's name is where this one's would be, going by the
## last frame's. Says where this one is too, for the next frame.
func _behind_another(box: Rect2, away: float) -> bool:
	var frame := Engine.get_process_frames()
	if frame != _names_in:
		_names_in = frame
		_names = _names_next
		_names_next = []
	if not _far:
		_names_next.append([get_instance_id(), box, away])
	for other in _names:
		if other[0] != get_instance_id() and other[2] < away and box.intersects(other[1]):
			return true
	return false


## Shows the name or the arrowhead in `colour`.
func _show(colour: Color, named: bool) -> void:
	# On no layer the name is not drawn, and the arrowhead under it still is.
	var seen := int(named and colour.a > 0.0)
	if layers != seen:
		layers = seen
	var marked := not named and colour.a > 0.0 and transparency <= 0.0
	if marked and _arrow == null:
		_make_arrow()
	if _arrow != null and _arrow.visible != marked:
		_arrow.visible = marked
	if named and modulate != colour:
		modulate = colour
		outline_modulate = Color(0.0, 0.0, 0.0, 0.75 * colour.a)
	elif marked and _arrow.modulate != colour:
		_arrow.modulate = colour


func _make_arrow() -> void:
	if _arrow_picture == null:
		_arrow_picture = _draw_arrow()
	_arrow = Sprite3D.new()
	_arrow.name = "Arrow"
	_arrow.texture = _arrow_picture
	_arrow.pixel_size = pixel_size * ARROW_SCALE
	_arrow.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_arrow.fixed_size = true
	_arrow.no_depth_test = true
	_arrow.shaded = false
	add_child(_arrow)


## A solid arrowhead pointing down at whoever is under it, white with a dark
## rim, so its colour comes from `modulate`.
static func _draw_arrow() -> Texture2D:
	var image := Image.create_empty(ARROW.x, ARROW.y, false, Image.FORMAT_RGBA8)
	var middle := ARROW.x / 2.0
	var tip := Vector2(middle, ARROW.y - 8.0)
	# Out from the slanted side, whose slope mirrors about the middle.
	var out := Vector2(tip.y - 10.0, middle - 10.0).normalized()
	for y in ARROW.y:
		for x in ARROW.x:
			var at := Vector2(middle + absf(x + 0.5 - middle), y + 0.5)
			var edge := maxf((at - tip).dot(out), 10.0 - at.y)
			var fill := clampf(0.5 - edge, 0.0, 1.0)
			var rim := clampf(6.5 - edge, 0.0, 1.0) * 0.7
			image.set_pixel(x, y, Color(fill, fill, fill, maxf(fill, rim)))
	image.generate_mipmaps()
	return ImageTexture.create_from_image(image)
