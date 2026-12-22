// Aiming and letting go: the sleeve and the sling moving, and the rifle
// settling into the hands. Six takes each, because nothing but steps is heard
// more often. See engine.scd for what a layer can say, and aim.toml for where
// each recording comes from.
//
// Up: cloth rising, then the hands closing on the gun as it meets the
// shoulder. Down: the grip easing first, then cloth, darker and softer.

thisProcess.argv[0].load;

[
	[57.79, 55.01], [36.66, 64.88], [41.27, 81.17], [8.03, 87.07], [65.45, 60.78], [29.09, 88.53]
].do { |p, i|
	~render.("aim_in_%".format(i + 1), [
		(src: \jacket, start: p[0] - 0.03, dur: 0.2, at: 0.0, db: 0, hp: 300, lp: 9000, att: 0.05, rel: 0.09,
			speed: [1.1, 1.05, 1, 1.12, 1, 1.08][i]),
		(src: \rifle, start: p[1] - 0.01, dur: 0.1, at: [0.10, 0.115, 0.105, 0.12, 0.11, 0.10][i], db: -5,
			hp: 350, lp: 9000, rel: 0.06)
	], (thresh: 0.4, ratio: 0.6, clampTime: 0.002, drive: 4));
};

[
	[69.41, 15.53], [6.12, 43.88], [55.01, 79.68], [47.67, 73.20], [30.59, 75.67], [37.17, 77.83]
].do { |p, i|
	~render.("aim_out_%".format(i + 1), [
		(src: \rifle, start: p[1] - 0.01, dur: 0.08, at: 0.0, db: -7, hp: 350, lp: 6000, rel: 0.05),
		(src: \jacket, start: p[0] - 0.03, dur: 0.22, at: 0.04, db: 0, hp: 220, lp: 5500, att: 0.04, rel: 0.13,
			speed: [0.95, 1, 0.9, 1, 0.94, 1][i])
	], (thresh: 0.4, ratio: 0.6, clampTime: 0.002, drive: 4));
};

"DONE".postln;
0.exit;
