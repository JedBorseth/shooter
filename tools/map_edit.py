#!/usr/bin/env python3
"""Work on Breakwater in the open editor: rebuild it, look at it, dress it.

Several people (or agents) can share one editor (`just agent-editor`): each
command takes its turn.

    python3 tools/map_edit.py rebuild
        Builds the mesh in Blender, writes a draft scene (no checks, no bake),
        and reloads both in the editor. About 15 s.
    python3 tools/map_edit.py look OUT.jpg street:-8,0,28,90,0 crater:-1,0,24,180,-15
        Pictures of the open scene from feet positions, name:x,y,z,heading,pitch[,fov],
        tiled two across into OUT.jpg. Heading 0 is north (-Z), 90 east (+X).
    python3 tools/map_edit.py run FILE.gd
        Runs a GDScript body in the editor, with `Dress` = res://tools/dress.gd.
        End it with `return` something.

The editor's light is the scene's own sun and sky without the lightmap or the
grade: for the game's look use godot/tests/capture_view.gd.
"""

from __future__ import annotations

import base64
import contextlib
import fcntl
import hashlib
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCENE = "res://scenes/breakwater.tscn"
PORT = int(os.environ.get("GODOT_MCP_PORT", "6505"))


@contextlib.contextmanager
def turn(name="editor"):
    """One command at a time per checkout."""
    path = Path(tempfile.gettempdir()) / f"map-edit-{os.getuid()}-{PORT}-{name}.lock"
    with path.open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def ask(method: str, timeout=180, **params):
    """One request to the editor's plugin, started again first if it is gone."""
    try:
        return request(method, timeout, **params)
    except (ConnectionError, TimeoutError) as error:
        print(f"the editor is gone ({error}): starting it again", file=sys.stderr)
    with turn("start"):
        for _ in range(3):
            subprocess.run([str(REPO / "tools/agent_editor.sh"), "start"], cwd=REPO, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            for _ in range(40):
                time.sleep(1.0)
                with contextlib.suppress(OSError):
                    request("execute_gdscript", 30, code=f'EditorInterface.open_scene_from_path("{SCENE}")\nreturn "open"')
                    time.sleep(2.0)
                    return request(method, timeout, **params)
    raise SystemExit("the editor does not start: see its log")


def request(method: str, timeout=180, **params):
    with socket.create_connection(("127.0.0.1", PORT), timeout=10) as sock:
        sock.settimeout(timeout)
        sock.sendall((json.dumps({"id": 1, "method": method, "params": params}) + "\n").encode())
        data = b""
        while True:
            chunk = sock.recv(1 << 20)
            if not chunk:
                raise ConnectionError("it closed the connection")
            data += chunk
            while b"\n" in data:
                line, data = data.split(b"\n", 1)
                message = json.loads(line)
                if message.get("id") == 1:
                    if "error" in message:
                        raise SystemExit(f"editor: {message['error']}")
                    return message.get("result")


LOG = Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state")) / f"shooter/editor-{PORT}.log"


def errors_since(start: int) -> str:
    """The editor's errors since `start` in its log, each with where it happened."""
    lines = LOG.read_bytes()[start:].decode(errors="replace").splitlines() if LOG.exists() else []
    return "\n".join(f"{line.strip()} {lines[i + 1].strip() if i + 1 < len(lines) else ''}"
                     for i, line in enumerate(lines) if line.startswith(("SCRIPT ERROR", "ERROR", "WARNING", "USER")))


def run(body: str):
    return ask("execute_gdscript", code='var Dress := ResourceLoader.load("res://tools/dress.gd", "", ResourceLoader.CACHE_MODE_IGNORE)\n' + body)


def sources() -> str:
    """A hash of everything a rebuild reads."""
    digest = hashlib.sha256()
    for path in sorted([*(REPO / "tools").glob("*.py"), *(REPO / "tools/harbour").glob("*.py"),
                        *(REPO / "godot/materials/harbour").glob("*.tres"), *(REPO / "godot/scenes/breakwater").glob("*.tscn")]):
        digest.update(path.name.encode() + path.read_bytes())
    return digest.hexdigest()


def rebuild(asked: float):
    """`asked` is when this rebuild was asked for: one that began later, while
    this one waited its turn, has read the same sources or newer."""
    built = Path(tempfile.gettempdir()) / f"map-edit-{os.getuid()}-{PORT}-built"
    now = sources()
    if built.exists() and (built.read_text() == now or built.stat().st_mtime > asked):
        print("up to date: someone else's rebuild already has your changes")
        return
    steps = (["blender", "-b", "--python-exit-code", "1", "--python", "tools/build_breakwater_city.py"],
             [sys.executable, "tools/build_breakwater.py", "--draft"],
             [sys.executable, "tools/bake_rain_cover.py"])
    # Drafts have no lightmap, so the import need not unwrap for one (a minute's
    # work); build_breakwater.py without --draft asks for it again.
    settings = REPO / "godot/assets/maps/breakwater/city.gltf.import"
    settings.write_text(settings.read_text().replace("meshes/light_baking=2", "meshes/light_baking=1"))
    began = time.time()
    for step in steps:
        done = subprocess.run(step, cwd=REPO, capture_output=True, text=True)
        if done.returncode:
            raise SystemExit((done.stdout + done.stderr)[-4000:])
        lines = [x for x in done.stdout.splitlines() if x.startswith(("[breakwater] total", "wrote"))]
        print("\n".join(lines))
    made = time.time()
    # Only now does it need the editor: others look at the last build meanwhile.
    with turn():
        waited = time.time()
        city = REPO / "godot/assets/maps/breakwater/city.gltf"
        imported = REPO / "godot/.godot/imported"

        def stale() -> bool:
            scenes = list(imported.glob("city.gltf-*.scn"))
            return not scenes or max(x.stat().st_mtime for x in scenes) < city.stat().st_mtime

        def scanning() -> bool:
            return (run("return EditorInterface.get_resource_filesystem().is_scanning()") or {}).get("result") not in (False, "false")

        # The scene is closed first: importing the mesh under an open scene that
        # instances it crashed the editor every few rebuilds.
        run("while EditorInterface.get_edited_scene_root() != null and EditorInterface.close_scene() == OK:\n\tpass\n"
            'EditorInterface.get_resource_filesystem().scan()\nreturn "scan"')
        for i in range(240):
            time.sleep(0.5)
            if scanning():
                continue
            if not stale():
                break
            if i % 20 == 10:  # the scan did not see it (one was running already)
                run('EditorInterface.get_resource_filesystem().reimport_files(PackedStringArray(["res://assets/maps/breakwater/city.gltf"]))\n'
                    'return "import"')
        else:
            raise SystemExit("the editor did not import city.gltf")
        print(run(f'EditorInterface.open_scene_from_path("{SCENE}")\n'
                  'return str(EditorInterface.get_edited_scene_root())'))
    built.write_text(now)
    os.utime(built, (began, began))
    print(f"built {made - began:.0f} s, waited {waited - made:.0f} s for the editor, loaded {time.time() - waited:.0f} s")


def look(out: str, views: list[str]):
    from PIL import Image, ImageDraw

    shots = []
    for view in views:
        name, _, numbers = view.partition(":")
        x, y, z, heading, pitch, *fov = (float(v) for v in numbers.split(","))
        reply = ask("render_view", x=x, y=y, z=z, heading=heading, pitch=pitch, width=1280, height=720,
                    fov=fov[0] if fov else 65.0)
        shot = Image.open(io.BytesIO(base64.b64decode(reply["image_base64"]))).convert("RGB")
        ImageDraw.Draw(shot).text((12, 10), f"{name}  {numbers}", fill=(255, 255, 0))
        shots.append(shot)
    across = 1 if len(shots) == 1 else 2
    rows = -(-len(shots) // across)
    width = 1280 if across == 1 else 960
    height = width * 9 // 16
    sheet = Image.new("RGB", (width * across, height * rows))
    for i, shot in enumerate(shots):
        sheet.paste(shot.resize((width, height)), (i % across * width, i // across * height))
    sheet.save(out, quality=90)
    print(out)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("rebuild", "look", "run"):
        raise SystemExit(__doc__)
    if sys.argv[1] == "rebuild":
        asked = time.time()
        with turn("build"):
            rebuild(asked)
        return
    with turn():
        if sys.argv[1] == "look":
            look(sys.argv[2], sys.argv[3:])
        else:
            start = LOG.stat().st_size if LOG.exists() else 0
            print(json.dumps(run(Path(sys.argv[2]).read_text()), indent=1))
            print(errors_since(start), file=sys.stderr)


if __name__ == "__main__":
    main()
