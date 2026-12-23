# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "pyloudnorm>=0.1.1", "remotezip>=0.12"]
# ///
"""Builds the game's sound effects from the designs in ``tools/sfx/``.

A design is Python: slices of pinned CC0 recordings, shaped and layered. This
tool runs them, trims and levels every take, refuses one that is not clean,
and writes it under ``godot/assets/audio``. It needs nothing but Python.

    uv run tools/build_sfx.py build [--only ui/hit,player/slide]
    uv run tools/build_sfx.py report [--only ...] [--old DIR]
    uv run tools/build_sfx.py list

``--only`` takes set names or the start of them. ``report`` measures the files
in the game, against an older copy of ``godot/assets/audio`` with ``--old``.
After a build, run ``godot --headless --path godot --import``.
"""

from __future__ import annotations

import argparse
import importlib
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_sound_design as design  # noqa: E402
import recorded_audio as ra  # noqa: E402
from recorded_audio import AUDIO, RATE  # noqa: E402

from sfx import engine  # noqa: E402

#: One module of ``tools/sfx`` for each family of sounds.
FAMILIES = ("feedback", "handling", "steps", "body", "blasts", "bullets", "match", "town")


def wanted(only: str) -> dict[str, engine.Sound]:
    for family in FAMILIES:
        importlib.import_module(f"sfx.{family}")
    names = [n for n in only.split(",") if n]
    return {k: s for k, s in engine.SOUNDS.items() if not names or any(k.startswith(n) for n in names)}


def takes_of(root: Path, path: str) -> list[Path]:
    """A set's files: ``path_1``, ``path_2``..., or the one file ``path``."""
    stem = re.escape(Path(path).name)
    found = [
        f
        for f in (root / path).parent.glob(f"{Path(path).name}*")
        if f.suffix in (".ogg", ".wav") and re.fullmatch(rf"{stem}(_\d+)?", f.stem)
    ]
    return sorted(found, key=lambda f: int((re.findall(r"_(\d+)$", f.stem) or [0])[0]))


def save(how: engine.Sound, takes: list[np.ndarray]) -> None:
    """Writes a set, and removes takes it no longer has."""
    suffix = ".wav" if how.wav else ".ogg"
    kept = []
    for i, x in enumerate(takes, 1):
        path = AUDIO / f"{how.path}{'' if how.single else f'_{i}'}{suffix}"
        path.parent.mkdir(parents=True, exist_ok=True)
        if how.wav:
            sf.write(path, np.clip(x, -1, 1).astype(np.float32), RATE, subtype="PCM_16")
        else:
            ra.write_ogg(path, x)
            # Vorbis can overshoot the ceiling a sharp hit was limited to.
            over = max(design.measure(side)["peak"] for side in ra.read48(path).T) + 0.5
            if over > 0:
                ra.write_ogg(path, x * engine.db(-over))
        kept.append(path)
    for old in takes_of(AUDIO, how.path):
        if old not in kept:
            old.unlink()
            Path(f"{old}.import").unlink(missing_ok=True)


def faults(how: engine.Sound) -> list[str]:
    """What is wrong with a set as it was written."""
    takes = [ra.read48(p).mean(axis=1) for p in takes_of(AUDIO, how.path)]
    wrong = []
    for i, x in enumerate(takes, 1):
        m = design.measure(x)
        if m["peak"] > -0.2:
            wrong.append(f"{how.path}_{i} peaks at {m['peak']:.1f} dBTP")
        if m["dc"] > -45:
            wrong.append(f"{how.path}_{i} has a DC offset of {m['dc']:.0f} dB")
        if how.loop == 0 and m["end"] > -45:
            wrong.append(f"{how.path}_{i} ends on a click ({m['end']:.0f} dB)")
    if how.loop > 0:
        return wrong
    levels = [ra.loudness(x) for x in takes]
    if max(levels) - min(levels) > how.spread:
        wrong.append(f"{how.path}: takes differ by {max(levels) - min(levels):.1f} LU")
    for i in range(len(takes)):
        for j in range(i):
            if (r := design.likeness(takes[i], takes[j])) > 0.93:
                wrong.append(f"{how.path}_{j + 1} and _{i + 1} are the same sound ({r:.2f})")
    return wrong


def build(only: str) -> None:
    kit = engine.Kit()
    wrong = []
    for path, how in wanted(only).items():
        takes = [engine.finish(x, how) for x in how.make(kit)]
        save(how, takes)
        wrong += faults(how)
        print(f"  {path}: {len(takes)} take(s)")
    if wrong:
        raise SystemExit("not clean:\n  " + "\n  ".join(wrong))


def report(only: str, old: Path | None) -> None:
    for path in wanted(only):
        for label, root in (("before", old), ("now", AUDIO)):
            files = takes_of(root, path) if root else []
            if files:
                design.row(f"{path} {label}", [ra.read48(f).mean(axis=1) for f in files])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "report", "list"):
        command = commands.add_parser(name)
        command.add_argument("--only", default="", help="set names, or how they start")
        if name == "report":
            command.add_argument("--old", type=Path)
    args = parser.parse_args()
    if args.command == "build":
        build(args.only)
    elif args.command == "report":
        report(args.only, args.old)
    else:
        for path, how in wanted(args.only).items():
            print(f"{path:32} {how.note.splitlines()[0]}")


if __name__ == "__main__":
    main()
