"""Pine OS logo files from the drawing (branding/pine-logo-source.webp, green pine cone on a
transparent background; the gaps between the scales are transparent too).

    python make-logo.py

Writes
  branding/pine-logo.png                     1024x1024, transparent
  branding/pine-logo-tight.png               no margin (for artwork that places the logo itself)
  branding/pine-logo.svg                     the same picture in an SVG (for SVG artwork: boot menu,
                                             App Store banner...), 512 px inside
  includes.chroot/usr/share/icons/hicolor/<n>x<n>/apps/pine-logo.png   icon sizes 16 ... 512
  includes.chroot/usr/share/icons/hicolor/scalable/apps/pine-logo.svg  and /usr/share/pixmaps
Needs Pillow.
"""
import base64
import io
import os

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "branding", "pine-logo-source.webp")
INC = os.path.join(ROOT, "distro", "config", "includes.chroot", "usr", "share")

# The drawing has faint, almost invisible specks around the cone (alpha below NOISE): they would
# show as a haze on dark backgrounds, so they are removed. The real soft edges are kept.
NOISE = 40


def cut_out(img):
    img = img.convert("RGBA")
    r, g, b, a = img.split()
    a = a.point(lambda v: 0 if v < NOISE else v)
    return Image.merge("RGBA", (r, g, b, a))


def square(img, size, margin=0.04):
    """The logo centered on a transparent square, with a small margin."""
    box = img.getbbox()
    logo = img.crop(box)
    inner = round(size * (1 - 2 * margin))
    scale = inner / max(logo.size)
    logo = logo.resize((max(1, round(logo.width * scale)), max(1, round(logo.height * scale))), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(logo, ((size - logo.width) // 2, (size - logo.height) // 2), logo)
    return canvas


def main():
    cut = cut_out(Image.open(SRC))
    master = square(cut, 1024)
    master.save(os.path.join(ROOT, "branding", "pine-logo.png"), optimize=True)

    # tight crop (no margin) for artwork that places the logo itself
    tight = cut.crop(cut.getbbox())
    tight.save(os.path.join(ROOT, "branding", "pine-logo-tight.png"), optimize=True)

    for n in (16, 24, 32, 48, 64, 128, 256, 512):
        d = os.path.join(INC, "icons", "hicolor", f"{n}x{n}", "apps")
        os.makedirs(d, exist_ok=True)
        # small icons get less margin, so the cone stays as big as possible
        square(cut, n, 0.02 if n <= 32 else 0.04).save(os.path.join(d, "pine-logo.png"), optimize=True)

    buf = io.BytesIO()
    square(cut, 512).save(buf, "PNG", optimize=True)
    data = base64.b64encode(buf.getvalue()).decode()
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           'width="512" height="512" viewBox="0 0 512 512">\n'
           '  <!-- Pine OS logo (made by tools/make-logo.py from branding/pine-logo-source.webp) -->\n'
           f'  <image width="512" height="512" xlink:href="data:image/png;base64,{data}"/>\n</svg>\n')
    for path in (os.path.join(ROOT, "branding", "pine-logo.svg"),
                 os.path.join(INC, "icons", "hicolor", "scalable", "apps", "pine-logo.svg"),
                 os.path.join(INC, "pixmaps", "pine-logo.svg")):
        with open(path, "w") as f:
            f.write(svg)
    print("logo files written; tight logo", tight.size)


if __name__ == "__main__":
    main()
