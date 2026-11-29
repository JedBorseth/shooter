#!/usr/bin/env python3
"""Client CLI for the shared map viewer."""
import argparse
import json
import os
import sys
import time
import uuid
from pathlib import Path

ROOT = Path("/mnt/disk1/devbox/jedborseth/map-viewer")
REQUESTS = ROOT / "requests"


def parse_view_spec(spec):
    parts = spec.split(":", 1)
    if len(parts) != 2:
        raise ValueError("view must be name:x,y,z,heading,pitch[,fov]")
    name = parts[0].strip()
    fields = parts[1].split(",")
    if len(fields) not in (5, 6):
        raise ValueError("view needs 5 or 6 numeric fields")
    vals = [float(f.strip()) for f in fields]
    view = {
        "name": name,
        "x": vals[0],
        "y": vals[1],
        "z": vals[2],
        "heading": vals[3],
        "pitch": vals[4],
    }
    if len(vals) == 6:
        view["fov"] = vals[5]
    return view


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--worktree", required=True)
    parser.add_argument("--scene", default="warehouse")
    parser.add_argument("--view", action="append", default=[])
    parser.add_argument("--top", action="store_true")
    parser.add_argument("--preset", default="high")
    parser.add_argument("--power-on", action="store_true")
    parser.add_argument("--requester", default="")
    parser.add_argument("--wait", action="store_true")
    parser.add_argument("--width", type=int, default=1600)
    parser.add_argument("--height", type=int, default=900)
    parser.add_argument("--settle", type=float, default=0)
    args = parser.parse_args(argv)

    views = [parse_view_spec(v) for v in args.view]

    req = {
        "worktree": os.path.abspath(args.worktree),
        "scene": args.scene,
        "requester": args.requester or os.environ.get("USER", ""),
        "views": views,
        "top": args.top,
        "preset": args.preset,
        "power_on": args.power_on,
        "settle": args.settle,
        "width": args.width,
        "height": args.height,
    }

    REQUESTS.mkdir(parents=True, exist_ok=True)
    req_id = uuid.uuid4().hex
    tmp = REQUESTS / ("%s.json.tmp" % req_id)
    final = REQUESTS / ("%s.json" % req_id)
    tmp.write_text(json.dumps(req))
    os.replace(tmp, final)

    print(req_id)

    if args.wait:
        result_dir = ROOT / "results" / req_id
        done_path = result_dir / "done.json"
        deadline = time.time() + 660
        while time.time() < deadline:
            if done_path.exists():
                done = json.loads(done_path.read_text())
                if done.get("ok"):
                    for img in done.get("images", []):
                        print(str(result_dir / img))
                else:
                    print("ERROR: %s" % done.get("error"))
                    print("LOG: %s" % (ROOT / done.get("log", "")))
                return 0 if done.get("ok") else 1
            time.sleep(2)
        print("ERROR: timed out waiting for result")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
