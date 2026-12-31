#include "jobs.h"
#include "backend.h"
#include "gpupick.h"
#include "qr.h"
#include "test.h"
void NoCode::say(const char*) {}
int main(int c, char** v) {
    return answer(c, v, [](const QString& w, const V& a) -> V {
        if (w == "qr") { V r = V::list(); for (auto& l : Qr::rows(a.s().toUtf8())) { QString s; for (int x : l) s += x ? '1' : '0'; r.push(s); } return r; }
        if (w == "crashes") return Launcher::crashes(a[0].s().toLatin1(), APP_VERSION, a[1].num()) >= 2; if (w == "rtss") return RivaTuner::text(a.s()); if (w == "task") return Backend::taskXml(a[0].s(), a[1].s(), bool(a[2])); if (w == "safe") { safe::Folder f; bool y = f.take(QDir::toNativeSeparators(a[0].s()).toStdWString()); return V::list({y, y && MoveFileExW(W(a[0].s()), W(a[0].s() + "_moved"), 0) != 0}); }
        if (w == "labels") { std::vector<std::tuple<QString, int, int>> s; std::vector<Displays::One> f; for (auto& x : a[0].items()) s.push_back({x[0].s(), (int)x[1].whole(), (int)x[2].whole()}); for (auto& x : a[1].items()) f.push_back({(int)x[0].whole(), (int)x[1].whole(), bool(x[2]), x[3].s()}); V r = V::list(); for (auto& x : Displays::labels(s, f)) r.push(x); return r; }
        if (w == "pick") { std::vector<GpuPick::One> l; for (auto& x : a[0].items()) l.push_back({(int)x[0].whole(), x[1].s(), (unsigned)x[2].whole(), bool(x[3]), (quint64)x[4].whole()}); QStringList s; for (auto& x : a[1].items()) s << x.s(); auto* b = GpuPick::strongest(l); return V::list({GpuPick::choose(l, s), GpuPick::isReal(l, a[2].s().toLatin1()), b ? b->i : -1}); }
        if (w == "of") { auto f = Place::of(a.s()); return V::list({f.first, f.second}); } return "?";
    });
}
