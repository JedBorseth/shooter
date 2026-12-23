"""The two leaf atlases of the overgrowth (tools/build_plants.py imports this).

Sprays, tufts, moss and seaweed are composited at four times their final size
from CC0 scans of single leaves and blades (ambientCG and Poly Haven, listed in
SOURCES), each leaf turned, foreshortened, toned and shading the ones under it.

The alpha is a signed distance to the leaf's edge, 0.5 on the edge itself, not
the coverage a scan ships with: it magnifies to a smooth edge a metre away. At
a distance averaging the mipmaps thins narrow leaves out until grass breaks
into dots, so each tile also gets a `thin`: how much the cut-off must drop per
mipmap level for the tile to keep covering the area it covers up close
(godot/shaders/foliage.gdshader reads it from the vertices).
"""

from __future__ import annotations

import io
import json
import math
import multiprocessing
import urllib.request
import zipfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

CACHE = Path.home() / ".cache/shooter-plants"
USER_AGENT = "shooter-asset-pipeline"
SIZE = 1024
SS = 4  # supersampling of the composited tiles
WORKERS = 4
SPREAD = 5.0  # pixels the alpha's distance field reaches on each side of an edge

# Scans used, all CC0.
AMBIENTCG = ("LeafSet010", "LeafSet012", "LeafSet013", "LeafSet014", "LeafSet017", "LeafSet021", "LeafSet028",
             "LeafSet029", "Foliage001", "Foliage002", "Foliage003", "Moss002", "Bark007")
POLYHAVEN = ("nettle_plant", "dandelion_01", "weed_plant_02", "grass_medium_02")
SOURCES = AMBIENTCG + POLYHAVEN

# Where the leaves are on each scan (2048 px across): boxes, and the quarter
# turns counterclockwise that bring the tip to the top.
BOXES = {
    "ivy": ("LeafSet017", 0, [(103, 33, 779, 669), (1271, 109, 1788, 648), (130, 756, 830, 1389),
                              (1283, 809, 1863, 1305), (92, 1420, 882, 2023), (1211, 1415, 1841, 2001)]),
    "ivy_young": ("LeafSet029", 1, [(86, 85, 615, 606), (732, 102, 1324, 630), (1447, 94, 1978, 586),
                                    (143, 758, 597, 1304), (719, 726, 1340, 1325), (1426, 711, 2008, 1342)]),
    "ivy_dead": ("LeafSet029", 1, [(849, 1466, 1300, 1933), (1556, 1512, 1942, 1893)]),
    "maple": ("LeafSet010", 0, [(137, 93, 958, 944), (1161, 90, 1849, 934), (151, 1026, 909, 2014),
                                (1226, 1019, 1849, 1985)]),
    "maple_dead": ("LeafSet028", 1, [(22, 526, 467, 754), (560, 520, 979, 744), (7, 774, 501, 1009),
                                     (568, 789, 961, 989), (1047, 776, 1494, 997)]),
    "maple_yellow": ("LeafSet021", 0, [(1057, 34, 1369, 402), (1546, 5, 1960, 482), (1024, 545, 1384, 1009)]),
    "oak_dead": ("LeafSet012", 3, [(222, 125, 846, 393), (1198, 608, 1833, 929), (127, 1123, 908, 1474),
                                   (189, 1621, 815, 1933)]),
    "serrated": ("LeafSet014", 0, [(116, 111, 527, 1023), (792, 56, 1273, 951), (1492, 102, 1926, 939),
                                   (126, 1109, 613, 1965), (831, 1080, 1300, 1974), (1482, 1092, 1912, 1975)]),
    "lance": ("LeafSet013", 0, [(385, 167, 538, 817), (675, 106, 850, 878), (1025, 120, 1204, 884),
                                (1409, 115, 1583, 857)]),
    "blade": ("Foliage001", 0, [(75, 187, 188, 1860), (307, 116, 374, 1859), (426, 161, 597, 1857),
                                (695, 192, 771, 1850), (846, 201, 1003, 1857), (1292, 289, 1432, 1864),
                                (1494, 223, 1600, 1862), (1670, 251, 1956, 1859)]),
    "blade_dry": ("grass_medium_02", 0, [(65, 34, 355, 1977), (922, 115, 1255, 1562), (1759, 47, 2007, 2048),
                                         (302, 336, 618, 1993), (736, 474, 835, 1488), (1372, 350, 1698, 1831)]),
    "seed": ("Foliage002", 0, [(800, 206, 917, 1972), (1218, 274, 1450, 1933), (1696, 167, 1825, 1948),
                               (184, 303, 421, 1986)]),
    "brome": ("Foliage003", 0, [(76, 304, 340, 1650), (418, 356, 1048, 1645), (1515, 378, 1964, 1679)]),
    "nettle": ("nettle_plant", 0, [(758, 1280, 1204, 1716)]),
    "nettle_b": ("nettle_plant", 3, [(31, 123, 358, 508)]),
    "dock": ("weed_plant_02", 3, [(276, 993, 1376, 1597), (692, 1556, 1868, 2040), (537, 625, 1311, 918)]),
    "dock_dead": ("weed_plant_02", 2, [(10, 225, 537, 1188)]),
    "dandelion": ("dandelion_01", 0, [(60, 460, 360, 1870), (384, 563, 794, 1613)]),
    "dandelion_flower": ("dandelion_01", 0, [(1182, 44, 1612, 523)]),
}


def _fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=300) as response:
        return response.read()


def _scan(asset: str) -> dict[str, Path]:
    """A scan's 2K colour, normal (OpenGL) and opacity maps, cached."""
    folder = CACHE / asset
    paths = {k: folder / f"{k}.png" for k in ("color", "normal", "alpha")}
    done = folder / "done"
    if done.exists():
        return paths
    folder.mkdir(parents=True, exist_ok=True)
    print(f"  downloading {asset}")
    if asset in POLYHAVEN:
        info = json.loads(_fetch(f"https://api.polyhaven.com/files/{asset}"))
        for key, name in (("color", "Diffuse"), ("normal", "nor_gl"), ("alpha", "Alpha")):
            paths[key].write_bytes(_fetch(info[name]["2k"]["png"]["url"]))
    else:
        archive = zipfile.ZipFile(io.BytesIO(_fetch(f"https://ambientcg.com/get?file={asset}_2K-PNG.zip")))
        for key, suffix in (("color", "Color"), ("normal", "NormalGL"), ("alpha", "Opacity")):
            for name in archive.namelist():
                if name.endswith(f"_{suffix}.png"):
                    paths[key].write_bytes(archive.read(name))
    done.touch()
    return paths


_scans: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}


def scan(asset: str) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Colour (linear light 0-1), normal (-1 to 1) and opacity of a scan."""
    if asset not in _scans:
        paths = _scan(asset)
        colour = Image.open(paths["color"]).convert("RGB")
        normal = Image.open(paths["normal"]).convert("RGB").resize(colour.size)
        alpha = Image.open(paths["alpha"]).convert("L").resize(colour.size) if paths["alpha"].exists() else None
        solid = np.ones(colour.size[::-1], np.float32)
        _scans[asset] = (
            (np.asarray(colour, np.float32) / 255) ** 2.2,
            np.asarray(normal, np.float32) / 127.5 - 1,
            solid if alpha is None else np.asarray(alpha, np.float32) / 255,
        )
    return _scans[asset]


def turn(normal: np.ndarray, angle: float) -> np.ndarray:
    """Turns a normal map's vectors counterclockwise by `angle`."""
    c, s = math.cos(angle), math.sin(angle)
    x, y, z = normal[..., 0], normal[..., 1], normal[..., 2]
    return np.stack([c * x - s * y, s * x + c * y, z], -1)


@dataclass
class Sprite:
    colour: np.ndarray  # linear, toned to a mean of 1 in each channel
    normal: np.ndarray
    alpha: np.ndarray

    @property
    def aspect(self) -> float:
        return self.alpha.shape[1] / self.alpha.shape[0]


_sprites: dict[str, list[Sprite]] = {}


def sprites(kind: str) -> list[Sprite]:
    if kind in _sprites:
        return _sprites[kind]
    asset, turns, boxes = BOXES[kind]
    colour, normal, alpha = scan(asset)
    out = []
    for x0, y0, x1, y1 in boxes:
        c, n, a = colour[y0:y1, x0:x1], normal[y0:y1, x0:x1], alpha[y0:y1, x0:x1]
        if asset in POLYHAVEN and "grass" not in asset:
            # Neighbouring leaves and stray slivers share the box: keep the leaf.
            label, _ = ndimage.label(ndimage.binary_opening(a > 0.5, iterations=16 if "nettle" in asset else 6))
            largest = np.bincount(label.ravel())[1:].argmax() + 1
            a = a * ndimage.binary_dilation(label == largest, iterations=14 if "nettle" in asset else 7)
        mean = (c * a[..., None]).sum((0, 1)) / a.sum()
        c = np.rot90(c / mean, turns)
        n = turn(np.rot90(n, turns), turns * math.pi / 2)
        out.append(Sprite(np.ascontiguousarray(c), np.ascontiguousarray(n), np.ascontiguousarray(np.rot90(a, turns))))
    _sprites[kind] = out
    return out


def srgb(*rgb: float) -> np.ndarray:
    return (np.array(rgb, np.float32) / 255) ** 2.2


def blur(image: np.ndarray, sigma: float) -> np.ndarray:
    return ndimage.gaussian_filter(image, sigma)


class Tile:
    """A tile of an atlas, composited at SS times its size. Positions are 0-1
    across the tile's width, y up from its bottom edge."""

    def __init__(self, width: int, height: int):
        self.w, self.h = width * SS, height * SS
        self.width, self.height = width, height
        self.fatten = 0.0  # pixels every edge is moved out by
        self.colour = np.zeros((self.h, self.w, 3), np.float32)
        self.normal = np.zeros((self.h, self.w, 3), np.float32)
        self.normal[..., 2] = 1
        self.alpha = np.zeros((self.h, self.w), np.float32)

    def leaf(self, sprite: Sprite, x: float, y: float, angle: float, length: float, tone: np.ndarray,
             narrow=1.0, contrast=0.75, shade=0.45, flip=False, lean=(0.0, 0.0), detail=1.0) -> None:
        """Lays a leaf with its foot at x, y, its tip `angle` radians
        counterclockwise from up, `length` tile widths long. `narrow`
        foreshortens it, `lean` tilts its normal, `shade` darkens what is under
        it, `contrast` keeps that much of the scan's own light and dark."""
        sh, sw = sprite.alpha.shape
        scale = length * self.w / sh
        px, py = x * self.w, self.h - y * self.w
        c, s = math.cos(angle), math.sin(angle)
        sx = scale * narrow * (-1 if flip else 1)
        # The sprite's foot (sw/2, sh) goes to px, py.
        forward = np.array([[c * sx, s * scale], [-s * sx, c * scale]])
        back = np.linalg.inv(forward)
        corners = np.array([[-sw / 2, -sh], [sw / 2, -sh], [-sw / 2, 0], [sw / 2, 0]]) @ forward.T + (px, py)
        x0, y0 = np.floor(corners.min(0) - 6).astype(int)
        x1, y1 = np.ceil(corners.max(0) + 6).astype(int)
        pad = int(SS * 5)
        x0, y0, x1, y1 = max(x0 - pad, 0), max(y0 - pad, 0), min(x1 + pad, self.w), min(y1 + pad, self.h)
        if x1 <= x0 or y1 <= y0:
            return
        # Shrink the sprite first, so a small leaf is not sampled into noise.
        level = max(1, int(1 / max(scale, 1e-6)))
        colour, normal, alpha = _shrunk(sprite, level)
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5 - px, np.arange(y0, y1) + 0.5 - py)
        u = (back[0, 0] * gx + back[0, 1] * gy + sw / 2) / level - 0.5
        v = (back[1, 0] * gx + back[1, 1] * gy + sh) / level - 0.5
        a = ndimage.map_coordinates(alpha, [v, u], order=1, cval=0.0)
        if a.max() < 0.5:
            return
        a = np.clip((a - 0.5) * 3 + 0.5, 0, 1)
        col = np.stack([ndimage.map_coordinates(colour[..., i], [v, u], order=1, mode="nearest") for i in range(3)], -1)
        nor = np.stack([ndimage.map_coordinates(normal[..., i], [v, u], order=1, mode="nearest") for i in range(3)], -1)
        if flip:
            nor[..., 0] *= -1
        nor = turn(nor * (detail, detail, 1), angle)
        nor[..., 0] += lean[0]
        nor[..., 1] += lean[1]
        nor /= np.linalg.norm(nor, axis=-1, keepdims=True)
        area = np.s_[y0:y1, x0:x1]
        if shade:
            under = np.clip(blur(np.roll(a, (SS * 2, SS), (0, 1)), SS * 2.2) * 1.3, 0, 1)
            self.colour[area] *= (1 - shade * under)[..., None]
        # Light through and on the leaf: keep the scan's veins, mute its colour.
        light = col.mean(-1, keepdims=True)
        toned = np.clip(light * 0.6 + col * 0.4, 0.05, 4) ** contrast * tone
        k = a[..., None]
        self.colour[area] = self.colour[area] * (1 - k) + toned * k
        self.normal[area] = self.normal[area] * (1 - k) + nor * k
        self.alpha[area] = np.maximum(self.alpha[area], a)

    def stem(self, points, width: float, tone: np.ndarray, taper=0.4, round_off=0.5) -> None:
        """A round stalk through `points`, `width` tile widths thick at its
        start, tapering to `taper` of that."""
        points = np.asarray(points, float)
        total = max(len(points) - 1, 1)
        for i in range(len(points) - 1):
            a, b = points[i], points[i + 1]
            r = width / 2 * (1 - (1 - taper) * (i + 0.5) / total)
            lo, hi = np.minimum(a, b) - r * 3, np.maximum(a, b) + r * 3
            xs = slice(max(int(lo[0] * self.w), 0), max(int(hi[0] * self.w) + 1, 0))
            ys = slice(max(int(self.h - hi[1] * self.w), 0), max(int(self.h - lo[1] * self.w) + 1, 0))
            if xs.start >= self.w or ys.start >= self.h or xs.stop <= xs.start or ys.stop <= ys.start:
                continue
            if xs.stop > self.w or ys.stop > self.h:
                xs, ys = slice(xs.start, min(xs.stop, self.w)), slice(ys.start, min(ys.stop, self.h))
            xx = (np.arange(xs.start, xs.stop) + 0.5)[None, :] / self.w - a[0]
            yy = (self.h - np.arange(ys.start, ys.stop) - 0.5)[:, None] / self.w - a[1]
            d = b - a
            t = np.clip((xx * d[0] + yy * d[1]) / max(d @ d, 1e-9), 0, 1)
            ox, oy = xx - t * d[0], yy - t * d[1]
            dist = np.hypot(ox, oy) / r
            k = np.clip((1 - dist) * r * self.w + 0.5, 0, 1)
            grain = 0.8 + 0.4 * np.random.default_rng(i).random(k.shape)
            k3 = k[..., None]
            shape = np.clip(1.0 + 0.3 * round_off - round_off * dist, 0.4, 1.2) * blur(grain, 1.0)
            self.colour[ys, xs] = self.colour[ys, xs] * (1 - k3) + (tone * shape[..., None]) * k3
            nor = np.stack([ox / r * 1.6 * round_off, oy / r * 1.6 * round_off, np.sqrt(np.clip(1.05 - dist**2 * 0.64, 0.05, 1))], -1)
            self.normal[ys, xs] = self.normal[ys, xs] * (1 - k3) + nor * k3
            self.alpha[ys, xs] = np.maximum(self.alpha[ys, xs], k)

    def _down(self, image: np.ndarray) -> np.ndarray:
        shape = (self.height, SS, self.width, SS)
        return image.reshape(*shape, *image.shape[2:]).mean((1, 3))

    def finished(self) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Colour, normal and distance alpha at the final size, with colour
        carried out under the cut-away parts so no mipmap bleeds a dark edge."""
        solid = self.alpha > 0.5
        if solid.all():
            return self._down(self.colour), self._down(self.normal), np.ones((self.height, self.width))
        label, _ = ndimage.label(solid)  # crumbs only flicker
        solid &= np.bincount(label.ravel())[label] > (SS * 5) ** 2
        inside, outside = ndimage.distance_transform_edt(solid), ndimage.distance_transform_edt(~solid)
        field = np.clip(0.5 + ((inside - outside) / SS + self.fatten) / (2 * SPREAD), 0, 1)
        weight = solid.astype(np.float32) + 1e-6

        down = self._down
        w = down(weight)[..., None]
        colour = down(self.colour * weight[..., None]) / w
        normal = down(self.normal * weight[..., None]) / w
        empty = w[..., 0] < 0.02
        if empty.all():
            return colour, normal, down(field)
        nearest = ndimage.distance_transform_edt(empty, return_distances=False, return_indices=True)
        colour, normal = colour[tuple(nearest)], normal[tuple(nearest)]
        # Far from any leaf, fade to the tile's mean: that is what far mipmaps read.
        mean = (colour * ~empty[..., None]).sum((0, 1)) / (~empty).sum()
        far = np.clip(ndimage.distance_transform_edt(empty) / 12, 0, 1)[..., None]
        colour = colour * (1 - far) + mean * far
        normal = normal * (1 - far) + np.array([0, 0, 1]) * far
        return colour, normal, down(field)


_small: dict[tuple[int, int], tuple] = {}


def _shrunk(sprite: Sprite, level: int):
    if level == 1:
        return sprite.colour, sprite.normal, sprite.alpha
    key = (id(sprite), level)
    if key not in _small:
        h, w = (n // level * level for n in sprite.alpha.shape)

        def down(image):
            cut = image[:h, :w]
            return cut.reshape(h // level, level, w // level, level, *image.shape[2:]).mean((1, 3))

        a = down(sprite.alpha)
        k = np.maximum(sprite.alpha, 1e-3)[..., None]
        _small[key] = (down(sprite.colour * k) / down(k), down(sprite.normal), a)
    return _small[key]


def thinning(alpha: np.ndarray) -> float:
    """How far the cut-off has to fall per mipmap level for this tile to keep
    its share of covered pixels, by least squares over the first four levels."""
    target = (alpha > 0.5).mean()
    drops, level = [], alpha
    for m in range(1, 5):
        h, w = level.shape
        level = level.reshape(h // 2, 2, w // 2, 2).mean((1, 3))
        cut = np.quantile(level, 1 - target)
        drops.append((m, float(np.clip(0.5 - cut, 0, 0.45))))
    return sum(m * d for m, d in drops) / sum(m * m for m, _ in drops)


# --- What is on the tiles ---------------------------------------------------

IVY_DARK, IVY_MID, IVY_YOUNG = srgb(62, 71, 48), srgb(80, 90, 60), srgb(89, 100, 65)
IVY_DEAD, STEM, CANE = srgb(100, 84, 66), srgb(96, 82, 66), srgb(100, 74, 66)
STRAW, STRAW_PALE, GRASS = srgb(126, 114, 88), srgb(143, 132, 105), srgb(88, 95, 64)


def pick(rng, items):
    return items[rng.integers(len(items))]


def ivy_mass(rng, dead: float, young: float) -> Tile:
    """Overlapping ivy leaves as they shingle a wall: tips down and outward,
    the lower layer dark."""
    t = Tile(256, 256)
    t.stem([(0.5, 0.93), (0.46, 0.7), (0.53, 0.42), (0.5, 0.16)], 0.018, STEM)
    spots = []
    for layer, count in ((0, 11), (1, 11), (2, 7)):
        for _ in range(count):
            for _ in range(60):
                r = 0.33 * math.sqrt(rng.random()) * (1.0 if layer < 2 else 0.85)
                a = rng.random() * math.tau
                p = (0.5 + r * math.cos(a), 0.56 + r * 1.02 * math.sin(a))
                if all((p[0] - q[0]) ** 2 + (p[1] - q[1]) ** 2 > 0.105**2 for q in spots if q[2] == layer):
                    break
            spots.append((*p, layer))
            out = math.atan2(-(p[0] - 0.5), 0.6)
            angle = math.pi - out * 0.9 + rng.normal(0, 0.42)
            roll = rng.random()
            if roll < dead:
                kind, tone = "ivy_dead", IVY_DEAD
            elif roll < dead + young:
                kind, tone = "ivy_young", IVY_YOUNG
            else:
                kind, tone = "ivy", IVY_DARK * 0.5 + IVY_MID * 0.5
            tone = tone * rng.uniform(0.8, 1.25) * (0.55, 0.85, 1.08)[layer]
            size = rng.uniform(0.2, 0.3) * (0.85 if kind == "ivy_young" else 1)
            tip = (-math.sin(angle), math.cos(angle))
            t.leaf(pick(rng, sprites(kind)), p[0] - tip[0] * size * 0.4, p[1] - tip[1] * size * 0.4, angle, size, tone,
                   narrow=rng.uniform(0.72, 1.0), flip=rng.random() < 0.5, shade=0.5,
                   lean=(tip[0] * rng.uniform(-0.1, 0.5), tip[1] * rng.uniform(-0.1, 0.45)))
    return t


def ivy_runner(rng) -> Tile:
    """The growing end of a stem: bare below, small pale leaves above."""
    t = Tile(128, 256)
    path = [(0.5 + 0.07 * math.sin(i * 0.8 + 0.5), i / 10 * 1.72 + 0.0) for i in range(11)]
    for i in range(3, 10):  # rootlets that hold the stem to the wall
        x, y = path[i]
        t.stem([(x, y), (x + rng.uniform(-0.06, 0.06), y + 0.04)], 0.012, STEM * 0.7)
    t.stem(path, 0.045, STEM)
    for i in range(2, 11):
        x, y = path[i]
        for side in ((1,) if i % 2 else (-1,)) if i < 8 else (-1, 1):
            size = 0.40 - 0.017 * i + rng.uniform(-0.03, 0.03)
            angle = -side * rng.uniform(0.9, 1.7) if i < 10 else -side * 0.35
            young = i > 5
            tone = (IVY_YOUNG if young else IVY_MID) * rng.uniform(0.85, 1.15)
            foot = (x + side * 0.05, y + 0.03)
            t.stem([(x, y), foot], 0.016, IVY_YOUNG * 0.8)
            t.leaf(pick(rng, sprites("ivy_young" if young and rng.random() < 0.6 else "ivy")), *foot, angle, size, tone,
                   narrow=rng.uniform(0.75, 1), flip=rng.random() < 0.5, lean=(side * 0.2, 0))
    return t


def single(kind: str, index: int, tone, size=(128, 128), length=0.92, contrast=0.75) -> Tile:
    t = Tile(*size)
    s = sprites(kind)[index % len(sprites(kind))]
    height = t.height / t.width
    length = min(length * height, 0.94 / s.aspect)
    t.leaf(s, 0.5, (height - length) / 2, 0, length, tone, shade=0, contrast=contrast)
    return t


def bramble(rng, dead: float) -> Tile:
    """A cane end with leaves in threes."""
    t = Tile(256, 256)
    path = [(0.5 + 0.05 * math.sin(i * 0.9), 0.02 + i * 0.11) for i in range(8)]
    t.stem(path, 0.022, CANE)
    green, back = srgb(78, 87, 54), srgb(116, 122, 92)
    for i in range(7, 0, -1):
        x, y = path[i]
        side = 1 if i % 2 else -1
        reach = 0.13 if i < 7 else 0.02
        foot = (x + side * reach, y + 0.05)
        t.stem([(x, y), foot], 0.012, CANE)
        roll = rng.random()
        tone = (srgb(116, 82, 60) if roll < dead else back if roll < dead + 0.18 else green) * rng.uniform(0.75, 1.25)
        heading = -side * rng.uniform(0.7, 1.4) if i < 7 else rng.uniform(-0.3, 0.3)
        size = rng.uniform(0.2, 0.26) if i < 7 else 0.2
        for turn_by, scale in ((0.95, 0.82), (-0.95, 0.82), (0, 1.05)):
            t.leaf(pick(rng, sprites("serrated")), *foot, heading + turn_by + rng.normal(0, 0.12), size * scale,
                   tone * rng.uniform(0.9, 1.1), narrow=rng.uniform(0.75, 1.0), flip=rng.random() < 0.5, contrast=1.1,
                   lean=(rng.normal(0, 0.25), rng.normal(0.1, 0.2)), detail=1.5)
    return t


def buddleia(rng, dead: float) -> Tile:
    """An arching shoot: long grey-green leaves in opposite pairs."""
    t = Tile(256, 256)
    path = [(0.5 + 0.03 * math.sin(i * 0.6), 0.02 + i * 0.072) for i in range(12)]
    t.stem(path, 0.018, srgb(120, 104, 78))
    for i in range(1, 12):
        x, y = path[i]
        for side in (-1, 1):
            grey = rng.random() < 0.22  # the felted underside
            tone = (srgb(126, 132, 108) if grey else srgb(88, 99, 70)) * rng.uniform(0.8, 1.2)
            if rng.random() < dead:
                tone = srgb(128, 104, 66)
            size = (0.4 - 0.022 * i) * rng.uniform(0.85, 1.15)
            angle = -side * (1.75 - 0.125 * i + rng.normal(0, 0.2))
            t.leaf(pick(rng, sprites("lance")), x, y, angle, size, tone, narrow=rng.uniform(0.85, 1.3),
                   flip=side < 0, contrast=0.5, lean=(side * rng.uniform(-0.1, 0.4), rng.uniform(-0.2, 0.3)))
    return t


def flower_head(rng, faded: bool) -> Tile:
    """A buddleia's flower head: hundreds of tiny florets, or their brown husks."""
    t = Tile(64, 256)
    t.stem([(0.5, 0.0), (0.5, 3.8)], 0.09, srgb(110, 100, 70))
    yy, xx = np.mgrid[0:SS * 7, 0:SS * 7] / (SS * 7 - 1) * 2 - 1
    for _ in range(620):
        v = rng.random() ** 0.8
        y = 0.35 + v * 3.35
        half = 0.42 * (1 - v) ** 0.55 + 0.05
        x = 0.5 + rng.uniform(-1, 1) * half
        r = rng.uniform(0.045, 0.075)
        brown = faded or rng.random() < 0.18 + 0.3 * (v < 0.15)
        tone = (srgb(112, 82, 62) if brown else srgb(128, 110, 138)) * rng.uniform(0.6, 1.35)
        px, py = int((x - r) * t.w), int(t.h - (y + r) * t.w)
        n = max(int(2 * r * t.w), 3)
        gy, gx = np.mgrid[0:n, 0:n] / (n - 1) * 2 - 1
        k = (np.hypot(gx, gy) < 0.85 + 0.15 * np.cos(4 * np.arctan2(gy, gx))).astype(np.float32)
        y0, x0 = max(py, 0), max(px, 0)
        k = k[y0 - py:t.h - py, x0 - px:t.w - px]
        if 0 in k.shape:
            continue
        area = np.s_[y0:y0 + k.shape[0], x0:x0 + k.shape[1]]
        shape = (1.1 - 0.45 * np.hypot(gx, gy))[y0 - py:t.h - py, x0 - px:t.w - px]
        self_shade = 0.55 + 0.45 * (1 - abs(x - 0.5) / 0.5)
        k3 = k[..., None]
        t.colour[area] = t.colour[area] * (1 - k3) + tone * self_shade * shape[..., None] * k3
        lean = np.array([(x - 0.5) * 1.6 + rng.normal(0, 0.3), rng.normal(0, 0.3), 1])
        t.normal[area] = t.normal[area] * (1 - k3) + lean / np.linalg.norm(lean) * k3
        t.alpha[area] = np.maximum(t.alpha[area], k)
    return t


def sycamore(rng, spent: float) -> Tile:
    t = Tile(256, 256)
    path = [(0.5 + 0.03 * math.sin(i), 0.02 + i * 0.1) for i in range(7)]
    t.stem(path, 0.02, srgb(118, 98, 78))
    for i in range(1, 7):
        x, y = path[i]
        for side in (-1, 1) if i < 6 else (-1, 0, 1):
            size = rng.uniform(0.3, 0.42) * (1.1 - 0.05 * i)
            tone = (srgb(136, 122, 62) if rng.random() < spent else srgb(88, 97, 58)) * rng.uniform(0.75, 1.25)
            angle = -side * (1.5 - 0.12 * i + rng.normal(0, 0.2)) + (rng.normal(0, 0.1) if side == 0 else 0)
            t.leaf(pick(rng, sprites("maple")), x, y, angle, size, tone, narrow=rng.uniform(0.6, 1), contrast=0.8,
                   flip=rng.random() < 0.5, lean=(rng.normal(0, 0.3), rng.normal(0, 0.3)))
    return t


def dead_leaf(rng) -> tuple[Sprite, np.ndarray]:
    kind = pick(rng, ["maple_dead", "maple_dead", "maple_yellow", "oak_dead"])
    tone = pick(rng, [srgb(112, 88, 64), srgb(92, 72, 56), srgb(130, 106, 74), srgb(78, 64, 52), srgb(120, 100, 78)])
    return pick(rng, sprites(kind)), tone * rng.uniform(0.8, 1.2)


def dead_single(rng) -> Tile:
    t = Tile(128, 128)
    s, tone = dead_leaf(rng)
    length = min(0.94, 0.94 / s.aspect)
    t.leaf(s, 0.5, (1 - length) / 2, 0, length, tone, shade=0)
    return t


def litter(rng) -> Tile:
    """A heap of dead leaves with a ragged edge."""
    t = Tile(256, 256)
    for i in range(110):
        r, a = 0.42 * math.sqrt(rng.random()), rng.random() * math.tau
        r *= 1 - 0.3 * i / 110
        s, tone = dead_leaf(rng)
        angle, size = rng.random() * math.tau, rng.uniform(0.16, 0.25)
        t.leaf(s, 0.5 + r * math.cos(a) + math.sin(angle) * size / 2, 0.5 + r * math.sin(a) - math.cos(angle) * size / 2,
               angle, size, tone * (0.6 + 0.5 * i / 110), narrow=rng.uniform(0.6, 1), shade=0.55,
               lean=(rng.normal(0, 0.35), rng.normal(0, 0.35)))
    return t


def bark(rng, asset: str, tone: np.ndarray) -> Tile:
    """A solid strip of bark for stems and trunks (its edges wrap round)."""
    t = Tile(32, 256)
    colour, normal, _ = scan(asset)
    crop = np.s_[0:2048, 0:256]
    c = colour[crop] / colour[crop].mean((0, 1))
    light = c.mean(-1).reshape(1024, 2, 128, 2).mean((1, 3))
    t.colour[:] = (np.clip(light, 0.1, 3) ** 1.1)[..., None] * tone
    t.normal[:] = normal[crop].reshape(1024, 2, 128, 2, 3).mean((1, 3))
    t.alpha[:] = 1
    return t


def grass(rng, size, count, tones, lean, width, kinds=("blade", "blade_dry"), heads=0, foot=0.5, head_width=1.0) -> Tile:
    """A bunch of blades from the bottom edge, wider than life so they hold
    together at a distance."""
    t = Tile(*size)
    height = t.height / t.width
    t.fatten = 0.7
    for i in range(count):
        depth = i / count
        x = 0.5 + rng.uniform(-1, 1) * foot * 0.5
        length = height * rng.uniform(0.45, 0.97) * (1 if i % 3 else 0.8)
        side = (x - 0.5) / (foot * 0.5)
        angle = -side * lean * rng.uniform(0.3, 1.0) + rng.normal(0, lean * 0.25)
        # Keep the tip on the tile.
        limit = math.asin(min(0.97, max(0.02, (0.47 - abs(x - 0.5)) / length)))
        angle = max(-limit if x + 0.2 > 0.5 else angle, min(limit if x - 0.2 < 0.5 else angle, angle))
        head = i >= count - heads
        kind = pick(rng, ["seed", "brome", "seed"]) if head else pick(rng, list(kinds))
        s = pick(rng, sprites(kind))
        tone = (STRAW_PALE if head else pick(rng, tones)) * rng.uniform(0.75, 1.2) * (0.6 + 0.45 * depth)
        natural = s.aspect * length  # its width at this length
        narrow = head_width if head else min(width * rng.uniform(0.7, 1.3) / natural, 4.0)
        if head:
            length = height * rng.uniform(0.85, 0.97)
            angle = float(np.clip(angle, -0.12, 0.12))
        t.leaf(s, x, -0.01, angle, length, tone, narrow=narrow, contrast=0.5, shade=0.35, flip=rng.random() < 0.5,
               lean=(rng.normal(0, 0.25), 0.1))
    # Blades darken towards the foot, where they stand close.
    ramp = np.linspace(1, 0, t.h)[:, None, None] * height
    t.colour *= 0.45 + 0.55 * np.clip(ramp / (height * 0.35), 0, 1)
    return t


def moss(rng, tone) -> Tile:
    """A cushion patch: scanned moss inside a lobed outline of tufts."""
    t = Tile(256, 256)
    colour, normal, _ = scan("Moss002")
    c = colour[:1024, :1024] / colour[:1024, :1024].mean((0, 1))
    noise = blur(rng.normal(size=(t.h, t.w)), 38)
    noise = noise / noise.std() * 0.5 + (lambda f: f / f.std() * 0.32)(blur(rng.normal(size=(t.h, t.w)), 11))
    yy, xx = np.mgrid[0:t.h, 0:t.w] / t.h * 2 - 1
    r = np.hypot(xx, yy)
    field = 0.62 - r + noise * 0.17
    fuzz = blur(rng.normal(size=(t.h, t.w)), 2.2)
    t.alpha[:] = ((field + fuzz / fuzz.std() * 0.022 > 0) & (r < 0.96)).astype(np.float32)
    lump = blur(rng.normal(size=(t.h, t.w)), 24)
    lump = lump / lump.std() * 9 + np.sqrt(np.clip(field, 0, 0.35)) * 60
    gy, gx = np.gradient(lump)
    nor = normal[:1024, :1024] * (0.8, 0.8, 1) + np.stack([-gx * 1.6, gy * 1.6, np.zeros_like(gx)], -1)
    t.normal[:] = nor / np.linalg.norm(nor, axis=-1, keepdims=True)
    light = np.clip(c.mean(-1), 0.2, 3) ** 0.9 * np.clip(0.62 + lump / 40, 0.45, 1.25)
    dry = np.clip(noise * 0.5 + 0.2, 0, 1)[..., None]
    t.colour[:] = light[..., None] * (tone * (1 - dry) + srgb(88, 84, 62) * dry)
    return t


def wrack(rng, size, fronds: int, tone) -> Tile:
    """Bladder wrack hanging from the top edge: flat forking straps with a dark
    midrib, wavy edges, paired bladders and swollen tips."""
    t = Tile(*size)
    height = t.height / t.width
    unit = 256 / size[0]

    def strap(points, width, colour):
        # Many short overlapping dabs, their width wandering: a wavy edge.
        fine = []
        for a, b in zip(points[:-1], points[1:]):
            for k in range(4):
                fine.append(tuple(np.add(a, np.multiply(np.subtract(b, a), k / 4))))
        fine.append(points[-1])
        wander = 1 + 0.3 * np.sin(np.cumsum(rng.uniform(0.5, 1.6, len(fine))))
        for i in range(len(fine) - 1):
            t.stem(fine[i:i + 2], width * wander[i], colour * (0.92 + 0.16 * (i % 2)), taper=1, round_off=0.25)
        t.stem(points, width * 0.2, colour * 0.5, taper=0.8)

    def grow(x, y, angle, width, level, tint, end):
        points, a = [(x, y)], angle
        stop = min(end + height * rng.uniform(0, 0.16), y)
        length = height * rng.uniform(0.15, 0.24)
        for _ in range(3):
            a += rng.normal(0, 0.14) - a * 0.2 - (x - 0.5) * 0.35
            x, y = x + math.sin(a) * length / 3, y - math.cos(a) * length / 3
            points.append((float(np.clip(x, 0.06, 0.94)), max(y, stop)))
        strap(points, width, tint * rng.uniform(0.85, 1.15))
        if rng.random() < 0.5:
            bx, by = points[2]
            for side in (-1, 1):
                b = (bx + side * width * 0.4, by)
                t.stem([b, (b[0], b[1] + 0.014 * unit)], width * 0.7, tint * 1.5, taper=1)
        if level < 4 and points[-1][1] > stop + 0.02:
            for side in (-1, 1):
                grow(*points[-1], a + side * rng.uniform(0.3, 0.6), width * 0.88, level + 1, tint * 1.06, end)
        else:  # the swollen, warty tip
            end = points[-1]
            t.stem([end, (end[0] + math.sin(a) * 0.05 * unit, max(end[1] - 0.05 * unit, 0.03))], width * 1.3,
                   tint * (1.5, 1.45, 1.1), taper=0.7)

    for i in range(fronds):
        depth = i / fronds
        shade = tone * (0.5 + 0.6 * depth) * rng.uniform(0.85, 1.2)
        end = height * (0.04 + 0.4 * (i * 0.618 % 1))  # straps end at different heights
        grow(0.5 + rng.uniform(-0.32, 0.32), height * rng.uniform(0.9, 1.0), rng.normal(0, 0.2),
             0.06 * unit * rng.uniform(0.75, 1.2), 0, shade, end)
    return t


def clock(rng) -> Tile:
    """A dandelion gone to seed."""
    t = Tile(64, 64)
    for _ in range(150):
        a, r = rng.random() * math.tau, 0.44 * math.sqrt(rng.random())
        p = (0.5 + r * math.cos(a), 0.5 + r * math.sin(a))
        t.stem([p, (p[0] + rng.normal(0, 0.04), p[1] + rng.normal(0, 0.04))], 0.035, srgb(176, 172, 158) * rng.uniform(0.6, 1.1))
    return t


def low_weeds(rng) -> Tile:
    """Mixed low growth seen from the side: grass, dandelion and dock leaves."""
    t = grass(rng, (256, 256), 34, [GRASS, STRAW, GRASS * 0.8], 0.7, 0.032, foot=0.75)
    for i in range(14):
        x = rng.uniform(0.18, 0.82)
        kind = "dandelion" if i % 3 else "dock"
        length = rng.uniform(0.3, 0.62)
        t.leaf(pick(rng, sprites(kind)), x, 0.0, -(x - 0.5) * 2.4 + rng.normal(0, 0.2), length,
               srgb(76, 86, 54) * rng.uniform(0.7, 1.15), contrast=0.8, lean=(rng.normal(0, 0.3), 0.2))
    return t


def leaves_layout():
    """Name -> (x, y, tile maker) of the first atlas: climbers, shrubs, litter."""
    r = lambda n: np.random.default_rng(100 + n)  # noqa: E731
    return {
        "ivy0": (0, 0, lambda: ivy_mass(r(0), 0.0, 0.08)),
        "ivy1": (256, 0, lambda: ivy_mass(r(1), 0.02, 0.22)),
        "ivy2": (512, 0, lambda: ivy_mass(r(2), 0.04, 0.04)),
        "ivy3": (768, 0, lambda: ivy_mass(r(3), 0.3, 0.06)),
        "runner0": (0, 256, lambda: ivy_runner(r(4))),
        "runner1": (128, 256, lambda: ivy_runner(r(5))),
        "bramble0": (256, 256, lambda: bramble(r(6), 0.03)),
        "bramble1": (512, 256, lambda: bramble(r(7), 0.16)),
        "buddleia0": (768, 256, lambda: buddleia(r(8), 0.02)),
        "buddleia1": (0, 512, lambda: buddleia(r(9), 0.2)),
        "sycamore0": (256, 512, lambda: sycamore(r(10), 0.05)),
        "sycamore1": (512, 512, lambda: sycamore(r(11), 0.3)),
        "flower0": (768, 512, lambda: flower_head(r(12), False)),
        "flower1": (832, 512, lambda: flower_head(r(13), True)),
        "ivy_stem": (896, 512, lambda: bark(r(14), "Bark007", STEM * 0.9)),
        "cane": (928, 512, lambda: bark(r(15), "Bark007", CANE)),
        "bark": (960, 512, lambda: bark(r(16), "Bark007", srgb(118, 106, 90))),
        "twig": (992, 512, lambda: bark(r(17), "Bark007", srgb(116, 96, 72))),
        "leaf0": (0, 768, lambda: single("ivy", 2, IVY_DARK)),
        "leaf1": (128, 768, lambda: single("ivy", 0, IVY_MID)),
        "leaf2": (0, 896, lambda: single("ivy_young", 4, IVY_YOUNG)),
        "leaf3": (128, 896, lambda: single("ivy_dead", 0, IVY_DEAD)),
        **{f"dead{i}": (256 + i % 3 * 128, 768 + i // 3 * 128, lambda i=i: dead_single(r(20 + i))) for i in range(6)},
        "litter0": (640, 768, lambda: litter(r(30))),
    }


def ground_layout():
    """The second atlas: grass, weeds, moss, seaweed."""
    r = lambda n: np.random.default_rng(200 + n)  # noqa: E731
    dry = [STRAW, STRAW_PALE, STRAW * 0.75, GRASS, GRASS]
    green = [GRASS, GRASS * 0.8, STRAW]
    return {
        "tall0": (0, 0, lambda: grass(r(0), (256, 512), 46, dry, 0.24, 0.036, heads=4, foot=0.62, head_width=0.5)),
        "tall1": (256, 0, lambda: grass(r(1), (256, 512), 46, green, 0.26, 0.036, heads=2, foot=0.62, head_width=0.5)),
        "seed0": (512, 0, lambda: grass(r(2), (128, 512), 7, dry, 0.1, 0.06, heads=3, foot=0.4, head_width=0.7)),
        "seed1": (640, 0, lambda: grass(r(3), (128, 512), 8, green, 0.1, 0.065, heads=3, foot=0.4, head_width=0.7)),
        "wrack0": (768, 0, lambda: wrack(r(4), (256, 512), 7, srgb(68, 63, 48))),
        "tuft0": (0, 512, lambda: grass(r(5), (256, 256), 50, green, 0.75, 0.034, foot=0.62)),
        "tuft1": (256, 512, lambda: grass(r(6), (256, 256), 50, dry, 0.75, 0.034, heads=1, foot=0.62, head_width=0.6)),
        "moss0": (512, 512, lambda: moss(r(7), srgb(60, 68, 46))),
        "moss1": (768, 512, lambda: moss(r(8), srgb(68, 73, 50))),
        "nettle0": (0, 768, lambda: single("nettle", 0, srgb(70, 82, 52), contrast=1.0)),
        "nettle1": (0, 896, lambda: single("nettle_b", 0, srgb(78, 89, 56), contrast=1.0)),
        "dock0": (128, 768, lambda: single("dock", 0, srgb(72, 82, 52), (128, 256), contrast=1.0)),
        "dock1": (256, 768, lambda: single("dock_dead", 0, srgb(100, 80, 60), (128, 256), contrast=0.9)),
        "dandelion0": (384, 768, lambda: single("dandelion", 0, srgb(72, 84, 50), (64, 256), 0.97, 1.0)),
        "dandelion1": (448, 768, lambda: single("dandelion", 1, srgb(78, 90, 54), (64, 256), 0.97, 1.0)),
        "flower": (512, 768, lambda: single("dandelion_flower", 0, srgb(214, 166, 46), (64, 64), 0.96, 0.8)),
        "clock": (512, 832, lambda: clock(r(9))),
        "stalk": (576, 768, lambda: bark(r(10), "Bark007", srgb(112, 108, 66))),
        "stalk_red": (608, 768, lambda: bark(r(11), "Bark007", srgb(112, 82, 64))),
        "wrack1": (640, 768, lambda: wrack(r(12), (128, 256), 4, srgb(62, 60, 46))),
        "weeds": (768, 768, lambda: low_weeds(r(13))),
    }


REFLECTANCE = {"foliage_leaves": np.array([0.62, 0.66, 0.68]), "foliage_ground": np.array([0.66, 0.68, 0.68])}
ATLASES = {"foliage_leaves": leaves_layout, "foliage_ground": ground_layout}


def _make(which: tuple[str, str]):
    name, tile = which
    return ATLASES[name]()[tile][2]().finished()


def compose(name: str, out: Path) -> dict[str, dict]:
    """Paints an atlas to <out>/<name>_albedo.png and _normal.png. Returns each
    tile's box in texture coordinates, its shape, and its `thin`."""
    colour = np.zeros((SIZE, SIZE, 3), np.float32)
    normal = np.zeros((SIZE, SIZE, 3), np.float32)
    normal[..., 2] = 1
    alpha = np.zeros((SIZE, SIZE), np.float32)
    tiles = {}
    layout = ATLASES[name]()
    with ProcessPoolExecutor(WORKERS, mp_context=multiprocessing.get_context("fork")) as pool:
        made = pool.map(_make, [(name, t) for t in layout])
        made = dict(zip(layout, made))
    for tile_name, (x, y, _) in layout.items():
        c, n, a = made[tile_name]
        if a.min() < 0.99:  # keep neighbours apart in the mipmaps
            a[[0, 1, -1], :] = np.minimum(a[[0, 1, -1], :], 0.3) if "wrack" not in tile_name else a[[0, 1, -1], :]
            a[:, [0, 1, -2, -1]] = np.minimum(a[:, [0, 1, -2, -1]], 0.2)
        h, w = a.shape
        colour[y:y + h, x:x + w], normal[y:y + h, x:x + w], alpha[y:y + h, x:x + w] = c, n, a
        tiles[tile_name] = {
            "uv": (x / SIZE, y / SIZE, (x + w) / SIZE, (y + h) / SIZE),
            "thin": thinning(a),
            "cover": float((a > 0.5).mean()),
        }
    # Leaves reflect 4-9% of the light, far less than they seem to in a scan.
    grey = colour.mean(-1, keepdims=True)
    colour = (grey + (colour - grey) * 0.92) * REFLECTANCE[name]
    rgb = np.clip(colour, 0, 1) ** (1 / 2.2)
    normal /= np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-6)
    rgba = np.concatenate([rgb, alpha[..., None]], -1)
    out.mkdir(parents=True, exist_ok=True)
    Image.fromarray((rgba * 255 + 0.5).astype(np.uint8)).save(out / f"{name}_albedo.png")
    Image.fromarray(((normal * 0.5 + 0.5) * 255 + 0.5).astype(np.uint8)).save(out / f"{name}_normal.png")
    return tiles
