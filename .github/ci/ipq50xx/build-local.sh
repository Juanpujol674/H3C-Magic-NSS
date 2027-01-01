#!/usr/bin/env bash
# Prepared checkout with pinned feeds and extra packages installed.
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
ci=.github/ci/ipq50xx
for group in "${@:-three}"; do
  case "$group" in std|256m|three) ;; *) exit 2;; esac
  if [[ -f .config ]]; then
    mkdir -p bin/config-backups
    cp .config "bin/config-backups/$(date +%Y%m%d-%H%M%S)-$group.config"
  fi
  grep -hv '^CONFIG_KERNEL_BUILD_' "$ci/common.config" "$ci/kmods-extra.config" "$ci/$group.config" > .config
  make defconfig
  make -j8 download
  make -j"${JOBS:-10}" || make -j1 V=s
  python3 "$ci/package-images.py" "$group"
done
