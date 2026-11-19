#!/bin/bash
# Visual test: Pine Settings in the real XFCE session from the build chroot on a virtual screen.
# Usage: harness-settings.sh [page...]   -> /tmp/s-<page>.png for each page (default: all main pages)
# The session keeps running afterwards (for more checks); stop it with tools/harness-stop.sh
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot
pages="${*:-system display sound devices mouse network personal apps accounts time access update}"

find config/includes.chroot config/hooks/normal -type f ! -name '*.png' -exec sed -i 's/\r$//' {} +
sudo rsync -a --chmod=D755,F644 config/includes.chroot/ $c/
sudo chmod 755 $c/usr/bin/pine-* $c/usr/libexec/pine-*
for h in 9010-pine-menu; do sudo cp config/hooks/normal/$h.hook.chroot $c/tmp/$h.sh; sudo chroot $c sh /tmp/$h.sh | tail -1 | cut -c1-300; done
sudo chroot $c sh -c 'cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop'

bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
Xvfb :7 -screen 0 1600x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo chroot $c sh -c 'userdel -rf pinetest >/dev/null 2>&1; useradd -m -k /etc/skel -s /bin/bash -c "Anna Kovacs" -G sudo pinetest'
# Like a real login: the Xsession.d scripts set XDG_DATA_DIRS (Flatpak apps, Pine's own menu entries)
sudo chroot $c su - pinetest -c 'export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest; for f in /etc/X11/Xsession.d/20flatpak /etc/X11/Xsession.d/21pine-xdg; do [ -f $f ] && . $f; done; mkdir -p $XDG_RUNTIME_DIR; xdg-user-dirs-update; dbus-run-session xfce4-session' >/tmp/session.log 2>&1 &
sleep 22

pid=$(pgrep -x xfce4-panel | while read p; do [ "$(sudo readlink /proc/$p/root)" = "$c" ] && echo $p; done | head -1)
bus=$(sudo cat /proc/$pid/environ | tr '\0' '\n' | grep '^DBUS_SESSION_BUS_ADDRESS=')
as_user() { sudo chroot $c su - pinetest -c "export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest $bus; $*"; }

as_user "pine-settings system >/tmp/pine-settings.log 2>&1 &"
sleep 6
for p in $pages; do
    as_user "pine-settings $p"
    sleep 3
    DISPLAY=:7 import -window root /tmp/s-$p.png
done
if [ -n "$EXTRA" ]; then
    # Search
    DISPLAY=:7 xdotool mousemove 410 202 click 1; sleep 0.5
    DISPLAY=:7 xdotool type --delay 80 "wifi"; sleep 2
    DISPLAY=:7 import -window root /tmp/s-search.png
    DISPLAY=:7 xdotool key ctrl+a BackSpace; sleep 1
    # Accent color: blue swatch, then the start menu
    as_user "pine-settings personal"; sleep 3
    DISPLAY=:7 xdotool mousemove 940 206 click 1; sleep 3
    DISPLAY=:7 import -window root /tmp/s-accent.png
    DISPLAY=:7 xdotool key super; sleep 3
    DISPLAY=:7 import -window root /tmp/s-accent-menu.png
    DISPLAY=:7 xdotool key Escape; sleep 1
    as_user "grep -n 'accent' ~/.config/pine/settings.json; grep -c 'rgba(76, 141, 255' ~/.config/gtk-3.0/gtk.css"
    # Restore at sign-in
    as_user "pine-settings --apply; echo apply rc=\$?"
fi
echo "app log:"; sudo cat $c/tmp/pine-settings.log | grep -v '^$' | tail -25 | cut -c1-220
