# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "pyloudnorm>=0.1.1"]
# ///
"""Builds the game's voice: battle chatter, the radio, and the player's body.

Every line is the project owner's own recording (``tools/voice/<name>.flac``,
kept as recorded). This tool cleans each one (trims it, takes the room noise
out, evens it), then writes it twice when it is heard both ways:

- ``voice/<name>.ogg``: the voice in the world, dry. A player says it where
  they stand (`voice_lines.gd` plays it in 3D on the Voice bus).
- ``voice/radio_<name>.ogg``: the same line over a squad radio, as Call of
  Duty's teammates and command are heard: a 350 Hz to 3.2 kHz speaker band, a
  driven, squashed voice, the key's click and squelch before it, the
  receiver's hiss under it, and a walkie-talkie's end-of-transmission
  squelch after it. The squelches and the hiss are real CC0 recordings from
  Freesound, pinned by hash (``RADIO``); nothing is synthesized.

The body's sounds replace the takes the game already loads:
``player/heartbeat_N`` (beats cut out of the recorded heartbeat, taken down to
a thump) and ``player/breath_hurt_{in,out}_N`` (breaths cut out of the
recorded heavy breathing).

    uv run tools/build_voice_lines.py build
    uv run tools/build_voice_lines.py preview OUT_DIR

``preview`` writes one listening clip of every line, world then radio, at
the levels the game plays them. After a build, run
``godot --headless --path godot --import``.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recorded_audio as ra  # noqa: E402
from recorded_audio import AUDIO, RATE, freesound  # noqa: E402

VOICE = Path(__file__).resolve().parent / "voice"
CACHE = ra.CACHE

# --- The radio ----------------------------------------------------------------

RADIO = {
    # A transmitter keyed: a click and 85 ms of squelch.
    "key": freesound(
        522164,
        "magnuswaker",
        "Radio Buzz / Squelch 1",
        "https://cdn.freesound.org/previews/522/522164_11537497-hq.ogg",
        "6e50f3f0191d773f6302d3d500abe45ca638812c2ee611c072174834752bf094",
    ),
    # A walkie-talkie let go: a burst of squelch and the receiver's tick.
    "release": freesound(
        760245,
        "LukaCafuka",
        "Walkie-talkie end of transmission",
        "https://cdn.freesound.org/previews/760/760245_16236894-hq.ogg",
        "c1198be3b265bf3b1c34a24ad3ef60ecfaa3a7d51c2b108a2fd0156fcc79a375",
    ),
    # A receiver's open channel: the hiss under a transmission.
    "hiss": freesound(
        524204,
        "JovianSounds",
        "Radio Static",
        "https://cdn.freesound.org/previews/524/524204_9561949-hq.ogg",
        "26b5b456e1654d287b7c5253d87e6a92ab17a44ca2f2bd1be745c9db36569863",
    ),
}

# The speaker's band, Hz: a handheld radio's.
RADIO_LOW = 350.0
RADIO_HIGH = 3_200.0
# How hard the voice drives the radio (tanh), and the hiss under it (dB under
# the voice's loudness).
RADIO_DRIVE = 3.0
HISS_DB = -27.0
# Gaps, seconds: from the key's squelch to the first word, and from the last
# word to the release.
KEY_GAP = 0.07
RELEASE_GAP = 0.09
# Levels of the squelches against the voice's peak, dB.
KEY_DB = -4.0
RELEASE_DB = -7.0


# --- The lines ----------------------------------------------------------------


@dataclass(frozen=True)
class Line:
    """One voice line: where it is in its recording and how it is heard."""

    name: str
    # Its span in the recording, seconds (end 0: to the end); the edges are
    # then trimmed to the voice.
    start: float = 0.0
    end: float = 0.0
    # "world" (said where the player stands), "radio" (over the squad radio
    # only), or "both".
    heard: str = "both"
    # Loudness of the dry line and of the radio line, LUFS.
    lufs: float = -16.0
    radio_lufs: float = -17.0
    # High-pass for the dry line, Hz (a shout's breath and handling noise).
    hp: float = 90.0
    # Peak compression of the dry line: threshold under the peak (dB), ratio.
    squash_db: float = -14.0
    ratio: float = 3.0


LINES = [
    # Battle chatter: said in the world, and over the radio to the squad.
    # Each ends just after its last word: the phone's taps and its stop
    # chime come after.
    Line("on_me"),
    Line("reloading", end=3.0),
    Line("frag_out", end=2.25),
    Line("flashbang_out", end=1.2),
    Line("grenade_warning", end=1.3, lufs=-15.0),
    Line("taking_fire", end=0.9),
    Line("hit_hard", end=1.8),
    Line("enemy_down", end=0.6),
    # An effort: the "huh" of the recording, not the "hmm" after it.
    Line("jump_effort", 0.30, 0.70, heard="world", lufs=-21.0, hp=120.0),
    # Command, over the radio only.
    Line("time_almost_up", end=3.65, heard="radio"),
    Line("all_flags", end=4.35, heard="radio"),
    Line("streak_10", end=2.6, heard="radio"),
]

# The gate's reduction of steady noise, dB, and how far over the noise's own
# level a bin must be to pass untouched.
GATE_DB = -24.0
GATE_OVER = 2.0


# --- Cleaning -----------------------------------------------------------------


def read_line(name: str) -> np.ndarray:
    x = ra.read48(VOICE / f"{name}.flac")
    return x.mean(axis=1)


def gate(x: np.ndarray) -> np.ndarray:
    """Spectral gate: each frequency is turned down where it is no louder than
    the recording's own quiet (its noise floor, from the quietest tenth of
    frames). Phone takes carry a room at -45 dBFS; this takes it to -70."""
    n = 1024
    f, t, z = signal.stft(x, RATE, nperseg=n, noverlap=n * 3 // 4)
    mag = np.abs(z)
    frame = mag.sum(axis=0)
    quiet = mag[:, frame <= np.percentile(frame, 10)]
    floor = np.median(quiet, axis=1, keepdims=True) * GATE_OVER + 1e-9
    open_ = np.clip((mag / floor - 1.0) / 2.0, 0.0, 1.0)
    # Smooth the gate over time (40 ms) and frequency (3 bins), so it never
    # chirps.
    open_ = signal.convolve2d(open_, np.ones((3, 7)) / 21, mode="same", boundary="symm")
    gain = 10 ** (GATE_DB / 20) + (1 - 10 ** (GATE_DB / 20)) * open_
    _, y = signal.istft(z * gain, RATE, nperseg=n, noverlap=n * 3 // 4)
    return y[: len(x)]


def voiced_span(x: np.ndarray, under_db: float = -38.0) -> tuple[int, int]:
    """The first and last 10 ms frame within ``under_db`` of the peak frame."""
    w = RATE // 100
    k = len(x) // w
    rms = np.sqrt((x[: k * w].reshape(k, w) ** 2).mean(axis=1))
    loud = np.nonzero(20 * np.log10(rms / rms.max() + 1e-12) > under_db)[0]
    return int(loud[0] * w), int((loud[-1] + 1) * w)


def peaking(x: np.ndarray, hz: float, gain_db: float, q: float) -> np.ndarray:
    """RBJ peaking filter."""
    a = 10 ** (gain_db / 40)
    w = 2 * np.pi * hz / RATE
    al = np.sin(w) / (2 * q)
    b = [1 + al * a, -2 * np.cos(w), 1 - al * a]
    d = [1 + al / a, -2 * np.cos(w), 1 - al / a]
    return signal.lfilter(np.array(b) / d[0], np.array(d) / d[0], x)


def clean(line: Line) -> np.ndarray:
    """The dry line: cut, gated, trimmed to the voice, high-passed, evened,
    and set to its loudness."""
    x = read_line(line.name)
    a = int(line.start * RATE)
    b = int(line.end * RATE) if line.end else len(x)
    x = gate(x[a:b])
    s, e = voiced_span(x)
    # 30 ms before the first word (its breath), 150 ms after the last.
    x = x[max(0, s - int(0.03 * RATE)) : min(len(x), e + int(0.15 * RATE))]
    x = ra.band(x, line.hp, 0.0)
    # A phone's close mic is boomy and dull: less of 250 Hz, a little more air.
    x = ra.shelf(x, 250.0, -2.0, high=False)
    x = ra.shelf(x, 5_000.0, 2.0, high=True)
    x = ra.squash(x, line.squash_db, line.ratio, attack=0.004, release=0.12)
    x = ra.faded(x, 0.01, 0.08)
    return ra.limit(ra.at_lufs(x, line.lufs), -1.0)


def radio(dry: np.ndarray, line: Line, parts: dict[str, np.ndarray]) -> np.ndarray:
    """The line over the squad radio, keyed and released."""
    v = dry / np.abs(dry).max()
    v = ra.band(v, RADIO_LOW * 0.8, RADIO_HIGH * 1.2, order=2)
    v = peaking(v, 1_700.0, 5.0, 1.0)
    v = v / np.abs(v).max()
    v = np.tanh(RADIO_DRIVE * v) / np.tanh(RADIO_DRIVE)
    # The speaker: the band again, steeper, so the drive's harmonics stay in it.
    v = signal.sosfilt(
        signal.butter(4, [RADIO_LOW, RADIO_HIGH], "bandpass", fs=RATE, output="sos"), v
    )
    v = ra.squash(v, -18.0, 5.0, attack=0.002, release=0.06)
    v = v / np.abs(v).max()

    key = parts["key"] * 10 ** (KEY_DB / 20)
    release = parts["release"] * 10 ** (RELEASE_DB / 20)
    voice_at = len(key) + int(KEY_GAP * RATE)
    release_at = voice_at + len(v) + int(RELEASE_GAP * RATE)
    out = np.zeros(release_at + len(release))
    out[: len(key)] += key
    out[voice_at : voice_at + len(v)] += v
    out[release_at:] += release

    # The hiss runs from the key to the release, under the voice.
    span = release_at - int(0.02 * RATE)
    hiss = parts["hiss"]
    hiss = np.tile(hiss, span // len(hiss) + 1)[:span]
    voice_rms = np.sqrt(np.mean(v[np.abs(v) > 0.05] ** 2))
    hiss = hiss / np.sqrt(np.mean(hiss**2)) * voice_rms * 10 ** (HISS_DB / 20)
    out[:span] += ra.faded(hiss, 0.005, 0.03)

    out = ra.faded(out, 0.002, 0.02)
    return ra.limit(ra.at_lufs(out, line.radio_lufs), -1.0)


def radio_parts() -> dict[str, np.ndarray]:
    rec = ra.fetch_all(RADIO, CACHE, None)
    mono = {k: v.mean(axis=1) for k, v in rec.items()}

    def trimmed(x: np.ndarray, under_db: float) -> np.ndarray:
        s, e = voiced_span(x, under_db)
        return x[s:e]

    # Each squelch through the same speaker band as the voice, peak-normalised.
    key = trimmed(mono["key"], -40.0)
    key = ra.band(key, RADIO_LOW * 0.7, RADIO_HIGH * 1.6, order=2)
    key = ra.faded(key / np.abs(key).max(), 0.0005, 0.01)
    release = trimmed(mono["release"], -40.0)
    release = ra.band(release, RADIO_LOW * 0.7, RADIO_HIGH * 1.6, order=2)
    release = ra.faded(release / np.abs(release).max(), 0.0005, 0.03)
    hiss = ra.band(mono["hiss"], 800.0, 4_500.0, order=2)
    # The static's steadiest second, so the hiss holds one level.
    w = RATE // 20
    k = len(hiss) // w
    rms = np.sqrt((hiss[: k * w].reshape(k, w) ** 2).mean(axis=1))
    best = int(np.argmin([np.std(rms[i : i + 20]) for i in range(k - 20)]))
    hiss = hiss[best * w : best * w + RATE]
    hiss = ra.looped(hiss, 0.1)
    return {"key": key, "release": release, "hiss": hiss}


# --- The body -------------------------------------------------------------------

HEARTBEATS = 6
BREATHS = 4
# Zero crossings per sample over which a breath is one drawn in.
INHALE_CROSSINGS = 0.12


def beats() -> list[np.ndarray]:
    """Beats cut from the recorded heartbeat and taken down to a thump: the
    recording's taps are bright, a heart through the chest is not."""
    x = gate(read_line("heartbeat"))
    w = RATE // 200
    k = len(x) // w
    env = np.sqrt((x[: k * w].reshape(k, w) ** 2).mean(axis=1))
    peaks, _ = signal.find_peaks(env, height=env.max() * 0.25, distance=int(0.25 * 200))
    # The loudest, most even beats.
    order = sorted(peaks, key=lambda p: -env[p])[: HEARTBEATS + 2]
    order = sorted(order)[:HEARTBEATS]
    takes = []
    for p in order:
        a = max(0, p * w - int(0.01 * RATE))
        t = x[a : a + int(0.34 * RATE)]
        t = ra.band(t, 30.0, 0.0)
        # Two lows: a heart's thump under 120 Hz and its knock near 250 Hz.
        body = signal.sosfilt(signal.butter(4, 110.0, "low", fs=RATE, output="sos"), t)
        knock = signal.sosfilt(
            signal.butter(2, [180.0, 400.0], "bandpass", fs=RATE, output="sos"), t
        )
        t = body / np.abs(body).max() + 0.25 * knock / np.abs(knock).max()
        t = ra.faded(t, 0.002, 0.12)
        takes.append(ra.limit(ra.at_lufs(t, -20.0), -3.0))
    return takes


def breaths() -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Breaths in and out, cut from the recorded heavy breathing at its quiet
    gaps. An inhale is the noisier, brighter half."""
    x = gate(read_line("heavy_breathing"))
    x = ra.band(x, 120.0, 9_000.0)
    w = RATE // 50
    k = len(x) // w
    rms = np.sqrt((x[: k * w].reshape(k, w) ** 2).mean(axis=1))
    db = 20 * np.log10(rms / rms.max() + 1e-12)
    on = db > -26.0
    spans: list[tuple[int, int]] = []
    i = 0
    while i < k:
        if on[i]:
            j = i
            while j < k and on[j]:
                j += 1
            if j - i >= 8:
                spans.append((i * w, j * w))
            i = j
        else:
            i += 1
    ins, outs = [], []
    for a, b in spans:
        t = x[max(0, a - int(0.04 * RATE)) : b + int(0.08 * RATE)]
        # Air drawn in hisses (zero crossings); a breath out is voiced.
        crossings = float(np.mean(np.abs(np.diff(np.sign(t)))) / 2)
        print(f"  breath at {a / RATE:.2f} s: {crossings:.3f} crossings per sample")
        t = ra.faded(t, 0.03, 0.12)
        (ins if crossings > INHALE_CROSSINGS else outs).append(t)
    # Fill four of each with the same breath at a slightly different speed.
    if not ins or not outs:
        raise SystemExit(f"heavy_breathing: {len(ins)} breaths in, {len(outs)} out")

    # Four of each, the recording's breaths in turn, each at its own speed.
    def four(takes: list[np.ndarray], lufs: float) -> list[np.ndarray]:
        out = []
        for n in range(BREATHS):
            t = ra.varispeed(takes[n % len(takes)], [1.0, 1.04, 0.97, 1.07][n])
            out.append(ra.limit(ra.at_lufs(t, lufs), -2.0))
        return out

    return four(ins, -18.5), four(outs, -18.0)


# --- Commands -------------------------------------------------------------------


def build() -> None:
    parts = radio_parts()
    out = AUDIO / "voice"
    for line in LINES:
        dry = clean(line)
        if line.heard in ("world", "both"):
            ra.write_ogg(out / f"{line.name}.ogg", dry)
        if line.heard in ("radio", "both"):
            ra.write_ogg(out / f"radio_{line.name}.ogg", radio(dry, line, parts))
        print(f"  voice/{line.name}: {len(dry) / RATE:.2f} s, {line.heard}")
    for n, t in enumerate(beats(), 1):
        ra.write_ogg(AUDIO / f"player/heartbeat_{n}.ogg", t)
    ins, outs = breaths()
    for n, (a, b) in enumerate(zip(ins, outs), 1):
        ra.write_ogg(AUDIO / f"player/breath_hurt_in_{n}.ogg", a)
        ra.write_ogg(AUDIO / f"player/breath_hurt_out_{n}.ogg", b)
    print("  player: heartbeat, breath_hurt")


def preview(out: Path) -> None:
    """Every line: dry, then over the radio, at the game's play level."""
    parts = radio_parts()
    clip: list[np.ndarray] = []
    for line in LINES:
        dry = clean(line)
        if line.heard in ("world", "both"):
            clip += [dry, ra.silence(0.6)]
        if line.heard in ("radio", "both"):
            clip += [radio(dry, line, parts), ra.silence(0.9)]
    ra.write_mp3(out / "voice_lines.mp3", np.concatenate(clip))
    beat = beats()
    heart = ra.mixdown([(i * 0.75, beat[i % len(beat)]) for i in range(12)])
    ins, outs = breaths()
    gasp = ra.mixdown(
        [(i * 1.1, ins[i % 4]) for i in range(5)] + [(i * 1.1 + 0.5, outs[i % 4]) for i in range(5)]
    )
    ra.write_mp3(out / "body.mp3", np.concatenate([heart, ra.silence(0.6), gasp]))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("build")
    pv = commands.add_parser("preview")
    pv.add_argument("out", type=Path)
    args = p.parse_args()
    if args.command == "build":
        build()
    else:
        preview(args.out)


if __name__ == "__main__":
    main()
