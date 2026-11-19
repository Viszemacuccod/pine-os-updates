#!/bin/bash
# Clean, configure and start the ISO build as a background service.
# Works from any checkout: the distro/ folder next to tools/ is used.
set -e
DISTRO="$(cd "$(dirname "$0")/../distro" && pwd)"
cd "$DISTRO"
sudo systemctl stop distro-build 2>/dev/null || true
sudo systemctl reset-failed distro-build 2>/dev/null || true
sudo lb clean >/dev/null 2>&1 || true

# Version number from the VERSION file into the system name and the installer
V=$(tr -d ' \r\n' < ../VERSION)
sed -i -E \
    -e "s/^PRETTY_NAME=.*/PRETTY_NAME=\"Pine OS $V\"/" \
    -e "s/^VERSION_ID=.*/VERSION_ID=\"$V\"/" \
    -e "s/^VERSION=.*/VERSION=\"$V (beta)\"/" \
    config/includes.chroot/usr/lib/os-release
sed -i -E \
    -e "s/^( +(short)?[vV]ersion: +).*/\1$V/" \
    -e "s/^( +(short)?[vV]ersionedName: +).*/\1Pine OS $V/" \
    config/includes.chroot/etc/calamares/branding/pine/branding.desc
# The version under the logo in the USB boot menu (live-build's own @VERSION@ would be
# Debian's version number)
sed -i -E "s|(id=\"pine-version\"[^>]*>)[^<]*(</text>)|\1$V\2|" config/bootloaders/splash.svg

lb config >/dev/null 2>&1
grep -hE '^LB_(BOOTAPPEND_LIVE|IMAGE_NAME)=' config/common config/binary || true
sudo systemd-run --unit=distro-build --working-directory="$DISTRO" -p RemainAfterExit=yes \
    bash -o pipefail -c 'lb build 2>&1 | tee build.log'
sleep 15
echo "state: $(systemctl show -p SubState --value distro-build)"
tail -n 3 build.log
