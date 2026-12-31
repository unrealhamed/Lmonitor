// Everything of the window that is not Qt's: the readings, the saved sessions, the tests and tools, and what one of them needs of another (the glue of lmonitor/backend.py).
// The settings live on the window's thread; here only a copy (Engine::config) is read, and changes are sent there (Engine::ui).
#pragma once
#include "check.h"
#include "coolingtest.h"
#include "watch.h"

inline const char* APP_VERSION = LM_VERSION; inline const char* REPO = "unrealhamed/Lmonitor"; inline const char* SITE = "https://unrealhamed.github.io/Lmonitor/"; inline const char* SHARE_LINK = "github.com/unrealhamed/Lmonitor";

struct Hub {
    Engine e; History h; ProgramWatch watch{e, h}; Changes log; Optimizer opt{log}; Storage stor{log}; Reports rep; Slowdown slow; Scanner scan; PartsHistory parts; Baseline base; CoolingTrend trend; ErrorReport err; Precheck pre; CpuWork cpuLoad; GpuWork gpuLoad; CoolingTest cool{cpuLoad, gpuLoad, Paths::in("cooling_tests.json")}; CoolingPage page{cool};
    std::atomic<bool> coolingOpen = false; std::function<void(std::function<void(Settings&)>, bool)> change;      // change the settings on the window's thread; true: write them now

    void open() {
        h.version = APP_VERSION; e.version = APP_VERSION; h.title = [this](const QString& x) { return e.gameName(x); }; h.learned = [this](const QString& x, const QString& t) { e.learnTitle(x, t); }; h.layout = [this] { return e.layoutNow(); }; h.changes = [this] { return base.changes(); };
        h.facts = [this] { return V::map({{"windows", e.facts.get("windows")}}); }; h.own = [this](const QString& x) { return e.cfg()["game_names"][x.toLower()].s(); };
        page.fanFull = [this] { return e.fanFull(); }; page.cpu = [this] { return Names::cpu(e.cpuName()); }; page.gpu = [this] { return Names::gpu(e.gpuName()); }; page.laptop = [this] { return e.hasBattery(); };
        e.fansBefore = [this] { double m = 0; for (auto& x : cool.all().items()) m = std::max(m, x["fan_max"].num(0)); return m; }; e.sampled = [this](const V& s, double) { reading(s); };
        e.insights = [this] { return insights(); }; e.cooling = [this] { std::lock_guard g(cs); return coolNow; }; e.coolLast = [this] { return page.last(); }; e.session = [this] { auto s = h.status(); return V::list({s.first, s.second}); }; e.lastSession = [this] { return lastSession(); };
        rep.make = [this] { V r = Report::build(scan.load(), h.list(), log.load(), APP_VERSION); return r.set("system", system()); }; e.open();
    }
    // what must not go on without the window; nothing that waits
    void leave() { watch.stop(); e.fps.stop(); if (cool.running()) cool.stop("closed"); cpuLoad.stop(); gpuLoad.stop(); e.close(); }
    bool busy() { return cool.running() || watch.busy || opt.busy || stor.busy; }

    // ---- after every reading
    void reading(const V& s) {
        errorCheck(); if (cool.running()) {
            { CoolingTest::Lock l(cool.cs); cool.limits = heatLimits(); } std::vector<std::pair<QString, double>> f; for (auto& x : e.fanList().items()) if (!x[1].none()) f.push_back({x[0].s(), x[1].num()}); cool.tick(s, f, e.heldBack().first);
        } else if (!e.idle) { pre.feed(s, steady()); if (coolingOpen) readiness(); } e.coolingRuns = cool.running();
    }
    V heatLimits() { V o = V::map(); if (int c = e.cpuLimit(); c > 0) o.set("cpu", c); if (int g = e.cardLimit(); g > 0) o.set("gpu", g); return o; }
    void readiness() {                          // busy programs and the power mode every 4 s, while the Cooling test page is open
        double now = steady(); if (preT && now - preT < 4) return; preT = now; V m = Engine::Power::mode(), bat = Engine::Power::onBattery(); { std::lock_guard g(pre.cs); pre.mode = m; pre.ac = bat.none() ? V() : V(!bat.b); }
        QMap<quint32, Precheck::P> use; auto all = Programs::usage(); for (auto i = all.begin(); i != all.end(); ++i) use[i.key()] = {i->name, (double)i->cpu}; pre.scan(use, now, Pc::threads(), Names::skipApps(), {0, 4, (quint32)GetCurrentProcessId()});
    }
    bool coolingStart(const QString& name, const QString& kind, bool endless, const V& tags) { e.lib.want(Library::ALL); bool ok = cool.start(name, kind, endless, !endless, pre.state(), tags); e.coolingRuns = cool.running(); return ok; }
    // true once every three months without a test, when the reminder is on
    bool coolingDue(Settings& S) { if (!S["cool_remind"] || cool.running()) return false; double last = S["cool_reminded"].num(0), now = wall(); for (auto& x : cool.all().items()) last = std::max(last, x["when"].num(0)); if (now - last < CoolingSmart::REMIND) return false; S.set("cool_reminded", (qint64)now); return true; }
    V coolingCard(double w, bool hide) { return page.card(w, hide ? QString() : Names::pc(e.layoutNow()["system"]), SHARE_LINK); }

    // ---- a new error in error.log is offered as a report, once
    std::mutex errLock; QString errBody; double errSize = 0;
    void errorCheck() {
        double now = steady(); if (errT && now - errT < 15) return; errT = now; V S = e.cfg(); double size = err.size(); QString since = ErrorReport::installed();
        if (S["err_seen"].num(-1) < 0) { bool mine = false; if (!since.isEmpty()) for (auto& x : err.entries()) mine = mine || x.when >= since; mark(mine ? 0 : size); return; }
        double seen = S["err_seen"].num(); if (!S["err_offer"] || size <= seen) { e.errNew = false; if (size < seen) mark(size); return; } { std::lock_guard g(errLock); if (e.errNew && size == errSize) return; }
        if (err.onlyOld(seen, since) || err.onlyKnown(seen, since)) { mark(size); e.errNew = false; return; } QString b = err.body(errorFacts(), seen); { std::lock_guard g(errLock); errBody = b; errSize = size; } e.errNew = true;
    }
    V errorFacts() { return V::map({{"version", APP_VERSION}, {"windows", windowsText()}, {"kind", or_(e.layoutNow()["kind"], "?")}, {"cpu", e.cpuName()}, {"gpu", e.gpuName()}}); }
    void errorSeen() { double s; { std::lock_guard g(errLock); s = errSize ? errSize : err.size(); } mark(s); e.errNew = false; }
    QString errorText() { std::lock_guard g(errLock); return errBody; }
    void mark(double size) { change([size](Settings& S) { S.data.set("err_seen", (qint64)size); if (!S.game.isEmpty()) S.base.set("err_seen", (qint64)size); }, true); }
    static QString build() { const QString k = "SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion"; V b = Reg::get(HKEY_LOCAL_MACHINE, k, "CurrentBuild"), u = Reg::get(HKEY_LOCAL_MACHINE, k, "UBR"); return py::toStr(b) + (u.none() ? QString() : "." + py::toStr(u)); }
    static QString windowsText() { QString b = build(); return QString("Windows %1 (build %2)").arg(b.section('.', 0, 0).toInt() >= 22000 ? "11" : "10", b); }

    // ---- Home: the few most important things
    V insights() {
        double now = steady(); { std::lock_guard g(cs); if (!ins.none() && now - insT < 60) return ins; insT = now; } V items = V::list();
        if (!baseT || now - baseT > 3600) { V v = V::map({{"driver", e.driver()}, {"windows", build()}, {"cpu", e.cpuName()}, {"gpu", e.gpuName()}, {"ram_gb", (qint64)py::round(Pc::mem().ullTotalPhys / 1073741824.0)}}); if (v["driver"] || v["cpu"]) { baseT = now; base.update(v); } }
        auto rows = h.list(); std::stable_sort(rows.begin(), rows.end(), [](auto& a, auto& b) { return a.start < b.start; }); V sums = V::list(); for (auto& r : rows) { V s = r.sum; sums.push(s.set("display", e.gameName(r.game))); }
        items = Insights::build(sums, base.changes(), e.alerts.list(), scan.found()); V c = trend.update(sums), one = CoolingTrend::insight(c); { std::lock_guard g(cs); coolNow = c; } if (one) items.own().insert(items.own().begin(), one);
        V learning = V::list(), rest = V::list(); for (auto& x : items.items()) (x["text"].is("Lmonitor is still getting to know your PC.") ? learning : rest).push(x); for (auto& x : tips().items()) rest.push(x); V o = V::map({{"items", rest ? rest : learning}, {"status", status()}}); std::lock_guard g(cs); return ins = o;
    }
    V tips() {
        V o = V::list(), low; double part = 2; for (auto& d : e.volumes().items()) if (d["total"].num() > 8.0 * 1073741824 && d["free"].num() / d["total"].num() < part) { part = d["free"].num() / d["total"].num(); low = d; } auto add = [&](const char* sev, const QString& t, const char* why, const char* go, const char* icon) { o.push(V::map({{"sev", sev}, {"text", t}, {"why", why}, {"go", go}, {"icon", icon}})); };
        if (part < .25) add("notice", QString("Drive %1 has %2 GB free.").arg(low["mount"].s().left(2)).arg((qint64)(low["free"].num() / 1073741824)), "Storage shows what takes up space and what is safe to delete.", "Storage", "disk");
        if (V b = e.battHealth(); !b.none()) { bool fine = b.num() >= 80; add(fine ? "ok" : "notice", QString("The battery holds %1% of its first charge.").arg((qint64)b.num()), fine ? "That is healthy." : "It is a little worn: it lasts a shorter time without the charger than when new.", "Your PC", "battery"); }
        if (!scan.found()) add("info", "Your PC has not been checked yet.", "The check takes less than a minute and changes nothing.", "PC check", "shield"); return o;
    }
    V status() {
        V s = e.snap(), r = V::list(), found = scan.found(); double top = -1; for (const char* k : {"c_temp", "g_temp"}) if (!s[k].none()) top = std::max(top, s[k].num()); auto add = [&](const char* t, const QString& v, const char* sev, bool link = false) { V x = V::map({{"t", t}, {"v", v}, {"sev", sev}}); if (link) x.set("link", "PC check"); r.push(x); };
        add("Temperatures", top < 0 ? "Not measured" : top >= 90 ? "Hot" : top >= 80 ? "Warm" : "Normal", top < 0 ? "none" : top >= 90 ? "warn" : top >= 80 ? "notice" : "ok"); QString w = grades()["worst"].s(); add("PC check", w == "C" ? "Needs attention" : w == "B" ? "Keep an eye on it" : w == "A" ? "Fine" : "Not enough data yet", w == "C" ? "warn" : w == "B" ? "notice" : w == "A" ? "ok" : "none", true);
        bool crash = false; for (auto& i : found.items()) crash = crash || i["id"].in({"ev_kernel41", "ev_bugcheck"}); if (!found) add("Crashes and restarts", "Not checked yet", "none", true); else if (crash) add("Crashes and restarts", "Unexpected restarts", "warn", true); else add("Crashes and restarts", "No crashes lately", "ok", true);
        QString d = e.driver(); bool fresh = false; for (auto& c : base.changes().items()) fresh = fresh || (c["key"].is("driver") && c["t"].num(0) >= wall() - 14 * 86400); add("Graphics driver", d.isEmpty() ? QString("Not known") : (fresh ? "New: " : "") + d, fresh ? "info" : d.isEmpty() ? "none" : "ok"); return r;
    }
    V lastSession() {
        double now = steady(); { std::lock_guard g(cs); if (lastT && now - lastT < 15) return lastS; lastT = now; } V o; for (auto& x : h.list()) if (!x.sum["live"]) { o = V::map({{"game", e.gameName(x.game)}, {"when", History::when(x.start)}, {"avg_fps", x.sum["avg_fps"]}, {"low1", x.sum["low1"]}, {"duration", Smart::realSecs(x.sum)}, {"start", x.start}}); break; } std::lock_guard g(cs); return lastS = o;
    }
    void renamed() { std::lock_guard g(cs); lastT = 0; }

    // ---- the PC check
    V grades() {                                // for Home: worked out again every 5 minutes, or after a new scan
        double now = steady(); int v = scan.version; { std::lock_guard g(cs); if (gradeT && now - gradeT < 300 && gradeV == v) return grade; } V o = V::map(); static const char* order[] = {"C", "B", "A"};
        V g = Grades::build(partFacts()); for (auto k : order) { bool has = false; for (auto& p : g["parts"].items()) has = has || p["grade"].is(k); if (has) { o.set("worst", k); break; } } o.set("verdict", g["verdict"]); std::lock_guard l(cs); gradeT = now; gradeV = v; return grade = o;
    }
    V partFacts() {                             // everything already kept or read; nothing new is measured
        auto rows = h.list(); std::stable_sort(rows.begin(), rows.end(), [](auto& a, auto& b) { return a.start < b.start; }); V L = e.layoutNow(), info = e.facts.now(), drives = V::list(), life = V::map(), used = V::map(), temp = V::map(), ss = V::list(); auto R0 = [](const V& v) { return v.none() ? V() : V((qint64)py::round(v.num())); };
        for (auto& x : e.sensors().items()) { if (!x[0].is("Storage") || x[4].none()) continue; QString n = x[3].s().toLower(), d = x[1].s(); if (n.contains("remaining life") || n.contains("life left") || n.contains("available spare")) life.set(d, x[4]); else if (n.contains("percentage used")) used.set(d, x[4]); else if (x[2].is("Temperature")) temp.set(d, std::max(temp[d].num(0), x[4].num())); }
        QStringList ids; for (auto& d : info["disks"].items()) { QString i = py::toStr(d["id"]); bool ok; i.toInt(&ok); if (ok) ids << i; } V warm = heat.read(ids); auto mine = [](const V& vals, const V& d) { QString n = d["name"].s().toLower(); if (!n.isEmpty()) for (auto& p : vals.pairs()) if (p.first.toLower().contains(n) || n.contains(p.first.toLower())) return p.second; return V(); };
        for (auto& d : info["disks"].items()) { V lf = mine(life, d), us = mine(used, d), tp = mine(temp, d); if (tp.none()) tp = warm[py::toStr(d["id"])][0]; const V& w = d["wear"]; if (us.none() && lf.none() && w.isNum() && w.num() >= 0 && w.num() <= 100) us = w; drives.push(V::map({{"name", d["name"].s()}, {"health", d["health"].s()}, {"life", R0(lf)}, {"used", R0(us)}, {"temp", R0(tp)}})); }
        V least; for (auto& r : e.volumes().items()) if (r["total"].num() > 8.0 * 1073741824) { qint64 pct = (qint64)py::round(r["free"].num() / r["total"].num() * 100); QString m = r["mount"].s().left(2); drives.push(V::map({{"name", m}, {"mount", m}, {"health", ""}, {"life", V()}, {"free_pct", pct}, {"free_gb", py::round(r["free"].num() / 1073741824, 1)}, {"total_gb", py::round(r["total"].num() / 1073741824, 1)}})); if (least.none() || pct < least.num()) least = pct; }
        V batt = e.battHealth(), hist = parts.add(batt, least), b = L["battery"], found = scan.found(), tests = V::list(), all = cool.all(); bool old = false; for (auto& i : found.items()) old = old || (i["area"].is("Drivers") && py::toStr(i["id"]).startsWith("gpu_") && i["sev"].is("notice"));
        for (V x : all.items()) { V r = CoolingPage::relOf(x, all); tests.push(x.set("rel", r)); } for (auto& x : rows) { V s = x.sum; ss.push(s.set("ref", V::map({{"id", x.id}, {"name", e.gameName(x.game)}, {"when", History::when(x.start)}})).set("start", x.start)); }
        V now; { std::lock_guard g(cs); now = coolNow; } return V::map({{"sessions", ss}, {"fan_top", e.fanTopSeen()}, {"cooling", now ? now : V::map()}, {"tests", tests}, {"scan", found}, {"drives", drives}, {"history", hist}, {"fans", e.fanList()}, {"driver_old", old}, {"battery", batt},
            {"battery_wh", b["full_wh"] && b["design_wh"] ? V::list({py::round(b["full_wh"].num(), 1), py::round(b["design_wh"].num(), 1)}) : V()}, {"laptop", L["kind"].is("laptop")}, {"battery_present", bool(b) || !Pc::battery().none()}});
    }
    V reports() {
        V o = V::map({{"busy", rep.busy.load()}, {"checking", rep.checking.load()}, {"last", rep.last()}, {"slow", slow.page()}, {"scan_t", or_(scan.at(), 0)}, {"scanning", scan.running.load()}, {"has_scan", !scan.at().none()}}); double now = steady(); int v = scan.version;
        if (!partT || now - partT >= 30 || partV != v) { V p = Grades::build(partFacts()); if (p != cards) { cards = p; ++partRev; } partT = now; partV = v; } o.update(cards); return o.set("parts_rev", partRev);
    }
    void check() {                              // the one check of the PC check page: what slows the PC down right now, then the full scan, then the report from it
        bool no = !rep.busy; if (no) rep.checking = true; bool ran = rep.go([this] {
            struct End { std::atomic<bool>& b; ~End() { b = false; } } end{rep.checking}; auto wait = [](auto busy, double most) { double t = steady(); Sleep(300); while (busy() && steady() - t < most) Sleep(300); }; wait([this] { return slow.busy.load(); }, 60); scan.start(); wait([this] { return scan.running.load(); }, 180); rep.build(); });
        if (ran) slow.start([this] { V s = e.snap(); return V::map({{"c_temp", s["c_temp"]}, {"g_temp", s["g_temp"]}, {"gpu_thermal", e.heldBack().first < 0 ? V() : V(e.heldBack().first == 1)}}); });
    }
    void autoScan() {                           // once a day, and once after an update; never while a game runs
        double now = wall(); if (autoT && now - autoT < 60) return; autoT = now; if (scan.running || steady() - born < 180 || h.live() || e.safeActive) return; V last = scan.at(); bool fresh = !e.cfg()["scan_ver"].is(APP_VERSION); if (!last.none() && now - last.num() < 86400 && !fresh) return;
        change([](Settings& S) { S.data.set("scan_ver", APP_VERSION); S.noteChange({"scan_ver"}); }, true); scan.start();
    }
    V system() {                                // for the report: no names, no serial numbers
        V s = e.snap(), errs = V::list(); auto state = [&](const char* k, bool stale) { return QString(stale ? "stopped answering" : s[k].none() ? "not available" : "available"); }; for (auto& x : err.entries()) if (!x.where.trimmed().isEmpty()) errs.push(x.when.left(10) + "  " + x.where.trimmed().left(60)); int n = errs.size(); V last = V::list(); for (int i = std::max(0, n - 10); i < n; ++i) last.push(errs[i]);
        bool c = e.cpuStale(), g = e.gpuStale(); V m = s["g_mem"], gd = e.facts.get("gpu_drivers"); QString gn = e.gpuName(); return V::map({{"cpu", e.cpuName()}, {"gpu", gn.isEmpty() ? gd[0][0].s() : gn}, {"gpu_driver", e.driver()}, {"ram_gb", py::round(Pc::mem().ullTotalPhys / 1073741824.0, 1)}, {"vram_gb", m ? V(py::round(m[1].num(), 1)) : V()}, {"windows", windowsText()}, {"admin", isAdmin()},
            {"sensors", V::map({{"CPU temperature", state("c_temp", c)}, {"CPU power", state("c_pow", c)}, {"GPU temperature", state("g_temp", g)}, {"GPU power", state("g_pow", g)}, {"GPU memory", state("g_mem", g)}, {"Frame rate (PresentMon)", e.fps.alive() ? "available" : "not running"}})}, {"errors", last}, {"error_count", n}});
    }

    // ---- the Sessions page
    V sessions() { auto rows = h.every(); h.warm(rows); V ids = V::list(); for (auto& x : rows) ids.push(V::map({{"id", x.id}})); return V::map({{"status", h.status().first}, {"off", e.fpsNotice()}, {"watch", watch.view()}, {"items", ids}, {"groups", h.groups(rows)}}); }
    // About > Delete my history: the games, the PC check, the network counts. -> all of it gone?
    bool clear() {
        int done = 0; auto one = [&](const char* what, auto f) { try { f(); ++done; } catch (DbError& x) { Log::error(QString("clear ") + what, x.text); } catch (std::exception& x) { Log::error(QString("clear ") + what, x.what()); } }; one("sessions", [&] { h.clear(); }); one("network", [&] { e.usage.forget(); }); one("scans", [&] { scan.forget(); });
        QFile::remove(Paths::in("session_last.json")); Core::tell("Forget"); rep.forget(); slow.forget(); std::lock_guard g(cs); gradeT = lastT = 0; return done == 3;
    }

    // ---- every 2 s, on the readings' thread. -> 1: a game with settings of its own began (its file in `game`), 2: it ended
    int every2(bool seen, QString& game) { if (e.safeTick()) pace = true; e.ensureFps(); if (seen && !usageAsked && steady() - born > 12) usageAsked = e.usage.refresh(); int g = e.gameTick(game); autoScan(); h.step(); watch.step(); return g; }
    std::atomic<bool> pace = false;             // the readings should run faster or slower now

private:
    std::mutex cs; const double born = steady(); V coolNow, ins, lastS, grade = V::map(), cards = V::map(); double insT = 0, baseT = 0, lastT = 0, gradeT = 0, partT = 0, autoT = 0, errT = 0, preT = 0; int gradeV = 0, partV = 0, partRev = 0; bool usageAsked = false; DriveHeat heat;
};
