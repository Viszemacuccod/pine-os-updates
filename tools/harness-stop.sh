#!/bin/bash
# Stop everything the visual test started and unmount, so the next lb build starts clean.
# Only processes whose root directory is the chroot are stopped (the test user shares uid 1000 with "mint").
c="$(cd "$(dirname "$0")/../distro" && pwd)/chroot"
kill_chroot() {
    for p in /proc/[0-9]*; do
        # chroot processes, and harness-appstore.sh's processes (own root, marked PINE_HARNESS=1)
        if [ "$(sudo readlink "$p/root" 2>/dev/null)" = "$c" ] || sudo grep -qz '^PINE_HARNESS=1' "$p/environ" 2>/dev/null; then
            sudo kill $1 "${p#/proc/}" 2>/dev/null
        fi
    done
}
kill_chroot -TERM; sleep 2; kill_chroot -KILL; sleep 1
pkill -f 'Xvfb :7' 2>/dev/null
sudo chroot $c userdel -r pinetest >/dev/null 2>&1
for m in tmp/.X11-unix dev/pts dev sys proc; do mountpoint -q $c/$m && sudo umount -l $c/$m; done
# harness-appstore.sh binds the chroot onto itself (Flatpak's sandbox needs that)
mountpoint -q $c && sudo umount -l $c
[ -u $c/usr/bin/bwrap ] && sudo chmod u-s $c/usr/bin/bwrap
[ -d $c/.oldroot ] && sudo rmdir $c/.oldroot
sudo rm -f $c/etc/polkit-1/rules.d/99-pine-harness.rules
echo "remaining chroot mounts: $(mount | grep -c "$c")"
