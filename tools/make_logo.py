"""Makes the Lmonitor logo (1.28.1) and every file made from it.

usage:  python tools/make_logo.py        (dev only: needs PySide6 with QtSvg and Pillow)

The logo: a dark tile with a mint -> blue edge; on it a chip (hardware) with its pins, and one bright
stroke that is an "L" turning into a live pulse with a glowing dot (monitoring). The tile carries
its own dark background, so the logo reads the same on light and dark backgrounds. Up to 32 px a
simpler mark is used up to 32 px (no pins, no chip outline, a thicker stroke), so it stays clear at 16 px.

Writes:
  docs/brand/lmonitor-logo.svg, lmonitor-mark-small.svg   the sources
  docs/brand/lmonitor-logo-<n>.png                         16 .. 1024
  Lmonitor.ico                                             app, window, taskbar, tray, installer, shortcuts
  lmonitor/qt/qml/Lmonitor/logo.png, logo_small.png        the window's own mark (start animation / sidebar)
"""
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFS = """<defs>
  <linearGradient id="tile" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#17222E"/><stop offset="1" stop-color="#0A0F15"/></linearGradient>
  <linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#2DD4A0"/><stop offset="1" stop-color="#3AB0FF"/></linearGradient>
  <linearGradient id="beam" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#3BE3B0"/><stop offset="1" stop-color="#4CB8FF"/></linearGradient>
  <radialGradient id="glow" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#4CB8FF" stop-opacity="0.85"/><stop offset="1" stop-color="#4CB8FF" stop-opacity="0"/></radialGradient>
</defs>"""

PINS = "".join(
    '<rect x="%g" y="%g" width="%g" height="%g" rx="3" fill="#36495B"/>' % r
    for i in range(3)
    for r in ((92 + i * 30, 44, 12, 22), (92 + i * 30, 190, 12, 22), (44, 92 + i * 30, 22, 12), (190, 92 + i * 30, 22, 12)))

LOGO = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
%s
<rect x="8" y="8" width="240" height="240" rx="62" fill="url(#tile)"/>
<rect x="11" y="11" width="234" height="234" rx="59" fill="none" stroke="url(#edge)" stroke-width="6"/>
%s
<rect x="66" y="66" width="124" height="124" rx="24" fill="#0F1821" stroke="#2C3B4A" stroke-width="7"/>
<path d="M96,86 V164 H118 L133,124 L149,182 L163,146 H174" fill="none" stroke="url(#beam)" stroke-width="18" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="180" cy="146" r="26" fill="url(#glow)"/>
<circle cx="180" cy="146" r="10" fill="#E9FBFF"/>
</svg>""" % (DEFS, PINS)

SMALL = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" height="256">
%s
<rect x="4" y="4" width="248" height="248" rx="58" fill="url(#tile)"/>
<rect x="9" y="9" width="238" height="238" rx="54" fill="none" stroke="url(#edge)" stroke-width="10"/>
<path d="M78,62 V178 H112 L132,118 L154,196 L172,146 H190" fill="none" stroke="url(#beam)" stroke-width="30" stroke-linecap="round" stroke-linejoin="round"/>
<circle cx="194" cy="146" r="16" fill="#E9FBFF"/>
</svg>""" % DEFS


def render(svg, size):
    from PySide6.QtCore import QByteArray, QRectF
    from PySide6.QtGui import QImage, QPainter, QColor
    from PySide6.QtSvg import QSvgRenderer
    r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    r.render(p, QRectF(0, 0, size, size))
    p.end()
    from PySide6.QtCore import QBuffer, QIODevice
    buf = QBuffer()
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    from PIL import Image
    return Image.open(io.BytesIO(bytes(buf.data()))).convert("RGBA")


def main():
    from PySide6.QtGui import QGuiApplication
    QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    brand = os.path.join(ROOT, "docs", "brand")
    os.makedirs(brand, exist_ok=True)
    open(os.path.join(brand, "lmonitor-logo.svg"), "w", encoding="utf-8").write(LOGO)
    open(os.path.join(brand, "lmonitor-mark-small.svg"), "w", encoding="utf-8").write(SMALL)
    pick = lambda n: render(SMALL if n < 48 else LOGO, n)
    for n in (16, 24, 32, 48, 64, 128, 256, 512, 1024):
        pick(n).save(os.path.join(brand, "lmonitor-logo-%d.png" % n), optimize=True)
    sizes = (16, 20, 24, 32, 40, 48, 64, 128, 256)
    frames = [pick(n) for n in sizes]
    # Pillow writes one frame per size; each from its own drawing (the small mark below 32 px)
    frames[-1].save(os.path.join(ROOT, "assets", "Lmonitor.ico"), format="ICO", sizes=[(n, n) for n in sizes],
                    append_images=frames[:-1])
    pick(256).save(os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "logo.png"), optimize=True)
    render(SMALL, 64).save(os.path.join(ROOT, "lmonitor", "qt", "qml", "Lmonitor", "logo_small.png"), optimize=True)   # the sidebar (28 px)
    print("logo written")


if __name__ == "__main__":
    main()
