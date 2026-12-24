"""Playland's rides: the carousel's gallopers (tools/park_props/horses.py), the bumper cars and what
their workshop keeps."""

from __future__ import annotations

from lived_in import bake
from park_props import dodgems, horses

# The horses are looked at from closest; the frame and the tyre are plain.
CLOSE = {"_hide": 1.4, "_hair": 1.25, "_seat": 1.2, "_leather": 1.2, "_gilding": 1.1, "_gems": 1.2, "_twist": .8, "bumper_chassis": .62, "bumper_ring": .7, "_primer": .85,
         **{f"_blanket_{n}": 1.45 for n in horses.WEARS}}
_moved = bake.moved


def dyed(surface, at, turn, tint):
    """A clone's `tint` may also be a function from its corners to their dyes: socks, dapples, points."""
    if callable(tint):
        surface, tint = {**surface, "col": surface["col"] * tint(surface["co"])}, (1, 1, 1)
    return _moved(surface, at, turn, tint)


bake.moved = dyed


def prints(folder):
    horses.print_blankets(folder)
    dodgems.print_numbers(folder)


def fill(kit, want):
    horses.horses(kit, want)
    dodgems.cars(kit, want)
