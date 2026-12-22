# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "pyloudnorm>=0.1.1", "remotezip>=0.12"]
# ///
"""Builds the sounds designed in SuperCollider (``tools/sound_design/``).

A design layers, shapes, and (indoors) convolves slices of real CC0 recordings
in SuperCollider, rendered offline; nothing is synthesized. ``<name>.scd`` is a
design, ``<name>.toml`` its recordings and sets. This tool does the rest: it fetches each recording by a pinned SHA-256, runs ``sclang`` and
``scsynth``, trims and levels every take, refuses one that is not clean
(`check`), and writes the game's files.

    uv run tools/build_sound_design.py build [--only metal,pin]
    uv run tools/build_sound_design.py report [--old DIR]
    uv run tools/build_sound_design.py preview OUT_DIR --old DIR

``report`` measures the files in the game, against an older copy of
``godot/assets/audio`` if given. ``preview`` writes a listening clip per set,
old then new, at the levels the game plays them. After a build, run
``godot --headless --path godot --import``.

Needs SuperCollider 3.13 (``sclang``, ``scsynth``) with its standard plugins,
and ffmpeg for ``preview``. No display, sound card, or JACK server is used.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_weapon_audio as weapons  # noqa: E402
import recorded_audio as ra  # noqa: E402
from recorded_audio import AUDIO, RATE, freesound  # noqa: E402

DESIGNS = Path(__file__).resolve().parent / "sound_design"
CACHE = Path.home() / ".cache/shooter-sound-design"
RAW_CACHE = Path.home() / ".cache/shooter-weapon-foley"


@dataclass(frozen=True)
class Set:
    """How a rendered set is finished: where it goes, how loud each take is
    (LUFS, padded to 0.5 s), and how it is trimmed."""

    # Under godot/assets/audio, without `_N` and the suffix.
    path: str
    lufs: float
    # The longest a take may be, and its closing fade (seconds).
    longest: float = 0.6
    fade: float = 0.04
    # The game's play level (dB), and the time between takes, for the clip.
    play_db: float = -6.0
    gap: float = 0.5
    # The set it replaces, when it had another name.
    was: str = ""
    # One sound, saved without a number.
    single: bool = False
    # ".wav" for the sounds the game keeps uncompressed.
    suffix: str = ".ogg"
    # A loop: how long its end is blended into its start (seconds).
    loop: float = 0.0
    # A stereo sound's opening fade (seconds).
    rise: float = 0.002


@dataclass(frozen=True)
class Design:
    """`tools/sound_design/<name>.scd` and the `<name>.toml` beside it: the
    recordings it cuts from (all CC0, checked on each sound's page) and its
    sets. Each design stands alone, so one can be reverted without the others."""

    name: str
    sources: dict[str, ra.Source]
    sets: dict[str, Set]
    # The Free Firearm Library's raw tracks it cuts from, and which of a
    # track's two microphones: `[tracks.x]`, `name = "D_25"`, `mic = 0`.
    tracks: dict[str, dict]
    # The recordings it uses in stereo (`stereo = true`).
    stereo: frozenset[str]


def preview_url(sid: int, file: str) -> str:
    return f"https://cdn.freesound.org/previews/{sid // 1000}/{file}-hq.ogg"


def designs() -> list[Design]:
    found = []
    for path in sorted(DESIGNS.glob("*.toml")):
        told = tomllib.loads(path.read_text())
        sources = {
            key: freesound(
                s["id"], s["user"], s["title"], preview_url(s["id"], s["file"]), s["sha256"]
            )
            for key, s in told["sources"].items()
        }
        sets = {k: Set(**v) for k, v in told["sets"].items()}
        stereo = frozenset(k for k, s in told["sources"].items() if s.get("stereo"))
        found.append(Design(path.stem, sources, sets, told.get("tracks", {}), stereo))
    names = [n for d in found for n in d.sets]
    if twice := {n for n in names if names.count(n) > 1}:
        raise SystemExit(f"set in two designs: {', '.join(sorted(twice))}")
    return found


#: The band a footstep is placed by.
STEP_BAND = (1000.0, 8000.0)


def prepare(design: Design, folder: Path) -> None:
    """The design's recordings as 48 kHz mono WAVs named as it calls them, and
    the one measured space: a brick chamber the size of Breakwater's rooms
    (`recorded_audio.ROOM_IR`), scaled to unit energy."""
    for key in design.sources:
        x = ra.fetch(key, design.sources, CACHE, None)
        # `~bed` layers stereo recordings; everything else works in mono.
        if key not in design.stereo:
            x = x.mean(axis=1)
        sf.write(folder / f"{key}.wav", x.astype(np.float32), RATE, subtype="FLOAT")
    raw = weapons.fetch_raw(RAW_CACHE, {t["name"] for t in design.tracks.values()})
    for key, track in design.tracks.items():
        x = ra.read48(raw[track["name"]])[:, track["mic"]]
        sf.write(folder / f"{key}.wav", x.astype(np.float32), RATE, subtype="FLOAT")
    x = ra.room_ir(CACHE).mean(axis=1)
    x /= np.linalg.norm(x)
    sf.write(folder / "kiln.wav", x.astype(np.float32), RATE, subtype="FLOAT")


def render(design: str, sources: Path, out: Path) -> None:
    env = os.environ | {"QT_QPA_PLATFORM": "offscreen"}
    command = ["sclang", "-D", f"{DESIGNS / design}.scd", DESIGNS / "engine.scd", sources, out]
    done = subprocess.run(
        command, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=900
    )
    if "DONE" not in done.stdout or "ERROR" in done.stdout:
        raise SystemExit(done.stdout[-4000:])


def finish(x: np.ndarray, how: Set) -> np.ndarray:
    """Trims to 2 ms before the first sound, ends it where it has died away or
    at the set's longest, fades the ends, and sets its loudness. A loop is only
    joined up and set to its loudness, and a stereo sound keeps its own ends."""
    if how.loop > 0:
        return ra.at_lufs(ra.looped(x - x.mean(axis=0), how.loop), how.lufs)
    if x.ndim == 2:
        x = x[: int(how.longest * RATE)]
        sides = [ra.faded(side, how.rise, how.fade) for side in (x - x.mean(axis=0)).T]
        return ra.at_lufs(np.stack(sides, axis=1), how.lufs)
    level = np.abs(x)
    start = max(0, int(np.argmax(level > level.max() * 0.02)) - int(0.002 * RATE))
    x = x[start : start + int(how.longest * RATE)]
    level = np.sqrt(np.convolve(x**2, np.ones(480) / 480, "same"))
    alive = np.nonzero(level > level.max() * 10 ** (-55 / 20))[0]
    x = x[: alive[-1] + 1]
    x = ra.faded(x - x.mean(), 0.002, min(how.fade, len(x) / RATE / 3))
    for _ in range(3):
        x = ra.limit(ra.at_lufs(x, how.lufs), -2.0)
    return x


def step_level(x: np.ndarray) -> float:
    """The loudest 20 ms in the footstep band (dBFS)."""
    y = signal.sosfilt(signal.butter(4, STEP_BAND, "band", fs=RATE, output="sos"), x)
    n = int(0.02 * RATE)
    y = np.concatenate([y, np.zeros(n)])
    return max(ra_db(np.sqrt((y[i : i + n] ** 2).mean())) for i in range(0, len(y) - n, n // 2))


def ra_db(v: float) -> float:
    return 20 * float(np.log10(max(v, 1e-9)))


def measure(x: np.ndarray) -> dict[str, float]:
    f, p = signal.welch(np.pad(x, (0, 4096)), RATE, nperseg=2048)
    return {
        "lufs": ra.loudness(x),
        "peak": ra_db(np.abs(signal.resample_poly(x, 4, 1)).max()),
        "dc": ra_db(abs(x.mean())),
        "start": ra_db(np.abs(x[:4]).max()),
        "end": ra_db(np.abs(x[-4:]).max()),
        "low": 100 * float(p[f < 120].sum() / p.sum()),
        "centroid": float((f * p).sum() / p.sum()),
        "step": step_level(x),
        "seconds": len(x) / RATE,
    }


def likeness(a: np.ndarray, b: np.ndarray) -> float:
    """How alike two takes are: the peak of their cross-correlation, 0 to 1."""
    c = signal.correlate(a, b, method="fft")
    return float(np.abs(c).max() / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-12))


def stir(x: np.ndarray) -> float:
    """How far (dB) a loop's busiest 20 ms rises over the second around it, in
    the footstep band, its joint included: what makes it more than background."""
    y = signal.sosfilt(signal.butter(4, STEP_BAND, "band", fs=RATE, output="sos"), np.tile(x, 2))
    n = int(0.02 * RATE)
    level = 20 * np.log10(np.sqrt((y[: len(y) // n * n].reshape(-1, n) ** 2).mean(axis=1)) + 1e-9)
    return float((level - signal.medfilt(level, 51))[50:].max())


#: The most a loop may stir (dB) before it could pass for a step or a cue.
CALM = 6.0


def check(name: str, takes: list[np.ndarray], loop: bool = False) -> list[str]:
    """What is wrong with a set: clipping, clicks at either end, DC, loudness
    that jumps from take to take, or takes that repeat each other. A loop has no
    ends, but it may not stir (`stir`)."""
    if loop:
        moved = max(stir(x) for x in takes)
        return [f"{name} stirs by {moved:.1f} dB"] if moved > CALM else []
    wrong = []
    stats = [measure(x) for x in takes]
    for i, m in enumerate(stats, 1):
        if m["peak"] > -0.3:
            wrong.append(f"{name}_{i} peaks at {m['peak']:.1f} dBTP")
        if m["dc"] > -60:
            wrong.append(f"{name}_{i} has a DC offset of {m['dc']:.0f} dB")
        if max(m["start"], m["end"]) > -50:
            wrong.append(f"{name}_{i} starts or ends on a click")
    spread = max(m["lufs"] for m in stats) - min(m["lufs"] for m in stats)
    if spread > 1.5:
        wrong.append(f"{name}: takes differ by {spread:.1f} LU")
    for i in range(len(takes)):
        for j in range(i):
            if (r := likeness(takes[i], takes[j])) > 0.9:
                wrong.append(f"{name}_{j + 1} and _{i + 1} are the same sound ({r:.2f})")
    return wrong


def load(folder: Path, path: str) -> list[np.ndarray]:
    """A set's takes: `path_1`, `path_2`..., or the one file `path`."""
    stem = (folder / path).name
    files = [
        f
        for f in (folder / path).parent.glob(f"{stem}*")
        if f.suffix in (".ogg", ".wav") and re.fullmatch(rf"{re.escape(stem)}(_\d+)?", f.stem)
    ]
    files.sort(key=lambda f: int((re.findall(r"_(\d+)$", f.stem) or [0])[0]))
    return [ra.read48(f).mean(axis=1) for f in files]


def save(how: Set, number: int, x: np.ndarray) -> None:
    path = AUDIO / f"{how.path}{'' if how.single else f'_{number}'}{how.suffix}"
    if how.suffix == ".wav":
        sf.write(path, x.astype(np.float32), RATE, subtype="PCM_16")
    else:
        ra.write_ogg(path, x)


def build(only: list[str]) -> None:
    wrong = []
    for design in designs():
        sets = {n: how for n, how in design.sets.items() if not only or n in only}
        if not sets:
            continue
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            sources, out = Path(tmp) / "in", Path(tmp) / "out"
            sources.mkdir()
            out.mkdir()
            prepare(design, sources)
            render(design.name, sources, out)
            for name, how in sets.items():
                raw = [p for p in out.glob(f"{name}_*.wav") if p.stem[len(name) + 1 :].isdigit()]
                raw.sort(key=lambda p: int(p.stem.rsplit("_", 1)[1]))
                for i, p in enumerate(raw, 1):
                    save(how, i, finish(sf.read(p)[0], how))
                wrong += check(name, load(AUDIO, how.path), how.loop > 0)
                print(f"  {how.path}: {len(raw)} takes")
    if wrong:
        raise SystemExit("not clean:\n  " + "\n  ".join(wrong))


def all_sets() -> list[tuple[str, Set]]:
    return [item for design in designs() for item in design.sets.items()]


def row(label: str, takes: list[np.ndarray]) -> None:
    ms = [measure(x) for x in takes]
    mean = {k: np.mean([m[k] for m in ms]) for k in ms[0]}
    alike = [likeness(takes[i], takes[j]) for i in range(len(takes)) for j in range(i)]
    print(
        f"{label:28} {len(takes):2d} {mean['seconds']:5.2f} s {mean['lufs']:6.1f} LUFS"
        f" ±{(max(m['lufs'] for m in ms) - min(m['lufs'] for m in ms)) / 2:.1f}"
        f"  peak {max(m['peak'] for m in ms):5.1f}  <120 Hz {mean['low']:3.0f}%"
        f"  centroid {mean['centroid']:5.0f}  1-8k {mean['step']:6.1f} dB"
        f"  most alike {max(alike, default=0):.2f}"
    )


def report(old: Path | None) -> None:
    for name, how in all_sets():
        if old and (before := load(old, how.was or how.path)):
            row(f"{name} (before)", before)
        takes = load(AUDIO, how.path)
        row(name, takes)
        for line in check(name, takes, how.loop > 0):
            print("  WRONG:", line)


def preview(out: Path, old: Path) -> None:
    for name, how in all_sets():
        clip = []
        for takes in (load(old, how.was or how.path), load(AUDIO, how.path)):
            if takes:
                events = [(i * how.gap, takes[i % len(takes)]) for i in range(max(8, len(takes)))]
                clip += [ra.mixdown(events, 0.4), ra.silence(0.8)]
        ra.write_mp3(out / f"{name}.mp3", np.concatenate(clip), -20.0)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build")
    b.add_argument("--only", default="", help="comma-separated sets")
    r = commands.add_parser("report")
    r.add_argument("--old", type=Path)
    p = commands.add_parser("preview")
    p.add_argument("out", type=Path)
    p.add_argument("--old", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "build":
        build([n for n in args.only.split(",") if n])
    elif args.command == "report":
        report(args.old)
    else:
        preview(args.out, args.old)


if __name__ == "__main__":
    main()
