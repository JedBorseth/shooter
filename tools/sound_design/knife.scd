// The knife: the swing through the air and the blade going in, four takes each.
// See engine.scd for what a layer can say, and knife.toml for where each
// recording comes from.

thisProcess.argv[0].load;

// --- Swing --------------------------------------------------------------------

// A thin rod whipped through the air for the blade, an arm's heavier whoosh
// under it, a golf club's hiss for the edge, and the sleeve that goes with it.
[
	[1.07, 0.32, 0.25, 1.0], [2.64, 2.37, 3.10, 0.92], [4.30, 4.74, 5.20, 1.06], [2.64, 11.51, 6.40, 0.8]
].do { |p, i|
	~render.("knife_swing_%".format(i + 1), [
		(src: \whip, start: p[0] - 0.12, dur: 0.26, at: 0.06, db: 0, hp: 250, speed: p[3], att: 0.03, rel: 0.12),
		(src: \whoosh, start: p[1] - 0.12, dur: 0.28, at: 0.055, db: -5, hp: 150, lp: 3000, speed: p[3] * 1.1,
			att: 0.03, rel: 0.12),
		(src: \golf, start: 7.00, dur: 0.2, at: [0.06, 0.066, 0.056, 0.07][i], db: -10, hp: 2500, speed: p[3],
			att: 0.03, rel: 0.09),
		(src: \jacket, start: p[2], dur: 0.24, at: 0.05, db: -12, hp: 500, att: 0.05, rel: 0.12)
	], (thresh: 0.3, ratio: 0.6));
};

// --- Strike -------------------------------------------------------------------

// The blow of the fist behind it, the blade going into something wet, and the
// crisp cut of a real knife through a leek on the front.
[[3.63, 0.48, 12.01], [7.24, 0.70, 8.19], [14.19, 0.95, 54.38], [5.61, 1.70, 33.45]].do { |p, i|
	~render.("knife_hit_%".format(i + 1), [
		(src: \blow, start: p[0] - 0.01, dur: 0.16, at: 0, db: 2, hp: 55, punch: 0.4, rel: 0.1),
		(src: \stab, start: p[1] - 0.02, dur: 0.24, at: 0.004, db: -2, hp: 150, punch: 0.2,
			speed: [1, 0.93, 0.97, 1.04][i], rel: 0.12),
		(src: \leek, start: p[2] - 0.01, dur: 0.14, at: 0.002, db: -11, hp: 900, rel: 0.08)
	], (thresh: 0.35, ratio: 0.55, clampTime: 0.003, drive: 2));
};

"DONE".postln;
0.exit;
