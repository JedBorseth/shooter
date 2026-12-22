// Two blasts that are not a frag going off beside you: one heard from across the
// map, and a flashbang. See engine.scd for what a layer can say, and blasts.toml
// for where each recording comes from.

thisProcess.argv[0].load;

// A frag from 22 m out and beyond (frag_blast.gd fades it in as the close blast
// fades out). The air has taken the top off, so this is thump and roll; the band
// from 300 to 1000 Hz stays, because it is what still says where. The city and the
// long blast are the ground answering.
[
	[1, 0.15, 1, -5], [0.94, 0.4, 0.96, -6], [1.05, 0.0, 0.92, -5], [0.9, 0.25, 1.05, -7]
].do { |p, i|
	~render.("explosion_far_%".format(i + 1), [
		(src: \boom, start: 0.05, dur: 1.6, at: 0, db: 0, hp: 32, lp: 650, rel: 1.1, speed: p[0]),
		(src: \tnt, start: 2.12, dur: 1.5, at: 0.004, db: -5, hp: 180, lp: 950, rel: 1.2, speed: p[2]),
		(src: \city, start: 5.62, dur: 2.6, at: [0.03, 0.05, 0.02, 0.06][i], db: p[3], hp: 60, lp: 1000, rel: 1.8,
			punch: -0.3, speed: p[0]),
		(src: \longBlast, start: 1.1 + p[1], dur: 2.8, at: 0.12, db: -11, hp: 70, lp: 600, att: 0.12, rel: 2.0,
			speed: p[2])
	], (dur: 3.6, thresh: 0.4, ratio: 0.6, clampTime: 0.01, relaxTime: 0.2, drive: 2));
};

// A flashbang: a firecracker's hard, bright crack off concrete, with a bigger
// charge's shove under it. Shorter and thinner than a frag, so the two are never
// confused.
[
	[\boom, 0.05, 1], [\tnt, 2.12, 0.95], [\boom, 0.05, 1.12]
].do { |p, i|
	~render.("flash_bang_%".format(i + 1), [
		(src: \cracker, start: 0, dur: 1.4, at: 0, db: 0, hp: 150, lp: 9000, rel: 0.9, drive: 6, speed: [1, 0.93, 1.06][i]),
		(src: p[0], start: p[1], dur: 0.5, at: 0.002, db: -3, hp: 90, lp: 1400, rel: 0.4, speed: p[2]),
		(src: \city, start: 5.62, dur: 1.3, at: 0.04, db: -12, hp: 200, lp: 2500, rel: 1.0, speed: [1.1, 1, 1.2][i])
	], (dur: 1.7, thresh: 0.4, ratio: 0.6, clampTime: 0.004, relaxTime: 0.1, drive: 3));
};

"DONE".postln;
0.exit;
