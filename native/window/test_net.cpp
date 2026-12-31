#include "net.h"
#include "test.h"
int main(int c, char** v) {
    return answer(c, v, [](const QString& w, const V& a) -> V {
        if (w == "text") { double x = a.num(); return V::list({fmtSize(x), fmtRate(x), fmtNet(x, true), fmtNet(x, false), fmtValue(x, 0, ""), fxs(x, 1), thousands(x)}); } if (w == "date") return V::list({dateText(a.num(), true), dateText(a.num(), false), dateText(a.num(), true, true), dateText(a.num(), false, true), hm(a.num()), dayStart(a.num()), hourStart(a.num())});
        if (w == "app") return NetUsage::appName(a[0].s(), (int)a[1].whole());
        if (w == "speed") { NetSpeed n; V r = V::list(); for (auto& s : a.items()) { QMap<QString, NetSpeed::A> t; for (auto& x : s[1].items()) t[x[0].s()] = {(quint64)x[1].whole(), (quint64)x[2].whole(), x[3].b, x[5].b, (int)x[4].whole(), x[6].s()}; n.step(s[0].num(), t); V m = n.mainAdapter(), in = V::list(); for (auto& x : n.interfaces().items()) in.push(V::list({x[0], x[1], x[2], x[3]})); r.push(V::list({n.total(), n.sinceBoot(), m ? V::list({m[0], m[1]}) : V(), in})); } return r; }
        if (w == "usage") {      // {meter, now, net, ids, state, asks}
            NetUsage u; u.meter = a["meter"].s(); u.admin = [&] { return bool(a["admin"]); }; double now = a["now"].num(); if (a["net"].isList()) { std::vector<NetUsage::Raw> n; QHash<int, QString> ids; for (auto& x : a["net"].items()) n.push_back({x[0].num(), (int)x[1].whole(), (quint64)x[2].whole() << 48, x[3].whole(), x[4].whole()}); for (auto& x : a["ids"].items()) if (x[0].whole() <= 2) ids[(int)x[1].whole()] = NetUsage::appName(x[2].s(), (int)x[0].whole()); double last; u.rows = NetUsage::parse(n, ids, last); u.newest = last; u.loaded = now; } u.error = a["error"].s(); u.busy = bool(a["busy"]);
            V r = V::list({u.pending(now), u.partial()}); for (auto& q : a["asks"].items()) r.push(u.view((int)q[0].whole(), q[1], (int)q[2].whole(), (int)q[3].whole(), q[4].b, now)); return r; }
        if (w == "real") { NetUsage u; try { u.load(); } catch (NetUsage::Ese::Error& e) { return e.text; } V d = V::list(); qint64 all = 0; for (auto& x : u.rows) all += x.down + x.up; return V::list({(qint64)u.rows.size(), all, u.newest}); }
        return "?";
    });
}
