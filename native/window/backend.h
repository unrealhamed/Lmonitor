// What the QML knows as `backend` (lmonitor/qt/bridge.py): the settings, the newest numbers, updates. Hardware is read on two threads; this object only gets finished data.
#pragma once
#include <QClipboard>
#include <QDesktopServices>
#include <QFontDatabase>
#include <QGuiApplication>
#include <QTimer>
#include "contract.h"
#include "pace.h"
#include "places.h"
#include "updater.h"
#include "winapi.h"

inline bool hasArg(const char* a) { return QCoreApplication::arguments().contains(QLatin1String(a)); }
struct Wake { HANDLE h = CreateEventW(0, FALSE, FALSE, 0); void set() { SetEvent(h); } void wait(double s) { WaitForSingleObject(h, (DWORD)std::max(1.0, s * 1000)); } };

class Backend : public BackendBase {
public:
    Hub hub; Settings S; Wake wake, ovWake; std::atomic<bool> stop{false}, visible{true}, isCovered{false}, dark{false}, resting{false}, graphFast{false}, away{false}; std::atomic<HWND> window{0}; bool softly = false, hasIcons = false, blocked = false; QVariantMap back;
    std::function<void(bool)> pauseTools = [](bool) {}; std::function<void(const char*)> bump = [](const char*) {}; std::function<void()> collect; std::function<void(int)> stepped = [](int) {}; Place bar{S, ""}, hud{S, "hud_"}; FullScreen full;
    explicit Backend(QObject* p = nullptr) : BackendBase(p) {
        S.load(); publish(); hub.e.ui = [this](std::function<void()> f) { post(std::move(f)); }; hub.change = [this](std::function<void(Settings&)> f, bool now) { post([this, f, now] { f(S); cache.clear(); publish(); if (now) S.save(); else save.start(); }); };
        hub.e.learned = [this](const QString& k, const QString& t) { post([this, k, t] { V n = S["game_titles"]; if (n[k].is(t)) return; S.data.set("game_titles", n.set(k, t)); publish(); if (!save.isActive()) save.start(); }); };
        d.insert("ready", false); auto once = [this](QTimer& t, int ms, auto f) { t.setSingleShot(true); t.setInterval(ms); connect(&t, &QTimer::timeout, this, f); }; auto every = [this](QTimer& t, int ms, auto f) { t.setInterval(ms); connect(&t, &QTimer::timeout, this, f); };
        once(save, 60, [this] { S.save(); Core::tell("Changed"); }); once(settle, 1500, [this] { resting = false; if (!dark) Q_EMIT screenBack(); ovWake.set(); wake.set(); }); once(trimOnce, 4000, [this] { trim(false); }); once(calmDown, 700, [this] { setStep(usual); }); every(trimTimer, 300000, [this] { trim(true); }); every(sweepTimer, 30000, [this] { sweep(); });
        every(layoutTimer, 500, [this] { layoutPoll(true); }); every(netTimer, 400, [this] { netPoll(); }); every(updTimer, 3 * 3600 * 1000, [this] { QString s = upd["state"].s(); if (s == "none" || s == "error" || s == "idle") checkUpdate(); coolReminder(); }); connect(this, &BackendBase::settingsChanged, this, [this] { refreshSamples(); });
    }
    void post(std::function<void()> f) { QMetaObject::invokeMethod(this, std::move(f), Qt::QueuedConnection); }
    void publish() { hub.e.config(S.data, S.game); }

    // ---- start and end
    void open() { fromMemory(); outcome(); hub.open(); }
    void start() {
        sampler = std::thread([this] { loop(); }); fast = std::thread([this] { fastLoop(); }); autostartJob(-1); openFreeJob(); trimTimer.start(); sweepTimer.start(); fontsSoon(); checkUpdate(); updTimer.start(); QTimer::singleShot(60000, this, [this] { coolReminder(); });
    }
    // everything that would be lost or go on without the window, and nothing that waits (the end of the program follows at once)
    void leave() { stop = true; ovWake.set(); wake.set(); S.save(); hub.leave(); if (sampler.joinable()) sampler.detach(); if (fast.joinable()) fast.detach(); }

    // ---- the two threads
    bool aside() { return isCovered && !dark && !hub.cool.running() && !hub.watch.busy; }      // a full-screen game is in front: the core reads and records, here everything stands still
    bool atRest() {
        if (dark) { double age = Win::inputAge(); if (!std::isnan(age) && age + 2 < steady() - darkT && age < 1) post([this] { screenPower(true); }); }      // should Windows' word be missed: somebody at the keyboard sees a screen
        bool r = (resting && !hub.cool.running() && !hub.e.inGame()) || aside(); Reader::resting = r; return r;
    }
    bool gameCheck() {
        bool c = dark || Win::covered(window); if (c != isCovered) { isCovered = c; Win::aboveNormal(!c); post([this] { onCovered(); }); } bool s = Win::powerSaver(); if (s != saver) { saver = s; post([this] { Q_EMIT powerChanged(); }); } return c;
    }
    void loop() {
        SetThreadDescription(GetCurrentThread(), L"sampler"); bool told = false; QSet<QString> going; while (!stop) {
            if (atRest()) { wake.wait(2); if (!dark) gameCheck(); continue; } double t = steady(); try {
                bool c = gameCheck(), shown = visible && !c; hub.e.sample(); V fresh = hub.e.alerts.take(); auto now = hub.e.alerts.now(); if (fresh || now != going) { going = now; post([this, fresh] { onAlerts(fresh); }); }
                if (shown || !told) { told = true; auto x = std::make_shared<QVariantMap>(hub.e.dashboard().qm()); post([this, x] { onSampled(*x); }); }
            } catch (std::exception& x) { Log::error("sampler", x.what()); } catch (DbError& x) { Log::error("sampler", x.text); }
            bool busy = visible || hub.cool.running(); hub.e.idle = !busy && !hub.e.graphFast; wake.wait(std::max(.05, (busy ? hub.e.interval.load() : 3.5) - (steady() - t))); }
    }
    void fastLoop() {                           // the moving charts, and every 2 s: the frame counter, games, sessions
        SetThreadDescription(GetCurrentThread(), L"charts"); double house = 0, liveT = 0; while (!stop) {
            if (atRest()) { if (aside() && hub.e.fps.alive()) hub.e.fps.stop(); ovWake.wait(2); continue; } double wait = 2; try {
                double now = steady(); if (now - house >= 2) { house = now; QString game; int g = hub.every2(visible, game); if (hub.pace.exchange(false)) wake.set(); if (g) post([this, g, game] { if (g == 1 ? S.beginGame(game) : S.endGame()) settingsTouched(); else publish(); }); }
                bool f = graphFast && visible && !isCovered; hub.e.graphFast = f; hub.e.graphAway = away.load();
                if (f) { if (hub.e.tick() && (!away || now - liveT >= .95)) { liveT = now; auto x = std::make_shared<QVariantMap>(hub.e.liveView().qm()); post([this, x] { live = *x; Q_EMIT liveChanged(); }); } wait = std::min(wait, std::max(.01, hub.e.tickAt() + hub.e.period() - wall())); }
            } catch (std::exception& x) { Log::error("charts", x.what()); } catch (DbError& x) { Log::error("charts", x.text); }
            ovWake.wait(wait); }
    }

    // ---- the newest numbers. For the whole window they cost some ms: in the middle of a movement that is a jump, so they wait for its end
    void onSampled(const QVariantMap& x) { double left = HOLD - 1000 * (steady() - hurryT); if (left > 0) { if (!holding) QTimer::singleShot((int)left + 1, this, [this] { if (holding) { holding = false; show(held); held.clear(); } }); holding = true; held = x; return; } holding = false; show(x); }
    void show(const QVariantMap& x) {
        d = x; Q_EMIT dashboardChanged(); QVariantMap can = d["can"].toMap(), safe = d["safe"].toMap(), h; QVariantList gaps; if (d["ready"].toBool()) for (auto p : {std::pair("cpu", "CPU temperature"), std::pair("gpu", "GPU temperature"), std::pair("fps", "FPS")}) if (can[p.first].toString() == "missing") gaps << QVariantMap{{"k", p.first}, {"t", p.second}};
        h["gaps"] = gaps; h["safe"] = QVariantMap{{"active", safe["active"].toBool()}, {"game", safe["game"].toString()}}; if (h != hints) { hints = h; Q_EMIT overlayHintsChanged(); } auto v = hub.e.vendors(); auto a = Theme::brand(v.first, v.second, 0), b = Theme::brand(v.first, v.second, 1); QVariantMap br{{"cpu", QVariantList{a.first, b.first}}, {"gpu", QVariantList{a.second, b.second}}}; if (br != brand) { brand = br; cache.clear(); Q_EMIT brandsChanged(); refreshSamples(); } if (hwOpen) loadHw();
    }
    QVariantMap dashboard_() const override { return d; } QVariantMap live_() const override { return live; } QVariantMap overlayHints_() const override { return hints; } QVariantMap brands_() const override { return brand; } QVariantList hardware_() const override { return hw; }
    void loadHw() { QVariantList x = Rows::columns(hub.e.hardware(hwTab)).ql(); if (x != hw) { hw = x; Q_EMIT hardwareChanged(); } } void openHardware(int t, bool on) override { hwOpen = on; hwTab = std::clamp(t, 0, (int)hardwareTabs_().size() - 1); if (on) loadHw(); } QStringList hardwareTabs_() const override { return {"CPU / GPU", "Memory", "Storage", "Network", "Sensors", "System"}; }
    QVariantMap graphs(int s) override { return hub.e.graphs(s).qm(); } int interval_() const override { return (int)(const_cast<Backend*>(this)->hub.e.interval * 1000); } void setGraphFast(bool on) override { graphFast = on; ovWake.set(); } void setAway(bool on) override { away = on; ovWake.set(); }

    // ---- games and the screen
    bool covered_() const override { return isCovered; } void onCovered() { Q_EMIT coveredChanged(); pauseTools(!visible || isCovered); if (!isCovered) wake.set(); }
    void setUiVisible(bool on) override { if (on == visible) return; visible = on; pauseTools(!on || isCovered); if (on) { wake.set(); trimOnce.stop(); fontsSoon(); } else trimOnce.start(); }
    void enteringFullScreen() override { full.remember(window); } void leavingFullScreen(bool max) override { if (max) full.hold(); } void leftFullScreen() override { full.release(); }
    // the screen is off: nothing is drawn, and unless a game or a cooling test runs, no sensor is read
    void screenPower(bool on) override { if (on != dark) return; dark = !on; if (dark) { settle.stop(); resting = true; darkT = steady(); Log::note("screen", "off"); } else { settle.start(); Log::note("screen", QString("on again after %1 s").arg((int)(steady() - darkT))); } if (dark != isCovered) { isCovered = dark.load(); onCovered(); } if (!dark) Q_EMIT screenBack(); }

    // ---- pace: the window's steps, shorter ones for a moment after a click, a key, the wheel
    bool lowEnd_() const override { return softly || saver || S["motion"].is("saver") || (S["ui_solid"].isBool() && S["ui_solid"].b); }
    void pace(double hz) override { usual = Pace::step(hz, lowEnd_()); quick = Pace::quick(hz, lowEnd_()); setStep(usual); } void setStep(int ms) { step = ms; Pace::set(ms); stepped(ms); }
    void hurry() { if (!calmDown.isActive()) hurryT = steady(); calmDown.start(); if (quick < usual && step != quick) setStep(quick); }

    // ---- settings
    QVariantMap settings_() const override { return cache.settings([this] { V x = S.data; x.set("group_colors", groupColors()).set("sys_anim", Win::animations()).set("font_resolved", font(S["font"].s())); return x.qm(); }); }
    QVariantMap ui_() const override { return cache.ui([this] { V x = Theme::colors(S["ui_mode"].s(), S["ui_accent"].s(), S["ui_solid"].isBool() && S["ui_solid"].b); return x.set("zoom", S["ui_scale"].num() / 100).qm(); }); }
    V groupColors() const { V c = Theme::T()["groups"]; auto v = const_cast<Backend*>(this)->hub.e.vendors(); auto b = Theme::brand(v.first, v.second, 2); if (!b.first.isEmpty()) c.set("CPU", b.first); if (!b.second.isEmpty()) c.set("GPU", b.second); return c; }
    QString font(const QString& want) const { static const QHash<QString, QString> have = [] { QHash<QString, QString> h; for (auto& f : QFontDatabase::families()) h[f.toLower()] = f; return h; }(); for (const QString& n : {want, QString("Consolas"), QString("Cascadia Mono"), QString("Courier New")}) if (have.contains(n.toLower())) return have[n.toLower()]; return want; }
    void settingsTouched() override { cache.clear(); publish(); ovWake.set(); Q_EMIT settingsChanged(); if (!save.isActive()) save.start(); if (hud.win) Q_EMIT hudStateChanged(); if (hub.e.idle) wake.set(); }      // the overlays follow the file: a slider moves them while it is dragged
    bool change(const QString& k, V v) { if (v.isNum() && !v.isInt() && v.num() == std::floor(v.num()) && std::fabs(v.num()) < 9e15) v = v.whole(); bool was = !S.game.isEmpty(), ok = S.set(k, v); if (was && S.game.isEmpty()) hub.e.gameOver(); return ok; }
    void setSetting(const QString& k, const QVariant& v) override { if (!change(k, V::from(v))) return; settingsTouched(); if (k == "motion" || k == "ui_solid") Q_EMIT powerChanged(); if (k == "open_free") openFreeJob(); }
    void setShow(const QString& k, bool on) override { if (S.setShow(k, on)) settingsTouched(); } void resetSettings() override { S.resetOverlay(); settingsTouched(); }
    void moveGroup(const QString& name, int by) override {
        V o = S["order"]; QStringList g; for (auto& x : o["groups"].items()) g << x.s(); int i = g.indexOf(name), n = g.size(); if (i < 0) return; int j = std::clamp(i + by, 0, n - 1);
        if (Presets::current(S.data) == "minimal") { QStringList four; for (auto& x : g) if (x == "FPS" || x == "GPU" || x == "CPU" || x == "RAM") four << x; int k = four.indexOf(name); j = k < 0 ? i : g.indexOf(four[std::clamp(k + by, 0, 3)]); } g.swapItemsAt(i, j); V l = V::list(); for (auto& x : g) l.push(x); S.setOrder(o.set("groups", l)); settingsTouched();
    }
    QVariantList groups_() const override { QVariantList r; for (auto& g : Metrics::groups().items()) { QVariantList l; for (auto& x : g[1].items()) l << QVariantMap{{"key", x[0].s()}, {"label", x[1].s()}}; r << QVariantMap{{"name", g[0].s()}, {"items", l}}; } return r; }
    QVariantList uiScales_() const override { return Theme::T()["scales"].ql(); } QVariantList uiAccents_() const override { bool l = ui_().value("light", true).toBool(); QVariantList r; for (auto& a : Theme::T()["accents"].items()) r << QVariantMap{{"key", a[0].s()}, {"name", a[1].s()}, {"hex", a[l ? 3 : 2].s()}}; return r; }
    bool onboardPending_() const override { return S["onboard"].is("pending"); } QVariantList proposals_() const override { return {}; } bool isAdmin_() const override { return isAdmin(); } QString version_() const override { return APP_VERSION; }

    // ---- the overlays' settings (the core draws them; here only the page about them)
    QString overlayPreset_() const override { return Presets::current(S.data); } bool overlayOn_() const override { return Presets::isOn(S.data); } QVariantMap overlayParts_() const override { return Presets::parts(S.data).qm(); } bool moving_() const override { return false; }
    void many(const V& v) { if (v && S.setMany(v)) settingsTouched(); } void setOverlayPreset(const QString& k) override { V v = Presets::values(k, S.data); if (!v.none()) many(v); } void setOverlayOn(bool on) override { many(Presets::flip(S.data, on)); } void setOverlayPart(const QString& k, bool on) override { many(Presets::part(S.data, k, on)); }
    void keepOverlayPreset(const QString& k) override { QTimer::singleShot(300, this, [this, k] { setOverlayPreset(k); }); }      // the page is gone first: its old rows would ask for what is not there any more
    void nextLook() { if (Presets::isOn(S.data)) setOverlayPreset(Presets::after(S.data)); else setOverlayOn(true); }
    QVariantMap overlay_() const override { return {{"groups", QVariantList()}, {"graph", QVariant()}}; } QVariantList huds_() const override { return {QVariantMap{{"items", QVariantList()}, {"accent", "#35d6ff"}}}; }
    QVariantList hudStyles_() const override { QVariantMap m; for (auto& p : S.data.pairs()) if (p.first.startsWith("hud_")) m[p.first] = p.second.q(); return {m}; } QVariantList hudStates_() const override { return {QVariantMap{{"grab", false}, {"rel", hud.win ? hud.rel() : QVariantMap{{"x", 1.0}, {"y", 0.0}}}}}; }
    void setHudSetting(int n, const QString& k, const QVariant& v) override { if (!n && k.startsWith("hud_")) setSetting(k, v); } void dragStart(int) override {}
    void setHudItem(int n, const QString& k, bool on) override { if (n) return; V l = S["hud_items"], o = V::list(); if (on) { o = l; if (!l.contains(V(k))) o.push(k); } else { for (auto& x : l.items()) if (!x.is(k)) o.push(x); if (!o) o = l; } if (S.set("hud_items", o)) settingsTouched(); }
    void resetHud(int n) override { if (n) return; for (auto& p : Settings::defaults().pairs()) if (p.first.startsWith("hud_") && p.first != "hud_on") S.set(p.first, p.second); settingsTouched(); }
    QVariantList hudCatalog_() const override { QVariantList r; for (auto& k : Hud::T()["order"].items()) { const V& x = Hud::T()["items"][k.s()]; r << QVariantMap{{"key", k.s()}, {"title", x[0].s()}, {"unit", x[1].s()}}; } return r; }
    QVariantList hudThemes_() const override { QVariantList r; for (auto& t : Hud::T()["themes"].items()) r << QVariantMap{{"key", t[0].s()}, {"name", t[1].s()}, {"accent", t[2].s()}, {"colors", t[3].q()}}; return r; }
    QVariantMap overlayPlace_() const override { return bar.rel(); }
    QVariantMap overlayPlaces_() const override {
        QVariantMap out, now = overlayPlace_(); const V& saved = S["ov_places"]; QString cur = Presets::windowLook(S.data); for (const char* k : {"minimal", "custom", "card"}) { const V& p = saved[k]; if (cur == k || !p) { out[k] = now; continue; } if (!p["pos"].is("custom")) { auto f = Place::of(p["pos"].s()); out[k] = QVariantMap{{"x", f.first}, {"y", f.second}}; continue; }
            QScreen* s = Place::screen(p["monitor"].s()); if (!s) { out[k] = now; continue; } double r = s->devicePixelRatio(); out[k] = QVariantMap{{"x", std::clamp(p["x"].num() / r / std::max(1.0, s->geometry().width() * .85), 0.0, 1.0)}, {"y", std::clamp(p["y"].num() / r / std::max(1.0, s->geometry().height() * .9), 0.0, 1.0)}}; } return out;
    }
    QVariantMap sampleBars_() const override { if (!hasBars) { hasBars = true; bars = makeBars(); } return bars; } QVariantList sampleHuds_() const override { if (!hasHuds) { hasHuds = true; charts = makeHuds(); } return charts; }
    QVariantMap makeBars() const { return Look::sampleBars(S.data, groupColors(), const_cast<Backend*>(this)->hub.e.fps.alive()).qm(); } QVariantList makeHuds() const { return {Look::sampleHud(S.data, const_cast<Backend*>(this)->hub.e.fanFull()).q()}; }
    void refreshSamples() override { if (hasBars) { auto x = makeBars(); if (x != bars) { bars = x; Q_EMIT sampleBarsChanged(); } } if (hasHuds) { auto x = makeHuds(); if (x != charts) { charts = x; Q_EMIT sampleHudsChanged(); } } }
    QStringList screens_() const override { return Displays::names(); } QStringList screenLabels_() const override { return Displays::labels(); } QVariantList screenHz_() const override { return Displays::hz(); }

    // ---- every game keeps its own overlay settings
    QVariantMap gameProfile_() const override {
        auto* e = &const_cast<Backend*>(this)->hub.e; V l = V::list(), normal = Presets::with(S.data, S.base); auto& p = S["game_profiles"].pairs(); for (auto i = p.rbegin(); i != p.rend() && l.size() < 12; ++i) { V s = Presets::with(normal, i->second); if (!s["on"] && s["hud_on"]) s.set("ov_preset", "graph"); QString c = Presets::current(s); l.push(V::map({{"exe", i->first}, {"name", e->gameName(i->first)}, {"look", c == "minimal" ? "Simple" : c == "custom" ? "Custom" : c == "card" ? "Dashboard" : "Graph"}})); }
        return V::map({{"on", bool(S["profiles_on"])}, {"game", e->gameName(S.game)}, {"games", l}}).qm();
    }
    void forgetGame(const QString& exe) override { S.forgetGame(exe); settingsTouched(); }
    bool nameProgram(QString exe, const QString& name) { exe = exe.toLower(); if (exe.isEmpty()) return false; QString n = py::cut(py::words(name), 60); V l = S["game_names"]; if (!n.isEmpty() && n.toLower() != Names::fileName(exe).toLower()) l.set(exe, n); else l.del(exe); S.data.set("game_names", l); publish(); hub.renamed(); return true; }

    // ---- warnings
    void onAlerts(const V& fresh) { const V& fa = table()["alerts"]["fa"]; for (auto& a : fresh.items()) { const V& t = fa[a["key"].s()]; bool p = S.fa() && t; Q_EMIT alertRaised(p ? t[0].s() : a["title"].s(), p ? t[1].s() : a["tip"].s()); } Q_EMIT alertsChanged(); }
    QVariantMap alerts_() const override { auto& al = const_cast<Backend*>(this)->hub.e.alerts; auto now = al.now(); QSet<QString> seen; V r = V::list(); V all = al.list(); for (auto& a : all.items()) { QString k = a["key"].s(); r.push(V::map({{"key", k}, {"title", a["title"]}, {"tip", a["tip"]}, {"open", now.contains(k) && !seen.contains(k)}, {"when", stamp(a["t"].num(), "%H:%M")}})); seen << k; } return V::map({{"on", bool(S["alerts_on"])}, {"recent", r}, {"open", (int)now.size()}}).qm(); }
    void setAlertsOn(bool on) override { S.set("alerts_on", on); settingsTouched(); Q_EMIT alertsChanged(); }
    void coolReminder() { if (!hub.coolingDue(S)) return; publish(); save.start(); bool fa = S.fa(); Q_EMIT trayInfo(fa ? "وقت آزمون خنک‌کننده است" : "Time for a cooling test", fa ? "سه ماه گذشته است. یک آزمون تازه نشان می‌دهد کامپیوترت هنوز به همان خنکی می‌ماند یا نه." : "Three months have passed. A new test shows whether this PC still stays as cool."); }
    QString errorReportText() override { return hub.errorText(); } void errorReportOpen() override { QDesktopServices::openUrl(QUrl(ErrorReport::url(REPO, hub.errorText()), QUrl::StrictMode)); hub.errorSeen(); } void errorReportDismiss() override { hub.errorSeen(); }
    bool clearHistory() override { bool all = hub.clear(); bump("sessions"); bump("reports"); Q_EMIT dashboardChanged(); return all; } void openDataFolder() override { QDir().mkpath(Paths::dir()); QDesktopServices::openUrl(QUrl::fromLocalFile(Paths::dir())); }

    // ---- Your PC
    QVariantMap hardwareLayout_() const override { auto* me = const_cast<Backend*>(this); if (lay.isEmpty()) { me->lay.insert("ready", false); me->layoutPoll(false); } return lay; }
    void layoutPoll(bool tell) { V v = hub.e.layout(); bool ready = bool(v["ready"]), again = bool(v["again"]); if (ready) { if (v != layV) { layV = v; lay = v.qm(); if (tell) Q_EMIT layoutChanged(); } if (!again) return layoutTimer.stop(); } layoutTimer.start(); }
    void relayout() override { hub.e.relayout(); layoutPoll(true); } QVariant partitionsOf(const QString& disk) override { static Partitions p; p.refresh(); return p.one(disk).q(); }
    void setYourPcOpen(bool on) override { pages = std::max(0, pages + (on ? 1 : -1)); hub.e.yourpcOpen = pages > 0; if (on) wake.set(); } void setRamOpen(bool on) override { hub.e.ramOpen = on; if (on) wake.set(); }      // (counted: a page that is left goes after the next one came)
    void requestMap() override {
        V l = hub.e.layoutNow(); QString label = l["system"]["label"].s(); if (label.isEmpty()) label = "?"; QString body = QString("**Model:** %1\n**CPU:** %2\n**GPU:** %3\n**Lmonitor:** %4\n\nThe inside of this laptop is not in Lmonitor's list yet.\nA photo of the inside (bottom cover off) or a link to a teardown video / article helps a lot:\n\n\n\nWant to draw it yourself? The guide: https://github.com/%5/blob/main/docs/CONTRIBUTING_LAPTOP_MAPS.md\n").arg(label, l["cpu"]["name"].s(), l["gpu"]["name"].s(), APP_VERSION, REPO);
        QDesktopServices::openUrl(QUrl(QString("https://github.com/%1/issues/new?title=%2&body=%3").arg(REPO, QString::fromLatin1(QUrl::toPercentEncoding("Laptop drawing: " + label, "/")), QString::fromLatin1(QUrl::toPercentEncoding(body, "/"))), QUrl::StrictMode));
    }
    void copyText(const QString& t) override { QGuiApplication::clipboard()->setText(t); }

    // ---- the welcome, What's new, the start animation
    QVariantMap introPlan_() const override { if (intro.isEmpty()) intro = makeIntro(); return intro; }
    QVariantMap makeIntro() const {
        V none = V::map({{"mode", "none"}, {"brand", ""}, {"family", ""}, {"cpu", ""}, {"gpu", ""}, {"laptop", false}}); if (hasArg("--startup") || !back.isEmpty() || S["intro"].is("off") || (S["ui_solid"].isBool() && S["ui_solid"].b) || S["motion"].is("saver") || !Win::animations()) return none.qm();
        auto* e = &const_cast<Backend*>(this)->hub.e; auto b = [](const char* k) { return Layout::bios(k); }; QString g = e->gpuName().trimmed(), maker = Intro::brand(b("SystemManufacturer")); if (maker.isEmpty()) maker = Intro::brand(b("BaseBoardManufacturer")); bool bat = !Pc::battery().none(); QString kind = Layout::kindOf(V::map({{"native", Layout::native()}}), bat, g);
        return V::map({{"mode", "full"}, {"brand", maker}, {"family", Intro::family(b("SystemFamily"), b("SystemProductName"), maker)}, {"model", b("SystemProductName").s()}, {"cpu", Intro::cpuShort(Reg::get(HKEY_LOCAL_MACHINE, "HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0", "ProcessorNameString").s()).trimmed()}, {"gpu", Intro::gpuShort(g).trimmed()}, {"laptop", kind == "laptop" || (kind == "unknown" && bat)}, {"board", Intro::family("", b("BaseBoardProduct"), Intro::brand(b("BaseBoardManufacturer")))}}).qm();
    }
    void introPlayed(const QString& m) override { if (m == "full") { S.data.set("intro_version", APP_VERSION); S.save(); } } bool startHidden_() const override { return hasArg("--startup") || !back.isEmpty(); } QVariant back_() const override { return back; }
    QVariantMap whatsNew_() const override { if (!askedNew) { askedNew = true; auto* me = const_cast<Backend*>(this); if (!S["seen_version"] && !S.existed) me->seenVersion(); else news = WhatsNew::pending(S["seen_version"].s(), APP_VERSION).qm(); } return news; } void seenVersion() { S.data.set("seen_version", APP_VERSION); S.save(); }
    QVariantMap whatsNewLatest_() const override { return WhatsNew::latest(APP_VERSION).qm(); } QVariantList tourSteps_() const override { return WhatsNew::tour().ql(); } void whatsNewDone() override { seenVersion(); if (S.set("onboard", "done")) settingsTouched(); }

    // ---- network usage
    QVariantMap netUsage_() const override { return netView; } void setNetUsageOpen(bool on) override { if (!on) return netTimer.stop(); hub.e.usage.refresh(); netBuild(); netTimer.start(); } void netUsageRefresh() override { hub.e.usage.refresh(true); netBuild(); netTimer.start(); }
    void netBuild() { netView = hub.e.usage.view(nDays, nDay, nHour, nPart, S.fa()).qm(); nSeen = hub.e.usage.version; nT = steady(); nFa = S.fa(); Q_EMIT netUsageChanged(); }
    void netPoll() { if (!visible || isCovered) return; auto& u = hub.e.usage; if (u.loaded && wall() - std::max(u.loaded, u.tried) > 3600) u.refresh(); if (u.version != nSeen || S.fa() != nFa || steady() - nT >= 30) netBuild(); }
    void netUsageRange(int n) override { nDays = n; nDay = V(); nHour = nPart = -1; netBuild(); } void netUsageDay(double t) override { auto b = netView["bars"].toList(); bool today = !b.isEmpty() && b.last().toMap()["start"].toDouble() == t; nDay = today ? V() : V(t); nHour = nPart = -1; netBuild(); }
    void netUsagePart(int p) override { nPart = p == nPart ? -1 : p; nHour = -1; netBuild(); } void netUsageHour(int h) override { nHour = h == nHour ? -1 : h; netBuild(); }

    // ---- start with Windows, and open without asking: tasks of Windows' own Task Scheduler (highest rights, also on battery)
    static Run tasks(const QStringList& a) { return run(sys32("schtasks.exe"), a, 20000); } static const char* taskName(bool byHand) { return byHand ? "Lmonitor open" : "Lmonitor"; } static bool taskOn(bool byHand = false) { return tasks({"/Query", "/TN", taskName(byHand)}).code == 0; }
    static QString taskXml(QString user = {}, QString exe = {}, bool byHand = false) {      // byHand: what the icon starts, instead of Windows' question (native/start)
        auto esc = [](const QString& s) { return s.toHtmlEscaped().replace("&quot;", "\""); }; if (user.isEmpty()) user = qEnvironmentVariable("USERDOMAIN") + "\\" + qEnvironmentVariable("USERNAME"); while (user.startsWith('\\')) user.remove(0, 1); if (exe.isEmpty()) exe = starter();
        const QString about = byHand ? "Opens Lmonitor without Windows asking each time (made by Lmonitor's \"Open without asking\" option)." : "Starts Lmonitor when you sign in (made by Lmonitor's \"Start with Windows\" option).", when = byHand ? "" : "  <Triggers><LogonTrigger><Enabled>true</Enabled><UserId>%1</UserId><Delay>PT8S</Delay></LogonTrigger></Triggers>\n";
        return ("<?xml version=\"1.0\" encoding=\"UTF-16\"?>\n<Task version=\"1.2\" xmlns=\"http://schemas.microsoft.com/windows/2004/02/mit/task\">\n  <RegistrationInfo><Description>" + about + "</Description></RegistrationInfo>\n" + when
            + "  <Principals><Principal id=\"Author\"><UserId>%1</UserId><LogonType>InteractiveToken</LogonType><RunLevel>HighestAvailable</RunLevel></Principal></Principals>\n  <Settings>\n    <MultipleInstancesPolicy>" + (byHand ? "Parallel" : "IgnoreNew") + "</MultipleInstancesPolicy>\n    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>\n    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>\n    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>\n"
            + (byHand ? "    <Priority>5</Priority>\n" : "") + "    <AllowStartOnDemand>true</AllowStartOnDemand>\n    <Enabled>true</Enabled>\n  </Settings>\n"
            + "  <Actions Context=\"Author\"><Exec><Command>%2</Command>" + (byHand ? "" : "<Arguments>--startup</Arguments>") + "<WorkingDirectory>%3</WorkingDirectory></Exec></Actions>\n</Task>\n").arg(esc(user), esc(exe), esc(QDir::toNativeSeparators(QFileInfo(exe).path())));
    }
    static QString starter() { return Quiet::ready() ? Quiet::exe() : Updater::exe(); }      // the small program in Program Files that looks before it starts, where the installer put it
    static QString setTask(bool on, bool byHand = false) {
        const QString name = taskName(byHand); auto why = [](const Run& r) { QString t = oem(r.out + r.err).trimmed(); return r.code == 0 ? QString() : (t.isEmpty() ? QString("Windows refused") : t.right(200)); }; if (!on) return taskOn(byHand) ? why(tasks({"/Delete", "/TN", name, "/F"})) : QString();
        QDir().mkpath(Updater::folder()); QString p = Updater::folder() + (byHand ? "\\task_open.xml" : "\\task.xml"), x = taskXml({}, {}, byHand); QFile f(p); if (!f.open(QIODevice::WriteOnly)) return f.errorString(); f.write("\xff\xfe"); f.write((const char*)x.utf16(), x.size() * 2); f.close(); Run r = tasks({"/Create", "/TN", name, "/XML", p, "/F"}); QFile::remove(p); return why(r);
    }
    static bool taskHere(bool byHand) { return oem(tasks({"/Query", "/TN", taskName(byHand), "/XML"}).out).contains(starter().toHtmlEscaped(), Qt::CaseInsensitive); }
    void autostartJob(int on) {                 // -1: only look (and make a lost task again when the person wanted it)
        bool wanted = bool(S["autostart_on"]); int mine = ++autoNo; std::thread([this, on, wanted, mine] { std::lock_guard g(taskLock()); if (mine != autoNo) return; QString err; bool is; if (on >= 0) { err = setTask(on); is = taskOn(); } else { is = taskOn(); if (wanted && Updater::installed() && isAdmin() && !(is && taskHere(false))) { Log::note("autostart", QString("the Windows task was %1 - made again").arg(is ? "pointing elsewhere" : "missing")); err = setTask(true); is = taskOn(); } }
            if (mine == autoNo) post([this, is, err] { autoOn = is; autoErr = err; if (S["autostart_on"].none() && is) { S.data.set("autostart_on", true); save.start(); } Q_EMIT autostartChanged(); }); }).detach();
    }
    static std::mutex& taskLock() { static std::mutex one; return one; }
    // -1: not on this PC (Lmonitor's folder is open for other programs, or no administrator), 0: off, 1: on
    int openFree_() const override { return !Updater::installed() && Core::dev() ? 1 : freeOn; }      // (the tests see the row, too)
    void openFreeJob() {
        if (!Updater::installed() || !isAdmin()) return; int mine = ++freeNo; bool on = !(S["open_free"].isBool() && !S["open_free"].b); std::thread([this, on, mine] { std::lock_guard g(taskLock()); if (mine != freeNo) return; int is = -1; QString err; if (Quiet::ready()) { if (on != taskOn(true) || (on && !taskHere(true))) err = setTask(on, true); is = taskOn(true); if (!err.isEmpty()) Log::error("open without asking", err); }
            post([this, is] { if (is != freeOn) { freeOn = is; Q_EMIT autostartChanged(); } }); }).detach();
    }
    int freeOn = -1; std::atomic<int> freeNo = 0;
    bool autostart_() const override { return autoOn; } QString autostartError_() const override { return autoErr; } void setAutostart(bool on) override { autoOn = on; S.data.set("autostart_on", on); publish(); save.start(); Q_EMIT autostartChanged(); autostartJob(on); }

    // ---- updates
    QVariantMap update_() const override { return upd.qm(); } void setUpdate(const V& v) { upd = v; Q_EMIT updateChanged(); }
    V must(const char* state, const V& more = V::map(), const V& of = {}) {
        const V& i = of ? of : info; const V& t = S["mandatory_tries"]; qint64 n = t["version"] == i["version"] ? t["count"].whole() : 0; V o = V::map({{"state", state}, {"version", i.get("version", "")}, {"mandatory", true}, {"current", APP_VERSION}, {"reason_en", i.get("reason_en", "")}, {"reason_fa", i.get("reason_fa", "")}, {"retried", n > 0}, {"manual", n >= 3}, {"page", i.get("page", "")}});
        if (!failCode.none() && !strcmp(state, "available") && i["version"].is(failVersion)) o.update(V::map({{"state", "error"}, {"text", failText()}, {"code", failCode ? failCode : V()}})); return o.update(more);
    }
    QString failText() const { return failCode ? "The update could not be installed." : "The installation finished, but Lmonitor is still the old version."; }
    void fromMemory() {                         // a required update that was proved before stays required at the next start, also offline
        V doc = S["mandatory_manifest"], m = Updater::verified(doc); if (!(m && Updater::required(m, APP_VERSION))) { if (doc) { S.data.set("mandatory_manifest", V()).set("mandatory_tries", V()); publish(); } return; } info = Updater::info(m, doc["tag"]).set("mandatory", true).set("signed", true).set("manifest", doc); upd = must("available"); blocked = true;
    }
    void outcome() {                            // what became of the last install (written by its script, read once)
        QString f = Updater::folder(), old = Updater::oldFolder(); V r = Updater::result(f); if (r.none() && old != f) r = Updater::result(f = old); if (r.none()) return; auto cur = Updater::ver(APP_VERSION), want = Updater::ver(r[1]);
        if (!r[0] && !want.empty() && cur >= want) { Log::note("update", QString("installed ") + APP_VERSION); S.data.set("mandatory_tries", V()); for (auto& x : QDir(f).entryInfoList({"*.exe", "*.cmd", "*.part"}, QDir::Files)) QFile::remove(x.filePath()); return; }
        failVersion = r[1].s(); failCode = r[0]; Log::note("update", QString("install of %1 failed: setup exit code %2, still %3").arg(failVersion).arg(failCode.whole()).arg(APP_VERSION)); if (upd["mandatory"]) upd = must("available"); else { upd = V::map({{"state", "error"}, {"known", true}, {"text", failText() + QString(" (setup code %1)").arg(failCode.whole())}}); keepError = true; }
    }
    void remember(const V& i) { S.data.set("mandatory_manifest", i["mandatory"] && i["manifest"] ? i["manifest"] : V()); publish(); save.start(); }
    void updateJob(bool load, bool quiet = false) {
        V i = info; bool req = bool(i["mandatory"]); std::thread([this, load, quiet, i, req] { V o, got = V::map(); try {
                if (load) { double last = 0, t = steady(); QString p = Updater::download(i, Updater::folder(), [&](qint64 n, qint64 all) { double k = all ? double(n) / all : 0, now = steady(); got = V::map({{"progress", k}, {"done", n}, {"total", all}}); if (k - last >= .02 || k >= 1 || now - t >= 1) { last = k; t = now; V x = got; post([this, x, req, i] { onUpdate(req ? must("downloading", x) : Presets::with(x, V::map({{"state", "downloading"}, {"version", i.get("version", "")}}))); }); } }); post([this, p, req, i] { onUpdate((req ? must("ready") : V::map({{"version", i.get("version", "")}})).set("state", "ready").set("path", p)); }); return; }
                V n = Updater::latest(APP_VERSION); if (req && n && !n["mandatory"] && !n["manifest"]) n = i; post([this, n, quiet] { onUpdate((n.none() ? V::map({{"state", "none"}}) : n["mandatory"] ? must("available", V::map(), n) : V::map({{"state", "available"}, {"version", n["version"]}, {"notes", n.get("notes", "")}})).set("info", n).set("quiet", quiet)); }); return;
            } catch (Updater::Error& e) {
                QString text = Updater::plain(e), cause = e.file ? "file" : text.startsWith("No internet") ? "net" : ""; if (load) text = "Download failed: " + text.replace("Lmonitor tries again later.", "Try again later."); if (quiet) return; got.set("text", text).set("download", load); if (load) got.set("cause", cause);
                post([this, got, load, req, text] { onUpdate(req && load ? must("error", got) : V::map({{"state", "error"}, {"text", text}, {"download", load}})); }); } }).detach();
    }
    void onUpdate(V x) {
        QString s = x["state"].s(); if (upd["state"].in({"downloading", "ready"}) && (s == "available" || s == "none" || (x.has("download") && !x["download"]))) return;      // the answer of a check that began before the download must not hide it
        if (x.has("info")) { V i = x["info"]; bool quiet = bool(x["quiet"]); x.del("info"); x.del("quiet"); info = i; remember(i); if (quiet && (i.none() || (!i["mandatory"] && i["version"].is(failVersion)))) return; }
        if (upd["mandatory"] && !x["mandatory"]) { if (s != "none" && s != "available") return; blocked = false; remember(V()); } setUpdate(x); if (x["mandatory"]) { blocked = true; if (s != "downloading") Q_EMIT mandatoryShown(); } if (s == "available" && !x["version"].is(toldVersion)) { toldVersion = x["version"].s(); Q_EMIT updateFound(toldVersion); } if (s != "ready") return;
        QString path = x["path"].s(); bool req = bool(info["mandatory"]); auto wrong = [&](const QString& t) { setUpdate(req ? must("error", V::map({{"text", t}})) : V::map({{"state", "error"}, {"text", t}})); };
        if (info["sha256"]) { if (!Updater::matches(path, info["size"], info["sha256"])) { QFile::remove(path); return wrong("The downloaded file was not the right one, so it was not installed."); } if (req) { const V& t = S["mandatory_tries"]; qint64 n = t["version"] == info["version"] ? t["count"].whole() + 1 : 1; S.data.set("mandatory_tries", V::map({{"version", info["version"]}, {"count", n}})); S.save(); } }      // checked once more right before it runs
        try { Updater::begin(Updater::script(path, Updater::exe(), GetCurrentProcessId(), info["version"].s(), QDir::toNativeSeparators(QFileInfo(path).path()))); } catch (Updater::Error& e) { Log::error("update install start", e.text); return wrong("The installation could not start: " + e.text); } quitApp();
    }
    void checkUpdate() override { if (keepError) { keepError = false; return updateJob(false, true); } if (upd["mandatory"]) return updateJob(false); if (upd["state"].in({"checking", "downloading"})) return; setUpdate(V::map({{"state", "checking"}})); updateJob(false); }
    void installUpdate() override { if (!Updater::installed()) { QDesktopServices::openUrl(QUrl(info["page"].s())); return; } if (!upd["state"].in({"available", "error"}) || !info) return; failCode = V(); setUpdate(Presets::with(upd, V::map({{"state", "downloading"}, {"progress", 0}, {"done", 0}, {"total", 0}}))); updateJob(true); }
    void openUpdatePage() override { QString p = info["page"].s(); QDesktopServices::openUrl(QUrl(p.isEmpty() ? Updater::page() : p)); } void openWebsite() override { QDesktopServices::openUrl(QUrl(SITE)); } void quitApp() override { Core::tell("End"); QCoreApplication::quit(); }
    void fixMissing(const QString& fix) override { if (fix == "admin") { if (Win::asAdmin("--again")) quitApp(); } else if (fix == "pawnio") QDesktopServices::openUrl(QUrl("https://github.com/namazso/PawnIO.Setup/releases")); else if (fix == "presentmon") std::thread([this] { hub.e.restartFps(); }).detach(); }

    // ---- errors of the QML files: in the window and in error.log
    void qmlError(const QString& t) { errors << t; while (errors.size() > 8) errors.removeFirst(); Q_EMIT qmlErrorsChanged(); Log::error("qml", t); fprintf(stderr, "qml: %s\n", qPrintable(t)); } QString qmlErrors_() const override { return errors.join("\n\n"); } bool gameIcons_() const override { return hasIcons; }

    // ---- memory
    void fontsSoon() { for (int ms : {5000, 15000, 45000}) QTimer::singleShot(ms, this, [] { std::thread(Win::releaseFonts).detach(); }); } void trim(bool big) { if (visible) { if (big) std::thread(Win::releaseFonts).detach(); return; } if (!big || Win::memoryMb() >= 60) Win::trim(); }
    void sweep() { if (!collect || !visible) return; double left = HOLD - 1000 * (steady() - hurryT); if (left > 0) return QTimer::singleShot((int)left + 200, this, [this] { sweep(); }); collect(); }      // every reading leaves used-up values in QML; its own collector comes far too late, so it is asked twice a minute, never in a movement

private:
    static constexpr double HOLD = 620; struct Cache { mutable std::optional<QVariantMap> s, u; void clear() { s.reset(); u.reset(); } template <class F> const QVariantMap& settings(F f) const { if (!s) s = f(); return *s; } template <class F> const QVariantMap& ui(F f) const { if (!u) u = f(); return *u; } } cache;
    QTimer save, settle, trimOnce, trimTimer, sweepTimer, calmDown, layoutTimer, netTimer, updTimer; std::thread sampler, fast; std::atomic<bool> saver{false}; std::atomic<double> darkT{0}; std::atomic<int> autoNo{0};
    QVariantMap d, live, hints{{"gaps", QVariantList()}, {"safe", QVariantMap{{"active", false}, {"game", ""}}}}, brand{{"cpu", QVariantList{"", ""}}, {"gpu", QVariantList{"", ""}}}, held, lay, netView{{"state", "idle"}}; QVariantList hw{QVariantList(), QVariantList()}; bool holding = false, hwOpen = false, autoOn = false, keepError = false, nFa = false; int hwTab = 0, pages = 0, usual = 16, quick = 16, step = 16; double hurryT = -9, nT = 0;
    mutable QVariantMap bars, intro, news; mutable QVariantList charts; mutable bool hasBars = false, hasHuds = false, askedNew = false; V layV, nDay, info, upd = V::map({{"state", "idle"}, {"text", ""}}), failCode; int nDays = 7, nHour = -1, nPart = -1, nSeen = -1; QString autoErr, failVersion, toldVersion; QStringList errors;
};
