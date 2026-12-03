#!/usr/bin/python3
"""Pine OS look: dark or light mode with an accent color, for the whole desktop.

One place for the Pine colors. Used by Pine Settings (Personalization) and at build time:
    python3 theme.py --write-themes DIR    writes the Pine-Dark and Pine-Light GTK themes
                                           with the default accent (build: /usr/share/themes)
    python3 theme.py --write-gtk4 FILE     writes the GTK 4 colors, default accent
                                           (build: /etc/skel/.config/gtk-4.0/gtk.css)
    python3 theme.py --write-picom FILE    writes the compositor settings, animations on
                                           (build: /etc/xdg/picom.conf)
The colors are two real GTK themes (Adwaita + Pine colors), not a user gtk.css: running
GTK 3 apps re-read their theme when the theme name changes, but never re-read gtk.css.
What a change touches:
  - ~/.local/share/themes/Pine-*   the two themes with the user's accent color
  - xsettings                      GTK theme (Pine-Dark / Pine-Light), icon theme (Pine / Pine-Light)
  - xfce4-panel                    the taskbar's own dark-mode switch
  - GNOME interface settings       dark / light for GTK 4 / libadwaita apps (via the portal)
  - ~/.config/gtk-4.0/gtk.css      Pine colors and accent for GTK 4 apps (App Store too)
  - docklike plugin                the line under running apps on the taskbar
No GTK import here, so this also runs without a display.
"""
import json
import os
import re
import subprocess
import sys
import time
from string import Template

DEFAULT_ACCENT = "#3ccf7d"
DEFAULT_MODE = "dark"
# Raise when the generated themes change: users with their own accent color have their own
# copy (~/.local/share/themes), which sign-in then writes again (pine-settings --apply)
THEME_VERSION = 10   # 2: see-through selection box, title bar buttons like the frames
                        # 3: picom: corner pop-ups, no desktop search box
                        # 4: notifications like Pine Settings; picom: Quick Settings animate themselves

PALETTES = {
    "dark": {
        "bg": "#0b1215", "base": "#0f171b", "raised": "#111a1e",
        "fg": "#f2f4f3", "fg2": "#c9d3ce", "muted": "#8a9a93",
        "line": "rgba(255, 255, 255, 0.08)", "hover": "rgba(255, 255, 255, 0.07)",
        "hover_soft": "rgba(255, 255, 255, 0.05)", "press": "rgba(255, 255, 255, 0.04)",
        "panel": "rgba(11, 18, 21, 0.94)", "panel_line": "rgba(255, 255, 255, 0.07)",
        "panel_hover": "rgba(255, 255, 255, 0.09)", "divider": "rgba(255, 255, 255, 0.12)",
        "slider": "rgba(255, 255, 255, 0.18)",
        "gtk_theme": "Pine-Dark", "base_theme": "Adwaita-dark", "base_css": "gtk-contained-dark.css",
        "icon_theme": "Pine", "scheme": "prefer-dark", "panel_dark": "true",
        # title bar buttons: the same colors as the window frames (tools/gen-xfwm4-theme.py)
        "titlebtn": "#242b2e", "titlebtn_hover": "#343b3e", "titlebtn_press": "#42494c",
        "titlebtn_backdrop": "#161d20", "glyph": "#f2f4f3", "glyph_backdrop": "#78847f",
    },
    "light": {
        "bg": "#f3f5f4", "base": "#ffffff", "raised": "#ffffff",
        "fg": "#14201b", "fg2": "#2f3d37", "muted": "#5e6e67",
        "line": "rgba(0, 0, 0, 0.10)", "hover": "rgba(0, 0, 0, 0.06)",
        "hover_soft": "rgba(0, 0, 0, 0.04)", "press": "rgba(0, 0, 0, 0.08)",
        "panel": "rgba(243, 245, 244, 0.95)", "panel_line": "rgba(0, 0, 0, 0.08)",
        "panel_hover": "rgba(0, 0, 0, 0.07)", "divider": "rgba(0, 0, 0, 0.14)",
        "slider": "rgba(0, 0, 0, 0.25)",
        "gtk_theme": "Pine-Light", "base_theme": "Adwaita", "base_css": "gtk-contained.css",
        "icon_theme": "Pine-Light", "scheme": "prefer-light", "panel_dark": "false",
        "titlebtn": "#e0e4e2", "titlebtn_hover": "#d2d6d4", "titlebtn_press": "#c4c8c6",
        "titlebtn_backdrop": "#eaedeb", "glyph": "#14201b", "glyph_backdrop": "#8c9692",
    },
}

# ---------------------------------------------------------------- styles
# A style is how things are shaped and filled; dark / light mode and the accent color work in both.
#   pine   the original Pine look: flat, 5 px corners
#   glass  Liquid Glass, like iOS and macOS: see-through surfaces blurred behind (when the compositor can
#          blur: with a GPU), big soft corners, thin light edges, a soft glow of light on the top edge
STYLES = ("pine", "glass")
STYLE_RADIUS = {"pine": 5, "glass": 6}       # glass: small corners, flat and modern
GLASS_TINT = {"dark": (22, 28, 40), "light": (246, 249, 255)}


def saved_style():
    """The saved style, "pine" or "glass" (~/.config/pine/settings.json)."""
    try:
        with open(os.path.join(_config_dir(), "pine", "settings.json")) as f:
            style = json.load(f).get("style")
    except (OSError, ValueError, AttributeError):
        return "pine"
    return style if style in STYLES else "pine"


from barcfg import soft_gl  # noqa: E402  (shared with the Modern bar)


def glass_surfaces(mode):
    """Palette entries of Liquid Glass: the tint of the mode at different opacities. (Window, view and
    raised stay solid here: GTK 3 apps cannot be see-through; GTK 4 gets its own, see adw().)"""
    r, g, b = GLASS_TINT.get(mode, GLASS_TINT["dark"])
    dark = mode != "light"
    more = .24 if soft_gl() else 0              # no blur behind: be denser so text stays readable
    a = lambda x: f"rgba({r}, {g}, {b}, {min(.97, x + more):.2f})"   # noqa: E731
    edge = "rgba(255, 255, 255, 0.16)" if dark else "rgba(0, 0, 0, 0.09)"
    return {"surface": a(.62), "popover": a(.86), "sidebar": a(.46), "dialog": a(.90), "panel": a(.70),
            "card": f"rgba(255, 255, 255, {.08 if dark else .5})",
            "card_hover": f"rgba(255, 255, 255, {.13 if dark else .7})",
            "line": edge, "panel_line": edge,
            "btn": f"rgba(255, 255, 255, {.12 if dark else .55})",
            "btn_hover": f"rgba(255, 255, 255, {.2 if dark else .75})",
            "btn_press": f"rgba(255, 255, 255, {.28 if dark else .9})",
            "window": a(.60), "view": a(.42)}


def shape_css(css):
    """The corners of the style: every 5 px corner of the Pine look becomes the style's radius."""
    r = STYLE_RADIUS[saved_style()]
    if r == 5:
        return css
    return re.sub(r"border(?:-[a-z]+){0,2}-radius:[^;}]*",
                  lambda m: m.group(0).replace("5px", f"{r}px"), css)


GTK3_TEMPLATE = Template("""\
/* $gtk_theme: Pine OS colors on top of $base_theme ($mode mode, accent $accent).
   Generated by Pine Settings (theme.py) - changes made here are replaced there. */
@import url("resource:///org/gtk/libgtk/theme/Adwaita/$base_css");

@define-color pine_accent $accent;
@define-color pine_accent_dark $accent_dark;
@define-color pine_on_accent $on_accent;
@define-color pine_bg $bg;
@define-color pine_base $base;
@define-color pine_raised $raised;

/* Window and view backgrounds */
window.background, .background { background-color: @pine_bg; }
.view, iconview, treeview.view, textview text, list, .sidebar, placessidebar list { background-color: @pine_base; }
headerbar, .titlebar { background-color: @pine_bg; background-image: none; }
menu, .menu, popover, .popover { background-color: @pine_raised; }

/* Accent color */
*:selected, *:selected:focus, selection,
treeview.view:selected, iconview:selected, list row:selected, placessidebar row:selected {
  background-color: @pine_accent; color: @pine_on_accent;
}
button.suggested-action { background-image: none; background-color: @pine_accent; border-color: @pine_accent_dark; color: @pine_on_accent; }
switch:checked { background-color: @pine_accent; border-color: @pine_accent_dark; }
check:checked, radio:checked { background-image: none; background-color: @pine_accent; border-color: @pine_accent_dark; color: @pine_on_accent; }
scale highlight, progressbar progress, levelbar block.filled { background-image: none; background-color: @pine_accent; border-color: @pine_accent_dark; }
entry:focus, spinbutton:focus { border-color: @pine_accent; box-shadow: inset 0 0 0 1px @pine_accent; }
*:link { color: $link; }
/* Programs that ask the theme for its colors by name (Alt+Tab, Files) get the Pine accent
   too, not Adwaita's blue */
@define-color theme_selected_bg_color $accent;
@define-color theme_selected_fg_color $on_accent;
@define-color selected_bg_color $accent;
@define-color selected_fg_color $on_accent;

/* Selection box (holding the left mouse button and dragging, on the desktop and in Files):
   a faint accent tint with a thin accent line, so what is underneath stays visible.
   Nemo draws the box with its view's style plus the "rubberband" class, so this must beat
   the ".view" background above (it made the box a solid dark rectangle). */
.view.rubberband, .rubberband, rubberband, iconview rubberband, treeview.view rubberband,
flowbox rubberband, .nemo-desktop.rubberband, .nemo-desktop .rubberband {
  background-color: alpha($accent, 0.16);
  border: 1px solid alpha($accent, 0.85);
  border-radius: 0;
}

/* Title bar buttons of apps that draw their own title bar: exactly like the Pine window
   frames (24 px grey squares, 5 px corners, 10 px apart, the same thin glyphs from the Pine
   icon theme, faded when the window is not the active one). The header bar stretches its
   buttons to its own height, so the grey square is drawn on the glyph (16 px + 4 px
   padding), not on the button. */
headerbar button.titlebutton, .titlebar button.titlebutton,
window.csd headerbar button.titlebutton, headerbar.titlebar button.titlebutton {
  min-width: 0; min-height: 0; padding: 0; margin: 0 5px;
  border: none; border-radius: 5px; box-shadow: none; background: none; text-shadow: none;
  -gtk-icon-shadow: none; outline: none; color: $glyph;
}
headerbar button.titlebutton image, .titlebar button.titlebutton image {
  padding: 4px; border-radius: 5px; background-color: $titlebtn; color: $glyph; -gtk-icon-shadow: none;
}
headerbar button.titlebutton:hover, .titlebar button.titlebutton:hover,
headerbar button.titlebutton:active, .titlebar button.titlebutton:active,
headerbar button.titlebutton:checked, .titlebar button.titlebutton:checked { background: none; box-shadow: none; }
headerbar button.titlebutton:hover image, .titlebar button.titlebutton:hover image { background-color: $titlebtn_hover; }
headerbar button.titlebutton:active image, .titlebar button.titlebutton:active image,
headerbar button.titlebutton:checked image, .titlebar button.titlebutton:checked image { background-color: $titlebtn_press; }
headerbar button.titlebutton:backdrop image, .titlebar button.titlebutton:backdrop image {
  background-color: $titlebtn_backdrop; color: $glyph_backdrop;
}
headerbar .title { font-weight: bold; }

/* Taskbar: calm. Hovering only tints the button a little (no frame, glow or animation),
   so it shows what the mouse is on */
.xfce4-panel.background { background-color: $panel; border-top: 1px solid $panel_line; }
.xfce4-panel button { border-radius: 5px; transition: none; }
.xfce4-panel button:checked, .xfce4-panel button:active, .xfce4-panel #whiskermenu-button:checked {
  background-color: $panel_hover; background-image: none; border-color: transparent; box-shadow: none; outline: none;
}
.xfce4-panel button:hover, .xfce4-panel button:hover:not(:checked):not(:active),
.xfce4-panel .tasklist button:hover, .xfce4-panel #docklike-plugin button:hover, .xfce4-panel #whiskermenu-button:hover {
  background-color: $panel_hover; background-image: none; border-color: transparent; box-shadow: none;
  outline: none; -gtk-icon-effect: none; -gtk-icon-shadow: none; text-shadow: none;
}
/* Pine Quick Settings buttons (genmon): status icons, and the clock that fills its button
   (the unread count sits in the button's top right corner) */
#genmon-6 button { padding: 0 10px; }
#genmon-9 button { padding: 0; }
/* Window previews when hovering a running app (docklike): Windows 11-like, a compact title
   over a bigger picture (docklike reserves 26 characters for the title) */
.menu:not(menu) { padding: 6px; }
.menu:not(menu) label { font-size: 0.82em; }
.menu:not(menu) .hover_menu_item { border-radius: 5px; }

/* ---------- Start menu (Whisker Menu) ---------- */
#whiskermenu-window {
  background-color: @pine_bg;
  border: 1px solid $line;
  padding: 6px;
}
#whiskermenu-window frame > border { border: none; }
#whiskermenu-window iconview,
#whiskermenu-window treeview.view,
#whiskermenu-window scrolledwindow,
#whiskermenu-window viewport { background-color: transparent; }

/* Search box: wide, minimally rounded, accent line when typing */
#whiskermenu-window entry {
  min-height: 38px;
  padding: 0 14px;
  border-radius: 5px;
  border: 1px solid $line;
  background-color: @pine_raised;
  box-shadow: none;
  color: $fg;
}
#whiskermenu-window entry:focus {
  border-color: $accent_line;
  box-shadow: inset 0 -2px 0 0 @pine_accent;
}
#whiskermenu-window entry image { color: $muted; }

/* Apps: soft highlight instead of a solid accent block */
#whiskermenu-window iconview { padding: 4px; color: $fg; }
#whiskermenu-window iconview:selected,
#whiskermenu-window treeview.view:selected {
  background-color: $accent_soft;
  color: $fg;
  border-radius: 5px;
}
#whiskermenu-window treeview.view { padding: 4px 6px; color: $fg; }
#whiskermenu-window treeview.view:hover { background-color: $hover_soft; }

/* Buttons: categories row, user, power and settings */
#whiskermenu-window button {
  min-height: 34px;
  min-width: 34px;
  padding: 4px 8px;
  border: none;
  border-radius: 5px;
  background-image: none;
  background-color: transparent;
  box-shadow: none;
  color: $fg2;
}
#whiskermenu-window button:hover { background-color: $hover; color: $fg; }
#whiskermenu-window button:active { background-color: $press; }
#whiskermenu-window button:checked {
  background-color: $accent_soft;
  box-shadow: inset 0 -2px 0 0 @pine_accent;
  color: $fg;
}

/* User name next to the round profile picture */
#whiskermenu-window #profile-username { font-weight: 600; color: $fg; }

/* Thin scrollbar */
#whiskermenu-window scrollbar { background-color: transparent; border: none; }
#whiskermenu-window scrollbar slider {
  min-width: 4px;
  border-radius: 5px;
  background-color: $slider;
}

/* ---------- GTK 3 apps (Document Viewer, Text Editor, Terminal): calm tabs, flat bars ---------- */
notebook > header { background-color: @pine_bg; border: none; box-shadow: none; }
notebook > header.top > tabs > tab { padding: 6px 14px; border: none; background: none; min-height: 0; color: $muted; }
notebook > header.top > tabs > tab:hover { background-color: $hover_soft; color: $fg; }
notebook > header.top > tabs > tab:checked { background-color: $hover_soft; color: $fg; box-shadow: inset 0 -2px 0 0 @pine_accent; }
menubar, .menubar { background-color: @pine_bg; border: none; box-shadow: none; }
menubar > menuitem, .menubar > menuitem { padding: 4px 10px; border-radius: 5px; }
menubar > menuitem:hover { background-color: $hover; }
toolbar, .toolbar, .primary-toolbar, toolbar.primary-toolbar, .inline-toolbar { background-color: @pine_bg; background-image: none; border: none; }
toolbar button { border: none; background-image: none; background-color: transparent; box-shadow: none; }
toolbar button:hover { background-color: $hover; }
toolbar button:checked { background-color: $accent_soft; }
scrolledwindow.frame, frame > border { border-color: $line; }
statusbar { color: $muted; }

/* ---------- Files (Nemo): like Windows Explorer ---------- */
/* Tall, calm rows in the list and the sidebar; selection is a soft accent tint, not a block */
.nemo-window treeview.view { color: $fg; }
.nemo-window treeview.view:hover { background-color: $hover_soft; }
.nemo-window treeview.view:selected, .nemo-window treeview.view:selected:focus,
.nemo-window iconview:selected, .nemo-window .nemo-window-pane .view:selected {
  background-color: $accent_soft; color: $fg;
}
.nemo-window treeview.view header button { padding: 8px 10px; background-image: none; background-color: @pine_base; border-color: $line; color: $muted; }
.nemo-window .sidebar, .nemo-window placessidebar, .nemo-window placessidebar list { background-color: @pine_bg; }
.nemo-window placessidebar row { min-height: 34px; padding: 0 6px; margin: 1px 6px; color: $fg2; }
.nemo-window placessidebar row:hover { background-color: $hover_soft; }
.nemo-window placessidebar row:selected, .nemo-window placessidebar row:selected:focus {
  background-color: $accent_soft; color: $fg; box-shadow: inset 3px 0 0 0 @pine_accent;
}
/* Toolbar and path bar: flat buttons, hover tint, the path in a rounded box */
.nemo-window toolbar, .nemo-window .primary-toolbar { background-color: @pine_bg; border: none; padding: 4px 6px; }
.nemo-window toolbar button, .nemo-window .primary-toolbar button,
.nemo-window .nemo-pathbar-button, .nemo-window widget#NemoPathbar button {
  min-height: 30px; padding: 2px 10px; border: none; background-image: none;
  background-color: transparent; box-shadow: none; color: $fg2;
}
.nemo-window toolbar button:hover, .nemo-window .nemo-pathbar-button:hover { background-color: $hover; color: $fg; }
.nemo-window toolbar button:checked, .nemo-window .nemo-pathbar-button:checked { background-color: $accent_soft; color: $fg; }
.nemo-window .nemo-pathbar-button:last-child { font-weight: 600; }
.nemo-window entry { min-height: 30px; background-color: @pine_raised; border: 1px solid $line; box-shadow: none; }
.nemo-window statusbar { color: $muted; }

/* ---------- Shape: every corner minimally rounded (5 px), modern and calm ---------- */
button, entry, spinbutton, combobox button, menubutton button, modelbutton, menuitem,
menu, .menu, .context-menu, popover, popover.background, popover > contents, tooltip, tooltip.background,
notebook > header > tabs > tab, switch, switch slider, scale trough, scale slider, scale highlight,
progressbar trough, progressbar progress, levelbar trough, levelbar block, infobar, .app-notification,
list row, placessidebar row, .sidebar row, check, toolbar button, frame > border, calendar,
iconview:selected, treeview.view:selected, scrollbar slider, .osd, .linked > button:only-child {
  border-radius: 5px;
}
radio { border-radius: 100%; }
/* linked buttons (e.g. path bars): only the outer corners */
.linked:not(.vertical) > button:first-child, .linked:not(.vertical) > entry:first-child { border-radius: 5px 0 0 5px; }
.linked:not(.vertical) > button:last-child, .linked:not(.vertical) > entry:last-child { border-radius: 0 5px 5px 0; }
.linked:not(.vertical) > button:not(:first-child):not(:last-child) { border-radius: 0; }
/* windows that draw their own frame: 5 px top corners */
decoration, .csd decoration { border-radius: 5px 5px 0 0; }
.csd.popup decoration, .csd.menu decoration, tooltip.csd decoration { border-radius: 5px; }
.maximized decoration, .fullscreen decoration, .tiled decoration { border-radius: 0; }
.csd headerbar:first-child, .csd .titlebar { border-top-left-radius: 5px; border-top-right-radius: 5px; }
.maximized headerbar, .maximized .titlebar { border-radius: 0; }
""")


# ---------------------------------------------------------------- compositor (picom)
# Shadows, rounded corners and the open / close / move animations of windows and menus.
# Apps that draw their own shadow and corners (GTK header bar apps: _GTK_FRAME_EXTENTS)
# are left alone, so they don't get a second shadow.
PICOM_TEMPLATE = Template("""\
# Pine OS compositor settings (generated by Pine Settings, theme.py - changes made here are replaced).
# Animations: Settings > Personalization > Animations ($state).
backend = "xrender";
vsync = true;
use-damage = true;
detect-rounded-corners = true;
detect-client-opacity = true;
mark-wmwin-focused = true;
mark-ovredir-focused = true;

shadow = true;
$shadow
corner-radius = $radius;
fading = false;$blur

rules = (
  # Every app window. (A rule, because picom 12 ignores animations outside of rules once there
  # are rules at all; the rules further down replace this for menus, panels and Pine's own pop-ups.)
  { match = "window_type = 'normal' || window_type = 'dialog' || window_type = 'utility' || window_type = 'splash'";
    $animations },
  { match = "window_type = 'dock' || window_type = 'desktop'"; shadow = false; corner-radius = 0; },
  # The picture that follows the mouse while dragging (a file on the desktop) is a window that
  # closes on drop: it must not sink to the bottom of the screen like a closing window
  { match = "window_type = 'dnd' || window_type = 'desktop'";
    animations = ( { triggers = ["open", "show", "close", "hide"]; opacity = 1; } ); },
  { match = "_GTK_FRAME_EXTENTS@"; shadow = false; corner-radius = 0; },
  # Full screen and maximized windows fill the screen edge to edge: square corners there
  { match = "fullscreen"; corner-radius = 0; },
  { match = "_NET_WM_STATE@[*] = '_NET_WM_STATE_MAXIMIZED_VERT' && _NET_WM_STATE@[*] = '_NET_WM_STATE_MAXIMIZED_HORZ'";
    corner-radius = 0; },
  { match = "window_type = 'menu' || window_type = 'dropdown_menu' || window_type = 'popup_menu' || window_type = 'tooltip' || window_type = 'combo'";
    corner-radius = $radius;$menu_anim },
  { match = "window_type = 'notification'"; corner-radius = $radius;$notify_anim },$extra_rules
  # Start menu, Quick Settings and the notification center: they rise from the taskbar.
  # Quick Settings and the notification center sit in the corner, on the taskbar and the
  # screen edge: they draw their one rounded corner themselves (no picom corners or shadow)
  { match = "class_g = 'Wrapper-2.0'"; corner-radius = $radius;$start_anim },
  # (they fade and rise themselves, in step with their content: no compositor animation, which
  # would fight with them and replay on every size change)
  { match = "class_g = 'Pine-quick'"; corner-radius = 0; shadow = false; animations = (); },
  # the login veil (veil.py), the colour cross-fade (crossfade.py) and the snap preview (snap.py) are there from the first moment and fade themselves
  { match = "class_g = 'Pine-veil' || class_g = 'Pine-crossfade' || class_g = 'Pine-snap'"; corner-radius = 0; shadow = false;
    animations = ( { triggers = ["open", "show", "close", "hide"]; opacity = 1; } ); },
  # Typing on the desktop still selects the matching icon (like Windows), but Nemo's search
  # box would pop up over the clock in the bottom right corner: it is kept invisible
  { match = "class_g = 'Nemo-desktop' && window_type = 'combo'"; opacity = 0; shadow = false; animations = (); },$glass_rules
);
""")

# Animations are on or off (Settings > Personalization > Animations); "smooth" is what "on" is
# called in the settings file and in the code.
# Our own picom scripts instead of picom's presets: the presets ease in and out, so the first
# frames barely move and everything feels late.
#   150-400 ms, like macOS: windows grow from 90 % with a soft overshoot while they fade in,
#   menus and the start menu glide in on a long expo-out curve, notifications slide in from
#   the right.
MODES = ("smooth", "off")
EASE_OUT = "cubic-bezier(0.16, 0.84, 0.3, 1)"
EXPO_OUT = "cubic-bezier(0.16, 1, 0.3, 1)"
SPRING = "cubic-bezier(0.2, 1.22, 0.36, 1)"       # settles with a small overshoot (about 4 %)
FADE = "cubic-bezier(0.2, 0, 0, 1)"


def motion_mode(cfg):
    """The saved mode. "fast" (the old Minimalistic) is now simply on."""
    m = cfg.get("motion")
    if m == "off" or (m is None and not cfg.get("animations", True)):
        return "off"
    return "smooth"


def _anim(triggers, dur, closing=False, scale=1.0, dx=0, dy=0, move=EASE_OUT, fade=None, fade_dur=None, top=False):
    """Fade + grow from the centre (scale) and/or move (dx, dy: pixels it starts away from its place).
    move drives scale and movement, fade (default: the same curve) the opacity.
    top: grow downwards from the top edge instead of from the centre (menus unfold)."""
    fade = fade or move
    p = "var-p = { curve = \"%s\"; duration = %s; start = 0; end = 1; };" % (move, dur)
    if closing:
        f = "var-f = { curve = \"%s\"; duration = %s; start = 0; end = 1; };" % (fade, fade_dur or dur)
        o, s, m = "1 - var-f", "1 - %s * var-p" % round(1 - scale, 4), "var-p"
    else:
        f = "var-f = { curve = \"%s\"; duration = %s; start = 0; end = 1; };" % (fade, fade_dur or dur)
        o, s, m = "var-f", "%s + %s * var-p" % (scale, round(1 - scale, 4)), "1 - var-p"
    cy = "0" if top else "(1 - scale-y) * window-height / 2"
    return """{ triggers = [%s]; %s %s
      opacity = "%s"; shadow-opacity = "opacity";
      scale-x = "%s"; scale-y = "scale-x"; shadow-scale-x = "scale-x"; shadow-scale-y = "scale-x";
      offset-x = "(1 - scale-x) * window-width / 2 + %s * (%s)"; offset-y = "%s + %s * (%s)";
      shadow-offset-x = "offset-x"; shadow-offset-y = "offset-y"; }""" % (
        ", ".join('"%s"' % x for x in triggers), p, f, o, s, dx, m, cy, dy, m)


def _pair(*scripts):
    return "animations = (\n  %s,\n);" % ",\n  ".join(scripts)


# Minimizing: the window shrinks and sinks towards the taskbar (its centre moves down to the
# bottom edge of the screen); restoring is the same backwards. (picom can't know where the
# taskbar button is, so it is straight down.)
SINK_Y = "(window-monitor-y + window-monitor-height - window-y - window-height / 2)"


_IN, _OUT = ["open", "show"], ["close", "hide"]


def _soft(match, dur_in, dur_out, scale=1.0, dy=0, move=EXPO_OUT, top=False):
    """One extra compositor rule of the smooth mode: windows matching `match` glide in and out."""
    return "\n  { match = \"%s\";\n    %s }," % (match, _pair(
        _anim(_IN, dur_in, scale=scale, dy=dy, move=move, fade=FADE, fade_dur=round(dur_in * 0.55, 3), top=top),
        _anim(_OUT, dur_out, True, scale=1 - (1 - scale) / 2, dy=dy / 2, move=EXPO_OUT, fade=FADE,
              fade_dur=round(dur_out * 0.75, 3), top=top)))


# Smooth only, like macOS: menus unfold from the top, tooltips drift up, dialogs drop in like
# sheets and settle with a spring, the Alt+Tab switcher pops, the emoji picker and the taskbar
# rise. (Nothing on dragging or resizing: the window would trail behind the pointer.)
SMOOTH_EXTRA = "".join((
    _soft("window_type = 'menu' || window_type = 'dropdown_menu' || window_type = 'popup_menu' || window_type = 'combo'",
          0.28, 0.16, scale=0.9, dy=-8, top=True),
    _soft("window_type = 'tooltip'", 0.26, 0.14, dy=8),
    _soft("window_type = 'dialog'", 0.4, 0.2, scale=0.95, dy=-36, move=SPRING),
    _soft("window_type = 'dock'", 0.55, 0.25, dy=52),
    _soft("class_g = 'Pine-switcher'", 0.34, 0.16, scale=0.86, move=SPRING),
    _soft("class_g = 'Pine-emoji'", 0.38, 0.18, scale=0.96, dy=40),
    # the Modern bar's launcher rises from the bar, like the Start menu of the Classic one
    _soft("class_g = 'Pine-bar' && window_type = 'popup_menu'", 0.38, 0.2, scale=0.94, dy=48),
))

# Smooth only: hover, press and switch changes inside apps fade instead of jumping
_EASE = "220ms cubic-bezier(0.16, 1, 0.3, 1)"
_PROPS = ", ".join("%s %s" % (p, _EASE) for p in
                   ("background-color", "background-image", "border-color", "box-shadow", "color", "opacity"))
_APPEAR = "280ms cubic-bezier(0.16, 1, 0.3, 1)"
SMOOTH_GTK3 = ("\n/* smooth animations */\nbutton, row, menuitem, modelbutton, entry, switch, switch slider, check, radio,\n"
               "notebook tab, scrollbar slider, .xfce4-panel button, scale slider, progressbar progress,\n"
               "treeview header button { transition: %s; }\n" % _PROPS
               # pressing dims, what pops up fades in
               + "button:active, .xfce4-panel button:active { opacity: 0.72; }\n"
               "@keyframes pine-fade { from { opacity: 0; } to { opacity: 1; } }\n"
               "menu menuitem, popover, tooltip, infobar { animation: pine-fade %s; }\n" % _APPEAR)
SMOOTH_GTK4 = ("\n/* smooth animations */\nbutton, row, listview > row, columnview row, gridview > child, modelbutton, entry,\n"
               "switch, switch > slider, check, radio, tab, scrollbar slider, scale > trough > slider,\n"
               "progressbar > trough > progress, expander title > arrow { transition: %s, transform %s; }\n" % (_PROPS, _EASE)
               # pressing shrinks, grid tiles lift, new rows and pop-ups rise into place
               + "button:active, gridview > child:active { transform: scale(0.96); }\n"
               "gridview > child:hover, flowboxchild:hover { transform: scale(1.03); }\n"
               "@keyframes pine-rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }\n"
               "popover > contents, tooltip, toast, row, listview > row, columnview row, gridview > child, flowboxchild,\n"
               "banner revealer { animation: pine-rise %s; }\n" % _APPEAR)


ANIMS = {
    "smooth": {
        "animations": _pair(_anim(["open"], 0.34, scale=0.9, move=SPRING, fade=FADE, fade_dur=0.2),
                            _anim(["close"], 0.2, True, scale=0.94, move=EXPO_OUT, fade=FADE, fade_dur=0.16),
                            _anim(["show"], 0.42, scale=0.3, dy=SINK_Y, move=EXPO_OUT, fade=FADE, fade_dur=0.24),
                            _anim(["hide"], 0.3, True, scale=0.3, dy=SINK_Y, move=EXPO_OUT, fade=FADE, fade_dur=0.22)),
        "menu_anim": "\n    " + _pair(_anim(_IN, 0.2, scale=0.96, move=EXPO_OUT, fade=FADE, fade_dur=0.14),
                                      _anim(_OUT, 0.14, True, scale=0.97, move=EXPO_OUT, fade=FADE, fade_dur=0.1)),
        "notify_anim": "\n    " + _pair(_anim(_IN, 0.42, dx=96, move=EXPO_OUT, fade=FADE, fade_dur=0.24),
                                        _anim(_OUT, 0.26, True, dx=96, move=EXPO_OUT, fade=FADE, fade_dur=0.2)),
        "start_anim": "\n    " + _pair(_anim(_IN, 0.34, dy=44, move=EXPO_OUT, fade=FADE, fade_dur=0.2),
                                       _anim(_OUT, 0.2, True, dy=44, move=EXPO_OUT, fade=FADE, fade_dur=0.14)),
        "extra_rules": SMOOTH_EXTRA,
    },
    "off": {"animations": "animations = ();", "menu_anim": "", "notify_anim": "", "start_anim": "", "extra_rules": ""},
}


STYLE_PICOM = {
    "pine": {"radius": 5, "blur": "", "glass_rules": "",
             "shadow": "shadow-radius = 18;\nshadow-opacity = 0.32;\nshadow-offset-x = -16;\nshadow-offset-y = -12;"},
    # Blur needs picom's GPU backend; on the plain one picom just says so and goes on without it.
    "glass": {"radius": 6,
              "blur": '\nblur-method = "dual_kawase";\nblur-strength = 8;',
              "shadow": "shadow-radius = 30;\nshadow-opacity = 0.32;\nshadow-offset-x = -30;\nshadow-offset-y = -22;",
              "glass_rules": """
  # Liquid Glass: what is see-through is blurred behind
  { match = "class_g *= 'org.pineos' || class_g = 'Pine-quick' || class_g = 'Wrapper-2.0' || class_g = 'Pine-switcher' || class_g = 'Pine-emoji' || class_g = 'Pine-auth' || window_type = 'dock' || window_type = 'menu' || window_type = 'popup_menu' || window_type = 'dropdown_menu' || window_type = 'notification' || window_type = 'tooltip'";
    blur-background = true; },
  # (the wallpaper itself is never blurred)
  { match = "window_type = 'desktop'"; blur-background = false; },"""},
}


def picom_conf(mode="smooth"):
    if mode is True:                                   # (older callers: animations on / off)
        mode = "smooth"
    elif mode is False:
        mode = "off"
    return PICOM_TEMPLATE.substitute(dict(ANIMS[mode], **STYLE_PICOM[saved_style()]), state=mode)


def restart_picom():
    """Start picom again with the new settings. (Reloading a running picom with changed animation
    scripts - SIGUSR1 - makes it crash, and then nothing moves until the next sign-in.)"""
    _run("pkill", "-x", "picom")
    for _ in range(30):
        if subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "picom"], capture_output=True).returncode != 0:
            break
        time.sleep(0.1)
    launcher = "/usr/libexec/pine-picom"
    if os.path.exists(launcher) and os.environ.get("DISPLAY"):
        subprocess.Popen([launcher], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)


def apply_animations(mode):
    """Switch the animation mode everywhere (compositor, GTK 3, GTK 4 apps); Quick Settings and
    Pine Settings read the saved mode themselves."""
    mode = motion_mode({"motion": mode} if mode in MODES else {"animations": mode})
    d = os.path.join(_config_dir(), "picom")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "picom.conf"), "w") as f:
        f.write(picom_conf(mode))
    restart_picom()
    # the fades inside apps (open apps show them after they are started again)
    colour_mode, accent = saved()
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    write_themes(os.path.join(data, "themes"), accent)
    write_gtk4(os.path.join(_config_dir(), "gtk-4.0", "gtk.css"), accent, colour_mode)
    on = "false" if mode == "off" else "true"
    _xset("xsettings", "/Gtk/EnableAnimations", on, "bool")
    _run("gsettings", "set", "org.gnome.desktop.interface", "enable-animations", on)

def rgb(hexcol):
    h = hexcol.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def darker(hexcol, f=0.82):
    return "#" + "".join(f"{int(v * f):02x}" for v in rgb(hexcol))


def luminance(hexcol):
    def ch(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(v) for v in rgb(hexcol))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def on_accent(accent):
    """Text color on top of the accent: dark on bright colors, white on deep ones."""
    return "#04130b" if luminance(accent) > 0.32 else "#ffffff"


def mix(a, b, t):
    """Hex color t of the way from a to b (color-mix for GTK 3, which has none)."""
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(rgb(a), rgb(b)))


# The Pine Settings look (libadwaita with the ADW colors below), for Pine's own GTK 3 pop-ups
# (Quick Settings, notification center, power menu, Alt+Tab, notifications): the same window
# color, cards, buttons, accent badges and accent-tinted row icons as Pine Settings.
SETTINGS_LOOK = {
    "dark": {"surface": "#0b1215", "card": "rgba(255, 255, 255, 0.045)", "card_hover": "rgba(255, 255, 255, 0.08)",
             "popover": "#131d22", "sidebar": "#0d1519", "btn": "rgba(255, 255, 255, 0.10)",
             "btn_hover": "rgba(255, 255, 255, 0.15)", "btn_press": "rgba(255, 255, 255, 0.22)"},
    "light": {"surface": "#f3f5f4", "card": "#ffffff", "card_hover": "#f7f9f8",
              "popover": "#ffffff", "sidebar": "#e9eeeb", "btn": "rgba(0, 0, 0, 0.08)",
              "btn_hover": "rgba(0, 0, 0, 0.12)", "btn_press": "rgba(0, 0, 0, 0.18)"},
}


# ---------------------------------------------------------------- the person's own colors
# Dark and light stay; on top of them the person can pick their own window color and text
# color for each mode (settings.json "custom": {"dark": {"window": "#..", "text": "#.."}}).
# Everything else (cards, menus, sidebars, lines, hover, title buttons) is worked out from those
# two, so any pair stays readable-looking and matching. (Window frames stay dark / light.)
CUSTOM_KEYS = ("window", "text")
# how much lighter than the window color (negative: darker) each surface is, per mode
LIFT = {"dark": {"base": .03, "raised": .05, "popover": .08, "sidebar": .02, "dialog": .045, "card": .045,
                 "card_hover": .08},
        "light": {"base": .7, "raised": .7, "popover": 1.0, "sidebar": -.03, "dialog": .85, "card": .7,
                  "card_hover": .85}}
# opacities of the text color used for lines, hover and so on, per mode
ALPHA = {"dark": {"line": .08, "hover": .07, "hover_soft": .05, "press": .04, "panel_line": .07,
                  "panel_hover": .09, "divider": .12, "slider": .18, "btn": .10, "btn_hover": .15, "btn_press": .22},
         "light": {"line": .10, "hover": .06, "hover_soft": .04, "press": .08, "panel_line": .08,
                   "panel_hover": .07, "divider": .14, "slider": .25, "btn": .08, "btn_hover": .12, "btn_press": .18}}


def saved_custom(mode):
    """The own colors chosen for this mode: {"window": "#rrggbb", "text": "#rrggbb"} (maybe empty)."""
    try:
        with open(os.path.join(_config_dir(), "pine", "settings.json")) as f:
            own = json.load(f).get("custom", {}).get(mode, {})
    except (OSError, ValueError, AttributeError):
        return {}
    return {k: v for k, v in own.items() if k in CUSTOM_KEYS and re.fullmatch(r"#[0-9a-fA-F]{6}", str(v))}


def lift(color, t):
    """color t lighter (towards white); negative t: darker (towards black)."""
    return mix(color, "#ffffff", t) if t >= 0 else mix(color, "#000000", -t)


def custom_surfaces(mode, own):
    """The palette entries worked out from the person's window and text colors."""
    base = PALETTES.get(mode, PALETTES["dark"])
    win = own.get("window") or base["bg"]
    txt = own.get("text") or base["fg"]
    lf, al = LIFT.get(mode, LIFT["dark"]), ALPHA.get(mode, ALPHA["dark"])
    r, g, b = rgb(txt)
    a = lambda k: f"rgba({r}, {g}, {b}, {al[k]})"   # noqa: E731
    wr, wg, wb = rgb(win)
    panel_a = 0.94 if mode == "dark" else 0.95
    p = {"bg": win, "fg": txt, "fg2": mix(txt, win, .2), "muted": mix(txt, win, .45),
         "base": lift(win, lf["base"]), "raised": lift(win, lf["raised"]),
         "panel": f"rgba({wr}, {wg}, {wb}, {panel_a})",
         "titlebtn": mix(win, txt, .12), "titlebtn_hover": mix(win, txt, .2), "titlebtn_press": mix(win, txt, .28),
         "titlebtn_backdrop": mix(win, txt, .05), "glyph": txt, "glyph_backdrop": mix(txt, win, .5),
         # Pine Settings look
         "surface": win, "popover": lift(win, lf["popover"]), "sidebar": lift(win, lf["sidebar"]),
         "dialog": lift(win, lf["dialog"])}
    for k in al:
        p[k] = a(k)
    p["card"] = a("hover_soft") if mode == "dark" else lift(win, lf["card"])
    p["card_hover"] = a("btn") if mode == "dark" else lift(win, lf["card_hover"])
    return p


def colors(mode, accent, custom=None):
    p = dict(PALETTES.get(mode, PALETTES["dark"]))
    p.update(SETTINGS_LOOK.get(mode, SETTINGS_LOOK["dark"]))
    own = saved_custom(mode) if custom is None else custom
    if own:
        p.update(custom_surfaces(mode, own))
    if saved_style() == "glass":
        p.update({k: v for k, v in glass_surfaces(mode).items() if k not in ("window", "view")})
    r, g, b = rgb(accent)
    p.update(mode=mode, accent=accent, accent_dark=darker(accent), on_accent=on_accent(accent),
             accent_soft=f"rgba({r}, {g}, {b}, {0.16 if mode == 'dark' else 0.20})",
             accent_line=f"rgba({r}, {g}, {b}, 0.55)",
             link=accent if mode == "dark" else darker(accent, 0.7),
             # like Pine Settings' .pine-row-icon / .pine-badge (look.py)
             row_icon=mix(accent, "#ffffff", 0.25) if mode == "dark" else mix(accent, "#000000", 0.25),
             badge_fg=accent if mode == "dark" else mix(accent, "#000000", 0.30))
    return p


def _layout():
    """(layout module, the saved desktop layout): macOS-style / Windows-style (layout.py)."""
    import layout
    return layout, layout.current()


def glass_gtk3(mode):
    """GTK 3 under Liquid Glass: the taskbar, menus and the Start menu see through, thin light edges."""
    p = colors(mode, DEFAULT_ACCENT)
    dark = mode != "light"
    hi = "rgba(255, 255, 255, 0.14)" if dark else "rgba(255, 255, 255, 0.8)"
    return f"""
/* fluid glass */
menu, .menu, popover, .popover {{ background-color: {p['popover']}; border: 1px solid {p['line']};
  box-shadow: inset 0 1px {hi}; }}
#whiskermenu-window {{ background-color: {p['popover']}; box-shadow: inset 0 1px {hi}; }}
.xfce4-panel.background {{ box-shadow: inset 0 1px {hi}; }}
"""


def gtk3_css(mode=DEFAULT_MODE, accent=DEFAULT_ACCENT):
    p = colors(mode, accent)
    lm, lay = _layout()
    css = shape_css(GTK3_TEMPLATE.substitute(p) + lm.panel_css(p, lay))
    if saved_style() == "glass":
        css += shape_css(glass_gtk3(mode))
    return css + (SMOOTH_GTK3 if motion_now() == "smooth" else "")


# GTK 4 / libadwaita colors: Pine's own apps load them as app CSS (look.py); every other
# GTK 4 app, Flatpak apps such as the App Store too, reads them from ~/.config/gtk-4.0/gtk.css
# (Flatpak apps may read that folder: system-wide override set at build time).
ADW = {
    "dark": {"window": "#0b1215", "fg": "#f2f4f3", "view": "#0f171b", "sidebar": "#0d1519",
             "card": "rgba(255, 255, 255, 0.045)", "popover": "#131d22", "dialog": "#111a1e",
             "shade": "rgba(0, 0, 0, 0.25)", "mix": "white"},
    "light": {"window": "#f3f5f4", "fg": "#14201b", "view": "#ffffff", "sidebar": "#e9eeeb",
              "card": "#ffffff", "popover": "#ffffff", "dialog": "#f8faf9",
              "shade": "rgba(0, 0, 0, 0.08)", "mix": "black"},
}
GTK4_MARK = "Pine OS colors"


def adw(mode=DEFAULT_MODE):
    """The libadwaita colors of a mode, with the person's own window and text colors."""
    v = dict(ADW.get(mode, ADW["dark"]))
    own = saved_custom(mode)
    if saved_style() == "glass":
        g = glass_surfaces(mode)
        v.update(window=g["window"], view=g["view"], sidebar=g["sidebar"], card=g["card"], popover=g["popover"],
                 dialog=g["dialog"])
        own = None
    if own:
        s = custom_surfaces(mode, own)
        v.update(window=s["bg"], fg=s["fg"], view=s["base"], sidebar=s["sidebar"], card=s["card"],
                 popover=s["popover"], dialog=s["dialog"])
    return v


def adw_vars(accent=DEFAULT_ACCENT, mode=DEFAULT_MODE):
    """The libadwaita color variables (the inside of a :root { } block)."""
    v = adw(mode)
    return f"""\
  --accent-bg-color: {accent};
  --accent-fg-color: {on_accent(accent)};
  --accent-color: color-mix(in srgb, {accent} {80 if mode == 'dark' else 72}%, {v['mix']});
  --window-bg-color: {v['window']};
  --window-fg-color: {v['fg']};
  --view-bg-color: {v['view']};
  --view-fg-color: {v['fg']};
  --headerbar-bg-color: {v['window']};
  --headerbar-fg-color: {v['fg']};
  --headerbar-shade-color: {v['shade']};
  --sidebar-bg-color: {v['sidebar']};
  --sidebar-fg-color: {v['fg']};
  --card-bg-color: {v['card']};
  --popover-bg-color: {v['popover']};
  --dialog-bg-color: {v['dialog']};
"""


# Shape for GTK 4 / libadwaita apps: every corner minimally rounded (5 px), like the rest of
# Pine OS (libadwaita's own corners are 6-15 px). Used in ~/.config/gtk-4.0/gtk.css and by
# Pine's own apps (look.py).
GTK4_SHAPE = """\
button, entry, spinbutton, dropdown > button, menubutton > button, splitbutton, splitbutton > button,
splitbutton > menubutton > button, popover > contents, popover > arrow, popover.menu modelbutton,
tooltip, .card, list.boxed-list, list.boxed-list > row, .navigation-sidebar > row, row.activatable,
switch, switch > slider, scale > trough, scale > trough > slider, scale > trough > highlight, progressbar > trough,
progressbar > trough > progress, levelbar > trough, levelbar block, check, toast, banner, .osd, entry.search,
searchbar entry, tabbox > tab, notebook > header > tabs > tab, calendar, colorswatch, avatar, picture.card,
flowboxchild, gridview > child, listview > row, columnview > listview > row, textview, .view.frame, frame {
  border-radius: 5px;
}
radio { border-radius: 100%; }
list.boxed-list > row:first-child { border-radius: 5px 5px 0 0; }
list.boxed-list > row:last-child { border-radius: 0 0 5px 5px; }
list.boxed-list > row:only-child { border-radius: 5px; }
list.boxed-list > row:not(:first-child):not(:last-child) { border-radius: 0; }
.linked:not(.vertical) > button:first-child, .linked:not(.vertical) > entry:first-child { border-radius: 5px 0 0 5px; }
.linked:not(.vertical) > button:last-child, .linked:not(.vertical) > entry:last-child { border-radius: 0 5px 5px 0; }
.linked:not(.vertical) > button:not(:first-child):not(:last-child) { border-radius: 0; }
window.csd, window.csd.dialog.message, dialog.floating sheet, window.dialog, .dialog-sheet { border-radius: 5px; }
window.csd > .titlebar, window.csd headerbar.titlebar { border-top-left-radius: 5px; border-top-right-radius: 5px; }
window.maximized, window.fullscreen, window.tiled, window.tiled-top, window.tiled-left, window.tiled-right,
window.tiled-bottom { border-radius: 0; }
headerbar button.titlebutton, windowcontrols > button { border-radius: 5px; }
windowcontrols > button > image { border-radius: 5px; }
"""


def gtk4_titlebuttons(mode=DEFAULT_MODE):
    """Title bar buttons of GTK 4 / libadwaita apps: exactly like the Pine window frames
    (libadwaita draws a round shade on the glyph; here the button itself is the grey
    5 px square and the glyph comes from the Pine icon theme)."""
    p = colors(mode, DEFAULT_ACCENT)
    if _layout()[1]["buttons"] == "left":      # macOS traffic lights: red, yellow, green dots
        return f"""\
windowcontrols > button, headerbar.default-decoration windowcontrols > button,
windowcontrols > button:hover, windowcontrols > button:active {{
  min-width: 0; min-height: 0; padding: 0; margin: 0 4px; box-shadow: none; background: none; border-radius: 99px;
}}
windowcontrols > button > image {{
  padding: 0; min-width: 13px; min-height: 13px; border-radius: 99px; box-shadow: none; -gtk-icon-size: 8px;
  color: transparent; background-color: #ff5f57;
}}
windowcontrols > button.minimize > image {{ background-color: #febc2e; }}
windowcontrols > button.maximize > image {{ background-color: #28c840; }}
windowcontrols > button:hover > image {{ color: rgba(0, 0, 0, 0.55); }}
window:backdrop windowcontrols > button > image {{ background-color: {p['titlebtn_backdrop']}; color: transparent; }}
"""
    return f"""\
windowcontrols > button, headerbar.default-decoration windowcontrols > button,
windowcontrols > button:hover, windowcontrols > button:active {{
  min-width: 0; min-height: 0; padding: 0; margin: 0 5px; border-radius: 5px; box-shadow: none;
  background: none; color: {p['glyph']};
}}
windowcontrols > button > image, headerbar.default-decoration windowcontrols > button > image {{
  padding: 4px; border-radius: 5px; box-shadow: none; -gtk-icon-size: 16px;
  background-color: {p['titlebtn']}; color: {p['glyph']};
}}
windowcontrols > button:hover > image {{ background-color: {p['titlebtn_hover']}; }}
windowcontrols > button:active > image {{ background-color: {p['titlebtn_press']}; }}
window:backdrop windowcontrols > button > image {{ background-color: {p['titlebtn_backdrop']}; color: {p['glyph_backdrop']}; }}
"""


def glass_gtk4(mode):
    """GTK 4 / libadwaita under Liquid Glass: see-through windows, a light edge, a glow on top, soft shadows."""
    dark = mode != "light"
    edge = "rgba(255, 255, 255, 0.18)" if dark else "rgba(0, 0, 0, 0.10)"
    hi = "rgba(255, 255, 255, 0.16)" if dark else "rgba(255, 255, 255, 0.85)"
    return f"""
/* fluid glass */
window.csd:not(.maximized):not(.fullscreen):not(.tiled) {{
  box-shadow: 0 0 0 1px {edge}, 0 18px 50px rgba(0, 0, 0, {0.38 if dark else 0.22}); }}
headerbar {{ background-color: transparent; box-shadow: inset 0 -1px {edge}; }}
button:not(.suggested-action):not(.destructive-action):not(.flat):not(.titlebutton) {{ box-shadow: inset 0 1px {hi}; }}
.card, list.boxed-list, .pine-usercard {{ box-shadow: inset 0 0 0 1px {edge}, inset 0 1px {hi}; }}
popover > contents, dialog.floating sheet, .osd {{ box-shadow: 0 0 0 1px {edge}, inset 0 1px {hi},
  0 12px 36px rgba(0, 0, 0, {0.35 if dark else 0.18}); }}
.navigation-sidebar > row:selected, row.activatable:selected {{ box-shadow: inset 0 1px {hi}; }}
"""


def gtk4_shape(mode=DEFAULT_MODE):
    """GTK4_SHAPE (and the glass extras) for the saved style."""
    css = shape_css(GTK4_SHAPE)
    return css + (shape_css(glass_gtk4(mode)) if saved_style() == "glass" else "")


def gtk4_css(accent=DEFAULT_ACCENT, mode=DEFAULT_MODE):
    """~/.config/gtk-4.0/gtk.css: the colors of the current mode (Pine Settings rewrites the
    file when the mode or accent changes; apps show it after they restart).
    No "@media (prefers-color-scheme)": GTK 4.18 (Debian 13) doesn't know it and would skip
    every color in the file."""
    return (f"/* {GTK4_MARK} for GTK 4 apps ({mode} mode, accent {accent}).\n"
            "   Generated by Pine Settings (theme.py) - changes made here are replaced there.\n"
            "   Delete this file to use the plain GNOME colors. */\n"
            f":root {{\n{adw_vars(accent, mode)}}}\n"
            + gtk4_shape(mode) + shape_css(gtk4_titlebuttons(mode)) + (SMOOTH_GTK4 if motion_now() == "smooth" else ""))


def write_gtk4(path, accent=DEFAULT_ACCENT, mode=DEFAULT_MODE):
    """Write the GTK 4 colors, unless the file is the user's own (no Pine mark)."""
    try:
        with open(path) as f:
            if GTK4_MARK not in f.read(300):
                return
    except OSError:
        pass
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(gtk4_css(accent, mode))


# ---------------------------------------------------------------- applying it
def _run(*cmd):
    try:
        subprocess.run(cmd, capture_output=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        pass


def _xset(channel, prop, value, typ="string"):
    _run("xfconf-query", "-c", channel, "-p", prop, "-n", "-t", typ, "-s", str(value))


def _config_dir():
    return os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")


def _docklike(accent):
    try:
        out = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-l", "-v"], capture_output=True,
                             text=True, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        return
    r, g, b = rgb(accent)
    for m in re.finditer(r"^/plugins/plugin-(\d+)\s+docklike$", out, re.M):
        rc_dir = os.path.join(_config_dir(), "xfce4", "panel")
        user_rc = os.path.join(rc_dir, f"docklike-{m.group(1)}.rc")
        src = user_rc if os.path.exists(user_rc) else "/etc/xdg/xfce4/panel/docklike.rc"
        try:
            with open(src) as f:
                text = f.read()
        except OSError:
            continue
        text = re.sub(r"^indicatorColor=.*$", f"indicatorColor=rgb({r},{g},{b})", text, flags=re.M)
        os.makedirs(rc_dir, exist_ok=True)
        with open(user_rc, "w") as f:
            f.write(text)


# ---------------------------------------------------------------- pop-up notifications
# xfce4-notifyd's theme (THEME/xfce-notify-4.0/gtk.css): the same cards as the notification
# center: Pine colors, 5 px corners, app icon, bold title, accent action buttons and progress.
NOTIFY_TEMPLATE = Template("""\
/* Pine OS pop-up notifications, $mode mode (generated by theme.py) */
#XfceNotifyWindow {
  background-color: $popover;
  border: 1px solid $line;
  border-radius: 5px;
  padding: 12px 14px;
  box-shadow: none;
}
#XfceNotifyWindow:hover { background-color: $popover; border-color: $accent_line; }
#XfceNotifyWindow label, #XfceNotifyWindow image { color: $fg; }
#XfceNotifyWindow label#summary { font-weight: 700; }
#XfceNotifyWindow label#body { color: $fg2; }
#XfceNotifyWindow button {
  border: none; border-radius: 5px; box-shadow: none; background-image: none;
  background-color: $btn; color: $fg; padding: 4px 12px; font-weight: 600;
}
#XfceNotifyWindow button:hover { background-color: $btn_hover; }
#XfceNotifyWindow button:first-child { background-color: $accent; color: $on_accent; }
#XfceNotifyWindow progressbar trough { background-color: $hover; border: none; border-radius: 5px; min-height: 5px; }
#XfceNotifyWindow progressbar progress { background-color: $accent; border: none; border-radius: 5px; min-height: 5px; }
""")


def glass_notify(mode):
    """Pop-up notifications under Liquid Glass: a thin light edge, a glow on top, a soft shadow."""
    dark = mode != "light"
    hi = "rgba(255, 255, 255, 0.16)" if dark else "rgba(255, 255, 255, 0.85)"
    return (f"#XfceNotifyWindow {{ box-shadow: inset 0 1px {hi}, 0 10px 30px rgba(0, 0, 0, {0.30 if dark else 0.16}); }}\n"
            f"#XfceNotifyWindow button {{ box-shadow: inset 0 1px {hi}; }}\n")


def write_themes(base_dir, accent=DEFAULT_ACCENT):
    """Write the Pine-Dark and Pine-Light GTK themes into base_dir."""
    for mode in PALETTES:
        p = colors(mode, accent)
        d = os.path.join(base_dir, p["gtk_theme"])
        os.makedirs(os.path.join(d, "gtk-3.0"), exist_ok=True)
        with open(os.path.join(d, "gtk-3.0", "gtk.css"), "w") as f:
            f.write(gtk3_css(mode, accent))
        os.makedirs(os.path.join(d, "xfce-notify-4.0"), exist_ok=True)
        with open(os.path.join(d, "xfce-notify-4.0", "gtk.css"), "w") as f:
            f.write(shape_css(NOTIFY_TEMPLATE.substitute(p) + (glass_notify(mode) if saved_style() == "glass" else "")))
        with open(os.path.join(d, "index.theme"), "w") as f:
            f.write(f"[Desktop Entry]\nType=X-GNOME-Metatheme\nName={p['gtk_theme']}\n"
                    f"Comment=Pine OS, {mode} mode\nEncoding=UTF-8\n\n"
                    f"[X-GNOME-Metatheme]\nGtkTheme={p['gtk_theme']}\nIconTheme={p['icon_theme']}\n")


def _xget(channel, prop):
    try:
        return subprocess.run(["xfconf-query", "-c", channel, "-p", prop], capture_output=True,
                              text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _crossfade_start():
    """Cover the screen with a picture of it (pine-crossfade); None when that isn't possible."""
    import select
    if not os.environ.get("DISPLAY") or os.environ.get("PINE_NO_CROSSFADE") or motion_now() == "off":
        return None
    script = "/usr/lib/pine-tools/crossfade.py"
    if not os.path.exists(script):
        return None
    try:
        proc = subprocess.Popen([sys.executable, script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        if select.select([proc.stdout], [], [], 2.0)[0] and proc.stdout.readline().strip() == "ready":
            return proc
        proc.kill()
    except OSError:
        pass
    return None


def _crossfade_end(proc, settle):
    """The colours have changed: fade the picture away after `settle` seconds."""
    try:
        proc.stdin.write("fade %s\n" % settle)
        proc.stdin.flush()
    except (OSError, ValueError):
        proc.kill()


def apply(mode=DEFAULT_MODE, accent=DEFAULT_ACCENT, restart_panel=True):
    """Apply a mode and accent color to the running desktop (takes ~2 seconds)."""
    cover = _crossfade_start()
    try:
        _apply(mode, accent, restart_panel)
    finally:
        if cover:
            _crossfade_end(cover, 1.6 if restart_panel else 0.7)


def _apply(mode, accent, restart_panel):
    p = colors(mode, accent)
    data = os.environ.get("XDG_DATA_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share")
    write_themes(os.path.join(data, "themes"), accent)
    # A gtk.css from older Pine versions would sit on top of the themes: remove it
    old = os.path.join(_config_dir(), "gtk-3.0", "gtk.css")
    try:
        with open(old) as f:
            if "Pine OS colors" in f.read(200):
                os.remove(old)
    except OSError:
        pass
    _xset("xsettings", "/Net/IconThemeName", p["icon_theme"])
    _xset("xfce4-panel", "/panels/dark-mode", p["panel_dark"], "bool")
    # window frames (Pine-Dark / Pine-Light, or the -Mac ones), button order, pop-up notification place
    lm, lay = _layout()
    lm.apply_wm(p["gtk_theme"], lay)
    _xset("xfce4-notifyd", "/theme", p["gtk_theme"])  # pop-up notifications
    # Apps reload their theme only when its name changes, so for a new accent color in
    # the same mode, switch to the plain Adwaita variant for a moment first.
    if _xget("xsettings", "/Net/ThemeName") == p["gtk_theme"]:
        _xset("xsettings", "/Net/ThemeName", p["base_theme"])
        time.sleep(1.2)
    _xset("xsettings", "/Net/ThemeName", p["gtk_theme"])
    write_gtk4(os.path.join(_config_dir(), "gtk-4.0", "gtk.css"), accent, mode)
    _run("gsettings", "set", "org.gnome.desktop.interface", "color-scheme", p["scheme"])
    _run("gsettings", "set", "org.gnome.desktop.interface", "gtk-theme", p["gtk_theme"])
    _run("gsettings", "set", "org.gnome.desktop.interface", "icon-theme", p["icon_theme"])
    _docklike(accent)
    if restart_panel:
        # The docklike plugin reads its color only when it starts
        _layout()[0].restart_panel()


def apply_style():
    """Apply the saved style (Pine or Liquid Glass) to the whole desktop: compositor (corners, blur,
    shadows), the GTK themes, GTK 4 apps and the taskbar."""
    apply_animations(motion_now())
    mode, accent = saved()
    apply(mode, accent)


def saved():
    """(mode, accent) from ~/.config/pine/settings.json."""
    try:
        with open(os.path.join(_config_dir(), "pine", "settings.json")) as f:
            cfg = json.load(f)
    except (OSError, ValueError):
        cfg = {}
    return cfg.get("mode", DEFAULT_MODE), cfg.get("accent", DEFAULT_ACCENT)


def motion_now():
    """The saved animation mode: "smooth" (on) or "off"."""
    try:
        with open(os.path.join(_config_dir(), "pine", "settings.json")) as f:
            return motion_mode(json.load(f))
    except (OSError, ValueError, AttributeError):
        return "smooth"


def motion_ms(base_ms):
    """Length of a window's own transition in the saved animation mode (read when it is built)."""
    return round(base_ms * (2.2 if motion_now() == "smooth" else 1.0))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--write-themes":
        write_themes(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--write-gtk4":
        write_gtk4(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--write-picom":
        with open(sys.argv[2], "w") as f:
            f.write(picom_conf(True))
    else:
        print(__doc__)
