#!/bin/bash
cd "$(dirname "$0")/../distro"
ok() { echo "OK    $1"; }
bad() { echo "FAIL  $1"; }
pk=$(awk '{print $1}' pine-os-*-amd64.packages | sed 's/:amd64$//')
for p in user-setup live-config xfce4-docklike-plugin xfce4-whiskermenu-plugin xfce4-xkb-plugin fonts-inter papirus-icon-theme gnome-themes-extra librsvg2-common slick-greeter firefox-esr; do
  echo "$pk" | grep -qx "$p" && ok "package $p" || bad "package $p"
done
c=chroot
grep -q "PRETTY_NAME=\"Pine OS $(cat ../VERSION)\"" $c/usr/lib/os-release && ok "os-release says Pine OS $(cat ../VERSION)" || bad "os-release"
[ -s $c/usr/share/backgrounds/pine/pine-wallpaper.png ] && ok "wallpaper installed" || bad "wallpaper"
grep -q pine-wallpaper.png $c/usr/share/backgrounds/xfce/xfce-x.svg && ok "XFCE default wallpaper redirected" || bad "xfce-x.svg"
[ -e $c/usr/share/icons/hicolor/scalable/apps/pine-logo.svg ] && ok "logo icon installed" || bad "logo"
grep -q docklike $c/etc/xdg/xfce4/panel/default.xml && ok "panel default = Pine layout" || bad "panel default"
grep -q 'Super_L' $c/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml && ok "Windows shortcuts" || bad "shortcuts"
[ -e $c/etc/skel/.config/gtk-3.0/gtk.css ] && ok "Pine colors (gtk.css) in skel" || bad "gtk.css"
grep -q slick-greeter $c/etc/lightdm/lightdm.conf.d/50-pine.conf && ok "login screen config" || bad "lightdm"
ls $c/usr/share/fonts/opentype/inter $c/usr/share/fonts/truetype/inter 2>/dev/null | head -1 | grep -q . && ok "Inter font files" || bad "Inter font"
echo "--- build 3 ---"
for p in calamares calamares-settings-debian ntfs-3g efibootmgr x11-xserver-utils; do
  echo "$pk" | grep -qx "$p" && ok "package $p" || bad "package $p"
done
[ -e $c/etc/xdg/xfce4/panel/docklike.rc ] && ok "pinned apps file (docklike.rc)" || bad "docklike.rc"
grep -q '^branding: pine' $c/etc/calamares/settings.conf && ok "installer uses Pine branding" || bad "settings.conf"
grep -q 'pinecleanup' $c/etc/calamares/settings.conf && ok "installer cleanup step" || bad "cleanup step"
grep -q '${first}-pc' $c/etc/calamares/modules/users.conf && ok "Pine users.conf (not Debian's)" || bad "users.conf overwritten"
grep -q "'calamares'" $c/etc/calamares/modules/packages.conf && ok "Pine packages.conf" || bad "packages.conf"
ls $c/etc/calamares/branding/pine/{logo,welcome,slide1,slide4}.png >/dev/null 2>&1 && ok "installer artwork" || bad "artwork"
[ -x $c/usr/bin/pine-install ] && [ -x $c/usr/bin/pine-live-setup ] && ok "launcher scripts executable" || bad "launcher scripts"
[ ! -e $c/usr/share/applications/calamares-install-debian.desktop ] && [ ! -e $c/etc/xdg/autostart/calamares-desktop-icon.desktop ] && ok "Debian launcher removed" || bad "Debian launcher still there"
[ -L $c/etc/systemd/system/multi-user.target.wants/pine-hw-setup.service ] && ok "battery check enabled" || bad "pine-hw-setup not enabled"
for d in grub-pc grub-efi-amd64 grub-efi-amd64-signed shim-signed cryptsetup-initramfs; do
  ls binary/pool/*/*/*/${d}_*.deb >/dev/null 2>&1 && ok "ISO pool has $d" || bad "pool missing $d"
done
[ -s binary/dists/trixie/main/binary-amd64/Packages.gz ] && ok "ISO package index" || bad "dists index"
echo "--- build 4 ---"
for p in plymouth plymouth-label; do echo "$pk" | grep -qx "$p" && ok "package $p" || bad "package $p"; done
grep -q 'dictcheck=0' $c/etc/calamares/modules/users.conf && grep -q 'allowWeakPasswordsDefault: true' $c/etc/calamares/modules/users.conf && ok "password check fixed" || bad "users.conf password settings"
sudo chroot $c plymouth-set-default-theme 2>/dev/null | grep -qx pine && ok "default splash = pine" || bad "splash theme"
n=$(lsinitramfs binary/live/initrd.img 2>/dev/null | grep -c 'plymouth/themes/pine/frame-')
[ "$n" = 65 ] && ok "boot image has all 65 splash frames" || bad "boot image splash frames: $n"
lsinitramfs binary/live/initrd.img 2>/dev/null | grep -q 'renderers/drm.so' && ok "boot image has graphics renderer" || bad "drm renderer"
lsinitramfs binary/live/initrd.img 2>/dev/null | grep -q 'label-pango.so' && ok "boot image has text support (unlock prompt)" || bad "label plugin"
ls -lh binary/live/initrd.img | awk '{print "      boot image size: " $5}'
echo "--- build 5 ---"
grep -q 'shellprocess@pinebootorder' $c/etc/calamares/settings.conf && ok "installer sets UEFI boot order" || bad "pinebootorder step"
[ -x $c/usr/libexec/pine-set-bootorder ] && ok "pine-set-bootorder executable" || bad "pine-set-bootorder"
grep -q '^disable-cancel: true' $c/etc/calamares/settings.conf && ok "installer can't be closed" || bad "disable-cancel"
grep -q 'restartNowMode: always' $c/etc/calamares/modules/finishedq.conf && ok "finish page restarts" || bad "finishedq.conf"
[ -x $c/usr/libexec/pine-installer-session ] && [ -e $c/usr/share/xsessions/pine-installer.desktop ] && ok "full-screen installer session" || bad "installer session"
[ -L $c/etc/systemd/system/multi-user.target.wants/pine-installer-mode.service ] && ok "installer mode service enabled" || bad "pine-installer-mode not enabled"
grep -q 'shellprocess@pinesecureboot' $c/etc/calamares/settings.conf && ok "installer adds signed shim + GRUB (Secure Boot)" || bad "pinesecureboot step"
[ -e $c/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml ] && grep -q pine-installed binary/boot/grub/grub.cfg && ok "USB menu finds installed Pine OS by marker" || bad "grub marker search"
grep -q 'Pine OS indítása' binary/boot/grub/grub.cfg && ok "USB menu: start installed Pine OS (Pine OS indítása)" || bad "grub start-installed entry"
echo "--- 0.6 ---"
V=$(cat ../VERSION)
grep -q "version: *$V" $c/etc/calamares/branding/pine/branding.desc && ok "installer shows Pine OS $V" || bad "branding.desc version"
grep -q "Pine OS $V" $c/etc/issue && ok "console greeting says Pine OS $V" || bad "/etc/issue"
[ -e $c/usr/lib/os-release.debian ] && ok "os-release diverted (survives base-files updates)" || bad "os-release divert"
grep -q 'GRUB_THEME=' $c/etc/default/grub.d/pine.cfg && ok "installed boot menu uses Pine theme" || bad "grub.d/pine.cfg"
grep -q 'title-text: ""' binary/boot/grub/live-theme/theme.txt && grep -q 'Pine OS telepítése' binary/boot/grub/grub.cfg && ok "USB boot menu (UEFI): Pine theme, Hungarian" || bad "USB GRUB theme"
grep -q '2a9d63' binary/isolinux/stdmenu.cfg && ok "USB boot menu (BIOS): Pine colors" || bad "isolinux colors"
for p in unattended-upgrades package-update-indicator firefox-esr-l10n-hu hunspell-hu; do echo "$pk" | grep -qx "$p" && ok "package $p" || bad "package $p"; done
grep -q 'Unattended-Upgrade "1"' $c/etc/apt/apt.conf.d/20auto-upgrades && ok "automatic updates on" || bad "20auto-upgrades"
grep -q 'shellprocess@pinesources' $c/etc/calamares/settings.conf && ok "installer writes Pine apt sources (incl. security)" || bad "pinesources step"
grep -q 'run/live/medium' $c/etc/xdg/autostart/org.guido-berhoerster.code.package-update-indicator.desktop && ok "update indicator (not in live session)" || bad "indicator autostart"
grep -q 'locales=hu_HU.UTF-8' binary/boot/grub/grub.cfg && ok "live session boots in Hungarian" || bad "locale boot option"
grep -q '"hu,us"' $c/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/keyboard-layout.xml && ok "keyboard: Hungarian first" || bad "keyboard layout"
ls $c/etc/calamares/branding/pine/hu/slide4.png $c/etc/calamares/branding/pine/show.qml >/dev/null 2>&1 && ok "installer slides (hu + en)" || bad "slideshow"
grep -q '^  - finishedq' $c/etc/calamares/settings.conf && [ -e $c/etc/calamares/branding/pine/finishedq.qml ] && ok "Pine finish page" || bad "finishedq"
grep -q '#aboutButton' $c/etc/calamares/branding/pine/stylesheet.qss && ok "About button hidden" || bad "aboutButton"
echo "--- window frames ---"
[ -e $c/usr/share/themes/Pine/xfwm4/themerc ] && [ -e $c/usr/share/themes/Pine-hdpi/xfwm4/close-prelight.png ] && ok "Pine window frame theme (+hdpi)" || bad "xfwm4 Pine theme"
grep -q 'name="theme" type="string" value="Pine"' $c/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfwm4.xml && ok "Pine frame is the default" || bad "xfwm4.xml theme"
[ -e $c/usr/share/icons/Pine/index.theme ] && [ -e $c/usr/share/icons/Pine/symbolic/actions/window-close-symbolic.svg ] && ok "Pine title bar icons" || bad "Pine icon theme"
grep -q windowcontrols $c/etc/skel/.config/gtk-4.0/gtk.css && grep -q titlebutton $c/etc/skel/.config/gtk-3.0/gtk.css && ok "GTK3 + GTK4 title bar buttons styled" || bad "gtk title bar css"
grep -q 'gtk-4.0' $c/var/lib/flatpak/overrides/global && ok "Flatpak apps may read the Pine GTK styles" || bad "flatpak override"
for p in xdg-desktop-portal xdg-desktop-portal-gtk; do echo "$pk" | grep -qx "$p" && ok "package $p" || bad "package $p"; done
grep -q 'inTitlebar", 0' $c/etc/firefox-esr/pine.js && ok "Firefox uses the Pine frame" || bad "firefox pine.js"
echo "--- 0.6 fixes ---"
for p in qml6-module-qtquick qml6-module-qtquick-window; do echo "$pk" | grep -qx "$p" && ok "package $p (installer slideshow + finish page)" || bad "package $p"; done
grep -q 'import QtQuick 2.15' $c/etc/calamares/branding/pine/finishedq.qml && ok "finish page QML works with Qt6" || bad "finishedq import"
grep -q "PRETTY_NAME=\"Pine OS $(cat ../VERSION)\"" $c/etc/os-release && ok "/etc/os-release says Pine OS" || bad "/etc/os-release still Debian"
grep -q 'Pine OS' $c/etc/motd && ! grep -q Debian $c/etc/motd && ok "console login message" || bad "motd"
[ -e $c/usr/share/icons/Papirus-Dark/icon-theme.cache ] && [ -e $c/usr/share/icons/Pine/icon-theme.cache ] && ok "icon caches rebuilt" || bad "icon caches"
grep -q 'etc/default/locale' $c/etc/default/grub.d/pine.cfg && grep -q 'Unifont' $c/usr/share/grub/themes/pine/theme.txt && ok "installed boot menu: Secure Boot-safe theme, system language" || bad "grub theme/lang"
echo "--- boot menu entries ---"
echo "GRUB (UEFI), in order:"; grep -E '^menuentry' binary/boot/grub/grub.cfg | head -4
echo "isolinux (BIOS):"; grep -E 'menu label|menu default|append' binary/isolinux/live.cfg
echo "--- kernel boot options ---"
grep -E 'linux.*boot=live' binary/boot/grub/grub.cfg | head -2
sha256sum pine-os-*.hybrid.iso
