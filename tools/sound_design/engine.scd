// The offline renderer the sound designs in this folder share. Run by
// tools/build_sound_design.py, never by hand:
//
//   sclang -D <design>.scd <engine.scd> <folder of 48 kHz mono WAVs> <output folder>
//
// A design loads this file, then calls ~render.(name, layers, finish) once per
// take. Every layer is a slice of a real recording; nothing here makes sound of
// its own. Rendering is a non-realtime Score, so it needs no audio device, and
// it uses no random numbers, so the same sources give the same files.

~src = thisProcess.argv[1];
~out = thisProcess.argv[2];
~rate = 48000;
~fft = 2048;
~files = IdentityDictionary.new;

// A recording as mono samples.
~samples = { |key|
	~files[key] ?? {
		var file = SoundFile.openRead(~src +/+ key ++ ".wav"), data;
		if (file.isNil) { ("MISSING " ++ key).postln; 1.exit };
		data = FloatArray.newClear(file.numFrames);
		file.readData(data);
		file.close;
		~files[key] = data;
		data
	}
};

// Where a slice's sound starts (its first sample over a fifth of its peak),
// in seconds from `start`, and its peak. Layers are placed by that moment, so
// a heel lands on a heel however much silence either cut begins with.
~hit = { |key, start, dur|
	var data = ~samples.(key), from = (start * ~rate).asInteger;
	var to = ((start + dur) * ~rate).asInteger.min(data.size) - 1;
	var peak = 1e-6, at;
	(from..to).do { |i| peak = max(peak, data[i].abs) };
	at = from;
	while { data[at].abs < (peak * 0.2) } { at = at + 1 };
	[(at - from) / ~rate, peak]
};

~defs = [
	// One slice: band, tone, attack, drive.
	SynthDef(\layer, { |buf, start, dur, speed = 1, gain = 1, hp = 20, lp = 20000,
		att = 0.002, rel = 0.05, punch = 0, low = 0, lowHz = 150, high = 0, highHz = 3500,
		drive = 0, wet = 0, glide = 1|
		var env = EnvGen.ar(
			Env([0, 1, 1, 0], [att, (dur - att - rel).max(0.001), rel], [\sin, \lin, -3]),
			doneAction: 2);
		var sig = PlayBuf.ar(1, buf, BufRateScale.kr(buf) * speed * Line.kr(1, glide, dur),
			startPos: start * BufSampleRate.kr(buf));
		var fast, slow;
		sig = HPF.ar(HPF.ar(sig, hp), hp);
		sig = LPF.ar(LPF.ar(sig, lp), lp);
		sig = BLowShelf.ar(sig, lowHz, 1, low);
		sig = BHiShelf.ar(sig, highHz, 1, high);
		// Punch: lift the moments the level is rising, or (under 0) hold them down.
		fast = Amplitude.ar(sig, 0.0005, 0.02);
		slow = Amplitude.ar(sig, 0.015, 0.12);
		sig = sig * ((fast + 1e-4) / (slow + 1e-4)).clip(0.3, 3.5).pow(punch);
		sig = sig * gain;
		// Drive: soft clipping, `drive` dB into it, at an unchanged small-signal level.
		sig = Select.ar(drive > 0, [sig,
			(sig * drive.dbamp).tanh * drive.neg.dbamp * (1 + (drive * 0.06))]);
		sig = sig * env;
		Out.ar(20, sig);
		Out.ar(22, sig * wet);
	}),
	// A slice of a stereo recording, straight to the output.
	SynthDef(\stereo, { |buf, start, dur, gain = 1, hp = 20, lp = 20000, att = 0.002, rel = 0.05,
		low = 0, lowHz = 150, high = 0, highHz = 3500, speed = 1|
		var env = EnvGen.ar(
			Env([0, 1, 1, 0], [att, (dur - att - rel).max(0.001), rel], [\sin, \lin, \sin]),
			doneAction: 2);
		var sig = PlayBuf.ar(2, buf, BufRateScale.kr(buf) * speed,
			startPos: start * BufSampleRate.kr(buf));
		sig = HPF.ar(HPF.ar(sig, hp), hp);
		sig = LPF.ar(LPF.ar(sig, lp), lp);
		sig = BLowShelf.ar(sig, lowHz, 1, low);
		sig = BHiShelf.ar(sig, highHz, 1, high);
		Out.ar(0, LeakDC.ar(sig * gain * env));
	}),
	// The wet share of every layer through a measured space.
	SynthDef(\space, { |spectrum, level = 1|
		Out.ar(20, PartConv.ar(In.ar(22), ~fft, spectrum, level));
	}),
	// The whole take: glue, a soft ceiling, no DC.
	SynthDef(\finish, { |thresh = 1, ratio = 1, clampTime = 0.004, relaxTime = 0.08,
		drive = 0, low = 0, high = 0|
		var sig = In.ar(20);
		sig = BLowShelf.ar(sig, 160, 1, low);
		sig = BHiShelf.ar(sig, 4000, 1, high);
		sig = Compander.ar(sig, sig, thresh, 1, ratio, clampTime, relaxTime);
		sig = Select.ar(drive > 0, [sig, (sig * drive.dbamp).tanh]);
		Out.ar(0, LeakDC.ar(sig));
	})
];

// Renders one take. `layers` is a list of Events:
//   src, start, dur  the slice, in seconds
//   at, db           when its hit lands in the take, and its peak level
//   speed            varispeed, as a tape
//   glide            what the speed is multiplied by at the end (under 1, a pass's
//                    pitch falls as it goes)
//   hp, lp, low, lowHz, high, highHz, punch, drive, att, rel   shaping
//   wet              its share sent to the space
// (Read `at` as l[\at]: Event has a method of that name, and l.at is always nil.)
// `finish`: dur, space (an impulse response's key), spaceDb, and the \finish
// controls.
~render = { |name, layers, finish|
	var score = Score.new, buffers = IdentityDictionary.new, next = 0, lead = 0.02, end;
	finish = finish ? ();
	~defs.do { |d| score.add([0, [\d_recv, d.asBytes]]) };
	layers.do { |l|
		if (buffers[l.src].isNil) {
			buffers[l.src] = next;
			score.add([0, [\b_allocRead, next, ~src +/+ l.src ++ ".wav"]]);
			next = next + 1;
		}
	};
	end = finish.dur ?? { layers.collect { |l| (l[\at] ? 0) + (l.dur / (l.speed ? 1)) }.maxItem + 0.1 };
	score.add([0, [\s_new, \finish, 1000, 1, 0] ++ finish.select { |v, k|
		#[thresh, ratio, clampTime, relaxTime, drive, low, high].includes(k) }.getPairs]);
	if (finish.space.notNil) {
		var frames = ~samples.(finish.space).size;
		var size = (frames / (~fft / 2)).ceil.asInteger * ~fft;
		score.add([0, [\b_allocRead, next, ~src +/+ finish.space ++ ".wav"]]);
		score.add([0, [\b_alloc, next + 1, size, 1]]);
		score.add([0, [\b_gen, next + 1, \PreparePartConv, next, ~fft]]);
		score.add([0, [\s_new, \space, 1001, 0, 0, \spectrum, next + 1,
			\level, (finish.spaceDb ? 0).dbamp]]);
	};
	layers.do { |l, i|
		var hit = ~hit.(l.src, l.start, l.dur), speed = l.speed ? 1;
		var from = l.start, wait = lead + (l[\at] ? 0) - (hit[0] / speed), dur = l.dur;
		// A slice whose run-up does not fit before the take starts loses it.
		if (wait < 0) { from = from - (wait * speed); dur = dur + (wait * speed); wait = 0 };
		score.add([wait, [\s_new, \layer, 2000 + i, 0, 0,
			\buf, buffers[l.src], \start, from, \dur, dur / speed, \speed, speed,
			\gain, (l.db ? 0).dbamp / hit[1]
		] ++ l.select { |v, k|
			#[hp, lp, att, rel, punch, low, lowHz, high, highHz, drive, wet, glide].includes(k) }.getPairs]);
	};
	~write.(score, name, end + lead, 1);
};

// Renders one stereo take from stereo recordings: no hits to line up, so `at`
// is when a slice starts, and `db` is its gain. `start`, `dur`, `speed`, `hp`,
// `lp`, `low`, `lowHz`, `high`, `highHz`, `att` and `rel` as in ~render.
~bed = { |name, layers, dur|
	var score = Score.new;
	~defs.do { |d| score.add([0, [\d_recv, d.asBytes]]) };
	layers.do { |l, i|
		score.add([0, [\b_allocRead, i, ~src +/+ l.src ++ ".wav"]]);
		score.add([l[\at] ? 0, [\s_new, \stereo, 2000 + i, 0, 0,
			\buf, i, \start, l.start, \dur, l.dur, \gain, (l.db ? 0).dbamp
		] ++ l.select { |v, k|
			#[hp, lp, att, rel, low, lowHz, high, highHz, speed].includes(k) }.getPairs]);
	};
	~write.(score, name, dur, 2);
};

// Runs a score without a sound card.
~write = { |score, name, end, channels|
	var osc = ~out +/+ name ++ ".osc", wav = ~out +/+ name ++ ".wav";
	score.add([end, [\c_set, 0, 0]]);
	score.sort;
	score.writeOSCFile(osc);
	("scsynth -N % _ % % WAV float -o % -i 0 -m 524288 -z 64 -R 0 -l 1 > /dev/null".format(
		osc.shellQuote, wav.shellQuote, ~rate, channels)).systemCmd;
	File.delete(osc);
	("rendered " ++ name).postln;
};
