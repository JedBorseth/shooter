#!/usr/bin/env bash
# Imports new or changed assets, as `just import` does.
#
# Godot compresses textures on the GPU when it has a display, and on every CPU core
# when it runs headless. One baked lightmap (scenes/breakwater.exr) is about 15
# CPU-minutes headless and under one with the GPU. So this imports with a display when
# there is one, or on a desktop this user already runs, and only otherwise headless. A Godot window opens for as long as the import takes.
#
# GPU and CPU compression differ slightly (docs/performance.md). CI has no GPU, so
# the builds it exports are always the CPU's.
#
#   tools/import_assets.sh
#   IMPORT_GPU=0 tools/import_assets.sh   # headless, exactly as CI imports
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
godot="${GODOT:-godot}"
# shellcheck source=tools/running_desktop.sh
. "$repo/tools/running_desktop.sh"

# Another program can hold the card's memory; the compressor needs a little.
enough_video_memory() {
	local free
	command -v nvidia-smi >/dev/null || return 0
	free="$(nvidia-smi --query-gpu=memory.free --format=csv,noheader,nounits 2>/dev/null | head -n 1)"
	[[ "$free" =~ ^[0-9]+$ ]] || return 0
	((free >= 1024))
}

# The editor plugin opens its port during an import too. Port 0 is any free one, so
# this never takes the port agents reach a real editor on (docs/editor-mcp.md).
export GODOT_MCP_PORT=0

if [[ "${IMPORT_GPU:-1}" != 0 ]] && enough_video_memory &&
	{ [[ "$(uname)" == Darwin || -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]] ||
		use_running_desktop "${XDG_STATE_HOME:-$HOME/.local/state}/shooter"; }; then
	# Godot 4.7.2 can crash on exit after a checkout's first import, with the import
	# done; the headless run below then finds nothing left to do and decides.
	"$godot" --path "$repo/godot" --audio-driver Dummy --import && exit 0
	echo "The import with a display did not exit cleanly; finishing headless." >&2
fi
exec "$godot" --headless --editor --path "$repo/godot" --import
