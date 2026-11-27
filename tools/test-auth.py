"""Self-check of which app the administrator prompt names (no GTK needed): python tools/test-auth.py"""
import ast
import os
import pathlib

src = pathlib.Path(__file__).parent.parent / "distro/config/includes.chroot/usr/lib/pine-tools/auth.py"
tree = ast.parse(src.read_text(encoding="utf-8"))
env = {"os": os}
keep = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in ("names_of", "requester", "pkexec_command", "unix_uids"))
        or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "CARRIERS")]
exec(compile(ast.Module(keep, []), str(src), "exec"), env)
apps = {"pine-settings": "Settings", "xfce4-terminal": "Terminal", "bash": "wrong", "pine-appstore": "App Store"}
who = env["requester"]
assert who([["pkexec", "tee"], ["python3", "/usr/lib/pine-settings/main.py", "personal"]], apps) == "Settings"
assert who([["pkexec", "id"], ["bash"], ["xfce4-terminal"]], apps) == "Terminal"
assert who([["/usr/bin/python3", "-u", "/usr/lib/pine-appstore/main.py"]], apps) == "App Store"
assert who([["pkexec", "id"], ["sshd"]], apps) is None and who([[]], apps) is None
cmd = env["pkexec_command"]
assert cmd(["pkexec", "tee", "/etc/x"]) == ["tee", "/etc/x"] and cmd(["bash"]) == [] and cmd([]) == []
assert cmd(["/usr/bin/pkexec", "--user", "root", "--disable-internal-agent", "id"]) == ["id"]
assert env["unix_uids"]([("unix-user", {"uid": 1000}), ("unix-group", {"gid": 27}), ("unix-user", {})]) == [1000]
print("ok")
