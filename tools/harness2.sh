#!/bin/bash
# Visual test 2: the Plymouth splash (via its X11 preview renderer) and the installer's Users page.
cd "$(dirname "$0")/../distro"
c=$PWD/chroot
find config -type f ! -name '*.png' -exec sed -i 's/\r$//' {} +
find config/includes.chroot -type d -exec chmod 755 {} +
find config/includes.chroot -type f -exec chmod 644 {} +
sudo rsync -a config/includes.chroot/ $c/
sudo cp -L /etc/resolv.conf $c/etc/resolv.conf

pkill -f 'Xvfb :7' 2>/dev/null; sleep 1
Xvfb :7 -screen 0 1366x768x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix run; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo chroot $c env DEBIAN_FRONTEND=noninteractive apt-get install -y -q --no-install-recommends plymouth plymouth-label plymouth-x11 >/dev/null 2>&1; echo "plymouth install: $?"
sudo chroot $c plymouth-set-default-theme pine; echo "theme: $(sudo chroot $c plymouth-set-default-theme)"

# --- Splash ---
sudo chroot $c env DISPLAY=:7 plymouthd --no-daemon --debug-file=/tmp/ply-debug.log --pid-file=/tmp/ply.pid >/tmp/plyd.log 2>&1 &
sleep 2
sudo chroot $c env DISPLAY=:7 plymouth show-splash
for t in 0.6 1.4 3.5; do sleep 0.8; DISPLAY=:7 import -window root /tmp/p-$t.png; done
sudo chroot $c env DISPLAY=:7 plymouth ask-for-password --prompt="Please enter passphrase for disk pine_crypt" >/dev/null 2>&1 &
sleep 1.5
DISPLAY=:7 xdotool type --delay 80 "secret1"
sleep 1
DISPLAY=:7 import -window root /tmp/p-pass.png
DISPLAY=:7 xdotool key Return
sleep 1
sudo chroot $c plymouth quit
sleep 1
echo "plymouth debug errors:"; sudo grep -iE 'error|fail|could not|parse' $c/tmp/ply-debug.log | head -8
echo "plymouthd output:"; head -5 /tmp/plyd.log

# --- Installer Users page only ---
sudo chroot $c sh -c 'rm -rf /tmp/caltest; cp -r /etc/calamares /tmp/caltest; cat > /tmp/caltest/settings.conf <<EOF
---
modules-search: [ local, /usr/lib/calamares/modules ]
sequence:
- show:
  - users
- exec: []
branding: pine
EOF'
sudo chroot $c env DISPLAY=:7 HOME=/root calamares -c /tmp/caltest >/tmp/cal2.log 2>&1 &
sleep 12
WID=$(DISPLAY=:7 xdotool search --class calamares | tail -1)
DISPLAY=:7 xdotool windowactivate --sync $WID 2>/dev/null; sleep 1
DISPLAY=:7 xdotool type --delay 60 "Anna Kovacs"; sleep 0.5
# password fields: tab past login name and computer name
DISPLAY=:7 xdotool key Tab Tab Tab; DISPLAY=:7 xdotool type --delay 60 "123456"
DISPLAY=:7 xdotool key Tab; DISPLAY=:7 xdotool type --delay 60 "123456"
sleep 2
DISPLAY=:7 import -window root /tmp/p-users.png
sudo pkill -f 'calamares -c /tmp/caltest'
