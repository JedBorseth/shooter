# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "pyloudnorm>=0.1.1", "numba>=0.60"]
# ///
"""Renders listening clips of your own gunfire, mixed the way the game plays it.

This plays a weapon's layers the way ``viewmodel.rs`` does (each picked from its
numbered takes without repeating, with the same pitch spread and levels), then
through the game's buses: the tails under their sidechain compressor, everything
through the Weapons compressor, and the master limiter. The compressor and the
limiter are Godot's own arithmetic, written out: its compressor counts every dB
over the threshold as 2.08, so a ratio of 1.5 is a slope of about 3:1 and the old
ratio of 4 made loud shots come out quieter than soft ones. A spray rendered here
measures the same as one recorded in the game (``godot/tests/audio_bench.gd``).

Each clip is three single shots, then a burst at the weapon's fire rate.
``compare`` puts several builds of the same gun one after another, with a
spoken-free gap of silence between them, and prints loudness numbers for each.

    uv run tools/audio_preview.py compare OUT.mp3 m4 godot/assets/audio/weapons /tmp/new
    uv run tools/audio_preview.py compare OUT.mp3 m4 old=DIR new=DIR
    uv run tools/audio_preview.py compare OUT.mp3 m4 --space hall DIR
    uv run tools/audio_preview.py compare OUT.mp3 m4 --suppressed DIR
"""

from __future__ import annotations

import argparse
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pyloudnorm
import soundfile as sf
from numba import njit
from scipy import signal

RATE = 48_000
ROOT = Path(__file__).resolve().parent.parent
SCENES = ROOT / "godot" / "scenes" / "weapons"
DATA = ROOT / "godot" / "data" / "weapons"

# viewmodel.rs defaults, overridden per gun by its view scene.
DEFAULTS = {
    "fire_volume_db": -6.0,
    "snap_db": 2.0,
    "body_db": 0.0,
    "tail_db": -3.0,
    "mech_db": -16.0,
}
# gunfire.rs: what a suppressor takes off the close layer (its own recording),
# the body, the tails and the action; how much louder the thump of a first shot
# is, and after how long a pause a shot is one; and the last round's action.
SUPPRESSED = {"snap": 4.0, "body": 17.0, "tail": 17.0, "mech": 3.0}
FIRST_SHOT_DB, FIRST_SHOT_GAP = 2.0, 0.3
LAST_ROUND_DB = 4.0
# default_bus_layout.tres: threshold, ratio, attack, release, makeup gain.
WEAPONS_BUS = (-14.0, 1.5, 0.005, 0.09, 2.0)
TAILS_BUS = (-24.0, 1.7, 0.003, 0.2, 0.0)
# Single shots, then (shots, seconds between shots) for the burst.
SEMI = {"m1911": (6, 0.17), "m870": (3, 1.0), "m40": (3, 1.3), "br3": (3, 0.075)}


def settings(gun: str) -> dict[str, float]:
    values = dict(DEFAULTS)
    scene = SCENES / f"{gun}_view.tscn"
    if not scene.exists():  # a view named otherwise (the M1911's is pistol_view)
        scene = next(
            (
                p
                for p in SCENES.glob("*_view.tscn")
                if f'weapon = "{gun}"' in p.read_text()
            ),
            scene,
        )
    if scene.exists():
        for key in values:
            m = re.search(rf"^{key} = (-?[\d.]+)", scene.read_text(), re.MULTILINE)
            if m:
                values[key] = float(m.group(1))
    return values


def burst(gun: str) -> tuple[int, float]:
    if gun in SEMI:
        return SEMI[gun]
    rpm = 700
    ron = DATA / f"{gun}.ron"
    if ron.exists():
        m = re.search(r"rounds_per_minute: (\d+)", ron.read_text())
        if m:
            rpm = int(m.group(1))
    return 10, 60.0 / rpm


def load(path: Path) -> np.ndarray:
    data, rate = sf.read(path, always_2d=True, dtype="float64")
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    if rate != RATE:
        g = np.gcd(rate, RATE)
        data = signal.resample_poly(data, RATE // g, rate // g, axis=0)
    return data


def takes(folder: Path, name: str) -> list[np.ndarray]:
    out = []
    for i in range(1, 9):
        found = [folder / f"{name}_{i}.{ext}" for ext in ("wav", "ogg")]
        found = [p for p in found if p.exists()]
        if not found:
            break
        out.append(load(found[0]))
    return out


class Picker:
    """AudioStreamRandomizer: never the same take twice in a row, ±1.5 dB."""

    def __init__(self, items: list[np.ndarray], rng: np.random.Generator):
        self.items, self.rng, self.last = items, rng, -1

    def pick(self) -> np.ndarray:
        choices = [i for i in range(len(self.items)) if i != self.last] or [0]
        self.last = int(self.rng.choice(choices))
        gain = 10 ** (self.rng.uniform(-1.5, 1.5) / 20)
        return self.items[self.last] * gain


def repitch(x: np.ndarray, pitch: float) -> np.ndarray:
    n = int(len(x) / pitch)
    src = np.arange(n) * pitch
    return np.stack([np.interp(src, np.arange(len(x)), x[:, c]) for c in range(2)], 1)


@njit(cache=True)
def _reduction(
    level: np.ndarray, threshold: float, ratio: float, attack: float, release: float
) -> np.ndarray:
    """``AudioEffectCompressor``'s gain for each sample's peak level."""
    a, r = np.exp(-1 / (attack * RATE)), np.exp(-1 / (release * RATE))
    held, out = 0.0, np.empty(len(level))
    for i, v in enumerate(level):
        over = 2.08136898 * 20 * np.log10(max(v, 1e-12) / threshold)
        over = max(over, 0.0)
        c = a if over > held else r
        held = over + c * (held - over)
        out[i] = 10 ** (-held * (ratio - 1) / ratio / 20)
    return out


def compressor(
    x: np.ndarray,
    threshold_db: float,
    ratio: float,
    attack: float,
    release: float,
    gain_db: float,
    key: np.ndarray | None = None,
) -> np.ndarray:
    """Godot's compressor, listening to ``key`` instead when it has a sidechain."""
    level = np.abs(x if key is None else key).max(axis=1)
    gain = _reduction(level, 10 ** (threshold_db / 20), ratio, attack, release)
    return x * gain[:, None] * 10 ** (gain_db / 20)


@njit(cache=True)
def _limited(
    x: np.ndarray, ceiling: float, release: float, attack: float, sustain: float
) -> np.ndarray:
    """``AudioEffectHardLimiter``: a 2 ms look-ahead, held over 20 ms."""
    n = len(x)
    out = np.empty_like(x)
    delay = int(np.ceil(RATE * attack)) + 1
    line, at = np.zeros((delay, 2)), 0
    step = int(RATE * attack)
    size = int(np.ceil(RATE * (attack + sustain) + 1))
    lows, mark = np.ones((size + step - 1) // step), 0
    gain = target = 1.0
    releasing = attacking = 0.0
    for i in range(n):
        peak = max(abs(x[i, 0]), abs(x[i, 1]))
        releasing = min(max(0.0, releasing - 1 / RATE), release)
        if releasing > 0:
            gain = target + (1 - target) * (1 - releasing / release)
        if peak * gain > ceiling:
            target, releasing, attacking = ceiling / peak, release, attack
        attacking = max(0.0, attacking - 1 / RATE)
        if attacking > 0:
            gain = target + (gain - target) * (1 - attacking / attack)
        k = mark // step
        if mark % step == 0:
            lows[k] = 1.0
        lows[k] = min(lows[k], gain)
        mark = (mark + 1) % size
        for low in lows:
            gain = min(gain, low)
        out[i] = line[at] * gain
        line[at] = x[i]
        at = (at + 1) % delay
    return out


def limiter(x: np.ndarray, ceiling_db: float = -0.5) -> np.ndarray:
    return _limited(np.ascontiguousarray(x), 10 ** (ceiling_db / 20), 0.08, 0.002, 0.02)


# Voices per space tail, as `audio::TAIL_VOICES`.
TAIL_VOICES = 8


def render(
    folder: Path,
    gun: str,
    seed: int = 7,
    space: str = "open",
    times: list[float] | None = None,
    suppressed: bool = False,
) -> np.ndarray:
    """``space`` picks a four-space gun's tail (open, walls, small, hall);
    ``times`` overrides the shots (seconds), else three singles and a burst."""
    if (folder / gun / "tail_open_1.ogg").exists():
        return render_spaces(folder, gun, seed, space, times, suppressed)
    rng = np.random.default_rng(seed)
    s = settings(gun)
    layers = {}
    for name, offset in (
        ("snap", s["snap_db"]),
        ("body", s["body_db"]),
        ("tail", s["tail_db"]),
        ("mech", s["mech_db"]),
    ):
        found = takes(folder / gun, name)
        if found:
            layers[name] = (
                Picker(found, rng),
                10 ** ((s["fire_volume_db"] + offset) / 20),
            )
    if times is None:
        count, gap = burst(gun)
        times = [0.0, 0.7, 1.4] + [2.6 + i * gap for i in range(count)]
    total = int((times[-1] + 3.5) * RATE)
    mix = np.zeros((total, 2))
    tail_end = None
    last_tail, last_at = np.zeros((0, 2)), 0
    for t in times:
        at = int(t * RATE)
        pitch = rng.uniform(0.96, 1.04)
        for name, (picker, gain) in layers.items():
            x = (
                repitch(
                    picker.pick(), pitch if name != "mech" else rng.uniform(0.97, 1.03)
                )
                * gain
            )
            if name == "tail":
                # One tail at a time: the next shot cuts the last (5 ms fade).
                if tail_end is not None and tail_end > at:
                    f = min(int(0.005 * RATE), total - at)
                    mix[at : at + f] -= (
                        last_tail[at - last_at : at - last_at + f]
                        * np.linspace(0, 1, f)[:, None]
                    )
                    end = min(tail_end, total)
                    mix[at + f : end] -= last_tail[at - last_at + f : end - last_at]
                last_tail, last_at = x, at
                tail_end = at + len(x)
            end = min(at + len(x), total)
            mix[at:end] += x[: end - at]
    return limiter(compressor(mix, *WEAPONS_BUS))


def render_spaces(
    folder: Path,
    gun: str,
    seed: int,
    space: str,
    times: list[float] | None,
    suppressed: bool = False,
) -> np.ndarray:
    """A four-space gun: the close layer, the thump and the action on every shot
    and the space's tail with `TAIL_VOICES` voices (the oldest cut with a 5 ms
    fade), as `viewmodel.rs` plays them. The last shot is the magazine's last."""
    rng = np.random.default_rng(seed)
    s = settings(gun)
    names = {
        "snap": "sup" if suppressed else "snap",
        "body": "body",
        "tail": f"tail_{space}",
        "mech": "mech",
        "last": "last",
    }
    layers, gains = {}, {}
    for layer, name in names.items():
        found = takes(folder / gun, name)
        if not found:
            continue
        kind = "mech" if layer == "last" else layer
        level = s["fire_volume_db"] + s[f"{kind}_db"]
        level -= SUPPRESSED[kind] if suppressed else 0.0
        level += LAST_ROUND_DB if layer == "last" else 0.0
        layers[layer], gains[layer] = Picker(found, rng), 10 ** (level / 20)
    if times is None:
        count, gap = burst(gun)
        times = [0.0, 0.7, 1.4] + [2.6 + i * gap for i in range(count)]
    total = int((times[-1] + 5.0) * RATE)
    close, tails = np.zeros((total, 2)), np.zeros((total, 2))
    voices: list[tuple[np.ndarray, int]] = []

    def place(bus: np.ndarray, x: np.ndarray, at: int) -> None:
        end = min(at + len(x), total)
        bus[at:end] += x[: end - at]

    before = -np.inf
    for t in times:
        at = int(t * RATE)
        pitch = rng.uniform(0.96, 1.04)
        first = 10 ** (FIRST_SHOT_DB / 20) if t - before > FIRST_SHOT_GAP else 1.0
        before = t
        for layer, louder in (("snap", 1.0), ("body", first)):
            if layer in layers:
                y = repitch(layers[layer].pick(), pitch) * gains[layer] * louder
                place(close, y, at)
        action = "last" if t == times[-1] and "last" in layers else "mech"
        if action in layers:
            y = repitch(layers[action].pick(), rng.uniform(0.97, 1.03)) * gains[action]
            place(close, y, at)
        y = repitch(layers["tail"].pick(), pitch) * gains["tail"]
        if len(voices) >= TAIL_VOICES:
            old, old_at = voices.pop(0)
            off = at - old_at
            if off < len(old):
                rest = old[off:].copy()
                f = min(int(0.005 * RATE), len(rest))
                ramp = np.ones(len(rest))
                ramp[:f] = np.linspace(0, 1, f)
                place(tails, -rest * ramp[:, None], at)
        voices.append((y, at))
        place(tails, y, at)
    tails = compressor(tails, *TAILS_BUS, key=close)
    return limiter(compressor(close + tails, *WEAPONS_BUS))


def numbers(x: np.ndarray) -> str:
    meter = pyloudnorm.Meter(RATE)
    lufs = meter.integrated_loudness(x)
    mono = x.mean(axis=1)
    first = mono[: int(0.3 * RATE)]
    shot = mono[: int(0.12 * RATE)]
    spec = np.abs(np.fft.rfft(first)) ** 2
    f = np.fft.rfftfreq(len(first), 1 / RATE)
    total = spec.sum()
    band = lambda a, b: 10 * np.log10(spec[(f >= a) & (f < b)].sum() / total)
    crest = 20 * np.log10(np.abs(shot).max() / np.sqrt(np.mean(shot**2)))
    return (
        f"{lufs:6.1f} LUFS  crest {crest:4.1f} dB  sub<80 {band(20, 80):5.1f}  "
        f"low80-250 {band(80, 250):5.1f}  mid250-2k {band(250, 2000):5.1f}  "
        f"high2k+ {band(2000, 20000):5.1f} dB (share of first 300 ms)"
    )


def compare(
    out: Path,
    gun: str,
    sources: list[str],
    match: bool = False,
    space: str = "open",
    suppressed: bool = False,
) -> None:
    """With ``match``, every build is brought to the first one's integrated
    loudness, so a comparison is not won by whichever is louder."""
    parts = []
    meter = pyloudnorm.Meter(RATE)
    reference = None
    for i, src in enumerate(sources):
        label, _, path = src.rpartition("=")
        label = label or f"#{i + 1}"
        x = render(Path(path), gun, space=space, suppressed=suppressed)
        if match:
            lufs = meter.integrated_loudness(x)
            if reference is None:
                reference = lufs
            else:
                x = limiter(x * 10 ** ((reference - lufs) / 20))
        print(f"{gun} {label:>8}: {numbers(x)}")
        parts += [x, np.zeros((int(1.2 * RATE), 2))]
    clip = np.concatenate(parts)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "clip.wav"
        sf.write(wav, clip, RATE, subtype="PCM_24")
        if out.suffix == ".wav":
            wav.replace(out)
        else:
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-loglevel",
                    "error",
                    "-i",
                    str(wav),
                    "-b:a",
                    "256k",
                    str(out),
                ],
                check=True,
            )


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("compare", help="one clip of a gun from several builds")
    c.add_argument("out", type=Path)
    c.add_argument("gun")
    c.add_argument("sources", nargs="+", help="[label=]weapons folder")
    c.add_argument("--match", action="store_true", help="match loudness to the first")
    c.add_argument(
        "--space",
        default="open",
        choices=["open", "walls", "small", "hall"],
        help="which tail of a four-space gun",
    )
    c.add_argument("--suppressed", action="store_true", help="with a suppressor on")
    args = parser.parse_args()
    compare(args.out, args.gun, args.sources, args.match, args.space, args.suppressed)


if __name__ == "__main__":
    main()
