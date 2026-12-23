"""Bodies: slides, landings, being shot, dying, the knife, and brass.

A slide is Call of Duty's loudest movement: the drop onto the hip, a long dirty
scrape that slows as you do, and kit settling at the end. Being shot is a blow
with the round's crack on top. Dying is the blow, the kit coming down, and the
body after it.
"""

from __future__ import annotations

import numpy as np

from sfx.engine import (
    Kit, bands, bell, decay, drive, hit_at, mix, resampled, sound, squeeze, swell, tilt, unit,
)

# Where a blow's hit sits: room for the swing that leads into it.
HIT = 0.012
# Blows to a body, with weight.
BLOWS = ((586841, 12.540, 12.695), (545523, 12.530, 12.670), (545523, 7.005, 7.160),
         (365574, 2.990, 3.100), (365574, 16.250, 16.355), (586841, 12.540, 12.695))
# Wet and splintering: what the round does.
WET = ((411743, 1.685, 1.865), (873248, 0.620, 0.780), (344404, 0.050, 0.300),
       (411743, 0.260, 0.475), (403532, 30.410, 30.520), (873248, 7.500, 7.620))
CRACKS = ((235703, 9.980), (235703, 11.265), (118068, 1.555), (235703, 11.870), (118068, 17.675), (235703, 9.980))
# Kit coming down: a rifle, a buckle, a vest.
KIT = ((719241, 4.135, 4.415), (556648, 2.510, 2.725), (486075, 8.690, 8.895), (725403, 10.035, 10.180))
FALLS = ((210867, 0.72, 1.32), (504626, 0.0, 0.9), (210867, 1.30, 1.95), (128103, 24.940, 25.280))


def blow(kit: Kit, i: int, hp: float, lp: float, speed: float) -> np.ndarray:
    """One of the blows, its hit `HIT` seconds in, so every layer lands together."""
    src, a, b = BLOWS[i % len(BLOWS)]
    return hit_at(kit.cut(src, a - 0.01, b + 0.03, hp=hp, lp=lp, speed=speed), HIT)


@sound("player/slide", -19.0, peak=-1.0, longest=1.0, fade=0.3, spread=2)
def slide(kit: Kit) -> list[np.ndarray]:
    """Down onto the hip, a long scrape through grit, and the kit settling."""
    takes = []
    for i in range(4):
        speed = (1.0, 0.93, 1.07, 0.97)[i]
        grit = kit.cut(504383, 0.06, 0.95, hp=180, lp=11_000, speed=speed, fade=(0.01, 0.2))
        grit = squeeze(tilt(grit, -3, 5, 250, 2_500), -22, 3)
        a = (5.70, 6.15, 6.60, 6.95)[i]
        drag = squeeze(kit.cut(578493, a, a + 0.95, hp=350, lp=10_000, speed=speed, fade=(0.02, 0.3)), -16, 2)
        drag = decay(drag, 0.38, 0.12)
        a = (0.55, 1.15, 1.75, 2.20)[i]
        body = decay(kit.cut(481863, a, a + 0.9, hp=130, lp=1_400, speed=0.9 * speed, fade=(0.02, 0.3)), 0.3, 0.1)
        hip = decay(drive(blow(kit, i, 70, 1_200, 0.85), 6), 0.06)
        src, a, b = KIT[i]
        gear = decay(kit.cut(src, a, b, hp=500, lp=7_000, speed=0.9), 0.07)
        cloth = swell(kit.cut(778513, 0.005, 0.40, hp=400, lp=7_000), 0.12, 0.06, 0.12)
        takes.append(squeeze(mix(
            (0, -3, hip), (0.01, 0, grit), (0.02, -5, drag), (0.02, -9, body), (0.015, -8, gear),
            (0.0, -9, cloth), (0.62 + 0.03 * i, -15, gear)), -14, 2))
    return takes


@sound("player/land", -17.5, peak=-1.0, longest=0.42, fade=0.14)
def land(kit: Kit) -> list[np.ndarray]:
    """Both boots down: two hits 25 ms apart, grit, and the kit dropping."""
    takes = []
    boots = ((832849, 12.585), (832849, 10.675), (832849, 15.295), (832849, 12.935))
    for i in range(4):
        a, b = boots[i], boots[(i + 1) % 4]
        left = hit_at(drive(kit.cut(a[0], a[1], a[1] + 0.13, hp=70, lp=8_000, speed=0.86), 7), HIT)
        right = hit_at(drive(kit.cut(b[0], b[1], b[1] + 0.13, hp=90, lp=8_000, speed=0.92), 7), HIT)
        weight = decay(kit.cut(819656, 0.37, 0.70, hp=55, lp=260), 0.08)
        grit = decay(tilt(kit.cut(504383, 0.2 + 0.07 * i, 0.55 + 0.07 * i, hp=700, lp=11_000), 0, 6), 0.09)
        slap = decay(drive(kit.cut(235703, 9.983, 10.05, hp=900, lp=7_000, speed=0.7), 8), 0.012, 0.006)
        src, s, e = KIT[i]
        gear = decay(kit.cut(src, s, e, hp=600, lp=8_000, speed=0.9), 0.06)
        cloth = swell(kit.cut(788366, 8.575, 8.95, hp=400, lp=7_000), 0.05, 0.04, 0.12)
        takes.append(squeeze(mix((0, 0, left), (0.024 + 0.004 * i, -2, right), (0, -7, weight), (0.005, 2, grit), (HIT - 0.003, -1, slap),
                                 (0.045, -4, gear), (0.02, -11, cloth)), -14, 2.5))
    return takes


def struck(kit: Kit, i: int, low: float = 1.0) -> np.ndarray:
    """A round into a body, heard from inside it."""
    thud = decay(drive(blow(kit, i, 85, 2_800, 0.9 * low * (1.1 if i == 5 else 1)), 9), 0.036, 0.01)
    src, at = CRACKS[i % 6]
    crack = decay(drive(kit.cut(src, at + 0.002, at + 0.08, hp=1_100, lp=9_000, speed=0.88 * low), 11), 0.011, 0.005)
    src, a, b = WET[i % 6]
    wet = decay(drive(kit.cut(src, a, b, hp=450, lp=8_000, speed=0.95 * low), 7), 0.035)
    return mix((0, -4, thud), (HIT - 0.003, 0.5, crack), (0.002, -2, hit_at(wet, HIT)))


@sound("player/hit_taken", -17.0, peak=-0.8, longest=0.22, fade=0.07, spread=3)
def hit_taken(kit: Kit) -> list[np.ndarray]:
    """Shot: a hard blow with the round's crack on it, and the vest jolting."""
    takes = []
    for i in range(6):
        src, a, b = KIT[i % 4]
        vest = decay(kit.cut(src, a, b, hp=700, lp=7_000, speed=0.95 + 0.04 * i), 0.03)
        takes.append(squeeze(mix((0, 0, struck(kit, i)), (0.02, -12, vest)), -12, 3))
    return takes


@sound("player/death", -17.0, peak=-0.8, longest=1.25, fade=0.35)
def death(kit: Kit) -> list[np.ndarray]:
    """The last round, the rifle dropping, and the body down after it."""
    takes = []
    for i in range(4):
        src, a, b = FALLS[i]
        fall = squeeze(tilt(kit.cut(src, a, b, hp=60, lp=9_000, speed=0.94), 0, 4), -16, 2.5)
        src, a, b = FALLS[(i + 2) % 4]
        settle = bands(kit.cut(src, a, b, hp=90, lp=5_000, speed=1.05), 90)
        src, a, b = KIT[i]
        rifle = kit.cut(src, a, b, hp=350, lp=8_000, speed=0.82)
        cloth = kit.cut(788366, 10.920, 11.525, hp=300, lp=6_500, fade=(0.05, 0.2))
        takes.append(squeeze(mix(
            (0, 0, struck(kit, i + 1, 0.85)), (0.06, -11, cloth), (0.24 + 0.03 * i, -8, rifle),
            (0.36 + 0.04 * i, -2, fall), (0.60 + 0.05 * i, -9, settle)), -16, 2.2))
    return takes


@sound("impacts/flesh", -19.5, peak=-0.8, longest=0.2, fade=0.07, spread=2.5)
def flesh(kit: Kit) -> list[np.ndarray]:
    """Your round into someone else: a short wet thwack that carries."""
    takes = []
    for i in range(8):
        thud = decay(drive(blow(kit, i * 2 + i // 3, 130, 2_600, 1.05 + 0.025 * i), 8), 0.02, 0.006)
        src, a, b = WET[i % 6]
        wet = decay(drive(kit.cut(src, a, b, hp=700, lp=9_000, speed=1.1 - 0.03 * i), 8), 0.03)
        src, a, b = WET[(i + 2) % 6]
        more = decay(kit.cut(src, a, b, hp=900, lp=9_000, speed=1.1), 0.025)
        src, at = CRACKS[i % 6]
        slap = decay(drive(kit.cut(src, at + 0.002, at + 0.06, hp=1_500, lp=9_000), 9), 0.006, 0.003)
        takes.append(squeeze(mix((0, -3, thud), (0.001, 1, hit_at(wet, HIT)), (HIT - 0.002, -4, slap), (0.035, -8, more)), -12, 2.5))
    return takes


@sound("foley/knife_swing", -19.0, longest=0.26, fade=0.08)
def knife_swing(kit: Kit) -> list[np.ndarray]:
    """A blade cutting the air, and the sleeve behind it."""
    takes = []
    for i, (src, a, b) in enumerate(((254871, 4.255, 4.415), (254871, 2.590, 2.740), (254871, 1.015, 1.190),
                                     (507466, 0.230, 0.515))):
        air = kit.cut(src, a, b, hp=350, lp=9_000, speed=0.88, fade=(0.02, 0.06))
        edge = swell(kit.cut(427979, 12.475, 12.715, hp=1_800, lp=12_000), 0.07, 0.03, 0.05)
        sleeve = swell(kit.cut(778513, 0.005, 0.30, hp=600, lp=7_000), 0.06, 0.04, 0.09)
        takes.append(mix((0, 0, air), (0.01, -9, edge), (0, -8, sleeve)))
    return takes


@sound("foley/knife_hit", -16.0, peak=-0.8, longest=0.42, fade=0.14)
def knife_hit(kit: Kit) -> list[np.ndarray]:
    """The blade in to the hilt: fist, crunch, and the pull back out."""
    takes = []
    for i in range(4):
        fist = decay(drive(blow(kit, i, 85, 2_000, 0.9), 9), 0.04, 0.01)
        src, a, b = ((411743, 1.685, 1.865), (411743, 0.260, 0.475), (344404, 0.05, 0.35), (403532, 30.410, 30.56))[i]
        blade = decay(drive(kit.cut(src, a, b, hp=500, lp=10_000, speed=0.9), 7), 0.06)
        src, a, b = WET[(i + 1) % 6]
        crunch = decay(drive(kit.cut(src, a, b, hp=400, lp=7_000, speed=0.8), 7), 0.04)
        pull = swell(kit.cut(344404, 0.05, 0.35, hp=500, lp=8_000, speed=1.2), 0.1, 0.05, 0.08)
        takes.append(squeeze(mix((0, 0, fist), (0.0, 1, hit_at(blade, HIT)), (0.012, -5, crunch), (0.13, -19, pull)), -14, 2.5))
    return takes


@sound("player/shell", -22.0, longest=0.6, fade=0.2, spread=2.5)
def shell(kit: Kit) -> list[np.ndarray]:
    """A spent case on concrete: the strike, then smaller bounces closing up."""
    takes = []
    strikes = ((210102, 5.378, 5.50), (805470, 7.305, 7.420), (210102, 7.960, 8.145), (210102, 5.378, 5.50),
               (210102, 7.960, 8.145), (805470, 7.305, 7.420), (210102, 5.378, 5.50), (210102, 7.960, 8.145))
    for i, (src, a, b) in enumerate(strikes):
        speed = 0.72 + 0.035 * ((i * 3) % 8)
        x = decay(hit_at(kit.cut(src, a - 0.01, b, hp=1_800, lp=12_000, speed=speed), 0.003), 0.04, 0.004)
        gap = 0.13 + 0.02 * (i % 4)
        tick = bell(resampled(x, 1.12), 3_200, 5)
        takes.append(mix((0, 3, x), (gap, -9, unit(tick)), (gap * 1.62, -14, unit(resampled(x, 1.2))),
                         (gap * 1.98, -19, unit(tick))))
    return takes
