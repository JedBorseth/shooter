# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "pyloudnorm>=0.1.1"]
# ///
"""Builds the sounds designed in SuperCollider (``tools/sound_design/*.scd``).

A design layers, shapes, and (indoors) convolves slices of real CC0 recordings
in SuperCollider, rendered offline; nothing is synthesized. This tool does the
rest: it fetches each recording by a pinned SHA-256, runs ``sclang`` and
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
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recorded_audio as ra  # noqa: E402
from recorded_audio import AUDIO, RATE, freesound  # noqa: E402

DESIGNS = Path(__file__).resolve().parent / "sound_design"
CACHE = Path.home() / ".cache/shooter-sound-design"


def _preview(sid: int, user: str, title: str, file: str, sha256: str) -> ra.Source:
    url = f"https://cdn.freesound.org/previews/{sid // 1000}/{file}-hq.ogg"
    return freesound(sid, user, title, url, sha256)


def _blond(sid: int, title: str, sha256: str) -> ra.Source:
    return _preview(sid, "BlondPanda", title, f"{sid}_8927049", sha256)


# Every recording the designs use, by the name they use for it. All CC0,
# checked on each sound's page.
# fmt: off
SOURCES: dict[str, ra.Source] = {
    "grenade": _preview(876008, "loganzsound", "Grenade with Pin Handling", "876008_16682330", "d665008205d8530c1fde8c3d98a670c940d4451a24fd1ae44bdb2245747db61d"),
    "ringpull": _preview(259553, "nicktermer", "small metal object fall", "259553_2316086", "0e1e71def5e23a5bd9f551b6bb9ec8801e6d551267b666be242dfbc1b8746a4a"),
    "coin": _preview(739218, "Sadiquecat", "WD-40 less than half Full - Coin fall and bouncing in bottom 3", "739218_5287430", "57cb3ff1662e530a738782a752d813824ffb214108305dcf8b01a339fffd6b8a"),
    "spoon": _preview(608680, "eben-frostey", "Dropping a Metal Spoon", "608680_8905624", "3666ed9097b8a1bab6a76efb13ed955c50bec294ce9903f790b3c1c807dde042"),
    "tools": _preview(238650, "Manwe", "Manwe-metal_tools_on_concrete.wav", "238650_373888", "7ddf19ebbdfbba7d03470d968b76d19f140040aa7dc12e84018ca0268dc7383e"),
    "toolbox": _preview(556648, "Nox_Sound", "Foley_Object_Toolbox_Metal_Drop_Mono.wav", "556648_9250976", "0a069fa8a5956eca3e1d23f33c78d979cc503f2c5b8a4691537b3ff9dae94fbb"),
    "droppedMetal": _preview(383458, "deleted_user_7146007", "Dropping Metal on Concrete", "383458_7146007", "8bf763e4ab3bcdc08655e821fe5c41e305a94b5237a7b643d5c9a5b6c0bff652"),
    "tnt": _preview(165808, "sidohzen", "Explosion with debris - authentic. 4kg TNT", "165808_2872744", "c4431423efb881e9388419741f29839db3de0b31441d19eb13d58dddc689ee5b"),
    "boom": _preview(251759, "misosound", "BOOMING PUNCHY EXPLOSION - close, big SCHOEPS MK41.wav", "251759_960618", "2229ae9607d324b2772bf44fc97770f7c9cc8d18db2cdb4c9132e39a40ea2d5f"),
    "debrisBlast": _preview(560510, "Nox_Sound", "Explosion_Debris_Short_Stereo.wav", "560510_9250976", "92686420e5d32a0373972fe33e7b08062544c5075bae621f647bc9071a556ad7"),
    "rubble": _preview(132929, "deleted_user_1887925", "Explosion and Rubble/Debris", "132929_1887925", "292fa57a64b3fed631c2acaf7d68ae2aedee003971bf628ac27989d6926194b6"),
    "stairs": _preview(451864, "kyles", "footsteps shoes metal stairs up down resonate.flac", "451864_612689", "e478eed1beb5b0d2d7fe99c880f9d02b559dd92a11e78a48b18b1c62d4d477e9"),
    "plate": _preview(834029, "IENBA", "Footsteps On Metal", "834029_9616576", "8d994d6e9f7af132e6b6d772e1232b4a13bd9ad3a8ecdc8ea51772c8b282f6ed"),
    "runner": _preview(554907, "Nox_Sound", "Male_Breath_Fast_Loop_Stereo.wav", "554907_9250976", "cdd17a4317a5ba265325cc2a01784b380e18b3328c17cf2f265dd6b57bc423c5"),
    "gasp": _preview(163383, "Under7dude", "Heavy Breathing", "163383_2943714", "58a22d1013cf25c52bcc68e62a5e2f9d7b8c15b8aa7460a7dc3a1e4986e0ea82"),
    "nylon": _preview(658410, "IENBA", "Nylon Jacket or Raincoat", "658410_9616576", "e020d697f0491f7f29fc242b188ca590d9e593749a9c9d983f4d410cc492b6c0"),
    "rattle": _preview(719241, "serøutōnin--deprivəd", "A rifle being moved around and rattled constantly", "719241_7157894", "12f09d93f09b00e2c58519e6489e06c0b6bdc1f1f72d2190cff40467bd6037b5"),
    "hardware": _preview(393732, "jackthemurray", "AR15 M4 Gun Hardware Magazine Movement Sounds", "393732_5618682", "ed97e7f463b2d91c20ecaaf674d13554ac6e6966c6eac1c8134679d3105eb8a1"),
    "deck1": _blond(778399, "Boots_On_Hollow_Metal_Deep_01", "42f99898de941da4bc13b72810cac17a3f134bdfbf04d846e7514bec63ed089d"),
    "deck3": _blond(778401, "Boots_On_Hollow_Metal_Deep_03", "c17c1882170a25c8917770cd1d66d01141ea76a9c4053380ffa4070c216be7bf"),
    "deck4": _blond(778402, "Boots_On_Hollow_Metal_Deep_04", "385afec36eeed5c425be9d72369784153fa40d22515289f287cbf8dcd7067607"),
    "deck6": _blond(778404, "Boots_On_Hollow_Metal_Deep_06", "b7cf690642784a9782df22fb80cab6a2ef75abb81cf934491f0352d9028e7162"),
    "deck8": _blond(778406, "Boots_On_Hollow_Metal_Deep_08", "7d99c8013a72ccb799f7493612d083c7c66df6b9da7c72212853861763f0db97"),
    "deck10": _blond(778408, "Boots_On_Hollow_Metal_Deep_10", "47fd5ad14e56c7bbc98b206878bc55f86e11ab10a5455721a54f36c8e8b0d711"),
    "deck12": _blond(778410, "Boots_On_Hollow_Metal_Deep_12", "f525723679f759cb8d8302cd9cc41cbbdf6e9790c6296fcffd886d9971613d40"),
    "deck14": _blond(778412, "Boots_On_Hollow_Metal_Deep_14", "7965a183c26bbe14433459c7604cf6bba2c7ab29e54b63fc26460424d1dad7d6"),
    "heel2": _blond(778500, "Cloth_And_Shoes_On_Concrete_02", "e87bb2dc7d1d347994b9fc50a3569c9434ed0102c273b863d909d4193b142686"),
    "heel5": _blond(778475, "Cloth_And_Shoes_On_Concrete_05", "d7336b2099de66c676894a0fe9b0f01a0370d7f91f7b969e4eaea0c7fe75bf5f"),
    "heel7": _blond(778477, "Cloth_And_Shoes_On_Concrete_07", "605ad04d195cb1d3848999b63f183ed7c02698d856face2b5a45cf185cf8d978"),
    "heel9": _blond(778479, "Cloth_And_Shoes_On_Concrete_09", "0333a4bd7601cca1b35a56a84adc2e1e1a60adf3aeda8e216512a97b527874f5"),
    "heel12": _blond(778482, "Cloth_And_Shoes_On_Concrete_12", "6bb365c47974c9c6a6023cdc09fd3acfeaa60d6572419c945a86303f62e39e37"),
    "heel15": _blond(778495, "Cloth_And_Shoes_On_Concrete_17", "1bea737f43198c5744a8fa6fb00a9c3c4de12575a2d498f5b4d9672a4e30f245"),
    "heel18": _blond(778498, "Cloth_And_Shoes_On_Concrete_20", "58b1bbdbce7ab4e56b5ef9c68318d3c6bc5601cec8e14e0c835dacc5875d104f"),
    "heel21": _blond(778501, "Cloth_And_Shoes_On_Concrete_21", "669c344296fa5cc97de97c6262ee6011a3c7d3037bae3fc6dbab2f12db37a27d"),
}
# fmt: on


@dataclass(frozen=True)
class Set:
    """How a rendered set is finished: where it goes, how loud each take is
    (LUFS, padded to 0.5 s), and how it is trimmed."""

    path: str
    lufs: float
    # The longest a take may be, and its closing fade (seconds).
    longest: float = 0.6
    fade: float = 0.04
    # The game's play level (dB), for the listening clip.
    play_db: float = -6.0
    gap: float = 0.5
    # The set it replaces, when it had another name.
    was: str = ""


SETS: dict[str, Set] = {
    "pin": Set("foley/pin", -29.0, 0.36),
    "spoon": Set("foley/spoon", -24.0, 0.45),
    "bounce": Set("equipment/bounce", -21.0, 0.3),
    "frag_close": Set("equipment/frag_close", -15.0, 2.6, 0.5, 0.0, 1.6, "ambience/explosion_far"),
    "frag_indoor": Set("equipment/frag_indoor", -15.0, 2.6, 0.5, 0.0, 1.6, "ambience/explosion_far"),
    "metal": Set("footsteps/metal", -24.0, 0.5, 0.06, -6.0, 0.31),
    "breath_in": Set("player/breath_in", -16.8, 0.5, 0.08, -23.0, 0.42),
    "breath_out": Set("player/breath_out", -16.0, 0.5, 0.08, -23.0, 0.42),
    "breath_hurt_in": Set("player/breath_hurt_in", -16.8, 0.5, 0.08, -20.0, 0.9),
    "breath_hurt_out": Set("player/breath_hurt_out", -16.0, 0.5, 0.08, -20.0, 0.9),
    "sprint_in": Set("foley/sprint_in", -22.0, 0.5, 0.06, -6.0, 0.8),
}

#: The band a footstep is placed by.
STEP_BAND = (1000.0, 8000.0)


def prepare(folder: Path) -> None:
    """Every recording as a 48 kHz mono WAV named as the designs call it, and
    the one measured space: a brick chamber the size of Breakwater's rooms
    (`recorded_audio.ROOM_IR`), scaled to unit energy."""
    folder.mkdir(parents=True, exist_ok=True)
    for key in [*SOURCES, "kiln"]:
        path = folder / f"{key}.wav"
        if path.exists():
            continue
        if key == "kiln":
            x = ra.room_ir(CACHE).mean(axis=1)
            x /= np.linalg.norm(x)
        else:
            x = ra.fetch(key, SOURCES, CACHE, None).mean(axis=1)
        sf.write(path, x.astype(np.float32), RATE, subtype="FLOAT")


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
    at the set's longest, fades the ends, and sets its loudness."""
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


def check(name: str, takes: list[np.ndarray]) -> list[str]:
    """What is wrong with a set: clipping, clicks at either end, DC, loudness
    that jumps from take to take, or takes that repeat each other."""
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
    files = [f for f in (folder / path).parent.glob(f"{Path(path).name}_*") if f.suffix != ".import"]
    files.sort(key=lambda f: int(re.findall(r"\d+", f.stem)[-1]))
    return [ra.read48(f).mean(axis=1) for f in files]


def build(only: list[str]) -> None:
    sources = CACHE / "wav"
    prepare(sources)
    wrong = []
    with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
        render("close", sources, Path(tmp))
        for name, how in SETS.items():
            if only and name not in only:
                continue
            raw = sorted(Path(tmp).glob(f"{name}_[0-9]*.wav"))
            takes = [finish(sf.read(p)[0], how) for p in raw]
            for i, x in enumerate(takes, 1):
                ra.write_ogg(AUDIO / f"{how.path}_{i}.ogg", x)
            wrong += check(name, load(AUDIO, how.path))
            print(f"  {how.path}: {len(takes)} takes")
    if wrong:
        raise SystemExit("not clean:\n  " + "\n  ".join(wrong))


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
    for name, how in SETS.items():
        if old and (before := load(old, how.was or how.path)):
            row(f"{name} (before)", before)
        takes = load(AUDIO, how.path)
        row(name, takes)
        for line in check(name, takes):
            print("  WRONG:", line)


def preview(out: Path, old: Path) -> None:
    for name, how in SETS.items():
        clip = []
        for takes in (load(old, how.was or how.path), load(AUDIO, how.path)):
            if takes:
                events = [
                    (i * how.gap, takes[i % len(takes)]) for i in range(max(8, len(takes)))
                ]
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
