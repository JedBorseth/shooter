"""Finds single footsteps in a recording of someone walking.

``tools/sfx/steps.py`` hands it recordings (`RECORDINGS`, by Freesound id) and a
`Set`: `build_set` finds each step (a heel and toe less than ``min_gap`` apart
stay one), keeps the cleanest and most typical ones, shared across the
recordings, and cuts each one dry: high-passed, gated against its own
recording's floor, and faded.
"""

from __future__ import annotations

import copy
import functools
from dataclasses import dataclass

import numpy as np
import pyloudnorm
from scipy import ndimage, signal

RATE = 48_000

#: Mono recordings at `RATE`, by Freesound id.
RECORDINGS: dict[int, np.ndarray] = {}


def load(sid: int) -> np.ndarray:
    return RECORDINGS[sid]


# --- DSP -------------------------------------------------------------------


def biquad(kind: str, f: float, gain_db: float = 0.0, q: float = 0.707) -> tuple:
    """RBJ cookbook biquad coefficients (b, a)."""
    a_ = 10 ** (gain_db / 40)
    w = 2 * np.pi * f / RATE
    cw, sw = np.cos(w), np.sin(w)
    alpha = sw / (2 * q)
    if kind == "peak":
        b = [1 + alpha * a_, -2 * cw, 1 - alpha * a_]
        a = [1 + alpha / a_, -2 * cw, 1 - alpha / a_]
    elif kind in ("low", "high"):
        sq = 2 * np.sqrt(a_) * alpha
        if kind == "low":
            b = [
                a_ * ((a_ + 1) - (a_ - 1) * cw + sq),
                2 * a_ * ((a_ - 1) - (a_ + 1) * cw),
                a_ * ((a_ + 1) - (a_ - 1) * cw - sq),
            ]
            a = [
                (a_ + 1) + (a_ - 1) * cw + sq,
                -2 * ((a_ - 1) + (a_ + 1) * cw),
                (a_ + 1) + (a_ - 1) * cw - sq,
            ]
        else:
            b = [
                a_ * ((a_ + 1) + (a_ - 1) * cw + sq),
                -2 * a_ * ((a_ - 1) + (a_ + 1) * cw),
                a_ * ((a_ + 1) + (a_ - 1) * cw - sq),
            ]
            a = [
                (a_ + 1) - (a_ - 1) * cw + sq,
                2 * ((a_ - 1) - (a_ + 1) * cw),
                (a_ + 1) - (a_ - 1) * cw - sq,
            ]
    else:
        raise ValueError(kind)
    return np.array(b) / a[0], np.array(a) / a[0]


def eq(x: np.ndarray, bands: tuple[tuple[str, float, float, float], ...]) -> np.ndarray:
    for kind, f, g, q in bands:
        b, a = biquad(kind, f, g, q)
        x = signal.lfilter(b, a, x)
    return x


def band(x: np.ndarray, hp: float = 0.0, lp: float = 0.0, order: int = 4) -> np.ndarray:
    if hp:
        x = signal.sosfilt(signal.butter(order, hp, "hp", fs=RATE, output="sos"), x)
    if lp:
        x = signal.sosfilt(signal.butter(order, lp, "lp", fs=RATE, output="sos"), x)
    return x


def envelope(x: np.ndarray, ms: float) -> np.ndarray:
    n = max(1, int(RATE * ms / 1000))
    return np.sqrt(np.convolve(x * x, np.ones(n) / n, "same"))


def follow(level_db: np.ndarray, attack_ms: float, release_ms: float) -> np.ndarray:
    """Attack/release smoothing of a gain-reduction curve (dB, <= 0)."""
    att = np.exp(-1 / (RATE * attack_ms / 1000))
    rel = np.exp(-1 / (RATE * release_ms / 1000))
    out = np.empty_like(level_db)
    g = 0.0
    for i, v in enumerate(level_db):
        c = att if v < g else rel
        g = c * g + (1 - c) * v
        out[i] = g
    return out


def compress(
    x: np.ndarray,
    below_peak_db: float,
    ratio: float,
    attack_ms: float = 2.0,
    release_ms: float = 70.0,
) -> np.ndarray:
    """Feed-forward compressor; threshold set under the take's own peak."""
    if ratio <= 1:
        return x
    lvl = 20 * np.log10(envelope(x, 1.5) + 1e-9)
    thr = lvl.max() + below_peak_db
    over = np.maximum(lvl - thr, 0)
    gr = follow(-over * (1 - 1 / ratio), attack_ms, release_ms)
    return x * 10 ** (gr / 20)


def expand(x: np.ndarray, below_peak_db: float, ratio: float = 2.5) -> np.ndarray:
    """Downward expander: pushes the recording's floor (room, hiss) down."""
    lvl = 20 * np.log10(envelope(x, 8) + 1e-9)
    thr = lvl.max() + below_peak_db
    under = np.minimum(lvl - thr, 0)
    gr = follow(under * (ratio - 1), 3, 40)
    return x * 10 ** (np.maximum(gr, -40) / 20)


def limit(x: np.ndarray, ceiling_db: float = -1.0) -> np.ndarray:
    """Look-ahead peak limiter: 5 ms look-ahead, 60 ms release."""
    ceil = 10 ** (ceiling_db / 20)
    if np.abs(x).max() <= ceil:
        return x
    n = int(0.005 * RATE)
    want = np.minimum(1.0, ceil / (np.abs(x) + 1e-12))
    want = ndimage.minimum_filter1d(want, 2 * n + 1, origin=-n // 2)
    gr = follow(20 * np.log10(want), 0.3, 60)
    return np.clip(x * 10 ** (gr / 20), -ceil, ceil)


_NOISE: dict[int, np.ndarray] = {}
NFFT = 1024
HOP = 256


def noise_profile(sid: int) -> np.ndarray:
    """The recording's floor per frequency: the quietest fifth of its frames."""
    if sid not in _NOISE:
        _, _, z = signal.stft(load(sid), RATE, nperseg=NFFT, noverlap=NFFT - HOP)
        mag = np.abs(z)
        energy = mag.sum(axis=0)
        quiet = mag[:, energy <= np.percentile(energy, 20)]
        _NOISE[sid] = np.median(quiet, axis=1) if quiet.size else np.zeros(mag.shape[0])
    return _NOISE[sid]


def denoise(x: np.ndarray, sid: int, over: float = 2.0, floor_db: float = -24.0) -> np.ndarray:
    """Spectral gate: each bin is turned down where it sits near the
    recording's own floor, smoothed so it does not warble."""
    noise = noise_profile(sid)
    if not noise.any():
        return x
    _, _, z = signal.stft(x, RATE, nperseg=NFFT, noverlap=NFFT - HOP)
    mag = np.abs(z) + 1e-12
    gain = np.clip(1 - over * noise[:, None] / mag, 10 ** (floor_db / 20), 1.0)
    gain = ndimage.uniform_filter(gain, size=(3, 5))
    _, y = signal.istft(z * gain, RATE, nperseg=NFFT, noverlap=NFFT - HOP)
    return y[: len(x)]


METER = pyloudnorm.Meter(RATE)


def loudness(x: np.ndarray) -> float:
    pad = np.pad(x, (0, max(0, int(0.5 * RATE) - len(x))))
    return METER.integrated_loudness(pad)


def fades(x: np.ndarray, fade_in_ms: float = 2.0, fade_out: float = 0.35) -> np.ndarray:
    """A short fade in and a cosine fade over the last `fade_out` of the take."""
    x = x.copy()
    n_in = int(RATE * fade_in_ms / 1000)
    x[:n_in] *= np.linspace(0, 1, n_in)
    n_out = int(len(x) * fade_out)
    x[-n_out:] *= 0.5 * (1 + np.cos(np.linspace(0, np.pi, n_out)))
    return x


# --- Events -----------------------------------------------------------------


@dataclass
class Event:
    sid: int
    at: int  # onset sample
    end: int  # last usable sample (before the next event)
    snr: float
    centroid: float
    peak_db: float


@functools.cache
def find_events(sid: int, hp: float, min_gap: float, thresh_db: float) -> list[Event]:
    """Onsets in a recording: where the 4 ms envelope rises above `thresh_db`
    under its loudest point, at least `min_gap` s apart (so a heel and toe
    stay one step)."""
    x = band(load(sid), hp=hp)
    e = envelope(x, 4)
    ed = 20 * np.log10(e + 1e-9)
    top = ed.max()
    floor = np.percentile(ed, 10)
    above = ed > top + thresh_db
    gap = int(min_gap * RATE)
    onsets = []
    i = 0
    while i < len(x):
        if above[i]:
            j = min(len(x), i + int(0.04 * RATE))
            pk = i + int(np.argmax(e[i:j]))
            # back up to where the rise starts (12 dB under the peak).
            s = pk
            while s > max(0, i - int(0.03 * RATE)) and ed[s] > ed[pk] - 18:
                s -= 1
            onsets.append((s, pk))
            i = pk + gap
        else:
            i += 1
    events = []
    for k, (s, pk) in enumerate(onsets):
        end = onsets[k + 1][0] if k + 1 < len(onsets) else len(x)
        seg = x[s : min(end, s + int(0.25 * RATE))]
        f, p = signal.welch(seg, RATE, nperseg=min(1024, len(seg)))
        cen = float((f * p).sum() / (p.sum() + 1e-20))
        events.append(Event(sid, s, end, float(ed[pk] - floor), cen, float(ed[pk])))
    return events


def pick(events: list[Event], n: int, length: float, oneshot: bool) -> list[Event]:
    """The `n` cleanest typical events: loud over the floor, not cut short by
    the next one, near their recording's median brightness and level. Long
    recordings share the takes in turn, so every one in a set is heard; a
    set of one-shot files is ranked as one pool."""
    if not events:
        return []
    need = int(0.6 * length * RATE)
    groups: dict[int, list[Event]] = {}
    for e in events:
        groups.setdefault(0 if oneshot else e.sid, []).append(e)

    def ranked(group: list[Event]) -> list[Event]:
        cen = np.median([e.centroid for e in group])
        lvl = np.median([e.peak_db for e in group])

        def score(e: Event) -> float:
            s = min(e.snr, 45.0)
            s -= 8 * abs(np.log2(e.centroid / cen))
            s -= 0.6 * abs(e.peak_db - lvl)
            if e.end - e.at < need:
                s -= 30
            return s

        return sorted(group, key=score, reverse=True)

    queues = [ranked(g) for g in groups.values()]
    chosen: list[Event] = []
    while len(chosen) < n and any(queues):
        for q in queues:
            if q and len(chosen) < n:
                chosen.append(q.pop(0))
    # Spread them through the recording order (stable, varied).
    return sorted(chosen, key=lambda e: (e.sid, e.at))


# --- Recipes ----------------------------------------------------------------


@dataclass(frozen=True)
class Set:
    """A footstep-like set: takes cut from recordings of single events."""

    path: str  # under godot/assets/audio, no _N suffix
    sources: tuple[int, ...]
    lufs: float
    takes: int = 8
    length: float = 0.4  # seconds kept after the onset
    pre: float = 0.006  # seconds kept before the onset
    hp: float = 60.0
    lp: float = 0.0
    bands: tuple[tuple[str, float, float, float], ...] = ()
    squash_db: float = -12.0
    ratio: float = 2.5
    attack_ms: float = 3.0
    floor_db: float = -38.0  # expander threshold under the peak
    min_gap: float = 0.22
    thresh_db: float = -24.0
    fade_out: float = 0.4
    # One-shot files: each is one take, from its first onset to its end.
    oneshot: bool = False
    # Spectral gate against the recording's own floor (hiss, room tone).
    denoise: bool = True
    drive_db: float = 4.0


def saturate(x: np.ndarray, drive_db: float) -> np.ndarray:
    """Soft clip `drive_db` into the take's peak: rounds off a click so the
    body under it carries, the way a game mix squashes close foley."""
    if drive_db <= 0:
        return x
    peak = np.abs(x).max() + 1e-12
    g = 10 ** (drive_db / 20)
    return np.tanh(x / peak * g) / np.tanh(g) * peak


def finish(
    x: np.ndarray,
    lufs: float,
    bands,
    squash_db,
    ratio,
    attack_ms,
    length,
    fade_out,
    drive_db: float = 0.0,
):
    x = x[: int(length * RATE)]
    x = eq(x, bands)
    x = compress(x, squash_db, ratio, attack_ms)
    x = saturate(x, drive_db)
    x = fades(x, 1.0, fade_out)
    x *= 10 ** ((lufs - loudness(x)) / 20)
    return limit(x, -1.0)


def build_set(s: Set) -> list[np.ndarray]:
    events: list[Event] = []
    for sid in s.sources:
        found = copy.deepcopy(find_events(sid, s.hp, s.min_gap, s.thresh_db))
        if s.oneshot and found:
            # The whole file from its first onset: the step and its cloth.
            first = found[0]
            first.end = len(load(sid))
            first.peak_db = max(e.peak_db for e in found)
            found = [first]
        events += found
    chosen = pick(events, s.takes, s.length, s.oneshot)
    takes = []
    for e in chosen:
        x = load(e.sid)
        a = max(0, e.at - int(s.pre * RATE))
        b = min(e.end - int(0.01 * RATE), e.at + int(s.length * RATE))
        y = band(x[a:b], s.hp, s.lp)
        if s.denoise:
            y = denoise(y, e.sid)
        y = expand(y, s.floor_db)
        takes.append(
            finish(
                y,
                s.lufs,
                s.bands,
                s.squash_db,
                s.ratio,
                s.attack_ms,
                s.length + s.pre,
                s.fade_out,
                s.drive_db,
            )
        )
    return takes
