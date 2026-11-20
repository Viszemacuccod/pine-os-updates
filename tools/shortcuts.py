# Adds Windows-style keyboard shortcuts to XFCE's default shortcut file.
# Usage: python3 shortcuts.py <default xfce4-keyboard-shortcuts.xml> <output path>
import sys
import xml.etree.ElementTree as ET

src, dst = sys.argv[1], sys.argv[2]
tree = ET.parse(src)
root = tree.getroot()

def section(name):
    top = root.find(f"./property[@name='{name}']")
    return top.find("./property[@name='default']")

def setkey(sec, key, value):
    for p in sec.findall("./property"):
        if p.get("name") == key:
            sec.remove(p)
    el = ET.SubElement(sec, "property", {"name": key, "type": "string", "value": value})
    if sec is commands and not value.startswith(("xfce4-popup", "pine-quick")):
        ET.SubElement(el, "property", {"name": "startup-notify", "type": "bool", "value": "true"})

commands = section("commands")
xfwm = section("xfwm4")

# App shortcuts
for key, cmd in [
    ("Super_L", "xfce4-popup-whiskermenu"),             # Windows key opens Start
    ("<Super>e", "nemo"),                                # Files
    ("<Super>l", "xflock4"),                             # Lock
    ("<Super>i", "pine-settings"),                       # Settings
    ("<Super>r", "xfce4-appfinder --collapsed"),         # Run
    ("<Primary><Shift>Escape", "xfce4-taskmanager"),     # Task Manager
    ("<Super><Shift>s", "xfce4-screenshooter -r"),       # Screenshot of an area
    ("Print", "xfce4-screenshooter -f"),                 # Full screenshot
    ("<Primary><Alt>t", "xfce4-terminal"),               # Terminal
    ("<Super>a", "pine-quick qs"),                       # Quick Settings
    ("<Super>n", "pine-quick nc"),                       # Notifications and calendar
    ("<Super>z", "pine-snap"),                           # Snap layouts for the active window
    ("XF86AudioRaiseVolume", "pine-quick volume up"),    # Volume keys (with an on-screen level)
    ("XF86AudioLowerVolume", "pine-quick volume down"),
    ("XF86AudioMute", "pine-quick volume mute"),
]:
    setkey(commands, key, cmd)

# Window shortcuts
for key, action in [
    ("<Super>d", "show_desktop_key"),
    ("<Super>Up", "maximize_window_key"),
    ("<Super>Down", "hide_window_key"),
    ("<Super>Left", "tile_left_key"),
    ("<Super>Right", "tile_right_key"),
    ("<Alt>F4", "close_window_key"),
    ("<Alt>Tab", "cycle_windows_key"),
]:
    setkey(xfwm, key, action)

ET.indent(tree, space="  ")
tree.write(dst, encoding="UTF-8", xml_declaration=True)
print("shortcuts written:", dst)
