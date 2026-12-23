"""Explosions: the frag, the charge, the flash, and a grenade bouncing.

Call of Duty's explosions are a short story: a crack that stings, a dense blast
that fills the middle of the spectrum for a fifth of a second, a drop into the
low end, and then half a second later the world coming back down. The blast is
real explosives; the crack is a real shot's; the rain is real rubble.
"""

from __future__ import annotations

import numpy as np

from sfx.engine import (
    Kit, bands, decay, drive, hit_at, mix, ring, sound, squeeze, swell, tilt, tone, unit, widen,
)

# Explosions from their onset: a TNT charge, a big close one, two with rubble.
BLASTS = ((165808, 2.166), (251759, 0.085), (132929, 0.005), (560510, 3.02))
BIG = ((132929, 0.005), (165808, 2.166), (560510, 8.02), (516914, 0.355))
# Rubble and dirt coming down.
RAIN = ((132929, 3.15), (560510, 4.05), (132929, 4.80), (560510, 9.10))
DIRT = ((675728, 5.9), (675728, 1.2), (675728, 10.4), (675728, 19.8))


def blast(kit: Kit, i: int, speed: float, length: float) -> np.ndarray:
    """Crack, blast, and the drop: the first half second."""
    src, at = BLASTS[i % 4]
    front = kit.cut(src, at, at + 0.12, hp=900, lp=13_000, speed=1.1, fade=(0.0003, 0.06))
    crack = decay(drive(tilt(front, 0, 6), 14), 0.022, 0.006)
    body = kit.cut(src, at, at + length * speed, hp=45, lp=11_000, speed=speed, stereo=True, fade=(0.0005, 0.5))
    body = squeeze(drive(tilt(body, -7, 7, 160, 900), 11), -20, 3, release=0.12)
    src, at = BIG[(i + 1) % 4]
    under = kit.cut(src, at, at + 1.2, hp=32, lp=300, speed=0.8 * speed, fade=(0.001, 0.6))
    under = decay(drive(under, 7), 0.32, 0.05)
    mid = decay(drive(kit.cut(src, at, at + 0.6, hp=250, lp=3_500, speed=0.9 * speed), 12), 0.14, 0.06)
    drop = tone(0.9, 120 * speed, 34, 0.09, 0.26)
    x = mix((0, 1, crack), (0.002, 0, decay(body, length * 0.26, 0.12)), (0.003, 0, mid),
            (0.002, -9, under), (0.0, -11, drop))
    return x if x.ndim == 2 else np.stack([x, x], axis=1)


def rain(kit: Kit, i: int, length: float) -> np.ndarray:
    """What the blast threw up, landing: stones, then dirt."""
    src, at = RAIN[i % 4]
    stones = kit.cut(src, at, at + length, hp=600, lp=12_000, stereo=True, fade=(0.15, length * 0.6))
    src, at = DIRT[i % 4]
    dirt = kit.cut(src, at, at + length, hp=350, lp=9_000, fade=(0.1, length * 0.6))
    return squeeze(mix((0, 0, stones), (0.08, -5, dirt)), -16, 2)


@sound("equipment/frag_close", -12.0, peak=-0.6, longest=2.9, fade=0.9)
def frag_close(kit: Kit) -> list[np.ndarray]:
    """A frag outdoors: crack, blast, drop, and dirt raining down."""
    takes = []
    for i in range(4):
        x = blast(kit, i, (1.06, 0.98, 1.1, 1.02)[i], 1.5)
        takes.append(squeeze(mix((0, 0, drive(x, 5)), (0.38 + 0.05 * i, -11, rain(kit, i, 2.0))), -11, 2.2, release=0.1))
    return takes


@sound("equipment/frag_indoor", -11.8, peak=-0.6, longest=2.4, fade=0.8)
def frag_indoor(kit: Kit) -> list[np.ndarray]:
    """A frag in a room: shorter, boxier, the walls answering at once."""
    takes = []
    for i in range(4):
        x = decay(blast(kit, i + 1, (1.12, 1.18, 1.08, 1.15)[i], 1.0), 0.5, 0.12)
        mono = x.mean(axis=1)
        walls = widen(kit, bands(mono, 140, 6_500), -1, 0.7)
        plaster = kit.cut(383720, 1.235, 1.35, hp=900, lp=11_000, speed=0.8)
        takes.append(squeeze(mix((0, 0, drive(x, 5)), (0.008, -5, walls), (0.30 + 0.04 * i, -13, rain(kit, i + 2, 1.5)),
                                 (0.55, -26, plaster)), -11, 2.2, release=0.1))
    return takes


@sound("world/charge_explosion", -12.5, peak=-1.2, longest=4.6, fade=1.6, single=True)
def charge(kit: Kit) -> list[np.ndarray]:
    """The site going up: two blasts 90 ms apart, a long drop, and the rubble."""
    first, second = blast(kit, 0, 0.92, 2.0), blast(kit, 2, 0.78, 2.6)
    boom = kit.cut(516914, 0.40, 3.4, hp=30, lp=900, speed=0.8, stereo=True, fade=(0.002, 1.8))
    x = mix((0, -2, first), (0.09, 0, second), (0.1, -5, boom), (0.05, -6, tone(2.2, 80, 26, 0.3, 0.7)),
            (0.8, -10, rain(kit, 0, 3.0)), (1.5, -12, rain(kit, 3, 2.6)))
    return [squeeze(x, -11, 2.5, release=0.15)]


@sound("world/charge_explosion_indoor", -12.0, peak=-1.2, longest=3.6, fade=1.2, single=True)
def charge_indoor(kit: Kit) -> list[np.ndarray]:
    """The site going up around you."""
    first, second = blast(kit, 1, 0.95, 1.6), blast(kit, 3, 0.82, 1.8)
    mono = mix((0, 0, first), (0.07, 0, second)).mean(axis=1)
    x = mix((0, -2, first), (0.07, 0, second), (0.01, -4, widen(kit, bands(mono, 110, 5_000), 0, 0.9)),
            (0.04, -6, tone(1.6, 85, 28, 0.25, 0.5)), (0.6, -11, rain(kit, 1, 2.6)))
    return [squeeze(x, -11, 2.5, release=0.15)]


@sound("equipment/flash_bang", -14.0, peak=-0.6, longest=1.3, fade=0.5)
def flash_bang(kit: Kit) -> list[np.ndarray]:
    """A flash: all crack and slap, no weight, the canister ringing."""
    takes = []
    for i in range(3):
        x = blast(kit, i, 1.35 + 0.08 * i, 0.6)
        x = bands(x, 160)
        can = ring(0.5, ((2_140 + 60 * i, 0, 0.09), (3_390, -4, 0.07), (5_260, -8, 0.04)))
        mono = decay(x.mean(axis=1), 0.06, 0.02)
        takes.append(squeeze(mix((0, 2, decay(x, 0.12, 0.02)), (0.006, -4, widen(kit, bands(mono, 250, 8_000), 0, 0.6)),
                                 (0.02, -24, can)), -12, 2.5))
    return takes


@sound("equipment/bounce", -19.0, longest=0.26, fade=0.09, spread=2.5)
def bounce(kit: Kit) -> list[np.ndarray]:
    """A frag on hard ground: a dense steel knock, and its lever chattering."""
    takes = []
    knocks = ((556648, 3.730), (556648, 2.510), (556648, 21.700), (556648, 3.730), (556648, 2.510), (556648, 21.700))
    for i, (src, at) in enumerate(knocks):
        steel = hit_at(kit.cut(src, at, at + 0.19, hp=180, lp=7_000, speed=1.0 + 0.09 * i), 0.008)
        steel = decay(drive(steel, 7), 0.04, 0.008)
        stone = decay(drive(kit.cut(832849, 12.585, 12.68, hp=250, lp=5_000, speed=1.3 - 0.04 * i), 7), 0.014)
        ping = decay(kit.cut(270588, 0.0, 0.25, hp=900, lp=9_000, speed=1.5 + 0.07 * i), 0.05)
        lever = decay(kit.cut(880542, 6.020, 6.2, hp=1_200, lp=9_000), 0.03)
        takes.append(squeeze(mix((0, 0, steel), (0.0, -4, hit_at(stone, 0.006)), (0.01, -12, ping), (0.05 + 0.008 * i, -12, lever)), -14, 2.5))
    return takes


@sound("ambience/explosion_far", -18.5, longest=3.8, fade=1.4)
def far(kit: Kit) -> list[np.ndarray]:
    """An explosion across the map: the thud, then its roll through the streets."""
    takes = []
    for i in range(4):
        src, at = BIG[i]
        speed = (0.85, 0.8, 0.9, 0.95)[i]
        thud = kit.cut(src, at, at + 1.6, hp=38, lp=900, speed=speed, stereo=True, fade=(0.004, 1.0))
        front = decay(kit.cut(src, at, at + 0.4, hp=300, lp=2_600, speed=speed), 0.07)
        roll = swell(kit.cut(516914, 0.55, 3.0, hp=60, lp=700, speed=0.8, stereo=True), 0.5 + 0.1 * i, 0.3, 1.1)
        takes.append(squeeze(mix((0, 0, decay(drive(thud, 5), 0.45, 0.1)), (0, -7, front), (0.1, -10, unit(roll))), -14, 2))
    return takes
