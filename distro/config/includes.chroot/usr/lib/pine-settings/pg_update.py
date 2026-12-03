"""Pine Update: look for and install updates - by hand, when the user wants.

  Check for updates  = refresh the package lists (like "sudo apt update") and collect:
                       system updates (Debian), apps (Flatpak), drivers for this hardware,
                       firmware (fwupd / LVFS)
  Install            = download and install (like "sudo apt upgrade"), with progress
While installing, the computer can't be shut down, restarted or put to sleep (a logind
inhibitor), and closing the window doesn't stop it. Only security updates may install by
themselves (the switch at the bottom); nothing else happens without the user.

A new Pine OS version (the pine-desktop package from the Pine repository) is shown apart
from the other updates, as a system update with its news (the Pine-News fields of the
package, written by tools/build-pine-debs.sh from NEWS). "Install" for the other updates
leaves it alone: it is only installed with its own "Update now" button.
"""
import datetime
import json
import os
import re
import subprocess
import urllib.request

from gi.repository import Adw, Gio, GLib, Gtk

import common as c
import pg_drivers

PAGES, SEARCH = {}, []
AUTO_FILE = "/etc/apt/apt.conf.d/20auto-upgrades"
WHY = "Updates are being installed. Please wait until they finish."

PINE_PKG = "pine-desktop"
# Installing goes through plain apt as root (pkexec): PackageKit's own password request failed
# on installed systems ("Failed to obtain authentication"), "sudo apt upgrade" never did
UPDATE_HELPER = "/usr/libexec/pine-apt"
STATE = {"phase": "idle", "checked": None, "error": None,
         "system": [], "apps": [], "drivers": [], "firmware": [], "pine": None,
         "task": "", "fraction": None, "ui": None}


# ================================================================ looking for updates
def parse_debs(out):
    pkgs = []
    for line in out.splitlines():
        m = re.match(r"^(\S+?)/(\S+) (\S+) \S+ \[upgradable from: (\S+)\]", line)
        if m:
            pkgs.append({"name": m.group(1), "new": m.group(3), "old": m.group(4),
                         "security": "security" in m.group(2)})
    return pkgs


def installed(pkg):
    rc, out, _ = c.run(["dpkg-query", "-W", "-f=${Status}", pkg])
    return rc == 0 and "install ok installed" in out


def available(pkg):
    _, out, _ = c.run(["apt-cache", "policy", pkg])
    return re.search(r"Candidate: (?!\(none\))\S+", out) is not None


def vname(text):
    """A version as people see it: "0.8.7 stable" -> "0.8.7-stable"."""
    return "-".join(text.split())


def pine_version():
    """The Pine OS version this computer runs (os-release), e.g. "0.8.7-stable"."""
    try:
        with open("/etc/os-release") as f:
            text = f.read()
    except OSError:
        return ""
    m = re.search(r'^VERSION="?([^"\n]+)', text, re.M) or re.search(r'^VERSION_ID="?([^"\n]+)', text, re.M)
    return vname(m.group(1)) if m else ""


def pine_fields(version):
    """The control fields of that pine-desktop version: {name: [lines]}."""
    _, out, _ = c.run(["apt-cache", "show", f"{PINE_PKG}={version}"])
    fields, cur = {}, None
    for line in out.split("\n\n")[0].splitlines():
        if line[:1] in (" ", "\t") and cur:
            fields[cur].append(line.strip())
        elif ":" in line:
            cur, _, val = line.partition(":")
            fields[cur] = [val.strip()] if val.strip() else []
        else:
            cur = None
    return fields


def pine_news(fields):
    """What's new in that version, in the user's language if there is a text for it:
    the "- " lines of the package's Pine-News(-<lang>) field."""
    for lang in [l.split(".")[0] for l in GLib.get_language_names()] + [""]:
        key = f"Pine-News-{lang}" if lang else "Pine-News"
        if key in fields:
            return [l[1:].strip() if l.startswith("-") else l for l in fields[key] if l and l != "."]
    return []


def find_pine(system):
    """Takes pine-desktop out of the system updates: {"old", "new", "news"} or None.
    "new" is the full name (e.g. "0.8.8-beta") when the package says it (Pine-Version-Name,
    since 0.8.8), else the bare number."""
    for p in system:
        if p["name"] == PINE_PKG:
            system.remove(p)
            fields = pine_fields(p["new"])
            name = (fields.get("Pine-Version-Name") or [""])[0]
            return {"old": pine_version() or p["old"], "new": vname(name) if name else p["new"],
                    "number": p["new"], "news": pine_news(fields)}
    return None


def find_firmware():
    """Firmware updates from the device makers (fwupd, LVFS)."""
    if not c.have("fwupdmgr"):
        return []
    c.run(["fwupdmgr", "refresh", "--no-metadata-check"], timeout=120)
    rc, out, _ = c.run(["fwupdmgr", "get-updates", "--json"], timeout=120)
    try:
        data = json.loads(out) if out.strip().startswith("{") else {}
    except ValueError:
        data = {}
    devices = []
    for d in data.get("Devices", []):
        rel = (d.get("Releases") or [{}])[0]
        if rel:
            devices.append({"name": d.get("Name", "Device"), "id": d.get("DeviceId", ""),
                            "old": d.get("Version", "?"), "new": rel.get("Version", "?"),
                            "summary": rel.get("Summary", "")})
    return devices


FAILED = re.compile(r"^\s*(Fatal error|Failed to|Error:|E:)", re.M)


def pk_ok(rc, out, err=""):
    """pkcon can exit with 0 even when it failed (e.g. "Failed to contact PackageKit"),
    so its messages are checked too."""
    return rc in (0, 5) and not FAILED.search(out + "\n" + err)


def check():
    STATE.update(phase="checking", error=None, task="Refreshing the package lists…")
    c.WINDOW.refresh()

    def work():
        rc, rout, rerr = c.run(["pkcon", "refresh", "--noninteractive"], timeout=900)
        ok = pk_ok(rc, rout, rerr)
        _, out, _ = c.run(["apt", "list", "--upgradable"], timeout=120)
        _, fp, _ = c.run(["flatpak", "remote-ls", "--updates", "--columns=name,application"], timeout=180)
        apps = [{"name": l.split("\t")[0], "id": (l.split("\t") + [""])[1]} for l in fp.splitlines() if l.strip()]
        system = parse_debs(out)
        pine = find_pine(system)
        return ok, system, pine, apps, pg_drivers.missing_recommended(), find_firmware()

    def done(res):
        if isinstance(res, Exception):
            STATE.update(phase="idle", error=str(res))
        else:
            ok, system, pine, apps, drivers, firmware = res
            STATE.update(phase="idle", system=system, pine=pine, apps=apps, drivers=drivers, firmware=firmware,
                         checked=datetime.datetime.now() if ok else STATE["checked"],
                         error=None if ok else "Could not check for updates. Are you connected to the internet?")
        if c.WINDOW:
            c.WINDOW.refresh()
    c.call_async(work, done)


# ================================================================ installing
class Inhibit:
    """Block shutdown, restart and sleep while updates install (released when we exit,
    even if Pine Settings stops unexpectedly)."""
    def __init__(self):
        self.proc = None

    def __enter__(self):
        try:
            self.proc = subprocess.Popen(
                ["systemd-inhibit", "--what=shutdown:sleep:idle:handle-power-key:handle-suspend-key:"
                 "handle-hibernate-key:handle-lid-switch", "--who=Pine Update", f"--why={WHY}", "--mode=block",
                 "sh", "-c", f"while kill -0 {os.getpid()} 2>/dev/null; do sleep 5; done"])
        except OSError:
            self.proc = None
        return self

    def __exit__(self, *exc):
        if self.proc:
            self.proc.terminate()


def set_progress(task=None, fraction=None):
    """Update the progress area from the worker thread."""
    def apply():
        if task is not None:
            STATE["task"] = task
        STATE["fraction"] = fraction
        ui = STATE.get("ui")
        if ui:
            ui["label"].set_label(STATE["task"])
            if fraction is None:
                ui["bar"].pulse()
            else:
                ui["bar"].set_fraction(max(0.0, min(1.0, fraction)))
        return False
    GLib.idle_add(apply)


def run_step(cmd, task, share=(0.0, 1.0)):
    """Run one install command, turning its output into progress. Returns the exit code."""
    set_progress(task, share[0])
    try:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, env=dict(os.environ, LC_ALL="C.UTF-8"))
    except OSError:
        return 127
    lo, hi = share
    output = []
    for line in p.stdout:
        output.append(line)
        # apt's status lines ("dlstatus:1:23.5:Downloading", "pmstatus:pkg:80:Installing pkg")
        m = re.match(r"^(?:dl|pm)status:[^:]*:(\d+)(?:\.\d+)?:(.*)", line) or re.search(r"Percentage:\s*(\d+)", line)
        if m:
            set_progress(None, lo + (hi - lo) * int(m.group(1)) / 100)
            if m.lastindex and m.lastindex > 1 and m.group(2).strip():
                set_progress(f"{task} ({m.group(2).strip().lower()})", STATE["fraction"])
    rc = p.wait()
    text = "".join(output)
    if rc in (126, 127) and cmd[0] == "pkexec":       # pkexec: password refused / cancelled
        STATE["why"] = c._("The administrator password was not given.")
        return 1
    return rc if pk_ok(rc, text) else 1


def install(what):
    """what: "all" (system + apps), "pine" (the new Pine OS version), ("driver", item) or
    ("firmware", device)."""
    app = Gio.Application.get_default()
    app.hold()                                   # keep going if the window is closed
    STATE.update(phase="installing", error=None, task="Getting ready…", fraction=0.0, why=None)
    c.WINDOW.refresh()

    def work():
        ok = True
        with Inhibit():
            if what == "all":
                steps = []
                if STATE["system"]:
                    cmd = ["pkexec", UPDATE_HELPER, "upgrade"]
                    if STATE["pine"]:
                        # by name, so the new Pine OS version waits for its own button
                        cmd += [p["name"] for p in STATE["system"]]
                    steps.append((cmd, "Downloading and installing system updates"))
                if STATE["apps"]:
                    steps.append((["flatpak", "update", "-y", "--noninteractive"], "Updating apps"))
                for i, (cmd, task) in enumerate(steps):
                    share = (i / len(steps), (i + 1) / len(steps))
                    ok = run_step(cmd, task, share) in (0, 5) and ok   # 5 = nothing to do
            elif what == "pine":
                ok = run_step(["pkexec", UPDATE_HELPER, "upgrade", PINE_PKG],
                              "Updating Pine OS") in (0, 5)
            elif what[0] == "downgrade":
                ok = run_step(["pkexec", UPDATE_HELPER, "downgrade", what[1]["version"]],
                              c._("Going back to Pine OS {v}").format(v=what[1]["name"])) == 0
            elif what[0] == "firmware":
                ok = run_step(["fwupdmgr", "update", what[1]["id"], "-y", "--no-reboot-check"],
                              f"Updating firmware: {what[1]['name']}") == 0
        return ok

    def done(ok):
        ok = ok is True
        app.release()
        STATE.update(phase="idle", ui=None, fraction=None,
                     error=None if ok else STATE.get("why") or "Some updates were not installed. Try again later.")
        if what == "pine":
            msg = c._("Pine OS is updated") if ok else c._("Pine OS was not updated")
        elif what[0] == "downgrade":
            msg = c._("Pine OS is set back to the older version") if ok else c._("Pine OS was not set back")
            STATE["older"] = None
        else:
            msg = "Updates installed" if ok else "Some updates were not installed"
        if c.WINDOW and c.WINDOW.get_visible():
            c.toast(msg)
            check()                                 # show what is left (normally nothing)
        else:
            c.run_async(["notify-send", "-a", "Pine Update", "-i", "software-update-available", msg])
    c.call_async(work, done)


# ================================================================ automatic security updates
def auto_updates_on():
    try:
        with open(AUTO_FILE) as f:
            return re.search(r'Unattended-Upgrade\s+"1"', f.read()) is not None
    except OSError:
        return False


def set_auto(on):
    v = "1" if on else "0"
    c.root_write(AUTO_FILE, f'APT::Periodic::Update-Package-Lists "{v}";\nAPT::Periodic::Unattended-Upgrade "{v}";\n',
                 lambda ok, e: c.toast(("Security updates install by themselves" if on else "Security updates are manual too")
                                       if ok else "Not changed"))


def history():
    entries = []
    try:
        with open("/var/log/apt/history.log") as f:
            text = f.read()
    except OSError:
        return entries
    for block in text.strip().split("\n\n"):
        date = re.search(r"Start-Date: (\S+)\s+(\S+)", block)
        if not date:
            continue
        counts = []
        for key, word in (("Upgrade", "updated"), ("Install", "installed"), ("Remove", "removed")):
            m = re.search(rf"^{key}: (.*)$", block, re.M)
            if m:
                n = len(re.findall(r"\), ", m.group(1))) + 1
                counts.append(f"{n} {word}")
        if counts:
            entries.append((f"{date.group(1)} {date.group(2)[:5]}", ", ".join(counts)))
    return entries[::-1][:20]


# ================================================================ page
def progress_hero():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, hexpand=True)
    t = Gtk.Label(label="Installing updates…", xalign=0)
    t.add_css_class("title-2")
    box.append(t)
    label = Gtk.Label(label=STATE["task"], xalign=0, wrap=True)
    label.add_css_class("dim-label")
    box.append(label)
    bar = Gtk.ProgressBar()
    if STATE["fraction"] is not None:
        bar.set_fraction(STATE["fraction"])
    box.append(bar)
    warn = Gtk.Label(label="Please don't turn off your computer. Shutting down is paused until this finishes. "
                           "You can close this window: installing continues.", xalign=0, wrap=True)
    warn.add_css_class("caption")
    warn.add_css_class("dim-label")
    box.append(warn)
    STATE["ui"] = {"label": label, "bar": bar}

    def pulse():
        if STATE.get("ui") is None or STATE["ui"]["bar"] is not bar:
            return False
        if STATE["fraction"] is None:
            bar.pulse()
        return True
    GLib.timeout_add(250, pulse)
    return c.hero(widget=box)


# ================================================================ restore points (Settings > System > Recovery)
def restore_group():
    """Restore points live on the Recovery page; apt makes one before updates once they are
    set up (at most once a day, /usr/libexec/pine-restore-point)."""
    return c.group("Restore points", None, [c.row(
        "Restore points", "Made before updates once set up. Something broke? Go back to one, or reset this PC.",
        "document-revert-symbolic", nav="recovery")])


def confirm_pine(p):
    c.confirm(c._("Update to Pine OS {new}?").format(new=p["new"]),
              c._("You have Pine OS {old}. Your files and apps stay as they are. "
                  "Restart afterwards to see every change.").format(old=p["old"]),
              "Update now", lambda: install("pine"))


def version_pill(text, new=False):
    """ "current version" / "new version" next to a version number."""
    p = c.pill(text)
    if not new:
        p.add_css_class("pine-pill-dim")
    return p


def pine_group(p):
    """The new Pine OS version: its own card (the version you have and the new one), with what's new."""
    g = c.group("System update")
    btn = c.button("Update now", lambda: confirm_pine(p), "suggested-action", "software-update-available-symbolic")
    g.add(c.row(c._("Pine OS {v}").format(v=p["new"]), "Your files and apps stay as they are.", "pine-logo",
                [version_pill("new version", True), btn]))
    g.add(c.row(c._("Pine OS {v}").format(v=p["old"]), "Installed on this computer", "computer-symbolic",
                version_pill("current version")))
    if p["news"]:
        ex = Adw.ExpanderRow(title=GLib.markup_escape_text(c._("What's new")),
                             subtitle=GLib.markup_escape_text(c._("{n} changes").format(n=len(p["news"]))))
        ex.add_prefix(Gtk.Image.new_from_icon_name("starred-symbolic"))
        ex.set_expanded(True)
        for line in p["news"]:
            r = Adw.ActionRow(title=GLib.markup_escape_text(line))
            r.set_title_lines(0)
            r.add_prefix(Gtk.Image.new_from_icon_name("object-select-symbolic"))
            ex.add_row(r)
        g.add(ex)
    return g


# ================================================================ older versions (downgrade)
def repo_url():
    try:
        with open("/etc/apt/sources.list.d/pine.sources") as f:
            m = re.search(r"^URIs:\s*(https://\S+)", f.read(), re.M)
        return m.group(1).rstrip("/") if m else None
    except OSError:
        return None


def installed_version():
    rc, out, _ = c.run(["dpkg-query", "-W", "-f=${Version}", PINE_PKG])
    return out.strip() if rc == 0 else ""


def version_lt(a, b):
    return c.run(["dpkg", "--compare-versions", a, "lt", b])[0] == 0


def load_older():
    """Every published Pine OS version older than this one (the list is versions.json of the Pine repository
    on GitHub; the install helper checks its signature again before it installs anything)."""
    base = repo_url()
    if not base:
        raise OSError(c._("This computer has no Pine repository."))
    with urllib.request.urlopen(base + "/versions.json", timeout=20) as r:
        entries = json.loads(r.read(2_000_000)).get("versions", [])
    now = installed_version()
    older = [e for e in entries if e.get("version") and (not now or version_lt(e["version"], now))]
    import functools
    older.sort(key=functools.cmp_to_key(lambda a, b: -1 if version_lt(b["version"], a["version"]) else 1))
    return older


def fetch_older():
    if STATE.get("older_busy"):
        return
    STATE.update(older_busy=True, older=None, older_error=None)

    def done(res):
        STATE["older_busy"] = False
        if isinstance(res, Exception):
            STATE["older_error"] = str(res) or type(res).__name__
        else:
            STATE["older"] = res
        if c.WINDOW:
            c.WINDOW.refresh()

    def work():
        try:
            return load_older()
        except Exception as ex:          # no network, no list yet, a broken file: shown on the page
            return ex
    c.call_async(work, done)


def confirm_downgrade(e):
    c.confirm(c._("Go back to Pine OS {v}?").format(v=e["name"]),
              c._("You have Pine OS {old}. Your files and apps stay as they are, but settings made with the "
                  "newer version may not be understood by the older one. Restart afterwards.").format(old=pine_version()),
              "Go back", lambda: install(("downgrade", e)))


def build_downgrade():
    s = STATE
    if s["phase"] == "installing":
        return c.page("Older versions", progress_hero())
    if s.get("older") is None and not s.get("older_error") and not s.get("older_busy"):
        fetch_older()
    if s.get("older_busy") or (s.get("older") is None and not s.get("older_error")):
        return c.page("Older versions", c.hero(widget=c.spinner(), title="Looking for older versions…",
                                              subtitle="From the Pine repository on GitHub"))
    if s.get("older_error"):
        again = c.button("Try again", lambda: (s.update(older=None, older_error=None), c.WINDOW.refresh()),
                         "suggested-action", "view-refresh-symbolic")
        return c.page("Older versions", c.hero("network-error-symbolic", "The list could not be loaded",
                                              s["older_error"], again))
    older = s["older"]
    now = pine_version()
    g = c.group("Older versions", "Install an earlier Pine OS version, for example if the newest one causes trouble")
    g.add(c.row(c._("Pine OS {v}").format(v=now or installed_version()), "Installed on this computer", "computer-symbolic",
                version_pill("current version")))
    if not older:
        g.add(c.row("No older version is published", "Only versions that were released on GitHub can be installed",
                    "dialog-information-symbolic"))
    for e in older:
        sub = " · ".join(x for x in (e["version"], e.get("date", "")) if x)
        row = c.row(c._("Pine OS {v}").format(v=e["name"]), sub, "pine-logo",
                    c.button("Go back", lambda e=e: confirm_downgrade(e), None, "document-revert-symbolic"))
        g.add(row)
    return c.page("Older versions", g)


def build_update():
    s = STATE
    busy = s["phase"] in ("checking", "installing")
    n_updates = len(s["system"]) + len(s["apps"])
    checked = f"Last checked: {s['checked'].strftime('%H:%M')}" if s["checked"] else "Press Check for updates to see what's new"
    current = pine_version()

    if s["phase"] == "installing":
        hero = progress_hero()
    elif s["phase"] == "checking":
        hero = c.hero(widget=c.spinner(), title="Checking for updates…", subtitle=s["task"])
    elif s["pine"] and not n_updates:
        hero = c.hero("software-update-available-symbolic",
                      c._("Pine OS {new} (new version) is available").format(new=s["pine"]["new"]),
                      c._("You have {old} (current version)").format(old=s["pine"]["old"]) + " · " + c._(checked),
                      c.button("Update now", lambda: confirm_pine(s["pine"]), "suggested-action",
                               "software-update-available-symbolic"))
    elif n_updates:
        sec = sum(1 for p in s["system"] if p["security"])
        hero = c.hero("software-update-available-symbolic", f"{n_updates} update{'s' if n_updates != 1 else ''} available",
                      s["error"] or (f"{sec} security · " if sec else "") + checked,
                      c.button("Install", lambda: install("all"), "suggested-action", "folder-download-symbolic"))
    else:
        title = "You're up to date" if s["checked"] and not s["error"] else "Pine Update"
        hero = c.hero("security-high-symbolic", title, s["error"] or checked,
                      c.button("Check for updates", check, "suggested-action", "view-refresh-symbolic"))
    groups = [hero]
    # The version this computer has, always visible (the new one, if any, is in its own card)
    if current and not (s["pine"] and not busy):
        groups.append(c.group(rows=[c.row(c._("Pine OS {v}").format(v=current),
                                          "No new Pine OS version" if s["checked"] and not s["pine"] and not s["error"]
                                          else "Installed on this computer",
                                          "pine-logo", version_pill("current version"))]))
    if s["pine"] and not busy:
        groups.append(pine_group(s["pine"]))

    if n_updates and not busy:
        again =c.button(None, check, "flat", "view-refresh-symbolic")
        again.set_tooltip_text("Check again")
        g = c.group("Updates", None, suffix=again)
        if s["system"]:
            ex = Adw.ExpanderRow(title="System", subtitle=f"{len(s['system'])} packages"
                                 + (f" · {sum(1 for p in s['system'] if p['security'])} security" if any(p["security"] for p in s["system"]) else ""))
            ex.add_prefix(Gtk.Image.new_from_icon_name("computer-symbolic"))
            for p in s["system"][:300]:
                ex.add_row(Adw.ActionRow(title=p["name"], subtitle=("Security · " if p["security"] else "") + f"{p['old']} → {p['new']}"))
            g.add(ex)
        if s["apps"]:
            ex = Adw.ExpanderRow(title="Apps", subtitle=f"{len(s['apps'])} apps from the App Store")
            ex.add_prefix(Gtk.Image.new_from_icon_name("view-app-grid-symbolic"))
            for a in s["apps"]:
                ex.add_row(Adw.ActionRow(title=a["name"], subtitle=a["id"]))
            g.add(ex)
        groups.append(g)

    if s["checked"] and not busy:
        n = len(s["drivers"])
        dg = c.group("Drivers", "Drivers and firmware for the parts of this computer")
        if n:
            dg.add(c.row(c._("{n} recommended drivers are not installed").format(n=n) if n > 1
                         else c._("1 recommended driver is not installed"),
                         ", ".join(d["title"] for d in s["drivers"][:3]) + ("…" if n > 3 else ""),
                         "application-x-firmware-symbolic", nav="drivers"))
        else:
            dg.add(c.row("Every recommended driver is installed", "Open Drivers to see all of them",
                         "emblem-ok-symbolic", nav="drivers"))
        groups.append(dg)

        fg = c.group("Firmware", "Updates from the maker of this computer and its devices (via LVFS)")
        if not c.have("fwupdmgr"):
            fg.add(c.row("Firmware updates are not available", None, "dialog-information-symbolic"))
        elif not s["firmware"]:
            fg.add(c.row("Firmware is up to date", None, "emblem-ok-symbolic"))
        for f in s["firmware"]:
            fg.add(c.row(f["name"], f"{f['old']} → {f['new']}" + (f" · {f['summary']}" if f["summary"] else ""),
                         "drive-harddisk-solidstate-symbolic",
                         c.button("Install", lambda f=f: c.confirm(
                             f"Update the firmware of {f['name']}?",
                             "Keep the computer plugged in. It may restart to finish, and must not be turned off meanwhile.",
                             "Update", lambda: install(("firmware", f))))))
        groups.append(fg)

    if os.path.exists("/run/reboot-required") and not busy:
        groups.append(c.group(rows=[c.row("Restart to finish updating", "Some updates take effect after a restart",
                                          "system-reboot-symbolic",
                                          c.button("Restart now", lambda: c.run_async(["xfce4-session-logout", "--reboot"]),
                                                   "suggested-action"))]))

    hist = history()
    hrow = Adw.ExpanderRow(title="Update history", subtitle="What was installed and when")
    hrow.add_prefix(Gtk.Image.new_from_icon_name("document-open-recent-symbolic"))
    for when, what in hist:
        hrow.add_row(Adw.ActionRow(title=what, subtitle=when))
    if not hist:
        hrow.add_row(Adw.ActionRow(title="Nothing yet"))
    groups.append(restore_group())
    groups.append(c.group("Older versions", None, [c.row(
        "Go back to an older version", "Installed the newest one and something is wrong? Install an earlier Pine OS version.",
        "document-revert-symbolic", nav="downgrade")]))
    groups.append(c.group("More options", None, [
        c.switch_row("Install security updates automatically",
                     "Only security fixes, quietly in the background. Everything else waits for you.",
                     auto_updates_on(), set_auto, "security-high-symbolic"),
        hrow,
    ]))
    return c.page("Pine Update", *groups)


PAGES["update"] = {"title": "Pine Update", "build": build_update, "parent": None}
PAGES["downgrade"] = {"title": "Older versions", "build": build_downgrade, "parent": "update"}
SEARCH += [(t, s, "update") for t, s in (
    ("Check for updates", "Update, upgrade, apt, security"), ("Pine OS version", "Current version, new version, beta, stable"),
    ("Firmware", "BIOS, UEFI, device firmware, LVFS"), ("Automatic security updates", "Unattended upgrades"),
    ("Update history", "Installed updates"),
    ("Downgrade", "Older version, go back, roll back, previous Pine OS version, GitHub"))]
