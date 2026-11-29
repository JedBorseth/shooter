extends Control
## Top-centre boss health bar shown while The Big Cat (or any future mid-round
## boss) lives. Drawn in `_draw` in the Black Ops 2/3 translucent plate grammar
## (`hud_paint.gd` / `ui_theme.gd`) so it matches the rest of the HUD and stays
## clear of top announcement banners (`top_centre` group).

const Paint := preload("res://scripts/ui/hud_paint.gd")
const MatchPaint := preload("res://scripts/ui/match_paint.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")

const BAR_WIDTH := 460.0
const BAR_HEIGHT := 12.0
const ARMOUR_HEIGHT := 4.0
const PLATE_PAD_X := 16.0
const PLATE_PAD_Y := 10.0
const TOP_MARGIN := 34.0
## Trailing damage catch-up speed (bar fraction per second).
const TRAIL_SPEED := 0.38
const FADE_SPEED := 4.0
## Icy-blue fur armour / weak-spot accent matching The Big Cat's glowing eyes.
const ICE_ACCENT := Color("5cd8ff")
const BAR_FILL := Color("c82824")
const BAR_TRAIL := Color("f8d808")

var boss_name := "THE BIG CAT"
var health_fraction := 1.0
var mask_fraction := 1.0
var active := false

var _alpha := 0.0
var _trail := 1.0
var _hit_flash := 0.0
var _weak_flash := 0.0


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


## Updates the boss bar from the latest snapshot.
func set_boss(display_name: String, next_health: float, next_mask: float, is_active: bool) -> void:
	boss_name = display_name.to_upper()
	var clamped_hp := clampf(next_health, 0.0, 1.0)
	if is_active and not active:
		_trail = clamped_hp
	elif clamped_hp < health_fraction - 0.001:
		_hit_flash = 1.0
	health_fraction = clamped_hp
	mask_fraction = clampf(next_mask, 0.0, 1.0)
	active = is_active


## Pulses the bar on a hit; weak-spot hits flash bright icy-cyan.
func notify_hit(weak_spot: bool) -> void:
	_hit_flash = 1.0
	if weak_spot:
		_weak_flash = 1.0


func is_showing() -> bool:
	return _alpha > 0.01


func _process(delta: float) -> void:
	var target := 1.0 if active else 0.0
	var previous_alpha := _alpha
	_alpha = move_toward(_alpha, target, delta * FADE_SPEED)
	if _trail > health_fraction:
		_trail = move_toward(_trail, health_fraction, delta * TRAIL_SPEED)
	else:
		_trail = health_fraction
	_hit_flash = maxf(_hit_flash - delta * 4.5, 0.0)
	_weak_flash = maxf(_weak_flash - delta * 3.5, 0.0)
	if active or previous_alpha != _alpha:
		queue_redraw()


func _draw() -> void:
	if _alpha <= 0.001:
		return
	var scale_factor := MatchPaint.design_scale(size)
	var origin := MatchPaint.design_origin(size)
	var top_px := _top_offset()
	var top_design := maxf(TOP_MARGIN, (top_px - origin.y) / maxf(scale_factor, 0.01) + 12.0)

	var cx := 800.0
	var plate_w := BAR_WIDTH + PLATE_PAD_X * 2.0
	var plate_h := 56.0
	var left := cx - plate_w * 0.5
	var bar_left := cx - BAR_WIDTH * 0.5
	var bar_top := top_design + 28.0

	draw_set_transform(origin, 0.0, Vector2(scale_factor, scale_factor))

	var plate_rect := Rect2(left, top_design, plate_w, plate_h)
	var plate_col := Color(Paint.PLATE.r, Paint.PLATE.g, Paint.PLATE.b, Paint.PLATE.a * _alpha)
	Paint.plate(self, plate_rect, plate_col)
	# Thin top rule and side ticks (Treyarch bracket grammar).
	var edge_col := Color(Paint.EDGE.r, Paint.EDGE.g, Paint.EDGE.b, Paint.EDGE.a * _alpha)
	if _weak_flash > 0.01:
		edge_col = edge_col.lerp(Color(ICE_ACCENT, _alpha), _weak_flash)
	draw_rect(Rect2(left, top_design, plate_w, 1.5), edge_col)
	draw_rect(Rect2(left, top_design, 2.0, plate_h), Color(ICE_ACCENT, 0.85 * _alpha))

	# Boss title and status tag.
	var title_col := Color(UiTheme.TEXT, _alpha)
	Paint.text(
		self, Paint.DISPLAY, boss_name, Vector2(bar_left, top_design + 20.0), 17, title_col, 1.8
	)
	var status_text := (
		"FUR ARMOUR  %d%%" % ceili(mask_fraction * 100.0)
		if mask_fraction > 0.001
		else "WEAK SPOT EXPOSED"
	)
	var status_col := (
		Color(ICE_ACCENT, 0.9 * _alpha)
		if mask_fraction <= 0.001
		else Color(UiTheme.TEXT_DIM, 0.9 * _alpha)
	)
	Paint.text_right(
		self,
		Paint.LABEL,
		status_text,
		Vector2(bar_left + BAR_WIDTH, top_design + 20.0),
		14,
		status_col,
		1.0
	)

	# Health track, damage catch-up trail, and fill.
	var track_rect := Rect2(bar_left, bar_top, BAR_WIDTH, BAR_HEIGHT)
	draw_rect(
		track_rect, Color(Paint.TRACK.r, Paint.TRACK.g, Paint.TRACK.b, Paint.TRACK.a * _alpha)
	)
	if _trail > health_fraction:
		draw_rect(
			Rect2(bar_left, bar_top, BAR_WIDTH * _trail, BAR_HEIGHT),
			Color(BAR_TRAIL, 0.85 * _alpha)
		)
	var fill_col := BAR_FILL.lerp(Color.WHITE, _hit_flash * 0.45)
	if _weak_flash > 0.01:
		fill_col = fill_col.lerp(ICE_ACCENT, _weak_flash * 0.55)
	draw_rect(
		Rect2(bar_left, bar_top, BAR_WIDTH * health_fraction, BAR_HEIGHT), Color(fill_col, _alpha)
	)

	# Six subtle fur-tier ticks across the bar (`FUR_TIERS = 7`).
	for i in range(1, 7):
		var tx := bar_left + BAR_WIDTH * (float(i) / 7.0)
		draw_rect(Rect2(tx, bar_top, 1.0, BAR_HEIGHT), Color(0.0, 0.0, 0.0, 0.45 * _alpha))

	# Thin icy-blue fur armour bar tucked underneath while masked.
	var armour_top := bar_top + BAR_HEIGHT + 3.0
	draw_rect(
		Rect2(bar_left, armour_top, BAR_WIDTH, ARMOUR_HEIGHT), Color(1.0, 1.0, 1.0, 0.1 * _alpha)
	)
	if mask_fraction > 0.001:
		draw_rect(
			Rect2(bar_left, armour_top, BAR_WIDTH * mask_fraction, ARMOUR_HEIGHT),
			Color(ICE_ACCENT, 0.85 * _alpha)
		)

	draw_set_transform_matrix(Transform2D.IDENTITY)


func _top_offset() -> float:
	if get_tree() == null:
		return 0.0
	var taken := 0.0
	for node: Node in get_tree().get_nodes_in_group(&"top_centre"):
		if node.has_method(&"top_taken"):
			taken = maxf(taken, float(node.call(&"top_taken")))
	return taken
