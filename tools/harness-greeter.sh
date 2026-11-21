#!/bin/bash
# Visual test: the Pine sign-in screen (pine-greeter --preview: made-up people, password
# "pine") on a virtual screen, the way LightDM runs it: alone, no window manager.
#   /tmp/g-1-lock.png       lock screen
#   /tmp/g-2-signin.png     after a click
#   /tmp/g-3-wrong.png      a wrong password
#   /tmp/g-4-power.png      the power menu (bottom right)
#   /tmp/g-5-anna.png       another person chosen (bottom left)
#   /tmp/g-6-welcome.png    the right password
# Stop afterwards with tools/harness-stop.sh
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot
D="env DISPLAY=:7"

find config/includes.chroot -type f ! -name '*.png' ! -name '*.mo' -exec sed -i 's/\r$//' {} +
python3 -B ../tools/i18n.py compile >/dev/null
sudo rsync -a --chmod=D755,F644 config/includes.chroot/ $c/
sudo chmod 755 $c/usr/bin/pine-* $c/usr/libexec/pine-*
[ -e $c/usr/lib/x86_64-linux-gnu/girepository-1.0/LightDM-1.typelib ] || {
    sudo cp /etc/resolv.conf $c/etc/resolv.conf
    sudo chroot $c env DEBIAN_FRONTEND=noninteractive apt-get install -y -q gir1.2-lightdm-1 2>&1 | tail -1; }

bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
Xvfb :7 -screen 0 1600x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo chroot $c env DISPLAY=:7 HOME=/tmp LANG=${GLANG:-en_US.UTF-8} python3 /usr/lib/pine-greeter/greeter.py --preview >/tmp/greeter.log 2>&1 &
sleep 6
$D import -window root /tmp/g-1-lock.png
$D xdotool mousemove 800 450 click 1; sleep 1.2
$D import -window root /tmp/g-2-signin.png
$D xdotool type --delay 60 "wrong"; $D xdotool key Return; sleep 1.5
$D import -window root /tmp/g-3-wrong.png
$D xdotool mousemove 1564 864 click 1; sleep 1
$D import -window root /tmp/g-4-power.png
$D xdotool key Escape; sleep 0.5
$D xdotool mousemove 100 798 click 1; sleep 1          # the second person in the list
$D import -window root /tmp/g-5-anna.png
$D xdotool type --delay 60 "pine"; $D xdotool key Return; sleep 1
$D import -window root /tmp/g-6-welcome.png
sleep 2
echo "greeter log:"; cat /tmp/greeter.log | tail -15
