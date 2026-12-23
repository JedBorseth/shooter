"""The match talking: stings, objective calls, countdowns, medals, and menus.

One identity, so a player learns it like a language. Everything is in D, played
by real brass, drums, and struck steel:

- **ours** climbs a fourth onto D (A, D); **theirs** falls from D a semitone at
  a time; **contested** rocks between D and E flat; **news** is one D;
- the bigger the moment the more joins in: steel alone for a menu, steel and a
  drum for a call, brass for a round, the whole section for the match;
- each opens on a strike inside 10 ms, has its pitch above 250 Hz (laptop
  speakers play it, gunfire does not cover it), and is out of the way fast.
"""

from __future__ import annotations

import numpy as np

from sfx.engine import (
    RATE, Kit, bands, decay, drive, mix, noise, ring, sound, squeeze, tilt, tone, unit, widen,
)

# Recorded notes: (recording, its pitch in Hz, where it starts).
SHORT = ((374000, 174.31, 0.040), (374248, 174.31, 0.020), (373238, 147.0, 0.025))
LONG = ((374271, 174.31, 0.050), (373269, 147.49, 0.055), (374031, 174.31, 0.035), (374161, 350.0, 0.020))
BASS = 373099  # a contrabass section's short bow, G1 (49.33 Hz)

NOTES = {n: i for i, n in enumerate(("C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"))}


def hz(name: str) -> float:
    """``"D3"`` in Hz."""
    return 440.0 * 2 ** ((NOTES[name[:-1]] + 12 * (int(name[-1]) + 1) - 69) / 12)


def note(kit: Kit, source: tuple[int, float, float], name: str, length: float, detune: float = 0.0) -> np.ndarray:
    src, base, at = source
    speed = hz(name) / base * 2 ** (detune / 1200)
    end = min(at + length * speed, len(kit.recording(src)) / RATE - 0.01)
    return kit.cut(src, at, end, hp=70, speed=speed, fade=(0.004, length * 0.6))


def brass(kit: Kit, name: str, length: float, edge: float = 10.0, long: bool | None = None) -> np.ndarray:
    """A section on one note: three players, a touch apart in tune and time."""
    long = length > 0.45 if long is None else long
    players = LONG[:3] if long else SHORT
    parts = [(0.004 * i, -1.5 * i, note(kit, p, name, length, (0, 6, -7)[i])) for i, p in enumerate(players)]
    if not long:
        parts.append((0.0, -7, decay(note(kit, LONG[0], name, length, 3), length * 0.5)))
    x = squeeze(tilt(drive(mix(*parts), edge), -3, 6, 160, 1_100), -12, 2)
    # Hit and fall away: a held note at full level is an organ, not a sting.
    t = np.arange(len(x)) / RATE
    return unit(x * (0.32 + 0.68 * np.exp(-t / 0.13)) * np.exp(-t / max(length, 0.2)))


def chord(kit: Kit, names: str, length: float, edge: float = 10.0) -> np.ndarray:
    return unit(mix(*((0.003 * i, -1.0 * i, brass(kit, n, length, edge)) for i, n in enumerate(names.split()))))


def drum(kit: Kit, low: float = 1.0) -> np.ndarray:
    """The big drum: a frame drum's weight, a timpani's stroke, a room."""
    skin = decay(kit.cut(345636, 0.0, 1.2, hp=38, lp=1_800, speed=low), 0.28, 0.03)
    stroke = decay(kit.cut(573282, 0.008, 1.0, hp=90, lp=6_000, speed=0.9 * low), 0.2, 0.02)
    slap = decay(kit.cut(375438, 0.0, 0.25, hp=300, lp=7_000, speed=0.8 * low), 0.04)
    x = mix((0, -2, skin), (0, 0, stroke), (0, -9, slap), (0, -11, tone(0.7, 110 * low, 48, 0.03, 0.2)))
    return squeeze(drive(x, 7), -14, 2.5)


def steel(kit: Kit, name: str = "D6", length: float = 0.5, soft: float = 0.0) -> np.ndarray:
    """A struck plate tuned to the key: a real anvil's edge on a pure ring."""
    f = hz(name)
    k = length / 0.5
    body = ring(length, ((f, 0, 0.11 * k), (f * 1.5, -7, 0.08 * k), (f * 2.01, -5, 0.06 * k), (f * 3.02, -11, 0.035 * k)), 0.0008)
    edge = decay(kit.cut(270588, 0.415, 0.60, hp=1_800, lp=9_000 - 3_000 * soft), 0.016)
    return mix((0, 0, body), (0, -7 - 5 * soft, edge))


def rise(kit: Kit, length: float) -> np.ndarray:
    """A crash cymbal and air played backwards, up to the hit."""
    crash = tilt(kit.cut(373429, 0.0, max(length, 0.5), hp=250, lp=11_000), 0, 8)[: int(length * RATE)]
    rng = np.random.default_rng(int(length * 100))
    air = unit(bands(rng.standard_normal(len(crash)), 500, 7_000))
    t = np.linspace(0, 1, len(crash))
    return unit(crash[::-1]) * t**2 + 0.35 * air * t**4


def snare(kit: Kit, length: float) -> np.ndarray:
    """A snare roll that swells into its last stroke."""
    x = kit.cut(375421, 2.75 - length, 2.75, hp=180, lp=10_000)
    return x * np.linspace(0.12, 1, len(x)) ** 1.6


def impact(kit: Kit, low: float = 1.0) -> np.ndarray:
    """The drum, the boom under it, and steel over it: the match's full stop."""
    boom = decay(kit.cut(816376, 0.0, 2.2, hp=32, lp=900, speed=0.9 * low), 0.6, 0.1)
    plate = decay(kit.cut(806649, 23.45, 23.79, hp=350, lp=7_000, speed=0.8 * low), 0.12)
    rng = np.random.default_rng(5)
    return mix((0, 0, drum(kit, low)), (0, -7, boom), (0, -7, plate), (0, -13, noise(rng, 0.5, 900, 8_000, 0.09)))


def hall(kit: Kit, x: np.ndarray, room_db: float = -9.0) -> np.ndarray:
    return squeeze(widen(kit, tilt(x, -5, 4, 110, 600), room_db, 0.95), -8, 1.7, release=0.12)


def one(x: np.ndarray) -> list[np.ndarray]:
    return [x]


# --- The match ---------------------------------------------------------------------


@sound("ui/intro", -15.5, longest=4.4, fade=1.3, single=True, timed=True)
def intro(kit: Kit) -> list[np.ndarray]:
    """The intro: a pulse under the camera's move, a rise, and the drop at 3.05 s."""
    drop = 3.05
    pulse = [(0.05 + 0.75 * i, -13 + 2 * i, mix((0, 0, drum(kit, 0.85)), (0, -6, brass(kit, "D2", 0.34, 13)))) for i in range(4)]
    bed = brass(kit, "D2", 2.7, 14, long=True)[::-1]
    x = mix((0.1, -14, bed), *pulse, (drop - 1.4, -9, rise(kit, 1.4)), (drop - 0.75, -13, snare(kit, 0.75)),
            (drop, 1, impact(kit, 0.9)), (drop, -3, chord(kit, "D2 D3 A3", 1.2, 14)), (drop, -12, steel(kit, "D5", 1.0)))
    return one(hall(kit, x))


@sound("ui/match_start", -14.0, longest=2.4, fade=0.8, single=True)
def match_start(kit: Kit) -> list[np.ndarray]:
    """Weapons free: the strike, and the section climbing A to D."""
    x = mix((0, 0, impact(kit)), (0.0, -4, brass(kit, "A2", 0.26, 13)), (0.0, -8, steel(kit, "A5")),
            (0.19, -3, drum(kit, 1.1)), (0.19, 0, chord(kit, "D3 D2 A3", 1.1, 13)), (0.19, -10, steel(kit, "D6", 0.9)))
    return one(hall(kit, x))


@sound("ui/round_start", -15.0, longest=1.5, fade=0.5, single=True)
def round_start(kit: Kit) -> list[np.ndarray]:
    """A round goes live: the same climb, short."""
    x = mix((0, -1, drum(kit)), (0, -4, brass(kit, "A2", 0.2, 12)), (0.14, 0, drum(kit, 1.12)),
            (0.14, -1, chord(kit, "D3 D2", 0.42, 12)), (0.14, -9, steel(kit, "D6", 0.6)))
    return one(hall(kit, x, -10))


@sound("ui/win", -13.0, longest=4.6, fade=1.6, single=True)
def win(kit: Kit) -> list[np.ndarray]:
    """Victory: the climb played out in full, and D major held."""
    x = mix((0, 1, impact(kit)), (0, -2, chord(kit, "D3 D2", 0.30, 13)), (0.26, -4, drum(kit, 1.1)),
            (0.26, -2, chord(kit, "F#3 D3", 0.28, 13)), (0.50, -4, drum(kit, 1.2)), (0.50, -2, chord(kit, "A3 D3", 0.28, 13)),
            (0.52, -13, snare(kit, 0.36)), (0.88, 1, impact(kit, 0.95)), (0.88, 1, chord(kit, "D4 D3 A3 F#3 D2", 2.5, 12)),
            (0.88, -9, steel(kit, "D6", 1.6)), (0.88, -13, steel(kit, "A6", 1.2)))
    return one(hall(kit, x, -7))


@sound("ui/loss", -13.5, longest=4.4, fade=1.6, single=True)
def loss(kit: Kit) -> list[np.ndarray]:
    """Defeat: down from D by steps, and an empty fifth at the bottom."""
    x = mix((0, 0, impact(kit, 0.9)), (0, -1, chord(kit, "D3 D2", 0.42, 12)), (0.42, -4, drum(kit, 0.9)),
            (0.42, -2, chord(kit, "C3 C2", 0.42, 12)), (0.84, -4, drum(kit, 0.85)), (0.84, -2, chord(kit, "Bb2 F3", 0.5, 12)),
            (1.34, 0, impact(kit, 0.75)), (1.34, 0, chord(kit, "A2 E3 A3 D2", 2.2, 9)), (1.34, -14, steel(kit, "A4", 1.6, 1)))
    return one(hall(kit, x, -7))


@sound("ui/draw", -14.0, longest=3.4, fade=1.2, single=True)
def draw(kit: Kit) -> list[np.ndarray]:
    """A draw: neither up nor down, a suspended fourth left hanging."""
    x = mix((0, 0, impact(kit)), (0, -1, chord(kit, "D3 D2", 0.36, 12)), (0.36, -3, drum(kit)),
            (0.36, 0, chord(kit, "G3 D3 A3 D2", 1.9, 11)), (0.36, -12, steel(kit, "G5", 1.2)))
    return one(hall(kit, x, -8))


@sound("ui/round_win", -14.0, longest=2.3, fade=0.8, single=True)
def round_win(kit: Kit) -> list[np.ndarray]:
    """A round won: A, then D major."""
    x = mix((0, 0, drum(kit)), (0, -2, chord(kit, "A2 A3", 0.22, 13)), (0.18, 1, impact(kit)),
            (0.18, 0, chord(kit, "D3 F#3 A3 D4", 1.1, 12)), (0.18, -9, steel(kit, "D6", 0.9)))
    return one(hall(kit, x, -9))


@sound("ui/round_loss", -14.0, longest=2.3, fade=0.8, single=True)
def round_loss(kit: Kit) -> list[np.ndarray]:
    """A round lost: D, down a semitone at a time, then the floor."""
    x = mix((0, 0, drum(kit)), (0, -2, chord(kit, "D3 F3", 0.22, 13)), (0.2, -3, drum(kit, 0.9)),
            (0.2, -2, chord(kit, "C#3 E3", 0.22, 13)), (0.4, 0, impact(kit, 0.8)), (0.4, 0, chord(kit, "C3 G2 Eb3", 1.0, 11)),
            (0.4, -13, steel(kit, "C5", 0.8, 1)))
    return one(hall(kit, x, -9))


@sound("ui/halftime", -14.5, longest=2.0, fade=0.7, single=True)
def halftime(kit: Kit) -> list[np.ndarray]:
    """Halftime: two strikes and a held D."""
    x = mix((0, 0, impact(kit)), (0, -1, chord(kit, "D3 A2", 0.3, 12)), (0.3, 0, impact(kit)),
            (0.3, 0, chord(kit, "D3 A3 D2", 0.9, 12)), (0.3, -10, steel(kit, "A5", 0.8)))
    return one(hall(kit, x, -9))


@sound("ui/time_warning", -14.0, longest=1.5, fade=0.5, single=True)
def time_warning(kit: Kit) -> list[np.ndarray]:
    """Time running out: three hard strikes, the last one held."""
    x = mix(*((0.16 * i, -3 + 1.5 * i, mix((0, 0, drum(kit, 1.1)), (0, -1, brass(kit, "D3", 0.15, 15)),
                                            (0, -4, steel(kit, "D6", 0.3)))) for i in range(2)),
            (0.32, 0, impact(kit)), (0.32, 0, chord(kit, "D3 Eb3 D4", 0.55, 14)), (0.32, -4, steel(kit, "Eb6", 0.6)))
    return one(hall(kit, x, -10))


@sound("ui/count", -18.5, longest=0.32, fade=0.12, single=True, wav=False)
def count(kit: Kit) -> list[np.ndarray]:
    """One second of the countdown: a steel tick on a small drum."""
    return one(widen(kit, mix((0, 0, steel(kit, "D6", 0.22)), (0, -5, decay(drum(kit, 1.5), 0.05)),
                              (0, -8, brass(kit, "D3", 0.1, 12))), -15, 0.3))


@sound("ui/count_last", -16.5, longest=0.6, fade=0.3, single=True)
def count_last(kit: Kit) -> list[np.ndarray]:
    """The last second before the start: the tick a fifth up, breathing in."""
    pull = rise(kit, 0.5)
    return one(widen(kit, mix((0, 0, steel(kit, "A6", 0.3)), (0, -4, decay(drum(kit, 1.4), 0.06)),
                              (0, -6, brass(kit, "A3", 0.12, 12)), (0.05, -12, pull)), -15, 0.3))


@sound("ui/clock", -20.0, longest=0.2, fade=0.08, single=True)
def clock(kit: Kit) -> list[np.ndarray]:
    """A match's last ten seconds: a dry double tick that never covers a step."""
    a, b = steel(kit, "D6", 0.12), steel(kit, "A5", 0.12)
    return one(mix((0, 0, a), (0.075, -5, b), (0, -9, decay(drum(kit, 1.8), 0.02))))


# --- Objectives ---------------------------------------------------------------------


@sound("ui/objective_ours", -15.0, longest=1.0, fade=0.35, single=True)
def objective_ours(kit: Kit) -> list[np.ndarray]:
    """We took it: A up to D."""
    x = mix((0, -3, drum(kit, 1.2)), (0, -2, brass(kit, "A3", 0.15, 13)), (0, -5, steel(kit, "A5", 0.3)),
            (0.12, 0, drum(kit, 1.05)), (0.12, 0, brass(kit, "D4", 0.34, 13)), (0.12, -3, steel(kit, "D6", 0.6)))
    return one(hall(kit, x, -11))


@sound("ui/objective_theirs", -15.0, longest=1.0, fade=0.35, single=True)
def objective_theirs(kit: Kit) -> list[np.ndarray]:
    """They took it: D down to B flat, low and hard."""
    x = mix((0, -3, drum(kit, 1.0)), (0, -2, brass(kit, "D3", 0.15, 15)), (0, -9, steel(kit, "D5", 0.3, 1)),
            (0.12, 0, drum(kit, 0.85)), (0.12, 0, chord(kit, "Bb2 E3", 0.34, 15)), (0.12, -9, steel(kit, "Bb4", 0.5, 1)))
    return one(hall(kit, x, -11))


@sound("ui/objective_lost", -15.5, longest=0.95, fade=0.35, single=True)
def objective_lost(kit: Kit) -> list[np.ndarray]:
    """We lost our hold on it: D, C sharp, C."""
    x = mix((0, -2, drum(kit)), *((0.09 * i, -2, brass(kit, n, 0.13 if i < 2 else 0.3, 13)) for i, n in enumerate(("D3", "C#3", "C3"))),
            (0.18, -1, drum(kit, 0.9)), (0.18, -10, steel(kit, "C5", 0.4, 1)))
    return one(hall(kit, x, -12))


@sound("ui/objective_contested", -16.5, longest=0.6, fade=0.2, single=True)
def objective_contested(kit: Kit) -> list[np.ndarray]:
    """Both sides on it: D and E flat, twice."""
    x = mix(*((0.085 * i, -1.0 * (i // 2), mix((0, 0, steel(kit, n, 0.16)), (0, -3, brass(kit, m, 0.1, 13)),
                                               (0, -8, decay(drum(kit, 1.5), 0.04))))
              for i, (n, m) in enumerate((("D6", "D3"), ("Eb6", "Eb3"), ("D6", "D3"), ("Eb6", "Eb3")))))
    return one(widen(kit, x, -14, 0.4))


@sound("ui/objective_new", -15.0, longest=1.1, fade=0.4, single=True)
def objective_new(kit: Kit) -> list[np.ndarray]:
    """A new objective: one D, struck twice in three octaves."""
    x = mix((0, -3, drum(kit, 1.1)), (0, -2, brass(kit, "D3", 0.12, 13)), (0, -3, steel(kit, "D6", 0.25)),
            (0.13, 0, impact(kit)), (0.13, 0, chord(kit, "D3 D4", 0.4, 13)), (0.13, -3, steel(kit, "D6", 0.7)))
    return one(hall(kit, x, -11))


@sound("ui/objective_note", -17.5, longest=0.6, fade=0.25, single=True)
def objective_note(kit: Kit) -> list[np.ndarray]:
    """Word of an objective (moving soon, bomb down, a flag gone neutral)."""
    x = mix((0, 0, steel(kit, "A5", 0.3)), (0, -4, decay(drum(kit, 1.3), 0.06)), (0, -6, brass(kit, "A2", 0.1, 12)),
            (0.11, -3, steel(kit, "A5", 0.4)))
    return one(widen(kit, x, -13, 0.5))


@sound("ui/hardpoint_call", -15.0, longest=0.8, fade=0.3, single=True)
def hardpoint_call(kit: Kit) -> list[np.ndarray]:
    """An objective call for a view that only pitches one sound up and down."""
    x = mix((0, 0, drum(kit, 1.15)), (0, 0, brass(kit, "D3", 0.24, 13)), (0, -2, steel(kit, "D6", 0.5)),
            (0.09, -4, steel(kit, "A5", 0.3)))
    return one(hall(kit, x, -12))


@sound("ui/charge_planted", -14.0, longest=2.2, fade=0.8, single=True)
def charge_planted(kit: Kit) -> list[np.ndarray]:
    """The bomb is down: the strike, and an alarm on two notes."""
    alarm = [(0.22 + 0.17 * i, -4 - i, mix((0, 0, steel(kit, n, 0.3)), (0, -4, brass(kit, m, 0.14, 15))))
             for i, (n, m) in enumerate((("D6", "D3"), ("Ab5", "Ab2"), ("D6", "D3"), ("Ab5", "Ab2")))]
    x = mix((0, 1, impact(kit, 0.85)), (0, 0, chord(kit, "D2 D3 Ab3", 0.8, 15)), *alarm)
    return one(hall(kit, x, -9))


@sound("ui/lead", -17.0, longest=0.7, fade=0.3, single=True)
def lead(kit: Kit) -> list[np.ndarray]:
    """Our side goes in front: the climb on steel alone."""
    x = mix((0, -2, steel(kit, "A5", 0.25)), (0.09, 0, steel(kit, "D6", 0.5)), (0.09, -5, decay(drum(kit, 1.2), 0.08)),
            (0.09, -5, brass(kit, "D3", 0.18, 11)))
    return one(widen(kit, x, -12, 0.6))


@sound("ui/lead_lost", -17.0, longest=0.7, fade=0.3, single=True)
def lead_lost(kit: Kit) -> list[np.ndarray]:
    """Their side goes in front: the same two notes the other way."""
    x = mix((0, -2, steel(kit, "D6", 0.25)), (0.09, 0, steel(kit, "Ab5", 0.5)), (0.09, -5, decay(drum(kit, 0.95), 0.08)),
            (0.09, -4, brass(kit, "Ab2", 0.18, 13)))
    return one(widen(kit, x, -12, 0.6))


@sound("ui/match_point", -14.5, longest=1.9, fade=0.7, single=True)
def match_point(kit: Kit) -> list[np.ndarray]:
    """One more wins it, or you are the last one left: a strike and a held breath."""
    x = mix((0, 1, impact(kit, 0.9)), (0, 0, chord(kit, "D3 F3 D2", 0.24, 14)), (0.24, -3, chord(kit, "D3 F3 A2", 1.0, 10)),
            (0.24, -12, steel(kit, "F5", 0.9)), (0.5, -10, decay(drum(kit, 0.8), 0.12)), (0.72, -12, decay(drum(kit, 0.8), 0.12)))
    return one(hall(kit, x, -8))


@sound("ui/report", -17.5, longest=1.3, fade=0.6, single=True)
def report(kit: Kit) -> list[np.ndarray]:
    """The after-action report: a shutter of steel, landing at 0.18 s."""
    slide_ = kit.cut(507466, 0.230, 0.515, hp=300, lp=6_000, speed=0.9)
    x = mix((0, -8, slide_), (0.16, 0, decay(drum(kit), 0.16)), (0.16, -4, chord(kit, "D3 A3", 0.4, 9)),
            (0.16, -5, steel(kit, "D6", 0.6)))
    return one(hall(kit, x, -10))


# --- Medals and menus ------------------------------------------------------------------


def medal_of(kit: Kit, notes: str, step: float, length: float) -> np.ndarray:
    names = notes.split()
    coin = decay(kit.cut(270589, 0.280, 0.55, hp=2_200, lp=11_000, speed=1.15), 0.03)
    layers = [(step * i, -4.0 + 4.0 * i / max(len(names) - 1, 1), steel(kit, n, length if i == len(names) - 1 else 0.2))
              for i, n in enumerate(names)]
    last = step * (len(names) - 1)
    return widen(kit, mix(*layers, (last, -9, coin), (0, -9, decay(drum(kit, 1.6), 0.03))), -13, 0.6)


@sound("ui/medal", -17.0, longest=0.75, fade=0.35, single=True)
def medal(kit: Kit) -> list[np.ndarray]:
    """A medal: D and the A above it, quick."""
    return one(medal_of(kit, "D6 A6", 0.055, 0.55))


@sound("ui/medal_multi", -16.0, longest=0.95, fade=0.45, single=True)
def medal_multi(kit: Kit) -> list[np.ndarray]:
    """Kills in quick succession: the medal run up a D chord."""
    x = medal_of(kit, "D6 F#6 A6 D7", 0.05, 0.7)
    return one(mix((0, 0, x), (0.15, -10, brass(kit, "D4", 0.25, 11))))


@sound("ui/medal_streak", -15.5, longest=1.2, fade=0.5, single=True)
def medal_streak(kit: Kit) -> list[np.ndarray]:
    """A kill streak: brass and steel, the climb with weight under it."""
    x = mix((0, -5, medal_of(kit, "A5 D6 A6", 0.075, 0.8)), (0, -6, drum(kit, 1.2)), (0.0, -5, brass(kit, "A3", 0.12, 13)),
            (0.15, -3, drum(kit)), (0.15, -2, chord(kit, "D3 A3 D4", 0.4, 12)))
    return one(hall(kit, x, -12))


@sound("ui/hover", -28.0, peak=-8, longest=0.06, fade=0.03, single=True)
def hover(kit: Kit) -> list[np.ndarray]:
    """The cursor over a button: the smallest tick there is."""
    tick = decay(kit.cut(796605, 0.840, 0.90, hp=1_200, lp=8_000, speed=1.5), 0.006)
    return one(mix((0, 0, tick), (0, -8, ring(0.05, ((hz("D7"), 0, 0.010), (hz("A7"), -6, 0.006))))))


@sound("ui/click", -21.5, peak=-3, longest=0.16, fade=0.07, single=True)
def click(kit: Kit) -> list[np.ndarray]:
    """Yes: a switch thrown, with D on it."""
    switch = decay(drive(kit.cut(796605, 0.840, 1.03, hp=250, lp=7_000, speed=1.1), 7), 0.02, 0.004)
    return one(mix((0, 0, switch), (0.002, -7, steel(kit, "D6", 0.14)), (0, -6, tone(0.07, 210, 95, 0.012, 0.018))))


@sound("ui/back", -22.5, peak=-4, longest=0.16, fade=0.07, single=True)
def back(kit: Kit) -> list[np.ndarray]:
    """No, or out: the same switch let go, a fifth lower."""
    switch = decay(drive(kit.cut(796605, 0.840, 1.03, hp=200, lp=4_500, speed=0.85), 7), 0.02, 0.004)
    return one(mix((0, 0, switch), (0.002, -8, steel(kit, "G5", 0.14, 1)), (0, -6, tone(0.07, 150, 75, 0.012, 0.018))))


@sound("ui/equip", -19.5, peak=-2, longest=0.4, fade=0.15, single=True)
def equip(kit: Kit) -> list[np.ndarray]:
    """A gun or a class chosen: hands on a rifle, and D."""
    clack = decay(drive(kit.cut(719241, 12.225, 12.335, hp=500, lp=8_000, speed=0.9), 7), 0.04)
    palm = decay(drive(kit.cut(333516, 13.230, 13.310, hp=110, lp=1_600), 7), 0.03)
    seat = decay(drive(kit.cut(456195, 8.245, 8.395, hp=500, lp=8_000), 7), 0.03)
    return one(widen(kit, mix((0, -4, clack), (0.075, 0, seat), (0.075, -4, palm), (0.08, -12, steel(kit, "D6", 0.25))), -16, 0.3))
