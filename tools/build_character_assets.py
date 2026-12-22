# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=2", "pillow>=11"]
# ///
"""Builds the game's characters and their animation sets.

Run it with no arguments:

    uv run tools/build_character_assets.py

It downloads its pinned CC0 sources into a cache (``--cache``, by default
``~/.cache/shooter-characters``), checks their hashes, installs MPFB 2
(MakeHuman for Blender) into a private Blender profile there, and then:

1. Runs ``tools/blender_characters.py`` in Blender for each kit (the soldier
   and the first-person arms). It builds MakeHuman humans, dresses
   them, models the gear, fits everything onto the soldier skeleton with its
   weights, packs every part into one texture atlas, and bakes albedo, normal,
   roughness, occlusion, and palette-role maps.
2. Writes each kit as glTF on the original skeleton (copied node for node
   from Quaternius's Universal Animation Library, so the game's bones, rest
   pose, and proportions never change), one mesh with one material
   (``character_<kit>``), and its atlas as ``<kit>_{albedo,normal,orm}.png``.
3. Writes ``animations/ual1.glb`` and ``animations/ual2.glb``: the animations
   the game uses, on the libraries' own skeletons, with everything else
   stripped, and ``animations/gait.glb`` from them
   (``tools/build_gait_animations.py``: strafes, diagonals, and backpedals).

The animation libraries are not downloaded: get the free Standard zips of
Universal Animation Library (https://opengameart.org/content/universal-animation-library)
and Universal Animation Library 2
(https://opengameart.org/content/universal-animation-library-2), extract them,
and pass ``--ual1 .../Godot/AnimationLibrary_Godot_Standard.glb`` and
``--ual2 .../Unreal-Godot/UAL2_Standard.glb`` (defaults: under ``~/.cache/ual-src``).

Godot retargets every file onto its humanoid skeleton profile when it imports
them (see the ``.import`` files and ``bone_map_*.tres``). Open the editor or run
``godot --headless --import`` afterwards. ``--kits soldier`` rebuilds one kit;
``--reuse`` skips Blender and reassembles from the last bake; ``--animations-only``
rebuilds only the animation sets.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import shutil
import struct
import subprocess
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "godot" / "assets" / "characters"

UAL1_ANIMATIONS = [
    "Idle_Loop",
    "Walk_Loop",
    "Jog_Fwd_Loop",
    "Sprint_Loop",
    "Crouch_Idle_Loop",
    "Crouch_Fwd_Loop",
    "Jump_Start",
    "Jump_Loop",
    "Jump_Land",
    # The hold pose the soldier and the first-person arms start from.
    "Pistol_Aim_Neutral",
]
UAL2_ANIMATIONS = [
    "Slide_Start",
    "Slide_Loop",
    "Slide_Exit",
    "ClimbUp_1m_RM",
]

# Palette roles, in the order the game numbers them (rust/game/src/character/palette.rs).
ROLES = [
    "skin",
    "uniform",
    "gloves",
    "pants",
    "boots",
    "mask",
    "helmet",
    "visor",
    "vest",
    "webbing",
    "accent",
    "eyes",
    "metal",
    "scarf",
]
# Roles whose albedo is shading detail only; the game colours them per team.
TINTED = {"uniform", "gloves", "pants", "boots", "mask", "helmet", "vest", "webbing", "accent", "scarf"}
# The baked luminance that takes the palette's own colour, for tinted roles
# whose median is not it: half a glove is black rubber and leather, and its
# median would land between them and the cloth (PANELS in blender_hilo.py).
MIDTONES = {"gloves": 0.47}

MH = "https://files.makehumancommunity.org/asset_packs"
# name: (url, sha256). Every MakeHuman pack here is CC0 (its packs/*.json
# lists each item's licence); MPFB's code is GPL-3.0 but only runs the build.
SOURCES = {
    "mpfb": (
        "https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip",
        "c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad",
    ),
    "makehuman_system_assets": (
        f"{MH}/makehuman_system_assets/makehuman_system_assets_cc0.zip",
        "b542127a8e25547c7c29c19f2d1d2adb9a664c80396ecd694095dbc8028a0107",
    ),
    "skins02": (f"{MH}/skins02/skins02_cc0.zip", "1613f1ef3afca53094511d26620ed7cf1d2dedc29ed3d384d60bdebe250698ae"),
    "hands01": (f"{MH}/hands01/hands01_cc0.zip", "b874210dc3a9a179b73a3dd04976bc27521f47f985d106ce46fb45a480ee1701"),
    # A scanned plain-weave nylon (ambientCG, CC0): the plate carrier's and
    # pouches' weave, mottling, and roughness (tools/blender_hilo.py).
    "fabric075": ("https://ambientcg.com/get?file=Fabric075_2K-JPG.zip",
                  "8d95b7c23ace4a7284d9e243055382d19070708c9413b5b0b2fe996e8a74be78"),
}
# The MakeHuman file server answers a bare "Mozilla/5.0" with HTTP 466.
USER_AGENT = "curl/8.0"


COMPONENT = {
    np.dtype(np.int8): 5120,
    np.dtype(np.uint8): 5121,
    np.dtype(np.int16): 5122,
    np.dtype(np.uint16): 5123,
    np.dtype(np.uint32): 5125,
    np.dtype(np.float32): 5126,
}
DTYPE = {v: k for k, v in COMPONENT.items()}
TYPE_OF_WIDTH = {1: "SCALAR", 2: "VEC2", 3: "VEC3", 4: "VEC4", 16: "MAT4"}
WIDTH_OF_TYPE = {v: k for k, v in TYPE_OF_WIDTH.items()}


# --- glTF reading and writing ---------------------------------------------------


class Gltf:
    """A binary glTF file held as its JSON plus the binary chunk."""

    def __init__(self, path: Path):
        data = path.read_bytes()
        json_len = struct.unpack_from("<I", data, 12)[0]
        self.json = json.loads(data[20 : 20 + json_len])
        offset = 20 + json_len
        bin_len = struct.unpack_from("<I", data, offset)[0]
        self.bin = data[offset + 8 : offset + 8 + bin_len]

    def accessor(self, index: int) -> np.ndarray:
        acc = self.json["accessors"][index]
        view = self.json["bufferViews"][acc["bufferView"]]
        dtype = DTYPE[acc["componentType"]]
        width = WIDTH_OF_TYPE[acc["type"]]
        start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        stride = view.get("byteStride", dtype.itemsize * width)
        rows = [
            np.frombuffer(self.bin, dtype=dtype, count=width, offset=start + i * stride)
            for i in range(acc["count"])
        ]
        out = np.array(rows, dtype=dtype).reshape(acc["count"], width)
        if acc.get("normalized") and dtype.kind == "u":
            out = out.astype(np.float32) / np.iinfo(dtype).max
        return out

    def node_index(self, name: str) -> int:
        return next(i for i, n in enumerate(self.json["nodes"]) if n["name"] == name)

    def joint_names(self) -> list[str]:
        nodes = self.json["nodes"]
        return [nodes[j]["name"] for j in self.json["skins"][0]["joints"]]


@dataclass
class Writer:
    """Builds a new binary glTF from numpy arrays."""

    doc: dict = field(
        default_factory=lambda: {
            "asset": {"version": "2.0", "generator": "tools/build_character_assets.py"},
            "accessors": [],
            "bufferViews": [],
            "buffers": [],
        }
    )
    blob: bytearray = field(default_factory=bytearray)

    def add(self, array: np.ndarray, target: int | None = None, bounds: bool = False) -> int:
        array = np.ascontiguousarray(array)
        if array.ndim == 1:
            array = array.reshape(-1, 1)
        while len(self.blob) % 4:
            self.blob.append(0)
        view = {"buffer": 0, "byteOffset": len(self.blob), "byteLength": array.nbytes}
        if target is not None:
            view["target"] = target
        self.blob.extend(array.tobytes())
        self.doc["bufferViews"].append(view)
        accessor = {
            "bufferView": len(self.doc["bufferViews"]) - 1,
            "componentType": COMPONENT[array.dtype],
            "count": int(array.shape[0]),
            "type": TYPE_OF_WIDTH[array.shape[1]],
        }
        if bounds:
            accessor["min"] = array.min(axis=0).tolist()
            accessor["max"] = array.max(axis=0).tolist()
        self.doc["accessors"].append(accessor)
        return len(self.doc["accessors"]) - 1

    def add_sparse(self, array: np.ndarray) -> int:
        """A VEC3 float accessor stored sparse: only its non-zero rows (a
        blend shape moves only the head)."""
        array = np.ascontiguousarray(array, dtype=np.float32)
        rows = np.nonzero(np.any(np.abs(array) > 1e-7, axis=1))[0].astype(np.uint32)
        if len(rows) == 0:
            rows = np.array([0], dtype=np.uint32)
        accessor = {"componentType": 5126, "count": int(len(array)), "type": "VEC3"}
        for kind, data in (("indices", rows), ("values", array[rows])):
            while len(self.blob) % 4:
                self.blob.append(0)
            self.doc["bufferViews"].append({"buffer": 0, "byteOffset": len(self.blob), "byteLength": data.nbytes})
            self.blob.extend(data.tobytes())
            accessor.setdefault("sparse", {"count": int(len(rows))})[kind] = {"bufferView": len(self.doc["bufferViews"]) - 1}
        accessor["sparse"]["indices"]["componentType"] = 5125
        accessor["min"] = array.min(axis=0).tolist()
        accessor["max"] = array.max(axis=0).tolist()
        self.doc["accessors"].append(accessor)
        return len(self.doc["accessors"]) - 1

    def save(self, path: Path) -> None:
        while len(self.blob) % 4:
            self.blob.append(0)
        self.doc["buffers"] = [{"byteLength": len(self.blob)}]
        text = json.dumps(self.doc, separators=(",", ":")).encode()
        text += b" " * (-len(text) % 4)
        body = (
            struct.pack("<II", len(text), 0x4E4F534A)
            + text
            + struct.pack("<II", len(self.blob), 0x004E4942)
            + bytes(self.blob)
        )
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(struct.pack("<III", 0x46546C67, 2, 12 + len(body)) + body)
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1e6:.2f} MB)")


def write_character_mesh(w: Writer, name: str, parts: list[dict], joint_names: list[str]) -> tuple[int, int]:
    """Every part as one primitive with the kit's one material, so a character
    draws in one call. TEXCOORD_0 is the atlas; TEXCOORD_1 is the palette role
    and the part group ((index + 0.5) / 16 each), which shaders/character.gdshader
    reads. Returns the mesh index and the triangle count."""
    positions, normals, tangents, uvs, roles, joints, weights, indices = [], [], [], [], [], [], [], []
    base = 0
    for part in parts:
        n = len(part["positions"])
        positions.append(part["positions"])
        normals.append(part["normals"])
        tangents.append(part["tangents"])
        uvs.append(part["uvs"])
        role = (ROLES.index(part["role"]) + 0.5) / 16.0
        group = (part["group"] + 0.5) / 16.0
        roles.append(np.tile([role, group], (n, 1)))
        j, wt = top_influences(part["weights"], part["bones"], joint_names)
        joints.append(j)
        weights.append(wt)
        indices.append(part["indices"] + base)
        base += n
    pos = np.concatenate(positions).astype(np.float32)
    nrm = np.concatenate(normals)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    tan = np.concatenate(tangents)
    tan[:, :3] /= np.maximum(np.linalg.norm(tan[:, :3], axis=1, keepdims=True), 1e-9)
    index_type = np.uint16 if len(pos) < 65536 else np.uint32
    tris = np.concatenate(indices)
    primitive = {
        "attributes": {
            "POSITION": w.add(pos, 34962, bounds=True),
            "NORMAL": w.add(nrm.astype(np.float32), 34962),
            "TANGENT": w.add(tan.astype(np.float32), 34962),
            "TEXCOORD_0": w.add(np.concatenate(uvs).astype(np.float32), 34962),
            "TEXCOORD_1": w.add(np.concatenate(roles).astype(np.float32), 34962),
            "JOINTS_0": w.add(np.concatenate(joints).astype(np.uint8), 34962),
            "WEIGHTS_0": w.add(np.concatenate(weights).astype(np.float32), 34962),
        },
        "indices": w.add(tris.reshape(-1).astype(index_type), 34963),
        "material": 0,
    }
    mesh = {"name": name, "primitives": [primitive]}
    if all(part.get("morph_pos") is not None for part in parts) and len(parts[0]["morph_pos"]):
        # Head shapes (blend shapes): other faces, as offsets from this one.
        count = len(parts[0]["morph_pos"])
        targets = []
        for j in range(count):
            dp = np.concatenate([part["morph_pos"][j] for part in parts]).astype(np.float32)
            dn = np.concatenate([part["morph_nrm"][j] for part in parts]).astype(np.float32)
            targets.append({"POSITION": w.add_sparse(dp), "NORMAL": w.add_sparse(dn)})
        primitive["targets"] = targets
        mesh["weights"] = [0.0] * count
        mesh["extras"] = {"targetNames": [f"head_{j + 1}" for j in range(count)]}
    w.doc.setdefault("meshes", []).append(mesh)
    return len(w.doc["meshes"]) - 1, len(tris)


def top_influences(weights: np.ndarray, bones: list[str], joint_names: list[str]) -> tuple[np.ndarray, np.ndarray]:
    """The four strongest bones per vertex, as skin joint indices, normalised."""
    index = np.array([joint_names.index(b) for b in bones])
    order = np.argsort(-weights, axis=1)[:, :4]
    if order.shape[1] < 4:
        order = np.pad(order, ((0, 0), (0, 4 - order.shape[1])))
    top = np.take_along_axis(weights, order, axis=1)
    top = np.where(top > 1e-3, top, 0.0)
    total = top.sum(axis=1, keepdims=True)
    if np.any(total <= 0):
        raise SystemExit("a vertex has no bone weights")
    joints = np.where(top > 0, index[order], 0)
    return joints, top / total


def write_stub_mesh(w: Writer, joint: int) -> int:
    """A one-triangle mesh on one bone, so the importer builds the skeleton."""
    prim = {
        "attributes": {
            "POSITION": w.add(np.array([[0, 0, 0], [0.001, 0, 0], [0, 0.001, 0]], np.float32), 34962, bounds=True),
            "JOINTS_0": w.add(np.array([[joint, 0, 0, 0]] * 3, np.uint8), 34962),
            "WEIGHTS_0": w.add(np.array([[1.0, 0, 0, 0]] * 3, np.float32), 34962),
        },
        "indices": w.add(np.array([0, 1, 2], np.uint16), 34963),
        "material": 0,
    }
    w.doc.setdefault("meshes", []).append({"name": "Stub", "primitives": [prim]})
    return len(w.doc["meshes"]) - 1


def copy_rig(src: Gltf, w: Writer, material: str = "character") -> None:
    """Copies every node (same indices), the skin, and the scene. Meshes are
    attached by the caller."""
    nodes = copy.deepcopy(src.json["nodes"])
    for node in nodes:
        node.pop("mesh", None)
        node.pop("skin", None)
    w.doc["nodes"] = nodes
    skin = src.json["skins"][0]
    w.doc["skins"] = [
        {
            "name": skin.get("name", "Skin"),
            "joints": list(skin["joints"]),
            "inverseBindMatrices": w.add(src.accessor(skin["inverseBindMatrices"]).astype(np.float32)),
        }
    ]
    w.doc["scenes"] = copy.deepcopy(src.json["scenes"])
    w.doc["scene"] = src.json.get("scene", 0)
    # The game swaps in a team's shaders/character.gdshader material by name.
    w.doc["materials"] = [
        {"name": material, "pbrMetallicRoughness": {"baseColorFactor": [0.5, 0.5, 0.5, 1.0], "metallicFactor": 0.0}}
    ]


def attach_mesh(w: Writer, src: Gltf, node_name: str, mesh: int, parent: str) -> None:
    nodes = w.doc["nodes"]
    existing = [i for i, n in enumerate(nodes) if n["name"] == node_name]
    if existing:
        index = existing[0]
    else:
        nodes.append({"name": node_name})
        index = len(nodes) - 1
        nodes[src.node_index(parent)].setdefault("children", []).append(index)
    nodes[index]["mesh"] = mesh
    nodes[index]["skin"] = 0


def copy_animations(src: Gltf, w: Writer, names: list[str]) -> None:
    """Copies the named animations. Root-motion clips (`_RM`) keep their root
    bone where it starts: the game moves the body itself."""
    by_name = {a["name"]: a for a in src.json["animations"]}
    root = src.json["skins"][0]["joints"][0]
    missing = [n for n in names if n not in by_name]
    if missing:
        raise SystemExit(f"animations not found: {missing}")
    out = []
    for name in names:
        anim = by_name[name]
        samplers = []
        frozen = {
            ch["sampler"]
            for ch in anim["channels"]
            if name.endswith("_RM") and ch["target"]["node"] == root and ch["target"]["path"] == "translation"
        }
        for i, s in enumerate(anim["samplers"]):
            times = src.accessor(s["input"]).astype(np.float32)
            values = src.accessor(s["output"]).astype(np.float32)
            if i in frozen:
                values = np.repeat(values[:1], len(values), axis=0)
            samplers.append(
                {
                    "input": w.add(times, bounds=True),
                    "output": w.add(values),
                    "interpolation": s.get("interpolation", "LINEAR"),
                }
            )
        out.append({"name": name, "samplers": samplers, "channels": copy.deepcopy(anim["channels"])})
    w.doc["animations"] = out


# --- Sources ----------------------------------------------------------------------


def fetch(cache: Path) -> dict[str, Path]:
    """Downloads and extracts every pinned source; returns name -> directory."""
    out = {}
    for name, (url, digest) in SOURCES.items():
        archive = cache / "downloads" / f"{name}.zip"
        if not archive.exists() or sha256(archive) != digest:
            archive.parent.mkdir(parents=True, exist_ok=True)
            print(f"downloading {name}")
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request) as response, open(archive, "wb") as f:
                shutil.copyfileobj(response, f)
            if sha256(archive) != digest:
                raise SystemExit(f"{name}: unexpected sha256 {sha256(archive)}")
        target = cache / "src" / name
        if not target.exists():
            with zipfile.ZipFile(archive) as z:
                z.extractall(target)
        out[name] = target
    return out


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def blender_env(cache: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["BLENDER_USER_RESOURCES"] = str(cache / "blender-user")
    return env


def install_mpfb(cache: Path, src: dict[str, Path]) -> None:
    if (cache / "blender-user" / "extensions" / "user_default" / "mpfb").exists():
        return
    subprocess.run(
        ["blender", "-b", "--factory-startup", "--command", "extension", "install-file",
         "-r", "user_default", "-e", str(cache / "downloads" / "mpfb.zip")],
        env=blender_env(cache),
        check=True,
    )


def asset_paths(src: dict[str, Path]) -> dict[str, str]:
    """Short names for the MakeHuman assets the kits use."""
    sys_ = src["makehuman_system_assets"]
    files = {
        "boots": sys_ / "clothes/shoes03/shoes03.mhclo",
        "eyes": sys_ / "eyes/low-poly/low-poly.mhclo",
        "skin_young_caucasian_male": sys_ / "skins/young_caucasian_male/young_caucasian_male.mhmat",
    }
    for name, path in files.items():
        if not path.exists():
            raise SystemExit(f"missing asset {name}: {path}")
    out = {k: str(v) for k, v in files.items()}
    out["fabric_scan"] = str(src["fabric075"])
    return out


# --- Kits -------------------------------------------------------------------------

# How each material is baked (tools/blender_characters.py): procedural relief
# ("detail"), roughness, metallic, and for untinted roles their colour. Tinted
# roles bake in grey; the game colours them per team.
GREY = (0.5, 0.5, 0.5)
MATERIALS = {
    # The first-person sleeves' own bake (their albedo, normal, roughness, and
    # occlusion come from their high-detail source; see tools/blender_hilo.py).
    "sleeve": {"colour": GREY, "detail": {"kind": "ripstop", "strength": 0.3, "distance": 0.0012}, "roughness": 0.88},
    "uniform": {"use_diffuse": False, "use_bump": False, "colour": GREY,
                "detail": {"kind": "ripstop", "strength": 0.3, "distance": 0.0012}, "roughness": 0.9},
    # Trousers: MakeHuman's own normal map is a fibre speckle that reads as
    # towelling at this texel size; soft creases round the legs and dirt
    # rising from the boots instead.
    "pants": {"use_diffuse": False, "use_normal": False, "colour": GREY,
              "detail": {"kind": "ripstop", "strength": 0.12, "distance": 0.0012, "fine": 0.25},
              "folds": {"scale": 16.0, "stretch": 5.0, "strength": 0.55, "distance": 0.004},
              "grime": {"up_to": 0.6, "strength": 0.32, "scale": 9.0}, "roughness": 0.9},
    "gloves": {"detail": {"kind": "grain", "scale": 700, "strength": 0.25, "distance": 0.001}, "roughness": 0.6},
    "boots": {"use_diffuse": False, "colour": GREY, "detail": {"kind": "grain", "scale": 500, "strength": 0.3, "distance": 0.001}, "roughness": 0.72},
    # Skin: redder cheeks, nose, ears, and lips, darker under the eyes,
    # glossier where oily, and the hair mask in the ORM's blue channel for
    # per-soldier hair colour (paint_hair, add_skin in blender_characters.py).
    "skin": {"roughness": 0.5, "variation": True},
    "eyes": {"roughness": 0.08},
    "helmet": {"colour": GREY, "detail": {"kind": "cordura", "strength": 0.3, "distance": 0.001, "fade": 0.35}, "roughness": 0.72},
    "molle": {"colour": GREY, "detail": {"kind": "molle", "strength": 0.6, "distance": 0.0025}, "roughness": 0.85},
    "cordura": {"colour": GREY, "detail": {"kind": "cordura", "strength": 0.35, "distance": 0.0012}, "roughness": 0.76},
    "strap": {"colour": GREY, "detail": {"kind": "strap", "strength": 0.4, "distance": 0.001}, "roughness": 0.66},
    "velcro": {"colour": (0.45, 0.45, 0.45), "detail": {"kind": "velcro", "strength": 0.4, "distance": 0.001}, "roughness": 0.95},
    "band": {"colour": GREY, "detail": {"kind": "strap", "strength": 0.3, "distance": 0.0008, "fade": 0.1}, "roughness": 0.6},
    # Face coverings: a fine knit, bunched in soft folds round the neck.
    "knit": {"colour": GREY, "detail": {"kind": "knit", "strength": 0.12, "distance": 0.0008, "cavity": 0.1, "fade": 0.15, "fine": 0.3},
             "folds": {"scale": 26.0, "stretch": 3.0, "strength": 0.45, "distance": 0.002}, "roughness": 0.95},
    "plastic": {"colour": GREY, "detail": {"kind": "grit", "scale": 300, "strength": 0.15, "distance": 0.0006}, "roughness": 0.55},
    # Boot soles: near-black rubber with a lugged tread.
    "sole": {"colour": (0.04, 0.038, 0.036), "detail": {"kind": "lugs", "strength": 0.7, "distance": 0.0025, "cavity": 0.3, "fade": 0.1},
             "roughness": 0.82},
    "rubber": {"colour": GREY, "detail": {"kind": "grain", "scale": 900, "strength": 0.2, "distance": 0.0006}, "roughness": 0.7},
    "polymer": {"colour": (0.05, 0.05, 0.048), "detail": {"kind": "grit", "scale": 500, "strength": 0.15, "distance": 0.0005, "fade": 0.15}, "roughness": 0.5},
    "metal": {"colour": (0.06, 0.06, 0.062), "detail": {"kind": "grit", "scale": 800, "strength": 0.1, "distance": 0.0003, "fade": 0.2}, "roughness": 0.42, "metallic": 0.6},
    # Smoked lenses with a faint mirror coat: they pick up the sky's edge, and
    # stay dark against a light mask.
    "lens": {"colour": (0.055, 0.06, 0.07), "roughness": 0.12, "metallic": 0.8},
}

def knit_torso(p: np.ndarray) -> np.ndarray:
    """Points of the combat shirt inside its raglan seams (as in
    blender_garments.shirt), in glTF's axes."""
    return (np.abs(p[:, 0]) < np.minimum(0.075 + (1.505 - p[:, 1]) * 0.62, 0.19)) & (p[:, 1] < 1.46)


KITS = {
    "soldier": {
        "spec": {
            "macro": {
                "gender": 1.0,
                "age": 0.5,
                "muscle": 0.85,
                "weight": 0.62,
                "height": 0.6,
                "race": {"caucasian": 0.8, "african": 0.1, "asian": 0.1},
            },
            # A loaded soldier's build, not MakeHuman's slim default: heavier
            # shoulders, chest, and back, thick upper arms and forearms, and
            # thighs. Girth only: fit_to_skeleton puts every joint back on the
            # skeleton's.
            "targets": {
                "torso-muscle-pectoral-incr": 0.4,
                "torso-muscle-dorsi-incr": 0.5,
                "torso-scale-depth-incr": 0.25,
                "torso-vshape-incr": 0.3,
                "neck-scale-horiz-incr": 0.3,
                # The arms only shape the sleeves (the body under the shirt is
                # removed): defined biceps and deltoids read as cloth over a
                # bodybuilder's arm, and with any extra girth the raised
                # support arm's sleeve ballooned from behind (the final audit,
                # 2026-11-30), so the upper arms take MakeHuman's own size.
                **{f"{s}-upperarm-muscle-incr": 0.0 for s in "lr"},
                **{f"{s}-upperarm-scale-horiz-incr": 0.0 for s in "lr"},
                **{f"{s}-upperarm-scale-depth-incr": 0.0 for s in "lr"},
                **{f"{s}-lowerarm-muscle-incr": 0.2 for s in "lr"},
                **{f"{s}-upperleg-muscle-incr": 0.25 for s in "lr"},
                **{f"{s}-upperleg-scale-horiz-incr": 0.2 for s in "lr"},
            },
            "skin": "skin_young_caucasian_male",
            # The body is only the pattern: the mask, the clothes, and the
            # gloves cover all of it (operator_kit in blender_characters.py).
            "operator": True,
            "parts": [
                # Only the shape of the foot for the modelled boots.
                {"asset": "boots", "role": "boots"},
                {"asset": "eyes", "role": "eyes", "type": "Eyes"},
            ],
            # The shirt and trousers settle as cloth while the soldier raises
            # their weapon (tools/blender_garments.py); the boots, gloves, and
            # gear are baked from dense sources too.
            "garments": {"shirt": {"triangles": 11000}, "trousers": {"triangles": 9000}},
            "hilo": {"boots": {"faces": 1700, "top": 0.105}, "gloves": True, "glove_ratio": 0.17, "glove_tuck": 0.005},
        },
        "density": {"helmet": 1.5, "accent": 1.3, "uniform": 1.25, "gloves": 1.4, "metal": 1.2},
        "size": 2048,
        "poses": [["Crouch_Idle_Loop", 10], ["Sprint_Loop", 6]],
        # BodyFar, past FAR_DISTANCE in rig.rs: about a fifth of the triangles.
        "far_ratio": 0.2,
        "meshes": {"Body": None},
        # The combat shirt's knit body is the mask's darker, greyer cloth; in
        # the sleeves' tan it read as a bare waist between carrier and belt.
        "tucked": True,
        "recolour": [("uniform", "mask", knit_torso)],
    },
    # The first-person arms: modelled gloves and cloth-simulated sleeves with
    # high-detail sources baked onto them (tools/blender_hilo.py), and a
    # watch, on an atlas of their own.
    "arms": {
        "spec": {
            "macro": {
                "gender": 1.0,
                "age": 0.5,
                "muscle": 0.85,
                "weight": 0.62,
                "height": 0.6,
                "race": {"caucasian": 0.8, "african": 0.1, "asian": 0.1},
            },
            # A loaded soldier's build, not MakeHuman's slim default: heavier
            # shoulders, chest, and back, thick upper arms and forearms, and
            # thighs. Girth only: fit_to_skeleton puts every joint back on the
            # skeleton's.
            "targets": {
                "torso-muscle-pectoral-incr": 0.4,
                "torso-muscle-dorsi-incr": 0.5,
                "torso-scale-depth-incr": 0.25,
                "torso-vshape-incr": 0.3,
                "neck-scale-horiz-incr": 0.3,
                **{f"{s}-upperarm-muscle-incr": 0.6 for s in "lr"},
                **{f"{s}-upperarm-scale-horiz-incr": 0.3 for s in "lr"},
                **{f"{s}-upperarm-scale-depth-incr": 0.3 for s in "lr"},
                **{f"{s}-lowerarm-muscle-incr": 0.4 for s in "lr"},
                **{f"{s}-upperleg-muscle-incr": 0.5 for s in "lr"},
                **{f"{s}-upperleg-scale-horiz-incr": 0.2 for s in "lr"},
            },
            "skin": "skin_young_caucasian_male",
            "parts": [
                {"asset": "eyes", "role": "eyes", "type": "Eyes"},
            ],
            "keep_body": {"bones": ["DEF-head", "DEF-neck"], "threshold": 0.35},
            "hilo": {"gloves": True, "sleeves": True, "glove_ratio": 0.62, "sleeve_ratio": 0.42},
            "gear": {"watch": 0},
            "keep_only": {"bones": ["DEF-upper_arm.", "DEF-forearm.", "DEF-hand.", "DEF-f_", "DEF-thumb."], "threshold": 0.5},
        },
        # The gloves fill the screen; they get most of the atlas.
        "density": {"gloves": 4.0},
        # A bare sleeve a hand's width from the eye, lit by the weapon's own
        # key, glared at the uniform's full colour.
        "tones": {"uniform": 0.5},
        "size": 2048,
        "meshes": {"ArmsFP": None},
    },
}

def bake_kit(name: str, kit: dict, cache: Path, ual1: Path, assets: dict[str, str]) -> Path:
    work = cache / "work" / name
    work.mkdir(parents=True, exist_ok=True)
    config = {
        "ual1": str(ual1),
        "out": str(work),
        "assets": assets,
        "spec": kit["spec"],
        "roles": ROLES,
        "materials": MATERIALS,
        "density": kit.get("density", {}),
        "size": kit["size"],
        "ao_samples": 48,
        "ao_rounds": kit.get("ao_rounds"),
        "poses": kit.get("poses", []),
        "far_ratio": kit.get("far_ratio"),
        "drape_cache": str(cache / "work" / "drape"),
    }
    (work / "config.json").write_text(json.dumps(config, indent=1))
    subprocess.run(
        ["blender", "-b", "--python-exit-code", "1", "--python", str(ROOT / "tools" / "blender_characters.py"),
         "--", str(work / "config.json")],
        env=blender_env(cache),
        check=True,
    )
    return work


def load_parts(work: Path, name: str = "mesh.npz") -> list[dict]:
    data = np.load(work / name)
    parts = []
    for k in range(int(data["count"])):
        role, group, obj = (str(x) for x in data[f"p{k}_meta"])
        parts.append(
            {
                "name": obj,
                "role": role,
                "group": int(group),
                "positions": data[f"p{k}_positions"],
                "normals": data[f"p{k}_normals"],
                "tangents": data[f"p{k}_tangents"],
                "uvs": data[f"p{k}_uvs"],
                "weights": data[f"p{k}_weights"],
                "bones": [str(b) for b in data[f"p{k}_bones"]],
                "indices": data[f"p{k}_indices"],
                "morph_pos": data[f"p{k}_morph_pos"] if f"p{k}_morph_pos" in data else None,
                "morph_nrm": data[f"p{k}_morph_nrm"] if f"p{k}_morph_nrm" in data else None,
            }
        )
    return parts


def recoloured(parts: list[dict], rules: list[tuple]) -> tuple[list[dict], list[tuple]]:
    """Gives part of a role's cloth another role's team colour: each rule is
    (role, new role, test on triangle centres). Returns the parts and, for the
    atlas, (new role, UV triangles)."""
    painted = []
    for role, new, test in rules:
        out = []
        for part in parts:
            tri = part["indices"].reshape(-1, 3)
            chosen = test(part["positions"][tri].mean(axis=1)) if part["role"] == role else np.zeros(len(tri), dtype=bool)
            for mask, r in ((~chosen, part["role"]), (chosen, new)):
                if mask.any():
                    used, index = np.unique(tri[mask], return_inverse=True)
                    cut = {k: part[k][used] for k in ("positions", "normals", "tangents", "uvs", "weights")}
                    morphs = {k: None if part[k] is None else part[k][:, used] for k in ("morph_pos", "morph_nrm")}
                    out.append({**part, **cut, **morphs, "role": r, "indices": index.reshape(-1, 3)})
            if chosen.any():
                painted.append((new, part["uvs"][tri[chosen]]))
        parts = out
    return parts, painted


# Where the helmet's back begins, in metres behind the ankle line (+Z is forward).
HELMET_BACK = -0.055
# The darkest baked occlusion on the soldier.
LEAST_SHADE = 0.45


def tucked(parts: list[dict]) -> tuple[list[dict], list[tuple]]:
    """Two corrections to the soldier after the bake. What rides on the back
    of the helmet sits closer to the shell, inside the head's hit zone in every
    pose (hitbox_fit_test). Between the thighs, where the trousers fold through
    themselves, the cloth is shaded as one taut seat: its folded faces point
    sideways and caught the rim light as a pale patch. Returns the parts and
    the seat's UV triangles with how far each one is flattened."""
    out, seat = [], []
    for part in parts:
        p = part["positions"]
        head = part["weights"][:, part["bones"].index("DEF-head")]
        if head.max() > 0.5:
            p = p.copy()
            proud = np.maximum(HELMET_BACK - p[:, 2], 0.0) * (p[:, 1] > 1.68)
            p[:, 2] += 0.25 * proud * head
            part = {**part, "positions": p}
        if part["role"] == "pants":
            k = np.exp(-((p[:, 0] / 0.05) ** 4 + ((p[:, 1] - 0.875) / 0.065) ** 4))[:, None]
            taut = np.column_stack([p[:, 0] * 4.0, np.full(len(p), -0.6), np.clip(p[:, 2] / 0.03, -1.0, 1.0)])
            taut /= np.linalg.norm(taut, axis=1, keepdims=True)
            normals = part["normals"] * (1 - k) + taut * k
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-6)
            tangents = part["tangents"].copy()
            t = tangents[:, :3] - normals * (tangents[:, :3] * normals).sum(axis=1, keepdims=True)
            tangents[:, :3] = t / np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-6)
            part = {**part, "normals": normals.astype(np.float32), "tangents": tangents.astype(np.float32)}
            tri = part["indices"].reshape(-1, 3)
            depth = k[tri, 0].mean(axis=1)
            seat += [(part["uvs"][tri[i]], float(depth[i])) for i in np.nonzero(depth > 0.05)[0]]
        out.append(part)
    return out, seat


def skin_texel_scale(parts: list[dict]) -> float | None:
    """Metres of skin per atlas unit, for `SKIN_DETAIL_SCALE` in
    rust/game/src/character/palette.rs (tiles of the 5 cm skin detail per
    atlas unit = this / 0.05)."""
    area3d = area_uv = 0.0
    for part in parts:
        if part["role"] != "skin":
            continue
        tri = part["indices"].reshape(-1, 3)
        p, uv = part["positions"][tri], part["uvs"][tri]
        area3d += 0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum()
        e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
        area_uv += 0.5 * np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum()
    return float(np.sqrt(area3d / area_uv)) if area_uv > 0 else None


def write_kit_model(name: str, ual: Gltf, meshes: dict[str, list[dict]], path: Path) -> None:
    w = Writer()
    copy_rig(ual, w, material=f"character_{name}")
    joint_names = ual.joint_names()
    for mesh_name, parts in meshes.items():
        index, tris = write_character_mesh(w, mesh_name, parts, joint_names)
        if mesh_name == "Body" and "Mannequin" in [n["name"] for n in ual.json["nodes"]]:
            attach_mesh(w, ual, "Mannequin", index, "Rig")
            w.doc["nodes"][ual.node_index("Mannequin")]["name"] = "Body"
        else:
            attach_mesh(w, ual, mesh_name, index, "Rig")
        print(f"{name}/{mesh_name}: {tris} triangles, {sum(len(p['positions']) for p in parts)} vertices")
    # Unused nodes of the source (its mannequin) stay meshless.
    w.save(path)


def write_textures(name: str, work: Path, out_dir: Path, tones: dict | None = None, painted: list[tuple] = (), seat: list[tuple] = ()) -> None:
    """albedo (tinted roles reduced to detail centred on 0.5), normal, and ORM.
    `tones` scales a role's detail, for cloth that must read darker than its
    palette colour. `painted` triangles take their new role (`recoloured`),
    centred on their own middle tone. `seat` triangles (`tucked`) lose their
    relief and most of their baked shade."""
    albedo = np.asarray(Image.open(work / "albedo.png").convert("RGB"), dtype=np.float32) / 255.0
    role_map = np.asarray(Image.open(work / "role.png").convert("L"), dtype=np.float32) / 255.0
    roles = np.clip((role_map * 16.0).astype(int), 0, 15)
    linear = srgb_to_linear(albedo)
    lum = linear @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    for i, role in enumerate(ROLES):
        if role not in TINTED:
            continue
        mask = roles == i
        if not mask.any():
            continue
        mean = MIDTONES.get(role) or float(np.median(lum[mask]))
        detail = np.clip(lum[mask] / max(mean, 1e-4) * 0.5 * (tones or {}).get(role, 1.0), 0.0, 1.0)
        linear[mask] = detail[:, None]
    for role, triangles in painted:
        size = albedo.shape[0]
        canvas = Image.new("L", (size, size))
        draw = ImageDraw.Draw(canvas)
        for uv in triangles:
            draw.polygon([(float(u) * size, float(v) * size) for u, v in uv], fill=255, outline=255)
        mask = np.asarray(canvas) > 0
        detail = lum[mask] / max(float(np.median(lum[mask])), 1e-4) * 0.5 * (tones or {}).get(role, 1.0)
        linear[mask] = np.clip(detail, 0.0, 1.0)[:, None]
    shade = np.zeros(lum.shape, dtype=np.float32)
    if seat:
        canvas = Image.new("L", lum.shape[::-1])
        draw = ImageDraw.Draw(canvas)
        for uv, k in seat:
            draw.polygon([(float(u) * lum.shape[1], float(v) * lum.shape[0]) for u, v in uv], fill=int(k * 255), outline=int(k * 255))
        shade = np.asarray(canvas.filter(ImageFilter.GaussianBlur(3)), dtype=np.float32) / 255.0
        # The bake darkened these folds, which now shade as one smooth piece.
        linear *= 1.0 + 0.45 * shade[:, :, None]
    out_dir.mkdir(parents=True, exist_ok=True)
    save_rgb(linear_to_srgb(linear), out_dir / f"{name}_albedo.png")
    if seat:
        normal = np.asarray(Image.open(work / "normal.png").convert("RGB"), dtype=np.float32) / 255.0
        flat = np.array([0.5, 0.5, 1.0], np.float32)
        save_rgb(normal + (flat - normal) * shade[:, :, None], out_dir / f"{name}_normal.png")
    else:
        shutil.copy(work / "normal.png", out_dir / f"{name}_normal.png")
    ao = np.asarray(Image.open(work / "ao.png").convert("L"), dtype=np.float32) / 255.0
    if seat:
        # What the belt and holster cover at rest, running uncovers: worn
        # cloth is never baked to black.
        ao = np.maximum(ao, LEAST_SHADE) * (1.0 - 0.5 * shade) + 0.5 * shade
    rough = np.asarray(Image.open(work / "rough.png").convert("L"), dtype=np.float32) / 255.0
    metal = np.asarray(Image.open(work / "metal.png").convert("L"), dtype=np.float32) / 255.0
    save_rgb(np.dstack([ao, rough, metal]), out_dir / f"{name}_orm.png")


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c: np.ndarray) -> np.ndarray:
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 0), 1 / 2.4) - 0.055)


def save_rgb(a: np.ndarray, path: Path) -> None:
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(path, optimize=True)
    print(f"wrote {path.relative_to(ROOT)}")




def build_animations(src: Gltf, names: list[str], path: Path) -> None:
    """The skeleton, a one-triangle stand-in mesh (so the importer builds the
    skeleton), and the listed animations."""
    w = Writer()
    copy_rig(src, w)
    root = src.json["skins"][0]["joints"][0]
    mesh_node = next(n["name"] for n in src.json["nodes"] if "mesh" in n)
    attach_mesh(w, src, mesh_node, write_stub_mesh(w, src.json["skins"][0]["joints"].index(root)), "Rig")
    copy_animations(src, w, names)
    w.save(path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ual_src = Path.home() / ".cache" / "ual-src"
    parser.add_argument(
        "--ual1",
        type=Path,
        default=ual_src / "x" / "Animation Library[Standard]" / "Godot" / "AnimationLibrary_Godot_Standard.glb",
    )
    parser.add_argument(
        "--ual2",
        type=Path,
        default=ual_src / "y" / "Universal Animation Library 2 [Standard]" / "Unreal-Godot" / "UAL2_Standard.glb",
    )
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache" / "shooter-characters")
    parser.add_argument("--kits", default=",".join(KITS), help="comma-separated kits to build")
    parser.add_argument("--reuse", action="store_true", help="reassemble from the last bake, skipping Blender")
    parser.add_argument("--no-animations", action="store_true")
    parser.add_argument("--animations-only", action="store_true", help="rebuild only the animation sets")
    args = parser.parse_args()
    ual1 = Gltf(args.ual1)
    kits = [] if args.animations_only else args.kits.split(",")
    if kits:
        src = fetch(args.cache)
        install_mpfb(args.cache, src)
        assets = asset_paths(src)
    for name in kits:
        kit = KITS[name]
        work = args.cache / "work" / name
        if not args.reuse:
            work = bake_kit(name, kit, args.cache, args.ual1, assets)
        rules = kit.get("recolour", [])
        tuck = tucked if kit.get("tucked") else lambda loaded: (loaded, [])
        loaded, seat = tuck(load_parts(work))
        parts, painted = recoloured(loaded, rules)
        out_dir = OUT / name
        meshes = {}
        for mesh_name, select in kit["meshes"].items():
            meshes[mesh_name] = parts if select is None else select(parts)
        if kit.get("far_ratio"):
            # Past 15 m a face's shape does not show: no blend shapes there.
            far = recoloured(tuck(load_parts(work, "mesh_far.npz"))[0], rules)[0]
            meshes["BodyFar"] = [{**part, "morph_pos": None, "morph_nrm": None} for part in far]
        write_kit_model(name, ual1, meshes, out_dir / f"{name}.glb")
        scale = skin_texel_scale(parts)
        if scale:
            print(f"{name}: skin is {scale:.3f} m per atlas unit (SKIN_DETAIL_SCALE {scale / 0.05:.1f})")
        write_textures(name, work, out_dir, kit.get("tones"), painted, seat)
    if not args.no_animations:
        build_animations(ual1, UAL1_ANIMATIONS, OUT / "animations" / "ual1.glb")
        build_animations(Gltf(args.ual2), UAL2_ANIMATIONS, OUT / "animations" / "ual2.glb")
        # The directional loops are authored from ual1's forward ones.
        import build_gait_animations

        build_gait_animations.main([])


if __name__ == "__main__":
    main()
