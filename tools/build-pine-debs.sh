#!/bin/bash
# Pine OS update package: pine-desktop_<VERSION>_all.deb, made from distro/config/includes.chroot
# (Pine Settings, Quick Settings, themes, the desktop setup...), and the apt repository it is
# published in. Installed systems get every Pine change with the normal updates
# (Settings > Pine Update), not only people who install a new ISO.
#
#   tools/build-pine-debs.sh            build/debs/pine-desktop_<VERSION>_all.deb
#   tools/build-pine-debs.sh --repo     ...and add it to the apt repository in repo/
#                                       (signed with the key in tools/pine-repo.conf)
# Publish repo/ on the web address set in tools/pine-repo.conf (PINE_REPO_URL); the ISO
# then lists that repository (tools/build.sh).
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/distro/config/includes.chroot"
# VERSION, e.g. "0.8.7 stable": the package version is the number, the name is all of it
FULL=$(head -n 1 "$ROOT/VERSION" | tr -d '\r' | sed 's/^ *//; s/ *$//')
V=${FULL%% *}
PKG="$ROOT/build/pine-desktop"
OUT="$ROOT/build/debs"
# shellcheck source=/dev/null
[ -f "$ROOT/tools/pine-repo.conf" ] && . "$ROOT/tools/pine-repo.conf"

rm -rf "$PKG"
mkdir -p "$PKG/DEBIAN" "$OUT"

# Everything Pine puts on the system, except what only the installer USB stick uses and
# os-release (diverted by the build: postinst updates it instead)
tar -C "$SRC" --exclude='__pycache__' \
    --exclude=./etc/calamares --exclude=./etc/live \
    --exclude=./usr/bin/pine-install --exclude=./usr/bin/pine-live-setup \
    --exclude=./etc/xdg/autostart/pine-live-setup.desktop \
    --exclude=./usr/libexec/pine-installer-session --exclude=./usr/libexec/pine-installer-exit \
    --exclude=./usr/libexec/pine-set-bootorder \
    --exclude=./usr/share/applications/pine-install.desktop \
    --exclude=./usr/lib/systemd/system/pine-installer-mode.service \
    --exclude=./usr/lib/os-release \
    -cf - . | tar -C "$PKG" -xf -
# The Pine update source and its key. tools/build.sh makes these two files for the ISO as well,
# but only after this package is built, and they are not in git: the package must ALWAYS carry them.
# Without them an update would delete them (the older package owns them) and stop every later update.
if [ -n "$PINE_REPO_URL" ] && [ -n "$PINE_REPO_KEY" ]; then
    mkdir -p "$PKG/etc/apt/sources.list.d" "$PKG/usr/share/keyrings"
    printf 'Types: deb\nURIs: %s\nSuites: pine\nComponents: main\nSigned-By: /usr/share/keyrings/pine-archive-keyring.gpg\n' \
        "$PINE_REPO_URL" > "$PKG/etc/apt/sources.list.d/pine.sources"
    gpg --export "$PINE_REPO_KEY" > "$PKG/usr/share/keyrings/pine-archive-keyring.gpg" 2>/dev/null || true
    if [ ! -s "$PKG/usr/share/keyrings/pine-archive-keyring.gpg" ]; then
        echo "error: the public key $PINE_REPO_KEY is not in gpg. Import it: gpg --import keys/pine-os-archive-key-PUBLIC.asc"
        exit 1
    fi
fi
mkdir -p "$PKG/usr/share/pine"
cp "$SRC/usr/lib/os-release" "$PKG/usr/share/pine/os-release"
sed -i -E \
    -e "s/^PRETTY_NAME=.*/PRETTY_NAME=\"Pine OS $FULL\"/" \
    -e "s/^VERSION_ID=.*/VERSION_ID=\"$V\"/" \
    -e "s/^VERSION=.*/VERSION=\"$FULL\"/" \
    "$PKG/usr/share/pine/os-release"

# The Start menu part of hook 9010 (Pine's app names, old apps hidden), for installed systems:
# postinst runs it. Only up to the line that updates the desktop database: the rest of the
# hook (icon themes, Thunar services) has its own steps in postinst.
sed '/^update-desktop-database -q "\$DST"/q' "$ROOT/distro/config/hooks/normal/9010-pine-menu.hook.chroot" \
    > "$PKG/usr/share/pine/menu-hook.sh"

# Pine's patched taskbar and Start menu plugins (hook 9050's patches, built beforehand into
# build/plugins/): installed systems get them through usr/libexec/pine-plugins
if ls "$ROOT"/build/plugins/*.deb >/dev/null 2>&1; then
    mkdir -p "$PKG/usr/share/pine/plugins"
    cp "$ROOT"/build/plugins/*.deb "$PKG/usr/share/pine/plugins/"
elif [ "$1" = "--repo" ]; then
    echo "error: no plugins in build/plugins/: an update without them has the old right-click menus"
    exit 1
else
    echo "note: no plugins in build/plugins/ (fine for the ISO, which builds its own)"
fi

# Permissions: everything readable, Pine's programs runnable
find "$PKG" -type d -exec chmod 755 {} +
find "$PKG" -type f -exec chmod 644 {} +
chmod 755 "$PKG/usr/share/pine/menu-hook.sh"
chmod 755 "$PKG"/usr/bin/pine-* "$PKG"/usr/libexec/pine-* "$PKG"/etc/grub.d/05_pine_safe_graphics 2>/dev/null || true

# Settings files under /etc. Pine Update installs with pkcon, whose apt backend answers every
# "keep your version or take the new one?" question with --force-confold: a conffile that
# differs on disk is never updated. Most of Pine's /etc files are Pine's own defaults (taskbar,
# shortcuts, Start menu, session...), and on systems installed from an older ISO they exist
# already (copied by the ISO build, not by dpkg), so as conffiles they would never change
# again. They are plain package files instead: every update brings Pine's current version.
# Only the files a person (or Pine Settings) really changes stay conffiles, so updates keep
# their choice:
KEEP_CONFFILES="/etc/apt/apt.conf.d/20auto-upgrades"   # Settings > Pine Update: automatic security updates
: > "$PKG/DEBIAN/conffiles"
for f in $KEEP_CONFFILES; do
    [ -f "$PKG$f" ] && echo "$f" >> "$PKG/DEBIAN/conffiles"
done
[ -s "$PKG/DEBIAN/conffiles" ] || rm -f "$PKG/DEBIAN/conffiles"

# What's new in this version (NEWS, NEWS.hu): shipped in the package and in its control fields
# Pine-News / Pine-News-<lang>, so Pine Update can show it before anything is downloaded
news_of() {   # news_of FILE -> the "- " lines of this version's section
    awk -v v="## $V" '$0 == v {on=1; next} /^## / {on=0} on && /^- / {print}' "$1"
}
news_field() {  # news_field NAME FILE -> a multi-line control field (or nothing)
    [ -f "$2" ] || return 0
    n=$(news_of "$2")
    [ -n "$n" ] || return 0
    printf '%s:\n' "$1"
    printf '%s\n' "$n" | sed 's/^/ /'
}
NEWS_FIELDS=$( news_field Pine-News "$ROOT/NEWS"
               for f in "$ROOT"/NEWS.*; do [ -f "$f" ] && news_field "Pine-News-${f##*.}" "$f"; done )
[ -n "$(news_of "$ROOT/NEWS" 2>/dev/null)" ] || echo "note: NEWS has no '## $V' section (Pine Update will show no news)"
for f in "$ROOT"/NEWS "$ROOT"/NEWS.*; do
    [ -f "$f" ] && install -m 644 "$f" "$PKG/usr/share/pine/$(basename "$f")"
done

SIZE=$(du -sk --exclude=DEBIAN "$PKG" | cut -f1)
cat > "$PKG/DEBIAN/control" <<EOF
Package: pine-desktop
Version: $V
Architecture: all
Maintainer: Pine OS project <pine-os@localhost>
Installed-Size: $SIZE
Depends: python3, python3-gi, python3-gi-cairo, libgtk-4-media-gstreamer, gstreamer1.0-plugins-good, gstreamer1.0-libav, gir1.2-gdkpixbuf-2.0, gir1.2-flatpak-1.0, gir1.2-polkit-1.0, lxpolkit, gir1.2-vte-3.91, gir1.2-poppler-0.18, gir1.2-gtk-3.0, gir1.2-gtk-4.0, gir1.2-adw-1, nemo, xfce4-panel, xfce4-notifyd, picom, xinput, x11-utils, mesa-utils,
 file-roller, nemo-fileroller, 7zip, unar, zip, unzip, wmctrl, xdotool, fonts-inter, gettext-base, libglib2.0-bin,
 7zip-rar, unrar, bzip2, xz-utils, zstd, lzip, lz4, lzop, lrzip, brotli, ncompress, cabextract,
 arj, lhasa, unace, unalz, rpm2cpio, binutils, wine, wine64, fonts-wine, wine-binfmt, binfmt-support,
 winetricks, zenity, icoextract-thumbnailer, gamemode, timeshift, gir1.2-lightdm-1, slick-greeter,
 ufw, mokutil, pciutils, usbutils, isenkram-cli
Recommends: nvidia-detect, firmware-sof-signed
Section: x11
Priority: optional
Description: Pine OS desktop: settings, Quick Settings, themes and setup
 Pine Settings, Pine Quick Settings and the notification center, the Pine themes,
 window frames and boot screens, and how the Pine desktop is set up (taskbar, Files,
 Windows programs, archives, updates). Updating this package brings the changes of a
 new Pine OS version to an installed system.
Pine-Version-Name: $FULL
$NEWS_FIELDS
EOF

cat > "$PKG/DEBIAN/postinst" <<'EOF'
#!/bin/sh
# pine-desktop: the same steps the ISO build does for these files (hooks 9000-9300)
set -e
[ "$1" = configure ] || exit 0

# Version number (os-release is diverted from base-files by the build)
if [ -f /usr/share/pine/os-release ]; then
    # (Debian's base-files updates would bring Debian's os-release back otherwise)
    if ! dpkg-divert --list /usr/lib/os-release | grep -q .; then
        dpkg-divert --quiet --local --rename --divert /usr/lib/os-release.debian --add /usr/lib/os-release
    fi
    cp /usr/share/pine/os-release /usr/lib/os-release
    . /usr/lib/os-release
    printf '%s \\n \\l\n\n' "$PRETTY_NAME" > /etc/issue
    printf '%s\n' "$PRETTY_NAME" > /etc/issue.net
fi
# Themes made from Pine's colors (GTK, pop-up notifications), window effects
python3 /usr/lib/pine-settings/theme.py --write-themes /usr/share/themes || true
python3 /usr/lib/pine-settings/theme.py --write-picom /etc/xdg/picom.conf || true
# Pre-compiled Python (the apps start faster; a user can't write /usr/lib, so it never happens by itself)
python3 -m compileall -q /usr/lib/pine-settings /usr/lib/pine-tools /usr/lib/pine-quick /usr/lib/pine-greeter \
    /usr/lib/pine-files /usr/lib/pine-taskmgr /usr/lib/pine-appstore /usr/lib/pine-calculator /usr/lib/pine-notes \
    /usr/lib/pine-imageviewer /usr/lib/pine-mediaplayer /usr/lib/pine-texteditor /usr/lib/pine-terminal /usr/lib/pine-docviewer /usr/lib/pine-bar || true
# Title bar glyphs in the Pine icon themes (the ISO build does this in hook 9010)
for t in /usr/share/icons/Pine /usr/share/icons/Pine-Light; do
    if [ -d "$t/scalable/pine" ]; then
        cp /usr/share/pine/titlebar-glyphs/*.svg "$t/scalable/pine/" 2>/dev/null || true
        gtk-update-icon-cache -q -f "$t" 2>/dev/null || true
    fi
done
# An update may have fixed Pine's sign-in screen: try it again (see pine-greeter-session)
rm -f /var/lib/lightdm/pine-greeter.fails 2>/dev/null || true
# Settings defaults, menus, fonts
glib-compile-schemas /usr/share/glib-2.0/schemas || true
update-desktop-database -q /usr/share/applications 2>/dev/null || true
# Start menu: Pine's names and the old apps that Pine's own replace (Nemo, Ristretto, Parole,
# Timeshift...) hidden: hook 9010 of the ISO build, shipped as a script
[ -x /usr/share/pine/menu-hook.sh ] && /usr/share/pine/menu-hook.sh >/dev/null 2>&1 || true
# The old App Store (Bazaar) stays installed but hidden: Pine's own App Store replaces its menu entry
b=/usr/share/pine/xdg/applications/io.github.kolunmi.Bazaar.desktop
if [ -f "$b" ] && ! grep -q '^NoDisplay=true' "$b"; then
    sed -i 's/^Name=App Store$/Name=Bazaar/; /^\[Desktop Entry\]/a NoDisplay=true' "$b" || true
fi
update-desktop-database -q /usr/local/share/applications 2>/dev/null || true
fc-cache -f >/dev/null 2>&1 || true
# Files is Nemo: leftover calls for Thunar go to Pine's bridge
for f in org.xfce.FileManager org.xfce.Thunar org.xfce.Thunar.FileManager1; do
    s=/usr/share/dbus-1/services/$f.service
    if ! dpkg-divert --list "$s" | grep -q .; then
        dpkg-divert --quiet --local --rename --divert "$s.thunar" --add "$s"
    fi
done
cat > /usr/share/dbus-1/services/org.xfce.FileManager.service <<'SVC'
[D-BUS Service]
Name=org.xfce.FileManager
Exec=/usr/libexec/pine-filemanager-bridge
SVC
systemctl --global mask thunar.service 2>/dev/null || true
# Reset this PC (Settings > System > Recovery) finishes at the next start. The firewall is
# installed on updated systems but stays as it was (only new installs have it on by default).
systemctl enable pine-reset.service 2>/dev/null || true
# Apps that came with Pine OS: Reset this PC keeps them. Systems installed before 0.8.8 have
# no list from the ISO: what is installed now counts as Pine's (nothing is removed by mistake).
mkdir -p /var/lib/pine
# the sign-in screen's copies of people's wallpapers (made at every boot too)
systemd-tmpfiles --create pine-greeter-walls.conf >/dev/null 2>&1 || true
if [ ! -f /usr/share/pine/base-packages ] && [ ! -f /var/lib/pine/base-packages ]; then
    apt-mark showmanual > /var/lib/pine/base-packages 2>/dev/null || true
    flatpak list --system --app --columns=application > /var/lib/pine/base-flatpaks 2>/dev/null || true
fi
# Boot menu settings (hidden menu, restart into Windows)
if [ -f /boot/grub/grub.cfg ] && command -v update-grub >/dev/null 2>&1; then
    update-grub 2>/dev/null || true
fi
# Pine's taskbar and Start menu plugins: apt is still busy now, so a moment later
if [ -d /run/systemd/system ] && /usr/libexec/pine-plugins --needed; then
    systemd-run --collect --quiet --no-block --unit=pine-plugins /usr/libexec/pine-plugins || true
fi
exit 0
EOF
chmod 755 "$PKG/DEBIAN/postinst"

# Five settings files belong to Debian's XFCE packages; Pine replaces them. dpkg-divert puts
# Debian's versions aside (*.debian), so this package may own the paths (and Debian updates
# don't bring the old defaults back). Removing the package gives them back.
TAKEN="/etc/xdg/xfce4/helpers.rc /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-power-manager.xml /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-session.xml /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml"
{
    echo '#!/bin/sh'
    echo 'set -e'
    echo 'if [ "$1" = install ] || [ "$1" = upgrade ]; then'
    echo "    for f in $TAKEN; do"
    echo '        dpkg-divert --package pine-desktop --rename --divert "$f.debian" --add "$f" >/dev/null'
    echo '    done'
    echo 'fi'
} > "$PKG/DEBIAN/preinst"
{
    echo '#!/bin/sh'
    echo 'set -e'
    echo 'if [ "$1" = remove ] || [ "$1" = abort-install ]; then'
    echo "    for f in $TAKEN; do"
    echo '        dpkg-divert --package pine-desktop --rename --remove "$f" >/dev/null || true'
    echo '    done'
    echo 'fi'
} > "$PKG/DEBIAN/postrm"
chmod 755 "$PKG/DEBIAN/preinst" "$PKG/DEBIAN/postrm"

DEB="$OUT/pine-desktop_${V}_all.deb"
dpkg-deb --root-owner-group -Zxz --build "$PKG" "$DEB" >/dev/null
echo "package: $DEB ($(du -h "$DEB" | cut -f1))"

if [ "$1" = "--repo" ]; then
    command -v reprepro >/dev/null || { echo "reprepro is missing: run tools/setup-pine.sh"; exit 1; }
    if [ -z "$PINE_REPO_KEY" ]; then
        echo "Set PINE_REPO_KEY (a GPG key id) in tools/pine-repo.conf first: an unsigned repository"
        echo "would let anyone in between change the packages. Create one with: gpg --quick-gen-key 'Pine OS archive'"
        exit 1
    fi
    mkdir -p "$ROOT/repo/conf"
    cat > "$ROOT/repo/conf/distributions" <<EOF
Origin: Pine OS
Label: Pine OS
Codename: pine
Architectures: amd64
Components: main
Description: Pine OS updates
SignWith: $PINE_REPO_KEY
EOF
    reprepro -b "$ROOT/repo" includedeb pine "$DEB"
    gpg --export "$PINE_REPO_KEY" > "$ROOT/repo/pine-archive-keyring.gpg"
    echo "repository: $ROOT/repo (publish this folder at ${PINE_REPO_URL:-the address in tools/pine-repo.conf})"
fi
