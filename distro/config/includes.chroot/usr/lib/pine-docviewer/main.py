#!/usr/bin/python3
"""Pine Document Viewer: PDF files. Usage: pine-docviewer [FILE...]"""
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in ("/usr/lib/pine-settings", os.path.join(_HERE, "..", "pine-settings")):
    if os.path.isdir(_p):
        sys.path.insert(0, _p)

import gettext  # noqa: E402
_ = gettext.translation("pine", fallback=True).gettext

APP_ID = "org.pineos.DocumentViewer"


def step_zoom(zoom, direction):
    """The next zoom step up (1) or down (-1), between 25 % and 400 %."""
    return round(max(0.25, min(4.0, zoom * (1.2 if direction > 0 else 1 / 1.2))), 3)


def main():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    gi.require_version("Poppler", "0.18")
    from gi.repository import Adw, Gio, GLib, GObject, Gtk, Poppler
    import look

    class Page(GObject.Object):
        def __init__(self, index):
            super().__init__()
            self.index = index

    class Window(Adw.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title=_("Document Viewer"))
            self.set_default_size(900, 720)
            look.apply()
            self.doc, self.zoom = None, 1.25
            self.title_w = Adw.WindowTitle(title=_("Document Viewer"))
            header = Adw.HeaderBar(title_widget=self.title_w)
            header.pack_start(self.button("document-open-symbolic", _("Open"), self.open_dialog))
            self.number = Gtk.SpinButton.new_with_range(1, 1, 1)
            self.number.set_tooltip_text(_("Page"))
            self.following = False                       # the number follows the scrolling, it doesn't scroll
            self.row_extra = 20                          # room a page's row takes besides the page (measured)
            self.at, self.hold = 0, 0.0                  # page at the top; no following until this time
            self.number.connect("value-changed", lambda s: not self.following and self.go(int(s.get_value()) - 1))
            self.count = Gtk.Label()
            header.pack_start(self.number)
            header.pack_start(self.count)
            for icon, tip, fn in (("printer-symbolic", _("Print"), self.print_doc),
                                  ("zoom-in-symbolic", _("Zoom in"), lambda: self.set_zoom(step_zoom(self.zoom, 1))),
                                  ("zoom-fit-best-symbolic", _("Fit width"), self.fit),
                                  ("zoom-out-symbolic", _("Zoom out"), lambda: self.set_zoom(step_zoom(self.zoom, -1)))):
                header.pack_end(self.button(icon, tip, fn))
            # a list view makes (and draws) only the pages in sight
            self.model = Gio.ListStore(item_type=Page)
            factory = Gtk.SignalListItemFactory()
            factory.connect("setup", lambda _f, item: item.set_child(
                Gtk.DrawingArea(halign=Gtk.Align.CENTER, margin_top=8, margin_bottom=8)))
            factory.connect("bind", lambda _f, item: self.bind(item.get_child(), item.get_item().index))
            self.list = Gtk.ListView(model=Gtk.NoSelection(model=self.model), factory=factory)
            self.scroll = Gtk.ScrolledWindow(vexpand=True, child=self.list)
            self.scroll.get_vadjustment().connect("value-changed", lambda _a: self.track())
            self.status = Adw.StatusPage(icon_name="x-office-document-symbolic", title=_("Open a PDF file"))
            self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150)
            self.stack.add_named(self.status, "empty")
            self.stack.add_named(self.scroll, "doc")
            box = Adw.ToolbarView(content=self.stack)
            box.add_top_bar(header)
            self.set_content(box)
            keys = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)
            for accel, fn in (("<Control>o", self.open_dialog), ("<Control>p", self.print_doc),
                              ("<Control>plus", lambda: self.set_zoom(step_zoom(self.zoom, 1))),
                              ("<Control>equal", lambda: self.set_zoom(step_zoom(self.zoom, 1))),
                              ("<Control>minus", lambda: self.set_zoom(step_zoom(self.zoom, -1)))):
                keys.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string(accel),
                                               action=Gtk.CallbackAction.new(lambda *_a, f=fn: f() or True)))
            self.add_controller(keys)

        def button(self, icon, tip, fn):
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.connect("clicked", lambda _b: fn())
            return b

        def bind(self, area, index):
            page = self.doc.get_page(index)
            width, height = page.get_size()
            area.pine_index = index
            area.set_content_width(int(width * self.zoom))
            area.set_content_height(int(height * self.zoom))

            def draw(_a, cr, w, h):
                cr.set_source_rgb(1, 1, 1)              # the paper
                cr.paint()
                cr.scale(self.zoom, self.zoom)
                page.render(cr)
            area.set_draw_func(draw)
            area.queue_draw()

            def measure():
                row = area.get_parent()
                if row is not None and area.get_height() > 0:
                    self.row_extra = row.get_height() - area.get_height()
            GLib.idle_add(lambda: measure() or False)

        def load(self, path, password=None):
            try:
                doc = Poppler.Document.new_from_file(Gio.File.new_for_path(path).get_uri(), password)
            except GLib.Error as e:
                if e.matches(Poppler.error_quark(), Poppler.Error.ENCRYPTED):
                    self.ask_password(path)
                    return
                self.status.set_title(_("This file could not be opened"))
                self.status.set_description(GLib.markup_escape_text(e.message))
                self.stack.set_visible_child_name("empty")
                return
            self.doc = doc
            self.title_w.set_title(os.path.basename(path))
            n = doc.get_n_pages()
            self.number.set_range(1, max(n, 1))
            self.following = True
            self.number.set_value(1)
            self.following = False
            self.count.set_text(f"/ {n}")
            self.refill()
            self.stack.set_visible_child_name("doc")

        def ask_password(self, path):
            entry = Gtk.PasswordEntry(show_peek_icon=True)
            dialog = Adw.AlertDialog(heading=_("This file has a password"), extra_child=entry)
            dialog.add_response("cancel", _("Cancel"))
            dialog.add_response("open", _("Open"))
            dialog.set_default_response("open")
            entry.connect("activate", lambda _e: (dialog.close(), self.load(path, entry.get_text())))
            dialog.connect("response", lambda _d, key: key == "open" and self.load(path, entry.get_text()))
            dialog.present(self)

        def refill(self):
            self.model.remove_all()
            for i in range(self.doc.get_n_pages()):
                self.model.append(Page(i))

        def set_zoom(self, zoom):
            if not self.doc:
                return
            at = self.at
            self.zoom = zoom
            self.refill()
            GLib.idle_add(lambda: self.go(at) and False)

        def fit(self):
            if self.doc:
                width = self.doc.get_page(0).get_size()[0]
                self.set_zoom(max(0.25, min(4.0, (self.scroll.get_width() - 40) / width)))

        def track(self):
            """The page number shows the page at the top of the window."""
            if not self.doc or time.monotonic() < self.hold:
                return
            w = self.list.pick(self.list.get_width() / 2, 24, Gtk.PickFlags.DEFAULT)
            while w is not None and not hasattr(w, "pine_index"):
                w = w.get_parent()
            if w is not None:
                self.at = w.pine_index
                self.following = True
                self.number.set_value(w.pine_index + 1)
                self.following = False

        def go(self, index):
            """Scroll so that the page is at the top. Every page's place is known (its height times
            the zoom): asking the list view only brings the page into sight, and pages it has
            not drawn yet are just estimated."""
            if self.doc and 0 <= index < self.doc.get_n_pages():
                self.at = index
                self.hold = time.monotonic() + 0.8       # the scrolling is ours: the number stays

                def place():
                    top = sum(int(self.doc.get_page(i).get_size()[1] * self.zoom) + self.row_extra for i in range(index))
                    self.scroll.get_vadjustment().set_value(top)
                place()
                GLib.timeout_add(300, lambda: place() or False)      # again once the rows are measured

        def open_dialog(self):
            pdf = Gtk.FileFilter(name="PDF")
            pdf.add_mime_type("application/pdf")
            filters = Gio.ListStore(item_type=Gtk.FileFilter)
            filters.append(pdf)

            def done(dialog, result):
                try:
                    self.load(dialog.open_finish(result).get_path())
                except GLib.Error:
                    pass
            Gtk.FileDialog(title=_("Open"), filters=filters).open(self, None, done)

        def print_doc(self):
            if not self.doc:
                return
            job = Gtk.PrintOperation(n_pages=self.doc.get_n_pages())
            job.connect("draw-page", lambda _o, context, n: self.doc.get_page(n).render_for_printing(
                context.get_cairo_context()))
            job.set_use_full_page(True)
            job.run(Gtk.PrintOperationAction.PRINT_DIALOG, self)

    class App(Adw.Application):
        def __init__(self):
            super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)

        def do_activate(self):
            Window(self).present()

        def do_open(self, files, _n, _hint):
            for f in files:
                win = Window(self)
                win.present()
                if f.get_path():
                    win.load(f.get_path())

    # window class = app id, for the taskbar
    GLib.set_prgname(APP_ID)
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
