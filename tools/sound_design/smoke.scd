// A smoke grenade emptying itself: a fire extinguisher's first burst, then an air
// hose dying away under it, as the can runs out. Three takes. See engine.scd for
// what a layer can say, and smoke.toml for where each recording comes from.
//
// Hiss sits right where steps do, so it is kept dark and falls away from the
// first half second on.

thisProcess.argv[0].load;

[
	[1.6, 1, 1], [4.1, 0.94, 0.96], [6.8, 1.05, 0.92]
].do { |p, i|
	~render.("smoke_hiss_%".format(i + 1), [
		(src: \extinguisher, start: 0.2, dur: 0.75, at: 0, db: 0, hp: 200, lp: 5000, rel: 0.45, speed: p[1]),
		(src: \hose, start: p[0], dur: 1.6, at: 0.05, db: -9, hp: 250, lp: 4500, high: -4, highHz: 2000,
			att: 0.05, rel: 1.1, speed: p[2]),
		(src: \hose, start: p[0] + 1.6, dur: 3.4, at: 0.25, db: -17, hp: 250, lp: 4000, high: -4, highHz: 2000,
			att: 0.3, rel: 2.8, speed: p[2])
	]);
};

"DONE".postln;
0.exit;
