extends RefCounted
## Redraws a HUD piece only when what it shows has changed. A piece that
## queues a redraw every frame builds its text, plates, and arcs again each
## time, and a match's HUD did that for some fifteen pieces: more than anything
## else on the client's main thread (docs/performance.md). So each keeps one of
## these and hands it, every frame, everything its `_draw` reads:
##
##     _redraw.when_changed(self, [clock, score, _urgent_pulse()])
##
## A value left out of the list goes stale on screen, so a piece that starts
## drawing something new must list it. A resize and becoming visible redraw by
## themselves (`CanvasItem`), and the team colours are always included. Pass
## values that move on their own (a blink, a fade) only while they show, as a
## constant otherwise.

const TeamColours := preload("res://scripts/ui/team_colours.gd")

## The hash of what was last drawn: a hash rather than the values, so an array
## or dictionary its owner changes in place still counts as changed.
var _drawn := 0


func when_changed(item: CanvasItem, shown: Array) -> void:
	var key := hash([shown, TeamColours.ally, TeamColours.enemy])
	if key == _drawn:
		return
	_drawn = key
	item.queue_redraw()
