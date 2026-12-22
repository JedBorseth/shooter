// The sound under everything: a working harbour across the water, the inside of
// an empty warehouse, an air conditioner, and a street lamp's transformer. Each is
// one long, even stretch of a real recording, joined end to start. See
// engine.scd for what a layer can say, and beds.toml for where each comes from.
//
// They must never pass for a step, a gun, or a cue, so each stretch was chosen for
// having nothing in it: no voice, gull, clank or splash (`stir` in
// tools/build_sound_design.py measures that, and refuses a loop that has one).

thisProcess.argv[0].load;

// Hamburg's harbour at night, from over the Elbe, with Baltimore's basin under it.
~bed.("day_1", [
	(src: \harbour, start: 125, dur: 67, db: 0, hp: 70, lp: 9000, high: -3, highHz: 2500, att: 0.01, rel: 0.01),
	(src: \basin, start: 24, dur: 67, db: -2, hp: 90, lp: 6000, high: -4, highHz: 2000, att: 0.01, rel: 0.01)
], 67);

// A big room's air, its fans too far off to place.
~bed.("interior_1", [
	(src: \warehouse, start: 56, dur: 34, db: 0, hp: 60, lp: 7000, high: -4, highHz: 1500, att: 0.01, rel: 0.01)
], 34);

~render.("hum_1", [
	(src: \aircon, start: 4, dur: 18, at: 0, db: -6, hp: 50, lp: 9000, high: -2, highHz: 2000, att: 0.01, rel: 0.01)
], (dur: 18));

~render.("buzz_1", [
	(src: \transformer, start: 25, dur: 11, at: 0, db: -6, hp: 90, lp: 2500, att: 0.01, rel: 0.01)
], (dur: 11));

"DONE".postln;
0.exit;
