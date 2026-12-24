"""The ground: collision, and what each part of the park is paved with."""

from playland.common import *  # noqa: F403
from playland.common import kit, plan  # noqa: F401


def build():
    kit.hull([(x, y, z) for x in (-75, 75) for z in (-75, 75) for y in (-1.5, 0)], "concrete")
    left = outline
    for zone, colour, stuff in ((Point(0, 0).buffer(13.2, 32), CREAM, "paving"), (box(-60, 27, 60, 50), "#d98760", "paving"),
                                (box(-60, -60, 60, -27), "#dcbc8c", "planks"), (box(-80, -80, 80, 80), "#e0c08a", "paving")):
        kit.flat(left.intersection(zone), 0, colour, stuff)
        left = left.difference(zone)
