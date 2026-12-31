// What Windows is asked for: programs without a window, the registry, SQLite files, drives, times. (Python: subprocess, winreg, sqlite3, psutil, time.)
#pragma once
#include <QProcess>
#include <QThreadPool>
#include <atomic>
#include <mutex>
#include <thread>
#include <time.h>
#include "base.h"

#define W(q) ((const wchar_t*)(q).utf16())

// a regular expression is made ready once per thread
inline const QRegularExpression& rx(const char* p, bool ci = true) { static thread_local QHash<QByteArray, QRegularExpression> k; QByteArray n = (ci ? "i" : "c") + QByteArray(p); auto i = k.find(n); if (i == k.end()) i = k.insert(n, QRegularExpression(QString::fromUtf8(p), ci ? QRegularExpression::CaseInsensitiveOption : QRegularExpression::NoPatternOption)); return *i; }
inline bool rxHas(const QString& s, const char* p, bool ci = true) { return rx(p, ci).match(s).hasMatch(); }
inline QString rxSub(QString s, const char* p, const QString& to, bool ci = true) { return s.replace(rx(p, ci), to); }
inline double wall() { FILETIME f; GetSystemTimePreciseAsFileTime(&f); return (double((ULONGLONG(f.dwHighDateTime) << 32) | f.dwLowDateTime) - 116444736000000000.0) / 1e7; }      // time.time()
inline double steady() { static const double q = [] { LARGE_INTEGER x; QueryPerformanceFrequency(&x); return (double)x.QuadPart; }(); LARGE_INTEGER x; QueryPerformanceCounter(&x); return x.QuadPart / q; }      // time.monotonic()
inline tm local(double t) { tm r = {}; time_t s = (time_t)std::floor(t); localtime_s(&r, &s); return r; }
inline double mk(int y, int mo, int d, int h = 0, int mi = 0, int s = 0) { tm r = {}; r.tm_year = y - 1900; r.tm_mon = mo - 1; r.tm_mday = d; r.tm_hour = h; r.tm_min = mi; r.tm_sec = s; r.tm_isdst = -1; return (double)mktime(&r); }
inline double hourStart(double t) { tm l = local(t); return mk(l.tm_year + 1900, l.tm_mon + 1, l.tm_mday, l.tm_hour); } inline double dayStart(double t) { tm l = local(t); return mk(l.tm_year + 1900, l.tm_mon + 1, l.tm_mday); }
inline QString stamp(double t, const char* fmt) { tm l = local(t); char b[96]; size_t n = strftime(b, sizeof b, fmt, &l); return QString::fromLatin1(b, (int)n); }      // time.strftime
inline QString fmt(const char* f, ...) { va_list a; va_start(a, f); QString r = QString::vasprintf(f, a); va_end(a); return r; }
inline bool isAdmin() { static const bool a = [] { typedef BOOL(WINAPI * F)(); F f = (F)GetProcAddress(LoadLibraryW(L"shell32.dll"), "IsUserAnAdmin"); return f && f(); }(); return a; }
inline QString sys32(const char* n) { wchar_t b[MAX_PATH]; GetSystemDirectoryW(b, MAX_PATH); QString d = QString::fromWCharArray(b) + "\\"; if (!strcmp(n, "powershell.exe")) return d + "WindowsPowerShell\\v1.0\\powershell.exe"; return d + n; }
inline QString oem(const QByteArray& b) { std::wstring w(b.size(), 0); int n = b.isEmpty() ? 0 : MultiByteToWideChar(CP_OEMCP, 0, b.constData(), (int)b.size(), w.data(), (int)w.size()); return QString::fromWCharArray(w.data(), n); }      // what Windows' own console programs write
inline V resource(const char* n) { QFile f(QString(":/") + n); return f.open(QIODevice::ReadOnly) ? V::parse(f.readAll()) : V::map(); }

struct Run { bool started = false, late = false; int code = -1; QByteArray out, err; };
inline Run run(const QString& exe, const QStringList& args, int ms, const QString& cwd = {}) {
    Run r; QProcess p; p.setCreateProcessArgumentsModifier([](QProcess::CreateProcessArguments* a) { a->flags |= CREATE_NO_WINDOW; }); if (!cwd.isEmpty()) p.setWorkingDirectory(cwd); p.setStandardInputFile(QProcess::nullDevice()); p.start(exe, args);
    if (!p.waitForStarted(ms)) return r; r.started = true; if (!p.waitForFinished(ms)) { r.late = true; p.kill(); p.waitForFinished(2000); return r; } r.code = p.exitCode(); r.out = p.readAllStandardOutput(); r.err = p.readAllStandardError(); return r;
}
// a fixed script without a window -> its text; ok: it answered (strict: a script that failed without an answer did not)
inline QString powershell(const char* script, int seconds = 12, bool strict = false, bool* ok = 0, QString* why = 0) {
    static const char* utf = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"; Run r = run(sys32("powershell.exe"), {"-NoProfile", "-NonInteractive", "-Command", QString(utf) + QString::fromUtf8(script)}, seconds * 1000);
    QString t = QString::fromUtf8(r.out).trimmed(); bool good = r.started && !r.late && !(strict && r.code && t.isEmpty()); if (ok) *ok = good; if (why && !good) *why = r.late ? "TimeoutExpired" : "PowerShell: " + QString::fromUtf8(r.err).trimmed().left(200); return t;
}

struct Reg {
    static V get(HKEY root, const QString& path, const QString& name) {
        DWORD t = 0, n = 0; if (RegGetValueW(root, W(path), W(name), RRF_RT_ANY | RRF_NOEXPAND, &t, 0, &n) != ERROR_SUCCESS) return {}; QByteArray b(n + 4, 0); if (RegGetValueW(root, W(path), W(name), RRF_RT_ANY | RRF_NOEXPAND, &t, b.data(), &n) != ERROR_SUCCESS) return {};
        if (t == REG_DWORD) return (qint64) * (DWORD*)b.data(); if (t == REG_QWORD) return *(qint64*)b.data(); if (t == REG_SZ || t == REG_EXPAND_SZ) return QString::fromWCharArray((const wchar_t*)b.constData()); if (t == REG_MULTI_SZ) { V l = V::list(); for (const wchar_t* p = (const wchar_t*)b.constData(); *p; p += wcslen(p) + 1) l.push(QString::fromWCharArray(p)); return l; }
        V r = V::list(); for (DWORD i = 0; i < n; ++i) r.push((int)(unsigned char)b[i]); return r;
    }
    static QStringList keys(HKEY root, const QString& path, REGSAM more = 0) { QStringList r; HKEY k; if (RegOpenKeyExW(root, W(path), 0, KEY_READ | more, &k)) return r; wchar_t n[256]; for (DWORD i = 0, c = 256; !RegEnumKeyExW(k, i, n, &c, 0, 0, 0, 0); ++i, c = 256) r << QString::fromWCharArray(n); RegCloseKey(k); return r; }
    static QStringList names(HKEY root, const QString& path, REGSAM more = 0) { QStringList r; HKEY k; if (RegOpenKeyExW(root, W(path), 0, KEY_READ | more, &k)) return r; wchar_t n[1024]; for (DWORD i = 0, c = 1024; !RegEnumValueW(k, i, n, &c, 0, 0, 0, 0); ++i, c = 1024) r << QString::fromWCharArray(n); RegCloseKey(k); return r; }
    static bool has(HKEY root, const QString& path, REGSAM more = 0) { HKEY k; if (RegOpenKeyExW(root, W(path), 0, KEY_READ | more, &k)) return false; RegCloseKey(k); return true; }
    static LONG set(HKEY root, const QString& path, const QString& name, const V& v, bool expand = false) {
        HKEY k; LONG e = RegCreateKeyExW(root, W(path), 0, 0, 0, KEY_SET_VALUE, 0, &k, 0); if (e) return e;
        if (v.isStr()) e = RegSetValueExW(k, W(name), 0, expand ? REG_EXPAND_SZ : REG_SZ, (const BYTE*)v.str.utf16(), DWORD(2 * v.str.size() + 2)); else if (v.isList()) { QByteArray b; for (auto& x : v.items()) b += (char)x.whole(); e = RegSetValueExW(k, W(name), 0, REG_BINARY, (const BYTE*)b.constData(), (DWORD)b.size()); } else { DWORD d = (DWORD)v.whole(); e = RegSetValueExW(k, W(name), 0, REG_DWORD, (const BYTE*)&d, 4); }
        RegCloseKey(k); return e;
    }
    static LONG del(HKEY root, const QString& path, const QString& name) { HKEY k; LONG e = RegOpenKeyExW(root, W(path), 0, KEY_SET_VALUE, &k); if (e) return e; e = RegDeleteValueW(k, W(name)); RegCloseKey(k); return e; }
};

// ---- SQLite: the copy that comes with Windows (winsqlite3.dll). A failed step throws DbError.
struct DbError { QString text; };
struct Db {
    struct Api {
        int (*open)(const char*, void**, int, const char*); int (*prep)(void*, const char*, int, void**, const char**); int (*step)(void*); int (*fin)(void*); int (*close)(void*); int (*wait)(void*, int); const char* (*msg)(void*); int (*changes)(void*); long long (*row)(void*);
        int (*bText)(void*, int, const char*, int, void*); int (*bReal)(void*, int, double); int (*bBlob)(void*, int, const void*, int, void*); int (*bInt)(void*, int, long long); int (*bNull)(void*, int); int (*cols)(void*); int (*type)(void*, int); long long (*cInt)(void*, int); double (*cReal)(void*, int); const void* (*cBlob)(void*, int); int (*cLen)(void*, int);
        bool ok = false; Api() { HMODULE m = LoadLibraryExW(L"winsqlite3.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32); if (!m) return; ok = true; auto f = [&](auto& p, const char* n) { p = (std::remove_reference_t<decltype(p)>)(void*)GetProcAddress(m, n); ok = ok && p; };
            f(open, "sqlite3_open_v2"); f(prep, "sqlite3_prepare_v2"); f(step, "sqlite3_step"); f(fin, "sqlite3_finalize"); f(close, "sqlite3_close"); f(wait, "sqlite3_busy_timeout"); f(msg, "sqlite3_errmsg"); f(changes, "sqlite3_changes"); f(row, "sqlite3_last_insert_rowid"); f(bText, "sqlite3_bind_text"); f(bReal, "sqlite3_bind_double"); f(bBlob, "sqlite3_bind_blob"); f(bInt, "sqlite3_bind_int64"); f(bNull, "sqlite3_bind_null");
            f(cols, "sqlite3_column_count"); f(type, "sqlite3_column_type"); f(cInt, "sqlite3_column_int64"); f(cReal, "sqlite3_column_double"); f(cBlob, "sqlite3_column_blob"); f(cLen, "sqlite3_column_bytes"); }
    };
    static Api& api() { static Api a; return a; } void* db = 0; Db() {} Db(const Db&) = delete; ~Db() { close(); } void close() { if (db) api().close(db); db = 0; }
    [[noreturn]] void fail() { throw DbError{db ? QString::fromUtf8(api().msg(db)) : QString("SQLite is missing")}; }
    // a damaged file is moved aside and a new one is started
    void open(const QString& path, std::initializer_list<const char*> schema = {}, bool readOnly = false) {
        if (!api().ok) fail(); if (!readOnly) QDir().mkpath(QFileInfo(path).path());
        for (int again = 0;; ++again) try { close(); if (api().open(QDir::toNativeSeparators(path).toUtf8(), &db, readOnly ? 1 : 6, 0)) fail(); api().wait(db, 5000); for (auto s : schema) exec(s); rows("SELECT count(*) FROM sqlite_master"); return; }
            catch (DbError& e) { QString t = e.text.toLower(); if (again || readOnly || !(t.contains("not a database") || t.contains("malformed"))) throw; close(); Log::note("database", QFileInfo(path).fileName() + " was damaged - a new one is started"); QString to = path + ".damaged"; MoveFileExW(W(path), W(to), MOVEFILE_REPLACE_EXISTING); }
    }
    // f(statement) for each row. A bytes value is given as V::blob below (a list is not bound)
    template <class F> void each(const char* sql, const std::vector<V>& args, F f) {
        void* st = 0; if (api().prep(db, sql, -1, &st, 0)) fail(); struct G { void* s; ~G() { Db::api().fin(s); } } g{st}; std::vector<QByteArray> hold; hold.reserve(args.size());
        for (size_t i = 0; i < args.size(); ++i) { const V& a = args[i]; int n = int(i) + 1; if (a.isStr()) { hold.push_back(a.str.toUtf8()); api().bText(st, n, hold.back().constData(), (int)hold.back().size(), 0); } else if (a.t == V::D) api().bReal(st, n, a.d); else if (a.none()) api().bNull(st, n); else api().bInt(st, n, a.whole()); }
        for (;;) { int r = api().step(st); if (r == 100) f(st); else if (r == 101) return; else fail(); }
    }
    static V col(void* st, int i) { switch (api().type(st, i)) { case 1: return (qint64)api().cInt(st, i); case 2: return api().cReal(st, i); case 3: return QString::fromUtf8((const char*)api().cBlob(st, i), api().cLen(st, i)); case 4: return QString::fromLatin1((const char*)api().cBlob(st, i), api().cLen(st, i)); default: return {}; } }      // (bytes: one letter each)
    V rows(const char* sql, const std::vector<V>& args = {}) { V r = V::list(); each(sql, args, [&](void* st) { V x = V::list(); for (int i = 0, n = api().cols(st); i < n; ++i) x.push(col(st, i)); r.push(x); }); return r; }
    void exec(const char* sql, const std::vector<V>& args = {}) { each(sql, args, [](void*) {}); }
    void blob(const char* sql, const QByteArray& b, const std::vector<V>& after) { void* st = 0; if (api().prep(db, sql, -1, &st, 0)) fail(); struct G { void* s; ~G() { Db::api().fin(s); } } g{st}; api().bBlob(st, 1, b.constData(), (int)b.size(), 0); std::vector<QByteArray> hold; hold.reserve(after.size()); for (size_t i = 0; i < after.size(); ++i) { const V& a = after[i]; int n = int(i) + 2; if (a.isStr()) { hold.push_back(a.str.toUtf8()); api().bText(st, n, hold.back().constData(), (int)hold.back().size(), 0); } else if (a.t == V::D) api().bReal(st, n, a.d); else if (a.none()) api().bNull(st, n); else api().bInt(st, n, a.whole()); } if (api().step(st) != 101) fail(); }
};

// ---- the PC (psutil's words)
struct Pc {
    static int cores() { static const int n = [] { DWORD b = 0; GetLogicalProcessorInformationEx(RelationProcessorCore, 0, &b); QByteArray a((int)b, 0); if (!GetLogicalProcessorInformationEx(RelationProcessorCore, (SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX*)a.data(), &b)) return 0; int c = 0; for (DWORD i = 0; i < b;) { auto* p = (SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX*)(a.data() + i); ++c; i += p->Size; } return c; }(); return n; }
    static int threads() { static const int n = (int)GetActiveProcessorCount(ALL_PROCESSOR_GROUPS); return n; }
    static MEMORYSTATUSEX mem() { MEMORYSTATUSEX m; m.dwLength = sizeof m; GlobalMemoryStatusEx(&m); return m; }
    // {percent, plugged, secs}: secs -1 = not known, -2 = on the charger; nothing without a battery
    static V battery() { SYSTEM_POWER_STATUS s; if (!GetSystemPowerStatus(&s) || s.BatteryFlag & 128) return {}; bool on = s.ACLineStatus == 1; return V::map({{"percent", (int)s.BatteryLifePercent}, {"plugged", on}, {"secs", on || s.BatteryFlag & 8 ? -2 : s.BatteryLifeTime == (DWORD)-1 ? -1 : (int)s.BatteryLifeTime}}); }
    static bool space(const QString& mount, qint64& total, qint64& free) { ULARGE_INTEGER a, t, f; if (!GetDiskFreeSpaceExW(W(mount), &a, &t, &f)) return false; total = (qint64)t.QuadPart; free = (qint64)a.QuadPart; return true; }
    static double pct(qint64 used, qint64 total) { return total ? py::round(100.0 * used / total, 1) : 0; }
    // [{mount, fs, label, total, used, free, pct}] without optical and network drives
    static V volumes() {
        V r = V::list(); DWORD m = GetLogicalDrives(); UINT was = SetErrorMode(SEM_FAILCRITICALERRORS); for (int i = 0; i < 26; ++i) if (m & 1u << i) { QString d = QString(QChar('A' + i)) + ":\\"; UINT t = GetDriveTypeW(W(d)); if (t == DRIVE_CDROM || t == DRIVE_REMOTE || t == DRIVE_NO_ROOT_DIR || t == DRIVE_UNKNOWN) continue; wchar_t l[262] = L"", fs[64] = L""; if (!GetVolumeInformationW(W(d), l, 261, 0, 0, 0, fs, 63) || !*fs) continue; qint64 a, f; if (!space(d, a, f)) continue;
            r.push(V::map({{"mount", d}, {"fs", QString::fromWCharArray(fs)}, {"label", QString::fromWCharArray(l)}, {"total", a}, {"used", a - f}, {"free", f}, {"pct", pct(a - f, a)}})); } SetErrorMode(was); return r;
    }
};
