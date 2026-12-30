"""Makes every logo file of Lmonitor from the masters in docs/brand. Change a master, run this once, build: nothing else to do.

usage:  python tools/make_logo.py [--check]        (dev only: needs PySide6 with QtSvg and Pillow)
        --check: writes nothing, says which files are not what the masters give (exit 1)

Masters (drawn by hand, never written here):
  docs/brand/lmonitor-logo.svg, lmonitor-glyph.svg               32 px and more: the gradient tile; the mark alone, one colour (currentColor)
  docs/brand/lmonitor-logo-small.svg, lmonitor-glyph-small.svg   below 32 px: a simpler pulse, a thicker line
  docs/brand/lmonitor-wordmark.svg                               tile + name

Beside the clock the mark fills the whole picture, its straight left side and its base on the edge of a pixel (fill()).

Writes:
  assets/Lmonitor.ico                       16 - 256 px: the programs, window, taskbar, installer, shortcuts, Apps & features
  assets/tray_dark.ico, tray_light.ico      the mark alone for a dark / a light taskbar, 16 - 48 px (100 - 300 %)
  lmonitor/qt/qml/Lmonitor/logo.png, logo_small.png, logo_light.png     the window: large, the sidebar, the light of the start animation
  native/core/phone/icon*.png, mask*.png    the phone page: small, home screen 180 (no transparency) / 192 / 512, maskable 192 / 512
  native/core/phone/manifest.json           their list
  native/core/logo.h                        the mark's numbers for the menu beside the clock
  docs/favicon.ico, docs/assets/*.png       the website
  docs/brand/lmonitor-logo-128.png, -256.png   the README"""
import io
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAND = os.path.join(ROOT, "docs", "brand")
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
TRAY = (16, 20, 24, 28, 32, 40, 48)
LIGHT, DARK = "#FFFFFF", "#12151B"              # the mark on a dark / on a light taskbar


def master(name):
    with open(os.path.join(BRAND, "lmonitor-%s.svg" % name), encoding="utf-8") as f:
        return re.sub(r"<metadata>.*?</metadata>", "", f.read(), flags=re.S)


BIG = 32                                        # px: from here on the large masters


def of(kind, n):
    """The master ("logo" / "glyph") for n pixels."""
    return master(kind if n >= BIG else kind + "-small")


def numbers(small=False):
    """What fill(), square() and the core's menu need, read from the masters: the line on its 24 x 24 field, where it stands in the tile, colours."""
    g, t = master("glyph-small" if small else "glyph"), master("logo-small" if small else "logo")
    pts, x, y = [], 0.0, 0.0
    for c, a in re.findall(r"([MLHV])([\d. ]+)", re.search(r'<path d="([^"]+)"', g)[1]):
        v = [float(q) for q in a.split()]
        x, y = (v[0], y) if c == "H" else (x, v[0]) if c == "V" else v
        pts.append((x, y))
    at, k = re.search(r'translate\(([\d.]+) [\d.]+\) scale\(([\d.]+)\)', t).groups()
    return {"pts": pts, "w": float(re.search(r'stroke-width="([\d.]+)"', g)[1]), "tile": float(re.search(r'viewBox="0 0 (\d+)', t)[1]), "round": float(re.search(r' rx="([\d.]+)"', t)[1]),
            "at": float(at), "k": float(k), "stops": re.findall(r'stop-color="(#\w+)"', t), "ink": re.search(r'<g [^>]*color="(#\w+)"', t)[1]}


def fill(n, ink):
    """The mark alone, as large as a picture of n pixels allows; its left side and its base on the picture's edge."""
    m = numbers(n < BIG)
    e = m["w"] / 2
    x0, x1 = min(p[0] for p in m["pts"]) - e, max(p[0] for p in m["pts"]) + e
    y0, y1 = min(p[1] for p in m["pts"]) - e, max(p[1] for p in m["pts"]) + e
    k = n / max(x1 - x0, y1 - y0)
    inner = re.search(r"<path .*?/>", of("glyph", n))[0].replace("currentColor", ink)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d"><g transform="translate(%.5f %.5f) scale(%.5f)">%s</g></svg>' % (n, n, -x0 * k, n - y1 * k, k, inner))


def square(share):
    """The tile without its round corners, the mark `share` as large: a phone cuts the shape itself (iPhone: 1, Android's maskable icons keep clear of the edge: .8)."""
    s = re.sub(r' rx="[\d.]+"', "", master("logo"), count=1)
    m = numbers()
    c = m["tile"] / 2
    return re.sub(r'translate\([\d. ]+\) scale\([\d.]+\)', "translate(%g %g) scale(%g)" % (c - 12 * m["k"] * share, c - 12 * m["k"] * share, m["k"] * share), s)


def render(svg, size):
    from PIL import Image
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QRectF
    from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    global _app
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    r.render(p, QRectF(0, 0, size, size))
    p.end()
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA")


def png(im):
    b = io.BytesIO()
    im.save(b, "PNG", optimize=True)
    return b.getvalue()


def ico(frames):
    b = io.BytesIO()
    frames[-1].save(b, "ICO", sizes=[f.size for f in frames], append_images=frames[:-1])
    return b.getvalue()


def files():
    """{path: bytes} of everything made here."""
    from PIL import Image
    big = render(master("logo"), 512)
    at = lambda n: render(of("logo", n), n)
    solid = lambda svg, n: render(svg, n).convert("RGB")
    white = Image.new("RGBA", (256, 256), "#FFFFFF")
    white.putalpha(render(master("logo"), 256).getchannel("A"))
    m, l = numbers(), numbers(True)
    qml, page, site = "lmonitor/qt/qml/Lmonitor/", "native/core/phone/", "docs/"
    line = lambda a: ", ".join("{%sf, %sf}" % q for q in a["pts"])
    head = ("// Made by tools/make_logo.py from docs/brand - do not edit. The mark: one line on a 24 x 24 field and its width, from 32 px on and (l...) below; the tile's corner and the mark's field as\n"
            "// parts of the tile's side; colours.\n#pragma once\n"
            "namespace Logo { const Gdiplus::PointF line[] = {%s}, lline[] = {%s}; const float w = %sf, lw = %sf, corner = %.4ff, size = %.4ff; const unsigned from = 0xff%s, to = 0xff%s, ink = 0xff%s; }\n"
            % (line(m), line(l), m["w"], l["w"], m["round"] / m["tile"], 24 * m["k"] / m["tile"], *(c[1:] for c in m["stops"]), m["ink"][1:]))
    return {"assets/Lmonitor.ico": ico([at(n) for n in SIZES]),
            "assets/tray_dark.ico": ico([render(fill(n, LIGHT), n) for n in TRAY]), "assets/tray_light.ico": ico([render(fill(n, DARK), n) for n in TRAY]),
            qml + "logo.png": png(render(master("logo"), 256)), qml + "logo_small.png": png(render(of("logo", 24), 96)), qml + "logo_light.png": png(white),
            page + "icon.png": png(render(master("logo"), 64)), page + "icon-180.png": png(solid(square(1), 180)), page + "icon-192.png": png(render(master("logo"), 192)), page + "icon-512.png": png(big),
            page + "mask-192.png": png(solid(square(.86), 192)), page + "mask-512.png": png(solid(square(.86), 512)),
            page + "manifest.json": (json.dumps({"name": "Lmonitor", "short_name": "Lmonitor", "start_url": "/", "scope": "/", "display": "standalone", "background_color": "#0E1014", "theme_color": "#0E1014",
                                                 "icons": [{"src": "/%s-%d.png" % (a, n), "sizes": "%dx%d" % (n, n), "type": "image/png", "purpose": b} for a, b in (("icon", "any"), ("mask", "maskable")) for n in (192, 512)]}, indent=1) + "\n").encode(),
            "native/core/logo.h": head.encode(),
            site + "favicon.ico": ico([at(n) for n in (16, 32, 48)]), site + "assets/apple-touch-icon.png": png(solid(square(1), 180)), site + "assets/icon-192.png": png(render(master("logo"), 192)), site + "assets/icon-512.png": png(big),
            site + "assets/mask-512.png": png(solid(square(.86), 512)), site + "brand/lmonitor-logo-128.png": png(render(master("logo"), 128)), site + "brand/lmonitor-logo-256.png": png(render(master("logo"), 256))}


def same(name, old, new):
    """Is the file what the masters give? Pictures by their pixels: another Pillow packs them in other bytes."""
    if old is None or not name.endswith((".png", ".ico")):
        return old is not None and old.replace(b"\r\n", b"\n") == new
    from PIL import Image, ImageChops
    a, b = Image.open(io.BytesIO(old)), Image.open(io.BytesIO(new))
    ico = name.endswith(".ico")
    if a.size != b.size or a.mode != b.mode or ico and a.info["sizes"] != b.info["sizes"]:
        return False
    for n in sorted(a.info["sizes"]) if ico else [None]:
        if n:
            a.size = b.size = n
            a.load(), b.load()
        if max(hi for _lo, hi in ImageChops.difference(a.convert("RGBA"), b.convert("RGBA")).getextrema()) > 6:
            return False
    return True


def main(argv=()):
    bad = []
    for name, data in files().items():
        p = os.path.join(ROOT, *name.split("/"))
        old = open(p, "rb").read() if os.path.exists(p) else None
        if not same(name, old, data):
            bad.append(name)
            if "--check" not in argv:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, "wb") as f:
                    f.write(data)
    print(("not as in docs/brand: " if "--check" in argv else "written: ") + (", ".join(bad) or "nothing, all up to date"))
    return 1 if bad and "--check" in argv else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
