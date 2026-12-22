// The player's own heart at low health: six different beats of one real heart,
// recorded through the chest. See engine.scd for what a layer can say, and
// heart.toml for where each recording comes from.
//
// Lub-dub, the second beat pulled in as a racing heart's is (the recorded one
// is at rest, 0.4 s apart). All of it stays under 400 Hz: a hurt player listens
// for steps, whose clicks are at 1 to 8 kHz, and the heart must not sit there.
// The drive adds what small speakers can play (120 to 300 Hz) to a beat that
// is mostly at 60 Hz.

thisProcess.argv[0].load;

[
	[1.70, 2.06, 2.46], [2.95, 3.32, 5.29], [4.21, 4.57, 7.39],
	[5.38, 5.75, 9.59], [10.86, 11.20, 12.68], [7.69, 8.02, 15.03]
].do { |p, i|
	var dub = [0.175, 0.18, 0.17, 0.185, 0.175, 0.18][i];
	var speed = [1, 0.96, 1.04, 0.98, 1.08, 0.95][i];
	~render.("heart_%".format(i + 1), [
		(src: \heart, start: p[0], dur: 0.19, at: 0, db: 0, hp: 42, lp: 380, low: -8, lowHz: 100,
			punch: 0.3, drive: 9, speed: speed, att: 0.006, rel: 0.09),
		(src: \heart, start: p[1], dur: 0.2, at: dub, db: -4, hp: 42, lp: 380, low: -8, lowHz: 100,
			punch: 0.3, drive: 9, speed: speed, att: 0.006, rel: 0.1),
		// The same instant through the ribs, from a phone pressed to a chest.
		(src: \chest, start: p[2] - 0.05, dur: 0.16, at: dub, db: -9, hp: 60, lp: 380,
			drive: 4, att: 0.01, rel: 0.08)
	], (thresh: 0.4, ratio: 0.6, clampTime: 0.004, drive: 3));
};

"DONE".postln;
0.exit;
