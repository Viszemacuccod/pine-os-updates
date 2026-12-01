#!/usr/bin/python3
"""Pine Text Editor: plain text files in tabs, like Windows' Notepad. Usage: pine-texteditor [FILE...]"""
import os
import sys
import tempfile

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in ("/usr/lib/pine-settings", os.path.join(_HERE, "..", "pine-settings")):
    if os.path.isdir(_p):
        sys.path.insert(0, _p)

import gettext  # noqa: E402
_ = gettext.translation("pine", fallback=True).gettext

APP_ID = "org.pineos.TextEditor"
LIMIT = 20 * 1024 * 1024


def read_text(path):
    """(text with "\n" line ends, encoding, line end) of a text file; ValueError if it isn't one."""
    if os.path.getsize(path) > LIMIT:
        raise ValueError(_("This file is too big for the text editor."))
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        encoding = "utf-16"
    elif b"\0" in data:
        raise ValueError(_("This is not a text file."))
    else:
        encoding = "utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8"
    try:
        text = data.decode(encoding)
    except UnicodeDecodeError:
        encoding = "latin-1"                     # every byte survives a round trip
        text = data.decode(encoding)
    newline = "\r\n" if "\r\n" in text else "\n"
    return text.replace("\r\n", "\n"), encoding, newline


def write_text(path, text, encoding="utf-8", newline="\n"):
    """Save without ever leaving a half-written file; returns the encoding used."""
    text = text.replace("\n", newline)
    try:
        data = text.encode(encoding)
    except UnicodeEncodeError:
        encoding = "utf-8"
        data = text.encode(encoding)
    real = os.path.realpath(path)                # a link stays a link
    try:
        mode = os.stat(real).st_mode & 0o7777
    except FileNotFoundError:
        mask = os.umask(0)
        os.umask(mask)
        mode = 0o666 & ~mask
    handle, tmp = tempfile.mkstemp(dir=os.path.dirname(real), prefix=".pine-save-")
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.chmod(tmp, mode)
        os.replace(tmp, real)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return encoding


def main():
    import gi
    gi.require_version("Gtk", "4.0")
    gi.require_version("Adw", "1")
    from gi.repository import Adw, Gio, GLib, Gtk
    import look

    class Doc(Gtk.ScrolledWindow):
        def __init__(self):
            super().__init__(vexpand=True, hexpand=True)
            self.path, self.encoding, self.newline = None, "utf-8", "\n"
            self.view = Gtk.TextView(monospace=True, top_margin=10, bottom_margin=10, left_margin=14,
                                     right_margin=14, wrap_mode=Gtk.WrapMode.WORD_CHAR)
            self.view.get_buffer().set_enable_undo(True)
            self.set_child(self.view)

        def name(self):
            return os.path.basename(self.path) if self.path else _("Untitled")

        def modified(self):
            return self.view.get_buffer().get_modified()

        def text(self):
            b = self.view.get_buffer()
            return b.get_text(b.get_start_iter(), b.get_end_iter(), True)

    class Window(Adw.ApplicationWindow):
        def __init__(self, app):
            super().__init__(application=app, title=_("Text Editor"))
            self.set_default_size(880, 620)
            look.apply()
            self.closing = False
            self.tabs = Adw.TabView()
            self.tabs.connect("close-page", self.on_close_page)
            self.tabs.connect("notify::selected-page", lambda *_a: self.retitle())
            self.title_w = Adw.WindowTitle(title=_("Text Editor"))
            header = Adw.HeaderBar(title_widget=self.title_w)
            for icon, tip, fn in (("tab-new-symbolic", _("New"), lambda: self.add_doc()),
                                  ("document-open-symbolic", _("Open"), self.open_dialog)):
                header.pack_start(self.button(icon, tip, fn))
            header.pack_end(self.button("edit-find-symbolic", _("Find"), self.toggle_find))
            self.wrap = Gtk.ToggleButton(icon_name="format-justify-left-symbolic", active=True,
                                         tooltip_text=_("Word wrap"))
            self.wrap.connect("toggled", lambda _b: [self.apply_wrap(d) for d in self.docs()])
            header.pack_end(self.wrap)
            header.pack_end(self.button("document-save-as-symbolic", _("Save as"), lambda: self.save_as(self.doc())))
            header.pack_end(self.button("document-save-symbolic", _("Save"), lambda: self.save(self.doc())))
            self.find = Gtk.SearchEntry(placeholder_text=_("Find"), hexpand=True)
            self.find.connect("search-changed", lambda _e: self.search(False))
            self.find.connect("activate", lambda _e: self.search(True))
            self.find.connect("stop-search", lambda _e: self.toggle_find())
            self.findbar = Gtk.SearchBar(child=self.find)
            self.toasts = Adw.ToastOverlay(child=self.tabs)
            box = Adw.ToolbarView(content=self.toasts)
            box.add_top_bar(header)
            box.add_top_bar(Adw.TabBar(view=self.tabs))
            box.add_top_bar(self.findbar)
            self.set_content(box)
            keys = Gtk.ShortcutController(scope=Gtk.ShortcutScope.GLOBAL)
            for accel, fn in (("<Control>n", self.add_doc), ("<Control>t", self.add_doc),
                              ("<Control>o", self.open_dialog), ("<Control>s", lambda: self.save(self.doc())),
                              ("<Control><Shift>s", lambda: self.save_as(self.doc())), ("<Control>f", self.toggle_find),
                              ("<Control>w", lambda: self.tabs.close_page(self.tabs.get_selected_page()))):
                keys.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string(accel),
                                               action=Gtk.CallbackAction.new(lambda *_a, f=fn: f() or True)))
            self.add_controller(keys)
            self.connect("close-request", self.on_close_request)

        def button(self, icon, tip, fn):
            b = Gtk.Button(icon_name=icon, tooltip_text=tip)
            b.connect("clicked", lambda _b: fn())
            return b

        def say(self, text):
            self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text)))

        def docs(self):
            return [self.tabs.get_nth_page(i).get_child() for i in range(self.tabs.get_n_pages())]

        def doc(self):
            page = self.tabs.get_selected_page()
            return page.get_child() if page else None

        def apply_wrap(self, doc):
            doc.view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR if self.wrap.get_active() else Gtk.WrapMode.NONE)

        def add_doc(self):
            doc = Doc()
            self.apply_wrap(doc)
            page = self.tabs.append(doc)
            doc.view.get_buffer().connect("modified-changed", lambda _b: self.retitle())
            page.set_title(doc.name())
            self.tabs.set_selected_page(page)
            doc.view.grab_focus()
            return doc

        def retitle(self):
            for i in range(self.tabs.get_n_pages()):
                page = self.tabs.get_nth_page(i)
                doc = page.get_child()
                page.set_title(("• " if doc.modified() else "") + doc.name())
            doc = self.doc()
            self.title_w.set_title((("• " if doc.modified() else "") + doc.name()) if doc else _("Text Editor"))
            self.title_w.set_subtitle(os.path.dirname(doc.path) if doc and doc.path else "")

        def open_path(self, path):
            path = os.path.abspath(path)
            for i, doc in enumerate(self.docs()):
                if doc.path == path:
                    self.tabs.set_selected_page(self.tabs.get_nth_page(i))
                    return
            try:
                text, encoding, newline = read_text(path) if os.path.exists(path) else ("", "utf-8", "\n")
            except (OSError, ValueError) as e:
                self.say(str(e))
                return
            doc = self.doc()
            if not doc or doc.path or doc.modified() or doc.text():
                doc = self.add_doc()
            doc.path, doc.encoding, doc.newline = path, encoding, newline
            b = doc.view.get_buffer()
            b.begin_irreversible_action()
            b.set_text(text)
            b.end_irreversible_action()
            b.set_modified(False)
            b.place_cursor(b.get_start_iter())
            self.retitle()

        def open_dialog(self):
            def done(dialog, result):
                try:
                    files = dialog.open_multiple_finish(result)
                except GLib.Error:
                    return
                for i in range(files.get_n_items()):
                    self.open_path(files.get_item(i).get_path())
            Gtk.FileDialog(title=_("Open")).open_multiple(self, None, done)

        def save(self, doc, then=None):
            if not doc:
                return
            if not doc.path:
                self.save_as(doc, then)
                return
            try:
                doc.encoding = write_text(doc.path, doc.text(), doc.encoding, doc.newline)
            except OSError as e:
                self.say(_("Not saved: {error}").format(error=e.strerror or e))
                return
            doc.view.get_buffer().set_modified(False)
            self.retitle()
            if then:
                then()

        def save_as(self, doc, then=None):
            if not doc:
                return

            def done(dialog, result):
                try:
                    chosen = dialog.save_finish(result)
                except GLib.Error:
                    return
                doc.path = chosen.get_path()
                self.save(doc, then)
            Gtk.FileDialog(title=_("Save as"), initial_name=doc.name() if doc.path else _("Untitled") + ".txt"
                           ).save(self, None, done)

        def toggle_find(self):
            on = not self.findbar.get_search_mode()
            self.findbar.set_search_mode(on)
            (self.find if on else self.doc().view).grab_focus()

        def search(self, next_one):
            doc, what = self.doc(), self.find.get_text()
            if not doc or not what:
                return
            b = doc.view.get_buffer()
            bounds = b.get_selection_bounds()
            start = (bounds[1] if next_one else bounds[0]) if bounds else b.get_start_iter()
            flags = Gtk.TextSearchFlags.CASE_INSENSITIVE
            found = start.forward_search(what, flags, None) or b.get_start_iter().forward_search(what, flags, None)
            if found:
                b.select_range(found[0], found[1])
                doc.view.scroll_to_iter(found[0], 0.1, False, 0, 0)

        def ask(self, names, answer):
            """answer("save" | "discard" | "cancel")"""
            dialog = Adw.AlertDialog(heading=_("Save changes?"), body=names)
            for key, label in (("cancel", _("Cancel")), ("discard", _("Don't save")), ("save", _("Save"))):
                dialog.add_response(key, label)
            dialog.set_response_appearance("save", Adw.ResponseAppearance.SUGGESTED)
            dialog.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
            dialog.set_close_response("cancel")
            dialog.connect("response", lambda _d, key: answer(key))
            dialog.present(self)

        def on_close_page(self, tabs, page):
            doc = page.get_child()

            def finish(yes):
                tabs.close_page_finish(page, yes)
                if yes and not tabs.get_n_pages():
                    self.destroy()
            if not doc.modified():
                finish(True)
                return True

            def answer(key):
                if key == "save":
                    self.save(doc, lambda: finish(True))
                    if doc.modified():
                        finish(False)
                else:
                    finish(key == "discard")
            self.ask(doc.name(), answer)
            return True

        def on_close_request(self, _w):
            changed = [d for d in self.docs() if d.modified()]
            if not changed or self.closing:
                return False

            def answer(key):
                if key == "discard":
                    self.closing = True
                    self.destroy()
                elif key == "save":
                    def next_one():
                        left = [d for d in self.docs() if d.modified()]
                        if left:
                            self.save(left[0], next_one)       # stops here if one isn't saved
                        else:
                            self.destroy()
                    next_one()
            self.ask(", ".join(d.name() for d in changed), answer)
            return True

    class App(Adw.Application):
        def __init__(self):
            super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_OPEN)

        def window(self):
            win = self.props.active_window
            if not win:
                win = Window(self)
                win.add_doc()
            win.present()
            return win

        def do_activate(self):
            self.window()

        def do_open(self, files, _n, _hint):
            win = self.window()
            for f in files:
                if f.get_path():
                    win.open_path(f.get_path())

    # window class = app id, for the taskbar
    GLib.set_prgname(APP_ID)
    return App().run(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
