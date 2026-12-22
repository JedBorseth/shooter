// Rounds that miss: a slow one passing the ear (pistols, SMGs, and buckshot),
// and one glancing off something hard. See engine.scd for what a layer can say,
// and bullets.toml for where each recording comes from. The crack of a fast
// round is not here: it is a shock wave, and `build_world_audio.py` draws it.

thisProcess.argv[0].load;

// --- Whiz ---------------------------------------------------------------------

// The tip of a whip going past a microphone is a small thing moving at a
// bullet's kind of speed, with the same tearing hiss. A fly-by and a fishing
// rod's swish give it a thin edge, and all of it falls in pitch as it goes.
[
	[\lash, 1.25, \passes, 1.40], [\lashLong, 1.35, \rod, 2.68], [\lash, 1.0, \passes, 3.03],
	[\lashLong, 1.1, \rod, 4.05], [\lash, 1.5, \passes, 5.17], [\lashLong, 1.6, \rod, 5.28]
].do { |p, i|
	~render.("whiz_%".format(i + 1), [
		(src: p[0], start: 0.02, dur: 0.32, at: 0.08, db: 0, hp: 500, high: 4, speed: p[1], glide: 0.72,
			att: 0.03, rel: 0.2, drive: 4),
		(src: p[2], start: p[3], dur: 0.2, at: 0.078, db: -8, hp: 2500, speed: 1, glide: 0.8, att: 0.02, rel: 0.12)
	], (thresh: 0.25, ratio: 0.5, clampTime: 0.006, drive: 3));
};

// --- Ricochet -----------------------------------------------------------------

// Real rifle ricochets, whine and all, with a closer one's strike on the front
// for the edge the old recording lacks.
[
	[1.77, 0.86, 1.12, 0.42], [3.61, 0.80, 1.2, 0.84], [5.17, 0.66, 1.05, 1.36], [11.48, 0.70, 1.3, 0.42]
].do { |p, i|
	~render.("ricochet_%".format(i + 1), [
		(src: \strike, start: p[3] - 0.01, dur: 0.12, at: 0, db: 0, hp: 900, high: 3, speed: [1, 1.05, 0.95, 0.9][i],
			rel: 0.09),
		(src: \ricochets, start: p[0] - 0.01, dur: p[1], at: 0.002, db: 0, hp: 500, high: 6, highHz: 4000,
			speed: p[2], glide: 0.88, rel: p[1] * 0.6)
	], (thresh: 0.3, ratio: 0.5, clampTime: 0.004, drive: 3));
};

"DONE".postln;
0.exit;
