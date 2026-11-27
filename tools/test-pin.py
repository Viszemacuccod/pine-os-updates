"""Self-check of the taskbar pin list editing (no GTK needed): python tools/test-pin.py"""
import ast
import os
import pathlib
from types import SimpleNamespace as R

src = pathlib.Path(__file__).parent.parent / "distro/config/includes.chroot/usr/lib/pine-tools/pin.py"
tree = ast.parse(src.read_text(encoding="utf-8"))
env = {"os": os}
for name in ("add_pins", "remove_pins", "taskbar_rect", "array_ints"):
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    exec(compile(ast.Module([fn], []), str(src), "exec"), env)
add, rect = env["add_pins"], env["taskbar_rect"]

old = "[user]\npinned=firefox-esr;/usr/share/applications/org.pineos.Files.desktop;\niconSize=26\n"
new = add(old, ["org.pineos.Files", "firefox-esr", "mousepad", "mousepad"])
assert new == ("[user]\npinned=firefox-esr;/usr/share/applications/org.pineos.Files.desktop;mousepad;\niconSize=26\n"), new
assert add(new, ["mousepad"]) == new
assert add("[user]\niconSize=26\n", ["a"]) == "[user]\npinned=a;\niconSize=26\n"
assert add("", ["a"]) == "[user]\npinned=a;\n"
gone = env["remove_pins"](new, ["org.pineos.Files", "mousepad"])
assert gone == "[user]\npinned=firefox-esr;\niconSize=26\n", gone
screen = R(x=0, y=0, width=1280, height=800)
assert rect(screen, R(x=0, y=0, width=1280, height=752)) == (0, 752, 1280, 48)
assert rect(screen, screen) is None
# xfconf-query's header holds a number too: it must not count (it once put a plugin that
# didn't exist on the taskbar)
assert env["array_ints"]("Value is an array with 8 items:\n\n1\n2\n10\n") == [1, 2, 10]
# taskbar right-click: only app and tray icons keep XFCE's own menus
bar = src.parent / "taskbar.py"
body = ast.parse(bar.read_text(encoding="utf-8")).body
env2 = {}
exec(compile(ast.Module([n for n in body if (isinstance(n, ast.Assign) and n.targets[0].__dict__.get("id") == "OWN_MENU")
                         or (isinstance(n, ast.FunctionDef) and n.name == "keeps_own_menu")], []), str(bar), "exec"), env2)
own = env2["keeps_own_menu"]
assert own("wrapper-2.0\0/usr/lib/xfce4/panel/plugins/libdocklike.so") and own("x/libsystray.so")
assert not own("wrapper-2.0\0/usr/lib/xfce4/panel/plugins/libgenmon.so") and not own("x/libwhiskermenu.so")
print("ok")
