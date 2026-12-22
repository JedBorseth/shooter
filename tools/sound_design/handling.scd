// A gun changing hands, one set for each kind of gun: drawn, put away, turned
// over to look at, and the hand going to the pouch for its next magazine. See
// engine.scd for what a layer can say, and handling.toml for where each
// recording comes from.
//
// A rifle is a sling and a hard frame, a submachine gun a lighter and quicker
// one, a machine gun a loose heavy one, a sniper rifle wood and steel, a pistol
// polymer out of a holster. Each draw is timed to its class's raise in
// godot/data/weapons: cloth and webbing first, the sling swinging at a third of
// the way, and the hands closing on the gun as it comes up level.

thisProcess.argv[0].load;

// Kind: raise and lower (seconds), speed (heavier is slower and lower), the kit
// that moves with it and its hits, the gun meeting the hands and its hits.
[
	[\rifle, 0.44, 0.3, 1.0, \sling, [0.20, 5.93, 11.29, 8.82], \frame, [7.08, 64.88, 55.01, 81.17], -4],
	[\smg, 0.33, 0.22, 1.16, \sling, [3.33, 11.10, 2.51, 6.64], \polymer, [34.87, 108.45, 83.88, 81.32], -5],
	[\lmg, 0.70, 0.4, 0.78, \range, [12.65, 10.87, 21.16, 15.68], \range, [7.13, 3.53, 9.51, 6.65], -3],
	[\shotgun, 0.45, 0.28, 0.92, \sling, [8.82, 0.20, 3.33, 11.29], \garand, [24.70, 3.00, 11.26, 21.97], -4],
	[\sniper, 0.60, 0.38, 0.86, \sling, [11.29, 8.82, 5.93, 0.20], \garand, [14.34, 22.52, 32.53, 25.48], -4],
	[\pistol, 0.30, 0.2, 1.1, \holster, [0.45, 2.22, 10.22, 8.52], \polymer, [105.31, 142.46, 147.85, 158.20], -7],
	[\launcher, 0.60, 0.4, 0.7, \buckles, [0.10, 1.45, 1.71, 0.40], \frame, [60.78, 87.07, 16.91, 88.53], -4]
].do { |kind|
	var name = kind[0], up = kind[1], down = kind[2], speed = kind[3];
	var kit = kind[4], swings = kind[5], gun = kind[6], grips = kind[7], grip = kind[8];
	var cloth = [57.79, 36.66, 8.03, 29.09, 65.45, 41.27, 30.59];
	var web = [1.04, 13.48, 0.75, 3.31, 12.06, 11.01, 14.81];
	var turn = name.asString.size;
	4.do { |i|
		~render.("draw_%_%".format(name, i + 1), [
			(src: \jacket, start: cloth.wrapAt(i + turn) - 0.03, dur: up * 0.8, at: 0, db: -2, hp: 220, lp: 7000, att: 0.04, rel: up * 0.4),
			(src: \nylon, start: web.wrapAt(i * 2 + turn) - 0.02, dur: up * 0.7, at: 0.015, db: -6, hp: 250, lp: 6000, att: 0.03, rel: up * 0.4, speed: speed.sqrt),
			(src: kit, start: swings[i] - 0.01, dur: 0.12, at: up * (0.32 + (i * 0.03)), db: -9, hp: 300, lp: 7000, speed: speed, rel: 0.08),
			(src: gun, start: grips[i] - 0.01, dur: 0.1, at: up - 0.07, db: grip, hp: 180, lp: 6500, low: 3, lowHz: 400, speed: speed * 0.92, rel: 0.07)
		], (thresh: 0.4, ratio: 0.6, clampTime: 0.002, drive: 3));
		~render.("holster_%_%".format(name, i + 1), [
			(src: gun, start: grips.wrapAt(i + 1) - 0.01, dur: 0.07, at: 0, db: grip - 5, hp: 200, lp: 5000, speed: speed, rel: 0.05),
			(src: \jacket, start: cloth.wrapAt(i + turn + 3) - 0.03, dur: down, at: 0.02, db: -2, hp: 200, lp: 5000, att: 0.03, rel: down * 0.6, speed: 0.94),
			(src: \nylon, start: web.wrapAt(i * 2 + turn + 1) - 0.02, dur: down * 0.8, at: 0.05, db: -6, hp: 200, lp: 4500, att: 0.03, rel: down * 0.4, speed: speed.sqrt),
			(src: kit, start: swings.wrapAt(i + 2) - 0.01, dur: 0.1, at: down - 0.05, db: -8, hp: 250, lp: 5000, speed: speed * 0.94, rel: 0.07)
		], (thresh: 0.4, ratio: 0.6, clampTime: 0.002, drive: 3));
	};
	// Turned up to the eye, held, rolled over, and brought back. What the hands
	// check on the way (a magazine, a bolt) is the gun's own sound, played by the
	// clip as it happens.
	3.do { |i|
		var length = if (name == \pistol) { 2.5 } { if (#[\lmg, \launcher].includes(name)) { 3.1 } { 2.8 } };
		~render.("inspect_%_%".format(name, i + 1), [
			(src: \jacket, start: cloth.wrapAt(i + turn + 1) - 0.03, dur: 0.4, at: 0, db: -2, hp: 200, lp: 6000, att: 0.06, rel: 0.25),
			(src: kit, start: swings[i] - 0.01, dur: 0.12, at: 0.2, db: -9, hp: 300, lp: 6000, speed: speed, rel: 0.08),
			(src: \nylon, start: web.wrapAt(i + turn + 2) - 0.02, dur: 0.4, at: length * 0.47, db: -6, hp: 200, lp: 5000, att: 0.06, rel: 0.25, speed: speed.sqrt),
			(src: gun, start: grips[i + 1] - 0.01, dur: 0.09, at: length * 0.56, db: grip - 7, hp: 200, lp: 5500, speed: speed, rel: 0.06),
			(src: \jacket, start: cloth.wrapAt(i + turn + 4) - 0.03, dur: 0.35, at: length - 0.45, db: -5, hp: 200, lp: 5000, att: 0.06, rel: 0.22, speed: 0.95),
			(src: gun, start: grips[i] - 0.01, dur: 0.1, at: length - 0.2, db: grip - 4, hp: 180, lp: 5500, speed: speed * 0.94, rel: 0.07)
		], (thresh: 0.4, ratio: 0.6, clampTime: 0.002, drive: 3));
	};
};

// Between the magazine out and in: a hand into a nylon pouch, and what is in it
// knocking on its way out. A rifle magazine, a lighter one, a box, a pistol's.
[
	[\rifle, \armorer, [3.06, 12.55, 15.09, 6.95], 0.9, -9],
	[\smg, \uzi, [1.67, 1.80, 1.57, 3.39], 1.0, -10],
	[\lmg, \range, [13.27, 7.53, 8.71, 6.82], 0.8, -5],
	[\pistol, \polymer, [47.36, 56.06, 102.27, 111.25], 1.05, -11]
].do { |kind, k|
	4.do { |i|
		~render.("pouch_%_%".format(kind[0], i + 1), [
			(src: \nylon, start: [0.75, 13.48, 12.37, 3.52].wrapAt(i + k) - 0.02, dur: 0.24, at: 0, db: 0, hp: 250, lp: 5500, att: 0.03, rel: 0.14, speed: [1, 1.08, 0.94, 1.04][i]),
			(src: \jacket, start: [36.66, 8.03, 59.77, 63.12].wrapAt(i + k) - 0.03, dur: 0.2, at: 0.03, db: -6, hp: 250, lp: 6000, att: 0.03, rel: 0.12),
			(src: kind[1], start: kind[2][i] - 0.01, dur: 0.09, at: 0.15 + (i * 0.012), db: kind[4], hp: 300, lp: 5000, speed: kind[3], rel: 0.06)
		], (thresh: 0.4, ratio: 0.6, clampTime: 0.002, drive: 3));
	}
};

"DONE".postln;
0.exit;
