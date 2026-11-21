#!/bin/bash
# Visual test: Quick Settings and the notification center (position, corners, Ethernet tile)
# in the real XFCE session from the build chroot on a virtual screen.
# The chroot has no NetworkManager, so a stand-in nmcli (removed afterwards) reports a
# connected Ethernet port and answers "device connect / disconnect".
#   /tmp/q-qs.png         Quick Settings, Ethernet connected
#   /tmp/q-qs-off.png     after clicking the Ethernet tile (turned off)
#   /tmp/q-nc.png         the notification center
#   /tmp/q-*-corner.png   close-ups (4x) of the pop-up corners
# Stop afterwards with tools/harness-stop.sh
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot
D="env DISPLAY=:7"
W=1600; H=900

find config/includes.chroot config/hooks/normal -type f ! -name '*.png' ! -name '*.mo' -exec sed -i 's/\r$//' {} +
python3 -B ../tools/i18n.py compile >/dev/null
sudo rsync -a --chmod=D755,F644 config/includes.chroot/ $c/
sudo chmod 755 $c/usr/bin/pine-* $c/usr/libexec/pine-*
sudo cp config/hooks/normal/9010-pine-menu.hook.chroot $c/tmp/menu-hook.sh
sudo chroot $c sh /tmp/menu-hook.sh >/dev/null 2>&1
sudo chroot $c sh -c 'cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop; glib-compile-schemas /usr/share/glib-2.0/schemas; python3 /usr/lib/pine-settings/theme.py --write-picom /etc/xdg/picom.conf'

# stand-in nmcli: one Ethernet port, its state in /tmp/fake-eth
sudo tee $c/usr/local/bin/nmcli >/dev/null <<'EOF'
#!/bin/sh
S=/tmp/fake-eth; [ -f $S ] || echo connected > $S
case "$*" in
  *"radio"*) echo "enabled:enabled" ;;
  *"device disconnect"*) echo disconnected > $S ;;
  *"device connect"*) echo connected > $S ;;
  *"DEVICE,TYPE,STATE,CONNECTION device"*)
      if [ "$(cat $S)" = connected ]; then echo "enp0s3:ethernet:connected:Wired connection 1"
      else echo "enp0s3:ethernet:disconnected:"; fi
      echo "lo:loopback:unmanaged:" ;;
  *) exit 0 ;;
esac
EOF
sudo chmod 755 $c/usr/local/bin/nmcli; sudo rm -f $c/tmp/fake-eth

bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
Xvfb :7 -screen 0 ${W}x${H}x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo chroot $c sh -c 'userdel -rf pinetest >/dev/null 2>&1; useradd -m -k /etc/skel -s /bin/bash -c "Pine OS" pinetest'
sudo chroot $c su - pinetest -c 'export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest; mkdir -p $XDG_RUNTIME_DIR; xdg-user-dirs-update; dbus-run-session xfce4-session' >/tmp/session.log 2>&1 &
sleep 25
SPID=$(for p in $(pgrep -x xfce4-session); do [ "$(sudo readlink /proc/$p/root)" = "$c" ] && echo $p; done | head -1)
BUS=$(sudo tr '\0' '\n' < /proc/$SPID/environ | grep '^DBUS_SESSION_BUS_ADDRESS=' | cut -d= -f2-)
U() { sudo chroot $c su - pinetest -c "export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest DBUS_SESSION_BUS_ADDRESS='$BUS'; $1"; }

# the pop-up's position and size (its window, by class)
geom() { $D xdotool search --onlyvisible --class Pine-quick getwindowgeometry 2>/dev/null | tr '\n' ' '; echo; }
corners() {   # 4x close-ups of the pop-up's top left and bottom right corners
    local g; g=$($D xdotool search --onlyvisible --class Pine-quick getwindowgeometry --shell 2>/dev/null | tr '\n' ' ')
    eval "$g"
    convert "$1.png" -crop 24x24+$((X-4))+$((Y-4)) -filter point -resize 400% "$1-tl-corner.png"
    convert "$1.png" -crop 24x24+$((X+WIDTH-20))+$((Y+HEIGHT-20)) -filter point -resize 400% "$1-br-corner.png"
}

U 'pine-quick qs' >/dev/null 2>&1; sleep 2
$D import -window root /tmp/q-qs.png; echo "qs: $(geom)"; corners /tmp/q-qs
# Ethernet tile: first tile, top left of the grid
eval "$($D xdotool search --onlyvisible --class Pine-quick getwindowgeometry --shell | tr '\n' ' ')"
$D xdotool mousemove $((X + 60)) $((Y + 40)) click 1; sleep 2
$D import -window root /tmp/q-qs-off.png; echo "after click: fake-eth=$(sudo cat $c/tmp/fake-eth)"
$D xdotool key Escape; sleep 1

U 'pine-quick nc' >/dev/null 2>&1; sleep 2
$D import -window root /tmp/q-nc.png; echo "nc: $(geom)"; corners /tmp/q-nc
$D xdotool key Escape; sleep 1

echo "screen ${W}x${H}, taskbar top = $((H - 48))"
echo "session log:"; grep -iE 'pine-quick|Traceback|Error' /tmp/session.log | grep -v dbus-daemon | sort -u | head -10 | cut -c1-200
sudo rm -f $c/usr/local/bin/nmcli $c/tmp/fake-eth
