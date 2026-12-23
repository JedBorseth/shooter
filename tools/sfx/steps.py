"""Footsteps by surface, and the kit that moves with them.

Modern Call of Duty's boots land in three parts within 90 ms: the heel's
weight, the surface breaking under the sole, and the toe coming down after.
The surface part is what a player reads (which floor, which way), so it stays
between 1 and 5 kHz, where a headset places sound best; the weight is short,
so ten people sprinting do not turn into rumble.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import step_finder as boots
from sfx.engine import Kit, bands, bell, decay, drive, hit_at, mix, sound, squeeze, tilt, unit

# Combat boots on hard earth: the weight and the sole's slap for every surface.
BOOT = 832849
# Hard soles on tile, for the tap on hard floors.
SOLE = 555868
# Where a step's hit sits: a step is triggered as the foot lands.
HIT = 0.010


@dataclass(frozen=True)
class Floor:
    """One surface: its recordings, and how the parts balance (dB)."""

    sources: tuple[int, ...]
    lufs: float
    heel_db: float
    tap_db: float
    toe_db: float
    # The surface's own band: low and high limits, and a presence lift.
    hp: float = 180.0
    lp: float = 11_000.0
    lift: tuple[float, float] = (2_600.0, 3.0)
    length: float = 0.34
    grit_db: float = -99.0
    oneshot: bool = False
    gap: float = 0.22


FLOORS = {
    # Concrete: dry, hard, a little grit under the sole.
    "concrete": Floor((778473, 778474, 778475, 778476, 778477, 778478, 778479, 778480, 778481, 778482, 778491,
                       778492, 778493, 778494), -20.5, -8.0, -2.0, -8.0, grit_db=-12.0, oneshot=True),
    # Tile: hard and bright, almost no give.
    "tile": Floor((555868, 530588, 813622), -20.5, -10.0, 0.0, -6.0, lift=(3_400.0, 5.0), length=0.3),
    # Planks: a hollow knock and a creak.
    "wood": Floor((533044, 543685, 521589), -20.0, -13.0, 0.0, -7.0, hp=110, lift=(1_900.0, 6.0)),
    "gravel": Floor((556002, 521588), -20.5, -10.0, -12.0, -5.0, lift=(3_200.0, 4.0), length=0.4),
    "dirt": Floor((813621, 543806), -21.0, -7.0, -8.0, -7.0, lift=(2_200.0, 5.0), grit_db=-10.0),
    "grass": Floor((556042, 521587), -21.5, -9.0, -14.0, -5.0, lift=(3_600.0, 7.0), length=0.4),
    # Carpet: the weight and a soft scuff. The quietest floor.
    "carpet": Floor((148466,), -24.0, -8.0, -9.0, -8.0, hp=140, lp=7_000, lift=(1_800.0, 7.0), length=0.28),
    # Steel plate: a boot, then the plate ringing.
    "metal": Floor((777604,), -20.0, -9.0, -1.0, -8.0, hp=160, lift=(2_400.0, 3.0), length=0.42),
}


def feed(kit: Kit, sources: tuple[int, ...]) -> None:
    """Gives the step finder this kit's pinned recordings."""
    for sid in sources:
        boots.RECORDINGS.setdefault(sid, kit.recording(sid).mean(axis=1))


def landed(kit: Kit, floor: Floor, takes: int, seconds: float) -> list[np.ndarray]:
    """Single steps found in the recordings, the cleanest first, cut dry."""
    feed(kit, floor.sources)
    how = boots.Set("", floor.sources, lufs=-20, takes=takes, length=seconds, hp=60,
                    oneshot=floor.oneshot, min_gap=floor.gap, squash_db=0, ratio=1, drive_db=0)
    return [unit(x) for x in boots.build_set(how)]


def step(kit: Kit, floor: Floor, takes: list[np.ndarray], i: int) -> np.ndarray:
    """One footstep: heel, surface, toe."""
    heels = landed(kit, Floor((BOOT,), 0, 0, 0, 0), 8, 0.2)
    soles = landed(kit, Floor((SOLE,), 0, 0, 0, 0), 8, 0.2)
    size = 1 + 0.02 * ((i * 3) % 5 - 2)
    own = bands(takes[i], floor.hp, floor.lp)
    own = bell(own, floor.lift[0], floor.lift[1], 0.7)
    own = squeeze(drive(tilt(own, -4, 5, 350, 2_000), 5), -16, 2.5, attack=0.002)
    heel = unit(decay(drive(bands(heels[i % 8], 75, 420), 6), 0.028, 0.012))
    tap = unit(decay(drive(tilt(bands(soles[(i * 3) % 8], 1_100, 8_000), 0, 5, 200, 3_000), 6), 0.012, 0.014))
    toe = tilt(bands(takes[(i + 3) % len(takes)], 600, floor.lp), 0, 5, 200, 2_000)
    toe = decay(hit_at(unit(toe), 0.004), 0.045, 0.01)
    layers = [
        (0, 0, hit_at(own, HIT)), (0, floor.heel_db, hit_at(heel, HIT)), (0, floor.tap_db, hit_at(tap, HIT)),
        (HIT + 0.062 * size + 0.004 * (i % 3), floor.toe_db, toe),
    ]
    if floor.grit_db > -60:
        a = (0.6 + 0.9 * i) % 6
        grit = kit.cut(511786, a, a + 0.22, hp=1_600, lp=10_000, fade=(0.02, 0.12))
        layers.append((HIT, floor.grit_db, decay(squeeze(grit, -14, 3), 0.08, 0.03)))
    return squeeze(mix(*layers), -14, 2.5, attack=0.0015, release=0.05)


def register(name: str, floor: Floor) -> None:
    def make(kit: Kit) -> list[np.ndarray]:
        takes = landed(kit, floor, 8, floor.length)
        return [step(kit, floor, takes, i) for i in range(8)]

    make.__doc__ = f"A boot on {name}."
    sound(f"footsteps/{name}", floor.lufs, peak=-1.5, longest=floor.length, fade=0.09, timed=True, spread=2)(make)


for _name, _floor in FLOORS.items():
    register(_name, _floor)


# A carabiner's band is all above 8 kHz and hisses at ten a second: the kit is
# a rifle knocking on a vest, lower and drier.
KNOCKS = ((719241, 12.225, 12.335), (719241, 4.135, 4.415), (486075, 8.690, 8.895),
          (725403, 10.035, 10.180), (486075, 6.790, 6.960), (719241, 2.775, 2.985))
SWISHES = ((778513, 0.005, 0.40), (788366, 8.575, 9.000), (778512, 0.005, 0.40),
           (788366, 10.920, 11.330), (778498, 0.0, 0.36), (788366, 9.755, 10.175))


@sound("player/step_gear", -18.0, longest=0.22, fade=0.06, spread=3)
def step_gear(kit: Kit) -> list[np.ndarray]:
    """The rifle and pouches knocking with a sprinting stride."""
    takes = []
    for i, (src, a, b) in enumerate(KNOCKS):
        knock = squeeze(kit.cut(src, a, b, hp=700, lp=9_500, speed=0.95), -16, 3)
        strap = decay(kit.cut(545523, 7.005, 7.160, hp=200, lp=2_000, speed=1.2 + 0.05 * i), 0.03)
        src, a, b = SWISHES[(i + 1) % 6]
        cloth = decay(kit.cut(src, a, a + 0.16, hp=500, lp=6_000, fade=(0.02, 0.06)), 0.06, 0.04)
        takes.append(mix((0, 0, knock), (0.012, -9, strap), (0, -8, cloth)))
    return takes


@sound("player/step_cloth", -20.5, longest=0.32, fade=0.1, spread=3)
def step_cloth(kit: Kit) -> list[np.ndarray]:
    """Trousers and a jacket swinging through a stride."""
    takes = []
    for i, (src, a, b) in enumerate(SWISHES):
        x = tilt(kit.cut(src, a, b, hp=260, lp=8_000, speed=0.94 + 0.02 * i, fade=(0.03, 0.12)), 0, 2)
        takes.append(squeeze(x, -14, 2))
    return takes
