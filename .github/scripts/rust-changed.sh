#!/usr/bin/env bash
# Prints true when this run must build and test the Rust code on every platform,
# false when it is a pull request that changes nothing the Rust code, or the way
# it is built and exported, is made from. Those inputs were already tested on every
# platform when they landed on main, and each push to main tests them again.
#
# Needs HEAD^1, the base branch's tip under the merge commit a pull request's run
# checks out (actions/checkout with fetch-depth: 2). Prints true whenever it cannot
# tell. List a new input here: a file outside rust/ that Rust reads with
# include_str! must match.
set -uo pipefail

if [[ "${GITHUB_EVENT_NAME:-}" != pull_request ]]; then
  echo true
elif ! files=$(git diff --name-only --no-renames HEAD^1 HEAD) || [[ -z $files ]]; then
  echo true
elif grep -qE '^(rust/|\.github/|\.cargo/|godot/data/|godot/export_presets\.cfg$|godot/shooter\.gdextension$|godot/project\.godot$)' <<<"$files"; then
  echo true
else
  echo false
fi
