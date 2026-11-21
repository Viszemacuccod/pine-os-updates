#!/bin/bash
# Visual test: the title bar buttons (minimize, maximize, close) of apps with their own
# title bar (GTK header bars, libadwaita, Firefox) next to the Pine window frames.
#   /tmp/t-<app>.png   the right end of each app's title bar, 2x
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
sudo chroot $c sh -c 'cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop /etc/xdg/autostart/pine-welcome.desktop; glib-compile-schemas /usr/share/glib-2.0/schemas; python3 /usr/lib/pine-settings/theme.py --write-picom /etc/xdg/picom.conf; python3 /usr/lib/pine-settings/theme.py --write-gtk4 /etc/skel/.config/gtk-4.0/gtk.css'

bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
Xvfb :7 -screen 0 1600x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo chroot $c sh -c 'userdel -rf pinetest >/dev/null 2>&1; useradd -m -k /etc/skel -s /bin/bash -c "Pine OS" pinetest'
sudo chroot $c su - pinetest -c 'export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest; mkdir -p $XDG_RUNTIME_DIR; xdg-user-dirs-update; dbus-run-session xfce4-session' >/tmp/session.log 2>&1 &
sleep 25
SPID=$(for p in $(pgrep -x xfce4-session); do [ "$(sudo readlink /proc/$p/root)" = "$c" ] && echo $p; done | head -1)
BUS=$(sudo tr '\0' '\n' < /proc/$SPID/environ | grep '^DBUS_SESSION_BUS_ADDRESS=' | cut -d= -f2-)
U() { sudo chroot $c su - pinetest -c "export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest DBUS_SESSION_BUS_ADDRESS='$BUS'; $1"; }

shot() {   # shot NAME COMMAND PROCESS: open the app, picture its title bar's right end, close it
    U "setsid $2 >/dev/null 2>&1 &"
    sleep "${4:-6}"
    local w; w=$($D xdotool getactivewindow 2>/dev/null)
    if [ -z "$w" ]; then echo "$1: no window"; return; fi
    eval "$($D xdotool getwindowgeometry --shell $w)"
    $D import -window root /tmp/t-full.png
    cp /tmp/t-full.png /tmp/t-$1-full.png
    # the frame (xfwm4, above the window) or the app's own header bar (inside it): right 260 px
    convert /tmp/t-full.png -crop 260x110+$((X + WIDTH - 260))+$((Y - 50 < 0 ? 0 : Y - 50)) +repage -filter point -resize 200% /tmp/t-$1.png
    echo "$1: $($D xdotool getwindowname $w) ${WIDTH}x${HEIGHT} at $X,$Y"
    sudo pkill -f "$3" 2>/dev/null; sleep 1
}
shot settings "pine-settings" "pine-settings" 10
shot taskmanager xfce4-taskmanager xfce4-taskmanager
shot fileroller file-roller file-roller
shot atril atril atril
shot ristretto ristretto ristretto
shot pavucontrol pavucontrol pavucontrol
shot screenshooter "xfce4-screenshooter" xfce4-screenshooter
shot mousepad mousepad mousepad
shot firefox firefox-esr firefox-esr 12
cd /tmp && montage -label '%t' t-settings.png t-taskmanager.png t-fileroller.png t-atril.png t-ristretto.png \
    t-pavucontrol.png t-screenshooter.png t-mousepad.png t-firefox.png -tile 3x -geometry +6+6 t-all.png
echo "session log:"; grep -iE 'Traceback|css|theme' /tmp/session.log | grep -v dbus-daemon | sort -u | head -8 | cut -c1-200
