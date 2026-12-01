"""Self-check of the two animation modes (on / off) (no GTK needed): python tools/test-animations.py"""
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
    # picom 12 runs no animation written outside the rules
    assert conf.rstrip().endswith(");") and "\nanimations" not in conf, mode
    assert ("match = \"window_type = 'dialog'\";" in conf) == smooth, mode
    if smooth:
        # app rules that switch animation off must still come after the new general ones
        assert conf.index("window_type = 'dock'\";") < conf.index("class_g = 'Pine-veil'")
        assert conf.index("match = \"window_type = 'dialog'\";") < conf.index("class_g = 'Pine-emoji'")
    with open(os.path.join(os.environ["XDG_CONFIG_HOME"], "pine", "settings.json"), "w") as f:
        f.write('{"motion": "%s"}' % mode)
    for css in (theme.gtk3_css(), theme.gtk4_css()):
        assert ("/* smooth animations */" in css) == smooth, mode
assert theme.MODES == ("smooth", "off")
# old settings: Minimalistic and "animations on" become on, "off" stays off
for cfg, want in (({"motion": "fast"}, "smooth"), ({}, "smooth"), ({"animations": True}, "smooth"),
                  ({"animations": False}, "off"), ({"motion": "off"}, "off"), ({"motion": "smooth"}, "smooth")):
    assert theme.motion_mode(cfg) == want, cfg
print("ok")
