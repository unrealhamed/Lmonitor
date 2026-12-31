#include "history.h"
#include "test.h"
int main(int c, char** v) {
    static History h; static V names = V::map(), lay = V::map(), info = V::map(); h.version = "1.46.0"; h.title = [](const QString& e) { const V& n = names[e.toLower()]; return n ? n.s() : Names::fileName(e); }; h.learned = [](const QString& e, const QString& t) { names.set(e.toLower(), t); }; h.layout = [] { return lay; }; h.facts = [] { return info; };
    h.changes = [] { return V::parse(readFile(Paths::in("changes.json"))); };
    return answer(c, v, [](const QString& w, const V& a) -> V {
        qint64 i = a.whole();
        if (w == "set") { lay = a[0]; info = a[1]; names = a[2]; return true; } if (w == "adopt") { int n = h.adopt(); return n; } if (w == "warm") { h.warm(h.every()); while (h.smartBusy) Sleep(5); return true; }
        if (w == "every") { V o = V::list(); for (auto& x : h.every()) o.push(V::list({x.id, x.game, x.start, x.secs, x.sum})); return o; } if (w == "groups") return h.groups(h.every()); if (w == "report") return h.report(i); if (w == "share") return h.share(a[0].whole(), bool(a[1])); if (w == "ai") return h.aiText(a[0].whole(), bool(a[1]));
        if (w == "suggest") return h.suggest(i); if (w == "compare") return h.compare(a[0].whole(), a[1].whole()); if (w == "many") { std::vector<qint64> o; for (auto& x : a[1].items()) o.push_back(x.whole()); return h.compareMany(a[0].whole(), o); } if (w == "note") { h.annotate(a[0].whole(), a[1].s()); return h.summary(a[0].whole())["note"]; }
        if (w == "prog") return V::list({ProgramReport::build(a), ProgramReport::level(a)}); if (w == "gap") return History::gapText(a); if (w == "total") return History::total(a.num()); if (w == "remove") { h.remove({i}); return (int)h.every().size(); } if (w == "names") return names;
        return "?";
    });
}
