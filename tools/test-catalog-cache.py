"""Self-check of the App Store catalog cache (no GTK needed): python tools/test-catalog-cache.py"""
import ast
import gzip
import json
import os
import pathlib
import tempfile
import xml.etree.ElementTree as ET

src = pathlib.Path(__file__).parent.parent / "distro/config/includes.chroot/usr/lib/pine-appstore/main.py"
fn = next(n for n in ast.parse(src.read_text(encoding="utf-8")).body
          if isinstance(n, ast.FunctionDef) and n.name == "load_catalog")
with tempfile.TemporaryDirectory() as tmp:
    gz = os.path.join(tmp, "appstream.xml.gz")
    cache = os.path.join(tmp, "c", "cat.json")

    def write(name):
        with gzip.open(gz, "wt", encoding="utf-8") as f:
            f.write(f'<components><component type="desktop-application"><id>a.b</id><name>{name}</name>'
                    '<summary>s</summary></component></components>')

    env = dict(os=os, gzip=gzip, json=json, ET=ET, CATALOGS=[tmp], CACHE=cache,
               LANG="{http://www.w3.org/XML/1998/namespace}lang")
    exec(compile(ast.Module([fn], []), str(src), "exec"), env)
    load = env["load_catalog"]
    write("One")
    assert load()["a.b"]["name"] == "One" and os.path.exists(cache)
    env["ET"] = None                                    # a cached answer must not parse again
    assert load()["a.b"]["name"] == "One"
    env["ET"] = ET
    write("Another")                                    # changed catalog: read again
    assert load()["a.b"]["name"] == "Another"
    pathlib.Path(cache).write_text("broken", encoding="utf-8")
    assert load()["a.b"]["name"] == "Another"
    with open(gz, "wb") as f:                           # damaged catalog: empty, and not cached
        f.write(b"\x1f\x8b\x08\x00")
    before = pathlib.Path(cache).read_text(encoding="utf-8")
    assert load() == {} and pathlib.Path(cache).read_text(encoding="utf-8") == before
print("ok")
