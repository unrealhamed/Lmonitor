"""Makes every logo file of Lmonitor from the three masters in docs/brand. Change a master, run this once, build: nothing else to do.

usage:  python tools/make_logo.py [--check]        (dev only: needs PySide6 with QtSvg and Pillow)
        --check: writes nothing, says which files are not what the masters give (exit 1)

Masters (drawn by hand, never written here):
  docs/brand/lmonitor-logo.svg       the gradient tile
  docs/brand/lmonitor-glyph.svg      the mark alone, one colour (currentColor)
  docs/brand/lmonitor-wordmark.svg   tile + name

Up to 32 px a ring of 1.07 px lies between two rows of pixels and turns grey. There the mark is drawn with the masters' own radii and widths moved to
whole and half pixels (fit()); from 40 px on the master itself is used.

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


def numbers():
    """What fit() and the core's menu need, read from the masters: radii and widths on the 24 x 24 field, where the mark stands in the tile, colours."""
    g, t = master("glyph"), master("logo")
    ring, inner = re.findall(r'd="M([\d.]+) 12A([\d.]+) .*?stroke-width="([\d.]+)"', g)[0], re.findall(r'd="M12 [\d.]+A([\d.]+) .*?stroke-width="([\d.]+)".*?opacity="([\d.]+)"', g)[0]
    at, k = re.search(r'translate\(([\d.]+) [\d.]+\) scale\(([\d.]+)\)', t).groups()
    return {"R": float(ring[1]), "W": float(ring[2]), "r": float(inner[0]), "w": float(inner[1]), "a": float(inner[2]), "dot": float(re.search(r'<circle[^>]* r="([\d.]+)"', g)[1]),
            "tile": float(re.search(r'viewBox="0 0 (\d+)', t)[1]), "round": float(re.search(r' rx="([\d.]+)"', t)[1]), "at": float(at), "k": float(k),
            "stops": re.findall(r'stop-color="(#\w+)"', t), "ink": re.search(r'<g [^>]*color="(#\w+)"', t)[1]}


def mark(cx, R, W, r, w, dot, a, ink):
    """The master's three shapes with other numbers, around (cx, cx)."""
    return ('<path d="M%g %gA%g %g 0 1 1 %g %gH%gZ" fill="none" stroke="%s" stroke-width="%g" stroke-linejoin="round"/>' % (cx - R, cx, R, R, cx, cx + R, cx - R, ink, W)
            + ('<path d="M%g %gA%g %g 0 1 1 %g %g" fill="none" stroke="%s" stroke-width="%g" stroke-linecap="round" opacity="%g"/>' % (cx, cx - r, r, r, cx - r, cx, ink, w, a) if r else "")
            + '<circle cx="%g" cy="%g" r="%g" fill="%s"/>' % (cx, cx, dot, ink))


def fit(n, room, ink):
    """The mark for a picture of n pixels, `room` of it wide: the outer edge on a whole pixel, widths on half pixels, at least a pixel between two shapes."""
    m, snap = numbers(), lambda v, s=2: max(1, round(v * s)) / s
    edge = max(0, round(n * (1 - room) / 2))    # free pixels around it
    out = n / 2 - edge
    k = out / (m["R"] + m["W"] / 2)
    W = round(m["W"] * k) if m["W"] * k >= 1.7 else 1.5
    R = out - W / 2
    free = out - W                              # inside the outer ring
    gap = max(1.0, snap((m["R"] - m["W"] / 2 - m["r"] - m["w"] / 2) * k))
    w = max(snap(m["w"] * k), 1.0)
    r = free - gap - w / 2
    dot = min(max(m["dot"] * k, .75), r - w / 2 - .75) if r - w / 2 > 1.4 else 0
    if not dot:                                 # no room for both: the dot alone, a little larger
        r, w, dot = 0, 0, min(max(1.5, m["dot"] * k * 1.35), free - 1.25)
    return mark(n / 2, R, W, r, w, dot, 1 if ink in (LIGHT, DARK) and n < 24 else m["a"], ink)


def tile(n):
    """The gradient tile at n pixels."""
    if n >= 40:
        return master("logo")
    m = numbers()
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient></defs>'
            '<rect width="%d" height="%d" rx="%g" fill="url(#g)"/>%s</svg>' % (n, n, *m["stops"], n, n, n * m["round"] / m["tile"], fit(n, {16: .75, 20: .7, 24: .67, 32: .63}[n], m["ink"])))


def tray(n, ink):
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d">%s</svg>' % (n, n, fit(n, 1, ink))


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
    at = lambda n: render(tile(n), n)
    solid = lambda svg, n: render(svg, n).convert("RGB")
    white = Image.new("RGBA", (256, 256), "#FFFFFF")
    white.putalpha(render(master("logo"), 256).getchannel("A"))
    m = numbers()
    qml, page, site = "lmonitor/qt/qml/Lmonitor/", "native/core/phone/", "docs/"
    head = ("// Made by tools/make_logo.py from docs/brand - do not edit. The mark on its 24 x 24 field: radius and width of the outer ring (its lower left corner is square), of the inner ring (open at the\n"
            "// upper left), the dot; the tile's corner and the mark's size as parts of the tile's side; colours.\n#pragma once\n"
            "namespace Logo { const float R = %gf, W = %gf, r = %gf, w = %gf, dot = %gf, corner = %.4ff, size = %.4ff; const unsigned inner = 0x%02x, from = 0xff%s, to = 0xff%s, ink = 0xff%s; }\n"
            % (m["R"], m["W"], m["r"], m["w"], m["dot"], m["round"] / m["tile"], 24 * m["k"] / m["tile"], round(255 * m["a"]), *(c[1:] for c in m["stops"]), m["ink"][1:]))
    return {"assets/Lmonitor.ico": ico([at(n) for n in SIZES]),
            "assets/tray_dark.ico": ico([render(tray(n, LIGHT), n) for n in TRAY]), "assets/tray_light.ico": ico([render(tray(n, DARK), n) for n in TRAY]),
            qml + "logo.png": png(render(master("logo"), 256)), qml + "logo_small.png": png(render(tile(24), 96)), qml + "logo_light.png": png(white),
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
