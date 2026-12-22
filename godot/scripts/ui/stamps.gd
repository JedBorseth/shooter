extends RefCounted
## HUD marks that move every frame but seldom change their look: a minimap
## arrow, a marker over a flag. Drawing one again builds its text and its
## smooth edges from nothing each time, which cost more than anything else on
## the client's main thread (docs/performance.md). So each is drawn once,
## round its own origin, and after that only moved, turned, and faded, which
## the renderer does by itself:
##
##     _stamps.start()
##     _stamps.put([colour], Transform2D(angle, at), alpha, _paint_arrow.bind(colour))
##     _stamps.finish()
##
## Marks are kept in the order they are put, later ones on top. One is drawn
## again only when its `look` changes: everything its paint reads must be in
## there, or it goes stale on screen (as in `redraw.gd`). Kinds of mark that
## come and go get a `Stamps` each, so one leaving does not shift the others.

const META := &"stamps"

var _item: CanvasItem
var _stamps: Array[Stamp] = []
var _next := 0
var _placed := false


## Marks drawn over `item`, as its children.
func _init(item: CanvasItem) -> void:
	_item = item


## The marks a `draw` handler of `item` places. Should the handler place none
## the next time `item` draws, they go.
static func on(item: CanvasItem) -> RefCounted:
	if item.has_meta(META):
		return item.get_meta(META)
	var stamps: RefCounted = new(item)
	item.set_meta(META, stamps)
	item.draw.connect(stamps._on_item_drawn)
	return stamps


func start() -> void:
	_next = 0


## The next mark: `paint` (given the item to draw on) draws it round the
## origin at full strength, and it shows at `at`, `alpha` strong.
func put(look: Array, at: Transform2D, alpha: float, paint: Callable) -> void:
	if _next == _stamps.size():
		_stamps.append(Stamp.new())
		_item.add_child(_stamps[_next])
	var stamp := _stamps[_next]
	_next += 1
	var key := hash(look)
	if key != stamp.look:
		stamp.look = key
		stamp.paint = paint
		stamp.queue_redraw()
	stamp.transform = at
	if stamp.modulate.a != alpha:
		stamp.modulate.a = alpha
	stamp.visible = true


## Hides the marks left from last time.
func finish() -> void:
	for i in range(_next, _stamps.size()):
		_stamps[i].visible = false
	_placed = true


func _on_item_drawn() -> void:
	if not _placed:
		start()
		finish()
	_placed = false


class Stamp:
	extends Node2D
	var look := 0
	var paint: Callable

	func _draw() -> void:
		if paint.is_valid():
			paint.call(self)
