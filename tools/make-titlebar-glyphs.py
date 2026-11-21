#!/usr/bin/python3
"""tools/make-titlebar-glyphs.py OUT_DIR (output: distro/config/includes.chroot/usr/share/pine/titlebar-glyphs)
Write the Pine title bar glyphs (the same thin glyphs as tools/gen-xfwm4-theme.py:
8 px, 1.35 px lines, round ends) as symbolic SVG icons. GTK recolors only fills in
symbolic icons, so the lines are filled shapes."""
import math
import os
import sys

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
C, G, S = 8.0, 8.0, 1.35        # center, glyph size, line width
h, r = G / 2, S / 2


def head():
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 16 16">\n'
            '  <!-- Pine OS title bar glyph (same as the window frames) -->\n')


def bar(x1, y1, x2, y2):
    """A line from (x1,y1) to (x2,y2) with round ends, as a filled rounded rectangle."""
    length = math.hypot(x2 - x1, y2 - y1)
    ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
    return (f'  <rect x="{x1 - r:.3f}" y="{y1 - r:.3f}" width="{length + S:.3f}" height="{S:.3f}" '
            f'rx="{r:.3f}" transform="rotate({ang:.3f} {x1:.3f} {y1:.3f})" fill="#bebebe"/>\n')


def frame(x, y, w, hh, rad=1.2):
    """A square outline as one filled shape (outer minus inner, even-odd)."""
    def rr(x, y, w, hh, rr_):
        return (f"M{x + rr_:.3f},{y:.3f} H{x + w - rr_:.3f} Q{x + w:.3f},{y:.3f} {x + w:.3f},{y + rr_:.3f} "
                f"V{y + hh - rr_:.3f} Q{x + w:.3f},{y + hh:.3f} {x + w - rr_:.3f},{y + hh:.3f} "
                f"H{x + rr_:.3f} Q{x:.3f},{y + hh:.3f} {x:.3f},{y + hh - rr_:.3f} "
                f"V{y + rr_:.3f} Q{x:.3f},{y:.3f} {x + rr_:.3f},{y:.3f} Z ")
    d = rr(x - r, y - r, w + S, hh + S, rad + r) + rr(x + r, y + r, w - S, hh - S, max(0.1, rad - r))
    return f'  <path fill-rule="evenodd" d="{d.strip()}" fill="#bebebe"/>\n'


icons = {
    "window-minimize-symbolic": bar(C - h, C + h * 0.15, C + h, C + h * 0.15),
    "window-maximize-symbolic": frame(C - h, C - h, G, G),
    "window-restore-symbolic": (frame(C - h, C - h + G * 0.25, G * 0.75, G * 0.75, 1)
                                + bar(C - h + G * 0.25, C - h, C + h, C - h)
                                + bar(C + h, C - h, C + h, C + h - G * 0.25)),
    "window-close-symbolic": bar(C - h, C - h, C + h, C + h) + bar(C - h, C + h, C + h, C - h),
}
for name, body in icons.items():
    with open(os.path.join(out, name + ".svg"), "w") as f:
        f.write(head() + body + "</svg>\n")
    print(name)
