# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "scipy>=1.14", "soundfile>=0.12", "remotezip>=0.12"]
# ///
"""Trims dead air from the sounds, says where each gun's handling is recorded, and
fetches the raw gun recordings for ``build_gun_spaces.py``, which builds the shots.

    uv run tools/build_weapon_audio.py trim

``trim`` removes leading silence from every other sound in godot/assets/audio.

The last rounds of a magazine (``hollow``) come from
``tools/sound_design/low_mag.scd``.

Handling sounds are made by ``tools/build_sfx.py`` (``tools/sfx/handling.py``) and
``tools/sound_design/``. The first reads ``FOLEY`` here, which says where each
gun's magazine, bolt, and pump are in the library's raw master tracks. That
archive is 3.3 GB; both tools read only the tracks they need out of it with HTTP
range requests, check each against a pinned SHA-256, and keep them in ``--cache``
(default ``~/.cache/shooter-weapon-foley``).

Then open the Godot editor (or run ``godot --headless --import``) to import the
new files.
"""

from __future__ import annotations

import argparse
import itertools
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal

ROOT = Path(__file__).resolve().parent.parent
AUDIO = ROOT / "godot" / "assets" / "audio"
WEAPONS = AUDIO / "weapons"
RATE = 48_000

PRE_ROLL = 0.0005
FADE_IN = 0.0005


def read(path: Path) -> np.ndarray:
    """Reads a file as float stereo at RATE."""
    data, rate = sf.read(path, always_2d=True, dtype="float64")
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    if rate != RATE:
        g = np.gcd(rate, RATE)
        data = signal.resample_poly(data, RATE // g, rate // g, axis=0)
    return data


def raised_cosine(n: int) -> np.ndarray:
    return 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, n))


def cut_shot(x: np.ndarray, onset: int, length: float) -> np.ndarray:
    start = max(onset - int(PRE_ROLL * RATE), 0)
    shot = x[start : start + int(length * RATE)].copy()
    fade_in = int(FADE_IN * RATE)
    shot[:fade_in] *= raised_cosine(fade_in)[:, None]
    fade_out = int(0.15 * len(shot))
    shot[-fade_out:] *= raised_cosine(fade_out)[::-1, None]
    return shot


def highpass(x: np.ndarray, hz: float) -> np.ndarray:
    sos = signal.butter(4, hz, "high", fs=RATE, output="sos")
    return signal.sosfilt(sos, x, axis=0)


def find_blasts(x: np.ndarray, min_gap: float) -> list[int]:
    """Returns the onset of each muzzle blast in a recording made down the range.

    There the bullet's crack arrives first, then a quiet gap, then the blast. The
    blast is the loudest point of each event; its onset is the start of the run
    above -18 dB of that peak, which the gap before it breaks.
    """
    mono = np.abs(x).max(axis=1)
    hop = RATE // 2000
    env = mono[: len(mono) // hop * hop].reshape(-1, hop).max(axis=1)
    loud = np.flatnonzero(env > env.max() * 10 ** (-20 / 20))
    gap = int(min_gap * 2000)
    events = [int(loud[0])] + [
        int(j) for i, j in itertools.pairwise(loud) if j - i > gap
    ]
    blasts = []
    for event in events:
        window = env[event : event + 120]  # 60 ms
        peak = int(np.argmax(window))
        start = peak
        while start > 0 and window[start - 1] > window[peak] * 10 ** (-18 / 20):
            start -= 1
        # Refine to the first sample within 24 dB of the peak.
        lo = (event + max(start - 2, 0)) * hop
        span = mono[lo : (event + peak + 1) * hop]
        level = window[peak] * 10 ** (-24 / 20)
        blasts.append(lo + int(np.flatnonzero(span > level)[0]))
    return blasts


def declick(shot: np.ndarray, start: float = 0.3) -> np.ndarray:
    """Tames isolated ticks in the tail: wherever the level above 1.5 kHz jumps
    more than 9 dB over its running median, that band is turned down to it."""
    high = signal.sosfiltfilt(
        signal.butter(2, 1_500.0, "high", fs=RATE, output="sos"), shot, axis=0
    )
    hop = RATE // 500
    n = len(shot) // hop
    frames = np.sqrt((high[: n * hop] ** 2).mean(axis=1).reshape(n, hop).mean(axis=1))
    median = signal.medfilt(frames, 51)
    gain = np.minimum(1.0, median * 10 ** (9 / 20) / np.maximum(frames, 1e-12))
    gain[: int(start * 500)] = 1.0
    # Widen each dip by a frame on both sides so the tick's edges go too.
    gain = np.minimum.reduce([gain, np.roll(gain, 1), np.roll(gain, -1)])
    gain = np.interp(np.arange(len(shot)), np.arange(n) * hop + hop / 2, gain)
    return shot - high + high * gain[:, None]


def collect(
    tracks: dict[str, Path], files: tuple[str, ...], length: float
):
    """Shots from each raw track in turn, interleaved, so the first few takes
    come from different recordings."""
    per_file = []
    for name in files:
        x = read(tracks[name])
        per_file.append(
            [cut_shot(x, onset, length) for onset in find_blasts(x, min_gap=length * 0.6)]
        )
    return [
        s for group in itertools.zip_longest(*per_file) for s in group if s is not None
    ]


def rms(x: np.ndarray, seconds: float) -> float:
    head = x[: int(seconds * RATE)]
    return float(np.sqrt(np.mean(head**2)))


def write(path: Path, data: np.ndarray, *, ogg: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = np.clip(data, -1.0, 1.0)
    if not ogg:
        # PCM keeps the transient intact: Vorbis smears sharp attacks (pre-echo).
        sf.write(path, data, RATE, subtype="PCM_16")
        return
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "in.wav"
        sf.write(wav, data, RATE, subtype="FLOAT")
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                str(wav),
                "-c:a",
                "libvorbis",
                "-q:a",
                "6",
                str(path),
            ],
            check=True,
        )


def distant(x: np.ndarray, cutoff: float) -> np.ndarray:
    """A shot recorded down the range: mono, rumble trimmed, the highs above
    ``cutoff`` taken by the air."""
    mono = x.mean(axis=1)
    mono = signal.sosfilt(signal.butter(2, 45.0, "high", fs=RATE, output="sos"), mono)
    mono = signal.sosfilt(signal.butter(2, cutoff, "low", fs=RATE, output="sos"), mono)
    fade = int(0.15 * len(mono))
    mono[-fade:] *= raised_cosine(fade)[::-1]
    return mono[:, None]


# Raw tracks made in front of the shooter, at middling and long range. The library
# has no middling ones of the SKS, whose far ones serve both.
DOWN_RANGE = {
    "m4": {"mid": ("D_23", "D_24"), "far": ("D_25", "D_26")},
    "br3": {"mid": ("U_16", "U_18"), "far": ("U_16", "U_18")},
    "ak47": {"mid": ("C_31", "C_37"), "far": ("C_17", "C_23", "C_24")},
    "lsw6": {"mid": ("M_24", "M_26"), "far": ("M_23", "M_25")},
    "pdw9": {"mid": ("G_14", "G_20"), "far": ("G_13", "G_19")},
    "m1911": {"mid": ("A_33", "A_34"), "far": ("A_39", "A_40")},
    "m870": {"mid": ("O_14", "O_16"), "far": ("O_15", "O_17")},
    "m40": {"mid": ("W_22", "W_24"), "far": ("W_23", "W_25", "B_21", "B_22")},
}


def distant_recordings(cache: Path, gun: str) -> dict[str, list[np.ndarray]]:
    """Real recordings of ``gun`` from down the range, cut at the blast (the
    bullet's crack, which reaches a microphone there first, is the near-miss
    system's job)."""
    out = {}
    for kind, cutoff in (("mid", 7_000.0), ("far", 3_200.0)):
        files = DOWN_RANGE[gun][kind]
        found = collect(fetch_raw(cache, set(files)), files, 2.0)
        if not found:
            sys.exit(f"{gun}: no {kind} shots found")
        out[kind] = [distant(x, cutoff) for x in found[:5]]
    return out


# Sounds whose quiet lead-in is room noise rather than part of the sound.
TRIM_THRESHOLD_DB = {"dry_fire.ogg": -30.0}


def trim(paths: list[Path], keep: float = 0.001) -> None:
    """Cuts leading silence longer than ``keep`` and re-encodes."""
    for path in paths:
        data, rate = sf.read(path, always_2d=True, dtype="float64")
        level = np.abs(data).max(axis=1)
        threshold_db = TRIM_THRESHOLD_DB.get(path.name, -45.0)
        above = np.flatnonzero(level > level.max() * 10 ** (threshold_db / 20))
        lead = above[0] / rate
        if lead <= keep * 2:
            continue
        start = above[0] - int(keep * rate)
        cut = data[start:].copy()
        fade = int(keep * rate)
        cut[:fade] *= raised_cosine(fade)[:, None]
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "in.wav"
            sf.write(wav, cut, rate, subtype="FLOAT")
            codec = (
                ["-c:a", "libvorbis", "-q:a", "6"]
                if path.suffix == ".ogg"
                else ["-c:a", "pcm_s16le"]
            )
            out = Path(tmp) / f"out{path.suffix}"
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(wav), *codec, str(out)],
                check=True,
            )
            shutil.move(out, path)
        print(f"{path.relative_to(ROOT)}: trimmed {lead * 1000:.1f} ms")


# --- Recorded handling foley -------------------------------------------------------

RAW_URL = (
    "https://archive.org/download/the-free-firearm-sound-effects-library-by-still-north-media/"
    "Raw%20Master%20Tracks.zip"
)
# The tracks the foley uses, pinned. Names are the library's ("D_5" is the
# AR-15's "detach loaded mag"; see its Master Sheet.xlsx).
RAW_SHA256 = {
    "D_23": "e225dd40d167c060f8c4ac179edacf8b378ba927f47ee9bda8945d49d9a098ef",
    "D_24": "90d1281cb35c68b0e51b149c661a901a985078d5c0916a1152fe1ef4bc160393",
    "D_25": "baddab3d3cbcbbbd732e17c3bf4064149dac8d2a19d5041d410f970f7c6ef583",
    "D_26": "5cb886ae2d39f37d0e56a03bd675976ce71dd2401853e80133d83572ad1e64d8",
    "D_27": "fd73be68139b8bcd27a31539e639cc6047996d9103747fe1f8b57ca988eaa079",
    "D_29": "80d222c919c9e749cb436b8c8562696d0a6b756fdd7fc5d8590adec62495095a",
    "D_31": "448000e06cee112cc726a11c74ad4a61dbcdf07ca7cba6d3934ecc03c105d3f4",
    "D_32": "63e28f9b5144c557c0c288bb84ec1a5a4180fbd4c3d3f36d3cf681822f4229f2",
    "C_17": "325a353108dc987ecc22ed424e40f394d82b53b9680ff8469be0870cd01ffd8a",
    "C_23": "3f4bd0fd77079b510c123ed8cc255bf8ceabd4ad78accc92878dcc6e6ec6bf10",
    "C_24": "7f6aa6f422b5591a0396e2bcdfa916a58532ddf33bedec4a4765053fbe409ae5",
    "C_25": "17cf3e4589b344c5dfa15ffd5e8ac4fc5cbd40afc191d1a70d17add384cb99f5",
    "C_26": "2bf393fc3c0a725d5b152be71f0395c0fef1b792f55279a06d129d8f843eeecf",
    "C_28": "da2e211bf619e145e7d9d69ce5c8b4c48b66b8df694657c1945abd87ef2fb89f",
    "C_29": "53a2d3a756df4c22f97900ebd80e189e98d9b6263e5dc926d299695f33350c61",
    "C_31": "dbe9e1f78ba983ea2afdc8e982f895b04b57aafe78ef9f3e8e08f9d59ee8bcf8",
    "C_37": "366ee79c9dc66a468f3400f5b5e59b390cea1155213a66a553f4a0973c505b1b",
    "C_39": "2109bd8c65c35ce43aa1ace88db542b4a739843254fe922d9df255f37417cf18",
    "C_40": "2eb68bf77fcd28208a50b4b030132bbf05d76cec4b4d5b1680ac4b8be2d99ea6",
    "C_42": "a234a8817d6632f423ba1d31083746b8eba2e31c684c9a7e6b3deb5a2b86c5d8",
    "C_45": "d893f9d5d16727b5ad672bffa045eec109b7d3df14da2cac8b5aa25e55659dc2",
    "C_48": "5b52d310ea270d19cb970e73d0e2147f46e9986ae8050436478bfdcb577234df",
    "U_12": "68b6b884fccaf3399fc2450a8547cc05becf03f144a191611793609190384875",
    "U_13": "cb08e05b97493e16d8ba95bb9c5ab7cbc8d3a1c70d61db63325ed8deb992e091",
    "U_14": "529ea6776bd2c69cd522a875aaf66c84532a5f97bd8fbf289ba166dbba7e6abf",
    "U_15": "cf8b8aa7db6c9238e3b549f07afbd6eb6a6dc2c9da237fe17181ba02f3a736f9",
    "U_16": "6311873faa78dc848c3c3969f71031c46a0588549e29e1dba5c8ec21ab7a63a2",
    "U_18": "2f85ed40c54c95634cc93d3e73fcd26e27979bfa4ffe0714d4448ac6105ea092",
    "M_19": "f5cd0521f2fc7bc7c564e19200d6501f96f6e846f6ad82aeccdd79a38efe1906",
    "M_20": "5a270e6e2703b7c519f59b929a358ebbf05f57bf1d0dc3bdfc12ae6a2fedd353",
    "M_21": "4c793971e03ce2e149df8cb135e19c7f0f43550f5d549fd80709b2979da9bd90",
    "M_22": "8cac126efb0815059a6fac184ddbea45c366102eef5eaee4d0a3efbe743f8e8c",
    "M_23": "cd059ad7c0214d1980979937479d725f0f0a66e9c93f3f7fc4cf43ca89435b50",
    "M_24": "dfa7c0e0f0e48d300402a4a91403b52c3dc4fdd5d3b3f3eaa0b33f02195dec2c",
    "M_25": "d7945f8117299a676f9c5ad92b27c2ae4de9acfc4761d27359a6a816c46291d0",
    "M_26": "97307b8c5250eff9708070099dd4bb872cd70906439625332909c4807af31391",
    "G_13": "1da1df8f99e8146b37ebe4920cb401bb10535539d582e24e1e5ce38577d47be9",
    "G_14": "cf27f7ba4e7b1378d498c4e2e28891a5135665d890958b399cba2fec430d3399",
    "G_19": "aa83a168a6a22781f14d0aa284609ae10930917ede6f044986975ce9def8459c",
    "G_20": "e4c1915ef88232469afcbf8dbbdc385aebcb2512a7556a033541c393a64acf41",
    "G_25": "85155c72ba34ad287e69cb6e4be0952da1b510e9d9468eba2208aa5c37a64803",
    "G_26": "26d9e685cde2dadcb8f1f81842fc827811a52d3a12396071134ea3749e3ee54e",
    "G_27": "d5e35a7b8f2a3ec27300c81e04cb7a8ffb1fc2b2e52bc918e320fd3a76e507dd",
    "G_31": "bf00453e3f3c9e70cac67a01b6817ed142082e1354895cb3b9f0857f8b3533cd",
    "G_32": "6ec28e20391f0201bb87b7d1054e30fe4c913e5ff92c270e7e7d09257f99595f",
    "G_33": "351e84f1f87929eeb23aa08166e77b9f4135b7424f91b220298f5b39cd22029a",
    "A_33": "16b45845ae5808b9e5b79467a887fe97ce01d3b0afa8d845f863ef8aec8cc706",
    "A_34": "7db3651d9424d7cc8f110b59f1d270debf731db26c06264cf2cf35061bbcc285",
    "A_35": "94b3d496d4d4c7b21eace26b67e22082998962ce669be9a156784fcde9ebf74e",
    "A_36": "94120f8e5d99b46f6424d3cd059f1de63449271921e557dec6fef9586163b76d",
    "A_39": "151656e4d4ff8c403f9b175a91e26ce00efee5a5f5f84054dd9ebc0bc59f2bf1",
    "A_40": "fe1484e5202371deb91785b96d2edc1f2ddd7243bc66a1d71dd10f8c6eaa2a11",
    "A_41": "2a35d1c24f25f54d70cbd328d63b5c82ed93eef31d8265b37a83ba50d23a2ea1",
    "A_42": "ee25a5bf6734b329b48a04e8039b01f3f36a12baeb6f680850e823d4082ce038",
    "O_14": "f2f1617c8335ae9ae0d307354b569ef348b8722efcd930ecbae7e94d0b3c8e69",
    "O_15": "001437328cb7a55b2c6676941fff82dba772340f981f6e6483d91d445b384580",
    "O_16": "f68d77a4233752b54c57d0db576b4047ecefda6f0b5716358e2de599335b5559",
    "O_17": "05cb5374600dae880f2731599a34af08f01f7442bb58a29a56c345abd2ce647e",
    "O_18": "f583a6efcabcbbe0b09229378544807f5ab39516479f20f7e7fe9955bd05f84b",
    "O_19": "1d86b0ffffbc7cb58875c078f089f81799be0cd0a1d3aa828138fef717096810",
    "O_20": "2416f40e7f4e67bb8bbb4e84ec620831b800165aa03a801873ceee83181c824c",
    "O_21": "92088ad40a7f3d5ba064163aca3c5d407f3a34c7e5fb4599bb59450d93865f9a",
    "H_18": "b16848c9bb072d0a23d6aba93bde2c126f903a8797f891f1bcda7d3ec5eb1d12",
    "H_19": "8716f6785d317427b2dc145886cfb9c2c1a4e0c02ed10f605f6b6bd9d539360a",
    "H_20": "f990f2a9d74aef7f9d4c571484d36fb5e12e825486d4e020af1da2ed27ac7338",
    "H_21": "3ec9ba08553b74f040b2f6b62a609bb722c03a1e5368527b06a5512fbcbe3be8",
    "W_22": "a4e96f6ab5daf1171d5ea8527855f31a88691bb8bd1c841b80b792d3f2ae5a49",
    "W_23": "0eb2b6bacd2ea73a8935f4dbe849d4b8ebbf40f70551a6141665925b112a91a7",
    "W_24": "edc39c78d5e86d835f86a68da808c0a3692c2e306570244f1b31015fb747aea7",
    "W_25": "945b3770c591bddf24bbd0fcb0a3af4b38f4f11ce3e5b6bfd341a70a3764ee81",
    "W_26": "1fec0eb42af2e495c8eb93bb1bfb9c1efef38d68bc3f5ce2f3063cde27deee5a",
    "W_27": "dfaa2adf6e6b70dbcc72d24480fd39e4635252d298400ed3b804a1e3bb84a9f6",
    "W_28": "8657f22dce4dc3068b4112239e75786ab5da3604301abfe859b6aae9896b2a50",
    "W_29": "053dd28a06668f9e6be0b4cfd4dfa607fd2c4f2243242aebe8e186bd083c307f",
    "B_17": "0f3faad1f0ab5933a79e0e3446678161259c04126e6a9c6e2c3c3f8813ead435",
    "B_18": "8d464d2d5aaac11f840579a17d5607410a5c8812733f53354a08dd798914b208",
    "B_21": "b1179b313d7de5c3d2965d7510d4e8ab2abadd940ef84bdaf472c3bc65f09a04",
    "B_22": "c2d27ce2e67e0c6bfaaad7fc0702fe90e25e798038fbf2f5c001648bb2353ee6",
    "B_23": "b5dd7005c24fb47b2f27d9f44d5370b6db1146c136d045d6fc45694086daf051",
    "B_24": "724247816283342661d9a8bdc8bbc06183ec319e3675ad5e43a5a76c8d75ddda",
    "T_28": "85608666643dca2c557959aabbadc633c7fba642ee199fbba29b3707df7f36eb",
    "T_29": "060e36321b1ef90fd2a57d4f43405834d7276defa8fd7dea00c2b491e47a1fb0",
    "T_30": "9228e5d7e4ac3cddc59a060ca5eb13b1818db1ad4cf02892451469b02d1306ec",
    "T_31": "a1067ae109854bd0f2aeb28521f5d5ed5e1b4f9d42f8dbdc0d0b186c09e82e7c",
    "X_42": "ccf634db090f48c05d3950c08c700cc684ce81d265fa3d10dc36e23274a741ea",
    "X_43": "6730f4c38d9a93bd5b98414cf691203a12ba3cd48dc164be8aca66c325c5e4c5",
    "X_44": "2c429a54b0e7cb7b0f06473577152bdf7ea953f62b9a6a24c607e500a80314ce",
    "X_45": "f706952331cfaa3a7fb950aa558ab3b1de4c6f53a174ba03fb49ddffeaad7a08",
    "A_2": "c7cd68b66f6c6505a802b0329f7c4450f766738166da873b0c39301b5011311a",
    "A_3": "5ebf1cda0505b028eb476abba459abb89001410e8a840e769f0218494c6951d9",
    "A_4": "ca37fc9d4d3287f04c54d78494e91b6152a7f699905a8ad258c6041f6d86e805",
    "A_5": "fedb6a77f9a8498e3fe2700520d19e63c6d370a4a413469d93584937d140586e",
    "A_11": "0f6b0416ec21d451d3c7d7fd9e34880d7e01a6ee2c3bbf7eadbb47d9a4543fb9",
    "A_15": "ce489e1d1498c305af735944f7ec81fdd7c1f9f4c53de7d32c0dc0add9297521",
    "A_16": "2d035ebdd1168a81fec45ec49dac8061d2111a97677a1424b17650207d0a3e50",
    "A_17": "f8efeaa34db613c101e8f9c45b3c5532900bd71b6fd9b960906f90dd935535cd",
    "C_3": "5932801193bc7973fd0ff647f12557e3543c1debee1639a266b99275db92c859",
    "C_7": "8220013b137bdc58559d4612f67159bc562776408dceb995b63b1b1f973a182e",
    "C_10": "13657ef36e69f13bf405fc42a92ff9a5e5c08333c5dca51e2ad56b45d351d988",
    "C_11": "c40234bd04873c6d9d35293ed5d447f0aef63d6f55dc63905e9633bb83d8ec10",
    "C_12": "6c5956e5adb3f5f244b977d570d502541dd2aa24a2473ad596b139a8446b70f3",
    "C_13": "f9382d1b612e28b339a34da9d394f87e1ba8eb2b9bc2edd90664e907e12fc1bc",
    "C_14": "c749e112212b1fca4ecc35ff2d632c562909ab361a92de46984cdf6e0ce4a2f2",
    "D_2": "bcb27aee224d9411850d13e2272068fc8ac0de61139cd8853d02ba52b9976098",
    "D_3": "c2fbf179ce53996c853faaa5057a40a8850c3d8ab699d855512f5b03deb26b54",
    "D_4": "9e45a5131b9e40a35e4e91fcd2f87bfabe36740a5cf6c53170149ce9774d517c",
    "D_5": "62a5e9f9ab2a24593e11971cee001570ad35a3c6d5564b685efebf619e240734",
    "D_9": "033136bf37d3d5927fe41124a503472b7ac9ec2e73d10f6e18d7c9b335e1a5e9",
    "D_10": "4c670afe1df9c1515228d18952d0716a89dd69d46c7ae666448c2aab8830361f",
    "D_11": "f2adb3893620768cf7210c569293bb14ec71a31a3903f7a6459fbbb9faf5233c",
    "D_13": "3b004930080fd0a5b7869a6d2b15d41dccedc6b5061d78a0c175b692dbf62882",
    "D_14": "ba74449533da8672c57ef5166e682fdc87e049f12293683290112e3c5c8ed8b4",
    "D_15": "10b9aa2fb828c700dd864068ad75a587ae6d330d50ec726c65f8cc2002c5c21f",
    "D_16": "30b2dbe251166e05a1dad44afb03a93fb1e3607e1a46ba17ba71114a1f11f166",
    "D_19": "7b5d15953abab1cebd729fbc16f3cd053c173326ff04f02875e259975d3721e1",
    "D_20": "6f569716de8e616f1381f6a95ff58616fb0539eefbf3b85eae58bd04a6164ff9",
    "G_2": "04a4c4d9c84cc2bad87d53a7e6059aa55f1859bac827f92690de9eed90aa6ab6",
    "G_3": "6f0aac659c3c61760966f6e0fdbd7fd7cc07afa2433f5042c23b0eb2674acc41",
    "G_8": "12a1583d5c7e24bfe25f94c03306112f25d3935114f8a95d3f1c51d4a09b1983",
    "G_9": "eab6e91d75a17500c8a6c7bb7d3514efbb084e29034048b6034008969392973b",
    "G_10": "654fa0216dbb485b10cdc1efd53062a3f37643be44fd800dcf43eb66b4994fac",
    "H_0": "0e34635cbacf06cc4bcb272d41cfc7312dad630dfc913663339c506aeb4f5419",
    "H_1": "a7016bd7cdae1c5e28e4bebaaf2a4f312761aef31de73b6a3b4995b17cdbcc39",
    "H_4": "50165ecb5876fcd3647d4963ad4d7abd38ab862ae7059b5f86525ef531c244c1",
    "H_5": "c671dfcb97fb8806029c4dfba74967b885717dcdd277031469c137ff36e63539",
    "H_7": "a0766febdbb3158531f1f7f19216d449609f2a5cf6d35b8b9324f68b47264c8d",
    "K_0": "48788ea1864fc1ad1e04ba136505a2ce6f6d8d3ced181d63c593969e727b10bf",
    "K_1": "25154cd61afe9937db4c994d341849e7c06760a906eb0ead72a2c8b8bb28dbd2",
    "K_4": "55d6756dfc3aa17c30a20eab57d1d88fe74f01d0737864214c7aa11bb83e488d",
    "K_5": "8cf87a884a272a6725e8cdc69765c119749c9e9fe55cc5094d30ae2b6ed546a7",
    "K_13": "aba1522a68bc52311198b2fb0504e30dfa765f8922069711d769fb5f51a923d2",
    "M_2": "0d966c11d74084e1c86bdd4fb42ee7a1963b47d14c8e40602027683ed5f04ae6",
    "M_3": "4b9f4c6494d6297e294de52059d44be1a1a664e378b2304ca8f7741ea0e4bb07",
    "M_4": "cbfd642c9f45a0c5f527d3e9024e315372283e681114e948c55845b2a84c6ce0",
    "M_5": "e80f95b8f61cf1ae3d131e32807babd6052acd2a191d05973645f2f87fd34f22",
    "M_6": "e07bf482c60ba4e6b19034252109c363b8a6da68f3f27fab7fd6fc92738b5dfd",
    "M_7": "19b461b5ff7b6fe1101b9ec938efbbc0928de84bb810707b68e798910cac8eb7",
    "N_4": "fc96890f5417df670ebbcd0130d3a2b3bd340ed301a07bb2e463e667c80f2226",
    "N_5": "78bcc5bd16e6601746a119810583ab6d4aa4be6ebcc738bb7545a76fea01696f",
    "N_6": "a83f34871874fb68baab0a6519fdb6f4041b4f60c431753e34663053399b9c18",
    "N_7": "1dd752adc78552732a70d0457e7331956b75bf4cad903bf794533e7aac885900",
    "N_8": "f83aff424a5cf98d072df034bfea362aff4693fe857c667d9137d176118292c4",
    "N_9": "2f22d25e3b518ce6ed2566f0a64f85178fce86b2c41770d58a87085c5c09694b",
    "N_10": "1ace8231d72defc091dd2aa0ab4e75d3c0ef74d979e8d00e5fd3e6015b217bf3",
    "N_11": "11483baf447a16b2490e131b0f469b04d09673005e5ced9ddc96b94f8cf6ad0a",
    "N_13": "8670b57c903d41c53ff3d96808ba0b19aa14d3a871c252bc3fc08476f300376e",
    "N_14": "a9127ad355ec06776424c4e01758163a87ea0a6a5397c53eda9edb642b8c8e8a",
    "O_0": "667c1543384d71ca1da96525307424d4bffdb735d6d0a34b36605eb1cbf120f8",
    "O_1": "b7b9aadf0dcf7c22a90627fcf2e8152cd25990d9e8dc79219b4d3eb89ba5a043",
    "O_2": "f8a13b6da4d2e0eeeb2d2c0f22557a21686601db8e12e34d5a99928fc34efbd1",
    "O_4": "a6c88bdc8ceca31e673533fad093001acbaca753dcbbb3f3186b22590a073621",
    "O_5": "51c1a930f80b4887936dc3b37e9b5c4f66018ec8d2e36db4d7d3a8186bbfb81e",
    "O_6": "99f8498b877fbf15d70f9b28abd8e651c47f4088e9d0172ed2a51ab2770b573a",
    "O_7": "0325a998b3662cb4174f78ebaea666c5d487d5cfbfa5a65a0a262fb07070a5f6",
    "O_8": "a1e631d720bc13f3487036c77dbb2ea25a2485ceadf8c517fd46d0dd5ccd9b49",
    "O_13": "fcf941e422648c3e79234eb7bfdc0c3d0c6bcd2179f316731e2f59ece602df8c",
    "P_0": "fb02d60d729d70b3da56727f0541e0b62c69cc25ee0ab88b657ce120a36f2404",
    "P_6": "4c52b8362f8d7a1dba660057429394b0732cc305d338d685e07a84fa4532ea56",
    "P_7": "4b242622a98e67dfa7346ec622abaebe39f4cc885c95361292d079a20b3d3bcc",
    "P_8": "a7847ce4bb40fd95ca070f5adc715cd373f0a67c8c0bcd68e1949b9f8dd36dc8",
    "T_1": "8368fc9dc72777be626bf7950feaf4bc70cd913b42cc58c9411fd0a96129a1da",
    "T_2": "98ca462f1919ce51d4a90e59947749192bee54dc740ec3b33367a9bbaf54007a",
    "T_3": "77df7cf90ba9f7439f221cfa5980e6f0de05e474d4da5f237ac75b455d6ed025",
    "T_4": "dfa8a0110f42ac0b6df1f4692cc92a72aadf2a68e37fbf04d0e9e36df61016cf",
    "T_5": "7c7b84ab952a848de7a2c1461707f8bbd88e7d1796e031bd22d9739e6c1ce8a9",
    "T_6": "f899de24cf2db832422aa52a609a5d98394d7ec2a2ec32b4450b7a4a19c3ceae",
    "U_3": "0bebb8aac48eca00c9c4ae62ed040d54fe2a94fb40bfb35093925b11d20e6be3",
    "U_4": "8172fdf6acdc67a11cd002adcdbbc97ff740941da473ef694a64f7b0e5c367e0",
    "U_5": "559699ef501024d14f603b6d2659be45c8fb470a860876a558a242f512500e08",
    "W_2": "c47740a3c953aafecbf789b9a17b79a1d5d03cb69d0dc886b198c4a6b0823a9d",
    "W_3": "07d8057d699fb8d4c212bff46fea18a54cb2bbbc6a84b6c02cefc7902843086a",
    "W_4": "d729617d95f850ee24fa7bc73c84f2add1ccb7f46727e544c53dc6caf02c5bce",
    "W_5": "49e45e146d8610c02a39ecfe8e38e20cc88f81a02e79c1b72544a7445b4a69b2",
    "W_6": "492f1696b219e28d3252ea298865b03218c37f34e835b45736d6840d1c8b6313",
    "W_7": "92293a0a68fe5674056fa37bd5f5f0e3f4b1122bd7f59216aa826bf545cc87ca",
    "W_9": "f7f942b85647f6762ae464951efaa3e19a30606c4ed259855981dc35f2f50e83",
    "W_10": "2ca89bc1169c372d5f5455f76f9942d8ee70e704bb823fe02e5b681da6e667e2",
    "W_11": "7c15ee89670fdb5574f8de84789875474dc20d953e6f458da16c0d0793852c59",
    "W_12": "1dd59cb8cceab4f2dca6e0d94683c3b9900d6effd020b0d68e7d91d1f110309f",
    "W_13": "8a99e3aa8460c2db6712676448c6777541c2268af6310583f5dc2204efad2f0b",
    "X_2": "2e95e0c128affaab0c1e60c98840937067e08cc7aeba4eb3a429584de42becb2",
    "X_3": "2717b865144964fce84b165f33c91784e872d768932d64215d1908e32dd5faed",
    "X_4": "dff1bc49877c11c4168498221aeb280366c963d56704aac43a5565e8022ab4c2",
    "X_5": "6abd03535fe5e194b605b1cb6833d29b2dbe9475346f44b84a8f6d74c03f23d3",
    "X_11": "ecdd5b1755c56ce4e6aa125e9efb723b61820a892609a2b1e6a90d91698983f3",
    "X_16": "377dd6eb0b89bf36e6aaad290f733c1b328d6f2b8ea884923cb6a6d06dd34875",
    "X_17": "3c9fd371a63044536c594e2b4931faf4b1703de23926cf4e38aacc00842d6540",
    "X_19": "d44a7ba58ac09b112b89bfb9faa672ab02a1cac2b37323ee0dcd944bfdfa262a",
    "A_37": "d9a0b8903fca98451be2b3644eb48694b8ecc580541f9576fe2ac991de2f29ac",
    "A_38": "0c6e7b78f3ddc8b710faad20216eec1660ed985856ea9b65b715443c5362fb42",
    "D_28": "29e1378974d863b138dc40a1a96ad10d220d82b5a482ee3228f0ad113c96de88",
    "D_30": "dd82f33979faa4bcdf0a5c8fd6a116be0fe99e2382e3e5cdda3088f5239a8d05",
    "E_20": "b251c2d239ae8801aa7b593604a416de145a26aef23a9a0a00fd47c47c2edebd",
    "E_22": "d00b77e51f3aa0cfac0b0683ab9ada155799353d86622d16ed16f7ca6862ba86",
    "E_25": "028590f5746981e4d1795c52b2c181abbf7574d9f810a1d3d550f58063465da6",
    "I_19": "9238e37a4fbf65ef3b27fd8d643b87a9269399e5376b8db62660fd90b74bdb96",
    "I_20": "e13b5cbc983f1ac7f327eea2baf2b3b099006ea7e2c128075dba47e9b49aad49",
    "I_21": "5715f9ee8f0729076f759828e6e8d9cb86cbd9ded43acb2be06effc618d67841",
    "I_22": "8087d0e9b4a4903128f5c6ae5ba1b618110456943e1e11e3c1f7f96b93b7f600",
    "K_19": "744887e3447ad4f0aa06cc0fe1daaf5d447f2025d223c1d88d6609b4d8dd542c",
    "K_20": "8ada6e8e477ab5cea0934c5a398064d456619d3c1808b549a6e56904c7316682",
    "K_22": "ef417da6a66c11e22f2cce4b17b9e1664e3dc251d2dec03d9aa12ae9dec7e80c",
    "P_24": "75a88da3a0ba0043fa0cc698b19a2f331ad156f3ebca52b93fc7a1d9b0ba8a8f",
    "P_25": "c64767aaa7e01b8a1f94e0f19524d88fd416b25972d87a2d60ae5f86c50a6466",
    "P_30": "c4d0d1e1ecd825a78baff59eff1326acfd4dd4910fde0bdee60b6ecccee225a1",
    "P_31": "a675096d2feb0c4def279fe6b09e9b9d579a83edb92ad0eeb4cd74fc4940640c",
    "P_32": "dde61f953d98dc6bbe22a999a20f47a285306286c1f3ef7d89067c0708908fef",
    "P_33": "b10dcce12ee8888319da7f445087c22c1f60079a545dd51f69aa8d12e3de239c",
    "X_38": "175029b8bce507c67ee2d1f9a2ffd0bbd1316e3069e4cc884b7cb785ce525ddd",
    "X_39": "5d13e71a119f9836d3f2492d36653eb3b555130c239f65a5e25acb911b0e0c0b",
    "X_40": "1c02cae1c59ac08778f302cbea90388a86e3457ff11cff03b4fbef79ba8dc8ef",
    "X_41": "87eb45c115c50483cf4eebe431ddd6317955f5c2df630a6d926614d2e71049ca",
    "A_6": "dfc7d4169c74992f1c66ed959d1d574585caa23aea58977c688e04f1489449be",
    "A_9": "a858093234c8b105ec6504d1ed3c286a14a91fcf0ab285ac1967a504ff22ad14",
    "A_10": "a93451ad0d347bbfaf7f87243bd025fbed45048c85450ca7aaa7f2758014c87b",
    "A_12": "189a8042af0ca57b04fc2527082e7cdc75ff48c7a298158509035ecc1e3cf66a",
    "A_13": "557c8c806a27d37243e173920eb0634a6e4b877663e2b169e5beddfa3bf17ea3",
    "C_0": "55fb54357909093dd0909d8a068c58ac0b31c3e0d9e2c0efa6095d1ba77485f3",
    "C_1": "0d0bfc9ffd62167a0054dfea97a2f26b13800e49be547f5d286293d21dc736b4",
    "D_6": "ddb028de23a6f1cbb5ffbf560b3f8bd6c2f50925797b9226bc8c26c2cae17119",
    "D_7": "465c32075d4e030e872e84060b9d9d2ef848fe1b605f50f5d7ea7099eca1892c",
    "D_12": "ced068bd4f547ad6806904b1b241a9fc5bbadc5454dadc766848488ba8c9e7bb",
    "P_1": "164ea01dab9aa7d3ee6a7612bd9a2efc460a250e5b3ffcf5944cee0a24fceacb",
    "T_15": "7a3fca3907d44dc76b57cfa69b0670afe04411557860ebb022a59db5618706fc",
    "U_1": "7fea911e1a7d5e43b2b7a3bc5e50815b03163ce630dcaaa8c0168dcedc567699",
    "U_2": "61594936ccfeb9b08ad040d560b80a2661f96d1f971415bf6612a331d91a2130",
    "X_6": "2ece1d0ed205a5323913f66bc7b0da110f345c0e8bcf5a62e008483b006291bb",
    "X_9": "9cd0acb2a93bb0630687d2fd4c93af7f2a435c68928af09208c094f9581ddfae",
    "X_10": "6786ea5e2780f01db89a8cffba592eeaeab21f09af73f25d4e6998ecfe4b921e",
    "X_12": "840f8402cdae4f66eb4af1adf62ee251f01ebf62278d979eb03048554874640f",
    "X_15": "8ca9bd122d5e5fd5ca85bedfc9b8837262b6ba73826e3898129e5d32a74a2021",
    "X_29": "072754fdc1ead5ffb0f842b4f01eedcd0556842f195aab8963d544b6377fb69a",
}

FOLEY_RATE = 48_000


@dataclass(frozen=True)
class Src:
    """Takes cut from one raw track: every event in it (or those listed in
    ``pick``, 0-based), resampled by ``pitch`` (above 1 is higher and
    shorter), with ``high_db`` of high shelf above 3 kHz for a weapon's own
    colour."""

    track: str
    pitch: float = 1.0
    pick: tuple[int, ...] | None = None
    high_db: float = 0.0


def srcs(*tracks: str, pitch: float = 1.0, high_db: float = 0.0) -> tuple[Src, ...]:
    return tuple(Src(t, pitch, None, high_db) for t in tracks)


# Longest a take of each event may run, in seconds.
FOLEY_LENGTH = {
    "mag_out": 0.8,
    "mag_in": 0.7,
    "bolt_release": 0.45,
    "charge": 0.9,
    "shell_in": 0.6,
    "pump_back": 0.6,
    "pump_forward": 0.6,
    "bolt_up": 0.45,
    "bolt_back": 0.55,
    "bolt_forward": 0.55,
    "bolt_down": 0.45,
    "dry": 0.35,
}

# Where each take's loudest hit sits, in seconds from its start (the
# magazine seating, the bolt slamming home). The game starts the sound that
# long before the moment the animation makes contact, so the hit lands on it
# (`weapon_foley::lead` in the game reads the same table).
FOLEY_ALIGN = {
    "mag_out": 0.06,
    "mag_in": 0.14,
    "bolt_release": 0.02,
    "charge": 0.22,
    "shell_in": 0.12,
    "pump_back": 0.08,
    "pump_forward": 0.08,
    "bolt_up": 0.05,
    "bolt_back": 0.08,
    "bolt_forward": 0.08,
    "bolt_down": 0.04,
    "dry": 0.005,
}

# Each weapon's handling, from the recordings closest to it. Where the library
# has no such gun, the nearest action stands in, pitched and coloured so no
# two weapons share a voice.
FOLEY: dict[str, dict[str, tuple[Src, ...]]] = {
    "m4": {  # AR-15
        "mag_out": srcs("D_5", "D_3"),
        "mag_in": srcs("D_4", "D_2"),
        "bolt_release": srcs("D_13", "D_11"),
        "charge": srcs("D_14", "D_15"),
        "dry": srcs("D_16"),
    },
    "br3": {  # a heavier box-magazine rifle: Tikka magazine, SKS action
        "mag_out": srcs("W_5", "W_3", pitch=0.96),
        "mag_in": srcs("W_4", "W_2", pitch=0.96),
        "bolt_release": srcs("U_4", "D_13", pitch=0.94, high_db=-2.0),
        "charge": srcs("U_5", "U_3"),
        "dry": srcs("D_16", pitch=0.94),
    },
    "ak47": {
        "mag_out": (*srcs("C_11"), *srcs("G_9", pitch=0.86, high_db=-2.0)),
        "mag_in": (*srcs("C_10"), *srcs("G_8", pitch=0.86, high_db=-2.0)),
        "charge": srcs("C_14", "C_12"),
        "bolt_release": srcs("C_13"),
        "dry": srcs("C_7"),
    },
    "lsw6": {  # belt-box LMG: drum and heavy box magazines, slow heavy bolt
        "mag_out": srcs("N_11", "P_7", pitch=0.9),
        "mag_in": srcs("P_6", "N_10", pitch=0.9),
        "charge": srcs("P_8", "P_0", pitch=0.92),
        "bolt_release": srcs("C_13", pitch=0.86, high_db=-3.0),
        "dry": srcs("C_7", pitch=0.88),
    },
    "pdw9": {  # 9 mm SMG: Carl Gustav M45
        "mag_out": srcs("G_9", "X_5", pitch=1.04),
        "mag_in": srcs("G_8", "X_4", pitch=1.04),
        "charge": srcs("G_10", "G_2"),
        "bolt_release": srcs("D_11", pitch=1.12, high_db=2.0),
        "dry": srcs("G_3"),
    },
    "m1911": {
        "mag_out": srcs("A_5", "A_3"),
        "mag_in": srcs("A_4", "A_2"),
        "bolt_release": srcs("A_11", "A_16", "A_15"),
        "charge": srcs("A_17", "X_17"),
        "dry": srcs("X_19"),
    },
    "m870": {  # pump: Benelli Nova, Charles Daly, Winchester Model 12
        "pump_back": srcs("O_4", "O_0", "H_4", "K_0"),
        "pump_forward": srcs("O_5", "O_1", "H_5", "K_1"),
        "shell_in": srcs("O_7", "K_13", "H_7"),
        "dry": srcs("O_8"),
    },
    "m40": {  # bolt action: Tikka T3, Savage 10, Mosin
        "bolt_up": srcs("W_6", "T_1", "M_2"),
        "bolt_back": srcs("W_9", "T_3", "W_7", "M_4"),
        "bolt_forward": srcs("W_12", "T_5", "W_11", "M_6"),
        "bolt_down": srcs("T_6", "M_7"),
        "mag_out": srcs("W_5", "W_3"),
        "mag_in": srcs("W_4", "W_2"),
        "dry": srcs("W_13"),
    },
}


def fetch_raw(cache: Path, names: set[str]) -> dict[str, Path]:
    """The raw tracks in ``names``, downloaded on first use by range requests
    into the 3.3 GB archive, and checked against their pinned hashes."""
    import hashlib

    cache.mkdir(parents=True, exist_ok=True)
    paths = {name: cache / f"{name}.wav" for name in names}
    missing = [n for n, p in paths.items() if not p.exists()]
    if missing:
        from remotezip import RemoteZip

        with RemoteZip(RAW_URL) as archive:
            members = {
                info.filename.rsplit("/", 1)[-1]: info.filename
                for info in archive.infolist()
                if not info.filename.startswith("__MACOSX")
            }
            for name in sorted(missing):
                data = archive.read(members[f"{name}.wav"])
                paths[name].write_bytes(data)
                print(f"fetched {name} ({len(data) / 1e6:.1f} MB)")
    for name, path in paths.items():
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != RAW_SHA256[name]:
            sys.exit(f"{name}: hash mismatch, delete {path} and rebuild")
    return paths


def events(x: np.ndarray, rate: int) -> list[tuple[int, int]]:
    """Start and end samples of each handling sound in a raw track: runs above
    the noise floor (and within 36 dB of the loudest), split by 150 ms of
    quiet. Each starts 4 ms before its first sample within 30 dB of its own
    peak and ends once it has fallen 50 dB below it, or to the noise."""
    mono = np.abs(x).max(axis=1)
    hop = rate // 1000
    env = mono[: len(mono) // hop * hop].reshape(-1, hop).max(axis=1)
    noise = np.percentile(env, 20)
    threshold = max(env.max() * 10 ** (-36 / 20), noise * 10 ** (14 / 20))
    loud = np.flatnonzero(env > threshold)
    runs: list[list[int]] = []
    for i in loud:
        if runs and i - runs[-1][1] <= 150:
            runs[-1][1] = int(i)
        else:
            runs.append([int(i), int(i)])
    found = []
    for a, b in runs:
        peak = env[a : b + 1].max()
        if peak < env.max() * 10 ** (-14 / 20) or b - a < 8:
            continue  # handling noise between takes
        start = a + int(np.flatnonzero(env[a : b + 1] > peak * 10 ** (-30 / 20))[0]) - 4
        floor = max(peak * 10 ** (-50 / 20), noise * 1.6)
        end = b
        while end + 1 < len(env) and env[end + 1] > floor:
            end += 1
        found.append((max(start, 0) * hop, (end + 30) * hop))
    return found


def high_shelf(x: np.ndarray, gain_db: float, hz: float = 3_000.0) -> np.ndarray:
    if gain_db == 0.0:
        return x
    high = signal.sosfilt(
        signal.butter(2, hz, "high", fs=FOLEY_RATE, output="sos"), x, axis=0
    )
    return x + high * (10 ** (gain_db / 20) - 1.0)


def align(take: np.ndarray, at: float) -> np.ndarray:
    """Moves the loudest 2 ms of ``take`` to ``at`` seconds: trims what comes
    before it, or pads with silence."""
    hop = int(0.002 * FOLEY_RATE)
    frames = (
        np.abs(take[: len(take) // hop * hop]).max(axis=1).reshape(-1, hop).max(axis=1)
    )
    peak = int(np.argmax(frames)) * hop
    want = int(at * FOLEY_RATE)
    if peak > want:
        take = take[peak - want :].copy()
        fade = min(int(0.006 * FOLEY_RATE), want)
        if fade > 0:
            take[:fade] *= raised_cosine(fade)[:, None]
        return take
    return np.vstack([np.zeros((want - peak, take.shape[1])), take])


def foley_take(
    raw: np.ndarray, rate: int, span: tuple[int, int], src: Src, event: str
) -> np.ndarray:
    a, b = span
    # Room for the lead-in before the hit, then the event's longest length.
    cut = raw[a : min(b, a + int((FOLEY_LENGTH[event] + 0.4) * rate / src.pitch))]
    # To 48 kHz and the pitch in one resample: fewer samples play higher.
    target = int(len(cut) * FOLEY_RATE / rate / src.pitch)
    take = signal.resample(cut, target, axis=0)
    take = align(take, FOLEY_ALIGN[event])[: int(FOLEY_LENGTH[event] * FOLEY_RATE)]
    take = highpass(take, 60.0)
    take = high_shelf(take, src.high_db)
    fade_in = int(0.002 * FOLEY_RATE)
    take[:fade_in] *= raised_cosine(fade_in)[:, None]
    fade = min(int(0.04 * FOLEY_RATE), len(take) // 3)
    take[-fade:] *= raised_cosine(fade)[::-1, None]
    # Takes of one event match on their loudest 30 ms, so none jumps out.
    hop = int(0.03 * FOLEY_RATE)
    frames = take[: len(take) // hop * hop].reshape(-1, hop, 2)
    loudest = (
        np.sqrt((frames**2).mean(axis=(1, 2))).max() if len(frames) else rms(take, 1)
    )
    take *= 10 ** (-16 / 20) / max(loudest, 1e-9)
    return take * min(1.0, 10 ** (-1 / 20) / np.abs(take).max())


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("trim", help="trim leading silence from every other sound")
    parser.parse_args()
    trim(
        [
            p
            for p in sorted(AUDIO.rglob("*"))
            if p.suffix in {".ogg", ".wav"}
            and p.parent.parent != WEAPONS
            and "foley" not in p.parts
        ]
    )


if __name__ == "__main__":
    main()
