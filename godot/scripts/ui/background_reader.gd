extends RefCounted
## Reads files in the background for a menu's 3D set, so the page never waits
## for a model. `ask` for some, `poll` each frame until it is true, then use
## them: they are held until `done`. Godot keeps what it read, and leaks a
## little, for a request nobody collects, so whoever asked calls `done` when
## it leaves the tree too.
##
## Without a display it reads on the spot: the headless renderer hands out
## material and mesh ids with no lock (Godot 4.7, `servers/rendering/dummy`), so
## two threads making them at once now and then lose one, which a test counts
## as a leak.

var _asked: PackedStringArray = []
var _held: Array[Resource] = []


func ask(paths: PackedStringArray) -> void:
	for path in paths:
		if path in _asked or not ResourceLoader.exists(path):
			continue
		if DisplayServer.get_name() == "headless":
			_held.append(load(path))
			continue
		if ResourceLoader.load_threaded_request(path) == OK:
			_asked.append(path)


## Whether anything is asked for and not yet `done`.
func busy() -> bool:
	return not _asked.is_empty() or not _held.is_empty()


## Collects what is read; true once everything asked for is.
func poll() -> bool:
	for path in _asked.duplicate():
		if ResourceLoader.load_threaded_get_status(path) != ResourceLoader.THREAD_LOAD_IN_PROGRESS:
			_collect(path)
	return _asked.is_empty()


## Lets go of everything, waiting for what is still being read.
func done() -> void:
	for path in _asked.duplicate():
		_collect(path)
	_held.clear()


func _collect(path: String) -> void:
	_asked.remove_at(_asked.find(path))
	var read := ResourceLoader.load_threaded_get(path)
	if read != null:
		_held.append(read)
