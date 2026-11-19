#!/usr/bin/python3
"""All Pine OS artwork with the logo, made from branding/pine-logo-tight.png (tools/make-logo.py).

    python3 tools/make-artwork.py        (on the build VM: needs Pillow, rsvg-convert, Firefox,
                                          the Poppins and Inter fonts installed)
Writes
  wallpapers        branding/pine-wallpaper-1080p.png, -4k.png  ->  /usr/share/backgrounds/pine
  boot splash       /usr/share/plymouth/themes/pine: bg, wave-back, wave-front, logo, wordmark
                    (+ the layout numbers in pine.script)
  boot menus        distro/config/bootloaders/splash.svg (USB stick, from branding/usb-splash.svg)
                    /usr/share/grub/themes/pine/background.png (installed system, branding/grub-background.svg)
  App Store banner  /etc/bazaar/pine-banner.png (branding/appstore-banner.svg)
  installer         branding/installer/*.png -> /etc/calamares/branding/pine (branding/installer-art.html)
The waves are the same as in splash/splash.html (its final frame), so the end of the boot
splash is exactly the wallpaper.
"""
import base64
import io
import math
import os
import re
import shutil
import subprocess
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BR = os.path.join(ROOT, "branding")
INC = os.path.join(ROOT, "distro", "config", "includes.chroot")
PLY = os.path.join(INC, "usr", "share", "plymouth", "themes", "pine")
W, H = 1920, 1080                      # reference picture (16:9, like splash.html's 1672x941)
K = H / 941                            # splash.html units -> reference pixels

LOGO = Image.open(os.path.join(BR, "pine-logo-tight.png")).convert("RGBA")
LOGO_H = 330                           # logo height on the wallpaper / splash
LOGO_W = LOGO_H * LOGO.width / LOGO.height
LOGO_X, LOGO_Y = (W - LOGO_W) / 2, 165
WORD_SIZE = 150 * K                    # "Pine OS", Poppins SemiBold
WORD_BASE = 672


def logo_uri(height):
    """The logo as a data: URI, twice as sharp as the size it is shown at."""
    h = min(LOGO.height, round(height * 2))
    img = LOGO.resize((round(LOGO.width * h / LOGO.height), h), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def rsvg(svg, out, w, h):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg)
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), "-o", out, f.name], check=True)
    os.unlink(f.name)


# ---------------------------------------------------------------- the waves (as in splash.html)
def smoothstep(a, b, x):
    t = min(1, max(0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def with_front(base, start):
    def f(u):
        if u <= start:
            return base(u)
        k = smoothstep(start, start + 0.38, u)
        return base(start) * (1 - k) + 1.25 * k
    return f


BACK = with_front(lambda u: 0.762 + 0.165 * math.cos(2 * math.pi * (u - 0.43)), 1.0)
FRONT = with_front(lambda u: 1.04 - 0.27 * smoothstep(0.42, 1.08, u), 1.06)
U0, U1, SAMPLES = -0.4, 1.5, 180


def wave(f):
    pts = [(U0 + (U1 - U0) * i / SAMPLES) for i in range(SAMPLES + 1)]
    xy = [(u * W, f(u) * H) for u in pts]
    edge = "M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    fill = edge + f"L{U1 * W:.1f},{H + 60 * K:.1f}L{U0 * W:.1f},{H + 60 * K:.1f}Z"
    return fill, edge, min(y for _, y in xy)


DEFS = f"""
  <radialGradient id="bgGlow" cx="50%" cy="42%" r="70%"><stop offset="0" stop-color="#0b1215"/><stop offset="1" stop-color="#05080a"/></radialGradient>
  <linearGradient id="waveBack" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0f2a1f"/><stop offset="1" stop-color="#081711"/></linearGradient>
  <linearGradient id="waveFront" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#0d2a1e"/><stop offset="1" stop-color="#14412e"/></linearGradient>"""
SW = 2 * W / 1672                      # edge line width


def wave_svg(which):
    fill, edge, _ = wave(BACK if which == "back" else FRONT)
    grad, op = ("waveBack", 0.07) if which == "back" else ("waveFront", 0.09)
    return (f'<path d="{fill}" fill="url(#{grad})"/>'
            f'<path d="{edge}" fill="none" stroke="#3ccf7d" stroke-opacity="{op}" stroke-width="{SW:.2f}"/>')


def word_svg():
    return (f'<text x="{W / 2}" y="{WORD_BASE}" text-anchor="middle" font-family="Poppins" font-weight="600" '
            f'font-size="{WORD_SIZE:.1f}" letter-spacing="{-2 * K:.2f}"><tspan fill="#f2f4f3">Pine</tspan>'
            f'<tspan fill="#3ccf7d" dx="{28 * K:.1f}">OS</tspan></text>')


def logo_svg(uri):
    return f'<image x="{LOGO_X:.1f}" y="{LOGO_Y}" width="{LOGO_W:.1f}" height="{LOGO_H}" xlink:href="{uri}"/>'


def svg(body, view=f"0 0 {W} {H}", w=W, h=H):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{w}" '
            f'height="{h}" viewBox="{view}"><defs>{DEFS}</defs>{body}</svg>')


# ---------------------------------------------------------------- pieces
def wallpapers():
    body = (f'<rect width="{W}" height="{H}" fill="url(#bgGlow)"/>' + wave_svg("back") + wave_svg("front")
            + logo_svg(logo_uri(LOGO_H * 2)) + word_svg())
    for name, (w, h) in (("pine-wallpaper-1080p.png", (1920, 1080)), ("pine-wallpaper-4k.png", (3840, 2160))):
        out = os.path.join(BR, name)
        rsvg(svg(body), out, w, h)
        Image.open(out).convert("RGB").save(out, optimize=True)
    bgdir = os.path.join(INC, "usr", "share", "backgrounds", "pine")
    shutil.copy(os.path.join(BR, "pine-wallpaper-4k.png"), os.path.join(bgdir, "pine-wallpaper.png"))
    shutil.copy(os.path.join(BR, "pine-wallpaper-1080p.png"), os.path.join(bgdir, "pine-wallpaper-1080p.png"))


def splash():
    """Boot splash layers: everything at its place in the 1920x1080 picture, cropped to its size."""
    for f in os.listdir(PLY):
        if re.match(r"frame-\d+\.png$", f):
            os.remove(os.path.join(PLY, f))       # the old 65-frame animation
    out = lambda n: os.path.join(PLY, n)
    rsvg(svg(f'<rect width="{W}" height="{H}" fill="url(#bgGlow)"/>'), out("bg.png"), W, H)
    pos = {}
    for which in ("back", "front"):
        top = int(wave(BACK if which == "back" else FRONT)[2]) - 4
        x0 = U0 * W
        width = (U1 - U0) * W
        rsvg(svg(wave_svg(which), view=f"{x0} {top} {width} {H - top}", w=round(width), h=H - top),
             out(f"wave-{which}.png"), round(width), H - top)
        pos[which] = (round(x0), top)
    logo = LOGO.resize((round(LOGO_W), LOGO_H), Image.LANCZOS)
    logo.save(out("logo.png"), optimize=True)
    rsvg(svg(word_svg()), out("word-full.png"), W, H)
    word = Image.open(out("word-full.png"))
    box = word.getbbox()
    word.crop(box).save(out("wordmark.png"), optimize=True)
    os.remove(out("word-full.png"))
    layout = (f"REF_W = {W}; REF_H = {H};\n"
              f"BACK_X = {pos['back'][0]}; BACK_Y = {pos['back'][1]};\n"
              f"FRONT_X = {pos['front'][0]}; FRONT_Y = {pos['front'][1]};\n"
              f"LOGO_X = {round(LOGO_X)}; LOGO_Y = {LOGO_Y};\n"
              f"WORD_X = {box[0]}; WORD_Y = {box[1]};\n")
    script = os.path.join(PLY, "pine.script")
    text = open(script).read()
    text = re.sub(r"(// @LAYOUT-BEGIN[^\n]*\n).*?(// @LAYOUT-END)", lambda m: m.group(1) + layout + m.group(2), text, flags=re.S)
    open(script, "w").write(text)


def from_template(name, height, out_svg=None, png=None, size=None):
    text = open(os.path.join(BR, name)).read().replace("@LOGO@", logo_uri(height))
    text = re.sub(r"<!-- TEMPLATE of (.*?): tools/make-artwork.py.*?-->",
                  lambda m: f"<!-- {m.group(1)[0].upper() + m.group(1)[1:]} (made by tools/make-artwork.py from "
                            f"branding/{name}; edit that file instead) -->", text, count=1, flags=re.S)
    if out_svg:
        open(out_svg, "w").write(text)
    if png:
        rsvg(text, png, *size)


def boot_menus_and_banner():
    usb = os.path.join(ROOT, "distro", "config", "bootloaders", "splash.svg")
    old = open(usb).read() if os.path.exists(usb) else ""
    from_template("usb-splash.svg", 88, out_svg=usb)
    v = re.search(r'id="pine-version"[^>]*>([^<]*)<', old)        # keep the version build.sh wrote
    if v and v.group(1).strip():
        t = open(usb).read()
        open(usb, "w").write(re.sub(r'(id="pine-version"[^>]*>)[^<]*(<)', lambda m: m.group(1) + v.group(1) + m.group(2), t))
    from_template("grub-background.svg", 175,
                  png=os.path.join(INC, "usr", "share", "grub", "themes", "pine", "background.png"), size=(1920, 1080))
    from_template("appstore-banner.svg", 124,
                  png=os.path.join(INC, "etc", "bazaar", "pine-banner.png"), size=(1600, 300))


def installer():
    inst = os.path.join(BR, "installer")
    cal = os.path.join(INC, "etc", "calamares", "branding", "pine")
    Image.open(os.path.join(BR, "pine-logo.png")).resize((512, 512), Image.LANCZOS).save(os.path.join(inst, "logo.png"), optimize=True)
    prof = tempfile.mkdtemp(prefix="pine-ff-")
    html = "file://" + os.path.join(BR, "installer-art.html")

    def shot(query, out, w, h):
        subprocess.run(["firefox", "--headless", "--no-remote", "--profile", prof, f"--window-size={w},{h}",
                        "--screenshot", out, html + query], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        Image.open(out).convert("RGB").crop((0, 0, w, h)).save(out, optimize=True)

    shot("?welcome", os.path.join(inst, "welcome.png"), 900, 420)
    for lang in ("", "hu"):
        d = os.path.join(inst, lang) if lang else inst
        for n in range(4):
            shot(f"?slide={n}" + (f"&lang={lang}" if lang else ""), os.path.join(d, f"slide{n + 1}.png"), 1200, 600)
    shutil.rmtree(prof, ignore_errors=True)
    for f in ("logo.png", "welcome.png", "slide1.png", "slide2.png", "slide3.png", "slide4.png"):
        shutil.copy(os.path.join(inst, f), os.path.join(cal, f))
    for n in range(1, 5):
        shutil.copy(os.path.join(inst, "hu", f"slide{n}.png"), os.path.join(cal, "hu", f"slide{n}.png"))


if __name__ == "__main__":
    import sys
    # all pieces, or only the ones named: wallpapers splash boot installer
    parts = sys.argv[1:] or ["wallpapers", "splash", "boot", "installer"]
    for p in parts:
        {"wallpapers": wallpapers, "splash": splash, "boot": boot_menus_and_banner, "installer": installer}[p]()
    print("artwork done:", " ".join(parts))
