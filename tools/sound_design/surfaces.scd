// Rounds going into tile, glass, grass, gravel, and carpet, eight takes each.
// impacts.scd has steel, concrete, dirt, and wood, and says how a round lands:
// a snap, the body of what it hit, and what falls off afterwards. See
// engine.scd for what a layer can say, and surfaces.toml for where each
// recording comes from. Every take uses its own hits.

thisProcess.argv[0].load;

// --- Tile ----------------------------------------------------------------------

// Ceramic breaking, the slab it is set on, and shards skittering away.
[
	[\smash, 1.58, 1.33, 3.52], [\smash, 3.00, 2.78, 8.74], [\smash, 4.54, 16.93, 10.38],
	[\smash, 6.28, 14.94, 10.87], [\smash, 8.14, 20.21, 11.95], [\smash, 0.48, 25.43, 12.79],
	[\breaking, 0.94, 29.43, 20.68], [\cup, 0.19, 31.37, 0.76]
].do { |p, i|
	~render.("hit_tile_%".format(i + 1), [
		(src: p[0], start: p[1] - 0.01, dur: 0.26, at: 0, db: 0, hp: 250, punch: 0.5, high: 5, highHz: 5000,
			speed: [1, 1.06, 0.95, 1.1, 1.04, 1.08, 0.92, 1][i], rel: 0.16),
		(src: \chips, start: [0.46, 11.35, 2.37, 0.46, 11.35, 2.37, 0.46, 11.35][i] - 0.01, dur: 0.1, at: 0.001,
			db: -4, hp: 1200, punch: 0.6, speed: [1.1, 1.2, 1.15, 1, 1.05, 1.25, 1.2, 1.12][i], rel: 0.06),
		(src: \mallet, start: p[2] - 0.01, dur: 0.12, at: 0.002, db: -4, hp: 70, lp: 2500, low: 3, lowHz: 220,
			speed: 0.9, rel: 0.07),
		(src: \shards, start: p[3] - 0.02, dur: 0.35, at: 0.07 + (i * 0.011), db: -14, hp: 900, rel: 0.2)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.001, drive: 5));
};

// --- Glass ---------------------------------------------------------------------

// A pane giving way: the crack of a hammer through glass, the break behind it,
// and pieces landing.
[
	[1.17, 1.17, 16.10], [1.60, 1.98, 24.09], [2.08, 2.82, 30.28], [2.58, 3.65, 35.99],
	[3.10, 4.53, 3.43], [4.49, 5.36, 8.19], [5.08, 6.25, 26.95], [7.10, 7.17, 32.92]
].do { |p, i|
	~render.("hit_glass_%".format(i + 1), [
		(src: \bottle, start: p[0] - 0.01, dur: 0.1, at: 0, db: -1, hp: 250, punch: 0.5,
			speed: [0.85, 0.9, 0.8, 0.95, 0.88, 0.82, 0.92, 0.86][i], rel: 0.06),
		(src: \jar, start: p[1] - 0.01, dur: 0.38, at: 0.001, db: -3, hp: 200, low: 4, lowHz: 600,
			speed: [0.85, 0.9, 0.95, 0.8, 0.88, 1, 0.84, 0.92][i], rel: 0.26),
		(src: \pieces, start: p[2] + 0.06, dur: 0.4, at: 0.08 + (i * 0.012), db: -13, hp: 900, rel: 0.25)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.001, drive: 5));
};

// --- Grass ---------------------------------------------------------------------

// Turf over soil: a thump softer than bare dirt's, a spade's bite under it, and
// stalks torn and settling.
[
	[1.26, 2.21, 0.10], [12.84, 6.72, 2.90], [17.93, 10.66, 3.22], [21.25, 14.86, 4.46],
	[26.62, 20.59, 1.32], [34.98, 27.14, 4.00], [28.86, 14.77, 0.10], [40.58, 28.11, 2.90]
].do { |p, i|
	~render.("hit_grass_%".format(i + 1), [
		(src: \bag, start: p[0] - 0.01, dur: 0.16, at: 0, db: 0, hp: 60, low: -4, lowHz: 180, high: 4, punch: 0.6,
			speed: [1, 1.1, 0.95, 1.05, 0.9, 1.12, 1, 1.08][i], rel: 0.1),
		(src: \shovel, start: p[2] - 0.01, dur: 0.14, at: 0.001, db: -4, hp: 250, lp: 5000, punch: 0.5,
			speed: [1.1, 1, 1.15, 1.2, 0.95, 1.1, 0.85, 0.8][i], rel: 0.09),
		(src: \stalks, start: p[1] - 0.02, dur: 0.28, at: 0.012 + (i * 0.004), db: -7, hp: 500, rel: 0.18)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.001, drive: 5));
};

// --- Gravel --------------------------------------------------------------------

// Stones knocked into stones, the ground under them, and a spray coming down.
[
	[\stones, 0.10, 6.07, 13.93], [\pebbles, 0.17, 6.57, 17.48], [\stones, 12.85, 9.66, 18.95],
	[\pebbles, 1.47, 11.45, 20.33], [\stones, 17.73, 13.96, 21.91], [\pebbles, 5.47, 9.20, 22.89],
	[\stones, 25.39, 16.55, 23.48], [\stones, 22.66, 24.41, 28.59]
].do { |p, i|
	~render.("hit_gravel_%".format(i + 1), [
		(src: p[0], start: p[1] - 0.01, dur: 0.16, at: 0, db: 0, hp: 200, punch: 0.5, high: 4,
			speed: [0.85, 0.95, 0.9, 0.88, 0.8, 1, 0.92, 0.84][i], rel: 0.1),
		(src: \chips, start: [2.37, 0.46, 11.35, 2.37, 0.46, 11.35, 2.37, 0.46][i] - 0.01, dur: 0.14, at: 0.002,
			db: -3, hp: 500, punch: 0.4, speed: [0.8, 0.85, 0.9, 0.95, 1, 0.8, 1.05, 0.9][i], rel: 0.09),
		(src: \sandbags, start: p[2] - 0.01, dur: 0.15, at: 0.001, db: -5, hp: 60, punch: 0.6, rel: 0.09),
		(src: \spray, start: p[3] - 0.02, dur: 0.4, at: 0.05 + (i * 0.009), db: -9, hp: 500, rel: 0.22)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.001, drive: 5));
};

// --- Carpet --------------------------------------------------------------------

// A rug beaten hard, a slap on thick cloth for its weight, and the floor under
// it, dull. Nothing falls off.
[
	[8.05, 3.65, 1.33], [19.16, 5.18, 2.78], [15.30, 8.00, 16.93], [16.77, 10.79, 14.94],
	[6.51, 11.96, 20.21], [4.53, 19.42, 25.43], [1.44, 14.41, 29.43], [21.05, 17.53, 31.37]
].do { |p, i|
	~render.("hit_carpet_%".format(i + 1), [
		(src: \rug, start: p[0] - 0.01, dur: 0.24, at: 0, db: 0, hp: 150, lp: 7000, punch: 0.6,
			speed: [1, 0.9, 1.1, 0.95, 1.05, 0.88, 1.12, 1][i], rel: 0.16),
		(src: \cloth, start: p[1] - 0.01, dur: 0.12, at: 0.001, db: -3, hp: 60, punch: 0.4,
			speed: [1, 1.1, 0.9, 1.05, 0.95, 1, 1.12, 0.92][i], rel: 0.08),
		(src: \mallet, start: p[2] - 0.01, dur: 0.1, at: 0.002, db: -8, hp: 90, lp: 1200, speed: 0.8, rel: 0.06)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.001, drive: 5));
};

"DONE".postln;
0.exit;
