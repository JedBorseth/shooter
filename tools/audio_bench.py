# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "numpy>=2",
#   "scipy>=1.14",
#   "soundfile>=0.12",
#   "pyloudnorm>=0.1.1",
# ]
# ///
"""Numbers from what the game's own mixer played.

``bench DIR`` reads the recordings `godot/tests/audio_bench.gd` made and prints,
for each case, the bus that carries it: loudest 100 ms (dBFS, after the bus's
fader), peak, spectral centroid, the share of energy above 5 kHz, how far left
or right it sits (right minus left, dB), and how many separate hits it has.

``guns DIR`` reads its `gun_*` and `mine_*` cases and prints one table: each gun's
loudness (LUFS over the loudest 400 ms, the mean of its shots) at each range, and
in your own hands. The M40 should top every column.

``match DIR`` reads the one `godot/tests/record_match_audio.gd` made of a real
match and prints each bus's loudness and peak, how much of the match the final
mix spends near the limiter, and how far the footsteps sit above everything
else at the moments they sound. Then its busiest 10 seconds: true peak,
loudness, how far the limiter turns the mix down, and how clearly each sound a
player must not miss (`SIGNALS`) would be heard over them.

    uv run tools/audio_bench.py bench DIR [--against OLD_DIR]
    uv run tools/audio_bench.py guns DIR
    uv run tools/audio_bench.py match DIR
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
from pathlib import Path

import numpy as np
import pyloudnorm
import soundfile as sf
from scipy import signal

BUSES = ("Weapons", "Effects", "Footsteps", "Ambience", "UI", "Player", "Voice")
#: The bus each kind of case is judged on, by the start of its name; anything
#: not listed is judged on the bus with the most energy.
JUDGED = {
    **{f"enemy_{gun}": "Weapons" for gun in ("m4", "ak47", "pdw9", "m40")},
    "enemy_reload": "Effects",
    "enemy_switch": "Effects",
    "enemy_": "Footsteps",
    "friendly_": "Footsteps",
    "own_sprint": "Footsteps",
    "own_walk": "Footsteps",
    "own_m4": "Weapons",
    "own_slide": "Footsteps",
    "own_jump": "Footsteps",
    "own_hits": "UI",
}
#: Footsteps are told apart by the band the boot's click and the surface's
#: texture live in; below it, gunfire and explosions sit.
STEP_BAND = (1000.0, 8000.0)
#: What a player must hear over a firefight: files under assets/audio, the bus,
#: and the level the game plays them at there (dB), distance included.
SIGNALS = {
    "hit": ("ui/hit", "UI", -6.0),
    "headshot": ("ui/hit_head", "UI", -6.0),
    "kill": ("ui/kill", "UI", -6.0),
    "low ammo (last rounds)": ("weapons/m4/hollow", "Weapons", -6.0),
    "next hill": ("ui/hardpoint_call", "UI", -10.0),
    "30 s left": ("ui/time_warning", "UI", -6.0),
    "bomb planted": ("ui/charge_planted", "UI", -6.0),
    # Falls off by the inverse of distance from 6 m, and the grenade from 4 m.
    "bomb beep, 5 m": ("world/charge_beep", "Effects", -2.4),
    "bomb beep, 15 m": ("world/charge_beep", "Effects", -12.0),
    "grenade bounce, 4 m": ("equipment/bounce", "Effects", 0.0),
    "grenade bounce, 8 m": ("equipment/bounce", "Effects", -6.0),
}
ASSETS = Path(__file__).resolve().parent.parent / "godot/assets/audio"


def db(x: float) -> float:
    return 20.0 * np.log10(max(float(x), 1e-9))


def read(path: Path, fader_db: float) -> tuple[np.ndarray, int]:
    data, rate = sf.read(path, always_2d=True, dtype="float64")
    return data * 10 ** (fader_db / 20), rate


def frames(x: np.ndarray, rate: int, seconds: float) -> np.ndarray:
    """RMS over both channels in back-to-back windows."""
    n = int(rate * seconds)
    count = len(x) // n
    if count == 0:
        return np.zeros(1)
    cut = x[: count * n].reshape(count, n, -1)
    return np.sqrt((cut**2).mean(axis=(1, 2)))


def hits(x: np.ndarray, rate: int) -> int:
    """Separate onsets: 10 ms level jumps that stand 9 dB over the last 60 ms."""
    level = 20 * np.log10(frames(x, rate, 0.01) + 1e-7)
    count, last = 0, -100
    for i in range(6, len(level)):
        if level[i] > level[i - 6 : i - 1].mean() + 9 and level[i] > level.max() - 25:
            if i - last > 5:
                count += 1
            last = i
    return count


def measure(x: np.ndarray, rate: int) -> dict[str, float]:
    mono = x.mean(axis=1)
    f, p = signal.welch(mono, rate, nperseg=4096)
    total = p[f > 40].sum() + 1e-20
    left, right = (np.sqrt((x[:, c] ** 2).mean()) for c in (0, 1))
    return {
        "loud": db(frames(x, rate, 0.1).max()),
        "peak": db(np.abs(x).max()),
        "centroid": float((f * p).sum() / (p.sum() + 1e-20)),
        "high": 100 * float(p[f > 5000].sum() / total),
        "side": db(right) - db(left),
        "hits": hits(x, rate),
    }


def bench(folder: Path) -> dict[str, dict]:
    levels = json.loads((folder / "levels.json").read_text())
    out = {}
    for path in sorted(folder.glob("*.Master.wav")):
        case = path.name.removesuffix(".Master.wav")
        stems = {}
        for bus in BUSES:
            data, rate = read(folder / f"{case}.{bus}.wav", levels[bus])
            stems[bus] = data
        judged = next((b for k, b in JUDGED.items() if case.startswith(k)), None)
        if judged is None:
            judged = max(
                (b for b in BUSES if b != "Ambience"), key=lambda b: (stems[b] ** 2).sum()
            )
        out[case] = {"bus": judged} | measure(stems[judged], rate)
        if "under_fire" in case:
            out[case]["over"], out[case]["gaps"] = over_the_rest(stems, rate)
    return out


def over_the_rest(stems: dict[str, np.ndarray], rate: int) -> tuple[float, float]:
    """How far (dB) the footsteps stand over everything else in their own band
    (`STEP_BAND`), at the moments they sound (the loudest tenth of 50 ms windows,
    median): over the whole of each moment, then in its gaps, the quietest third
    of the rest's 5 ms slices. Under automatic fire the ear picks a step out in
    the gaps between rounds."""
    sos = signal.butter(4, STEP_BAND, "bandpass", fs=rate, output="sos")
    n = min(len(x) for x in stems.values())
    steps = signal.sosfilt(sos, stems["Footsteps"][:n], axis=0)
    rest = signal.sosfilt(
        sos, sum(x[:n] for b, x in stems.items() if b != "Footsteps"), axis=0
    )
    a, b = (frames(x, rate, 0.005) for x in (steps, rest))
    count = len(a) // 10
    a, b = (x[: count * 10].reshape(count, 10) ** 2 for x in (a, b))
    loud = a.mean(axis=1) >= np.quantile(a.mean(axis=1), 0.9)
    a, b = a[loud], b[loud]
    whole = a.mean(axis=1) / (b.mean(axis=1) + 1e-14)
    quiet = np.sort(b, axis=1)[:, :3].mean(axis=1)
    gaps = a.mean(axis=1) / (quiet + 1e-14)
    return tuple(float(10 * np.log10(np.median(x) + 1e-14)) for x in (whole, gaps))


def print_bench(new: dict[str, dict], old: dict[str, dict] | None) -> None:
    print(
        f"{'case':34} {'bus':10} {'100ms':>7} {'peak':>6} {'centroid':>8} {'>5k %':>6}"
        f" {'side':>6} {'hits':>4}" + ("   change: 100ms, >5k, side, hits" if old else "")
    )
    for case, m in new.items():
        line = (
            f"{case:34} {m['bus']:10} {m['loud']:7.1f} {m['peak']:6.1f} {m['centroid']:8.0f}"
            f" {m['high']:6.1f} {m['side']:6.1f} {m['hits']:4d}"
        )
        if old and case in old:
            o = old[case]
            line += (
                f"   {m['loud'] - o['loud']:+6.1f} {m['high'] - o['high']:+6.1f}"
                f" {m['side'] - o['side']:+6.1f} {m['hits'] - o['hits']:+4d}"
            )
        if "over" in m:
            line += f"   steps over the rest {m['over']:+.1f} dB, in the gaps {m['gaps']:+.1f}"
            if old and "over" in old.get(case, {}):
                line += f" (was {old[case]['over']:+.1f}, {old[case]['gaps']:+.1f})"
        print(line)


def shot_loudness(x: np.ndarray, rate: int, rounds: int) -> float:
    """Mean over the `rounds` loudest shots, a second or more apart, of each one's
    loudest 400 ms (K-weighted, LUFS)."""
    for stage in pyloudnorm.Meter(rate)._filters.values():
        x = signal.lfilter(stage.b, stage.a, x, axis=0)
    power = np.concatenate([[0.0], np.cumsum((x**2).sum(axis=1))])
    window = int(0.4 * rate)
    momentary = (power[window:] - power[:-window]) / window
    loudest = []
    for _ in range(rounds):
        at = int(momentary.argmax())
        loudest.append(-0.691 + 10 * np.log10(momentary[at] + 1e-12))
        momentary[max(0, at - int(0.9 * rate)) : at + int(0.9 * rate)] = 0.0
    return float(np.mean(loudest))


def guns(folder: Path) -> None:
    fader = json.loads((folder / "levels.json").read_text())["Weapons"]
    table: dict[str, dict[str, float]] = {}
    for path in sorted(folder.glob("*.Weapons.wav")):
        kind, _, rest = path.name.removesuffix(".Weapons.wav").partition("_")
        if kind not in ("gun", "mine"):
            continue
        gun, _, distance = rest.partition("_")
        x, rate = read(path, fader)
        table.setdefault(gun, {})[distance or "mine"] = shot_loudness(x, rate, 4 if kind == "gun" else 3)
    columns = sorted({c for row in table.values() for c in row})
    print(f"{'gun':8}" + "".join(f"{c:>8}" for c in columns))
    for gun, row in sorted(table.items(), key=lambda kv: -max(kv[1].values())):
        print(f"{gun:8}" + "".join(f"{row.get(c, np.nan):8.1f}" for c in columns))


def match(folder: Path) -> None:
    levels = json.loads((folder / "levels.json").read_text())
    stems, rate = {}, 0
    for bus in BUSES:
        stems[bus], rate = read(folder / f"match.{bus}.wav", levels[bus])
    master, _ = read(folder / "match.Master.wav", levels["Master"])
    # A bus can miss the first mix or two, and all stop together.
    for bus, x in stems.items():
        stems[bus] = np.pad(x, ((max(len(master) - len(x), 0), 0), (0, 0)))
    print(f"{len(master) / rate:.0f} s")
    print(f"{'bus':10} {'LUFS':>6} {'peak':>6} {'loudest 100 ms':>15} {'sounding %':>11}")
    for bus, x in {"mix": master, **stems}.items():
        lufs = pyloudnorm.Meter(rate).integrated_loudness(x)
        level = 20 * np.log10(frames(x, rate, 0.1) + 1e-7)
        print(
            f"{bus:10} {lufs:6.1f} {db(np.abs(x).max()):6.1f} {level.max():15.1f}"
            f" {100 * np.mean(level > -60):11.0f}"
        )
    near = np.abs(master).max(axis=1) > 10 ** (-1.0 / 20)
    print(f"samples within 0.5 dB of the limiter's ceiling: {100 * near.mean():.3f} %")
    steps = frames(stems["Footsteps"], rate, 0.05)
    if (steps > 10 ** (-60 / 20)).any():
        over, gaps = over_the_rest(stems, rate)
        print(f"footsteps over everything else (1-8 kHz): {over:+.1f} dB, in the gaps {gaps:+.1f}")
    busiest(master, stems, levels, rate)


def true_peak(x: np.ndarray) -> float:
    return db(np.abs(signal.resample_poly(x, 4, 1, axis=0)).max())


def busiest(
    master: np.ndarray, stems: dict[str, np.ndarray], levels: dict[str, float], rate: int
) -> None:
    n = min(len(master), *(len(x) for x in stems.values()))
    guns = frames(stems["Weapons"][:n] + stems["Effects"][:n], rate, 1.0) ** 2
    first = int(np.convolve(guns, np.ones(10), "valid").argmax())
    cut = slice(first * rate, (first + 10) * rate)
    mix = master[cut]
    # The Master slider comes after the limiter, and is not its doing.
    dry = sum(x[cut] for x in stems.values()) * 10 ** (levels["Master"] / 20)
    loudness = pyloudnorm.Meter(rate).integrated_loudness(mix)
    print(f"\nbusiest 10 s, from {first} s: {loudness:.1f} LUFS, true peak {true_peak(mix):.1f} dBTP")
    # The limiter looks ahead, so the mix comes out late. Then what it took off,
    # 10 ms at a time, where anything was playing.
    peak = db(np.abs(dry).max()) - levels["Master"]
    late = signal.correlate(mix.mean(axis=1), dry.mean(axis=1), mode="full", method="fft")
    late = int(np.abs(late).argmax()) - (len(dry) - 1)
    before = frames(dry[max(-late, 0) :], rate, 0.01)
    after = frames(mix[max(late, 0) :], rate, 0.01)
    before, after = before[: len(after)], after[: len(before)]
    on = before > 10 ** (-50 / 20)
    down = 20 * np.log10(before[on] / np.maximum(after[on], 1e-7))
    print(
        f"  before the limiter it peaks at {peak:+.1f} dBFS; the limiter takes off"
        f" over 1 dB {100 * np.mean(down > 1):.1f}% of the time, at most {down.max():.1f} dB"
    )
    print(f"  {'over the fight, in its clearest third of an octave':52} {'median':>7} {'worst 10%':>10}")
    for name, (base, bus, level) in SIGNALS.items():
        name_of = re.compile(re.escape(Path(base).name) + r"(_\d+)?\.(ogg|wav)")
        takes = sorted(p for p in (ASSETS / base).parent.iterdir() if name_of.fullmatch(p.name))
        over = clearness(takes, 10 ** ((level + levels[bus]) / 20), mix, rate)
        print(f"  {name:52} {np.median(over):+7.1f} {np.quantile(over, 0.1):+10.1f}")


def clearness(takes: list[Path], gain: float, mix: np.ndarray, rate: int) -> list[float]:
    """How far (dB) a sound stands over the mix in the third of an octave where
    it stands out most, in the best 40 ms of its first 0.4 s, for each moment it
    could start at."""
    edges = 2 ** np.arange(np.log2(200), np.log2(12_000), 1 / 3)

    def bands(x: np.ndarray) -> np.ndarray:
        f, _, z = signal.stft(x.mean(axis=1), rate, nperseg=1920, noverlap=960, boundary=None)
        power = np.abs(z) ** 2
        return np.array(
            [power[(f >= a) & (f < b)].sum(axis=0) for a, b in itertools.pairwise(edges)]
        )

    fight = bands(mix)
    over = []
    for i, start in enumerate(range(0, fight.shape[1] - 20, 9)):
        x, r = sf.read(takes[i % len(takes)], always_2d=True)
        x = signal.resample_poly(x, rate, r, axis=0) * gain
        x = np.concatenate([np.zeros((960, x.shape[1])), x, np.zeros((1920, x.shape[1]))])
        heard = bands(x)[:, :20]
        under = fight[:, start : start + heard.shape[1]]
        over.append(float(10 * np.log10((heard / (under + 1e-14)).max() + 1e-14)))
    return over


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("bench")
    b.add_argument("dir", type=Path)
    b.add_argument("--against", type=Path)
    g = commands.add_parser("guns")
    g.add_argument("dir", type=Path)
    m = commands.add_parser("match")
    m.add_argument("dir", type=Path)
    args = parser.parse_args()
    if args.command == "bench":
        print_bench(bench(args.dir), bench(args.against) if args.against else None)
    elif args.command == "guns":
        guns(args.dir)
    else:
        match(args.dir)


if __name__ == "__main__":
    main()
