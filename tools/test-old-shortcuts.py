"""Self-check: old programs on a user's own shortcut keys are replaced: python tools/test-old-shortcuts.py"""
import ast
import pathlib
import subprocess
from types import SimpleNamespace

src = pathlib.Path(__file__).parent.parent / "distro/config/includes.chroot/usr/lib/pine-settings/apply.py"
keep = [n for n in ast.parse(src.read_text(encoding="utf-8")).body
        if (isinstance(n, ast.FunctionDef) and n.name == "old_shortcuts")
        or (isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "OLD_COMMANDS")]
env = {}
exec(compile(ast.Module(keep, []), str(src), "exec"), env)

LIST = """/commands/custom/<Primary><Shift>Escape              xfce4-taskmanager
/commands/custom/<Primary><Shift>Escape/startup-notify  true
/commands/custom/<Super>e                              nemo
/commands/custom/<Super>t                              nemo /tmp
/commands/default/<Super>e                             nemo
/commands/custom/<Super>r                              xfce4-appfinder --collapsed
/commands/custom/<Primary><Alt>t                       xfce4-terminal
"""
done = {}


def run(args, **_kw):
    if "-s" in args:
        done[args[args.index("-p") + 1]] = args[-1]
    return SimpleNamespace(stdout=LIST, returncode=0)


subprocess.run = run
env["old_shortcuts"]()
# the user's own command (nemo /tmp) and the system defaults stay
assert done == {"/commands/custom/<Primary><Shift>Escape": "pine-taskmgr",
                "/commands/custom/<Super>e": "pine-files",
                "/commands/custom/<Super>r": "pine-run",
                "/commands/custom/<Primary><Alt>t": "pine-terminal"}, done
run_py = src.parent.parent / "pine-tools/run.py"
tool = {"__name__": "run"}
exec(compile(run_py.read_text(encoding="utf-8"), str(run_py), "exec"), tool)
cmd = tool["command_for"]
here = str(src.parent)
assert cmd("") is None and cmd("no-such-program-xyz") is None and cmd('"unfinished') is None
assert cmd(here) == ["xdg-open", here] and cmd("www.example.org") == ["xdg-open", "https://www.example.org"]
print("ok")
