// Sounds a ranked player hears at arm's length: a frag from pin to blast, boots
// on Breakwater's stairs and catwalks, their own breath, and the rifle going
// down as they sprint. See engine.scd for
// what a layer can say, and tools/build_sound_design.py for where each
// recording comes from. Slices were picked by measurement: clean hits (quiet
// just before them) with the band each layer is there for.

thisProcess.argv[0].load;

// --- Frag ---------------------------------------------------------------------

// The pin: a finger finds the ring, then the pin scrapes out and snaps free.
// All of it is one real grenade being handled.
[
	[3.40, 0.42, 5.60], [6.28, 0.42, 2.42], [7.40, 0.40, 8.58], [3.66, 0.36, 4.88]
].do { |p, i|
	~render.("pin_%".format(i + 1), [
		(src: \grenade, start: p[2], dur: 0.09, at: 0.0, db: -24, hp: 700, rel: 0.05),
		(src: \grenade, start: p[0], dur: p[1], at: 0.10, db: 0, hp: 500, high: -2, highHz: 9000,
			speed: [1, 0.96, 1.03, 0.93][i], rel: 0.12),
		(src: \ringpull, start: 0.44, dur: 0.12, at: 0.105, db: -10, hp: 1200, speed: 1.25, rel: 0.08)
	], (thresh: 0.3, ratio: 0.5));
};

// The spoon: the striker's snap as the lever lets go, and the lever ringing off.
[
	[\coin, 0.27, 0.06, 1.0], [\ringpull, 0.44, 0.24, 0.9], [\coin, 0.27, 0.06, 0.86],
	[\ringpull, 0.44, 0.24, 1.12]
].do { |p, i|
	~render.("spoon_%".format(i + 1), [
		(src: \grenade, start: [6.33, 7.45, 1.05, 3.44][i], dur: 0.06, at: 0, db: -3, hp: 600, rel: 0.03),
		(src: \tools, start: [0.50, 5.22, 6.29, 3.11][i], dur: 0.10, at: 0.004, db: -7, hp: 500, lp: 6000, rel: 0.06),
		(src: p[0], start: p[1], dur: p[2], at: 0.055, db: -5, hp: 900, speed: p[3], rel: 0.04),
		(src: \spoon, start: 0.10, dur: 0.30, at: 0.06, db: -14, hp: 2200, speed: p[3] * 1.1, rel: 0.22)
	], (thresh: 0.4, ratio: 0.6));
};

// A steel ball on concrete: the weight of the body, the clack of the casing, and
// a short ring. Six throws' worth.
6.do { |i|
	~render.("bounce_%".format(i + 1), [
		(src: \toolbox, start: [8.95, 14.25, 13.02, 23.57, 10.46, 20.23][i], dur: 0.12, at: 0, db: 0,
			hp: 110, lp: 1500, punch: 0.4, speed: [1.1, 1.0, 1.2, 1.05, 1.15, 0.95][i], rel: 0.08),
		(src: \droppedMetal, start: [1.24, 1.69, 1.24, 1.69, 1.24, 1.69][i], dur: 0.14, at: 0.001, db: -2,
			hp: 500, lp: 7000, speed: [0.9, 1.0, 1.05, 0.88, 0.97, 1.1][i], rel: 0.10),
		(src: \tools, start: [0.76, 2.90, 4.02, 5.58, 6.29, 7.98][i], dur: 0.12, at: 0.002, db: -8,
			hp: 1500, rel: 0.08)
	], (thresh: 0.4, ratio: 0.5, drive: 3));
};

// The blast up close. A real charge's crack and roar over a close boom, with
// rubble coming down after it. `indoors` puts it in a measured brick chamber.
~blast = { |i, indoors|
	var boom = [0.0, 0.0, 3.0, 8.0][i], speed = [1.0, 0.92, 1.06, 0.97][i];
	[
		// The crack: a 4 kg TNT charge, recorded in the open.
		(src: \tnt, start: 2.15, dur: 0.50, at: 0, db: 0, hp: 220, punch: 0.9, high: 2, highHz: 3000,
			speed: [1.12, 1.0, 1.2, 1.06][i], rel: 0.4, drive: 3, wet: 1),
		// The boom in the chest.
		(src: \boom, start: 0.08, dur: 0.85, at: 0, db: 3, hp: 30, lp: 2400, low: 3, lowHz: 90,
			speed: speed, rel: 0.5, drive: 3, wet: 0.7),
		// The body and grit of a second charge.
		(src: \debrisBlast, start: boom, dur: 1.15, at: 0.002, db: -6, hp: 60, lp: 11000,
			speed: 1 / speed, rel: 0.7, drive: 3, wet: 0.7),
		// Its roar rolling away outdoors; indoors the room answers instead.
		(src: \tnt, start: 2.55, dur: 2.0, at: 0.30, db: if (indoors) { -24 } { -13 }, hp: 90, lp: 5000,
			att: 0.25, rel: 1.4),
		// Rubble and grit landing.
		(src: \rubble, start: [2.90, 3.40, 2.90, 3.92][i], dur: 1.3, at: 0.50, db: -19, hp: 500,
			speed: [1.0, 1.1, 0.92, 1.05][i], att: 0.04, rel: 0.7),
		(src: \tnt, start: 11.46, dur: 0.9, at: 0.85, db: -21, hp: 700, speed: speed, att: 0.03, rel: 0.6)
	]
};
4.do { |i|
	~render.("frag_close_%".format(i + 1), ~blast.(i, false),
		(dur: 2.6, thresh: 0.4, ratio: 0.55, clampTime: 0.012, relaxTime: 0.15, drive: 1));
	~render.("frag_indoor_%".format(i + 1), ~blast.(i, true),
		(dur: 2.6, thresh: 0.4, ratio: 0.55, clampTime: 0.012, relaxTime: 0.15, drive: 1,
			space: \kiln, spaceDb: -9));
};

// --- Boots on steel -------------------------------------------------------------

// The old set was a ship's deck alone: four fifths of it under 120 Hz, where a
// step cannot be placed. The deck stays as the weight; a boot's heel and grit go
// over it, and the plate's own ring from real steel stairs.
8.do { |i|
	var deck = [\deck1, \deck3, \deck4, \deck6, \deck8, \deck10, \deck12, \deck14][i];
	var heel = [\heel2, \heel5, \heel7, \heel9, \heel12, \heel15, \heel18, \heel21][i];
	var ring = [
		[\stairs, 2.10, 0.26], [\plate, 1.10, 0.13], [\stairs, 12.48, 0.27], [\plate, 1.61, 0.12],
		[\stairs, 13.08, 0.22], [\plate, 3.76, 0.14], [\stairs, 2.93, 0.30], [\plate, 4.41, 0.15]
	][i];
	~render.("metal_%".format(i + 1), [
		(src: deck, start: 0, dur: 0.42, at: 0, db: -2, hp: 75, lp: 1100, low: -5, lowHz: 130, rel: 0.2),
		(src: heel, start: 0, dur: 0.22, at: 0.001, db: -3, hp: 900, lp: 12000, punch: 0.4, rel: 0.12),
		(src: ring[0], start: ring[1], dur: ring[2], at: 0.002, db: -5, hp: 450, lp: 9000, high: 4,
			speed: [1, 0.97, 1.04, 1.03, 0.95, 0.92, 1.0, 1.08][i], rel: ring[2] * 0.7)
	], (dur: 0.5, thresh: 0.35, ratio: 0.5, drive: 2));
};

// --- Breath ---------------------------------------------------------------------

// A real runner. The recordings alternate in and out; the louder half is out.
[1.09, 2.06, 3.10, 4.17].do { |t, i|
	~render.("breath_in_%".format(i + 1), [
		(src: \runner, start: t, dur: [0.40, 0.44, 0.44, 0.42][i], at: 0.12, db: 0, hp: 250,
			att: 0.06, rel: 0.14)
	], (thresh: 0.4, ratio: 0.6));
};
[0.58, 1.55, 2.58, 3.63].do { |t, i|
	~render.("breath_out_%".format(i + 1), [
		(src: \runner, start: t, dur: [0.38, 0.44, 0.40, 0.40][i], at: 0.06, db: 0, hp: 200,
			att: 0.02, rel: 0.2)
	], (thresh: 0.4, ratio: 0.6));
};

// Badly hurt: someone gasping. Again in and out alternate in the recording.
[0.94, 1.78, 2.62, 3.48].do { |t, i|
	~render.("breath_hurt_in_%".format(i + 1), [
		(src: \gasp, start: t, dur: 0.38, at: 0.05, db: 0, hp: 150, att: 0.04, rel: 0.14)
	], (thresh: 0.4, ratio: 0.6));
};
[0.52, 1.37, 2.21, 3.06].do { |t, i|
	~render.("breath_hurt_out_%".format(i + 1), [
		(src: \gasp, start: t, dur: 0.40, at: 0.05, db: 0, hp: 150, att: 0.02, rel: 0.18)
	], (thresh: 0.4, ratio: 0.6));
};

// --- Weapon in the hands ----------------------------------------------------------

// Setting off at a sprint: the hands shift on the rifle as it goes down, and the
// jacket swings with the first stride. The sprint-out's recordings, softer and
// the other way round (hands first, cloth last).
[
	[14.029, 6.537, 4.723], [16.203, 9.484, 7.372], [6.966, 0.465, 11.326], [18.148, 4.151, 0.196]
].do { |p, i|
	~render.("sprint_in_%".format(i + 1), [
		(src: \hardware, start: p[0] - 0.003, dur: 0.12, at: 0, db: -9, hp: 250, lp: 6000,
			speed: [0.94, 1.0, 0.97, 0.9][i], rel: 0.09),
		(src: \rattle, start: p[2] - 0.005, dur: 0.13, at: 0.05, db: -9, hp: 300, rel: 0.08),
		(src: \nylon, start: p[1], dur: 0.28, at: 0.07, db: -2, hp: 200, att: 0.03, rel: 0.16)
	], (thresh: 0.35, ratio: 0.6));
};

"DONE".postln;
0.exit;
