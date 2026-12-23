#!/usr/bin/env bash
# Bakes lightmaps for maps (default: every map with a LightmapGI):
#   1. godot/tools/bake_map_meshes.gd turns each map's visible CSG into meshes
#      with lightmap UVs and hides the CSG, which keeps its collision.
#   2. The editor plugin in godot/addons/lightmap_baker opens each scene,
#      presses the editor's own Bake Lightmaps button, and saves.
# Needs the extension built (cargo build in rust/) and a GPU; without a display
# it runs under xvfb-run (macOS always has one).
#
#   tools/bake_lightmaps.sh [res://scenes/breakwater.tscn ...]
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
scenes=("$@")
if [[ ${#scenes[@]} -eq 0 ]]; then
	scenes=(res://scenes/main.tscn res://scenes/breakwater.tscn res://scenes/saffron.tscn)
fi
cd "$repo/godot"
import_all() {
	if [[ "$(uname)" == Darwin ]]; then
		# With a window, so textures compress on the GPU: headless takes 20 minutes.
		godot --editor --path . --import >/dev/null 2>&1
	else
		godot --headless --path . --import >/dev/null 2>&1
	fi
}
# Import first: the next step opens and saves each scene, and a part of it
# whose import is out of date would not load and so would be saved away.
import_all
godot --headless --path . --script res://tools/bake_map_meshes.gd -- "${scenes[@]}" 2>&1 |
	grep -E "bake_map_meshes|SCRIPT ERROR"
import_all
cmd=(godot --editor --path .)
if [[ -z "${DISPLAY:-}" && "$(uname)" != Darwin ]]; then
	cmd=(xvfb-run -a -s "-screen 0 1600x900x24" "${cmd[@]}")
fi
list="$(IFS=,; echo "${scenes[*]}")"
# The editor rewrites project.godot in its own verbose format, and re-saves
# the bus layout with new ids; keep ours.
keep=(project.godot default_bus_layout.tres)
for file in "${keep[@]}"; do
	cp "$file" "$repo/.bake-keep-$(basename "$file")"
done
exr_of() { local file="${1#res://}"; echo "${file%.tscn}.exr"; }
bake() {
	# Out of video memory the baker carries on for minutes and ends black: stop
	# at once. BAKE_LOG keeps the editor's whole output.
	BAKE_LIGHTMAPS="$list" "${cmd[@]}" 2>&1 | tee "${BAKE_LOG:-/dev/null}" |
		awk '/lightmap baker|[Cc]ommand ?[Bb]uffer|GPU (Timeout|Hang|Error)/ { print; fflush() }
			/VkResult error -2/ { print "out of video memory: close what else uses the GPU, or lower the LightmapGI texel_scale"; exit }' || true
}
bake
# macOS drops a few of the bake's GPU jobs, each a dark square in the atlas, at
# random: bake BAKES times (4 there, since two can lose the same one) and keep
# the brightest of them.
bakes="${BAKES:-$([[ "$(uname)" == Darwin ]] && echo 4 || echo 1)}"
if ((bakes > 1)); then
	kept="$(mktemp -d)"
	for ((i = 2; i <= bakes; i++)); do
		for scene in "${scenes[@]}"; do
			cp "$(exr_of "$scene")" "$kept/$(basename "$scene" .tscn)-$i.exr"
		done
		bake
	done
	for scene in "${scenes[@]}"; do
		uv run -q --with OpenEXR --with numpy python "$repo/tools/merge_lightmaps.py" \
			"$(exr_of "$scene")" "$kept/$(basename "$scene" .tscn)"-*.exr
	done
	rm -r "$kept"
	import_all
fi
for file in "${keep[@]}"; do
	mv "$repo/.bake-keep-$(basename "$file")" "$file"
done
grep -q "light_data" "${scenes[@]/#res:\/\//}" || { echo "bake failed" >&2; exit 1; }
# The baker can report success and still write a black lightmap (it lost the
# GPU partway, to another process rendering at the same time), or one that is
# black on the map's main surfaces, which only shows in shade (#240).
check="$(godot --headless --path . --script res://tools/check_lightmap.gd -- "${scenes[@]}" 2>&1)" ||
	{ grep "check_lightmap" <<<"$check"; echo "bake failed: a lightmap came out black (all over, or on the map's main surfaces); bake again with the GPU otherwise idle" >&2; exit 1; }
grep "check_lightmap" <<<"$check"
# Record which generated mesh each map was baked with (city.hash),
# so CI can tell a stale lightmap (tools/test_breakwater_layout.py, test_saffron_layout.py).
for scene in "${scenes[@]}"; do
	name="$(basename "$scene" .tscn)"
	if [[ -f "assets/maps/$name/city.hash" ]]; then
		cp "assets/maps/$name/city.hash" "scenes/$name.bake.hash"
	fi
done
