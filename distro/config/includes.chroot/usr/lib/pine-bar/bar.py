#!/usr/bin/python3
"""Pine Bar: the Modern taskbar (a GTK 3 window of our own, instead of the xfce4 panel).
Everything on it is a widget you can switch on, off and reorder (Settings > Desktop style):
  start    Start button (opens the launcher)        apps     pinned and running apps
  spacer   stretching space                         cpu ram net temp   live numbers with a small graph
  tray     app tray icons                           status   network, volume and battery icons, like the Classic taskbar
  clock    time and date (opens the notification center)   notif   notifications
Saved in ~/.config/pine/settings.json as "bar": widgets (their order), pins (app ids); position, shape
and icon size come from "layout" (dock_pos, dock_style, icon). pine-bar --ensure starts the bar or the xfce4 panel, whichever
the layout ("taskbar": "modern" | "classic") wants.
"""
import os
import signal
import sys
import time
import json
import subprocess
import threading
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GLib  # noqa: E402
GLib.set_prgname("pine-bar")
from gi.repository import Gdk, GdkPixbuf, Gio, Gtk, Pango  # noqa: E402
sys.path.insert(0, "/usr/lib/pine-settings")
sys.path.insert(0, "/usr/lib/pine-tools")
sys.path.insert(0, "/usr/lib/pine-quick")
import theme  # noqa: E402
import x11  # noqa: E402
import gettext  # noqa: E402
_TR = gettext.translation("pine", fallback=True)
def _(t):
    return _TR.gettext(t)
APP_ID = "org.pineos.Bar"
from barcfg import CONFIG, DEFAULT, WIDGETS, bar_cfg, load, soft_gl  # noqa: E402
GAP = 10          # floating: space between the bar and the screen edge
def pine_look():
    cfg = load()
    return cfg.get("mode", theme.DEFAULT_MODE), cfg.get("accent", theme.DEFAULT_ACCENT).lower()
# ---------------------------------------------------------------- live numbers (/proc, /sys: no packages)
class Stats:
    """Reads CPU, memory, network and temperature; each call to sample() is one reading."""
    def __init__(self):
        self.cpu_prev = None
        self.net_prev = None
        self.cpu = self.ram = self.temp = 0.0
        self.down = self.up = 0.0
        self.hist = {k: [0.0] * 30 for k in ("cpu", "ram", "net", "temp")}
    def sample(self, dt):
        try:
            with open("/proc/stat") as f:
                v = [int(x) for x in f.readline().split()[1:]]
            idle, total = v[3] + v[4], sum(v)
            if self.cpu_prev:
                di, dt_ = idle - self.cpu_prev[0], total - self.cpu_prev[1]
                self.cpu = 100.0 * (1 - di / dt_) if dt_ > 0 else 0.0
            self.cpu_prev = (idle, total)
        except (OSError, ValueError, IndexError):
            pass
        try:
            m = {}
            with open("/proc/meminfo") as f:
                for line in f:
                    k, _, rest = line.partition(":")
                    m[k] = int(rest.split()[0])
                    if len(m) > 6:
                        break
            self.ram = 100.0 * (1 - m["MemAvailable"] / m["MemTotal"])
        except (OSError, ValueError, KeyError):
            pass
        try:
            rx = tx = 0
            with open("/proc/net/dev") as f:
                for line in list(f)[2:]:
                    name, _, rest = line.partition(":")
                    if name.strip() == "lo":
                        continue
                    c = rest.split()
                    rx += int(c[0])
                    tx += int(c[8])
            if self.net_prev and dt > 0:
                self.down = max(0, rx - self.net_prev[0]) / dt
                self.up = max(0, tx - self.net_prev[1]) / dt
            self.net_prev = (rx, tx)
        except (OSError, ValueError, IndexError):
            pass
        try:
            best = 0.0
            for d in os.listdir("/sys/class/thermal"):
                if d.startswith("thermal_zone"):
                    with open(f"/sys/class/thermal/{d}/temp") as f:
                        best = max(best, int(f.read()) / 1000.0)
            self.temp = best
        except (OSError, ValueError):
            pass
        for k, val in (("cpu", self.cpu), ("ram", self.ram), ("temp", min(100.0, self.temp)),
                       ("net", min(100.0, (self.down + self.up) / 1e6 * 10))):
            h = self.hist[k]
            h.append(val)
            del h[0]
def wclass(win):
    """Window class and instance as one lower-case text, to compare with an app's StartupWMClass."""
    return " ".join(x11.wm_class(win)).lower()
def rate(bps):
    for unit, div in (("MB/s", 1e6), ("kB/s", 1e3)):
        if bps >= div:
            return f"{bps / div:.1f} {unit}"
    return f"{int(bps)} B/s"
# ---------------------------------------------------------------- look
def css(lay_floating, pos):
    mode, accent = pine_look()
    p = theme.colors(mode, accent)
    dark = mode == "dark"
    flat = soft_gl()                # no blur without a graphics card: denser tint
    glass = ("rgba(20, 26, 38, %s)" % (.90 if flat else .72)) if dark else ("rgba(246, 249, 255, %s)" % (.92 if flat else .76))
    deep = "rgba(18, 24, 34, 0.92)" if dark else "rgba(248, 250, 255, 0.93)"      # a menu needs to be readable
    edge = "rgba(255, 255, 255, 0.16)" if dark else "rgba(255, 255, 255, 0.75)"
    radius = 10 if lay_floating else 0
    e = "220ms cubic-bezier(0.16, 1, 0.3, 1)"
    ease = (".pine-bar button, .pine-launcher flowboxchild, .pine-cat, .pine-launcher button, .pine-launcher entry { transition: "
            f"background-color {e}, box-shadow {e}, border-color {e}, opacity 160ms ease-out; }}")         if theme.motion_now() == "smooth" else ""
    border = "border: 1px solid %s;" % edge if lay_floating else "border-%s: 1px solid %s;" % (
        "top" if pos == "bottom" else "bottom", edge)
    return f"""
window.pine-bar {{ background-color: transparent; }}
.pine-bar-body {{ background-color: {glass}; {border} border-radius: {radius}px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,{0.12 if dark else 0.55}), 0 8px 30px rgba(0,0,0,0.30); }}
.pine-bar-body.solid {{ background-color: {p['panel']}; }}
.pine-bar button {{ background-image: none; background-color: transparent; border: none; box-shadow: none;
  border-radius: 6px; padding: 4px 8px; min-height: 0; min-width: 0; color: {p['fg']}; }}
{ease}
.pine-bar button:hover {{ background-color: {p['panel_hover']}; }}
.pine-bar button:active {{ background-color: {p['press']}; }}
.pine-bar button.running {{ background-color: {p['hover_soft']}; }}
.pine-bar button.active {{ background-color: {p['hover']}; box-shadow: inset 0 -2px 0 {accent}; border-radius: 6px; }}
.pine-bar .stat {{ color: {p['fg2']}; font-size: 11px; }}
.pine-bar .stat-title {{ color: {p['muted']}; font-size: 9px; }}
.pine-bar .clock {{ font-weight: 600; }}
.pine-bar .sep {{ background-color: {p['divider']}; min-width: 1px; margin: 8px 2px; }}
window.pine-launcher {{ background-color: transparent; }}
.pine-launcher-body {{ background-color: {deep}; border: 1px solid {edge}; border-radius: 10px;
  box-shadow: inset 0 1px 0 rgba(255,255,255,{0.12 if dark else 0.55}), 0 12px 40px rgba(0,0,0,0.35); color: {p['fg']}; }}
.pine-launcher entry {{ background-color: {p['hover_soft']}; border-radius: 6px; padding: 8px 12px;
  border: 1px solid {p['line']}; color: {p['fg']}; box-shadow: none; }}
.pine-launcher list, .pine-launcher row {{ background-color: transparent; color: {p['fg']}; }}
.pine-cat {{ background-image: none; border: none; box-shadow: none; border-radius: 6px; padding: 6px 10px; min-width: 0; min-height: 0; color: {p['fg']}; }}
.pine-cat:hover {{ background-color: {p['hover']}; }}
.pine-cat.sel {{ box-shadow: inset 0 -2px 0 {accent}; }}
.pine-grid-frame, .pine-grid, .pine-grid flowboxchild {{ background: none; }}
.pine-grid flowboxchild {{ border-radius: 6px; }}
.pine-grid flowboxchild:hover {{ background-color: {p['hover']}; }}
.pine-launcher entry:focus {{ box-shadow: inset 0 0 0 1px {accent}; }}
.pine-foot {{ border-top: 1px solid {edge}; padding-top: 6px; }}
.pine-launcher row:selected, .pine-launcher row:hover {{ background-color: {p['hover']}; }}
.pine-launcher .muted {{ color: {p['muted']}; }}
.pine-launcher button {{ background-image: none; background-color: {p['hover_soft']}; border: none; box-shadow: none;
  border-radius: 6px; padding: 6px 12px; color: {p['fg']}; }}
.pine-launcher button:hover {{ background-color: {p['hover']}; }}
"""
class Graph(Gtk.DrawingArea):
    """A small filled line graph of the last readings (0..100)."""
    def __init__(self, data, color, w=44, h=22):
        super().__init__()
        self.data, self.color = data, color
        self.set_size_request(w, h)
        self.connect("draw", self.draw)
    def draw(self, _w, cr):
        w, h = self.get_allocated_width(), self.get_allocated_height()
        d = self.data
        n = len(d)
        r, g, b = self.color
        pts = [(i * w / (n - 1), h - 1 - (min(100, max(0, v)) / 100.0) * (h - 3)) for i, v in enumerate(d)]
        cr.move_to(0, h)
        for x, y in pts:
            cr.line_to(x, y)
        cr.line_to(w, h)
        cr.close_path()
        cr.set_source_rgba(r, g, b, 0.28)
        cr.fill_preserve()
        cr.new_path()
        cr.move_to(*pts[0])
        for x, y in pts[1:]:
            cr.line_to(x, y)
        cr.set_source_rgba(r, g, b, 0.95)
        cr.set_line_width(1.5)
        cr.stroke()
def hex_rgb(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
def monitor_geometry():
    """The main screen's rectangle; survives a screen that is being unplugged (no monitor for a moment)."""
    disp = Gdk.Display.get_default()
    mon = None
    try:
        mon = disp.get_primary_monitor() or disp.get_monitor(0)
        if mon is None:
            for i in range(disp.get_n_monitors()):
                mon = disp.get_monitor(i)
                if mon:
                    break
    except Exception:
        mon = None
    if mon is not None:
        return mon.get_geometry()
    scr = Gdk.Screen.get_default()
    r = Gdk.Rectangle()
    r.x, r.y, r.width, r.height = 0, 0, max(scr.get_width(), 800), max(scr.get_height(), 600)
    return r
def spawn(cmd):
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass
def sh(cmd, timeout=3):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""
def icon_pixbuf(name, size):
    theme_ = Gtk.IconTheme.get_default()
    try:
        return theme_.load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
    except GLib.Error:
        try:
            return theme_.load_icon("application-x-executable", size, Gtk.IconLookupFlags.FORCE_SIZE)
        except GLib.Error:
            return None
# ---------------------------------------------------------------- launcher (Start menu)
# Same layout as the Classic Start menu: search on top, a row of category buttons, a grid of apps,
# the user and the power button at the bottom. Opens in the middle of the screen above the bar.
CATS = [("fav", "starred-symbolic", _("Favorites"), None),
        ("all", "view-app-grid-symbolic", _("All apps"), None),
        ("util", "applications-utilities-symbolic", _("Accessories"), {"Utility", "Accessories"}),
        ("gfx", "applications-graphics-symbolic", _("Graphics"), {"Graphics"}),
        ("net", "applications-internet-symbolic", _("Internet"), {"Network", "WebBrowser"}),
        ("media", "applications-multimedia-symbolic", _("Multimedia"), {"AudioVideo", "Audio", "Video"}),
        ("office", "applications-office-symbolic", _("Office"), {"Office"}),
        ("set", "preferences-system-symbolic", _("Settings"), {"Settings"}),
        ("sys", "computer-symbolic", _("System"), {"System"})]
class Launcher(Gtk.Window):
    """Search box + categories + app grid; Enter starts the first match; Esc or losing focus closes it."""
    W, H = 600, 585
    def __init__(self, bar):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.bar = bar
        self.cat = "fav"
        self.set_name("pine-launcher")
        self.get_style_context().add_class("pine-launcher")
        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_keep_above(True)
        self.set_type_hint(Gdk.WindowTypeHint.POPUP_MENU)
        self.set_default_size(self.W, self.H)
        vis = self.get_screen().get_rgba_visual()
        if vis and self.get_screen().is_composited():
            self.set_visual(vis)
            self.set_app_paintable(True)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        box.get_style_context().add_class("pine-launcher-body")
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.set_margin_top(12)
        box.set_margin_bottom(12)
        self.add(box)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.set_border_width(12)
        box.pack_start(inner, True, True, 0)
        self.entry = Gtk.SearchEntry()
        self.entry.set_placeholder_text(_("Search apps"))
        self.entry.connect("search-changed", lambda *_: self.grid.invalidate_filter())
        self.entry.connect("activate", self.run_first)
        inner.pack_start(self.entry, False, False, 0)
        bar_ = Gtk.Box(spacing=4, halign=Gtk.Align.CENTER)
        self.catbtns = {}
        for key, icon, title, _cats in CATS:
            b = Gtk.Button()
            b.add(Gtk.Image.new_from_icon_name(icon, Gtk.IconSize.LARGE_TOOLBAR))
            b.set_relief(Gtk.ReliefStyle.NONE)
            b.set_focus_on_click(False)
            b.set_tooltip_text(title)
            b.get_style_context().add_class("pine-cat")
            b.connect("clicked", lambda _b, k=key: self.pick(k))
            bar_.pack_start(b, False, False, 0)
            self.catbtns[key] = b
        inner.pack_start(bar_, False, False, 0)
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        sw.get_style_context().add_class("pine-grid-frame")
        self.grid = Gtk.FlowBox()
        self.grid.get_style_context().add_class("pine-grid")
        self.grid.set_valign(Gtk.Align.START)
        self.grid.set_min_children_per_line(4)
        self.grid.set_max_children_per_line(4)
        self.grid.set_homogeneous(True)
        self.grid.set_selection_mode(Gtk.SelectionMode.NONE)
        self.grid.set_activate_on_single_click(True)
        self.grid.set_filter_func(self.match)
        self.grid.set_sort_func(lambda a, b: (a.name.lower() > b.name.lower()) - (a.name.lower() < b.name.lower()))
        self.grid.connect("child-activated", lambda _g, child: self.start(child))
        sw.add(self.grid)
        inner.pack_start(sw, True, True, 0)
        foot = Gtk.Box(spacing=8)
        foot.get_style_context().add_class("pine-foot")
        who = Gtk.Box(spacing=8)
        who.pack_start(Gtk.Image.new_from_icon_name("avatar-default-symbolic", Gtk.IconSize.LARGE_TOOLBAR), False, False, 0)
        who.pack_start(Gtk.Label(label=GLib.get_user_name()), False, False, 0)
        foot.pack_start(who, False, False, 4)
        power = Gtk.Button()
        power.add(Gtk.Image.new_from_icon_name("system-shutdown-symbolic", Gtk.IconSize.LARGE_TOOLBAR))
        power.set_relief(Gtk.ReliefStyle.NONE)
        power.set_tooltip_text(_("Power"))
        power.connect("clicked", lambda _b: (self.hide(), spawn(["pine-power"])))
        foot.pack_end(power, False, False, 0)
        inner.pack_start(foot, False, False, 0)
        self.connect("focus-out-event", lambda *_: GLib.timeout_add(120, self.close_if_unfocused))
        self.connect("key-press-event", lambda _w, e: self.hide() if e.keyval == Gdk.KEY_Escape else False)
        self.connect("delete-event", lambda *_: (self.hide(), True)[1])
        self.loaded = False
    def fade(self, step):
        step += 1
        self.set_opacity(min(1.0, 1 - (1 - step / 10) ** 3))     # ease out, 10 frames of 18 ms
        if step < 10:
            GLib.timeout_add(18, self.fade, step)
        return False
    def watch_outside(self):
        """A click anywhere else (another window, the desktop, the bar) moves the focus away: close then.
        (The focus-out signal alone is not sent when the window never got the focus.)"""
        if not self.get_visible():
            return False
        gw = self.get_window()
        if gw is not None and time.monotonic() - self.opened > 0.8:
            try:
                if x11.active_window() != gw.get_xid():
                    self.hide()
                    return False
            except Exception:
                pass
        return True
    def close_if_unfocused(self):
        if self.get_visible() and not self.is_active():
            self.hide()
        return False
    def pick(self, key):
        self.cat = key
        for k, b in self.catbtns.items():
            ctx = b.get_style_context()
            (ctx.add_class if k == key else ctx.remove_class)("sel")
        self.entry.set_text("")
        self.grid.invalidate_filter()
    def fill(self):
        for child in self.grid.get_children():
            self.grid.remove(child)
        for app in Gio.AppInfo.get_all():
            if not app.should_show():
                continue
            child = Gtk.FlowBoxChild()
            child.app, child.name = app, app.get_display_name() or ""
            try:
                child.cats = set((app.get_categories() or "").split(";"))
            except (AttributeError, TypeError):
                child.cats = set()
            v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            v.set_border_width(8)
            img = Gtk.Image.new_from_gicon(app.get_icon() or Gio.ThemedIcon.new("application-x-executable"), Gtk.IconSize.DIALOG)
            img.set_pixel_size(40)
            v.pack_start(img, False, False, 0)
            lab = Gtk.Label(label=child.name)
            lab.set_ellipsize(Pango.EllipsizeMode.END)
            lab.set_max_width_chars(14)
            v.pack_start(lab, False, False, 0)
            child.add(v)
            self.grid.add(child)
        self.grid.show_all()
    def pins(self):
        ids = set()
        for p in self.bar.cfg["pins"]:
            ids.add(p if p.endswith(".desktop") else p + ".desktop")
        return ids
    def match(self, child):
        q = self.entry.get_text().strip().lower()
        if q:
            return q in child.name.lower() or q in (child.app.get_id() or "").lower() or q in (child.app.get_description() or "").lower()
        if self.cat == "all":
            return True
        if self.cat == "fav":
            return (child.app.get_id() or "") in self.pins()
        want = next(c[3] for c in CATS if c[0] == self.cat)
        return bool(child.cats & want)
    def visible_rows(self):
        return [r for r in self.grid.get_children() if r.get_child_visible() and self.match(r)]
    def run_first(self, *_):
        rows = self.visible_rows()
        if rows:
            self.start(sorted(rows, key=lambda r: r.name.lower())[0])
    def start(self, row):
        self.hide()
        try:
            row.app.launch([], None)
        except GLib.Error:
            pass
    def toggle(self):
        if self.get_visible():
            self.hide()
            return
        if not self.loaded:
            self.fill()
            self.loaded = True
        self.pick("fav")
        if not self.visible_rows():
            self.pick("all")
        wa = monitor_geometry()
        x = wa.x + (wa.width - self.W) // 2           # always in the middle
        y = wa.y + wa.height - self.H - 6 if self.bar.cfg["pos"] == "bottom" else wa.y + 6
        self.move(x, y)
        if self.bar.smooth:
            self.set_opacity(0)          # fades in while the compositor lifts it
        self.show_all()
        self.present()
        if self.bar.smooth:
            self.fade(0)
        self.entry.grab_focus()
        self.opened = time.monotonic()
        GLib.timeout_add(250, self.watch_outside)
        # opened from the Windows key (a signal, no click) the window manager may not give it the focus
        GLib.timeout_add(150, lambda: spawn(["wmctrl", "-i", "-a", hex(self.get_window().get_xid())]) or False)
# ---------------------------------------------------------------- tray icons (StatusNotifierItem)
WATCHER_XML = """<node><interface name="org.kde.StatusNotifierWatcher">
<method name="RegisterStatusNotifierItem"><arg type="s" name="service" direction="in"/></method>
<method name="RegisterStatusNotifierHost"><arg type="s" name="service" direction="in"/></method>
<property name="RegisteredStatusNotifierItems" type="as" access="read"/>
<property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
<property name="ProtocolVersion" type="i" access="read"/>
<signal name="StatusNotifierItemRegistered"><arg type="s"/></signal>
<signal name="StatusNotifierItemUnregistered"><arg type="s"/></signal>
<signal name="StatusNotifierHostRegistered"/>
</interface></node>"""
SNI = "org.kde.StatusNotifierItem"
class TrayHost:
    """The tray of the Modern taskbar: apps that show an icon (network, bluetooth, chat, backup...) register
    with the StatusNotifierWatcher this program owns, and appear as buttons. Click = Activate, middle click =
    SecondaryActivate, right click = ContextMenu.
    shortcut: the app's own context menu only (no dbusmenu drawing), and no old XEmbed tray icons;
    upgrade by drawing com.canonical.dbusmenu if an app has a menu but no ContextMenu."""
    def __init__(self, on_change):
        self.on_change = on_change
        self.items = {}               # "service/path" -> {"service","path","props","watch","sub"}
        self.conn = None
        try:
            self.conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
            info = Gio.DBusNodeInfo.new_for_xml(WATCHER_XML).interfaces[0]
            self.conn.register_object("/StatusNotifierWatcher", info, self.method_call, self.get_property, None)
            Gio.bus_own_name_on_connection(self.conn, "org.kde.StatusNotifierWatcher", Gio.BusNameOwnerFlags.NONE, None, None)
        except GLib.Error:
            self.conn = None          # no session bus, or another tray owns the name: no tray icons here
    def method_call(self, conn, sender, _path, _iface, method, params, invocation):
        arg = params.unpack()[0]
        if method == "RegisterStatusNotifierItem":
            service, path = (sender, arg) if arg.startswith("/") else (arg, "/StatusNotifierItem")
            self.add(service, path)
            conn.emit_signal(None, "/StatusNotifierWatcher", "org.kde.StatusNotifierWatcher",
                             "StatusNotifierItemRegistered", GLib.Variant("(s)", (service + path,)))
        invocation.return_value(None)
    def get_property(self, _conn, _sender, _path, _iface, prop):
        if prop == "RegisteredStatusNotifierItems":
            return GLib.Variant("as", list(self.items))
        if prop == "IsStatusNotifierHostRegistered":
            return GLib.Variant("b", True)
        return GLib.Variant("i", 0)
    def add(self, service, path):
        key = service + path
        if key in self.items:
            return
        item = {"service": service, "path": path, "props": {}}
        item["watch"] = Gio.bus_watch_name_on_connection(self.conn, service, Gio.BusNameWatcherFlags.NONE, None,
                                                         lambda *_a, k=key: self.remove(k))
        item["sub"] = self.conn.signal_subscribe(service, SNI, None, path, None, Gio.DBusSignalFlags.NONE,
                                                 lambda *_a, k=key: self.refresh(k))
        self.items[key] = item
        self.refresh(key)
    def remove(self, key):
        item = self.items.pop(key, None)
        if item:
            Gio.bus_unwatch_name(item["watch"])
            self.conn.signal_unsubscribe(item["sub"])
            self.on_change()
    def refresh(self, key):
        item = self.items.get(key)
        if not item:
            return
        def done(conn, res):
            try:
                props = conn.call_finish(res).unpack()[0]
            except GLib.Error:
                return
            if key in self.items:
                item["props"] = props
                self.on_change()
        self.conn.call(item["service"], item["path"], "org.freedesktop.DBus.Properties", "GetAll",
                       GLib.Variant("(s)", (SNI,)), GLib.VariantType("(a{sv})"), Gio.DBusCallFlags.NONE, 2000, None, done)
    def pixbuf(self, props, size):
        """The item's icon: a theme icon by name, else its own picture (ARGB, the biggest that fits)."""
        path = props.get("IconThemePath")
        if path:
            Gtk.IconTheme.get_default().append_search_path(path)
        name = props.get("IconName")
        if name:
            try:
                return Gtk.IconTheme.get_default().load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
            except GLib.Error:
                pass
        pics = props.get("IconPixmap") or []
        if pics:
            w, h, data = min(pics, key=lambda p: (p[0] < size, abs(p[0] - size)))
            argb = bytearray(data)
            rgba = bytearray(len(argb))
            rgba[0::4], rgba[1::4], rgba[2::4], rgba[3::4] = argb[1::4], argb[2::4], argb[3::4], argb[0::4]
            pb = GdkPixbuf.Pixbuf.new_from_bytes(GLib.Bytes.new(bytes(rgba)), GdkPixbuf.Colorspace.RGB, True, 8, w, h, w * 4)
            return pb.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
        return icon_pixbuf("application-x-executable", size)
    def call(self, item, method, x, y):
        self.conn.call(item["service"], item["path"], SNI, method, GLib.Variant("(ii)", (int(x), int(y))),
                       None, Gio.DBusCallFlags.NONE, 2000, None, None)
# ---------------------------------------------------------------- the bar
class Bar(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.cfg = bar_cfg()
        self.stats = Stats()
        self.smooth = theme.motion_now() == "smooth"
        self.polling = False
        self.launcher = None
        self.last_strut = None
        self.last_t = time.monotonic()
        self.widgets = {}                  # name -> dict of things to update
        self.tray = TrayHost(self.fill_tray)
        self.set_title("Pine Bar")
        self.set_name("pine-bar")
        self.get_style_context().add_class("pine-bar")
        self.set_decorated(False)
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_keep_above(True)
        self.set_type_hint(Gdk.WindowTypeHint.DOCK)
        self.stick()
        self.provider = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_USER + 50)    # above the theme's own ~/.config/gtk-3.0/gtk.css
        screen = self.get_screen()
        vis = screen.get_rgba_visual()
        self.glass = bool(vis and screen.is_composited())
        if self.glass:
            self.set_visual(vis)
            self.set_app_paintable(True)
        disp = Gdk.Display.get_default()
        for sig in ("monitor-added", "monitor-removed"):
            disp.connect(sig, lambda *_: self.screen_changed())
        screen.connect("size-changed", lambda *_: self.screen_changed())
        screen.connect("monitors-changed", lambda *_: self.screen_changed())
        self.connect("realize", self.set_struts)
        self.connect("size-allocate", lambda *_: GLib.idle_add(self.place))
        self.build()
        GLib.timeout_add(1000, self.tick)
        GLib.timeout_add(700, self.refresh_apps_tick)
        self.cfg_stamp = self.stamp()
        GLib.timeout_add(1500, self.watch_config)
    def screen_changed(self):
        """A screen was plugged in or out, or the resolution changed: put the bar on the main screen again."""
        if getattr(self, "pending", False):
            return
        self.pending = True
        def go():
            self.pending = False
            self.last_strut = None
            try:
                self.place()
                if self.launcher is not None and self.launcher.get_visible():
                    self.launcher.hide()
            except Exception:
                pass
            return False
        GLib.timeout_add(600, go)         # the screens settle first
    # ---- config reload
    def stamp(self):
        try:
            return os.stat(CONFIG).st_mtime
        except OSError:
            return 0
    def watch_config(self):
        s = self.stamp()
        if s != self.cfg_stamp:
            self.cfg_stamp = s
            new = bar_cfg()
            if load().get("layout", {}).get("taskbar", "classic") != "modern":
                Gtk.main_quit()
                return False
            self.cfg = new
            try:
                self.build()
            except Exception as ex:          # a broken setting must not stop the bar
                print("pine-bar: build:", ex, file=sys.stderr)
        return True
    # ---- geometry
    def monitor_area(self):
        return monitor_geometry()
    def place(self):
        g = self.monitor_area()
        w, h = self.get_size()
        floating = self.cfg["style"] == "floating"
        if not floating:
            self.set_size_request(g.width, -1)
            w = g.width
        x = g.x + (g.width - w) // 2
        gap = GAP if floating else 0
        y = g.y + g.height - h - gap if self.cfg["pos"] == "bottom" else g.y + gap
        self.move(x, y)
        self.set_struts(None, h + gap)
        return False
    def set_struts(self, _w, height=None):
        gw = self.get_window()
        if gw is None:
            return
        g = self.monitor_area()
        height = height or self.get_allocated_height() + (GAP if self.cfg["style"] == "floating" else 0)
        scr = Gdk.Screen.get_default()
        full_h = scr.get_height()
        x0, x1 = g.x, g.x + g.width - 1
        # left, right, top, bottom; left/right start-end y; top start-end x; bottom start-end x
        if self.cfg["pos"] == "bottom":
            v = [0, 0, 0, full_h - g.y - g.height + height, 0, 0, 0, 0, 0, 0, x0, x1]
        else:
            v = [0, 0, g.y + height, 0, 0, 0, 0, 0, x0, x1, 0, 0]
        if v == self.last_strut:
            return
        self.last_strut = v
        # xprop is the dependable way to set a 32-bit list property
        spawn(["xprop", "-id", str(gw.get_xid()), "-f", "_NET_WM_STRUT_PARTIAL", "32c",
               "-set", "_NET_WM_STRUT_PARTIAL", ",".join(map(str, v))])
    # ---- building
    def build(self):
        mode, accent = pine_look()
        self.accent = hex_rgb(accent)
        self.provider.load_from_data(css(self.cfg["style"] == "floating", self.cfg["pos"]).encode())
        old = self.get_child()
        if old:
            self.remove(old)
        self.widgets = {}
        body = Gtk.Box(spacing=2)
        ctx = body.get_style_context()
        ctx.add_class("pine-bar-body")
        if not self.glass:
            ctx.add_class("solid")
        body.set_border_width(4)
        self.body = body
        for name in self.cfg["widgets"]:
            getattr(self, "w_" + name)(body)
        outer = Gtk.Box()
        pad = 0 if self.cfg["style"] == "full" else 0
        outer.pack_start(body, True, True, pad)
        self.add(outer)
        self.show_all()
        self.set_size_request(-1, self.cfg["icon"] + 20)
        self.place()
        GLib.idle_add(self.place)
        self.refresh_apps()
        self.update_stats()
    def flat(self, child, on_click, tip=None):
        b = Gtk.Button()
        b.add(child)
        b.set_relief(Gtk.ReliefStyle.NONE)
        b.set_focus_on_click(False)
        if on_click:
            b.connect("clicked", lambda *_: on_click())
        if tip:
            b.set_tooltip_text(tip)
        return b
    def sep(self, body):
        s = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)
        s.get_style_context().add_class("sep")
        body.pack_start(s, False, False, 4)
    def w_start(self, body):
        img = Gtk.Image.new_from_icon_name("pine-logo", Gtk.IconSize.LARGE_TOOLBAR)
        img.set_pixel_size(self.cfg["icon"] - 6)
        body.pack_start(self.flat(img, self.toggle_launcher, _("Start")), False, False, 0)
        self.sep(body)
    def w_spacer(self, body):
        body.pack_start(Gtk.Box(), True, True, 0)
    def w_apps(self, body):
        box = Gtk.Box(spacing=2)
        self.widgets["apps"] = {"box": box, "buttons": {}}
        body.pack_start(box, False, False, 0)
    def w_stat(self, body, key, title):
        box = Gtk.Box(spacing=6)
        graph = Graph(self.stats.hist[key], self.accent)
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        t = Gtk.Label(label=title, xalign=0)
        t.get_style_context().add_class("stat-title")
        v = Gtk.Label(label="--", xalign=0)
        v.get_style_context().add_class("stat")
        v.set_width_chars(22 if key == "net" else 5)      # a fixed width: the bar must not twitch as numbers change
        col.pack_start(t, False, False, 0)
        col.pack_start(v, False, False, 0)
        box.pack_start(graph, False, False, 0)
        box.pack_start(col, False, False, 0)
        cmd = {"cpu": ["pine-taskmgr"], "ram": ["pine-taskmgr"], "net": ["pine-settings", "network"],
               "temp": ["pine-taskmgr"]}[key]
        body.pack_start(self.flat(box, lambda: spawn(cmd)), False, False, 0)
        self.widgets[key] = {"label": v, "graph": graph}
    def w_cpu(self, body):
        self.w_stat(body, "cpu", "CPU")
    def w_ram(self, body):
        self.w_stat(body, "ram", "RAM")
    def w_net(self, body):
        self.w_stat(body, "net", _("NET"))
    def w_temp(self, body):
        self.w_stat(body, "temp", _("TEMP"))
    def w_status(self, body):
        """Network, volume and battery icons in one button: the same as the Classic taskbar (click: Quick Settings)."""
        row = Gtk.Box(spacing=10)
        imgs = {}
        for k, name in (("net", "network-offline-symbolic"), ("vol", "audio-volume-medium-symbolic"),
                        ("bat", "battery-good-symbolic")):
            imgs[k] = Gtk.Image.new_from_icon_name(name, Gtk.IconSize.LARGE_TOOLBAR)
            row.pack_start(imgs[k], False, False, 0)
        b = self.flat(row, lambda: spawn(["pine-quick", "qs"]))
        b.add_events(Gdk.EventMask.SCROLL_MASK)
        b.connect("scroll-event", lambda _b, e: spawn(["pine-quick", "volume", "up" if e.direction == Gdk.ScrollDirection.UP else "down"]))
        body.pack_start(b, False, False, 0)
        self.widgets["status"] = {"imgs": imgs, "bat": row}
        self.status_poll()
    def w_tray(self, body):
        box = Gtk.Box(spacing=0)
        body.pack_start(box, False, False, 0)
        self.widgets["tray"] = {"box": box}
        self.fill_tray()
    def fill_tray(self):
        w = self.widgets.get("tray")
        if not w:
            return
        box = w["box"]
        for c in box.get_children():
            box.remove(c)
        size = max(16, self.cfg["icon"] // 2 + 4)
        for item in self.tray.items.values():
            props = item["props"]
            if not props or props.get("Status") == "Passive":
                continue
            pb = self.tray.pixbuf(props, size)
            img = Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Image()
            b = self.flat(img, None, props.get("Title") or props.get("Id") or "")
            b.connect("button-press-event", self.tray_click, item)
            box.pack_start(b, False, False, 0)
        box.show_all()
    def tray_click(self, _b, ev, item):
        method = {1: "Activate", 2: "SecondaryActivate", 3: "ContextMenu"}.get(ev.button)
        if method:
            self.tray.call(item, method, ev.x_root, ev.y_root)
        return True
    def w_clock(self, body):
        lab = Gtk.Label(label="")
        lab.set_justify(Gtk.Justification.CENTER)
        lab.get_style_context().add_class("clock")
        body.pack_start(self.flat(lab, lambda: spawn(["pine-quick", "nc"])), False, False, 0)
        self.widgets["clock"] = {"label": lab}
    def w_notif(self, body):
        img = Gtk.Image.new_from_icon_name("preferences-system-notifications-symbolic", Gtk.IconSize.LARGE_TOOLBAR)
        body.pack_start(self.flat(img, lambda: spawn(["pine-quick", "nc"]), _("Notifications")), False, False, 0)
    # ---- launcher
    def toggle_launcher(self):
        if self.launcher is None:
            self.launcher = Launcher(self)
        self.launcher.toggle()
    # ---- apps: pinned launchers plus the running windows
    def pinned(self):
        out = []
        for pid in self.cfg["pins"]:
            try:
                out.append(Gio.DesktopAppInfo.new(pid if pid.endswith(".desktop") else pid + ".desktop"))
            except TypeError:          # not installed (any more)
                pass
        return out
    def refresh_apps_tick(self):
        try:
            self.refresh_apps()
        except Exception as ex:       # a window that vanished while it was read: try again next time (a timer that raises stops for good)
            print("pine-bar: apps:", ex, file=sys.stderr)
        return True
    def refresh_apps(self):
        w = self.widgets.get("apps")
        if not w:
            return
        try:
            wins = x11.app_windows(all_desktops=True)
            active = x11.active_window()
        except Exception:
            return
        # a signature of the state: rebuild only when it changed (no flicker)
        sig = (tuple(wins), active, tuple(x11.minimized(win) for win in wins), tuple(self.cfg["pins"]),
               self.cfg["icon"])
        if sig == w.get("sig"):
            return
        w["sig"] = sig
        box = w["box"]
        for c in box.get_children():
            box.remove(c)
        old_keys, fresh = w.get("keys"), {}
        size = self.cfg["icon"]
        used = set()
        entries = []
        for app in self.pinned():
            wm = (app.get_startup_wm_class() or "").lower()
            mine = [win for win in wins if win not in used and wm and wm in wclass(win)]
            if not mine:       # fall back on the executable name
                exe = os.path.basename((app.get_executable() or "")).lower()
                mine = [win for win in wins if win not in used and exe and exe in wclass(win)]
            used.update(mine)
            entries.append((app, mine, None))
        for win in wins:
            if win not in used:
                entries.append((None, [win], win))
        for app, mine, loose in entries:
            if app is not None:
                gicon = app.get_icon()
                img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.DND) if gicon else Gtk.Image()
                img.set_pixel_size(size)
                title = app.get_display_name()
            else:
                pb = x11.icon(loose, size)
                img = Gtk.Image.new_from_pixbuf(pb) if pb else Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DND)
                img.set_pixel_size(size)
                title = x11.title(loose) or ""
            b = self.flat(img, None, title)
            ctx = b.get_style_context()
            if mine:
                ctx.add_class("running")
                if active in mine:
                    ctx.add_class("active")
            b.connect("button-press-event", self.app_click, app, list(mine))
            key = (app.get_id() if app else None) or ("w%d" % loose)
            fresh[key] = 1
            if self.smooth and old_keys is not None and key not in old_keys:
                # a new app: its button slides open instead of popping in
                rv = Gtk.Revealer()
                rv.set_transition_type(Gtk.RevealerTransitionType.SLIDE_RIGHT)
                rv.set_transition_duration(320)
                rv.add(b)
                rv.set_reveal_child(False)
                box.pack_start(rv, False, False, 0)
                rv.show_all()
                GLib.timeout_add(30, lambda r=rv: r.set_reveal_child(True) and False)
            else:
                box.pack_start(b, False, False, 0)
        w["keys"] = fresh
        box.show_all()
    def app_click(self, _b, ev, app, wins):
        if ev.button == 1:
            if not wins:
                if app:
                    try:
                        app.launch([], None)
                    except GLib.Error:
                        pass
                return True
            win = wins[0]
            if x11.active_window() == win and not x11.minimized(win):
                spawn(["xdotool", "windowminimize", str(win)])
            else:
                spawn(["wmctrl", "-i", "-a", hex(win)])
            return True
        if ev.button == 2 and app:
            try:
                app.launch([], None)
            except GLib.Error:
                pass
            return True
        if ev.button == 3:
            self.app_menu(ev, app, wins)
            return True
        return False
    def app_menu(self, ev, app, wins):
        m = Gtk.Menu()
        if app:
            pinned = (app.get_id() or "") in self.cfg["pins"] or (app.get_id() or "")[:-8] in self.cfg["pins"]
            it = Gtk.MenuItem(label=_("Unpin from taskbar") if pinned else _("Pin to taskbar"))
            it.connect("activate", lambda *_: self.set_pin(app.get_id(), not pinned))
            m.append(it)
        for win in wins:
            it = Gtk.MenuItem(label=_("Close window") if len(wins) == 1 else _("Close: ") + (x11.title(win) or ""))
            it.connect("activate", lambda _i, w=win: spawn(["wmctrl", "-i", "-c", hex(w)]))
            m.append(it)
        if not m.get_children():
            return
        m.show_all()
        m.popup_at_pointer(ev)
    def set_pin(self, app_id, on):
        cfg = load()
        b = dict(cfg.get("bar") or {})
        pins = [p for p in bar_cfg(cfg)["pins"] if p != app_id and p + ".desktop" != app_id]
        if on:
            pins.append(app_id)
        b["pins"] = pins
        cfg["bar"] = b
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        with open(CONFIG + ".tmp", "w") as f:
            json.dump(cfg, f, indent=2)
        os.replace(CONFIG + ".tmp", CONFIG)
    # ---- the second tick: numbers and clock
    def tick(self):
        now = time.monotonic()
        dt, self.last_t = now - self.last_t, now
        try:
            self.stats.sample(dt)
            self.update_stats()
        except Exception as ex:
            print("pine-bar: stats:", ex, file=sys.stderr)
        return True
    def update_stats(self):
        s, w = self.stats, self.widgets
        if "cpu" in w:
            w["cpu"]["label"].set_text(f"{s.cpu:.0f}%")
            w["cpu"]["graph"].queue_draw()
        if "ram" in w:
            w["ram"]["label"].set_text(f"{s.ram:.0f}%")
            w["ram"]["graph"].queue_draw()
        if "net" in w:
            w["net"]["label"].set_text(f"↓{rate(s.down)}  ↑{rate(s.up)}")
            w["net"]["graph"].queue_draw()
        if "temp" in w:
            w["temp"]["label"].set_text(f"{s.temp:.0f} °C" if s.temp else "--")
            w["temp"]["graph"].queue_draw()
        if "clock" in w:
            w["clock"]["label"].set_text(time.strftime("%H:%M\n%Y.%m.%d."))
        if "status" in w and int(time.time()) % 8 == 0:
            self.status_poll()
    def status_poll(self):
        """Ask NetworkManager and the sound server in a thread (they are slow), then show the icons."""
        if self.polling:
            return
        self.polling = True
        def work():
            import system as S
            try:
                data = (S.network(), S.volume(), S.battery())
            except Exception:
                data = None
            GLib.idle_add(self.status_show, data)
        threading.Thread(target=work, daemon=True).start()
    def status_show(self, data):
        self.polling = False
        w = self.widgets.get("status")
        if not w or not data:
            return False
        net, v, bat = data
        theme_ = Gtk.IconTheme.get_default()
        def pick(*names):
            return next((n for n in names if theme_.has_icon(n)), names[-1])
        if net["airplane"]:
            n = pick("airplane-mode-symbolic", "network-offline-symbolic")
        elif net["type"] == "wifi":
            sig = net["signal"]
            n = pick("network-wireless-signal-excellent-symbolic" if sig > 75 else "network-wireless-signal-good-symbolic" if sig > 50
                     else "network-wireless-signal-ok-symbolic" if sig > 25 else "network-wireless-signal-weak-symbolic",
                     "network-wireless-symbolic")
        elif net["type"] == "ethernet":
            n = "network-wired-symbolic"
        else:
            n = pick("network-offline-symbolic", "network-wired-disconnected-symbolic")
        pct, muted = (v if isinstance(v, tuple) else (v, False)) if v is not None else (0, True)
        vol = "audio-volume-muted-symbolic" if muted or not pct else "audio-volume-low-symbolic" if pct < 34             else "audio-volume-medium-symbolic" if pct < 67 else "audio-volume-high-symbolic"
        w["imgs"]["net"].set_from_icon_name(n, Gtk.IconSize.LARGE_TOOLBAR)
        w["imgs"]["vol"].set_from_icon_name(vol, Gtk.IconSize.LARGE_TOOLBAR)
        if bat:
            level, state = bat
            lvl = "full" if level > 90 else "good" if level > 55 else "low" if level > 20 else "caution"
            w["imgs"]["bat"].set_from_icon_name(f"battery-{lvl}{'-charging' if state == 'charging' else ''}-symbolic",
                                                Gtk.IconSize.LARGE_TOOLBAR)
        w["imgs"]["bat"].set_visible(bool(bat))
        return False
# ---------------------------------------------------------------- start / stop (--ensure)
def running(name):
    return subprocess.run(["pgrep", "-u", str(os.getuid()), "-f", name], capture_output=True).returncode == 0
def ensure():
    modern = (load().get("layout") or {}).get("taskbar", "classic") == "modern"
    if modern:
        if subprocess.run(["pgrep", "-u", str(os.getuid()), "-fx", "xfce4-panel"], capture_output=True).returncode == 0:
            try:
                subprocess.run(["xfce4-panel", "--quit"], capture_output=True, timeout=5)
            except subprocess.TimeoutExpired:
                subprocess.run(["pkill", "-u", str(os.getuid()), "-fx", "xfce4-panel"], capture_output=True)
        if not running("pine-bar/bar.py --run"):
            for _ in range(20):      # the see-through bar needs the compositor to be up first
                if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "picom"], capture_output=True).returncode == 0:
                    break
                time.sleep(0.3)
            subprocess.Popen([sys.executable, os.path.abspath(__file__), "--run"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        subprocess.run(["pkill", "-u", str(os.getuid()), "-f", "pine-bar/bar.py --run"], capture_output=True)
        if subprocess.run(["pgrep", "-u", str(os.getuid()), "-fx", "xfce4-panel"], capture_output=True).returncode != 0:
            subprocess.Popen(["xfce4-panel"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
def main():
    if "--run" in sys.argv:
        bar = Bar()
        bar.connect("destroy", Gtk.main_quit)
        # the Windows key (pine-startguard popup) opens or closes the Start menu
        GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1, lambda: bar.toggle_launcher() or True)
        Gtk.main()
    else:
        ensure()
if __name__ == "__main__":
    main()
