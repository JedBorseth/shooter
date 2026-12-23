"""What fills Saffron's shell: cover, goods, lamps, cables, sand, and signs.

tools/saffron_layout.py puts up the buildings and says where cover stands
(COVER); this gives each piece its shape. No dependencies.
"""

from __future__ import annotations

import saffron_layout as L
from slamcity_layout import deco


def build():
    for name, ((x0, x1, z0, z1), h, surface, y) in L.COVER.items():
        look = {"metal": "st_blue", "concrete": "ashlar", "dirt": "sandbag"}.get(surface, "tb_bare")
        deco(x0, x1, y, y + h, z0, z1, look, bevel=0.03)
