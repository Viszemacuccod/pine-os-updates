"""Desktop layout: macOS-style, Windows-style, or anything in between.

The look of the desktop is a handful of switches (KEYS below); a preset is just a saved set of them:
  menubar     a slim bar on top of the screen (Start logo, Quick Settings and the clock can live there)
  start       where the Start button is: "menubar" or "dock"
  tray        where the status icons and the clock are: "menubar" or "dock"
  dock_pos    which screen edge the dock (the app bar) sits on: bottom, top, left, right
  dock_style  "floating" (a rounded pill with a gap to the edge) or "full" (the whole width, like Windows)
  dock_align  "center" or "left": where the apps start in a full dock
  buttons     window buttons: "left" (macOS traffic lights) or "right" (Windows)
  icon        app icon size in the dock

Saved in ~/.config/pine/settings.json as "layout". Nothing here imports GTK, so the taskbar's
theme code, Pine Quick Settings and Pine Settings can all use it.

Panels: panel-1 is the dock (it always exists), panel-2 is the menu bar. The plugins keep their
ids: 1 Start, 2 apps (docklike), 3 / 10 / 11 stretching spaces, 4 tray, 5 keyboard layout,
6 status icons, 9 clock.
"""
import json
import os
import subprocess

PRESETS = {
    "windows": dict(menubar=False, start="dock", tray="dock", dock_pos="bottom", dock_style="full",
                    dock_align="left", buttons="right", icon=24, taskbar="classic"),
    "modern": dict(menubar=False, start="dock", tray="dock", dock_pos="bottom", dock_style="floating",
                   dock_align="center", buttons="right", icon=32, taskbar="modern"),
    "mac": dict(menubar=True, start="menubar", tray="menubar", dock_pos="bottom", dock_style="floating",
                dock_align="center", buttons="left", icon=40, taskbar="classic"),
}
KEYS = tuple(PRESETS["windows"])
CHOICES = {
    "start": ("menubar", "dock"), "tray": ("menubar", "dock"),
    "dock_pos": ("bottom", "top", "left", "right"), "dock_style": ("floating", "full"),
    "dock_align": ("center", "left"), "buttons": ("left", "right"), "taskbar": ("classic", "modern"),
}
ICONS = (24, 32, 40, 48, 56)

# xfce4-panel "position" values (tested on a real panel): bottom/top, centered or full width; left/right middle
POS = {("bottom", True): "p=10;x=0;y=0", ("bottom", False): "p=8;x=0;y=0",
       ("top", True): "p=9;x=0;y=0", ("top", False): "p=6;x=0;y=0",
       ("left", True): "p=7;x=0;y=0", ("left", False): "p=5;x=0;y=0",
       ("right", True): "p=3;x=0;y=0", ("right", False): "p=4;x=0;y=0"}
MENU_H, DOCK_GAP = 30, 10


def _config_file():
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "pine", "settings.json")


def load_config():
    try:
        with open(_config_file()) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def sanitize(lay):
    """A complete, valid layout from whatever was saved (unknown or missing values: Windows')."""
    out = dict(PRESETS["windows"])
    for k, v in (lay or {}).items():
        if k not in KEYS:
            continue
        if k == "menubar":
            out[k] = bool(v)
        elif k == "icon":
            out[k] = v if v in ICONS else out[k]
        elif v in CHOICES[k]:
            out[k] = v
    if out["taskbar"] == "modern":     # Pine Bar: one bar, top or bottom, everything on it
        out["menubar"] = False
        if out["dock_pos"] not in ("bottom", "top"):
            out["dock_pos"] = "bottom"
    if not out["menubar"]:        # without a menu bar everything is in the dock
        out["start"] = out["tray"] = "dock"
    return out


def current(cfg=None):
    cfg = load_config() if cfg is None else cfg
    return sanitize(cfg.get("layout"))


def preset_of(lay):
    """Name of the preset that equals this layout, or "custom"."""
    for name, p in PRESETS.items():
        if all(lay.get(k) == v for k, v in p.items()):
            return name
    return "custom"


def vertical(lay):
    return lay["dock_pos"] in ("left", "right")


# ---------------------------------------------------------------- xfconf
def _x(*args):
    try:
        subprocess.run(["xfconf-query", "-c", "xfce4-panel", *args], capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        pass


def _set(prop, typ, val):
    _x("-p", prop, "-n", "-t", typ, "-s", str(val).lower() if typ == "bool" else str(val))


def _ids(prop, ids):
    args = ["-p", prop, "-n"]
    for i in ids:
        args += ["-t", "int", "-s", str(i)]
    _x(*args[:3], "-a", *args[3:])


def ensure_spacers():
    for n in (10, 11):
        _set(f"/plugins/plugin-{n}", "string", "separator")
        _set(f"/plugins/plugin-{n}/expand", "bool", True)
        _set(f"/plugins/plugin-{n}/style", "uint", 0)


def panel_plan(lay):
    """{"panels": [...], "panel-1": {...}, "panel-2": {...}}: what to write to xfce4-panel."""
    floating = lay["dock_style"] == "floating"
    icon = lay["icon"]
    vert = vertical(lay)
    dock, bar = [], []
    (bar if lay["start"] == "menubar" else dock).append(1)
    dock.append(2)
    if not floating and not vert:
        if lay["dock_align"] == "center":
            dock.insert(1 if dock[0] == 1 else 0, 10)    # a stretching space in front of the apps
        dock.append(3)                                   # and behind them
    tray = [4, 6, 5, 9]
    if lay["menubar"]:
        bar.append(11)
    (bar if lay["tray"] == "menubar" else dock).extend(tray)
    # the dock is a pill with a gap to the screen edge: the panel is a bit taller than the pill
    size = icon + DOCK_GAP * 2 + 8 if floating else max(48, icon + 24)
    dock_props = {
        "position": POS[(lay["dock_pos"], floating)],
        "mode": ("uint", 1 if vert else 0),
        "length": ("uint", 1 if floating else 100),
        "length-adjust": ("bool", floating),
        "size": ("uint", size),
        "icon-size": ("uint", icon),
        "position-locked": ("bool", True),
        "plugin-ids": dock,
    }
    plan = {"panels": [1, 2] if lay["menubar"] else [1], "panel-1": dock_props}
    if lay["menubar"]:
        plan["panel-2"] = {
            "position": "p=6;x=0;y=0", "mode": ("uint", 0), "length": ("uint", 100), "length-adjust": ("bool", False),
            "size": ("uint", MENU_H), "icon-size": ("uint", 18), "position-locked": ("bool", True),
            "plugin-ids": bar,
        }
    return plan


def apply_panels(lay):
    plan = panel_plan(lay)
    ensure_spacers()
    for name in ("panel-1", "panel-2"):
        props = plan.get(name)
        if props is None:
            _x("-p", f"/panels/{name}", "-r", "-R")
            continue
        for k, v in props.items():
            prop = f"/panels/{name}/{k}"
            if k == "position":
                _set(prop, "string", v)
            elif k == "plugin-ids":
                _ids(prop, v)
            else:
                _set(prop, v[0], v[1])
        _set(f"/panels/{name}/enter-opacity", "uint", 100)
        _set(f"/panels/{name}/leave-opacity", "uint", 100)
    _ids("/panels", plan["panels"])


# ---------------------------------------------------------------- window frames, notifications
def wm_theme(base, lay):
    """xfwm4 frame theme: Pine-Dark / Pine-Dark-Mac (round colored buttons on the left)."""
    return base + ("-Mac" if lay["buttons"] == "left" else "")


def decoration_layout(lay):
    return "close,minimize,maximize:" if lay["buttons"] == "left" else ":minimize,maximize,close"


def button_layout(lay):
    return "CHM|" if lay["buttons"] == "left" else "|HMC"


def modern(lay):
    return lay["taskbar"] == "modern"
def restart_panel():
    """Restart the xfce4 panel (it reads some settings only when it starts); with Pine Bar there is none."""
    if not modern(current()):
        subprocess.Popen(["/usr/libexec/pine-panelctl", "restart"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def notify_location(lay):
    if lay["menubar"] and lay["tray"] == "menubar":
        return "top-right"
    if vertical(lay):
        return "bottom-right"
    return "top-right" if lay["dock_pos"] == "top" else "bottom-right"


def tray_edge(lay):
    """Where Quick Settings and the notification center open: ("top"|"bottom", "right"|"left", gap, rounded)."""
    floating = lay["dock_style"] == "floating"
    if modern(lay):
        return lay["dock_pos"], "right", 6, True
    if lay["tray"] == "menubar":
        return "top", "right", 6 if lay["menubar"] else 0, True
    return ("top" if lay["dock_pos"] == "top" else "bottom"), "right", 0, floating


def apply_wm(base_theme, lay):
    """Window frames, window button order, pop-up place. base_theme: Pine-Dark / Pine-Light."""
    def xset(channel, prop, typ, val):
        try:
            subprocess.run(["xfconf-query", "-c", channel, "-p", prop, "-n", "-t", typ, "-s", val],
                           capture_output=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass
    xset("xfwm4", "/general/theme", "string", wm_theme(base_theme, lay))
    xset("xfwm4", "/general/button_layout", "string", button_layout(lay))
    xset("xsettings", "/Gtk/DecorationLayout", "string", decoration_layout(lay))
    xset("xfce4-notifyd", "/notify-location", "string", notify_location(lay))


def apply(lay, base_theme, restart=True):
    """Everything: panels, window frames and buttons, notification place."""
    apply_wm(base_theme, lay)
    if modern(lay):
        # Pine Bar replaces the xfce4 panel: stop the panel, start the bar
        subprocess.run(["pkill", "-u", str(os.getuid()), "-f", "pine-quick/quick.py"], capture_output=True)
        subprocess.run(["pine-bar"], capture_output=True)
        return
    apply_panels(lay)
    # Quick Settings reads the layout when it starts (look, place, the clock); the panel's
    # status buttons start it again
    subprocess.run(["pkill", "-u", str(os.getuid()), "-f", "pine-quick/quick.py"], capture_output=True)
    if restart:
        had_panel = subprocess.run(["pgrep", "-u", str(os.getuid()), "-fx", "xfce4-panel"],
                                   capture_output=True).returncode == 0
        subprocess.run(["pine-bar"], capture_output=True)       # classic: stops Pine Bar, starts the panel if none
        if had_panel:           # a panel that was just started has the new settings already
            subprocess.Popen(["/usr/libexec/pine-panelctl", "restart"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---------------------------------------------------------------- taskbar look (GTK 3 CSS)
def panel_css(p, lay):
    """CSS that goes behind the theme's own taskbar rules (theme.gtk3_css appends it).
    p: the palette (theme.colors). Windows layout: nothing to change."""
    if preset_of(lay) == "windows" or modern(lay):
        return ""
    floating = lay["dock_style"] == "floating"
    css = ["/* Pine desktop layout (layout.py) */"]
    if lay["menubar"]:
        css.append(
            ".xfce4-panel.panel-2.background { background-color: %s; border: none;\n"
            "  border-bottom: 1px solid %s; }\n"
            ".xfce4-panel.panel-2 button, .xfce4-panel.panel-2 button:hover { background-image: none;\n"
            "  background-color: transparent; box-shadow: none;\n"
            "  border-radius: 6px; padding: 0 8px; min-height: 0; }\n"
            ".xfce4-panel.panel-2 #whiskermenu-button { padding: 0 10px; }" % (p["panel"], p["panel_line"]))
    if floating:
        vert = vertical(lay)
        m = "0 %dpx 0 %dpx" % ((DOCK_GAP, 6) if lay["dock_pos"] == "left" else (6, DOCK_GAP)) if vert else \
            ("%dpx 0 6px 0" % DOCK_GAP if lay["dock_pos"] == "top" else "6px 0 %dpx 0" % DOCK_GAP)
        css.append(
            ".xfce4-panel.background { background-color: transparent; border: none; }\n"
            "#docklike-2, #docklike-plugin { background-color: %s; border: 1px solid %s; border-radius: 16px;\n"
            "  margin: %s; padding: %s; }" % (p["panel"], p["divider"], m, "8px 2px" if vert else "2px 8px"))
    else:
        css.append(".xfce4-panel.panel-1.background { border-top: 1px solid %s; }" % p["panel_line"])
    return "\n".join(css) + "\n"
