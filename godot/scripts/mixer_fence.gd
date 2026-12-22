class_name MixerFence
extends RefCounted
## Keeps the engine from freeing what the audio mixer is still reading, without
## making the game wait for ordinary mixes.
##
## Godot 4.7 replaces a playing sound's bus and volumes while it mixes, and
## frees the old ones at the end of the next frame without asking whether the
## mixing thread is done with them (godotengine/godot#124217). A mixing thread
## held up that long reads freed memory, and the game dies in
## `AudioServer::_mix_step`.
##
## Every audio driver mixes with the audio server's lock held. So each frame,
## just before the engine's own cleanup, asks a thread to take that lock once,
## and first waits for the last frame's turn to be over. What a frame replaced
## is freed one frame later, after that wait: by then every mix that could have
## seen it has ended. The game only waits when a mix takes longer than a frame.
##
## Run by the Rust library (`audio::fence_mixer`). Remove it when the engine
## waits by itself.

var _thread := Thread.new()
var _asked := Semaphore.new()
var _passed := Semaphore.new()
var _waiting := false
var _stopping := false


func _init() -> void:
	_thread.start(_run)


## Once a frame, after the game's sounds changed and before the engine's
## cleanup.
func frame() -> void:
	if _waiting:
		_passed.wait()
	_waiting = true
	_asked.post()


## Ends the thread; before the audio server goes.
func stop() -> void:
	_stopping = true
	_asked.post()
	_thread.wait_to_finish()


func _run() -> void:
	while true:
		_asked.wait()
		if _stopping:
			return
		AudioServer.lock()
		AudioServer.unlock()
		_passed.post()
