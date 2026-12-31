#include "coolingtest.h"
#include "test.h"
struct Fake : Load { bool on = false, dies = false; void start(double) override { on = true; } void stop() override { on = false; } bool running() override { return on && !dies; } };
static cool::Rows rows(const V& l) { cool::Rows o; for (auto& x : l.items()) { cool::Row r; for (int i = 0; i < cool::COLS; ++i) r[i] = i < (int)x.size() ? x[i].isBool() ? double(bool(x[i])) : x[i].num(NAN) : NAN; if (x.size() <= 12) r[12] = 1; o.push_back(r); } return o; }
static double n(const V& v) { return v.num(NAN); }
int main(int c, char** v) {
    static Fake a, b; static CoolingTest* t = 0; static CoolingPage* p = 0; static double now = 0, w = 0; static Precheck pre; if (c > 1 && !strcmp(v[1], "--burn")) { CpuWork l; l.ease = atof(v[2]); l.start(20); double s = steady(); CpuLoad u; u.read(); Sleep(2500); double use = u.read(); double q = steady(); l.stop(); printf("use %.0f %%, %s, stopped in %.3f s, running %d\n", use, FmaKernel::get() ? "fma" : "crc", steady() - q, l.running()); (void)s; return 0; }
    return answer(c, v, [](const QString& q, const V& x) -> V {
        if (q == "code") return QString(FmaKernel::code().toHex()); if (q == "facts") { auto r = rows(x[0]); V f = CoolingView::facts(r, x[1].s(), n(x[2]), bool(x[3]), x[4]); return V::list({f, CoolingView::tabs(f), CoolingSmart::limits(r, x[1].s()), CoolingSmart::fans(r), CoolingTest::summarize("x", r, x[5].s(), x[1].s(), bool(x[6]), 5), CoolingSmart::plateau(r, {1, 5})}); }
        if (q == "effect") { auto r = rows(x[0]); V m = V::map({{"effect", CoolingMarks::effect(r, n(x[1]), n(x[2]), x[3].s())}}); return V::list({m["effect"], CoolingMarks::text(m, true), CoolingMarks::text(m), V::opt(CoolingMarks::look(r, x[3].s()))}); }
        if (q == "two") { V r = CoolingSmart::relative(x[1], x[0]); return V::list({CoolingSmart::differs(x[0], x[1]), CoolingSmart::verdict(x[0], x[1], bool(x[2])), CoolingSmart::against(x[1], x[0]), r, CoolingSmart::standing(r), CoolingSmart::tips(x[1])}); }
        if (q == "open") { delete p; delete t; t = new CoolingTest(a, b, x.s()); t->when = [] { return w; }; t->clock = [] { return now; }; p = new CoolingPage(*t); p->cpu = [] { return QString("CPU"); }; p->gpu = [] { return QString("GPU"); }; p->laptop = [] { return true; }; return true; }
        if (q == "start") { now = n(x[0]); w = n(x[1]); a.dies = b.dies = false; return V::list({t->start(x[2].s(), x[3].s(), bool(x[4]), bool(x[5]), x[6], x[7], now), t->state}); }
        if (q == "tick") { V o = V::list(); for (auto& y : x.items()) { now = n(y[0]); std::vector<std::pair<QString, double>> f; for (auto& z : y[2].items()) f.push_back({z[0].s(), z[1].num()}); t->tick(y[1], f, y[3].none() ? -1 : int(bool(y[3])), now); o.push(V::list({t->state, t->phase, a.ease.load(), a.on, b.on, t->reason})); } return o; }
        if (q == "mark") return V::opt(t->mark(x[0].s(), n(x[1]))); if (q == "markadd") { t->markAdd(n(x[0]), n(x[1]), x[2].s()); return t->all(); } if (q == "markedit") { t->markEdit(n(x[0]), n(x[1]), x[2]); return t->all(); } if (q == "stop") { t->stop(x.s()); return V::list({t->state, t->result}); }
        if (q == "page") { V d = p->page(x, true); d.set("secs", 0); return d; } if (q == "all") return t->all(); if (q == "tag") { t->tag(n(x[0]), x[1].s()); return t->all(); } if (q == "delete") { t->remove(x); return t->all(); } if (q == "saved") return V::list({p->open(n(x)), p->last(), p->saved(), p->card(n(x), "PC", "L")}); if (q == "compare") { std::vector<double> l; for (auto& y : x.items()) l.push_back(n(y)); return p->compare(l); }
        if (q == "pre") { pre.feed(x[0], n(x[1])); if (x[2]) { QMap<quint32, Precheck::P> u; for (auto& y : x[2].items()) u[y[0].num()] = {y[1].s(), y[2].num()}; pre.scan(u, n(x[1]), 8, {"skip.exe"}, {4}); } return pre.state(); }
        return "?";
    });
}
