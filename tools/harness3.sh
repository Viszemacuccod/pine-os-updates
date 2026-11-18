#!/bin/bash
# Visual test 3: the installer's Users page with a short password typed in.
cd "$(dirname "$0")/../distro"
c=$PWD/chroot
echo "last run log:"; tail -n 5 /tmp/cal2.log 2>/dev/null | cut -c1-200
pkill -f 'Xvfb :7' 2>/dev/null; sleep 1
Xvfb :7 -screen 0 1366x768x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo chroot $c sh -c 'cp /etc/calamares/settings.conf /root/settings.conf.real; printf -- "---\nmodules-search: [ local, /usr/lib/calamares/modules ]\nsequence:\n- show:\n  - users\n- exec: []\nbranding: pine\n" > /etc/calamares/settings.conf'
sudo chroot $c env DISPLAY=:7 HOME=/root calamares >/tmp/cal2.log 2>&1 &
sleep 15
DISPLAY=:7 import -window root /tmp/p-users0.png
WID=$(DISPLAY=:7 xdotool search --class calamares | tail -1); echo "window: $WID"
DISPLAY=:7 xdotool windowfocus --sync $WID 2>/dev/null; sleep 1
DISPLAY=:7 xdotool type --delay 60 "Anna Kovacs"; sleep 0.5
sleep 1; DISPLAY=:7 xdotool key --delay 300 Tab Tab Tab; sleep 1; DISPLAY=:7 xdotool type --delay 150 "123456"; sleep 1
DISPLAY=:7 xdotool key Tab; sleep 1; DISPLAY=:7 xdotool type --delay 150 "123456"
sleep 2
DISPLAY=:7 import -window root /tmp/p-users.png
echo "log:"; grep -iE 'error|warn|users' /tmp/cal2.log | tail -n 6 | cut -c1-200

sudo chroot $c cp /root/settings.conf.real /etc/calamares/settings.conf; echo restored: $(sudo grep -c pinecleanup $c/etc/calamares/settings.conf)
