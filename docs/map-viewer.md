# Shared map viewer

A small local service that renders a map with the game's real lighting so any
agent can see map work without starting its own editor.

## Root

`/mnt/disk1/devbox/jedborseth/map-viewer/` with `bin/`, `requests/`,
`requests/done/`, `results/`, `log/`.

## Request format

Drop a JSON file into `requests/<id>.json` (write `<id>.json.tmp` then rename):

```json
{"worktree": "/abs/path/to/a/checkout", "scene": "warehouse", "requester": "neon-fire-pass",
 "views": [{"name": "start", "x": 20, "y": 0, "z": 30, "heading": 0, "pitch": -5, "fov": 70}],
 "top": false, "preset": "high", "power_on": false, "settle": 0, "width": 1600, "height": 900}
```

`scene` is a net map key (warehouse, breakwater, arena) or a res:// scene path.
`views` may be empty for automatic viewpoints. Every field except `worktree` is
optional.

## Client

```
python3 /mnt/disk1/devbox/jedborseth/map-viewer/bin/request.py \
  --worktree <checkout> --scene warehouse --view start:20,0,30,0,-5[,fov] \
  [--view ...] [--top] [--preset high] [--power-on] [--requester NAME] [--wait]
```

With `--wait`, blocks until done and prints the image paths (or the error).

## Results

Renders write `results/<id>/*.png` and `views.json`, then `results/<id>/done.json`
(`{"ok": true, "images": [...], "seconds": ..}` or
`{"ok": false, "error": "...", "log": "log/<id>.log"}`). Time limit 10 minutes
per request. One request at a time, oldest first; processed requests move to
`requests/done/`.

## Gallery

`results/latest.html` auto-refreshes every 10 seconds and shows the last 30
results newest first, with requester, worktree, time, and images.

## Limits

- Requires a display (DISPLAY=:10) and the Godot binary.
- If the worktree's Rust extension is missing, cargo build runs first; if its assets were never imported (a fresh checkout), `godot --headless --import` runs first. Both count against the time limit, so the first render of a new checkout is slow.
- Service runs one request at a time.
