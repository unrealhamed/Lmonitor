// The network: the speed now, and how much each program used (Windows' own records, with the core's count for the hours after them).
// lmonitor/engine/network.py and net_usage_view of backend.py in C++; the core (native/core) counts the traffic, here it is only read.
#pragma once
#include <winsock2.h>
#include <ws2ipdef.h>
#include <iphlpapi.h>
#include <netioapi.h>
#include <QTemporaryDir>
#include "text.h"

struct NetSpeed {                               // every adapter's speed; read() once a second, on a thread of its own
    struct A { quint64 in, out; bool up, hard; int speed; QString kind; }; std::mutex cs; QMap<QString, A> was; bool any = false; double t = 0; QMap<QString, std::pair<double, double>> speeds;
    static bool real(const QString& n) { QString l = n.toLower(); return !((l.startsWith("lo") && l.size() <= 3) || l.contains("loopback")); }
    static QMap<QString, A> table() {
        QMap<QString, A> r; MIB_IF_TABLE2* m = 0; if (GetIfTable2(&m)) return r; for (ULONG i = 0; i < m->NumEntries; ++i) { auto& x = m->Table[i]; QString n = QString::fromWCharArray(x.Alias); if (n.isEmpty()) continue; A a{x.InOctets, x.OutOctets, x.OperStatus == IfOperStatusUp, x.InterfaceAndOperStatusFlags.HardwareInterface != 0, int(std::max(x.ReceiveLinkSpeed, x.TransmitLinkSpeed) / 1000000), x.Type == 71 ? "Wi-Fi" : x.Type == 6 ? "Ethernet" : x.Type == 243 || x.Type == 244 ? "Mobile" : ""};
            auto o = r.find(n); if (o == r.end() || (a.hard && !o->hard) || a.in > o->in) r[n] = a; } FreeMibTable(m); return r;
    }
    void step(double now, const QMap<QString, A>& k) { std::lock_guard g(cs); if (k.isEmpty()) { speeds.clear(); any = false; return; } if (any && now - t < .2) return; if (any) { speeds.clear(); double dt = now - t; for (auto i = k.begin(); i != k.end(); ++i) { auto o = was.find(i.key()); if (o != was.end() && real(i.key())) speeds[i.key()] = {i->in > o->in ? (i->in - o->in) / dt : 0, i->out > o->out ? (i->out - o->out) / dt : 0}; } } was = k; any = true; t = now; }
    void read() { step(steady(), table()); }
    void clear() { std::lock_guard g(cs); speeds.clear(); }      // (the reading stopped: its last speeds are old)
    V total() { std::lock_guard g(cs); if (speeds.isEmpty()) return V::list({V(), V()}); double s[2][2] = {}; bool some = false; for (auto i = speeds.begin(); i != speeds.end(); ++i) { auto a = was.find(i.key()); if (a == was.end() || !a->up) continue; some = some || a->hard; s[a->hard][0] += i->first; s[a->hard][1] += i->second; } return V::list({s[some][0], s[some][1]}); }
    V sinceBoot() { std::lock_guard g(cs); if (!any) return V::list({V(), V()}); qint64 a = 0, b = 0; for (auto i = was.begin(); i != was.end(); ++i) if (real(i.key()) && i->up && i->hard) { a += (qint64)i->in; b += (qint64)i->out; } return V::list({a, b}); }
    V interfaces() { std::lock_guard g(cs); V r = V::list(); for (auto i = was.begin(); any && i != was.end(); ++i) if (real(i.key()) && i->up) { auto s = speeds.find(i.key()); r.push(V::list({i.key(), i->speed, s == speeds.end() ? V() : V(s->first), s == speeds.end() ? V() : V(s->second), i->hard, i->kind})); } return r; }      // [name, link Mbit/s, down, up, is hardware, kind]
    V mainAdapter() { V best; double top = -1; for (auto& x : interfaces().items()) { double v = x[2].num(0) + x[3].num(0); if (x[4] && v > top) { top = v; best = V::list({x[0], x[1], x[5]}); } } return best; }
};

struct NetUsage {
    struct Row { double hour; QString app; qint64 down, up; }; struct Raw { double t; int app; quint64 luid; qint64 up, down; }; std::mutex cs; std::vector<Row> rows; double loaded = 0, tried = 0, newest = 0; QString error; std::atomic<bool> busy{false}; std::atomic<int> version{0}; V kept; std::function<bool()> admin = isAdmin; QString meter = Paths::in("netmeter.db");
    QString todayFile() const { return meter.left(meter.size() - 3) + "_today.json"; }
    static QString appName(const QString& raw, int kind) {
        QString t = raw; while (t.endsWith(QChar(0))) t.chop(1); t = t.trimmed(); if (t.isEmpty()) return "System (Windows)"; if (t.startsWith("!!")) t = t.mid(2).section('!', 0, 0); if (t.contains('\\')) return t.section('\\', -1);
        auto m = rx("^([\\w.\\-]+?)_[\\d.]+_\\w*__\\w+$", false).match(t); if (m.hasMatch()) { QString n = m.captured(1); static const QHash<QString, QString> k{{"Microsoft.WindowsStore", "Microsoft Store"}, {"Microsoft.GamingApp", "Xbox"}, {"Microsoft.XboxGamingOverlay", "Xbox Game Bar"}}; return k.contains(n) ? k[n] : n.startsWith("Microsoft.") ? n.section('.', -1) : n; }
        static const QHash<QString, QString> sv{{"DoSvc", "Windows Update (Delivery Optimization)"}, {"wuauserv", "Windows Update"}, {"BITS", "Background downloads (BITS)"}, {"UsoSvc", "Windows Update (Orchestrator)"}, {"CryptSvc", "Certificates (CryptSvc)"}, {"Dnscache", "DNS (Windows)"}}; return sv.contains(t) ? sv[t] : kind == 0 ? t : t + " (service)";
    }
    static double fromOle(double d) { return (d - 25569.0) * 86400.0; }
    static std::vector<Row> parse(const std::vector<Raw>& net, const QHash<int, QString>& names, double& last) {
        std::vector<Row> out; QHash<QPair<double, QString>, int> at; last = 0; for (auto& r : net) { int k = int(r.luid >> 48); if (k == 24 || k == 53 || k == 131 || (r.down <= 0 && r.up <= 0)) continue; last = std::max(last, r.t); double h = hourStart(r.t - 1800); QString a = names.value(r.app, "?"); auto key = qMakePair(h, a); auto i = at.find(key); if (i == at.end()) { at[key] = (int)out.size(); out.push_back({h, a, r.down, r.up}); } else { out[*i].down += r.down; out[*i].up += r.up; } } return out;
    }
    // ---- Windows' database engine (esent.dll), read-only
    struct Ese {
        typedef long (*F)(...); HMODULE m = LoadLibraryExW(L"esent.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32); quint64 inst = 0, ses = 0; unsigned db = 0; bool open = false; QString path; F f(const char* n) { return (F)(void*)GetProcAddress(m, n); }
        struct Error { QString text; long code; }; void ck(long rc, const char* what) { if (rc < 0) throw Error{QString("%1 failed (%2)").arg(what).arg(rc), rc}; }
        Ese(const QString& file, QString dir) : path(QDir::toNativeSeparators(file)) {
            static std::atomic<int> n{0}; dir = QDir::toNativeSeparators(dir) + "\\"; unsigned page = 4096; { QFile g(file); if (g.open(QIODevice::ReadOnly) && g.seek(236)) { QByteArray b = g.read(4); unsigned v = 0; if (b.size() == 4) memcpy(&v, b.constData(), 4); for (unsigned x : {2048u, 4096u, 8192u, 16384u, 32768u}) if (v == x) page = v; } }
            ck(f("JetCreateInstanceW")(&inst, W(QString("lmonitor-w%1").arg(++n))), "instance"); auto sp = [&](quint64 id, quint64 num, const wchar_t* text) { ck(f("JetSetSystemParameterW")(&inst, (quint64)0, id, num, text), "parameter"); }; for (int i : {0, 1, 2}) sp((quint64)i, 0, W(dir)); sp(34, 0, L"Off"); sp(64, page, 0); ck(f("JetInit")(&inst), "init"); open = true;
            try { void* z = 0; ck(f("JetBeginSessionW")(inst, &ses, z, z), "session"); ck(f("JetAttachDatabaseW")(ses, W(path), (quint64)1), "attach"); ck(f("JetOpenDatabaseW")(ses, W(path), z, &db, (quint64)1), "open"); } catch (...) { f("JetTerm")(inst); open = false; throw; }
        }
        ~Ese() { if (!open) return; f("JetCloseDatabase")(ses, (quint64)db, (quint64)0); f("JetDetachDatabaseW")(ses, W(path)); f("JetEndSession")(ses, (quint64)0); f("JetTerm")(inst); }
        template <class G> void rows(const wchar_t* table, std::initializer_list<const wchar_t*> cols, G each) {
            quint64 t = 0; void* z = 0; ck(f("JetOpenTableW")(ses, (quint64)db, table, z, (quint64)0, (quint64)4, &t), "table"); struct C { unsigned size, id, type; unsigned short a, b, c, d; unsigned max, bits; }; std::vector<quint64> ids; for (auto c : cols) { C d = {}; d.size = sizeof d; ck(f("JetGetTableColumnInfoW")(ses, t, c, &d, (quint64)sizeof d, (quint64)0), "column"); ids.push_back(d.id); }
            std::vector<QByteArray> v(ids.size()); QByteArray buf(65536, 0); long rc = f("JetMove")(ses, t, (qint64)-2147483648LL, (quint64)0); while (rc >= 0) { for (size_t i = 0; i < ids.size(); ++i) { unsigned got = 0; long r = f("JetRetrieveColumn")(ses, t, ids[i], buf.data(), (quint64)buf.size(), &got, (quint64)0, z); v[i] = r >= 0 && r != 1004 ? buf.left(std::min<int>((int)got, (int)buf.size())) : QByteArray(); } each(v); rc = f("JetMove")(ses, t, (qint64)1, (quint64)0); } f("JetCloseTable")(ses, t);
        }
    };
    static QString source() { return qEnvironmentVariable("SystemRoot", "C:\\Windows") + "\\System32\\sru\\SRUDB.dat"; }
    static void copy(const QString& dir) { QString to = QDir::toNativeSeparators(dir + "/SRUDB.dat"); Run r = run(sys32("esentutl.exe"), {"/y", source(), "/vss", "/d", to}, 90000); if (r.late) throw Ese::Error{"Windows did not answer in time", 0}; if (r.code || !QFile::exists(to)) { QStringList l = QString::fromLocal8Bit(r.out + r.err).trimmed().split(QRegularExpression("[\\r\\n]+"), Qt::SkipEmptyParts); throw Ese::Error{"Windows did not copy its usage database (" + (l.isEmpty() ? QString::number(r.code) : l.last()) + ")", 0}; } }
    // Windows was writing while it was copied: its logs are replayed into the copy
    static void recover(const QString& dir) { QDir d(QFileInfo(source()).path()); QString n = QDir::toNativeSeparators(dir); for (auto& f : d.entryList({"SRU*.log", "SRU*.jrs", "SRU.chk"}, QDir::Files)) run(sys32("esentutl.exe"), {"/y", QDir::toNativeSeparators(d.filePath(f)), "/vss", "/d", n + "\\" + f}, 90000); run(sys32("esentutl.exe"), {"/r", "SRU", "/l" + n, "/s" + n, "/d" + n, "/i", "/o"}, 120000, dir); }
    static void readCopy(const QString& dir, std::vector<Raw>& net, QHash<int, QString>& names) {
        net.clear(); names.clear(); Ese e(dir + "/SRUDB.dat", dir); auto get = [](const QByteArray& b, auto& v) { if (b.size() < (int)sizeof v) return false; memcpy(&v, b.constData(), sizeof v); return true; };
        e.rows(L"{973F5D5C-1D90-4944-BE8E-24B94231A174}", {L"TimeStamp", L"AppId", L"InterfaceLuid", L"BytesSent", L"BytesRecvd"}, [&](auto& c) { Raw r = {}; double d; if (!get(c[0], d) || !get(c[1], r.app)) return; r.t = fromOle(d); get(c[2], r.luid); get(c[3], r.up); get(c[4], r.down); net.push_back(r); });
        e.rows(L"SruDbIdMapTable", {L"IdType", L"IdIndex", L"IdBlob"}, [&](auto& c) { int i, k = c[0].isEmpty() ? -1 : (unsigned char)c[0][0]; if (k >= 0 && k <= 2 && get(c[1], i)) names[i] = appName(QString::fromUtf16((const char16_t*)c[2].constData(), c[2].size() / 2), k); });
    }
    static void cleanLeft() { QDir t = QDir::temp(); for (auto& f : t.entryInfoList({"lmonitor_usage_*"}, QDir::Dirs | QDir::NoSymLinks)) if (!f.isJunction() && f.lastModified().secsTo(QDateTime::currentDateTime()) > 600) QDir(f.filePath()).removeRecursively(); }
    void load() {
        cleanLeft(); QTemporaryDir dir(QDir::tempPath() + "/lmonitor_usage_XXXXXX"); std::vector<Raw> net; QHash<int, QString> names; copy(dir.path());
        try { readCopy(dir.path(), net, names); } catch (Ese::Error& e) { if (e.code != -550) throw; recover(dir.path()); try { readCopy(dir.path(), net, names); } catch (Ese::Error& e2) { if (e2.code != -550) throw; Sleep(3000); for (auto& f : QDir(dir.path()).entryList(QDir::Files)) QFile::remove(dir.filePath(f)); copy(dir.path()); recover(dir.path()); try { readCopy(dir.path(), net, names); } catch (Ese::Error& e3) { if (e3.code == -550) throw Ese::Error{"Windows was busy. Try again in a minute.", 0}; throw; } } }
        double last; auto r = parse(net, names, last); { std::lock_guard g(cs); rows = std::move(r); newest = last; loaded = wall(); error.clear(); } keepToday();
    }
    bool refresh(bool force = false) {
        if (busy || (!force && loaded && wall() - loaded < 900)) return false; if (!admin()) { error = "admin"; ++version; return false; } busy = true; tried = wall(); ++version;
        std::thread([this] { try { load(); } catch (Ese::Error& e) { Log::error("network usage", e.text); std::lock_guard g(cs); error = e.text.left(200); } busy = false; ++version; }).detach(); return true;
    }
    // ---- what the pages show
    void forget() { try { Db d; d.open(meter, {SLOTS}); d.exec("DELETE FROM slots"); } catch (DbError& e) { Log::error("network meter", e.text); } QFile::remove(todayFile()); std::lock_guard g(cs); kept = {}; }
    static constexpr const char* SLOTS = "CREATE TABLE IF NOT EXISTS slots (t INTEGER PRIMARY KEY, down INTEGER, up INTEGER)";
    void keepToday() { if (!newest) return; double d0 = dayStart(wall()); V r = V::list(); { std::lock_guard g(cs); for (auto& x : rows) if (x.hour >= d0) r.push(V::list({x.hour, x.app, x.down, x.up})); } writeFile(todayFile(), V::map({{"newest", newest}, {"rows", r}}).json()); }
    V keptToday(double now) { std::lock_guard g(cs); if (kept.none()) { V k = V::parse(readFile(todayFile())); kept = k["newest"].isNum() && k["rows"].isList() ? k : V::map({{"newest", 0.0}, {"rows", V::list()}}); } double d0 = dayStart(now); V r = V::list(); for (auto& x : kept["rows"].items()) if (x[0].num(0) >= d0) r.push(x); return r ? V::list({r, kept["newest"]}) : V(); }
    std::vector<Row> slotsSince(double since) { std::vector<Row> r; try { Db d; d.open(meter, {SLOTS}); d.each("SELECT t, down, up FROM slots WHERE t >= ? ORDER BY t", {(qint64)since}, [&](void* s) { r.push_back({Db::col(s, 0).num(), {}, Db::col(s, 1).whole(), Db::col(s, 2).whole()}); }); } catch (DbError& e) { Log::error("network meter read", e.text); } return r; }
    std::vector<Row> allRows(double now, double first) {
        std::vector<Row> r; double since; bool l; { std::lock_guard g(cs); r = rows; since = newest; l = loaded != 0; } V k = l || !r.empty() ? V() : keptToday(now); double d0 = dayStart(now); if (k) { r.clear(); for (auto& x : k[0].items()) r.push_back({x[0].num(), x[1].s(), x[2].whole(), x[3].whole()}); } QHash<qint64, double> hours;
        for (auto& s : slotsSince(std::max(since, first))) { if (k && d0 <= s.hour && s.hour < k[1].num()) continue; qint64 q = (qint64)std::floor(s.hour / 900); auto i = hours.find(q); if (i == hours.end()) i = hours.insert(q, hourStart(s.hour)); r.push_back({*i, "Counted by Lmonitor", s.down, s.up}); } return r;
    }
    bool partial() { return !loaded && error.isEmpty() && admin(); } bool pending(double now = wall()) { return partial() && keptToday(now).none(); }
    std::vector<Row> days(int n, double now = wall()) {
        std::vector<Row> o; double d = dayStart(now); for (int i = 0; i < n; ++i) { o.insert(o.begin(), {d, {}, 0, 0}); d = dayStart(d - 43200); } double end = dayStart(o.back().hour + 129600);
        for (auto& r : allRows(now, o[0].hour)) { int i = -1; while (i + 1 < n && o[i + 1].hour <= r.hour) ++i; if (i >= 0 && r.hour < end) { o[i].down += r.down; o[i].up += r.up; } } return o;
    }
    // from, to: only the programs of these hours
    std::vector<Row> day(double start, Row (&h)[24], int from = 0, int to = 24, double now = wall()) {
        for (auto& x : h) x = {0, {}, 0, 0}; double end = dayStart(start + 129600); std::vector<Row> p; QHash<QString, int> at; for (auto& r : allRows(now, start)) { if (!(start <= r.hour && r.hour < end)) continue; int q = local(r.hour).tm_hour; h[q].down += r.down; h[q].up += r.up; if (q < from || q >= to) continue; auto i = at.find(r.app); if (i == at.end()) { i = at.insert(r.app, (int)p.size()); p.push_back({0, r.app, 0, 0}); } p[*i].down += r.down; p[*i].up += r.up; }
        std::stable_sort(p.begin(), p.end(), [](const Row& a, const Row& b) { return a.down + a.up > b.down + b.up; }); return p;
    }
    V today_; double todayT = 0; int todayV = -1;      // {down, up, text}: the one number of every page
    V today() { double now = wall(); if (!(now - todayT >= 0 && now - todayT < 30) || todayV != version) { if (pending(now)) return V::list({V(), V(), ""}); auto d = days(1, now)[0]; todayT = now; todayV = version; today_ = V::list({d.down, d.up, sizeOr0(double(d.down + d.up))}); } return today_; }
    V view(int n, const V& dayV, int hour, int part, bool fa, double now = wall()) {
        if (n != 1 && n != 7 && n != 15 && n != 30) n = 1; QString er; { std::lock_guard g(cs); er = error; } bool l = loaded != 0; V o = V::map({{"state", er == "admin" ? "admin" : busy && !l ? "loading" : !er.isEmpty() && !l ? "error" : l ? "ready" : "idle"}, {"busy", busy.load()}, {"error", er == "admin" ? "" : er}, {"days", n}, {"hour", hour}, {"part", part}, {"updated", newest ? dateText(newest, fa, true) + "  " + hm(newest) : ""}});
        if (!l) { if (er.isEmpty() || slotsSince(now - n * 86400.0).empty()) return o; o.set("state", "ready").set("partial", er == "admin" ? "admin" : "error"); }
        auto ds = days(n, now); double top = 0, last = ds.back().hour, d = last, td = 0, tu = 0; for (auto& x : ds) { top = std::max(top, double(x.down + x.up)); td += x.down; tu += x.up; if (!dayV.none() && dayV.num() == x.hour) d = x.hour; } if (!top) top = 1; todayT = now; todayV = version; today_ = V::list({ds.back().down, ds.back().up, sizeOr0(double(ds.back().down + ds.back().up))});
        V bars = V::list(); for (auto& x : ds) bars.push(V::map({{"start", x.hour}, {"name", dayName(x.hour, last, fa)}, {"down", x.down / top}, {"up", x.up / top}, {"text", sizeOr0(double(x.down + x.up))}, {"sel", x.hour == d}})); o.set("total", sizeOr0(td + tu)).set("day", d).set("dayName", dayName(d, last, fa)).set("bars", bars);
        bool some = part >= 0 && part < 4; Row h[24]; auto progs = day(d, h, hour >= 0 ? hour : some ? part * 6 : 0, hour >= 0 ? hour + 1 : some ? part * 6 + 6 : 24, now); int clock = local(now).tm_hour; bool today = dayStart(now) == d; auto all = [&](int i) { return double(h[i].down + h[i].up); };
        static const char* names[] = {"Late night", "Morning", "Afternoon", "Evening"}; double sums[4] = {}, most = 0; for (int i = 0; i < 24; ++i) sums[i / 6] += all(i); for (double x : sums) most = std::max(most, x); V ps = V::list(), ph = V::list(); for (int i = 0; i < 4; ++i) ps.push(V::map({{"name", names[i]}, {"range", hoursText(i * 6, i * 6 + 6)}, {"text", sizeOr0(sums[i])}, {"frac", sums[i] / (most ? most : 1)}, {"empty", !sums[i]}, {"sel", i == part}, {"later", today && i * 6 > clock}})); o.set("parts", ps);
        most = 0; if (some) { for (int i = part * 6; i < part * 6 + 6; ++i) most = std::max(most, all(i)); for (int i = part * 6; i < part * 6 + 6; ++i) ph.push(V::map({{"h", i}, {"range", hoursText(i, i + 1)}, {"text", sizeOr0(all(i))}, {"frac", all(i) / (most ? most : 1)}, {"empty", !all(i)}, {"sel", i == hour}, {"later", today && i > clock}})); } o.set("partHours", ph).set("hourText", hour >= 0 ? hoursText(hour, hour + 1) : "");
        int best = 0; double dd = 0, du = 0; for (int i = 0; i < 24; ++i) { if (all(i) > all(best)) best = i; dd += h[i].down; du += h[i].up; } o.set("peak", all(best) ? V::map({{"range", hoursText(best, best + 1)}, {"text", sizeOr0(all(best))}}) : V()).set("dayTotal", sizeOr0(dd + du)).set("dayDown", sizeOr0(dd)).set("dayUp", sizeOr0(du));
        V apps = V::list(); double pm = progs.empty() ? 1 : std::max(1.0, double(progs[0].down + progs[0].up)); for (size_t i = 0; i < progs.size() && i < 10; ++i) { double x = double(progs[i].down + progs[i].up); apps.push(V::map({{"name", progs[i].app}, {"total", sizeOr0(x)}, {"frac", x / pm}})); } return o.set("apps", apps);
    }
};
