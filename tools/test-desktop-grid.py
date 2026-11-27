"""Self-check of the desktop grid fitting in pine-desktop-icons: python tools/test-desktop-grid.py"""
import ast
import pathlib
import re

src = pathlib.Path(__file__).parent.parent / "distro/config/includes.chroot/usr/libexec/pine-desktop-icons"
code = re.search(r"(def percent\(.*?\n)\n\n", src.read_text(encoding="utf-8"), re.S).group(1)
env = {}
exec(compile(ast.parse(code), str(src), "exec"), env)
for space, target, base in [(w, 108, 130) for w in (1024, 1280, 1366, 1600, 1920, 2560, 3840)] + \
                           [(h, 90, 100) for h in (552, 672, 720, 752, 852, 1032, 1392, 2112)]:
    p = env["percent"](space, target, base)
    cell = p * base // 100
    cells = space // cell
    margin = (space - cells * cell) / 2
    assert 50 <= p <= 150 and abs(cell - target) <= 9 and margin <= 12, (space, p, cell, margin)
    print(f"{space}: {p}% -> {cells} x {cell}px, margin {margin:.0f}px")
print("ok")
