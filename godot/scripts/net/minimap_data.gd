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
	"saffron":
	{
		"scene": "res://scenes/saffron.tscn",
		"centre": Vector2(0.00, -0.40),
		"width": 108.60,
	},
}
