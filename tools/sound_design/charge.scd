// Search and Destroy's charge going off. It has to be the biggest thing in the
// match: the frag's blast (close.scd) is over in a second and a half, and this
// one hits lower, opens up for longer, and keeps landing afterwards. See
// engine.scd for what a layer can say, and charge.toml for where each recording
// comes from.

thisProcess.argv[0].load;

// `indoors` lets a measured brick chamber answer in place of the open ground.
~charge = { |indoors|
	var open = if (indoors) { -14 } { 0 };
	[
		// The crack: a 4 kg TNT charge, recorded in the open.
		(src: \tnt, start: 2.15, dur: 0.7, at: 0, db: 0, hp: 180, punch: 0.9, high: 2, highHz: 3000,
			speed: 0.9, rel: 0.5, drive: 5, wet: 1),
		// The blow to the chest: a close boom, slowed, and a second charge's body.
		(src: \boom, start: 0.08, dur: 1.4, at: 0, db: 11, hp: 26, lp: 2400, low: 8, lowHz: 90,
			speed: 0.68, rel: 1.95, drive: 5, wet: 0.7),
		(src: \debrisBlast, start: 3.0, dur: 1.7, at: 0.004, db: -2, hp: 30, lp: 11000,
			speed: 0.8, rel: 2.0, drive: 4, wet: 0.7),
		// The fireball's roar and the ground answering: the same charge rolling
		// off, and a longer blast slowed under it.
		(src: \tnt, start: 2.45, dur: 3.2, at: 0.22, db: -12 + open, hp: 45, lp: 7000, low: 4, lowHz: 200,
			speed: 0.85, att: 0.2, rel: 2.4),
		(src: \longBlast, start: 0.76, dur: 3.2, at: 0.15, db: -12 + open, hp: 32, lp: 3000, speed: 0.75,
			att: 0.15, rel: 2.6),
		// What it threw, coming down for two seconds: rubble, then stones, then grit.
		(src: \rubble, start: 2.90, dur: 2.6, at: 0.62, db: -19, hp: 250, speed: 0.85, att: 0.08, rel: 1.4),
		(src: \tnt, start: 10.05, dur: 2.2, at: 1.25, db: -20, hp: 400, speed: 0.9, att: 0.05, rel: 1.0),
		(src: \pebbles, start: 0.10, dur: 2.6, at: 1.7, db: -26, hp: 700, speed: 0.9, att: 0.1, rel: 1.2)
	]
};
~render.("charge_explosion_1", ~charge.(false),
	(dur: 5, thresh: 0.5, ratio: 0.7, clampTime: 0.03, relaxTime: 0.25, low: 2, drive: 3));
~render.("charge_explosion_indoor_1", ~charge.(true),
	(dur: 3.4, thresh: 0.5, ratio: 0.7, clampTime: 0.03, relaxTime: 0.25, low: 2, drive: 2,
		space: \kiln, spaceDb: -4));

"DONE".postln;
0.exit;
