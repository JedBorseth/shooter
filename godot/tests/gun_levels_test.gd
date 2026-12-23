extends SceneTree
## How loud every gun is against the others, measured from its recordings and
## the levels its view scene plays them at: up close (`snap`, `body` and
## `tail_open`), and from down the range (`mid`, `far`). Each gun must sit where `LADDER` puts
## it in all three, so no gun is loud at one distance and faint at the next, and
## the M40 must be the loudest at every range. A gun that is off prints the
## levels to set: the near layers are snap_db, body_db, tail_db and mech_db together.
##
##   godot --headless --path godot --script res://tests/gun_levels_test.gd

## Decibels over the M4, from Black Ops 3 (docs/audio.md, "How loud each gun is").
const LADDER := {
	"m40": 8.0,
	"m870": 6.0,
	"sg12": 5.5,
	"rl4": 5.0,
	"dm7": 5.0,
	"lsw6": 2.0,
	"m1911": 3.0,
	"bp9": 2.0,
	"br3": 1.5,
	"ak47": 1.0,
	"kr12": 1.0,
	"m4": 0.0,
	"pdw9": -1.0,
	"cq10": -1.0,
}
const SLACK := 0.8
const SOUNDS := "res://assets/audio/weapons/%s/%s_%d.%s"
## The view scenes named for something other than their gun.
const VIEWS := {"m1911": "pistol"}
## Seconds of each recording that count: the shot and the start of its echo.
const LENGTH := 0.5
const TAKES := 8

var _failures := 0


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var levels := {}
	for gun: String in LADDER:
		levels[gun] = _levels(gun)
	print("%-6s %6s %6s %6s   dB over the M4 (ladder)" % ["gun", "near", "mid", "far"])
	for gun: String in LADDER:
		var over: Vector3 = levels[gun] - levels["m4"]
		print("%-6s %6.1f %6.1f %6.1f   (%+.1f)" % [gun, over.x, over.y, over.z, LADDER[gun]])
		var off: Vector3 = Vector3.ONE * float(LADDER[gun]) - over
		_check(
			off.abs()[off.abs().max_axis_index()] <= SLACK,
			(
				"%s sits on the ladder (change the near layers by %+.1f, mid_db %+.1f, far_db %+.1f)"
				% [gun, off.x, off.y, off.z]
			)
		)
		if gun != "m40":
			var lead: Vector3 = levels["m40"] - levels[gun]
			_check(lead[lead.min_axis_index()] > 1.0, "the M40 is louder than the %s" % gun)
	quit(1 if _failures > 0 else 0)


## The gun's loudness (dB) up close, from the `mid` recordings, and the `far`.
func _levels(gun: String) -> Vector3:
	var view: Node = load("res://scenes/weapons/%s_view.tscn" % VIEWS.get(gun, gun)).instantiate()
	var volume: float = view.get("fire_volume_db")
	var lender: String = view.get("sound_from")
	# Up close a gun plays one gun's layers together: its own, or its lender's.
	var shot := gun if not _takes([gun], "snap").is_empty() else lender
	var snaps := _takes([shot], "snap")
	var bodies := _takes([shot], "body")
	var tails := _takes([shot], "tail_open")
	if tails.is_empty():
		tails = _takes([shot], "tail")
	var near := 0.0
	for i in mini(snaps.size(), tails.size()):
		var close := _samples(snaps[i], volume + float(view.get("snap_db")))
		var tail := _samples(tails[i], volume + float(view.get("tail_db")))
		for j in close.size():
			close[j] += tail[j]
		if i < bodies.size():
			var body := _samples(bodies[i], volume + float(view.get("body_db")))
			for j in close.size():
				close[j] += body[j]
		near += _power(close) / mini(snaps.size(), tails.size())
	var out := Vector3(linear_to_db(near) / 2.0, 0, 0)
	for layer: Array in [[1, "mid"], [2, "far"]]:
		var takes := _takes([gun, lender], layer[1])
		var sum := 0.0
		for take: AudioStream in takes:
			sum += _power(_samples(take, volume + float(view.get("%s_db" % layer[1]))))
		out[layer[0]] = linear_to_db(sum / maxi(takes.size(), 1)) / 2.0
	view.free()
	return out


## The first `TAKES` recordings of a layer, from the first gun that has any.
func _takes(guns: Array, layer: String) -> Array[AudioStream]:
	var out: Array[AudioStream] = []
	for gun: String in guns:
		for i in range(1, TAKES + 1):
			for kind: String in ["wav", "ogg"]:
				var path := SOUNDS % [gun, layer, i, kind]
				if ResourceLoader.exists(path):
					out.append(load(path))
		if not out.is_empty():
			break
	return out


func _samples(stream: AudioStream, level: float) -> PackedVector2Array:
	var playback := stream.instantiate_playback()
	playback.start()
	var frames := int(AudioServer.get_mix_rate() * LENGTH)
	var out := playback.mix_audio(1.0, frames)
	out.resize(frames)
	var gain := db_to_linear(level)
	for i in frames:
		out[i] *= gain
	return out


## Mean power as the ear weighs it: BS.1770's high shelf (4 dB over 1.5 kHz).
func _power(samples: PackedVector2Array) -> float:
	var w := TAU * 1500.0 / AudioServer.get_mix_rate()
	var a := pow(10.0, 4.0 / 40.0)
	var c := cos(w)
	var s := 2.0 * sqrt(a) * sin(w) / (2.0 * 0.7071)
	var a0 := (a + 1.0) - (a - 1.0) * c + s
	var b0 := a * ((a + 1.0) + (a - 1.0) * c + s) / a0
	var b1 := -2.0 * a * ((a - 1.0) + (a + 1.0) * c) / a0
	var b2 := a * ((a + 1.0) + (a - 1.0) * c - s) / a0
	var a1 := 2.0 * ((a - 1.0) - (a + 1.0) * c) / a0
	var a2 := ((a + 1.0) - (a - 1.0) * c - s) / a0
	var one := Vector2.ZERO
	var two := Vector2.ZERO
	var sum := 0.0
	for x in samples:
		var y := x * b0 + one
		one = x * b1 - y * a1 + two
		two = x * b2 - y * a2
		sum += y.length_squared()
	return sum / samples.size()


func _check(condition: bool, label: String) -> void:
	print("%s %s" % ["PASS" if condition else "FAIL", label])
	if not condition:
		_failures += 1
