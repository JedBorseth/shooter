"""The looks the lived-in pieces share."""

from __future__ import annotations

from lived_in.looks import look, shared

BARE = (0.30, 0.20, 0.115)
RUST = (0.10, 0.042, 0.018)


def pine(prn=None):  # fresh-cut to a few years old
    return look(f"pine{prn or ''}", "stained_pine", (0.30, 0.185, 0.095), chroma=0.6, size=0.9, rough=0.72, dirt=0.7, prn=prn)


def driftwood():  # grey, wet, salt-bleached
    return look("driftwood", "stained_pine", (0.155, 0.128, 0.098), chroma=0.35, contrast=1.5, size=0.7, rough=0.85, bump=1.6,
                worn=(0.27, 0.225, 0.17), wear=0.45, dirt=0.8)


def oak():  # dark furniture, polished once
    return look("oak", "wood_table_worn", (0.085, 0.042, 0.02), size=0.9, turn=1.5708, rough=0.42, worn=(0.24, 0.14, 0.07), wear=0.42, dirt=0.6)


def painted(name, colour, wear=0.5, rough=0.5, prn=None, chips=0.18):
    return look(f"painted_{name}{prn or ''}", "stained_pine", colour, chroma=0.1, contrast=0.35, size=0.9, rough=rough, bump=0.6,
                worn=BARE, wear=wear, wear_at=0.006, spots=(0.20, 0.14, 0.085), spot=chips, spot_wave=0.035, prn=prn)


def iron(name="iron", colour=(0.028, 0.027, 0.027), rust=0.35):  # cast iron, blacked
    return look(name, "green_metal_rust", colour, chroma=0.1, size=0.6, rough=0.5, metal=0.6, spots=RUST, spot=rust, spot_wave=0.05,
                worn=(0.16, 0.14, 0.12), wear=0.3, worn_metal=0.8, worn_rough=0.45)


def rusty():
    return look("rusty", "rust_coarse_01", (0.115, 0.048, 0.021), size=0.5, rough=0.92, bump=1.4, spots=(0.04, 0.02, 0.012), spot=0.4,
                worn=(0.22, 0.10, 0.045), wear=0.4)


def galvanised():
    return look("galvanised", None, (0.30, 0.31, 0.31), rough=0.48, metal=0.75, patchy=0.4, patch=0.04, spots=RUST, spot=0.22,
                worn=(0.12, 0.06, 0.03), wear=0.25)


def enamel(name, colour, rim=(0.012, 0.014, 0.02), chips=0.12):
    return look(f"enamel_{name}", None, colour, rough=0.18, patchy=0.08, worn=rim, wear=0.36, wear_at=0.003, worn_rough=0.5,
                spots=(0.03, 0.022, 0.018), spot=chips, spot_wave=0.022, spot_rough=0.6, dirt=0.45, soft=0.001)


def brass():
    return look("brass", None, (0.42, 0.27, 0.09), rough=0.38, metal=0.9, patchy=0.35, patch=0.03, spots=(0.10, 0.07, 0.035), spot=0.35, spot_wave=0.03)


def bottle(name, colour, label):
    return look(f"bottle_{name}", None, colour, rough=0.09, patchy=0.3, patch=0.05, grime=(0.09, 0.08, 0.065), dirt=0.3,
                prn=label, prn_wear=0.25, prn_rough=0.85, soft=0.0)


def paper(prn=None, colour=(0.40, 0.345, 0.25)):
    return look(f"paper_{prn or 'plain'}", None, colour, rough=0.92, patchy=0.12, dirt=0.35, dirt_at=0.02, prn=prn, prn_wear=0.0,
                prn_rough=0.92, soft=0.0)


def plastic(prn=None):
    """Fish-box plastic, pale: the pieces dye it."""
    return look(f"plastic{prn or ''}", None, (0.62, 0.62, 0.60), rough=0.5, patchy=0.16, patch=0.2, worn=(0.8, 0.8, 0.78), wear=0.4, wear_at=0.005,
                worn_rough=0.7, dirt=1.1, dirt_at=0.10, grime=(0.09, 0.075, 0.055), spots=(0.2, 0.18, 0.15), spot=0.16, spot_wave=0.05,
                prn=prn, prn_wear=0.55)


def cloth(name, asset, colour, size=0.35, rough=0.95, chroma=0.3, **more):
    return look(f"cloth_{name}", asset, colour, chroma=chroma, size=size, rough=rough, soft=0.0, **{"patchy": 0.25, "dirt": 0.7, "dirt_at": 0.05, **more})


def oilskin(name, colour):
    return look(f"oilskin_{name}", "terlenka", colour, chroma=0.05, size=0.4, rough=0.36, bump=0.7, patchy=0.22, patch=0.10,
                dirt=0.8, dirt_at=0.05, spots=tuple(c * 0.55 + 0.02 for c in colour), spot=0.18, spot_wave=0.06, spot_rough=0.6, soft=0.0, prn="coat", prn_wear=0.1, wrinkle=0.7)


def rubber():
    return look("rubber", None, (0.022, 0.022, 0.023), rough=0.75, patchy=0.4, patch=0.05, worn=(0.075, 0.07, 0.065), wear=0.35, dirt=0.6,
                grime=(0.07, 0.06, 0.05))


ROPE = lambda: shared("rope")  # noqa: E731
NET = lambda: shared("net")  # noqa: E731
CORE = lambda: shared("net_heap")  # noqa: E731
GLASS = lambda: shared("glass")  # noqa: E731
GREEN, ORANGE, BLUE = (0.07, 0.27, 0.185), (0.90, 0.22, 0.04), (0.06, 0.18, 0.42)
