"""Build the Zombies hound, rigged, textured, and animated, in Blender (4.2+).

    blender -b --factory-startup --python tools/build_hound.py [-- --preview DIR]

Writes godot/assets/characters/hound/hound.glb: the four-legged runner of
hound rounds (rust/sim/src/zombies/hounds.rs), in metres, standing on the
origin and facing -Z in Godot (+Y here, before the glTF Y-up conversion).
`rust/game/src/hound.rs` draws it.

Our own creature, after Black Ops' hellhounds (Black Ops III's Shadows of
Evil and The Giant): a starved, burned hound, all bone under a charred hide.
Its ribs, spine, shoulder blades, and hip bones stand out of a sunken belly
and flanks; the hide is burned black and cracked, the cracks glowing a cold
blue-white from inside, where Black Ops' hounds burn orange; its lips are
burned back off bared teeth and dark gums, its eyes burn the same cold
light from sunken sockets, its ears are torn, and it runs on clawed paws.

How it is built:

1. **The body** is sculpted as a signed distance field laid over the
   skeleton's joints (`sculpt_pieces`): round cones and ellipsoids for a
   dog's anatomy (a deep, keeled chest down to the elbows, the waist tucked
   up behind the ribs, heavy haunches with the thigh, quadriceps, and
   hamstrings, the gaskin and calf, the Achilles tendon to the point of the
   hock, lean forearms and sloping pasterns, a muscled neck, a skull with
   cheekbones and eye sockets over a wedge of a muzzle), joined by smooth
   unions and carved by smooth cuts. It is meshed by surface nets on a 4 mm
   grid (`surface_nets`), remeshed to even quads, and relaxed
   (`sculpt_mesh`). The lower jaw is sculpted the same way (`sculpt_jaw`).
2. **High detail** (`sculpt`): the body subdivided twice more (about 2 mm
   edges) and displaced by anatomy (ribs, vertebrae, shoulder blades, hip
   bones, a sunken belly and temples, a brow ridge, tendons) and a burned
   crust: the crack network of a scanned dry-mud surface (ambientCG
   `Ground031`, CC0, fetched and pinned below), box-projected at 0.7 m a
   tile, so the plates are 2-3 cm across, with fine pitting between.
3. **The game mesh** is the body decimated to about 7,000 triangles with
   the rigid parts (lower jaw, ears, eyes, teeth, gums, toes, claws) joined
   on; one 2048 px atlas (smart UV projection) takes albedo, roughness,
   emission (the glowing cracks and eyes), occlusion, and a tangent-space
   normal map baked from the high-detail body in Cycles.
4. **The rig**: one bone per segment and a jaw; automatic weights for the
   body, whole parts for the rest. Three animations are keyed here
   procedurally, all in place:

   - `run`: a rotary gallop, 0.42 s a stride (about 2.6 m at the hounds'
     6.2 m/s): the hind legs land one after the other, then the forelegs,
     the forelegs reaching well forward in the extended flight, with the
     back flexing and stretching, the head level, and the jaw hanging open;
   - `bite`: a 0.35 s lunge of the head and neck, the jaw snapping open and
     shut, forelegs braced;
   - `idle`: a 2 s pant, head low, jaw working, flanks heaving.

Godot loops `run` and `idle` (`hound.rs`). The hit zones
(`rust/sim/src/hitbox.rs`, `hound_hitboxes`) follow this body: 0.72 m at the
shoulder, 1.3 m nose to tail.
"""

from __future__ import annotations

import hashlib
import math
import os
import random
import sys
import urllib.request
import zipfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "godot" / "assets" / "characters" / "hound" / "hound.glb"
CACHE = Path(os.environ.get("HOUND_CACHE", Path.home() / ".cache" / "shooter-hound"))
FPS = 30
ATLAS = int(os.environ.get("HOUND_ATLAS", 2048))
# The game mesh's triangle count (body before the parts).
BODY_FACES = 6200

# A photo-derived scan of dry, cracked mud (ambientCG, CC0): its crack network
# is the burned hide's.
SCAN = ("https://ambientcg.com/get?file=Ground031_2K-JPG.zip",
        "f6f0895ee706eb5e88a2f7bcaeb8f2b240d9bcd09b9d218a976de928f513f115")
# Metres of hide one tile of the scan covers.
SCAN_TILE = 0.7

# Joints (Blender axes: +Y forward, +Z up, +X the hound's left), with the
# skin radius at each (or (width, depth)).
SPINE = [
    ("tail_tip", (0.0, -0.9, 0.3), 0.012),
    ("tail_mid", (0.0, -0.7, 0.46), 0.022),
    ("tail_root", (0.0, -0.5, 0.58), 0.035),
    ("pelvis", (0.0, -0.4, 0.62), (0.075, 0.085)),
    ("croup", (0.0, -0.28, 0.62), (0.07, 0.075)),
    # The starved loin and waist: narrow and shallow behind the ribs.
    ("loin", (0.0, -0.15, 0.615), (0.06, 0.06)),
    ("waist", (0.0, -0.04, 0.615), (0.068, 0.075)),
    ("ribs", (0.0, 0.08, 0.6), (0.095, 0.135)),
    ("brisket", (0.0, 0.2, 0.6), (0.1, 0.145)),
    ("chest", (0.0, 0.31, 0.62), (0.095, 0.125)),
    ("withers", (0.0, 0.38, 0.68), (0.07, 0.08)),
    ("neck", (0.0, 0.47, 0.74), (0.055, 0.06)),
    ("skull", (0.0, 0.58, 0.775), (0.07, 0.07)),
    ("stop", (0.0, 0.66, 0.76), (0.048, 0.05)),
    ("muzzle", (0.0, 0.74, 0.735), (0.032, 0.033)),
    ("nose", (0.0, 0.83, 0.715), (0.02, 0.021)),
]
# The lower jaw, hinged under the ear.
JAW = [
    ("jaw_root", (0.0, 0.6, 0.71), (0.05, 0.035)),
    ("jaw_mid", (0.0, 0.7, 0.69), (0.03, 0.022)),
    ("chin", (0.0, 0.8, 0.685), (0.018, 0.016)),
]
FORE = [("shoulder", (0.1, 0.33, 0.55), 0.06), ("elbow", (0.1, 0.27, 0.32), 0.04),
        ("wrist", (0.1, 0.31, 0.1), 0.02), ("fore_toe", (0.1, 0.37, 0.025), 0.03)]
HIND = [("hip", (0.11, -0.38, 0.56), 0.072), ("stifle", (0.12, -0.25, 0.34), 0.048),
        ("hock", (0.115, -0.45, 0.15), 0.024), ("hind_toe", (0.115, -0.39, 0.025), 0.029)]

# Bones: name, head joint, tail joint, parent.
BONES = [
    ("root", None, None, None),
    ("pelvis", "pelvis", "loin", "root"),
    ("loin", "loin", "ribs", "pelvis"),
    ("ribs", "ribs", "chest", "loin"),
    ("chest", "chest", "neck", "ribs"),
    ("neck", "neck", "skull", "chest"),
    ("head", "skull", "nose", "neck"),
    ("jaw", "jaw_root", "chin", "head"),
    ("tail_1", "pelvis", "tail_mid", "pelvis"),
    ("tail_2", "tail_mid", "tail_tip", "tail_1"),
]
for side in ("l", "r"):
    BONES += [
        (f"fore_upper_{side}", f"shoulder_{side}", f"elbow_{side}", "chest"),
        (f"fore_lower_{side}", f"elbow_{side}", f"wrist_{side}", f"fore_upper_{side}"),
        (f"fore_paw_{side}", f"wrist_{side}", f"fore_toe_{side}", f"fore_lower_{side}"),
        (f"hind_upper_{side}", f"hip_{side}", f"stifle_{side}", "pelvis"),
        (f"hind_lower_{side}", f"stifle_{side}", f"hock_{side}", f"hind_upper_{side}"),
        (f"hind_paw_{side}", f"hock_{side}", f"hind_toe_{side}", f"hind_lower_{side}"),
    ]

# Surface kinds (the `kind` attribute), each baked with its own colour.
HIDE, GUM, TOOTH, CLAW, EYE, PAD = range(6)
# Linear albedo, roughness, glow (emission, 0-1) per kind; the hide's are
# worked per vertex in `paint`.
KINDS = {
    GUM: ((0.07, 0.008, 0.008), 0.32, 0.0),
    TOOTH: ((0.32, 0.27, 0.19), 0.38, 0.0),
    CLAW: ((0.025, 0.022, 0.02), 0.45, 0.0),
    EYE: ((0.5, 0.75, 1.0), 0.2, 1.0),
    PAD: ((0.018, 0.016, 0.015), 0.85, 0.0),
}
# The cold glow of the cracks and eyes (linear), and its strength in Godot.
GLOW = (0.45, 0.72, 1.0)
GLOW_STRENGTH = 2.2


def log(*args):
    print("[hound]", *args, flush=True)


# --- Sources ------------------------------------------------------------------


def fetch_scan() -> dict[str, np.ndarray]:
    """The crack scan's displacement and ambient occlusion, as float arrays."""
    url, digest = SCAN
    archive = CACHE / "Ground031_2K-JPG.zip"
    CACHE.mkdir(parents=True, exist_ok=True)
    if not archive.exists():
        log("downloading", url)
        req = urllib.request.Request(url, headers={"User-Agent": "curl/8.0"})
        with urllib.request.urlopen(req) as r, open(archive, "wb") as f:
            f.write(r.read())
    h = hashlib.sha256(archive.read_bytes()).hexdigest()
    if h != digest:
        raise SystemExit(f"Ground031 hash {h} != pinned {digest}")
    out = {}
    with zipfile.ZipFile(archive) as z:
        for key, name in (("height", "Displacement"), ("ao", "AmbientOcclusion")):
            path = CACHE / f"Ground031_{name}.jpg"
            if not path.exists():
                path.write_bytes(z.read(f"Ground031_2K-JPG_{name}.jpg"))
            img = bpy.data.images.load(str(path))
            w, hgt = img.size
            px = np.empty(w * hgt * 4, np.float32)
            img.pixels.foreach_get(px)
            out[key] = px.reshape(hgt, w, 4)[:, :, 0].copy()
            bpy.data.images.remove(img)
    # The cracks: where the surface dips below its neighbourhood (the height
    # less a blur of it), thin lines between the plates.
    h = out["height"]
    blur = h.copy()
    for _ in range(3):
        for axis in (0, 1):
            acc = np.zeros_like(blur)
            for k in range(-4, 5):
                acc += np.roll(blur, k, axis=axis)
            blur = acc / 9.0
    dip = blur - h
    lo, hi = np.percentile(dip, 70), np.percentile(dip, 99)
    out["crack"] = np.clip((dip - lo) / (hi - lo), 0.0, 1.0)
    return out


def sample(img: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Bilinear, wrapping."""
    h, w = img.shape
    x = (u % 1.0) * w - 0.5
    y = (v % 1.0) * h - 0.5
    x0 = np.floor(x).astype(int)
    y0 = np.floor(y).astype(int)
    fx, fy = x - x0, y - y0
    x0 %= w
    y0 %= h
    x1 = (x0 + 1) % w
    y1 = (y0 + 1) % h
    top = img[y0, x0] * (1 - fx) + img[y0, x1] * fx
    bot = img[y1, x0] * (1 - fx) + img[y1, x1] * fx
    return top * (1 - fy) + bot * fy


def box_sample(img: np.ndarray, p: np.ndarray, n: np.ndarray, tile: float) -> np.ndarray:
    """`img` box-projected onto points `p` with normals `n`, blended by
    normal across the three planes."""
    w = np.abs(n) ** 4
    w /= w.sum(axis=1, keepdims=True) + 1e-9
    q = p / tile
    return (w[:, 0] * sample(img, q[:, 1] + 0.31, q[:, 2])
            + w[:, 1] * sample(img, q[:, 0] + 0.57, q[:, 2] + 0.13)
            + w[:, 2] * sample(img, q[:, 0] + 0.11, q[:, 1] + 0.71))


# --- Geometry -----------------------------------------------------------------


def joints() -> dict[str, tuple[Vector, tuple[float, float]]]:
    def radius(r):
        return (r, r) if isinstance(r, float) else r

    out = {name: (Vector(p), radius(r)) for name, p, r in SPINE + JAW}
    for side, sx in (("l", 1.0), ("r", -1.0)):
        for chain in (FORE, HIND):
            for name, (x, y, z), r in chain:
                out[f"{name}_{side}"] = (Vector((x * sx, y, z)), radius(r))
    return out


def apply_all(obj):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)


def join(objs) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    return objs[0]


# The sculpt: the hound's form as a signed distance field built from
# anatomy laid over the skeleton's joints (`sculpt_sdf`), so it has a dog's
# shape rather than tubes: a deep, keeled chest down to the elbows, a waist
# tucked up hard behind the ribs, heavy haunches and thighs, a hock with its
# point and Achilles tendon, lean forearms and sloping pasterns, a muscled
# neck, a skull with cheekbones over a wedge of a muzzle. Each piece is a
# round cone (a capsule whose radius runs from one end to the other) or an
# ellipsoid, blended with a smooth union whose width is the piece's own (muscle
# flows into muscle; bone stays crisp), and the belly's tuck is carved out
# with a smooth subtraction. It is meshed by surface nets on a 4 mm grid,
# remeshed to even quads, and relaxed (`sculpt_body`).
SCULPT_VOXEL = 0.004
# Each eye's centre (the left one; x mirrors), set in its socket.
EYE_AT = (0.03, 0.647, 0.796)
SCULPT_BOUNDS = ((-0.2, 0.2), (-0.96, 0.9), (-0.01, 0.9))


def _round_cone(p, a, b, ra, rb):
    """Exact distance to a capsule from `a` (radius `ra`) to `b` (`rb`)."""
    ba = b - a
    l2 = float(ba @ ba)
    rr = ra - rb
    a2 = l2 - rr * rr
    il2 = 1.0 / l2
    pa = p - a
    y = pa @ ba
    z = y - l2
    xv = pa * l2 - y[:, None] * ba
    x2 = np.einsum("ij,ij->i", xv, xv)
    y2 = y * y * l2
    z2 = z * z * l2
    k = np.sign(rr) * rr * rr * x2
    d = np.where(np.sign(z) * a2 * z2 > k, np.sqrt(x2 + z2) * il2 - rb,
                 np.where(np.sign(y) * a2 * y2 < k, np.sqrt(x2 + y2) * il2 - ra,
                          (np.sqrt(x2 * a2 * il2) + y * rr) * il2 - ra))
    return d


def _ellipsoid(p, c, radii, rot):
    """Approximate distance to an ellipsoid (`radii` along `rot`'s columns)."""
    q = (p - c) @ rot
    r = np.asarray(radii)
    k0 = np.linalg.norm(q / r, axis=1)
    k1 = np.linalg.norm(q / (r * r), axis=1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)


def _rbox(p, c, half, rot, r):
    """Distance to a box (`half` extents along `rot`'s columns) with its edges
    rounded by `r`."""
    q = np.abs((p - c) @ rot) - (np.asarray(half) - r)
    return np.linalg.norm(np.maximum(q, 0.0), axis=1) + np.minimum(q.max(axis=1), 0.0) - r


def _smin(a, b, k):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b + (a - b) * h - k * h * (1.0 - h)


def _smax(a, b, k):
    return -_smin(-a, -b, k)


def _frame(direction) -> np.ndarray:
    """A rotation whose first column points along `direction` (its third
    stays as near up as it can)."""
    x = np.asarray(direction, float)
    x = x / np.linalg.norm(x)
    up = np.array([0.0, 0.0, 1.0]) if abs(x[2]) < 0.9 else np.array([0.0, 1.0, 0.0])
    y = np.cross(up, x)
    y /= np.linalg.norm(y)
    z = np.cross(x, y)
    return np.column_stack([x, y, z])


def sculpt_pieces(js) -> list[tuple]:
    """The sculpt's pieces: (sdf(p), bounds (lo, hi), blend width, subtract)."""
    j = {k: np.array(v[0], float) for k, v in js.items()}
    out = []

    def cone(a, b, ra, rb, k=0.02, sub=False):
        a, b = np.asarray(a, float), np.asarray(b, float)
        r = max(ra, rb) + k
        out.append((lambda p, a=a, b=b, ra=ra, rb=rb: _round_cone(p, a, b, ra, rb),
                    (np.minimum(a, b) - r, np.maximum(a, b) + r), k, sub))

    def ell(c, radii, toward=(1.0, 0.0, 0.0), k=0.02, sub=False):
        c = np.asarray(c, float)
        rot = _frame(toward)
        r = max(radii) + k
        out.append((lambda p, c=c, radii=radii, rot=rot: _ellipsoid(p, c, radii, rot), (c - r, c + r), k, sub))

    def box(c, half, toward=(0.0, 1.0, 0.0), r=0.01, k=0.015):
        c = np.asarray(c, float)
        rot = _frame(toward)
        e = float(np.linalg.norm(half)) + k
        out.append((lambda p, c=c, half=half, rot=rot, r=r: _rbox(p, c, half, rot, r), (c - e, c + e), k, False))

    fwd = (0.0, 1.0, 0.0)
    # Trunk: the ribcage, deep and keeled down to the elbows and widest
    # behind the shoulders; the forechest; the last ribs sweeping up; a
    # narrow loin tucked up behind them; the croup sloping to the tail.
    ell((0, 0.17, 0.54), (0.16, 0.092, 0.165), (0, 1, 0.1), k=0.05)
    ell((0, 0.3, 0.5), (0.07, 0.07, 0.11), fwd, k=0.04)
    ell((0, 0.02, 0.585), (0.11, 0.085, 0.105), (0, 1, -0.35), k=0.05)
    ell((0, -0.14, 0.62), (0.12, 0.062, 0.06), (0, 1, 0.05), k=0.05)
    ell((0, -0.33, 0.615), (0.1, 0.085, 0.08), (0, 1, 0.15), k=0.05)
    # The tail: thick at the root, hanging to a point.
    cone(j["pelvis"] + np.array([0, -0.06, -0.01]), j["tail_mid"], 0.034, 0.02, k=0.025)
    cone(j["tail_mid"], j["tail_tip"], 0.019, 0.008, k=0.01)
    # Neck: muscled and deep where it meets the shoulders, its crest along
    # the top, under it the throat.
    cone((0, 0.33, 0.6), (0, 0.54, 0.755), 0.082, 0.042, k=0.04)
    cone((0, 0.37, 0.7), (0, 0.54, 0.795), 0.04, 0.026, k=0.03)
    # The eye sockets, carved under the brow.
    for sx in (1.0, -1.0):
        ell((EYE_AT[0] * sx + 0.004 * sx, EYE_AT[1], EYE_AT[2]), (0.018, 0.015, 0.013), (0, 1, 0.1), k=0.006, sub=True)
    # Head: the cranium, the occiput behind it, the brow, the cheekbones
    # flaring under the eyes, the jaw muscles, and the muzzle: a wedge from
    # the stop to the nose, its top line sloping gently down and its lip
    # line nearly level, so the head narrows and shallows to the nose; the
    # upper lips (flews) hang a little at the corners.
    # The cranium: broad and flat-topped between the ears, a low crest down
    # the middle, the occiput behind.
    ell((0, 0.585, 0.788), (0.066, 0.06, 0.04), (0, 1, -0.1), k=0.02)
    ell((0, 0.575, 0.808), (0.05, 0.012, 0.018), (0, 1, -0.15), k=0.012)
    ell((0, 0.545, 0.795), (0.03, 0.03, 0.035), fwd, k=0.02)
    for sx in (1.0, -1.0):
        # The brow over each eye, the cheekbone (zygomatic arch) flaring out
        # under and behind it, and the jaw muscle under the arch: from the
        # front the head is a wedge, broad at the cheeks, narrowing to the
        # muzzle.
        ell((0.03 * sx, 0.635, 0.806), (0.02, 0.016, 0.008), fwd, k=0.014)
        ell((0.048 * sx, 0.618, 0.768), (0.04, 0.012, 0.015), (0.25 * sx, 1, -0.1), k=0.024)
        ell((0.04 * sx, 0.598, 0.745), (0.03, 0.014, 0.024), (0, 1, -0.3), k=0.025)
    # The face between the cheeks and the muzzle, so the head runs from the
    # cheekbones into the muzzle as one wedge, not a tube between two pods.
    box((0, 0.63, 0.758), (0.03, 0.04, 0.034), fwd, r=0.018, k=0.022)
    # The muzzle: a tapering box from the stop to the nose, flat on top (the
    # bridge of the nose) and on the sides, its top line sloping gently down
    # and its lip line nearly level; then the nose pad, a little wider than
    # the muzzle's end and flat in front.
    for k in range(6):
        t = k / 5
        y = 0.655 + t * (0.775 - 0.655)
        top = 0.797 - t * (0.797 - 0.757)
        bottom = 0.721 - t * (0.721 - 0.713)
        half_w = 0.034 - t * (0.034 - 0.019)
        box((0, y, (top + bottom) / 2), (0.014, half_w, (top - bottom) / 2), fwd, r=0.011 - 0.003 * t, k=0.016)
    box((0, 0.786, 0.737), (0.009, 0.0205, 0.0165), fwd, r=0.008, k=0.008)
    for sx in (1.0, -1.0):
        # The upper lips (flews) hanging a little at the corners.
        cone((0.024 * sx, 0.66, 0.724), (0.014 * sx, 0.765, 0.716), 0.01, 0.006, k=0.012)
    for side, sx in (("l", 1.0), ("r", -1.0)):
        S = np.array([sx, 1.0, 1.0])
        sh, el, wr, ft = (j[f"{n}_{side}"] for n in ("shoulder", "elbow", "wrist", "fore_toe"))
        hp, st, hk, ht = (j[f"{n}_{side}"] for n in ("hip", "stifle", "hock", "hind_toe"))
        # Foreleg: the shoulder blade flat on the side of the chest, the
        # upper arm's muscle, the triceps behind it down to the point of the
        # elbow, then a lean forearm (muscle at the top, tendon below), the
        # wrist's knob, the pastern sloping forward, the paw.
        ell(np.array([0.072, 0.35, 0.6]) * S, (0.085, 0.02, 0.05), (0, 0.3, -1), k=0.04)
        cone(sh, el, 0.05, 0.03, k=0.03)
        ell(np.array([0.1, 0.25, 0.42]) * S, (0.075, 0.032, 0.04), (0, -0.25, -1), k=0.03)
        ell(el + np.array([0, -0.014, 0.006]), (0.026, 0.024, 0.024), k=0.012)
        cone(el + np.array([0, 0.008, -0.01]), el + (wr - el) * 0.55, 0.035, 0.024, k=0.02)
        cone(el + (wr - el) * 0.55, wr, 0.023, 0.019, k=0.015)
        # The wrist's knob (the carpal pad behind it), then the pastern.
        ell(wr + np.array([0, -0.003, 0.0]), (0.021, 0.023, 0.022), k=0.01)
        ell(wr + np.array([0, -0.02, 0.004]), (0.01, 0.012, 0.012), k=0.008)
        cone(wr, ft + np.array([0, -0.01, 0.012]), 0.017, 0.017, k=0.012)
        ell(ft + np.array([0, -0.002, 0.0]), (0.027, 0.026, 0.017), fwd, k=0.012)
        # Hind leg: the haunch (gluteals over the hip), the thigh broad and
        # deep, the quadriceps in front of the femur and the hamstrings
        # behind it, the stifle, the gaskin with the calf muscle bulging at
        # its back, the Achilles tendon to the point of the hock, the long
        # metatarsus, the paw.
        ell(np.array([0.05, -0.33, 0.6]) * S, (0.09, 0.04, 0.07), (0, 1, -0.2), k=0.06)
        # The thigh tapers from the haunch to the stifle; the quadriceps
        # run down its front; the hamstrings from the point of the buttock
        # curve down its back toward the hock.
        cone(np.array([0.065 * sx, -0.36, 0.56]), st + np.array([-0.01 * sx, -0.01, 0.02]), 0.07, 0.028, k=0.04)
        cone(np.array([0.075 * sx, -0.3, 0.54]), st + np.array([-0.005 * sx, 0.012, 0.025]), 0.04, 0.022, k=0.03)
        cone(np.array([0.06 * sx, -0.47, 0.57]), np.array([0.09 * sx, -0.41, 0.38]), 0.042, 0.03, k=0.04)
        cone(np.array([0.09 * sx, -0.41, 0.38]), st + (hk - st) * 0.35 + np.array([0, -0.025, 0]), 0.03, 0.022, k=0.03)
        ell(st, (0.03, 0.028, 0.03), k=0.015)
        gas = st + (hk - st) * 0.3 + np.array([0, -0.022, 0])
        ell(gas, (0.065, 0.026, 0.032), hk - st, k=0.025)
        cone(st + (hk - st) * 0.2, hk + np.array([0, 0.008, 0.0]), 0.03, 0.019, k=0.015)
        cone(gas + np.array([0, -0.022, -0.02]), hk + np.array([0, -0.026, 0.012]), 0.009, 0.007, k=0.01)
        ell(hk + np.array([0, -0.022, 0.006]), (0.019, 0.017, 0.017), k=0.008)
        cone(hk, ht + np.array([0, -0.012, 0.014]), 0.018, 0.017, k=0.012)
        ell(ht + np.array([0, -0.002, 0.0]), (0.027, 0.026, 0.017), fwd, k=0.012)
    # The belly tucked up hard behind the ribs, and the flank's hollow in
    # front of the thigh.
    ell((0, -0.09, 0.455), (0.15, 0.16, 0.08), (0, 1, 0.25), k=0.03, sub=True)
    return out


def sculpt_sdf(p: np.ndarray, pieces) -> np.ndarray:
    d = np.full(len(p), 1.0)
    # Every union first, then the cuts, so a cut is never filled back in.
    for fn, (lo, hi), k, sub in sorted(pieces, key=lambda piece: piece[3]):
        inside = np.all((p >= lo) & (p <= hi), axis=1)
        if not inside.any():
            continue
        q = p[inside]
        v = fn(q)
        d[inside] = _smax(d[inside], -v, k) if sub else _smin(d[inside], v, k)
    return d


def surface_nets(f: np.ndarray, origin: np.ndarray, step: float) -> tuple[np.ndarray, list]:
    """A quad mesh of the zero level of the grid `f` (naive surface nets):
    one vertex per cell the surface crosses, at the mean of its edges'
    crossings; one quad per grid edge the surface crosses."""
    inside = f < 0.0
    nx, ny, nz = f.shape
    sums = np.zeros((nx - 1, ny - 1, nz - 1, 3))
    counts = np.zeros((nx - 1, ny - 1, nz - 1))
    for axis in range(3):
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[axis] = slice(0, -1)
        sl1[axis] = slice(1, None)
        a, b = f[tuple(sl0)], f[tuple(sl1)]
        cross = (a < 0) != (b < 0)
        t = np.where(cross, a / np.where(cross, a - b, 1.0), 0.0)
        idx = np.nonzero(cross)
        pos = np.stack(idx, axis=1).astype(float)
        pos[:, axis] += t[idx]
        # The edge belongs to the (up to) four cells around it.
        others = [o for o in range(3) if o != axis]
        for d0 in (0, -1):
            for d1 in (0, -1):
                c = [idx[0].copy(), idx[1].copy(), idx[2].copy()]
                c[others[0]] = c[others[0]] + d0
                c[others[1]] = c[others[1]] + d1
                ok = np.ones(len(pos), bool)
                for ax in range(3):
                    ok &= (c[ax] >= 0) & (c[ax] < (nx, ny, nz)[ax] - 1)
                cc = tuple(ci[ok] for ci in c)
                np.add.at(sums, cc, pos[ok])
                np.add.at(counts, cc, 1)
    active = counts > 0
    vid = np.full(counts.shape, -1, np.int64)
    vid[active] = np.arange(int(active.sum()))
    verts = sums[active] / counts[active][:, None] * step + origin
    faces = []
    for axis in range(3):
        sl0 = [slice(None)] * 3
        sl1 = [slice(None)] * 3
        sl0[axis] = slice(0, -1)
        sl1[axis] = slice(1, None)
        a = inside[tuple(sl0)]
        b = inside[tuple(sl1)]
        cross = a != b
        others = [o for o in range(3) if o != axis]
        idx = np.nonzero(cross)
        flip = a[idx]
        ring = []
        for d0, d1 in ((0, 0), (-1, 0), (-1, -1), (0, -1)):
            c = [idx[0].copy(), idx[1].copy(), idx[2].copy()]
            c[others[0]] += d0
            c[others[1]] += d1
            ring.append(c)
        ok = np.ones(len(flip), bool)
        for c in ring:
            for ax in range(3):
                ok &= (c[ax] >= 0) & (c[ax] < (nx, ny, nz)[ax] - 1)
        quads = np.stack([vid[tuple(ci[ok] for ci in c)] for c in ring], axis=1)
        fl = flip[ok]
        if axis == 1:
            fl = ~fl
        quads[fl] = quads[fl][:, ::-1]
        faces.append(quads[(quads >= 0).all(axis=1)])
    return verts, np.concatenate(faces).tolist()


def sculpt_mesh(name: str, pieces, bounds, step: float, remesh: float) -> bpy.types.Object:
    """One closed surface from sculpt pieces: the field on a grid of `step`
    metres over `bounds`, meshed (surface nets), remeshed to even quads of
    `remesh` metres, and relaxed."""
    (x0, x1), (y0, y1), (z0, z1) = bounds
    xs = np.arange(x0, x1 + step, step)
    ys = np.arange(y0, y1 + step, step)
    zs = np.arange(z0, z1 + step, step)
    f = np.empty((len(xs), len(ys), len(zs)), np.float32)
    gy, gz = np.meshgrid(ys, zs, indexing="ij")
    for i, x in enumerate(xs):
        p = np.column_stack([np.full(gy.size, x), gy.ravel(), gz.ravel()])
        f[i] = sculpt_sdf(p, pieces).reshape(gy.shape)
    verts, faces = surface_nets(f, np.array([x0, y0, z0]), step)
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts.tolist(), [], faces)
    mesh.validate()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mod = obj.modifiers.new("Remesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = remesh
    relax = obj.modifiers.new("Relax", "LAPLACIANSMOOTH")
    relax.lambda_factor = 0.5
    relax.iterations = 3
    apply_all(obj)
    for poly in obj.data.polygons:
        poly.use_smooth = True
    log("sculpt", name, len(obj.data.vertices), "verts")
    return obj


def sculpt_body(js) -> bpy.types.Object:
    """The hound's body as one closed surface."""
    return sculpt_mesh("Hound", sculpt_pieces(js), SCULPT_BOUNDS, SCULPT_VOXEL, 0.007)


def sculpt_jaw(js) -> bpy.types.Object:
    """The lower jaw, its own piece on the jaw bone: the two halves of the
    mandible running forward from under the ears and meeting at the chin, a
    flat top where the gums and teeth sit, the jaw muscles at the back."""
    j = {k: np.array(v[0], float) for k, v in js.items()}
    out = []

    def cone(a, b, ra, rb, k=0.01):
        a, b = np.asarray(a, float), np.asarray(b, float)
        r = max(ra, rb) + k
        out.append((lambda p, a=a, b=b, ra=ra, rb=rb: _round_cone(p, a, b, ra, rb),
                    (np.minimum(a, b) - r, np.maximum(a, b) + r), k, False))

    root, chin = j["jaw_root"], j["chin"]
    for sx in (1.0, -1.0):
        # Each half of the mandible, deep at the angle under the ear.
        cone(np.array([0.03 * sx, 0.615, 0.694]), np.array([0.009 * sx, 0.765, 0.698]), 0.016, 0.008, k=0.01)
        cone(np.array([0.032 * sx, 0.6, 0.7]), np.array([0.03 * sx, 0.64, 0.688]), 0.02, 0.015, k=0.012)
    cone(np.array([0, 0.75, 0.696]), np.array([0, 0.778, 0.699]), 0.012, 0.009, k=0.01)
    # The flat top: cut off above the lip line.
    top = np.array([0.0, (root[1] + chin[1]) / 2, max(root[2], chin[2]) + 0.03])
    rot = _frame((0, 1, 0))
    out.append((lambda p, c=top, rot=rot: _ellipsoid(p, c, (0.2, 0.1, 0.022), rot), (top - 0.25, top + 0.25), 0.006, True))
    lo = np.minimum(root, chin) - np.array([0.06, 0.06, 0.05])
    hi = np.maximum(root, chin) + np.array([0.06, 0.04, 0.04])
    return sculpt_mesh("Jaw", out, tuple(zip(lo, hi)), 0.0025, 0.004)


def mesh_object(name, verts, faces, kind, bone, smooth=True) -> bpy.types.Object:
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.validate()
    for poly in mesh.polygons:
        poly.use_smooth = smooth
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj["kind"] = kind
    obj["bone"] = bone
    return obj


def cone(base, tip, radius, sides=6, bend=Vector((0, 0, 0))):
    """A tapered horn from a circle round `base` to `tip`, bowed by `bend`
    at its middle (three rings)."""
    axis = (tip - base).normalized()
    ref = Vector((1, 0, 0)) if abs(axis.x) < 0.9 else Vector((0, 1, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u)
    verts, faces = [], []
    rings = [(0.0, 1.0), (0.45, 0.7), (0.8, 0.35)]
    for t, s in rings:
        c = base.lerp(tip, t) + bend * math.sin(t * math.pi)
        for k in range(sides):
            a = k * math.tau / sides
            verts.append(c + (u * math.cos(a) + v * math.sin(a)) * radius * s)
    verts.append(tip)
    for r in range(len(rings) - 1):
        for k in range(sides):
            a, b = r * sides + k, r * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    last = (len(rings) - 1) * sides
    faces += [(last + k, last + (k + 1) % sides, len(verts) - 1) for k in range(sides)]
    faces.append(tuple(reversed(range(sides))))
    return verts, faces


def ellipsoid(centre, radii, rings=6, segs=10):
    verts, faces = [], []
    for i in range(1, rings):
        a = math.pi * i / rings
        for j in range(segs):
            b = math.tau * j / segs
            verts.append(centre + Vector((math.sin(a) * math.cos(b) * radii[0],
                                          math.sin(a) * math.sin(b) * radii[1],
                                          math.cos(a) * radii[2])))
    top, bottom = len(verts), len(verts) + 1
    verts += [centre + Vector((0, 0, radii[2])), centre - Vector((0, 0, radii[2]))]
    for i in range(rings - 2):
        for j in range(segs):
            a, b = i * segs + j, i * segs + (j + 1) % segs
            faces.append((a, b, b + segs, a + segs))
    last = (rings - 2) * segs
    for j in range(segs):
        faces.append((top, (j + 1) % segs, j))
        faces.append((bottom, last + j, last + (j + 1) % segs))
    return verts, faces


def tube(points, radius, sides=6):
    """A closed tube along `points`."""
    verts, faces = [], []
    for i, p in enumerate(points):
        d = (points[min(i + 1, len(points) - 1)] - points[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        v = d.cross(u)
        for k in range(sides):
            a = k * math.tau / sides
            verts.append(p + (u * math.cos(a) + v * math.sin(a)) * radius)
    for i in range(len(points) - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    faces.append(tuple(reversed(range(sides))))
    faces.append(tuple(range((len(points) - 1) * sides, len(points) * sides)))
    return verts, faces


def ear(sx) -> tuple[list, list]:
    """An ear at the top corner of the skull: a broad, rounded triangle set
    back and tipped out, its opening facing forward and a little out (so
    head-on it reads as an ear, not a spike), deeply cupped, its tip folded
    a little forward, with a torn notch; 3 mm thick."""
    rows, cols = 7, 5
    verts, faces = [], []
    # Its base sunk into the skull, so it grows out of the head.
    root = Vector((0.043 * sx, 0.567, 0.8))
    # Up the ear: out to the side, back, and up; across it, side to side,
    # turned so the opening looks forward and out.
    up = Vector((0.028 * sx, -0.016, 0.07))
    facing = Vector((0.45 * sx, 1.0, 0.0)).normalized()
    across = Vector((1.0, -0.45 * sx, 0.0)).normalized()
    for r in range(rows):
        t = r / (rows - 1)
        width = 0.056 * (1.0 - t) ** 0.6 + 0.004
        if 0.5 < t < 0.72:
            width *= 0.6  # the tear
        fold = facing * 0.012 * max(t - 0.6, 0.0) / 0.4
        for c in range(cols):
            s_ = (c / (cols - 1)) * 2.0 - 1.0
            cup = 0.013 * (1.0 - s_ * s_) * (1.0 - 0.6 * t)
            p = root + up * t + across * (s_ * width * 0.5) - facing * cup + fold
            verts.append(p)
    for r in range(rows - 1):
        for c in range(cols - 1):
            a_ = r * cols + c
            faces.append((a_, a_ + 1, a_ + cols + 1, a_ + cols))
    n = len(verts)
    off = -facing * 0.003
    verts += [v + off for v in verts]
    faces += [tuple(i + n for i in reversed(f)) for f in faces]
    for r in range(rows - 1):
        for c in (0, cols - 1):
            a_, b_ = r * cols + c, (r + 1) * cols + c
            faces.append((a_, b_, b_ + n, a_ + n) if c == 0 else (b_, a_, a_ + n, b_ + n))
    return verts, faces


# The muzzle's lip line and the jaw's, as the sculpt lays them out
# (`sculpt_pieces`, `sculpt_jaw`): from the corner of the mouth (y 0.655) to
# the nose (0.79), the muzzle's underside drops from 0.722 to 0.712 m and
# narrows from 3.4 to 1.6 cm a side; the mandible's top runs from 0.712 to
# 0.706 m, its halves closing from 3 to 0.8 cm off the middle.
MOUTH_FROM, MOUTH_TO = 0.655, 0.79


def mouth_line(upper: bool, y: float, sx: float) -> Vector:
    """Where a gum runs at `y` on side `sx`: just inside the lip."""
    t = min(max((y - MOUTH_FROM) / (MOUTH_TO - MOUTH_FROM), 0.0), 1.0)
    if upper:
        bottom = 0.722 - 0.01 * t
        half = (0.034 - 0.018 * t) * 0.72
        return Vector((sx * half, y, bottom + 0.002))
    u = min(max((y - 0.615) / (0.765 - 0.615), 0.0), 1.0)
    top = 0.692 + 0.004 * u + 0.02 - 0.01 * u
    half = 0.03 - 0.022 * u
    return Vector((sx * half * 0.85, y, top - 0.003))


def parts(js, body) -> list[bpy.types.Object]:
    """The rigid pieces, each whole on one bone: the lower jaw, eyes, ears,
    teeth, gums, toes, and claws."""
    out = []
    jaw = sculpt_jaw(js)
    jaw["kind"] = HIDE
    jaw["bone"] = "jaw"
    out.append(jaw)
    for sx in (1.0, -1.0):
        out.append(mesh_object("Ear", *ear(sx), HIDE, "head"))
        # Set back in the sockets the sculpt carves (anatomy).
        out.append(mesh_object("Eye", *ellipsoid(Vector(EYE_AT) * Vector((sx, 1, 1)), (0.0068, 0.0085, 0.0062)), EYE, "head"))
        # Gums along both jaws, the lips burned back off them, inside the
        # muzzle's sides.
        ys = np.linspace(0.63, 0.765, 7)
        out.append(mesh_object("GumUpper", *tube([mouth_line(True, y, sx) for y in ys], 0.0045), GUM, "head"))
        out.append(mesh_object("GumLower", *tube([mouth_line(False, y, sx) for y in ys], 0.004), GUM, "jaw"))
        # Teeth: incisors, a long canine, and premolars, down from the
        # muzzle and up from the jaw.
        for k, y in enumerate(np.linspace(0.64, 0.775, 8)):
            canine = k == 6
            base = mouth_line(True, y, sx) + Vector((0, 0, 0.002))
            length = 0.026 if canine else (0.011 if k < 5 else 0.014)
            out.append(mesh_object("Tooth", *cone(base, base + Vector((0.0, 0.003, -length)), 0.004 if canine else 0.0028, 5),
                                   TOOTH, "head"))
            base = mouth_line(False, y - 0.006, sx) - Vector((0, 0, 0.002))
            length = 0.02 if k == 5 else (0.01 if k < 4 else 0.012)
            out.append(mesh_object("Tooth", *cone(base, base + Vector((0.0, 0.004, length)), 0.0036 if k == 5 else 0.0026, 5),
                                   TOOTH, "jaw"))
        # Paws: four toes with pads under and claws.
        for prefix, toe_joint, bone in (("fore", "fore_toe", "fore_paw"), ("hind", "hind_toe", "hind_paw")):
            toe = js[f"{toe_joint}_{'l' if sx > 0 else 'r'}"][0]
            for k, (dx, dy) in enumerate(((-0.018, 0.012), (-0.007, 0.024), (0.007, 0.024), (0.018, 0.012))):
                c = toe + Vector((dx, dy, -0.006))
                out.append(mesh_object("Toe", *ellipsoid(c, (0.009, 0.014, 0.011), 5, 8), HIDE, f"{bone}_{'l' if sx > 0 else 'r'}"))
                out.append(mesh_object("Pad", *ellipsoid(c + Vector((0, -0.002, -0.009)), (0.007, 0.009, 0.004), 4, 8), PAD,
                                       f"{bone}_{'l' if sx > 0 else 'r'}"))
                tip = c + Vector((0, 0.022, -0.012))
                out.append(mesh_object("Claw", *cone(c + Vector((0, 0.01, 0.002)), tip, 0.004, 5, Vector((0, 0.002, 0.004))),
                                       CLAW, f"{bone}_{'l' if sx > 0 else 'r'}"))
    return out


# --- High detail ----------------------------------------------------------------


def smooth_mask(d, r0, r1):
    t = np.clip((d - r0) / (r1 - r0), 0.0, 1.0)
    return 1.0 - t * t * (3 - 2 * t)


def anatomy(p: np.ndarray, n: np.ndarray, fine: bool = True) -> np.ndarray:
    """Displacement (m, along the normal) of a starved hound's bones and
    hollows under the hide, at points `p` with normals `n`; without `fine`,
    only the broad shapes (no ribs, vertebrae, or tendons), for a coarse
    mesh."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    ax = np.abs(x)
    d = np.zeros(len(p))
    side = np.clip((np.abs(n[:, 0]) - 0.2) / 0.5, 0, 1)
    top = np.clip((n[:, 2] - 0.3) / 0.5, 0, 1)
    # Ribs: thirteen bars down each flank from the spine, sloping back as
    # they go down, the hollows between them sucked in.
    flank = smooth_mask(np.abs(y - 0.13), 0.13, 0.2) * smooth_mask(np.abs(z - 0.58), 0.1, 0.16) * side
    s = y + 0.35 * (0.66 - z)
    bars = np.cos(2 * np.pi * s / 0.034)
    if fine:
        d += flank * (0.007 * np.maximum(bars, 0) ** 0.6 - 0.006 * np.maximum(-bars, 0) ** 1.5)
    # The last ribs show to the belly's tuck.
    # A sunken belly and loin behind the ribs.
    loin = smooth_mask(np.abs(y + 0.12), 0.07, 0.15) * smooth_mask(np.abs(z - 0.58), 0.04, 0.1) * side
    d -= 0.014 * loin
    # Vertebrae: knobs down the back and up the neck, and down the tail.
    spine = smooth_mask(ax, 0.008, 0.028) * top * (y > -0.55) * (y < 0.5)
    knobs = np.maximum(np.cos(2 * np.pi * y / 0.034), 0) ** 3
    d += spine * (0.004 + (0.008 * knobs if fine else 0.003))
    # Shoulder blades: a ridge from the withers down toward the elbow.
    for sx in (1.0, -1.0):
        a = np.array([0.075 * sx, 0.37, 0.67])
        b = np.array([0.095 * sx, 0.3, 0.52])
        ab = b - a
        t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        dist = np.linalg.norm(p - (a + t[:, None] * ab), axis=1)
        d += 0.006 * smooth_mask(dist, 0.005, 0.02) * (np.sign(x) == sx)
        # Hip bones and the points of the buttock.
        for c, r, h in (((0.07 * sx, -0.27, 0.66), 0.025, 0.009), ((0.05 * sx, -0.47, 0.6), 0.02, 0.007),
                        ((0.1 * sx, -0.36, 0.55), 0.025, 0.005)):
            dist = np.linalg.norm(p - np.array(c), axis=1)
            d += h * smooth_mask(dist, 0.0, r)
        # Sunken temples behind the eyes; a brow ridge over them; cheek bones.
        for c, r, h in (((0.05 * sx, 0.6, 0.8), 0.022, -0.008), ((0.042 * sx, 0.655, 0.818), 0.014, 0.004),
                        ((0.045 * sx, 0.64, 0.765), 0.018, 0.004), ((0.042 * sx, 0.648, 0.8), 0.016, -0.006)):
            dist = np.linalg.norm(p - np.array(c), axis=1)
            d += h * smooth_mask(dist, 0.0, r)
    # Knobbly joints on thin legs: elbows, wrists, stifles, hocks; the
    # cheekbones and the back of the skull.
    for name, r, h in (("elbow", 0.028, 0.009), ("wrist", 0.02, 0.006), ("stifle", 0.03, 0.008), ("hock", 0.022, 0.008)):
        for sx in (1.0, -1.0):
            chain = FORE if name in ("elbow", "wrist") else HIND
            c = next(np.array(q) for nm, q, _ in chain if nm == name) * np.array([sx, 1.0, 1.0])
            if name == "hock":
                c = c + np.array([0.0, -0.015, 0.0])
            d += h * smooth_mask(np.linalg.norm(p - c, axis=1), 0.0, r)
    for sx in (1.0, -1.0):
        for c, r, h in (((0.055 * sx, 0.63, 0.765), 0.025, 0.008), ((0.0, 0.53, 0.8), 0.03, 0.006)):
            d += h * smooth_mask(np.linalg.norm(p - np.array(c), axis=1), 0.0, r)
    # Tendons down the backs of the lower legs.
    legs = (z < 0.3) & (z > 0.06)
    if fine:
        d += 0.0015 * legs * np.maximum(np.cos(2 * np.pi * (x * 3 + y * 2) / 0.02), 0)
    return d


def crust(p: np.ndarray, n: np.ndarray, scan: dict) -> np.ndarray:
    """The burned crust's broad relief (m): the scan's plates, raised and
    sunk. The cracks between them are too fine for the high-detail mesh's
    vertices; the bake draws them per pixel (`bake_material`)."""
    h = box_sample(scan["height"], p, n, SCAN_TILE)
    fine = box_sample(scan["height"], p * 3.1 + 0.37, n, SCAN_TILE)
    spread = max(float(np.percentile(h, 90) - np.percentile(h, 10)), 1e-3)
    return 0.0012 * (h - np.median(h)) / spread + 0.0005 * (fine - fine.mean())


def vertex_arrays(obj):
    me = obj.data
    me.calc_loop_triangles()
    p = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", p)
    nrm = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("normal", nrm)
    return p.reshape(-1, 3).astype(np.float64), nrm.reshape(-1, 3).astype(np.float64)


def set_positions(obj, p):
    obj.data.vertices.foreach_set("co", p.astype(np.float32).ravel())
    obj.data.update()


def subdivide(obj, levels):
    obj.modifiers.new("Subdivide", "SUBSURF").levels = levels
    apply_all(obj)


def color_attr(obj, name, values: np.ndarray):
    """A per-vertex float colour attribute (RGBA)."""
    attr = obj.data.color_attributes.new(name, "FLOAT_COLOR", "POINT")
    rgba = np.ones((len(values), 4), np.float32)
    rgba[:, :3] = values
    attr.data.foreach_set("color", rgba.ravel())


def paint(obj, kind: int, p: np.ndarray, rng: np.random.Generator):
    """Per-vertex albedo (`col`), roughness (`rough`), glow (`glow`, for the
    eyes), how hot the cracks run there (`heat`), and whether it is hide
    (`hide`), as colour attributes; the bake adds the cracks per pixel."""
    count = len(p)
    if kind != HIDE:
        col, rough, glow = KINDS[kind]
        cols = np.tile(np.array(col), (count, 1))
        if kind == TOOTH:
            # Yellowed and stained toward the gum.
            stain = np.clip((p[:, 2] - 0.69) / 0.02, 0, 1)
            cols *= (1.0 - 0.5 * stain)[:, None]
        color_attr(obj, "col", cols)
        color_attr(obj, "rough", np.full((count, 3), rough))
        color_attr(obj, "glow", np.tile(np.array(GLOW) * glow, (count, 1)) if glow else np.zeros((count, 3)))
        color_attr(obj, "embers", np.zeros((count, 3)))
        color_attr(obj, "hide", np.zeros((count, 3)))
        return
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    # Burned black, ashen where the hide stretches over bone (the top of the
    # back, the head, the shoulders), and scorched brown-red in patches on
    # the legs and belly where it burned less.
    blotch = np.sin(x * 37.0 + np.sin(y * 23.0) * 2.0) * np.sin(y * 29.0 + z * 17.0) * 0.5 + 0.5
    ash = np.clip((z - 0.62) / 0.15, 0, 1) * 0.6 + blotch * 0.25
    scorched = np.clip((0.45 - z) / 0.3, 0, 1) * (0.5 + 0.5 * blotch)
    black = np.array([0.011, 0.0105, 0.01])
    grey = np.array([0.05, 0.048, 0.046])
    brown = np.array([0.045, 0.018, 0.01])
    cols = black + (grey - black) * ash[:, None] + (brown - black) * scorched[:, None] * 0.7
    # The cracks run hot along the back, neck, and flanks, in patches, and
    # cold toward the legs and face.
    patch = (np.sin(x * 13.0 + 1.3) * np.sin(y * 11.0 + z * 7.0 + 0.4)
             + 0.6 * np.sin(y * 23.0 - x * 17.0 + 2.1) * np.sin(z * 19.0 + 0.7)) * 0.32 + 0.5
    heat = np.clip((z - 0.5) / 0.15, 0, 1) * np.clip((patch - 0.45) / 0.3, 0, 1) ** 1.5
    heat *= np.clip((0.66 - y) / 0.06, 0, 1)  # not on the face
    rough = 0.82 + 0.05 * rng.standard_normal(count)
    color_attr(obj, "col", np.clip(cols, 0, 1))
    color_attr(obj, "rough", np.tile(np.clip(rough, 0.3, 1.0)[:, None], (1, 3)))
    color_attr(obj, "glow", np.zeros((count, 3)))
    color_attr(obj, "embers", np.tile(heat[:, None], (1, 3)))
    color_attr(obj, "hide", np.ones((count, 3)))


# --- Baking -------------------------------------------------------------------


def new_image(name, data: bool) -> bpy.types.Image:
    img = bpy.data.images.new(name, ATLAS, ATLAS, alpha=False, float_buffer=False)
    img.colorspace_settings.name = "Non-Color" if data else "sRGB"
    return img


CRACK_IMAGE: bpy.types.Image | None = None
HEIGHT_IMAGE: bpy.types.Image | None = None


def scan_images(scan: dict):
    """The crack and height maps as Blender images, for the bake."""
    global CRACK_IMAGE, HEIGHT_IMAGE
    for key in ("crack", "height"):
        a = scan[key]
        h, w = a.shape
        img = bpy.data.images.new(f"scan_{key}", w, h, alpha=False, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        rgba = np.ones((h, w, 4), np.float32)
        rgba[:, :, 0] = rgba[:, :, 1] = rgba[:, :, 2] = a
        img.pixels.foreach_set(rgba.ravel())
        # Cycles reads only images with their pixels packed.
        img.update()
        img.pack()
        if key == "crack":
            CRACK_IMAGE = img
        else:
            HEIGHT_IMAGE = img


def bake_material(pass_name: str) -> bpy.types.Material:
    """The high-detail sources' material for one bake pass: `col`, `rough`,
    or `glow` as emission, or `normal` (a diffuse surface with the cracks
    and plates as bump). The cracks come from the scan, box-projected per
    pixel and masked to hide."""
    mat = bpy.data.materials.new(f"Bake_{pass_name}")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")

    def attr(name):
        """A colour attribute's red channel (its scalar; the node's `Fac`
        reads 0 for these) and its colour."""
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_name = name
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(a.outputs["Color"], sep.inputs[0])
        return sep.outputs["Red"], a.outputs["Color"]

    def math(op, a, b=0.0, clamp=False):
        m = nt.nodes.new("ShaderNodeMath")
        m.operation = op
        m.use_clamp = clamp
        for i, v in enumerate((a, b)):
            if isinstance(v, float):
                m.inputs[i].default_value = v
            else:
                nt.links.new(v, m.inputs[i])
        return m.outputs[0]

    def mix(a, b, fac):
        m = nt.nodes.new("ShaderNodeMix")
        m.data_type = "RGBA"
        for i, v in ((0, fac), (6, a), (7, b)):
            if isinstance(v, (float, tuple)):
                m.inputs[i].default_value = v
            else:
                nt.links.new(v, m.inputs[i])
        return m.outputs[2]

    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0 / SCAN_TILE,) * 3
    nt.links.new(coord.outputs["Object"], mapping.inputs["Vector"])

    def scan_tex(img):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = img
        t.projection = "BOX"
        t.projection_blend = 0.35
        t.interpolation = "Cubic"
        nt.links.new(mapping.outputs[0], t.inputs["Vector"])
        return t.outputs["Color"]

    hide, _ = attr("hide")
    crack = math("MULTIPLY", scan_tex(CRACK_IMAGE), hide)
    # (Named "embers": a colour attribute named "heat" reads as 0 in Cycles.)
    heat, _ = attr("embers")
    ember = math("MULTIPLY", math("POWER", math("DIVIDE", math("SUBTRACT", crack, 0.28, clamp=True), 0.45, clamp=True), 1.8), heat)
    if pass_name == "normal":
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 1.0
        bump.inputs["Distance"].default_value = 0.0025
        height = math("SUBTRACT", math("MULTIPLY", scan_tex(HEIGHT_IMAGE), math("MULTIPLY", hide, 0.4)), crack)
        nt.links.new(height, bump.inputs["Height"])
        bsdf = nt.nodes.new("ShaderNodeBsdfDiffuse")
        nt.links.new(bump.outputs[0], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs[0], out.inputs[0])
        return mat
    em = nt.nodes.new("ShaderNodeEmission")
    if pass_name == "col":
        _, col = attr("col")
        # Plate tops a touch ashier, crack walls charred black, and a hot
        # crack's floor pale.
        brighter = nt.nodes.new("ShaderNodeVectorMath")
        brighter.operation = "SCALE"
        nt.links.new(col, brighter.inputs[0])
        brighter.inputs["Scale"].default_value = 1.35
        lit = mix(col, brighter.outputs[0], math("SUBTRACT", 1.0, crack))
        value = mix(lit, (0.004, 0.004, 0.004, 1.0), math("MULTIPLY", crack, 0.85))
        value = mix(value, (0.05, 0.07, 0.09, 1.0), ember)
    elif pass_name == "rough":
        r, _ = attr("rough")
        value = math("SUBTRACT", r, math("MULTIPLY", crack, 0.25))
    else:
        _, glow = attr("glow")
        value = mix(glow, GLOW + (1.0,), ember)
    nt.links.new(value, em.inputs["Color"])
    nt.links.new(em.outputs[0], out.inputs[0])
    return mat


def bake(low, sources, kind: str, image: bpy.types.Image, attr: str = "normal", samples=1):
    """Bakes `kind` from `sources` onto `low`'s UVs into `image`; `attr` is
    the pass (`bake_material`)."""
    scene = bpy.context.scene
    scene.cycles.samples = samples
    mat = bake_material(attr)
    for s in sources:
        s.data.materials.clear()
        s.data.materials.append(mat)
    target = low.data.materials[0].node_tree
    node = target.nodes.get("BakeTarget")
    node.image = image
    target.nodes.active = node
    bpy.ops.object.select_all(action="DESELECT")
    for s in sources:
        s.select_set(True)
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    settings = scene.render.bake
    settings.use_selected_to_active = True
    settings.cage_extrusion = 0.012
    settings.max_ray_distance = 0.03
    settings.margin = 8
    if kind == "NORMAL":
        settings.normal_space = "TANGENT"
    bpy.ops.object.bake(type=kind, pass_filter={"EMIT"} if kind == "EMIT" else set())
    log("baked", kind, attr)


def pixels(img) -> np.ndarray:
    a = np.empty(ATLAS * ATLAS * 4, np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(ATLAS, ATLAS, 4)


# --- Rig and animation ----------------------------------------------------------


def build_armature(js) -> bpy.types.Object:
    arm = bpy.data.armatures.new("HoundRig")
    obj = bpy.data.objects.new("HoundRig", arm)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    for name, head, tail, parent in BONES:
        bone = arm.edit_bones.new(name)
        if name == "root":
            bone.head, bone.tail = Vector((0, 0, 0)), Vector((0, 0.2, 0))
        else:
            bone.head, bone.tail = js[head][0], js[tail][0]
        if parent:
            bone.parent = arm.edit_bones[parent]
            bone.use_connect = False
        bone.roll = 0.0
    # Point every leg bone's X axis along the body's +X so turning about X
    # swings the leg fore and aft.
    for bone in arm.edit_bones:
        bone.align_roll(Vector((0, 0, 1)) if abs(bone.vector.normalized().z) < 0.7 else Vector((0, 1, 0)))
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def rig_body(body, rig):
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    for g in ("root", "jaw"):
        if g in body.vertex_groups:
            body.vertex_groups.remove(body.vertex_groups[g])


def key_pose(rig, frame, pose):
    """Keys `pose` ({bone: (rx, ry, rz) or ((rx, ry, rz), (lx, ly, lz))}) at
    `frame`."""
    for name, value in pose.items():
        pb = rig.pose.bones[name]
        rot, loc = (value if isinstance(value[0], tuple) else (value, None))
        pb.rotation_mode = "XYZ"
        pb.rotation_euler = rot
        pb.keyframe_insert("rotation_euler", frame=frame)
        if loc is not None:
            pb.location = loc
            pb.keyframe_insert("location", frame=frame)


def all_bones_rest(rig):
    return {b.name: ((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)) for b in rig.pose.bones}


def act(rig, name, frames, pose_at):
    action = bpy.data.actions.new(name)
    rig.animation_data_create()
    rig.animation_data.action = action
    for frame in range(frames + 1):
        pose = all_bones_rest(rig)
        pose.update(pose_at(frame / frames))
        key_pose(rig, frame, pose)
    # Push it to the NLA so the exporter writes every action.
    track = rig.animation_data.nla_tracks.new()
    track.name = name
    track.strips.new(name, 0, action)
    rig.animation_data.action = None


def run_pose(t):
    """A rotary gallop at `t` (0..1) of a stride."""
    tau = math.tau
    pose = {}

    def leg(prefix, side, phase, swing, reach, knee, wrist, hind):
        p = tau * (t + phase)
        s = math.sin(p)
        c = math.cos(p)
        # A hind leg pushes back less far than it reaches, and straightens
        # as it pushes, so the paw stays under the haunch. A foreleg reaches
        # well forward in flight (`reach`), its paw flicking out ahead.
        back = max(0.0, -s)
        upper = swing * s * (1.0 - 0.45 * back if hind else 1.0) + (0.0 if hind else -reach * max(0.0, s))
        # The lower joint folds as the leg comes forward through the air.
        fold = max(0.0, c) * knee
        pose[f"{prefix}_upper_{side}"] = (upper, 0.0, 0.0)
        lower = fold + 0.35 * back if hind else -fold + 0.25 * max(0.0, s)
        pose[f"{prefix}_lower_{side}"] = (lower, 0.0, 0.0)
        pose[f"{prefix}_paw_{side}"] = ((-0.5 * fold if hind else 0.8 * fold) + wrist * s, 0.0, 0.0)

    leg("hind", "l", 0.0, 0.6, 0.0, 0.6, 0.25, True)
    leg("hind", "r", 0.08, 0.6, 0.0, 0.6, 0.25, True)
    leg("fore", "l", 0.5, -0.75, 0.25, 0.9, -0.2, False)
    leg("fore", "r", 0.58, -0.75, 0.25, 0.9, -0.2, False)
    flex = math.sin(tau * t)
    # The back curls as the hind legs reach under and stretches as they push.
    pose["pelvis"] = ((0.12 * flex, 0.0, 0.0), (0.0, 0.0, 0.0))
    pose["loin"] = (0.1 * flex, 0.0, 0.0)
    pose["ribs"] = (0.06 * flex, 0.0, 0.0)
    pose["chest"] = (-0.08 * flex, 0.0, 0.0)
    # The head carried low and level, the neck stretched out ahead (negative
    # pitches the neck down).
    pose["neck"] = (-0.6 + 0.1 * flex, 0.0, 0.0)
    pose["head"] = (0.38 - 0.08 * flex, 0.0, 0.0)
    pose["jaw"] = (0.28 + 0.06 * math.sin(tau * t * 2.0), 0.0, 0.0)
    pose["tail_1"] = (0.25 + 0.2 * math.sin(tau * t + 1.0), 0.0, 0.0)
    pose["tail_2"] = (0.2 * math.sin(tau * t + 2.0), 0.0, 0.0)
    # Rise and fall: highest in the gathered flight.
    pose["root"] = ((0.0, 0.0, 0.0), (0.0, 0.0, 0.035 * math.sin(tau * t * 2.0 + 0.6)))
    return pose


def bite_pose(t):
    """A lunge: the head and neck snap forward and down, the jaw gapes, then
    snaps shut on the way back."""
    k = math.sin(math.pi * min(1.0, t / 0.7)) if t < 0.7 else 0.0
    gape = math.sin(math.pi * min(1.0, t / 0.45)) if t < 0.45 else 0.0
    return {
        "neck": (-0.45 * k, 0.0, 0.0),
        "head": (0.3 * k, 0.0, 0.0),
        "jaw": (0.95 * gape, 0.0, 0.0),
        "chest": (-0.15 * k, 0.0, 0.0),
        "fore_upper_l": (-0.25 * k, 0.0, 0.0),
        "fore_upper_r": (-0.25 * k, 0.0, 0.0),
        "hind_upper_l": (0.2 * k, 0.0, 0.0),
        "hind_upper_r": (0.2 * k, 0.0, 0.0),
        "root": ((0.0, 0.0, 0.0), (0.0, 0.14 * k, -0.04 * k)),
    }


def idle_pose(t):
    """A pant: head low and swaying, jaw working, flanks heaving, haunches
    gathered."""
    breath = math.sin(math.tau * t * 4.0)
    return {
        "ribs": (0.02 * breath, 0.0, 0.0),
        "neck": (-0.25 + 0.02 * breath, 0.0, 0.0),
        "head": (0.1, 0.06 * math.sin(math.tau * t), 0.0),
        "jaw": (0.22 + 0.1 * max(0.0, breath), 0.0, 0.0),
        "tail_1": (0.4, 0.0, 0.08 * math.sin(math.tau * t)),
        "hind_upper_l": (0.15, 0.0, 0.0),
        "hind_upper_r": (0.15, 0.0, 0.0),
        "hind_lower_l": (0.2, 0.0, 0.0),
        "hind_lower_r": (0.2, 0.0, 0.0),
    }


# --- Final material ---------------------------------------------------------------


def final_material(images: dict[str, bpy.types.Image]) -> bpy.types.Material:
    """The glTF material: albedo, a packed occlusion/roughness/metallic
    map, the normal map, and the glow."""
    mat = bpy.data.materials.new("HoundHide")
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    out = nt.nodes["Material Output"]

    def tex(name, data):
        node = nt.nodes.new("ShaderNodeTexImage")
        node.image = images[name]
        node.image.colorspace_settings.name = "Non-Color" if data else "sRGB"
        return node

    nt.links.new(tex("albedo", False).outputs["Color"], bsdf.inputs["Base Color"])
    orm = tex("orm", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(orm.outputs["Color"], sep.inputs[0])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(tex("normal", True).outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
    nt.links.new(tex("glow", False).outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = GLOW_STRENGTH
    # Occlusion goes through the exporter's settings group.
    group = bpy.data.node_groups.get("glTF Material Output") or bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree")
    if "Occlusion" not in [s.name for s in group.interface.items_tree]:
        group.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    gnode = nt.nodes.new("ShaderNodeGroup")
    gnode.node_tree = group
    nt.links.new(sep.outputs["Red"], gnode.inputs["Occlusion"])
    nt.links.new(bsdf.outputs[0], out.inputs[0])
    return mat


def preview(directory: Path, objs):
    """Cycles stills of the finished hound, for a quick look."""
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48
    scene.render.resolution_x, scene.render.resolution_y = 900, 700
    world = bpy.data.worlds.new("W")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.025, 0.03, 1)
    scene.world = world
    for name, rot, energy in (("Key", (0.9, 0.0, 2.2), 4.0), ("Rim", (1.2, 0.0, -0.9), 3.0)):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "SUN"))
        light.data.energy = energy
        light.rotation_euler = rot
        bpy.context.collection.objects.link(light)
    cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
    bpy.context.collection.objects.link(cam)
    scene.camera = cam
    directory.mkdir(parents=True, exist_ok=True)
    for i, (pos, look, lens) in enumerate((((1.6, 0.4, 0.75), (0, 0.0, 0.45), 40), ((0.45, 1.1, 0.78), (0, 0.65, 0.72), 60),
                                            ((0.9, -1.1, 1.1), (0, -0.1, 0.5), 45), ((0.25, 0.95, 0.72), (0, 0.7, 0.73), 85))):
        cam.location = pos
        d = Vector(look) - Vector(pos)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        cam.data.lens = lens
        scene.render.filepath = str(directory / f"hound_{i}.png")
        bpy.ops.render.render(write_still=True)


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    preview_dir = Path(args[args.index("--preview") + 1]) if "--preview" in args else None
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    # Debian's Blender has no OpenImageDenoise.
    scene.cycles.use_denoising = False
    rng = np.random.default_rng(7)
    scan = fetch_scan()
    scan_images(scan)
    js = joints()

    body = sculpt_body(js)
    # The starved shape goes into the game mesh's silhouette too (sunken
    # loin, ribs, bony joints); the high-detail copy adds the fine relief.
    p, n = vertex_arrays(body)
    set_positions(body, p + n * anatomy(p, n, fine=False)[:, None])
    pieces = parts(js, body)
    # High-detail copies: the body and the lower jaw sculpted; the rest as is.
    high_body = body.copy()
    high_body.data = body.data.copy()
    bpy.context.collection.objects.link(high_body)
    subdivide(high_body, 1)
    highs = [high_body]
    for piece in pieces:
        h = piece.copy()
        h.data = piece.data.copy()
        bpy.context.collection.objects.link(h)
        if piece.name.startswith("Jaw"):
            subdivide(h, 1)
        highs.append(h)
    for h in highs:
        p, n = vertex_arrays(h)
        kind = h.get("kind", HIDE)
        if kind == HIDE:
            disp = crust(p, n, scan)
            if h is high_body:
                # The base carries the broad anatomy; add the fine (ribs,
                # vertebrae, tendons) and sharpen the rest a little.
                disp = disp + anatomy(p, n) - 0.65 * anatomy(p, n, fine=False)
            set_positions(h, p + n * disp[:, None])
        paint(h, kind, p, rng)
        log("high", h.name, len(p), "verts")

    # The game mesh: the body decimated and rigged, the parts joined on, each
    # whole on its bone.
    dec = body.modifiers.new("Decimate", "DECIMATE")
    # Decimate counts triangles; the skin mesh is quads.
    dec.ratio = min(1.0, BODY_FACES / (2.0 * len(body.data.polygons)))
    apply_all(body)
    rig = build_armature(js)
    rig_body(body, rig)
    for piece in pieces:
        if piece.name.startswith("Jaw"):
            dec = piece.modifiers.new("Decimate", "DECIMATE")
            dec.ratio = 0.45
            apply_all(piece)
        group = piece.vertex_groups.new(name=piece["bone"])
        group.add(list(range(len(piece.data.vertices))), 1.0, "REPLACE")
        piece.select_set(False)
    low = join([body] + pieces)
    low.name = "Hound"
    bpy.ops.object.select_all(action="DESELECT")
    low.select_set(True)
    bpy.context.view_layer.objects.active = low
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    # Triangles only: the caps of the teeth and gums are n-gons, which have
    # no tangent space.
    bpy.ops.mesh.quads_convert_to_tris()
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.004, area_weight=0.0)
    bpy.ops.object.mode_set(mode="OBJECT")
    low.data.materials.clear()
    target = bpy.data.materials.new("BakeTarget")
    target.use_nodes = True
    node = target.node_tree.nodes.new("ShaderNodeTexImage")
    node.name = "BakeTarget"
    low.data.materials.append(target)
    log("low", len(low.data.polygons), "faces")

    images = {k: new_image(f"hound_{k}", k != "albedo" and k != "glow") for k in ("albedo", "rough", "glow", "normal", "ao")}
    bake(low, highs, "EMIT", images["albedo"], "col")
    bake(low, highs, "EMIT", images["rough"], "rough")
    bake(low, highs, "EMIT", images["glow"], "glow")
    bake(low, highs, "NORMAL", images["normal"], "normal")
    bake(low, highs, "AO", images["ao"], "normal", samples=32)
    orm = new_image("hound_orm", True)
    ao = pixels(images["ao"])[:, :, 0]
    rough = pixels(images["rough"])[:, :, 0]
    packed = np.zeros((ATLAS, ATLAS, 4), np.float32)
    packed[:, :, 0] = np.clip(ao * 0.8 + 0.2, 0, 1)
    packed[:, :, 1] = rough
    packed[:, :, 3] = 1.0
    orm.pixels.foreach_set(packed.ravel())
    images["orm"] = orm
    for h in highs:
        bpy.data.objects.remove(h)
    # Save each map, then point the material at the saved file, so the
    # exporter writes the baked pixels.
    bakes = CACHE / "bake"
    bakes.mkdir(parents=True, exist_ok=True)
    for key, img in list(images.items()):
        path = bakes / f"hound_{key}.png"
        img.filepath_raw = str(path)
        img.file_format = "PNG"
        img.save()
        log("map", key, "mean", float(pixels(img)[:, :, :3].mean()))
        loaded = bpy.data.images.load(str(path), check_existing=False)
        loaded.name = f"hound_{key}"
        images[key] = loaded
    low.data.materials.clear()
    low.data.materials.append(final_material(images))
    for img in images.values():
        img.pack()

    act(rig, "run", round(0.42 * FPS), run_pose)
    act(rig, "bite", round(0.35 * FPS), bite_pose)
    act(rig, "idle", 2 * FPS, idle_pose)

    if preview_dir is not None:
        preview(preview_dir, [low])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    low.select_set(True)
    rig.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(OUT),
        export_format="GLB",
        use_selection=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_yup=True,
        export_apply=False,
        export_normals=True,
        export_tangents=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_skins=True,
        export_morph=False,
        export_force_sampling=True,
    )
    log("wrote", OUT.relative_to(ROOT), len(low.data.polygons), "faces")


if __name__ == "__main__":
    main()
