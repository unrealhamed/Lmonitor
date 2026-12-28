"""The pictures of the warm air on Home's map (qml/yourpc/parts/Wind.qml).

image://air/<n>/<rrggbb>/<strength %>: n = 0..2 a wisp, 3 = the haze. The shapes are drawn once; another colour is only poured over
them (under 0.1 ms). Before (1.44.0, measured on the author's laptop), a QML Canvas painted them again for every colour: the window
stood still for 20 to 30 ms, about once a second, and the fans stuttered."""
import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtQuick import QQuickImageProvider

W, H = 104, 64                                  # twice the size of the longest wisp on the map
BENDS = ((1, 0), (-1, 0.5), (0.8, 1.1))         # each wisp is one soft bend: which way, and where in the wave it starts


def _blank():
    img = QImage(W, H, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    return img


def wisp(way, start):
    """Thin at its end, full in the middle, thin at its head."""
    img, n, was = _blank(), 30, None
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for j in range(n + 1):
        f = j / n
        at = QPointF(4 + (W - 8) * f, H / 2 + way * 8.4 * math.sin(f * 3.8 + start))
        if was is not None:
            b = max(0.0, math.sin(math.pi * min(1, 0.06 + 0.94 * f)))
            p.setPen(QPen(QColor.fromRgbF(1, 1, 1, min(1, 1.5 * b)), 1.2 + 3 * b, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(was, at)
        was = at
    p.end()
    return img


def haze():
    """Strong at the vent (left), nothing at its far end, softer to both sides."""
    img = _blank()
    for x in range(W):
        u = 1 - (x + 0.5) / W
        for y in range(H):
            e = min(1, min(y + 0.5, H - 0.5 - y) / (4 + 12 * (1 - u)))
            a = round(255 * u * u * e * e * (3 - 2 * e))
            img.setPixel(x, y, a * 0x01010101)
    return img


class AirArt(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._shapes = [wisp(*b) for b in BENDS] + [haze()]

    def requestImage(self, name, size, wanted):
        try:
            n, rgb, strength = name.split("/")
            ink = QColor("#" + rgb)
            ink.setAlphaF(min(1.0, int(strength) / 100))
            img = self._shapes[int(n)].copy()
        except (ValueError, IndexError):
            return _blank()
        p = QPainter(img)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(img.rect(), ink)
        p.end()
        return img
