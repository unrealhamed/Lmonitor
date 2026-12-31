#include "live.h"
#include "test.h"
int main(int c, char** v) {
    return answer(c, v, [](const QString& w, const V& a) -> V {
        if (w == "pretty") return V::list({prettyName(a.s()), fanLabel(a.s())}); if (w == "snap") return Look::fromSnap(a[0], a[1].b); if (w == "dash") return V::list({Look::dash(a[1].s()), Look::parts(a[0].s(), a[1].s())}); if (w == "samples") return V::list({Look::sampleBars(a[0], a[1], true), Look::sampleHud(a[0], a[2].num())});
        if (w == "graph") { GraphHistory h(Lines::hudKeys(), 330); for (auto& r : a[0].items()) h.add(r[1], r[2], r[0].num()); V o = V::list(); for (int s : {0, 60, 300}) o.push(Lines::graphs(h, s, a[1].num(), a[2].num(), a[3].num(), 6000, 5)); return o.push(Lines::live(h, a[1].num(), a[3].num(), 5)); }
        if (w == "rows") { V o = V::list(); for (int i = 0; i < 6; ++i) o.push(Rows::columns(Rows::tab(i, a, LM_VERSION))); return o; } if (w == "why") { V o = V::list(); for (const char* k : {"cpu", "fan", "gpu", "fps"}) { V y = Missing::why(k, a); o.push(y).push(Missing::state(k, y, false)).push(Missing::state(k, y, true)); } return o; }
        return "?";
    });
}
