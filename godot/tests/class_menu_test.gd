extends SceneTree
## Headless Create-a-Class test: the saved classes (`class_store.gd`) and the
## menu's editor (`net/class_menu.gd`). Custom slots start as copies of the
## defaults, a chosen class survives a restart, the editor greys out choices
## that break Pick 10's rules, and a saved class is valid.
## godot --headless --path godot --script res://tests/class_menu_test.gd

const ClassMenu := preload("res://scripts/net/class_menu.gd")

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_failures += 1


func _run() -> void:
	ClassStore.use_file("user://class_menu_test.cfg")
	var file := ProjectSettings.globalize_path(ClassStore.path())
	DirAccess.remove_absolute(file)
	ClassStore.reload()
	_check_store()
	_check_old_file()
	DirAccess.remove_absolute(file)
	ClassStore.reload()
	await _check_unlocked()
	await _check_editor()
	DirAccess.remove_absolute(file)
	print("Class menu test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)


func _check_store() -> void:
	var custom := ClassStore.custom()
	_check(custom.size() == 5, "five custom classes, got %d" % custom.size())
	var defaults := NetClient.default_classes()
	_check(custom[1].primary == defaults[1].primary, "a custom slot starts as its default")
	_check(custom[0].name == "Custom 1", "named Custom 1, got %s" % custom[0].name)
	_check(ClassStore.selected_id() == "default:0", "a new player spawns with the first default")
	for entry in ClassStore.all():
		_check(String(NetClient.check_class(entry).error) == "", "%s is a valid class" % entry.name)
	ClassStore.select("custom:3")
	ClassStore.reload()
	_check(ClassStore.selected_id() == "custom:3", "the chosen class survives a restart")
	_check(ClassStore.by_id("custom:3").name == "Custom 4", "and is the right one")


## A file an older build saved, with scorestreaks and perks that are gone:
## each class keeps what is still offered (what ranked play restricts comes
## off), and one that cannot stand falls back to
## its default.
func _check_old_file() -> void:
	var rush := {
		"name": "Rush",
		"primary": "pdw9",
		"primary_attachments": ["suppressor", "an attachment that never was"],
		"secondary": "rl4",
		"secondary_attachments": [],
		"lethals": 1,
		"tactical": "flash",
		"tacticals": 1,
		"perks": ["ghost", "fast_hands", "scavenger"],
		"wildcards": ["overkill"],
	}
	var broken := rush.duplicate(true)
	broken.primary = "a gun that never was"
	var restricted := rush.duplicate(true)
	restricted.primary = "lsw6"
	var config := ConfigFile.new()
	config.set_value("custom", "0", rush)
	config.set_value("custom", "1", broken)
	config.set_value("custom", "2", "not a class")
	config.set_value("custom", "3", restricted)
	config.set_value("streaks", "chosen", ["uav", "counter_uav", "care_package"])
	config.set_value("class", "selected", "custom:0")
	_check(config.save(ClassStore.path()) == OK, "an older build's file is written")
	ClassStore.reload()
	var loaded := ClassStore.selected()
	_check(loaded.name == "Rush" and loaded.primary == "pdw9", "an older class loads: %s" % loaded)
	_check(
		(
			Array(loaded.primary_attachments) == ["suppressor"]
			and Array(loaded.perks) == ["fast_hands"]
		),
		"without the perks that are gone, got %s" % [loaded.perks]
	)
	_check(
		String(loaded.secondary) in ["bp9", "m1911"] and loaded.tactical == "smoke",
		"a restricted sidearm and tactical swap out, got %s" % loaded
	)
	var defaults := NetClient.default_classes()
	for slot in [1, 2, 3]:
		_check(
			ClassStore.custom()[slot].primary == defaults[slot].primary,
			"a class that cannot stand goes back to its default (slot %d)" % slot
		)
	for entry in ClassStore.all():
		_check(String(NetClient.check_class(entry).error) == "", "%s is a valid class" % entry.name)


## A new player has everything: no item waits for a level or kills.
func _check_unlocked() -> void:
	var menu: VBoxContainer = ClassMenu.new()
	root.add_child(menu)
	await process_frame
	var custom := _chip(menu, "Custom 1")
	_check(custom != null and not custom.disabled, "a new player's custom classes are open")
	menu.call("_open_editor", "custom:0")
	await process_frame
	_check(menu.editing(), "and can be edited")
	for weapon in ["M4A1", "AK-47", "PDW-9", "M40"]:
		var chip := _chip(menu, weapon)
		_check(chip != null and not chip.disabled, "%s is unlocked from the start" % weapon)
	for restricted in ["LSW-6", "DM-7", "M870", "SG-12", "RL-4", "Flash ×1", "Laser"]:
		_check(_chip(menu, restricted) == null, "%s is not offered" % restricted)
	for restricted in ["Scavenger", "Two Primaries"]:
		_check(_chip(menu, restricted) == null, "%s is not offered" % restricted)
	var dot := _chip(menu, "Red Dot")
	_check(dot != null and not dot.disabled, "so is the red dot")
	menu.close_editor()
	menu.queue_free()
	await process_frame


func _check_editor() -> void:
	var menu: VBoxContainer = ClassMenu.new()
	root.add_child(menu)
	await process_frame
	menu.call("_open_editor", "custom:0")
	await process_frame
	_check(menu.editing(), "the editor opens on a custom class")
	# Custom 1 starts as the Assault default, with a perk of each tier.
	_check(
		Array(_draft(menu).get("perks", [])) == ["lightweight", "fast_hands", "dexterity"],
		"the default's perks come along, got %s" % [_draft(menu).get("perks")]
	)
	for perk in ["Light Load", "Quick Hands", "Climber"]:
		_select(menu, perk)
	_check(Array(_draft(menu).perks).is_empty(), "a chosen perk comes off when picked again")
	_select(menu, "PDW-9")
	_check(_draft(menu).primary == "pdw9", "the primary changes")
	# The grip carries over from the M4A1; the red dot, which the PDW-9 does
	# not take (it has its own sight), comes off.
	_check(
		Array(_draft(menu).primary_attachments) == ["grip"],
		"attachments the new weapon takes carry over, got %s" % [_draft(menu).primary_attachments]
	)
	_select(menu, "Suppressor")
	var third := _chip(menu, "Ext. Mag")
	_check(
		third != null and third.disabled, "a third attachment is greyed out without its wildcard"
	)
	_select(menu, "Third Attachment")
	third = _chip(menu, "Ext. Mag")
	_check(third != null and not third.disabled, "the wildcard opens the third attachment")
	_select(menu, "Ext. Mag")
	_check(
		Array(_draft(menu).primary_attachments).size() == 3,
		"three attachments, got %s" % [_draft(menu).primary_attachments]
	)
	# 1 + 3 attachments + 1 (pistol) + 1 (frag) + 2 (smoke) + 1 (wildcard) = 9.
	_select(menu, "Smoke ×2")
	var cost := int(NetClient.check_class(_draft(menu)).cost)
	_check(cost == 9, "nine points spent, got %d" % cost)
	var extra := _chip(menu, "Extra Lethal")
	_check(extra != null and not extra.disabled, "one point left for a wildcard")
	_select(menu, "Extra Lethal")
	var two := _chip(menu, "Extra Perk 2")
	_check(two != null and two.disabled, "nothing more fits in ten points")
	# Taking the wildcard off drops the third attachment it allowed.
	_select(menu, "Third Attachment")
	_check(
		Array(_draft(menu).primary_attachments).size() == 2,
		"the third attachment goes with its wildcard"
	)
	await _check_perks(menu)
	(menu.get("_name_edit") as LineEdit).text = "Rush"
	# From the items, the first Back returns to the loadout.
	for i in 2:
		menu.close_editor()
		await process_frame
	_check(not menu.editing(), "Back returns to the list")
	var saved: Dictionary = ClassStore.custom()[0]
	_check(saved.name == "Rush" and saved.primary == "pdw9", "the class is saved: %s" % saved)
	_check(String(NetClient.check_class(saved).error) == "", "the saved class is valid")
	menu.call("_open_editor", "custom:1")
	_select(menu, "PDW-9")
	menu.visible = false
	_check(ClassStore.custom()[1].primary == "pdw9", "closing the menu keeps the changes")
	menu.queue_free()
	await process_frame


## Perks: a point each, one per tier, a swap in a full slot, and a second
## with the tier's Extra Perk wildcard. Starts from eight points spent.
func _check_perks(menu: Node) -> void:
	var cost := func() -> int: return int(NetClient.check_class(_draft(menu)).cost)
	_check(cost.call() == 8, "eight points before perks, got %d" % cost.call())
	var light := _chip(menu, "Light Load")
	_check(light != null and light.icon != null, "perks show their icons")
	_select(menu, "Light Load")
	_check(cost.call() == 9, "a perk costs a point")
	_select(menu, "Blast Vest")
	_check(
		Array(_draft(menu).perks) == ["flak_jacket"],
		"another perk of a full tier swaps in, got %s" % [_draft(menu).perks]
	)
	_select(menu, "Extra Perk 1")
	_check(cost.call() == 10, "the wildcard costs a point")
	light = _chip(menu, "Light Load")
	_check(light != null and light.disabled, "no point left for a second perk")
	_select(menu, "Smoke ×1")
	_select(menu, "Light Load")
	_check(
		Array(_draft(menu).perks) == ["flak_jacket", "lightweight"],
		"Extra Perk 1 takes two Perk 1 perks, got %s" % [_draft(menu).perks]
	)
	_check(String(NetClient.check_class(_draft(menu)).error) == "", "and the class is valid")
	_select(menu, "Extra Perk 1")
	_check(
		Array(_draft(menu).perks) == ["flak_jacket"],
		"the second perk goes with its wildcard, got %s" % [_draft(menu).perks]
	)
	await process_frame


func _draft(menu: Node) -> Dictionary:
	return menu.get("_draft")


## The button with this text on screen, or null. In the editor, each slot's
## items show beside the grid one slot at a time, so this opens the slot that
## holds it, as a player would.
func _chip(menu: Node, text: String) -> Button:
	var found := _find(menu, text)
	if found == null and menu.editing():
		for slot: String in ClassMenu.SLOTS:
			menu.call("_pick_slot", slot)
			found = _find(menu, text)
			if found != null:
				break
	return found


func _find(menu: Node, text: String) -> Button:
	for node in menu.find_children("*", "Button", true, false):
		var button := node as Button
		if button.text == text and button.is_visible_in_tree():
			return button
	return null


func _select(menu: Node, text: String) -> void:
	var button := _chip(menu, text)
	_check(button != null and not button.disabled, "%s can be picked" % text)
	if button != null and not button.disabled:
		button.pressed.emit()
