"""Merges two or more bakes of one scene's lightmap into the first: each texel
takes the brighter.

On macOS the lightmapper loses the lamp light of a few squares of the atlas at
random when the GPU drops one of its jobs, and a lost square is always darker
than a whole one. A second bake loses other squares, so the brighter of the two
is right in both. tools/bake_lightmaps.sh runs it there; the bakes must come
from the same scene, so that their atlases are laid out alike.

    uv run --with OpenEXR --with numpy python tools/merge_lightmaps.py scene.exr other.exr ...
"""

import sys

import numpy as np
import OpenEXR

TILE = 64


def main(paths: list[str]) -> None:
    first = OpenEXR.File(paths[0], separate_channels=True)
    channels = first.channels()
    names = [n for n in channels if n in ("R", "G", "B")]
    stack = np.stack([channels[n].pixels for n in names], -1).astype(np.float32)
    for path in paths[1:]:
        others = OpenEXR.File(path, separate_channels=True).channels()
        other = np.stack([others[n].pixels for n in names], -1).astype(np.float32)
        if other.shape != stack.shape:
            raise SystemExit(f"{path} is laid out otherwise ({other.shape}, {stack.shape}): bake both from one scene")
        lost = []
        for a, b in ((stack, other), (other, stack)):
            h, w = a.shape[0] // TILE, a.shape[1] // TILE
            mean = [np.minimum(x[: h * TILE, : w * TILE], 1.0).reshape(h, TILE, w, TILE, -1).mean((1, 3, 4)) for x in (a, b)]
            lost.append(int((mean[0] < mean[1] * 0.7 - 0.002).sum()))
        print(f"merge_lightmaps: {lost[0]} squares of {TILE} px dark in the first, {lost[1]} in {path}")
        stack = np.maximum(stack, other)
    for i, name in enumerate(names):
        channels[name].pixels = stack[..., i].astype(channels[name].pixels.dtype)
    header = first.header()
    OpenEXR.File(header, {n: channels[n].pixels for n in channels}).write(paths[0])


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1:])
