"""The layering kit the designs in this folder are written with.

A design is a function that returns takes. It cuts slices out of pinned CC0
recordings (``Kit.cut``), shapes them (band limits, drive, transient, decay),
lays them on a timeline (``mix``), and says how the set is finished with
``@sound``: loudness, peak, length, and file type. ``tools/build_sfx.py`` runs
them. Tones and noise (``tone``, ``noise``, ``bell``) are only for hit
confirms, menus, and the match's stings; everything in the world is recorded.
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy import signal

import build_weapon_audio as weapons
import recorded_audio as ra
from recorded_audio import RATE

HERE = Path(__file__).resolve().parent
CACHE = Path.home() / ".cache/shooter-sfx"
RAW_CACHE = Path.home() / ".cache/shooter-weapon-foley"
PREVIEWS = "https://cdn.freesound.org/previews"


# --- Recordings ---------------------------------------------------------------


def pinned() -> dict[str, ra.Source]:
    """Every Freesound recording a design may cut from, by id (sources.toml)."""
    told = tomllib.loads((HERE / "sources.toml").read_text())
    return {
        sid: ra.freesound(
            int(sid),
            s["user"],
            s["title"],
            f"{PREVIEWS}/{int(sid) // 1000}/{s['file']}-hq.ogg",
            s["sha256"],
        )
        for sid, s in told.items()
    }


class Kit:
    """The recordings, read once. A numeric key is a Freesound id; one like
    ``D_4`` is a raw track of the Free Firearm Sound Library."""

    def __init__(self) -> None:
        self.sources = pinned()
        self.used: set[str] = set()
        self._read: dict[str, np.ndarray] = {}

    def recording(self, key: str | int) -> np.ndarray:
        key = str(key)
        self.used.add(key)
        if key not in self._read:
            if key.isdigit():
                x = ra.fetch(key, self.sources, CACHE, None)
            else:
                x = ra.read48(weapons.fetch_raw(RAW_CACHE, {key})[key])
            self._read[key] = x
        return self._read[key]

    def cut(
        self,
        key: str | int,
        start: float,
        end: float,
        *,
        hp: float = 0.0,
        lp: float = 0.0,
        speed: float = 1.0,
        fade: tuple[float, float] = (0.001, 0.02),
        stereo: bool = False,
    ) -> np.ndarray:
        """Seconds ``start`` to ``end``, at a peak of 1. ``speed`` is
        varispeed: under 1 is lower and longer."""
        x = self.recording(key)
        x = x if stereo and x.shape[1] > 1 else x.mean(axis=1)
        a, b = int(start * RATE), int(end * RATE)
        if b > len(x) + RATE // 10:
            raise SystemExit(f"{key}: cut ends at {end} s, past its {len(x) / RATE:.2f} s")
        m = int(0.05 * RATE)
        lo = max(a - m, 0)
        y = x[lo : b + m]
        y = bands(y, hp, lp)[a - lo :][: b - a]
        if speed != 1.0:
            y = resampled(y, speed)
        return unit(ra.faded(y, *fade) if y.ndim == 1 else faded2(y, *fade))

    def room(self) -> np.ndarray:
        """The measured brick room (`recorded_audio.ROOM_IR`), stereo."""
        if "room" not in self._read:
            self._read["room"] = ra.room_ir(CACHE)
        return self._read["room"]


# --- Shaping --------------------------------------------------------------------


def db(gain_db: float) -> float:
    return 10 ** (gain_db / 20)


def unit(x: np.ndarray) -> np.ndarray:
    return x / max(float(np.abs(x).max()), 1e-9)


def faded2(x: np.ndarray, fade_in: float, fade_out: float) -> np.ndarray:
    return np.stack([ra.faded(side, fade_in, fade_out) for side in x.T], axis=1)


def bands(x: np.ndarray, hp: float = 0.0, lp: float = 0.0, order: int = 2) -> np.ndarray:
    """Zero-phase high- and low-pass (12 dB an octave each way at order 1)."""
    for hz, kind in ((hp, "high"), (lp, "low")):
        if 0 < hz < RATE / 2.05 and len(x) > 32:
            sos = signal.butter(order, hz, kind, fs=RATE, output="sos")
            x = signal.sosfiltfilt(sos, x, axis=0, padlen=min(len(x) - 1, 200))
    return x


def bell(x: np.ndarray, hz: float, gain_db: float, q: float = 1.0) -> np.ndarray:
    """A peaking EQ band."""
    a = 10 ** (gain_db / 40)
    w = 2 * np.pi * hz / RATE
    al = np.sin(w) / (2 * q)
    b = [1 + al * a, -2 * np.cos(w), 1 - al * a]
    d = [1 + al / a, -2 * np.cos(w), 1 - al / a]
    return signal.lfilter(np.array(b) / d[0], np.array(d) / d[0], x, axis=0)


def tilt(x: np.ndarray, low_db: float = 0.0, high_db: float = 0.0,
         low_hz: float = 200.0, high_hz: float = 4_000.0) -> np.ndarray:
    """A low and a high shelf."""
    if x.ndim == 2:
        return np.stack([tilt(s, low_db, high_db, low_hz, high_hz) for s in x.T], axis=1)
    x = ra.shelf(x, low_hz, low_db, high=False)
    return ra.shelf(x, high_hz, high_db, high=True)


def resampled(x: np.ndarray, speed: float) -> np.ndarray:
    """Varispeed by band-limited resampling."""
    n = max(int(round(len(x) / speed)), 8)
    pad = min(len(x), 512)
    y = np.concatenate([x, np.zeros((pad, *x.shape[1:]))])
    return signal.resample(y, int(round(len(y) / speed)), axis=0)[:n]


def drive(x: np.ndarray, gain_db: float) -> np.ndarray:
    """Soft clipping, four times oversampled: dense, and louder for its peak."""
    if gain_db <= 0:
        return x
    up = signal.resample_poly(unit(x), 4, 1, axis=0)
    up = np.tanh(up * db(gain_db))
    return unit(signal.resample_poly(up, 1, 4, axis=0)[: len(x)])


def decay(x: np.ndarray, tau: float, hold: float = 0.0) -> np.ndarray:
    """An exponential fall (to 37% in ``tau`` s) after ``hold`` seconds."""
    t = np.maximum(np.arange(len(x)) / RATE - hold, 0.0)
    env = np.exp(-t / tau)
    return x * (env if x.ndim == 1 else env[:, None])


def swell(x: np.ndarray, at: float, rise: float, fall: float) -> np.ndarray:
    """A movement's shape: up to ``at`` seconds and away again. Turns a steady
    rustle into one gesture."""
    t = np.arange(len(x)) / RATE - at
    env = np.where(t < 0, np.exp(-((t / rise) ** 2)), np.exp(-((t / fall) ** 2)))
    return x * (env if x.ndim == 1 else env[:, None])


def squeeze(x: np.ndarray, under_db: float = -18.0, ratio: float = 4.0,
            attack: float = 0.001, release: float = 0.05) -> np.ndarray:
    """A compressor below the take's own peak, back up to a peak of 1: brings
    the body and the rattle up to the strike."""
    if x.ndim == 2:
        level = np.abs(x).max(axis=1)
        ref = ra.squash(level, under_db, ratio, attack, release)
        gain = ref / np.maximum(level, 1e-9)
        return unit(x * gain[:, None])
    return unit(ra.squash(x, under_db, ratio, attack, release))


def roomy(kit: Kit, x: np.ndarray, room_db: float, seconds: float = 0.3) -> np.ndarray:
    """``x`` with the measured room's early answer under it (mono): what makes
    a dry strike sit in a place."""
    ir = kit.room().mean(axis=1)[: int(seconds * RATE)].copy()
    n = int(seconds * RATE * 0.6)
    ir[-n:] *= np.linspace(1, 0, n) ** 2
    wet = signal.oaconvolve(x, ir)
    dry = np.concatenate([x, np.zeros(len(wet) - len(x))])
    gain = np.sqrt((x**2).sum() / max((wet**2).sum(), 1e-12)) * db(room_db)
    return dry + wet * gain


def widen(kit: Kit, x: np.ndarray, room_db: float, seconds: float = 0.95) -> np.ndarray:
    """A sound in the measured room, stereo."""
    x = x if x.ndim == 1 else x.mean(axis=1)
    ir = kit.room()[: int(seconds * RATE)]
    wet = ra.through_room(x, ir, room_db)
    out = wet.copy()
    out[: len(x)] += np.stack([x, x], axis=1)
    return out


Layer = tuple[float, float, np.ndarray]


def mix(*layers: Layer) -> np.ndarray:
    """Layers on one timeline, each (start in seconds, dB, audio)."""
    end = max(int(at * RATE) + len(x) for at, _, x in layers)
    wide = any(x.ndim == 2 for *_, x in layers)
    out = np.zeros((end, 2) if wide else end)
    for at, gain, x in layers:
        i = int(at * RATE)
        y = np.stack([x, x], axis=1) if wide and x.ndim == 1 else x
        out[i : i + len(y)] += y * db(gain)
    return out


def hit_at(x: np.ndarray, at: float) -> np.ndarray:
    """Moves the loudest 2 ms to ``at`` seconds, cutting or padding the front."""
    n = int(0.002 * RATE)
    level = np.convolve(np.abs(x), np.ones(n) / n, "same")
    i = int(level.argmax())
    want = int(at * RATE)
    if i >= want:
        y = x[i - want :].copy()
        k = min(int(0.008 * RATE), max(want * 2 // 3, 1))
        y[:k] *= np.sin(np.linspace(0, np.pi / 2, k)) ** 2
        return y
    return np.concatenate([np.zeros(want - i), x])


# --- Made sounds: confirms, menus, stings ------------------------------------------


def seconds(n: float) -> np.ndarray:
    return np.arange(int(n * RATE)) / RATE


def noise(rng: np.random.Generator, length: float, hp: float, lp: float, tau: float) -> np.ndarray:
    """A burst of noise."""
    x = bands(rng.standard_normal(int(length * RATE)), hp, lp)
    return unit(decay(unit(x), tau))


def tone(length: float, start_hz: float, end_hz: float, glide: float, tau: float) -> np.ndarray:
    """A falling (or rising) sine: ``start_hz`` toward ``end_hz``."""
    t = seconds(length)
    hz = end_hz + (start_hz - end_hz) * np.exp(-t / glide)
    x = np.sin(2 * np.pi * np.cumsum(hz) / RATE) * np.exp(-t / tau)
    return ra.faded(x, 0.0, length * 0.4)


def ring(length: float, partials: Sequence[tuple[float, float, float]], attack: float = 0.0005) -> np.ndarray:
    """Struck metal: partials (Hz, dB, decay seconds)."""
    t = seconds(length)
    x = sum(db(g) * np.sin(2 * np.pi * f * t + 1.7 * i) * np.exp(-t / d)
            for i, (f, g, d) in enumerate(partials))
    return unit(ra.faded(x * np.minimum(t / attack, 1.0), 0.0, length * 0.3))


# --- Sets --------------------------------------------------------------------------


@dataclass(frozen=True)
class Sound:
    """How a set is finished, and where it goes under godot/assets/audio."""

    path: str
    make: Callable[[Kit], list[np.ndarray]]
    # Loudness of each take, padded to 0.5 s (LUFS), and the ceiling (dBTP).
    lufs: float
    peak: float = -1.0
    # The longest a take may be, and its closing fade (seconds).
    longest: float = 1.0
    fade: float = 0.03
    # Uncompressed, for a transient Vorbis would smear.
    wav: bool = False
    # One file, without a number.
    single: bool = False
    # A loop: how much of its end is blended into its start (seconds).
    loop: float = 0.0
    # Keep the opening as designed: its hit sits at a time the game relies on.
    timed: bool = False
    # How far takes may differ (LU).
    spread: float = 1.5
    # What this is, for the report.
    note: str = field(default="", compare=False)


SOUNDS: dict[str, Sound] = {}


def sound(path: str, lufs: float, **how) -> Callable:
    def register(make: Callable[[Kit], list[np.ndarray]]) -> Callable:
        SOUNDS[path] = Sound(path, make, lufs, note=(make.__doc__ or "").strip(), **how)
        return make

    return register


def steady(x: np.ndarray, hz: float) -> np.ndarray:
    """Takes out what is below hearing, with silence around it to settle in."""
    pad = np.zeros((RATE // 10, *x.shape[1:]))
    return bands(np.concatenate([pad, x, pad]), hp=hz)[len(pad) : len(pad) + len(x)]


def finish(x: np.ndarray, how: Sound) -> np.ndarray:
    """Trims, fades, and levels a take."""
    x = x - x.mean(axis=0)
    if how.loop > 0:
        return ra.limit(ra.at_lufs(ra.looped(x, how.loop), how.lufs), how.peak - 0.4)
    level = np.abs(x) if x.ndim == 1 else np.abs(x).max(axis=1)
    if not how.timed:
        start = max(0, int(np.argmax(level > level.max() * 0.03)) - int(0.001 * RATE))
        x, level = x[start:], level[start:]
    x = x[: int(how.longest * RATE)]
    soft = np.sqrt(np.convolve(level[: len(x)] ** 2, np.ones(480) / 480, "same"))
    alive = np.nonzero(soft > soft.max() * db(-58))[0]
    x = x[: alive[-1] + 1]
    # A low swing cut short leaves an offset behind it.
    x = steady(x, 32)
    length = min(how.fade, len(x) / RATE / 2)
    x = ra.faded(x, 0.0005, length) if x.ndim == 1 else faded2(x, 0.0005, length)
    window = np.hanning(len(x))
    x = x - (x.mean(axis=0) / window.mean()) * (window if x.ndim == 1 else window[:, None])
    for _ in range(5):
        x = ra.limit(ra.at_lufs(x, how.lufs), how.peak - 0.4, lookahead=0.0015, release=0.03)
        # The limiter leans on one side of a lopsided blow.
        x = steady(x, 22)
        x = ra.faded(x, 0.0005, length / 2) if x.ndim == 1 else faded2(x, 0.0005, length / 2)
    return x
