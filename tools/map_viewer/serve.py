#!/usr/bin/env python3
"""Shared map viewer service.

Polls a spool directory for render requests and runs the repo's capture script
for each one. Standard library only.
"""
import json
import os
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = Path("/mnt/disk1/devbox/jedborseth/map-viewer")
REQUESTS = ROOT / "requests"
XAUTHORITY = Path("/tmp/opencode/Xauthority")
XAUTH_SRC = Path("/proc/1620280/root/home/browser/.Xauthority")


def ensure_xauthority():
    XAUTHORITY.parent.mkdir(parents=True, exist_ok=True)
    cookie = None
    if XAUTH_SRC.exists():
        try:
            out = subprocess.check_output(
                ["xauth", "-f", str(XAUTH_SRC), "list"], text=True, stderr=subprocess.DEVNULL
            )
            for line in out.splitlines():
                if ":10" in line:
                    cookie = line.split()[-1]
                    break
        except Exception:
            cookie = None
    if not XAUTHORITY.exists() and XAUTH_SRC.exists():
        try:
            shutil.copyfile(XAUTH_SRC, XAUTHORITY)
        except Exception:
            pass
    if cookie:
        try:
            subprocess.run(
                ["xauth", "-f", str(XAUTHORITY), "add", ":10", ".", cookie],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass
REQUESTS_DONE = ROOT / "requests" / "done"
RESULTS = ROOT / "results"
LOG = ROOT / "log"
GODOT = os.path.expanduser("~/.local/bin/godot")
POLL_SECONDS = 2
TIME_LIMIT = 600


def ensure_dirs():
    for d in (REQUESTS, REQUESTS_DONE, RESULTS, LOG):
        d.mkdir(parents=True, exist_ok=True)


def build_views_string(views):
    items = []
    for view in views or []:
        name = view["name"]
        base = "%s:%s,%s,%s,%s,%s" % (
            name, view["x"], view["y"], view["z"], view["heading"], view["pitch"]
        )
        if view.get("fov") is not None:
            base += ",%s" % view["fov"]
        items.append(base)
    return ";".join(items)


def rust_lib_missing(worktree):
    base = Path(worktree) / "rust" / "target"
    return not (base / "debug" / "libshooter_game.so").exists() and not (
        base / "release" / "libshooter_game.so"
    ).exists()


def imports_missing(worktree):
    """A fresh checkout has no imported assets, and the capture cannot load them."""
    imported = Path(worktree) / "godot" / ".godot" / "imported"
    return not imported.is_dir() or not any(imported.iterdir())


def process_request(req_path):
    req_id = req_path.stem
    data = json.loads(req_path.read_text())
    worktree = data["worktree"]
    scene = data.get("scene", "warehouse")
    requester = data.get("requester", "")
    views = data.get("views", []) or []
    top = bool(data.get("top", False))
    preset = data.get("preset", "high")
    power_on = bool(data.get("power_on", False))
    settle = data.get("settle", 0)
    width = data.get("width", 1600)
    height = data.get("height", 900)

    result_dir = RESULTS / req_id
    result_dir.mkdir(parents=True, exist_ok=True)
    log_path = LOG / ("%s.log" % req_id)

    start = time.time()
    with open(log_path, "w") as lf:
        if rust_lib_missing(worktree):
            lf.write("Rust extension not built; running cargo build...\n")
            lf.flush()
            rust_dir = Path(worktree) / "rust"
            try:
                subprocess.run(
                    ["cargo", "build"],
                    cwd=str(rust_dir),
                    stdout=lf,
                    stderr=subprocess.STDOUT,
                    timeout=TIME_LIMIT,
                )
            except Exception as exc:  # noqa: BLE001
                lf.write("cargo build failed: %s\n" % exc)
        if imports_missing(worktree):
            lf.write("Assets not imported; running godot --import...\n")
            lf.flush()
            # Godot crashes on exit after the first import of a fresh checkout
            # with the Rust extension loaded; the second run on the warm cache
            # completes (.github/scripts/import-assets.sh does the same).
            for attempt in (1, 2):
                try:
                    subprocess.run(
                        [GODOT, "--headless", "--path", "%s/godot" % worktree, "--import"],
                        stdout=lf,
                        stderr=subprocess.STDOUT,
                        timeout=TIME_LIMIT,
                    )
                except Exception as exc:  # noqa: BLE001
                    lf.write("godot --import (run %d) failed: %s\n" % (attempt, exc))
        lf.write("starting capture\n")
        lf.flush()

        env = dict(os.environ)
        env["DISPLAY"] = ":10"
        ensure_xauthority()
        env["XAUTHORITY"] = str(XAUTHORITY)
        env["CAPTURE_MAP"] = scene
        env["CAPTURE_DIR"] = str(result_dir)
        views_str = build_views_string(views)
        if views_str:
            env["CAPTURE_VIEWS"] = views_str
        if top:
            env["CAPTURE_TOP"] = "1"
        env["CAPTURE_PRESET"] = preset
        if power_on:
            env["CAPTURE_ZOMBIES_POWER_ON"] = "1"
        env["CAPTURE_SETTLE"] = str(settle)

        cmd = [
            GODOT,
            "--path",
            "%s/godot" % worktree,
            "--resolution",
            "%dx%d" % (width, height),
            "--audio-driver",
            "Dummy",
            "--script",
            "res://tests/capture_view.gd",
        ]

        rc = None
        timed_out = False
        with open(log_path, "a") as lf2:
            proc = subprocess.Popen(cmd, env=env, stdout=lf2, stderr=subprocess.STDOUT)
            try:
                proc.communicate(timeout=TIME_LIMIT)
                rc = proc.returncode
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                timed_out = True
                rc = -1

    seconds = time.time() - start
    images = sorted(p.name for p in result_dir.glob("*.png"))

    if timed_out:
        ok = False
        error = "timed out after %d seconds" % TIME_LIMIT
    elif rc != 0:
        ok = False
        error = "godot exited with code %d" % rc
    else:
        ok = True
        error = None

    if ok:
        done = {"ok": True, "images": images, "seconds": round(seconds, 2)}
    else:
        done = {"ok": False, "error": error, "log": "log/%s.log" % req_id}
    (result_dir / "done.json").write_text(json.dumps(done))

    # Move request to done.
    try:
        shutil.move(str(req_path), str(REQUESTS_DONE / req_path.name))
    except Exception:
        pass

    update_gallery()


def update_gallery():
    entries = []
    for d in RESULTS.iterdir():
        if not d.is_dir():
            continue
        done_path = d / "done.json"
        if not done_path.exists():
            continue
        try:
            done_data = json.loads(done_path.read_text())
        except Exception:
            continue
        req_data = {}
        for cand in (REQUESTS_DONE / (d.name + ".json"), REQUESTS / (d.name + ".json")):
            if cand.exists():
                try:
                    req_data = json.loads(cand.read_text())
                    break
                except Exception:
                    pass
        entries.append((done_path.stat().st_mtime, d.name, req_data, done_data))

    entries.sort(key=lambda e: e[0], reverse=True)
    entries = entries[:30]

    import html as _html

    parts = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html><head><meta charset="utf-8">')
    parts.append('<meta http-equiv="refresh" content="10">')
    parts.append("<title>Map viewer</title>")
    parts.append("<style>body{font-family:sans-serif;margin:20px;} .card{border:1px solid #ccc;padding:12px;margin:12px 0;border-radius:8px;} img{max-width:48%;margin:4px;}</style>")
    parts.append("</head><body>")
    parts.append("<h1>Map viewer</h1>")
    parts.append("<p>Auto-refreshes every 10 seconds. Last %d results, newest first.</p>" % len(entries))
    for mtime, rid, req, done in entries:
        ts = datetime.fromtimestamp(mtime).isoformat(timespec="seconds")
        requester = _html.escape(str(req.get("requester", "")))
        worktree = _html.escape(str(req.get("worktree", "")))
        status = "ok" if done.get("ok") else "FAILED"
        parts.append('<div class="card">')
        parts.append("<h2>%s &mdash; %s</h2>" % (_html.escape(rid), status))
        parts.append("<p>requester: %s &nbsp; worktree: %s &nbsp; time: %s</p>" % (requester, worktree, ts))
        if done.get("ok"):
            parts.append("<p>seconds: %s</p>" % done.get("seconds"))
            for img in done.get("images", []):
                parts.append('<img src="%s/%s" alt="%s">' % (_html.escape(rid), _html.escape(img), _html.escape(img)))
        else:
            parts.append("<p>error: %s</p>" % _html.escape(str(done.get("error", ""))))
            parts.append("<p>log: %s</p>" % _html.escape(str(done.get("log", ""))))
        parts.append("</div>")
    parts.append("</body></html>")
    (RESULTS / "latest.html").write_text("\n".join(parts))


def main():
    ensure_dirs()
    ensure_xauthority()
    update_gallery()
    while True:
        reqs = sorted(REQUESTS.glob("*.json"), key=lambda p: (p.stat().st_mtime, p.name))
        if reqs:
            process_request(reqs[0])
        else:
            time.sleep(POLL_SECONDS)
            update_gallery()


if __name__ == "__main__":
    main()
