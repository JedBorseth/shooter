# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "pyloudnorm>=0.1.1"]
# ///
"""Synthesizes the beep of Search and Destroy's charge.

One short electronic chirp, ``audio/world/charge_beep.ogg``; the client repeats it
faster as the fuse runs down. Every other sound of the match, its stings, and
the hit and kill markers are made by ``tools/build_sfx.py``.

    uv run tools/build_world_audio.py

Then run ``godot --headless --path godot --import`` to import it.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

REPO = Path(__file__).resolve().parent.parent
AUDIO = REPO / "godot/assets/audio"
WORLD = AUDIO / "world"
RATE = 48_000


def highpass(x: np.ndarray, hz: float, order: int = 2, rate: int = RATE) -> np.ndarray:
    return signal.sosfilt(signal.butter(order, hz, "high", fs=rate, output="sos"), x)


def normalized(x: np.ndarray, peak: float) -> np.ndarray:
    return x / (np.abs(x).max() + 1e-12) * peak


def write_ogg(path: Path, x: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, np.clip(x, -1, 1).astype(np.float32), RATE, format="OGG", subtype="VORBIS")


def charge_beep() -> np.ndarray:
    """The planted charge's beep: a short square-ish chirp at 2.6 kHz with a
    click on its front, like a cheap timer's piezo, dry and mono."""
    n = int(0.11 * RATE)
    t = np.arange(n) / RATE
    gate = np.clip(np.minimum(t / 0.002, (0.075 - t) / 0.006), 0, 1)
    tone = np.tanh(3.0 * np.sin(2 * np.pi * 2_600 * t)) * gate
    click = highpass(np.random.default_rng(5).standard_normal(n), 3_000) * np.exp(-t / 0.002)
    return normalized(tone + 0.3 * click, 0.7)


def main() -> None:
    WORLD.mkdir(parents=True, exist_ok=True)
    write_ogg(WORLD / "charge_beep.ogg", charge_beep())


if __name__ == "__main__":
    main()
