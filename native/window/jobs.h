// Lmonitor.exe without a window: the start (lmonitor/launcher.py), the rare jobs of LmonitorCore (lmonitor/jobs.py), the map for the phone (lmonitor/qt/phonemap.py).
#pragma once
#include <winsock2.h>
#include <QGuiApplication>
#include <QQmlComponent>
#include <QQmlContext>
#include <QQmlEngine>
#include "contract.h"
#include "hub.h"
#include "updater.h"

// The program without a switch, or with --startup: hands over to LmonitorCore.exe and is gone. It asks Windows for administrator rights once (its manifest), the core and the window get them from here
struct Launcher {
    static int crashes(const QByteArray& text, const QString& version, double now) { int n = 0; auto l = QString::fromLatin1(text).split('\n', Qt::SkipEmptyParts); for (int i = std::max<int>(0, l.size() - 20); i < l.size(); ++i) { bool ok; QString s = l[i].trimmed(); qint64 t = s.section(' ', 0, 0).toLongLong(&ok); if (ok && now - t >= 0 && now - t < 86400 && s.section(' ', 1).trimmed() == version) ++n; } return n; }
    static bool keep(const QString& folder) {   // a copy of everything the person has, before 1.45 touches it for the first time. Made once
        QString to = folder + "/before_1.45"; if (QFileInfo::exists(to) || !QFileInfo::exists(folder + "/settings.json")) return false; QDir().mkpath(to + ".tmp"); for (const char* n : {"settings.json", "sessions.db", "cooling_tests.json", "scans.json", "netmeter.db", "cooling.json", "parts_history.json", "baseline.json"}) if (QFile::exists(folder + "/" + n)) QFile::copy(folder + "/" + n, to + ".tmp/" + n); return QDir().rename(to + ".tmp", to);
    }
    static bool prepare(const QString& folder) {       // once for each version: settings.json as this version writes it (the core reads the file as it is, it knows no older ones)
        QString mark = folder + "/core_settings.txt"; if (QString::fromLatin1(readFile(mark)).trimmed() == APP_VERSION && QFile::exists(folder + "/settings.json")) return false; keep(folder); Settings s; s.load(); s.save(); writeFile(mark, APP_VERSION); return true;
    }
    static void waitFree() {                    // --again: the Lmonitor that asked for this start still ends. A core that hangs is ended after a while
        double t = steady(); bool killed = false; while (steady() - t < 20) { if (!Core::alive()) return; if (!killed && steady() - t >= 12) { killed = true; run(sys32("taskkill.exe"), {"/F", "/IM", "LmonitorCore.exe"}, 10000); } Sleep(200); }
    }
    static bool handOver(const QStringList& a) {       // -> the core runs (or ran already and opens the window)
        if (a.contains("--window") || a.contains("--one") || a.contains("--no-admin") || !Updater::installed()) return false; QString exe = QDir::toNativeSeparators(QCoreApplication::applicationDirPath() + "/LmonitorCore.exe"); if (!QFile::exists(exe)) return false; if (a.contains("--again")) waitFree();
        if (crashes(readFile(Paths::in("core_crashes.txt")), APP_VERSION, wall()) >= 2) { Log::note("core", "it crashed twice today - only the window opens"); return false; } prepare(Paths::dir()); std::wstring cmd = L"\"" + exe.toStdWString() + L"\"" + (a.contains("--startup") ? L" --startup" : L""); STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi;
        if (!CreateProcessW(W(exe), cmd.data(), 0, 0, FALSE, CREATE_NO_WINDOW, 0, W(QFileInfo(exe).path()), &si, &pi)) { Log::error("core start", QString("Windows error %1").arg(GetLastError())); return false; } CloseHandle(pi.hThread); DWORD code = 0; bool runs = WaitForSingleObject(pi.hProcess, 1500) == WAIT_TIMEOUT; if (!runs) GetExitCodeProcess(pi.hProcess, &code); CloseHandle(pi.hProcess); if (runs || !code) return true; Log::note("core", QString("it did not start (%1) - only the window opens").arg(code)); return false;
    }
};

// MSI Afterburner / RivaTuner puts its picture into every program that draws, Lmonitor's too. Its own "do not hook this program" profile keeps it out; nothing else there is changed
struct RivaTuner {
    static QString folder() { for (const char* k : {"SOFTWARE\\WOW6432Node\\Unwinder\\RTSS", "SOFTWARE\\Unwinder\\RTSS"}) { QString d = Reg::get(HKEY_LOCAL_MACHINE, k, "InstallDir").s(); if (!d.isEmpty() && QFileInfo(d).isDir()) return d; } return {}; }
    static QString text(QString t) { static const QRegularExpression any("EnableHooking\\s*=\\s*\\d"); const QString p = "[Hooking]\nEnableHooking\t\t= 0\n"; if (t.isEmpty()) return p; if (t.contains(any)) return t.replace(any, "EnableHooking\t\t= 0"); int i = t.indexOf("[Hooking]"); if (i >= 0) return t.insert(i + 9, "\nEnableHooking\t\t= 0"); while (!t.isEmpty() && t.back().isSpace()) t.chop(1); return t + "\n" + p; }
    static void exclude(const QString& exe) { static const QRegularExpression off("EnableHooking\\s*=\\s*0"); QString d = folder(); if (d.isEmpty()) return; QString p = d + "/Profiles/" + exe + ".cfg", t = QString::fromUtf8(readFile(p)).replace("\r\n", "\n"); if (t.contains(off)) return; QDir().mkpath(d + "/Profiles"); QFile f(p); if (f.open(QIODevice::WriteOnly)) f.write(text(t).replace("\n", "\r\n").toUtf8()); else Log::error("rivatuner profile", f.errorString()); }
};

// The rare jobs: a few seconds, then it is gone. What the person should hear goes into core_news.json; the core says it
struct Jobs {
    static void keep(const V& v) { Settings s; s.load(); bool other = false; for (auto& p : v.pairs()) if (s.data[p.first] != p.second) { other = true; s.data.set(p.first, p.second); } if (other) s.save(); }      // read, changed, saved at once (a window that opened meanwhile has its own copy)
    static V data() { Settings s; s.load(); return s.data; }
    static QString update() {                   // the new version ("" = none). A mandatory one is remembered by its signed manifest: the core sees it and opens the window, which checks the signature again
        V i = Updater::latest(APP_VERSION), old = data()["mandatory_manifest"]; if (i && old && !i["mandatory"] && !i["manifest"]) { V m = Updater::verified(old); if (m && Updater::required(m, APP_VERSION)) return m["version"].s(); } keep(V::map({{"mandatory_manifest", i && i["mandatory"] && i["manifest"] ? i["manifest"] : V()}})); return i["version"].s();
    }
    static V tests() { CpuWork c; GpuWork g; CoolingTest t(c, g, Paths::in("cooling_tests.json")); return t.all(); }
    static bool cooling() { V s = data(); if (!s["cool_remind"]) return false; double last = s["cool_reminded"].num(0), now = wall(); V all = tests(); for (auto& x : all.items()) last = std::max(last, x["when"].num(0)); if (now - last < CoolingSmart::REMIND) return false; keep(V::map({{"cool_reminded", (qint64)now}})); return true; }
    static bool scan() { static Scanner r; V at = r.at(); if (!at.none() && wall() - at.num() < 86400 && data()["scan_ver"].is(APP_VERSION)) return false; keep(V::map({{"scan_ver", APP_VERSION}})); r.start(); double t = steady(); while (r.running && steady() - t < 300) Sleep(500); return true; }

    // the last finished game for the phone: its numbers, the player's marks and why it was like this
    static V lastSession(History& h, const V& data) {
        h.adopt(); History::Rows rows; for (auto& x : h.list()) if (!x.sum["live"] && x.sum["avg_fps"]) rows.push_back(x); QMap<QString, xs::C> fps; for (auto& x : rows) if (!x.sum["benchmark"]) fps[x.game.toLower()].push_back(x.sum["avg_fps"].num()); V usual = V::map(), names = V::map(); names.update(data["game_titles"]).update(data["game_names"]);
        for (auto i = fps.begin(); i != fps.end(); ++i) if (i->size() >= 3) { xs::C v(i->begin(), i->begin() + std::min<size_t>(5, i->size())); std::sort(v.begin(), v.end()); usual.set(i.key(), R(v[v.size() / 2])); } V o = V::map({{"usuals", usual}, {"names", names}}); if (rows.empty()) return o; auto r = [](const V& v) { return v.none() ? V() : R(v.num()); };
        V recent = V::list(); for (size_t i = 0; i < rows.size() && i < 6; ++i) { auto& y = rows[i]; V p = SessionReport::played(y.sum); recent.push(V::map({{"game", y.game}, {"end", y.sum["start"].num() + y.sum["duration"].num()}, {"secs", R(y.sum["duration"].num())}, {"avg", r(p["avg_fps"])}, {"low", r(p["low1"])}})); } o.set("recent", recent);
        auto& x = rows[0]; V sm = SessionReport::played(x.sum), c = h.samples(x.id), past = V::list(), kin = V::list(); for (size_t i = rows.size(); i-- > 1;) if (rows[i].game == x.game) { V y = SessionReport::played(rows[i].sum); past.push(y); if (SessionReport::kin(sm, y)) kin.push(y); } V v = SessionReport::versus(sm, kin, past)["fps"];
        // a new record: the best 1% Low of this game, against at least three earlier sessions of five minutes; a whole FPS better, so that a game that is locked to 60 does not "win" every day
        xs::C lows; for (auto& y : past.items()) if (y["low1"] && y["duration"].num(0) >= 300 && !y["benchmark"]) lows.push_back(y["low1"].num()); V best; if (lows.size() >= 3) best = R(*std::max_element(lows.begin(), lows.end())); bool record = !best.none() && !sm["benchmark"] && sm["duration"].num(0) >= 300 && py::round(sm["low1"].num(0)) > best.num();
        const V t = c["t"], smart = sm["smart"]; int n = t.size(); double t0 = n ? t[0].num(0) : 0; xs::C joints; if (n) for (auto& g : sm["gaps"].items()) joints.push_back(t0 + g["at"].num()); V marks = V::list(); for (auto& m : sm["marks"].items()) if (marks.size() < 6) marks.push(m); V seen = Smart::moments(c, marks, sm["hz"], joints), why = V::list(); bool drop = false;
        for (auto& m : seen.items()) { why.push(V::map({{"en", m["text"][0]}, {"fa", m["text"][1]}, {"at", m["at"]}})); drop = drop || !m["kind"].is("none"); }
        if (V w = smart["verdict"]) { QString en = w[0].s(), fa = w[1].s(); if (drop) { en.replace("The game was smooth the whole time", "Apart from that, the game was smooth"); fa.replace(QStringLiteral("بازی کل مدت روان بود"), QStringLiteral("جز این، بازی روان بود")); } why.push(V::map({{"en", en}, {"fa", fa}})); V tips = Smart::tips(smart); if (tips) why.push(V::map({{"en", tips[0][0]}, {"fa", tips[0][1]}})); }      // (not "smooth the whole time" right under a drop the player marked)
        V chart = V::list(), top; const V f = c["fps"]; int step = std::max(1, (n + 199) / 200); for (int i = 0; i < n; i += step) { double low = NAN; for (int j = i; j < i + step && j < f.size(); ++j) if (f[j]) low = std::isnan(low) ? f[j].num() : std::min(low, f[j].num()); chart.push(V::list({R((t[i] ? t[i].num() : t0) - t0), std::isnan(low) ? V() : V(py::round(low, 1))})); }
        QString kind = "cpu"; for (auto [k, q] : {std::pair("c_temp", "cpu"), std::pair("g_temp", "gpu")}) { V m = sm[k][1]; if (!m.none() && (top.none() || m.num() >= top.num())) { top = m; kind = q; } }
        return o.update(V::map({{"game", x.game}, {"end", sm["start"].num() + sm["duration"].num()}, {"secs", R(sm["duration"].num())}, {"avg", r(sm["avg_fps"])}, {"low", r(sm["low1"])}, {"top", r(top)}, {"topKind", kind}, {"vs", v ? R(100 * v["diff"].num() / v["usual"].num()) : V()}, {"usual", v ? v["usual"] : V()}, {"marks", sm["marks"] ? sm["marks"] : V::list()}, {"why", why}, {"chart", chart}, {"best", best}, {"record", record}}));
    }

    // Home's map for the phone: the same QML as in the window, once in dark and once in light, written down as shapes. It shows no window
    static bool colour(const V& v) { static const QRegularExpression c("^#[0-9a-f]{6}([0-9a-f]{2})?$"); return v.isStr() && c.match(v.s()).hasMatch(); }
    static V merge(const V& a, const V& b) {    // both looks in one: the same shapes, two colours
        if (a.isMap()) {
            bool same = a.size() == b.size(); for (auto& p : a.pairs()) same = same && b.has(p.first); V o = V::map(); if (same) { for (auto& p : a.pairs()) { const V& y = b[p.first]; o.set(p.first, ((p.first == "t" && a["k"].is("t")) || p.first == "note") && p.second != y ? V::map({{"en", p.second}, {"fa", y}}) : merge(p.second, y)); } return o; }
            V both = a; for (auto& p : b.pairs()) if (!both.has(p.first)) both.set(p.first, p.second); for (auto& p : both.pairs()) { const QString& k = p.first; o.set(k, a.has(k) && b.has(k) ? merge(a[k], b[k]) : colour(p.second) ? V((a.has(k) ? a[k].s() : QString("#00000000")) + "|" + (b.has(k) ? b[k].s() : QString("#00000000"))) : p.second); } return o;      // a shape that only one look fills
        }
        if (a.isList()) { if (a.size() != b.size()) throw std::runtime_error("the two looks differ"); V o = V::list(); for (int i = 0; i < a.size(); ++i) o.push(merge(a[i], b[i])); return o; } if (colour(a) && a != b) return a.s() + "|" + b.s(); if (a.isStr() && a.s().startsWith("#010203")) return "@" + a.s().mid(7); return a;
    }
    static V facts(const V& hw) {               // no serial numbers, no more than the map itself shows
        V o = V::map(); auto part = [&](const char* k, std::initializer_list<const char*> names) { if (!hw[k]) return; V x = V::map(); for (auto n : names) x.set(n, hw[k][n]); o.set(k, x); }; part("cpu", {"name", "model", "brand"}); part("gpu", {"name", "vendor", "discrete"}); part("battery", {"health"});
        V s = V::list(), d = V::list(); for (auto& x : hw["ram"]["sticks"].items()) s.push(x["gb"]); for (auto& x : hw["drives"].items()) if (!x["kind"].is("usb")) d.push(V::map({{"id", x["id"]}, {"kind", x["kind"]}, {"size_gb", x["size_gb"]}, {"letters", x["letters"]}, {"media", x["media"]}})); const V& p = hw["psu"];
        return o.update(V::map({{"ram", V::map({{"total", hw["ram"]["total_gb"]}, {"sticks", s}, {"slots", hw["ram"]["slots"]}})}, {"drives", d}, {"board", hw["system"]["board"]}, {"psu", p["model"] ? p["model"] : p["name"]}, {"kind", hw["kind"]}}));
    }
    static V sample(const V& hw, const V& fans) {      // readings that make every part of the map appear
        V f = V::list(), ch = V::list(); for (int i = 0; i < std::max(2, hw["chassis"]["laptop"]["fans"].size()); ++i) f.push(3000); for (auto& x : fans.items()) ch.push(V::map({{"name", x[0]}, {"rpm", 3000}, {"confirmed", true}})); V hot = V::map({{"temp", 60}, {"use", 20}});
        return V::map({{"fans", f}, {"fan_full", 6000}, {"fan_channels", ch}, {"battery", V::map({{"pct", 100}, {"plugged", true}})}, {"cpu", hot}, {"gpu", hot}, {"drives", V::map()}, {"ram", V::map({{"used", 8}, {"total", 16}})}});
    }
    static V draw(const V& hw, const V& live, const QString& qml) {
        static int n = 1; static char name[] = "Lmonitor"; static char* args[] = {name, 0}; std::unique_ptr<QGuiApplication> app(qApp ? 0 : new QGuiApplication(n, args)); QQmlEngine eng; BackendBase nobody; eng.addImportPath(qml); eng.rootContext()->setContextProperty("backend", &nobody); std::vector<std::unique_ptr<QQmlComponent>> kept;
        auto make = [&](const QString& path, const QVariantMap& p) { kept.push_back(std::make_unique<QQmlComponent>(&eng, QUrl::fromLocalFile(qml + "/" + path))); QObject* o = kept.back()->createWithInitialProperties(p); if (!o) throw std::runtime_error(kept.back()->errorString().toStdString()); return o; }; std::unique_ptr<QObject> reader(make("phone/MapOut.qml", {})); V looks[2]; int i = 0;
        for (auto [mode, lang] : {std::pair("dark", "en"), std::pair("light", "fa")}) {
            QVariant r; V t = V::map(); for (auto& p : Theme::colors(mode, "blue", false).pairs()) if (!p.first.startsWith("accent")) t.set(p.first, p.second); QMetaObject::invokeMethod(reader.get(), "words", Q_RETURN_ARG(QVariant, r), Q_ARG(QVariant, lang)); QMetaObject::invokeMethod(reader.get(), "theme", Q_RETURN_ARG(QVariant, r), Q_ARG(QVariant, t.q()), Q_ARG(QVariant, "#010203"));
            std::unique_ptr<QObject> scene(make(hw["kind"].is("desktop") ? "yourpc/DesktopScene.qml" : "yourpc/LaptopScene.qml", {{"hw", hw.q()}, {"live", live.q()}})); for (int k = 0; k < 5; ++k) QCoreApplication::processEvents(); QMetaObject::invokeMethod(reader.get(), "read", Q_RETURN_ARG(QVariant, r), Q_ARG(QVariant, QVariant::fromValue(scene.get()))); looks[i++] = V::parse(r.toString().toUtf8());
        }
        V o = merge(looks[0], looks[1]); auto clean = [](V& x) { V l = V::list(); for (auto& s : x["n"].items()) if (!s["k"].in({"p", "r"}) || s.has("f") || s.has("g") || s.has("s")) l.push(s); x.set("n", l); }; clean(o); V fans = V::list(); for (V f : o["fans"].items()) { clean(f); fans.push(f); } return o.set("fans", fans).set("hw", facts(hw));
    }
    static V map(const QString& qml) {
        V hw = V::parse(readFile(Paths::in("hardware_layout.json")))["layout"], o; bool laptop = hw["kind"].is("laptop"); if (!laptop && !hw["kind"].is("desktop")) o = V::map({{"unknown", true}}); else { V fans = V::parse(readFile(Paths::in("phone_now.json")))["fans"], all = tests(); if (!fans.isList()) fans = V::list(); double m = 0; for (auto& x : all.items()) m = std::max(m, x["fan_max"].num(0)); o = draw(hw, sample(hw, fans), qml); o.set("seen", laptop ? 99 : fans.size()).set("fan_full", V((qint64)Grades::fanScale({m}, laptop))); }
        return o.set("app", APP_VERSION);
    }

    static int go(const QStringList& a, const QString& qml) {
        int at = a.indexOf("--job"); QString what = a.value(at + 1); auto text = [](const V& v) { return v.json(false, true); }; auto one = [](const QString& n, auto f) { try { f(); return true; } catch (Updater::Error& e) { Log::note("job " + n, e.text.left(120)); } catch (DbError& e) { Log::error("job " + n, e.text); } catch (std::exception& e) { Log::error("job " + n, e.what()); } return false; };
        if (what == "phone-map") return !one(what, [&] { writeFile(Paths::in("phone_map.json"), text(map(qml))); }); if (what == "phone-last") return !one(what, [&] { static History h; writeFile(Paths::in("phone_last.json"), text(lastSession(h, data()))); });
        V news = V::map(); one("update", [&] { QString v = update(); if (!v.isEmpty()) news.set("update", v); }); one("cool", [&] { if (cooling()) news.set("cool", true); }); if (news) writeFile(Paths::in("core_news.json"), news.json()); one("scan", [] { scan(); }); return 0;      // (said at once, the check of the PC takes a while longer)
    }
};
