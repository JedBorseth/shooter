# Sourced, not run: use_running_desktop points DISPLAY and XAUTHORITY at a
# desktop this user already runs (for example an xrdp session's Xorg), if there
# is one, so a tool gets the machine's GPU from a shell with no display. It
# returns 1, changing nothing, when there is none.
#
#   . tools/running_desktop.sh
#   use_running_desktop <directory to keep the X cookie in>
# shellcheck shell=bash
use_running_desktop() {
	local state=$1 xorg display auth
	xorg="$(pgrep -u "$(id -u)" -x Xorg | head -n 1 || true)"
	[[ -n "$xorg" ]] || return 1
	display="$(tr '\0' ' ' <"/proc/$xorg/cmdline" | grep -oE ' :[0-9]+' | head -n 1 | tr -d ' ')"
	[[ -n "$display" ]] || return 1
	mkdir -p "$state"
	auth="$state/Xauthority"
	: >"$auth"
	chmod 600 "$auth"
	if [[ -r "/proc/$xorg/cwd/.Xauthority" ]]; then
		# Any-host entries, so the cookie works whatever this shell's hostname.
		xauth -f "/proc/$xorg/cwd/.Xauthority" nlist | sed 's/^..../ffff/' | xauth -f "$auth" nmerge -
	fi
	local socket="/tmp/.X11-unix/X${display#:}"
	if [[ ! -e "$socket" ]]; then
		mkdir -p /tmp/.X11-unix
		ln -sfn "/proc/$xorg/root$socket" "$socket"
	fi
	export DISPLAY="$display" XAUTHORITY="$auth"
}
