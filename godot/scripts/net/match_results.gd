extends RefCounted
## What the match banner says before and after a match (`match_banner.gd`),
## from `NetClient.match_info`: the countdown's mode and objective, and the
## result (VICTORY on green, DEFEAT on crimson, DRAW on grey), why the match
## ended, and the team strip. `tdm_hud.gd` calls `fill` each frame.
##
## Load it with `preload`; everything here is static.

const TeamColours := preload("res://scripts/ui/team_colours.gd")
const UiTheme := preload("res://scripts/ui/ui_theme.gd")

## What to do in each mode, under the countdown (a "%d" is the score limit).
const OBJECTIVES := {
	"hardpoint": "Hold the hill to score  ·  first to %d",
	"dom": "Capture and hold the flags  ·  most points after two halves",
	"snd": "Plant or defuse the bomb  ·  first to %d rounds",
	"tdm": "Eliminate the enemy team  ·  first to %d kills",
}


## Sets `banner`'s countdown or result for this `phase`. `won` is whether our
## team won.
static func fill(banner: Control, phase: String, info: Dictionary, won: bool) -> void:
	banner.title = ""
	banner.detail = ""
	banner.footnote = ""
	banner.plate = Color.TRANSPARENT
	banner.colour = UiTheme.TEXT
	banner.countdown = 0.0
	banner.slam = phase == "ended"
	match phase:
		"countdown":
			banner.countdown = float(info.seconds_left)
			banner.countdown_mode = String(info.get("mode_name", "Team Deathmatch"))
			banner.countdown_objective = objective(info)
		"ended":
			var draw := int(info.winner) < 0
			banner.title = "DRAW" if draw else ("VICTORY" if won else "DEFEAT")
			banner.detail = reason(info)
			var left := int(ceil(info.seconds_left))
			banner.footnote = "Next match  %d:%02d" % [left / 60, left % 60]
			if not draw:
				banner.plate = UiTheme.VICTORY if won else UiTheme.DEFEAT
				banner.colour = TeamColours.of(won)


## What to do this match, under the countdown.
static func objective(info: Dictionary) -> String:
	var text := String(OBJECTIVES.get(String(info.mode), OBJECTIVES.tdm))
	return text % int(info.score_limit) if text.contains("%d") else text


## Why the match ended, on the plate under the result.
static func reason(info: Dictionary) -> String:
	var scores: PackedInt32Array = info.scores
	if int(info.score_limit) > 0 and scores.size() == 2:
		if maxi(scores[0], scores[1]) >= int(info.score_limit):
			return "Score limit reached"
	return "Time limit reached"


## The team strip after a match: our side left, theirs right, and the goal
## under them.
static func strip(info: Dictionary) -> Dictionary:
	var scores: PackedInt32Array = info.scores
	var mine: int = info.my_team
	if mine < 0 or scores.size() != 2:
		return {}
	var limit := int(info.get("score_limit", 0))
	return {
		"goal":
		(
			""
			if limit <= 0
			else (
				("First to %d rounds" if String(info.get("mode", "")) == "snd" else "First to %d")
				% limit
			)
		),
		"left":
		{"name": "Your team", "score": scores[mine], "team": mine, "colour": TeamColours.ally},
		"right":
		{
			"name": "Enemy",
			"score": scores[1 - mine],
			"team": 1 - mine,
			"colour": TeamColours.enemy,
		},
	}
