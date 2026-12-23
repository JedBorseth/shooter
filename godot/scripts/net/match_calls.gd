class_name MatchCalls
extends CanvasLayer
## Every call of a match, in one place: hills and flags changing hands, the
## bomb, the lead, match point, the last player alive, the last thirty
## seconds, halftime. The mode views say what happens in their mode (`say`);
## the calls any mode has are worked out here from the client's match state.
## One call shows at a time, under the match bar (`match_splash.gd`): a more
## important one cuts in, others wait their turn, and one that waited too long
## is dropped rather than shown late.
##
## Sound listens here. Each signal fires once, as its moment reaches the
## screen, so a cue lands on the picture:
##
##     var calls := get_tree().get_first_node_in_group(&"match_calls") as MatchCalls
##     calls.called.connect(func(event, side): ...)

## A call came up. `event` is a key of `CALLS`; `side` is "ours", "theirs", or
## "" for news with no side.
signal called(event: StringName, side: String)
## The match intro began (once per match, in the countdown before it).
signal intro_started
## A countdown number landed, before a match or a round: 5, 4, 3, 2, 1.
signal counted(second: int)
## The countdown ended and the weapons are free.
signal released
## The match ended: "victory", "defeat", or "draw", with the word on screen.
signal concluded(result: StringName)
## The after-action report (the line-up and the scoreboard) opened.
signal report_opened

const Splash := preload("res://scripts/net/match_splash.gd")
const GROUP := &"match_calls"

## Every call: how important it is and how long it holds, in seconds.
const CALLS := {
	&"hill_captured": [3, 2.2],
	&"hill_lost": [3, 2.2],
	&"hill_taken": [3, 2.2],
	&"hill_contested": [1, 1.4],
	&"hill_open": [4, 2.4],
	&"hill_new": [4, 2.6],
	&"hill_moving": [4, 2.4],
	&"flag_captured": [3, 2.2],
	&"flag_taken": [3, 2.2],
	&"flag_lost": [3, 2.2],
	&"flag_neutral": [2, 1.8],
	&"bomb_planted": [6, 2.8],
	&"bomb_defused": [6, 2.6],
	&"bomb_dropped": [3, 2.2],
	&"bomb_recovered": [3, 2.2],
	&"bomb_yours": [5, 2.4],
	&"lead_taken": [2, 2.2],
	&"lead_lost": [2, 2.2],
	&"closing": [5, 2.6],
	&"match_point": [7, 2.8],
	&"last_alive": [6, 2.8],
	&"last_enemy": [5, 2.2],
	&"final_seconds": [7, 2.8],
	&"halftime": [8, 2.8],
}
## A call shows at least this long before an equal one takes its place, and
## waits at most this long for its turn.
const LEAST := 0.9
const PATIENCE := 3.0
const WAITING := 3
## The lead is called once it has stood this long since the last lead call, so
## two sides trading points do not talk over the fight.
const LEAD_GAP := 12.0
## Seconds left when the end is called.
const FINAL := 30.0
## Points short of the limit when the end of the match is in sight.
const CLOSING := {"hardpoint": 25, "tdm": 10}

var client: NetClient
var player: FpsPlayer
## The calls made so far, oldest first: [event, side, word] (tests).
var made: Array = []

var _splash: Control
var _showing := &""
var _showing_about := ""
var _shown_for := 0.0
var _waiting: Array[Dictionary] = []
var _clock := 0.0
# What was last seen, for the calls worked out here.
var _phase := ""
var _period := ""
var _left := INF
var _led := 0
var _lead_at := -INF
var _closed := [false, false]
var _round := -1
var _alive := [99, 99]
## The countdown number showing, 0 for none.
var _number := 0


func _init() -> void:
	layer = 5
	add_to_group(GROUP)


func _ready() -> void:
	_splash = Splash.new()
	_splash.name = "Splash"
	add_child(_splash)


func _process(delta: float) -> void:
	if client == null or not is_instance_valid(client) or not client.is_joined():
		return
	visible = not client.in_killcam()
	var info := client.match_info()
	var alive := player == null or not is_instance_valid(player) or player.is_alive()
	follow(delta, info, client.round_info() if info.mode == "snd" else {}, alive)


## The calls for this tree's match, or null outside one.
static func of(node: Node) -> MatchCalls:
	return node.get_tree().get_first_node_in_group(GROUP) as MatchCalls


## Makes `event`'s call: `word` large ("HILL CAPTURED"), `detail` small under
## it, in `side`'s colour ("ours", "theirs", or ""). `mark` is a badge beside
## it, as `ui/objective_marks.gd` draws one: {"letter"} or {"glyph"}.
func say(event: StringName, word: String, detail := "", side := "", mark := {}) -> void:
	var rule: Array = CALLS[event]
	var entry := {
		"event": event,
		"word": word,
		"detail": detail,
		"side": side,
		"mark": mark,
		"rank": rule[0],
		"seconds": rule[1],
		"at": _clock,
	}
	# News about the same thing replaces the old: the hill cannot be both.
	var about := _about(event, mark)
	_waiting = _waiting.filter(
		func(e: Dictionary) -> bool: return e.about != about or e.rank > entry.rank
	)
	entry.about = about
	var newer: bool = about == _showing_about and entry.rank >= CALLS.get(_showing, [0])[0]
	if _showing == &"" or newer or entry.rank > CALLS[_showing][0]:
		_show(entry)
		return
	_waiting.append(entry)
	_waiting.sort_custom(
		func(a: Dictionary, b: Dictionary) -> bool:
			return a.rank > b.rank if a.rank != b.rank else a.at < b.at
	)
	if _waiting.size() > WAITING:
		_waiting.pop_back()


## What a call is about: a later one about it makes an earlier one old news.
static func _about(event: StringName, mark: Dictionary) -> String:
	return String(event).get_slice("_", 0) + String(mark.get("letter", ""))


## Drops everything waiting and showing.
func clear() -> void:
	_waiting.clear()
	_showing = &""
	if _splash != null:
		_splash.clear()


## Steps the queue and works out the shared calls from the match (`info`), the
## round (Search and Destroy's, else empty), and whether we are alive.
func follow(delta: float, info: Dictionary, round: Dictionary, me_alive: bool) -> void:
	_clock += delta
	_step(delta)
	_follow_count(info, round)
	var phase := String(info.phase)
	if phase != _phase:
		if phase == "ended" and _phase == "playing":
			var winner := int(info.winner)
			var won := &"victory" if winner == int(info.my_team) else &"defeat"
			concluded.emit(&"draw" if winner < 0 else won)
		_phase = phase
		if phase != "playing":
			clear()
			_forget()
	if phase != "playing" or int(info.my_team) < 0:
		return
	if String(info.mode) == "snd":
		_follow_round(info, round, me_alive)
		return
	_follow_period(info)
	_follow_clock(info)
	_follow_score(info)


## The countdown's numbers and its end, for a match and for a round.
func _follow_count(info: Dictionary, round: Dictionary) -> void:
	var left := 0.0
	var playing := String(info.phase) == "playing"
	if String(info.phase) == "countdown":
		left = float(info.seconds_left)
	elif playing and String(round.get("phase", "")) == "freeze":
		left = float(round.seconds_left)
	var number := ceili(left)
	if number == _number:
		return
	if number > 0 and number <= 5:
		counted.emit(number)
	elif number == 0 and _number > 0 and playing:
		released.emit()
	_number = number


func _forget() -> void:
	_period = ""
	_left = INF
	_led = 0
	_lead_at = -INF
	_closed = [false, false]
	_round = -1
	_alive = [99, 99]


func _step(delta: float) -> void:
	if _showing != &"":
		_shown_for += delta
		var rule: Array = CALLS[_showing]
		var next_waits := not _waiting.is_empty() and _shown_for >= maxf(LEAST, rule[1] * 0.6)
		if _shown_for < float(rule[1]) and not next_waits:
			return
		_showing = &""
	while not _waiting.is_empty():
		var next: Dictionary = _waiting.pop_front()
		if _clock - float(next.at) <= PATIENCE:
			_show(next)
			return


func _show(entry: Dictionary) -> void:
	_showing = entry.event
	_showing_about = entry.about
	_shown_for = 0.0
	made.append([entry.event, entry.side, entry.word])
	if _splash != null:
		_splash.show_call(entry)
	called.emit(entry.event, entry.side)


# --- Calls any mode makes ----------------------------------------------------------


func _follow_period(info: Dictionary) -> void:
	var period := String(info.get("period", "regulation"))
	if _period != "" and period != _period and period == "second_half":
		say(&"halftime", "HALFTIME", "Switching sides")
		_left = INF
	_period = period


func _follow_clock(info: Dictionary) -> void:
	var left := float(info.seconds_left)
	if _left > FINAL and _left != INF and left <= FINAL:
		var first_half := int(info.get("half", 0)) == 1
		say(
			&"final_seconds",
			"30 SECONDS",
			"to halftime" if first_half else standing(info),
			"" if first_half else _side(_ahead(info))
		)
	_left = left


func _follow_score(info: Dictionary) -> void:
	var ahead := signi(_ahead(info))
	if ahead != 0 and ahead != _led and _clock - _lead_at >= LEAD_GAP:
		# The first points of a match are no lead worth calling on their own.
		if _led != 0:
			say(
				&"lead_taken" if ahead > 0 else &"lead_lost",
				"LEAD TAKEN" if ahead > 0 else "LEAD LOST",
				standing(info),
				_side(ahead)
			)
			_lead_at = _clock
		_led = ahead
	var limit := int(info.get("score_limit", 0))
	var near := int(CLOSING.get(String(info.mode), 0))
	if limit <= near * 2 or near == 0:
		return
	var scores: PackedInt32Array = info.scores
	for i in 2:
		var team := int(info.my_team) if i == 0 else 1 - int(info.my_team)
		var short := limit - scores[team]
		if short > near or short <= 0 or _closed[i]:
			continue
		_closed[i] = true
		say(
			&"closing",
			"%d TO WIN" % short if i == 0 else "ENEMY %d FROM WINNING" % short,
			standing(info),
			"ours" if i == 0 else "theirs"
		)


func _follow_round(info: Dictionary, round: Dictionary, me_alive: bool) -> void:
	var mine := int(info.my_team)
	var number := int(round.get("number", 0))
	var phase := String(round.get("phase", ""))
	if phase == "freeze" and number != _round:
		_round = number
		_alive = [99, 99]
		var limit := int(info.get("score_limit", 0))
		var scores: PackedInt32Array = info.scores
		var ours := scores[mine] == limit - 1
		var theirs := scores[1 - mine] == limit - 1
		if limit > 1 and (ours or theirs):
			var both := ours and theirs
			say(
				&"match_point",
				"MATCH POINT",
				"Winner takes it" if both else ("One round to win" if ours else "Win or go home"),
				"" if both else ("ours" if ours else "theirs")
			)
	if phase != "live":
		return
	var alive: Array = [int(info.alive[mine]), int(info.alive[1 - mine])]
	if alive[0] == 1 and int(_alive[0]) > 1 and me_alive and int(info.players[mine]) > 1:
		say(&"last_alive", "LAST ALIVE", "1 on %d" % alive[1], "ours")
	elif alive[1] == 1 and int(_alive[1]) > 1 and int(info.players[1 - mine]) > 1:
		say(&"last_enemy", "ONE ENEMY LEFT", "", "ours")
	_alive = alive


## How far ahead our side is (behind, below 0).
static func _ahead(info: Dictionary) -> int:
	var scores: PackedInt32Array = info.scores
	var mine := int(info.my_team)
	return scores[mine] - scores[1 - mine] if scores.size() == 2 and mine >= 0 else 0


static func _side(ahead: int) -> String:
	return "" if ahead == 0 else ("ours" if ahead > 0 else "theirs")


## The score in words: "Ahead by 12", "Behind by 3", "All level".
static func standing(info: Dictionary) -> String:
	var ahead := _ahead(info)
	if ahead == 0:
		return "All level"
	return ("Ahead by %d" if ahead > 0 else "Behind by %d") % absi(ahead)
