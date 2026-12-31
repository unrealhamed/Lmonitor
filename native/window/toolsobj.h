// What the QML knows as `tools` (lmonitor/qt/tools.py): the pages Sessions, Cooling test, PC check, Optimizer, Storage. The work is done on threads of its own;
// while one of these pages is open, this looks at their counters and hands over finished data. Nothing is looked at while none is open.
#pragma once
#include <QImage>
#include "backend.h"

class Tools : public ToolsBase {
public:
    Backend& b; Hub& h; bool paused = false;
    Tools(Backend& back, QObject* p = nullptr) : ToolsBase(p), b(back), h(back.hub) {
        connect(&timer, &QTimer::timeout, this, [this] { poll(); }); timer.setInterval(600); b.pauseTools = [this](bool on) { pause(on); }; b.bump = [this](const char* n) { bump(n); }; QTimer::singleShot(b.back.isEmpty() ? 2000 : 5000, this, [this] { warm(); });
        for (auto n : {"diag", "opt", "storage", "reports", "sessions", "cooling"}) v[n] = QVariantMap(); v["coolingSaved"] = QVariantList(); v["coolingPre"] = QVariantMap();
    }
    void warm() { if (paused) { due = true; return; } if (h.h.live()) return QTimer::singleShot(5000, this, [this] { warm(); }); h.h.warm(h.h.every()); fill(); }      // the first visit to Sessions finds its list ready
    void fill() { if (h.h.smartBusy) return QTimer::singleShot(250, this, [this] { fill(); }); if (page == "sessions" || !told.isEmpty()) return; QString s = sign("sessions"); set("sessions", h.sessions()); sig["sessions"] = told = s; Q_EMIT sessionsChanged(); }
    void pause(bool on) { if (on == paused) return; paused = on; if (!on && due) { due = false; warm(); } if (on) timer.stop(); else if (!page.isEmpty()) { sig.remove(page); poll(); timer.start(); } }
    void bump(const QString& n) { if (n == "cooling") ++coolGen; sig.remove(n); poll(); }

    // ---- which page is open
    void setPage(const QString& n) override {
        static const QStringList all{"diag", "opt", "storage", "reports", "sessions", "cooling"}; page = all.contains(n) ? n : QString(); h.coolingOpen = page == "cooling"; if (page.isEmpty()) return timer.stop();
        if (n == "opt") { if (!h.opt.busy) h.opt.go([this] { h.opt.refresh(); }); double end = steady() + .08; while (h.opt.busy && !h.opt.refreshed && steady() < end) Sleep(2); } else if (n == "storage") ahead(n); else if (n == "reports" && !h.rep.has() && !h.rep.busy) h.rep.go([this] { h.rep.build(); });
        sig.remove(n); poll(true); if (!paused) timer.start();
    }
    void ahead(const QString& n) override { if (n == "storage" && !h.stor.scanned && !h.stor.busy && (page == "storage" || (!h.e.inGame() && !h.cool.running()))) h.stor.go("scan_caches", [this] { h.stor.scanCaches(); }); else if (n == "opt" && !h.opt.refreshed && !h.opt.busy) h.opt.go([this] { h.opt.refresh(); }); }
    QString sign(const QString& n) {            // changes when the page has something new to show
        auto s = [](auto... x) { QStringList l; ((l << QVariant(x).toString()), ...); return l.join('|'); }; if (n == "diag") return s((bool)h.scan.running, h.scan.progress, (int)h.scan.version); if (n == "opt") return s((bool)h.opt.busy, (int)h.opt.version, (int)h.opt.gen); if (n == "storage") return s((bool)h.stor.busy, h.stor.progress_(), (int)h.stor.version, (int)h.stor.gen);
        if (n == "reports") return s((bool)h.rep.busy, (int)h.rep.version, (int)h.rep.gen, (bool)h.scan.running, h.scan.progress, (int)h.scan.version, (int)h.slow.version); if (n == "cooling") { V x = h.e.snap(); return s((int)h.cool.gen, coolGen, !x["c_temp"].none(), !x["g_temp"].none()); }
        auto st = h.h.status(); QString t = st.first; if (!v["sessions"].toMap()["items"].toList().isEmpty()) t.remove(QRegularExpression("\\d")); return s((int)h.h.gen, t, st.second, h.e.fpsNotice(), gen, (int)h.h.smartGen, (int)h.watch.gen);      // (its clock ticks every second: with sessions in the list it must not build the list again)
    }
    V state(const QString& n) { if (n == "diag") return h.scan.page(); if (n == "opt") return h.opt.page(h.e.hasBattery()); if (n == "storage") return h.stor.page(h.e.volumes()).set("last", h.stor.last()); if (n == "reports") return h.reports(); if (n == "cooling") { V x = h.page.page(h.e.snap(), bool(b.S["cool_remind"])); x.del("saved"); return x; } return h.sessions(); }
    void set(const char* n, const V& x) { v[n] = x.qm(); }
    void poll(bool now = false) {
        QString n = page; if (n.isEmpty() || (paused && !now)) return; try {
            if (n == "cooling" && h.pre.version != preV) { preV = h.pre.version; QVariantMap p = h.pre.state().qm(); if (p != v["coolingPre"].toMap()) { v["coolingPre"] = p; Q_EMIT coolingPreChanged(); } }
            bool soon = (n == "opt" && h.opt.busy) || (n == "storage" && h.stor.job_() == "scan_caches"); int every = soon && !now ? 100 : soon && n == "storage" ? 200 : 600; if (timer.interval() != every) timer.setInterval(every);
            QString s = sign(n); if (sig.value(n) == s) return; sig[n] = s; V x = state(n); QByteArray k = n.toLatin1(); if (n == "sessions" && s == told && x.qm() == v[k].toMap()) return;
            if (n == "cooling") { int g = h.cool.gen; if (!h.cool.running() && (savedGen != g || savedMark != coolGen)) { savedGen = g; savedMark = coolGen; QVariantList l = h.page.saved().ql(); if (l != v["coolingSaved"].toList()) { v["coolingSaved"] = l; Q_EMIT coolingSavedChanged(); } } }
            set(k, x); if (n == "sessions") told = s; if (n == "diag") Q_EMIT diagChanged(); else if (n == "opt") Q_EMIT optChanged(); else if (n == "storage") Q_EMIT storageChanged(); else if (n == "sessions") Q_EMIT sessionsChanged(); else if (n == "cooling") Q_EMIT coolingChanged(); else { Q_EMIT reportsChanged(); set("diag", h.scan.page()); Q_EMIT diagChanged(); }
        } catch (std::exception& e) { Log::error("page " + n, e.what()); } catch (DbError& e) { Log::error("page " + n, e.text); }
    }
    template <class F> QVariantMap safely(const char* what, F f) { try { return f().qm(); } catch (std::exception& e) { Log::error(what, e.what()); } catch (DbError& e) { Log::error(what, e.text); } return {}; }

    // ---- cooling test
    void coolingStart(const QString& n, const QString& k, bool endless, const QVariantList& tags) override { V t = V::list(); for (auto& x : tags) t.push(x.toString()); h.coolingStart(n, k, endless, t); b.wake.set(); bump("cooling"); } void coolingStart(const QString& n, const QString& k, bool e) override { coolingStart(n, k, e, {}); } void coolingStart(const QString& n, const QString& k) override { coolingStart(n, k, false, {}); }
    void coolingStop() override { std::thread([this] { h.cool.stop("user"); }).detach(); bump("cooling"); } void coolingDeleteMany(const QVariantList& w) override { h.cool.remove(V::from(w)); bump("cooling"); }
    bool coolingUnseen() override { V r; { CoolingTest::Lock l(h.cool.cs); r = h.cool.result; } V was = shown; shown = r; return !r.none() && r != was; }
    QVariantMap coolingCompare(const QVariantList& w) override { return safely("cooling compare", [&] { std::vector<double> t; for (auto& x : w) t.push_back(x.toDouble()); return h.page.compare(t); }); } QVariantMap coolingOpen(double w) override { return safely("cooling open", [&] { return h.page.open(w); }); } QVariantMap coolingCard(double w, bool hide) override { return safely("cooling card", [&] { return h.coolingCard(w, hide); }); }
    void coolingTag(double w, const QString& t) override { h.cool.tag(w, t); bump("cooling"); } void coolingMark(double w, double at, const QString& n) override { h.cool.markAdd(w, at, n); bump("cooling"); } void coolingMarkName(double w, double at, const QString& n) override { h.cool.markEdit(w, at, n); bump("cooling"); } void coolingMarkRemove(double w, double at) override { h.cool.markEdit(w, at); bump("cooling"); }
    void coolingRemind(bool on) override { b.S.set("cool_remind", on); if (on) b.S.set("cool_reminded", (qint64)wall()); b.settingsTouched(); bump("cooling"); }      // (three months from now, not at once)

    // ---- PC check
    void pcCheck() override { h.check(); bump("reports"); } void repSave(const QString& k) override { h.rep.go([this, k] { h.rep.save(k); }); bump("reports"); } void repOpen() override { QDir().mkpath(Reports::folder()); QDesktopServices::openUrl(QUrl::fromLocalFile(Reports::folder())); } void repDismiss() override { h.rep.dismiss(); bump("reports"); } void diagOpen(const QString& t) override { Shell::target(t); }
    // ---- Optimizer (every action asks first in the page; here it just runs)
    template <class F> void opts(F f) { h.opt.go(f); bump("opt"); }
    void optRefresh() override { opts([this] { h.opt.refresh(); }); } void optStartup(const QString& k, bool on) override { opts([=, this] { h.opt.setStartup(k, on); }); } void optPower(const QString& g) override { opts([=, this] { h.opt.setPower(g); }); } void optPreset(const QString& n) override { opts([=, this] { h.opt.preset(n); }); } void optUndo(int id) override { opts([=, this] { h.opt.revert(id); }); } void optDismiss() override { h.opt.dismiss(); bump("opt"); }
    void optSettingTo(const QString& sid, bool on) override { bool good = GameSettings::item(sid).goodIsOff ? !on : on; opts([=, this] { h.opt.setSetting(sid, "", good); }); }
    // ---- Storage
    template <class F> void stor(const char* n, F f) { h.stor.go(n, f); bump("storage"); }
    void storScanCaches() override { stor("scan_caches", [this] { h.stor.scanCaches(); }); } void storScanFolders() override { stor("scan_folders", [this] { h.stor.scanFolders(); }); } void storScanLarge() override { stor("scan_large", [this] { h.stor.scanLarge(); }); } void storShow(const QString& p) override { h.stor.show(p); bump("storage"); } void storDismiss() override { h.stor.dismiss(); bump("storage"); }
    void storClean(const QVariantList& ids) override { QStringList l; for (auto& x : ids) l << x.toString(); stor("clean_many", [this, l] { h.stor.cleanMany(l); }); } void storRecycle(const QString& p) override { stor("recycle", [this, p] { h.stor.recycle(p); }); }

    // ---- Sessions
    void sessionWanted(int s) override { want = s; } void sessionOpened(int s, int newest) override { open = {s, newest}; }
    int sessionStart(const QVariantList& l) override { if (l.isEmpty()) return -1; auto has = [&](int x) { for (auto& i : l) if (i.toInt() == x) return true; return false; }; int w = want; want = -1; if (has(w)) return w; return has(open.first) && open.second == l[0].toInt() ? open.first : l[0].toInt(); }      // the one that was open, unless a newer one came since
    QVariantMap sessionReport(int s) override { return safely("session report", [&] { return h.h.report(s); }); } QVariantMap shareCard(int s, bool hide) override { return safely("share card", [&] { return h.h.share(s, hide); }); } int sessionSuggest(int s) override { auto r = safely("session suggest", [&] { return V::map({{"id", h.h.suggest(s)}}); }); return r.contains("id") && !r["id"].isNull() ? r["id"].toInt() : -1; }
    QVariantMap sessionCompare(int x, int y) override { auto r = safely("session compare", [&] { return h.h.compare(x, y); }); return r.isEmpty() ? QVariantMap{{"ok", false}, {"note", ""}, {"rows", QVariantList()}, {"changed", QVariantList()}} : r; }
    QVariantMap sessionCompareMany(int x, const QVariantList& l) override { auto r = safely("session compare many", [&] { std::vector<qint64> o; for (auto& i : l) o.push_back(i.toLongLong()); return h.h.compareMany(x, o); }); return r.isEmpty() ? QVariantMap{{"ok", false}, {"note", ""}, {"rows", QVariantList()}, {"cols", QVariantList()}} : r; }
    void sessionNote(int s, const QString& t) override { safely("session note", [&] { h.h.annotate(s, t); return V(); }); ++gen; bump("sessions"); } void sessionsDelete(const QVariantList& l) override { safely("sessions delete", [&] { std::vector<qint64> o; for (auto& i : l) o.push_back(i.toLongLong()); h.h.remove(o); return V(); }); ++gen; bump("sessions"); }
    void programRename(const QString& exe, const QString& n) override { b.nameProgram(exe, n); b.settingsTouched(); ++gen; bump("sessions"); } QString sessionAiExport(int s) override { try { return h.h.aiExport(s, b.S.fa()); } catch (std::exception& e) { Log::error("ai export", e.what()); } catch (DbError& e) { Log::error("ai export", e.text); } return {}; } void showFile(const QString& p) override { Shell::show(p); }
    QString sessionImagePath(const QString& g) override { QString home = QDir::toNativeSeparators(QDir::homePath()), d = home + "\\Pictures\\Lmonitor"; if (!QDir().mkpath(d)) d = home + "\\Desktop"; QString n = QString(g.isEmpty() ? QString("session") : g).replace(QRegularExpression("[\\\\/:*?\"<>|]+"), "_"); n = py::cut(n, 60).trimmed(); return d + "\\" + (n.isEmpty() ? "session" : n) + stamp(wall(), " %Y-%m-%d %H-%M-%S.png"); }
    QString shareImagePath(const QString& g, const QString& k) override { QString p = sessionImagePath(g); return p.left(p.size() - 4) + " " + (k.isEmpty() ? "card" : k) + ".png"; } bool copyImage(const QString& p) override { QImage i(p); if (i.isNull()) return false; QGuiApplication::clipboard()->setImage(i); return true; }
    void watchLook() override { if (h.watch.looking) return; h.watch.looking = true; std::thread([this] { h.watch.look(); }).detach(); } bool watchStart(int pid) override { bool ok = h.watch.start(pid); bump("sessions"); return ok; } void watchStop() override { h.watch.stop(); bump("sessions"); }
    void lastGame() { V l = h.h.live(); for (auto& x : h.h.list()) if (!x.sum["live"]) { want = (int)x.id; Q_EMIT sessionAsked(); break; } Q_EMIT b.pageRequested("Sessions"); }      // the newest finished game, not the one that is played now

private:
    QTimer timer; QString page, told; QHash<QString, QString> sig; bool due = false; int gen = 0, coolGen = 0, want = -1, preV = -1, savedGen = -1, savedMark = -1; std::pair<int, int> open{-1, -1}; V shown;
};
