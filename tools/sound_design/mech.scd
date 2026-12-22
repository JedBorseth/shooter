// A gun's own action under each of your shots: the bolt or slide thrown back
// under the blast, and slamming home a moment after it. The close layer of a
// shot stops 19 ms in, before the range's first echo, so none of this is in it.
// See engine.scd for what a layer can say, and mech.toml for where each
// recording comes from.
//
// Every part is a real gun's: rifles, a submachine gun, and pistols worked empty,
// each kind for its own guns. Bolt and pump guns have none, because the hand
// works them (their bolt and pump sounds). It is quiet and done within 0.12 s:
// it sits in the gap between rounds, where another player's steps are heard.

thisProcess.argv[0].load;

// Gun: [what throws back, its hits], [what comes home, its hits], speed (a
// heavier action is slower and lower), seconds until it is home.
[
	[\m4, [\m16, [0.46, 2.48, 4.11, 4.58, 2.37, 0.56]], [\armorer, [4.98, 9.19, 6.95, 13.99, 15.09, 18.09]], 1.0, 0.046],
	[\br3, [\garand, [22.52, 14.34, 25.48, 11.70, 2.17, 20.79]], [\garand, [21.97, 24.70, 3.00, 11.26, 16.82, 29.95]], 0.95, 0.052],
	[\dm7, [\garand, [24.70, 3.00, 11.26, 22.93, 14.34, 18.00]], [\garandb, [3.44, 5.97, 5.89, 3.44, 5.97, 5.89]], 0.9, 0.060],
	[\ak47, [\kalash, [0.27, 2.18, 4.54, 2.33, 0.41, 0.18]], [\kalash, [0.49, 2.56, 4.70, 0.49, 2.56, 4.70]], 0.92, 0.054],
	[\kr12, [\range, [7.13, 12.65, 17.21, 21.59, 9.51, 6.65]], [\kalash, [2.56, 4.70, 0.49, 4.54, 0.27, 2.56]], 1.06, 0.046],
	[\sg12, [\range, [16.98, 21.16, 6.65, 10.87, 13.15, 3.53]], [\kalash, [4.70, 0.49, 2.56, 4.70, 0.49, 2.56]], 0.8, 0.066],
	[\lsw6, [\range, [9.51, 7.13, 13.15, 12.65, 6.65, 17.21]], [\m16, [4.30, 4.92, 2.48, 3.67, 4.11, 4.92]], 0.78, 0.062],
	[\pdw9, [\uzi, [0.10, 1.57, 3.06, 1.67, 0.36, 1.89]], [\uzi, [2.06, 3.51, 3.15, 1.89, 2.06, 3.51]], 1.08, 0.036],
	[\cq10, [\slide, [0.10, 3.35, 10.09, 15.43, 6.58, 11.77]], [\uzi, [3.15, 1.89, 3.51, 2.06, 3.39, 0.36]], 1.18, 0.032],
	[\m1911, [\steel, [66.61, 9.46, 41.42, 73.48, 39.23, 73.03]], [\steel, [72.08, 67.57, 23.18, 40.69, 66.61, 39.23]], 0.95, 0.040],
	[\bp9, [\slide, [15.43, 10.09, 0.10, 3.35, 11.77, 6.58]], [\slide, [16.93, 8.31, 4.67, 1.85, 6.58, 16.78]], 1.05, 0.034]
].do { |gun|
	var name = gun[0], back = gun[1], home = gun[2], speed = gun[3], delay = gun[4];
	6.do { |i|
		var s = speed * [1, 0.97, 1.03, 0.95, 1.02, 1.05][i];
		~render.("mech_%_%".format(name, i + 1), [
			(src: back[0], start: back[1][i] - 0.008, dur: 0.045, at: 0, db: -4, hp: 500, lp: 9000, punch: 0.3, speed: s, rel: 0.03),
			(src: home[0], start: home[1][i] - 0.008, dur: 0.06, at: delay + (i * 0.0012), db: 0, hp: 350, lp: 9000, punch: 0.3, speed: s, rel: 0.045)
		], (thresh: 0.4, ratio: 0.6, clampTime: 0.001, drive: 4));
	}
};

"DONE".postln;
0.exit;
