# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "pyloudnorm>=0.1.1"]
# ///
"""Builds the sound of Breakwater's docks in the rain:
``godot/assets/audio/ambience/{harbour,rain}*`` and ``footsteps/water_*``.

The outdoor bed (``harbour``), the rain over it (``rain``, and what it does on
a roof overhead: ``rain_metal``, ``rain_roof``), the loops that play from places
in the map, the sparse one-shots, and steps in a puddle, from real CC0
recordings. Where each one plays is
``tools/harbour/sound.py``; what plays them is ``rust/game/src/ambience.rs``.

    uv run tools/build_harbour_audio.py build [--only harbour,harbour_lap_1]
    uv run tools/build_harbour_audio.py report
    uv run tools/build_harbour_audio.py mix OUT.wav [--at X,Z] [--under open|metal|roof]

``report`` measures every file at the level the map plays it against an enemy's
steps, and the beds together against the ones this map had before the rain, and
fails on one too loud. ``mix`` renders what a player hears
standing at a spot, without the game. After a build, import the project
(``godot --headless --path godot --import``).

The recordings are Freesound uploads marked CC0 on their own pages, taken as
uncompressed 44.1 kHz WAV from the FSD50K dataset (which keeps each clip's
licence), pinned by SHA-256. Only the office radio is synthesized, so there is
nothing in it to understand or to owe. No random number here is unseeded: the
same sources give the same files.
"""

from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recorded_audio as ra  # noqa: E402
from harbour import sound  # noqa: E402
from recorded_audio import AUDIO, RATE  # noqa: E402

CACHE = Path.home() / ".cache/shooter-harbour-audio"
AMBIENCE = AUDIO / "ambience"
# A step in a puddle, as loud as the game's other steps from 1 to 8 kHz.
WATER_LUFS = -20.0
#: FSD50K's copy on Hugging Face, at one revision.
FSD50K = (
    "https://huggingface.co/datasets/Fhrozen/FSD50k/resolve/"
    "ccf1acaff12f3f4a4c10052dddafbb6d22152c9b/clips"
)
#: Freesound id -> (dataset split, who, title, SHA-256).
SOURCES = {
    50059: ("dev", "vibe_crc", "rain_session_14sec_2006.wav",
            "5628b3899c479005ae8cc51f18e3ef169646fa03bf98c009c8e7bd50e987f6dd"),
    50061: ("dev", "vibe_crc", "rain_session_27sec_2007.wav",
            "d6fd998e0d2acd2aee3fc293e449b28a12c575f3ca3e82fd9abbddc9b363105a"),
    73257: ("eval", "jakobhandersen", "Ship groans in harbour.wav",
            "3d42da9a0bcaf5fddea87f9ea3196e59f01ea43dd1e680e3f88fb7ecc488a42f"),
    75195: ("eval", "nigelcoop", "Seagull trill and whine.wav",
            "443f3c4f703463bb3f2d9fb664f4690321cd03c85ea7d7ed15a478d754e9a48e"),
    77468: ("dev", "ra_gun", "Sea-waves medium 02-090714.wav",
            "f41b1dd719b96628683177c002b81cd77cdde184de3687c6ffca2129fa360b52"),
    78966: ("dev", "RoofDog", "Bike Flag.wav",
            "ed0e04d9d602621b81cdab59b2f289e94f2a3641d3b12938423da102563710d3"),
    82270: ("dev", "ra_gun", "Wind-sea 03-091007.wav",
            "0be63586138caf41da27d5a42a5e68a54fe454657d34d57a83d2e857211da11b"),
    96728: ("dev", "Ryding", "Dripping rain.wav",
            "74ad1fea8b4f7d2131d208635a5e79a16f61c49afc5e9afe028052b6406e693e"),
    99630: ("dev", "tec_studio", "foghorn.wav",
            "23d7dcbfb77ded868e876197879fdca6c8b1cd40eb7b09dbce990b1736d280b2"),
    144494: ("dev", "wuola", "Medieval Bell D4",
            "19fc3d33c6c2b96e474378e772a6b20400c3c3ededf981632dc48ff8fc7835bd"),
    157433: ("eval", "timgormly", "Medium Rain.aif",
            "b7850908e9123f2f6b52c07535427ea679fbc065ffde6c42ab1b4c781670128d"),
    159645: ("dev", "rightpurdy", "CHAIR,_WOODEN_SQUEAKS2.wav",
            "3400e845bedae711d6eec2a2ba0d265abfc5db4c7ed0d36f75e15dfc16d0ecc2"),
    181936: ("eval", "aerror", "flaggstaff_cord.wav",
            "814619e5094db58a95dff1dcb8f9826eea8677ebc4c9917b462fcde866bb0e47"),
    202898: ("dev", "jongrubbs", "EXT_RainInPuddle.wav",
            "f9ffde0d58cd94f21e0ca99da91256a80e77838f1820362e66c8fa3f518cc789"),
    207131: ("eval", "ahill86", "Seagulls_Circling.wav",
            "a2fcd67194c8878bfcc8be9d858c3659c943ec93993af1a1c8cd84c8ba531583"),
    249911: ("dev", "launemax", "footsteps in a water puddle",
            "ffda3f8e408003294502507d9c8f6f20623b1583821b28ebc6777c334cc0c322"),
    249930: ("dev", "launemax", "running through a puddle",
            "a640d75f48e44ca213eaed23a853938134f4ab23306fad10adba2e60f33277c3"),
    252866: ("dev", "skitchscharff", "queen-mary-2_NY-3.wav",
            "3780f5ecc653804a6c0e2d9f41764602b75ebec6b10fa678665869d580b194a2"),
    253606: ("eval", "monotraum", "ship engine.wav",
            "137ca4b3445d34d4c660ee289098e4c405b4c80cfdd5ace1ada5861c57dfa435"),
    253628: ("dev", "KingBowser", "Compressors #2.ogg",
            "e32a3bb044ec9a36ddbfef4c6839cbb468f2317f277b025d7c8d7c09c8863989"),
    263619: ("dev", "zaneclampett", "metal on concrete",
            "a74ef25485fdd65e5238e4255fe40026006e0f5ddec95d6055d6ac41c129071d"),
    263786: ("dev", "steaq", "Seagull single call",
            "7135d6191d128d140049304a5a27ff7a29cb8296f12f346559a89ea68ed57796"),
    318092: ("dev", "Vurca", "Seagull",
            "147d203f038e88f717a9eacb45848f0481419414602a01e0663eb8abc89e8fa0"),
    331685: ("dev", "LouisDirector", "GullsChatter.wav",
            "c2ddee2ebf3fa880886ccac27f8245e91cce0edcb0567387d7e6e178ef72ac62"),
    333509: ("dev", "mmorgaine", "January rain on a roof.aif",
            "658df89e26597dfc317fca6c92719349b9ec0f8b6a5f911e1379811b60e0672b"),
    334683: ("dev", "Yoyodaman234", "Metal Shed Door Close 1",
            "210e90fadcc8c987a3463ef86fe9e0926ebed2e707102ded64862f327d6b3474"),
    352374: ("eval", "Kinoton", "Cruise Ship Horn, 3x",
            "70e67ba8b3e6fad21e3b0bb87612e3b66ff0cb735a80528e94cf9bc4e35b59b5"),
    364694: ("eval", "alegemaate", "Water Waves",
            "0e73d382ec5f0d84b68725a800343db5c12847722eae49ce7a1cb3c85f88f612"),
    364701: ("eval", "alegemaate", "Water Splashes",
            "582dd35781306c77394e26ec21f7ebbdd4e8ad87d7bcf45c5bbc882bf6e5aa1e"),
    369494: ("dev", "blewis20", "Rain Hitting Puddle",
            "f853b633bb2878745442511391ad43ee480aef25a11b10adfd9a6c8657cc2bc9"),
    371717: ("dev", "Iamgiorgio", "F4_clothes in the wind.mp3",
            "06658de34d5146b6b5dd464e719199a29f68b7d26060c94000da8eee35ba8b50"),
    372020: ("dev", "kijjaz", "20161230 Kijjaz - Pattaya Beach - Far 02",
            "a50a69321d83e5abda1429e320c8a8f5caff24d26f599a72870714400674bccc"),
    390270: ("eval", "pflanigan", "060316 rain on a tin roof.mp3",
            "bed3ea459d5734aab452c971a1321b906cd86399e6cbd4e5c73b93db31f83579"),
    392663: ("dev", "corkob", "Ambience EXT night beach waves strong wind distant.flac",
            "48126e9f4ad9fc7b741ac71418804e79607e95b2733f600cb606b7cb1d1208e7"),
    392668: ("dev", "corkob", "Ambience INT water drip dropping cave grotto spooky (quinta da regaleira portugal).flac",
            "92b5199f90b0df8d9c9efde814f271f10deb6785169b8ba997a0dd2d9c8d7de5"),
    394792: ("dev", "LanooskiProductions", "Rain Trickle.wav",
            "c25a4f731d85654369346e307875a91d382db4491b5338b1d517f029f9a8daca"),
    397409: ("eval", "edschaefer", "HeavyRainOnRoof.wav",
            "171d1657c86b5217179a23ed6de79137ebe45c723ce698905596b88b5e0497cc"),
    398737: ("dev", "Anthousai", "rain - gutter - direct.wav",
            "5318e12d9f2737dfa1c8cbdf196e9e1d55039a9101f0f05e9d9b3391ffcdcc6f"),
    398738: ("dev", "Anthousai", "rain - garage - left door.wav",
            "e2e533c73bf7fce5e620e8663693d31c3cb72ddf48bc997a957be8986fbf5ec5"),
    399449: ("dev", "celadon_noise", "cemeterygate16.aif",
            "77704a87b6905bfe60a8b78f31c873a5cccb078f3da06d13b6fdccd8b5a5af1a"),
    399453: ("dev", "celadon_noise", "cemeterygate3.aif",
            "082799e2913d0f38d3745b98cf6ef0b4fc0d71f6a109c8081a84913f8bde898a"),
    415236: ("dev", "Cheeseness", "rain_tin_roof.flac",
            "e606c0f16f9017014de4a9feb5007326c5ce73455a96c8c16703986e343f9c43"),
    422863: ("dev", "ciaranm758", "WindWhistleReverb2.wav",
            "eeed236cbca5239fd5460d8217f083e55d0ac7cddf3a56da133f2542d09b547d"),
    422864: ("dev", "ciaranm758", "WindWhistleReverb.wav",
            "dcbeb0c3fb1d536f0e8d09760fd7a64d4d214f021fc017745c736b36dd882924"),
    422865: ("dev", "ciaranm758", "WindWhistle2.wav",
            "462570f620c9cd41f2d9f9712ab2ad4caeed47f3dc985a744296993a9c87e936"),
    422866: ("dev", "ciaranm758", "WindWhistle1.wav",
            "b32906b6392572e8aa7c0b5ae33b052c4b57b9ad33da42e44063ba5471708a62"),
    422873: ("dev", "IPaddeh", "Water_Dripping_Loop.wav",
            "6d6d8224c48344909298a23dd2291d2f6a970f7f3c97a89c00ef7eab490c2eb6"),
    432468: ("dev", "Vortichez", "Drainpipe contact mic rain Venice",
            "67010ae5ac950c1f805d3e3efd48d3710fce9f08e66e5f0e70be23492c832e39"),
}


def recording(sid: int) -> np.ndarray:
    split, user, title, sha = SOURCES[sid]
    source = ra.Source(
        user, title, f"{FSD50K}/{split}/{sid}.wav", sha, f"https://freesound.org/s/{sid}/", sid
    )
    x = ra.fetch(str(sid), {str(sid): source}, CACHE, None).mean(axis=1)
    return x - x.mean()


# --- Pieces ---------------------------------------------------------------------


def cut(sid: int, start: float, end: float, speed: float = 1.0, hp: float = 0.0, lp: float = 0.0,
        rise: float = 0.01, fall: float = 0.1) -> np.ndarray:
    """A slice of a recording at a peak of 1, filtered before it is cut, with
    its ends faded."""
    x = ra.band(recording(sid), hp, lp)[int(start * RATE) : int(end * RATE)]
    x = ra.varispeed(x, speed)
    return ra.faded(x / np.abs(x).max(), rise, fall)


def db(level: float) -> float:
    return 10 ** (level / 20)


def ring(seconds: float) -> np.ndarray:
    """An empty loop. What is laid on it wraps past its end to its start, so it
    has no joint to hide."""
    return np.zeros(int(seconds * RATE))


def lay(loop: np.ndarray, at: float, x: np.ndarray, level: float = 0.0) -> None:
    index = (int(at * RATE) + np.arange(len(x))) % len(loop)
    np.add.at(loop, index, x * db(level))


def woven(x: np.ndarray, seconds: float, grain: float, seed: int) -> np.ndarray:
    """``x``'s texture for as long as is wanted, as a loop: overlapping slices
    of it from random places, equal power, so nothing in it comes round in the
    recording's own order."""
    rng = np.random.default_rng(seed)
    out = ring(seconds)
    hops = round(seconds / (grain / 2))
    hop = len(out) / hops
    n = int(2 * hop)
    window = np.sin(np.pi * (np.arange(n) + 0.5) / n)
    for k in range(hops):
        start = rng.integers(0, len(x) - n)
        lay(out, k * hop / RATE, x[start : start + n] * window)
    return out


def swell(loop: np.ndarray, depth: float, cycles: tuple[int, ...], seed: int) -> np.ndarray:
    """A slow rise and fall of about ``depth`` dB that closes with the loop."""
    rng = np.random.default_rng(seed)
    t = np.arange(len(loop)) / len(loop) * 2 * np.pi
    move = sum(np.sin(c * t + rng.uniform(0, 2 * np.pi)) for c in cycles) / np.sqrt(len(cycles))
    return loop * 10 ** (move * depth / 20)


def around(loop: np.ndarray, shape) -> np.ndarray:
    """``shape`` (a filter, a compressor) of a loop, run in from its end and out
    into its start, so it leaves no mark at the joint."""
    n = RATE
    return shape(np.concatenate([loop[-n:], loop, loop[:n]]))[n:-n]


def cleaned(x: np.ndarray, reduce_db: float = 18.0, quiet: float = 0.15) -> np.ndarray:
    """Takes a recording's steady background down, judged in each band from its
    quietest moments, and leaves what rises out of it."""
    f, t, z = signal.stft(x, RATE, nperseg=2048, noverlap=1536)
    power = np.abs(z) ** 2
    floor = np.quantile(power, quiet, axis=1, keepdims=True) * 4
    gain = np.clip(1 - floor / np.maximum(power, 1e-14), 0, 1)
    gain = signal.convolve(gain, np.ones((3, 5)) / 15, mode="same")
    _, y = signal.istft(z * np.maximum(gain, db(-reduce_db)), RATE, nperseg=2048, noverlap=1536)
    return y[: len(x)]


def distant(x: np.ndarray, seconds: float, wet_db: float, lp: float, seed: int = 1) -> np.ndarray:
    """``x`` heard over open water: its answer from the quays and hulls round
    it, smeared and dull, under it and after it."""
    rng = np.random.default_rng(seed)
    n = int(seconds * 1.4 * RATE)
    t = np.arange(n) / RATE
    ir = rng.standard_normal(n) * 10 ** (-3 * t / seconds) * np.clip(t / 0.03, 0, 1)
    ir = ra.band(ir, 120.0, lp)
    ir /= np.linalg.norm(ir)
    wet = signal.oaconvolve(x, ir)
    dry = np.concatenate([x, np.zeros(len(wet) - len(x))])
    return ra.band(dry, 0.0, lp) + wet * db(wet_db)


def joined(*events: tuple[float, np.ndarray, float]) -> np.ndarray:
    out = np.zeros(max(int(at * RATE) + len(x) for at, x, _ in events))
    for at, x, level in events:
        i = int(at * RATE)
        out[i : i + len(x)] += x * db(level)
    return out


def scooped(x: np.ndarray, depth: float) -> np.ndarray:
    """``x`` with the band footsteps live in held down by ``depth`` dB: all of it
    from 1.2 to 6.5 kHz, none below 650 Hz or above 9 kHz. What says "rain" lies
    either side: the patter below, the hiss above."""
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    inside = np.interp(np.log2(np.maximum(f, 1)), np.log2([650, 1200, 6500, 9000]), [0, 1, 1, 0], 0, 0)
    gain = 10 ** (-depth * np.sin(inside * np.pi / 2) ** 2 / 20)
    return np.fft.irfft(np.fft.rfft(x) * gain, len(x))


def level(x: np.ndarray) -> np.ndarray:
    return x / np.sqrt((x**2).mean())


# --- The bed ----------------------------------------------------------------------


def harbour() -> np.ndarray:
    """72 s of a harbour with nothing happening in it: wind and swell on the
    rocks outside, surf far off, and engines somewhere in the port."""
    seconds, sides = 72.0, []
    sea = ra.band(recording(82270), 90, 5000)
    wind = ra.band(recording(392663), 70, 7000)
    # Each breaker flattened out, so only the hush of the surf is left.
    surf = ra.flattened(ra.band(recording(372020)[RATE : 26 * RATE], 250, 4500), 0.8)
    port = ra.band(recording(253606), 60, 420)
    plant = ra.band(recording(253628), 60, 350)
    unit = [x / np.sqrt((x**2).mean()) for x in (sea, wind, surf, port, plant)]
    middle = [woven(x, seconds, 9.0, 10 + i) for i, x in enumerate(unit)]
    for side in range(2):
        layers = [
            0.45 * m + 0.9 * woven(x, seconds, 9.0, 20 + 10 * side + i)
            for i, (x, m) in enumerate(zip(unit, middle))
        ]
        out = swell(layers[0], 1.2, (3, 5, 8), 1) * db(-3)
        out += swell(layers[1], 1.2, (2, 7), 2 + side)
        out += swell(layers[2], 2.0, (4, 9, 11), 4 + side) * db(-11)
        out += swell(layers[3], 1.5, (2, 3), 6) * db(-13) + layers[4] * db(-15)
        # Dark above the wind: the rain has that end.
        sides.append(around(out, lambda x: ra.shelf(ra.band(x, 0, 4000), 900, -11.0, high=True)))
    return np.stack(sides, axis=1)


# --- Rain -----------------------------------------------------------------------------


def rain() -> np.ndarray:
    """65 s of steady rain in the open: on wet stone all round, on standing water,
    and single drops close by."""
    seconds, sides = 65.0, []
    stone = [ra.band(recording(50059), 180, 0), ra.band(recording(50061)[: 16 * RATE], 180, 0)]
    water = ra.band(recording(202898), 500, 0)
    far = ra.band(recording(157433)[RATE : 24 * RATE], 160, 5000)
    drops = ra.squash(cleaned(ra.band(recording(369494), 300, 0), 15.0, 0.4), -20.0, 4.0, 0.0005, 0.03)
    plops = ra.squash(cleaned(ra.band(recording(96728), 250, 2500), 15.0, 0.5), -16.0, 4.0, 0.001, 0.05)
    for side in range(2):
        s = 100 + 10 * side
        out = woven(level(stone[side]), seconds, 7.0, s) + woven(level(stone[1 - side]), seconds, 8.0, s + 1) * db(-4)
        out += woven(level(far), seconds, 9.0, s + 2) * db(-2) + woven(level(water), seconds, 8.0, s + 3) * db(-7)
        out += woven(level(drops), seconds, 7.0, s + 4) * db(-9) + woven(level(plops), seconds, 6.0, s + 5) * db(-8)
        sides.append(swell(scooped(out, 12.5), 0.8, (2, 3, 7), 5))
    return np.stack(sides, axis=1)


def rain_metal() -> np.ndarray:
    """Drumming on a sheet-metal roof just overhead, and the sheet's own ring."""
    seconds, sides = 34.0, []
    tin, heavy = recording(415236), recording(397409)[RATE : 18 * RATE]
    thin = recording(390270)[int(10.2 * RATE) :]
    for side in range(2):
        s = 130 + 10 * side
        out = woven(level(ra.band(tin, 180, 0)), seconds, 4.5, s)
        out += woven(level(ra.band(heavy, 200, 0)), seconds, 7.0, s + 1) * db(-2)
        out += woven(level(ra.band(thin, 180, 0)), seconds, 4.0, s + 2) * db(-3)
        # A corrugated sheet answers in a few broad low modes.
        ringing = sum(around(out, lambda x, hz=hz: ra.band(x, hz * 0.9, hz * 1.1)) * db(g)
                      for hz, g in ((310, 5), (470, 3), (720, 1)))
        sides.append(swell(scooped(out + ringing, 12.0), 1.0, (2, 5), 6))
    return np.stack(sides, axis=1)


def rain_roof() -> np.ndarray:
    """Rain on slates, through the boards and plaster under them."""
    seconds, sides = 37.0, []
    slates, under = recording(333509), recording(398738)[RATE : 13 * RATE]
    for side in range(2):
        s = 160 + 10 * side
        out = woven(level(ra.squash(ra.band(slates, 150, 1500), -18.0, 5.0, 0.001, 0.06)), seconds, 7.0, s)
        out += woven(level(ra.band(under, 220, 1200)), seconds, 5.0, s + 1) * db(-5)
        sides.append(swell(around(out, lambda x: ra.shelf(x, 800, -13.0, high=True)), 1.0, (2, 3), 7))
    return np.stack(sides, axis=1)


def gutter() -> np.ndarray:
    """Water running down a cast-iron pipe and out at its shoe."""
    pipe = ra.band(recording(398737), 200, 7000)
    inside = ra.band(recording(432468)[int(0.3 * RATE) : 12 * RATE], 220, 1200)
    run = ra.band(recording(394792), 180, 9000)
    out = woven(level(ra.squash(pipe, -18.0, 4.0)), 21.0, 6.0, 190) + woven(level(run), 21.0, 7.0, 191) * db(-3)
    out += woven(level(ra.squash(inside, -16.0, 4.0)), 21.0, 5.0, 192) * db(-3)
    return scooped(out, 14.0)


def puddles() -> np.ndarray:
    """Rain on the standing water in the sunken dock."""
    hard, near = ra.band(recording(202898), 300, 0), ra.band(cleaned(recording(369494), 10.0), 250, 0)
    out = woven(level(hard), 25.0, 7.0, 200) * db(-3)
    out += woven(level(ra.squash(near, -22.0, 4.0, 0.0005, 0.03)), 25.0, 6.0, 201)
    out += woven(level(ra.varispeed(ra.squash(near, -20.0, 4.0, 0.0005, 0.03), 0.4)), 25.0, 9.0, 202)
    return scooped(out, 15.0)


def run_off() -> np.ndarray:
    """Heavy drops off an edge (the crane, a gangplank) onto wet stone and steel,
    uneven, a few a second at most."""
    rng = np.random.default_rng(210)
    x = ra.band(cleaned(recording(96728), 20.0, 0.5), 260, 4500)
    envelope = np.sqrt(np.convolve(x**2, np.ones(480) / 480, "same"))
    drops, wait = [], int(0.25 * RATE)
    for i in np.argsort(envelope)[::-1]:
        if all(abs(i - j) > wait for j in drops) and wait < i < len(x) - wait:
            drops.append(int(i))
        if len(drops) == 14:
            break
    out, at = ring(28.0), 0.2
    while at < 27.5:
        i = drops[rng.integers(len(drops))]
        drop = ra.faded(x[i - int(0.02 * RATE) : i + int(0.2 * RATE)], 0.006, 0.12)
        lay(out, at, ra.varispeed(drop / np.abs(drop).max(), rng.uniform(0.6, 0.9)), rng.uniform(-11, 0))
        at += rng.choice([rng.uniform(0.12, 0.3), rng.uniform(0.5, 1.5)])
    return around(out, lambda x: ra.shelf(x, 1100, -8.0, high=True))


def puddle_steps() -> list[np.ndarray]:
    """A boot into a shallow puddle: the game's own step on concrete, so its
    heel is placed as well as ever, with the water thrown up by it."""
    dry = [ra.read48(AUDIO / f"footsteps/concrete_{i}.ogg").mean(axis=1) for i in range(1, 9)]
    runs, walk = cleaned(recording(249930), 18.0, 0.3), cleaned(recording(249911), 18.0, 0.3)
    splashes = [(runs, 0.62), (runs, 1.02), (runs, 1.72), (runs, 2.42), (walk, 3.06), (walk, 3.84), (walk, 4.5),
                (walk, 5.86)]
    takes = []
    for step, (x, at) in zip(dry, splashes):
        splash = ra.band(x, 250, 9000)[int(at * RATE) : int((at + 0.4) * RATE)]
        splash = ra.faded(splash / np.abs(splash).max(), 0.004, 0.25)
        y = joined((0, step / np.abs(step).max(), 0), (0.012, splash, -1.0))
        takes.append(ra.faded(y[: int(0.45 * RATE)], 0.0, 0.12))
    return takes


# --- Loops that play from a place ---------------------------------------------------


def lap(seed: int, seconds: float, speed: float) -> np.ndarray:
    """Small waves against a quay wall: each a slice of its own, out of order."""
    rng = np.random.default_rng(seed)
    x = ra.band(recording(364694), 140, 5500)
    x = ra.shelf(x / np.sqrt((x**2).mean()), 1000, -12.0, high=True)
    out = woven(ra.varispeed(x, speed), seconds, 7.0, seed)
    calm = ra.varispeed(ra.band(recording(77468)[: 14 * RATE], 150, 2500), speed)
    out += woven(calm / np.sqrt((calm**2).mean()), seconds, 6.0, seed + 1) * db(-7)
    out = around(out, lambda x: ra.squash(x, -16.0, 3.0, 0.005, 0.2))
    return swell(scooped(out, 13.0), 1.0, (2, 3), int(rng.integers(1000)))


def dock() -> np.ndarray:
    """The sunken dock: water slapping slowly under the hull, and drips."""
    out = ring(26.0)
    drips = ra.shelf(ra.band(cleaned(recording(392668), 14.0), 500, 4000), 1200, -8.0, high=True)
    lay(out, 0.0, woven(drips / np.sqrt((drips**2).mean()), 26.0, 8.0, 3), -22.0)
    slaps = [cut(364701, 2.15, 3.1, 0.62, 110, 900, 0.06, 0.5),
             cut(364701, 4.05, 4.95, 0.55, 110, 850, 0.08, 0.6),
             cut(364701, 2.15, 3.0, 0.5, 110, 800, 0.08, 0.6)]
    for i, at in enumerate((0.9, 5.2, 8.1, 12.9, 16.2, 21.4)):
        slap = distant(slaps[i % 3], 0.6, -9.0, 1800, i)
        lay(out, at, slap, 6.0 - 1.5 * (i % 2))
    wash = ra.band(recording(77468)[: 14 * RATE], 120, 900)
    return scooped(out + woven(wash / np.sqrt((wash**2).mean()), 26.0, 6.0, 5) * db(-10), 6.0)


def halyard(seed: int, seconds: float, speed: float) -> np.ndarray:
    """A line ticking against a mast in the wind: ones and twos with long
    uneven rests, so it never falls into a walking pace, and rung out by the
    hollow mast rather than knocked."""
    rng = np.random.default_rng(seed)
    x = cleaned(ra.band(recording(181936), 450, 4000), 24.0, 0.5)
    hits = [0.95, 2.2, 4.75, 5.9, 8.75, 15.15, 17.0]
    taps = []
    for at in hits:
        tap = ra.varispeed(x[int((at - 0.04) * RATE) : int((at + 0.42) * RATE)], speed)
        start = max(int(np.argmax(np.abs(tap) > 0.2 * np.abs(tap).max())) - int(0.01 * RATE), 0)
        tap = ra.faded(tap[start:] / np.abs(tap).max(), 0.008, 0.25)
        # The mast: three close modes of a thin tube, set going by the tap.
        t = np.arange(int(0.9 * RATE)) / RATE
        tube = sum(
            g * np.sin(2 * np.pi * f * speed * t) * np.exp(-t / tau)
            for f, g, tau in ((612, 1.0, 0.22), (1487, 0.16, 0.12), (2290, 0.04, 0.07))
        )
        body = signal.oaconvolve(tap, tube)
        taps.append(joined((0, tap, -18.0), (0, body / np.abs(body).max(), 0.0)))
    out, at = ring(seconds), 0.7
    while at < seconds - 1.5:
        lay(out, at, taps[rng.integers(len(taps))], rng.uniform(-8, 0))
        if rng.random() < 0.35:
            lay(out, at + rng.uniform(0.16, 0.27), taps[rng.integers(len(taps))], rng.uniform(-12, -5))
        at += rng.choice([rng.uniform(1.1, 1.9), rng.uniform(2.6, 4.4)])
    return out


def tarp() -> np.ndarray:
    """A loose tarpaulin or a flag, slow and heavy, in light wind."""
    flag = cleaned(ra.band(recording(78966)[int(0.5 * RATE) : int(6.3 * RATE)], 170, 2200), 20.0)
    flag = ra.varispeed(flag, 0.72)
    cloth = ra.band(recording(371717)[int(1.3 * RATE) : int(12.8 * RATE)], 300, 4000)
    cloth = ra.varispeed(cloth, 0.8)
    out = woven(flag / np.sqrt((flag**2).mean()), 24.0, 4.0, 8)
    out = around(out, lambda x: ra.squash(x, -18.0, 4.0, 0.004, 0.15))
    out /= np.sqrt((out**2).mean())
    out += woven(cloth / np.sqrt((cloth**2).mean()), 24.0, 6.0, 9) * db(-9)
    return swell(scooped(around(out, lambda x: ra.shelf(x, 900, -12.0, high=True)), 6.0), 2.5, (1, 3, 4), 10)


def compressor() -> np.ndarray:
    """An old refrigeration plant."""
    x = ra.band(recording(253628), 45, 5000)
    out = woven(x / np.sqrt((x**2).mean()), 22.0, 8.0, 11)
    t = np.arange(len(out)) / RATE
    # It labours: a slow uneven beat, whole cycles to the loop.
    out *= 1 + 0.16 * np.sin(2 * np.pi * 31 / 22 * t) + 0.08 * np.sin(2 * np.pi * 47 / 22 * t)
    return scooped(around(out, lambda x: ra.shelf(x, 1100, -8.0, high=True)), 13.0)


def hook() -> np.ndarray:
    """The boat shed's crane: its hook turning on the chain, groaning."""
    out = ring(27.0)
    groan = [cut(399453, 0.3, 3.1, 0.62, 160, 1600, 0.9, 1.6), cut(399453, 0.9, 3.2, 0.5, 140, 1400, 0.9, 1.7),
             cut(399453, 0.2, 2.2, 0.7, 180, 1700, 0.7, 1.2)]
    timber = cut(73257, 14.4, 16.4, 0.7, 200, 1600, 0.6, 1.2)
    for i, (at, x, level) in enumerate(((0.8, groan[0], 0.0), (6.1, groan[1], -3.0), (11.7, timber, -9.0),
                                        (15.2, groan[2], -4.0), (21.3, groan[1], -1.0))):
        lay(out, at, distant(x, 1.1, -7.0, 1800, 20 + i), level)
    return out


def drips() -> np.ndarray:
    """Meltwater under the cold store's broken roof: single drops into a
    puddle in a big hard room."""
    rng = np.random.default_rng(12)
    x = ra.band(recording(422873), 900, 6000)
    drops = []
    for start, end in ((0.42, 0.9), (1.31, 1.44), (1.44, 1.95), (2.38, 2.9)):
        for speed in (0.36, 0.44, 0.52):
            drop = ra.varispeed(x[int(start * RATE) : int(end * RATE)], speed)
            drops.append(ra.faded(drop / np.abs(drop).max(), 0.004, 0.12))
    out, at = ring(23.0), 0.3
    while at < 22.0:
        drop = drops[rng.integers(len(drops))]
        lay(out, at, distant(drop, 0.9, -8.0, 2600, int(rng.integers(99))), rng.uniform(-9, 0))
        at += rng.choice([rng.uniform(0.5, 1.0), rng.uniform(1.3, 2.9)])
    return out


def loft() -> np.ndarray:
    """Wind finding the net loft's broken panes."""
    out = ring(31.0)
    whistles = [(422863, 0.35, 7.6), (422865, 0.05, 4.4), (422866, 0.4, 7.5), (422864, 0.05, 5.2)]
    for at, which, speed, level in ((0.0, 0, 0.82, 0), (6.6, 1, 0.7, -3), (11.0, 2, 0.74, -1),
                                    (18.6, 3, 0.9, -5), (22.8, 2, 0.66, -2)):
        sid, a, b = whistles[which]
        lay(out, at, cut(sid, a, b, speed, 180, 2500, 1.6, 2.2), level)
    air = ra.band(recording(392663), 200, 1600)
    return out + woven(air / np.sqrt((air**2).mean()), 31.0, 8.0, 14) * db(-27)


def radio() -> np.ndarray:
    """The office set, left on between stations: hiss that fades and returns, a
    carrier's whistle, and under it a murmur with the pace of speech and none
    of its sounds. Synthesized."""
    rng = np.random.default_rng(15)
    n = int(29 * RATE)
    spectrum = np.fft.rfftfreq(n, 1 / RATE)

    def noise(low: float, high: float) -> np.ndarray:
        # Made in the frequency domain, so it closes on itself.
        off = np.log2(np.maximum(spectrum, 1) / np.sqrt(low * high)) / (np.log2(high / low) / 2)
        shape = np.exp(-0.5 * off**2)
        phase = np.exp(2j * np.pi * rng.random(len(spectrum)))
        x = np.fft.irfft(shape * phase, n)
        return x / np.sqrt((x**2).mean())

    def drift(rate: float) -> np.ndarray:
        shape = (spectrum > 0) * np.exp(-0.5 * (spectrum / rate) ** 2)
        x = np.fft.irfft(shape * np.exp(2j * np.pi * rng.random(len(spectrum))), n)
        return x / np.abs(x).max()

    hiss = noise(700, 2600) * 10 ** (drift(0.12) * 5 / 20)
    murmur = noise(240, 520) * np.clip(drift(2.4) + 0.15, 0, 1) * np.clip(drift(0.2) + 0.5, 0, 1)
    whistle = np.sin(2 * np.pi * (np.round(29 * 640) / 29 * np.arange(n) / RATE) + 9 * drift(0.15))
    whistle *= np.clip(drift(0.1), 0, 1)
    return scooped(hiss * db(-12) + murmur / np.sqrt((murmur**2).mean()) * db(-3) + whistle * db(-14), 6.0)


# --- One-shots ------------------------------------------------------------------------


def gulls_far() -> list[np.ndarray]:
    circling, chatter = cleaned(recording(207131), 22.0, 0.3), cleaned(recording(331685), 22.0, 0.3)
    close = cleaned(recording(318092), 22.0, 0.2)
    takes = []
    for x, a, b, speed in ((circling, 15.9, 21.9, 0.95), (close, 11.2, 13.7, 0.86), (chatter, 15.2, 18.6, 0.8),
                           (close, 1.9, 4.3, 0.92), (chatter, 9.2, 13.6, 0.88)):
        y = ra.varispeed(ra.band(x, 800, 3200)[int(a * RATE) : int(b * RATE)], speed)
        takes.append(distant(ra.faded(y / np.abs(y).max(), 0.25, 0.7), 1.6, -5.0, 2800, len(takes)))
    return takes


def gulls_near() -> list[np.ndarray]:
    call = lambda speed, level: (cut(263786, 0.02, 0.38, speed, 700, 4200, 0.03, 0.16), level)  # noqa: E731
    whine = cut(75195, 0.12, 0.95, 0.9, 900, 3800, 0.05, 0.3)
    flock = cleaned(ra.band(recording(207131), 800, 4000), 22.0, 0.3)
    flock = ra.faded(flock[int(18.4 * RATE) : int(21.8 * RATE)], 0.2, 0.6)
    (a, _), (b, _), (c, _) = call(0.92, 0), call(0.84, 0), call(1.0, 0)
    dry = [joined((0, a, 0), (0.62, b, -3), (1.3, b, -6)), joined((0, whine, 0), (1.35, b, -7)),
           joined((0, b, -2), (0.8, c, 0)), flock / np.abs(flock).max()]
    return [distant(x, 0.9, -11.0, 3800, 30 + i) for i, x in enumerate(dry)]


def horns() -> list[np.ndarray]:
    """A ship a long way out: only the bottom of its horn arrives, slowly."""
    out = []
    for sid, a, b, speed in ((352374, 12.3, 20.5, 0.9), (252866, 0.9, 6.6, 0.82), (99630, 0.05, 4.2, 0.95)):
        out.append(distant(cut(sid, a, b, speed, 70, 520, 0.7, 1.8), 2.6, -3.0, 520, sid))
    return out


def buoys() -> list[np.ndarray]:
    """A bell buoy rolling in the swell: a stroke or two, never in time."""
    strokes = [cut(144494, 0.03, 6.0, s, 300, 2200, 0.018, 3.0) for s in (0.5, 0.505)]
    patterns = [((0, 0, 0), (1.9, 1, -6)), ((0, 1, -4), (2.7, 0, 0), (3.6, 1, -9)), ((0, 0, -2),),
                ((0, 0, -7), (1.4, 1, 0))]
    return [distant(joined(*((at, strokes[k], level) for at, k, level in p)), 1.8, -6.0, 1700, 40 + i)
            for i, p in enumerate(patterns)]


def timbers() -> list[np.ndarray]:
    """Mooring ropes taking up, and the trawler's planks against its shores."""
    dry = [cut(73257, 6.45, 8.3, 0.75, 170, 2000, 0.35, 0.9), cut(73257, 9.0, 10.5, 0.62, 170, 1800, 0.35, 0.9),
           cut(73257, 17.0, 19.0, 0.7, 170, 1900, 0.4, 1.0), cut(159645, 0.55, 1.0, 0.33, 130, 1300, 0.25, 0.6),
           cut(159645, 4.7, 5.25, 0.36, 130, 1300, 0.25, 0.7)]
    return [distant(x, 0.7, -9.0, 2000, 50 + i) for i, x in enumerate(dry)]


def chains() -> list[np.ndarray]:
    """A chain shifting, a long way down the quay: no single hard click."""
    dry = [cut(263619, 1.62, 3.72, 0.7, 300, 1700, 0.12, 0.7), cut(263619, 6.6, 7.8, 0.62, 300, 1600, 0.12, 0.6),
           cut(263619, 10.05, 10.75, 0.5, 350, 2100, 0.12, 0.5)]
    return [distant(x, 1.2, -2.0, 1900, 60 + i) for i, x in enumerate(dry)]


def doors() -> list[np.ndarray]:
    """A steel door loose in the wind at the far end of the port: its hinge
    first, then a dull knock with neither the crack nor the weight of a shot."""
    hinge = [cut(399449, 2.0, 2.95, s, 250, 1100, 0.3, 0.4) for s in (0.7, 0.8, 0.62)]
    knock = [cut(334683, 0.77, 1.5, 0.8, 190, 750, 0.035, 0.4), cut(334683, 3.42, 4.2, 0.7, 190, 700, 0.035, 0.4)]
    dry = [joined((0, hinge[0], -7), (1.25, knock[0], 0), (2.0, knock[1], -6)),
           joined((0, hinge[1], -6), (1.1, knock[1], 0)),
           joined((0, hinge[2], -8), (1.45, knock[1], -3), (2.5, knock[0], 0), (2.95, knock[1], -9))]
    return [distant(x, 1.9, -2.0, 750, 70 + i) for i, x in enumerate(dry)]


#: What to build, and its loudness (LUFS; a one-shot's is over its own length).
LOOPS = {
    "harbour": (harbour, -30.3),
    "harbour_lap_1": (lambda: lap(1, 24.0, 0.86), -30.0),
    "harbour_lap_2": (lambda: lap(2, 29.0, 0.74), -30.0),
    "harbour_dock": (dock, -30.0),
    "harbour_halyard_1": (lambda: halyard(4, 34.0, 1.0), -34.0),
    "harbour_halyard_2": (lambda: halyard(5, 41.0, 0.76), -34.0),
    "harbour_tarp": (tarp, -30.0),
    "harbour_compressor": (compressor, -26.0),
    "harbour_hook": (hook, -32.0),
    "harbour_drips": (drips, -36.0),
    "harbour_loft": (loft, -32.0),
    "harbour_radio": (radio, -30.0),
    "rain": (rain, -30.0),
    "rain_metal": (rain_metal, -30.0),
    "rain_roof": (rain_roof, -32.0),
    "rain_gutter": (gutter, -30.0),
    "rain_puddles": (puddles, -30.0),
    "rain_drips": (run_off, -32.0),
}
ONE_SHOTS = {
    "harbour_gull_far": (gulls_far, -30.0),
    "harbour_gull": (gulls_near, -28.0),
    "harbour_horn": (horns, -27.0),
    "harbour_buoy": (buoys, -30.0),
    "harbour_timber": (timbers, -28.0),
    "harbour_chain": (chains, -30.0),
    "harbour_door": (doors, -29.0),
}


def finished(x: np.ndarray, lufs: float) -> np.ndarray:
    """A one-shot trimmed to where it has died away, its ends faded."""
    level = np.sqrt(np.convolve(x**2, np.ones(480) / 480, "same"))
    alive = np.nonzero(level > level.max() * db(-48))[0]
    x = ra.faded(ra.band(x, 50, 0)[alive[0] : alive[-1] + 1], 0.02, 0.35)
    return ra.limit(ra.at_lufs(x, lufs), -3.0)


def build_one(name: str) -> str:
    if name in LOOPS:
        make, lufs = LOOPS[name]
        x = make()
        ra.write_ogg(AMBIENCE / f"{name}.ogg", ra.limit(ra.at_lufs(x - x.mean(axis=0), lufs), -3.0))
        return f"  {name}: {len(x) / RATE:.0f} s"
    if name == "water":
        # Level with the other surfaces' steps where steps are heard (1 to 8 kHz).
        for i, x in enumerate(puddle_steps(), 1):
            ra.write_ogg(AUDIO / f"footsteps/water_{i}.ogg", ra.limit(ra.at_lufs(x, WATER_LUFS), -2.0))
        return "  footsteps/water: 8 takes"
    make, lufs = ONE_SHOTS[name]
    takes = make()
    for i, x in enumerate(takes, 1):
        ra.write_ogg(AMBIENCE / f"{name}_{i}.ogg", finished(x, lufs))
    return f"  {name}: {len(takes)} takes"


def build(only: list[str]) -> None:
    names = [n for n in (*LOOPS, *ONE_SHOTS, "water") if not only or n in only]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for line in pool.map(build_one, names):
            print(line)


# --- Measuring ------------------------------------------------------------------------

STEPS = signal.butter(4, (1000.0, 8000.0), "band", fs=RATE, output="sos")


def step_band(x: np.ndarray, loop: bool = False) -> np.ndarray:
    """The level (dBFS) of each 20 ms in the band footsteps are placed by; a
    loop's includes its joint."""
    y = signal.sosfilt(STEPS, np.concatenate([x[-RATE:], x]) if loop else x)
    n = int(0.02 * RATE)
    y = y[: len(y) // n * n].reshape(-1, n)
    return 20 * np.log10(np.sqrt((y**2).mean(axis=1)) + 1e-9)[RATE // n if loop else 0 :]


def enemy_walk(distance: float = 12.0) -> float:
    """An enemy walking on concrete, in that band: the steps' own level, the
    walk's -11 dB, an enemy's +2 dB, and `falloff_db` over its 24 m."""
    takes = [ra.read48(p).mean(axis=1) for p in sorted((AUDIO / "footsteps").glob("concrete_[0-9].ogg"))]
    x = distance / 24.0
    fall = 20 * np.log10((1 - x * x) ** 2 / (1 + 2 * x))
    return float(np.mean([step_band(t).max() for t in takes])) - 11.0 + 2.0 + fall


def click(x: np.ndarray) -> float:
    """How far (dB) the 4 ms round a loop's joint rise over the loop's busy
    moments (its 95th percentile) above 3 kHz, where a click would show."""
    n = int(0.004 * RATE)
    y = signal.sosfilt(signal.butter(4, 3000, "high", fs=RATE, output="sos"), np.roll(x, len(x) // 2))
    level = np.sqrt(np.convolve(y**2, np.ones(n) / n, "same"))
    middle = len(x) - len(x) // 2 if len(x) % 2 == 0 else len(x) // 2
    return 20 * float(np.log10((level[middle - n : middle + n].max() + 1e-7) / (np.quantile(level, 0.95) + 1e-7)))


def takes_of(name: str) -> list[Path]:
    single = AMBIENCE / f"{name}.ogg"
    return [single] if single.exists() else sorted(AMBIENCE.glob(f"{name}_[0-9].ogg"))


def report() -> None:
    """Every sound at the level the map plays it, from as near as a player gets
    (no distance off at all), against an enemy's walk."""
    walk = enemy_walk()
    print(f"an enemy walking 12 m away peaks at {walk:.1f} dB in the step band\n")
    print(f"{'sound':22}{'s':>6}{'LUFS':>7}{'plays':>7}{'step band':>11}{'under step':>11}{'joint':>7}{'KB':>6}")
    loudest = {s["sound"]: max(o["level_db"] for o in sound.AMBIENT if o["sound"] == s["sound"]) for s in sound.AMBIENT}
    loudest |= {sound.BED: sound.BED_DB, "rain": sound.RAIN_DB, "rain_metal": sound.RAIN_METAL_DB,
                "rain_roof": sound.RAIN_ROOF_DB}
    wrong, size = [], 0
    for name, level in loudest.items():
        for path in takes_of(name) or [Path(f"MISSING {name}")]:
            x = ra.read48(path)
            loop = name in LOOPS
            bands = step_band(x.mean(axis=1), loop) + level
            joint = click(x[:, 0]) if loop else 0.0
            under = walk - bands.max()
            size += path.stat().st_size
            print(f"{path.stem:22}{len(x) / RATE:6.1f}{ra.loudness(x):7.1f}{level:7.1f}{bands.max():11.1f}"
                  f"{under:11.1f}{joint:7.2f}{path.stat().st_size / 1024:6.0f}")
            if under < (sound.LOOP_UNDER_STEP_DB if loop or name == "buzz" else sound.ONE_SHOT_UNDER_STEP_DB):
                wrong.append(f"{path.stem} is only {under:.1f} dB under a step")
            if joint > 3.0:
                wrong.append(f"{path.stem} clicks where it joins")
    print(f"\n{size / 1e6:.2f} MB")
    wrong += clarity(walk)
    wrong += everywhere(walk)
    dry, wet = (np.mean([step_band(ra.read48(p).mean(axis=1)).max() for p in
                         sorted((AUDIO / "footsteps").glob(f"{s}_[0-9].ogg"))]) for s in ("concrete", "water"))
    print(f"\na step in a puddle peaks at {wet:.1f} dB in the step band, on concrete at {dry:.1f} dB")
    if abs(wet - dry) > 3.0:
        wrong.append("a step in a puddle is not as loud as one on concrete")
    if wrong:
        raise SystemExit("too loud:\n  " + "\n  ".join(wrong))


def beds(under: str, seconds: float) -> np.ndarray:
    """Every bed as `Soundscape` mixes them in the open, or in a room under a
    sheet-metal or any other roof; ``dry`` and ``dry room`` are what the map had
    before the rain."""

    def bed(name: str, level_db: float) -> np.ndarray:
        x = ra.read48(AMBIENCE / f"{name}.ogg")
        n = int(seconds * RATE)
        return np.tile(x, (n // len(x) + 1, 1))[:n] * db(level_db)

    def through_walls(x: np.ndarray) -> np.ndarray:
        return signal.lfilter(*signal.butter(2, 650, "low", fs=RATE), x, axis=0) * db(-9)

    if under == "dry":
        return bed("day", -15.0)
    if under == "dry room":
        return through_walls(bed("day", -15.0)) + bed("interior", -14.0)
    outside = bed(sound.BED, sound.BED_DB)
    if under == "open":
        return outside + bed("rain", sound.RAIN_DB)
    roof = bed("rain_metal", sound.RAIN_METAL_DB) if under == "metal" else bed("rain_roof", sound.RAIN_ROOF_DB)
    return through_walls(outside + bed("rain", sound.RAIN_DB - 6.0)) + bed("interior", sound.INDOOR_DB) + roof


def clarity(walk: float) -> list[str]:
    """How far an enemy's step stands over the beds, before the rain and now."""
    print(f"\n{'beds':12}{'LUFS':>7}{'step band':>11}{'loudest':>9}{'step stands over':>18}")
    over, wrong = {}, []
    for under in ("dry", "open", "dry room", "metal", "roof"):
        x = beds(under, 60.0)
        bands = step_band(x.mean(axis=1))[10:]
        over[under] = walk - float(np.median(bands))
        print(f"{under:12}{ra.loudness(x):7.1f}{np.median(bands):11.1f}{bands.max():9.1f}{over[under]:15.1f} dB")
    for now, before in (("open", "dry"), ("metal", "dry room"), ("roof", "dry room")):
        if over[now] < over[before] - 0.3:
            wrong.append(f"a step is {over[before] - over[now]:.1f} dB less clear than before the rain ({now})")
    return wrong


def everywhere(walk: float) -> list[str]:
    """The same with the loops in reach over the bed, 1.6 m up at every metre of
    the map in the open: the spot where a step stands least clear."""
    medians = {s: float(np.median(step_band(ra.read48(takes_of(s)[0]).mean(axis=1), loop=True)))
               for s in {i["sound"] for i in sound.AMBIENT if not i["every"]}}
    power = lambda under: 10 ** (np.median(step_band(beds(under, 60.0).mean(axis=1))[10:]) / 10)  # noqa: E731
    before, bed = walk - 10 * np.log10(power("dry")), power("open")
    x0, x1, z0, z1 = sound.BOUNDS
    spots = []
    for x in np.arange(x0, x1 + 1):
        for z in np.arange(z0, z1 + 1):
            near = []
            for i in sound.AMBIENT:
                far = float(np.linalg.norm(np.subtract(i["at"], (x, 1.6, z))))
                if not i["every"] and far < i["reach"]:
                    near.append((far / i["reach"], medians[i["sound"]] + i["level_db"]))
            loops = sum(10 ** (m / 10) * (1 - f) ** 2 for f, m in sorted(near)[: sound.LOOP_VOICES])
            spots.append((walk - 10 * np.log10(bed + loops), x, z))
    least, x, z = min(spots)
    middle = float(np.median([s[0] for s in spots]))
    print(f"\nwith the loops, a step stands over by {middle:.1f} dB at the middling spot, "
          f"{least:.1f} dB at the worst ({x:.0f}, {z:.0f}); {before:.1f} dB before")
    return [f"a step is {before - least:.1f} dB less clear at ({x:.0f}, {z:.0f})"] if least < before - 1.5 else []


def heard(x: float, z: float, seconds: float, under: str, seed: int = 1) -> dict[str, np.ndarray]:
    """What plays at a spot (ears at 1.6 m, facing north), in stereo, by kind:
    the bed, the loops, and the one-shots, as `Soundscape` picks them, without
    walls."""
    rng = np.random.default_rng(seed)
    n = int(seconds * RATE)
    out = {k: np.zeros((n, 2)) for k in ("bed", "loops", "one-shots")}
    out["bed"] += beds(under, seconds)[:n]
    near = []
    for item in sound.AMBIENT:
        dx, dy, dz = item["at"][0] - x, item["at"][1] - 1.6, item["at"][2] - z
        far = float(np.sqrt(dx * dx + dy * dy + dz * dz))
        reach = item["reach"]
        gain = db(item["level_db"])
        if reach:
            if far >= reach:
                continue
            gain *= 1 - far / reach
        side = dx / max(np.hypot(dx, dz), 1e-3)
        pan = np.sqrt(np.array([0.5 - 0.4 * side, 0.5 + 0.4 * side]))
        near.append((far / (reach or 1e9), item, gain * pan))
    loops = sorted((c for c in near if not c[1]["every"]), key=lambda c: c[0])[: sound.LOOP_VOICES]
    for _, item, gains in loops:
        a = ra.read48(takes_of(item["sound"])[0]).mean(axis=1)
        a = np.roll(a, -int(rng.integers(len(a))))
        out["loops"] += np.resize(a, n)[:, None] * gains
    busy = -9.0
    events = sorted((t, i) for i, (_, item, _) in enumerate(near) if item["every"]
                    for t in np.cumsum(rng.uniform(*item["every"], 60)) - item["every"][0] * 0.7 if 0 < t < seconds)
    for t, i in events:
        if t - busy < sound.ONE_SHOT_GAP:
            continue
        busy = t
        _, item, gains = near[i]
        a = ra.read48(rng.choice(takes_of(item["sound"]))).mean(axis=1)
        start = int(t * RATE)
        a = a[: n - start]
        out["one-shots"][start : start + len(a)] += a[:, None] * gains
        print(f"  {t:5.1f} s  {item['sound']} ({item['name']})")
    return out


def mix(path: Path, x: float, z: float, seconds: float, under: str) -> None:
    parts = heard(x, z, seconds, under)
    whole = sum(parts.values())
    walk = enemy_walk()
    for name, part in [*parts.items(), ("all of it", whole)]:
        bands = step_band(part.mean(axis=1))
        print(f"{name:10} {ra.loudness(part) if part.any() else -99:6.1f} LUFS, step band median {np.median(bands):6.1f}"
              f", loudest {bands.max():6.1f} dB ({walk - bands.max():.1f} under a step)")
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(path, whole.astype(np.float32), RATE)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    b = commands.add_parser("build")
    b.add_argument("--only", default="", help="comma-separated names")
    commands.add_parser("report")
    m = commands.add_parser("mix")
    m.add_argument("out", type=Path)
    m.add_argument("--at", default="-6,-31")
    m.add_argument("--under", choices=("dry", "open", "metal", "roof"), default="open")
    m.add_argument("--seconds", type=float, default=60.0)
    args = parser.parse_args()
    if args.command == "build":
        build([n for n in args.only.split(",") if n])
    elif args.command == "report":
        report()
    else:
        mix(args.out, *(float(v) for v in args.at.split(",")), args.seconds, args.under)


if __name__ == "__main__":
    main()
