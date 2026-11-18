# Generates xfce4-desktop.xml with the Pine wallpaper for common monitor names
# (XFCE stores the wallpaper per monitor name, which differs between machines).
import sys

monitors = ["monitorVirtual-1", "monitorVirtual1", "monitor0", "monitor1", "monitoreDP-1", "monitoreDP1",
            "monitorHDMI-1", "monitorHDMI-A-1", "monitorDP-1", "monitorDP-2", "monitorVGA-1", "monitorLVDS-1",
            "monitorDVI-D-1", "monitorDVI-I-1", "monitorHDMI-2"]
img = "/usr/share/backgrounds/pine/pine-wallpaper.png"

out = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<!-- Pine OS desktop: wallpaper + Windows-like desktop icons -->',
       '<channel name="xfce4-desktop" version="1.0">',
       '  <property name="backdrop" type="empty">',
       '    <property name="screen0" type="empty">']
for m in monitors:
    out += [f'      <property name="{m}" type="empty">',
            '        <property name="workspace0" type="empty">',
            '          <property name="color-style" type="int" value="0"/>',
            '          <property name="image-style" type="int" value="5"/>',
            f'          <property name="last-image" type="string" value="{img}"/>',
            '        </property>',
            '      </property>']
out += ['    </property>',
        '  </property>',
        '  <property name="desktop-icons" type="empty">',
        '    <property name="style" type="int" value="2"/>',
        '    <property name="icon-size" type="uint" value="48"/>',
        '    <property name="file-icons" type="empty">',
        '      <property name="show-home" type="bool" value="true"/>',
        '      <property name="show-trash" type="bool" value="true"/>',
        '      <property name="show-filesystem" type="bool" value="false"/>',
        '      <property name="show-removable" type="bool" value="true"/>',
        '    </property>',
        '  </property>',
        '</channel>', '']
with open(sys.argv[1], "w", newline="\n") as f:
    f.write("\n".join(out))
