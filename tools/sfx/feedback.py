"""The shots you land: a hit, a heavy hit, a headshot, a kill, a headshot kill.

Call of Duty's are 60 to 90 ms of dense, clipped noise over a low swing, and
their classic hit marker is two strikes about 40 ms apart. A kill is longer
and heavier and lands in parts. So each of these is a real strike (a belt
cracked, a boot, a blow to a body, a slide going home), driven hard, with a
low swing and a short struck-metal ring made for it: the strike says "hit",
the ring says which kind.
"""

from __future__ import annotations

import numpy as np

from sfx.engine import (
    Kit, bell, decay, drive, mix, noise, ring, roomy, sound, squeeze, tone,
)

# A leather belt cracked on a hand: the front of every marker.
CRACKS = ((235703, 9.980), (235703, 11.265), (235703, 11.870), (118068, 1.555), (118068, 17.675))
# A boot stamped and a blow to a body: the thwack under it.
THWACKS = ((832849, 12.585), (832849, 10.675), (365574, 16.250), (832849, 15.295), (365574, 10.600))
# A pistol slide going home: the second, smaller strike.
TICKS = ((589849, 18.695), (880542, 1.710), (589849, 16.910), (508242, 9.425), (689395, 19.460))


def strike(kit: Kit, i: int, bright: float = 1.0, body_db: float = -3.0, speed: float = 1.0) -> np.ndarray:
    """One landed round: crack, thwack, and the low swing."""
    rng = np.random.default_rng(40 + i)
    src, at = CRACKS[i % len(CRACKS)]
    crack = kit.cut(src, at + 0.003, at + 0.06, hp=1_400, lp=9_000 * bright, speed=speed, fade=(0.0003, 0.02))
    crack = decay(drive(crack, 12), 0.007, 0.004)
    grit = noise(rng, 0.03, 1_800, 7_500, 0.006)
    src, at = THWACKS[i % len(THWACKS)]
    thwack = kit.cut(src, at + 0.002, at + 0.085, hp=170, lp=1_600, speed=1.15 * speed)
    thwack = decay(drive(thwack, 8), 0.018, 0.004)
    swing = tone(0.11, 190, 74, 0.012, 0.026)
    return mix((0, 0, crack), (0, -7, grit), (0.001, body_db, thwack), (0.001, body_db - 4.5, swing))


@sound("ui/hit", -16.0, peak=-0.8, longest=0.13, fade=0.03, wav=True)
def hit(kit: Kit) -> list[np.ndarray]:
    """A body hit: a crack and thwack, and a smaller tick 34 ms after."""
    takes = []
    for i in range(6):
        src, at = TICKS[i % len(TICKS)]
        tick = decay(drive(kit.cut(src, at + 0.004, at + 0.04, hp=1_800, lp=10_000), 6), 0.006, 0.003)
        x = mix((0, 0, strike(kit, i)), (0.034 + 0.001 * (i % 3), -3.0, tick),
                (0.0, -10, ring(0.05, ((2_350, 0, 0.011), (3_720, -3, 0.008)))))
        # Its edge: where a rifle's own crack leaves room.
        takes.append(drive(squeeze(bell(x, 3_600, 5, 0.8), -14, 3), 5))
    return takes


@sound("ui/hit_heavy", -15.0, peak=-0.8, longest=0.2, fade=0.05, wav=True)
def hit_heavy(kit: Kit) -> list[np.ndarray]:
    """A heavy round that did not kill: lower and longer, like a plate struck."""
    takes = []
    for i in range(4):
        plate = kit.cut(675951, 27.025, 27.30, hp=350, lp=5_000, speed=0.8 + 0.03 * i)
        x = mix((0, 0, strike(kit, i + 2, 0.8, 0.0, 0.85)), (0.002, -6, decay(drive(plate, 6), 0.035)),
                (0.04, -4, decay(strike(kit, i, 0.7, -2, 0.9), 0.03)),
                (0.002, -7, tone(0.16, 150, 62, 0.02, 0.04)))
        takes.append(squeeze(bell(x, 3_200, 4, 0.8), -14, 3))
    return takes


def dink(i: int, length: float = 0.24, low: float = 1.0) -> np.ndarray:
    """A struck helmet: high, hard, and out of tune with everything else."""
    k = low * (1 + 0.012 * (i % 3 - 1))
    return ring(length, (
        (3_180 * k, 0, 0.060), (3_196 * k, -4, 0.052), (4_890 * k, -2, 0.042),
        (6_730 * k, -5, 0.026), (8_640 * k, -9, 0.016), (1_640 * k, -9, 0.030)))


@sound("ui/hit_head", -16.5, peak=-0.8, longest=0.26, fade=0.06, wav=True)
def hit_head(kit: Kit) -> list[np.ndarray]:
    """A headshot: the strike, brighter, and a helmet's hard ring on top."""
    takes = []
    for i in range(4):
        casing = kit.cut(210102, 5.378, 5.50, hp=3_000, lp=12_000, speed=0.8)
        crunch = decay(drive(kit.cut(403532, 30.410, 30.50, hp=900, lp=8_000), 8), 0.012)
        x = mix((0, 0, strike(kit, i + 1, 1.2, -5)), (0.001, -4.5, dink(i)), (0.002, -13, decay(casing, 0.03)),
                (0.030, -8, crunch))
        takes.append(squeeze(x, -16, 2.5))
    return takes


def kill_body(kit: Kit, i: int) -> np.ndarray:
    """A kill's two blows: the round, and 72 ms later the weight dropping."""
    rng = np.random.default_rng(90 + i)
    src, at = THWACKS[(i + 2) % len(THWACKS)]
    blow = decay(drive(kit.cut(src, at, at + 0.10, hp=90, lp=2_200, speed=0.8), 10), 0.045, 0.01)
    crunch = decay(drive(kit.cut(873248, 7.500, 7.62, hp=700, lp=7_000, speed=0.85), 8), 0.02)
    src, at = CRACKS[(i + 3) % len(CRACKS)]
    snap = decay(drive(kit.cut(src, at + 0.003, at + 0.09, hp=1_000, lp=7_500, speed=0.8), 12), 0.014, 0.006)
    first = mix((0, 0, strike(kit, i, 1.1, 0)))
    second = mix((0, -3, blow), (0, 0, snap), (0.004, -4, crunch), (0.03, -9, decay(snap, 0.03)),
                 (0, -3, tone(0.36, 170, 58, 0.024, 0.065)), (0, -7, noise(rng, 0.25, 700, 5_500, 0.045)))
    return mix((0, -1.0, first), (0.072, 0, second))


@sound("ui/kill", -13.0, peak=-0.6, longest=0.5, fade=0.14, wav=True)
def kill(kit: Kit) -> list[np.ndarray]:
    """A kill: the hit, then a heavy thunk with a short metal ding on it."""
    takes = []
    for i in range(4):
        k = 1 + 0.006 * (i % 3 - 1)
        ding = ring(0.4, ((1_318 * k, 0, 0.085), (1_976 * k, -4, 0.075), (2_637 * k, -5, 0.055), (4_430 * k, -10, 0.03)), 0.002)
        x = mix((0, 0, kill_body(kit, i)), (0.074, -7, ding))
        takes.append(squeeze(roomy(kit, x, -13, 0.25), -16, 2.5))
    return takes


@sound("ui/kill_head", -12.5, peak=-0.6, longest=0.55, fade=0.15, wav=True)
def kill_head(kit: Kit) -> list[np.ndarray]:
    """A headshot kill: the kill, with the helmet's ring over both blows."""
    takes = []
    for i in range(3):
        melon = decay(drive(kit.cut(344404, 0.05, 0.35, hp=250, lp=7_000), 8), 0.05)
        x = mix((0, 0, kill_body(kit, i)), (0.0, -5, dink(i)), (0.074, -6, dink(i + 1, 0.4, 0.84)), (0.012, -9, melon))
        takes.append(squeeze(roomy(kit, x, -13, 0.25), -16, 2.5))
    return takes
