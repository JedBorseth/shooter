#!/usr/bin/env bash
# Runs the CPU benchmark (godot/tests/cpu_bench.gd): a local server with bots
# in the background and this client in the match, then prints each system's
# CPU time per frame (client) and per tick (server).
#
#   tools/cpu_bench.sh [--map breakwater] [--mode tdm] [--bots 7] [--seconds 20] [--out cpu.json]
#
# Without a display it runs under xvfb-run. Build the extension first
# (cargo build in rust/). The numbers are for the build you run: the dev
# profile (opt-level 1) is slower than the release export.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
args=()
while [[ $# -gt 0 ]]; do
	case "$1" in
	--out) args+=(--out "$(realpath -m "$2")"); shift 2 ;;
	*) args+=("$1"); shift ;;
	esac
done
# Settings, logs, and shader caches start empty and in memory: every run meets
# the same cold caches (a player's first match), and a slow disk cannot hold up
# the engine's log on the main thread.
# CPU_BENCH_DATA names a folder to use, and keep, instead: run twice with it
# for a later match's warm caches.
if [[ -n "${CPU_BENCH_DATA:-}" ]]; then
	mkdir -p "$CPU_BENCH_DATA"
	export XDG_DATA_HOME="$CPU_BENCH_DATA" __GL_SHADER_DISK_CACHE_PATH="$CPU_BENCH_DATA"
elif [[ -d /dev/shm ]]; then
	data="$(mktemp -d /dev/shm/cpu-bench.XXXXXX)"
	trap 'rm -rf "$data"' EXIT
	export XDG_DATA_HOME="$data" __GL_SHADER_DISK_CACHE_PATH="$data"
fi
# Without a sound card Godot's dummy driver mixes 93 ms of sound at once, holding
# the audio lock for 5 to 18 ms, and the frame waits for it (mixer_fence.gd): a
# hitch about nine times a second that no player has. CPU_BENCH_AUDIO names a
# real driver (ALSA, PulseAudio), whose small mixes never hold a frame up.
cmd=(godot --path "$repo/godot" --resolution 1920x1080 --audio-driver "${CPU_BENCH_AUDIO:-Dummy}"
	--script res://tests/cpu_bench.gd -- "${args[@]}")
if [[ -z "${DISPLAY:-}" ]]; then
	cmd=(xvfb-run -a -s "-screen 0 1920x1080x24" "${cmd[@]}")
fi
# A client that crashes cannot stop the server it started, and that server
# would hold this pipe open for the rest of its match, so stop it here.
{
	"${cmd[@]}" 2>&1 || echo "cpu bench: the client exited with $?"
	pkill -f -- "--path $repo/godot/? -- --server --port [0-9]+ --query-port -1" || true
} | grep --line-buffered -v -e '^\s*at: ' -e '^WARNING' -e '^ERROR: .*leaked' -e 'RID'
