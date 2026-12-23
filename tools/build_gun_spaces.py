# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "remotezip>=0.12", "pyloudnorm>=0.1.1", "numba>=0.60"]
# ///
"""Builds every gunshot the way Call of Duty layers one, from real recordings.

A modern Call of Duty gun is a stack of recordings, each doing one job, glued by
compression. Each gun here (``gun_recipes.GUNS``) gets:

- ``snap_N.wav``: the crack, the first 14 to 34 ms of the shot. The muzzle of the
  gun's own recording, over a bed of close-mic'd shots, saturated and EQ'd.
- ``body_N.wav``: what the shot has left after the crack (150 to 500 ms), and the
  thump under it: the low end of a cannon, a tank gun, an explosion, or a heavy
  suppressed rifle, sped up to the gun's size.
- ``tail_<space>_N.ogg`` for ``open``, ``walls``, ``small`` and ``hall``: the shot
  fired through a real measured space (an impulse response), and outdoors the
  gun's own recorded echo over the rumble of a distant explosion.
- ``mech_N.wav`` and ``last_N.wav``: the bolt or slide going back and coming home
  at the gun's own speed, and on the last round slamming back and staying there.
- ``sup_N.wav``: the shot through a suppressor, from recordings of suppressed
  guns; it plays in place of ``snap``.
- ``mid_N.ogg`` and ``far_N.ogg``: the shot from down the range, for other
  players' fire.

How one is made: each band of the bed is levelled (its own envelope divided out)
and given one hold and one fall, short in the highs and long in the lows, so
rounds run together below and stay apart above, where a footstep is heard. Then
saturation per band, the crack on top, the EQ that ``match`` found, and a soft
clip. The engine crosses the crack and the body over at equal power because it
picks their takes apart.

Nothing is synthesized: every layer is a recording, or a recording through a
recorded space. The last-rounds ring (``hollow``) and foley are other tools'.

Sources, all CC0 but some spaces (``IRS``) and all pinned by hash: bart's Free
Firearm Sound Library raw tracks (``build_weapon_audio.RAW_SHA256``), Freesound
(``gun_recipes.FREESOUND``), and OpenAIR's impulse responses. Credits are in
``godot/assets/CREDITS.md``.

    uv run tools/build_gun_spaces.py build [--only m4,ak47] [--cache DIR] [--out DIR]
    uv run tools/build_gun_spaces.py match m4 --refs DIR [--cache DIR]
    uv run tools/build_gun_spaces.py match m4 --suppressed --refs DIR

``match`` renders a spray as the game plays it (``audio_preview``), compares its
third octaves with clips of the gun's Call of Duty counterpart, and prints the EQ
and thump level that close the gap, for its recipe. The clips are for measuring
only: they are never committed, shipped or sampled. After a build, import
(``godot --editor --path godot --import``), run
``godot/tests/gun_levels_test.gd`` and set the levels it prints in the view scene.
"""

from __future__ import annotations

import argparse
import functools
import hashlib
import sys
import tempfile
import urllib.request
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_weapon_audio as bwa
import recorded_audio
from gun_recipes import FREESOUND, GUNS, Action, Gun, Shot, Suppressed

RATE = 48_000
WEAPONS = bwa.WEAPONS
CACHE = Path.home() / ".cache" / "shooter-weapon-foley"
FREESOUND_CACHE = recorded_audio.CACHE
IR_CACHE = Path.home() / ".cache" / "shooter-gun-spaces"
SPACES = ("open", "walls", "small", "hall")
# Third-octave bands from 40 Hz to 16 kHz: the resolution of the match.
CENTERS = 1000 * 2.0 ** (np.arange(-14, 13) / 3)
# The bands a shot's envelope and saturation are shaped in (Hz between them).
EDGES = (180.0, 700.0, 2500.0)
TAKES = 8
SUPPRESSED_TAKES = 5
ACTION_TAKES = 6
LAST_TAKES = 3
DISTANT_TAKES = 4
# The view scenes play the tails this far over the close layer (`tail_db` is
# `snap_db` + 8), so their files need no more than full scale.
TAIL_OVER_SNAP_DB = 8.0
# What a build writes, and so replaces.
LAYERS = ("snap", "body", "tail", "mech", "last", "sup", "mid", "far")

IR_URL = "https://webfiles.york.ac.uk/OPENAIR/IRs/"


@dataclass(frozen=True)
class Ir:
    """A measured space from OpenAIR: its path under ``IR_URL``, pinned hash,
    and an optional decay window (seconds of T60 the window adds, 0 = none)."""

    path: str
    sha256: str
    licence: str
    shorten: float = 0.0


IRS = {
    # Abies Grandis forest, Wheldrake Wood, York (CC BY 4.0).
    "forest": Ir(
        "wheldrake-wood/IR_SF/S2R1_SF.wav",
        "6221cbff12ca9dc816279bc4da959f68d41725ef06893c8805c285ca91efba5b",
        "CC BY 4.0",
    ),
    # The Creswell Crags limestone gorge, outdoors (CC BY-SA).
    "gorge": Ir(
        "creswell-crags/b-format/5_r_rhcmouth_s_rhcpath.wav",
        "28837e15e90ba608deef71e37b83d4dd2f617b5fd4fff635c88f325e37cb9432",
        "CC BY-SA 3.0",
    ),
    # Genesis 6 studio live room, York, 35 m³ (public domain).
    "room": Ir(
        "genesis-6-studio-live-room-drum-set/b-format/kick_ir.wav",
        "df72fba0984c52194d96b63ddacd61265c9d303b60c3798b6d4403a4c4221db5",
        "Public domain",
    ),
    # Falkland Palace bottle dungeon, a small stone vault (CC BY-SA). Its own
    # 1-2 s ring is a vault's, not a room's: windowed to about 0.8 s.
    "vault": Ir(
        "falkland-palace-bottle-dungeon/b-format/bottledungeon1_sf_edited.wav",
        "af72968f633060f6acf96252f760ce461121c02412c532f83d342e2ecfa0f775",
        "CC BY-SA 3.0",
        shorten=1.4,
    ),
    # R1 nuclear reactor hall, Stockholm, 3500 m³ concrete (CC BY-SA). About
    # 5 s in the mids: windowed to about 3.5 s.
    "hall": Ir(
        "r1-nuclear-reactor-hall/stereo/r1_ortf-48k.wav",
        "77a39d4ee15ee336624d078962045775005e9a488c8453e9f5fa4656a3467e2d",
        "CC BY-SA 3.0",
        shorten=12.0,
    ),
}


@dataclass(frozen=True)
class Levels:
    """Each tail part's level, dB: RMS over its early window against the shot's
    first 50 ms (see ``tails``)."""

    echo: float = -15.0
    forest: float = -11.0
    gorge: float = -3.0
    room: float = -1.0
    vault: float = -6.0
    hall: float = -9.0


# The far-off low end under an open tail: explosions and a cannon (recording,
# second, speed), one per take in turn.
RUMBLES = (
    ("251759", 0.097, 1.0),
    ("187767", 0.153, 1.1),
    ("187767", 6.4, 1.15),
    ("251759", 0.097, 0.88),
)
# The weight under a bolt coming home: a rifle cabinet and a door slamming.
CLUNKS = (("218890", 2.02), ("406197", 0.324))


@dataclass(frozen=True)
class Distance:
    """A shot from down the range: what the air leaves of it (low-pass, Hz), how
    fast it falls (dB per 100 ms), and each part's level (dB, RMS over its early
    window against the shot's): a real recording's crack from there, the woods it
    came through, its echo, and the thump."""

    air_hz: float
    fall: float
    crack: float
    woods: float
    echo: float
    echo_hz: float
    thump: float
    seconds: float


DISTANCES = {
    "mid": Distance(5200.0, 20.0, 4.0, -10.0, -15.0, 5000.0, -2.0, 1.8),
    "far": Distance(1700.0, 14.0, 1.0, -6.0, -10.0, 2200.0, -1.0, 2.4),
}


# --- Recordings ----------------------------------------------------------------


def gain(db: float) -> float:
    return 10 ** (db / 20)


def rms(x: np.ndarray, start: float = 0.0, end: float | None = None) -> float:
    part = x[int(start * RATE) : None if end is None else int(end * RATE)]
    return float(np.sqrt((part**2).mean())) + 1e-9


class Library:
    """The recordings a build cuts from, fetched on first use and checked against
    their pinned hashes. A name of digits is a Freesound id, any other a track of
    the Free Firearm Sound Library."""

    def __init__(self, cache: Path, freesound: Path, irs: Path):
        self.cache, self.freesound = cache, freesound
        self.irs = {name: load_ir(name, irs) for name in IRS}
        self.loaded: dict[str, np.ndarray] = {}

    def get(self, name: str) -> np.ndarray:
        """A whole recording at ``RATE``, stereo."""
        if name not in self.loaded:
            if name.isdigit():
                x = recorded_audio.fetch(name, FREESOUND, self.freesound, None)
                rate = RATE
            else:
                x, rate = read(bwa.fetch_raw(self.cache, {name})[name])
            if x.shape[1] == 1:
                x = np.repeat(x, 2, 1)
            self.loaded[name] = to_rate(x, rate)
        return self.loaded[name]

    def cut(
        self, name: str, near: float, seconds: float, speed: float, lead: float = 0.0003
    ) -> np.ndarray:
        """``seconds`` of a recording from the hit near a time (seconds), played
        at ``speed`` like a tape, its first 50 ms peaking at 1."""
        x = self.get(name)
        a, b = max(int((near - 0.02) * RATE), 0), int((near + 0.06) * RATE)
        level = np.abs(x[a:b]).max(1)
        at = a + int(np.argmax(level > level.max() * 0.15))
        at = max(at - int(lead * RATE), 0)
        y = varispeed(x[at : at + int(seconds * speed * RATE)], speed)
        y = padded(y, int(seconds * RATE))
        return y / np.abs(y[: int(0.05 * RATE)]).max()


def padded(x: np.ndarray, n: int) -> np.ndarray:
    return np.pad(x[:n], ((0, max(n - len(x), 0)), (0, 0)))


def varispeed(x: np.ndarray, speed: float) -> np.ndarray:
    if speed == 1:
        return x
    at = np.arange(int(len(x) / speed)) * speed
    i = np.arange(len(x))
    return np.stack([np.interp(at, i, x[:, c]) for c in (0, 1)], 1)


def read(path: Path) -> tuple[np.ndarray, int]:
    x, rate = sf.read(path, always_2d=True, dtype="float64")
    if x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    return x, rate


def to_rate(x: np.ndarray, rate: int) -> np.ndarray:
    if rate == RATE:
        return x
    g = np.gcd(rate, RATE)
    return signal.resample_poly(x, RATE // g, rate // g, axis=0)


def envelope(x: np.ndarray, rate: int) -> np.ndarray:
    hop = int(rate * 0.001)
    n = len(x) // hop
    return np.abs(x[: n * hop]).max(1).reshape(n, hop).max(1)


def offset(a: np.ndarray, ra: int, b: np.ndarray, rb: int) -> float:
    """Seconds to add to a time in ``a`` to find the same event in ``b``."""
    ea, eb = envelope(a, ra), envelope(b, rb)
    c = signal.correlate(eb / eb.max(), ea / ea.max(), mode="full", method="fft")
    return (np.argmax(c) - (len(ea) - 1)) * 0.001


def onset_near(x: np.ndarray, rate: int, t: float, window: float = 0.03) -> int:
    a, b = max(int((t - window) * rate), 0), int((t + window) * rate)
    level = np.abs(x[a:b]).max(1)
    return a + int(np.argmax(level > level.max() * 0.1))


def shot_starts(x: np.ndarray, rate: int) -> list[int]:
    """Samples where shots start: above a quarter of the track's peak, at
    least a second after the last loud sample."""
    level = np.abs(x).max(1)
    starts, last = [], -10 * rate
    for j in np.nonzero(level > level.max() * 0.25)[0]:
        if j - last > rate:
            starts.append(int(j))
        last = j
    return starts


def coherent_shots(
    tracks: dict[str, Path], gun: Gun, seconds: float
) -> list[np.ndarray]:
    """Every shot in the sessions that all its microphones heard, each mixed
    from all of them, lined up and polarity-checked. A shot one microphone
    missed is left out rather than mixed with another shot."""
    out = []
    for names in gun.sessions:
        loaded = [read(tracks[n]) for n in names]
        ref, rr = loaded[0]
        offsets = [0.0] + [offset(ref, rr, x, r) for x, r in loaded[1:]]
        heard = [np.array(shot_starts(x, r)) / r for x, r in loaded]
        for i in shot_starts(ref, rr):
            t = i / rr
            if any(
                len(h) == 0 or np.min(np.abs(h - (t + o))) > 0.02
                for h, o in zip(heard[1:], offsets[1:])
            ):
                continue
            parts = []
            for (x, r), o, w in zip(loaded, offsets, gun.weights):
                at = onset_near(x, r, t + o)
                s = max(at - int(0.0003 * r), 0)
                y = to_rate(x[s : s + int(seconds * r)].copy(), r)
                parts.append(y * 10 ** (w / 20) / np.abs(y[: int(0.01 * RATE)]).max())
            n = min(len(p) for p in parts)
            parts = [p[:n] for p in parts]
            k = int(0.002 * RATE)
            for p in parts[1:]:
                if np.sum(p[:k].mean(1) * parts[0][:k].mean(1)) < 0:
                    p *= -1
            y = sum(parts)
            out.append(y / np.abs(y).max())
    return out


def fetch_ir(name: str, cache: Path) -> Path:
    ir = IRS[name]
    path = cache / ir.path
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(IR_URL + ir.path, timeout=120) as r:
            path.write_bytes(r.read())
        print(f"fetched {ir.path}")
    if hashlib.sha256(path.read_bytes()).hexdigest() != ir.sha256:
        sys.exit(f"{ir.path}: hash mismatch, delete {path} and rebuild")
    return path


def load_ir(name: str, cache: Path) -> np.ndarray:
    """A space's impulse response at 48 kHz stereo, its direct sound removed
    (the close layer is the direct sound), unit energy, optionally windowed."""
    x, rate = sf.read(fetch_ir(name, cache), always_2d=True, dtype="float64")
    if x.shape[1] == 4:  # B-format (W, X, Y, Z): cardioids at +-45 degrees
        w, fx, fy = x[:, 0] * np.sqrt(2), x[:, 1], x[:, 2]
        c = np.cos(np.pi / 4)
        x = np.stack([0.5 * (w + c * fx + c * fy), 0.5 * (w + c * fx - c * fy)], 1)
    elif x.shape[1] == 1:
        x = np.repeat(x, 2, 1)
    x = to_rate(x, rate)
    o = int(np.argmax(np.abs(x).max(1) > np.abs(x).max() * 0.2))
    x = x[max(o - 24, 0) :]
    t = np.arange(len(x)) / RATE
    x = x * np.clip((t - 0.0025) / 0.002, 0, 1)[:, None]
    x = signal.sosfilt(signal.butter(2, 35, "high", fs=RATE, output="sos"), x, axis=0)
    x = x / np.sqrt((x**2).sum() / 2)
    if IRS[name].shorten:
        x = x * np.exp(-6.91 * t / IRS[name].shorten)[:, None]
    return x


# --- Processing ---------------------------------------------------------------


def highpass(x: np.ndarray, hz: float) -> np.ndarray:
    return signal.sosfiltfilt(
        signal.butter(4, hz, "high", fs=RATE, output="sos"), x, axis=0
    )


def filtered(x: np.ndarray, order: int, hz: float, kind: str) -> np.ndarray:
    return signal.sosfilt(
        signal.butter(order, hz, kind, fs=RATE, output="sos"), x, axis=0
    )


def bands(x: np.ndarray) -> list[np.ndarray]:
    """``x`` in the bands between ``EDGES`` (Linkwitz-Riley, so they add back up)."""
    out, rest = [], x
    for hz in EDGES:
        out.append(filtered(filtered(rest, 2, hz, "low"), 2, hz, "low"))
        rest = filtered(filtered(rest, 2, hz, "high"), 2, hz, "high")
    return [*out, rest]


def saturate(x: np.ndarray, drive_db: float) -> np.ndarray:
    """Tanh, driven ``drive_db`` over full scale; the peak stays where it was."""
    peak, drive = np.abs(x).max() + 1e-12, gain(drive_db)
    return np.tanh(x / peak * drive) / np.tanh(drive) * peak


@functools.lru_cache(maxsize=4)
def _window(width: int) -> np.ndarray:
    w = np.hanning(width + 2)[1:-1]
    return w / w.sum()


def envelope_of(x: np.ndarray, ms: float) -> np.ndarray:
    width = max(int(ms * RATE / 1000), 3)
    return np.sqrt(np.convolve((x**2).mean(1), _window(width), "same") + 1e-12)


def ride(
    x: np.ndarray, holds: tuple[float, ...], falls: tuple[float, ...]
) -> np.ndarray:
    """Levels each band of a recording (divides out its own envelope), then gives
    it one hold (ms) and one fall (dB per 100 ms)."""
    ms = np.arange(len(x)) * 1000 / RATE
    out = np.zeros_like(x)
    attacks, windows = (4.0, 1.5, 1.0, 0.6), (40, 16, 9, 6)
    for band, hold, fall, attack, window in zip(
        bands(x), holds, falls, attacks, windows
    ):
        level = envelope_of(band, window)
        level = np.maximum(level, level[: int(0.15 * RATE)].max() * gain(-40))
        shape = gain(-np.maximum(ms - hold, 0) * fall / 100)
        shape = shape * np.clip(ms / attack, 0, 1) ** 0.7
        out += band * (shape / level)[:, None]
    return out


def ending(x: np.ndarray, fade_s: float, length: float) -> np.ndarray:
    """The first ``length`` seconds, the last ``fade_s`` of them faded out."""
    x = x[: int(length * RATE)].copy()
    n = int(fade_s * RATE)
    x[-n:] *= (0.5 + 0.5 * np.cos(np.linspace(0, np.pi, n)))[:, None]
    return x


def squash(
    x: np.ndarray, threshold_db: float, ratio: float, attack: float, release: float
) -> np.ndarray:
    """Peak compressor relative to the input's own peak (no makeup gain)."""
    level = np.abs(x).max(1)
    level = level / level.max()
    a, r = np.exp(-1 / (attack * RATE)), np.exp(-1 / (release * RATE))
    env = np.empty_like(level)
    c = 0.0
    for i, v in enumerate(level):
        k = a if v > c else r
        c = k * c + (1 - k) * v
        env[i] = c
    over = np.maximum(20 * np.log10(np.maximum(env, 1e-9)) - threshold_db, 0)
    return x * (10 ** (-over * (1 - 1 / ratio) / 20))[:, None]


def soft_clip(x: np.ndarray, under_db: float) -> np.ndarray:
    """Peaks above ``under_db`` below the peak bend over smoothly."""
    t = np.abs(x).max() * 10 ** (-under_db / 20)
    k = 0.25 * t
    over = np.abs(x) > t
    y = x.copy()
    y[over] = np.sign(x[over]) * (t + k * np.tanh((np.abs(x[over]) - t) / k))
    return y


def fade(y: np.ndarray, start: float, end: float) -> np.ndarray:
    t = np.arange(len(y)) / RATE
    g = np.clip((end - t) / (end - start), 0, 1)
    return y * (0.5 - 0.5 * np.cos(np.pi * g))[:, None]


def eq_filter(gains_db: np.ndarray) -> np.ndarray:
    """Minimum-phase FIR following the per-band gains: no pre-ring before the
    crack, as a linear-phase EQ would put there."""
    f = np.concatenate([[0], CENTERS, [RATE / 2]]) / (RATE / 2)
    g = np.concatenate([[gains_db[0]], gains_db, [gains_db[-1]]])
    linear = signal.firwin2(4095, f, (10 ** (g / 20)) ** 2)  # min-phase halves it
    return signal.minimum_phase(linear)


def split_echo(shot: np.ndarray) -> np.ndarray:
    """The recorded terrain echo (from 0.14 s); the reflections before it are the
    range's furniture."""
    t = np.arange(len(shot)) / RATE
    w = np.clip((t - 0.14) / 0.04, 0, 1)
    return shot * (0.5 - 0.5 * np.cos(np.pi * w))[:, None]


def until_event(
    echo: np.ndarray, after: float = 0.6, below_db: float = 10.0
) -> np.ndarray:
    """The recorded echo up to the first late event (a next shot, a steel
    target, a voice): a 10 ms frame after ``after`` seconds that rises 12 dB
    over the quietest frame before it and comes within ``below_db`` of the
    echo's first slap (its loudest frame before ``after``). The terrain's own
    later returns are quieter than that. Cut 30 ms earlier, faded."""
    hop = RATE // 100
    n = len(echo) // hop
    level = 10 * np.log10((echo[: n * hop] ** 2).sum(1).reshape(n, hop).mean(1) + 1e-20)
    start = int(after * 100)
    if n <= start:
        return echo
    slap = level[:start].max()
    floor = np.minimum.accumulate(level[start:])
    hits = np.nonzero((level[start:] > floor + 12) & (level[start:] > slap - below_db))[
        0
    ]
    if len(hits) == 0:
        return echo
    cut = (start + int(hits[0]) - 3) * hop
    return fade(echo[:cut].copy(), cut / RATE - 0.03, cut / RATE)


def through(dry: np.ndarray, ir: np.ndarray, seconds: float) -> np.ndarray:
    y = signal.fftconvolve(dry, ir, axes=0)[: int(seconds * RATE)]
    return fade(y, seconds * 0.6, seconds)


def narrow(y: np.ndarray, side: float = 0.8) -> np.ndarray:
    m, s = (y[:, 0] + y[:, 1]) / 2, (y[:, 0] - y[:, 1]) / 2 * side
    return np.stack([m + s, m - s], 1)


def centered(y: np.ndarray) -> np.ndarray:
    """Both channels at the same level, the total unchanged. A recording made
    beside a tree line has its echo on one side; in the game that would pull
    every shot to that side, whichever way the player faces."""
    level = np.sqrt((y**2).mean(0))
    return y * (np.sqrt((level**2).mean()) / level)


def mix(*ys: np.ndarray) -> np.ndarray:
    out = np.zeros((max(len(y) for y in ys), 2))
    for y in ys:
        out[: len(y)] += y
    return out


# --- The close shot -----------------------------------------------------------


def crack(muzzle: np.ndarray, shot: Shot) -> np.ndarray:
    t = np.arange(len(muzzle)) / RATE
    w = np.clip((shot.crack_end - t) / 0.007, 0, 1)
    y = muzzle * (0.5 - 0.5 * np.cos(np.pi * w))[:, None]
    y = filtered(y[: int(0.05 * RATE)], 2, shot.crack_hz, "high")
    y = y + squash(y, -30, 30, 0.0003, 0.004) * 2.0
    return y / rms(y, 0, 0.01) * 0.2


def bed(library: Library, muzzle: np.ndarray, shot: Shot, take: int) -> np.ndarray:
    """Close-mic'd shots (and the gun's own echo, brought up) levelled into one
    body with an even fall in each band."""
    n = int(shot.length * RATE)
    total = np.zeros((n, 2))
    for part in shot.bed:
        if part.source == "echo":
            start = int((0.152 + 0.013 * (take % 3)) * RATE)
            y = muzzle[start:][: int((shot.length + 0.02) * part.speed * RATE)]
            y = varispeed(y, part.speed)
        else:
            near = part.near[take % len(part.near)]
            y = library.cut(part.source, near, shot.length + 0.01, part.speed)
        total += ride(padded(y, n), shot.holds, shot.falls) * gain(part.db)
    out = np.zeros((n, 2))
    for band, level, drive in zip(bands(total), shot.levels, shot.drives):
        out += saturate(band / rms(band, 0.002, 0.02) * 0.2 * gain(level), drive)
    return out


def close_shot(
    library: Library, muzzle: np.ndarray, shot: Shot, take: int, fir: np.ndarray
) -> np.ndarray:
    y = bed(library, muzzle, shot, take)
    top = crack(muzzle, shot) * gain(shot.crack_db)
    y[: len(top)] += top
    y = saturate(signal.lfilter(fir, 1, y, axis=0), shot.glue_db)
    y = filtered(soft_clip(y, shot.clip_db), 2, 70, "high")
    return ending(y, 0.05, shot.length)


def thump(library: Library, gun: Gun, take: int) -> np.ndarray:
    """The low end of something far bigger, sped up to the gun's size. Mono."""
    t, length = gun.thump, gun.shot.length
    hit = t.hits[take % len(t.hits)]
    y = library.cut(hit.source, hit.near[0], length + 0.1, hit.speed)
    y = y.mean(1, keepdims=True).repeat(2, 1)
    low = signal.butter(2, t.low_hz, "low", fs=RATE, output="sos")
    y = filtered(signal.sosfiltfilt(low, y, axis=0), 2, 32, "high")
    ms = np.arange(len(y)) * 1000 / RATE
    y = y * (gain(-np.maximum(ms - t.hold, 0) * t.fall / 100))[:, None]
    y = y * np.clip(ms / 0.5, 0, 1)[:, None]
    y = saturate(y / rms(y, 0, 0.05) * 0.2 * gain(t.db), 8.0)
    top = signal.butter(1, t.low_hz * 2.2, "low", fs=RATE, output="sos")
    return ending(signal.sosfiltfilt(top, y, axis=0), 0.06, length + 0.08)


def tails(
    library: Library,
    gun: Gun,
    muzzle: np.ndarray,
    dry: np.ndarray,
    level: float,
    take: int,
    fir: np.ndarray,
) -> dict[str, np.ndarray]:
    """The shot in each space, each part set by its level over an early window
    against ``level``, the close shot's."""
    lv, irs = Levels(), library.irs

    def at(y: np.ndarray, db: float, start: float, end: float) -> np.ndarray:
        return y / rms(y, start, end) * level * gain(db)

    echo = signal.lfilter(fir, 1, muzzle, axis=0)
    echo = split_echo(bwa.declick(bwa.declick(echo, 0.15), 0.15))
    echo = until_event(highpass(echo, 50))
    echo = echo + squash(echo, -36, 20, 0.005, 0.25) * 2
    end = min(len(echo), int(2.6 * RATE)) / RATE
    echo = fade(echo[: int(end * RATE)], end * 0.7, end)
    source, near, speed = RUMBLES[take % len(RUMBLES)]
    rumble = library.cut(source, near, 2.4, speed)
    low = signal.butter(2, 260, "low", fs=RATE, output="sos")
    rumble = filtered(signal.sosfiltfilt(low, rumble, axis=0), 2, 38, "high")
    t = np.arange(len(rumble)) / RATE
    rumble = rumble * (np.clip((t - 0.03) / 0.09, 0, 1) * np.exp(-t / 0.9))[:, None]
    open_ground = mix(
        at(echo, lv.echo, 0.15, 0.5),
        at(through(dry, irs["forest"], 1.4), lv.forest, 0.03, 0.3),
        at(fade(rumble, 1.3, 2.4), gun.rumble_db, 0.12, 0.4),
    )
    built = {
        "open": open_ground,
        "walls": mix(
            open_ground,
            at(through(dry, irs["gorge"], 1.6), lv.gorge, 0.003, 0.15),
        ),
        "small": mix(
            at(through(dry, irs["room"], 0.6), lv.room, 0.003, 0.1),
            at(through(dry, irs["vault"], 2.4), lv.vault, 0.003, 0.3),
        ),
        "hall": at(through(dry, irs["hall"], 5.0), lv.hall, 0.03, 0.3),
    }
    return {space: centered(narrow(y)) for space, y in built.items()}


def shots(library: Library, key: str, gun: Gun) -> list[np.ndarray]:
    """The gun's own recorded shots, every microphone together."""
    names = {n for session in gun.sessions for n in session}
    found = coherent_shots(bwa.fetch_raw(library.cache, names), gun, 2.6)[:TAKES]
    if not found:
        sys.exit(f"{key}: no shots found")
    return [bwa.declick(s, 0.3) for s in found]


def shot_layers(
    library: Library, key: str, gun: Gun, spaces: tuple[str, ...] = SPACES
) -> dict[str, list[np.ndarray]]:
    """``snap``, ``body`` and the tails, at their levels against each other: the
    close shot peaks at 0.89."""
    own = shots(library, key, gun)
    fir = eq_filter(np.array(gun.shot.eq))
    out: dict[str, list[np.ndarray]] = {}
    peak = 0.0
    for i in range(TAKES):
        muzzle = own[i % len(own)]
        close = close_shot(library, muzzle, gun.shot, i, fir)
        low = thump(library, gun, i)
        level = rms(close, 0, 0.05)
        dry = mix(close, low * 0.5)
        # The crack ends as the rest of the shot comes up, at equal power: the
        # engine picks their takes apart, so they do not add up like one wave.
        t = np.clip((np.arange(len(close)) / RATE - 0.014) / 0.02, 0, 1) * np.pi / 2
        body = mix(low, close * np.sin(t)[:, None])
        snap = ending(close * np.cos(t)[:, None], 0.002, 0.036)
        dry = dry * np.exp(-np.arange(len(dry)) / RATE / 0.05)[:, None]
        out.setdefault("snap", []).append(snap)
        out.setdefault("body", []).append(body)
        for space, y in tails(library, gun, muzzle, dry, level, i, fir).items():
            if space in spaces:
                y = y * gain(5.0 - TAIL_OVER_SNAP_DB)
                out.setdefault(f"tail_{space}", []).append(y)
        peak = max(peak, float(np.abs(snap).max()))
    return {k: [y * 0.89 / peak for y in takes] for k, takes in out.items()}


def suppressed_shots(library: Library, sup: Suppressed) -> list[np.ndarray]:
    """The close shot through a suppressor, level with how ``viewmodel.rs`` plays
    it (``gunfire::SUPPRESSED_DB`` under the open one)."""
    fir = eq_filter(np.array(sup.shot.eq))
    out = []
    for i in range(SUPPRESSED_TAKES):
        source, near = sup.recordings[i % len(sup.recordings)]
        muzzle = library.cut(source, near, 0.5, sup.speed)
        out.append(close_shot(library, muzzle, sup.shot, i, fir))
    peak = max(np.abs(y).max() for y in out)
    return [y * 0.89 / peak * gain(sup.level_db) for y in out]


# --- The action ---------------------------------------------------------------


def hit(
    library: Library, source: str, near: float, speed: float, ms: float, hz: float
) -> np.ndarray:
    """One metal hit: its first ``ms``, dying away over the second half."""
    y = library.cut(source, near, ms / 1000 + 0.03, speed, lead=0.004)
    t = np.arange(len(y)) * 1000 / RATE
    y = (
        y
        / np.abs(y).max()
        * np.exp(-np.maximum(t - ms * 0.45, 0) / (ms * 0.2))[:, None]
    )
    return filtered(y, 2, hz, "high")


def assembled(
    parts: list[tuple[np.ndarray, float, float]], seconds: float
) -> np.ndarray:
    """Hits placed at their times (ms) and levels (dB), half to the middle, driven
    band by band into one hard, close sound."""
    out = np.zeros((int(seconds * RATE), 2))
    for y, ms, db in parts:
        at = int(ms * RATE / 1000)
        end = min(at + len(y), len(out))
        out[at:end] += y[: end - at] * gain(db)
    out = 0.5 * out + 0.5 * out.mean(1, keepdims=True)
    out = sum(saturate(b, drive) for b, drive in zip(bands(out), (4, 8, 8, 5)))
    out = np.tanh(out / np.abs(out).max() * 2.2) / np.tanh(2.2)
    return ending(out, 0.02, seconds) * 0.8


def action_takes(library: Library, a: Action) -> dict[str, list[np.ndarray]]:
    """The bolt or slide going back and coming home (``mech``), and going back to
    stay on the last round (``last``). No two takes run at quite one speed."""
    out: dict[str, list[np.ndarray]] = {"mech": [], "last": []}
    for i, vary in enumerate((1.0, 0.96, 1.04, 0.98, 1.05, 0.94)[:ACTION_TAKES]):
        speed = a.speed * vary
        back, home = a.back[i % len(a.back)], a.home[i % len(a.home)]
        clunk = hit(library, *CLUNKS[i % 2], 1.9 * speed, 45, 140)
        parts = [
            (hit(library, *back, speed, 30, 350), a.back_ms, -3.0),
            (hit(library, *home, speed, 42, 280), a.home_ms + vary * 2 - 2, 0.0),
            (filtered(clunk, 2, 1500, "low"), a.home_ms, a.clunk_db),
        ]
        out["mech"].append(assembled(parts, (a.home_ms + 75) / 1000))
    for i, vary in enumerate((1.0, 0.97, 1.03)[:LAST_TAKES]):
        speed = a.speed * 0.95 * vary
        back, lock = a.back[i % len(a.back)], a.last[i % len(a.last)]
        clunk = hit(library, *CLUNKS[i % 2], 1.6 * speed, 70, 120)
        parts = [
            (hit(library, *back, speed, 34, 300), a.back_ms, -2.0),
            (hit(library, *lock, speed, 85, 220), a.home_ms + 6, 0.0),
            (filtered(clunk, 2, 1800, "low"), a.home_ms + 6, a.clunk_db + 2),
        ]
        out["last"].append(assembled(parts, (a.home_ms + 170) / 1000))
    return out


# --- From down the range --------------------------------------------------------


def distant_takes(
    library: Library, recorded: list[np.ndarray], built: dict[str, list], kind: str
) -> list[np.ndarray]:
    """The gun's own shot as the air and the ground leave it, led by the crack of
    a real recording made at that distance. In the middle: a stereo file from one
    place on the map would smear where the shooter is."""
    d = DISTANCES[kind]
    n = int(d.seconds * RATE)
    t = np.arange(n) / RATE
    woods = library.irs["forest"].mean(1)[: int(0.5 * RATE)]
    out = []
    for i in range(DISTANT_TAKES):
        y = padded(built["snap"][i], n) + padded(built["body"][i], n) * gain(d.thump)
        y = y.mean(1, keepdims=True)
        y = y * gain(-np.maximum(t - 0.012, 0) * 10 * d.fall)[:, None]
        y = filtered(y, 2, d.air_hz, "low")
        y = y / rms(y, 0, 0.05)
        lead = recorded[i % len(recorded)].mean(1, keepdims=True)
        at = int(np.argmax(np.abs(lead) > np.abs(lead).max() * 0.2))
        lead = lead[max(at - 10, 0) :][: int(0.05 * RATE)]
        lead = lead * np.linspace(1, 0, len(lead))[:, None] ** 2
        y[: len(lead)] += lead / rms(lead, 0, 0.012) * gain(d.crack)
        wood = signal.fftconvolve(y[: int(0.3 * RATE), 0], woods)[:n]
        wood = filtered(padded(wood[:, None], n), 1, d.air_hz, "low")
        wood = wood / rms(wood, 0.02, 0.2) * gain(d.woods)
        y = y + wood * np.clip(t / 0.02, 0, 1)[:, None]
        ring = built["tail_open"][(i * 2 + 1) % TAKES].mean(1, keepdims=True)
        ring = filtered(padded(ring, n), 1, d.echo_hz, "low")
        y = y + ring / rms(ring, 0.1, 0.4) * gain(d.echo)
        y = y / np.abs(y).max() * gain(-1.0)
        y = np.tanh(y * 1.8) / np.tanh(1.8)
        y = fade(y, d.seconds * 0.55, d.seconds)
        out.append((y * 0.89 / np.abs(y).max()).repeat(2, 1))
    return out


# --- Building -----------------------------------------------------------------


def build_gun(library: Library, key: str) -> dict[str, list[np.ndarray]]:
    """Every layer of a gun, by file stem."""
    gun = GUNS[key]
    built = shot_layers(library, key, gun)
    if gun.action:
        built |= action_takes(library, gun.action)
    if gun.suppressed:
        built["sup"] = suppressed_shots(library, gun.suppressed)
    far_off = bwa.distant_recordings(library.cache, gun.down_range or key)
    for kind in DISTANCES:
        built[kind] = distant_takes(library, far_off[kind], built, kind)
    return built


def write_gun(folder: Path, built: dict[str, list[np.ndarray]]) -> None:
    """Writes a gun's layers over the ones it had. A file that keeps its name
    keeps its ``.import``, and so its Godot UID."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.glob("*_*.*"):
        if old.suffix != ".import" and old.name.split("_")[0] in LAYERS:
            old.unlink()
    for name, takes in built.items():
        ogg = name.startswith(("tail", "mid", "far"))
        for i, y in enumerate(takes, 1):
            path = folder / f"{name}_{i}.{'ogg' if ogg else 'wav'}"
            bwa.write(path, np.clip(y, -0.99, 0.99), ogg=ogg)
    for old in folder.glob("*.import"):
        if not old.with_suffix("").exists():
            old.unlink()


# --- Matching against the reference ---------------------------------------------


def third_octaves(x: np.ndarray, gate_db: float | None = None) -> np.ndarray:
    """Third-octave shares of ``x``. With ``gate_db``, only the 43 ms frames
    within that many dB of the loudest count: the shots and their first
    ring, not the reloads, footsteps or map ambience between them."""
    m = x.mean(1)
    if gate_db is None:
        f, p = signal.welch(m, RATE, nperseg=4096)
    else:
        f, _, z = signal.stft(m, RATE, nperseg=2048, noverlap=1536)
        power = np.abs(z) ** 2
        level = 10 * np.log10(power.sum(0) + 1e-20)
        p = power[:, level >= level.max() - gate_db].mean(1)
    tot = p[(f >= 20) & (f < 16000)].sum()
    return np.array(
        [
            10
            * np.log10(
                p[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].sum() / tot + 1e-20
            )
            for c in CENTERS
        ]
    )


def reference_tilt(
    clips: tuple[tuple[str, float, float], ...], refs: Path
) -> np.ndarray:
    """The reference's third octaves, the mean of its clips."""
    out = []
    for name, start, end in clips:
        path = refs / f"{name}.wav"
        rate = sf.info(path).samplerate
        x, _ = sf.read(
            path, start=int(start * rate), stop=int(end * rate), always_2d=True
        )
        out.append(third_octaves(to_rate(np.repeat(x, 2, 1)[:, :2], rate), 20.0))
    return np.mean(out, 0)


def match(
    library: Library, key: str, refs: Path, suppressed: bool, rounds: int
) -> None:
    """Fires the gun at its own rate as the game plays it and closes the gap to
    the reference's tone, smoothed over neighbouring bands so the EQ stays gentle:
    the EQ from 110 Hz up (60 with a suppressor on), the thump's level below."""
    import audio_preview

    gun = GUNS[key]
    if suppressed and not gun.suppressed:
        sys.exit(f"{key} takes no suppressor")
    clips = gun.suppressed.clips if suppressed else gun.clips
    want = reference_tilt(clips, refs)
    count = 5 if gun.period > 0.15 else 20
    times = [0.1 + i * gun.period for i in range(count)]
    span = slice(int(0.1 * RATE), int((times[-1] + gun.period) * RATE))
    lowest = 60 if suppressed else 110
    told = (CENTERS >= lowest) & (CENTERS <= 13_000)
    built = shot_layers(library, key, gun, spaces=("open",))
    if gun.action:
        built |= action_takes(library, gun.action)
    for i in range(rounds + 1):
        if suppressed:
            built["sup"] = suppressed_shots(library, gun.suppressed)
        elif i:
            built |= shot_layers(library, key, gun, spaces=("open",))
        with tempfile.TemporaryDirectory() as tmp:
            write_gun(Path(tmp) / key, built)
            x = audio_preview.render(Path(tmp), key, times=times, suppressed=suppressed)
        got = third_octaves(x[span], 20.0)
        level = np.median((want - got)[told])
        gap = want - got - level
        print(
            f"round {i}: rms {np.sqrt((gap[told] ** 2).mean()):.1f} dB,"
            f" largest {np.abs(gap[told]).max():.1f} dB"
        )
        if i == rounds:
            break
        shot = gun.suppressed.shot if suppressed else gun.shot
        step = np.convolve(np.pad(gap, 1, mode="edge"), [0.25, 0.5, 0.25], "valid")
        eq = np.array(shot.eq) + 0.7 * np.where(CENTERS < lowest, 0.0, step)
        eq = np.clip(eq, -12, 12)
        shot = replace(shot, eq=tuple(np.round(eq - np.median(eq[told]), 1).tolist()))
        if suppressed:
            gun = replace(gun, suppressed=replace(gun.suppressed, shot=shot))
            continue
        low = (CENTERS >= 40) & (CENTERS < lowest)
        power = [10 * np.log10((10 ** (v[low] / 10)).sum()) for v in (want, got)]
        db = np.clip(gun.thump.db + 0.7 * (power[0] - power[1] - level), -6, 20)
        gun = replace(gun, shot=shot, thump=replace(gun.thump, db=round(float(db), 1)))
    shot = gun.suppressed.shot if suppressed else gun.shot
    print(f"eq={shot.eq}" + ("" if suppressed else f"\nthump db={gun.thump.db}"))


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="write every layer of the guns")
    b.add_argument("--only", default="", help="comma-separated guns")
    b.add_argument("--out", type=Path, default=WEAPONS)
    m = sub.add_parser("match", help="fit a gun's tone to its reference clips")
    m.add_argument("gun", choices=GUNS)
    m.add_argument("--refs", type=Path, required=True, help="folder of <clip>.wav")
    m.add_argument("--suppressed", action="store_true")
    m.add_argument("--rounds", type=int, default=5)
    for p in (b, m):
        p.add_argument("--cache", type=Path, default=CACHE)
        p.add_argument("--freesound-cache", type=Path, default=FREESOUND_CACHE)
        p.add_argument("--ir-cache", type=Path, default=IR_CACHE)
    args = parser.parse_args()
    library = Library(args.cache, args.freesound_cache, args.ir_cache)
    if args.command == "match":
        match(library, args.gun, args.refs, args.suppressed, args.rounds)
        return
    only = set(filter(None, args.only.split(",")))
    if only - set(GUNS):
        sys.exit(f"no recipe for {', '.join(sorted(only - set(GUNS)))}")
    for key in GUNS:
        if only and key not in only:
            continue
        built = build_gun(library, key)
        write_gun(args.out / key, built)
        print(f"{key}: " + ", ".join(f"{len(v)} {k}" for k, v in built.items()))


if __name__ == "__main__":
    main()
