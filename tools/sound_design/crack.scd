// A rifle round passing: its own shock wave, then the air it leaves behind.
// Eight takes from eight real rounds. See engine.scd for what a layer can say,
// and crack.toml for where each recording comes from.
//
// The shock is a real bullet's, heard down the range from the rifle: one N-wave
// 0.2 to 0.6 ms long and its reflection off the ground, cut before the gun's
// report reaches the microphone. The report comes later in the game, from the
// gun (gunfire.rs). Under it, the crack of a steel whip, whose tip breaks the
// sound barrier too: it fills the 15 ms after the shock, so it is heard through a
// fight. Behind it, quietly, the woods answering another whip.

thisProcess.argv[0].load;

// Which round, when its shock arrives, and how long until the report; the steel
// whip's crack; the whip crack whose answer follows.
[
	[\ar, 0.745, 0.015, 0.9328, 75.692],
	[\mosin, 18.6395, 0.030, 2.8381, 82.773],
	[\sks, 24.6285, 0.019, 6.1544, 84.558],
	[\sksb, 8.0485, 0.019, 0.9328, 45.332],
	[\sks, 9.258, 0.021, 2.8381, 73.749],
	[\ar, 4.216, 0.014, 6.1544, 84.558],
	[\sks, 20.611, 0.016, 0.9328, 75.692],
	[\tikka, 0.755, 0.019, 2.8381, 82.773]
].do { |p, i|
	~render.("crack_%".format(i + 1), [
		(src: p[0], start: p[1] - 0.003, dur: p[2] + 0.001, at: 0.0, db: 0, hp: 150, att: 0.001,
			rel: 0.005, high: 5, highHz: 5000, drive: 12),
		(src: \steel, start: p[3] - 0.004, dur: 0.02, at: 0.0004, db: -6, hp: 900, att: 0.001,
			rel: 0.015, speed: [1, 1.05, 0.95, 1.12, 0.93, 1.06, 0.9, 1.1][i]),
		(src: \whip, start: p[4] + 0.012, dur: 0.17, at: 0.008, db: -24, hp: 1000, lp: 9000,
			att: 0.006, rel: 0.14, speed: [1, 0.94, 1.06, 1, 1, 0.92, 1.08, 0.97][i])
	], (dur: 0.25));
};

"DONE".postln;
0.exit;
