# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "pyloudnorm>=0.1.1"]
# ///
"""Builds the Testing Area's training sentry fire from a real recording: one
light machine gun burst (US Government footage, public domain, released on
Freesound by qubodup), cut into its rounds and processed in code with
`tools/recorded_audio.py`. Nothing is synthesized.

    uv run tools/build_sentry_audio.py build [--originals ~/Downloads]
    uv run tools/build_sentry_audio.py clips OUT_DIR

``clips`` writes the listening clips: the rounds alone, then three of the
sentry's bursts. Then run ``godot --headless --path godot --import``.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from recorded_audio import (
    CACHE,
    Cut,
    Sound,
    Source,
    alone_clip,
    build_sounds,
    fetch_all,
    freesound,
    mixdown,
    write_mp3,
    write_sounds,
)

# The recording used: CC0, checked on its page.
SOURCES: dict[str, Source] = {
    "mg": freesound(
        482122,
        "qubodup",
        "Clean Machine Gun Burst",
        "https://cdn.freesound.org/previews/482/482122_71257-hq.ogg",
        "2112c1d49b38035818703e4b44981b7cd73f57c7704f93f6c0286e811f2882f4",
    ),
}

# Rounds within a light machine gun's burst (onsets, seconds), and where
# the burst's ring-out starts.
MG = (0.115, 0.287, 0.469, 0.630, 0.823, 0.993, 1.168)
MG_RING = 1.37


def round_of(src: str, at: float, length: float, ring: float, hp: float) -> tuple[Cut, ...]:
    """One round cut out of a burst, with the burst's ring-out under it so
    each stands alone and a stream of them keeps each round distinct."""
    return (
        Cut(src, at - 0.003, at + length, hp=hp, fade_out=0.02),
        Cut(src, ring, ring + 0.22, length - 0.03, -9.0, hp=200, fade_in=0.01, fade_out=0.12),
    )


SOUNDS: dict[str, Sound] = {
    # The training sentry's light machine gun, one round per take.
    "sentry_fire": Sound(
        "sentry/fire",
        tuple(round_of("mg", t, 0.085, MG_RING, 120) for t in MG),
        lufs=-14.0,
        squash_db=-8.0,
        what="Training sentry fire (one take per round)",
    ),
}


# --- Listening clips ------------------------------------------------------------


def clips(out: Path, built: dict[str, list[np.ndarray]]) -> None:
    """The rounds alone, then the sentry as a player hears it."""
    for name, takes in built.items():
        sound = SOUNDS[name]
        clip = alone_clip(takes, sound.lufs, 0.0)
        write_mp3(out / "alone" / f"{name}.mp3", clip, -18.0)

    def one(name: str, i: int = 0, db: float = 0.0) -> np.ndarray:
        takes = built[name]
        return takes[i % len(takes)] * 10 ** (db / 20)

    contexts: dict[str, list[tuple[float, np.ndarray]]] = {
        # Three of its three-round bursts, 0.11 s between rounds and 1.6 s
        # between bursts (`sentry.rs`).
        "training_sentry": [
            (1.6 * b + 0.11 * k, one("sentry_fire", 3 * b + k, -2.0))
            for b in range(3)
            for k in range(3)
        ],
    }
    for name, events in contexts.items():
        write_mp3(out / "in_context" / f"{name}.mp3", mixdown(events, 1.0), -18.0)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "clips"):
        p = sub.add_parser(name)
        p.add_argument("--cache", type=Path, default=CACHE)
        p.add_argument("--originals", type=Path, default=None)
        if name == "clips":
            p.add_argument("out", type=Path)
    args = parser.parse_args()
    built = build_sounds(SOUNDS, fetch_all(SOURCES, args.cache, args.originals))
    if args.command == "build":
        write_sounds(SOUNDS, built)
    else:
        clips(args.out, built)


if __name__ == "__main__":
    main()
