extends Node
## Gets everything a match can show or play ready behind the loading screen,
## as Call of Duty precaches a map's weapons, effects, and sounds before the
## countdown, so nothing is read from disk, built, or compiled in a fight.
## `Net` owns one for as long as the game runs.
##
## - `read` loads every sound, effect, weapon, attachment, and icon in FOLDERS
##   and holds them: Godot forgets a resource as soon as nothing uses it, so
##   the first footstep on gravel, or the second frag, went back to the disk in
##   the middle of a match. It loads in slices on the main thread: a plain
##   `load` anywhere else while hundreds of threaded requests are in flight can
##   wait for them forever.
## - `_rehearse` plays the match's effects once in front of the camera, with a
##   soldier and every gun: that fills the effects' pools and the corpse yard's
##   spares, and has the graphics driver compile each shader where nobody sees
##   the stall. It keeps a first-person copy of every gun: Godot also forgets
##   a shader with the last material that uses it, and builds it again.
##
## Nothing is drawn or heard without a display, so a server and the headless
## tests skip it (`wanted`).

const FOLDERS: Array[String] = [
	"res://assets/audio/ambience",
	"res://assets/audio/bullets",
	"res://assets/audio/equipment",
	"res://assets/audio/foley",
	"res://assets/audio/footsteps",
	"res://assets/audio/impacts",
	"res://assets/audio/player",
	"res://assets/audio/ui",
	"res://assets/audio/voice",
	"res://assets/audio/weapons",
	"res://assets/audio/world",
	"res://assets/characters/animations",
	"res://assets/effects",
	"res://assets/equipment",
	"res://assets/textures/effects",
	"res://assets/ui/weapons",
	"res://assets/weapons",
	"res://scenes/characters",
	"res://scenes/effects",
	"res://scenes/equipment",
	"res://scenes/weapons",
	"res://shaders",
]
const EXTENSIONS: Array[String] = ["ogg", "wav", "glb", "tscn", "png", "gdshader"]
## Milliseconds of work in one frame, so the loading screen keeps moving.
const SLICE_MS := 40
## How far ahead of the camera the effects play: past a gun's length, near
## enough that no wall of a spawn comes between.
const AHEAD := 4.0
## A second soldier stands this far out, where the coarse body is drawn
## (`FAR_DISTANCE` in rust/game/src/character/rig.rs).
const FAR := 24.0
const LOOKS: Array[String] = ["concrete", "metal", "wood", "glass", "dirt"]
const CASES: Array[String] = ["Case45", "Case556", "Case9mm", "Case762x39", "Case762x51", "Shell12"]
const GRENADES: Array[String] = [
	"res://assets/equipment/frag/frag.glb",
	"res://assets/equipment/flash/flash.glb",
	"res://assets/equipment/smoke/smoke.glb",
]
const REMOTE_PLAYER := "res://scenes/remote_player.tscn"
const ROCKET := "res://scenes/equipment/rocket.tscn"
const WEAPON_SCENES := "res://scenes/weapons"
## Frames everything stays in view: particles draw from their second frame.
const HOLD_FRAMES := 4

## Files still to read, once `read` has listed them, and how many there were.
var _waiting: Array[String] = []
var _total := 0
var _held: Array[Resource] = []
## First-person guns, out of the scene: they hold their shaders and optics.
var _guns: Array[Node3D] = []


func _exit_tree() -> void:
	for gun in _guns:
		if is_instance_valid(gun):
			gun.free()
	_guns.clear()


## Whether there is anything to get ready for.
static func wanted() -> bool:
	return DisplayServer.get_name() != "headless"


func _list(folder: String) -> void:
	for entry in ResourceLoader.list_directory(folder):
		if entry.ends_with("/"):
			_list(folder.path_join(entry.trim_suffix("/")))
		elif entry.get_extension() in EXTENSIONS:
			_waiting.append(folder.path_join(entry))


## Reads files for `slice_ms`; returns the share done (0 to 1). Each file is
## read once in the life of the game.
func read(slice_ms := SLICE_MS) -> float:
	if _total == 0:
		for folder in FOLDERS:
			_list(folder)
		_total = _waiting.size()
	var until := Time.get_ticks_msec() + slice_ms
	while not _waiting.is_empty() and Time.get_ticks_msec() < until:
		var resource := load(_waiting.pop_back())
		if resource != null:
			_held.append(resource)
	return 1.0 - float(_waiting.size()) / maxf(_total, 1.0)


## Files held (tests).
func held() -> int:
	return _held.size()


## Reads the files, then rehearses the effects in `map` with `player`'s camera.
## `progress` is called with the share done (0 to 1). Stops when the map goes
## away (the player cancelled).
func run(map: Node, player: Node3D, progress := Callable()) -> void:
	var began := Time.get_ticks_msec()
	var share := read()
	# The loading screen covers the map: drawing it would take most of each frame.
	var viewport := get_viewport()
	viewport.disable_3d = true
	while share < 1.0:
		if progress.is_valid():
			progress.call(share * 0.8)
		if not await _next_frame(map):
			viewport.disable_3d = false
			return
		share = read()
	viewport.disable_3d = false
	var ready := Time.get_ticks_msec()
	# The arms as they are behind a magnified optic; they are drawn as usual
	# from the first frame of the map.
	FpsPlayer.rehearse_lens(true)
	await _rehearse(map, player, progress)
	FpsPlayer.rehearse_lens(false)
	print(
		(
			"match warm-up: %d files in %d ms, rehearsal %d ms"
			% [held(), ready - began, Time.get_ticks_msec() - ready]
		)
	)


## Waits a frame; false once the map has gone.
func _next_frame(map: Node) -> bool:
	await get_tree().process_frame
	return is_instance_valid(map) and map.is_inside_tree()


func _rehearse(map: Node, player: Node3D, progress: Callable) -> void:
	var yard := CorpseYard.in_scene(get_tree())
	var building := true
	while building:
		var until := Time.get_ticks_msec() + SLICE_MS
		while building and Time.get_ticks_msec() < until:
			building = yard.prepare()
		if progress.is_valid():
			progress.call(0.9)
		if not await _next_frame(map):
			return
	var camera := get_viewport().get_camera_3d()
	var effects := player.get_node_or_null(^"CombatEffects") as CombatEffects
	if camera == null or effects == null:
		return
	var props := _show_props(map, yard, camera)
	var steps := _effect_steps(effects, camera)
	# A cancelled warm-up took its guns along with the map.
	if not _guns.all(is_instance_valid):
		_guns.clear()
	if _guns.is_empty():
		for file in ResourceLoader.list_directory(WEAPON_SCENES):
			steps.append(_build_gun.bind(WEAPON_SCENES.path_join(file), map))
	steps.append(_place_guns.bind(camera))
	while not steps.is_empty():
		var until := Time.get_ticks_msec() + SLICE_MS
		while not steps.is_empty() and Time.get_ticks_msec() < until:
			(steps.pop_front() as Callable).call()
		if not await _next_frame(map):
			return
	# Each attachment on every gun, one a frame.
	var guns: Array[Node3D] = _guns.duplicate()
	for spare: Node3D in yard.spare_nodes():
		if spare is WeaponView:
			guns.append(spare)
	var step := 0
	var fitting := true
	while fitting:
		fitting = false
		for gun in guns:
			fitting = gun.call(&"rehearse", step) or fitting
		step += 1
		if not await _next_frame(map):
			return
	for i in HOLD_FRAMES:
		if not await _next_frame(map):
			return
	effects.clear()
	props.queue_free()
	for gun in _guns:
		gun.get_parent().remove_child(gun)
	for spare: Node3D in yard.spare_nodes():
		spare.visible = false
	if progress.is_valid():
		progress.call(1.0)


func _build_gun(path: String, map: Node) -> void:
	var gun := (load(path) as PackedScene).instantiate() as Node3D
	map.add_child(gun)
	_guns.append(gun)


## Holds the first-person guns up where the camera draws them.
func _place_guns(camera: Camera3D) -> void:
	for i in _guns.size():
		if not _guns[i].is_inside_tree():
			camera.get_tree().current_scene.add_child(_guns[i])
		var spot := Vector3(i % 5 * 0.3 - 0.6, floorf(i / 5.0) * 0.2 - 0.2, -1.0)
		_guns[i].global_position = camera.global_transform * spot


## Stands the yard's spare guns, two soldiers, a teammate's name, and the
## grenades in front of the camera, with a rocket in flight. Returns the node that holds what is not
## the yard's.
func _show_props(map: Node, yard: CorpseYard, camera: Camera3D) -> Node3D:
	var view := camera.global_transform
	var props := Node3D.new()
	props.name = "WarmupProps"
	map.add_child(props)
	var bodies := 0
	var guns := 0
	for spare: Node3D in yard.spare_nodes():
		if spare is SoldierRig:
			if bodies < 2:
				spare.global_position = view * Vector3(0.0, -1.0, -AHEAD if bodies == 0 else -FAR)
				spare.visible = true
			bodies += 1
		else:
			spare.global_position = view * Vector3(guns % 5 - 2.0, floorf(guns / 5.0) - 1.0, -AHEAD)
			spare.visible = true
			guns += 1
	var rocket := (load(ROCKET) as PackedScene).instantiate() as Node3D
	props.add_child(rocket)
	rocket.global_position = view * Vector3(0.0, 0.5, -AHEAD)
	var mate := (load(REMOTE_PLAYER) as PackedScene).instantiate() as RemotePlayer
	props.add_child(mate)
	mate.global_position = view * Vector3(1.0, -1.0, -AHEAD)
	(mate.get_node(^"Name") as Label3D).text = "Aa"
	(mate.get_node(^"Name") as Label3D).visible = true
	for i in GRENADES.size():
		var grenade := (load(GRENADES[i]) as PackedScene).instantiate() as Node3D
		props.add_child(grenade)
		grenade.global_position = view * Vector3(i * 0.3 - 0.3, 0.3, -AHEAD * 0.5)
	return props


## Every effect of a fight, as many as the preset's pools hold.
func _effect_steps(effects: CombatEffects, camera: Camera3D) -> Array[Callable]:
	var budget := effects.budget()
	var view := camera.global_transform
	var at := view * Vector3(0.0, 0.0, -AHEAD)
	var toward := view.basis.z
	var steps: Array[Callable] = []
	for i in int(budget.impacts):
		var look := LOOKS[i % LOOKS.size()]
		var spot := view * Vector3(i % 5 * 0.4 - 0.8, 0.0, -AHEAD)
		if i % 6 == 5:
			steps.append(effects.blood.bind(spot, -toward))
		elif i < LOOKS.size():
			steps.append(effects.impact.bind(spot, toward, look, true))
		else:
			steps.append(effects.exit_impact.bind(spot, toward, look, true))
	for i in 4:
		steps.append(effects.explosion.bind(at, Vector3.UP, 1.0))
	for i in 2:
		steps.append(effects.flash_pop.bind(at))
	for i in int(budget.smokes):
		steps.append(effects.smoke.bind(at, 1.0))
	for i in int(budget.fires):
		steps.append(effects.fire.bind(at, 1.0, 1.0))
	for i in int(budget.tracers):
		var to := view * Vector3(0.0, 0.0, -80.0)
		steps.append(effects.tracer.bind(view * Vector3(0.3, -0.2, -1.0), to))
	for i in int(budget.cases):
		var case := CASES[i % CASES.size()]
		steps.append(effects.throw_test_case.bind(case, at, Vector3.UP))
	return steps
