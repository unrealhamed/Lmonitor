// The pictures of the warm air on Home's map: the same shapes as lmonitor/qt/airart.py (what they mean stands there), compared picture by picture.
#pragma once
#include <QPainter>
#include <QQuickImageProvider>
#include <cmath>

class AirArt : public QQuickImageProvider {
    static constexpr int W = 104, H = 16, GLOW = 64, FINE = 2; QHash<QString, QImage> shapes;
    static QImage blank(int w = W, int h = H) { QImage i(w, h, QImage::Format_ARGB32_Premultiplied); i.fill(Qt::transparent); return i; }
    static double even(double v) { return std::nearbyint(v); }      // Python's round()
    static int lanes(bool side, int len) { return qMax(2, qMin(side ? 4 : 5, (int)even(len / 21.0))); }
    static double off(double q, int i, int n, bool side, int m, double reach, double len) {
        double z = qMax(.6, qMin(1.6, len / 112)), s = .67 * z * qMin(1.0, reach / (88 * z)), k = (2.1 + i * 37 % 10 / 14.0) * (side ? .65 : 1), wave = std::sin(q * k * M_PI - i * 1.7 - m) * (1.5 + 7 * q) * (.8 + i * 53 % 10 / 25.0) * s;
        return wave + ((i + .5) / n - .5) * .44 * len * q * q - (side ? .12 * reach * q * q : 0);
    }
    static QImage comet(bool pale) {
        QImage img = blank(); int end = W - 4; double r = 3.1; QPainter p(&img); p.setRenderHint(QPainter::Antialiasing); p.setPen(Qt::NoPen);
        for (int x = 2; x < end; ++x) {
            double f = (x - 1.0) / (end - 2), tall = .8 + (r - .8) * f; if (x > end - r) tall *= std::sqrt(qMax(0.0, 1 - std::pow((x + .5 - end + r) / r, 2)));
            p.setBrush(QColor::fromRgbF(1, 1, 1, pale ? .3 * qMax(0.0, 2 * f - 1) : f)); p.drawRect(QRectF(x, H / 2.0 - tall, 1, 2 * tall));
        }
        return img;
    }
    static QImage glow() {
        QImage img = blank(GLOW, GLOW);
        for (int x = 0; x < GLOW; ++x) for (int y = 0; y < GLOW; ++y) { double d = qMin(1.0, std::hypot((x + .5) / GLOW, (y + .5) / GLOW * 2 - 1)); img.setPixel(x, y, uint(even(255 * (1 - d) * (1 - d) * (1 + 2 * d))) * 0x01010101u); }
        return img;
    }
    static QImage lines(int reach, int len, bool side, int m) {
        int mg = (int)even(.11 * len + 10), n = lanes(side, len), parts = 28; QImage img = blank(FINE * reach, FINE * (len + 2 * mg)); QPainter p(&img); p.setRenderHint(QPainter::Antialiasing); p.scale(FINE, FINE);
        for (int i = 0; i < n; ++i) { QPointF was; for (int j = 0; j <= parts; ++j) { double q = double(j) / parts; QPointF at(q * reach, mg + 6 + (i + .5) / n * (len - 12) + off(q, i, n, side, m, reach, len));
            if (j) { p.setPen(QPen(QColor::fromRgbF(1, 1, 1, 1 - q), 1.15 - .45 * q, Qt::SolidLine, Qt::FlatCap)); p.drawLine(was, at); } was = at; } }
        return img;
    }
public:
    AirArt() : QQuickImageProvider(QQuickImageProvider::Image) { shapes["comet"] = shapes["streak"] = comet(false); shapes["pale"] = comet(true); shapes["glow"] = glow(); }
    QImage requestImage(const QString& name, QSize* size, const QSize&) override {
        QStringList a = name.split('/'); if (a.size() != 3) return blank(); QString what = a[0];
        if (!shapes.contains(what)) {
            QStringList q = what.split('-'); int reach = q.value(1).toInt(), len = q.value(2).toInt(), m = q.value(4).toInt(); if (q.size() != 5 || q[0] != "lines" || reach <= 0 || reach > 400 || len <= 0 || len > 600 || m < 0 || m >= 9) return blank();
            if (shapes.size() > 40) shapes.removeIf([](auto i) { return i.key().startsWith("lines-"); });
            shapes[what] = lines(reach, len, q[3].toInt() != 0, m);
        }
        QColor ink("#" + a[1]); ink.setAlphaF(qMin(1.0f, a[2].toInt() / 100.0f)); QImage img = shapes[what].copy(); QPainter p(&img);
        p.setCompositionMode(QPainter::CompositionMode_SourceIn); p.fillRect(img.rect(), ink); if (what == "comet") { p.setCompositionMode(QPainter::CompositionMode_SourceAtop); p.drawImage(0, 0, shapes["pale"]); }
        p.end(); if (size) *size = img.size(); return img;
    }
};
