#!/bin/bash
# Visual test: the App Store (Bazaar, Flatpak) in the real XFCE session from the build chroot.
#   harness-appstore.sh   -> /tmp/a-store.png (dark, Pine green), /tmp/a-menu.png (start menu search),
#                            /tmp/a-light.png (light mode, blue accent)
# Needs internet (the 9200 hook installs Bazaar from Flathub if it isn't there yet).
# Stop it with tools/harness-stop.sh
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot

find config/includes.chroot config/hooks/normal -type f ! -name '*.png' -exec sed -i 's/\r$//' {} +
rsvg-convert -w 1600 -h 300 ../branding/appstore-banner.svg -o config/includes.chroot/etc/bazaar/pine-banner.png
bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
sudo rsync -a --chmod=D755,F644 config/includes.chroot/ $c/
sudo chmod 755 $c/usr/bin/pine-* $c/usr/libexec/pine-*

# Flatpak's sandbox (bwrap) needs user namespaces, which a chrooted process may not create.
# So the session runs in its own mount namespace where the chroot is the real root (pivot_root).
mountpoint -q $c || sudo mount --bind $c $c
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo cp /etc/resolv.conf $c/etc/resolv.conf
sudo mkdir -p $c/.oldroot
rooted() {   # rooted <command...>: run a command with the chroot as the real root
    sudo unshare -m --propagation private sh -c 'cd "$0" && pivot_root . .oldroot && umount -l /.oldroot && exec chroot / "$@"' "$c" "$@"
}

for h in 9010-pine-menu 9200-pine-appstore; do
    sudo cp config/hooks/normal/$h.hook.chroot $c/tmp/$h.sh
    sudo chroot $c sh /tmp/$h.sh 2>&1 | grep -E 'pine-|rror' | tail -4 | cut -c1-200
done
sudo chroot $c sh -c 'cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop'

Xvfb :7 -screen 0 1600x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
# The system D-Bus of the chroot (Flatpak's system helper, polkit, accounts)
rooted sh -c 'mkdir -p /run/dbus; rm -f /run/dbus/pid; dbus-daemon --system --fork' </dev/null
sudo chroot $c sh -c 'userdel -rf pinetest >/dev/null 2>&1; useradd -m -k /etc/skel -s /bin/bash -c "Anna Kovacs" -G sudo pinetest'
# Like a real login: the Xsession.d scripts set XDG_DATA_DIRS (Flatpak folders, then Pine's own first)
# (PINE_HARNESS=1 lets harness-stop.sh find these processes)
ENVS='export PINE_HARNESS=1 DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest XDG_CURRENT_DESKTOP=XFCE; . /etc/X11/Xsession.d/20flatpak; . /etc/X11/Xsession.d/21pine-xdg'
rooted su - pinetest -c "$ENVS; mkdir -p \$XDG_RUNTIME_DIR; chmod 700 \$XDG_RUNTIME_DIR; xdg-user-dirs-update; dbus-run-session xfce4-session" >/tmp/session.log 2>&1 &
sleep 22

pid=$(pgrep -x xfce4-panel | while read p; do sudo grep -qz '^PINE_HARNESS=1' /proc/$p/environ && echo $p; done | head -1)
bus=$(sudo cat /proc/$pid/environ | tr '\0' '\n' | grep '^DBUS_SESSION_BUS_ADDRESS=')
as_user() { rooted su - pinetest -c "$ENVS; export $bus; $*"; }

echo "XDG_DATA_DIRS: $(as_user 'echo $XDG_DATA_DIRS')"
as_user "ls -la ~/.config/gtk-4.0/ | tail -1"
as_user "flatpak run --no-documents-portal --env=GSK_RENDERER=cairo io.github.kolunmi.Bazaar >/tmp/bazaar.log 2>&1 &"
sleep 35
DISPLAY=:7 import -window root /tmp/a-store.png

# Start menu: search for "app"
DISPLAY=:7 xdotool key super; sleep 2
DISPLAY=:7 xdotool type --delay 90 "app store"; sleep 2
DISPLAY=:7 import -window root /tmp/a-menu.png
DISPLAY=:7 xdotool key Escape; sleep 1

# Light mode with a blue accent, then the store again
as_user "cd /usr/lib/pine-settings && python3 -c 'import theme; theme.apply(\"light\", \"#4c8dff\", False)'"
sleep 4
DISPLAY=:7 import -window root /tmp/a-light-live.png
as_user "pkill -x bazaar; pkill -x bazaar-daemon; sleep 2; flatpak run --no-documents-portal --env=GSK_RENDERER=cairo io.github.kolunmi.Bazaar >>/tmp/bazaar.log 2>&1 &"
sleep 25
DISPLAY=:7 import -window root /tmp/a-light.png
as_user "cd /usr/lib/pine-settings && python3 -c 'import theme; theme.apply(\"dark\", \"#3ccf7d\", False)'"
echo "bazaar log:"; sudo grep -v '^$' $c/tmp/bazaar.log | tail -30 | cut -c1-220
