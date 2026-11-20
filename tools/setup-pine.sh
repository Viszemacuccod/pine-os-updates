#!/bin/bash
# One-time setup on Pine OS / Debian 13 (trixie) to build and test Pine OS.
# (On Linux Mint / Ubuntu use tools/setup-mint.sh: their live-build is too old.)
#   git                     version history (commits)
#   live-build ...          building the ISO (tools/build.sh)
#   qemu, ovmf              starting the ISO in a virtual machine (tools/run-vm.sh)
#   xvfb, imagemagick, ...  the visual tests (tools/harness*.sh)
#   devscripts, reprepro    Pine's own update packages and their apt repository
#                           (tools/build-pine-debs.sh)
set -e
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
    git live-build debootstrap debian-archive-keyring xorriso mtools dosfstools squashfs-tools cpio rsync \
    qemu-system-x86 ovmf qemu-utils \
    xvfb imagemagick xdotool \
    devscripts reprepro gettext
git --version
lb --version
echo "Ready. Build: tools/build.sh   |   Test in a VM: tools/run-vm.sh   |   Update packages: tools/build-pine-debs.sh"
