#!/usr/bin/env python3
"""Draws Warehouse's Zombies plan (docs/media/warehouse-zombies-plan.png):
every zone, door price, window, spawn, and machine from the plan in
tools/warehouse_zombies_layout.py, over a top-down render of the map.

    uv run --with matplotlib --with pillow tools/warehouse_zombies_plan.py BASE.png \\
        --centre 4.5,2.5 --height 84 [--out docs/media/warehouse-zombies-plan.png]

BASE.png is an orthographic top-down render with the roof hidden (the editor
bridge's godot_render_view with pitch -90 and orthographic_size HEIGHT,
centred on CENTRE).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from PIL import Image  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warehouse_zombies_layout as plan  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

# Zone outlines (x0, z0, x1, z1) and colours.
ZONES = [
    ("", (17.15, -26.0, 44.0, -0.5), "#f2c94c"),
    ("production", (-16.8, -26.0, 17.15, -0.5), "#56ccf2"),
    ("hall", (-16.8, -0.5, 44.0, 33.0), "#6fcf97"),
    ("docks", (-17.2, 33.4, 44.4, 42.7), "#bb6bd9"),
    ("field", (-35.7, -37.7, 17.7, -26.4), "#eb5757"),
    ("field", (-35.7, -26.4, -17.2, -8.3), "#eb5757"),
]
LABELS = {
    "": (26.0, -13.0, "SHIFT OFFICE\n(start)"),
    "production": (0.0, -3.0, "PRODUCTION"),
    "hall": (12.0, 21.0, "STOCK HALL"),
    "docks": (31.0, 41.6, "DOCKS"),
    "field": (-26.0, -36.4, "THE FIELD"),
}
DRINK_NAMES = {
    "second_wind": "Second Wind",
    "quickload": "Quickload",
    "bulwark": "Bulwark",
    "hair_trigger": "Hair Trigger",
    "long_stride": "Long Stride",
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base")
    ap.add_argument("--centre", default="4.5,2.5")
    ap.add_argument("--height", type=float, default=84.0)
    ap.add_argument("--out", default=str(ROOT / "docs/media/warehouse-zombies-plan.png"))
    args = ap.parse_args()
    cx, cz = (float(v) for v in args.centre.split(","))
    img = Image.open(args.base).convert("RGB")
    w, h = img.size
    half_w = args.height * w / h / 2
    extent = [cx - half_w, cx + half_w, cz + args.height / 2, cz - args.height / 2]

    fig, ax = plt.subplots(figsize=(15, 14.5))
    ax.imshow(img, extent=extent)
    ax.imshow([[0]], extent=extent, cmap="gray", alpha=0.35, vmin=0, vmax=1)
    for zone, (x0, z0, x1, z1), colour in ZONES:
        ax.add_patch(Rectangle((x0, z0), x1 - x0, z1 - z0, fc=colour, alpha=0.16, ec=colour, lw=2))
    for zone, (x, z, text) in LABELS.items():
        colour = next(c for zz, _, c in ZONES if zz == zone)
        ax.text(x, z, text, color=colour, fontsize=15, weight="bold", ha="center", va="center",
                bbox=dict(fc="black", alpha=0.55, ec="none", pad=3))

    def tag(x, z, text, colour, marker, size=10, offset=(6, 5)):
        ax.plot(x, z, marker, color=colour, ms=size, mec="black", mew=1.2)
        ax.annotate(text, (x, z), xytext=offset, textcoords="offset points", fontsize=8.5, color="white",
                    weight="bold", bbox=dict(fc="black", alpha=0.6, ec="none", pad=1.5))

    for div in plan.DIVIDERS:
        if div.axis == "x":
            ax.plot([div.start, div.end], [div.fixed, div.fixed], color="#e0a060", lw=5, solid_capstyle="butt")
        else:
            ax.plot([div.fixed, div.fixed], [div.start, div.end], color="#e0a060", lw=5, solid_capstyle="butt")
    for d in plan.DOORS:
        ax.plot(d.x, d.z, "s", color="#ff4d4d", ms=13, mec="white", mew=1.5)
        zones = " + ".join(plan.ZONES[z] for z in d.zone.split(","))
        ax.annotate(f"{d.price}\n{d.kind} → {zones}", (d.x, d.z), xytext=(8, -18), textcoords="offset points",
                    fontsize=9, color="#ffdddd", weight="bold", bbox=dict(fc="#400", alpha=0.8, ec="none", pad=2))
    for wdw in plan.WINDOWS:
        ax.plot(wdw.x, wdw.z, "D", color="#c8a26a", ms=9, mec="black")
        ax.plot([wdw.spawn[0], wdw.x], [wdw.spawn[2], wdw.z], ":", color="#c8a26a", lw=1.5)
        ax.plot(wdw.spawn[0], wdw.spawn[2], "x", color="#ff7070", ms=7, mew=2)
    for name, pos, zone in plan.GROUND_SPAWNS:
        ax.plot(pos[0], pos[2], "x", color="#ff7070", ms=9, mew=2.5)
    for name, pos, zone in plan.HOUND_SPOTS:
        ax.plot(pos[0], pos[2], "^", color="#9ad0ff", ms=8, mec="black")
    for name, weapon, model, price, x, y, z, yaw in plan.WALL_WEAPONS:
        tag(x, z, f"{weapon.upper()} {price}", "#ffffff", "P", 11, (6, -16) if z < -26.3 else (6, 5))
    for key, x, y, z, yaw in plan.DRINKS:
        tag(x, z, DRINK_NAMES[key], "#ff9f1a", "o", 12)
    for i, (name, x, y, z, yaw) in enumerate(plan.CRATES):
        tag(x, z, "Crate (start)" if i == 0 else "Crate", "#d4b106", "h", 13)
    tag(plan.POWER_SWITCH[0], plan.POWER_SWITCH[2], "POWER", "#00ff88", "*", 20)
    tag(plan.FORGE[0], plan.FORGE[2], "FORGE", "#ff6a00", "*", 20)
    tag(plan.FENCE[1], plan.FENCE[3], "Electric fence 1000", "#40c4ff", "|", 16)
    for x, z, yaw in plan.PLAYER_STARTS:
        ax.plot(x, z, "o", color="#ffffff", ms=6, mec="black")

    legend = [
        ("s", "#ff4d4d", "door (price)"), ("D", "#c8a26a", "boarded window"), ("x", "#ff7070", "zombie spawn"),
        ("^", "#9ad0ff", "hound spot"), ("P", "#ffffff", "wall weapon"), ("o", "#ff9f1a", "drink"),
        ("h", "#d4b106", "crate spot"), ("o", "#ffffff", "player start"),
    ]
    for marker, colour, text in legend:
        ax.plot([], [], marker, color=colour, mec="black", label=text, ls="none", ms=9)
    ax.plot([], [], color="#e0a060", lw=5, label="pallet wall")
    ax.legend(loc="lower left", fontsize=10, framealpha=0.85)
    ax.set_xlim(-38, 47)
    ax.set_ylim(44, -40)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_title("Warehouse, Zombies: zones, doors, and machines (north up)", fontsize=14)
    fig.savefig(args.out, dpi=80, bbox_inches="tight")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
