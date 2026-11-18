#!/bin/bash
set -e
cd "$(dirname "$0")/../distro"

# Normalize line endings on text files we sent from Windows
find auto config/hooks/normal/9*pine* config/package-lists config/includes.chroot \
    -type f ! -name '*.png' -exec sed -i 's/\r$//' {} +
chmod +x auto/* config/hooks/normal/9*pine*
# Files uploaded from Windows arrive owner-only; the system needs them world-readable
find config/includes.chroot -type d -exec chmod 755 {} +
find config/includes.chroot -type f -exec chmod 644 {} +

# Windows-style shortcuts, built from XFCE's own defaults
python3 "$(dirname "$0")/../tools/shortcuts.py" \
    chroot/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml \
    config/includes.chroot/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml

# Check every XML file parses
for f in config/includes.chroot/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/*.xml; do
    python3 -c "import sys,xml.dom.minidom as m; m.parse(sys.argv[1])" "$f" && echo "xml ok: $(basename "$f")"
done

# Check the packages exist in Debian 13 (quick sanity check against the cached package index)
missing=0
for p in $(grep -vE '^\s*(#|$)' config/package-lists/desktop.list.chroot); do
    if ! sudo chroot chroot apt-cache show "$p" >/dev/null 2>&1; then echo "NOT FOUND: $p"; missing=1; fi
done
[ $missing = 0 ] && echo "all packages found"

git add -A
git commit -q -m "Build 4: Plymouth wave splash with unlock prompt, installer password check fix (weak passwords warn instead of block)" && git log --oneline | head -3
