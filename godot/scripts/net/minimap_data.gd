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
		"centre": Vector2(0.10, -0.10),
		"width": 109.00,
		"hills":
		[
			["The Hard", -1.4, 6.6, 12.0, 6.4],
			["Harbour Office", 4.6, -21.5, 10.4, 12.2],
			["Net Loft", -18.9, 14.1, 7.2, 9.2],
			["Boat Shed", 15.6, 13.6, 8.6, 8.0],
			["Ice House", -15.2, -19.4, 10.8, 12.4],
		],
		"flags":
		[
			["A", -29.0, -5.0],
			["B", -1.4, 6.8],
			["C", 28.0, -1.6],
		],
		"sites":
		[
			["A", 13.0, -27.4],
			["B", 12.6, 20.6],
		],
		"spawns":
		[
			[-35.4, -3.4],
			[36.2, -1.2],
		],
	},
	"saffron":
	{
		"scene": "res://scenes/saffron.tscn",
		"centre": Vector2(0.00, -0.40),
		"width": 108.60,
		"hills":
		[
			["Courtyard", 0.4, -3.8, 8.8, 8.2],
			["Bakery", 8.4, 20.4, 12.0, 8.2],
			["Tailors", -5.6, -16.2, 6.6, 8.0],
			["Lower Souk", 15.3, -31.7, 6.8, 7.4],
			["Spice Store", -9.4, -32.0, 7.6, 7.8],
		],
		"flags":
		[
			["A", -24.0, -1.4],
			["B", 0.1, -4.4],
			["C", 26.0, 1.0],
		],
		"sites":
		[
			["A", 20.0, -24.6],
			["B", 15.2, 29.2],
		],
		"spawns":
		[
			[-34.5, 1.6],
			[35.0, -2.0],
		],
	},
}
