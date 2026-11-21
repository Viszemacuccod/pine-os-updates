#!/bin/bash
# Test: what the computer's power button (XF86PowerOff) opens, for each xfce4-power-manager
# setting of "When I press the power button" (power-button-action: 3 ask, 0 do nothing).
#   /tmp/k-<action>.png   the screen right after the key
# Stop afterwards with tools/harness-stop.sh
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot
D="env DISPLAY=:7"

find config/includes.chroot config/hooks/normal -type f ! -name '*.png' ! -name '*.mo' -exec sed -i 's/\r$//' {} +
sudo rsync -a --chmod=D755,F644 config/includes.chroot/ $c/
sudo chmod 755 $c/usr/bin/pine-* $c/usr/libexec/pine-*
sudo cp config/hooks/normal/9010-pine-menu.hook.chroot $c/tmp/menu-hook.sh
sudo chroot $c sh /tmp/menu-hook.sh >/dev/null 2>&1
sudo chroot $c sh -c 'cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop /etc/xdg/autostart/pine-welcome.desktop; glib-compile-schemas /usr/share/glib-2.0/schemas'

bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
Xvfb :7 -screen 0 1600x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo chroot $c sh -c 'userdel -rf pinetest >/dev/null 2>&1; useradd -m -k /etc/skel -s /bin/bash -c "Pine Tester" pinetest'
sudo chroot $c su - pinetest -c 'export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest; mkdir -p $XDG_RUNTIME_DIR; xdg-user-dirs-update; dbus-run-session xfce4-session' >/tmp/session.log 2>&1 &
sleep 25
SPID=$(for p in $(pgrep -x xfce4-session); do [ "$(sudo readlink /proc/$p/root)" = "$c" ] && echo $p; done | head -1)
BUS=$(sudo tr '\0' '\n' < /proc/$SPID/environ | grep '^DBUS_SESSION_BUS_ADDRESS=' | cut -d= -f2-)
U() { sudo chroot $c su - pinetest -c "export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest DBUS_SESSION_BUS_ADDRESS='$BUS'; $1"; }

echo "xfpm running: $(pgrep -xc xfce4-power-man)  shortcut: $(U 'xfconf-query -c xfce4-keyboard-shortcuts -p /commands/default/XF86PowerOff' 2>&1)"
for a in "$@"; do
    [ "$a" = default ] || U "xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/power-button-action -n -t uint -s $a"
    sleep 1
    $D xdotool key XF86PowerOff; sleep 3
    $D import -window root /tmp/k-$a.png
    echo "action $a: power menu windows=$($D xdotool search --onlyvisible --class pine-power 2>/dev/null | wc -l)" \
         "xfce logout dialog=$($D xdotool search --onlyvisible --class xfce4-session 2>/dev/null | wc -l)"
    $D xdotool key Escape; sleep 1.5
done
grep -iE 'power|grab|shortcut' /tmp/session.log | grep -v dbus-daemon | sort -u | head -8 | cut -c1-200
