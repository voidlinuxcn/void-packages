#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../upstream-build"
packages=(dux-gop dux-search dux-calendar dux-files dux-qt-base dux-edit dux-icons dux-greeter dgop danksearch dankcalendar dms-greeter dms)
if (( $# )); then packages=("$@"); fi
failed=()
for pkg in "${packages[@]}"; do
  echo "::group::Build $pkg"
  if ! ./xbps-src pkg "$pkg"; then failed+=("$pkg"); fi
  echo "::endgroup::"
done
printf 'Failed packages: %s\n' "${failed[*]}"
test "${#failed[@]}" -eq 0
