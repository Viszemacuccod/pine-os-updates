"""Self-check of the three animation modes (no GTK needed): python tools/test-animations.py"""
import os
import pathlib
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "distro/config/includes.chroot/usr/lib/pine-settings"))
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()
import theme  # noqa: E402

os.makedirs(os.path.join(os.environ["XDG_CONFIG_HOME"], "pine"))
for mode in theme.MODES:
    conf = theme.picom_conf(mode)
    assert "$" not in conf.replace("$state", ""), mode                    # every placeholder filled
    for a, b in ("{}", "()", "[]"):
        assert conf.count(a) == conf.count(b), (mode, a)
    smooth = mode == "smooth"
    assert ("window_type = 'dialog'" in conf) == smooth, mode
    if smooth:
        # app rules that switch animation off must still come after the new general ones
        assert conf.index("window_type = 'dock'\";") < conf.index("class_g = 'Pine-veil'")
        assert conf.index("window_type = 'dialog'") < conf.index("class_g = 'Pine-emoji'")
    with open(os.path.join(os.environ["XDG_CONFIG_HOME"], "pine", "settings.json"), "w") as f:
        f.write('{"motion": "%s"}' % mode)
    for css in (theme.gtk3_css(), theme.gtk4_css()):
        assert ("/* smooth animations */" in css) == smooth, mode
print("ok")
