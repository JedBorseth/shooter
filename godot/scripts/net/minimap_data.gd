extends RefCounted
## Each map's scene and minimap square (the centre x, z and width in metres of
## `assets/minimaps/<map>.png`), and where its hills, flags, bomb sites, and
## sides' starts are. Written by `tools/build_minimaps.gd`.

const MAPS := {
	"arena":
	{
		"scene": "res://scenes/main.tscn",
		"centre": Vector2(0.00, 0.00),
		"width": 70.00,
		"hills":
		[
			["Crossroads", 0.0, -2.0, 12.0, 12.0],
			["The Platform", 16.0, -16.0, 10.0, 10.0],
			["Tunnel", -10.0, -18.0, 10.0, 8.0],
			["Target Range", -17.0, 20.0, 12.0, 10.0],
		],
	},
	"breakwater":
	{
		"scene": "res://scenes/breakwater.tscn",
		"centre": Vector2(0.00, 0.00),
		"width": 107.20,
		"hills":
		[
			["Loading Rack", 0.0, 0.0, 12.0, 7.0],
			["Pump House", 1.5, -31.6, 14.0, 8.6],
			["Blend Shed", -15.0, 17.5, 11.3, 6.3],
			["Compressors", 15.0, -17.5, 11.3, 6.3],
			["Fire Pumps", -1.5, 31.6, 14.0, 8.6],
		],
		"flags":
		[
			["A", -21.0, 3.0],
			["B", 0.0, 0.0],
			["C", 21.0, -3.0],
		],
		"sites":
		[
			["A", 12.0, -26.0],
			["B", 16.5, 29.2],
		],
		"spawns":
		[
			[-35.5, 1.6],
			[35.5, -1.6],
		],
	},
}
