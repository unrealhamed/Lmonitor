// The live numbers as texts, lines and rows: lmonitor/engine/telemetry.py, overlaysample.py, lmonitor/graphs.py and the live parts of backend.py in C++.
// Nothing is read here. The bar over a game is the core's; the window only shows fixed samples of it (Overlay page).
#pragma once
#include <deque>
#include "facts.h"
#include "net.h"

struct CpuLoad {                                // the whole PC's load in % since the last look (own counters)
    double idle = 0, all = 0, last = NAN; CpuLoad() { times(idle, all); }
    static void times(double& i, double& a) { FILETIME x, k, u; auto v = [](const FILETIME& f) { return double((ULONGLONG(f.dwHighDateTime) << 32) | f.dwLowDateTime); }; if (GetSystemTimes(&x, &k, &u)) { i = v(x); a = v(k) + v(u); } }
    double read() { double i = idle, a = all; times(idle, all); if (all - a <= 0 && !std::isfinite(last)) { Sleep(20); times(idle, all); } if (all - a > 0) last = std::clamp((1 - (idle - i) / (all - a)) * 100, 0.0, 100.0); return std::isfinite(last) ? last : 0; }      // asked twice within one tick of the clock: the value before
};

inline QString capital(const QString& s) { return s.left(1).toUpper() + s.mid(1).toLower(); }
// 'nvidia geforce rtx 3060 laptop gpu' -> 'GeForce RTX 3060'
inline QString prettyName(const QString& raw) {
    if (raw.isEmpty()) return "Not detected"; static const QHash<QString, QString> fix{{"geforce", "GeForce"}, {"rtx", "RTX"}, {"gtx", "GTX"}, {"radeon", "Radeon"}, {"ryzen", "Ryzen"}, {"gpu", "GPU"}, {"core", "Core"}, {"graphics", "Graphics"}, {"iris", "Iris"}, {"arc", "Arc"}, {"xe", "Xe"}, {"uhd", "UHD"}, {"rx", "RX"}, {"ti", "Ti"}, {"super", "Super"}, {"xt", "XT"}, {"ultra", "Ultra"}};
    static const QSet<QString> drop{"nvidia", "amd", "intel", "(r)", "(tm)", "cpu", "processor", "@", "laptop", "with"}; QStringList w;
    for (auto& x : py::words(raw).split(' ', Qt::SkipEmptyParts)) { QString l = x.toLower().replace("(r)", "").replace("(tm)", ""); if (l.isEmpty() || drop.contains(l) || l.endsWith("ghz")) continue; bool digit = false; for (QChar c : l) digit = digit || c.isDigit();
        if (fix.contains(l)) w << fix[l]; else if (digit) { QString u = l.toUpper(), h = l.left(2); w << (h == "i3" || h == "i5" || h == "i7" || h == "i9" ? u.left(1).toLower() + u.mid(1) : u); } else w << capital(l); }
    while (!w.isEmpty() && (w.last() == "GPU" || w.last() == "Graphics")) w.removeLast(); QString t = w.isEmpty() ? raw : w.join(' '); if (t.size() <= 24) return t; t = t.left(23); while (!t.isEmpty() && t.back().isSpace()) t.chop(1); return t + QChar(0x2026);
}
inline QString fanLabel(const QString& name) { QString n = rxSub(name, "\\bfans?\\b", ""); auto cut = [](QChar c) { return QStringView(u" :-_").contains(c); }; while (!n.isEmpty() && cut(n[0])) n.remove(0, 1); while (!n.isEmpty() && cut(n.back())) n.chop(1); n = rxSub(n, "\\s+", " "); return n.isEmpty() ? name : n; }

// ---- the last minutes behind every live chart, with their real times
struct GraphHistory {
    static constexpr double MAX_GAP = 4.5; const QStringList keys; double keep; struct Row { double t; std::vector<double> v; V fans; }; std::deque<Row> data; std::mutex cs;
    GraphHistory(QStringList k = {"c_temp", "g_temp", "c_use", "g_use", "r_use", "net_down", "net_up", "g_pow", "c_pow", "g_hot"}, double s = 600) : keys(std::move(k)), keep(s) {}
    void add(const V& snap, const V& fans, double now) { Row r{now, {}, fans.isMap() ? fans : V::map()}; for (auto& k : keys) r.v.push_back(snap[k].num()); std::lock_guard g(cs); data.push_back(std::move(r)); while (!data.empty() && data.front().t < now - keep) data.pop_front(); }
    double latest() { std::lock_guard g(cs); return data.empty() ? NAN : data.back().t; }
    static void bridge(std::vector<double>& v, double width, double gap) { int last = -1; for (int i = 0; i < (int)v.size(); ++i) { if (std::isnan(v[i])) continue; if (last >= 0 && i - last > 1 && (i - last) * width <= gap) for (int j = last + 1; j < i; ++j) v[j] = v[last] + (v[i] - v[last]) * (j - last) / (i - last); last = i; } }
    // averages of `points` equal slots on fixed clock boundaries, the last one holds `now`
    V series(double seconds, int points, double now, double gap = MAX_GAP) {
        double w = seconds / points, end = (std::floor(now / w) + 1) * w; int lead = (int)std::floor(gap / w) + 1, n = points + lead, K = (int)keys.size(); double start = end - seconds - lead * w; std::lock_guard g(cs);
        std::vector<double> sum(size_t(K) * n, 0), cnt(size_t(K) * n, 0); QStringList names; for (auto& r : data) for (auto& f : r.fans.pairs()) if (!names.contains(f.first)) names << f.first; std::sort(names.begin(), names.end()); std::vector<double> fs(names.size() * n, 0), fc(names.size() * n, 0);
        for (auto& r : data) { double q = std::floor((r.t - start) / w); if (q < 0 || q >= n) continue; int i = (int)q; for (int k = 0; k < K; ++k) if (!std::isnan(r.v[k])) { sum[k * n + i] += r.v[k]; ++cnt[k * n + i]; } for (auto& f : r.fans.pairs()) if (!f.second.none()) { int k = names.indexOf(f.first); fs[k * n + i] += f.second.num(); ++fc[k * n + i]; } }
        auto line = [&](std::vector<double>& s, std::vector<double>& c, int k) { std::vector<double> v(n); for (int i = 0; i < n; ++i) v[i] = c[k * n + i] ? s[k * n + i] / c[k * n + i] : NAN; bridge(v, w, gap); V::List l; l.reserve(points); for (int i = lead; i < n; ++i) l.push_back(V::opt(v[i])); return V::list(std::move(l)); };
        V out = V::map(), fans = V::map(); for (int k = 0; k < K; ++k) out.set(keys[k], line(sum, cnt, k)); for (int k = 0; k < names.size(); ++k) fans.set(names[k], line(fs, fc, k)); return out.set("fans", fans).set("end_ms", end * 1000);
    }
};

struct Lines {
    static constexpr double PERIOD = .25, SLOT = .125, SPAN = 10, BRIDGE = 5; static constexpr int LIVE = 30; static const QStringList& hudKeys() { static const QStringList k{"fps", "ft", "g_temp", "c_temp", "g_use", "c_use", "r_use", "g_pow", "c_pow", "net_down", "net_up", "g_hot"}; return k; } static const QStringList& liveKeys() { static const QStringList k{"c_use", "g_use", "r_use", "c_temp", "g_temp", "net_down", "net_up"}; return k; }
    // the Graphs page. seconds 0: the last 10 s in real time, else that many seconds
    static V graphs(GraphHistory& h, int seconds, double interval, double period, double slow, double fanFull, double now) {
        int n = seconds ? 120 : int(SPAN / SLOT); double span = seconds ? seconds : SPAN, gap = seconds ? std::max(GraphHistory::MAX_GAP, interval * 2.2) : std::max({4 * period, 2.5, interval * 2.2}); if (seconds) period = PERIOD; double w = span / n, late = period * 1.2; int extra = (int)std::ceil((late + slow) / w) + 3; double t = h.latest();
        V s = h.series(w * (n + extra), n + extra, std::isfinite(t) ? t : now, gap); return s.set("extra", extra).set("delay_ms", (w + late) * 1000).set("slow_ms", (w + late) * 1000 + slow * 1000).set("points", n).set("slot_ms", w * 1000).set("fan_full", fanFull);
    }
    static V noHoles(const V& vals, int small) { V out = vals; int last = -1; for (int i = 0; i < vals.size(); ++i) { if (vals[i].none()) continue; if (last >= 0) for (int j = last + 1; j < i; ++j) out.own()[j] = i - last <= small ? V(py::round(vals[last].num() + (vals[i].num() - vals[last].num()) * (j - last) / (i - last), 1)) : V(0.0); last = i; } return out; }
    // a pause is joined when it is short; after a longer one the lines start again
    static void sincePause(V& out, int small) {
        std::vector<int> read; const V a = out["c_use"], b = out["r_use"]; for (int i = 0; i < a.size(); ++i) if (!a[i].none() || !b[i].none()) read.push_back(i); int start = 0;
        for (size_t q = 1; q < read.size(); ++q) { int x = read[q - 1], y = read[q]; if (y - x - 1 > small) start = y; else if (y - x > 1) for (auto& k : liveKeys()) { V v = out[k][x], w = out[k][y]; if (!v.none() && !w.none()) { V& l = out.at(k); for (int i = x + 1; i < y; ++i) l.own()[i] = py::round(v.num() + (w.num() - v.num()) * (i - x) / (y - x), 1); } } }
        if (start) for (auto& k : liveKeys()) { V& l = out.at(k); for (int i = 0; i < start && i < l.size(); ++i) l.own()[i] = V(); }
    }
    static V live(GraphHistory& h, double interval, double slow, double now) {
        double w = PERIOD, late = w * 1.5; int n = int(LIVE / w), extra = (int)std::ceil((w + late + slow) / w) + 2; double t = h.latest(); V s = h.series(w * (n + extra), n + extra, std::isfinite(t) ? t : now, std::max(2.5, interval * 2.2)), out = V::map();
        for (auto& k : liveKeys()) { V l = V::list(); for (auto& v : s[k].items()) l.push(v.none() ? V() : V(py::round(v.num(), 1))); out.set(k, l); } sincePause(out, int(BRIDGE / w)); for (const char* k : {"net_down", "net_up"}) out.set(k, noHoles(out[k], int(BRIDGE / w)));
        return out.set("points", n).set("extra", extra).set("end_ms", s["end_ms"]).set("slot_ms", w * 1000).set("delay_ms", (w + late) * 1000).set("slow_ms", (w + late + slow) * 1000);
    }
    static double niceMax(const V& vals, double floor) { double m = 0; for (auto& v : vals.items()) if (!v.none()) m = std::max(m, v.num()); m = std::max(floor, m * 1.08); double p = std::pow(10, std::floor(std::log10(m))); for (double f : {1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0}) if (m <= f * p + 1e-9) return f * p; return 10 * p; }
};

// ---- the overlays' texts and the fixed previews of the Overlay page
struct Look {
    static const V& cardKeys() { static const V k = V::list({"fps", "ft", "graph", "c_temp", "c_use", "g_temp", "g_use", "r_use", "r_amt"}); return k; } static V cardShow() { V r = V::map(); for (auto& k : Metrics::keys().items()) r.set(k.s(), cardKeys().contains(k)); return r; }
    // {key: [text, colour or nothing]} out of one reading; what is missing is left out
    static V fromSnap(const V& s, bool bits) {
        V out = V::map(); auto put = [&](const char* k, const V& v, const QString& t, const V& c = V()) { if (!v.none()) out.set(k, V::list({t, c})); }; auto n = [](const V& v, const char* u) { return fx(v.num()) + QString::fromUtf8(u); }; auto num = [&](const char* k) { return s[k].num(); };
        put("g_use", s["g_use"], n(s["g_use"], "%"), Limits::use(num("g_use"), "gpu")); put("g_temp", s["g_temp"], n(s["g_temp"], "°C"), Limits::temp(num("g_temp"), "gpu")); put("g_hot", s["g_hot"], n(s["g_hot"], "°C"), Limits::temp(num("g_hot"), "hot")); put("g_pow", s["g_pow"], n(s["g_pow"], "W")); put("g_clk", s["g_clk"], n(s["g_clk"], "MHz"));
        const V& m = s["g_mem"]; if (!m.none()) put("g_mem", m, fx(m[0].num(), 1) + "/" + fx(m[1].num()) + "GB", Limits::vram(m[0].num() / m[1].num() * 100));
        put("c_use", s["c_use"], n(s["c_use"], "%"), Limits::use(num("c_use"))); put("c_temp", s["c_temp"], n(s["c_temp"], "°C"), Limits::temp(num("c_temp"))); put("c_pow", s["c_pow"], n(s["c_pow"], "W")); put("c_clk", s["c_clk"], (s["c_approx"] ? "~" : "") + n(s["c_clk"], "MHz"));
        const V &vm = s["vm"], &sw = s["sw"]; double G = 1073741824; if (vm) { put("r_use", vm["percent"], n(vm["percent"], "%"), Limits::mem(vm["percent"].num())); put("r_amt", vm, fx(vm["used"].num() / G, 1) + "/" + fx(vm["total"].num() / G) + "GB"); }
        if (sw) put("r_swap", sw, sw["total"] ? "Swap " + fx(sw["percent"].num()) + "% " + fx(sw["used"].num() / G, 1) + "GB" : QString("Swap off"), sw["total"] ? V(Limits::mem(sw["percent"].num())) : V());
        put("n_down", s["net_down"], QString::fromUtf8("↓ ") + fmtNet(num("net_down"), bits)); put("n_up", s["net_up"], QString::fromUtf8("↑ ") + fmtNet(num("net_up"), bits)); return out;
    }
    static QString dash(const QString& text) { QString t = rxSub(text, "N/A|--", QChar(0x2014), false); return rxHas(t, "^—\\s*ms$", false) ? QString(QChar(0x2014)) : t; }
    static V parts(const QString& key, QString t) {      // [tag, number, unit]
        for (const char* p : {"Avg ", "1%Low ", "Swap "}) if (t.startsWith(p)) { t = t.mid((int)strlen(p)); break; } QString tag = key == "avg" ? "avg" : key == "low" ? "1% Low" : key == "g_hot" ? "hot" : key == "r_swap" ? "swap" : "";
        auto m = rx("^([\u2193\u2191]\\s*)?(--|N/A|\u2014|~?\\d[\\d.]*(?:/\\d[\\d.]*)?)\\s*(.*)$", false).match(t); if (!m.hasMatch()) return V::list({tag, t, ""}); QString a = m.captured(1).trimmed(); return V::list({a.isEmpty() ? tag : a, m.captured(2), m.captured(3).trimmed()});
    }
    static const char* group(const QString& k) { return k.startsWith("c_") ? "CPU" : k.startsWith("g_") ? "GPU" : k == "r_use" ? "RAM" : ""; }
    // what the bar draws. off: the keys that are too hot / too busy; colors: the groups'
    static V view(const V& order, const V& texts, const V& show, const V& off, bool simple, const V& colors, bool counts) {
        V tones = V::map(); if (!simple) for (auto& p : texts.pairs()) if (!p.first.startsWith("__") && p.second[1] && !p.second[1].is("#ffffff")) tones.set(p.first, p.second[1]); auto text = [&](const QString& k) { const V* v = texts.find(k); return v ? (*v)[0].s() : QString("--"); }; V groups = V::list();
        for (auto& g : Metrics::ordered(order).items()) {
            QString name = g[0].s(); bool any = false, graph = false, hot = false; for (auto& it : g[1].items()) any = any || show[it[0].s()]; if (!any) continue; V more = V::list(); for (auto& k : off.items()) hot = hot || name == group(k.s()); if (hot && simple) { more = V::list({name == "CPU" ? "c_use" : name == "GPU" ? "g_use" : "r_use"}); if (name != "RAM") more.push(name == "CPU" ? "c_temp" : "g_temp"); for (auto& k : off.items()) if (name == group(k.s())) more.push(k); }
            V rows = V::list(); for (auto& it : g[1].items()) { QString k = it[0].s(); if (!show[k] && !(more.contains(it[0]) && texts.has(k) && text(k) != "--")) continue; if (k == "graph") { graph = true; continue; } QString t = text(k); if (k == "g_hot" && t == "--") continue; t = dash(t); V p = parts(k, t); rows.push(V::map({{"key", k}, {"label", it[1]}, {"text", t}, {"tag", p[0]}, {"value", p[1]}, {"unit", p[2]}, {"tone", tones.get(k.toUtf8(), "")}, {"off", off.contains(k == "r_amt" ? QString("r_use") : k)}})); }
            if (rows || graph) groups.push(V::map({{"name", name}, {"color", colors.get(name.toUtf8(), "#ffffff")}, {"items", rows}, {"graph", graph}}));
        }
        V card = V::map(), tints = V::map(), sorted = off; for (auto& k : cardKeys().items()) if (!k.is("graph")) card.set(k.s(), dash(text(k.s()))); card.set("game", !rxHas(text("fps"), "N/A|--|—", false)).set("reads", counts); for (const char* k : {"GPU", "CPU", "RAM"}) if (colors[k]) tints.set(k, colors[k]); std::sort(sorted.own().begin(), sorted.own().end(), [](const V& a, const V& b) { return a.s() < b.s(); });
        const V& gr = texts["__graph"]; return V::map({{"groups", groups}, {"graph", gr}, {"card", card}, {"simple", simple}, {"off", sorted}, {"tones", tones}, {"tints", tints}, {"graph_gap", texts.get("__graph_gap", 0.0)}, {"graph_ms", texts.get("__graph_ms", 0.0)}});
    }
    // ---- samples
    static V sampleSnap() { double G = 1073741824; return V::map({{"g_use", 62}, {"g_temp", 68}, {"g_hot", 79}, {"g_pow", 115}, {"g_clk", 2310}, {"g_mem", V::list({5.9, 12})}, {"c_use", 35}, {"c_temp", 71}, {"c_pow", 58}, {"c_clk", 4200}, {"c_approx", false}, {"vm", V::map({{"percent", 31}, {"used", 9.8 * G}, {"total", 32 * G}})}, {"sw", V::map({{"percent", 12}, {"used", 1.9 * G}, {"total", 16 * G}})}, {"net_down", 1.2 * 1048576}, {"net_up", 180 * 1024}}); }
    static double wave(double t, double s) { return .50 * std::sin(6.3 * (1.3 * t + s)) + .28 * std::sin(6.3 * (3.4 * t + 2.1 * s)) + .14 * std::sin(6.3 * (8.7 * t + .7 * s)) + .08 * std::sin(6.3 * (19.1 * t + s)); }
    struct Sample { const char* key; double value, swing; }; static const Sample* sample(const QString& k, int* at = 0) { static const Sample s[] = {{"fps", 144, 13}, {"ft", 6.9, 1.1}, {"g_temp", 68, 4}, {"g_hot", 79, 5}, {"c_temp", 71, 8}, {"g_use", 62, 12}, {"c_use", 35, 12}, {"r_use", 31, 2}, {"g_pow", 115, 14}, {"c_pow", 58, 10}, {"CPU", 2400, 160}, {"GPU", 2700, 190}}; for (int i = 0; i < 12; ++i) if (k == s[i].key) { if (at) *at = i; return &s[i]; } return s; }
    static V sampleLine(const QString& key, int n) { int at = 0; const Sample* s = sample(key, &at); if (key == "ft") at = 0; double shift = .17 * (1 + at), end = wave(1, shift); V::List out; for (int i = 0; i < n; ++i) { double t = double(i) / std::max(1, n - 1), w = wave(t, shift) - end; if (key == "fps" || key == "ft") w -= 1.6 * std::exp(-std::pow((t - .58) / .018, 2)); out.push_back(s->value + s->swing * (key == "ft" ? -w : w)); } return V::list(std::move(out)); }
    static V sampleFrames(double secs = 2.4) { V::List out; double at = 0; while (at < secs * 1000) { int i = (int)out.size(); double t = at / (secs * 1000), ms = 6.9 + 1.4 * wave(t * 1.6, .3) + (i % 3 == 0 ? .35 : -.15); if (i == 96 || i == 97 || i == 214) ms += 4.2; out.push_back(py::round(ms, 2)); at += ms; } return V::list(std::move(out)); }
    // {minimal, alert, custom, card, idle}
    static V sampleBars(const V& s, const V& colors, bool counts) {
        V t = fromSnap(sampleSnap(), s["net_unit"].is("bits")); auto put = [](V& m, const char* k, const char* x) { m.set(k, V::list({x, V()})); }; put(t, "fps", "144"); put(t, "avg", "Avg 139"); put(t, "low", "1%Low 118"); put(t, "ft", "6.9ms"); put(t, "fans", "CPU 2400 · GPU 2700 rpm"); V frames = sampleFrames();
        auto view_ = [&](const V& show, bool simple) { V x = t; x.set("__graph", show["graph"] ? frames : V()); return view(s["order"], x, show, V::list(), simple, colors, counts); }; V own = s["show"]; if (Presets::current(s) != "custom" && s["ov_custom"]) own.update(s["ov_custom"]);
        V rest = t; put(rest, "fps", "N/A"); put(rest, "g_use", "4%"); put(rest, "c_use", "12%"); put(rest, "g_temp", "41°C"); put(rest, "c_temp", "48°C"); V idle = view(s["order"], rest, cardShow(), V::list(), false, colors, true), simple = Presets::simpleShow().set("low", true), hot = t; put(hot, "c_use", "92%"); put(hot, "c_temp", "88°C");
        return V::map({{"minimal", view_(simple, true)}, {"alert", view(s["order"], hot, simple, V::list({"c_temp"}), true, colors, counts)}, {"custom", view_(own, false)}, {"card", view_(cardShow(), false)}, {"idle", idle}});
    }
    static V sampleHud(const V& s, double fanFull) {
        bool real = s["hud_window"] == V(0); int n = real ? int(6 / Lines::SLOT) : 60; V th = Hud::theme(s["hud_theme"]), items = V::list(); const V& col = th[3]; int i = 0;
        for (auto& k : s["hud_items"].items()) {
            const V& d = Hud::T()["items"][k.s()]; V it = V::map({{"key", k}, {"title", d[0]}, {"unit", d[1]}, {"color", col[i % col.size()]}, {"late_ms", 0.0}}), lines = V::list(), seen = V::list(); bool fans = k.is("fans");
            if (fans) { int j = 0; for (const char* f : {"CPU", "GPU"}) { lines.push(V::map({{"name", f}, {"series", sampleLine(f, n)}, {"color", col[(i + j++) % col.size()]}, {"text", fx(sample(f)->value)}})); } it.set("text", "2700"); } else { lines.push(V::map({{"series", sampleLine(k.s(), n)}})); it.set("text", fx(sample(k.s())->value, k.is("ft"))); }
            for (auto& l : lines.items()) for (auto& v : l["series"].items()) seen.push(v); double floor = k.is("fps") ? 60 : k.is("ft") ? 20 : k.in({"g_pow", "c_pow"}) ? 40 - 10 * k.is("c_pow") : 10; it.set("series", lines[0]["series"]).set("max", d[2] ? d[2] : fans ? V(std::max(fanFull, Lines::niceMax(seen, .1))) : V(Lines::niceMax(seen, floor))); if (lines.size() > 1) it.set("lines", lines); items.push(it); ++i;
        }
        return V::map({{"items", items}, {"accent", th[2]}, {"realtime", real}, {"points", n}, {"extra", 0}, {"end_ms", 0.0}, {"slot_ms", 1000.0}, {"delay_ms", 0.0}});
    }
};

// ---- the rows of the Hardware page: [head, title], [row, label, text(, colour)], [bar, label, text, share]
// f: what is known now {snap, cpu_name, info (Facts, with nvidia + ready), gpu_name, vendor, laptop.., cpu_stale, cpu_ok, gpu_stale, gpu_type, loading, driver, admin, drives, sensors, battery, net {total, items}, fans, board}
struct Rows {
    static V head(const QString& t) { return V::list({"head", t}); } static V row(const QString& a, const V& b) { return V::list({"row", a, b}); } static V row(const QString& a, const V& b, const V& c) { return V::list({"row", a, b, c}); }
    static constexpr const char* STOPPED = "not known (the sensor does not answer right now)";
    static QString cpuHint(const V& f) { return f["cpu_stale"] ? STOPPED : f["cpu_ok"] && !f["driver"] ? "not known (PawnIO is not installed)" : !f["cpu_ok"] && f["loading"] ? "reading..." : !f["cpu_ok"] ? "not known (the sensor reader did not start)" : "n/a"; }
    static V processor(const V& f) {
        const V &s = f["snap"], &inf = f["info"]; QString name = f["cpu_name"] ? f["cpu_name"].s() : inf["cpu_registry"] ? inf["cpu_registry"].s() : "Unknown", low = name.toLower(), g = f["gpu_name"].s(), gl = g.toLower(); auto n = [&](const char* k) { return s[k].num(); }; auto v = [&](const char* k, const char* u) { return fmtValue(n(k), 0, u); };
        QString drv = inf["nvidia"] ? inf["nvidia"].s() + " (NVIDIA)" : inf["gpu_drivers"] ? (inf["gpu_drivers"][0][1] ? inf["gpu_drivers"][0][1].s() : "n/a") : !inf["ready"] ? "reading..." : "n/a"; const V& ven = f["vendor"]; const V& ct = s["c_temp"]; const V& cp = s["c_pow"];
        V r = V::list({head("CPU"), row("Model", name), row("Vendor", low.contains("intel") ? "Intel" : low.contains("amd") || low.contains("ryzen") ? "AMD" : "Unknown"), row("Cores", QString::number(f["cores"].whole())), row("Threads", QString::number(f["threads"].whole())), row("Usage", v("c_use", " %")), row("Temperature", ct.none() ? cpuHint(f) : fx(ct.num()) + " °C", Limits::temp(ct.num())),
            row("Clock", v("c_clk", " MHz") + (s["c_clk"] && s["c_approx"] ? " (Windows value)" : "")), row("Power", cp.none() ? cpuHint(f) : fx(cp.num()) + " W"), head("GPU"), row("Vendor", ven.is("nvidia") ? "NVIDIA" : ven.is("amd") ? "AMD" : f["gpu_type"].s().endsWith("Intel") ? "Intel" : "Unknown"),
            row("Model", !g.isEmpty() ? prettyName(g) + (gl.contains("laptop") ? " Laptop" : "") : inf["gpu_drivers"] ? inf["gpu_drivers"][0][0].s() : "Not detected"), row("Driver", drv), row("Usage", v("g_use", " %")), row("Temperature", s["g_temp"].none() && f["gpu_stale"] ? QString(STOPPED) : v("g_temp", " °C"), Limits::temp(n("g_temp"), "gpu")),
            row("Hot spot", s["g_hot"].none() ? QString("n/a (not reported by this card)") : v("g_hot", " °C"), Limits::temp(n("g_hot"), "hot")), row("Clock", v("g_clk", " MHz")), row("Power", v("g_pow", " W"))});
        const V& m = s["g_mem"]; r.push(row("VRAM", m ? fx(m[0].num(), 1) + " / " + fx(m[1].num(), 1) + " GB" : QString("n/a"))); if (!s["g_fan"].none()) r.push(row("Fan", fx(n("g_fan")) + " %")); return r;
    }
    static V memory(const V& f) {
        const V &vm = f["snap"]["vm"], &sw = f["snap"]["sw"]; V r = V::list({head("Memory (RAM)")}); if (!vm.none()) { r.push(row("Total", fmtSize(vm["total"].num()))).push(row("Used", fmtSize(vm["used"].num()))).push(row("Free", fmtSize(vm["available"].num()))).push(V::list({"bar", "Usage", fx(vm["percent"].num()) + " %", vm["percent"].num() / 100})); }
        if (!sw.none()) r.push(row("RAM reserve on the drive (page file)", !sw["total"] ? QString("off") : fmtSize(sw["used"].num()) + " of " + fmtSize(sw["total"].num()))); return r;
    }
    static bool strip(QString& s, QChar c) { while (s.endsWith(c)) s.chop(1); return true; }
    static V storage(const V& f) {
        V r = V::list({head("Storage")}); if (!f["drives"]) r.push(row("Drives", "n/a")); for (auto& d : f["drives"].items()) { QString n = d["mount"].s(); strip(n, '\\'); if (d["label"]) n += "  " + d["label"].s(); V k = Facts::diskFor(f["info"], d["mount"].s()); QString kind = k ? Facts::diskKind(k) : ""; r.push(V::list({"bar", n + " (" + d["fs"].s() + (kind.isEmpty() ? "" : " · " + kind) + ")", fmtSize(d["used"].num()) + " used · " + fmtSize(d["free"].num()) + " free of " + fmtSize(d["total"].num()), d["pct"].num() / 100})); }
        r.push(row(" ", " ")).push(head("Drive health")); const V& disks = f["info"]["disks"]; if (!disks) return r.push(row("Drives", f["info"]["ready"] ? "not known (Windows did not answer)" : "reading...")); static const char* wear[] = {"remaining", "life", "spare", "percentage used", "wear", "written", "read", "power on", "power cycle"}; int n = 0;
        for (auto& d : disks.items()) {
            if (n++ == 6) break; QString kind = Facts::diskKind(d), name = d["name"].s(), low = name.toLower(), h = d["health"] ? d["health"].s() : "unknown"; r.push(row(py::cut(name, 26) + (kind.isEmpty() ? "" : " (" + kind + ")"), h, h == "Healthy" ? V("#3ddc84") : h == "Warning" ? V("#ffd400") : h == "Unhealthy" ? V("#ff3b30") : V())); if (d["state"] && !d["state"].in({"OK", "Unknown"})) r.push(row("  Status", d["state"], "#ffd400")); int shown = 0;
            for (auto& x : f["sensors"].items()) if (x[0].is("Storage") && !name.isEmpty()) { QString hw = x[1].s().toLower(), sn = x[3].s().toLower(); if (!hw.contains(low) && !low.contains(hw)) continue; bool t = x[2].is("Temperature"), w = t; for (auto q : wear) w = w || sn.contains(q); if (!w) continue; r.push(row("  " + py::cut(x[3].s(), 26), fx(x[4].num()) + unit(x[2].s()), t ? V(Limits::temp(x[4].num(), "drive")) : V())); ++shown; } if (!shown) r.push(row("  Wear / SMART", "this drive does not say"));
        } return r;
    }
    static QString unit(const QString& t) { return t == "Temperature" ? " °C" : t == "Fan" ? " RPM" : t == "Voltage" ? " V" : t == "Control" || t == "Level" || t == "Load" ? " %" : t == "Power" ? " W" : t == "Clock" ? " MHz" : t == "Current" ? " A" : ""; }
    static QString both(const V& d, const V& u) { return QString::fromUtf8("↓ ") + fmtRate(d.num()) + QString::fromUtf8("   ↑ ") + fmtRate(u.num()); }
    static V network(const V& f) {
        const V &t = f["net"]["total"], &its = f["net"]["items"]; V r = V::list({head("Network"), row("Total", both(t[0], t[1]))}), real = V::list(); for (auto& x : its.items()) if (x[4]) real.push(x); int hidden = real ? its.size() - real.size() : 0; if (!its) r.push(row("Interfaces", "none connected"));
        for (auto& x : (real ? real : its).items()) r.push(head(py::cut(x[0].s(), 36) + "  (" + (x[1] ? QString::number(x[1].whole()) + " Mbit/s" : QString("connection speed not known")) + ")")).push(row("Speed", both(x[2], x[3]))); if (hidden) r.push(head("Other adapters")).push(row("VPN and other virtual ones", QString::number(hidden) + " (not listed)")); return r;
    }
    static V batteryPct(const V& b) { double p = b["percent"].num(); return p >= 0 && p <= 100 ? b["percent"] : V(); }
    static QString batteryHealth(const V& f) { const V& w = f["info"]["battery_wmi"]; if (w && w[0].num() > 0) return fx(w[1].num() / w[0].num() * 100) + " % of design capacity"; for (auto& x : f["sensors"].items()) if (x[0].is("Battery") && x[3].s().contains("Degradation")) return fx(100 - x[4].num()) + " % of design capacity"; return f["info"]["ready"] ? "n/a" : "reading..."; }
    static V sensors(const V& f) {
        V r = V::list({head("Battery")}); const V &b = f["battery"], &data = f["sensors"]; if (b.none()) r.push(row("Battery", "none detected")); else { V p = batteryPct(b); bool on = bool(b["plugged"]); qint64 left = b["secs"].whole(-1); r.push(V::list({"bar", "Charge", (p.none() ? QString("--") : fx(p.num()) + " %") + " (" + (on ? p.num(0) < 100 ? "charging" : "fully charged" : "on battery") + ")" + (!on && left >= 0 ? QString::fromUtf8(" · ") + QString::number(left / 3600) + "h " + QString::number(left % 3600 / 60) + "m left" : QString()), p.num(0) / 100})).push(row("Health", batteryHealth(f))); }
        r.push(head("Fans and sensors")); const V& fan = f["snap"]["g_fan"]; if (!fan.none()) r.push(row("GPU fan", fx(fan.num()) + " %")); int shown = 0; for (auto& x : data.items()) if (x[2].is("Fan")) { r.push(row(py::cut(x[3].s(), 28), fx(x[4].num()) + " RPM")); ++shown; } if (!shown) for (auto& x : f["fans"].items()) { r.push(row(py::cut(x[0].s(), 28), x[1].none() ? QString("--") : fx(x[1].num()) + " RPM")); ++shown; }
        if (!shown && fan.none()) r.push(row("Fans", "not known (this PC does not tell)")); V board = V::list(); for (auto& x : data.items()) if (x[0].in({"Motherboard", "SuperIO", "EmbeddedController", "Cooler"})) board.push(x);
        auto some = [&](const V& from, const char* type, int most, auto put) { for (auto& x : from.items()) if (x[2].is(type) && most-- > 0) r.push(put(x)); }; some(board, "Temperature", 5, [](const V& x) { return row("Board · " + py::cut(x[3].s(), 24), fx(x[4].num()) + " °C", Limits::temp(x[4].num(), "board")); }); V st = V::list(); for (auto& x : data.items()) if (x[0].is("Storage")) st.push(x);
        some(st, "Temperature", 4, [](const V& x) { return row("Drive · " + py::cut(x[1].s(), 18), fx(x[4].num()) + " °C", Limits::temp(x[4].num(), "drive")); }); some(board, "Voltage", 4, [](const V& x) { return row("Voltage · " + py::cut(x[3].s(), 22), fx(x[4].num(), 2) + " V"); }); if (!board) r.push(row("Motherboard sensors", QString("n/a (") + (f["admin"] ? "not supported on this PC" : "open as administrator") + ")")); return r;
    }
    static V system(const V& f, const QString& version) {
        const V& inf = f["info"]; QString g = f["gpu_name"].s(); V gpus = inf["gpu_drivers"] ? inf["gpu_drivers"] : g.isEmpty() ? V::list() : V::list({V::list({prettyName(g), ""})}); auto or_ = [](const V& a, const V& b, const char* c) { return a ? a : b ? b : V(c); };
        V r = V::list({head("Windows"), row("Version", or_(inf["windows"], V(), inf["ready"] ? "n/a" : "reading...")), row("Administrator rights", f["admin"] ? "yes" : "no"), head("Hardware"), row("CPU", or_(f["cpu_name"], inf["cpu_registry"], "n/a")), row("Motherboard", or_(f["board"], V(), "n/a"))}); int i = 0;
        for (auto& x : gpus.items()) { if (i++ == 3) break; r.push(row("GPU " + QString::number(i), py::cut(x[0].s(), 40))).push(row("  driver", or_(x[1], x[0].s().toLower().contains("nvidia") ? inf["nvidia"] : V(), "n/a"))); } if (inf["nvidia"]) r.push(row("NVIDIA driver", inf["nvidia"]));
        return r.push(row("PawnIO (reads the sensors)", f["driver"] ? "installed" : "missing")).push(head("Lmonitor")).push(row("Version", version));
    }
    static V tab(int i, const V& f, const QString& version) { switch (i) { case 0: return processor(f); case 1: return memory(f); case 2: return storage(f); case 3: return network(f); case 4: return sensors(f); default: return system(f, version); } }
    // two columns of sections [{title, rows: [{kind, a, b, c}]}] of about the same height
    static V sections(const V& rows) { V r = V::list(); for (auto& x : rows.items()) { if (x[0].is("head")) { r.push(V::map({{"title", py::toStr(x[1])}, {"rows", V::list()}})); continue; } if (!r.size()) r.push(V::map({{"title", ""}, {"rows", V::list()}})); r.own().back().at("rows").push(V::map({{"kind", x[0]}, {"a", py::toStr(x[1])}, {"b", x.size() > 2 ? py::toStr(x[2]) : ""}, {"c", x[3]}})); } return r; }
    static V columns(const V& rows) { V c[2] = {V::list(), V::list()}; int h[2] = {}; for (auto& s : sections(rows).items()) { int i = h[0] <= h[1] ? 0 : 1; c[i].push(s); h[i] += s["rows"].size() + 2; } return V::list({c[0], c[1]}); }
};

// ---- why a reading shows "--", and the fix when there is one
struct Missing {
    static constexpr const char* PAWNIO_URL = "https://github.com/namazso/PawnIO.Setup/releases";
    static V driver() { static std::mutex m; static V val; static double at = 0; std::lock_guard g(m); double now = steady(); if (at && now - at < 10) return val; HKEY k; LONG e = RegOpenKeyExW(HKEY_LOCAL_MACHINE, L"SYSTEM\\CurrentControlSet\\Services\\PawnIO", 0, KEY_READ, &k); if (!e) RegCloseKey(k); val = !e ? V(true) : e == ERROR_FILE_NOT_FOUND ? V(false) : V(); at = now; return val; }
    static QString cause(const QString& kind, const V& f) {
        if (kind == "cpu" || kind == "fan") return f["loading"] ? "reading" : kind == "cpu" && f["safe"] ? "safe" : !f["admin"] ? "admin" : f["driver"].isBool() && !f["driver"] ? "pawnio" : !f["lib"] ? "library" : f["stale"] ? "stopped" : "unsupported";
        if (kind == "gpu") return f["stale"] ? "stopped" : !f["gpu_vendor"].is("nvidia") && !f["admin"] ? "admin" : "unsupported"; if (kind != "fps") return "unsupported"; return !f["admin"] ? "admin" : f["fps_file"].isBool() && !f["fps_file"] ? "presentmon_file" : !f["fps_alive"] ? "presentmon" : !f["game"] ? "nogame" : "unsupported";
    }
    static V why(const QString& kind, const V& f) {
        static const QHash<QString, QString> t{{"reading", "Lmonitor has just started and is still reading. Wait a few seconds."}, {"safe", "Paused while a game with anti-cheat is open. It comes back when you close the game."}, {"admin", "Windows only gives this number to a program opened as administrator."}, {"pawnio", "A small helper (PawnIO) is not installed. Lmonitor needs it to read the processor's temperature."}, {"library", "The part that reads the temperatures did not start. Opening Lmonitor again usually fixes it."}, {"stopped", "The sensor does not answer right now. The number comes back by itself."}, {"unsupported", "This PC does not give this number. There is nothing to fix."},
            {"presentmon_file", "The part that counts FPS (PresentMon) is missing. Install Lmonitor again to put it back."}, {"presentmon", "The part that counts FPS (PresentMon) is not running."}, {"nogame", "No game is open. FPS shows as soon as you play."}}; QString c = cause(kind, f); return V::map({{"cause", c}, {"text", t[c]}, {"fix", c == "admin" || c == "pawnio" || c == "presentmon" ? c : ""}});
    }
    static QString state(const QString& kind, const V& why, bool reads) { const V& c = why["cause"]; return reads || (kind == "fps" && c.in({"nogame", "unsupported"})) ? "ok" : c.is("reading") ? "wait" : "missing"; }
};
