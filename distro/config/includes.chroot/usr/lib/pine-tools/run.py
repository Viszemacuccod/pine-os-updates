#!/usr/bin/python3
"""Pine Run (Win+R): type a program, a folder, a file or a web address, like "Run" on Windows."""
import os
import shlex
import shutil
import subprocess

import gettext
_ = gettext.translation("pine", fallback=True).gettext


def command_for(text):
    """The command that does what was typed, or None if there is no such thing."""
    text = text.strip()
    if not text:
        return None
    path = os.path.expanduser(text)
    if os.path.isdir(path) or (os.path.isfile(path) and not os.access(path, os.X_OK)):
        return ["xdg-open", path]
    if text.startswith(("http://", "https://", "www.")):
        return ["xdg-open", text if "://" in text else "https://" + text]
    try:
        argv = shlex.split(text)
    except ValueError:                       # an unfinished quote
        return None
    argv[0] = os.path.expanduser(argv[0])
    return argv if shutil.which(argv[0]) else None


def main():
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import GLib, Gtk
    GLib.set_prgname("pine-run")
    box = Gtk.Dialog(title=_("Run"), use_header_bar=1)
    box.set_default_size(440, -1)
    box.set_resizable(False)
    box.set_position(Gtk.WindowPosition.CENTER)
    box.add_button(_("Cancel"), Gtk.ResponseType.CANCEL)
    box.add_button(_("Open"), Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
    box.set_default_response(Gtk.ResponseType.OK)
    area = box.get_content_area()
    area.set_spacing(10)
    area.set_property("margin", 16)
    label = Gtk.Label(label=_("Type the name of a program, folder or web address"), xalign=0, wrap=True)
    entry = Gtk.Entry(activates_default=True)
    entry.get_accessible().set_name(_("Run"))
    error = Gtk.Label(xalign=0, wrap=True, no_show_all=True)
    for w in (label, entry, error):
        area.add(w)
    box.show_all()
    while box.run() == Gtk.ResponseType.OK:
        argv = command_for(entry.get_text())
        if argv:
            subprocess.Popen(argv, start_new_session=True, cwd=os.path.expanduser("~"))
            break
        error.set_text(_("There is nothing by that name."))
        error.show()
        entry.grab_focus()
    box.destroy()


if __name__ == "__main__":
    main()
