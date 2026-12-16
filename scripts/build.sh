#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../upstream-build"
packages=(dux-gop dux-search dux-calendar dux-files dux-qt-base dux-edit dux-icons dux-greeter dgop danksearch dankcalendar dms-greeter dms dms-git niri niri-git qt6-wayland-client ydotool iio-niri gui-for-clash gui-for-singbox flclash clash-verge-rev vcn droidloom-base droidloom-image droidloom-runtime mesa)
if (( $# )); then packages=("$@"); fi
failed=()
for pkg in "${packages[@]}"; do
  echo "::group::Build $pkg"
  build_flags=()
  case "$pkg" in
    niri|niri-git|qt6-wayland-client|iio-niri) build_flags=(-Q) ;;
  esac
  if ! ./xbps-src "${build_flags[@]}" pkg "$pkg"; then failed+=("$pkg"); fi
  echo "::endgroup::"
done
printf 'Failed packages: %s\n' "${failed[*]}"
test "${#failed[@]}" -eq 0
