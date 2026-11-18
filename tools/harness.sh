#!/bin/bash
# Visual test: run the real XFCE session and Calamares from the build chroot on a virtual screen.
cd "$(dirname "$0")/../distro"
c=$PWD/chroot
which Xvfb import xdotool >/dev/null 2>&1 || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -q xvfb imagemagick xdotool >/dev/null 2>&1
echo "tools: $(which Xvfb import xdotool | tr '\n' ' ')"

# Latest Pine files into the chroot (same fixes the build applies)
sudo rsync -a config/includes.chroot/ $c/
sudo chroot $c sh -c 'chmod 755 /usr/bin/pine-install /usr/bin/pine-live-setup /usr/libexec/pine-hw-setup; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop; cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; gtk-update-icon-cache -q -f /usr/share/icons/hicolor; fc-cache -f >/dev/null 2>&1'

pkill -f 'Xvfb :7' 2>/dev/null; sleep 1
Xvfb :7 -screen 0 1366x768x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done

sudo chroot $c sh -c 'id pinetest >/dev/null 2>&1 && userdel -r pinetest >/dev/null 2>&1; useradd -m -k /etc/skel -s /bin/bash pinetest'
# Battery check as on a VM (no battery here either)
sudo chroot $c /usr/libexec/pine-hw-setup
sudo chroot $c su - pinetest -c 'export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest; mkdir -p $XDG_RUNTIME_DIR; xdg-user-dirs-update; dbus-run-session xfce4-session' >/tmp/session.log 2>&1 &
sleep 25
DISPLAY=:7 import -window root /tmp/h-desktop.png
# Panel close-up (bottom 48px)
convert /tmp/h-desktop.png -crop 1366x60+0+708 +repage /tmp/h-panel.png

# Start menu (Super key)
DISPLAY=:7 xdotool key super; sleep 3
DISPLAY=:7 import -window root /tmp/h-menu.png
DISPLAY=:7 xdotool key Escape; sleep 1

# Installer, as the live launcher starts it (root, same display)
sudo chroot $c env DISPLAY=:7 HOME=/root calamares >/tmp/cal.log 2>&1 &
sleep 20
DISPLAY=:7 import -window root /tmp/h-cal1.png
echo "calamares log tail:"; tail -n 8 /tmp/cal.log | cut -c1-220
