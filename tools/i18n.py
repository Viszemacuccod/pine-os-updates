#!/usr/bin/env python3
"""Translations of Pine's own apps (Settings, Quick Settings, Welcome, Snap layouts).

The apps translate in their small UI helpers (row, group, button, label, toast...), so the
code keeps plain English strings. This tool finds the strings given to those helpers.

  python3 tools/i18n.py extract     po/pine.pot, and new strings merged into every po/*.po
  python3 tools/i18n.py compile     po/*.po -> usr/share/locale/<lang>/LC_MESSAGES/pine.mo
                                    (in distro/config/includes.chroot; tools/build.sh runs it)
  python3 tools/i18n.py stats       how much of each language is translated
No gettext programs are needed (pure Python).
"""
import ast
import glob
import os
import re
import struct
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SRC = os.path.join(ROOT, "distro/config/includes.chroot")
PO_DIR = os.path.join(ROOT, "po")
FILES = (glob.glob(f"{SRC}/usr/lib/pine-settings/*.py") + glob.glob(f"{SRC}/usr/lib/pine-quick/*.py") + glob.glob(f"{SRC}/usr/lib/pine-bar/*.py")
         + glob.glob(f"{SRC}/usr/lib/pine-welcome/*.py") + glob.glob(f"{SRC}/usr/lib/pine-tools/*.py")
         + glob.glob(f"{SRC}/usr/lib/pine-greeter/*.py") + glob.glob(f"{SRC}/usr/lib/pine-texteditor/*.py")
         + glob.glob(f"{SRC}/usr/lib/pine-terminal/*.py") + glob.glob(f"{SRC}/usr/lib/pine-docviewer/*.py")
         + [f"{SRC}/usr/bin/pine-snap", f"{SRC}/usr/libexec/pine-disk-check"])
# shell scripts translate with tr 'Text' (a small gettext wrapper in the script)
SHELL_FILES = [f"{SRC}/usr/libexec/pine-update-notify"]

# helper name -> positions of its user-visible text arguments, and keyword names
HELPERS = {
    "toast": ([0], []), "confirm": ([0, 1, 2], []), "error": ([0, 1], []), "page": ([0, 1, 2, 3], ["title"]),
    "group": ([0, 1], ["title", "description"]), "row": ([0, 1], ["subtitle"]), "switch_row": ([0, 1], []),
    "combo_row": ([0, 1, 2], []), "slider_row": ([0, 1], []), "button": ([0], []), "pill": ([0], []),
    "hero": ([1, 2], ["title", "subtitle"]), "dialog": ([0], []), "register": ([1, 4], ["search"]),
    "label": ([0], []), "Tile": ([1], []), "flat_button": ([0], []), "sub_page": ([0, 2], []),
    "set_tooltip_text": ([0], []), "_": ([0], []), "Label": ([], ["label"]), "Button": ([], ["label"]),
    "set": ([1], []),       # Quick Settings tiles: tile.set(on, "Connected", ...)
    # 0.8.8: Drivers (drivers_db.option, N_ marks plain text), Firewall's rule dialog, Pine Update
    "option": ([1, 2], []), "N_": ([0], []), "combo": ([0, 1, 4], []), "entry": ([0], []),
    "caption": ([0], []), "policy_row": ([0, 1], []), "version_pill": ([0], []),
    # 0.9: desktop style page (pg_layout.py)
    "choice": ([0, 1, 3], []), "preset_card": ([1], []),
}
# module-level lists and names whose strings are shown (sidebar, page titles, default apps)
NAMES = {"NAV", "DEVICES_TITLE", "DEFAULTS", "LAYOUTS",
         "CATEGORIES", "POLICIES", "LOGGING", "ACTION_LABELS", "PROTO_LABELS", "POS_NAMES", "ICON_NAMES"}


def is_icon_name(s):
    return " " not in s and ("-" in s or s.islower()) and s == s.lower()


def strings_in(node):
    """Literal strings in an argument: "x", "a" if c else "b", lists / tuples of them."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        if node.value.strip() and re.search(r"[A-Za-z]", node.value) and not is_icon_name(node.value):
            yield node.value
    elif isinstance(node, ast.IfExp):
        yield from strings_in(node.body)
        yield from strings_in(node.orelse)
    elif isinstance(node, (ast.List, ast.Tuple)):
        for e in node.elts:
            yield from strings_in(e)
    elif isinstance(node, ast.BoolOp):
        for v in node.values:
            yield from strings_in(v)


def extract():
    found = {}
    for path in sorted(FILES):
        rel = os.path.relpath(path, SRC)
        tree = ast.parse(open(path, encoding="utf-8").read(), path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in NAMES for t in node.targets):
                for v in ast.walk(node.value):
                    for st in strings_in(v) if isinstance(v, (ast.Constant, ast.IfExp)) else ():
                        found.setdefault(st, []).append(f"{rel}:{node.lineno}")
                continue
            if not isinstance(node, ast.Call):
                continue
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
            if name not in HELPERS:
                continue
            pos, kws = HELPERS[name]
            args = [node.args[i] for i in pos if i < len(node.args)]
            args += [k.value for k in node.keywords if k.arg in kws]
            for a in args:
                for s in strings_in(a):
                    found.setdefault(s, []).append(f"{rel}:{node.lineno}")
    for path in SHELL_FILES:
        rel = os.path.relpath(path, SRC)
        for n, line in enumerate(open(path, encoding="utf-8"), 1):
            for s in re.findall(r"\$\(tr '([^']+)'", line):
                found.setdefault(s, []).append(f"{rel}:{n}")
    return found


def po_quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def read_po(path):
    """{msgid: msgstr} of a .po file (single and multi-line strings)."""
    entries, cur, key = {}, {}, None
    for line in open(path, encoding="utf-8").read().splitlines() + [""]:
        line = line.strip()
        if line.startswith("msgid "):
            if "msgid" in cur:
                entries[cur["msgid"]] = cur.get("msgstr", "")
            cur, key = {"msgid": ""}, "msgid"
            line = line[6:]
        elif line.startswith("msgstr "):
            cur["msgstr"], key = "", "msgstr"
            line = line[7:]
        elif not line.startswith('"'):
            continue
        if key and line.startswith('"'):
            cur[key] = cur.get(key, "") + ast.literal_eval(line)
    if "msgid" in cur:
        entries[cur["msgid"]] = cur.get("msgstr", "")
    return entries


def write_po(path, found, old, lang=None):
    head = ('msgid ""\nmsgstr ""\n"Project-Id-Version: Pine OS\\n"\n"MIME-Version: 1.0\\n"\n'
            '"Content-Type: text/plain; charset=UTF-8\\n"\n"Content-Transfer-Encoding: 8bit\\n"\n'
            + (f'"Language: {lang}\\n"\n' if lang else "") + "\n")
    out = [head]
    for s in sorted(found, key=lambda k: found[k][0]):
        out.append("#: " + " ".join(found[s][:3]) + "\n")
        out.append(f"msgid {po_quote(s)}\nmsgstr {po_quote(old.get(s, '') if lang else '')}\n\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write("".join(out))


def write_mo(path, entries):
    """GNU .mo file (the format gettext reads)."""
    entries = {k: v for k, v in entries.items() if v}
    entries[""] = "Content-Type: text/plain; charset=UTF-8\n"
    keys = sorted(entries)
    ids = b"".join(k.encode() + b"\0" for k in keys)
    strs = b"".join(entries[k].encode() + b"\0" for k in keys)
    n = len(keys)
    o_ids, o_strs = 28, 28 + n * 8
    data_start = 28 + n * 16
    id_tab, str_tab, off = [], [], 0
    for k in keys:
        b = k.encode()
        id_tab.append((len(b), data_start + off))
        off += len(b) + 1
    off2 = 0
    for k in keys:
        b = entries[k].encode()
        str_tab.append((len(b), data_start + len(ids) + off2))
        off2 += len(b) + 1
    with open(path, "wb") as f:
        f.write(struct.pack("<7I", 0x950412de, 0, n, o_ids, o_strs, 0, 0))
        for ln, of in id_tab:
            f.write(struct.pack("<2I", ln, of))
        for ln, of in str_tab:
            f.write(struct.pack("<2I", ln, of))
        f.write(ids + strs)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    os.makedirs(PO_DIR, exist_ok=True)
    if cmd == "extract":
        found = extract()
        write_po(os.path.join(PO_DIR, "pine.pot"), found, {})
        for po in glob.glob(os.path.join(PO_DIR, "*.po")):
            lang = os.path.basename(po)[:-3]
            write_po(po, found, read_po(po), lang)
        print(f"{len(found)} strings in po/pine.pot")
    elif cmd == "compile":
        for po in glob.glob(os.path.join(PO_DIR, "*.po")):
            lang = os.path.basename(po)[:-3]
            d = os.path.join(SRC, "usr/share/locale", lang, "LC_MESSAGES")
            os.makedirs(d, exist_ok=True)
            write_mo(os.path.join(d, "pine.mo"), read_po(po))
            print(f"{lang}: {os.path.relpath(os.path.join(d, 'pine.mo'), ROOT)}")
    elif cmd == "stats":
        total = len(extract())
        for po in sorted(glob.glob(os.path.join(PO_DIR, "*.po"))):
            e = read_po(po)
            done = sum(1 for k, v in e.items() if k and v)
            print(f"{os.path.basename(po)[:-3]}: {done}/{total}")


if __name__ == "__main__":
    main()
