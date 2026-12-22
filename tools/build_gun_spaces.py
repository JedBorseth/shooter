# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "remotezip>=0.12", "pyloudnorm>=0.1.1"]
# ///
"""Builds gunshots for the four acoustic spaces, the way Black Ops layers them.

Each gun gets:

- ``snap_N.wav``: the close layer, the first ~19 ms of one real shot heard by
  every microphone that caught it at once (muzzle, beside and behind the
  shooter), lined up to the sample, driven and EQ'd to the reference game's
  gun. It stops before the recording range's first echo (21 ms on the
  library's rifle sessions), which no game space has.
- ``tail_<space>_N.ogg`` for ``open``, ``walls``, ``small`` and ``hall``: that
  close layer fired through a real measured space (an impulse response), so
  the space also fills the gaps between rounds in full auto:

  - open: the recording's own terrain echo of the same shot, plus a forest
    (Wheldrake Wood, York);
  - walls: open plus a limestone gorge
    (Creswell Crags);
  - small: a 35 m³ live room (Genesis 6, York) plus a small stone vault
    (Falkland Palace bottle dungeon) for boom, its ring shortened;
  - hall: a 3500 m³ concrete hall (R1 reactor hall, Stockholm), its ring
    shortened from about 5 s to 3.5 s.

The engine mixes the four tails by where the listener and the shooter are
(``acoustics::listener_space``, ``acoustics::shot_space``). Nothing is
synthesized: every layer is a recording or a recording through a recorded
space. The gun's ``mid`` and ``far`` (distance), ``hollow`` and foley are
untouched; its old ``body``, ``tail``, ``tail_indoor`` and ``mech`` go.

Sources: bart's Free Firearm Sound Library raw tracks (CC0), fetched and
checked by ``build_weapon_audio.fetch_raw``; OpenAIR impulse responses
(licences in ``IRS`` and ``godot/assets/CREDITS.md``), fetched and checked
against pinned hashes.

    uv run tools/build_gun_spaces.py build [--only m4] [--cache DIR]
    uv run tools/build_gun_spaces.py center [--only m4]
    uv run tools/build_gun_spaces.py match m4 [--refs DIR] [--cache DIR]
    uv run tools/audio_preview.py compare OUT.mp3 m4 --space hall DIR

``center`` evens the left and right of tails already built (a build does it
too). ``match`` compares a spray, rendered the way the game plays it in open ground,
with clips of the reference game's gun and prints the per-band EQ that closes
the gap, for the gun's ``Recipe.eq``. The reference clips are for measuring
only and are never committed or shipped. Then run ``godot --headless --import``.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_weapon_audio as bwa

RATE = 48_000
WEAPONS = bwa.WEAPONS
CACHE = Path.home() / ".cache" / "shooter-weapon-foley"
IR_CACHE = Path.home() / ".cache" / "shooter-gun-spaces"
REFS = Path.home() / ".cache" / "shooter-realism" / "evidence" / "gun-sounds-v2" / "ref"
SPACES = ("open", "walls", "small", "hall")
# Third-octave bands from 40 Hz to 16 kHz: the resolution of the match.
CENTERS = 1000 * 2.0 ** (np.arange(-14, 13) / 3)
# A tail this much louder on one side (dB) puts a shot from straight ahead off
# to that side.
LEAN_LIMIT = 1.5
# Layers a four-space gun no longer has (its snap is rewritten).
REPLACED = ("snap_", "body_", "tail_", "mech_")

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
    """Each tail part's level, dB: RMS over its early window against the close
    layer's first 50 ms (see ``tails``)."""

    echo: float = -24.0
    forest: float = -11.0
    gorge: float = -3.0
    room: float = -3.0
    vault: float = -10.0
    hall: float = -12.0


@dataclass(frozen=True)
class Recipe:
    # Recording sessions: tracks that caught the same shots at once (muzzle,
    # beside the shooter, behind the shooter), and each one's level in the mix.
    sessions: tuple[tuple[str, ...], ...]
    weights: tuple[float, ...]
    # The game's gun this one is matched to (documentation), and where
    # ``match`` finds it: clips under ``--refs``, each (file, start s, end s).
    reference: str
    reference_clips: tuple[tuple[str, float, float], ...]
    # Per-band gains (dB at ``CENTERS``) from ``match``.
    eq: tuple[float, ...] = ()
    # The close layer: where it ends (before the range's first echo), drive,
    # how far under the peak the soft clip bends, and the parallel squash.
    close_end: float = 0.019
    drive: float = 4.5
    shave_db: float = 7.0
    dense: float = 3.0
    levels: Levels = field(default_factory=Levels)
    # Loudness of the gun's open-ground preview (``audio_preview.render``),
    # so guns sit level with each other.
    lufs: float = -20.0
    # How ``match`` fires the gun: (shots, seconds between), the reference's
    # cadence.
    spray: tuple[int, float] = (12, 0.08)
    # Tame isolated ticks in the recorded echo from this many seconds on (a
    # bullet striking a steel target downrange); 0 is off.
    declick: float = 0.3
    takes: int = 8
    # ``match`` measures the reference and the gun only over frames within this
    # many dB of the loudest (None: the whole stretch between the first and
    # last loud sample, as the M4 was matched on clean clips).
    gate_db: float | None = 20.0


# Black Ops 3's KN-44 (about 910 rounds a minute) and ICR-1 (about 830), from
# an in-game weapon showcase with a silent floor.
BO3_RIFLES = (
    ("akZL9-CLqq0.wav", 370.2, 375.0),
    ("akZL9-CLqq0.wav", 379.4, 385.0),
    ("akZL9-CLqq0.wav", 418.8, 425.5),
)


# Black Ops showcases (in-game, measuring only): `BO3` is a Black Ops 3 gun
# sounds video, `BO2` a Black Ops 2 weapons showcase; each segment is that
# gun's chapter. `lufs` is each gun's preview level before it moved to the four
# spaces (the lender's shot for a borrowing gun), so the balance between guns
# holds. Sessions are the library's tracks that caught the same shots.
BO3 = "eorC0mjEbCo.wav"
BO2 = "oavLatMUc4Q.wav"


def _gun(sessions, weights, reference, clip, lufs, spray, **kw):
    return Recipe(
        sessions=sessions,
        weights=weights,
        reference=reference,
        reference_clips=(clip,),
        lufs=lufs,
        spray=spray,
        **kw,
    )


OTHER_GUNS = {
    "ak47": _gun(
        (("C_25", "C_45", "C_39"), ("C_28", "C_48", "C_42")),
        (0.0, -3.0, -3.0),
        "Black Ops 3 Man-O-War",
        (BO3, 56, 71),
        -19.9,
        (12, 0.1),
        close_end=0.017,
        # Match: largest gap 3.9 dB, rms 1.5 dB (90 Hz-12.5 kHz).
        eq=(
            1.0,
            1.5,
            4.2,
            4.8,
            -4.1,
            -15.1,
            -15.1,
            -3.5,
            2.5,
            -1.0,
            -2.2,
            -5.8,
            -7.3,
            -3.5,
            -2.1,
            0.0,
            1.2,
            1.3,
            3.2,
            5.4,
            9.0,
            11.8,
            12.2,
            12.2,
            12.2,
            12.2,
            11.9,
        ),
    ),
    "kr12": _gun(
        (("E_25", "E_20"), ("E_22",)),
        (0.0, -3.0),
        "Black Ops 2 Type 25",
        (BO2, 98, 114),
        -20.1,
        (12, 60 / 540),
        # Match: largest gap 2.8 dB, rms 1.0 dB (90 Hz-12.5 kHz).
        eq=(
            0.0,
            1.1,
            3.7,
            3.0,
            -1.0,
            -0.9,
            -1.1,
            -3.7,
            -2.2,
            -1.3,
            0.6,
            4.0,
            2.1,
            -1.1,
            0.0,
            3.0,
            0.8,
            -4.4,
            -6.4,
            -3.3,
            4.6,
            11.4,
            12.4,
            12.4,
            12.4,
            12.4,
            12.4,
        ),
    ),
    "pdw9": _gun(
        (("G_25", "G_26"), ("G_31", "G_32")),
        (0.0, 0.0),
        "Black Ops 2 MP7",
        (BO2, 245, 260),
        -25.8,
        (12, 0.06),
        # Match: largest gap 1.6 dB, rms 0.8 dB (90 Hz-12.5 kHz).
        eq=(
            0.3,
            0.8,
            1.4,
            4.3,
            8.1,
            2.3,
            -4.6,
            -0.2,
            1.6,
            -2.3,
            -1.7,
            0.0,
            3.2,
            5.8,
            3.1,
            -1.2,
            -5.3,
            -6.8,
            -7.5,
            -7.8,
            -3.4,
            1.0,
            1.9,
            3.3,
            4.2,
            2.8,
            1.9,
        ),
    ),
    "cq10": _gun(
        (("P_30", "P_31"), ("P_24", "P_25"), ("P_32", "P_33")),
        (0.0, 0.0),
        "Black Ops 2 Skorpion EVO",
        (BO2, 329, 343),
        -25.6,
        (12, 60 / 1150),
        # Match: largest gap 2.3 dB, rms 1.0 dB (90 Hz-12.5 kHz).
        eq=(
            -0.9,
            -0.7,
            -0.6,
            -0.2,
            0.0,
            -1.8,
            -5.0,
            -1.5,
            2.6,
            -0.1,
            -1.0,
            -0.2,
            2.0,
            3.7,
            3.4,
            1.2,
            -1.8,
            -3.4,
            -5.9,
            -5.0,
            1.1,
            5.3,
            6.8,
            7.4,
            6.7,
            6.4,
            5.5,
        ),
    ),
    "bp9": _gun(
        (("X_39", "X_38"), ("X_41", "X_40")),
        (0.0, -3.0),
        "Black Ops 3 L-CAR 9",
        (BO3, 245, 270),
        -23.4,
        (12, 60 / 1150),
        # Match: largest gap 3.2 dB, rms 1.0 dB (90 Hz-12.5 kHz).
        eq=(
            0.4,
            0.1,
            0.2,
            0.7,
            -0.6,
            -7.9,
            -13.7,
            -8.7,
            -2.9,
            -3.1,
            -2.0,
            -1.0,
            0.0,
            4.6,
            7.8,
            6.0,
            1.8,
            -2.3,
            -2.0,
            5.9,
            12.3,
            10.9,
            9.1,
            10.9,
            12.3,
            11.3,
            9.8,
        ),
    ),
    "m1911": _gun(
        (("A_41", "A_37", "A_35"), ("A_42", "A_38", "A_36")),
        (0.0, -3.0, -3.0),
        "Black Ops 2 Tac-45",
        (BO2, 24, 36),
        -25.9,
        (6, 0.17),
        # Match: largest gap 1.9 dB, rms 0.9 dB (90 Hz-12.5 kHz).
        eq=(
            -3.5,
            -4.4,
            -4.8,
            -3.0,
            2.4,
            0.7,
            -6.1,
            -5.4,
            -4.2,
            -2.1,
            1.1,
            -0.7,
            -0.1,
            0.6,
            0.9,
            0.0,
            -5.8,
            -7.4,
            -6.2,
            -3.7,
            1.9,
            7.7,
            10.7,
            10.4,
            11.3,
            11.3,
            9.4,
        ),
    ),
    "br3": _gun(
        (("U_12", "U_13"), ("U_14", "U_15")),
        (0.0, -3.0),
        "Black Ops 3 XR-2",
        (BO3, 86, 100),
        -24.0,
        (9, 0.075),
        # Match: largest gap 2.2 dB, rms 1.3 dB (90 Hz-12.5 kHz).
        eq=(
            -1.8,
            -0.2,
            0.5,
            -6.1,
            -12.5,
            -13.4,
            -13.6,
            -11.2,
            -8.6,
            -6.7,
            -6.8,
            -6.0,
            0.7,
            0.0,
            -2.6,
            1.4,
            3.2,
            1.5,
            -0.3,
            2.7,
            7.6,
            7.0,
            6.8,
            8.8,
            6.3,
            4.6,
            3.7,
        ),
    ),
    "dm7": _gun(
        (("I_20", "I_19"), ("I_22", "I_21")),
        (0.0, -3.0),
        "Black Ops 3 Sheiva",
        (BO3, 71, 86),
        -22.6,
        (6, 0.2),
        # Match: largest gap 1.1 dB, rms 0.4 dB (90 Hz-12.5 kHz).
        eq=(
            -0.5,
            -0.0,
            -1.4,
            -2.7,
            -2.1,
            -3.4,
            -5.4,
            -3.8,
            -4.3,
            -5.6,
            -3.2,
            -2.0,
            -0.8,
            0.0,
            -1.0,
            0.0,
            2.2,
            2.8,
            3.4,
            5.7,
            7.1,
            8.2,
            9.5,
            9.6,
            8.9,
            6.8,
            5.0,
        ),
    ),
    "lsw6": _gun(
        (("M_19", "M_20"), ("M_21", "M_22")),
        (0.0, -3.0),
        "Black Ops 3 Dingo",
        (BO3, 469, 492),
        -20.2,
        (12, 60 / 650),
        # Match: largest gap 2.3 dB, rms 1.1 dB (90 Hz-12.5 kHz).
        eq=(
            0.5,
            1.7,
            4.2,
            3.3,
            -1.0,
            -4.1,
            -6.7,
            -5.5,
            -3.3,
            -3.2,
            -3.9,
            -5.2,
            -2.7,
            -2.0,
            0.0,
            2.7,
            0.5,
            1.5,
            3.8,
            3.3,
            6.7,
            9.4,
            7.3,
            8.7,
            10.2,
            6.7,
            3.7,
        ),
    ),
    "m40": _gun(
        (("W_27", "W_26"), ("W_29", "W_28")),
        (0.0, -3.0),
        "Black Ops 3 Locus",
        (BO3, 298, 320),
        -26.6,
        (3, 1.3),
        # Match: largest gap 2.4 dB, rms 1.0 dB (90 Hz-12.5 kHz).
        eq=(
            -4.8,
            -7.4,
            -10.3,
            -13.3,
            -6.7,
            -0.9,
            -3.6,
            -4.5,
            -3.1,
            -4.3,
            -4.3,
            -2.0,
            0.4,
            0.0,
            -2.8,
            -2.1,
            0.7,
            4.8,
            7.2,
            9.1,
            12.0,
            12.0,
            12.0,
            11.7,
            12.0,
            11.2,
            11.5,
        ),
    ),
    "m870": _gun(
        (("O_19", "O_18"), ("H_19", "H_18"), ("H_21", "H_20")),
        (0.0, -3.0),
        "Black Ops 2 R870 MCS",
        (BO2, 362, 384),
        -27.0,
        (3, 1.0),
        # Match: largest gap 1.9 dB, rms 0.8 dB (90 Hz-12.5 kHz).
        eq=(
            -7.2,
            -11.0,
            -11.9,
            -11.6,
            -5.0,
            -4.5,
            -8.3,
            -3.2,
            -1.7,
            -2.5,
            1.4,
            2.5,
            1.9,
            1.9,
            0.9,
            0.6,
            0.0,
            -2.9,
            -6.2,
            -7.4,
            -3.0,
            4.0,
            9.0,
            11.0,
            8.0,
            3.5,
            0.5,
        ),
    ),
    "sg12": _gun(
        (("K_20", "K_19"), ("K_22",)),
        (0.0, -3.0),
        "Black Ops 3 205 Brecci",
        (BO3, 354, 369),
        -22.8,
        (6, 60 / 450),
        # Match: largest gap 1.6 dB, rms 0.8 dB (90 Hz-12.5 kHz).
        eq=(
            -1.5,
            -0.3,
            -2.8,
            -5.2,
            -2.7,
            -2.5,
            -9.3,
            -10.8,
            -5.4,
            -2.0,
            -0.7,
            -0.5,
            2.4,
            3.6,
            0.0,
            -2.1,
            -0.4,
            2.0,
            2.8,
            3.4,
            4.0,
            6.1,
            7.9,
            8.2,
            6.8,
            3.5,
            1.5,
        ),
    ),
}

RECIPES = {
    # The M4: the AR-15 (5.56) from the muzzle, beside and behind the shooter,
    # matched to Black Ops 3's KN-44 and ICR-1.
    "m4": Recipe(
        sessions=(("D_31", "D_28", "D_27"), ("D_32", "D_30", "D_29")),
        weights=(0.0, -3.0, 0.0),
        reference="Black Ops 3 KN-44 / ICR-1",
        reference_clips=BO3_RIFLES,
        eq=(
            -1.5,
            0.1,
            -7.7,
            -6.2,
            -3.5,
            -8.8,
            -1.1,
            0.3,
            -1.4,
            -5.9,
            -0.7,
            -5.7,
            -1.3,
            -4.7,
            0.6,
            -1.5,
            4.9,
            0.0,
            5.5,
            8.9,
            8.2,
            10.3,
            12.3,
            12.3,
            12.3,
            12.3,
            12.3,
        ),
        spray=(12, 60 / 750),
        # The layered M4's preview level on main, so the guns stay balanced.
        lufs=-22.6,
        gate_db=None,
    ),
    **OTHER_GUNS,
}


# --- Recordings ---------------------------------------------------------------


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
    tracks: dict[str, Path], recipe: Recipe, seconds: float
) -> list[np.ndarray]:
    """Every shot in the sessions that all its microphones heard, each mixed
    from all of them, lined up and polarity-checked. A shot one microphone
    missed is left out rather than mixed with another shot."""
    out = []
    for names in recipe.sessions:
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
            for (x, r), o, w in zip(loaded, offsets, recipe.weights):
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


def split(shot: np.ndarray, close_end: float) -> tuple[np.ndarray, np.ndarray]:
    """The close part (up to ``close_end``, 7 ms fade) and the recorded terrain
    echo (from 0.14 s); the reflections in between are the range's furniture."""
    t = np.arange(len(shot)) / RATE
    wc = np.clip((close_end - t) / 0.007, 0, 1)
    we = np.clip((t - 0.14) / 0.04, 0, 1)
    return (
        shot * (0.5 - 0.5 * np.cos(np.pi * wc))[:, None],
        shot * (0.5 - 0.5 * np.cos(np.pi * we))[:, None],
    )


def close_layer(c: np.ndarray, recipe: Recipe) -> np.ndarray:
    y = highpass(c, 45)
    y = y + squash(y, -30, 30, 0.0003, 0.004) * recipe.dense
    peak = np.abs(y).max()
    y = np.tanh(y * recipe.drive / peak) / np.tanh(recipe.drive)
    y = soft_clip(y, recipe.shave_db)
    y = highpass(y, 45)[: int(0.05 * RATE)]
    return y / np.abs(y).max() * 0.89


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


def lean(y: np.ndarray) -> float:
    """How much louder the right channel is than the left (dB)."""
    left, right = np.sqrt((y**2).mean(0))
    return float(20 * np.log10(right / left))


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


def takes(
    recipe: Recipe, cache: Path, ir_cache: Path
) -> list[tuple[np.ndarray, dict[str, np.ndarray]]]:
    """Each take's close layer and its four space tails, at their levels
    against each other (the close layer peaks at 0.89)."""
    names = {n for session in recipe.sessions for n in session}
    tracks = bwa.fetch_raw(cache, names)
    shots = coherent_shots(tracks, recipe, 2.6)[: recipe.takes]
    if not shots:
        sys.exit("no shots found")
    if recipe.declick:
        shots = [bwa.declick(s, recipe.declick) for s in shots]
    irs = {k: load_ir(k, ir_cache) for k in IRS}
    fir = eq_filter(np.array(recipe.eq) if recipe.eq else np.zeros(len(CENTERS)))
    lv = recipe.levels
    out = []
    for shot in shots:
        shot = signal.lfilter(fir, 1, shot, axis=0)
        c, echo = split(shot, recipe.close_end)
        cl = close_layer(c, recipe)
        ref = np.sqrt(np.mean(cl[: int(0.05 * RATE)] ** 2))

        def at(
            y: np.ndarray, db: float, a: float, b: float, ref: float = ref
        ) -> np.ndarray:
            rms = np.sqrt(np.mean(y[int(a * RATE) : int(b * RATE)] ** 2))
            return y / rms * ref * 10 ** (db / 20)

        e = until_event(highpass(echo, 50))
        e = e + squash(e, -36, 20, 0.005, 0.25) * 2.0
        end = min(len(e), int(2.6 * RATE)) / RATE
        e = fade(e[: int(end * RATE)], end * 0.7, end)
        open_ = mix(
            at(e, lv.echo, 0.15, 0.5),
            at(through(cl, irs["forest"], 1.4), lv.forest, 0.03, 0.3),
        )
        tails = {
            "open": open_,
            "walls": mix(
                open_, at(through(cl, irs["gorge"], 1.6), lv.gorge, 0.003, 0.15)
            ),
            "small": mix(
                at(through(cl, irs["room"], 0.6), lv.room, 0.003, 0.1),
                at(through(cl, irs["vault"], 2.4), lv.vault, 0.003, 0.3),
            ),
            "hall": at(through(cl, irs["hall"], 5.0), lv.hall, 0.03, 0.3),
        }
        out.append((cl, {k: centered(narrow(v)) for k, v in tails.items()}))
    return out


def write_gun(
    folder: Path, built: list[tuple[np.ndarray, dict[str, np.ndarray]]]
) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for old in folder.iterdir():
        if old.name.startswith(REPLACED) and old.suffix in (".wav", ".ogg"):
            old.unlink()
            imp = old.with_name(old.name + ".import")
            if imp.exists():
                imp.unlink()
    for i, (cl, tails) in enumerate(built, 1):
        bwa.write(folder / f"snap_{i}.wav", cl, ogg=False)
        for space in SPACES:
            bwa.write(folder / f"tail_{space}_{i}.ogg", tails[space], ogg=True)


def leveled(gun: str, built: list, lufs: float) -> list:
    """Every layer scaled together so the gun's open-ground preview reaches
    ``lufs`` (within 0.2 dB) through the game's Weapons bus."""
    import audio_preview
    import pyloudnorm

    meter = pyloudnorm.Meter(RATE)
    for i in range(8):
        with tempfile.TemporaryDirectory() as tmp:
            write_gun(Path(tmp) / gun, built)
            now = meter.integrated_loudness(audio_preview.render(Path(tmp), gun))
        if i >= 1 and abs(lufs - now) <= 0.2:
            break
        g = 10 ** ((lufs - now) / 20)
        built = [(c * g, {k: v * g for k, v in t.items()}) for c, t in built]
    peak = max(
        max(np.abs(c).max(), *(np.abs(v).max() for v in t.values())) for c, t in built
    )
    if peak > 0.99:
        sys.exit(
            f"{gun}: {lufs} LUFS needs more than full scale; raise its view's snap_db"
        )
    return built


def center(folder: Path) -> None:
    """Centers a built gun's tails in place where they lean by more than
    ``LEAN_LIMIT``, as `takes` does, without the raw tracks a build needs."""
    for path in sorted(folder.glob("tail_*.ogg")):
        y, _ = sf.read(path, always_2d=True, dtype="float64")
        if abs(lean(y)) <= LEAN_LIMIT:
            continue
        out = centered(y)
        if np.abs(out).max() > 0.99:
            sys.exit(f"{path}: centering it would clip")
        bwa.write(path, out, ogg=True)
        now, _ = sf.read(path, always_2d=True, dtype="float64")
        print(f"{folder.name}/{path.name}: {lean(y):+.1f} dB to {lean(now):+.1f} dB")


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


def reference_tilt(recipe: Recipe, refs: Path) -> np.ndarray:
    tilts = []
    for name, a, b in recipe.reference_clips:
        info = sf.info(refs / name)
        x, _ = sf.read(
            refs / name,
            start=int(a * info.samplerate),
            stop=int(b * info.samplerate),
            always_2d=True,
        )
        x = to_rate(x, info.samplerate)
        if recipe.gate_db is None:
            e = 20 * np.log10(np.abs(x).max(1) + 1e-9)
            loud = np.nonzero(e > e.max() - 30)[0]
            x = x[loud[0] : loud[-1]]
        tilts.append(third_octaves(x, recipe.gate_db))
    return np.mean(tilts, 0)


def spray(folder: Path, gun: str, cadence: tuple[int, float]) -> np.ndarray:
    import audio_preview

    shots, gap = cadence
    x = audio_preview.render(folder, gun, times=[k * gap for k in range(shots)])
    return x[: int((shots * gap + 0.08) * RATE)]


def match(gun: str, cache: Path, refs: Path, ir_cache: Path, rounds: int = 6) -> None:
    """Fits the gun's EQ to its reference. Each round's correction is smoothed
    over neighbouring bands, so the curve stays a gentle tilt rather than a
    comb of narrow boosts and cuts that would ring."""
    from dataclasses import replace

    recipe = RECIPES[gun]
    target = reference_tilt(recipe, refs)
    eq = np.zeros(len(CENTERS))
    sel = (CENTERS >= 90) & (CENTERS <= 12500)

    def gap_for(eq: np.ndarray) -> np.ndarray:
        built = takes(replace(recipe, eq=tuple(eq)), cache, ir_cache)
        with tempfile.TemporaryDirectory() as tmp:
            write_gun(Path(tmp) / gun, built)
            got = third_octaves(spray(Path(tmp), gun, recipe.spray), recipe.gate_db)
        gap = target - got
        gap -= np.median(gap[sel])
        gap[CENTERS < 60] = np.minimum(gap[CENTERS < 60], 0)  # never chase the sub
        return gap

    for k in range(rounds):
        gap = gap_for(eq)
        print(f"round {k}: largest gap 90 Hz-12.5 kHz {np.abs(gap[sel]).max():.1f} dB")
        smooth = np.convolve(np.pad(gap, 1, mode="edge"), [0.25, 0.5, 0.25], "valid")
        eq = np.clip(eq + 0.8 * smooth, -15, 12.3)
        eq -= np.median(eq[sel])
    gap = gap_for(eq)
    print(
        f"final: largest gap {np.abs(gap[sel]).max():.1f} dB, "
        f"rms {np.sqrt(np.mean(gap[sel] ** 2)):.1f} dB (90 Hz-12.5 kHz)"
    )
    print("eq=(" + ", ".join(f"{g:.1f}" for g in eq) + "),")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="write the guns' layers")
    b.add_argument("--only", action="append", choices=sorted(RECIPES))
    c = sub.add_parser("center", help="even the left and right of built tails")
    c.add_argument("--only", action="append", choices=sorted(RECIPES))
    m = sub.add_parser("match", help="print the EQ that matches a gun to its reference")
    m.add_argument("gun", choices=sorted(RECIPES))
    m.add_argument("--refs", type=Path, default=REFS)
    for p in (b, m):
        p.add_argument("--cache", type=Path, default=CACHE)
        p.add_argument("--ir-cache", type=Path, default=IR_CACHE)
    args = parser.parse_args()
    if args.command == "match":
        match(args.gun, args.cache, args.refs, args.ir_cache)
        return
    if args.command == "center":
        for gun in args.only or sorted(RECIPES):
            center(WEAPONS / gun)
        return
    for gun in args.only or sorted(RECIPES):
        recipe = RECIPES[gun]
        built = leveled(gun, takes(recipe, args.cache, args.ir_cache), recipe.lufs)
        write_gun(WEAPONS / gun, built)
        print(f"{gun}: {len(built)} takes")


if __name__ == "__main__":
    main()
