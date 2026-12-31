// The live readings of the window put together: one reading a second for every page, four a second for the moving charts, the parts of the PC and what
// Home shows (the reading side of lmonitor/backend.py). Works on its own threads; the settings it needs are a copy (config), never the window's own.
#pragma once
#include "alerts.h"
#include "names.h"
#include "net.h"

struct Engine {
    // ---- the settings, as the window last published them; and the way back to the window's thread
    std::mutex cfgLock; V cfg_ = Settings::defaults(); QString cfgGame; void config(const V& d, const QString& game) { std::lock_guard g(cfgLock); cfg_ = d; cfgGame = game; } V cfg() { std::lock_guard g(cfgLock); return cfg_; } QString gameOn() { std::lock_guard g(cfgLock); return cfgGame; }
    std::function<void(std::function<void()>)> ui = [](std::function<void()> f) { f(); }; std::function<void(const QString&, const QString&)> learned;      // a game's own name was read

    Card card; Library lib; Facts facts; NetSpeed net; NetUsage usage; Fps fps; Alerts alerts; DriveHeat heat; CpuLoad load, quickLoad; GraphHistory hist{Lines::hudKeys(), 330};
    Reader rCard{[this] { readCard(); }, 1, "gpu sensors"}, rNet{[this] { net.read(); }, 1, "network"}, rSens{[this] { readSensors(); }, 2, "board sensors"}, rPlan{[this] { V p = Power::mode(); std::lock_guard g(cs); plan_ = p["plan"].s(); }, 300, "power plan"}, rSafe{[this] { QString f; if (Safe::running(f)) { std::lock_guard g(cs); safeFound = f; } }, 5, "safe mode scan"};
    std::atomic<double> interval = 1; std::atomic<bool> idle = false, yourpcOpen = false, ramOpen = false, graphFast = false, graphAway = false, safeActive = false, coolingRuns = false; std::string lastError;

    struct Power {                              // {plan, slider, mode}: two small calls, no program is started
        static V mode() { V o = V::map({{"plan", ""}, {"slider", ""}, {"mode", ""}}); GUID* g = 0; if (PowerGetActiveScheme(0, &g) == 0 && g) { wchar_t b[256] = L""; DWORD n = sizeof b; if (PowerReadFriendlyName(0, g, 0, 0, (UCHAR*)b, &n) == 0) o.set("plan", QString::fromWCharArray(b).trimmed().left(60)); LocalFree(g); }
            typedef DWORD(WINAPI * F)(GUID*); static F f = (F)(void*)GetProcAddress(LoadLibraryExW(L"powrprof.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "PowerGetEffectiveOverlayScheme"); GUID w = {}; if (f && f(&w) == 0) { QString s = w.Data1 == 0x961CC777 ? "saver" : w.Data1 == 0xDED574B5 ? "best" : ""; o.set("slider", s).set("mode", !s.isEmpty() ? s : w.Data1 == 0 ? "balanced" : ""); } return o; }
        static V onBattery() { SYSTEM_POWER_STATUS s; return GetSystemPowerStatus(&s) && s.ACLineStatus < 2 ? V(s.ACLineStatus == 0) : V(); }
    };

    void open() { card.open(); alerts.fromCore(Core::warnings()); }
    void close() { Reader::stopped = true; facts.quit = true; fps.stop(); lib.stop(); }

    // ---- the parts one by one
    Card::Now gpu(bool fast = false) {          // the newest values; what NVIDIA's driver leaves out for a while the sensor library may know
        Card::Now n; if (card.ok) { rCard.poke(fast ? Lines::PERIOD : 0); if (!rCard.stale()) { std::lock_guard g(cs); n = cardNow; } } else lib.want(Library::GPU); bool lost = card.ok && rCard.runs > 3 && !rCard.stale() && (isnan(n.use) || isnan(n.temp) || isnan(n.watt) || isnan(n.clk) || isnan(n.used)); if (!fast) gaps = lost ? gaps + 1 : 0; if (card.ok && gaps > 5) lib.want(Library::GPU);
        if (!card.ok || (gaps > 5 && !fast)) { Card::Now l = lib.gpu(); for (auto k : {&Card::Now::use, &Card::Now::temp, &Card::Now::watt, &Card::Now::clk, &Card::Now::used, &Card::Now::total}) if (isnan(n.*k)) n.*k = l.*k; if (!card.ok) n.hot = l.hot; } return n;
    }
    QString gpuName() { return card.ok ? card.name : lib.gpuName(); } QString gpuVendor() { if (card.ok) return "nvidia"; QString t = lib.gpuType(); return t.endsWith("Nvidia") ? "nvidia" : t.endsWith("Amd") ? "amd" : "other"; } bool gpuStale() { return card.ok && rCard.stale(); }
    V cpuNames() { V r = facts.get("cpu_registry"); return r ? r : V(Layout::cpuRegistry()); } QString cpuName() { static const QString n = Layout::cpuRegistry().trimmed(); return n; }
    bool cpu(double out[3]) { bool ok = Core::processor(out); if (!ok) out[0] = out[1] = out[2] = NAN; else cpuSeen = steady(); return ok; } bool cpuOk() { return cpuSeen > 0; } bool cpuStale() { return cpuSeen > 0 && steady() - cpuSeen > 10; } bool loading() { return cpuSeen == 0 && steady() - born < 20; }
    static double windowsClock() { struct P { ULONG n, max, now, limit, idleMax, idle; }; std::vector<P> p(Pc::threads()); return CallNtPowerInformation(ProcessorInformation, 0, 0, p.data(), ULONG(p.size() * sizeof(P))) == 0 && !p.empty() && p[0].now ? p[0].now : NAN; }
    // every reading of the board, the drives and the battery: [[kind, device, type, name, value]], and when it was taken
    V sensors(double* at = 0, bool fast = false) { rSens.poke(fast ? 1 : 0); std::lock_guard g(cs); if (at) *at = sensAt; return sens; }
    void extras() { lib.want(Library::ALL); }   // a page shows them: the sensor library comes (39 MB, only as long as somebody looks)
    // A laptop whose fans the ASUS driver tells needs nothing more from the library on Home; every other PC does (its fans)
    bool spare() { V l = layoutNow(); return l["kind"].is("laptop") && !Asus::fans().empty(); }

    // ---- one reading for every page (Telemetry.sample + Backend.sample)
    V snap() { std::lock_guard g(cs); return snap_; } double snapAt() { std::lock_guard g(cs); return snapT; }
    void sample() {
        facts.start([this] { return card.driver; }); if (!safeActive && !spare() && steady() - born > 5) { V l = layoutNow(); if (l["ready"] && !idle) extras(); } lib.safe = safeActive.load(); lib.step(); double c[3]; bool have = cpu(c), about = false; Card::Now g = gpu(); rNet.poke(); if (rNet.stale()) net.clear(); V t = net.total();
        if (isnan(c[2])) { c[2] = windowsClock(); about = !isnan(c[2]); } (void)have; { std::lock_guard l(cs); double now = steady(); if (now - volAt > 5 || !volAt) { volAt = now; vol = Pc::volumes(); } }
        V vm = memory(), s = V::map({{"g_use", V::opt(g.use)}, {"g_temp", V::opt(g.temp)}, {"g_pow", V::opt(g.watt)}, {"g_clk", V::opt(g.clk)}, {"g_mem", isnan(g.used) || !(g.total > 0) ? V() : V::list({g.used, g.total})}, {"g_fan", V::opt(g.fan)}, {"g_hot", V::opt(g.hot)}, {"c_use", load.read()}, {"c_temp", V::opt(c[0])}, {"c_pow", V::opt(c[1])}, {"c_clk", V::opt(c[2])}, {"c_approx", about}, {"vm", vm}, {"sw", swap()}, {"r_use", vm["percent"]}, {"net_down", t[0]}, {"net_up", t[1]}});
        { std::lock_guard l(cs); snap_ = s; snapT = steady(); ++snapNo; } double gf = gameFps(); lastGameFps = gf; if (sampled) sampled(s, gf);
        double slow = idle && isnan(gf) ? 3.5 : 1; rNet.period = slow; rCard.period = slow; V S = cfg();
        if (S["alerts_on"]) { alerts.configure(S["alerts_off"], S["alert_cpu"], S["alert_gpu"]); double f = NAN; for (auto& d : volumes().items()) if (d["total"].num() > 8.0 * 1073741824) f = std::isnan(f) ? d["free"].num() / d["total"].num() : std::min(f, d["free"].num() / d["total"].num()); alerts.driveFree = f; alerts.battHealth = battHealth().num(); alerts.check(s, gf, heldBack().first == 1); }
        if (!idle) { double at; V f = fanList(false, &at); if (at > graphFanAt) { V m = V::map(); double top = 0; for (auto& x : f.items()) if (!x[1].none()) { m.set(x[0].s(), x[1].num()); top = std::max(top, x[1].num()); } if (m) { graphFanAt = at; std::lock_guard l(cs); fanTop = std::max(fanTop, top); fanWait = m; } } }
        if (!graphFast) tick(.4);
    }
    std::function<void(const V&, double)> sampled;      // the cooling test and its check before it get every reading
    static V memory() { auto m = Pc::mem(); double used = double(m.ullTotalPhys - m.ullAvailPhys); return V::map({{"percent", Pc::pct((qint64)used, (qint64)m.ullTotalPhys)}, {"used", (qint64)used}, {"total", (qint64)m.ullTotalPhys}, {"available", (qint64)m.ullAvailPhys}}); }
    static V swap() { auto m = Pc::mem(); qint64 total = std::max<qint64>(0, (qint64)m.ullTotalPageFile - (qint64)m.ullTotalPhys), used = 0; if (total) { used = std::clamp<qint64>(qint64(pageUse() / 100 * total), 0, total); } return V::map({{"percent", total ? V(Pc::pct(used, total)) : V(0.0)}, {"used", used}, {"total", total}}); }
    static double pageUse() {                   // % of the page file in use (what psutil asks: the "Paging File" counter), from the kernel's own list
        static auto ask = (LONG(WINAPI*)(ULONG, void*, ULONG, ULONG*))(void*)GetProcAddress(GetModuleHandleW(L"ntdll"), "NtQuerySystemInformation"); alignas(8) char b[4096]; ULONG n = 0; if (ask(18, b, sizeof b, &n)) return 0; double all = 0, use = 0; for (char* p = b;;) { ULONG v[4]; memcpy(v, p, 16); all += v[1]; use += v[2]; if (!v[0]) break; p += v[0]; } return all ? 100 * use / all : 0;
    }
    V volumes() { std::lock_guard g(cs); return vol; }
    std::pair<int, int> heldBack() { std::lock_guard g(cs); return {cardNow.heat, cardNow.plim}; }      // the card's clock: held back by heat, by the power limit (1, 0, -1 = not told)
    int cardLimit() { return card.limit(); } int cpuLimit() { return lib.cpuLimit(); }

    // every fan of this PC once, in a fixed order: [[name, rpm or nothing]]
    V fanList(bool fast = false, double* at = 0) {
        double now = wall(); { std::lock_guard g(cs); if (now - flAsked < .2) { if (at) *at = flAt; return fl; } flAsked = now; } double t; V s = sensors(&t, fast), out = V::list(), gpus = V::list(); if (!t) t = now; std::lock_guard g(fanLock);
        for (auto& c : Ident::channels(s, fanMemo).items()) if (c["confirmed"] && c["dup_of"].none()) out.push(V::list({c["name"], c["state"].is("unreadable") ? V() : c["rpm"]}));
        for (auto& x : s.items()) if (x[2].is("Fan") && x[0].s().startsWith("Gpu")) { if (x[4].num(0) > 0) gpuFans.insert(x[3].s()); if (gpuFans.contains(x[3].s())) gpus.push(x[4].none() ? V() : V((qint64)py::round(x[4].num()))); } int i = 0; for (auto& r : gpus.items()) { ++i; out.push(V::list({gpus.size() > 1 ? QString("GPU fan %1").arg(i) : QString("GPU fan"), r})); }
        bool asus = false; if (!out) { for (auto& x : Asus::read().items()) out.push(V::list({x[0].s() + " fan", x[1]})); asus = bool(out); if (asus) t = now; } std::lock_guard h(cs); fl = out; flAt = t; flAsus = asus; if (at) *at = t; return out;
    }
    std::function<double()> fansBefore;         // the fastest the fans have been in the saved cooling tests (asked once)
    double fanFull() {                          // the top of every fan chart: the usual full speed, or more when these fans were seen faster
        bool laptop; double top; { std::lock_guard g(cs); if (!fanAsked) { fanAsked = true; if (fansBefore) fanTop = std::max(fanTop, fansBefore()); fanLaptop = hasBattery_(); } const V& k = lay["kind"]; laptop = k.in({"laptop", "desktop"}) ? k.is("laptop") : fanLaptop; top = fanTop; } return std::max(laptop ? 6000.0 : 3000.0, std::ceil(std::floor(top) / 1000) * 1000);
    }
    bool hasBattery() { std::lock_guard g(cs); return hasBattery_(); }      // a laptop? (a desktop on a UPS also "has a battery" for Windows: the kind of PC is asked first)

    // ---- games
    double gameFps() { auto c = fps.current(); if (!c || Names::never(c.pid, c.name)) return NAN; auto s = fps.snapshot(); return s && s->fps ? s->fps : NAN; }
    V safeTick() {                              // every 5 s: does a game with anti-cheat run? -> changed?
        double now = steady(); if (safeT && now - safeT < 5) return false; safeT = now; QString mode = cfg()["safe_mode"].s(), g; if (mode == "auto") { rSafe.poke(); std::lock_guard l(cs); g = safeFound; } bool on = mode == "always" || !g.isEmpty(), was = safeActive; { std::lock_guard l(cs); safeGame = g; } safeActive = on; if (on) { lib.safe = true; lib.step(); } return on != was;
    }
    QString safeName() { std::lock_guard g(cs); return safeGame; }
    void ensureFps() { double now = steady(); if (!fps.alive() && now - fpsTry >= 10) { fpsTry = now; fps.start(); } if (fps.alive()) { if (!fpsOn) fpsOn = now; if (now - fpsOn >= 5) fpsOff = 0; } else { fpsOn = 0; if (!fpsOff) fpsOff = now; } }
    bool restartFps() { fpsTry = steady(); fps.stop(); fpsOff = 0; return fps.start(); }
    QString fpsNotice() { return !fpsOff || steady() - fpsOff < 15 ? QString() : Missing::cause("fps", V::map({{"admin", isAdmin()}, {"fps_file", true}, {"fps_alive", false}})); }
    // the running game whose own overlay settings are used: 1 = one began (its file's name in `name`), 2 = it ended, 0
    int gameTick(QString& name) {
        V S = cfg(); double now = steady(); if (game.pid) { if (Programs::lives(game.pid) && S["profiles_on"]) return 0; game = {}; return 2; } auto c = S["profiles_on"] ? fps.current() : Fps::Cur(); if (!c || Names::never(c.pid, c.name)) { cand = {}; return 0; }
        if (cand.pid != c.pid) { cand = c; candT = now; return 0; } if (now - candT < 6) return 0; { std::lock_guard g(cs); game = c; } cand = {}; name = c.name; return 1;
    }
    void gameOver() { std::lock_guard g(cs); game = {}; } Fps::Cur playing() { std::lock_guard g(cs); return game; } bool inGame() { return playing().pid || !std::isnan(gameFps()); }
    QString gameName(const QString& exe) {      // the person's own name for it, else its own name, else its file's
        V S = cfg(); QString low = exe.toLower(); V own = S["game_names"][low] ? S["game_names"][low] : S["game_titles"][low]; if (own) return own.s(); { std::lock_guard g(cs); if (titleTried.contains(low) || exe.isEmpty()) return Names::fileName(exe); titleTried.insert(low); }
        QString t = Names::title(Names::known(exe)); if (t.isEmpty()) return Names::fileName(exe); learnTitle(exe, t); return t;
    }
    void learnTitle(const QString& exe, const QString& t) { QString k = exe.toLower(); if (k.isEmpty() || t.isEmpty()) return; { std::lock_guard g(cfgLock); if (cfg_["game_titles"][k].is(t.toUtf8())) return; cfg_.at("game_titles").set(k, py::cut(t, 60)); } if (learned) learned(k, py::cut(t, 60)); }

    // ---- the moving charts: four readings a second while a page shows them, eight while a game's FPS is one of the lines
    bool fpsCharted() { return graphFast && cfg()["graph_lines"].contains("fps") && wall() - fpsSeen < 3; } double period() { return !graphFast || graphAway ? 1 : fpsCharted() ? .125 : Lines::PERIOD; }
    double tickAt() { return hudT; }
    bool tick(double least = NAN) {
        double now = wall(), p = period(); if (now - hudT < (std::isnan(least) ? p * .85 : least)) return false; double since = steady() - (hudT ? now - hudT : p); hudT = now; V live; int no; { std::lock_guard g(cs); live = snap_; no = snapNo; if (snapT && steady() - snapT > 6 + 2.5 * interval) { live = V::map(); hudLive = V::map(); } } bool fresh = no != hudSnap; hudSnap = no;
        V v = V::map(); for (const char* k : {"g_temp", "c_temp", "g_use", "c_use", "r_use", "g_pow", "c_pow", "net_down", "net_up", "g_hot"}) v.set(k, fresh ? live[k] : V());
        if (graphFast && (now - hudRest >= Lines::PERIOD * .85 || now < hudRest)) {
            hudRest = now; Card::Now g = gpu(true); V more = V::map({{"g_clk", V::opt(g.clk)}, {"g_mem", isnan(g.used) ? V() : V::list({g.used, g.total})}}); if (card.ok) v.set("g_use", V::opt(g.use)).set("g_temp", V::opt(g.temp)).set("g_pow", V::opt(g.watt)).set("g_hot", V::opt(g.hot));
            cpuTwo[1] = cpuTwo[0]; cpuTwo[0] = quickLoad.read(); v.set("c_use", std::isnan(cpuTwo[1]) ? cpuTwo[0] : (cpuTwo[0] + cpuTwo[1]) / 2); V m = memory(); v.set("r_use", m["percent"]); V n = netNow(); v.set("net_down", n[0]).set("net_up", n[1]); if (yourpcOpen) more.set("drives", disksNow()).set("ram_gb", m["used"].num() / 1073741824); std::lock_guard l(cs); fastMore = more;
        }
        auto st = fps.stats(since); v.set("fps", st ? V(st->first) : V()).set("ft", st ? V::opt(st->second) : V()); if (st) fpsSeen = now; V fans; { std::lock_guard g(cs); fans = fanWait; fanWait = V(); }
        if (graphFast) { double at; V f = fanList(true, &at); v.set("fans", f); fans = V(); if (at > hudFanAt) { hudFanAt = at; fans = V::map(); for (auto& x : f.items()) if (!x[1].none()) fans.set(x[0].s(), x[1].num()); } } hist.add(v, fans, now);
        std::lock_guard g(cs); V l = V::map(); for (auto& q : v.pairs()) l.set(q.first, !q.second.none() || fresh || q.first == "fps" || q.first == "ft" || q.first == "fans" ? q.second : hudLive[q.first]); hudLive = l; return true;
    }
    double slowLate() { return std::max(std::isnan(lastGameFps) ? 1.1 : 2.4, interval * 1.1); }      // readings that come once a second: their line is drawn this much later, so its end never jumps
    V graphs(int seconds) { return Lines::graphs(hist, seconds, interval, period(), slowLate(), fanFull(), wall()); }
    V liveView() { V o = Lines::live(hist, interval, slowLate(), wall()); return o.set("now", numbers()); }
    V numbers() {                               // the numbers of the window all together, once in every reading; the network every second
        double now = steady(); V f; { std::lock_guard g(cs); V l = hudLive; f = V::map(); for (auto& k : Lines::liveKeys()) f.set(k, l[k]); for (const char* k : {"g_pow", "c_pow", "g_hot"}) f.set(k, l[k]); V r = V::list(); for (auto& x : l["fans"].items()) if (!x[1].none()) r.push((qint64)py::round(x[1].num())); f.set("fans", r).set("c_clk", snap_["c_clk"]).update(fastMore); if (f["g_clk"].none()) f.set("g_clk", snap_["g_clk"]); }
        std::lock_guard g(numLock); bool same = held.size() == f.size(); for (auto& p : f.pairs()) same = same && held.has(p.first); if (!held || !same || now - heldT >= interval - .05) { held = f; heldT = now; } if (now - heldNet >= .95) { heldNet = now; held.set("net_down", f["net_down"]).set("net_up", f["net_up"]); } return held;
    }

    // ---- the parts of this PC: read once, kept on disk, read again after an update, a change of the memory or a week
    V layout() { bool ask = false; V l; { std::lock_guard g(cs); l = lay; } if (!l && !layBusy) { l = layLoad(); if (l) { { std::lock_guard g(cs); lay = l; } if (wall() - l["saved"].num(0) > 7 * 86400) relayout(); } else ask = true; } if (ask) layRead(); std::lock_guard g(cs); return lay ? lay : V::map({{"ready", false}}); }
    V layoutNow() { std::lock_guard g(cs); return lay; }
    void relayout() { if (layBusy) return; { std::lock_guard g(cs); if (lay) lay.set("again", true).set("refreshing", true); } layRead(); }
    QString version = "0";

    V live() {                                  // the numbers on the parts of the map: real readings or nothing, never a guess
        V s = snap(), sn = sensors(), L = layoutNow(), gfans = V::list(), temps = V::map(), bat = V::map(), psu, rate; { std::lock_guard g(fanLock); for (auto& x : sn.items()) {
            const QString &kind = x[0].s(), &name = x[1].s(), &type = x[2].s(), &what = x[3].s(); const V& v = x[4]; if (kind == "Psu") { psu = psuWith(psu, name, type, what, v); continue; } if (type == "Fan") { QString k = kind + "/" + name + "/" + what; if (v.num(0) > 0) fanMax.set(k, std::max(fanMax[k].num(0), v.num())); else if (!fanMax.has(k)) fanMax.set(k, 0); if (fanMax[k].num() > 0 && !v.none() && kind.startsWith("Gpu")) gfans.push((qint64)py::round(v.num())); }
            else if (kind == "Storage" && type == "Temperature") { if (!temps.has(name)) temps.set(name, v); } else if (kind == "Battery") { if (type == "Power" && !v.none()) rate = std::fabs(v.num()); else if (type == "Energy" && v) { QString l = what.toLower(); const char* k = l == "remaining capacity" ? "remaining_wh" : l == "fully-charged capacity" ? "full_wh" : l == "designed capacity" ? "design_wh" : 0; if (k) bat.set(k, py::round(v.num() / 1000, 1)); } else if (type == "Level" && what.toLower().contains("degradation") && !v.none()) bat.set("health", (qint64)py::round(100 - v.num())); } } }
        V fans = V::list(), names = V::list(), asus; V list = fanList(); bool own; { std::lock_guard g(cs); own = flAsus; } if (own) { asus = V::list(); for (auto& f : Asus::fans()) asus.push(QString(f.name)); } for (auto& x : list.items()) if (!x[1].none() && !(gfans && x[0].s().startsWith("GPU fan"))) { fans.push(x[1]); if (own) names.push(x[0].s().chopped(4)); }
        V census, channels; { std::lock_guard g(fanLock); census = Ident::fanCensus(asus, L["gpu"]["fans"], fanMax, (int)L["fans"]["acpi"].whole()); channels = Ident::channels(sn, mapMemo); }
        V free = V::map(), drives = V::map(), rates = diskRates(), info = facts.now(); for (auto& d : volumes().items()) { V n = info["letter_disk"][d["mount"].s().left(1).toUpper()]; if (!n.none()) free.set(py::toStr(n), free[py::toStr(n)].num(0) + d["free"].num() / 1073741824); } QStringList ids; for (auto& d : info["disks"].items()) { QString id = py::toStr(d["id"]); bool num; id.toInt(&num); if (num) ids << id; } V warm = heat.read(ids);
        for (auto& d : info["disks"].items()) { QString nm = d["name"].s(), id = py::toStr(d["id"]); V t = temps[nm]; if (t.none()) for (auto& p : temps.pairs()) if (!p.first.isEmpty() && (nm.contains(p.first) || p.first.contains(nm))) { t = p.second; break; } if (t.none()) t = warm[id][0]; const V& r = rates[id]; drives.set(id, V::map({{"temp", t}, {"free_gb", free[id]}, {"read", r[0]}, {"write", r[1]}, {"health", d["health"] ? d["health"] : V("")}})); }
        V b = Pc::battery(), battery; if (!b.none()) { bool plug = bool(b["plugged"]); battery = V::map({{"pct", Rows::batteryPct(b)}, {"plugged", plug}, {"rate_w", rate.none() ? V() : plug ? rate : V(-rate.num())}, {"secs_left", b["secs"].whole(0) > 0 ? b["secs"] : V()}, {"remaining_wh", bat["remaining_wh"]}, {"full_wh", bat["full_wh"]}, {"design_wh", bat["design_wh"]}, {"health", bat["health"]}}); }
        V cp = s["c_pow"], gp = s["g_pow"], m = net.mainAdapter(), today = usage.today(); auto held = heldBack(); const V& vm = s["vm"];
        return V::map({{"cpu", V::map({{"temp", s["c_temp"]}, {"use", s["c_use"]}, {"clock", s["c_clk"]}, {"approx", bool(s["c_approx"])}, {"power", cp}})}, {"gpu", V::map({{"temp", s["g_temp"]}, {"hot", s["g_hot"]}, {"use", s["g_use"]}, {"clock", s["g_clk"]}, {"power", gp}, {"vram", s["g_mem"]}, {"fan_pct", s["g_fan"]}, {"fans", gfans}, {"limit", held.second == 1 ? V("power") : held.first == 1 ? V("thermal") : held.first == 0 && !gpuStale() ? V("none") : V()}})},
            {"ram", vm ? V::map({{"used", vm["used"].num() / 1073741824}, {"total", vm["total"].num() / 1073741824}}) : V()}, {"ram_by", ramShare()}, {"fans", fans}, {"fan_names", names}, {"fan_full", fanFull()}, {"fan_info", census}, {"drives", drives}, {"battery", battery}, {"cores", cores(L)}, {"psu", psu}, {"fan_channels", channels},
            {"network", V::map({{"down", s["net_down"]}, {"up", s["net_up"]}, {"adapter", m ? m[0] : V("")}, {"kind", m ? m[2] : V("")}, {"today", today[2]}, {"today_part", usage.partial()}})}, {"power", cp.none() && gp.none() ? V() : V(cp.num(0) + gp.num(0))}});
    }
    V battHealth() { V l = layoutNow(), b = l["battery"], f = b["full_wh"], d = b["design_wh"]; if (!(f && d)) { V w = facts.get("battery_wmi"); if (w && w[0]) { d = py::round(w[0].num() / 1000, 1); f = py::round(w[1].num() / 1000, 1); if (b) { std::lock_guard g(cs); if (lay["battery"]) lay.at("battery").set("design_wh", d).set("full_wh", f); } } } return f && d ? V((qint64)py::round(f.num() / d.num() * 100)) : V(); }

    // ---- Home and the live parts of the other pages, once a second
    std::function<V()> insights, cooling, coolLast, session, lastSession; std::atomic<bool> errNew = false;
    V missingFacts() { auto c = fps.current(); return V::map({{"admin", isAdmin()}, {"driver", Missing::driver()}, {"lib", cpuOk()}, {"loading", loading()}, {"stale", cpuStale()}, {"safe", safeActive.load()}, {"gpu_vendor", gpuVendor()}, {"fps_alive", fps.alive()}, {"fps_file", true}, {"game", c && !Names::never(c.pid, c.name)}}); }
    V dashboard() {
        V s = snap(); if (!s) return V::map({{"ready", false}}); V S = cfg(), f = missingFacts(), why = V::map({{"cpu", Missing::why("cpu", f)}, {"fps", Missing::why("fps", f)}}); f.set("loading", loading() || lib.loading()); why.set("fan", Missing::why("fan", f)); f.set("stale", gpuStale()); why.set("gpu", Missing::why("gpu", f)); V fl_ = fanList(), fans = V::list(); bool turn = false; for (auto& x : fl_.items()) if (!x[1].none()) { fans.push((qint64)py::round(x[1].num())); turn = turn || x[1].num() > 0; }
        V can = V::map({{"cpu", Missing::state("cpu", why["cpu"], !s["c_temp"].none())}, {"gpu", Missing::state("gpu", why["gpu"], !s["g_temp"].none())}, {"fan", fans && !turn ? QString("off") : Missing::state("fan", why["fan"], bool(fans))}, {"fps", Missing::state("fps", why["fps"], false)}}); bool bits = S["net_unit"].is("bits"); V m = net.mainAdapter(), dr = V::list(); int n = 0;
        for (auto& d : volumes().items()) { if (n++ == 6) break; QString mt = d["mount"].s(); Rows::strip(mt, '\\'); dr.push(V::map({{"mount", mt}, {"free_gb", d["free"].num() / 1073741824}, {"total_gb", d["total"].num() / 1073741824}, {"use", d["pct"]}})); }
        V nw = V::map({{"down", fmtNet(s["net_down"].num(), bits)}, {"up", fmtNet(s["net_up"].num(), bits)}, {"adapter", m ? m[0] : V("")}, {"link", m ? m[1] : V(0)}}); nw.update(netDetails(m, s)); const V& vm = s["vm"]; auto call = [](const std::function<V()>& g) { return g ? g() : V(); };
        return V::map({{"ready", true}, {"pc", QSysInfo::machineHostName()}, {"cards", V::map({{"cpu", V::map({{"use", s["c_use"]}, {"temp", s["c_temp"]}, {"clock_mhz", s["c_clk"]}, {"approx", bool(s["c_approx"])}, {"power_w", s["c_pow"]}})}, {"gpu", V::map({{"use", s["g_use"]}, {"temp", s["g_temp"]}, {"clock_mhz", s["g_clk"]}, {"power_w", s["g_pow"]}})}, {"ram", V::map({{"use", s["r_use"]}, {"used_gb", vm["used"].num() / 1073741824}, {"total_gb", vm["total"].num() / 1073741824}})}})},
            {"network", nw}, {"pc_info", pcInfo()}, {"insights", call(insights)}, {"cooling", call(cooling)}, {"cool_last", call(coolLast)}, {"why", why}, {"can", can}, {"fans", fans}, {"err_new", errNew && S["err_offer"]}, {"now", nowBox()}, {"drives", dr}, {"yp", yourpcOpen ? live() : V()}});
    }
    QString plan() { rPlan.poke(); std::lock_guard g(cs); return plan_; }
    QString driver() { return !card.driver.isEmpty() ? card.driver : facts.get("gpu_drivers")[0][1].s(); }
    V pcInfo() { V b = Pc::battery(), p = b.none() ? V() : Rows::batteryPct(b); qint64 up = GetTickCount64() / 1000; return V::map({{"windows", facts.get("windows")}, {"driver", driver()}, {"uptime", up >= 86400 ? QString("%1 d %2 h").arg(up / 86400).arg(up % 86400 / 3600) : QString("%1 h %2 min").arg(up / 3600).arg(up % 3600 / 60)}, {"battery", b.none() ? V() : V::map({{"pct", p.none() ? V() : V((qint64)py::round(p.num()))}, {"plugged", bool(b["plugged"])}})}, {"plan", plan()}}); }
    V nowBox() { V g; auto c = fps.current(); if (c && !Names::never(c.pid, c.name)) if (auto s = fps.snapshot()) g = V::map({{"name", gameName(c.name)}, {"fps", (qint64)py::round(s->fps)}, {"avg", (qint64)py::round(s->avg)}, {"low", s->low > 0 ? V((qint64)py::round(s->low)) : V()}}); V st = session ? session() : V::list({"", false}); return V::map({{"game", g}, {"session", st[0]}, {"recording", bool(st[1])}, {"last", lastSession ? lastSession() : V()}}); }
    // rows of a tab of the Hardware page
    V rowFacts() { V info = facts.now(); info.set("nvidia", card.driver).set("ready", facts.ready.load()); V nt = V::map({{"total", net.total()}, {"items", net.interfaces()}}); return V::map({{"snap", snap()}, {"cpu_name", cpuName()}, {"gpu_name", gpuName()}, {"vendor", gpuVendor()}, {"gpu_type", lib.gpuType()}, {"info", info}, {"admin", isAdmin()}, {"driver", Missing::driver()}, {"loading", loading()}, {"cpu_ok", cpuOk()}, {"cpu_stale", cpuStale()}, {"gpu_stale", gpuStale()}, {"cores", Pc::cores()}, {"threads", Pc::threads()}, {"drives", volumes()}, {"sensors", sensors()}, {"battery", Pc::battery()}, {"net", nt}, {"fans", fanList()}, {"board", lib.board()}}); }
    V hardware(int tab) { if (tab == 2 || tab == 4 || tab == 5) extras(); return Rows::tab(tab, rowFacts(), version); }
    std::pair<QString, QString> vendors() { V b = Theme::T()["brands"]; QString c = cpuName().toLower(), v = c.contains("ryzen") || c.contains("amd") ? "amd" : c.contains("intel") ? "intel" : "", g = gpuVendor(); if (!b.has(g)) { g = Ident::vendor(gpuName()); if (!b.has(g)) g.clear(); } return {b.has(v) ? v : QString(), g}; }

private:
    std::mutex cs, numLock; std::recursive_mutex fanLock; const double born = steady(); Card::Now cardNow; V snap_ = V::map(), sens = V::list(), vol = V::list(), fl = V::list(), fanMemo = V::map(), mapMemo = V::map(), fanMax = V::map(), fanWait, hudLive = V::map(), fastMore = V::map(), held, lay; double snapT = 0, sensAt = 0, volAt = 0, flAsked = 0, flAt = 0, fanTop = 0, graphFanAt = 0; int snapNo = 0, hudSnap = -1, gaps = 0; QSet<QString> gpuFans, titleTried; bool flAsus = false, fanAsked = false, fanLaptop = false;
    std::atomic<double> cpuSeen = 0, lastGameFps = NAN, hudT = 0, fpsSeen = 0; double hudRest = 0, hudFanAt = 0, cpuTwo[2] = {NAN, NAN}, heldT = 0, heldNet = 0, safeT = 0, fpsTry = -1e9, fpsOn = 0, candT = 0; std::atomic<double> fpsOff = 0; QString plan_, safeFound, safeGame; Fps::Cur game, cand; std::atomic<bool> layBusy = false;
    void readCard() { Card::Now n = card.read(); std::lock_guard g(cs); cardNow = n; }
    void readSensors() {                        // the library's rows while it runs; else the battery from Windows itself. NVIDIA's fans come from its driver
        V r = V::list(); if (card.ok) { std::vector<int> f; { std::lock_guard g(cs); f = cardNow.rpm; } for (size_t i = 0; i < f.size(); ++i) r.push(V::list({"GpuNvidia", card.name.isEmpty() ? QString("NVIDIA GPU") : card.name, "Fan", f.size() > 1 ? QString("GPU Fan %1").arg(i + 1) : QString("GPU Fan"), double(f[i])})); }
        V l = lib.sensors(); for (auto& x : (l ? l : Ask::battery()).items()) r.push(x); std::lock_guard g(cs); sens = r; sensAt = wall();
    }
    bool hasBattery_() { const V& k = lay["kind"]; return k.is("laptop") || (!k.is("desktop") && !Pc::battery().none()); }
    static V psuWith(const V& was, const QString& name, const QString& type, const QString& what, const V& v) {
        V p = was.none() ? V::map({{"name", name}, {"out_w", V()}, {"in_w", V()}, {"temp", V()}, {"fan", V()}, {"eff", V()}}) : was; QString n = what.toLower(); if (v.none()) return p; V r = (qint64)py::round(v.num());
        if (type == "Power") { if (n.split(' ').contains("in") || n.contains("input")) p.set("in_w", r); else if (n.contains("total") || n.contains("out") || p["out_w"].none()) p.set("out_w", r); } else if (type == "Temperature") { if (p["temp"].none()) p.set("temp", r); } else if (type == "Fan") p.set("fan", r); else if (type == "Level" && n.contains("effic")) p.set("eff", r); return p;
    }
    // who holds the memory: the running game first, then the two biggest others. Only while the RAM is open on Home, never beside a game with anti-cheat
    V ramBy; double ramT = 0; QHash<QString, QString> ramNames;
    V ramShare() {
        if (!ramOpen || safeActive) { ramBy = V(); return V(); } double now = wall(); if (!ramBy.none() && now - ramT < 3) return ramBy; ramT = now; auto use = Programs::usage(); auto g = playing(); QString play = g.pid && use.contains(g.pid) ? use[g.pid].name : QString(); struct E { quint64 sum = 0, top = 0; DWORD pid = 0; QString name; }; QMap<QString, E> by; QStringList order;
        for (auto i = use.begin(); i != use.end(); ++i) if (i.key() > 4 && !i->name.isEmpty()) { QString l = i->name.toLower(); if (!by.contains(l)) order << l; E& e = by[l]; if (e.name.isEmpty()) { e.name = i->name; e.pid = i.key(); } e.sum += i->own; if (i->own > e.top) { e.top = i->own; e.pid = i.key(); } }
        V out = V::list(); auto add = [&](const QString& n, quint64 b, bool is) { out.push(V::map({{"name", n}, {"gb", b / 1073741824.0}, {"game", is}})); }; if (!play.isEmpty()) add(gameName(play), by[play.toLower()].sum, true); std::stable_sort(order.begin(), order.end(), [&](const QString& a, const QString& b) { return by[a].sum > by[b].sum; });
        for (auto& l : order) { E& e = by[l]; if (out.size() == 2 || e.sum < 100ull << 20) break; if (Names::skipApps().contains(l) || l == play.toLower() || l == "svchost.exe") continue; if (!ramNames.contains(l)) { QString p = Programs::path(e.pid); ramNames[l] = p.isEmpty() ? Names::stem(e.name) : Names::program(p); } add(ramNames[l], e.sum, false); } return ramBy = out;
    }
    // the load of each core in % (its busiest thread), P-cores first
    struct Tick { LARGE_INTEGER idle, kernel, user, a, b; ULONG c; }; std::vector<Tick> coreWas;
    V cores(const V& L) {
        static auto ask = (LONG(WINAPI*)(ULONG, void*, ULONG, ULONG*))(void*)GetProcAddress(GetModuleHandleW(L"ntdll"), "NtQuerySystemInformation"); std::vector<Tick> t(256); ULONG n = 0; if (ask(8, t.data(), ULONG(t.size() * sizeof(Tick)), &n)) return V::list(); t.resize(n / sizeof(Tick)); std::vector<Tick> old; old.swap(coreWas); coreWas = t; if (old.size() != t.size()) return V::list(); std::vector<double> l;
        for (size_t i = 0; i < t.size(); ++i) { double all = double(t[i].kernel.QuadPart - old[i].kernel.QuadPart + t[i].user.QuadPart - old[i].user.QuadPart), id = double(t[i].idle.QuadPart - old[i].idle.QuadPart); l.push_back(all > 0 ? std::clamp((all - id) / all * 100, 0.0, 100.0) : 0); } const V& c = L["cpu"]; int m = (int)c["cores"].whole(), p = (int)c["p_cores"].whole(), e = (int)c["e_cores"].whole(), k = (int)l.size(); V o = V::list(); auto add = [&](double v, const char* kind) { o.push(V::map({{"load", (qint64)py::round(v)}, {"kind", kind}})); };
        if (p && e && 2 * p + e == k) { for (int i = 0; i < p; ++i) add(std::max(l[2 * i], l[2 * i + 1]), "P"); for (int i = 2 * p; i < k; ++i) add(l[i], "E"); } else if (m && k == 2 * m) for (int i = 0; i < m; ++i) add(std::max(l[2 * i], l[2 * i + 1]), ""); else for (double v : l) add(v, ""); return o;
    }
    // bytes read / written by each drive since the PC started
    static QMap<QString, std::pair<double, double>> diskIo() { QMap<QString, std::pair<double, double>> r; for (int i = 0; i < 32; ++i) { Handle h(CreateFileW(W(QString("\\\\.\\PhysicalDrive%1").arg(i)), 0, 3, 0, OPEN_EXISTING, 0, 0)); if (!h.ok()) continue; DISK_PERFORMANCE p; DWORD n; if (DeviceIoControl(h.h, IOCTL_DISK_PERFORMANCE, 0, 0, &p, sizeof p, &n, 0)) r[QString::number(i)] = {double(p.BytesRead.QuadPart), double(p.BytesWritten.QuadPart)}; } return r; }
    QMap<QString, std::pair<double, double>> ioWas; double ioT = 0; std::deque<std::pair<double, QMap<QString, std::pair<double, double>>>> ioQ;
    static V ioRates(const QMap<QString, std::pair<double, double>>& a, const QMap<QString, std::pair<double, double>>& b, double dt) { V r = V::map(); for (auto i = b.begin(); i != b.end(); ++i) if (a.contains(i.key())) { auto o = a[i.key()]; r.set(i.key(), V::list({std::max(0.0, i->first - o.first) / dt / 1e6, std::max(0.0, i->second - o.second) / dt / 1e6})); } return r; }
    V diskRates() { auto io = diskIo(); double now = steady(); V r = V::map(); if (ioT && now > ioT) r = ioRates(ioWas, io, now - ioT); ioWas = io; ioT = now; return r; }
    V disksNow() { double now = steady(); auto io = diskIo(); if (!ioQ.empty() && now - ioQ.back().first > 2.5) ioQ.clear(); ioQ.push_back({now, io}); while (ioQ.size() > 2 && now - ioQ[1].first >= 1) ioQ.pop_front(); double dt = now - ioQ[0].first; return dt < .15 ? V::map() : ioRates(ioQ[0].second, io, dt); }      // over the newest second
    struct Flow { double t; int n; double in, out; }; std::deque<Flow> flow;
    V netNow() {                                // bytes a second over the newest second, of the real adapters
        auto t = NetSpeed::table(); double now = steady(); V none = V::list({V(), V()}); if (t.isEmpty()) { flow.clear(); return none; } bool hard = false; for (auto& a : t) hard = hard || (a.up && a.hard); Flow f{now, 0, 0, 0}; for (auto& a : t) if (a.up && (a.hard || !hard)) { ++f.n; f.in += double(a.in); f.out += double(a.out); }
        if (!flow.empty() && (flow.back().n != f.n || now - flow.back().t > 2.5 || f.in < flow.back().in || f.out < flow.back().out)) flow.clear(); flow.push_back(f); while (flow.size() > 2 && now - flow[1].t >= 1) flow.pop_front(); double dt = now - flow[0].t; return dt < .15 ? none : V::list({(f.in - flow[0].in) / dt, (f.out - flow[0].out) / dt});
    }
    QString ipName, ip; double ipT = -1e9;
    V netDetails(const V& m, const V& s) {
        QString name = m ? m[0].s() : ""; double now = steady(); if (now - ipT > 30 || name != ipName) { ipT = now; ipName = name; ip.clear(); QByteArray b(1 << 15, 0); ULONG n = (ULONG)b.size(); if (!name.isEmpty()) { auto* a = (IP_ADAPTER_ADDRESSES*)b.data(); ULONG e = GetAdaptersAddresses(AF_INET, GAA_FLAG_SKIP_DNS_SERVER | GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST, 0, a, &n); if (e == ERROR_BUFFER_OVERFLOW) { b.resize(n); a = (IP_ADAPTER_ADDRESSES*)b.data(); e = GetAdaptersAddresses(AF_INET, GAA_FLAG_SKIP_DNS_SERVER | GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST, 0, a, &n); }
            if (!e) for (; a; a = a->Next) if (QString::fromWCharArray(a->FriendlyName) == name && a->FirstUnicastAddress) { auto* q = (sockaddr_in*)a->FirstUnicastAddress->Address.lpSockaddr; auto* c = (unsigned char*)&q->sin_addr; ip = QString("%1.%2.%3.%4").arg(c[0]).arg(c[1]).arg(c[2]).arg(c[3]); break; } } }
        V b = net.sinceBoot(); return V::map({{"down_bps", s["net_down"]}, {"up_bps", s["net_up"]}, {"today", usage.today()[2]}, {"today_part", usage.partial()}, {"kind", m ? m[2] : V("")}, {"ipv4", ip}, {"connected", !name.isEmpty()}, {"rx", b[0].none() ? QString() : fmtSize(b[0].num())}, {"tx", b[1].none() ? QString() : fmtSize(b[1].num())}});
    }
    // ---- the kept reading of the parts
    static QString layFile() { return Paths::in("hardware_layout.json"); }
    static V sorted(const V& v) { if (v.isList()) { V r = V::list(); for (auto& x : v.items()) r.push(sorted(x)); return r; } if (!v.isMap()) return v; V::Map p = v.pairs(); std::sort(p.begin(), p.end(), [](auto& a, auto& b) { return a.first < b.first; }); V r = V::map(); for (auto& x : p) r.ownMap().emplace_back(x.first, sorted(x.second)); return r; }
    static qint64 maps() { static const qint64 c = [] { QByteArray b = sorted(Layout::chassisFile()).json(); quint32 r = ~0u; for (char ch : b) { r ^= (unsigned char)ch; for (int k = 0; k < 8; ++k) r = r >> 1 ^ (r & 1 ? 0xEDB88320u : 0); } return (qint64)(quint32)~r; }(); return c; }      // (zlib.crc32: one edition of the drawings against another)
    static qint64 ramGb() { return (qint64)py::round(Pc::mem().ullTotalPhys / 1073741824.0); }
    V layLoad() { V d = V::parse(readFile(layFile())), l = d["layout"]; if (!d["app"].is(version.toUtf8()) || d["maps"] != V(maps()) || !l["kind"].in({"laptop", "desktop"}) || l["failed"] || !l["complete"] || l["ram"]["total_gb"] != V(ramGb())) return {}; l.set("saved", d["saved"]).set("cached", true); l.del("again"); l.del("refreshing"); return l; }
    void laySave(const V& l) { V k = l; for (const char* x : {"again", "refreshing", "cached", "changed"}) k.del(x); writeFile(layFile(), V::map({{"app", version}, {"maps", maps()}, {"saved", l["saved"]}, {"layout", k}}).json()); }
    static V partsOf(const V& l) { V d = V::list(); for (auto& x : l["drives"].items()) d.push(V::list({x["model"], x["size_gb"]})); return V::list({l["kind"], l["cpu"]["name"], l["gpu"]["name"], l["gpu"]["integrated"], l["ram"]["sticks"], d, l["system"]["board"], bool(l["battery"])}); }
    V pcFacts() { V asus; if (!Asus::fans().empty()) { asus = V::list(); for (auto& f : Asus::fans()) asus.push(QString(f.name)); } size_t n; { std::lock_guard g(cs); n = cardNow.rpm.size(); } return V::map({{"cpu", cpuName()}, {"sensor_gpu", gpuName()}, {"gpu_ok", card.ok}, {"gpu_fans", n ? V((int)n) : V()}, {"battery", !Pc::battery().none()}, {"mem", Ask::gpuMemory()}, {"asus", asus}, {"psus", Ident::psus(Ident::smbios())}, {"cores", Pc::cores()}, {"threads", Pc::threads()}, {"ram_gb", ramGb()}}); }
    void layRead() {
        if (layBusy.exchange(true)) return; std::thread([this] {
            V before; { std::lock_guard g(cs); before = lay; } facts.start([this] { return card.driver; }); V inv = Layout::inventory(); for (int i = 0; i < 240 && !facts.ready && !facts.quit; ++i) Sleep(250); V l = Layout::build(inv, facts.now(), pcFacts()); Log::note("your pc", l["summary"].s());
            if (!inv["ok"] && !facts.quit) { if (!before) { V x = l; x.set("again", true); std::lock_guard g(cs); lay = x; } V two = Layout::inventory(); if (two["ok"]) { inv = two; l = Layout::build(inv, facts.now(), pcFacts()); Log::note("your pc", "read again: " + l["summary"].s()); } }
            l.set("complete", bool(inv["ok"])).set("saved", wall()); if (before) l.set("changed", !(partsOf(before) == partsOf(l))); if (l["complete"] || !before) { { std::lock_guard g(cs); lay = l; } if (l["complete"] && l["kind"].in({"laptop", "desktop"})) laySave(l); } else { before.set("again", false).set("refreshing", false).set("failed_again", true); std::lock_guard g(cs); lay = before; } layBusy = false;
        }).detach();
    }
};
