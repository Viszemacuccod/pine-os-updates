#!/bin/bash
# Visual test: the start menu, in the real XFCE session from the build chroot on a virtual screen.
# Screenshots: /tmp/m-menu.png (as opened), /tmp/m-search.png (typing "te").
# Optional: a list of "x,y" clicks after opening, each screenshot as /tmp/m-click-N.png
# Stop afterwards with tools/harness-stop.sh
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot
which Xvfb import xdotool >/dev/null 2>&1 || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q xvfb imagemagick xdotool >/dev/null 2>&1

# Latest Pine files into the chroot (same steps the build does)
find config/includes.chroot config/hooks/normal -type f ! -name '*.png' -exec sed -i 's/\r$//' {} +
sudo rsync -a --chmod=D755,F644 config/includes.chroot/ $c/
sudo chmod 755 $c/usr/bin/pine-* $c/usr/libexec/pine-*
sudo cp config/hooks/normal/9010-pine-menu.hook.chroot $c/tmp/menu-hook.sh
sudo chroot $c sh /tmp/menu-hook.sh
sudo chroot $c sh -c 'cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop'

bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
Xvfb :7 -screen 0 1600x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done

sudo chroot $c sh -c 'userdel -rf pinetest >/dev/null 2>&1; useradd -m -k /etc/skel -s /bin/bash -c "Pine OS" pinetest'
sudo chroot $c /usr/libexec/pine-hw-setup
sudo chroot $c su - pinetest -c 'export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest; mkdir -p $XDG_RUNTIME_DIR; xdg-user-dirs-update; dbus-run-session xfce4-session' >/tmp/session.log 2>&1 &
sleep 25

open_menu() { DISPLAY=:7 xdotool key super; sleep 3; }
open_menu
DISPLAY=:7 import -window root /tmp/m-menu.png
DISPLAY=:7 xdotool type --delay 120 "te"; sleep 2
DISPLAY=:7 import -window root /tmp/m-search.png
# first Escape clears the search, the second closes the menu
DISPLAY=:7 xdotool key Escape; sleep 0.5; DISPLAY=:7 xdotool key Escape; sleep 1

n=0
for xy in "$@"; do
    n=$((n + 1))
    open_menu
    DISPLAY=:7 xdotool mousemove ${xy%,*} ${xy#*,} click 1; sleep 2
    DISPLAY=:7 import -window root /tmp/m-click-$n.png
    DISPLAY=:7 xdotool key Escape; sleep 1
done
echo "session log errors:"; grep -iE 'whisker|gtk-warning|css' /tmp/session.log | sort -u | head -8 | cut -c1-200
