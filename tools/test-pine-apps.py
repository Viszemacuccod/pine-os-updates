"""Self-check of the logic of Pine Text Editor, Terminal and Document Viewer: python tools/test-pine-apps.py"""
import os
import pathlib
import tempfile

lib = pathlib.Path(__file__).parent.parent / "distro/config/includes.chroot/usr/lib"


def load(name):
    path = lib / name / "main.py"
    env = {"__name__": name, "__file__": str(path)}
    exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), env)
    return env


editor, term, view = load("pine-texteditor"), load("pine-terminal"), load("pine-docviewer")
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "a.txt")
    # Windows line ends, a byte-order mark, UTF-16 and Latin-1 files come back the way they were
    for raw, enc, nl in ((b"one\r\ntwo\r\n", "utf-8", "\r\n"), (b"\xef\xbb\xbfh\xc3\xa9\n", "utf-8-sig", "\n"),
                         ("h\u00e9\n".encode("utf-16"), "utf-16", "\n"), (b"caf\xe9\n", "latin-1", "\n")):
        with open(p, "wb") as f:
            f.write(raw)
        text, encoding, newline = editor["read_text"](p)
        assert (encoding, newline) == (enc, nl) and "\r" not in text, raw
        editor["write_text"](p, text, encoding, newline)
        assert open(p, "rb").read() == raw, raw
    # a binary file is refused, and saving what cannot be encoded switches to UTF-8
    with open(p, "wb") as f:
        f.write(b"\0\1\2")
    try:
        editor["read_text"](p)
        raise SystemExit("binary accepted")
    except ValueError:
        pass
    assert editor["write_text"](p, "\u20ac", "latin-1") == "utf-8" and open(p, "rb").read() == "\u20ac".encode()
    # saving keeps the file's permissions and a link, and leaves no temporary file
    os.chmod(p, 0o640)
    link = os.path.join(d, "link.txt")
    os.symlink(p, link)
    editor["write_text"](link, "x\n")
    assert os.path.islink(link) and open(p).read() == "x\n" and (os.name != "posix" or (os.stat(p).st_mode & 0o777) == 0o640)
    assert sorted(os.listdir(d)) == ["a.txt", "link.txt"], os.listdir(d)
    new = os.path.join(d, "new.txt")
    editor["write_text"](new, "n\n")
    assert os.name != "posix" or os.stat(new).st_mode & 0o600 == 0o600

pa = term["parse_args"]
assert pa([], "/h") == ("/h", None)
assert pa(["--working-directory=/tmp"], "/h") == ("/tmp", None)
assert pa(["-e", "ls -l /tmp"], "/h") == ("/h", ["ls", "-l", "/tmp"])
assert pa(["-x", "vim", "a b"], "/h") == ("/h", ["vim", "a b"])
assert pa(["--working-directory", "/x", "-e", "top"], "/h") == ("/x", ["top"])
z = view["step_zoom"]
assert z(1.0, 1) > 1.0 > z(1.0, -1) and z(4.0, 1) == 4.0 and z(0.25, -1) == 0.25
print("ok")
