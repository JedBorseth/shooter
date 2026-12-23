"""Rounds arriving: impacts by surface, near misses, ricochets.

A bullet impact in Call of Duty is dense for its size: a snap, a fist of the
material, and a scatter of what it knocked loose, all inside 150 ms, with
enough low end to feel solid. A near miss is a hard crack; one further out is a
short tearing whizz.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from sfx.engine import Kit, bands, decay, drive, hit_at, mix, sound, squeeze, swell, tilt, unit

HIT = 0.008
SNAPS = ((118068, 13.605), (118068, 3.535), (118068, 15.685), (118068, 17.675), (791469, 0.485), (235703, 11.265))

Slice = tuple[int, float, float]


@dataclass(frozen=True)
class Stuff:
    """A material: what is struck, what comes loose, and how it balances."""

    struck: tuple[Slice, ...]
    loose: tuple[Slice, ...]
    lufs: float
    low: float  # how far up the struck part starts (Hz)
    tau: float  # how long it rings (s)
    snap_db: float = -4.0
    loose_db: float = -7.0
    thud_db: float = -6.0
    speed: float = 1.0
    longest: float = 0.4


CHIPS = ((132929, 3.420, 3.680), (132929, 4.910, 5.095), (132929, 3.675, 3.900), (560510, 4.10, 4.35))
SPRAY = ((543706, 15.400, 15.710), (264474, 16.950, 17.220), (264474, 7.250, 7.610), (543706, 13.270, 13.515))
STUFF = {
    "concrete": Stuff(((567701, 16.890, 17.085), (132929, 4.910, 5.095), (567701, 13.860, 13.915), (560510, 0.950, 1.160)),
                      CHIPS, -21.5, 160, 0.04, thud_db=-4),
    "tile": Stuff(((803540, 5.530, 5.960), (383720, 1.235, 1.350), (567701, 1.685, 1.800)),
                  ((803540, 4.525, 5.005), (422240, 7.105, 7.245)), -21.0, 400, 0.05, loose_db=-9, thud_db=-7),
    "metal": Stuff(((675951, 12.905, 13.565), (806649, 23.440, 23.790), (675951, 27.025, 27.40), (806649, 12.450, 12.915)),
                   ((210102, 5.378, 5.50), (556648, 3.730, 3.920)), -18.5, 240, 0.11, loose_db=-13, thud_db=-7, longest=0.5),
    "wood": Stuff(((873248, 1.290, 1.405), (452608, 8.140, 8.330), (873248, 0.620, 0.780), (873248, 7.500, 7.620)),
                  ((873248, 0.620, 0.780), (400654, 2.280, 2.590)), -20.0, 170, 0.035, thud_db=-3),
    "dirt": Stuff(((392008, 21.250, 21.345), (411743, 0.700, 0.805), (543699, 13.900, 14.085)),
                  SPRAY, -21.0, 120, 0.05, snap_db=-8, loose_db=-3, thud_db=-2),
    "grass": Stuff(((411743, 0.700, 0.805), (392008, 21.250, 21.345), (543699, 9.580, 9.680)),
                   ((400640, 20.785, 20.970), (264474, 8.145, 8.585), (556042, 21.260, 21.570)), -22.0, 140, 0.045,
                   snap_db=-9, loose_db=-3, thud_db=-3),
    "gravel": Stuff(((567701, 16.890, 17.085), (543806, 8.250, 8.465), (567701, 1.685, 1.800)),
                    ((543706, 15.400, 15.710), (132929, 3.675, 3.900)), -20.5, 200, 0.045, loose_db=-2, thud_db=-6),
    "carpet": Stuff(((565701, 11.410, 11.640), (333516, 13.230, 13.310), (333516, 2.045, 2.120)),
                    ((575336, 10.500, 10.820), (565701, 19.600, 19.945)), -23.0, 110, 0.035, snap_db=-11, loose_db=-9, thud_db=-2),
    "glass": Stuff(((803540, 1.975, 2.450), (422240, 5.610, 5.825), (803540, 2.815, 3.295)),
                   ((483590, 30.275, 30.955), (803540, 4.525, 5.005), (483590, 21.795, 22.380)), -20.5, 700, 0.12,
                   loose_db=-5, thud_db=-12, longest=0.6),
}


def impact(kit: Kit, stuff: Stuff, i: int) -> np.ndarray:
    """Snap, material, and what came loose."""
    size = stuff.speed * (1 + 0.035 * ((i * 3) % 8 - 3.5))
    src, a, b = stuff.struck[i % len(stuff.struck)]
    hit = hit_at(kit.cut(src, a, b + 0.03, hp=stuff.low, lp=9_000, speed=0.92 * size), HIT)
    hit = decay(drive(tilt(hit, 0, 3), 10), stuff.tau, HIT + 0.004)
    src, at = SNAPS[i % len(SNAPS)]
    snap = decay(drive(hit_at(kit.cut(src, at, at + 0.07, hp=1_300, lp=11_000, speed=0.9 * size), 0.003), 10), 0.006, 0.005)
    src, a, b = ((832849, 12.585, 12.68), (565701, 11.410, 11.55), (392008, 21.250, 21.345), (832849, 10.675, 10.77))[i % 4]
    thud = decay(drive(hit_at(kit.cut(src, a, b, hp=80, lp=650, speed=1.1 * size), HIT), 8), 0.022, HIT)
    src, a, b = stuff.loose[(i + i // 4) % len(stuff.loose)]
    loose = kit.cut(src, a, b, hp=max(stuff.low * 2, 600), lp=12_000, speed=1.05 * size, fade=(0.004, 0.1))
    loose = decay(squeeze(loose, -14, 2.5), 0.09, 0.03)
    return squeeze(mix((0, 0, hit), (HIT - 0.003, stuff.snap_db, snap), (0, stuff.thud_db, thud),
                       (0.022, stuff.loose_db, loose)), -12, 2.5, attack=0.0015)


def register(name: str, stuff: Stuff) -> None:
    def make(kit: Kit) -> list[np.ndarray]:
        return [impact(kit, stuff, i) for i in range(8)]

    make.__doc__ = f"A round into {name}."
    sound(f"impacts/{name}", stuff.lufs, peak=-0.8, longest=stuff.longest, fade=0.12, spread=2.5)(make)


for _name, _stuff in STUFF.items():
    register(_name, _stuff)


@sound("bullets/crack", -20.5, peak=-1.0, longest=0.16, fade=0.06, wav=True, spread=2.5)
def crack(kit: Kit) -> list[np.ndarray]:
    """A round just past your head: the shock wave's snap, twice as it passes."""
    takes = []
    real = ((730351, 6.745), (855248, 0.0), (523403, 0.0), (730351, 1.43))
    for i in range(8):
        src, at = real[i % 4]
        size = 1 + 0.03 * ((i * 5) % 8 - 3.5)
        whole = kit.recording(src)
        end = min(at + 0.12, len(whole) / 48_000)
        air = hit_at(kit.cut(src, at, end, hp=700, lp=14_000, speed=size), 0.004)
        air = decay(drive(air, 9), 0.016, 0.006)
        src, at = SNAPS[(i * 2 + i // 4) % 6]
        snap = decay(drive(hit_at(kit.cut(src, at, at + 0.09, hp=900, lp=12_000, speed=0.85 * size), 0.004), 12), 0.009, 0.006)
        tail = decay(kit.cut(src, at + 0.02, at + 0.17, hp=1_200, lp=8_000), 0.04)
        body = decay(drive(hit_at(kit.cut(832849, 12.585, 12.68, hp=180, lp=1_200, speed=1.5 * size), 0.004), 8), 0.008, 0.004)
        takes.append(squeeze(mix((0, 0, snap), (0, -3, air), (0, -7, body), (0.006, -15, tail)), -12, 2.5))
    return takes


@sound("bullets/whiz", -15.5, peak=-1.5, longest=0.3, fade=0.1, spread=2.5)
def whiz(kit: Kit) -> list[np.ndarray]:
    """A round a few metres off: air torn, falling in pitch as it goes by."""
    takes = []
    flights = ((789222, 0.015, 0.410), (423301, 1.415, 1.670), (886465, 0.085, 0.480), (789389, 0.030, 0.145),
               (423301, 2.120, 2.450), (886465, 2.065, 2.165))
    for i, (src, a, b) in enumerate(flights):
        x = kit.cut(src, a, b, hp=900, lp=11_000, speed=1.08 - 0.03 * i, fade=(0.02, 0.05))
        src, a, b = flights[(i + 2) % 6]
        under = kit.cut(src, a, b, hp=500, lp=5_000, speed=0.8, fade=(0.02, 0.05))
        x = mix((0, 0, squeeze(drive(x, 4), -14, 2)), (0, -8, under))
        takes.append(swell(hit_at(unit(x), 0.07), 0.07, 0.04, 0.09))
    return takes


@sound("bullets/ricochet", -15.0, peak=-1.5, longest=0.9, fade=0.4, spread=2.5)
def ricochet(kit: Kit) -> list[np.ndarray]:
    """A glancing round: the strike, then the slug tumbling away."""
    takes = []
    slugs = ((675955, 3.660, 4.560), (886465, 2.865, 3.255), (675955, 5.325, 6.300), (392975, 0.0, 0.7))
    for i, (src, a, b) in enumerate(slugs):
        whine = kit.cut(src, a, b, hp=500, lp=9_000, fade=(0.004, 0.3))
        src, at = SNAPS[i]
        snap = decay(drive(hit_at(kit.cut(src, at, at + 0.08, hp=900, lp=10_000), 0.003), 10), 0.01, 0.005)
        chips = decay(kit.cut(*CHIPS[i], hp=900, lp=11_000), 0.06)
        takes.append(squeeze(mix((0, -1, snap), (0.004, -8, chips), (0.012, -2, decay(bands(whine, 500), 0.28, 0.1))), -12, 2))
    return takes
