"""The town's air: Saffron, a border market an hour after everyone left.

Late afternoon, dry heat, a wind that comes down the alleys. No voices and no
traffic: what is left is cloth, shutters, flies, doves, dogs a street away, and
a radio nobody turned off. The war is over the hills. Nothing here has the
shape or the band of a step: beds sit under 1 kHz with a hole above it, and
what bangs is far off and soft at the front.
"""

from __future__ import annotations

import numpy as np

from sfx.engine import (
    RATE, Kit, bands, bell, drive, mix, noise, resampled, roomy, sound, squeeze, swell, widen,
)


def bed_of(kit: Kit, src: int, start: float, length: float, hp: float, lp: float, crossed: float = 3.0) -> np.ndarray:
    """``length`` seconds of a steady recording, stereo, repeated if it is short."""
    whole = len(kit.recording(src)) / RATE
    end = min(start + length, whole - 0.2)
    x = kit.cut(src, start, end, hp=hp, lp=lp, stereo=True, fade=(0.0, 0.0))
    x = x if x.ndim == 2 else np.stack([x, np.roll(x, int(0.017 * RATE))], axis=1)
    x = x / max(np.sqrt((x**2).mean()), 1e-9)
    n = int(crossed * RATE)
    ramp = np.sin(np.linspace(0, np.pi / 2, n))[:, None]
    out = x
    while len(out) < length * RATE:
        tail, head = out[-n:] * ramp[::-1], x[:n] * ramp
        out = np.concatenate([out[:-n], tail + head, x[n:]])
    return out[: int(length * RATE)]


def swells(length: float, low_db: float, seed: int) -> np.ndarray:
    """A slow wind: a level that wanders between ``low_db`` and 0."""
    rng = np.random.default_rng(seed)
    knots = rng.uniform(low_db, 0, int(length / 5) + 2)
    knots[-1] = knots[0]
    t = np.linspace(0, len(knots) - 1, int(length * RATE))
    i = np.minimum(t.astype(int), len(knots) - 2)
    f = (1 - np.cos(np.pi * (t - i))) / 2
    return (10 ** ((knots[i] * (1 - f) + knots[i + 1] * f) / 20))[:, None]


@sound("ambience/town", -29.5, peak=-6, single=True, loop=4.0)
def town(kit: Kit) -> list[np.ndarray]:
    """Outdoors: wind down an alley, dry grass by the riverbed, cicadas far off."""
    n = 74.0
    alley = bed_of(kit, 881374, 20.0, n, 70, 900) * swells(n, -7, 14)
    grass = bed_of(kit, 666175, 60.0, n, 250, 6_000) * swells(n, -16, 3)
    gusts = bed_of(kit, 635474, 115.0, n, 200, 3_000) * swells(n, -20, 8)
    bugs = bed_of(kit, 539790, 1.0, n, 2_800, 9_000) * swells(n, -8, 5)
    return [mix((0, 0, alley), (0, -8, grass), (0, -8, gusts), (0, -24, bugs))]


@sound("ambience/town_plaster", -32.0, peak=-8, single=True, loop=3.0)
def plaster(kit: Kit) -> list[np.ndarray]:
    """A plaster room with its windows out: close, dead air and the wind outside."""
    n = 43.0
    tone_ = bed_of(kit, 488045, 1.0, n, 60, 700)
    wind = bed_of(kit, 881374, 100.0, n, 70, 380) * swells(n, -10, 2)
    crack = bed_of(kit, 635474, 150.0, n, 500, 1_800) * swells(n, -22, 6)
    return [mix((0, 0, tone_), (0, -2, wind), (0, -14, crack))]


@sound("ambience/town_tile", -32.0, peak=-8, single=True, loop=3.0)
def tile(kit: Kit) -> list[np.ndarray]:
    """A tiled shop: a hard, hollow room with a fly in it."""
    n = 43.0
    air = bed_of(kit, 488045, 3.0, n, 90, 1_500)
    air = np.stack([bell(bell(side, 310, 7, 3), 640, 5, 4) for side in air.T], axis=1)
    wind = bed_of(kit, 881374, 60.0, n, 80, 450) * swells(n, -12, 9)
    fly = bed_of(kit, 866635, 1.0, n, 160, 2_500) * swells(n, -34, 12)
    return [mix((0, 0, air), (0, -5, wind), (0, -13, fly))]


@sound("ambience/town_courtyard", -31.0, peak=-8, single=True, loop=3.0)
def courtyard(kit: Kit) -> list[np.ndarray]:
    """A walled yard: the wind over the top, leaves in the corners, doves on a wall."""
    n = 53.0
    wind = bed_of(kit, 881374, 30.0, n, 90, 600) * swells(n, -8, 21)
    leaves = bed_of(kit, 666175, 180.0, n, 900, 7_000) * swells(n, -20, 22)
    doves = bed_of(kit, 462703, 4.0, n, 380, 1_100) * swells(n, -24, 23)
    return [mix((0, 0, wind), (0, -13, leaves), (0, -12, doves))]


@sound("ambience/town_canvas", -24.0, longest=3.2, fade=1.2, spread=2.5)
def canvas(kit: Kit) -> list[np.ndarray]:
    """An awning filling and falling slack, a street over."""
    takes = []
    for i, at in enumerate((12.6, 25.2, 36.0, 41.6, 53.0)):
        flap = kit.cut(154794, at, at + 2.8, hp=130, lp=3_200, fade=(0.4, 1.0))
        cloth = kit.cut(701647, 1.0 + 2.0 * i, 3.6 + 2.0 * i, hp=200, lp=3_500, fade=(0.4, 1.0))
        x = mix((0, 0, swell(flap, 1.2, 0.8, 1.1)), (0.2, -5, swell(cloth, 1.0, 0.6, 0.9)))
        takes.append(widen(kit, squeeze(x, -16, 3, attack=0.01), -9, 0.7))
    return takes


@sound("ambience/town_shutter", -26.0, longest=2.6, fade=1.0, spread=3)
def shutter(kit: Kit) -> list[np.ndarray]:
    """A loose shutter swinging on its hinge and knocking to, far down the street."""
    takes = []
    for i, (creak, at) in enumerate(((820118, 0.9), (820118, 4.3), (820118, 11.2), (820118, 15.1))):
        hinge = swell(kit.cut(creak, at, at + 1.5, hp=350, lp=2_600, speed=0.8), 0.7, 0.4, 0.5)
        knock = kit.cut(444799, *((5.15, 5.5), (6.0, 6.35), (11.75, 12.1), (10.4, 10.8))[i], hp=140, lp=900, speed=0.8, fade=(0.02, 0.2))
        x = mix((0, 0, hinge), (1.0 + 0.1 * i, -6, knock), (1.28 + 0.12 * i, -14, knock))
        takes.append(widen(kit, bands(x, 0, 2_600), -4, 0.95))
    return takes


@sound("ambience/town_dogs", -27.0, longest=4.0, fade=1.0, spread=3)
def dogs(kit: Kit) -> list[np.ndarray]:
    """Dogs, a long way off."""
    takes = []
    for a, b in ((2.5, 6.4), (7.8, 11.6), (5.2, 8.9), (13.1, 15.4)):
        x = bands(kit.cut(820267, a, b, hp=280, lp=1_700, fade=(0.02, 0.5)), 0, 1_700)
        takes.append(widen(kit, x, -2, 0.95))
    return takes


@sound("ambience/town_doves", -27.0, longest=4.2, fade=0.8, spread=3)
def doves(kit: Kit) -> list[np.ndarray]:
    """A collared dove calling from a roof."""
    takes = []
    for src, a, b in ((559884, 1.9, 5.4), (462703, 20.0, 23.8), (462703, 41.0, 44.8), (462702, 3.0, 6.8)):
        takes.append(widen(kit, bands(kit.cut(src, a, b, hp=380, lp=1_500, fade=(0.25, 0.6)), 380, 1_500), -7, 0.8))
    return takes


@sound("ambience/town_artillery", -25.0, longest=6.5, fade=2.5, spread=3)
def artillery(kit: Kit) -> list[np.ndarray]:
    """Guns beyond the hills: a soft push, and the sky rolling after it."""
    takes = []
    for i, at in enumerate((29.6, 34.4, 42.0, 14.6)):
        x = kit.cut(320788, at, at + 6.0, hp=34, lp=230, stereo=True, fade=(0.12, 2.5))
        x = x if x.ndim == 2 else np.stack([x, x], axis=1)
        again = resampled(x, 1.08)
        takes.append(mix((0, 0, x), (0.7 + 0.25 * i, -7, again)))
    return takes


@sound("ambience/town_helicopter", -28.0, longest=22.0, fade=6.0, spread=3)
def helicopter(kit: Kit) -> list[np.ndarray]:
    """A helicopter crossing behind the hills."""
    takes = []
    for src, a, b in ((71486, 44.0, 66.0), (823082, 12.0, 34.0)):
        x = kit.cut(src, a, b, hp=45, lp=520, stereo=True, fade=(5.0, 7.0))
        takes.append(x if x.ndim == 2 else np.stack([x, x], axis=1))
    return takes


def through_speaker(x: np.ndarray, seed: int) -> np.ndarray:
    """A small old radio: one cone, no lows, clipped, with its hiss."""
    x = drive(bands(x, 420, 3_400, order=3), 9)
    x = bell(bell(x, 1_150, 5, 2), 2_300, 4, 3)
    hiss = noise(np.random.default_rng(seed), len(x) / RATE, 700, 4_500, 1e6)
    t = np.arange(len(x)) / RATE
    return x * (0.86 + 0.14 * np.sin(2 * np.pi * 0.31 * t)) + 0.05 * hiss


@sound("ambience/town_radio", -22.0, peak=-4, single=True, loop=2.0)
def radio(kit: Kit) -> list[np.ndarray]:
    """A radio left on: an oud and a ney drifting in and out of tune."""
    tune = kit.cut(128355, 0.3, 19.6, hp=150, lp=5_000, fade=(0.3, 0.6))
    drums = kit.cut(538253, 2.0, 21.0, hp=120, lp=4_000, fade=(0.5, 1.0))
    static = kit.cut(652595, 6.0, 12.0, hp=400, lp=4_000, fade=(1.0, 1.5))
    more = kit.cut(440816, 2.0, 16.0, hp=200, lp=4_000, fade=(0.6, 1.2))
    x = mix((0, 0, tune), (0, -13, drums), (18.6, -10, static), (22.6, -2, more), (22.6, -13, drums), (35.4, -9, static))
    return [roomy(kit, through_speaker(x[: int(41.0 * RATE)], 4), -8, 0.5)]


@sound("ambience/town_flies", -28.0, peak=-8, single=True, loop=2.0)
def flies(kit: Kit) -> list[np.ndarray]:
    """Flies over what the market left behind."""
    return [bands(kit.cut(818691, 4.0, 34.0, hp=170, lp=5_000, fade=(0, 0)), 170)]


@sound("ambience/town_awning", -25.0, peak=-6, single=True, loop=2.5)
def awning(kit: Kit) -> list[np.ndarray]:
    """A stall's canvas working in the wind, close to."""
    flag = kit.cut(154794, 5.0, 37.0, hp=150, lp=5_000, fade=(0, 0))
    rope = kit.cut(554439, 30.0, 62.0, hp=300, lp=3_500, fade=(0, 0))
    return [squeeze(mix((0, 0, flag), (0, -9, rope)), -18, 3, attack=0.004)]
