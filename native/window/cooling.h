// The cooling test: what its readings say (coolingsmart.py, coolingmarks.py, coolingview.py). Plain calculations: no load, no window, no hardware.
#pragma once
#include "smart.h"
#include "val.h"

namespace cool {
// one reading: [secs, c_temp, c_clk, c_pow, c_use, g_temp, fan, g_heat, g_clk, g_pow, g_use, g_hot, the part of the processor's full load, its fan, the card's fan]
enum { S, CT, CC, CP, CU, GT, FAN, HEAT, GC, GP, GU, HOT, EASE, CFAN, GFAN, COLS };
struct Row { double v[COLS]; double operator[](int i) const { return v[i]; } double& operator[](int i) { return v[i]; } };
typedef std::vector<Row> Rows; typedef std::vector<double> Nums;
inline bool ok(double v) { return !std::isnan(v); }
inline V r1(double v) { return ok(v) ? V(py::round(v, 1)) : V(); } inline int whole(double v) { return (int)py::round(v); }
inline double num(const V& x, const char* k) { V v = x[k]; return v.isNum() ? v.num() : NAN; }
inline bool given(const V& x, const char* k) { double v = num(x, k); return ok(v) && v != 0; }      // Python's "if x.get(k)"
inline QString kindOf(const V& x) { QString k = x["kind"].s(); return k.isEmpty() ? "cpu" : k; }
inline bool on(const QString& kind, const char* part) { return kind == part || kind == "both"; }
inline V& say(V& l, const QString& en, const QString& fa) { l.push(two(en, fa)); return l; }
inline V idleOf(const V& x) { return x["cond"]["idle"]; }
}

// ---- the PC before a test, watched while the page is open: is it ready for a fair one?
struct Precheck {
    static constexpr double WINDOW = 60, NEED = 6, STEADY = 3, IDLE_USE = 15, APP_CPU = 5; struct R { double t, v[3]; };
    std::vector<R> rows; V busy = V::list(), mode = V::map({{"plan", ""}, {"slider", ""}}), ac; std::atomic<int> version = 0; mutable std::mutex cs;
    struct P { QString name; double cpu; }; QMap<quint32, P> was; double at = 0;
    void feed(const V& snap, double now) {
        std::lock_guard g(cs); if (!rows.empty() && now - rows.back().t > 10) rows.clear(); rows.push_back({now, {cool::num(snap, "c_temp"), cool::num(snap, "g_temp"), cool::num(snap, "c_use")}}); std::erase_if(rows, [&](const R& r) { return now - r.t > WINDOW; }); ++version;
    }
    void scan(const QMap<quint32, P>& usage, double now, int ncpu, const QSet<QString>& skip = {}, const QSet<quint32>& me = {}) {
        std::lock_guard g(cs); auto prev = was; double dt = now - at; was = usage; at = now; if (prev.isEmpty() || dt < .5 || dt > 60) return; std::vector<std::pair<QString, double>> per;
        for (auto i = usage.begin(); i != usage.end(); ++i) { QString n = i->name.toLower(); auto o = prev.find(i.key()); if (me.contains(i.key()) || n.isEmpty() || skip.contains(n) || o == prev.end() || o->name.toLower() != n) continue; double c = std::max(0.0, (i->cpu - o->cpu) / 1e7 / dt * 100.0 / std::max(1, ncpu)); auto p = std::find_if(per.begin(), per.end(), [&](auto& x) { return x.first == n; }); if (p == per.end()) per.push_back({n, 0.0 + c}); else p->second += c; }
        std::stable_sort(per.begin(), per.end(), [](auto& a, auto& b) { return a.second > b.second; }); V l = V::list(); for (auto& p : per) if (p.second >= APP_CPU && l.size() < 4) l.push(V::map({{"name", p.first}, {"cpu", py::round(p.second, 1)}})); busy = l;
    }
    V idle() const {
        auto col = [&](int i, size_t a, size_t b) { cool::Nums v; for (size_t k = a; k < b; ++k) v.push_back(rows[k].v[i]); return xs::avg(v); }; size_t n = rows.size(), half = n / 2; double use = col(2, 0, n); V stable;
        if (n >= NEED) { bool s = !cool::ok(use) || use < IDLE_USE; for (int i : {0, 1}) { double a = col(i, 0, half), b = col(i, half, n); if (cool::ok(a) && cool::ok(b) && std::fabs(b - a) > STEADY) s = false; } stable = s; }
        size_t l = n > 10 ? n - 10 : 0; return V::map({{"c", cool::r1(col(0, l, n))}, {"g", cool::r1(col(1, l, n))}, {"use", cool::r1(use)}, {"stable", stable}, {"done", py::round(std::min(1.0, n / NEED), 2)}});
    }
    V state() const { std::lock_guard g(cs); return V::map({{"ac", ac}, {"plan", mode["plan"].s()}, {"slider", mode["slider"].s()}, {"apps", busy}, {"idle", idle()}}); }
};

struct CoolingSmart {
    typedef cool::Rows Rows; typedef cool::Nums Nums;
    static constexpr double MIN = 150, MAX = 600, HOLD = 60, SLOPE = .5, COOL = 120, HOT_C = 88, HOT_G = 83, FULL = .95, HELD = .05, REMIND = 90 * 86400.0, SAME_TEMP = 2, SAME_PCT = 3, UNEVEN_G = .06; static constexpr int GPU_LOAD = 2;
    static QStringList tags() { return {"Before cleaning", "After cleaning", "After service", "New thermal paste", "Cooling pad"}; }
    static double sum(const Nums& v) { return v.empty() ? 0 : xs::avg(v) * v.size(); }

    // ---- while it runs. °C a minute of column i over the last `span` seconds (least squares); NAN without enough readings
    struct Fit { std::vector<std::pair<double, double>> v; double mt = 0, mv = 0, d = 0, b = NAN; };
    static double plus(const std::function<double(size_t)>& f, size_t n) { double s = 0, c = 0; for (size_t i = 0; i < n; ++i) { double v = f(i), t = s + v; c += std::fabs(s) >= std::fabs(v) ? (s - t) + v : (v - t) + s; s = t; } return s + c; }      // (as Python's sum())
    static Fit fit(const Rows& rows, int i, double secs, double span) {
        Fit f; for (auto& r : rows) if (r[0] >= secs - span && cool::ok(r[i])) f.v.push_back({r[0], r[i]}); auto& v = f.v; size_t n = v.size(); if (n < 8 || v.back().first - v[0].first < span * .8) return f;
        f.mt = plus([&](size_t k) { return v[k].first; }, n) / n; f.mv = plus([&](size_t k) { return v[k].second; }, n) / n; f.d = plus([&](size_t k) { double x = v[k].first - f.mt; return x * x; }, n); if (f.d) f.b = plus([&](size_t k) { return (v[k].first - f.mt) * (v[k].second - f.mv); }, n) / f.d * 60; return f;
    }
    static double slope(const Rows& rows, int i, double secs, double span) { return fit(rows, i, secs, span).b; }
    static double noise(const Rows& rows, int i, double secs, double span) {      // how far that can be off only because the readings jump (2 standard errors)
        Fit f = fit(rows, i, secs, span); if (std::isnan(f.b)) return 0; double e = plus([&](size_t k) { double x = f.v[k].second - f.mv - f.b / 60 * (f.v[k].first - f.mt); return x * x; }, f.v.size()); return 2 * 60 * std::sqrt(e / (f.v.size() - 2) / f.d);
    }
    // the temperature stood still for the last minute; a sensor that jumps hides a slope that small: then the last two minutes have to be level as well
    static bool plateau(const Rows& rows, const std::vector<int>& cols) {
        double secs = rows.empty() ? 0 : rows.back()[0]; bool any = false; for (int i : cols) any = any || cool::ok(slope(rows, i, secs, HOLD)); if (!any) return false;
        for (int i : cols) {
            double a = slope(rows, i, secs, HOLD); if (std::isnan(a)) continue;
            if (std::fabs(a) < SLOPE) { for (double x : {0.0, 30.0}) { Rows h; for (auto& r : rows) if (r[0] <= secs - x) h.push_back(r); if (h.empty()) continue; double e = h.back()[0], s = slope(h, i, e, 30); if (!(std::fabs(cool::ok(s) ? s : 0) < 3 * SLOPE + noise(h, i, e, 30))) return false; } continue; }
            double b = slope(rows, i, secs, 2 * HOLD); if (!(std::fabs(a) < SLOPE + noise(rows, i, secs, HOLD) && cool::ok(b) && std::fabs(b) < SLOPE)) return false;
        }
        return true;
    }

    // ---- the result
    static int gap(double a, double b) { return cool::whole(b) - cool::whole(a); }      // as the two numbers stand on the page
    static Nums col(const Rows& rows, int i, double a = -1e18, double b = 1e18) { Nums v; for (auto& r : rows) if (r[0] >= a && r[0] < b) v.push_back(r[i]); return v; }
    static double over(const Rows& rows, int i, double a = -1e18, double b = 1e18) { return xs::avg(col(rows, i, a, b)); }
    static V recovery(const Rows& rows, const Rows& cool_, double idle, int i) {
        if (cool_.empty() || cool_.back()[0] - rows.back()[0] < COOL - 10) return {}; double end = over(rows, i, rows.back()[0] - 15), after = over(cool_, i, cool_.back()[0] - 10); if (std::isnan(end) || std::isnan(after)) return {};
        V pct; if (cool::ok(idle) && !(end - idle < 8)) pct = cool::whole(std::max(0.0, std::min(100.0, (end - after) / (end - idle) * 100))); return V::map({{"from", cool::r1(end)}, {"to", cool::r1(after)}, {"pct", pct}});
    }
    static V fans(const Rows& rows) {
        std::vector<std::pair<double, double>> v; double top = -1e18; for (auto& r : rows) if (cool::ok(r[6])) { v.push_back({r[0], r[6]}); top = std::max(top, r[6]); } if (v.empty()) return V::map({{"state", "unknown"}, {"idle", V()}, {"end", V()}, {"secs", V()}}); if (top <= 0) return V::map({{"state", "zero"}, {"idle", 0}, {"end", 0}, {"secs", V()}});
        Nums a, b; for (auto& x : v) { if (x.first <= 5) a.push_back(x.second); if (x.first >= v.back().first - 60) b.push_back(x.second); } double first = xs::avg(a), end = xs::avg(b); V up; if (cool::ok(first) && end - first >= 200) for (auto& x : v) if (x.second >= first + .9 * (end - first)) { up = cool::whole(x.first); break; }
        return V::map({{"state", "ok"}, {"idle", cool::ok(first) ? V(cool::whole(first)) : V()}, {"end", cool::whole(end)}, {"secs", up}});
    }
    static bool held(const Rows& rows) { double e = over(rows, 12, rows.back()[0] - 60); return cool::ok(e) && e < FULL; }      // less than its full load at the end, because it would have got too hot
    static double fullFrom(const Rows& rows) { for (size_t i = rows.size(); i--;) if (rows[i][12] < FULL) return rows[i][0] + 1; return 0; }
    static double spread(const Nums& w0) { Nums w; for (double x : w0) if (cool::ok(x)) w.push_back(x); double mid = xs::avg(w); if (std::isnan(mid) || !mid || w.size() < 15) return NAN; return std::pow(plus([&](size_t k) { return (w[k] - mid) * (w[k] - mid); }, w.size()) / w.size(), .5) / mid; }
    // when a loaded part's clock was held back: [{part, cause (heat / power / held), at, secs, share, drop, watts, temp}], the longest first
    static V limits(const Rows& rows, const QString& kind) {
        V::List out; double secs = rows.empty() ? 0 : rows.back()[0]; struct { const char* part; int t, c, p; double hot; } P[] = {{"cpu", 1, 2, 3, HOT_C}, {"gpu", 5, 8, 9, HOT_G}};
        for (auto& P_ : P) {
            if (!cool::on(kind, P_.part)) continue; bool cpu = P_.t == 1;
            if (cpu && !rows.empty() && held(rows)) { double first = 0; for (auto& r : rows) if (r[12] < FULL) { first = r[0]; break; } double w = over(rows, P_.p, secs - 60), top = xs::mx(col(rows, P_.t)); out.push_back(V::map({{"part", P_.part}, {"cause", "held"}, {"at", cool::whole(first)}, {"secs", cool::whole(secs - first)}, {"drop", 0}, {"watts", cool::ok(w) ? V(cool::whole(w)) : V()}, {"temp", cool::ok(top) ? cool::whole(top) : 0}})); continue; }
            double at = cpu ? fullFrom(rows) : 0, ref = over(rows, P_.c, at + 5, at + 25); if (std::isnan(ref) || !ref) continue; struct E { const char* cause; double at, secs = 0; Nums clk, w, t; }; std::vector<E> seen;
            for (size_t i = 0; i < rows.size(); ++i) {
                auto& a = rows[i]; if (a[0] < at + 10 || std::isnan(a[P_.c]) || !a[P_.c] || std::isnan(a[P_.t]) || a[P_.c] > ref * (1 - HELD)) continue; const char* cause = a[P_.t] >= P_.hot || (!cpu && a[7] == 1) ? "heat" : "power";
                auto e = std::find_if(seen.begin(), seen.end(), [&](E& x) { return x.cause[0] == cause[0]; }); if (e == seen.end()) { seen.push_back({cause, a[0]}); e = seen.end() - 1; } e->secs += std::min(5.0, i + 1 < rows.size() ? rows[i + 1][0] - a[0] : 1.0); e->clk.push_back(a[P_.c]); e->w.push_back(a[P_.p]); e->t.push_back(a[P_.t]);
            }
            double sp = cpu ? NAN : spread(col(rows, P_.p, secs - 60)); bool shaky = cool::ok(sp) && sp > UNEVEN_G;
            for (auto& e : seen) { if (e.secs < 10 || e.secs < secs * .05 || (e.cause[0] == 'p' && shaky)) continue; double w = xs::avg(e.w); out.push_back(V::map({{"part", P_.part}, {"cause", e.cause}, {"at", cool::whole(e.at)}, {"secs", cool::whole(e.secs)}, {"drop", cool::whole((1 - xs::avg(e.clk) / ref) * 100)}, {"watts", cool::ok(w) ? V(cool::whole(w)) : V()}, {"temp", cool::whole(xs::mx(e.t))}})); }
        }
        std::stable_sort(out.begin(), out.end(), [](const V& a, const V& b) { return a["secs"].num() > b["secs"].num(); }); return V::list(std::move(out));
    }
    static V uneven(const V::List& tests) {
        for (auto& x : tests) if (cool::num(x["chart"]["parts"]["gpu"], "spread") > UNEVEN_G) return V::list({two("The graphics card's power use went up and down in at least one of them, so this comparison is less exact.", "مصرف برق کارت گرافیک دست‌کم در یکی از آن‌ها بالا و پایین شد؛ پس این مقایسه کمتر دقیق است.")}); return V::list();
    }
    static QString mmss(double s) { int n = (int)std::floor(s); return QString("%1:%2").arg(n / 60).arg(n % 60, 2, 10, QChar('0')); }
    static QStringList part(const QString& p) { return p == "cpu" ? QStringList{"The processor", "پردازنده"} : QStringList{"The graphics card", "کارت گرافیک"}; }
    static V limitText(const V& x) {
        auto p = part(x["part"].s()); QString en = p[0], fa = p[1]; int w = (int)x["watts"].num(0); QString W = QString::number(w);
        if (x["cause"].is("held")) return two(put("%s would go over 90 °C at full work. So the test gave it only as much work as the cooling can carry%s.", {en, w ? ": about " + W + " W" : ""}), put("%s با کار کامل از 90 درجه بالاتر می‌رود. پس آزمون فقط همان‌قدر کار داد که خنک‌کننده جواب می‌دهد%s.", {fa, w ? ": حدود " + W + " W" : ""}));
        QString t = mmss(x["at"].num()), d = QString::number(x["drop"].whole()), h = QString::number(x["temp"].whole());
        if (x["cause"].is("heat")) return two(put("%s got hot and slowed itself down: %d%% slower from minute %s on. It reached %d °C.", {en, d, t, h}), put("%s از گرما کند شد: از دقیقه‌ی %s به بعد %d%% کندتر. دمایش به %d درجه رسید.", {fa, t, d, h}));
        return two(put("%s got %d%% slower from minute %s on, but not because of heat. It may not use more power than this%s.", {en, d, t, w ? " (about " + W + " W)" : ""}), put("%s از دقیقه‌ی %s به بعد %d%% کندتر شد، ولی نه از گرما. بیشتر از این اجازه‌ی مصرف برق ندارد%s.", {fa, t, d, w ? " (حدود " + W + " W)" : ""}));
    }

    // ---- like with like
    static bool sameLoad(const V& a, const V& b) { auto g = [](const V& x) { double v = cool::num(x, "gload"); return std::isnan(v) || !v ? 1.0 : v; }; return kind0(a) == "cpu" || kind0(b) == "cpu" || g(a) == g(b); } static QString kind0(const V& x) { return cool::kindOf(x); }
    static bool changed(const V& x) { for (auto& m : x["marks"].items()) { V e = m["effect"]; if ((e["tone"].is("good") || e["tone"].is("warn")) && (!m["auto"] || e["fan"].num(0) < 10)) return true; } return false; }      // (CoolingMarks.changed)
    static V differs(const V& a, const V& b) {
        V out = V::list(); QString ka = a.has("kind") ? a["kind"].s() : "cpu", kb = b.has("kind") ? b["kind"].s() : "cpu";
        if (ka != kb) { if (ka == "both" || kb == "both") { bool g = (ka == "both" ? kb : ka) == "gpu"; cool::say(out, put("One test ran only the %s, the other ran the processor and the graphics card together. Both together make more heat, so this result may not be right.", {g ? "graphics card" : "processor"}), put("یک آزمون فقط %s را سنجید و دیگری پردازنده و کارت گرافیک را با هم. هر دو با هم گرمای بیشتری می‌سازند؛ پس ممکن است این نتیجه درست نباشد.", {g ? "کارت گرافیک" : "پردازنده"})); }
            else cool::say(out, "One test ran the processor, the other the graphics card. They cannot be compared.", "یک آزمون پردازنده را سنجید و دیگری کارت گرافیک را. این دو قابل مقایسه نیستند."); }
        if (!sameLoad(a, b)) cool::say(out, "The graphics card test has become more even since the older one, and the card works harder in it. So a higher temperature is normal.", "آزمون کارت گرافیک از آن زمان یکنواخت‌تر شده و کارت در آن بیشتر کار می‌کند؛ پس دمای بالاتر طبیعی است.");
        if (bool(a["endless"]) != bool(b["endless"]) || bool(a["smart"]) != bool(b["smart"])) cool::say(out, "They ended in different ways (by themselves, after five minutes, or by hand).", "یک جور تمام نشدند (خودکار، بعد از 5 دقیقه، یا با دست).");
        if (changed(a) || changed(b)) cool::say(out, "The cooling was changed in the middle of one of them (see its marks).", "وسط یکی از آن‌ها چیزی در خنک‌کنندگی عوض شد (علامت‌هایش را ببین).");
        V ca = a["cond"], cb = b["cond"]; if (!ca || !cb) { if (ca || cb || !(a["smart"] || b["smart"])) cool::say(out, "An older test did not save if the charger was in or what else was open.", "در آزمون قدیمی‌تر ذخیره نشده که شارژر وصل بود یا برنامه‌ی دیگری باز بود."); return out; }
        if (!ca["ac"].none() && !cb["ac"].none() && !(ca["ac"] == cb["ac"])) cool::say(out, "One ran with the charger, the other on the battery.", "یکی با شارژر بود و دیگری با باتری.");
        if (!(ca["plan"] == cb["plan"] && ca["slider"] == cb["slider"])) {
            static const QHash<QString, QString> FA{{"Balanced", "متعادل"}, {"High performance", "پرقدرت"}, {"Power saver", "کم‌مصرف"}, {"Silent", "بی‌صدا"}, {"Turbo", "توربو"}, {"Performance", "عادی"}};
            auto n = [&](const V& c, bool fa) { QString p = c["plan"].s(), s = c["slider"].s(); if (p.isEmpty()) p = fa ? "نامشخص" : "Unknown"; if (fa) p = FA.value(p, p); return p + (s == "best" ? (fa ? " · بیشترین قدرت" : " · best performance") : s == "saver" ? (fa ? " · کم‌مصرف" : " · power saver") : ""); };
            cool::say(out, "Different power modes: " + n(ca, 0) + " and " + n(cb, 0) + ".", "حالت برق فرق داشت: " + n(ca, 1) + " و " + n(cb, 1) + ".");
        }
        if (bool(ca["apps"]) != bool(cb["apps"])) cool::say(out, "Other programs were busy during one of them.", "موقع یکی از آن‌ها برنامه‌های دیگری هم مشغول بودند."); return out;
    }
    static bool similar(const V& a, const V& b) { return a["cond"] && b["cond"] && !differs(a, b); }
    struct Main { double t, idle; const char* part; };
    static Main main(const V& r) { V i = cool::idleOf(r); Main c{cool::num(r, "cpu_end"), cool::num(i, "c"), "cpu"}, g{cool::num(r, "gpu_end"), cool::num(i, "g"), "gpu"}; return r["kind"].is("gpu") || (r["kind"].is("both") && std::isnan(c.t)) ? g : c; }

    // ---- the score: against this PC's first test under the same conditions (it is 100)
    static V relative(const V& r, const V& base) {
        QString kind = kind0(r); if (!base || base["when"] == r["when"]) return V::map({{"score", 100}, {"first", true}, {"kind", kind}, {"base_when", r["when"]}, {"parts", V::list()}});
        auto clamp = [](double v, double m) { return cool::whole(std::max(-m, std::min(m, v))); }; V parts = V::list(); QString rk = r["kind"].s(); int sum = 0; auto add = [&](const char* k, int points, const QString& en, const QString& fa) { sum += points; parts.push(V::map({{"k", k}, {"points", points}, {"text", two(en, fa)}})); };
        double dt = NAN; int shown = 0; for (auto [k, n] : {std::pair("cpu_end", "cpu"), std::pair("gpu_end", "gpu")}) { double x = cool::num(r, k), y = cool::num(base, k); if (cool::on(rk, n) && cool::ok(x) && cool::ok(y) && (std::isnan(dt) || std::pair(x - y, gap(y, x)) > std::pair(dt, shown))) { dt = x - y; shown = gap(y, x); } }
        if (cool::ok(dt)) { int n = std::fabs(dt) <= SAME_TEMP ? 0 : std::abs(shown); QString N = QString::number(n); add("temp", n ? clamp(-2 * dt, 40) : 0, n ? N + "° " + (dt > 0 ? "hotter" : "cooler") + " when fully busy" : "About as warm when fully busy", n ? N + " درجه " + (dt > 0 ? "داغ‌تر" : "خنک‌تر") + " موقع کار سنگین" : "موقع کار سنگین تقریباً همان دما"); }
        bool h = r["held"] || base["held"]; Nums keep; for (auto [k, n] : {std::pair("clk_end", "cpu"), std::pair("pow_avg", "cpu"), std::pair("gclk_end", "gpu"), std::pair("gpow_avg", "gpu")}) if (cool::on(rk, n) && cool::given(r, k) && cool::given(base, k) && !(!strcmp(k, "clk_end") && h)) keep.push_back((cool::num(r, k) / cool::num(base, k) - 1) * 100);
        if (h && cool::given(r, "pow_avg") && cool::given(base, "pow_avg")) keep = {(cool::num(r, "pow_avg") / cool::num(base, "pow_avg") - 1) * 100};
        if (!keep.empty()) {
            double d = xs::avg(keep); int n = std::fabs(d) < SAME_PCT ? 0 : std::abs(cool::whole(d)); QString N = QString::number(n); bool up = d > 0;
            if (n && h) add("keep", clamp(d, 25), N + "% " + (up ? "more" : "less") + " power at the same temperature", N + "% برق " + (up ? "بیشتر" : "کمتر") + " در همان دما");
            else add("keep", n ? clamp(d, 25) : 0, n ? N + "% " + (up ? "more" : "less") + " clock and power kept" : "About the same clock and power kept", n ? N + "% کلاک و مصرف برق " + (up ? "بیشتر" : "کمتر") : "تقریباً همان کلاک و مصرف برق");
        }
        V fa = r["fan"], fb = base["fan"]; if (fa["state"].is("ok") && fb["state"].is("ok") && cool::given(fa, "end") && cool::given(fb, "end")) {
            double d = (fa["end"].num() / fb["end"].num() - 1) * 100, t = cool::ok(dt) ? dt : 0; int n = std::abs(cool::whole(d)), pts = d < -8 && t >= 2 ? clamp(d / 2, 15) : d > 8 && t > -2 ? clamp(-d / 4, 15) : 0; QString N = QString::number(n);
            add("fan", pts, n ? "Fans " + N + "% " + (d > 0 ? "faster" : "slower") : "Fans as fast", n ? "فن‌ها " + N + "% " + (d > 0 ? "تندتر" : "کندتر") : "سرعت فن همان است"); }
        V ra = r["recovery"]["pct"], rb = base["recovery"]["pct"]; if (!ra.none() && !rb.none()) add("cool", clamp((ra.num() - rb.num()) / 2, 20), put("Cooled down by %d%% in 2 minutes (before: %d%%)", {dd(ra.num()), dd(rb.num())}), put("در 2 دقیقه %d%% خنک شد (قبلاً %d%%)", {dd(ra.num()), dd(rb.num())}));
        return V::map({{"score", std::max(0, 100 + sum)}, {"first", false}, {"kind", kind}, {"start", start(r, base)}, {"base_when", base["when"]}, {"parts", parts}});
    }
    // a score against the baseline in plain words: {tone, text, short, n}
    static V standing(const V& rel) {
        if (!rel) return {}; auto out = [](const char* tone, int n, const QString& en, const QString& fa, const char* se, const char* sf) { return V::map({{"tone", tone}, {"n", n}, {"text", two(en, fa)}, {"short", two(se, sf)}}); };
        if (rel["changed"]) return V::map({{"tone", "base"}, {"n", 0}, {"changed", true}, {"text", two("Something was changed during this test", "وسط این آزمون چیزی عوض شد")}, {"short", two("Changed on the way", "تغییر وسط آزمون")}});
        QString k = rel["kind"].s(), en = k == "cpu" ? "processor test" : k == "gpu" ? "graphics card test" : k == "both" ? "test of both parts" : "test", fa = k == "cpu" ? " پردازنده" : k == "gpu" ? " کارت گرافیک" : k == "both" ? " «هر دو»" : "ت";
        if (rel["first"] && rel["renewed"]) return out("base", 0, "This test is more accurate now. Later ones compare to it", "این آزمون دقیق‌تر شده؛ بعدی‌ها با همین مقایسه می‌شوند", "New start", "شروع تازه");
        if (rel["first"]) return out("base", 0, "Your first " + en + ". Later ones are compared with it", "اولین آزمون" + fa + "؛ بعدی‌ها با این مقایسه می‌شوند", "First test", "اولین آزمون");
        int d = (int)rel["score"].num() - 100; bool main = false, any = false; for (auto& p : rel["parts"].items()) if (p["k"].is("temp") || p["k"].is("keep")) { main = true; any = any || p["points"]; }
        if (std::abs(d) < SAME_PCT || (main && !any)) return out("same", 0, "Same as your first " + en, "مثل اولین آزمون" + fa, "Same", "یکسان"); int n = std::abs(d);
        if (rel["start"].isNum() && rel["start"].num() == (d < 0 ? 1 : -1)) return d < 0 ? out("same", 0, "Not a fair comparison: the PC started warmer", "مقایسه‌ی منصفانه‌ای نیست: کامپیوتر از اول گرم‌تر بود", "Started warmer", "شروع گرم‌تر") : out("same", 0, "Not a fair comparison: the PC started cooler", "مقایسه‌ی منصفانه‌ای نیست: کامپیوتر از اول خنک‌تر بود", "Started cooler", "شروع خنک‌تر");
        return d > 0 ? out("good", n, "Better than your first " + en, "بهتر از اولین آزمون" + fa, "Better", "بهتر") : out("warn", n, "Worse than your first " + en, "بدتر از اولین آزمون" + fa, "Worse", "بدتر");
    }
    // does the temperature before the test explain the difference? 1: it started warmer and got hotter, -1: cooler and stayed cooler
    static int start(const V& r, const V& base) {
        for (auto [k, i, g] : {std::tuple("gpu_end", "g", true), std::tuple("cpu_end", "c", false)}) { if ((g && kind0(r) == "cpu") || (!g && r["kind"].is("gpu"))) continue; double a = cool::num(cool::idleOf(r), i), b = cool::num(cool::idleOf(base), i), x = cool::num(r, k), y = cool::num(base, k); if (std::isnan(a + b + x + y)) continue; double d = x - y, w = a - b; if (std::fabs(w) >= 3 && d * w > 0 && std::fabs(w) >= .6 * std::fabs(d)) return w > 0 ? 1 : -1; } return 0;
    }
    // two tests in one plain sentence, b (the newer one) against a
    static V verdict(const V& a, const V& b, bool fair = true) {
        double t = NAN, k = 0; int shown = 0; for (const char* q : {"cpu_end", "gpu_end"}) { double x = cool::num(a, q), y = cool::num(b, q); if (cool::ok(x) && cool::ok(y) && (std::isnan(t) || std::fabs(y - x) > std::fabs(t))) { t = y - x; shown = gap(x, y); } } if (std::isnan(t)) return {};
        bool h = a["held"] || b["held"]; Nums keep; for (const char* q : {h ? "pow_avg" : "clk_end", "gclk_end"}) if (cool::given(a, q) && cool::given(b, q)) keep.push_back((cool::num(b, q) / cool::num(a, q) - 1) * 100); if (!keep.empty()) k = xs::avg(keep);
        bool warm = t > SAME_TEMP, cold = t < -SAME_TEMP, fast = k >= SAME_PCT, slow = k <= -SAME_PCT; QString n = QString::number(std::abs(shown)), m = QString::number(std::abs(cool::whole(k))), hc = warm ? "hotter" : "cooler", hf = warm ? "داغ‌تر" : "خنک‌تر"; h = h && !a["kind"].is("gpu"); auto out = [](const char* tone, const QString& en, const QString& fa) { return V::map({{"tone", tone}, {"text", two(en, fa)}}); };
        if (!fair) { bool flat = !warm && !cold; return out("same", "The newer test was " + (flat ? QString("about as warm") : n + "° " + hc) + ", but the two tests were not done the same way. So it says little about the cooling.", "آزمون تازه‌تر " + (flat ? QString("تقریباً به همان گرمی") : n + " درجه " + hf) + " بود، ولی این دو آزمون در شرایط یکسان نبودند. پس چیز زیادی درباره‌ی خنک‌کننده نمی‌گوید."); }
        int st = start(b, a); if (st && (warm || cold) && (st > 0) == warm) return out("same", "The newer test was " + n + "° " + hc + ", but the PC was already " + (warm ? "warmer" : "cooler") + " at the start. So it says little about the cooling.", "آزمون تازه‌تر " + n + " درجه " + hf + " بود، ولی کامپیوتر از اول هم " + (warm ? "گرم‌تر" : "خنک‌تر") + " بود. پس چیز زیادی درباره‌ی خنک‌کننده نمی‌گوید.");
        if (h && (fast || slow) && !(fast ? warm : cold)) return out(fast ? "good" : "warn", QString("The cooling got ") + (fast ? "better" : "weaker") + ": the newer test carried " + m + "% " + (fast ? "more" : "less") + " power at " + (cold ? "a lower" : warm ? "a higher" : "the same") + " temperature.", QString("خنک‌کننده ") + (fast ? "بهتر" : "ضعیف‌تر") + " شده: آزمون تازه‌تر در " + (cold ? "دمای پایین‌تر" : warm ? "دمای بالاتر" : "همان دما") + " " + m + "% برق " + (fast ? "بیشتر" : "کمتر") + " را جواب داد.");
        if (warm && fast) return out("same", n + "° hotter, but also " + m + "% faster. More work makes more heat, so this is normal.", n + " درجه داغ‌تر، ولی " + m + "% هم سریع‌تر. کار بیشتر گرمای بیشتری می‌سازد؛ پس عادی است."); if (cold && slow) return out("same", n + "° cooler, but also " + m + "% slower. Less work makes less heat, so this is normal.", n + " درجه خنک‌تر، ولی " + m + "% هم کندتر. کار کمتر گرمای کمتری می‌سازد؛ پس عادی است.");
        auto both = [](bool p, const QString& a, bool q, const QString& b, const char* j) { return p && q ? a + j + b : p ? a : b; };
        if (warm || slow) return out("warn", "The cooling got weaker: the newer test was " + both(warm, n + "° hotter", slow, m + "% slower", " and ") + ".", "خنک‌کننده ضعیف‌تر شده: آزمون تازه‌تر " + both(warm, n + " درجه داغ‌تر", slow, m + "% کندتر", " و ") + " بود.");
        if (cold || fast) return out("good", "The cooling got better: the newer test was " + both(cold, n + "° cooler", fast, m + "% faster", " and ") + ".", "خنک‌کننده بهتر شده: آزمون تازه‌تر " + both(cold, n + " درجه خنک‌تر", fast, m + "% سریع‌تر", " و ") + " بود.");
        return out("same", "About the same. Such a small difference is normal between two tests.", "تقریباً یکسان. این تفاوت کم بین دو آزمون عادی است.");
    }
    static QStringList ago(double secs) { double d = secs / 86400; static const struct { int n; const char *en, *fa; } W[] = {{365, "year", "سال"}, {30, "month", "ماه"}, {7, "week", "هفته"}, {1, "day", "روز"}}; for (auto& w : W) if (d >= w.n) { int v = (int)std::floor(d / w.n); return {QString("%1 %2%3 ago").arg(v).arg(w.en, v == 1 ? "" : "s"), QString("%1 %2 پیش").arg(v).arg(w.fa)}; } return {"earlier today", "کمی پیش"}; }
    static V differsMany(const V::List& tests) {
        std::vector<std::pair<V, QStringList>> w; for (size_t i = 1; i < tests.size(); ++i) for (auto& t : differs(tests[0], tests[i]).items()) { auto p = std::find_if(w.begin(), w.end(), [&](auto& x) { return x.first[0] == t[0]; }); if (p == w.end()) { w.push_back({t, {}}); p = w.end() - 1; } p->first = t; p->second << "{" + QString::number(i) + "}"; }
        V out = V::list(); for (auto& [t, who] : w) if (who.size() == (qsizetype)tests.size() - 1) out.push(t); else cool::say(out, who.join(", ") + ": " + t[0].s(), who.join("، ") + ": " + t[1].s()); return out;
    }
    // three or four tests of one kind: which one cooled best
    static V best(const V::List& tests, bool fair = true) {
        QString kind = kind0(tests[0]); bool h = false; for (auto& x : tests) h = h || x["held"]; h = h && kind == "cpu"; std::vector<const char*> keys = kind == "gpu" ? std::vector{"gpu_end"} : kind == "cpu" ? std::vector{"cpu_end"} : std::vector{"cpu_end", "gpu_end"}, pk = kind == "gpu" ? std::vector{"gpow_avg"} : kind == "cpu" ? std::vector{"pow_avg"} : std::vector{"pow_avg", "gpow_avg"};
        Nums temps, pows; for (auto& x : tests) { double s = 0, p = 0; for (auto k : keys) s += cool::num(x, k); if (std::isnan(s)) return {}; for (auto k : pk) p += cool::given(x, k) ? cool::num(x, k) : 0; temps.push_back(s / keys.size()); pows.push_back(p); }
        auto lo = std::min_element(temps.begin(), temps.end()), hi = std::max_element(temps.begin(), temps.end()); size_t i = lo - temps.begin(), j = hi - temps.begin(); QString en, fa, N = QString::number(tests.size()); auto br = [](size_t k) { return "{" + QString::number(k) + "}"; };
        auto out = [](const char* tone, const V& best, const QString& en, const QString& fa) { return V::map({{"tone", tone}, {"best", best}, {"text", two(en, fa)}}); };
        if (*hi - *lo > SAME_TEMP) {
            QString d = QString::number(gap(*lo, *hi)); en = br(i) + " was the coolest: " + d + "° less than " + br(j) + (keys.size() > 1 ? " on average of both parts" : ""); fa = br(i) + " از همه خنک‌تر بود: " + d + " درجه کمتر از " + br(j) + (keys.size() > 1 ? " به‌طور میانگین برای هر دو قطعه" : "");
            if (fair && std::all_of(pows.begin(), pows.end(), [](double p) { return p != 0; }) && pows[i] < pows[j] * (1 - SAME_PCT / 100)) return out("same", {}, en + ". But it also used less power, so it had less heat to carry away.", fa + ". ولی برق کمتری هم مصرف کرد؛ پس گرمای کمتری برای بیرون بردن داشت.");
        } else if (h && std::all_of(tests.begin(), tests.end(), [](const V& x) { return cool::given(x, "pow_avg"); })) {
            auto a = std::max_element(pows.begin(), pows.end()), b = std::min_element(pows.begin(), pows.end()); i = a - pows.begin(); j = b - pows.begin(); int more = cool::whole((*a / *b - 1) * 100); QString M = QString::number(more);
            if (more >= SAME_PCT) { en = br(i) + " cooled best: " + M + "% more power than " + br(j) + " at the same temperature"; fa = br(i) + " از همه بهتر خنک شد: " + M + "% برق بیشتر از " + br(j) + " در همان دما"; }
        }
        if (en.isEmpty()) return out("same", {}, "All " + N + " tests came out about the same.", "نتیجه‌ی هر " + N + " آزمون تقریباً یکسان است."); if (!fair) return out("same", {}, en + ". But the tests were not done the same way, so it says little about the cooling.", fa + ". ولی آزمون‌ها در شرایط یکسان نبودند؛ پس چیز زیادی درباره‌ی خنک‌کننده نمی‌گوید."); return out("good", (int)i, en + ".", fa + ".");
    }
    // one sentence against the last similar test, with the likely reason
    static V against(const V& r, const V& old) {
        if (!old || (r["reason"] && !r["score"])) return {}; Main m = main(r), m0 = main(old); double t = m.t, idle = m.idle, t0 = m0.t, idle0 = m0.idle; QString who;
        if (r["kind"].is("both") && old["kind"].is("both")) { std::vector<std::pair<double, QString>> b; for (const char* k : {"cpu", "gpu"}) { QByteArray e = QByteArray(k) + "_end"; double x = cool::num(r, e), y = cool::num(old, e); if (cool::ok(x) && cool::ok(y)) b.push_back({x - y, k}); } if (!b.empty()) { auto hi = *std::max_element(b.begin(), b.end()), lo = *std::min_element(b.begin(), b.end()); who = hi.first > SAME_TEMP ? hi.second : lo.second; QByteArray e = who.toUtf8() + "_end"; const char* i = who == "cpu" ? "c" : "g"; t = cool::num(r, e); t0 = cool::num(old, e); idle = cool::num(cool::idleOf(r), i); idle0 = cool::num(cool::idleOf(old), i); } }
        if (std::isnan(t) || std::isnan(t0)) return {}; QString we = who == "cpu" ? "The processor was " : who == "gpu" ? "The graphics card was " : "", wf = who == "cpu" ? "پردازنده " : who == "gpu" ? "کارت گرافیک " : "", was = who.isEmpty() ? "" : " بود"; int d = gap(t0, t); double age = r["when"].num(0) - old["when"].num(0); auto a = ago(age); QString en = a[0], fa = a[1]; auto out = [](const char* tone, const QString& en, const QString& fa) { return V::map({{"tone", tone}, {"text", two(en, fa)}}); };
        if (std::fabs(t - t0) <= SAME_TEMP) {
            QString part = who.isEmpty() ? QString(m.part) : who; bool h = part == "cpu" && (r["held"] || old["held"]); const char* q = h ? "pow_avg" : part == "cpu" ? "clk_end" : "gclk_end"; double k = cool::given(r, q) && cool::given(old, q) ? (cool::num(r, q) / cool::num(old, q) - 1) * 100 : 0;
            if (std::fabs(k) >= SAME_PCT) { QString n = QString::number(std::abs(cool::whole(k))); bool up = k > 0; return out(up ? "good" : "warn", "The same temperature as " + en + ", but with " + n + "% " + (h ? (up ? "more power" : "less power") : up ? "higher clock" : "lower clock") + ". So it cooled " + (up ? "better" : "less well") + ".", "همان دمای " + fa + "، ولی با " + (h ? "مصرف برق " : "کلاک ") + n + "% " + (up ? "بیشتر" : "کمتر") + ". یعنی " + (up ? "بهتر" : "کمتر") + " خنک کرد."); }
            return out("same", "About as cool as " + en + ", in the same mode.", "تقریباً به خنکیِ " + fa + "، در همان حالت.");
        }
        double warm = idle - idle0; QString D = QString::number(std::abs(d));
        if (d > 0) {
            const char* tone = "warn"; QString ye, yf; if (cool::ok(warm) && warm >= .6 * d) { tone = "same"; QString w = dd(py::round(warm)); ye = "But the PC was already " + w + "° warmer at the start, so a warmer room or earlier use explains it."; yf = "ولی کامپیوتر از اول هم " + w + " درجه گرم‌تر بود؛ پس دلیلش گرمای اتاق یا کار قبل از آزمون است."; }
            else if (age >= 30 * 86400.0) { ye = "The reason is probably dust in the fans and vents."; yf = "احتمالاً دلیلش گرد و خاک در فن‌ها و دریچه‌هاست."; } else { ye = "Check that nothing blocks the air vents, then test again."; yf = "ببین چیزی جلوی دریچه‌های هوا را نگرفته باشد و دوباره آزمون بگیر."; }
            return out(tone, we + D + "° hotter than " + en + ", in the same mode. " + ye, wf + D + " درجه داغ‌تر از " + fa + was + "، در همان حالت. " + yf);
        }
        QString ye, yf; if (cool::ok(warm) && -warm >= .6 * -d) { QString w = dd(py::round(-warm)); ye = " The PC also started " + w + "° cooler."; yf = " کامپیوتر از اول هم " + w + " درجه خنک‌تر بود."; } QString s = QString::number(-d); return out("good", we + s + "° cooler than " + en + ", in the same mode." + ye, wf + s + " درجه خنک‌تر از " + fa + was + "، در همان حالت." + yf);
    }
    // at most four lines; only what this test's own readings point to
    static V tips(const V& r) {
        V out = V::list(); if (r["verdict"].is("burst")) return out; bool heat = false, power = false; for (auto& x : r["limits"].items()) { heat = heat || x["cause"].is("heat"); power = power || x["cause"].is("power"); } heat = heat || r["throttled"]; V rec = r["recovery"]["pct"]; QString fan = r["fan"]["state"].s(), v = QString(r["verdict"].s()).replace("g_", ""); V ac = r["cond"]["ac"];
        if (ac.isBool() && !ac) cool::say(out, "It ran on the battery, and Windows keeps a laptop slower then. Plug in the charger for a real result.", "با باتری اجرا شد و ویندوز با باتری لپ‌تاپ را کندتر نگه می‌دارد. برای نتیجه‌ی واقعی شارژر را وصل کن.");
        if (heat) cool::say(out, "The heat could not get out fast enough. Clean the fans and air vents. Lifting the back of a laptop a little gives it more air.", "گرما به‌اندازه‌ی کافی سریع بیرون نرفت. فن‌ها و دریچه‌های هوا را تمیز کن. اگر پشت لپ‌تاپ را کمی بالا بدهی، هوای بیشتری می‌رسد.");
        else if (v == "hot" || v == "attention") cool::say(out, "It got hot, but it did not slow down yet. Open air vents and clean fans make it cooler.", "داغ شد، ولی هنوز کند نشد. دریچه‌ی باز و فن تمیز خنک‌ترش می‌کند.");
        else if (power && r["cond"]["plan"].s().toLower().contains("turbo")) cool::say(out, "The cooling is fine. The PC was already in Turbo mode and still did not use more power than this.", "خنک‌کننده خوب است. کامپیوتر همین حالا هم در حالت توربو بود و باز بیشتر از این برق مصرف نکرد.");
        else if (power) cool::say(out, "The cooling is fine. The maker lets it use only this much power. The maker's performance mode may allow more.", "خنک‌کننده خوب است. سازنده فقط همین‌قدر مصرف برق را اجازه داده است. شاید حالت پرقدرت خود سازنده بیشتر اجازه بدهد.");
        if (r["spot_gap"].num(0) > 20) { QString g = dd(py::round(r["spot_gap"].num())); cool::say(out, "The Hotspot of the graphics card is " + g + "° above the rest of it. Its thermal paste may be old. A service shop can check it.", "Hotspot کارت گرافیک " + g + " درجه از بقیه‌ی آن داغ‌تر است. شاید خمیر سیلیکونش کهنه شده باشد. تعمیرکار می‌تواند نگاهش کند."); }
        if (!rec.none() && rec.num() < 50) cool::say(out, "It cooled down slowly after the test. Air vents may be blocked or dusty.", "بعد از آزمون آهسته خنک شد. شاید دریچه‌ها بسته یا پر از گرد و خاک باشند.");
        if (fan == "zero") cool::say(out, "The fan speed showed 0 the whole time. This PC may not tell the real speed. Listen: do you hear the fans?", "سرعت فن‌ها تمام مدت 0 نشان داده شد. شاید این کامپیوتر سرعت واقعی را نمی‌گوید. گوش کن: صدای فن‌ها را می‌شنوی؟"); else if (fan == "unknown") cool::say(out, "This PC does not tell its fans' speed, so the result does not count them.", "این کامپیوتر سرعت فن‌هایش را نمی‌گوید؛ پس در نتیجه حساب نشده‌اند.");
        if (!heat && !out.size()) cool::say(out, "Nothing to do now. Test again in a few months in the same way to see if it changed.", "الان کاری لازم نیست. چند ماه دیگر به همین شکل دوباره آزمون بگیر تا ببینی فرق کرده یا نه."); V o = V::list(); for (size_t i = 0; i < out.size() && i < 4; ++i) o.push(out[i]); return o;
    }
};

// ---- marks on the chart: a moment something changed, and what it measurably did
struct CoolingMarks {
    typedef cool::Rows Rows; typedef CoolingSmart Sm; static constexpr int MOST = 12, MOST_AUTO = 3, NAME = 40; static constexpr double AFTER = 90, BEFORE = 40, SKIP = 20, LAST = 40, WAIT = 40, RISE = 4, BLOCK = 10, SPAN = 50, DROP = 3, MORE = 6, LESS = .97, OTHER = 4, FAN = 10;
    struct P { const char* part; int t, p, f; }; static const P* parts() { static const P p[2] = {{"cpu", 1, 3, 13}, {"gpu", 5, 9, 14}}; return p; }
    static QStringList names(bool laptop) { return laptop ? QStringList{"Cooling pad on", "Back of the laptop raised", "Fan mode changed", "Room made cooler"} : QStringList{"Side panel opened", "Fan mode changed", "Room made cooler"}; }
    static double avg(const Rows& rows, int i, double a, double b, int need = 8) { cool::Nums v; for (double x : Sm::col(rows, i, a, b)) if (cool::ok(x)) v.push_back(x); return (int)v.size() >= need ? xs::avg(v) : NAN; }
    static bool held(const Rows& rows, double a, double b) { double e = avg(rows, 12, a, b); return cool::ok(e) && e < Sm::FULL; }
    static bool nz(double x, double y) { return cool::ok(x) && cool::ok(y) && x && y; }
    static V effect(const Rows& rows, double at, double until, const QString& kind) {
        if (at < WAIT) return {}; Rows old; for (auto& r : rows) if (r[0] < at) old.push_back(r); double up = NAN; for (int k : {0, 1}) { auto& p = parts()[k]; if (!cool::on(kind, p.part)) continue; double x = Sm::slope(old, p.t, at, 30); if (cool::ok(x)) { x -= Sm::noise(old, p.t, at, 30); up = std::isnan(up) ? x : std::max(up, x); } } if (std::isnan(up) || up > RISE) return {};
        if (until - at < SKIP + LAST / 2) return V::map({{"wait", true}}); double a0 = std::max(at + SKIP, until - LAST), b0 = until + .01; V::List seen;
        for (int k : {0, 1}) {
            auto& p = parts()[k]; if (!cool::on(kind, p.part)) continue; double t0 = avg(rows, p.t, at - BEFORE, at), t1 = avg(rows, p.t, a0, b0); if (std::isnan(t0) || std::isnan(t1)) continue; double w0 = avg(rows, p.p, at - BEFORE, at), w1 = avg(rows, p.p, a0, b0); V fan; for (int f : {p.f, 6}) { double x = avg(rows, f, at - BEFORE, at), y = avg(rows, f, a0, b0); if (nz(x, y)) { fan = cool::whole((y / x - 1) * 100); break; } }
            seen.push_back(V::map({{"part", p.part}, {"dt", py::round(t1 - t0, 1)}, {"from", cool::whole(t0)}, {"to", cool::whole(t1)}, {"dw", nz(w0, w1) ? V(py::round((w1 / w0 - 1) * 100, 1)) : V()}, {"held", !k && held(rows, at - BEFORE, at)}, {"fan", fan}}));
        }
        if (seen.empty()) return {}; V e = seen[0]; if (seen.size() > 1) { V &a = seen[0], &b = seen[1]; e = b["dt"].num() > a["dt"].num() ? b : a; if (!(e["dt"].num() > Sm::SAME_TEMP)) e = b["dt"].num() < a["dt"].num() ? b : a; } e.set("tone", tone(e)); return e;
    }
    static QString tone(const V& e) {
        double dt = e["dt"].num(), dw = cool::num(e, "dw"), same = Sm::SAME_TEMP; bool none = std::isnan(dw), more = dw >= Sm::SAME_PCT, less = dw <= -Sm::SAME_PCT; if (dt < -same) return less || none ? "same" : "good"; if (dt > same) return more || none ? "same" : "warn"; if (e["held"] && std::fabs(none ? 0 : dw) >= MORE) return dw > 0 ? "good" : "warn"; return "same";
    }
    // the moment SPAN seconds before the last reading, if the PC cools clearly better since then; else NAN
    static double look(const Rows& rows, const QString& kind) {
        double now = rows.empty() ? 0 : rows.back()[0], at = now - SPAN; if (at - SPAN < WAIT) return NAN; const int N = int(SPAN / BLOCK); auto blocks = [&](int i, double a) { cool::Nums v; for (int k = 0; k < N; ++k) v.push_back(avg(rows, i, a + k * BLOCK, a + (k + 1) * BLOCK, 5)); return v; }; auto whole = [](const cool::Nums& v) { for (double x : v) if (std::isnan(x)) return false; return true; }; auto mean = [](const cool::Nums& v, int a = 0, int b = 0) { return xs::avg(cool::Nums(v.begin() + a, b ? v.begin() + b : v.end())); }; auto mx = [](const cool::Nums& v) { return *std::max_element(v.begin(), v.end()); }; auto mn = [](const cool::Nums& v) { return *std::min_element(v.begin(), v.end()); }; bool good = false;
        for (int k : {0, 1}) {
            auto& p = parts()[k]; auto w0 = blocks(p.p, at - SPAN), w1 = blocks(p.p, at + .01); bool w = whole(w0) && whole(w1); if (!cool::on(kind, p.part)) { if (w && mean(w1) < mean(w0) - OTHER) return NAN; continue; } auto t0 = blocks(p.t, at - SPAN), t1 = blocks(p.t, at + .01);
            if (!w || !whole(t0) || !whole(t1) || mean(w1) < mean(w0) * LESS) return NAN; if (mean(t1) > mean(t0) + Sm::SAME_TEMP || mean(t0, 0, 2) - mean(t0, N - 2) > 1.5) return NAN;
            if ((mx(t1) < mn(t0) && mean(t0) - mean(t1) >= DROP) || (!k && held(rows, at - SPAN, at) && mn(w1) > mx(w0) && mean(w1) >= mean(w0) * (1 + MORE / 100) && mean(w0, N - 2) <= mean(w0, 0, 2) * 1.02)) good = true;
        }
        return good ? py::round(at, 1) : NAN;
    }
    static void sort(V& marks) { V::List l = marks.items(); std::stable_sort(l.begin(), l.end(), [](const V& a, const V& b) { return a["at"].num() < b["at"].num(); }); marks = V::list(std::move(l)); }
    static void addAuto(V& marks, const Rows& rows, const QString& kind) {
        int n = 0; for (auto& m : marks.items()) n += bool(m["auto"]); if (n >= MOST_AUTO) return; double at = look(rows, kind); if (std::isnan(at)) return; for (auto& m : marks.items()) { double a = m["at"].num(); if (m["auto"] ? std::fabs(at - a) < 120 : a - 45 <= at && at <= a + 120) return; } marks.push(V::map({{"at", at}, {"auto", true}, {"name", ""}})); sort(marks);
    }
    static V done(V marks, const Rows& rows, const QString& kind) {
        V out = V::list(); double end = rows.empty() ? 0 : rows.back()[0]; sort(marks); auto& l = marks.items();
        for (size_t i = 0; i < l.size(); ++i) { V m = l[i]; double at = m["at"].num(); if (at > end) { out.push(m.set("effect", V::map({{"rest", true}}))); continue; } double nxt = end; for (size_t j = i + 1; j < l.size(); ++j) if (l[j]["at"].num() > at + 5) { nxt = l[j]["at"].num(); break; } V e = effect(rows, at, std::min(nxt, end), kind); if (m["auto"] && !e["tone"].is("good")) continue; out.push(m.set("effect", e)); } return out;
    }
    // a mark put on a saved test: its kept chart joined by straight lines, one a second
    static V later(const V& x, const Rows& rows, double at, const QString& name, const V& marks) {
        V m = V::map({{"at", at}, {"auto", false}, {"name", name}}); Rows full; for (size_t j = 0; j + 1 < rows.size(); ++j) { auto &a = rows[j], &b = rows[j + 1]; int n = std::max(1, cool::whole(b[0] - a[0])); for (int k = 0; k < n; ++k) { Row0 r = a; if (k) for (int i = 0; i < cool::COLS; ++i) if (cool::ok(a[i]) && cool::ok(b[i])) r[i] = a[i] + (b[i] - a[i]) * k / n; full.push_back(r); } } if (!rows.empty()) full.push_back(rows.back());
        if (x["held"]) for (auto& r : full) r[12] = std::min(r[12], Sm::FULL - .1); double end = full.empty() ? 0 : full.back()[0]; if (at > end) return m.set("effect", V::map({{"rest", true}})); for (auto& y : marks.items()) if (y["at"].num() > at + 5) end = std::min(end, y["at"].num()); return m.set("effect", effect(full, at, end, cool::kindOf(x)));
    }
    typedef cool::Row Row0;
    static V text(const V& m, bool live = false) {
        V e = m["effect"]; if (e.none()) return two("The PC was still warming up then, so its effect cannot be measured.", "کامپیوتر آن موقع هنوز داشت گرم می‌شد؛ پس اثرش را نمی‌شود اندازه گرفت."); if (e["rest"]) return two("The work was over then and the PC was cooling down, so there is nothing to measure.", "آن موقع کار تمام شده بود و کامپیوتر داشت خنک می‌شد؛ پس اثری برای اندازه گرفتن نیست.");
        if (e["wait"]) return live ? two("Lmonitor is measuring what it does ...", "دارد اثرش را اندازه می‌گیرد …") : two("The test ended too soon after it to measure its effect.", "آزمون خیلی زود بعد از آن تمام شد و اثرش اندازه گرفته نشد.");
        double dt = e["dt"].num(), dw = cool::num(e, "dw"); QString n = QString::number(std::abs(e["to"].whole() - e["from"].whole())), en, fa; int wi = std::abs(cool::whole(cool::ok(dw) ? dw : 0)); QString w = QString::number(wi); bool more = dw > 0;
        if (std::fabs(dt) > Sm::SAME_TEMP) { en = n + "° " + (dt > 0 ? "hotter" : "cooler") + " than before"; fa = n + " درجه " + (dt > 0 ? "داغ‌تر" : "خنک‌تر") + " از قبلش"; if (e["tone"].is("same") && cool::ok(dw)) { en += ", but with " + w + "% " + (more ? "more" : "less") + " power"; fa += "، ولی با " + w + "% برق " + (more ? "بیشتر" : "کمتر"); } else if (e["tone"].is("good") && wi >= Sm::SAME_PCT) { en += ", even with " + w + "% more power"; fa += "، آن هم با " + w + "% برق بیشتر"; } }
        else if (!e["tone"].is("same")) { en = "Same temperature, but it can use " + w + "% " + (more ? "more" : "less") + " power: it cools " + (more ? "better" : "less well"); fa = "همان دما، ولی با " + w + "% برق " + (more ? "بیشتر" : "کمتر") + ": یعنی " + (more ? "بهتر" : "کمتر") + " خنک می‌کند"; }
        else { en = QString("No clear difference") + (live ? " so far" : ""); fa = live ? "فعلاً تفاوت روشنی نکرده" : "تفاوت روشنی نکرد"; }
        if (e["fan"].num(0) >= FAN) { QString f = QString::number(e["fan"].whole()); en += ". The fans also got " + f + "% faster"; fa += ". فن‌ها هم " + f + "% تندتر شدند"; } return two(en + ".", fa + ".");
    }
    static V view(const V& marks, bool live = false) {
        V out = V::list(); for (auto m : marks.items()) { QString nm = m["name"].s(), t = m["effect"]["tone"].s(); V title = m["auto"] && nm.isEmpty() ? two("It cools better from here", "از اینجا بهتر خنک می‌شود") : nm.isEmpty() ? two("Your mark", "علامت تو") : V(); V x = text(m, live); out.push(m.set("id", m["at"]).set("own", nm).set("tone", t.isEmpty() ? "none" : t).set("text", x).set("title", title)); } return out;
    }
};

// ---- the numbers and the one sentence around the chart
struct CoolingView {
    typedef cool::Rows Rows; typedef CoolingSmart Sm; typedef cool::Nums Nums; static constexpr double HOT = 90, EARLY = 20, SETTLE = 10, FALL = 5, PEAK = 1.15, UNEVEN = .12, FASTER = 1.1;
    static Rows rowsOf(const V& line) {
        Rows out; auto& t = line["t"].items(); static const struct { const char* k; int i; } K[] = {{"c", 1}, {"g", 5}, {"clk", 2}, {"pow", 3}, {"gclk", 8}, {"gpow", 9}, {"fan", 6}, {"cfan", 13}, {"gfan", 14}}; double load = line["load"].num(0);
        for (size_t i = 0; i < t.size(); ++i) { if (!(t[i].num() <= load)) continue; cool::Row r; for (double& v : r.v) v = NAN; r[0] = t[i].num(); r[12] = 1; for (auto& k : K) { V l = line[k.k]; if (i < l.size() && l[i].isNum()) r[k.i] = l[i].num(); } out.push_back(r); } return out;
    }
    static V facts(const Rows& rows, const QString& kind, double steady = NAN, bool done = false, const V& limits = {}) {
        double secs = rows.empty() ? 0 : rows.back()[0], since = done ? std::max(secs - 60, SETTLE) : steady; V o = V::map({{"secs", secs}, {"done", done}, {"held", kind != "gpu" && secs >= 40 && Sm::held(rows)}}), parts = V::map(), fans = V::map(); Rows usual; if (cool::ok(since)) for (auto& r : rows) if (r[0] >= since) usual.push_back(r); struct { const char* n; int t, c, p; } P[] = {{"cpu", 1, 2, 3}, {"gpu", 5, 8, 9}};
        for (auto& p : P) {
            if (!cool::on(kind, p.n)) continue; double mx = NAN, mxAt = NAN, top = NAN, topAt = NAN, st = NAN, hotAt = NAN, low = NAN; for (auto& r : rows) { if (cool::ok(r[p.t])) { if (std::isnan(st)) st = r[p.t]; if (std::isnan(hotAt) && r[p.t] >= HOT) hotAt = r[0]; if (!(r[p.t] <= mx)) { mx = r[p.t]; mxAt = r[0]; } } if (cool::ok(r[p.p]) && !(r[p.p] <= top)) { top = r[p.p]; topAt = r[0]; } if (cool::ok(r[p.c]) && r[p.c] && r[0] >= SETTLE && !(r[p.c] >= low)) low = r[p.c]; }
            double at = p.t == 1 ? Sm::fullFrom(rows) : 0, first = Sm::over(rows, p.c, at + 5, at + 35), clk = Sm::over(usual, p.c); Nums w = Sm::col(usual, p.p); double pw = xs::avg(w);
            parts.set(p.n, V::map({{"start", V::opt(st)}, {"max", V::opt(mx)}, {"max_at", V::opt(mxAt)}, {"avg", V::opt(Sm::over(usual, p.t))}, {"hot_at", V::opt(hotAt)}, {"limit", limits[p.n]}, {"clk0", V::opt(first)}, {"clk", V::opt(clk)}, {"clk_min", V::opt(low)}, {"drop", CoolingMarks::nz(first, clk) ? V(std::max(0.0, (first - clk) / first * 100)) : V()}, {"pow_max", V::opt(top)}, {"pow_at", V::opt(topAt)}, {"pow", V::opt(pw)}, {"spread", V::opt(Sm::spread(w))}}));
        }
        for (auto [name, i] : {std::pair("cpu", 13), std::pair("gpu", 14), std::pair("any", 6)}) { std::vector<std::pair<double, double>> v; for (auto& r : rows) if (cool::ok(r[i])) v.push_back({r[0], r[i]}); if (v.empty()) continue; Nums a, b; double top = v[0].second; for (auto& x : v) { if (x.first <= v[0].first + 5) a.push_back(x.second); if (x.first >= v.back().first - (done ? 60 : 3)) b.push_back(x.second); top = std::max(top, x.second); } fans.set(name, V::map({{"start", xs::avg(a)}, {"end", xs::avg(b)}, {"max", top}})); }
        return o.set("parts", parts).set("fans", fans);
    }
    struct Say { const char* tone; V text; }; static Say s(const char* tone, const QString& en, const QString& fa) { return {tone, two(en, fa)}; }
    static double g(const V& p, const char* k) { return cool::num(p, k); }
    // the row above the chart and the sentence under it, for each tab
    static V tabs(const V& f) {
        auto ps = f["parts"].pairs(); bool one = ps.size() == 1; QString usual = f["done"] ? "Average, last minute" : "Average, steady phase"; auto clock = [](double s) { return Sm::mmss(std::floor(s)); }; auto n = [](double v) { return cool::ok(v) ? V(cool::whole(v)) : V(); };
        auto row = [&](const QString& part, const QString& label, double v, const char* u, const V& sub = {}) { return V::map({{"part", one ? "" : part}, {"label", label}, {"v", n(v)}, {"u", u}, {"sub", sub}}); }; auto when = [&](double t) { return cool::ok(t) ? two("at " + clock(t), "دقیقه‌ی " + clock(t)) : V(); }; V temp = V::list(), clk = V::list(), pw = V::list(), fan = V::list();
        for (auto& [k, p] : ps) {
            if (one) temp.push(row(k, "At the start", g(p, "start"), "°C")); temp.push(row(k, "Highest", g(p, "max"), "°C", when(g(p, "max_at")))); temp.push(row(k, usual, g(p, "avg"), "°C")); double lim = g(p, "limit"), mx = g(p, "max"); if (cool::ok(lim) && cool::ok(mx)) temp.push(row(k, "Room to its limit", std::max(0.0, lim - mx), "°C", two("limit: " + dd(lim) + " °C", "حد: " + dd(lim) + " °C")));
            if (cool::ok(g(p, "clk0"))) clk.push(row(k, "At the start", g(p, "clk0"), "MHz")); clk.push(row(k, usual, g(p, "clk"), "MHz")); if (one) clk.push(row(k, "Lowest", g(p, "clk_min"), "MHz")); if (cool::ok(g(p, "drop"))) clk.push(row(k, "Clock drop", -g(p, "drop"), "%", two("against the start", "نسبت به اول آزمون")));
            pw.push(row(k, "Peak", g(p, "pow_max"), "W", when(g(p, "pow_at")))); pw.push(row(k, usual, g(p, "pow"), "W"));
        }
        V fans = f["fans"]; bool both = fans.has("cpu") && fans.has("gpu"); double top = -1e18; for (auto& x : fans.pairs()) top = std::max(top, x.second["max"].num());
        if (fans.size() && top > 0) for (QString k : both ? QStringList{"cpu", "gpu"} : QStringList{"any"}) if (fans.has(k)) { QString a = dd(py::round(fans[k]["start"].num())); fan.push(V::map({{"part", both ? k : ""}, {"label", k == "cpu" ? "CPU fan" : k == "gpu" ? "GPU fan" : "Fastest fan speed"}, {"v", n(fans[k]["end"].num())}, {"u", "rpm"}, {"sub", two("from " + a + " at the start", "از " + a + " در شروع")}})); }
        V out = V::map(); struct { const char* k; V* st; Say (*say)(const V&); } T[] = {{"temp", &temp, temp_}, {"clk", &clk, clk_}, {"pow", &pw, pow_}, {"fan", &fan, fan_}}; for (auto& t : T) { Say x = f["secs"].num() < EARLY && !f["done"] ? s("info", "Too early to say. Wait a little.", "هنوز زود است؛ کمی صبر کن.") : t.say(f); out.set(t.k, V::map({{"stats", *t.st}, {"tone", x.tone}, {"text", x.text}})); } return out;
    }
    static int rank(const char* t) { return t[0] == 'w' ? 2 : t[0] == 'o' ? 1 : 0; }
    static Say worst(const V& f, Say (*say)(const V&, const QString&, const V&, const QString&, const QString&)) { Say b = s("info", "Not measured.", "اندازه‌گیری نشد."); bool any = false; for (auto& [k, p] : f["parts"].pairs()) { auto w = Sm::part(k); Say x = say(f, k, p, w[0], w[1]); if (!any || rank(x.tone) > rank(b.tone)) b = x; any = true; } return b; }
    static Say temp_(const V& f) { return worst(f, [](const V& f, const QString& k, const V& p, const QString& en, const QString& fa) -> Say {
        double mx = g(p, "max"), hot = g(p, "hot_at"), av = g(p, "avg"); bool cpu = k == "cpu", held = cpu && f["held"]; if (std::isnan(mx)) return s("info", en + "'s temperature could not be read.", "دمای " + fa + " خوانده نشد.");
        if (cool::ok(hot)) { int m = (int)std::floor(hot / 60); QString a = m < 1 ? "in under a minute" : "after " + QString::number(m) + " min", b = m < 1 ? "در کمتر از یک دقیقه" : "بعد از " + QString::number(m) + " دقیقه";
            if (held) return s("warn", en + " got hot " + a + ". The test made its work lighter, so that it does not get hotter: this is all the cooling can carry.", fa + " " + b + " داغ شد. آزمون کارش را سبک‌تر کرد تا داغ‌تر نشود؛ خنک‌کننده بیشتر از این نمی‌کشد."); if (av >= HOT - 2) return s("warn", en + " got hot " + a + " and stayed there: the cooling is too weak for this load.", fa + " " + b + " داغ شد و همان‌جا ماند؛ خنک‌کننده برای این بار کم است."); return s("warn", en + " got hot for a moment, but did not stay there.", fa + " چند لحظه داغ شد، ولی همان‌جا نماند."); }
        if (held) return s("warn", en + " was close to hot. The test made its work lighter, so that it does not get hotter.", fa + " نزدیک داغ شدن بود. آزمون کارش را سبک‌تر کرد تا داغ‌تر نشود.");
        if (mx >= (cpu ? Sm::HOT_C : Sm::HOT_G)) { double lim = g(p, "limit"); if (cool::ok(lim) && lim && mx >= lim - 5) return s("warn", en + " came close to its heat limit.", fa + " به حد دمای خودش نزدیک شد."); return s("warn", en + " came close to hot.", fa + " نزدیک داغ شدن بود."); }
        if (mx >= (cpu ? 80 : 75)) return s("ok", en + " got warm, but not hot. That is normal for such heavy work.", fa + " گرم شد، ولی داغ نشد. برای کار به این سنگینی عادی است."); return s("ok", en + " stays cool, even with this heavy work.", fa + " با این کار سنگین هم خنک مانده است."); }); }
    static Say clk_(const V& f) { return worst(f, [](const V& f, const QString& k, const V& p, const QString& en, const QString& fa) -> Say {
        if (k == "cpu" && f["held"]) return s("warn", "The test made the processor's work lighter because of the heat, so its clock went down too.", "آزمون به خاطر گرما کار پردازنده را سبک‌تر کرد؛ برای همین کلاک هم پایین آمد."); double d = g(p, "drop"); if (std::isnan(d)) return s("info", "Whether the clock falls shows once the temperature is steady.", "وقتی دما ثابت شد معلوم می‌شود کلاک افت کرده یا نه.");
        if (d < FALL) return s("ok", en + " kept its clock.", fa + " کلاکش را نگه داشت."); if (g(p, "avg") >= (k == "cpu" ? Sm::HOT_C : Sm::HOT_G)) return s("warn", en + "'s clock went down after it got hot, so that it does not get hotter (Thermal throttling).", "کلاک " + fa + " بعد از داغ شدن پایین آمد تا دما بالاتر نرود (Thermal throttling)."); return s("info", en + "'s clock went down, although it is not hot. The usual reason is its power limit.", "کلاک " + fa + " پایین آمد، با اینکه داغ نیست. دلیل معمولش سقف مصرف برق است."); }); }
    static Say pow_(const V& f) { return worst(f, [](const V&, const QString& k, const V& p, const QString& en, const QString& fa) -> Say {
        double top = g(p, "pow_max"), w = g(p, "pow"); if (std::isnan(top)) return s("info", en + "'s power use could not be read.", "مصرف برق " + fa + " خوانده نشد."); if (std::isnan(w)) return s("info", "The usual power use shows once the temperature is steady.", "وقتی دما ثابت شد، مصرف معمولش معلوم می‌شود.");
        if (g(p, "spread") > (k == "gpu" ? Sm::UNEVEN_G : UNEVEN)) return s("warn", en + "'s power use went up and down, so this result is less exact. Leave the PC alone during the test.", "مصرف برق " + fa + " بالا و پایین شد؛ پس این نتیجه کمتر دقیق است. موقع آزمون با کامپیوتر کار نکن."); if (top >= w * PEAK && g(p, "pow_at") < 60) return s("ok", "After the first peak " + en.toLower() + "'s power use became even. That is normal.", "مصرف برق " + fa + " بعد از اوج اول ثابت شد؛ طبیعی است."); return s("ok", en + "'s power use stayed even.", "مصرف برق " + fa + " ثابت ماند."); }); }
    static Say fan_(const V& f) {
        V fans = f["fans"]; if (!fans.size()) return s("info", "This PC does not tell how fast its fans turn.", "این کامپیوتر سرعت فن‌هایش را نمی‌گوید."); double top = -1e18; bool up = false; for (auto& [k, x] : fans.pairs()) { top = std::max(top, x["max"].num()); up = up || (x["end"].num() >= x["start"].num() * FASTER && x["end"].num() - x["start"].num() >= 100); }
        if (top <= 0) return s("info", "The fans show 0 rpm: either they stand still or this PC does not tell their speed.", "فن‌ها 0 rpm نشان می‌دهند؛ یا نمی‌چرخند یا این کامپیوتر سرعتشان را نمی‌گوید."); if (up) return s("ok", "The fans turned faster as it got warmer. That is how it should be.", "فن‌ها با گرم شدن تندتر شدند؛ همین درست است."); for (auto& [k, p] : f["parts"].pairs()) if (p["max"].num(0) >= HOT) return s("warn", "It got hot, but the fans did not turn faster.", "کامپیوتر داغ شد، ولی فن‌ها تندتر نشدند."); return s("info", "The fans turn about as fast as at the start.", "سرعت فن‌ها تقریباً مثل اول آزمون است.");
    }
    static V steps(const QString& phase, double secs, double steady, double longest, double cooled) { if (phase == "cool") return V::list({1.0, 1.0, std::min(1.0, cooled / Sm::COOL)}); if (phase == "steady" && cool::ok(steady)) return V::list({1.0, std::min(1.0, (secs - steady) / (std::max(Sm::MIN, steady + Sm::HOLD) - steady)), 0.0}); return V::list({std::min(1.0, secs / std::max(1.0, longest)), 0.0, 0.0}); }
};

// ---- two saved tests on top of each other: under each chart one sentence, what is different and why
struct CoolingWhy {
    typedef CoolingSmart Sm; static constexpr double FAN = 8, SHARE = .6;
    static double fanOf(const V& x, const QString& part) { V l = x["line"]; double end = l["load"].num(0); auto &t = l["t"].items(), &f = l[part == "cpu" ? "cfan" : part == "gpu" ? "gfan" : "fan"].items(); cool::Nums v; for (size_t i = 0; i < t.size() && i < f.size(); ++i) if (!f[i].none() && end - 60 <= t[i].num() && t[i].num() <= end) v.push_back(f[i].num()); return xs::avg(v); }
    static double pct(double a, double b) { return CoolingMarks::nz(a, b) ? (b / a - 1) * 100 : NAN; }
    struct F { double dt, t, idle0, idle1, clk, pow, fan; int shown; bool held, even, mode, heat; QString de, df; };
    static F facts(const V& a, const V& b, const QString& part) {
        bool cpu = part == "cpu"; const char *t = cpu ? "cpu_end" : "gpu_end", *c = cpu ? "clk_end" : "gclk_end", *w = cpu ? "pow_avg" : "gpow_avg", *i = cpu ? "c" : "g"; F f; double x = cool::num(a, t), y = cool::num(b, t); f.dt = y - x; f.t = x; f.shown = cool::ok(f.dt) ? Sm::gap(x, y) : 0; f.idle0 = cool::num(cool::idleOf(a), i); f.idle1 = cool::num(cool::idleOf(b), i); double p = fanOf(a, part), q = fanOf(b, part); if (std::isnan(p) || std::isnan(q)) { p = fanOf(a, "any"); q = fanOf(b, "any"); }
        f.clk = pct(cool::num(a, c), cool::num(b, c)); f.pow = pct(cool::num(a, w), cool::num(b, w)); f.fan = pct(p, q); f.held = cpu && (a["held"] || b["held"]); f.even = !cpu && !Sm::sameLoad(a, b); V ca = a["cond"], cb = b["cond"]; f.mode = ca && cb && !(ca["plan"] == cb["plan"] && ca["slider"] == cb["slider"] && ca["ac"] == cb["ac"]); f.heat = false; for (auto& l : b["limits"].items()) f.heat = f.heat || (l["cause"].is("heat") && l["part"].is(part));
        static const QHash<QString, QStringList> DID{{"After cleaning", {"after cleaning", "بعد از تمیزکاری"}}, {"After service", {"after service", "بعد از سرویس"}}, {"New thermal paste", {"with new thermal paste", "با خمیر سیلیکون نو"}}, {"Cooling pad", {"on a cooling pad", "روی پایه‌ی خنک‌کننده"}}}; for (auto& k : b["tags"].items()) if (DID.contains(k.s()) && !a["tags"].contains(k)) { f.de = DID[k.s()][0]; f.df = DID[k.s()][1]; break; } return f;
    }
    static QString N(double v) { return QString::number(std::abs(cool::whole(v))); }
    static V temp(const F& f) {
        if (std::isnan(f.dt)) return {}; bool w = cool::ok(f.pow), more = f.pow >= 3, less = f.pow <= -3; QString p = N(w ? f.pow : 0), n = QString::number(std::abs(f.shown));
        if (std::fabs(f.dt) <= Sm::SAME_TEMP) { if (f.held) return two("About the same: the test itself holds the processor near 89 °C. The power shows which one cooled better.", "تقریباً یکسان: خود آزمون پردازنده را نزدیک 89 درجه نگه می‌دارد. مصرف برق نشان می‌دهد کدام بهتر خنک شد.");
            if (more || less) return two("The same temperature with " + p + "% " + (more ? "more" : "less") + " power. So it cooled " + (more ? "better" : "less well") + ".", "همان دما با " + p + "% برق " + (more ? "بیشتر" : "کمتر") + ". پس " + (more ? "بهتر" : "کمتر") + " خنک شد."); return w ? two("About the same temperature with about the same work.", "با تقریباً همان کار، تقریباً همان دما.") : two("About the same temperature.", "دما تقریباً یکسان است."); }
        bool hot = f.dt > 0; QString he = n + "° " + (hot ? "hotter" : "cooler"), hf = n + " درجه " + (hot ? "داغ‌تر" : "خنک‌تر"); struct R { double d; QString en, fa; }; std::vector<R> out; double i0 = f.idle0, i1 = f.idle1;
        if ((hot ? more : less) && cool::ok(f.t)) { QString q = hot ? "بیشتر" : "کمتر"; out.push_back({std::fabs((f.t - (cool::ok(i0) ? i0 : 30)) * f.pow / 100), "it used " + p + "% " + (hot ? "more" : "less") + " power, and " + (hot ? "more work makes more heat" : "less work makes less heat"), p + "% برق " + q + " مصرف کرد و کار " + q + " گرمای " + q + " می‌سازد"}); }
        if ((i1 - i0) * (hot ? 1 : -1) >= 3) { QString d = N(i1 - i0); out.push_back({std::fabs(i1 - i0), "the PC was already " + d + "° " + (hot ? "warmer" : "cooler") + " at the start", "کامپیوتر از اول " + d + " درجه " + (hot ? "گرم‌تر" : "خنک‌تر") + " بود"}); }
        if (hot ? f.fan <= -FAN : f.fan >= FAN) { QString d = N(f.fan); out.push_back({NAN, "the fans turned " + d + "% " + (hot ? "slower" : "faster"), "فن‌ها " + d + "% " + (hot ? "کندتر" : "تندتر") + " چرخیدند"}); } if (!hot && !f.de.isEmpty()) out.push_back({NAN, "it ran " + f.de, f.df + " اجرا شد"});
        if (out.empty()) { if (!w) return two(he + ". The readings do not show why.", hf + ". دلیلش در عددها پیدا نیست."); return hot ? two(he + " with no more power and no slower fans. Dust, blocked air vents or a warmer room are the usual reasons.", hf + "، بدون برق بیشتر یا فن کندتر. دلیل معمولش گرد و خاک، دریچه‌ی بسته یا اتاق گرم‌تر است.") : two(he + " with no less power: the cooling got better, or the room was cooler.", hf + "، بدون برق کمتر: یا خنک‌کننده بهتر شده یا اتاق خنک‌تر بوده."); }
        if (out.size() > 2) out.resize(2); double known = 0; bool all = true; for (auto& x : out) if (cool::ok(x.d)) known += x.d; else all = false; bool part = all && known < SHARE * std::fabs(f.dt); QStringList e, a; for (auto& x : out) { e << x.en; a << x.fa; } return two(he + ", " + (part ? "partly " : "") + "because " + e.join(" and because ") + ".", hf + "، " + (part ? "بخشی از آن چون" : "چون") + " " + a.join(" و چون ") + ".");
    }
    static V power(const F& f) {
        if (std::isnan(f.pow)) return {}; QString n = N(f.pow); bool up = f.pow > 0; if (std::fabs(f.pow) < 3) return two("About the same power, so both tests made the same amount of heat.", "مصرف برق تقریباً یکسان است؛ پس هر دو آزمون همان‌قدر گرما ساختند."); QString he = n + "% " + (up ? "more" : "less") + " power", hf = n + "% برق " + (up ? "بیشتر" : "کمتر");
        if (f.even) return two(he + ", because the test itself got more even: the older one gave the card short pauses.", hf + "، چون خود آزمون یکنواخت‌تر شده است: در آزمون قدیمی کارت مکث‌های کوتاه داشت."); if (f.held) return two(he + " at the same temperature. The test gives only as much work as the cooling can carry, so it cooled " + (up ? "better" : "less well") + ".", hf + " در همان دما. آزمون فقط همان‌قدر کار می‌دهد که خنک‌کننده جواب می‌دهد؛ پس " + (up ? "بهتر" : "کمتر") + " خنک شد.");
        if (!up && f.heat) return two(he + ", because it got hot and slowed itself down.", hf + "، چون داغ شد و خودش را کند کرد."); if (f.mode) return two(he + ", because the power mode or the charger was different.", hf + "، چون حالت برق یا وضعیت شارژر فرق داشت."); return two(he + ". The PC sets this limit itself; the readings do not show why it changed.", hf + ". این سقف را خود کامپیوتر تعیین می‌کند؛ دلیل تغییرش در عددها پیدا نیست.");
    }
    static V clock(const F& f) {
        if (std::isnan(f.clk)) return {}; QString n = N(f.clk); bool up = f.clk > 0; if (f.held) return two("The test changed the processor's work all the time to hold its temperature. So look at the power, not at the clock.", "آزمون برای ثابت ماندن دما مدام کار پردازنده را کم و زیاد می‌کرد. پس به‌جای کلاک، مصرف برق را نگاه کن."); if (std::fabs(f.clk) < 3) return two("About the same clock: neither test was slower.", "کلاک تقریباً یکسان است: هیچ‌کدام کندتر نبود.");
        QString he = n + "% " + (up ? "higher" : "lower") + " clock", hf = "کلاک " + n + "% " + (up ? "بالاتر" : "پایین‌تر"); if (f.even) return two(he + ", because the test itself got more even: in the older one the clock fell in each short pause.", hf + "، چون خود آزمون یکنواخت‌تر شده است: در آزمون قدیمی با هر مکث کوتاه، کلاک هم می‌افتاد."); if (!up && f.heat) return two(he + ", because it got hot and slowed itself down.", hf + "، چون داغ شد و خودش را کند کرد.");
        if (up ? f.pow >= 3 : f.pow <= -3) return two(he + ", because it could use " + (up ? "more" : "less") + " power.", hf + "، چون برق " + (up ? "بیشتری" : "کمتری") + " در اختیار داشت."); if (up ? f.dt < -2 : f.dt > 2) return two(he + ". It was also " + (up ? "cooler" : "hotter") + ", and a chip keeps a higher clock when it is cool.", hf + ". " + (up ? "خنک‌تر" : "داغ‌تر") + " هم بود، و قطعه وقتی خنک است کلاک بالاتری نگه می‌دارد."); return two(he + ". The readings do not show why.", hf + ". دلیلش در عددها پیدا نیست.");
    }
    static V fan(const V& a, const V& b, const QString& part, const F& f) {
        double x = pct(fanOf(a, part), fanOf(b, part)); if (std::isnan(x)) return {}; bool up = x > 0; double dt = cool::ok(f.dt) ? f.dt : 0; if (std::fabs(x) < FAN) return two("The fans turned about as fast, so they are not the reason for a difference.", "فن‌ها تقریباً با همان سرعت چرخیدند؛ پس دلیل تفاوت، فن نیست."); QString he = N(x) + "% " + (up ? "faster" : "slower"), hf = N(x) + "% " + (up ? "تندتر" : "کندتر");
        if (up ? dt > 2 : dt < -2) return two(he + ", because there was " + (up ? "more" : "less") + " heat to carry away.", hf + "، چون گرمای " + (up ? "بیشتری" : "کمتری") + " برای بیرون بردن بود."); if (f.mode) return two(he + ", probably because the power mode was different.", hf + "، احتمالاً چون حالت برق فرق داشت."); return two(he + ". The PC's own fan control decides this. Its fan mode may have been different.", hf + ". این را کنترل فن خود کامپیوتر تعیین می‌کند. شاید حالت فن فرق داشته.");
    }
    static V add(V ov, const V& a, const V& b) {
        if (!ov) return ov; V::List cs; bool gpu = a["kind"].is("gpu") || b["kind"].is("gpu"); for (auto c : ov["charts"].items()) { QString p = c["part"].s(), part = p == "cpu" || p == "gpu" ? p : gpu ? "gpu" : "cpu"; F f = facts(a, b, part); QString k = c["kind"].s(); c.set("why", c["none"].num() != -1 ? V() : k == "fan" ? fan(a, b, p, f) : k == "temp" ? temp(f) : k == "clk" ? clock(f) : power(f)); cs.push_back(c); }
        ov.set("charts", V::list(std::move(cs))); double la = a["line"]["load"].num(0), lb = b["line"]["load"].num(0); points(ov, a, b, la, lb); ov.set("ends", V());
        if (la && lb && std::fabs(la - lb) >= 15) { bool nw = lb < la; QString m = Sm::mmss(std::min(la, lb)), M = Sm::mmss(std::max(la, lb)); ov.set("ends", two(QString("The ") + (nw ? "newer" : "older") + " test ended sooner (" + m + " instead of " + M + "). From there its lines fall because the work was over, not because it got slower.", QString("آزمون ") + (nw ? "تازه‌تر" : "قدیمی‌تر") + " زودتر تمام شد (" + m + " به‌جای " + M + "). از آنجا خط‌هایش پایین می‌آیند چون کار تمام شده، نه چون کند شده.")); } return ov;
    }
    // three or four tests: each one against the oldest. {0}, {1}... in a text = the name of that test
    static V many(V ov, const V::List& tests) {
        if (!ov) return ov; V::List cs = ov["charts"].items(); struct W { std::vector<std::pair<V::List, V>> whys; struct Nt { bool set = false; std::pair<bool, double> rank; V text; }; std::vector<Nt> notes; }; std::vector<W> w(cs.size()); cool::Nums loads; for (auto& x : tests) loads.push_back(x["line"]["load"].num(0)); double secs = ov["secs"].num();
        for (size_t k = 1; k < tests.size(); ++k) {
            V two_ = ov; V::List t; for (auto c : cs) { V a = c["lines"][0], b = c["lines"][k]; t.push_back(c.set("none", !a.size() ? 0 : !b.size() ? 1 : -1).set("lines", V::list({a, b}))); } two_.set("charts", V::list(std::move(t))); V d = add(two_, tests[0], tests[k])["charts"];
            for (size_t j = 0; j < cs.size(); ++j) {
                V x = d[j]; if (x["why"]) { auto e = std::find_if(w[j].whys.begin(), w[j].whys.end(), [&](auto& q) { return q.second == x["why"]; }); if (e == w[j].whys.end()) w[j].whys.push_back({{(int)k}, x["why"]}); else e->first.push_back((int)k); } auto &ns = x["notes"].items(), &l0 = x["lines"][0].items(), &l1 = x["lines"][1].items();
                for (size_t i = 0; i < ns.size(); ++i) { if (w[j].notes.size() <= i) w[j].notes.emplace_back(); if (!ns[i] || l0[i].none() || l1[i].none()) continue; double tt = i * secs / std::max<size_t>(1, ns.size() - 1); std::pair<bool, double> r{(tt > loads[0]) == (tt > loads[k]), std::fabs(l1[i].num() - l0[i].num())}; auto& o = w[j].notes[i]; if (!o.set || r > o.rank) { QString e = ns[i][0].s(), K = "{" + QString::number(k) + "}"; o = {true, r, two(K + " against {0}: " + e.left(1).toLower() + e.mid(1), K + " نسبت به {0}: " + ns[i][1].s())}; } }
            }
        }
        for (size_t j = 0; j < cs.size(); ++j) { V wh = V::list(), nt = V::list(); for (auto& x : w[j].whys) wh.push(V::list({V::list(x.first), x.second})); for (auto& x : w[j].notes) nt.push(x.set ? x.text : V()); cs[j].set("whys", wh).set("notes", nt); } ov.set("charts", V::list(std::move(cs))).set("ends", V()); double lo = *std::min_element(loads.begin(), loads.end()), hi = *std::max_element(loads.begin(), loads.end());
        if (lo && hi - lo >= 15) ov.set("ends", two("The tests were not equally long (" + Sm::mmss(lo) + " to " + Sm::mmss(hi) + "). Where a line falls early, the work was over.", "آزمون‌ها هم‌اندازه نبودند (از " + Sm::mmss(lo) + " تا " + Sm::mmss(hi) + "). هر جا خطی زودتر پایین می‌آید، کارش تمام شده بود.")); return ov;
    }
    // ---- under the pointer: why the two differ at one moment
    static void points(V& ov, const V& a, const V& b, double la, double lb) {
        size_t n = 0; for (auto& c : ov["charts"].items()) for (auto& l : c["lines"].items()) n = std::max(n, (size_t)l.size()); double step = ov["secs"].num() / std::max<size_t>(1, n ? n - 1 : 0); V::List cs = ov["charts"].items(), out;
        for (auto c : cs) { QString p = c["part"].s(), part = p == "cpu" || p == "gpu" ? p : ov["parts"].size() ? ov["parts"][0].s() : "cpu"; F f = facts(a, b, part); V pw, fn; for (auto& x : cs) if (x["part"].is(part) || x["part"].is("any")) { if (x["kind"].is("pow")) pw = x["lines"]; if (x["kind"].is("fan")) fn = x["lines"]; } V nt = V::list(); if (c["none"].num() == -1) for (size_t i = 0; i < n; ++i) nt.push(point(c, i, i * step, step, f, pw, fn, la, lb)); out.push_back(c.set("notes", nt)); } ov.set("charts", V::list(std::move(out)));
    }
    static double near_(const V& l, size_t i, double step, double secs) {
        if (l.size() < 2 || !l[0].size() || !l[1].size()) return NAN; size_t b = std::max(1, cool::whole(secs / step)), k = i > b ? i - b : 0; double s[2]; for (int j : {0, 1}) { cool::Nums v; auto& q = l[j].items(); for (size_t x = k; x <= i && x < q.size(); ++x) if (!q[x].none()) v.push_back(q[x].num()); if (v.empty()) return NAN; s[j] = xs::avg(v); } return pct(s[0], s[1]);
    }
    static V point(const V& c, size_t i, double t, double step, const F& f, const V& pw, const V& fn, double la, double lb) {
        V vx = c["lines"][0][i], vy = c["lines"][1][i]; if (vx.none() || vy.none()) return two("Here only one of the two tests was still being recorded.", "اینجا فقط یکی از دو آزمون هنوز ثبت می‌شد."); double x = vx.num(), y = vy.num(); QString kind = c["kind"].s();
        if ((t > la) != (t > lb)) { bool nw = t > lb; QString m = Sm::mmss(std::min(la, lb)); return two(QString("The ") + (nw ? "newer" : "older") + " test had already ended at " + m + " and was cooling down, the other one was still working. So this moment is no fair comparison.", QString("آزمون ") + (nw ? "تازه‌تر" : "قدیمی‌تر") + " در " + m + " تمام شده بود و داشت خنک می‌شد، ولی آن یکی هنوز کار می‌کرد. پس این لحظه مقایسه‌ی منصفانه‌ای نیست."); }
        if (t > la) {
            int d = Sm::gap(x, y); if (kind != "temp" || std::abs(d) <= 2) return two("The work was over in both tests; the PC was resting.", "کار هر دو آزمون تمام شده بود و کامپیوتر داشت استراحت می‌کرد."); QString he = QString::number(std::abs(d)) + "° " + (d > 0 ? "hotter" : "cooler"), hf = QString::number(std::abs(d)) + " درجه " + (d > 0 ? "داغ‌تر" : "خنک‌تر");
            if (std::fabs(la - lb) >= 15) { bool sh = lb > la, fits = (d > 0) == sh; return two(he + (fits ? ", because" : ", although") + " it had rested for a " + (sh ? "shorter" : "longer") + " time.", hf + (fits ? "، چون زمان " : "، با اینکه زمان ") + (sh ? "کمتری" : "بیشتری") + " استراحت کرده بود."); } return two(he + " after the work: it cooled down " + (d > 0 ? "more slowly" : "faster") + ".", hf + " بعد از کار: " + (d > 0 ? "آهسته‌تر" : "سریع‌تر") + " خنک شد.");
        }
        double w = near_(pw, i, step, 15); if (kind == "temp") return pointTemp(Sm::gap(x, y), w, near_(fn, i, step, 15), t, f); double d = pct(x, y); bool up = d > 0; QString n = cool::ok(d) ? N(d) : "";
        if (kind == "fan") { if (std::min(x, y) < 300 && std::max(x, y) >= 300) { bool nw = y < x; return two(QString("The fans of the ") + (nw ? "newer" : "older") + " test had not started yet.", QString("فن‌های آزمون ") + (nw ? "تازه‌تر" : "قدیمی‌تر") + " هنوز راه نیفتاده بودند."); } if (std::isnan(d) || std::fabs(d) < FAN) return two("The fans turned about as fast.", "فن‌ها تقریباً با همان سرعت می‌چرخیدند."); return two(n + "% " + (up ? "faster" : "slower") + ": the PC's own fan control sets this, mostly by its heat.", n + "% " + (up ? "تندتر" : "کندتر") + ": این را کنترل فن خود کامپیوتر تعیین می‌کند، بیشتر از روی دما."); }
        if (std::isnan(d)) return {}; bool p = kind == "pow"; if (std::fabs(d) < 5) return two(QString("About the same ") + (p ? "power." : "clock."), QString(p ? "مصرف برق" : "کلاک") + " تقریباً یکسان است.");
        QString he = n + "% " + (p ? (up ? "more" : "less") : up ? "higher" : "lower") + (p ? " power" : " clock"), hf = p ? n + "% برق " + (up ? "بیشتر" : "کمتر") : "کلاک " + n + "% " + (up ? "بالاتر" : "پایین‌تر"); if (t < 20) return two(he + ": the work was only just starting.", hf + ": کار تازه داشت شروع می‌شد.");
        if (f.held) return two(he + ": the test keeps changing the work to hold the temperature. One moment says little; see the sentence under the chart.", hf + ": آزمون برای ثابت ماندن دما مدام کار را کم و زیاد می‌کند. یک لحظه چیز زیادی نمی‌گوید؛ جمله‌ی زیر نمودار را ببین."); if (f.even && up) return two(he + ": the older test gave the card short pauses, the newer one keeps it busy.", hf + ": آزمون قدیمی به کارت مکث‌های کوتاه می‌داد، ولی تازه‌تر یکسره مشغولش نگه می‌دارد.");
        if (kind == "clk" && std::fabs(w) >= 5 && (w > 0) == up) return two(he + ", because it used " + (up ? "more" : "less") + " power.", hf + "، چون برق " + (up ? "بیشتری" : "کمتری") + " مصرف می‌کرد."); if (std::abs(cool::whole(d)) < 10) return two(he + ". Small ups and downs like this are normal.", hf + ". این بالا و پایین‌های کم عادی است."); return two(he + ". The readings do not show why.", hf + ". دلیلش در عددها پیدا نیست.");
    }
    static V pointTemp(int d, double w, double fan, double t, const F& f) {
        int n = std::abs(d); bool hot = d > 0; if (n <= 2) { if (std::fabs(w) >= 5) return two("About the same temperature, although it used " + N(w) + "% " + (w > 0 ? "more" : "less") + " power.", "تقریباً همان دما، با اینکه " + N(w) + "% برق " + (w > 0 ? "بیشتر" : "کمتر") + " مصرف می‌کرد."); return two("About the same temperature.", "دما تقریباً یکسان است."); }
        QString he = QString::number(n) + "° " + (hot ? "hotter" : "cooler"), hf = QString::number(n) + " درجه " + (hot ? "داغ‌تر" : "خنک‌تر"); QStringList e, a; double di = f.idle1 - f.idle0;
        if (t < 90 && di * (hot ? 1 : -1) >= 3) { e << "the PC started " + N(di) + "° " + (hot ? "warmer" : "cooler"); a << "کامپیوتر از اول " + N(di) + " درجه " + (hot ? "گرم‌تر" : "خنک‌تر") + " بود"; } if (hot ? w >= 5 : w <= -5) { e << "it used " + N(w) + "% " + (hot ? "more" : "less") + " power just before"; a << "کمی قبلش " + N(w) + "% برق " + (hot ? "بیشتر" : "کمتر") + " مصرف کرد"; } if (hot ? fan <= -FAN : fan >= FAN) { e << QString("the fans turned ") + (hot ? "slower" : "faster"); a << QString("فن‌ها ") + (hot ? "کندتر" : "تندتر") + " می‌چرخیدند"; }
        if (!e.isEmpty()) return two(he + ", because " + e.mid(0, 2).join(" and ") + ".", hf + "، چون " + a.mid(0, 2).join(" و ") + "."); if (n <= 4) return two(he + ". Small ups and downs like this are normal.", hf + ". این بالا و پایین‌های کم عادی است."); return two(he + ". The readings do not show why.", hf + ". دلیلش در عددها پیدا نیست.");
    }
};
