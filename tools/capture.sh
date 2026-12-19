#!/usr/bin/env bash
# DEVLOG-216: the ONE way to render a verification frame.
#
# Forward+ / Vulkan (the project's rendering method, project.godot), hidden:
# no window on the desktop, no input taken from the user. 1600x900, the
# day/night clock frozen (L2_TIME_SCALE=0) at L2_TIME=13.00 h unless the
# caller pins another hour, the 720-tick settle of L2_SCREENSHOT.
#
#   tools/capture.sh <name> [VAR=VALUE ...]
#   tools/capture.sh upper_street L2_SPAWN=7482,17753,-4402.4 L2_VIEW_YAW=49152 L2_ZOOM=0.5
#
# The frames land in tmp/captures/<name>/shot1.png (+ shot2.png), the engine
# log in tmp/captures/<name>.log. Prints the script/shader error counts, the
# Vulkan device and the game hour; exits 1 when any error count is non-zero
# or the run did not use Forward+.
#
# NEVER add --rendering-driver opengl3: that is the retired Compatibility
# path (Docs/baseline/compatibility_20261120). The frames of the two
# renderers are different pictures of the same scene.
set -u
cd "$(dirname "$0")/.." || exit 1
name="${1:?usage: tools/capture.sh <name> [VAR=VALUE ...]}"
shift
command -v gamescope >/dev/null || { echo "capture.sh: gamescope is not installed" >&2; exit 2; }
out="$PWD/tmp/captures/$name"
mkdir -p "$out"
# shellcheck disable=SC2086
gamescope --backend headless -W 1600 -H 900 -r 30 -- \
	env L2_TIME_SCALE=0 L2_TIME=13 "$@" \
	L2_SCREENSHOT="$out" godot --path . > "$out.log" 2>&1
se=$(grep -c 'SCRIPT ERROR' "$out.log")
pe=$(grep -c 'Parse Error' "$out.log")
sh=$(grep -c -i -E 'shader error|shader.*compilation failed|shader.*failed to compile' "$out.log")
# The engine names the path on one line: "Vulkan 1.4.363 - Forward+ - Using
# Device #0: ..." or "OpenGL API 4.6 ... - Compatibility - Using Device: ...".
method=$(grep -m1 -E ' - (Forward\+|Mobile|Compatibility) - Using Device' "$out.log" | grep -o -E ' - (Forward\+|Mobile|Compatibility) - ')
device=$(grep -m1 -o 'Using Device #\?[0-9]*: [^(]*([^)]*)' "$out.log")
hour=$(grep -m1 -o 'game time [0-9.]* h[^,]*' "$out.log")
built=$(grep -m1 -o 'world built in [0-9.]* s' "$out.log")
echo "$name files=$(ls "$out" | tr '\n' ' ') script_err=$se parse_err=$pe shader_err=$sh |$method $device | $hour | $built"
if [ "$se" != 0 ] || [ "$pe" != 0 ] || [ "$sh" != 0 ]; then exit 1; fi
case "$method" in *"Forward+"*) exit 0 ;; *) echo "capture.sh: WARNING: not the Forward+/Vulkan path ($method)" >&2; exit 3 ;; esac
