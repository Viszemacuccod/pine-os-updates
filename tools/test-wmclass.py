"""Every Pine app window the taskbar must match sets its window class: python tools/test-wmclass.py"""
import pathlib

inc = pathlib.Path(__file__).parent.parent / "distro/config/includes.chroot/usr"
missing = []
for desktop in sorted((inc / "share/applications").glob("org.pineos.*.desktop")):
    text = desktop.read_text(encoding="utf-8")
    if "StartupWMClass=org.pineos." not in text:
        continue
    name = next(l for l in text.splitlines() if l.startswith("Exec=")).split()[0][5:]
    kind = name.removeprefix("pine-")
    source = {"page": "pine-settings/page_app.py", "settings": "pine-settings/main.py",
              "welcome": "pine-welcome/welcome.py"}.get(kind, f"pine-{kind}/main.py")
    if "set_prgname(" not in (inc / "lib" / source).read_text(encoding="utf-8"):
        missing.append(source)
assert not missing, missing
print("ok")
