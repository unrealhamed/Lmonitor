#include "report.h"
#include "test.h"
static V c1(double v) { return std::isnan(v) ? V() : V(v); }
int main(int c, char** v) {
    return answer(c, v, [](const QString& w, const V& a) -> V {
        if (w == "analyze") { Smart::St st; xs::C j; for (auto& x : a[4].items()) j.push_back(x.num()); V o = Smart::analyze(a[0], a[1], a[2], bool(a[3]), j, &st); V s = V::list(); for (auto& x : st) s.push(x); return V::list({o, s}); }
        if (w == "moments") { xs::C j; for (auto& x : a[3].items()) j.push_back(x.num()); return Smart::moments(a[0], a[1], a[2], j); } if (w == "sum") return Analyzer::summarize(Cols(a[0]), a[1], a[2]); if (w == "learn") return Smart::learn(a);
        if (w == "view") { Smart::LAPTOP = false; V n = SessionReport::noticed(a); return V::list({SessionView::findings(a), SessionView::measures(a, true), n, SessionReport::verdict(a, n), SessionReport::whatIf(a), SessionReport::throttleLine(a), SessionReport::heat(a), CoolingTrend::point(a), GameOptions::rows(a["opts"])}); }
        if (w == "today") { Smart::LAPTOP = bool(a[3]); Smart::HDD = bool(a[4]); V s = Smart::today(a[0], a[1].num(), a[2].num()); V o = V::list({s, Smart::tips(s), Smart::level(s, a[1].num(0)), Smart::dropSum(s, a[1].num(0)), SessionReport::dropGroups(s["drops"], Smart::tips(s))}); return o; }
        if (w == "judge") { Smart::LAPTOP = bool(a[3]); V s = Smart::judge(a[0], a[1], a[2]); return V::list({s, Smart::tips(s)}); } if (w == "trend") return V::list({SessionReport::trend(a[0], a[1]), SessionReport::versus(a[0], a[1], a[1]), SessionReport::hotter(a[0], a[1])});
        if (w == "pair") return V::list({SessionReport::sinceLast(a[0], a[1]), SessionReport::kin(a[0], a[1]), SessionReport::alike(a[0], a[1]), SessionReport::alike(a[0], a[1], false), SessionReport::compare(a[0], a[1], a[2])}); if (w == "many") return SessionReport::compareMany(a[0], a[1]); if (w == "suggest") return SessionReport::suggest(a[0], a[1]);
        if (w == "insights") return Insights::build(a[0], a[1], a[2], a[3], a[4].num()); if (w == "cooling") { V p = V::list(); for (auto& s : a[0].items()) if (V q = CoolingTrend::point(s)) p.push(q); V o = V::map({{"cpu", CoolingTrend::part(p, "c", a[1].num())}, {"gpu", CoolingTrend::part(p, "g", a[1].num())}}); return V::list({o, CoolingTrend::insight(o)}); }
        if (w == "opt") { V o = GameOptions::understand(GameOptions::pairs(a.s())); return V::list({GameOptions::pairs(a.s()), o, GameOptions::sure(o), GameOptions::rows(o)}); } if (w == "optraw") return GameOptions::understand(a); if (w == "optpair") return V::list({GameOptions::changes(a[0], a[1]), GameOptions::advice(a[0], a[2], a[3].s()), GameOptions::tips(a[4], a[0], a[2], a[3].s(), Smart::T()["tips"]["gpu"], Smart::T()["tips"]["vram"])});
        if (w == "optfind") { double t; QStringList b; for (auto& x : a[2].items()) b << x.s(); V o = GameOptions::find(a[0].s(), a[1].s(), t, &b); return o ? V::list({o, c1(t)}) : V(); } if (w == "names") { V o = V::list(); for (auto& x : GameOptions::names(QDir::fromNativeSeparators(a[0].s()), a[1].s())) o.push(x); return o; }
        return "?";
    });
}
