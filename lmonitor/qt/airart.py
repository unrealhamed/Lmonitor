"""The pictures of the warm air on Home's map (qml/yourpc/parts/Wind.qml).

image://air/<what>/<rrggbb>/<strength %>, what = "comet" (a bright streak, its head to the right, paler there), "streak" (the same in one
colour, for the light look), "glow" (the light at the mouth of a vent, which is on the left), "lines-<reach>-<len>-<side 0/1>-<vent>" (the
way the air takes out of one vent, to the right). The shapes are drawn once; another colour is only poured over them (under 0.1 ms).
Before (1.44.0, measured on the author's laptop), a QML Canvas painted them again for every colour: the window stood still for 20 to
30 ms, about once a second, and the fans stuttered."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtQuick import QQuickImageProvider

W, H = 104, 16                                  # a comet, about four times its size on the map
GLOW = 64
FINE = 2                                        # pixels a unit of the map has in the lines


def _blank(w=W, h=H):
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    return img


def lanes(side, length):
    """How many ways lead out of a vent."""
    return max(2, min(4 if side else 5, round(length / 21)))


def off(q, i, n, side, m, reach, length):
    """How far way i lies beside its straight line at the part q of its length: a wave that grows, a little more apart further out.
    The same as `off` in Wind.qml and in native/core/phone/map.js (tests/test_phase124.py compares them)."""
    z = max(0.6, min(1.6, length / 112))
    s = 0.67 * z * min(1, reach / (88 * z))
    k = (2.1 + i * 37 % 10 / 14) * (0.65 if side else 1)
    wave = math.sin(q * k * math.pi - i * 1.7 - m) * (1.5 + 7 * q) * (0.8 + i * 53 % 10 / 25) * s
    rise = 0.12 * reach * q * q if side else 0          # warm air that leaves at the side rises a little
    return wave + ((i + 0.5) / n - 0.5) * 0.44 * length * q * q - rise


def margin(length):
    """The room the lines need beside the vent."""
    return round(0.11 * length + 10)


def comet(pale=False):
    """Nothing at its tail (left), full and round at its head. pale = only the part that gets lighter. Drawn column by column: pieces of a
    line would show a seam at every joint."""
    img, end, r = _blank(), W - 4, 3.1
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    for x in range(2, end):
        f = (x - 1) / (end - 2)
        tall = 0.8 + (r - 0.8) * f
        if x > end - r:
            tall *= math.sqrt(max(0, 1 - ((x + 0.5 - end + r) / r) ** 2))
        p.setBrush(QColor.fromRgbF(1, 1, 1, 0.3 * max(0, 2 * f - 1) if pale else f))
        p.drawRect(QRectF(x, H / 2 - tall, 1, 2 * tall))
    p.end()
    return img


def glow():
    """Half of a soft round light: its middle is the mouth of the vent, on the left."""
    img = _blank(GLOW, GLOW)
    for x in range(GLOW):
        for y in range(GLOW):
            d = min(1, math.hypot((x + 0.5) / GLOW, (y + 0.5) / GLOW * 2 - 1))
            img.setPixel(x, y, round(255 * (1 - d) ** 2 * (1 + 2 * d)) * 0x01010101)
    return img


def lines(reach, length, side, m):
    """Every way out of this vent as a thin line that fades on its way."""
    mg, n, parts = margin(length), lanes(side, length), 28
    img = _blank(FINE * reach, FINE * (length + 2 * mg))
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(FINE, FINE)
    for i in range(n):
        was = None
        for j in range(parts + 1):
            q = j / parts
            at = QPointF(q * reach, mg + 6 + (i + 0.5) / n * (length - 12) + off(q, i, n, side, m, reach, length))
            if was is not None:
                p.setPen(QPen(QColor.fromRgbF(1, 1, 1, 1 - q), 1.15 - 0.45 * q, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
                p.drawLine(was, at)
            was = at
    p.end()
    return img


class AirArt(QQuickImageProvider):
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._shapes = {"comet": comet(), "streak": comet(), "pale": comet(True), "glow": glow()}

    def _shape(self, what):
        if what not in self._shapes and what.startswith("lines-"):
            reach, length, side, m = (int(x) for x in what.split("-")[1:])
            if not (0 < reach <= 400 and 0 < length <= 600 and 0 <= m < 9):
                raise ValueError(what)
            if len(self._shapes) > 40:                      # other hardware in the same window: hardly ever
                self._shapes = {k: v for k, v in self._shapes.items() if not k.startswith("lines-")}
            self._shapes[what] = lines(reach, length, side, m)
        return self._shapes[what]

    def requestImage(self, name, size, wanted):
        try:
            what, rgb, strength = name.split("/")
            ink = QColor("#" + rgb)
            ink.setAlphaF(min(1.0, int(strength) / 100))
            img = self._shape(what).copy()
        except (ValueError, KeyError):
            return _blank()
        p = QPainter(img)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        p.fillRect(img.rect(), ink)
        if what == "comet":
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
            p.drawImage(0, 0, self._shapes["pale"])
        p.end()
        return img
