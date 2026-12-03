"""Desktop style: macOS-style or Windows-style layout, and every part of it on its own."""
from gi.repository import Gdk, Gtk

import common as c
import layout as lay_mod

PAGES, SEARCH = {}, []

POS_NAMES = ["Bottom", "Left", "Right", "Top"]
POS_KEYS = ["bottom", "left", "right", "top"]
ICON_NAMES = ["Small", "Medium", "Large", "Extra large", "Huge"]


def current():
    return lay_mod.current(c.load_config())


def apply_layout(**changes):
    """Save the change and put it on the running desktop (panels, window frames, popups)."""
    import theme
    if "icon" in changes:
        changes["icon"] = int(changes["icon"])
    lay = lay_mod.sanitize({**current(), **changes})
    c.save_config(layout=lay)
    cfg = c.load_config()
    mode, accent = cfg.get("mode", theme.DEFAULT_MODE), cfg.get("accent", c.DEFAULT_ACCENT)

    def work():
        theme.apply(mode, accent, restart_panel=False)       # the taskbar CSS and the window frames
        lay_mod.apply(lay, theme.colors(mode, accent)["gtk_theme"])   # panels, then restart the panel
    c.call_async(work, lambda *_: c.WINDOW.refresh())


def set_preset(name):
    import pg_personal
    import theme
    if name == "modern" and theme.saved_style() != "glass":      # the Modern bar is made for Liquid Glass
        pg_personal.set_style(theme.STYLES.index("glass"))
    apply_layout(**lay_mod.PRESETS[name])


def preview(name):
    """A tiny desktop: the macOS one has a menu bar and a floating dock, the Windows one a full taskbar."""
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    box.add_css_class("pine-prev-dark")
    box.set_size_request(150, 92)
    if name == "mac":
        top = Gtk.Box()
        top.add_css_class("ln")
        top.set_size_request(-1, 7)
        box.append(top)
    box.append(Gtk.Box(vexpand=True))
    if name in ("mac", "modern"):
        dock = Gtk.Box(halign=Gtk.Align.CENTER, margin_bottom=5)
        dock.add_css_class("ln")
        dock.set_size_request(110 if name == "modern" else 56, 12)
        box.append(dock)
    else:
        bar = Gtk.Box()
        bar.add_css_class("ln")
        bar.set_size_request(-1, 12)
        box.append(bar)
    return box


def preset_card(name, label, selected):
    b = Gtk.Button()
    b.add_css_class("flat")
    b.add_css_class("pine-mode")
    if selected:
        b.add_css_class("selected")
    col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    col.append(preview(name))
    col.append(Gtk.Label(label=c._(label)))
    b.set_child(col)
    b.connect("clicked", lambda *_: set_preset(name))
    return b


def style_group(lay):
    import pg_personal
    pg_personal.install_swatch_css()
    cur = lay_mod.preset_of(lay)
    box = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=12, margin_bottom=12)
    box.append(preset_card("windows", "Classic", cur == "windows"))
    box.append(preset_card("modern", "Modern", cur == "modern"))
    return c.group("Desktop style", "Classic: the familiar taskbar at the bottom. Modern: a glass bar with live numbers "
                   "(CPU, memory, network) that you arrange yourself", [box])


def choice(title, subtitle, keys, names, value, key, icon=None):
    return c.combo_row(title, subtitle, names, keys.index(value) if value in keys else 0,
                       lambda i: apply_layout(**{key: keys[i]}), icon)


def bar_group(lay):
    rows = [c.switch_row("Menu bar", "A slim bar along the top of the screen", lay["menubar"],
                         lambda v: apply_layout(menubar=v), "view-continuous-symbolic")]
    if lay["menubar"]:
        rows.append(choice("Start button", "Where the Pine logo that opens the Start menu is",
                           ["menubar", "dock"], ["Menu bar", "Dock"], lay["start"], "start", "pine-logo"))
        rows.append(choice("Status icons and clock", "Quick Settings (network, sound, battery) and the calendar",
                           ["menubar", "dock"], ["Menu bar", "Dock"], lay["tray"], "tray", "preferences-system-time-symbolic"))
    return c.group("Menu bar", None, rows)


def dock_group(lay):
    keys, names = POS_KEYS, POS_NAMES
    if lay["menubar"]:          # the menu bar is on top: the dock can be at the bottom or at the sides
        keys, names = POS_KEYS[:3], POS_NAMES[:3]
    rows = [choice("Position", "Which edge of the screen the dock is on", keys, names, lay["dock_pos"],
                   "dock_pos", "go-bottom-symbolic"),
            choice("Shape", "Floating: a rounded bar with a gap to the screen edge. Full: the whole edge, like Windows",
                   ["floating", "full"], ["Floating", "Full width"], lay["dock_style"], "dock_style",
                   "view-app-grid-symbolic")]
    if lay["dock_style"] == "full" and not lay_mod.vertical(lay):
        rows.append(choice("Apps start", "In the middle, or on the left like Windows",
                           ["center", "left"], ["In the middle", "On the left"], lay["dock_align"], "dock_align",
                           "format-justify-center-symbolic"))
    rows.append(choice("Icon size", None, [str(i) for i in lay_mod.ICONS], ICON_NAMES,
                       str(lay["icon"]), "icon", "zoom-in-symbolic"))
    return c.group("Dock", None, rows)


def window_group(lay):
    return c.group("Windows", None, [
        choice("Window buttons", "Close, minimize and maximize: colored dots on the left (macOS) or squares on the right",
               ["left", "right"], ["Left, colored dots", "Right, like Windows"], lay["buttons"], "buttons",
               "window-close-symbolic")])


def N_(text):
    """Marks text for translation (tools/i18n.py); c.switch_row translates it when it is shown."""
    return text


BAR_WIDGETS = [("start", N_("Start button"), "pine-logo"), ("apps", N_("Apps"), "view-app-grid-symbolic"),
               ("spacer", N_("Space"), "view-more-horizontal-symbolic"),
               ("cpu", N_("CPU usage"), "utilities-system-monitor-symbolic"),
               ("ram", N_("Memory usage"), "drive-harddisk-symbolic"),
               ("net", N_("Network speed"), "network-wireless-symbolic"),
               ("temp", N_("Temperature"), "weather-clear-symbolic"),
               ("tray", N_("Tray icons"), "view-more-symbolic"),
               ("status", N_("Network, volume and battery"), "network-wireless-symbolic"),
               ("clock", N_("Clock"), "preferences-system-time-symbolic"),
               ("notif", N_("Notifications"), "preferences-system-notifications-symbolic")]


def save_bar(widgets):
    """The bar window notices the saved file by itself and rebuilds."""
    c.save_config(bar={**(c.load_config().get("bar") or {}), "widgets": widgets})
    c.WINDOW.refresh()


def bar_widgets_group():
    """Every part of the bar in the order it has on the screen: drag the handle (or use the arrows) to
    move it, the switch removes it. Parts that are off are listed at the end."""
    import barcfg
    on = barcfg.bar_cfg(c.load_config())["widgets"]
    names = {k: (t, i) for k, t, i in BAR_WIDGETS}

    def move(i, j):
        lst = list(on)
        lst.insert(j, lst.pop(i))
        save_bar(lst)

    rows = []
    for i, k in enumerate(on):
        title, icon = names[k]
        r = c.switch_row(title, None, True, lambda v, i=i: save_bar(on[:i] + on[i + 1:]), icon)
        handle = Gtk.Image(icon_name="list-drag-handle-symbolic")
        src = Gtk.DragSource(actions=Gdk.DragAction.MOVE)
        src.connect("prepare", lambda _s, _x, _y, i=i: Gdk.ContentProvider.new_for_value(str(i)))
        handle.add_controller(src)
        r.add_prefix(handle)
        tgt = Gtk.DropTarget.new(str, Gdk.DragAction.MOVE)
        tgt.connect("drop", lambda _t, v, _x, _y, i=i: (move(int(v), i), True)[1])
        r.add_controller(tgt)
        for sym, d in (("go-up-symbolic", -1), ("go-down-symbolic", 1)):
            b = Gtk.Button(icon_name=sym, valign=Gtk.Align.CENTER)
            b.add_css_class("flat")
            j = i + d
            b.set_sensitive(0 <= j < len(on))
            if 0 <= j < len(on):
                b.connect("clicked", lambda _b, i=i, j=j: move(i, j))
            r.add_suffix(b)
        rows.append(r)
    for k, title, icon in BAR_WIDGETS:
        if k not in on and k != "spacer":
            rows.append(c.switch_row(title, None, False, lambda v, k=k: save_bar(on + [k]), icon))
    rows.append(c.row("Add space", "A stretching gap: put as many as you like to group the parts",
                      "list-add-symbolic", on_click=lambda: save_bar(on + ["spacer"])))
    return c.group("Taskbar items", "Drag the handle to put every part where you want it, or use the arrows. "
                   "The switch removes it", rows)


def build_layout():
    lay = current()
    if lay_mod.modern(lay):
        keys, names = POS_KEYS[0:1] + POS_KEYS[3:], [POS_NAMES[0], POS_NAMES[3]]
        look = c.group("Taskbar", None, [
            choice("Position", "Bottom or top of the screen", keys, names, lay["dock_pos"], "dock_pos", "go-bottom-symbolic"),
            choice("Shape", "Floating: a rounded glass bar with a gap to the edge. Full: the whole edge",
                   ["floating", "full"], ["Floating", "Full width"], lay["dock_style"], "dock_style", "view-app-grid-symbolic"),
            choice("Icon size", None, [str(i) for i in lay_mod.ICONS], ICON_NAMES, str(lay["icon"]), "icon", "zoom-in-symbolic")])
        return c.page("Desktop style", style_group(lay), look, bar_widgets_group(), window_group(lay))
    return c.page("Desktop style", style_group(lay), bar_group(lay), dock_group(lay), window_group(lay))


PAGES["layout"] = {"title": "Desktop style", "build": build_layout, "parent": "personal"}
SEARCH += [(t, s, "layout") for t, s in (
    ("Desktop style", "macOS, Mac, Windows, layout, dock, menu bar, taskbar, looks"),
    ("Dock", "Taskbar position, floating, bottom, left, right, icon size, magnify"),
    ("Menu bar", "Top bar, Start button, clock, tray, Quick Settings"),
    ("Window buttons", "Close, minimize, maximize, traffic lights, left, right"))]
