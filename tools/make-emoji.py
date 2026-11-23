#!/usr/bin/env python3
"""Writes distro/config/includes.chroot/usr/share/pine/emoji.tsv for the emoji picker (Win+.):
"<emoji><TAB><group><TAB><lowercase name words>" per line, from Python's Unicode names.
Run on Windows or Linux: python3 tools/make-emoji.py"""
import os
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "distro/config/includes.chroot/usr/share/pine/emoji.tsv")
# (group, first, last): the blocks of pictographic emoji that show in color on their own
GROUPS = [
    ("Smileys", 0x1F600, 0x1F64F), ("Smileys", 0x1F910, 0x1F92F), ("Smileys", 0x1F970, 0x1F97A),
    ("Smileys", 0x1F978, 0x1F97B), ("Gestures", 0x1F44A, 0x1F450), ("Gestures", 0x1F590, 0x1F596),
    ("Gestures", 0x1F918, 0x1F91F), ("Gestures", 0x1F932, 0x1F933), ("People", 0x1F466, 0x1F487),
    ("People", 0x1F9D0, 0x1F9DF), ("Animals", 0x1F400, 0x1F43F), ("Animals", 0x1F980, 0x1F9AE),
    ("Nature", 0x1F330, 0x1F344), ("Nature", 0x1F337, 0x1F33F), ("Food", 0x1F345, 0x1F37F),
    ("Food", 0x1F950, 0x1F96F), ("Travel", 0x1F680, 0x1F6A4), ("Travel", 0x1F3E0, 0x1F3F0),
    ("Activities", 0x1F3A0, 0x1F3CA), ("Activities", 0x1F3CF, 0x1F3D3), ("Objects", 0x1F4A1, 0x1F4FC),
    ("Objects", 0x1F500, 0x1F53D), ("Symbols", 0x1F493, 0x1F4A0), ("Symbols", 0x1F51F, 0x1F51F),
    ("Symbols", 0x2728, 0x2728), ("Symbols", 0x2764, 0x2764), ("Symbols", 0x2705, 0x2705),
    ("Symbols", 0x274C, 0x274C), ("Symbols", 0x2B50, 0x2B50), ("Symbols", 0x26A1, 0x26A1),
    ("Symbols", 0x1F525, 0x1F525), ("Symbols", 0x1F389, 0x1F38A),
]


def main():
    seen, lines = set(), []
    for group, a, b in GROUPS:
        for cp in range(a, b + 1):
            ch = chr(cp)
            name = unicodedata.name(ch, "")
            if not name or ch in seen:
                continue
            seen.add(ch)
            lines.append(f"{ch}\t{group}\t{name.lower()}")
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    print(len(lines), "emoji ->", OUT)


if __name__ == "__main__":
    main()
