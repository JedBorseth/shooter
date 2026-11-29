extends RefCounted
## Optional positional cues. A source can be assigned on a named player in
## the machine scene or supplied as an Ogg in the Zombies audio directory.

const DIRECTORY := "res://assets/audio/zombies/"


static func cue(
	parent: Node3D, cue_name: String, asset: String, looping := false
) -> AudioStreamPlayer3D:
	var player := parent.get_node_or_null(cue_name) as AudioStreamPlayer3D
	if player == null:
		player = AudioStreamPlayer3D.new()
		player.name = cue_name
		player.bus = &"Effects"
		player.unit_size = 6.0
		parent.add_child(player)
	if player.stream == null:
		var path := DIRECTORY + asset + ".ogg"
		if ResourceLoader.exists(path):
			var stream := load(path) as AudioStreamOggVorbis
			if stream != null:
				stream = stream.duplicate()
				stream.loop = looping
				player.stream = stream
	if player.stream != null:
		player.play()
	return player
