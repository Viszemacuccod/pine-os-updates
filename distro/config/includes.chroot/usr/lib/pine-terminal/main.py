#!/usr/bin/python3
"""Pine Terminal: shells in tabs.
Usage: pine-terminal [--working-directory=DIR] [-e "COMMAND" | -x COMMAND ARG...]"""
import os
import shlex
import signal
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in ("/usr/lib/pine-settings", os.path.join(_HERE, "..", "pine-settings")):
    if os.path.isdir(_p):
        sys.path.insert(0, _p)

import gettext  # noqa: E402
_ = gettext.translation("pine", fallback=True).gettext

APP_ID = "org.pineos.Terminal"


def parse_args(args, cwd):
    """(folder, command or None) of a command line, as XFCE's helpers and scripts call a terminal."""
    command, i = None, 0
    while i < len(args):
        a = args[i]
        if a.startswith("--working-directory="):
            cwd = os.path.join(cwd, os.path.expanduser(a.split("=", 1)[1]))
        elif a == "--working-directory" and i + 1 < len(args):
            i += 1
            cwd = os.path.join(cwd, os.path.expanduser(args[i]))
        elif a in ("-x", "--execute", "--"):
            command = args[i + 1:] or None
            break
        elif a in ("-e", "--command") and i + 1 < len(args):
            rest = args[i + 1:]
            command = shlex.split(rest[0]) if len(rest) == 1 else rest
            break
        elif a.startswith("--command="):
            command = shlex.split(a.split("=", 1)[1])
        i += 1
    return cwd, command


def main():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    gi.require_version("Vte", "3.91")
    from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Pango, Vte
    import look
    import theme

    def rgba(spec):
        c = Gdk.RGBA()
        c.parse(spec)
        return c

    class Term(Gtk.Box):
        def __init__(self, win, cwd, command):
            super().__init__()
            self.win, self.pid = win, 0
            self.vte = Vte.Terminal(hexpand=True, vexpand=True, scrollback_lines=10000, audible_bell=False)
            self.vte.set_font(Pango.FontDescription("monospace 11"))
            # Liquid Glass: the background is see-through (blurred behind with a graphics card)
            glass = theme.saved_style() == "glass"
            self.vte.set_colors(rgba("#e6ecea"), rgba("rgba(11, 18, 21, 0.62)" if glass else "#0b1215"), None)
            self.vte.set_color_cursor(rgba("#3ccf7d"))
            self.append(self.vte)
            self.append(Gtk.Scrollbar(orientation=Gtk.Orientation.VERTICAL, adjustment=self.vte.get_vadjustment()))
            argv = command or [os.environ.get("SHELL") or Vte.get_user_shell() or "/bin/bash"]
            env = [f"{k}={v}" for k, v in os.environ.items()]
            self.vte.spawn_async(Vte.PtyFlags.DEFAULT, cwd if os.path.isdir(cwd) else GLib.get_home_dir(), argv, env,
                                 GLib.SpawnFlags.SEARCH_PATH, None, None, -1, None, self.spawned)
            self.vte.connect("child-exited", lambda *_a: win.drop(self))
            self.vte.connect("window-title-changed", lambda *_a: win.retitle())
            self.menu(win)

        def menu(self, win):
            """Right click: Copy and Paste (the two buttons on top of the window stay)."""
            pop = Gtk.Popover(has_arrow=False, autohide=True)
            pop.set_parent(self.vte)
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            box.set_margin_top(4)
            box.set_margin_bottom(4)
            box.set_margin_start(4)
            box.set_margin_end(4)
            btns = []
            for label, fn in ((_("Copy"), win.copy), (_("Paste"), win.paste)):
                b = Gtk.Button(label=label, halign=Gtk.Align.FILL)
                b.add_css_class("flat")
                b.get_child().set_halign(Gtk.Align.START)
                b.connect("clicked", lambda _b, fn=fn: (pop.popdown(), fn()))
                box.append(b)
                btns.append(b)
            pop.set_child(box)

            def pressed(g, _n, x, y):
                btns[0].set_sensitive(self.vte.get_has_selection())      # nothing selected: nothing to copy
                r = Gdk.Rectangle()
                r.x, r.y, r.width, r.height = int(x), int(y), 1, 1
                pop.set_pointing_to(r)
                pop.popup()
            click = Gtk.GestureClick(button=3)
            click.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)      # before Vte sees the click
            click.connect("pressed", pressed)
            self.vte.add_controller(click)

        def spawned(self, _vte, pid, error, *_a):
            if error:
                self.vte.feed((error.message + "\r\n").encode())
            else:
                self.pid = pid

        def title(self):
            return self.vte.get_window_title() or _("Terminal")

        def busy(self):
            """Is a program running in front of the shell?"""
            pty = self.vte.get_pty()
            if not pty or not self.pid:
                return False
            try:
                return os.tcgetpgrp(pty.get_fd()) != os.getpgid(self.pid)
            except OSError:
                return False

        def folder(self):
            try:
                return os.readlink(f"/proc/{self.pid}/cwd")
            except OSError:
                return GLib.get_home_dir()

    class Window(Adw.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title=_("Terminal"))
            self.set_default_size(820, 520)
            look.apply()
            self.closing, self.scale = False, 1.0
            self.tabs = Adw.TabView()
            self.tabs.connect("close-page", self.on_close_page)
            self.tabs.connect("notify::selected-page", lambda *_a: self.retitle())
            self.title_w = Adw.WindowTitle(title=_("Terminal"))
            header = Adw.HeaderBar(title_widget=self.title_w)
            new = Gtk.Button(icon_name="tab-new-symbolic", tooltip_text=_("New tab"))
            new.connect("clicked", lambda _b: self.add())
            header.pack_start(new)
            for icon, tip, fn in (("edit-paste-symbolic", _("Paste"), self.paste),
                                  ("edit-copy-symbolic", _("Copy"), self.copy)):
                b = Gtk.Button(icon_name=icon, tooltip_text=tip)
                b.connect("clicked", lambda _b, f=fn: f())
                header.pack_end(b)
            box = Adw.ToolbarView(content=self.tabs)
            box.add_top_bar(header)
            box.add_top_bar(Adw.TabBar(view=self.tabs))
            self.set_content(box)
            keys = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL,
                                          propagation_phase=Gtk.PropagationPhase.CAPTURE)
            for accel, fn in (("<Control><Shift>c", self.copy), ("<Control><Shift>v", self.paste),
                              ("<Control><Shift>t", self.add), ("<Control><Shift>w", self.close_tab),
                              ("<Control>plus", lambda: self.zoom(1.1)), ("<Control>equal", lambda: self.zoom(1.1)),
                              ("<Control>minus", lambda: self.zoom(1 / 1.1)), ("<Control>0", lambda: self.zoom(0))):
                keys.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string(accel),
                                               action=Gtk.CallbackAction.new(lambda *_a, f=fn: f() or True)))
            self.add_controller(keys)
            self.connect("close-request", self.on_close_request)

        def term(self):
            page = self.tabs.get_selected_page()
            return page.get_child() if page else None

        def terms(self):
            return [self.tabs.get_nth_page(i).get_child() for i in range(self.tabs.get_n_pages())]

        def add(self, cwd=None, command=None):
            here = self.term()
            term = Term(self, cwd or (here.folder() if here else GLib.get_home_dir()), command)
            term.vte.set_font_scale(self.scale)
            page = self.tabs.append(term)
            self.tabs.set_selected_page(page)
            self.retitle()
            term.vte.grab_focus()

        def retitle(self):
            for i in range(self.tabs.get_n_pages()):
                page = self.tabs.get_nth_page(i)
                page.set_title(page.get_child().title())
            term = self.term()
            self.title_w.set_title(term.title() if term else _("Terminal"))

        def copy(self):
            t = self.term()
            if t and t.vte.get_has_selection():
                t.vte.copy_clipboard_format(Vte.Format.TEXT)

        def paste(self):
            t = self.term()
            if t:
                t.vte.paste_clipboard()
                t.vte.grab_focus()

        def zoom(self, factor):
            self.scale = max(0.5, min(3.0, self.scale * factor)) if factor else 1.0
            for t in self.terms():
                t.vte.set_font_scale(self.scale)

        def drop(self, term):
            """The shell ended: its tab goes."""
            for i in range(self.tabs.get_n_pages()):
                page = self.tabs.get_nth_page(i)
                if page.get_child() is term:
                    term.pid = 0
                    self.tabs.close_page(page)
                    return

        def close_tab(self):
            if self.tabs.get_selected_page():
                self.tabs.close_page(self.tabs.get_selected_page())

        def ask(self, yes):
            dialog = Adw.AlertDialog(heading=_("Close the terminal?"), body=_("A program is still running in it."))
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("close", _("Close"))
            dialog.set_response_appearance("close", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_close_response("cancel")
            dialog.connect("response", lambda _d, key: yes(key == "close"))
            dialog.present(self)

        def on_close_page(self, tabs, page):
            term = page.get_child()

            def finish(yes):
                tabs.close_page_finish(page, yes)
                if yes:
                    if term.pid:
                        try:
                            os.kill(term.pid, signal.SIGHUP)
                        except OSError:
                            pass
                    if not tabs.get_n_pages():
                        self.destroy()
            if term.busy():
                self.ask(finish)
            else:
                finish(True)
            return True

        def on_close_request(self, _w):
            if self.closing or not any(t.busy() for t in self.terms()):
                return False

            def answer(yes):
                if yes:
                    self.closing = True
                    self.destroy()
            self.ask(answer)
            return True

    class App(Adw.Application):
        def __init__(self):
            super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)

        def do_command_line(self, line):
            cwd, command = parse_args(line.get_arguments()[1:], line.get_cwd() or GLib.get_home_dir())
            win = Window(self)                      # each start opens its own window, like a terminal should
            win.add(cwd, command)
            win.present()
            return 0

    # window class = app id, for the taskbar
    GLib.set_prgname(APP_ID)
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
