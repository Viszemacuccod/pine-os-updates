#!/bin/bash
# Visual test: the installer's slideshow and last page, without installing anything.
# Calamares runs a test sequence: a 25-second dummy "install" step (slideshow), then the
# last page. Screenshots: /tmp/i-slide1.png, /tmp/i-slide2.png, /tmp/i-finish.png
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot
find config/includes.chroot -type f ! -name '*.png' -exec sed -i 's/\r$//' {} +
sudo rsync -a --chmod=D755,F644 config/includes.chroot/etc/calamares/ $c/etc/calamares/
bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
Xvfb :7 -screen 0 1366x768x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done
sudo chroot $c sh -c 'rm -rf /tmp/caltest && cp -r /etc/calamares /tmp/caltest && ln -s /usr/share/calamares/qml /tmp/caltest/qml
cat > /tmp/caltest/settings.conf <<EOF
---
modules-search: [ local, /usr/lib/calamares/modules ]
instances:
- id: wait
  module: shellprocess
  config: shellprocess-wait.conf
sequence:
- show:
  - welcome
- exec:
  - shellprocess@wait
- show:
  - finishedq
branding: pine
prompt-install: false
EOF
printf -- "---\ndontChroot: true\ntimeout: 60\nscript:\n  - \"sleep 25\"\n" > /tmp/caltest/modules/shellprocess-wait.conf
printf -- "---\nrequirements:\n  check: []\n  required: []\n" > /tmp/caltest/modules/welcome.conf
echo 1 > /run/pine-animations'
sudo chroot $c env DISPLAY=:7 HOME=/root QML_XHR_ALLOW_FILE_READ=1 calamares -d -c /tmp/caltest >/tmp/cal-i.log 2>&1 &
sleep 12
# Welcome page: press Next
DISPLAY=:7 xdotool mousemove 1041 698 click 1; sleep 4
DISPLAY=:7 import -window root /tmp/i-slide1.png
sleep 11
DISPLAY=:7 import -window root /tmp/i-slide2.png
sleep 16
DISPLAY=:7 import -window root /tmp/i-finish.png
echo "QML problems:"; grep -iE 'qml|slideshow|finishedq' /tmp/cal-i.log | grep -iE 'error|warn|fail|not' | sort -u | head -10 | cut -c1-220
bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
