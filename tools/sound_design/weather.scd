// What moves outdoors: a gust coming and going, and a gangway groaning against
// the quay somewhere off to the side. See engine.scd for what a layer can say,
// and weather.toml for where each recording comes from.
//
// Every one swells and dies slowly and has no hit in it. A step, a reload and a
// bouncing grenade are all hits, so nothing here can be taken for one.

thisProcess.argv[0].load;

// Which recording and when, how far to open it, and how loud it is there.
[
	[\yard, 86.4, 7000, 0], [\yard, 118.6, 6000, 0], [\grass, 177.2, 5000, 0],
	[\yard, 90.8, 7000, 0], [\storm, 175.0, 6000, 6]
].do { |p, i|
	~bed.("gust_%".format(i + 1), [
		(src: p[0], start: p[1], dur: 6, db: p[3], hp: 90, lp: p[2], high: -4, highHz: 2500, att: 1.2, rel: 2.2)
	], 6);
};

// Metal stairs on a moored boat, moving with the swell.
[
	[42.3, 1], [202.7, 0.92], [0.3, 1.06], [130.0, 0.85], [167.0, 1], [63.5, 0.88]
].do { |p, i|
	~render.("creak_%".format(i + 1), [
		(src: \gangway, start: p[0], dur: 1.6, at: 0, db: -6, hp: 220, lp: 3500, high: -5, highHz: 2000,
			att: 0.25, rel: 0.6, punch: -0.4, speed: p[1])
	]);
};

"DONE".postln;
0.exit;
