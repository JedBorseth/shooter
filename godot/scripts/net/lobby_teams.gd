extends Control
## A server lobby's two teams, right of the class list (`match_menu.gd`):
## each side's name and head count in its colour, ours first, then a row per
## player with a tick once they are ready (bots always are), our own name in
## yellow; Switch Team under them. Refreshed twice a second while shown.

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")
const Paint := preload("res://scripts/ui/hud_paint.gd")
const Scoreboard := preload("res://scripts/net/scoreboard.gd")
## The list's width.
const WIDTH := 316.0
const ROW_PITCH := 34.0
## The height a team's rows may take, at most, before they tighten.
const ROWS_HEIGHT := 200.0
const SWITCH_Y := 586.0

var client: NetClient

var _switch: Button
var _wait := 0.0
## Each team: {"team", "ours", "rows": [{"name", "bot", "ready", "me"}]}.
var _teams: Array = []


func _ready() -> void:
	name = "LobbyTeams"
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	size = Vector2(WIDTH, 600)
	_switch = Button.new()
	_switch.name = "SwitchTeam"
	_switch.text = "SWITCH TEAM"
	_switch.position = Vector2(0, SWITCH_Y)
	_switch.size = Vector2(WIDTH, 48)
	_switch.pressed.connect(func() -> void: client.switch_team())
	add_child(_switch)


func _process(delta: float) -> void:
	if not is_visible_in_tree() or client == null or not is_instance_valid(client):
		return
	_wait -= delta
	if _wait > 0.0:
		return
	_wait = 0.5
	refresh()


## Rebuilds both teams from the roster.
func refresh() -> void:
	_teams.clear()
	var mine := int(client.match_info().get("my_team", 0))
	for team in [mine, 1 - mine]:
		var rows := []
		for entry: Dictionary in client.roster():
			if int(entry.team) == team:
				(
					rows
					. append(
						{
							"name": String(entry.name),
							"bot": bool(entry.bot),
							# Bots are always ready (`Scoreboard.ready_count`).
							"ready": bool(entry.bot) or bool(entry.get("ready", false)),
							"me": bool(entry.me),
						}
					)
				)
		_teams.append({"team": team, "ours": team == mine, "rows": rows})
	queue_redraw()


func _draw() -> void:
	# Big teams tighten their rows so both fit over Switch Team.
	var most := 1
	for team: Dictionary in _teams:
		most = maxi(most, (team.rows as Array).size())
	var pitch := clampf(ROWS_HEIGHT / most, 26.0, ROW_PITCH)
	var y := 0.0
	for team: Dictionary in _teams:
		y = _draw_team(team, y, pitch) + 26.0
	Paint.text(
		self,
		Paint.LABEL_LIGHT,
		Scoreboard.ready_count(client.roster()),
		Vector2(0, SWITCH_Y - 14.0),
		19,
		UiTheme.TEXT_DIM
	)


func _draw_team(team: Dictionary, y: float, pitch: float) -> float:
	var ours: bool = team.ours
	var colour := TeamColours.of(ours)
	var rows: Array = team.rows
	Paint.text(
		self, Paint.LABEL, "YOUR TEAM" if ours else "ENEMY", Vector2(0, y + 17.0), 20, colour
	)
	Paint.text_right(
		self, Paint.LABEL, str(rows.size()), Vector2(WIDTH, y + 17.0), 20, UiTheme.TEXT_DIM
	)
	draw_rect(Rect2(0, y + 24.0, WIDTH, 2), colour)
	y += 28.0
	for row: Dictionary in rows:
		draw_rect(Rect2(0, y, WIDTH, pitch - 2.0), UiTheme.PLATE)
		var baseline := y + pitch / 2.0 + 6.0
		var ink := UiTheme.SELF if row.me else (UiTheme.TEXT if row.ready else UiTheme.TEXT_DIM)
		Paint.text(self, Paint.LABEL_LIGHT, row.name, Vector2(12, baseline), 20, ink)
		if row.ready:
			var at := Vector2(WIDTH - 28.0, y + pitch / 2.0 - 7.0)
			draw_polyline(
				PackedVector2Array([at + Vector2(0, 6), at + Vector2(5, 11), at + Vector2(14, 1)]),
				UiTheme.TEXT,
				2.0,
				true
			)
		y += pitch
	return y
