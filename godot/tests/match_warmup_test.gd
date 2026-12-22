extends SceneTree
## Headless test of what keeps a match from loading or building things in a
## fight: the warm-up (`scripts/net/match_warmup.gd`) reads and holds every
## file it lists, fills the corpse yard with spare bodies and guns, leaves
## nothing of its rehearsal in sight, and stops when the map goes away; and
## the yard hands the same bodies and guns out again, whole and refitted.
## Exits non-zero on failure. Run from the repo root:
##   godot --headless --path godot --fixed-fps 120 --script res://tests/match_warmup_test.gd

const MatchWarmup := preload("res://scripts/net/match_warmup.gd")
const PLAYER := preload("res://scenes/player.tscn")
const REMOTE := preload("res://scenes/remote_player.tscn")
## `MAX_SPARE_BODIES` in rust/game/src/character/corpses.rs, and
## `SPARES_PER_WEAPON` of each weapon scene.
const BODIES := 12
const GUNS_EACH := 2
## A body lies 10 s and a dropped gun 15 s, then they sink over 1.5 s.
const LIES_SECONDS := 18

var _failures: PackedStringArray = []
var _warmup: MatchWarmup


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_check(not MatchWarmup.wanted(), "a server without a display skips the warm-up")
	_warmup = MatchWarmup.new()
	root.add_child(_warmup)
	await _cancelled()
	await _reads_and_rehearses()
	await _reuses()
	print("match warm-up test: %d failure(s)" % _failures.size())
	quit(1 if _failures.size() > 0 else 0)


## A map with a floor and our player.
func _map() -> Node3D:
	var map := Node3D.new()
	var body := StaticBody3D.new()
	body.collision_layer = 1
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(80, 1, 80)
	shape.shape = box
	shape.position = Vector3(0, -0.5, 0)
	body.add_child(shape)
	map.add_child(body)
	map.add_child(PLAYER.instantiate())
	root.add_child(map)
	current_scene = map
	return map


## The player cancels while files load.
func _cancelled() -> void:
	var map := _map()
	await process_frame
	var returned := [false]
	var run := func() -> void:
		await _warmup.run(map, map.get_node(^"Player"))
		returned[0] = true
	run.call()
	map.free()
	for i in 3:
		await process_frame
	_check(returned[0], "it stops when the map goes away")
	_check(not root.disable_3d, "and lets the next map draw")


func _reads_and_rehearses() -> void:
	var map := _map()
	await process_frame
	var shares: Array[float] = []
	await _warmup.run(
		map, map.get_node(^"Player"), func(share: float) -> void: shares.append(share)
	)
	_check(_warmup.read() == 1.0, "every file is read")
	_check(_warmup.held() > 500, "and held (%d)" % _warmup.held())
	_check(shares.back() == 1.0, "the loading bar ends full")
	var spares := _spares()
	_check(spares[0].size() == BODIES, "%d spare bodies are ready" % spares[0].size())
	var kinds := ResourceLoader.list_directory("res://scenes/weapons").size()
	_check(
		spares[1].size() == kinds * GUNS_EACH,
		"%d spare guns are ready, of %d kinds" % [spares[1].size(), kinds]
	)
	var shown := (spares[0] + spares[1]).filter(func(n: Node3D) -> bool: return n.visible)
	_check(shown.is_empty(), "the spares are out of sight again")
	await process_frame
	_check(map.get_node_or_null(^"WarmupProps") == null, "and so is everything else it drew")


func _reuses() -> void:
	var remote := REMOTE.instantiate() as RemotePlayer
	current_scene.add_child(remote)
	await _hold(remote, {"feet": Vector3(5, 0, 5), "weapon": "m4"}, 30)
	var guns: int = _spares()[1].size()
	var body := remote.soldier()
	var gun := body.weapon_node()
	_check(gun != null and gun.get_node_or_null(^"Attachment/Optic") == null, "a plain M4 in hand")

	# Dies: the body that takes over is one of the spares.
	await _hold(remote, {"feet": Vector3(5, 0, 5), "weapon": "m4", "alive": false}, 60)
	_check(_spares()[0].size() == BODIES - 1, "a death takes a spare body")
	_check(remote.soldier() != body, "the dead one stays where it fell")
	await _hold(remote, {"feet": Vector3(9, 0, 9), "weapon": "m4+reddot"}, 30)
	var fitted := remote.soldier().weapon_node()
	_check(
		fitted != null and fitted.get_node_or_null(^"Attachment/Optic") != null,
		"a spare M4 comes back with the red dot asked for"
	)
	_check(_spares()[1].size() < guns, "taken from the spares")

	await _hold(remote, {"feet": Vector3(9, 0, 9), "weapon": "m4+reddot"}, LIES_SECONDS * 60)
	_check(_spares()[0].has(body), "the body that sank away is a spare again")
	_check(not body.is_ragdoll() and not body.is_still(), "no longer a ragdoll")
	_check(_spares()[1].has(gun), "and so is the gun it dropped")

	# The spare put away last is the first out: the same body stands up whole.
	await _hold(remote, {"feet": Vector3(9, 0, 9), "alive": false}, 60)
	await _hold(remote, {"feet": Vector3(3, 0, 3), "weapon": "m4"}, 30)
	_check(remote.soldier() == body, "the next death wears it")
	var hips := body.bone_global_transform("Hips").origin.y
	_check(hips > 0.8, "standing whole, hips at %.2f" % hips)
	remote.queue_free()


## The yard's spare [bodies, guns].
func _spares() -> Array[Array]:
	var found: Array[Array] = [[], []]
	for spare: Node3D in CorpseYard.in_scene(self).spare_nodes():
		found[0 if spare is SoldierRig else 1].append(spare)
	return found


## Holds `remote` in `state` for `count` sixtieths of a second.
func _hold(remote: RemotePlayer, state: Dictionary, count: int) -> void:
	for i in count:
		remote.apply_test_state(state, 1.0 / 60.0)
		for tick in Engine.physics_ticks_per_second / 60:
			await physics_frame


func _check(condition: bool, label: String) -> void:
	print("%s %s" % ["PASS" if condition else "FAIL", label])
	if not condition:
		_failures.append(label)
