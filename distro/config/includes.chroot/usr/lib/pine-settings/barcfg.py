"""Pine Bar settings (no GTK here, so Pine Settings, which is GTK 4, can read them too)."""
import json
import os
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "pine", "settings.json")
DEFAULT = dict(
    widgets=["start", "apps", "spacer", "cpu", "ram", "net", "tray", "status", "clock"],
    pos="bottom", style="floating", icon=32,
    pins=["org.pineos.Files.desktop", "firefox-esr.desktop", "org.pineos.Terminal.desktop", "org.pineos.Settings.desktop"])
WIDGETS = ("start", "apps", "spacer", "cpu", "ram", "net", "temp", "tray", "status", "clock", "notif")
OLD = {"quick": "status", "volume": "status", "battery": "status"}     # names of earlier versions
def load():
    try:
        with open(CONFIG) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}
def bar_cfg(cfg=None):
    """The saved bar settings, completed with the defaults (unknown widgets dropped)."""
    cfg = load() if cfg is None else cfg
    b = dict(DEFAULT)
    saved = cfg.get("bar") or {}
    b.update({k: v for k, v in saved.items() if k in ("widgets", "pins")})
    lay = cfg.get("layout") or {}                 # position, shape and icon size are the layout's
    seen, out = set(), []
    for w in (OLD.get(w, w) for w in b["widgets"]):
        if w in WIDGETS and (w == "spacer" or w not in seen):       # any number of spaces, everything else once
            seen.add(w)
            out.append(w)
    b["widgets"] = out
    b["pos"] = lay.get("dock_pos") if lay.get("dock_pos") in ("bottom", "top") else "bottom"
    b["style"] = lay.get("dock_style") if lay.get("dock_style") in ("floating", "full") else "floating"
    b["icon"] = lay.get("icon") if lay.get("icon") in (24, 32, 40, 48, 56) else 32
    return b


_SOFT = []


def soft_gl():
    """True without a real graphics card (VM, old PC): blur would run on the processor and lag, so
    Liquid Glass stays unblurred there and uses a denser tint instead (same test as pine-picom)."""
    if not _SOFT:
        import subprocess
        try:
            out = subprocess.run(["glxinfo", "-B"], capture_output=True, text=True, timeout=5).stdout.lower()
        except (OSError, subprocess.SubprocessError):
            out = ""
        line = next((l for l in out.splitlines() if "renderer string" in l), "")
        _SOFT.append(not line or any(w in line for w in ("llvmpipe", "softpipe", "software rasterizer")))
    return _SOFT[0]
