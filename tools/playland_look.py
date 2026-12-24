#!/usr/bin/env python3
"""Build Playland and take pictures of it in the game's own light, in one go.

    python3 tools/playland_look.py OUT.jpg gate:-36,0,-6,100,2 roof:0,20,30,0,-35,70
    python3 tools/playland_look.py --props OUT.jpg teddy bumper_car_red
    python3 tools/playland_look.py --keep OUT.jpg gate:-36,0,-6,100,2

Views are name:x,y,z,heading,pitch[,fov] from the feet; heading 0 looks north (-z), 90 east (+x). The
pictures are tiled two across into OUT.jpg. --props photographs library props beside a 1.8 m post
instead; --plain builds only the plan in plain shapes; --keep takes pictures without building or importing again. People working at once take turns:
each call waits for the one before it, and takes about a minute, so ask for up to eight views together.
"""

from __future__ import annotations

import fcntl
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
LOCK = Path(tempfile.gettempdir()) / f"playland-look-{os.getuid()}.lock"
WITH = ["--with", "numpy", "--with", "shapely", "--with", "mapbox-earcut", "--with", "matplotlib"]


def run(cmd, seconds, env=None):
    done = subprocess.run(cmd, cwd=REPO, env={**os.environ, **(env or {})}, text=True, capture_output=True, timeout=seconds)
    return done.returncode, done.stdout + done.stderr


def told(text, words):
    for line in text.splitlines():
        if any(w in line for w in words):
            print(line)


def display():
    """An X display of our own (Mesa's EGL: NVIDIA's crashes Xvfb), unless $DISPLAY is set."""
    if os.environ.get("DISPLAY"):
        return None, os.environ["DISPLAY"]
    n = next(k for k in range(120, 200) if not Path(f"/tmp/.X{k}-lock").exists())
    server = subprocess.Popen(["Xvfb", f":{n}", "-screen", "0", "1280x720x24", "-nolisten", "tcp"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL, env={**os.environ, "__EGL_VENDOR_LIBRARY_FILENAMES": "/usr/share/glvnd/egl_vendor.d/50_mesa.json"})
    time.sleep(1)
    return server, f":{n}"


def main() -> int:
    args = sys.argv[1:]
    flags = {a for a in args if a.startswith("--")}
    args = [a for a in args if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__)
        return 2
    out, wanted = Path(args[0]).resolve(), args[1:]
    guard = ["devbox-run", "--"] if shutil.which("devbox-run") else []
    with LOCK.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        failed = 0
        if "--keep" not in flags:
            if "--props" not in flags:
                failed, text = run(["uv", "run", "-q", *WITH, "tools/build_playland.py", *(["plain"] if "--plain" in flags else [])], 120)
                print(text.strip()[-6000:])
            _, text = run([*guard, "godot", "--headless", "--editor", "--path", "godot", "--import"], 900)
            told(text, ("SCRIPT ERROR", "Parse Error", "Failed", "No loader"))
        folder = Path(tempfile.mkdtemp(prefix="playland-look-"))
        server, screen = display()
        env = {"DISPLAY": screen}
        if "--props" in flags:
            env |= {"CAPTURE_DIR": str(folder), "OUT": str(folder), "PROPS": ",".join(wanted)}
            script = "capture_props"
        else:
            env |= {"CAPTURE_MAP": "res://scenes/playland.tscn", "CAPTURE_DIR": str(folder), "CAPTURE_VIEWS": ";".join(wanted), "CAPTURE_SETTLE": "0.5"}
            script = "capture_view"
        try:
            _, text = run(["godot", "--path", "godot", "--resolution", "1280x720", "--audio-driver", "Dummy", "--script", f"res://tests/{script}.gd"], 240, env)
        finally:
            if server:
                server.terminate()
        told(text, ("SCRIPT ERROR", "Parse Error", "Set CAPTURE"))
    tile = """import sys
from pathlib import Path
from PIL import Image, ImageDraw
files = sorted(Path(sys.argv[1]).glob("*.png")) + sorted(Path(sys.argv[1]).glob("*.jpg"))
across = 1 if len(files) == 1 else 2
size = (1280, 720) if across == 1 else (900, 506)
sheet = Image.new("RGB", (size[0] * across, size[1] * -(-len(files) // across)))
for i, f in enumerate(files):
    im = Image.open(f).convert("RGB")
    im.thumbnail(size)
    ImageDraw.Draw(im).text((8, 8), f.stem, fill="red")
    sheet.paste(im, (size[0] * (i % across), size[1] * (i // across)))
sheet.save(sys.argv[2], quality=88)
print("wrote", sys.argv[2], len(files), "pictures")"""
    code, text = run(["uv", "run", "-q", "--with", "pillow", "python", "-c", tile, str(folder), str(out)], 60)
    print(text.strip())
    shutil.rmtree(folder)
    return failed or code


if __name__ == "__main__":
    sys.exit(main())
