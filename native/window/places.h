// The displays, by names for people (displays.py); and where the overlays rest on them, for the picture on the Overlay page (the placing side of qt/overlay.py: the core draws the overlays).
#pragma once
#include <QGuiApplication>
#include <QQuickWindow>
#include <QScreen>
#include "base.h"

struct Displays {
    struct One { int x, y; bool inside; QString name; };
    static std::vector<One> active() {
        std::vector<One> o; UINT32 n = 0, m = 0; if (GetDisplayConfigBufferSizes(2, &n, &m)) return o; std::vector<DISPLAYCONFIG_PATH_INFO> p(n); std::vector<DISPLAYCONFIG_MODE_INFO> d(m); if (QueryDisplayConfig(2, &n, p.data(), &m, d.data(), 0)) return o;
        for (UINT32 i = 0; i < n; ++i) { UINT32 k = p[i].sourceInfo.modeInfoIdx; if (k >= m || d[k].infoType != DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE) continue; auto at = d[k].sourceMode.position; DISPLAYCONFIG_TARGET_DEVICE_NAME q = {}; q.header.type = DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME; q.header.size = sizeof q; q.header.adapterId = p[i].targetInfo.adapterId; q.header.id = p[i].targetInfo.id; bool ok = DisplayConfigGetDeviceInfo(&q.header) == 0;
            UINT32 t = (UINT32)p[i].targetInfo.outputTechnology; o.push_back({at.x, at.y, t == 0x80000000 || t == 6 || t == 11 || t == 13, ok ? QString::fromWCharArray(q.monitorFriendlyDeviceName).trimmed() : QString()}); }
        return o;
    }
    static QStringList labels(const std::vector<std::tuple<QString, int, int>>& screens, const std::vector<One>& found) {
        static const QRegularExpression code("^[A-Z]{1,4}\\d{2,4}[A-Z]{2,4}[\\d.A-Z]*$"); QStringList o, r; for (auto& [raw, x, y] : screens) { const One* d = 0; for (auto& f : found) if (f.x == x && f.y == y) { d = &f; break; } QString n = d && !d->name.isEmpty() ? d->name : code.match(raw).hasMatch() ? QString() : raw;
            if (d && d->inside) n = "Built-in display"; else if (n.isEmpty() || n.startsWith("\\\\") || n.toLower().startsWith("generic")) n = QString("Display %1").arg(o.size() + 1); o << n; }
        for (int i = 0; i < o.size(); ++i) r << (o.count(o[i]) == 1 ? o[i] : QString("%1 (%2)").arg(o[i]).arg(o.mid(0, i + 1).count(o[i]))); return r;
    }
    static QStringList names() { QStringList r; for (auto* s : QGuiApplication::screens()) r << s->name(); return r; }
    static QStringList labels() { std::vector<std::tuple<QString, int, int>> l; for (auto* s : QGuiApplication::screens()) l.push_back({s->name(), s->geometry().x(), s->geometry().y()}); return labels(l, active()); }
    static QVariantList hz() { QVariantList r; for (auto* s : QGuiApplication::screens()) r << (int)std::nearbyint(s->refreshRate()); return r; }
};

struct Place {                                  // p: the start of its settings' names, "" (bar, dashboard) or "hud_" (graphs). The window is never shown here: only its size counts
    const Settings& S; QString p; QQuickWindow* win = 0; const V& at(const char* k) const { return S.data[(p + k)]; }
    static std::pair<double, double> of(QString pos) { pos = pos == "left" ? "tl" : pos == "center" ? "tc" : pos == "right" ? "tr" : pos; QChar a = pos.size() > 1 ? pos[1] : QChar('l'), d = pos.isEmpty() ? QChar('t') : pos[0]; return {a == 'c' ? .5 : a == 'r' ? 1 : 0, d == 'm' ? .5 : d == 'b' ? 1 : 0}; }
    void attach(QQuickWindow* w) { win = w; w->setFlags(Qt::Tool | Qt::FramelessWindowHint | Qt::WindowStaysOnTopHint | Qt::WindowDoesNotAcceptFocus | Qt::WindowTransparentForInput); }
    static QScreen* screen(const QString& want) { for (auto* s : QGuiApplication::screens()) if (s->name() == want) return s; return QGuiApplication::primaryScreen(); }
    QVariantMap rel() const {
        QScreen* sc = screen(at("monitor").s()); if (!sc || !win) { auto f = of(at("pos").s()); return {{"x", f.first}, {"y", f.second}}; } QRect g = sc->geometry(); double r = sc->devicePixelRatio(), x, y; int w = win->width(), h = win->height(), m = p.isEmpty() ? 0 : 4;
        if (at("pos").is("custom") && !at("x").none() && !at("y").none()) { x = g.x() + py::round(at("x").num() / r); y = g.y() + py::round(at("y").num() / r); } else { auto f = of(at("pos").s()); x = g.x() + m + (g.width() - w - 2 * m) * f.first; y = g.y() + m + (g.height() - h - 2 * m) * f.second; }
        x = std::max<double>(g.x() + m, std::min<double>(g.x() + g.width() - m - w, x)); y = std::max<double>(g.y() + m, std::min<double>(g.y() + g.height() - m - h, y)); auto part = [](double a, int room) { return std::clamp(a / std::max(1, room), 0.0, 1.0); }; return {{"x", part((int)x - g.x(), g.width() - w)}, {"y", part((int)y - g.y(), g.height() - h)}};
    }
};
