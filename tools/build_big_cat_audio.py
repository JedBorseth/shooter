#!/usr/bin/env python3
"""Build the Big Cat boss's sounds from real, freely licensed recordings.

Every shipped sound layers a house-cat recording with a big-cat (lion, tiger)
or impact recording, pitched down 3-7 semitones with ffmpeg's `asetrate`
(+ `atempo` when a layer must not stretch), then trimmed, loudness-normalised
(loudnorm I=-18, TP=-1.5; the arrival sting -16), and encoded as Ogg Vorbis,
mono 48 kHz (the sting stays stereo). No audio is synthesized: every layer is
a cut of a real recording listed in SOURCES with its SHA-256.

Raw downloads live OUTSIDE the repo, by default in /tmp/big_cat_audio_raw/
(override with BIG_CAT_RAW_DIR). Download them once with the URLs in SOURCES
below (hashes are verified before building), then run:

    python3 tools/build_big_cat_audio.py

Outputs land in godot/assets/audio/zombies/big_cat/, and listening clips
(one MP3 per category plus all.mp3) in /tmp/big_cat_audio_listen/.
"""

import hashlib
import math
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "godot" / "assets" / "audio" / "zombies" / "big_cat"
RAW = Path(os.environ.get("BIG_CAT_RAW_DIR", "/tmp/big_cat_audio_raw"))
LISTEN = Path(os.environ.get("BIG_CAT_LISTEN_DIR", "/tmp/big_cat_audio_listen"))
WORK = RAW / "work"

# Every original download: name in RAW, source URL, author, licence, SHA-256.
SOURCES = {
    "lion_sound_effect.wav": (
        "https://commons.wikimedia.org/wiki/File:Lion_sound_effect.wav",
        "Zagzav12", "CC0", "93406c84d9305022bd50b0a420b5dd59b71bd7a31a0723f800cad540444f57b5",
    ),
    "lion_raring_tamilnadu.ogg": (
        "https://commons.wikimedia.org/wiki/File:Lion_raring-sound1TamilNadu178.ogg",
        "தகவலுழவன் (Wikimedia Commons)", "Public domain",
        "ab237d0f960e83412251d0c11f69959f3c2e8d3b14595f7181c3056f7fa18bf7",
    ),
    "angry_tiger.wav": (
        "https://commons.wikimedia.org/wiki/File:439280_schots_angry-tiger.wav",
        "schots", "CC0", "497b4584308d85e2ba96c1e4281413bf2e6e72c831f73a6ce1646657bcee7f66",
    ),
    "grizzly_roar_001.mp3": (
        "https://commons.wikimedia.org/wiki/File:Yellowstone_sound_library_-_Grizzly_Bears_Roar_-_001.mp3",
        "NPS & MSU Acoustic Atlas / Jennifer Jerrett", "Public domain",
        "d51c07891cb576bbd62bae39fbd716183c9bf2eef79dc79e081e9b47c790dc63",
    ),
    "cat_hissing.wav": (
        "https://commons.wikimedia.org/wiki/File:Cat_hissing_-_Zabuhailo.wav",
        "Zabuhailo", "CC0", "ffbc639ecce3731c33f89da5b5fb6a829b7f8df916ce6ac7d628e79dd062d304",
    ),
    "meow_pleading.oga": (
        "https://commons.wikimedia.org/wiki/File:Meow_of_a_pleading_cat.oga",
        "Heismark", "Public domain",
        "fdbfa1c5d5f7f18b5713bd58d50387a008133ca5e84606757898228b3521a2ff",
    ),
    "meow_siamese.wav": (
        "https://commons.wikimedia.org/wiki/File:Meow_of_a_Siamese_cat_-_freemaster2.wav",
        "freemaster2", "CC0", "c5ae80383913b599b697bdb03481807dce908b44497f68583183530c6490f9d4",
    ),
    "meow_greek.flac": (
        "https://commons.wikimedia.org/wiki/File:2015-11-24.νιαούρισμα.Νιάου.noise_reduced.flac",
        "Tsester", "CC0", "5672d956e6eee58e4d5c54f645ed38df480e77693a95cd537b5464145c68fae0",
    ),
    "mystery_sting.mp3": (
        "https://commons.wikimedia.org/wiki/File:Mystery_Sting_%28ISRC_USUAN1100430%29.mp3",
        "Kevin MacLeod", "CC BY 3.0", "e0677f794bdf40d21cfccd3adbfad5b02edc751f944ccfac2af0a734463c9f23",
    ),
    "cartoon_punch_slowed.ogg": (
        "https://commons.wikimedia.org/wiki/File:Cartoon_Punch_Slowed.ogg",
        "unknown (Wikimedia Commons marks it CC0)", "CC0",
        "6ebf620a87548fe9ec3b71ed122a97b19c9c258b6816b195f51cbeed7a06e902",
    ),
    "cat_mewfood.wav": (
        "https://opengameart.org/content/cat-purr-meow",
        "Kerzoven", "CC0", "3550f080882b52e236c8810a353756b2e0395fb7dadf0aeface0a06893cd181f",
    ),
    "cat_mewpurr.wav": (
        "https://opengameart.org/content/cat-purr-meow",
        "Kerzoven", "CC0", "a58487959ee00c812f9f02ca822a668173bcf04a98c6dd98a902514a1d3994ea",
    ),
    "cat_mewpurr2.wav": (
        "https://opengameart.org/content/cat-purr-meow",
        "Kerzoven", "CC0", "918a896111936f3f6316d1cc7fd64aa1ef0a31a4162dfcbe02c058758b0f2458",
    ),
    "cat_purractive_loop.wav": (
        "https://opengameart.org/content/cat-purr-meow",
        "Kerzoven", "CC0", "5b41fbabf4a43e526face6922a74a1fa2d1930d0901e0df590989bf7d68cc97a",
    ),
    "cat_purrsleepy_loop.wav": (
        "https://opengameart.org/content/cat-purr-meow",
        "Kerzoven", "CC0", "7f06368e25e6a7aec9b106c3e2915f236b3fa10b41781733ecc8a1866fc749b9",
    ),
    "cat_softmew.wav": (
        "https://opengameart.org/content/cat-purr-meow",
        "Kerzoven", "CC0", "7de9fed4401b677ccbf072781182857d875093a8e9b5727fc21b38028cfd5a90",
    ),
    "meow_ignasd.ogg": (
        "https://opengameart.org/content/meow",
        "IgnasD", "CC0", "ae35c578eb7e7bc33d1dc7b2532cf4cdc8dac27f8cf28c6d574fb3027be83d5f",
    ),
    "catsfx_1.wav": (
        "https://opengameart.org/content/cat-sfx",
        "SteveSmith", "CC BY 3.0", "5c2f2ca3c152602535cba030334c589131d5dae1aa649da135b1bde2fd919a32",
    ),
    "catsfx_2.wav": (
        "https://opengameart.org/content/cat-sfx",
        "SteveSmith", "CC BY 3.0", "8991405bc8bd6142ac40807da3a3bffaab9a6dc513f3b54f4c2375b4a5481a01",
    ),
    "catsfx_3.wav": (
        "https://opengameart.org/content/cat-sfx",
        "SteveSmith", "CC BY 3.0", "571c53973e889350cd2685ca1a36cc06dfb8038e83d21f23cc22674e09b7a13c",
    ),
    "catsfx_4.wav": (
        "https://opengameart.org/content/cat-sfx",
        "SteveSmith", "CC BY 3.0", "b6b76d621537dd4175bca5569523475974e2d26e653aa4d1deb0af323aaee329",
    ),
    "catsfx_5.wav": (
        "https://opengameart.org/content/cat-sfx",
        "SteveSmith", "CC BY 3.0", "72e7cfa9dd8d3beeb754c7084e5ed92f4f565a851c906f002f53a5e29566ab30",
    ),
    "catsfx_6.wav": (
        "https://opengameart.org/content/cat-sfx",
        "SteveSmith", "CC BY 3.0", "f5945e4e582890604a10346ed3b0415c30bcdccd2240e9a1760a71771a166198",
    ),
    "catsfx_7.wav": (
        "https://opengameart.org/content/cat-sfx",
        "SteveSmith", "CC BY 3.0", "80dde593cd3ea081a89373e557d9990b240de85f08bb6f852aef66512ade30a9",
    ),
    "catsfx_8.wav": (
        "https://opengameart.org/content/cat-sfx",
        "SteveSmith", "CC BY 3.0", "89c8edaec94f6cfc7e0e8711772085ed45c3423eed6d9a8fbcaec36403f19712",
    ),
    "air_whoosh.wav": (
        "https://opengameart.org/content/air-whoosh",
        "pyranostudios", "CC0", "d3fbff5bb78b289af16b2dfa29083f07ef83b0cbaff4514c48dfda16d082b468",
    ),
    "swoshes.7z": (
        "https://opengameart.org/content/swish-bamboo-stick-weapon-swhoshes",
        "qubodup", "CC0", "2d55b26f918a4d8042e2c97a4db81392757195f5aaac9039f5ec2c557b6f11f2",
    ),
    "wood_crack.7z": (
        "https://opengameart.org/content/35-wooden-crackshitsdestructions",
        "Independent.nu", "CC0", "2f9723be0147c32ea07db8ef7406229fb8f1a6ce8feabdf0dbf2dc5ee2aacd1a",
    ),
    "break_crunch.7z": (
        "https://opengameart.org/content/5-break-crunch-impacts",
        "Independent.nu", "CC0", "354f0eabcc1a32ab2077b13fd90677c01e9918164f6673c0523b30c755b655fb",
    ),
    "qubodup_impact.7z": (
        "https://opengameart.org/content/impact",
        "qubodup", "CC0", "98d72b55d6f78a32072439ed4d052fc43fdd80b8b409d18a9bb3150fc2ccd97b",
    ),
}

# Archive members the recipes cut from, extracted from the .7z packs above.
ARCHIVE_MEMBERS = {
    "swoshes/swosh-28.flac": "swoshes.7z",
    "swoshes/swosh-41.flac": "swoshes.7z",
    "swoshes/swosh-23.flac": "swoshes.7z",
    "wood_crack/wood_impact/crack03.mp3.flac": "wood_crack.7z",
    "wood_crack/wood_impact/crack07.mp3.flac": "wood_crack.7z",
    "wood_crack/wood_impact/impactwood01.mp3.flac": "wood_crack.7z",
    "wood_crack/wood_impact/impactwood02.mp3.flac": "wood_crack.7z",
    "wood_crack/wood_impact/impactwood03.mp3.flac": "wood_crack.7z",
    "wood_crack/wood_impact/impactwood04.mp3.flac": "wood_crack.7z",
    "wood_crack/wood_impact/impactwood06.mp3.flac": "wood_crack.7z",
    "wood_crack/wood_impact/impactwood21.mp3.flac": "wood_crack.7z",
    "break_crunch/impcrunch/impactcrunch02.mp3.flac": "break_crunch.7z",
    "qubodup_impact/qubodupImpact/qubodupImpactMeat01.ogg": "qubodup_impact.7z",
    "qubodup_impact/qubodupImpact/qubodupImpactMeat02.ogg": "qubodup_impact.7z",
}


def layer(src, offset, duration, semitones, gain_db=0.0, atempo=None,
          lowpass=None, highpass=None, delay=0.0, fade_out=None):
    """One real-recording cut, pitched down `semitones` with asetrate."""
    return dict(src=src, offset=offset, duration=duration, semitones=semitones,
                gain_db=gain_db, atempo=atempo, lowpass=lowpass, highpass=highpass,
                delay=delay, fade_out=fade_out)


# Recipe = (shipped name, layers, max_seconds, mode) with mode "stereo" only
# for the sting. `max_seconds` trims the mix; the sting gets fade-outs instead.
RECIPES = [
    ("arrival_roar", [
        layer("lion_sound_effect.wav", 8.36, 3.7, -5, -2),
        layer("angry_tiger.wav", 26.0, 3.6, -3, -6),
        layer("catsfx_4.wav", 0, 2.46, -4, -9, delay=0.25),
    ], 5.2, {}),
    ("growl_1", [
        layer("angry_tiger.wav", 10.0, 3.4, -4, -1, lowpass=4000),
        layer("catsfx_3.wav", 0, 2.0, -5, -9, delay=0.4),
    ], 4.5, {}),
    ("growl_2", [
        layer("angry_tiger.wav", 18.0, 1.6, -5, -1, lowpass=4000),
        layer("grizzly_roar_001.mp3", 3.34, 2.2, -3, -13, lowpass=2000, delay=0.2),
    ], 3.5, {}),
    ("growl_3", [
        layer("angry_tiger.wav", 23.3, 2.0, -6, -1, lowpass=4000),
        layer("catsfx_6.wav", 0, 1.38, -6, -10, delay=0.3),
    ], 3.6, {}),
    ("hiss_1", [
        layer("cat_hissing.wav", 0, 2.31, -3, 0),
    ], 3.0, {}),
    ("hiss_2", [
        layer("cat_hissing.wav", 0, 2.31, -5, 0),
        layer("angry_tiger.wav", 15.3, 1.4, -4, -13, lowpass=3000, delay=0.3),
    ], 3.4, {}),
    ("yowl", [
        layer("catsfx_4.wav", 0, 2.46, -4, 0, atempo=0.9),
        layer("angry_tiger.wav", 26.0, 2.6, -3, -9),
        layer("lion_sound_effect.wav", 8.36, 2.5, -6, -10, delay=0.3),
    ], 4.4, {}),
    ("swipe_whoosh_1", [
        layer("swoshes/swosh-28.flac", 0, 1.53, -3, 0, lowpass=3200),
    ], 2.1, {}),
    ("swipe_whoosh_2", [
        layer("swoshes/swosh-41.flac", 0, 1.43, -4, 0, lowpass=2600),
    ], 2.0, {}),
    ("footstep_1", [
        layer("wood_crack/wood_impact/impactwood01.mp3.flac", 0, 1.3, -5, 0, lowpass=500),
        layer("cartoon_punch_slowed.ogg", 0, 0.8, -3, -7, lowpass=240),
    ], 1.8, {}),
    ("footstep_2", [
        layer("wood_crack/wood_impact/impactwood02.mp3.flac", 0, 1.3, -5, 0, lowpass=500),
        layer("cartoon_punch_slowed.ogg", 0.2, 0.8, -3, -7, lowpass=240),
    ], 1.8, {}),
    ("footstep_3", [
        layer("wood_crack/wood_impact/impactwood03.mp3.flac", 0, 1.3, -6, 0, lowpass=450),
        layer("cartoon_punch_slowed.ogg", 0, 0.8, -3, -6, lowpass=240),
    ], 1.8, {}),
    ("footstep_4", [
        layer("wood_crack/wood_impact/impactwood04.mp3.flac", 0, 1.3, -4, 0, lowpass=550),
        layer("cartoon_punch_slowed.ogg", 0.15, 0.8, -3, -6, lowpass=240),
    ], 1.8, {}),
    ("pounce_land", [
        layer("wood_crack/wood_impact/impactwood06.mp3.flac", 0, 2.2, -6, 0, lowpass=900),
        layer("cartoon_punch_slowed.ogg", 0, 1.0, -4, -6, lowpass=280),
    ], 3.0, {}),
    ("smash_wood", [
        layer("wood_crack/wood_impact/crack03.mp3.flac", 0, 2.5, -3, 0),
        layer("wood_crack/wood_impact/crack07.mp3.flac", 0, 2.0, -5, -5, delay=0.05),
    ], 3.0, {}),
    ("hurt_1", [
        layer("catsfx_5.wav", 0, 1.25, -3, 0),
    ], 1.8, {}),
    ("hurt_2", [
        layer("catsfx_2.wav", 0, 1.15, -5, 0),
    ], 1.7, {}),
    ("hurt_3", [
        layer("catsfx_7.wav", 0, 1.08, -4, 0),
    ], 1.6, {}),
    ("weakspot_hit", [
        layer("qubodup_impact/qubodupImpact/qubodupImpactMeat01.ogg", 0, 0.5, -3, 0, atempo=0.85),
        layer("qubodup_impact/qubodupImpact/qubodupImpactMeat02.ogg", 0, 0.5, -4, -4, atempo=0.85, delay=0.04),
        layer("break_crunch/impcrunch/impactcrunch02.mp3.flac", 0, 0.5, -3, -7, lowpass=3000),
    ], 1.2, {}),
    ("death", [
        layer("lion_raring_tamilnadu.ogg", 0, 4.2, -3, 0),
        layer("catsfx_3.wav", 0, 2.0, -5, -5, delay=0.6),
        layer("wood_crack/wood_impact/impactwood02.mp3.flac", 0, 1.3, -4, -6, lowpass=700, delay=3.0),
    ], 5.5, {}),
    ("purr_loop", [
        layer("cat_purractive_loop.wav", 0, 7.2, -3, 0),
    ], 6.0, {}),
    ("arrival_sting", [
        layer("mystery_sting.mp3", 0, 8.0, 0, 0),
    ], 8.0, {"stereo": True, "fade_out": 1.6, "loudnorm_i": -16}),
]


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_archives():
    for member, archive in sorted(ARCHIVE_MEMBERS.items()):
        target = RAW / member
        if target.exists():
            continue
        subprocess.run(["7z", "x", "-y", f"-o{RAW}", str(RAW / archive)],
                       check=True, stdout=subprocess.DEVNULL)


def verify():
    bad = []
    for name, (_url, _author, _licence, digest) in SOURCES.items():
        path = RAW / name
        if not path.exists() or sha256(path) != digest:
            bad.append(name)
    if bad:
        sys.exit("Missing or changed downloads (see SOURCES in the script and "
                 f"godot/assets/audio/zombies/big_cat/SOURCES.md): {', '.join(bad)}")


def layer_filter(l):
    """asetrate pitch-down + aresample to 48 kHz, then optional shaping."""
    rate = 48000
    new_rate = int(rate * 2 ** (l["semitones"] / 12))
    f = [f"asetrate={new_rate}", f"aresample={rate}"]
    if l["atempo"]:
        f.append(f"atempo={l['atempo']}")
    if l["lowpass"]:
        f.append(f"lowpass=f={l['lowpass']}")
    if l["highpass"]:
        f.append(f"highpass=f={l['highpass']}")
    if l["gain_db"]:
        f.append(f"volume={l['gain_db']}dB")
    return ",".join(f)


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)


def build(name, layers, max_seconds, mode):
    stereo = mode.get("stereo", False)
    channels = 2 if stereo else 1
    out_path = OUT / f"{name}.ogg"

    if len(layers) == 1:
        l = layers[0]
        chain = [f"atrim=start={l['offset']}:end={l['offset'] + l['duration']}",
                 layer_filter(l)]
        if mode.get("fade_out"):
            d = mode["fade_out"]
            chain += [f"afade=t=out:st={max_seconds - d}:d={d}"]
        chain += ["silenceremove=start_periods=1:start_threshold=-45dB"]
        # Pad short cuts so loudnorm has its 3 s of integration to measure.
        chain += [f"apad=whole_dur={max(3.0, max_seconds + 0.1):g}",
                  f"loudnorm=I={mode.get('loudnorm_i', -18)}:TP=-1.5:LRA=11",
                  f"atrim=end={max_seconds}"]
        chain += [f"aformat=channel_layouts={'stereo' if stereo else 'mono'}:sample_rates=48000"]
        run(["ffmpeg", "-y", "-i", str(RAW / l["src"]), "-af", ",".join(chain),
             "-c:a", "libvorbis", "-q:a", "7", str(out_path)])
        return

    # Multi-layer: cut and pitch every layer to wav, then amix.
    inputs, filtergraph = [], []
    for i, l in enumerate(layers):
        inputs += ["-ss", str(l["offset"]), "-t", str(l["duration"]), "-i", str(RAW / l["src"])]
        filters = [f"asetrate={int(48000 * 2 ** (l['semitones'] / 12))}",
                   "aresample=48000"]
        if l["atempo"]:
            filters.append(f"atempo={l['atempo']}")
        if l["lowpass"]:
            filters.append(f"lowpass=f={l['lowpass']}")
        if l["highpass"]:
            filters.append(f"highpass=f={l['highpass']}")
        if l["gain_db"]:
            filters.append(f"volume={l['gain_db']}dB")
        if l["delay"]:
            ms = int(l["delay"] * 1000)
            filters.append(f"adelay={ms}|{ms}" if stereo else f"adelay={ms}")
        if l["fade_out"]:
            filters.append(f"afade=t=out:st={l['duration'] - l['fade_out']}:d={l['fade_out']}")
        filtergraph.append(f"[{i}:a]" + ",".join(filters) + f"[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(layers)))
    tail = f"amix=inputs={len(layers)}:normalize=0"
    filtergraph.append(mix + tail + "[mix]")
    tail = "[mix]"
    if mode.get("fade_out"):
        d = mode["fade_out"]
        filtergraph.append(f"{tail}afade=t=out:st={max_seconds - d}:d={d}[mix]")
        tail = "[mix]"
    filtergraph.append(f"{tail}silenceremove=start_periods=1:start_threshold=-45dB[mix]")
    filtergraph.append(f"{tail}apad=whole_dur={max(3.0, max_seconds + 0.1):g},"
                       f"loudnorm=I={mode.get('loudnorm_i', -18)}:TP=-1.5:LRA=11,"
                       f"atrim=end={max_seconds}[mix]")
    filtergraph.append(f"{tail}aformat=channel_layouts="
                       f"{'stereo' if stereo else 'mono'}:sample_rates=48000[out]")
    run(["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filtergraph),
         "-map", "[out]", "-c:a", "libvorbis", "-q:a", "7", str(out_path)])


def describe(layers, max_seconds, mode):
    bits = []
    for l in layers:
        bit = f"{Path(l['src']).stem} {l['offset']:g}+{l['duration']:g}s"
        if l["semitones"]:
            bit += f" {l['semitones']:+d} st"
        if l["gain_db"]:
            bit += f" {l['gain_db']:+d} dB"
        if l["lowpass"]:
            bit += f" LP{l['lowpass']}"
        if l["atempo"]:
            bit += f" atempo {l['atempo']}"
        if l["delay"]:
            bit += f" +{l['delay']:g}s"
        bits.append(bit)
    text = "; ".join(bits)
    if mode.get("loop"):
        text += f"; self-crossfade {mode['loop']:g}s into a seamless loop"
    if mode.get("fade_out"):
        text += f"; {mode['fade_out']:g}s fade-out"
    text += f"; loudnorm I={mode.get('loudnorm_i', -18)}"
    text += "; trim "
    text += f"{max_seconds:g}s"
    text += ("; Ogg Vorbis stereo 48 kHz" if mode.get("stereo")
             else "; Ogg Vorbis mono 48 kHz")
    return text


def sources_rows():
    rows = []
    for name, layers, max_seconds, mode in RECIPES:
        src_rows, seen = [], set()
        for l in layers:
            key = l["src"]
            if key in seen:
                continue
            seen.add(key)
            archive = ARCHIVE_MEMBERS.get(key)
            if archive:
                _url, author, licence, digest = SOURCES[archive]
                original = f"`{key}` (in `{archive}`)"
            else:
                _url, author, licence, digest = SOURCES[key]
                original = f"`{key}`"
            url = SOURCES[archive][0] if archive else SOURCES[key][0]
            src_rows.append((url, author, licence, original, digest))
        rows.append((f"{name}.ogg", src_rows, describe(layers, max_seconds, mode)))
    return rows


def write_sources_md():
    lines = [
        "# Big Cat boss — sound sources and processing",
        "",
        "Every shipped sound layers real recordings (a house cat against a big cat",
        "or an impact), pitched down 3–7 semitones with ffmpeg `asetrate`, trimmed,",
        "and loudness-normalised. Nothing is synthesized or taken from a commercial",
        "game. Rebuild everything from the raw downloads with",
        "`python3 tools/build_big_cat_audio.py` (raw files live outside the repo,",
        "by default in `/tmp/big_cat_audio_raw/`; the script verifies every",
        "SHA-256 below).",
        "",
        "| Shipped file | Sources (author, licence, original file, SHA-256) | Processing |",
        "| --- | --- | --- |",
    ]
    for name, src_rows, processing in sources_rows():
        cell = "<br>".join(
            f"[{original}]({url}) — {author}, {licence}, SHA-256 `{digest}`"
            for url, author, licence, original, digest in src_rows)
        lines.append(f"| `{name}` | {cell} | {processing} |")
    OUT.joinpath("SOURCES.md").write_text("\n".join(lines) + "\n")


CATEGORIES = [
    ("arrival", ["arrival_roar", "arrival_sting"]),
    ("growl", ["growl_1", "growl_2", "growl_3"]),
    ("hiss", ["hiss_1", "hiss_2"]),
    ("yowl", ["yowl"]),
    ("swipe", ["swipe_whoosh_1", "swipe_whoosh_2"]),
    ("footstep", ["footstep_1", "footstep_2", "footstep_3", "footstep_4"]),
    ("pounce", ["pounce_land"]),
    ("smash", ["smash_wood"]),
    ("hurt", ["hurt_1", "hurt_2", "hurt_3"]),
    ("weakspot", ["weakspot_hit"]),
    ("death", ["death"]),
    ("purr", ["purr_loop"]),
]


def listening_clips():
    LISTEN.mkdir(parents=True, exist_ok=True)
    for category, names in CATEGORIES:
        files = [str(OUT / f"{n}.ogg") for n in names]
        out = LISTEN / f"{category}.mp3"
        run(["ffmpeg", "-y", *sum((["-i", f] for f in files), []),
             "-filter_complex",
             f"{''.join(f'[{i}:a]' for i in range(len(files)))}concat=n={len(files)}:v=0:a=1,"
             "aformat=channel_layouts=mono:sample_rates=44100",
             "-c:a", "libmp3lame", "-q:a", "4", str(out)])
    # all.mp3: every shipped sound in recipe order, 1 s of silence between.
    files = [str(OUT / f"{n}.ogg") for _c, ns in CATEGORIES for n in ns]
    inputs = sum((["-i", f] for f in files), [])
    graph = ";".join(
        f"[{i}:a]aformat=channel_layouts=mono:sample_rates=44100,apad=pad_dur=1[f{i}]"
        for i in range(len(files)))
    graph += ";" + "".join(f"[f{i}]" for i in range(len(files))) \
        + f"concat=n={len(files)}:v=0:a=1[out]"
    run(["ffmpeg", "-y", *inputs, "-filter_complex", graph, "-map", "[out]",
         "-c:a", "libmp3lame", "-q:a", "4", str(LISTEN / "all.mp3")])


def main():
    verify()
    extract_archives()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, layers, max_seconds, mode in RECIPES:
        build(name, layers, max_seconds, mode)
    write_sources_md()
    listening_clips()
    print(f"Done: {len(RECIPES)} sounds in {OUT}, clips in {LISTEN}")


if __name__ == "__main__":
    main()
