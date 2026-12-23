"""Weapon handling: reloads, bolts, pumps, draws, a grenade's pin.

Call of Duty's reloads are close, dense, and built in parts: a rattle or a
scrape leads into each contact, the contact itself is 20 to 40 ms of metal and
polymer with a knock under it, and something small settles after. Our library
takes (``build_weapon_audio.FOLEY``) are the right guns, but one bare click
each. So every beat here keeps that gun's own recording as its voice and puts
the missing parts around it.

A beat's main hit stays where the animation expects it
(``weapon_foley::lead`` in the game; ``FOLEY_ALIGN`` in the builder).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

import build_weapon_audio as weapons
from sfx.engine import (
    RATE, Kit, bands, decay, drive, hit_at, mix, resampled, sound, squeeze, swell, tilt, unit, widen,
)

# The knock under a contact: a hand on a full magazine, a toolbox, a plate.
POLYMER = ((333516, 13.230, 13.310), (545523, 16.205, 16.330), (365574, 2.990, 3.100),
           (333516, 17.540, 17.615), (545523, 7.005, 7.160))
STEEL = ((556648, 3.730, 3.920), (556648, 2.510, 2.725), (806649, 3.305, 3.560),
         (806649, 8.990, 9.200), (806649, 23.420, 23.640))
# Dense metal, other guns' parts meeting: the front of a contact.
CLACKS = ((719241, 12.225, 12.335), (456195, 8.245, 8.395), (725403, 10.035, 10.180),
          (650430, 1.555, 1.720), (263513, 3.440, 3.610), (674569, 1.410, 1.520))
# Loose metal: what leads in and what settles.
RATTLES = ((719241, 4.135, 4.415), (719241, 2.775, 2.985), (442560, 1.190, 1.475),
           (486075, 8.690, 8.895), (486075, 6.790, 6.960))
CLOTH = ((788366, 8.575, 9.095), (778513, 0.005, 0.510), (788366, 10.920, 11.525),
         (575336, 18.590, 18.960), (788366, 9.755, 10.175))


@dataclass(frozen=True)
class Make:
    """How a gun is built: what its parts are and how big they are."""

    knock: tuple[tuple[int, float, float], ...]
    # Under 1 is bigger and lower.
    size: float
    # Level of the knock (dB against the gun's own recording).
    weight: float


MAKES = {
    "m4": Make(POLYMER, 1.05, -10.0),
    "br3": Make(STEEL, 1.0, -9.0),
    "ak47": Make(STEEL, 0.95, -9.5),
    "lsw6": Make(STEEL, 0.78, -8.0),
    "pdw9": Make(STEEL, 1.25, -11.0),
    "m1911": Make(POLYMER, 1.35, -11.0),
    "m870": Make(STEEL, 0.9, -8.5),
    "m40": Make(STEEL, 1.05, -10.0),
}


@dataclass(frozen=True)
class Beat:
    """One contact: seconds from the start to its hit, and its parts (dB)."""

    lufs: float
    longest: float
    # The rattle or scrape that leads in, and how long before the hit.
    lead_db: float = -99.0
    lead: float = 0.0
    # Extra knock, extra front.
    knock_db: float = 0.0
    clack_db: float = -6.0
    # What settles, and when.
    after_db: float = -13.0
    after: float = 0.075
    cloth_db: float = -20.0


BEATS = {
    # The catch, then the magazine dragged out of the well.
    "mag_out": Beat(-17.5, 0.75, knock_db=-3, clack_db=-7, after_db=-9, after=0.09, cloth_db=-15),
    # Up the well, home, and the slap that seats it.
    "mag_in": Beat(-15.0, 0.6, lead_db=-9, lead=0.12, knock_db=2.5, clack_db=-3, after_db=-11, after=0.07),
    "bolt_release": Beat(-14.5, 0.4, knock_db=1.5, clack_db=-3, after_db=-12, after=0.05),
    "charge": Beat(-15.5, 0.8, lead_db=-12, lead=0.18, knock_db=0, clack_db=-4, after_db=-13),
    "shell_in": Beat(-17.0, 0.5, lead_db=-14, lead=0.09, knock_db=0, clack_db=-6, after_db=-12),
    "pump_back": Beat(-14.5, 0.42, lead_db=-12, lead=0.06, knock_db=1, clack_db=-3, after_db=-14),
    "pump_forward": Beat(-14.0, 0.45, lead_db=-12, lead=0.07, knock_db=3, clack_db=-2, after_db=-12),
    "bolt_up": Beat(-17.0, 0.35, knock_db=-3, clack_db=-6, after_db=-15),
    "bolt_back": Beat(-15.5, 0.45, lead_db=-13, lead=0.07, knock_db=0, clack_db=-4),
    "bolt_forward": Beat(-15.0, 0.45, lead_db=-12, lead=0.07, knock_db=1.5, clack_db=-3),
    "bolt_down": Beat(-16.5, 0.35, knock_db=0, clack_db=-5, after_db=-15),
    "dry": Beat(-19.0, 0.16, knock_db=-10, clack_db=-9, after_db=-16, after=0.03, cloth_db=-99),
}


def own(kit: Kit, src: weapons.Src, span: tuple[int, int], event: str) -> np.ndarray:
    """The gun's own recording of a beat, its hit in place, mono."""
    raw = kit.recording(src.track)
    stereo = raw if raw.shape[1] == 2 else np.repeat(raw[:, :1], 2, axis=1)
    return weapons.foley_take(stereo, RATE, span, src, event).mean(axis=1)


def spans(kit: Kit, src: weapons.Src) -> list[tuple[int, int]]:
    found = weapons.events(kit.recording(src.track), RATE)
    return [found[i] for i in src.pick] if src.pick else found


def contact(kit: Kit, core: np.ndarray, at: float, i: int, make: Make, beat: Beat) -> np.ndarray:
    """A beat: the gun's own sound, with a lead-in, a knock, and a settle."""
    vary = 1 + 0.03 * ((i * 2) % 5 - 2) / 2
    size = make.size * vary
    core = squeeze(drive(tilt(bands(core, 180), 2.0, -2.5, 500, 7_000), 7), -16, 2.5)
    src, a, b = make.knock[i % len(make.knock)]
    knock = decay(drive(kit.cut(src, a, b, hp=95, lp=1_300, speed=size), 9), 0.04, 0.008)
    src, a, b = CLACKS[i % len(CLACKS)]
    clack = decay(drive(kit.cut(src, a, b, hp=700, lp=9_000, speed=0.95 * size), 9), 0.028, 0.006)
    src, a, b = CLACKS[(i + 2) % len(CLACKS)]
    settle = decay(drive(kit.cut(src, a, b, hp=900, lp=9_000, speed=1.1 * size), 5), 0.022, 0.004)
    src, a, b = CLOTH[i % len(CLOTH)]
    cloth = swell(kit.cut(src, a, b, hp=250, lp=5_500), at + 0.02, 0.05, 0.1)
    src, a, b = RATTLES[i % len(RATTLES)]
    layers = [
        (0, 0, core),
        (0, make.weight + beat.knock_db, hit_at(knock, at + 0.002)),
        (0, beat.clack_db, hit_at(clack, at)),
        (0, beat.after_db, hit_at(settle, at + beat.after * (1 + 0.1 * (i % 3)))),
        (0, beat.cloth_db, cloth),
    ]
    if beat.lead > 0:
        rattle = squeeze(kit.cut(src, a, min(b, a + beat.lead + 0.04), hp=400, lp=6_000,
                                 speed=0.95 * size, fade=(0.015, 0.03)), -14, 4)
        layers.append((max(at - beat.lead, 0), beat.lead_db, rattle))
    x = mix(*layers)
    # Louder parts must not move the hit off its frame.
    return widen(kit, squeeze(drive(x, 3), -10, 2.2, attack=0.0015, release=0.03), -18, 0.2)


def register(gun: str, event: str, sources: tuple[weapons.Src, ...]) -> None:
    beat = BEATS[event]

    def make(kit: Kit) -> list[np.ndarray]:
        found = [(s, span) for s in sources for span in spans(kit, s)]
        # One from each recording in turn, so takes differ.
        by_source = [[f for f in found if f[0] == s] for s in sources]
        order = [group[k] for k in range(4) for group in by_source if k < len(group)][:4]
        takes = []
        for i in range(2 if event == "dry" else 4):
            src, span = order[i % len(order)]
            again = i // len(order)
            core = own(kit, src, span, event)
            if again:
                core = hit_at(resampled(core, 1 + 0.045 * again), weapons.FOLEY_ALIGN[event])
            takes.append(contact(kit, core, weapons.FOLEY_ALIGN[event], i + 3 * again, MAKES[gun], beat))
        return takes

    make.__doc__ = f"{gun}: {event.replace('_', ' ')}."
    sound(f"weapons/{gun}/foley/{event}", beat.lufs, peak=-0.8, longest=beat.longest, fade=0.06,
          timed=True, spread=2.5)(make)


for _gun, _table in weapons.FOLEY.items():
    for _event, _sources in _table.items():
        register(_gun, _event, _sources)


# --- The whole gun moving -------------------------------------------------------

# Seconds, size, how much it rattles (dB), how hard it lands in the hands (dB).
KINDS = {
    "pistol": (0.32, 1.25, -12.0, -11.0),
    "smg": (0.40, 1.1, -7.0, -8.0),
    "rifle": (0.48, 1.0, -6.0, -6.0),
    "shotgun": (0.50, 0.92, -8.0, -5.0),
    "sniper": (0.60, 0.9, -8.0, -5.0),
    "lmg": (0.72, 0.78, -4.0, -3.0),
    "launcher": (0.70, 0.7, -10.0, -2.0),
}


def moved(kit: Kit, i: int, kind: str, up: bool) -> np.ndarray:
    """A gun swung up into the hands, or put away: cloth, rattle, grip."""
    length, size, rattle_db, grip_db = KINDS[kind]
    size *= 1 + 0.03 * (i % 3 - 1)
    src, a, b = CLOTH[i % len(CLOTH)]
    cloth = swell(kit.cut(src, a, b, hp=220, lp=6_000, speed=size), length * 0.22, 0.06, 0.12)
    src, a, b = CLOTH[(i + 2) % len(CLOTH)]
    more = swell(kit.cut(src, a, b, hp=300, lp=7_000), 0.12, 0.05, 0.09)
    src, a, b = RATTLES[i % len(RATTLES)]
    rattle = squeeze(kit.cut(src, a, b, hp=350, lp=6_500, speed=0.92 * size), -14, 3)
    src, a, b = CLACKS[i % len(CLACKS)]
    grip = decay(drive(kit.cut(src, a, b, hp=400, lp=5_000, speed=0.8 * size), 7), 0.03)
    src, a, b = POLYMER[i % len(POLYMER)]
    palm = decay(drive(kit.cut(src, a, b, hp=100, lp=1_500, speed=size), 7), 0.035, 0.006)
    land = length * (0.55 if up else 0.2)
    layers = [(0, -3 if up else -1, cloth), (length * 0.4, -8, more),
              (land, grip_db, palm), (land + 0.004, grip_db - 3, grip)]
    if up:
        layers.append((land - 0.05, rattle_db - 3, rattle))
        layers.append((land + 0.09, grip_db - 8, grip))
    else:
        layers.append((0.02, rattle_db - 5, rattle))
    return widen(kit, squeeze(mix(*layers), -12, 2), -18, 0.2)


def register_kind(kind: str) -> None:
    length = KINDS[kind][0]

    def draw(kit: Kit) -> list[np.ndarray]:
        return [moved(kit, i, kind, True) for i in range(4)]

    def holster(kit: Kit) -> list[np.ndarray]:
        return [moved(kit, i + 1, kind, False) for i in range(4)]

    draw.__doc__ = f"A {kind} brought up."
    holster.__doc__ = f"A {kind} put away."
    sound(f"foley/draw_{kind}", -20.5, longest=length + 0.12, fade=0.1, spread=2.5)(draw)
    sound(f"foley/holster_{kind}", -22.5, longest=length, fade=0.1, spread=2.5)(holster)


for _kind in KINDS:
    register_kind(_kind)


@sound("foley/pin", -22.0, longest=0.4, fade=0.08, spread=2.5)
def pin(kit: Kit) -> list[np.ndarray]:
    """A grenade's pin: the split ring taken up, pulled free, and left ringing."""
    takes = []
    for i in range(4):
        src, a, b = ((880542, 6.020, 6.460), (880542, 3.500, 4.050), (170827, 34.940, 35.120), (508242, 11.230, 11.515))[i]
        ring = squeeze(kit.cut(src, a, b, hp=900, lp=11_000, speed=1.05), -20, 3)
        src, a, b = RATTLES[i]
        pull = squeeze(kit.cut(src, a, b, hp=700, lp=8_000, speed=1.2), -14, 3)
        src, a, b = POLYMER[i]
        fist = decay(kit.cut(src, a, b, hp=120, lp=1_800), 0.03)
        takes.append(widen(kit, squeeze(mix((0, -8, pull), (0.05, 0, unit(ring)), (0.05, -7, fist)), -18, 2.5), -18, 0.2))
    return takes
