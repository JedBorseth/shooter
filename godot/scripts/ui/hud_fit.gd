extends RefCounted
## The HUD size and opacity settings on each HUD piece. `Settings.fit_hud`
## puts a piece under them, and `Settings` fits every piece in GROUP again when
## either changes. Load it with `preload`; everything here is static.

const GROUP := &"hud_piece"


## Takes note of how a piece fits. One that fills the screen (and draws its
## corners itself) keeps its corners on the screen's; a smaller one scales
## about the screen point it is anchored to, so its margin scales with it.
## `own_fade`: the piece fades itself with `modulate`, so opacity goes on
## `self_modulate` (it must draw itself).
static func add(piece: Control, own_fade: bool) -> void:
	if piece.is_in_group(GROUP):
		return
	piece.add_to_group(GROUP)
	var full := (
		piece.anchor_left == 0.0
		and piece.anchor_top == 0.0
		and piece.anchor_right == 1.0
		and piece.anchor_bottom == 1.0
	)
	piece.set_meta(&"hud_full", full)
	piece.set_meta(&"hud_own_fade", own_fade)
	if not full:
		piece.item_rect_changed.connect(_pivot.bind(piece))


static func fit(piece: Control, scale: float, opacity: float) -> void:
	piece.scale = Vector2.ONE * scale
	if piece.get_meta(&"hud_full", false):
		piece.pivot_offset = Vector2.ZERO
		piece.anchor_right = 1.0 / scale
		piece.anchor_bottom = 1.0 / scale
	else:
		_pivot(piece)
	if piece.get_meta(&"hud_own_fade", false):
		piece.self_modulate.a = opacity
	else:
		piece.modulate.a = opacity


static func _pivot(piece: Control) -> void:
	var anchor := piece.get_parent_area_size() * Vector2(piece.anchor_left, piece.anchor_top)
	piece.pivot_offset = anchor - piece.position
