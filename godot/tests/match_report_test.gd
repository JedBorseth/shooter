extends SceneTree
## Headless test of the after-action report's words and figures
## (`net/match_report.gd`): who is lined up and with what title, and the
## tables of each mode; and of the list of maps (`maps.gd`) the menus, the
## loading screen, and the servers read.
## godot --headless --path godot --script res://tests/match_report_test.gd

const MatchReport := preload("res://scripts/net/match_report.gd")
const Maps := preload("res://scripts/maps.gd")

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	_check_titles()
	_check_build()
	_check_tables()
	_check_maps()
	print("Match report test: %d failure(s)" % _failures)
	quit(1 if _failures > 0 else 0)


func _player(id: int, team: int, changes := {}) -> Dictionary:
	var player := {
		"id": id,
		"name": "P%d" % id,
		"me": id == 1,
		"team": team,
		"score": 1000 - id * 100,
		"kills": 10,
		"deaths": 5,
		"damage": 1000,
		"best_streak": 2,
		"shots": 100,
		"hits": 20,
		"headshots": 0,
		"captures": 0,
		"defends": 0,
		"defuses": 0,
		"hill_seconds": 0,
	}
	return player.merged(changes, true)


func _info(changes := {}) -> Dictionary:
	var info := {
		"mode": "hardpoint",
		"mode_name": "Hardpoint",
		"my_team": 0,
		"winner": 0,
		"scores": PackedInt32Array([250, 180]),
	}
	return info.merged(changes, true)


func _check_titles() -> void:
	var alike := [_player(1, 0), _player(2, 0), _player(3, 0), _player(4, 0)]
	var titles: Array = MatchReport.titles_for(alike)
	_check(titles == ["MVP", "2ND", "3RD", "4TH"], "nobody leads, so places: %s" % [titles])
	var led := [
		_player(1, 0, {"kills": 30, "damage": 4000}),
		_player(2, 0, {"kills": 12, "hill_seconds": 90}),
		_player(3, 0, {"damage": 3000, "best_streak": 9}),
		_player(4, 0, {"kills": 29}),
	]
	titles = MatchReport.titles_for(led)
	_check(
		titles == ["MVP", "MOST ON OBJECTIVE", "BEST STREAK", "4TH"],
		"a title goes to who truly leads, the MVP counted: %s" % [titles]
	)
	_check(MatchReport.titles_for([]).is_empty(), "nobody, no titles")


func _check_build() -> void:
	var roster := [_player(5, 1), _player(3, 0), _player(1, 0), _player(6, 1), _player(2, 0)]
	var gun := func(id: int) -> String: return "ak47" if id == 1 else "mp5"
	var won: Dictionary = MatchReport.build(_info(), roster, gun)
	_check(won.title == "VICTORY" and won.ours == 250 and won.theirs == 180, "a win reads so")
	_check(_ids(won) == [1, 2, 3], "the winners are lined up, best first: %s" % [_ids(won)])
	_check(won.best[0].weapon == "ak47" and won.best[0].me, "with the gun each holds")
	var lost: Dictionary = MatchReport.build(_info({"winner": 1}), roster, gun)
	_check(lost.title == "DEFEAT" and _ids(lost) == [5, 6], "after a loss, theirs are")
	_check(not lost.best_ours, "in their colour")
	var draw: Dictionary = MatchReport.build(_info({"winner": -1}), roster, gun)
	_check(draw.title == "DRAW" and _ids(draw) == [1, 2, 3], "after a draw, our own")


func _ids(report: Dictionary) -> Array:
	return report.best.map(func(b: Dictionary) -> int: return b.id)


func _check_tables() -> void:
	_check(MatchReport.ratio(7, 0) == "7.00", "no deaths: the kills themselves")
	_check(MatchReport.ratio(7, 4) == "1.75", "K/D to two places")
	for mode: String in ["hardpoint", "dom", "snd", "tdm"]:
		var roster := [_player(1, 0, {"hill_seconds": 75, "shots": 0}), _player(2, 1)]
		var table: Dictionary = MatchReport.table(_info({"mode": mode}), roster, 0)
		_check(table.rows.size() == 1, "%s: one side a table" % mode)
		var cells: Array = table.rows[0].cells
		_check(cells.size() == table.headings.size(), "%s: a figure for each heading" % mode)
		_check(cells.back() == "—", "%s: no shots, no accuracy" % mode)
		if mode == "hardpoint":
			_check(cells[table.headings.find("Hill")] == "1:15", "hill time in minutes")


func _check_maps() -> void:
	for id: String in Maps.ROTATION + [Maps.DEFAULT]:
		_check(Maps.MAPS.has(id), "%s, a played map, is on the list" % id)
	for id: String in Maps.MAPS:
		_check(ResourceLoader.exists(Maps.scene(id)), "%s has its scene" % id)
		_check(Maps.picture(id) != null, "%s has a picture" % id)
		_check(Maps.plan(id) != null, "%s has a plan" % id)
		_check(Maps.find(id) == id and Maps.find(id.to_upper()) == id, "%s is found by id" % id)
		_check(Maps.find(Maps.server_name(id)) == id, "and by what its server answers")
		var data: Dictionary = Maps.plan_data(id)
		_check(Maps.on_plan(id, data.centre) == Vector2(0.5, 0.5), "its centre is the plan's")
	for id: String in Maps.ROTATION:
		var played: Dictionary = Maps.plan_data(id)
		for key: String in ["hills", "flags", "sites", "spawns"]:
			_check(not Array(played.get(key, [])).is_empty(), "%s's plan has %s" % [id, key])
	_check(Maps.find("nowhere") == "" and Maps.scene("nowhere") == "", "no such map is no map")


func _check(ok: bool, what: String) -> void:
	print(("PASS " if ok else "FAIL ") + what)
	if not ok:
		_failures += 1
