"""The looks Playland's props share: this season's paint, clean but used. Colours are linear."""

from __future__ import annotations

from lived_in.looks import look

RED, YELLOW, BLUE, TEAL, PINK = (0.76, 0.03, 0.028), (0.95, 0.52, 0.03), (0.025, 0.19, 0.78), (0.01, 0.46, 0.37), (0.95, 0.15, 0.37)
ORANGE, PURPLE, GREEN, CREAM, WHITE = (0.95, 0.26, 0.03), (0.26, 0.08, 0.65), (0.08, 0.45, 0.07), (0.86, 0.76, 0.55), (0.84, 0.83, 0.80)
NAVY, BLACK, STEEL, GOLD = (0.016, 0.036, 0.10), (0.02, 0.02, 0.022), (0.42, 0.43, 0.44), (0.80, 0.50, 0.12)


def gloss(name, colour, prn=None, wear=0.12, rough=0.22):
    """Fibreglass or enamel in a fairground colour, edges a little rubbed. One pale `gloss` part dyed by
    `tint` serves several colours."""
    return look(f"gloss_{name}{prn or ''}", None, colour, rough=rough, patchy=0.05, patch=0.3, worn=tuple(0.5 * c + 0.3 for c in colour),
                wear=wear, wear_at=0.004, worn_rough=0.5, dirt=0.35, dirt_at=0.05, grime=(0.08, 0.065, 0.05), prn=prn, prn_wear=0.04, prn_rough=0.3)


def powder(name, colour, prn=None):
    """Powder-coated steel: rails, frames, posts."""
    return look(f"powder_{name}{prn or ''}", None, colour, rough=0.45, patchy=0.06, patch=0.2, worn=(0.35, 0.33, 0.31), wear=0.16,
                worn_metal=0.7, worn_rough=0.45, dirt=0.4, prn=prn, prn_wear=0.05)


def steel(rough=0.3):
    """Stainless: food carts, counters, lap bars."""
    return look(f"stainless_{rough}", None, (0.52, 0.53, 0.54), rough=rough, metal=0.95, patchy=0.12, patch=0.08, dirt=0.35)


def chrome():
    return look("chrome", None, (0.72, 0.73, 0.75), rough=0.12, metal=1.0, patchy=0.06, patch=0.05, dirt=0.25)


def rubber(name="rubber", colour=(0.022, 0.022, 0.024)):
    return look(name, None, colour, rough=0.78, patchy=0.25, patch=0.1, worn=tuple(c * 2 + 0.02 for c in colour), wear=0.25, dirt=0.6, grime=(0.09, 0.08, 0.065))


def plastic(name, colour, prn=None, rough=0.42):
    return look(f"plastic_{name}{prn or ''}", None, colour, rough=rough, patchy=0.05, patch=0.2, dirt=0.4, prn=prn, prn_wear=0.03, prn_rough=rough)


def vinyl(name, colour):
    """Padded seats."""
    return look(f"vinyl_{name}", "brown_leather", colour, chroma=0.0, contrast=0.4, size=0.5, rough=0.42, bump=0.5, dirt=0.5)


def plush(name, colour):
    """A soft toy's fur."""
    return look(f"plush_{name}", "knitted_fleece", colour, chroma=0.0, contrast=0.5, size=0.16, rough=0.97, bump=1.5, patchy=0.1, dirt=0.5, dirt_at=0.04,
                grime=tuple(c * 0.25 for c in colour), soft=0.0)


def wood(name, colour, prn=None):
    """Painted boards."""
    return look(f"wood_{name}{prn or ''}", "stained_pine", colour, chroma=0.1, contrast=0.35, size=0.9, rough=0.5, bump=0.5, worn=(0.45, 0.32, 0.19),
                wear=0.25, wear_at=0.005, dirt=0.5, prn=prn, prn_wear=0.06)


def timber():
    """Varnished slats."""
    return look("timber", "stained_pine", (0.42, 0.22, 0.09), chroma=0.7, size=0.9, rough=0.4, bump=0.6, dirt=0.6)


def printed(prn, rough=0.35, colour=(0.8, 0.8, 0.78)):
    """A face that is all print: posters, screens, menus."""
    return look(f"printed_{prn}", None, colour, rough=rough, patchy=0.02, dirt=0.2, prn=prn, prn_wear=0.0, prn_rough=rough, soft=0.0)
