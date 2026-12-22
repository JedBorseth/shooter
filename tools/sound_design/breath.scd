// The breath you take and hold to steady a scope, and the breath let go after.
// Real people breathing; nothing here is synthesized.
// Holding a breath on a scope, and letting it go: three real breaths each way.
// See engine.scd for what a layer can say, and breath.toml for where each
// recording comes from.
//
// Heard only by whoever is aiming, over the fight, so it is a short, plain intake
// and a breath let go: air, no voice, and nothing over 7 kHz.

thisProcess.argv[0].load;

[[\man, 0.3, 0.62, 1.15], [\diver, 1.48, 0.52, 1], [\man, 6.12, 0.62, 1.1]].do { |p, i|
	~render.("breath_hold_%".format(i + 1), [
		(src: p[0], start: p[1], dur: p[2], at: 0, db: -6, hp: 250, lp: 7000, att: 0.09, rel: 0.12, speed: p[3])
	]);
};

[[\man, 2.7, 0.95, 1.05], [\man, 8.05, 0.95, 1.1], [\actor, 9.04, 0.86, 1]].do { |p, i|
	~render.("breath_release_%".format(i + 1), [
		(src: p[0], start: p[1], dur: p[2], at: 0, db: -6, hp: 250, lp: 6000, att: 0.07, rel: 0.6, speed: p[3])
	]);
};

"DONE".postln;
0.exit;
