#!/bin/bash
# Visual test: the Start menu's one power button and the power menu (pine-power), in the
# real XFCE session from the build chroot on a virtual screen. A stand-in boot menu entry
# for Windows (removed afterwards) shows the "Restart into Windows" button.
#   /tmp/p-start.png   the Start menu
#   /tmp/p-menu.png    the power menu after clicking the power button (an app open: note)
#   /tmp/p-light.png   the power menu in light mode
#   /tmp/p-after.png   after Esc (the menu is gone)
# Stop afterwards with tools/harness-stop.sh
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot
D="env DISPLAY=:7"

find config/includes.chroot config/hooks/normal -type f ! -name '*.png' ! -name '*.mo' -exec sed -i 's/\r$//' {} +
python3 -B ../tools/i18n.py compile >/dev/null
sudo rsync -a --chmod=D755,F644 config/includes.chroot/ $c/
sudo chmod 755 $c/usr/bin/pine-* $c/usr/libexec/pine-*
sudo cp config/hooks/normal/9010-pine-menu.hook.chroot $c/tmp/menu-hook.sh
sudo chroot $c sh /tmp/menu-hook.sh >/dev/null 2>&1
sudo chroot $c sh -c 'cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop /etc/xdg/autostart/pine-welcome.desktop; glib-compile-schemas /usr/share/glib-2.0/schemas; python3 /usr/lib/pine-settings/theme.py --write-picom /etc/xdg/picom.conf'
FAKE_GRUB=0
if [ ! -e $c/boot/grub/grub.cfg ]; then
    sudo mkdir -p $c/boot/grub
    echo "menuentry 'Windows Boot Manager (on /dev/sda1)' --class windows --class os \$menuentry_id_option 'osprober' {" | sudo tee $c/boot/grub/grub.cfg >/dev/null
    FAKE_GRUB=1
fi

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

U 'setsid mousepad >/dev/null 2>&1 &'; sleep 4
$D xdotool key super; sleep 3
$D import -window root /tmp/p-start.png
# the power button: the only command button, bottom right of the Start menu (600 px wide,
# right above the taskbar on this 1600x900 screen)
$D xdotool mousemove 568 824 click 1; sleep 4
$D import -window root /tmp/p-menu.png
echo "power menu window: $($D xdotool search --onlyvisible --class pine-power getwindowgeometry 2>/dev/null | tr '\n' ' ')"
$D xdotool key Escape; sleep 1.5
$D import -window root /tmp/p-after.png
echo "after Esc, power menu windows: $($D xdotool search --onlyvisible --class pine-power 2>/dev/null | wc -l)"

# light mode
U 'python3 -c "import sys; sys.path.insert(0, \"/usr/lib/pine-settings\"); import json, os; p=os.path.expanduser(\"~/.config/pine\"); os.makedirs(p, exist_ok=True); json.dump({\"mode\": \"light\", \"accent\": \"#3ccf7d\"}, open(p + \"/settings.json\", \"w\"))"'
U 'setsid pine-power >/dev/null 2>&1 &'; sleep 4
$D import -window root /tmp/p-light.png
$D xdotool key Escape; sleep 1

echo "session log:"; grep -iE 'pine-power|power.py|Traceback|Error' /tmp/session.log | grep -v dbus-daemon | sort -u | head -10 | cut -c1-220
[ $FAKE_GRUB = 1 ] && sudo rm -f $c/boot/grub/grub.cfg
