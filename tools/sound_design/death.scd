// The player going down: cloth as the knees give, the body hitting the floor
// 0.3 s later with its kit, an arm or a leg after it, and the rifle last. Four
// different falls. See engine.scd for what a layer can say, and death.toml for
// where each recording comes from.
//
// The fall lands where the death camera does. It is the last thing a player
// hears of that life, so it has the weight (a full pack dropped on dirt) that a
// person lying down on a studio floor lacks.

thisProcess.argv[0].load;

[
	// cloth, fall, weight, limb, rifle
	[47.24, [\floor, 9.79], 21.25, [\tiles, 17.66], [\rifle, 2.42]],
	[36.64, [\floor, 19.57], 17.93, [\tiles, 13.69], [\metal, 3.03]],
	[57.77, [\floor, 1.71], 12.84, [\floor, 17.46], [\rifle, 4.77]],
	[14.60, [\tiles, 51.95], 34.98, [\floor, 21.86], [\metal, 1.50]]
].do { |p, i|
	var fall = 0.3, limb = [0.46, 0.43, 0.49, 0.44][i], rifle = [0.60, 0.54, 0.57, 0.62][i];
	~render.("death_%".format(i + 1), [
		(src: \jacket, start: p[0], dur: 0.36, at: 0.02, db: -15, hp: 250, att: 0.04, rel: 0.2),
		(src: p[1][0], start: p[1][1] - 0.02, dur: 0.3, at: fall, db: 0, hp: 60, high: 5, highHz: 2000,
			punch: 0.3, rel: 0.2, wet: 0.5),
		(src: \pack, start: p[2] - 0.02, dur: 0.35, at: fall, db: -1, hp: 40, lp: 3500, low: 2, lowHz: 110,
			punch: 0.3, speed: [0.9, 0.85, 0.95, 0.88][i], rel: 0.22),
		(src: \rattle, start: [2.1, 5.3, 8.2, 10.6][i], dur: 0.3, at: fall + 0.02, db: -16, hp: 600, rel: 0.2),
		(src: p[3][0], start: p[3][1] - 0.02, dur: 0.22, at: limb, db: -8, hp: 80, high: 3, highHz: 2000,
			rel: 0.14, wet: 0.5),
		(src: p[4][0], start: p[4][1] - 0.03, dur: 0.42, at: rifle, db: -9, hp: 130, rel: 0.28, wet: 0.7)
	], (dur: 1.4, thresh: 0.4, ratio: 0.55, clampTime: 0.006, relaxTime: 0.12, drive: 3,
		space: \kiln, spaceDb: -15));
};

"DONE".postln;
0.exit;
