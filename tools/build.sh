#!/bin/bash
# Clean, configure and start the ISO build as a background service.
# Works from any checkout: the distro/ folder next to tools/ is used.
set -e
DISTRO="$(cd "$(dirname "$0")/../distro" && pwd)"
cd "$DISTRO"
sudo systemctl stop distro-build 2>/dev/null || true
sudo systemctl reset-failed distro-build 2>/dev/null || true
sudo lb clean >/dev/null 2>&1 || true

# Version from the VERSION file, e.g. "0.8.7 stable": the number (0.8.7: package version,
# update checks) and the whole name everyone sees (system name, installer, boot menu)
FULL=$(head -n 1 ../VERSION | tr -d '\r' | sed 's/^ *//; s/ *$//')
V=${FULL%% *}
sed -i -E \
    -e "s/^PRETTY_NAME=.*/PRETTY_NAME=\"Pine OS $FULL\"/" \
    -e "s/^VERSION_ID=.*/VERSION_ID=\"$V\"/" \
    -e "s/^VERSION=.*/VERSION=\"$FULL\"/" \
    config/includes.chroot/usr/lib/os-release
sed -i -E \
    -e "s/^( +(short)?[vV]ersion: +).*/\1$FULL/" \
    -e "s/^( +(short)?[vV]ersionedName: +).*/\1Pine OS $FULL/" \
    config/includes.chroot/etc/calamares/branding/pine/branding.desc
# The version under the logo in the USB boot menu (live-build's own @VERSION@ would be
# Debian's version number)
sed -i -E "s|(id=\"pine-version\"[^>]*>)[^<]*(</text>)|\1$FULL\2|" config/bootloaders/splash.svg

# Translations of Pine's own apps (po/*.po -> usr/share/locale/*/LC_MESSAGES/pine.mo)
python3 -B ../tools/i18n.py compile

# Pine's update package goes on the ISO too, so dpkg knows Pine's files from the first day
# and Pine Update can bring newer ones (tools/build-pine-debs.sh)
bash ../tools/build-pine-debs.sh
mkdir -p config/packages.chroot
rm -f config/packages.chroot/pine-desktop_*.deb
cp "../build/debs/pine-desktop_${V}_all.deb" config/packages.chroot/
# The Pine update repository, once it has an address and a signing key (tools/pine-repo.conf)
PINE_REPO_URL="" PINE_REPO_KEY=""
# shellcheck source=/dev/null
. ../tools/pine-repo.conf
SRC_FILE=config/includes.chroot/etc/apt/sources.list.d/pine.sources
KEY_FILE=config/includes.chroot/usr/share/keyrings/pine-archive-keyring.gpg
if [ -n "$PINE_REPO_URL" ] && [ -n "$PINE_REPO_KEY" ]; then
    mkdir -p "$(dirname "$SRC_FILE")" "$(dirname "$KEY_FILE")"
    gpg --export "$PINE_REPO_KEY" > "$KEY_FILE"
    printf 'Types: deb\nURIs: %s\nSuites: pine\nComponents: main\nSigned-By: /usr/share/keyrings/pine-archive-keyring.gpg\n' \
        "$PINE_REPO_URL" > "$SRC_FILE"
    echo "Pine repository: $PINE_REPO_URL"
else
    rm -f "$SRC_FILE" "$KEY_FILE"
    echo "Pine repository: not set (tools/pine-repo.conf); updates of Pine itself come with a new ISO"
fi

lb config >/dev/null 2>&1
grep -hE '^LB_(BOOTAPPEND_LIVE|IMAGE_NAME)=' config/common config/binary || true
sudo systemd-run --unit=distro-build --working-directory="$DISTRO" -p RemainAfterExit=yes \
    bash -o pipefail -c 'lb build 2>&1 | tee build.log'
sleep 15
echo "state: $(systemctl show -p SubState --value distro-build)"
tail -n 3 build.log
