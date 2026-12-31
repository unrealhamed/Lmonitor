// test_base.exe < lines: [what, input] -> one line of JSON each (native/window/compare_base.py asks the same of the Python code)
#include <QCoreApplication>
#include <QTextStream>
#include <cstdio>
#include "base.h"

static V step(Settings& s, const V& a) {
    QString n = a[0].s(); if (n == "set") return s.set(a[1].s(), a[2]); if (n == "many") return s.setMany(a[1]); if (n == "show") return s.setShow(a[1].s(), a[2].b); if (n == "begin") return s.beginGame(a[1].s()); if (n == "end") return s.endGame(); if (n == "forget") { s.forgetGame(a[1].s()); return {}; }
    if (n == "preset") { V v = Presets::values(a[1].s(), s.data); return v.isMap() && s.setMany(v); } if (n == "on") return s.setMany(Presets::flip(s.data, a[1].b)); if (n == "part") { V v = Presets::part(s.data, a[1].s(), a[2].b); return bool(v) && s.setMany(v); } if (n == "after") return Presets::after(s.data);
    if (n == "order") { s.setOrder(a[1]); return {}; } if (n == "reset") { s.resetOverlay(); return {}; } return "?";
}
int main(int c, char** v) {
    QCoreApplication app(c, v); char* buf = 0; size_t cap = 0; QFile in; (void)in.open(stdin, QIODevice::ReadOnly); QFile out; (void)out.open(stdout, QIODevice::WriteOnly); (void)buf; (void)cap;
    while (!in.atEnd()) {
        QByteArray l = in.readLine().trimmed(); if (l.isEmpty()) continue; V q = V::parse(l), r; QString w = q[0].s(); const V& a = q[1];
        if (w == "raw") r = Settings::fromRaw(a); else if (w == "echo") r = a; else if (w == "colors") r = Theme::colors(a[0].s(), a[1].s(), a[2].b); else if (w == "key") r = V::list({Hotkey::clean(a), Hotkey::look(a), Hotkey::cleanMark(a, "F9"), Hotkey::check(a, "Ctrl+O", false, 0), Hotkey::check(a, "", true, 0)});
        else if (w == "limits") r = V::list({Limits::temp(a.num()), Limits::temp(a.num(), "gpu"), Limits::temp(a.num(), "xx"), Limits::use(a.num(), "gpu"), Limits::mem(a.num()), Limits::vram(a.num())}); else if (w == "round") r = V::list({py::round(a.num()), py::round(a.num(), 1), py::round(a.num(), 2)});
        else if (w == "story") { Settings s; s.data = Settings::fromRaw(a[0]); V says = V::list(); for (auto& x : a[1].items()) says.push(V::list({step(s, x), s.game, V::parse(s.text()), Presets::current(s.data), Presets::parts(s.data)})); r = says; }
        out.write(r.json() + "\n");
    }
}
