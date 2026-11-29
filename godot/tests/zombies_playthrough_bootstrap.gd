extends "res://scripts/net/bootstrap.gd"
## Keeps the menu's actual local-server launch and arguments, adding a test
## driver in the dedicated process so no debug messages travel over the wire.


func local_server_args(options: Dictionary, port: int, pause_file: String) -> PackedStringArray:
	var args := super(options, port, pause_file)
	var separator := args.find("--")
	args.insert(separator, "--script")
	args.insert(separator + 1, "res://tests/zombies_playthrough_test.gd")
	args.append_array(["--playthrough-role", "server"])
	return args
