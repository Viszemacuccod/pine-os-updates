#!/bin/bash
# Visual test: Alt+Tab (pine-switcher) and the desktop selection box, in the real XFCE session
# from the build chroot on a virtual screen. Stop afterwards with tools/harness-stop.sh
#   /tmp/s-desktop.png   the desktop with two windows open
#   /tmp/s-alttab.png    Alt held after Alt+Tab
#   /tmp/s-rubber.png    dragging a selection box on the desktop (compositor on)
#   /tmp/s-rubber-game.png   the same with the compositor off (Game mode)
#   /tmp/s-alttab-game.png   Alt+Tab in Game mode
#   /tmp/s-thumbs.txt    what the switcher's picture code says about each window
TOOLS="$(cd "$(dirname "$0")" && pwd)"
cd "$TOOLS/../distro"
c=$PWD/chroot
X="env DISPLAY=:7"

# Latest Pine files into the chroot (same steps the build does)
find config/includes.chroot config/hooks/normal -type f ! -name '*.png' ! -name '*.mo' -exec sed -i 's/\r$//' {} +
sudo rsync -a --chmod=D755,F644 config/includes.chroot/ $c/
sudo chmod 755 $c/usr/bin/pine-* $c/usr/libexec/pine-*
sudo cp config/hooks/normal/9010-pine-menu.hook.chroot $c/tmp/menu-hook.sh
sudo chroot $c sh /tmp/menu-hook.sh >/dev/null 2>&1
sudo chroot $c sh -c 'cp /etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml /etc/xdg/xfce4/panel/default.xml; rm -f /etc/xdg/autostart/calamares-desktop-icon.desktop; glib-compile-schemas /usr/share/glib-2.0/schemas'
for p in wmctrl xdotool; do   # (on the ISO through the package lists)
    [ -x $c/usr/bin/$p ] && continue
    sudo cp /etc/resolv.conf $c/etc/resolv.conf 2>/dev/null
    sudo chroot $c env DEBIAN_FRONTEND=noninteractive apt-get install -y -q $p 2>&1 | tail -1
done

bash "$TOOLS/harness-stop.sh" >/dev/null 2>&1
Xvfb :7 -screen 0 1600x900x24 -nolisten tcp >/tmp/xvfb.log 2>&1 &
sleep 2
for m in proc sys dev dev/pts tmp/.X11-unix; do sudo mkdir -p $c/$m; mountpoint -q $c/$m || sudo mount --bind /$m $c/$m; done

sudo chroot $c sh -c 'userdel -rf pinetest >/dev/null 2>&1; useradd -m -k /etc/skel -s /bin/bash -c "Pine OS" pinetest'
sudo chroot $c /usr/libexec/pine-hw-setup
U="sudo chroot $c su - pinetest -c"
$U 'export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest; mkdir -p $XDG_RUNTIME_DIR; xdg-user-dirs-update; dbus-run-session xfce4-session' >/tmp/session.log 2>&1 &
sleep 25
# the session's D-Bus (xfconf), so commands below run like programs inside the session
SPID=$(for p in $(pgrep -x xfce4-session); do [ "$(sudo readlink /proc/$p/root)" = "$c" ] && echo $p; done | head -1)
BUS=$(sudo tr '\0' '\n' < /proc/$SPID/environ | grep '^DBUS_SESSION_BUS_ADDRESS=' | cut -d= -f2-)
U() { sudo chroot $c su - pinetest -c "export DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest DBUS_SESSION_BUS_ADDRESS='$BUS'; $1"; }
U="U"
# two windows to switch between
$U 'DISPLAY=:7 setsid mousepad >/dev/null 2>&1 &'
sleep 3
$U 'DISPLAY=:7 setsid xfce4-terminal >/dev/null 2>&1 &'
sleep 4
$X import -window root /tmp/s-desktop.png

thumbs() {
    $U "DISPLAY=:7 python3 - <<'EOF'
import sys; sys.path.insert(0, '/usr/lib/pine-tools')
import gi; gi.require_version('Gtk', '3.0'); gi.require_version('GdkX11', '3.0')
from gi.repository import Gtk, Gdk, GdkX11
import x11, switcher
for w in x11.app_windows():
    pic = switcher.thumbnail(w, x11.minimized(w))
    print(hex(w), x11.title(w)[:40], 'minimized' if x11.minimized(w) else '', 'PICTURE %dx%d' % (pic.get_width(), pic.get_height()) if pic else 'NO PICTURE')
print('game mode:', switcher.game.active())
EOF" 2>&1
}
state() {   # what Game mode pauses
    echo "  picom=$(pgrep -xc picom) nemo-desktop=$(pgrep -xc nemo-desktop) disk-check=$(pgrep -fc /usr/libexec/pine-disk-check)" \
         "previews=$(sudo cat $c/home/pinetest/.config/xfce4/panel/docklike-*.rc 2>/dev/null | grep -o 'showPreviews=.*' | tr '\n' ' ')" \
         "dnd=$($U 'DISPLAY=:7 xfconf-query -c xfce4-notifyd -p /do-not-disturb' 2>/dev/null)" \
         "restore-file=$(sudo test -e $c/home/pinetest/.config/pine/game-mode-restore.json && echo yes || echo no)"
}
echo "--- before game mode" >>/tmp/s-thumbs.txt; state >>/tmp/s-thumbs.txt
echo "--- compositor on" >/tmp/s-thumbs.txt; thumbs >>/tmp/s-thumbs.txt

alttab() {
    $X xdotool keydown alt key Tab; sleep 1.5
    $X import -window root "$1"
    $X xdotool keyup alt; sleep 1
}
alttab /tmp/s-alttab.png

# selection box on an empty part of the desktop (left half; the windows open in the middle)
rubber() {
    $X xdotool mousemove 60 420 mousedown 1; sleep 0.3
    $X xdotool mousemove 200 560; sleep 0.3; $X xdotool mousemove 330 690; sleep 0.8
    $X import -window root "$1"
    $X xdotool mouseup 1; sleep 0.5
}
$X xdotool key super+d; sleep 2               # show the desktop
rubber /tmp/s-rubber.png
$X xdotool key super+d; sleep 2

# Game mode, the way Quick Settings turns it on
game() {   # Game mode on/off, the way Quick Settings does it (its helpers keep running: no pipes)
    $U "DISPLAY=:7 XDG_RUNTIME_DIR=/tmp/rt-pinetest python3 -c 'import sys; sys.path.insert(0, \"/usr/lib/pine-quick\"); import system as S; S.set_game_mode($1)'" >/dev/null 2>&1 </dev/null
}
game True
sleep 3
echo "--- game mode" >>/tmp/s-thumbs.txt; state >>/tmp/s-thumbs.txt; thumbs >>/tmp/s-thumbs.txt
alttab /tmp/s-alttab-game.png
$X xdotool key super+d; sleep 2
rubber /tmp/s-rubber-game.png
$X xdotool key super+d; sleep 1
game False
sleep 4
echo "--- game mode off again" >>/tmp/s-thumbs.txt; state >>/tmp/s-thumbs.txt
$X import -window root /tmp/s-after-game.png

cat /tmp/s-thumbs.txt
echo "processes:"; for p in picom nemo-desktop pine-switcher xfdesktop; do printf '  %s: ' $p; pgrep -fc "$p"; done
echo "session log:"; grep -iE 'switcher|nemo|rubber|Traceback|Error' /tmp/session.log | sort -u | head -12 | cut -c1-220
