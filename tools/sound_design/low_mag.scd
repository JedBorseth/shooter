// The last rounds of a magazine: with nothing left to fill it, the gun's action
// sounds bare. See engine.scd for what a layer can say, and low_mag.toml for
// where each recording comes from.
//
// Three takes a gun, each a bolt or slide running on a real empty gun, the
// bolt's return a moment later, and, well under both, the real ring of an empty
// steel clip leaving a rifle. The game raises the level and pitch of these over
// the last rounds (`hollow_ring` in viewmodel.rs).

thisProcess.argv[0].load;

// Gun: what its action is cut from and when, its speed (a heavier gun is
// slower and lower), and how long after the first hit the bolt comes home.
[
	[\m4, \m16, [3.67, 4.92, 0.56], 1.0, 0.038],
	[\br3, \ruger, [4.99, 3.37, 5.28], 0.95, 0.034],
	[\ak47, \m16, [4.11, 0.46, 2.25], 0.86, 0.045],
	[\lsw6, \m16, [4.58, 2.48, 3.67], 0.74, 0.050],
	[\pdw9, \uzi, [3.51, 2.06, 3.15], 1.1, 0.028],
	[\m1911, \hipower, [1.55, 3.59, 1.44], 1.15, 0.030]
].do { |gun|
	3.do { |i|
		var speed = gun[3] * [1, 0.97, 1.03][i];
		~render.("low_%_%".format(gun[0], i + 1), [
			(src: gun[1], start: gun[2][i] - 0.01, dur: 0.09, at: 0, db: 0, hp: 500, punch: 0.5, speed: speed, rel: 0.06),
			(src: \armorer, start: [9.19, 4.98, 3.06][i] - 0.005, dur: 0.06, at: gun[4], db: -5, hp: 900, speed: speed, rel: 0.04),
			(src: \dry, start: 0.03, dur: 0.12, at: 0.001, db: -8, hp: 600, speed: speed * 0.95, rel: 0.08),
			(src: \clip, start: 0.11, dur: 0.4, at: 0.004, db: -15, hp: 1200, speed: speed * 0.9, rel: 0.3)
		], (thresh: 0.35, ratio: 0.6, clampTime: 0.002));
	}
};

"DONE".postln;
0.exit;
