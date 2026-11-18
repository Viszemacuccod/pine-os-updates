#!/bin/bash
# Clean, configure and start the ISO build as a background service.
# Works from any checkout: the distro/ folder next to tools/ is used.
set -e
DISTRO="$(cd "$(dirname "$0")/../distro" && pwd)"
cd "$DISTRO"
sudo systemctl stop distro-build 2>/dev/null || true
sudo systemctl reset-failed distro-build 2>/dev/null || true
sudo lb clean >/dev/null 2>&1 || true
lb config >/dev/null 2>&1
grep -hE '^LB_(BOOTAPPEND_LIVE|IMAGE_NAME)=' config/common config/binary || true
sudo systemd-run --unit=distro-build --working-directory="$DISTRO" -p RemainAfterExit=yes \
    bash -o pipefail -c 'lb build 2>&1 | tee build.log'
sleep 15
echo "state: $(systemctl show -p SubState --value distro-build)"
tail -n 3 build.log
