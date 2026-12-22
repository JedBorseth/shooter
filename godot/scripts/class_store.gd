class_name ClassStore
extends RefCounted
## The player's classes, saved in `user://classes.cfg`: five custom classes
## (Black Ops 2's five slots) and which class to spawn with. A custom slot
## starts as a copy of the default class in the same place, as in Call of
## Duty. Classes are dictionaries in `NetClient`'s class shape (see
## `rust/game/src/net/class_dict.rs`) with a `name`.
##
## The server checks every class it is sent; this only keeps what the
## player made between sessions.

const ClassRules := preload("res://scripts/net/class_rules.gd")
const PATH := "user://classes.cfg"
const HEADLESS_PATH := "user://headless_classes.cfg"
const CUSTOM_SLOTS := 5
## Longest class name.
const NAME_CHARS := 20

## Tests and captures point the store at a scratch file with
## `use_file`, so they never touch the player's. Kept as engine metadata,
## which a reloaded script does not reset.
const PATH_META := &"class_store_path"

static var _custom: Array[Dictionary] = []
static var _selected := "default:0"
static var _loaded := false


## The custom classes, loading them on first use.
static func custom() -> Array[Dictionary]:
	_load()
	return _custom


## Every class to choose from: the custom ones, then the defaults. Each is a
## copy with `id` ("custom:2", "default:0") and `name`.
static func all() -> Array[Dictionary]:
	_load()
	var out: Array[Dictionary] = []
	for i in _custom.size():
		var entry := _custom[i].duplicate(true)
		entry["id"] = "custom:%d" % i
		out.append(entry)
	var defaults := NetClient.default_classes()
	for i in defaults.size():
		var entry: Dictionary = defaults[i].duplicate(true)
		entry["id"] = "default:%d" % i
		out.append(entry)
	return out


## The class with this id, or the first default if there is none.
static func by_id(id: String) -> Dictionary:
	for entry in all():
		if entry.id == id:
			return entry
	var first: Dictionary = NetClient.default_classes()[0].duplicate(true)
	first["id"] = "default:0"
	return first


static func selected_id() -> String:
	_load()
	return _selected


## The class to spawn with.
static func selected() -> Dictionary:
	return by_id(selected_id())


static func select(id: String) -> void:
	_load()
	_selected = id
	save()


## Stores a custom class (its name cut to `NAME_CHARS`).
static func set_custom(slot: int, value: Dictionary) -> void:
	_load()
	if slot < 0 or slot >= _custom.size():
		return
	var entry := _clean(value)
	var name := String(value.get("name", "")).strip_edges().left(NAME_CHARS)
	entry["name"] = name if name != "" else "Custom %d" % (slot + 1)
	_custom[slot] = entry
	save()


static func use_file(file: String) -> void:
	Engine.set_meta(PATH_META, file)
	reload()


## Goes back to the player's own file, after `use_file`.
static func use_default_file() -> void:
	Engine.remove_meta(PATH_META)
	reload()


## The file in use: the one `use_file` set, or the player's. Headless runs
## (tests, dedicated servers) default to a file of their own, so a test
## that plays a match never adds to a player's.
static func path() -> String:
	var fallback := PATH if DisplayServer.get_name() != "headless" else HEADLESS_PATH
	return String(Engine.get_meta(PATH_META, fallback))


static func save() -> void:
	var config := ConfigFile.new()
	for i in _custom.size():
		config.set_value("custom", str(i), _custom[i])
	config.set_value("class", "selected", _selected)
	var err := config.save(path())
	if err != OK:
		push_warning("Could not save %s (%s)." % [path(), error_string(err)])


## Forgets what was loaded, so the next use reads `path` again (tests).
static func reload() -> void:
	_loaded = false
	_custom.clear()


static func _load() -> void:
	if _loaded:
		return
	_loaded = true
	var config := ConfigFile.new()
	var err := config.load(path())
	var defaults := NetClient.default_classes()
	_custom.clear()
	for i in CUSTOM_SLOTS:
		# `get_value` with a null default errors when the key is missing.
		var stored: Variant = (
			config.get_value("custom", str(i)) if config.has_section_key("custom", str(i)) else null
		)
		var entry: Dictionary
		# A saved class that no longer passes (a weapon was removed, rules
		# changed) goes back to its default.
		var known := without_unknown(stored) if stored is Dictionary else {}
		if not known.is_empty() and String(NetClient.check_class(known).error) == "":
			entry = _clean(known)
			var name := String(known.get("name", "")).left(NAME_CHARS)
			entry["name"] = name if name != "" else "Custom %d" % (i + 1)
		else:
			entry = _clean(defaults[i % defaults.size()])
			entry["name"] = "Custom %d" % (i + 1)
		_custom.append(entry)
	_selected = String(config.get_value("class", "selected", "default:0")) if err == OK else ""
	if not _valid_id(_selected):
		_selected = "default:0"


## A saved class without what the game no longer offers (ranked play's
## restricted list, or items since cut), so a class from an older build keeps
## the rest of its loadout: attachments, perks, and wildcards come off, and a
## sidearm or tactical becomes the first one offered. A primary that is gone
## stays, and the class fails its check.
static func without_unknown(stored: Dictionary) -> Dictionary:
	var out := stored.duplicate(true)
	var items := NetClient.class_items()
	for field: String in ["perks", "wildcards"]:
		if not out.has(field):
			continue
		var known := (items[field] as Array).map(func(item: Dictionary) -> String: return item.key)
		out[field] = Array(out[field]).filter(func(key: Variant) -> bool: return key in known)
	var rules := ClassRules.new(items)
	if out.has("secondary") and not _offers(items.secondaries, out.secondary):
		out = rules.with_secondary(out, String(items.secondaries[0].key))
	for slot: String in ["primary", "secondary"]:
		var fitted := slot + "_attachments"
		if out.has(slot) and out.has(fitted):
			out[fitted] = rules.offered(String(out[slot]), Array(out[fitted]))
	if out.has("tactical") and not _offers(items.tacticals, out.tactical):
		out["tactical"] = String(items.tacticals[0].key)
	return out


static func _offers(list: Array, key: Variant) -> bool:
	return list.any(func(item: Dictionary) -> bool: return item.key == String(key))


static func _valid_id(id: String) -> bool:
	var kind := id.get_slice(":", 0)
	var index := int(id.get_slice(":", 1))
	if kind == "custom":
		return index >= 0 and index < CUSTOM_SLOTS
	if kind == "default":
		return index >= 0 and index < NetClient.default_classes().size()
	return false


## Only the class's own keys, with arrays copied.
static func _clean(value: Dictionary) -> Dictionary:
	var out := {}
	for key: String in [
		"primary",
		"primary_attachments",
		"secondary",
		"secondary_attachments",
		"lethals",
		"tactical",
		"tacticals",
		"perks",
		"wildcards",
	]:
		var item: Variant = value.get(key)
		if item == null:
			continue
		if item is PackedStringArray:
			item = Array(item)
		elif item is Array:
			item = (item as Array).duplicate()
		out[key] = item
	return out
