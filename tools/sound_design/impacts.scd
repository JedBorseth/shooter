// Rounds going into the world: steel, concrete, dirt, and wood, eight takes
// each. See engine.scd for what a layer can say, and impacts.toml for where
// each recording comes from.
//
// A round lands far harder than a boot or a dropped tool, in three parts: a
// snap a few milliseconds long and as bright as the recording allows, the body
// of what it hit, and what falls off afterwards. Every take uses its own hits,
// so no two are one recording at two speeds.

thisProcess.argv[0].load;

// --- Steel ---------------------------------------------------------------------

// Real rounds into a shooting gallery's steel targets, with a struck sheet of
// steel under them (a container is a bigger plate than a target) and the click
// of steel parts for the top the old gallery reel lacks.
[
	[2.84, 5.68, 4.98], [8.45, 8.99, 9.19], [11.05, 23.42, 13.99], [15.12, 27.16, 4.62],
	[17.02, 29.16, 3.06], [19.77, 31.18, 15.09], [21.76, 3.31, 3.06], [23.93, 20.59, 1.02]
].do { |p, i|
	var speed = [0.92, 1, 0.85, 1.05, 0.95, 0.88, 1, 0.9][i];
	~render.("hit_metal_%".format(i + 1), [
		(src: \armorer, start: p[2] - 0.004, dur: 0.05, at: 0, db: 1, hp: 1200,
			speed: [1, 1, 1, 1, 1, 1, 1.12, 1][i], rel: 0.03),
		// The strike itself, then the plate ringing on well under it.
		(src: \targets, start: p[0] - 0.01, dur: 0.07, at: 0, db: 0, hp: 250, punch: 0.6,
			high: 6, highHz: 4500, speed: speed, rel: 0.05),
		(src: \targets, start: p[0] - 0.01, dur: 0.6, at: 0, db: -11, hp: 250,
			high: 5, highHz: 4500, speed: speed, rel: 0.45),
		(src: \sheet, start: p[1] - 0.01, dur: 0.3, at: 0.001, db: -1, hp: 90, punch: 0.9, rel: 0.25)
	], (thresh: 0.35, ratio: 0.6, clampTime: 0.003, drive: 3));
};

// --- Concrete ------------------------------------------------------------------

// Stone cracking on stone, the dull knock of the slab under it, and chips
// pattering down.
[
	[\stone, 0.09, 1.33, 0.46, 0.15], [\rocks, 12.38, 2.78, 2.37, 1.90],
	[\stone, 1.40, 16.93, 11.35, 2.47], [\rocks, 19.15, 14.94, 0.46, 3.50],
	[\stone, 14.69, 20.21, 2.37, 3.84], [\rocks, 30.50, 25.43, 11.35, 1.33],
	[\stone, 17.00, 29.43, 0.46, 2.67], [\rocks, 15.84, 31.37, 2.37, 0.30]
].do { |p, i|
	var speed = [0.9, 0.95, 0.8, 1, 0.92, 0.86, 1.05, 0.9][i];
	~render.("hit_concrete_%".format(i + 1), [
		(src: p[0], start: p[1] - 0.01, dur: 0.16, at: 0, db: 0, hp: 200, punch: 0.5, high: 4,
			speed: speed, rel: 0.1),
		(src: \gravel, start: p[3] - 0.01, dur: 0.14, at: 0.001, db: -4, hp: 900, punch: 0.5,
			speed: [1, 1.1, 0.95, 1.15, 0.9, 1.05, 1.1, 1][i], rel: 0.08),
		(src: \mallet, start: p[2] - 0.01, dur: 0.15, at: 0.002, db: -1, hp: 60, lp: 2500, low: 5, lowHz: 220, speed: 0.75, rel: 0.09),
		(src: \pebbles, start: p[4] - 0.02, dur: 0.5, at: 0.07 + (i * 0.011), db: -13, hp: 700, rel: 0.2)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.001, drive: 5));
};

// --- Dirt ----------------------------------------------------------------------

// A spade biting into soil, a sandbag's thump under it, and grit thrown up and
// falling back.
[
	[0.10, 6.07, 0.15], [2.90, 6.57, 1.33], [3.22, 9.66, 1.90], [4.46, 11.45, 2.47],
	[1.32, 13.96, 2.67], [4.00, 9.20, 3.50], [0.10, 16.55, 3.84], [2.90, 24.41, 0.30]
].do { |p, i|
	~render.("hit_dirt_%".format(i + 1), [
		(src: \shovel, start: p[0] - 0.01, dur: 0.22, at: 0, db: 0, hp: 120, punch: 0.6,
			speed: [0.9, 0.85, 1, 0.95, 1.05, 0.9, 1.15, 0.7][i], rel: 0.14),
		(src: \sandbags, start: p[1] - 0.01, dur: 0.18, at: 0.001, db: -1, hp: 45, punch: 0.6, speed: 0.9, rel: 0.1),
		(src: \pebbles, start: p[2] - 0.02, dur: 0.4, at: 0.06 + (i * 0.009), db: -14, hp: 500, rel: 0.2)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.001, drive: 5));
};

// --- Wood ----------------------------------------------------------------------

// An axe into a log for the knock, a board struck hard for the crack, and thin
// ply splintering.
[
	[7.96, 0.04, 8.29], [8.75, 1.12, 9.21], [9.61, 2.00, 14.40], [10.81, 2.98, 12.65],
	[11.75, 3.78, 4.75], [7.02, 5.58, 8.29], [5.87, 0.04, 14.40], [4.43, 1.12, 12.65]
].do { |p, i|
	~render.("hit_wood_%".format(i + 1), [
		(src: \axe, start: p[0] - 0.01, dur: 0.2, at: 0, db: 0, hp: 80, low: -5, lowHz: 200, high: 3, punch: 0.4,
			speed: [1, 1.05, 0.95, 1.1, 0.9, 1, 1.08, 0.92][i], rel: 0.12),
		(src: \panel, start: p[1] - 0.01, dur: 0.12, at: 0, db: -2, hp: 250, punch: 0.4,
			speed: [1, 0.95, 1.05, 0.9, 1, 1.1, 0.82, 0.8][i], rel: 0.07),
		(src: \splinters, start: p[2] - 0.01, dur: 0.3, at: 0.004, db: -6, hp: 900,
			speed: [1, 1, 1, 1, 1, 0.85, 0.85, 0.88][i], rel: 0.2)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.001, drive: 5));
};

"DONE".postln;
0.exit;
