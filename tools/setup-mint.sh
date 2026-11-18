#!/bin/bash
# One-time setup on Linux Mint 22 / Ubuntu 24.04 to build Pine OS (Debian 13 based).
# Ubuntu's own live-build is an old fork that can't build Debian trixie,
# so Debian's live-build, debootstrap and archive keyring are installed from deb.debian.org.
set -e
DEB=https://deb.debian.org/debian/pool/main
TMP=$(mktemp -d)
cd "$TMP"
wget -q --show-progress \
    "$DEB/l/live-build/live-build_20250505+deb13u1_all.deb" \
    "$DEB/d/debootstrap/debootstrap_1.0.141_all.deb" \
    "$DEB/d/debian-archive-keyring/debian-archive-keyring_2025.1_all.deb"
sudo apt-get update
sudo apt-get install -y ./*.deb xorriso mtools dosfstools squashfs-tools cpio \
    git qemu-system-x86 ovmf qemu-utils
rm -rf "$TMP"
lb --version
echo "Kész. Build: tools/build.sh   |   Teszt VM-ben: tools/run-vm.sh"
