"""The soldier's combat shirt, modelled from the body it is worn on, with a
high-detail source to bake from (run inside Blender by
tools/blender_characters.py, through tools/blender_hilo.py's bake).

A combat shirt is two fabrics: a stretch-knit torso that sits under the plate
carrier, and ripstop sleeves joined to it by raglan seams that run from the
collar to the armpit. Each sleeve carries a pocket on the upper arm with a
flap and a hook-and-loop patch field, a padded elbow panel, and a cuff that
closes with a tab over the glove. A ripstop mock collar stands up the neck with
a short zip at the front.

The shirt starts as the body itself, cut at the hem, the collar, and the
cuffs (so every vertex keeps the body's shape and its skin weights move it as
the body moves), smoothed so it hides the anatomy under it, and pushed out by
how loose the cloth is there. The game mesh is that shell subdivided once,
with the large forms (pocket, flap, elbow pads, collar, cuff, the biggest
folds) as geometry, then decimated. The high-detail mesh is the same shell
subdivided three times (about 2 mm edges) with everything: compression folds
inside the elbows, bunching above the cuffs, drape under the arms, tuck folds
at the hem, raglan and underarm seams with their stitching, the pocket's
stitched edges and flap lip, quilted elbow pads, the zip's teeth, and the
cuff's double hem.

Blender's axes: +Z up, -Y forward. The soldier's rest pose is a T-pose with
the palms down: the upper arm's outer (lateral) side faces +Z, the elbow
points back (+Y), and its crease faces forward (-Y).
"""

from __future__ import annotations

import dataclasses
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector

import blender_hilo as hl

# Per-vertex properties of the high-detail shirt: (albedo, roughness, leather
# grain, hook-and-loop, knit). The palette role tints them all; the albedo is
# only the difference between panels.
PANELS = {
    "knit": (0.46, 0.93, 0.0, 0.0, 1.0),
    "ripstop": (0.5, 0.86, 0.0, 0.0, 0.0),
    "cordura": (0.43, 0.8, 0.45, 0.0, 0.0),
    "velcro": (0.4, 0.95, 0.0, 1.0, 0.0),
    "thread": (0.6, 0.9, 0.0, 0.0, 0.0),
    "zip": (0.24, 0.55, 0.3, 0.0, 0.0),
}
PANEL_INDEX = {k: i for i, k in enumerate(PANELS)}

# Where the shell is cut, in metres past the wrist joint along the forearm:
# the cuff overlaps the top of the short glove.
CUFF_PAST_WRIST = 0.009
BONES = ["DEF-hips", "DEF-spine", "DEF-neck", "DEF-shoulder.", "DEF-upper_arm.", "DEF-forearm."]


def log(*args):
    print("[wardrobe]", *args, flush=True)


smoothstep = hl.smoothstep


def bump(x, centre, width):
    return np.exp(-(((x - centre) / width) ** 2))


class Noise:
    """Smooth deterministic noise in space: a sum of plane waves with fixed
    directions and phases (the build must give the same shirt every time)."""

    def __init__(self, seed: int, waves: int = 7):
        rng = np.random.default_rng(seed)
        d = rng.normal(size=(waves, 3))
        self.dirs = d / np.linalg.norm(d, axis=1, keepdims=True)
        self.phase = rng.uniform(0, 2 * math.pi, waves)
        self.mult = rng.uniform(0.7, 1.4, waves)

    def __call__(self, p: np.ndarray, scale: float) -> np.ndarray:
        """Values in about [-1, 1], varying over `scale` metres."""
        k = 2 * math.pi / scale
        out = np.zeros(len(p))
        for d, ph, m in zip(self.dirs, self.phase, self.mult):
            out += np.sin((p @ d) * k * m + ph)
        return out / math.sqrt(len(self.phase) * 0.5) * 0.5


class Arm:
    """One arm's frame from the skeleton's rest pose: distance along the arm
    from the shoulder joint, and the angle around it (0 = outer side, up in
    the T-pose; +pi/2 = front; -pi/2 = back, where the elbow points)."""

    def __init__(self, frames: dict, side: str):
        def head(n):
            return np.array(tuple(frames[n][0]))

        self.side = side
        self.sign = 1.0 if side == "L" else -1.0
        self.shoulder = head(f"DEF-upper_arm.{side}")
        self.elbow_joint = head(f"DEF-forearm.{side}")
        self.wrist = head(f"DEF-hand.{side}")
        self.axis = hl.unit(self.wrist - self.shoulder)
        self.elbow = float((self.elbow_joint - self.shoulder) @ self.axis)
        self.cut = float((self.wrist - self.shoulder) @ self.axis) + CUFF_PAST_WRIST
        up = np.array([0.0, 0.0, 1.0])
        self.up = hl.unit(up - self.axis * up.dot(self.axis))
        self.front = np.cross(self.axis, self.up)
        if self.front[1] > 0:
            self.front = -self.front

    def coords(self, p: np.ndarray):
        d = p - self.shoulder
        t = d @ self.axis
        r = d - np.outer(t, self.axis)
        rho = np.linalg.norm(r, axis=1)
        theta = np.arctan2(r @ self.front, r @ self.up)
        return t, theta, rho


def wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


def rounded_rect(u, v, hu, hv, radius):
    """Signed distance to a rounded rectangle centred on the origin (negative
    inside)."""
    qu = np.abs(u) - hu + radius
    qv = np.abs(v) - hv + radius
    outside = np.hypot(np.maximum(qu, 0), np.maximum(qv, 0))
    inside = np.minimum(np.maximum(qu, qv), 0)
    return outside + inside - radius


def stitch(dist, along, inset, pitch=0.0032, width=0.00045):
    """A dashed line of thread `inset` inside an edge whose signed distance
    is `dist`: (groove depth 0..1, thread 0..1)."""
    line = bump(dist, -inset, width)
    dash = (np.cos(along * 2 * math.pi / pitch) > -0.1).astype(float)
    return line, line * dash


def crease(phase):
    """A cloth fold across `phase` (period 2 pi): rounded ridges where the
    cloth buckles out and tight creases where it pinches in, from -1 (the
    crease) to 1 (the ridge)."""
    return 2.0 * np.abs(np.sin(phase / 2)) ** 0.6 - 1.0


def wrinkle_lines(field, width: float):
    """Thin creases along the zero lines of a smooth noise `field` (0..1)."""
    return smoothstep(width, 0.0, np.abs(field))


def grid_blur(a: np.ndarray, passes: int, axis: int, wrap_axis: bool):
    """A [1 2 1] blur `passes` times along `axis`, wrapping or clamping at the
    ends."""
    for _ in range(passes):
        if wrap_axis:
            a = (np.roll(a, 1, axis) + 2 * a + np.roll(a, -1, axis)) / 4
        else:
            lo = np.take(a, [0], axis)
            hi = np.take(a, [-1], axis)
            prev = np.concatenate([lo, np.take(a, range(a.shape[axis] - 1), axis)], axis)
            nxt = np.concatenate([np.take(a, range(1, a.shape[axis]), axis), hi], axis)
            a = (prev + 2 * a + nxt) / 4
    return a


def shift_rows(a: np.ndarray, dt: int) -> np.ndarray:
    """`a` moved `dt` rows along axis 0, the end rows repeated."""
    out = np.roll(a, dt, 0)
    if dt > 0:
        out[:dt] = a[:1]
    elif dt < 0:
        out[dt:] = a[-1:]
    return out


def close_grid(a: np.ndarray, reach_t: int, reach_h: int) -> np.ndarray:
    """Morphological closing (the largest value nearby, then the smallest of
    those): fills hollows narrower than the window, keeps bulges as they are."""
    def sweep(a, op):
        out = a.copy()
        for dt in range(-reach_t, reach_t + 1):
            shifted = shift_rows(a, dt)
            for dh in range(-reach_h, reach_h + 1):
                out = op(out, np.roll(shifted, dh, 1))
        return out
    return sweep(sweep(a, np.maximum), np.minimum)


def close_limb(co: np.ndarray, origin: np.ndarray, axis: np.ndarray, t, theta, rho, src, on, w, reach: float, cap: float,
               length: float, slots: int = 32) -> np.ndarray:
    """Points `on` a limb pushed out to a closing of the limb's radius in its
    own coordinates (distance `t` along `axis` from `origin`, angle `theta`
    round it): the largest radius within `reach` along the limb and three
    slots round it, then the smallest of those, so every hollow narrower than
    the window fills (by at most `cap`, blended in by `w`) while the bulges
    stay as they are. Only the points in `src` set the radius."""
    step = 0.01
    rows = int((length + 0.1) / step) + 1
    ti = np.clip(((t + 0.05) / step).astype(int), 0, rows - 1)
    hi = ((theta + math.pi) / (2 * math.pi) * slots).astype(int) % slots
    env = np.full((rows, slots), -1.0)
    np.maximum.at(env, (ti[src], hi[src]), rho[src])
    # Empty cells take their row's mean radius.
    for r in range(rows):
        row = env[r]
        if (row < 0).all():
            continue
        row[row < 0] = row[row >= 0].mean()
    filled = (env >= 0).any(axis=1)
    first, last = np.argmax(filled), len(filled) - 1 - np.argmax(filled[::-1])
    env[:first] = env[first]
    env[last + 1:] = env[last]
    closed = close_grid(env, int(round(reach / 2 / step)), 3)
    closed = grid_blur(grid_blur(closed, 3, 0, False), 2, 1, True)
    # Bilinear lookup at each point.
    ft = np.clip((t + 0.05) / step - 0.5, 0, rows - 1.001)
    fh = (theta + math.pi) / (2 * math.pi) * slots - 0.5
    t0 = np.floor(ft).astype(int)
    h0 = np.floor(fh).astype(int)
    at, ah = ft - t0, fh - h0
    t1 = np.minimum(t0 + 1, rows - 1)
    h0w, h1w = h0 % slots, (h0 + 1) % slots
    r_env = (closed[t0, h0w] * (1 - at) * (1 - ah) + closed[t1, h0w] * at * (1 - ah)
             + closed[t0, h1w] * (1 - at) * ah + closed[t1, h1w] * at * ah)
    push = w * np.minimum(np.maximum(r_env - rho, 0.0), cap)
    radial = (co - origin - np.outer(t, axis)) / np.maximum(rho, 1e-6)[:, None]
    moved = origin + np.outer(t, axis) + radial * (rho + push)[:, None]
    out = co.copy()
    out[on] = moved[on]
    return out, push


def loosen_sleeves(base, arms: list["Arm"], reach: float = 0.05, cap: float = 0.009):
    """A sleeve is a tube of cloth: it bridges the hollows between the muscles
    (the dip above the elbow, the grooves between biceps and triceps and
    along the forearm) instead of following them (`close_limb`), so the
    sleeve does not balloon either. It keeps the body's shape at the raglan
    seam and joins the closing down the upper arm."""
    co = hl.coords(base)
    x, z = co[:, 0], co[:, 2]
    seam_x = np.minimum(0.075 + (1.505 - z) * 0.62, 0.19)
    for arm in arms:
        t, theta, rho = arm.coords(co)
        on = ((x * arm.sign) > seam_x - 0.03) & (t > -0.04) & (t < arm.cut + 0.03) & (rho > 1e-4)
        # Only the arm itself sets the radius (not the shoulder and chest
        # around its root).
        src = on & (t > 0.04)
        co, push = close_limb(co, arm.shoulder, arm.axis, t, theta, rho, src, on, smoothstep(0.02, 0.1, t) * on, reach, cap, arm.cut)
        log(f"sleeve {arm.side}: hollows filled up to {float(push[on].max()) * 1000:.0f} mm, "
            f"mean {float(push[on & (t > 0.1)].mean()) * 1000:.1f} mm")
    hl.set_coords(base, co)


def loosen_legs(base, legs: list["Leg"], reach: float = 0.18, cap: float = 0.014):
    """Trouser legs are tubes of cloth too: they bridge the fold under the
    seat, the hollows round the knee, and the dip of the shin instead of
    clinging to them like leggings (`close_limb`). From below the crotch to
    above the boot; the inner thigh is left as it is (the legs must not
    meet)."""
    co = hl.coords(base)
    for leg in legs:
        t, theta, rho = leg.coords(co)
        length = float(np.linalg.norm(leg.ankle - leg.hip))
        on = ((co[:, 0] * leg.sign) > 0.0) & (t > 0.0) & (t < length) & (rho > 1e-4) & (rho < 0.2)
        inner = smoothstep(0.3, 0.9, -np.sin(theta))
        w = smoothstep(0.05, 0.14, t) * smoothstep(length - 0.12, length - 0.2, t) * (1.0 - inner) * on
        co, push = close_limb(co, leg.hip, leg.axis, t, theta, rho, on & (t > 0.06), on, w, reach, cap, length)
        log(f"trouser leg {leg.side}: hollows filled up to {float(push[on].max()) * 1000:.0f} mm, "
            f"mean {float(push[on & (t > 0.1)].mean()) * 1000:.1f} mm")
    hl.set_coords(base, co)


def upper_hull(t: np.ndarray, r: np.ndarray) -> np.ndarray:
    """The smallest concave function over the points (t, r), sampled at `t`
    (sorted): a string pulled taut over the radius profile."""
    hull: list[int] = []
    for i in range(len(t)):
        while len(hull) >= 2:
            a, b = hull[-2], hull[-1]
            if (r[b] - r[a]) * (t[i] - t[a]) <= (r[i] - r[a]) * (t[b] - t[a]):
                hull.pop()
            else:
                break
        hull.append(i)
    return np.interp(t, t[hull], r[hull])


def taut_legs(p: np.ndarray, legs: list["Leg"], top: float, bottom: float, cap: float, slots: int = 32) -> np.ndarray:
    """How far each point of a trouser shell moves out along its leg's radius
    so the cloth falls straight from the thigh to the knee and from the knee
    to the boot instead of following the muscles: in each direction round
    the leg, the radius profile from `top` to `bottom` (distances down the
    leg) is replaced by a string pulled taut over it, by at most `cap`.
    Not on the inner thigh, where the legs nearly touch."""
    out = np.zeros((len(p), 3))
    step = 0.01
    for leg in legs:
        t, theta, rho = leg.coords(p)
        on = ((p[:, 0] * leg.sign) > 0.0) & (rho > 1e-4) & (rho < 0.2)
        rows = int((bottom - top) / step) + 1
        ts = top + np.arange(rows) * step
        env = np.zeros((rows, slots))
        ti = np.clip(np.round((t - top) / step).astype(int), 0, rows - 1)
        hi = ((theta + math.pi) / (2 * math.pi) * slots).astype(int) % slots
        inside = on & (t >= top) & (t <= bottom)
        np.maximum.at(env, (ti[inside], hi[inside]), rho[inside])
        hull = np.zeros_like(env)
        for h in range(slots):
            col = env[:, h]
            ok = col > 0
            if ok.sum() < 2:
                continue
            hull[:, h] = upper_hull(ts[ok], col[ok]) if ok.all() else np.interp(ts, ts[ok], upper_hull(ts[ok], col[ok]))
        hull = grid_blur(grid_blur(hull, 2, 0, False), 1, 1, True)
        fh = (theta + math.pi) / (2 * math.pi) * slots - 0.5
        h0 = np.floor(fh).astype(int)
        ah = fh - h0
        ft = np.clip((t - top) / step, 0, rows - 1.001)
        t0 = np.floor(ft).astype(int)
        at = ft - t0
        t1 = np.minimum(t0 + 1, rows - 1)
        h0w, h1w = h0 % slots, (h0 + 1) % slots
        r_env = (hull[t0, h0w] * (1 - at) * (1 - ah) + hull[t1, h0w] * at * (1 - ah)
                 + hull[t0, h1w] * (1 - at) * ah + hull[t1, h1w] * at * ah)
        inner = smoothstep(0.3, 0.9, -np.sin(theta))
        w = on * smoothstep(top, top + 0.06, t) * smoothstep(bottom, bottom - 0.04, t) * (1.0 - inner)
        push = w * np.clip(r_env - rho, 0.0, cap)
        radial = (p - leg.hip - np.outer(t, leg.axis)) / np.maximum(rho, 1e-6)[:, None]
        out += radial * push[:, None]
        log(f"trouser leg {leg.side}: taut by up to {float(push.max()) * 1000:.0f} mm, "
            f"mean {float(push[w > 0.5].mean()) * 1000:.1f} mm")
    return out


def taut_seat(p: np.ndarray, waist: float, cap: float) -> np.ndarray:
    """How far each point at the back of a trouser shell moves back so the
    seat spans the cleft between the buttocks, as cloth does, instead of
    following it: in each 1 cm slice from just above the crotch to below
    the waistband, the back's depth across the body is replaced by a string
    pulled taut over it, by at most `cap`."""
    out = np.zeros((len(p), 3))
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    mid = (np.abs(x) < 0.015) & (z > 0.6) & (z < waist)
    crotch = float(z[mid].min()) if mid.any() else 0.82
    lo, hi = crotch + 0.015, waist - 0.03
    for z0 in np.arange(lo, hi, 0.01):
        sl = (np.abs(z - z0) < 0.006) & (y > 0.0)
        if sl.sum() < 4:
            continue
        idx = np.nonzero(sl)[0]
        order = idx[np.argsort(x[idx])]
        hull = upper_hull(x[order], y[order])
        w = smoothstep(lo, lo + 0.04, z0) * smoothstep(hi, hi - 0.03, z0)
        out[order, 1] = np.clip(hull - y[order], 0.0, cap) * w
    log(f"trousers: seat taut by up to {float(out[:, 1].max()) * 1000:.0f} mm (crotch at {crotch:.3f} m)")
    return out


def shirt_shape(p: np.ndarray, n: np.ndarray, arms: list[Arm], hem: float, collar: tuple[float, float], detail: bool,
                waist: float = 1.07, parts: tuple[str, ...] = ("ease", "folds", "pose_folds", "torso_folds", "features")):
    """How far each point of the smoothed body moves out along its normal to
    become the shirt and, for the high-detail shirt, the panel it is on. With
    `detail` off only the large forms remain (the game mesh). `parts` picks
    the terms: the ease (how loose the cloth is), the sleeves' modelled folds
    (which a cloth-draped shirt gets from blender_cloth instead), the folds
    of the bent elbow (the cloth is draped straight), the torso's tuck and
    armpit folds, and the features (seams, pocket, pads, collar, cuff)."""
    E, F, P, T, X = (float(k in parts) for k in ("ease", "folds", "pose_folds", "torso_folds", "features"))
    noise = Noise(7)
    noise2 = Noise(11)
    noise3 = Noise(13)
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    xs = np.abs(x)
    count = len(p)
    disp = np.full(count, 0.0045 * E)
    panel = np.full(count, PANEL_INDEX["knit"])
    thread = np.zeros(count)
    fine = 1.0 if detail else 0.0

    # Raglan seams: from the collar down to the armpit, front and back.
    seam_x = np.minimum(0.075 + (1.505 - z) * 0.62, 0.19)
    seam_d = xs - seam_x
    sleeve = seam_d > 0
    panel[sleeve] = PANEL_INDEX["ripstop"]
    up_body = z > 1.28
    # Collar: what is left of the neck above the shoulders.
    collar_front, collar_back = collar
    collar_top = collar_front + (collar_back - collar_front) * smoothstep(-0.07, 0.06, y)
    on_collar = (xs < 0.085) & (z > 1.465) & ~sleeve
    panel[on_collar] = PANEL_INDEX["ripstop"]

    # Torso: a snug knit, flat where it is tucked under the waistband, with
    # tuck folds bloused over it, and a little looser under the arms.
    torso = ~sleeve
    # Into the trousers the shirt lies flat on the body before their top
    # edge, whose turned-in lip reaches 4 mm in: the two never cross (they
    # did, and the crossing baked into a torn dark band at the waist).
    disp -= smoothstep(waist + 0.014, waist - 0.004, z) * 0.0038 * E
    hem_k = bump(z, waist + 0.04, 0.035) * torso * smoothstep(waist + 0.008, waist + 0.024, z)
    disp += hem_k * 0.0015 * E
    tuck = crease(x * 2 * math.pi / 0.036 + noise(p, 0.12) * 2.2) * smoothstep(0.0, 0.7, noise2(p, 0.2) + 0.6)
    disp += hem_k * tuck * 0.0022 * (0.6 + 0.4 * fine) * T
    armpit = bump(z, 1.33, 0.06) * smoothstep(0.08, 0.15, xs) * torso
    drape = crease((z * 0.8 - np.abs(y) * 0.6 + xs * 0.5) * 2 * math.pi / 0.034 + noise(p, 0.08) * 1.5)
    disp += armpit * (0.002 * E + drape * (0.0026 + 0.0006 * fine) * T)
    # Fine creases in the knit where it shows: the shoulders, the collar
    # bone, and above the waist.
    if detail:
        lines = wrinkle_lines(noise3(p * np.array([1.0, 1.0, 0.45]), 0.09), 0.1)
        disp -= lines * torso * 0.0005 * T

    # The raglan seam: a felled seam (two ridges and a groove) with two rows
    # of stitching, where it is not under the carrier's straps.
    if detail and X:
        on_seam = up_body & (z < 1.52)
        ridge = bump(seam_d, 0.0, 0.004) * on_seam
        disp += ridge * 0.0005
        for d in (-0.0028, 0.0028):
            line = bump(seam_d, d, 0.0005) * on_seam
            dash = (np.cos(z * 2 * math.pi / 0.0032) > -0.1).astype(float)
            disp -= line * 0.0002
            thread += line * dash

    # Collar: stands off the neck with a rolled, stitched top edge and a zip
    # down the front.
    ck = on_collar * smoothstep(1.465, 1.49, z)
    disp += ck * 0.0025 * X
    from_top = collar_top - z
    roll = bump(from_top, 0.004, 0.004) * on_collar
    disp += roll * 0.0014 * X
    front = y < 0
    zip_x = np.abs(x)
    on_zip = front & (zip_x < 0.0075) & (z > 1.36) & (z < collar_top + 0.01)
    if detail and X:
        for d in (0.009, 0.016):
            line = bump(from_top, d, 0.0005) * on_collar
            disp -= line * 0.0002
            thread += line * (np.cos(x * 2 * math.pi / 0.0032 + y * 40) > -0.1)
        tape = on_zip & (zip_x > 0.0022)
        teeth = on_zip & (zip_x <= 0.0022)
        disp += teeth * (0.0005 + 0.0005 * (np.cos(z * 2 * math.pi / 0.0026) > 0))
        disp -= tape * 0.0002
        panel[on_zip] = PANEL_INDEX["zip"]
        # The zip's stitching down both sides of the tape.
        line = bump(zip_x, 0.0068, 0.0005) * on_zip
        thread += line * (np.cos(z * 2 * math.pi / 0.0032) > -0.1)
    # The pull, folded down at the top of the zip.
    pull = front & (zip_x < 0.007) & (from_top > 0.006) & (from_top < 0.03)
    disp += pull * 0.0018 * smoothstep(0.03, 0.022, from_top) * X
    if detail and X:
        panel[pull] = PANEL_INDEX["zip"]

    for arm in arms:
        mine = (x * arm.sign) > 0
        t, theta, rho = arm.coords(p)
        on_arm = mine & sleeve
        # Ease: looser along the arm, snug at the cuff.
        from_cut = arm.cut - t
        loose = smoothstep(0.0, 0.08, t) * smoothstep(0.03, 0.07, from_cut)
        disp += on_arm * loose * 0.004 * E
        # The slack hangs under the arm (down in the T-pose, palms down;
        # toward the body as the arms come in).
        sag = smoothstep(0.1, 0.9, -np.cos(theta)) * smoothstep(0.03, 0.12, t) * smoothstep(0.05, 0.1, from_cut)
        disp += on_arm * sag * 0.0035 * F

        # Cuff: the last 40 mm, double-stitched at the hem and closed with a
        # hook-and-loop tab over the back of the wrist (up, palms down).
        cuff = on_arm & (from_cut < 0.042)
        disp += cuff * smoothstep(0.042, 0.036, from_cut) * 0.0008 * X
        tab_u = rho * wrap(theta)
        tab = on_arm & (np.abs(tab_u) < 0.017) & (from_cut > 0.006) & (from_cut < 0.036)
        tab_k = smoothstep(0.017, 0.013, np.abs(tab_u)) * smoothstep(0.006, 0.01, from_cut) * smoothstep(0.036, 0.032, from_cut)
        disp += on_arm * tab_k * 0.0016 * X
        if detail and X:
            panel[tab & (tab_k > 0.5)] = PANEL_INDEX["velcro"]
            for d in (0.004, 0.034):
                line = bump(from_cut, d, 0.0005) * on_arm
                disp -= line * 0.0002
                thread += line * (np.cos(theta * 120) > -0.1)

        # Bunching above the cuff, where the sleeve is pushed up the
        # forearm: stacked rings that zigzag round the arm. Modelled in the
        # game mesh too, so they break the forearm's outline.
        bunch = smoothstep(0.042, 0.065, from_cut) * smoothstep(0.19, 0.11, from_cut) * on_arm
        ring = crease(from_cut * 2 * math.pi / 0.027 + np.sin(theta * 2 + noise(p, 0.1) * 2.0) * 1.8)
        disp += bunch * (0.002 + ring * (0.0042 + 0.0008 * fine)) * F

        # Inside the elbow: compression folds fanning out from the crease.
        inner = smoothstep(0.1, 0.75, np.cos(theta - math.pi / 2)) * bump(t, arm.elbow, 0.06) * on_arm
        fan = crease((t - arm.elbow) * 2 * math.pi / 0.03 * (1.0 + 0.35 * np.abs(wrap(theta - math.pi / 2)))
                     + noise(p, 0.07) * 2.4 + noise2(p, 0.03) * 0.8)
        disp += inner * fan * (0.0045 + 0.001 * fine) * P
        # Down the underside of the upper arm: slack drape, twisting toward
        # the armpit.
        under = smoothstep(0.2, 0.9, -np.cos(theta)) * smoothstep(0.02, 0.08, t) * smoothstep(arm.elbow - 0.02, arm.elbow - 0.09, t) * on_arm
        twist = crease((t * 0.85 + rho * theta * 0.5) * 2 * math.pi / 0.05 + noise2(p, 0.1) * 1.4)
        # Not under the team band (blender_gear.arm_bands, 64% of the way to
        # the elbow): the band holds the cloth flat, and folds there poked
        # through it.
        band = 1.0 - bump(t, arm.elbow * 0.64, 0.035)
        disp += under * twist * (0.0035 + 0.0008 * fine) * band * F
        # The forearm's slack: long soft folds along the underside.
        fore = smoothstep(0.2, 0.9, -np.cos(theta)) * smoothstep(arm.elbow + 0.03, arm.elbow + 0.08, t) * smoothstep(0.09, 0.14, from_cut) * on_arm
        disp += fore * crease(rho * theta * 2 * math.pi / 0.045 + t * 18 + noise2(p, 0.12) * 1.6) * (0.0028 + 0.0006 * fine) * F
        if detail and F:
            # Fine creases everywhere on the sleeve, running round the arm
            # more than along it.
            q = np.stack([t, rho * wrap(theta) * 0.45, np.zeros_like(t)], axis=1)
            lines = wrinkle_lines(noise3(q + arm.sign * 0.37, 0.06), 0.09)
            disp -= lines * on_arm * 0.0006

        # Underarm seam along the sleeve, stitched.
        if detail and X:
            under_u = rho * wrap(theta - math.pi)
            seam = bump(under_u, 0.0, 0.004) * on_arm
            disp += seam * 0.0004
            for d in (-0.0025, 0.0025):
                line = bump(under_u, d, 0.0005) * on_arm
                disp -= line * 0.0002
                thread += line * (np.cos(t * 2 * math.pi / 0.0032) > -0.1)

        # The upper-arm pocket: on the outer side, a little forward, 116 mm
        # tall and 104 mm wide, with a flap over its top and a hook-and-loop
        # field for patches below the flap. The team band goes round the arm
        # between it and the elbow pad (blender_gear.arm_bands).
        theta_c = 0.25
        u = rho * wrap(theta - theta_c)
        v = t - 0.098
        d = rounded_rect(u, v, 0.052, 0.058, 0.012)
        edge = 0.0035 if detail else 0.008
        pocket = smoothstep(edge, -edge, d) * on_arm
        pillow = np.clip(1.0 - (u / 0.06) ** 2 - (v / 0.07) ** 2, 0.0, 1.0)
        disp += pocket * (0.0055 + 0.0025 * pillow) * X
        # The flap: the top 46 mm, standing proud of the pocket by its own
        # thickness, with a lip at its lower edge.
        fv = t - 0.062
        fd = rounded_rect(u, fv, 0.054, 0.023, 0.01)
        flap = smoothstep(edge * 0.6, -edge * 0.6, fd) * on_arm
        disp += flap * 0.0022 * X
        if detail and X:
            panel[(pocket > 0.5)] = PANEL_INDEX["cordura"]
            for dist, along, inset in ((d, t + u, 0.003), (fd, t + u, 0.003), (fd, t + u, 0.0065)):
                line, dashes = stitch(dist, along * 0.7, inset)
                line = line * on_arm
                disp -= line * 0.00022
                thread += dashes * on_arm
            vd = rounded_rect(u, t - 0.12, 0.04, 0.025, 0.004)
            loop = (vd < 0) & on_arm
            disp += loop * smoothstep(0.0, -0.0015, vd) * 0.0007
            panel[loop] = PANEL_INDEX["velcro"]
            line, dashes = stitch(vd, t + u, 0.0018, width=0.0004)
            thread += dashes * on_arm

        # The elbow pad: an oval of padded cordura behind the elbow, quilted
        # across so it flexes.
        theta_e = -math.pi / 2
        eu = rho * wrap(theta - theta_e)
        ev = t - (arm.elbow + 0.006)
        ed = np.hypot(eu / 0.05, ev / 0.068) - 1.0
        ed_m = ed * 0.055
        pad_edge = 0.004 if detail else 0.009
        pad = smoothstep(pad_edge, -pad_edge, ed_m) * on_arm
        pad_pillow = np.clip(-ed, 0.0, 1.0)
        disp += pad * (0.004 + 0.0025 * np.sqrt(pad_pillow)) * X
        if detail and X:
            panel[(pad > 0.5)] = PANEL_INDEX["cordura"]
            for q in (-0.024, 0.0, 0.024):
                line = bump(ev, q, 0.0012) * pad
                disp -= line * 0.0012
            line, dashes = stitch(ed_m, eu + ev, 0.004)
            disp -= line * on_arm * 0.0003
            thread += dashes * on_arm

    if not detail:
        return disp, None
    thread = np.clip(thread, 0.0, 1.0)
    panel[thread > 0.5] = PANEL_INDEX["thread"]
    rows = np.array(list(PANELS.values()))[panel]
    return disp, rows


def worn_sleeves(p: np.ndarray, arms: list[Arm], rows: np.ndarray) -> np.ndarray:
    """The creases of a worn sleeve, as worn_legs does for the trousers:
    folds twisting round the upper arm and stacking down the forearm, for the
    high-detail shirt only."""
    disp = np.zeros(len(p))
    for arm in arms:
        t, theta, rho = arm.coords(p)
        mine = (p[:, 0] * arm.sign) > 0
        around = rho * wrap(theta)
        from_cut = arm.cut - t
        twist = np.column_stack([t * 0.8 + around * 0.45, around * 0.45, np.zeros(len(p))])
        seed = 400 if arm.sign > 0 else 440
        # Flat under the team band and along the cuff.
        loose = smoothstep(0.0, 0.06, t) * smoothstep(0.045, 0.07, from_cut) * (1.0 - bump(t, arm.elbow * 0.64, 0.03))
        disp += mine * loose * (hl.folds(twist, (62.0, 20.0, 1.0), seed) - 0.5) * 0.0044
    return worn_cloth(p, disp, 0.0022, rows, 17)


def bisect(bm: bmesh.types.BMesh, co, no, faces, clear_outer: bool):
    geom = list({v for f in faces for v in f.verts}) + list({e for f in faces for e in f.edges}) + list(faces)
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=Vector(co), plane_no=Vector(no), clear_outer=clear_outer,
                           clear_inner=not clear_outer, dist=1e-5)


def cut_shell(human, arms: list[Arm], hem: float, collar: tuple[float, float]):
    """The body from just below the hem to the collar and the cuffs, cut
    cleanly along those lines."""
    co = hl.coords(human)
    keep = co[:, 2] > hem - 0.04
    for arm in arms:
        t, _, _ = arm.coords(co)
        keep &= ~(((co[:, 0] * arm.sign) > 0.3) & (t > arm.cut + 0.03))
    keep &= ~((np.abs(co[:, 0]) < 0.12) & (co[:, 2] > max(collar) + 0.05))
    base = hl.copy_faces(human, keep, "shirt_base")
    bm = bmesh.new()
    bm.from_mesh(base.data)
    bm.faces.ensure_lookup_table()
    # The hem.
    bisect(bm, (0, 0, hem), (0, 0, 1), list(bm.faces), clear_outer=False)
    # The cuffs.
    for arm in arms:
        faces = [f for f in bm.faces if all(v.co.x * arm.sign > 0.3 for v in f.verts)]
        point = arm.shoulder + arm.axis * arm.cut
        bisect(bm, point, arm.axis, faces, clear_outer=True)
    # The collar: higher at the back than the front.
    front, back = collar
    slope = (back - front) / 0.13
    normal = Vector((0.0, -slope, 1.0)).normalized()
    faces = [f for f in bm.faces if all(abs(v.co.x) < 0.13 and v.co.z > 1.42 for v in f.verts)]
    bisect(bm, (0.0, 0.0, (front + back) / 2), normal, faces, clear_outer=True)
    # Anything cut loose (fingers, the head) goes.
    bm.verts.ensure_lookup_table()
    seen = set()
    islands = []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, island = [v], []
        seen.add(v.index)
        while stack:
            a = stack.pop()
            island.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen:
                    seen.add(b.index)
                    stack.append(b)
        islands.append(island)
    biggest = max(islands, key=len)
    small = [v for island in islands if island is not biggest for v in island]
    bmesh.ops.delete(bm, geom=small, context="VERTS")
    bm.to_mesh(base.data)
    bm.free()
    return base


def drape_shirt(base, arms: list[Arm], hem: float, collar: tuple[float, float], waist: float, level: int,
                frames: int, seed: int, slack: float = 0.04, push: float = 0.06, reach: float = 0.2,
                bunch: float = 0.0, heavy: float = 10.0, fabric: dict | None = None):
    """The shirt's shell `level` times subdivided, eased out and settled by
    the cloth solver (blender_cloth): the knit torso and collar are held
    where they are (the knit is snug and the carrier covers it), the
    ripstop sleeves hang free from the raglan seams, pinned at the cuff band
    over the glove and under the team band, cut `slack` longer and wider
    than the eased shell. The `reach` above the cuff is cut `push` longer
    still and the cuff pushed back home over the glove, so the sleeve stacks up above the
    cuff as a sleeve pushed up the forearm does."""
    import blender_cloth

    d = blender_cloth.Drape(base, level, "shirt")
    p = hl.coords(d.rest)
    n = hl.vertex_normals(d.rest)
    ease, _ = shirt_shape(p, n, arms, hem, collar, detail=False, waist=waist, parts=("ease",))
    seam_x = np.minimum(0.075 + (1.505 - p[:, 2]) * 0.62, 0.19)
    seam_d = np.abs(p[:, 0]) - seam_x
    free = smoothstep(-0.015, 0.025, seam_d)
    start = p + n * ease[:, None]
    goal = start.copy()
    zones = []
    for arm in arms:
        t, theta, rho = arm.coords(p)
        mine = (p[:, 0] * arm.sign) > 0
        from_cut = arm.cut - t
        cuff = smoothstep(0.022, 0.032, from_cut)
        band = 1.0 - bump(t, arm.elbow * 0.64, 0.014)
        free = np.where(mine, free * cuff * band, free)
        # The forearm is cut `push` longer and the cuff then pushed home.
        t0 = arm.cut - reach
        k = np.clip((t - t0) / reach, 0.0, 1.0) ** 3 * mine
        start = start + np.outer(k * push, arm.axis)
        zones.append((arm, np.where(mine, smoothstep(t0 - 0.05, t0, t), 0.0), mine & (from_cut < 0.035)))
    # Each push frees only that forearm (else the whole sleeve slides up the
    # arm and stacks at the elbow), with its weight pulling along the arm
    # toward the cuff as a sleeve's slack falls when the arm hangs; then
    # everything settles again.
    passes = [{"free": free, "slack": slack, "frames": frames}]
    for arm, zone, cuff_band in zones:
        home = np.where(cuff_band[:, None], goal, np.nan)
        passes.append({"free": free * zone, "slack": bunch, "frames": frames, "goal": home if push else None,
                       "gravity": heavy, "down": arm.axis})
    passes.append({"free": free, "frames": frames // 2})
    d.run(start, fabric=dataclasses.replace(blender_cloth.RIPSTOP, **(fabric or {})), seed=seed, passes=passes)
    return d


def combat_shirt(human, frames: dict, hem: float = 1.02, collar: tuple[float, float] = (1.535, 1.56), ratio: float = 0.35,
                 waist: float = 1.07, low_levels: int = 2, drape: dict | None = None):
    """The game shirt and its high-detail source. `hem` is where it ends inside
    the trousers, `waist` the top of their waistband, `collar` the collar's
    top at the front and back, and `ratio` how far the game mesh is decimated (after the parts under the
    plate carrier are cut away; see build_kit). With `drape` (the cloth
    solver's `level`, `frames`, and `seed`), the sleeves hang as cloth
    (drape_shirt) instead of carrying modelled folds."""
    arms = [Arm(frames, "L"), Arm(frames, "R")]
    base = cut_shell(human, arms, hem, collar)
    # Cloth bridges the body's small forms.
    hl.taubin_smooth(base, 12)
    # The sleeves smoothed harder: no muscle shows through ripstop.
    co = hl.coords(base)
    on_arms = np.zeros(len(co))
    for arm in arms:
        t, _, _ = arm.coords(co)
        on_arms = np.maximum(on_arms, smoothstep(0.03, 0.1, t) * ((co[:, 0] * arm.sign) > 0.1))
    hl.taubin_smooth(base, 40, mask=on_arms)
    loosen_sleeves(base, arms)
    if drape:
        d = drape_shirt(base, arms, hem, collar, waist, **drape)
        on_top = ("pose_folds", "torso_folds", "features")
        low, p = d.at(low_levels - drape["level"], "shirt")
        disp, _ = shirt_shape(p, None, arms, hem, collar, detail=False, waist=waist, parts=on_top)
        hl.set_coords(low, hl.coords(low) + hl.vertex_normals(low) * disp[:, None])
        high, p = d.at(3 - drape["level"], "shirt_high")
        disp, rows = shirt_shape(p, None, arms, hem, collar, detail=True, waist=waist, parts=on_top)
        disp = disp + worn_sleeves(p, arms, rows)
        hl.set_coords(high, hl.coords(high) + hl.vertex_normals(high) * disp[:, None])
        d.free()
    else:
        low = hl.duplicate(base, "shirt")
        # Twice subdivided (about 8 mm edges on the arms), so the large folds are
        # geometry the decimation then keeps.
        hl.subdivide(low, low_levels)
        p, n = hl.coords(low), hl.vertex_normals(low)
        disp, _ = shirt_shape(p, n, arms, hem, collar, detail=False, waist=waist)
        hl.set_coords(low, p + n * disp[:, None])
        high = hl.duplicate(base, "shirt_high")
        hl.subdivide(high, 3)
        p, n = hl.coords(high), hl.vertex_normals(high)
        disp, rows = shirt_shape(p, n, arms, hem, collar, detail=True, waist=waist)
        hl.set_coords(high, p + n * disp[:, None])
    # A deep turned-in lip on every open edge: the collar stands off the
    # neck, and a shallow lip let a view down past the turned head see
    # through the shirt's inside.
    hl.tuck_boundary(low, 0.009)
    hl.shade_smooth(low)
    hl.paint_panels(high, rows)
    hl.tuck_boundary(high, 0.009)
    hl.shade_smooth(high)
    bpy.data.objects.remove(base)
    for o in (low, high):
        o["role"] = "uniform"
        o["material"] = "uniform"
        o["group"] = 0
        o["bones"] = BONES
    low["decimate"] = ratio
    # The back of the shoulders follows the collar bones and the chest, not
    # the arms (blender_characters.blades_on_shoulders).
    low["blades_on_shoulders"] = (0.06, 0.5)
    # The shirt's folds and pocket stand further off the game mesh than a
    # glove's detail does: reach further when baking.
    high["kind"] = "shirt"
    # The vest, straps, belt, and arm bands draw a dark line where they sit.
    high["contact"] = 2.0
    high["cage"] = 0.004
    high["ray"] = 0.009
    log(f"shirt: {len(low.data.polygons)} faces, high {len(high.data.polygons)}")
    return low, high


# --- Trousers ---------------------------------------------------------------------

TROUSER_BONES = ["DEF-hips", "DEF-spine", "DEF-thigh.", "DEF-shin."]


class Leg:
    """One leg's frame from the skeleton's rest pose: distance `t` down the
    leg from the hip joint, and the angle around it (0 = front, -Y;
    +pi/2 = the outer side; pi = the back)."""

    def __init__(self, frames: dict, side: str):
        def head(n):
            return np.array(tuple(frames[n][0]))

        self.side = side
        self.sign = 1.0 if side == "L" else -1.0
        self.hip = head(f"DEF-thigh.{side}")
        self.knee_joint = head(f"DEF-shin.{side}")
        self.ankle = head(f"DEF-foot.{side}")
        self.axis = hl.unit(self.ankle - self.hip)
        self.knee = float((self.knee_joint - self.hip) @ self.axis)
        front = np.array([0.0, -1.0, 0.0])
        self.front = hl.unit(front - self.axis * front.dot(self.axis))
        self.out = np.cross(self.axis, self.front)
        if self.out[0] * self.sign < 0:
            self.out = -self.out

    def coords(self, p: np.ndarray):
        d = p - self.hip
        t = d @ self.axis
        r = d - np.outer(t, self.axis)
        rho = np.linalg.norm(r, axis=1)
        theta = np.arctan2(r @ self.out, r @ self.front)
        return t, theta, rho


def trouser_shape(p: np.ndarray, n: np.ndarray, legs: list[Leg], waist: float, detail: bool,
                  parts: tuple[str, ...] = ("ease", "folds", "pose_folds", "features")):
    """How far each point of the smoothed body moves out along its normal to
    become the trousers and, for the high-detail trousers, the panel it is
    on. Combat trousers: ripstop, a waistband with belt loops, a seat with a
    little ease, bellows cargo pockets with flaps on the outer thighs,
    articulated knees, an outseam and inseam, and slack bunched over the
    boots. With `detail` off only the large forms remain. `parts` picks the
    terms, as in shirt_shape: the ease, the folds a cloth-draped pair gets
    from blender_cloth instead (bagging above the knee, bunching over the
    boots, the shin's drape), the folds of bent joints (behind the knee, the
    front of the hip), and the features."""
    E, F, P, X = (float(k in parts) for k in ("ease", "folds", "pose_folds", "features"))
    noise = Noise(23)
    noise2 = Noise(29)
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    count = len(p)
    disp = np.full(count, 0.007 * E)
    panel = np.full(count, PANEL_INDEX["ripstop"])
    thread = np.zeros(count)
    # The game mesh keeps some of the folds, so the legs have volume.
    fine = 1.0 if detail else 0.45

    # Waistband: 40 mm of doubled cloth, a little proud, with belt loops.
    from_top = waist - z
    band = smoothstep(0.046, 0.04, from_top) * (from_top > -0.01)
    disp += band * 0.0012 * X
    if detail and X:
        for d in (0.004, 0.036):
            line = bump(from_top, d, 0.0005)
            disp -= line * 0.0002
            thread += line * (np.cos(np.arctan2(y, x) * 160) > -0.1)
        ang = np.arctan2(x, -y)
        for a0 in (-2.4, -1.25, -0.35, 0.35, 1.25, 2.4, math.pi):
            lu = wrap(ang - a0) * 0.17
            loop = (np.abs(lu) < 0.006) & (from_top > -0.002) & (from_top < 0.05)
            disp += loop * 0.0016
            panel[loop] = PANEL_INDEX["cordura"]
    # The seat: a little ease over the buttocks, less at the front.
    seat = smoothstep(0.0, 0.08, y) * smoothstep(waist - 0.02, waist - 0.12, z) * smoothstep(0.62, 0.78, z)
    disp += seat * 0.003 * E
    # Fly: a stitched J at the front.
    if detail and X:
        fly_u = np.abs(x - 0.018)
        fly = (y < 0) & (z > waist - 0.2) & (z < waist - 0.04)
        line = bump(fly_u, 0.0, 0.0006) * fly
        disp -= line * 0.0003
        thread += line * (np.cos(z * 2 * math.pi / 0.0032) > -0.1)

    for leg in legs:
        mine = (x * leg.sign) > -0.005
        t, theta, rho = leg.coords(p)
        on = mine & (t > 0.02)
        # Ease: loose down the thigh, a little less at the shin, and the
        # inner thigh kept close so the legs never meet.
        inner = smoothstep(0.3, 0.9, -np.sin(theta))
        disp += on * smoothstep(0.02, 0.12, t) * (0.014 - 0.0125 * inner) * E
        disp -= on * smoothstep(leg.knee + 0.05, leg.knee + 0.2, t) * 0.006 * E
        # The cloth bags a little above the knee, where it is pushed up.
        disp += on * bump(t, leg.knee - 0.09, 0.05) * (1.0 - inner) * 0.003 * F

        # The cargo pocket: on the outer thigh, a little forward of the
        # side seam, 190 mm tall and 160 mm wide, bellowed out at the bottom,
        # with a flap over its top.
        theta_c = 1.25
        u = rho * wrap(theta - theta_c)
        v = t - (leg.knee * 0.52)
        d = rounded_rect(u, v, 0.075, 0.095, 0.014)
        edge = 0.003 if detail else 0.008
        pocket = smoothstep(edge, -edge, d) * on
        fill = np.clip(1.0 - (u / 0.085) ** 2, 0.0, 1.0) * smoothstep(-0.095, 0.07, v)
        disp += pocket * (0.005 + 0.006 * fill) * X
        fv = v + 0.07
        fd = rounded_rect(u, fv, 0.078, 0.03, 0.01)
        flap = smoothstep(edge * 0.6, -edge * 0.6, fd) * on
        disp += flap * 0.0025 * X
        if detail and X:
            panel[pocket > 0.5] = PANEL_INDEX["cordura"]
            for dist, inset in ((d, 0.003), (fd, 0.003), (fd, 0.006)):
                line, dashes = stitch(dist, (t + u) * 0.7, inset)
                disp -= line * on * 0.00022
                thread += dashes * on
            # Hook-and-loop under the flap's edge.
            vel = (np.abs(u) < 0.03) & (np.abs(fv - 0.02) < 0.008) & on
            panel[vel] = PANEL_INDEX["velcro"]

        # Articulated knee: a panel over the knee with darts above and below,
        # so the cloth bends instead of pulling.
        kv = t - leg.knee
        front_k = smoothstep(0.1, 0.8, np.cos(theta))
        knee = bump(kv, 0.0, 0.07) * front_k * on
        disp += knee * 0.0025 * X
        if detail and X:
            for q in (-0.075, 0.075):
                line = bump(kv, q, 0.0012) * front_k * on
                disp -= line * 0.0009
                thread += line * (np.cos((rho * theta) * 2 * math.pi / 0.0032) > -0.1)
        # Behind the knee: compression folds across the crease.
        back_k = smoothstep(0.2, 0.9, -np.cos(theta)) * bump(kv, 0.02, 0.07) * on
        folds = np.sin(kv * 2 * math.pi / 0.028 + noise(p, 0.07) * 2.2 + noise2(p, 0.03) * 0.8)
        disp += back_k * folds * (0.0014 + 0.0012 * fine) * P
        # Front of the hip: folds where the thigh lifts.
        hipf = front_k * bump(t, 0.06, 0.05) * on * smoothstep(-0.2, 0.3, np.cos(theta))
        disp += hipf * np.sin((t + rho * theta * 0.3) * 2 * math.pi / 0.035 + noise(p, 0.1) * 1.8) * 0.0012 * fine * P
        # Above the boot: slack bunched where the leg is bloused.
        above = t - (np.linalg.norm(leg.ankle - leg.hip) - BOOT_HEIGHT)
        bunch = smoothstep(-0.16, -0.06, above) * smoothstep(0.02, -0.02, above) * on
        ring = np.sin(above * 2 * math.pi / 0.022 + np.sin(theta * 2 + noise(p, 0.1) * 2.0) * 1.7)
        disp += bunch * (0.002 + ring * 0.0018) * F
        # Seams down the outside and the inside of the leg, felled and
        # double-stitched.
        if detail and X:
            for th in (math.pi / 2, -math.pi / 2):
                su = rho * wrap(theta - th)
                seam = bump(su, 0.0, 0.004) * on
                disp += seam * 0.0004
                for dd in (-0.0026, 0.0026):
                    line = bump(su, dd, 0.0005) * on
                    disp -= line * 0.0002
                    thread += line * (np.cos(t * 2 * math.pi / 0.0032) > -0.1)
        # Slack drape down the shin's sides.
        drape = smoothstep(leg.knee + 0.06, leg.knee + 0.14, t) * on * (np.abs(np.sin(theta)) > 0.5)
        disp += drape * np.sin(t * 2 * math.pi / 0.06 + noise2(p, 0.12) * 2.0) * 0.0012 * fine * F

    if not detail:
        return disp, None
    thread = np.clip(thread, 0.0, 1.0)
    panel[thread > 0.5] = PANEL_INDEX["thread"]
    rows = np.array(list(PANELS.values()))[panel]
    return disp, rows


def worn_legs(p: np.ndarray, legs: list[Leg], waist: float, rows: np.ndarray) -> np.ndarray:
    """The creases of trousers that have been knelt and run in, for the
    high-detail pair only, and their shading painted into `rows`. The draped
    cloth stays close to the leg because the hit zones do (hitbox_fit_test),
    and from a few metres a smooth close leg reads as a mannequin's, so the
    looseness is in the relief: long folds pulling from the crotch and seat
    down to the outside of the knee, tighter ones above and below the knee
    pad, and stacked ones over the boot."""
    disp = np.zeros(len(p))
    for leg in legs:
        t, theta, rho = leg.coords(p)
        mine = ((p[:, 0] * leg.sign) > 0) & (t > 0.0)
        # Measured from the outside, so the noise's own seam is on the inseam.
        around = rho * wrap(theta - math.pi / 2)
        # The folds run down and out, so the lines are sheared round the leg.
        long = np.column_stack([t * 0.55 + around * 0.8, around * 0.5 - t * 0.12, np.zeros(len(p))])
        ring = np.column_stack([t, around * 0.4, np.zeros(len(p))])
        seed = 300 if leg.side == "L" else 340
        thigh = smoothstep(0.03, 0.12, t) * smoothstep(leg.knee + 0.02, leg.knee - 0.08, t)
        knee = bump(t, leg.knee - 0.1, 0.05) + bump(t, leg.knee + 0.13, 0.05)
        boot = smoothstep(leg.knee + 0.12, leg.knee + 0.2, t)
        disp += mine * thigh * (hl.folds(long, (52.0, 20.0, 1.0), seed) - 0.5) * 0.0052
        disp += mine * np.clip(knee, 0, 1) * (hl.folds(ring, (72.0, 22.0, 1.0), seed + 7) - 0.5) * 0.0044
        disp += mine * boot * (hl.folds(ring, (64.0, 18.0, 1.0), seed + 13) - 0.5) * 0.0048
    # Flat under the belt and at the waistband.
    disp *= smoothstep(waist - 0.06, waist - 0.12, p[:, 2])
    return worn_cloth(p, disp, 0.0026, rows, 11)


def worn_cloth(p: np.ndarray, disp: np.ndarray, depth: float, rows: np.ndarray, seed: int) -> np.ndarray:
    """Paints the wear that goes with the creases `disp` (`depth` deep at
    most): dirt in the valleys, the ridges rubbed pale, and the quiet pattern
    of the first-person sleeve, which averages to the team's colour at range.
    Leaves the panel sewn on (pockets, thread, tabs) its own colour."""
    cloth = np.abs(rows[:, 0] - PANELS["ripstop"][0]) < 1e-6
    k = np.clip(disp / depth, -1.0, 1.0)
    rows[:, 0] *= np.where(cloth, hl.quiet_pattern(p, seed), 1.0) * (1.0 + 0.2 * k)
    return disp


def cut_trousers(human, legs: list[Leg], waist: float):
    """The body from the waist down to the ankles, cut cleanly at the waist
    and above each foot."""
    co = hl.coords(human)
    keep = co[:, 2] < waist + 0.04
    for leg in legs:
        keep &= ~(((co[:, 0] * leg.sign) > 0.0) & (co[:, 2] < leg.ankle[2] + 0.03))
    base = hl.copy_faces(human, keep, "trousers_base")
    bm = bmesh.new()
    bm.from_mesh(base.data)
    bisect(bm, (0, 0, waist), (0, 0, 1), list(bm.faces), clear_outer=True)
    for leg in legs:
        faces = [f for f in bm.faces if all(v.co.x * leg.sign > -0.01 for v in f.verts)]
        # Removes the side the normal points to: everything below the cut.
        bisect(bm, tuple(leg.ankle + leg.axis * -0.06), tuple(leg.axis), faces, clear_outer=True)
    # Anything cut loose (the hands hanging in the T-pose) goes.
    bm.verts.ensure_lookup_table()
    seen, islands = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, island = [v], []
        seen.add(v.index)
        while stack:
            a = stack.pop()
            island.append(a)
            for e in a.link_edges:
                b = e.other_vert(a)
                if b.index not in seen:
                    seen.add(b.index)
                    stack.append(b)
        islands.append(island)
    biggest = max(islands, key=len)
    bmesh.ops.delete(bm, geom=[v for island in islands if island is not biggest for v in island], context="VERTS")
    bm.to_mesh(base.data)
    bm.free()
    return base


def drape_trousers(base, legs: list[Leg], waist: float, level: int, frames: int, seed: int, slack: float = 0.03,
                   push: float = 0.0, reach: float = 0.15, bunch: float = 0.1, heavy: float = 40.0,
                   taut: float = 0.03, seat: float = 0.02, ease_scale: float = 0.6, fabric: dict | None = None):
    """The trousers' shell `level` times subdivided, eased out and settled by
    the cloth solver (blender_cloth): held at the waistband under the belt,
    below the band that blouses them over the boots, and on the inner
    thighs where the legs touch; cut `slack` longer and wider than the
    eased shell and hanging free from the waist, so the seat and crotch sag.
    The `reach` above the band is cut `push` longer and the band pushed back
    up to the boot top, so the slack stacks over the boots as bloused
    trousers do."""
    import blender_cloth

    d = blender_cloth.Drape(base, level, "trousers")
    p = hl.coords(d.rest)
    n = hl.vertex_normals(d.rest)
    ease, _ = trouser_shape(p, n, legs, waist, detail=False, parts=("ease",))
    # The straightened legs and the cloth's slack loosen the trousers already:
    # less ease keeps them inside the hit zones (hitbox_fit_test).
    start = p + n * (ease * ease_scale)[:, None]
    if seat:
        start = start + taut_seat(start, waist, seat)
    if taut:
        start = start + taut_legs(start, legs, 0.08, float(np.linalg.norm(legs[0].ankle - legs[0].hip)) - BOOT_HEIGHT, taut)
    goal = start.copy()
    x, z = p[:, 0], p[:, 2]
    free = smoothstep(waist - 0.05, waist - 0.09, z)
    # Where the thighs touch, both legs' cloth stays put.
    free *= 1.0 - smoothstep(0.045, 0.02, np.abs(x)) * smoothstep(0.98, 0.9, z) * smoothstep(0.45, 0.55, z)
    zone = np.zeros(len(p))
    for leg in legs:
        t, theta, rho = leg.coords(p)
        mine = (x * leg.sign) > 0
        length = float(np.linalg.norm(leg.ankle - leg.hip))
        band = length - BOOT_HEIGHT
        free = np.where(mine, free * smoothstep(band + 0.01, band - 0.015, t), free)
        t0 = band - reach
        # Longest right above the band, so it buckles there and not where
        # the zone starts.
        k = np.clip((t - t0) / reach, 0.0, 1.0) ** 3 * mine
        start = start + np.outer(k * push, leg.axis)
        zone = np.where(mine, smoothstep(t0 - 0.06, t0, t), zone)
    # The push frees only the zone above the band (else the whole leg slides
    # up the shin and stacks at the knee), then everything settles again.
    d.run(start, fabric=dataclasses.replace(blender_cloth.TWILL, **(fabric or {})), seed=seed,
          passes=[{"free": free, "slack": slack, "frames": frames},
                  {"free": free * zone, "slack": bunch, "frames": frames, "goal": goal if push else None,
                   "gravity": heavy},
                  {"free": free, "frames": frames // 2}])
    return d


def combat_trousers(human, frames: dict, waist: float = 1.07, ratio: float = 0.4, drape: dict | None = None):
    """The game trousers and their high-detail source, modelled from the body
    as the shirt is: every vertex keeps the body's shape and weights, and the
    legs are separate down to the crotch, so nothing bridges them. Replaces
    MakeHuman's baggy cargo trousers, whose cloth between the legs had to be
    cut away and tore at the knees. The boots trim the legs inside their
    shafts (tuck_trousers). With `drape` (the cloth solver's `level`,
    `frames`, and `seed`), the legs hang as cloth (drape_trousers) instead
    of carrying modelled folds."""
    legs = [Leg(frames, "L"), Leg(frames, "R")]
    base = cut_trousers(human, legs, waist)
    # Smoothed so the anatomy does not show, except in the crotch, where
    # smoothing would pull the inner thighs together into a web.
    co = hl.coords(base)
    crotch = hl.smoothstep(0.11, 0.05, np.abs(co[:, 0])) * hl.smoothstep(0.62, 0.72, co[:, 2]) * hl.smoothstep(0.98, 0.9, co[:, 2])
    hl.taubin_smooth(base, 12, mask=1.0 - crotch)
    # A heavy soldier's thighs touch in the rest pose: keep each leg's shell
    # a few millimetres off the midline, so the two never share a surface.
    co = hl.coords(base)
    legs_z = co[:, 2] < 0.9
    near = legs_z & (np.abs(co[:, 0]) < 0.004)
    co[near, 0] = np.where(co[near, 0] >= 0, 0.004, -0.004)
    hl.set_coords(base, co)
    loosen_legs(base, legs)
    if drape:
        d = drape_trousers(base, legs, waist, **drape)
        on_top = ("pose_folds", "features")
        low, p = d.at(1 - drape["level"], "trousers")
        disp, _ = trouser_shape(p, None, legs, waist, detail=False, parts=on_top)
        hl.set_coords(low, hl.coords(low) + hl.vertex_normals(low) * disp[:, None])
        high, p = d.at(3 - drape["level"], "trousers_high")
        disp, rows = trouser_shape(p, None, legs, waist, detail=True, parts=on_top)
        disp = disp + worn_legs(p, legs, waist, rows)
        hl.set_coords(high, hl.coords(high) + hl.vertex_normals(high) * disp[:, None])
        d.free()
    else:
        low = hl.duplicate(base, "trousers")
        hl.subdivide(low, 1)
        p, n = hl.coords(low), hl.vertex_normals(low)
        disp, _ = trouser_shape(p, n, legs, waist, detail=False)
        hl.set_coords(low, p + n * disp[:, None])
        high = hl.duplicate(base, "trousers_high")
        hl.subdivide(high, 3)
        p, n = hl.coords(high), hl.vertex_normals(high)
        disp, rows = trouser_shape(p, n, legs, waist, detail=True)
        hl.set_coords(high, p + n * disp[:, None])
    hl.tuck_boundary(low, 0.004)
    if ratio < 1.0:
        mod = low.modifiers.new("decimate", "DECIMATE")
        mod.ratio = ratio
        for o in bpy.context.selected_objects:
            o.select_set(False)
        low.select_set(True)
        bpy.context.view_layer.objects.active = low
        bpy.ops.object.modifier_apply(modifier=mod.name)
    hl.shade_smooth(low)

    hl.paint_panels(high, rows)
    hl.tuck_boundary(high, 0.004)
    hl.shade_smooth(high)
    bpy.data.objects.remove(base)
    for o in (low, high):
        o["role"] = "pants"
        o["material"] = "pants"
        o["group"] = 0
        o["bones"] = TROUSER_BONES
    low["unwrap"] = True
    low["modelled"] = True
    # Each leg's cloth follows its own leg only (blender_characters.legs_by_side).
    low["legs_by_side"] = 0.9
    # Bloused over the boot under a band rigid to the shin (blender_gear.blouses):
    # the leg there follows the shin alone.
    low["shin_rigid"] = (BOOT_HEIGHT + 0.045, 0.07)
    # The waistband follows the pelvis under the belt.
    low["waist_on_hips"] = (waist - 0.12, waist - 0.06)
    high["kind"] = "trousers"
    # Softer than the shirt's: the seat's cleft took the deeper contact as a
    # dark crease above the belt.
    high["contact"] = 1.3
    # The thighs touch in the rest pose the occlusion is baked in, and the
    # knees and calves stand 4 to 6 cm apart: the other leg shaded the inner
    # knee to a tenth, a ragged dark band over the knee-pad strap once the
    # legs part.
    high["ao_floor"] = 0.6
    high["ao_floor_region"] = (0.1, 0.3, 0.97)
    high["cage"] = 0.005
    high["ray"] = 0.011
    log(f"trousers: {len(low.data.polygons)} faces, high {len(high.data.polygons)}")
    return low, high


# --- Boots ------------------------------------------------------------------------

# Per-vertex properties of the high-detail boot: (albedo, roughness, leather
# grain, hook-and-loop, knit). Leather below, nylon on the shaft, as on
# issued desert boots.
BOOT_PANELS = {
    "leather": (0.46, 0.66, 1.0, 0.0, 0.0),
    "nylon": (0.52, 0.8, 0.0, 0.0, 0.0),
    "suede": (0.5, 0.92, 0.6, 0.0, 0.0),
    "lace": (0.36, 0.75, 0.0, 0.0, 1.0),
    "eyelet": (0.18, 0.4, 0.2, 0.0, 0.0),
    "thread": (0.62, 0.9, 0.0, 0.0, 0.0),
    "rubber": (0.3, 0.75, 0.3, 0.0, 0.0),
}
BOOT_INDEX = {k: i for i, k in enumerate(BOOT_PANELS)}
# How far the shaft reaches up the shin from the ankle joint.
BOOT_HEIGHT = 0.19


class Foot:
    """One boot's frame: `a` runs along the foot from the back of the heel
    (0) to the toe (length), `l` across it (outward positive), and `z` up from
    the ground. The lacing runs up a profile in the side view (a, z) from the
    instep over the front of the ankle to the top."""

    def __init__(self, template_pts: np.ndarray, side: str, frames: dict):
        self.side = side
        self.sign = 1.0 if side == "L" else -1.0
        p = template_pts[template_pts[:, 0] * self.sign > 0]
        self.heel_y = float(p[:, 1].max())
        self.toe_y = float(p[:, 1].min())
        self.length = self.heel_y - self.toe_y
        self.ground = float(p[:, 2].min())
        self.x0 = float(np.median(p[:, 0]))
        knee = np.array(tuple(frames[f"DEF-shin.{side}"][0]))
        ankle = np.array(tuple(frames[f"DEF-foot.{side}"][0]))
        self.ankle = ankle
        self.up = hl.unit(knee - ankle)
        self.top = ankle + self.up * BOOT_HEIGHT
        self.lace = None
        self.lace_length = 0.0

    def measure_lacing(self, p: np.ndarray):
        """The lacing profile, from the boot's own front in the side view:
        along the top of the instep from where the toe cap would start, then
        up the front of the shaft."""
        a, l, z = self.coords(p)
        mid = np.abs(l) < 0.01
        L = self.length
        ankle_z = self.ankle[2] - self.ground
        top_z = self.top[2] - self.ground
        instep = []
        for aa in np.linspace(0.64 * L, 0.5 * L, 6):
            sel = mid & (np.abs(a - aa) < 0.006)
            if sel.any():
                instep.append((aa, float(z[sel].max())))
        shaft = []
        for zz in np.linspace(ankle_z + 0.03, top_z - 0.01, 6):
            sel = mid & (np.abs(z - zz) < 0.006)
            if sel.any():
                shaft.append((float(a[sel].max()), zz))
        self.lace = np.array(instep + shaft)
        self.lace_length = float(np.linalg.norm(np.diff(self.lace, axis=0), axis=1).sum())
        log(f"boot {self.side}: lacing {self.lace_length * 1000:.0f} mm over {len(self.lace)} points")

    def coords(self, p: np.ndarray):
        a = self.heel_y - p[:, 1]
        l = (p[:, 0] - self.x0) * self.sign
        z = p[:, 2] - self.ground
        return a, l, z

    def lace_coords(self, a: np.ndarray, z: np.ndarray):
        """Distance along the lacing profile and distance from it (in the
        side view; the surface lies on it at the front)."""
        best = np.full(len(a), np.inf)
        s_out = np.zeros(len(a))
        s0 = 0.0
        pts = np.stack([a, z], axis=1)
        for k in range(len(self.lace) - 1):
            p0, p1 = self.lace[k], self.lace[k + 1]
            d = p1 - p0
            length = float(np.linalg.norm(d))
            t = np.clip(((pts - p0) @ d) / (length * length), 0.0, 1.0)
            c = p0 + t[:, None] * d
            dist = np.linalg.norm(pts - c, axis=1)
            closer = dist < best
            best = np.where(closer, dist, best)
            s_out = np.where(closer, s0 + t * length, s_out)
            s0 += length
        return s_out, best


def boot_shape(p: np.ndarray, n: np.ndarray, foot: Foot, detail: bool):
    """Displacement along the normal, and the panel each point is on, for a
    combat boot: a leather foot with a toe cap and heel counter over a rubber
    rand, a nylon shaft, laces up the front through eyelets, a padded collar,
    and a pull loop at the back."""
    a, l, z = foot.coords(p)
    L = foot.length
    count = len(p)
    disp = np.zeros(count)
    panel = np.full(count, BOOT_INDEX["nylon"])
    thread = np.zeros(count)
    noise = Noise(23)
    top_z = foot.top[2] - foot.ground
    from_top = top_z - z
    front = n[:, 1] * -1.0  # facing the toe
    s, off_profile = foot.lace_coords(a, z)
    on_front = (off_profile < 0.02) & (front + n[:, 2] > 0.3)

    # The leather foot: everything below a seam that rises from the instep
    # to the back of the ankle.
    seam_z = 0.075 + 0.03 * smoothstep(0.55 * L, 0.2 * L, a)
    leather = z < seam_z
    panel[leather] = BOOT_INDEX["leather"]
    disp += smoothstep(seam_z + 0.003, seam_z - 0.003, z) * 0.0008
    if detail:
        for d in (-0.003, -0.0065):
            line = bump(z - seam_z, d, 0.0005)
            disp -= line * 0.00025
            thread += line * (np.cos(a * 2 * math.pi / 0.0035 + l * 400) > -0.1)
    # The toe cap: a second layer over the toe, its edge stitched.
    cap_d = (0.79 * L) - a + np.abs(l) * 0.25
    cap = smoothstep(0.002, -0.002, cap_d) * (z < 0.07)
    disp += cap * 0.0012
    # The heel counter: a cup round the back of the heel.
    heel_d = a - (0.16 * L - z * 0.4)
    counter = smoothstep(0.002, -0.002, heel_d) * (z < 0.085)
    disp += counter * 0.0012
    if detail:
        for dist, mask in ((cap_d, z < 0.07), (heel_d, z < 0.085)):
            line = bump(dist, 0.004, 0.0005) * mask
            disp -= line * 0.00025
            thread += line * (np.cos((z + l) * 2 * math.pi / 0.0035) > -0.1)
    # The rubber rand round the bottom, above the sole.
    rand = smoothstep(0.034, 0.03, z)
    disp += rand * 0.0006
    if detail:
        panel[rand > 0.5] = BOOT_INDEX["rubber"]
        panel[(cap > 0.5) & (rand <= 0.5)] = BOOT_INDEX["suede"]
        panel[(counter > 0.5) & (rand <= 0.5)] = BOOT_INDEX["suede"]

    # The padded collar: a rolled band round the top.
    collar = smoothstep(0.03, 0.022, from_top)
    disp += collar * 0.0016 + bump(from_top, 0.006, 0.006) * 0.0012
    if detail:
        line = bump(from_top, 0.026, 0.0005)
        disp -= line * 0.0003
        thread += line * (np.cos(np.arctan2(p[:, 1] - foot.ankle[1], p[:, 0] - foot.ankle[0]) * 160) > -0.1)
        panel[collar > 0.5] = BOOT_INDEX["suede"]
    # The pull loop at the back of the collar.
    if detail:
        back = (n[:, 1] > 0.6) & (np.abs(l) < 0.012) & (from_top < 0.045)
        disp += back * smoothstep(0.012, 0.008, np.abs(l)) * 0.0016

    # Lacing: a gusseted tongue down the front with a row of eyelets each
    # side every 19 mm and the laces crossing between them.
    lace_len = foot.lace_length
    lace_k = on_front * smoothstep(0.0, 0.01, s) * smoothstep(lace_len + 0.01, lace_len - 0.01, s)
    half = 0.017
    tongue = smoothstep(half + 0.004, half - 0.002, np.abs(l)) * lace_k
    disp -= tongue * 0.0015
    # The facings either side of the tongue stand proud.
    facing = bump(np.abs(l), half + 0.007, 0.006) * lace_k
    disp += facing * 0.0012
    pitch = 0.019
    if detail:
        k = np.round(s / pitch)
        eye = np.hypot(np.abs(l) - half - 0.004, s - k * pitch)
        ring = bump(eye, 0.0025, 0.0008) * lace_k
        disp += ring * 0.0007
        disp -= bump(eye, 0.0, 0.0012) * lace_k * 0.0006
        panel[(ring > 0.4)] = BOOT_INDEX["eyelet"]
        # Two laces, crossing: each runs from one side's eyelet to the
        # other side's next one.
        f = (s / pitch) % 1.0
        across = (2 * f - 1) * (half + 0.004)
        lace = np.maximum(bump(l - across, 0.0, 0.0022), bump(l + across, 0.0, 0.0022)) * (np.abs(l) < half + 0.004) * lace_k
        disp += lace * 0.0028
        panel[lace > 0.45] = BOOT_INDEX["lace"]
        # Stitching down each facing.
        line = bump(np.abs(l), half + 0.011, 0.0005) * lace_k
        disp -= line * 0.00025
        thread += line * (np.cos(s * 2 * math.pi / 0.0035) > -0.1)
    else:
        # The laces' bulk, as one raised band.
        disp += smoothstep(half + 0.002, half - 0.004, np.abs(l)) * lace_k * 0.0022

    # Creases where the foot flexes at the ball and the ankle.
    if detail:
        flex = bump(a, 0.68 * L, 0.014) * smoothstep(0.2, 0.6, n[:, 2]) * (np.abs(l) > 0.012)
        disp += flex * np.sin(a * 2 * math.pi / 0.009 + l * 60 + noise(p, 0.05) * 1.5) * 0.0003
        ankle_crease = bump(z, foot.ankle[2] - foot.ground + 0.01, 0.025) * (front > 0.2) * (np.abs(l) > 0.025)
        disp += ankle_crease * np.sin(z * 2 * math.pi / 0.012 + noise(p, 0.04) * 2.0) * 0.0007
        thread = np.clip(thread, 0.0, 1.0)
        panel[thread > 0.5] = BOOT_INDEX["thread"]
        return disp, np.array(list(BOOT_PANELS.values()))[panel]
    return disp, None


def boot_base(template, leg, foot: Foot, voxel: float):
    """The fitted shoe united with a shaft round the leg (`leg`, the rig's own
    mannequin, since the body under the trousers is gone) up to the boot's
    top, remeshed into one smooth closed shell, the top cut open."""
    from mathutils.bvhtree import BVHTree

    sign = foot.sign
    # The shoe below the ankle only: its collar and tongue would stand out of
    # the shaft as fins.
    tco = hl.coords(template)
    shoe = hl.copy_faces(template, (tco[:, 0] * sign) > 0, f"boot_shoe_{foot.side}")
    bm = bmesh.new()
    bm.from_mesh(shoe.data)
    bisect(bm, foot.ankle - foot.up * 0.012, foot.up, list(bm.faces), clear_outer=True)
    # Capped, so the voxel remesh sees a closed volume.
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)
    bm.to_mesh(shoe.data)
    bm.free()
    me = leg.data
    tree = BVHTree.FromPolygons([leg.matrix_world @ v.co for v in me.vertices], [list(p.vertices) for p in me.polygons])
    up = Vector(tuple(foot.up))
    fwd = Vector((0.0, -1.0, 0.0))
    fwd = (fwd - up * fwd.dot(up)).normalized()
    side = up.cross(fwd)
    segs, rings = 32, 12
    centre = Vector(tuple(foot.ankle))
    verts = []
    for r in range(rings):
        h = -0.01 + (BOOT_HEIGHT + 0.02) * r / (rings - 1)
        c = centre + up * h
        # Snug at the ankle, with room for the trousers tucked in above it.
        ease = 0.006 + 0.006 * float(smoothstep(0.02, BOOT_HEIGHT, h))
        for i in range(segs):
            ang = 2 * math.pi * i / segs
            d = fwd * math.cos(ang) + side * math.sin(ang)
            hit = tree.ray_cast(c + d * 0.15, -d, 0.15)[0]
            # (Near the ankle a ray can find the foot instead of the leg.)
            cap = 0.05 if h < 0.03 else 0.07
            radius = min(max((hit - c).length, 0.03), cap) if hit is not None else 0.045
            verts.append(c + d * (radius + ease))
    faces = [(r * segs + i, r * segs + (i + 1) % segs, (r + 1) * segs + (i + 1) % segs, (r + 1) * segs + i)
             for r in range(rings - 1) for i in range(segs)]
    faces.append(tuple(reversed(range(segs))))
    faces.append(tuple((rings - 1) * segs + i for i in range(segs)))
    mesh = bpy.data.meshes.new("boot_shaft")
    mesh.from_pydata([tuple(v) for v in verts], [], faces)
    mesh.validate()
    shaft = bpy.data.objects.new("boot_shaft", mesh)
    bpy.context.scene.collection.objects.link(shaft)
    for o in bpy.context.selected_objects:
        o.select_set(False)
    shoe.select_set(True)
    shaft.select_set(True)
    bpy.context.view_layer.objects.active = shoe
    bpy.ops.object.join()
    mod = shoe.modifiers.new("remesh", "REMESH")
    mod.mode = "VOXEL"
    mod.voxel_size = voxel
    mod.use_smooth_shade = True
    before = len(shoe.data.polygons)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    log(f"boot {foot.side}: remeshed {before} -> {len(shoe.data.polygons)} faces")
    for k in list(shoe.keys()):
        del shoe[k]
    shoe.vertex_groups.clear()
    hl.taubin_smooth(shoe, 20)
    # Blend the shaft into the shoe round the ankle, where they met as a step.
    co = hl.coords(shoe)
    h = (co - foot.ankle) @ foot.up
    hl.taubin_smooth(shoe, 60, mask=bump(h, -0.025, 0.035))
    # Open the top.
    bm = bmesh.new()
    bm.from_mesh(shoe.data)
    bisect(bm, foot.top, foot.up, list(bm.faces), clear_outer=True)
    bm.to_mesh(shoe.data)
    bm.free()
    shoe.name = f"boot_base_{foot.side}"
    return shoe


def draw_in(obj, tree, foot: Foot):
    """Draws a trouser leg's last few centimetres in to the boot's top, so the
    bloused cuff sits round both evenly. Returns the coordinates before."""
    co = hl.coords(obj)
    h = (co - foot.ankle) @ foot.up
    radial = (co - foot.ankle) - np.outer(h, foot.up)
    r = np.linalg.norm(radial, axis=1)
    mine = (r < 0.12) & ((co[:, 0] * foot.sign) > 0)
    out = co.copy()
    band = mine & (h > BOOT_HEIGHT - 0.04) & (h < BOOT_HEIGHT + 0.08)
    for i in np.nonzero(band)[0]:
        at = min(h[i], BOOT_HEIGHT - 0.004)
        c = foot.ankle + foot.up * at
        d = radial[i] / max(r[i], 1e-9)
        hit = tree.ray_cast(Vector(tuple(c + d * 0.15)), Vector(tuple(-d)), 0.15)[0]
        if hit is None:
            continue
        limit = np.linalg.norm(np.array(tuple(hit)) - c) + 0.004
        k = float(smoothstep(BOOT_HEIGHT + 0.08, BOOT_HEIGHT + 0.02, h[i]))
        target = min(r[i], limit) * k + r[i] * (1 - k)
        out[i] = foot.ankle + foot.up * h[i] + d * target
    hl.set_coords(obj, out)
    return co


def tuck_trousers(pants, boot, foot: Foot, high=None):
    """Tucks the trouser leg into the boot: the hem inside the shaft is
    deleted (never seen, and wide enough to poke through it), and the cloth
    just above the top is drawn in under the collar, on the high-detail
    trousers too (drawn in on the game mesh alone, the bake's rays missed the
    high-detail cloth there and left the cuff's top black)."""
    from mathutils.bvhtree import BVHTree

    bme = boot.data
    tree = BVHTree.FromPolygons([boot.matrix_world @ v.co for v in bme.vertices], [list(p.vertices) for p in bme.polygons])
    if high is not None:
        draw_in(high, tree, foot)
    co = draw_in(pants, tree, foot)
    h = (co - foot.ankle) @ foot.up
    radial = (co - foot.ankle) - np.outer(h, foot.up)
    r0 = np.linalg.norm(radial, axis=1)
    mine = (r0 < 0.12) & ((co[:, 0] * foot.sign) > 0)
    # Everything below the bloused cuff (blender_gear.blouses) goes, and on
    # MakeHuman's cargo trousers their ankle straps, which would hang out
    # under it (modelled trousers have none).
    bm = bmesh.new()
    bm.from_mesh(pants.data)
    bm.faces.ensure_lookup_table()
    if pants.get("modelled"):
        # Cut cleanly across the leg halfway up the cuff, so the edge lies
        # under it: deleting whole faces below a height left a ragged edge
        # reaching the cuff's top.
        before = len(bm.faces)
        faces = [f for f in bm.faces if any(mine[v.index] for v in f.verts)]
        cut = foot.ankle + foot.up * (BOOT_HEIGHT + 0.006)
        bisect(bm, tuple(cut), tuple(-foot.up), faces, clear_outer=True)
        gone = range(max(0, before - len(bm.faces)))
    else:
        inside = mine & (h < BOOT_HEIGHT + 0.015)
        inside |= mine & (h < BOOT_HEIGHT + 0.09) & (r0 > 0.072)
        gone = [f for f in bm.faces if all(inside[v.index] for v in f.verts)]
        bmesh.ops.delete(bm, geom=gone, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(pants.data)
    bm.free()
    log(f"{pants.name}: tucked into the {foot.side} boot ({len(gone)} faces inside it removed)")


def combat_boots(template, pants, frames: dict, faces: int = 1150, pants_high=None):
    """A combat boot per foot and its high-detail source, built over the
    fitted shoe `template` and the trouser leg `pants`."""
    pts = np.array([tuple(template.matrix_world @ v.co) for v in template.data.vertices])
    leg = next(o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("Mannequin"))
    out = []
    for side in "LR":
        foot = Foot(pts, side, frames)
        base = boot_base(template, leg, foot, 0.004)
        foot.measure_lacing(hl.coords(base))
        tuck_trousers(pants, base, foot, pants_high)
        low = hl.duplicate(base, f"boot_{side}")
        p, n = hl.coords(low), hl.vertex_normals(low)
        disp, _ = boot_shape(p, n, foot, detail=False)
        hl.set_coords(low, p + n * disp[:, None])
        # Blender's decimation ratio counts triangles.
        tris = sum(len(poly.vertices) - 2 for poly in low.data.polygons)
        ratio = faces / max(tris, 1)
        if ratio < 1.0:
            mod = low.modifiers.new("decimate", "DECIMATE")
            mod.ratio = ratio
            for o in bpy.context.selected_objects:
                o.select_set(False)
            low.select_set(True)
            bpy.context.view_layer.objects.active = low
            bpy.ops.object.modifier_apply(modifier=mod.name)
        hl.tuck_boundary(low, 0.004)
        hl.shade_smooth(low)
        high = hl.duplicate(base, f"boot_high_{side}")
        hl.subdivide(high, 2)
        p, n = hl.coords(high), hl.vertex_normals(high)
        disp, rows = boot_shape(p, n, foot, detail=True)
        hl.set_coords(high, p + n * disp[:, None])
        hl.paint_panels(high, rows)
        hl.tuck_boundary(high, 0.004)
        hl.shade_smooth(high)
        bpy.data.objects.remove(base)
        for o in (low, high):
            o["role"] = "boots"
            o["material"] = "boots"
            o["group"] = 0
            o["bones"] = [f"DEF-foot.{side}", f"DEF-toe.{side}", f"DEF-shin.{side}"]
        low["unwrap"] = True
        high["kind"] = "boot"
        high["cage"] = 0.003
        high["ray"] = 0.007
        log(f"boot {side}: {len(low.data.polygons)} faces, high {len(high.data.polygons)}")
        out.append((low, high))
    return out
