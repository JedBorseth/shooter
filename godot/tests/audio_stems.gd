extends RefCounted
## Records what the mixer plays, one WAV per bus, for `audio_bench.gd` and
## `record_match_audio.gd`: each top-level bus after its effects (before its
## fader; `levels` has the faders in dB) and the finished mix on Master.
##
## It uses `AudioEffectCapture` rather than `AudioEffectRecord`: Godot makes a
## bus's effects anew whenever its effect list changes, as the game's own
## mixer does mid-match, and a recording would start again from nothing.

const BUSES: Array[StringName] = [
	&"Master", &"Weapons", &"Effects", &"Footsteps", &"Ambience", &"UI", &"Player", &"Voice"
]

var _captures := {}
var _frames := {}
var _lost := 0


func _init() -> void:
	for bus in BUSES:
		var capture := AudioEffectCapture.new()
		capture.buffer_length = 4.0
		AudioServer.add_bus_effect(AudioServer.get_bus_index(bus), capture)
		_captures[bus] = capture


func start() -> void:
	for bus: StringName in _captures:
		_captures[bus].clear_buffer()
		_frames[bus] = PackedVector2Array()
	_lost = _discarded()
	Engine.get_main_loop().process_frame.connect(_pull)


## Stops and writes `<stem>.<bus>.wav` for every bus.
func save(stem: String) -> void:
	_pull()
	Engine.get_main_loop().process_frame.disconnect(_pull)
	if _discarded() > _lost:
		push_warning("audio stems: %d frames lost in %s" % [_discarded() - _lost, stem])
	for bus: StringName in _frames:
		_write("%s.%s.wav" % [stem, bus], _frames[bus])


## Seconds recorded so far.
func recorded() -> float:
	return _frames[&"Master"].size() / AudioServer.get_mix_rate()


## Each bus's fader, in dB.
func levels() -> Dictionary:
	var out := {}
	for bus: StringName in _captures:
		out[bus] = AudioServer.get_bus_volume_db(AudioServer.get_bus_index(bus))
	return out


func _pull() -> void:
	for bus: StringName in _captures:
		var capture := _captures[bus] as AudioEffectCapture
		_frames[bus].append_array(capture.get_buffer(capture.get_frames_available()))


func _discarded() -> int:
	var total := 0
	for bus: StringName in _captures:
		total += (_captures[bus] as AudioEffectCapture).get_discarded_frames()
	return total


## A stereo 32-bit float WAV, so nothing clips before it is measured.
func _write(path: String, frames: PackedVector2Array) -> void:
	var data := frames.to_byte_array()
	var rate := int(AudioServer.get_mix_rate())
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string("RIFF")
	file.store_32(36 + data.size())
	file.store_string("WAVEfmt ")
	file.store_32(16)
	file.store_16(3)
	file.store_16(2)
	file.store_32(rate)
	file.store_32(rate * 8)
	file.store_16(8)
	file.store_16(32)
	file.store_string("data")
	file.store_32(data.size())
	file.store_buffer(data)
	file.close()
