// What the window reads from the PC: the graphics card (NVIDIA's own driver, else the sensor helper), the processor (the core's readings), fans, drives,
// the battery, the running programs and the frames of a game. Everything slow has a thread of its own; who asks gets the newest values and never waits.
#pragma once
#include <QCoreApplication>
#include <winsock2.h>
#include <windows.h>
#include <ws2ipdef.h>
#include <iphlpapi.h>
#include <netioapi.h>
#include <winioctl.h>
#include <setupapi.h>
#include <poclass.h>
#include <evntrace.h>
#include <evntcons.h>
#include <intrin.h>
#include <math.h>
#include <string.h>
#include <wchar.h>
#include <wctype.h>
#include <powrprof.h>
#include <tlhelp32.h>
#include <atomic>
#include <condition_variable>
#include <deque>
#include <functional>
#include <memory>
#include <mutex>
#include <optional>
#include <thread>
#include "live.h"
#include "parts.h"
#define LMONITOR_FRAMES L"LmonitorWindowFrames"
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunused-function"
#pragma clang diagnostic ignored "-Wunused-variable"
namespace core {
#include "../core/sensors.h"
}
#pragma clang diagnostic pop

// ---- a reading that may be slow, on its own thread (BackgroundReader). It runs only while somebody keeps asking
struct Reader {
    static inline std::atomic<bool> stopped = false, resting = false; static constexpr double IDLE = 30, STALE = 10;
    std::function<void()> fn; std::atomic<double> period; const char* name; std::atomic<int> runs = 0; std::atomic<double> okAt = 0;
    Reader(std::function<void()> f, double p, const char* n) : fn(std::move(f)), period(p), name(n) {}
    ~Reader() { { std::lock_guard g(cs); over = true; } wake.notify_all(); if (t.joinable()) t.join(); }
    bool stale(double now = steady()) { if (!runs) return false; double most = std::max(STALE, period * 4); return now - okAt > most && now - started > most; }
    void poke(double fast = 0) {
        if (stopped || over) return; double now = steady(); asked = now; if (fast > 0) { quick = fast; quickUntil = now + 2; }
        if (!runs) { std::lock_guard g(first); if (!runs) once(); }          // the very first values: right away
        std::lock_guard g(cs); if (on) { if (fast > 0) wake.notify_all(); return; } if (t.joinable()) t.join(); on = true; started = steady(); t = std::thread([this] { loop(); });
    }
private:
    std::atomic<double> asked = 0, last = 0, started = 0, quick = 0, quickUntil = 0; std::atomic<bool> over = false; bool on = false; std::mutex cs, first; std::condition_variable wake; std::thread t;
    void once() { try { fn(); okAt = steady(); } catch (const std::exception& e) { Log::error(name, e.what()); } catch (DbError& e) { Log::error(name, e.text); } ++runs; last = steady(); }
    void loop() {
        for (;;) {
            { std::unique_lock g(cs); for (;;) {
                double now = steady(); if (over || stopped || resting || now - asked > IDLE) { on = false; return; }
                double p = quick > 0 && now < quickUntil ? quick.load() : period.load(), wait = p - (now - last); if (wait <= 0) break; wake.wait_for(g, std::chrono::duration<double>(std::min(wait, .25))); } }
            once();
        }
    }
};

// ---- NVIDIA: nvml.dll and nvapi64.dll of the driver (GpuReader, nvhot.py). NAN = not told
struct Card {
    struct Now { double use = NAN, temp = NAN, watt = NAN, clk = NAN, used = NAN, total = NAN, fan = NAN, hot = NAN; int heat = -1, plim = -1; std::vector<int> rpm; };      // heat / plim: the clock is held back (1), not (0), not told (-1)
    bool ok = false; QString name, driver;
    bool open() {
        std::lock_guard g(cs); m = LoadLibraryExW(L"nvml.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32); if (!m) return false;
        F0 init = at<F0>("nvmlInit_v2"); auto get = at<int (*)(unsigned, void**)>("nvmlDeviceGetHandleByIndex_v2"); int e = init ? init() : -1; if (!e) e = get ? get(0, &dev) : -1;
        if (e) { dev = 0; if (e != 6 && e != 9 && e != 12) Log::error("graphics card", QString("NVML gave %1").arg(e)); return false; }      // (not found / no driver: usual on another card)
        char b[96] = ""; if (auto f = at<int (*)(void*, char*, unsigned)>("nvmlDeviceGetName")) f(dev, b, 96); name = QString::fromUtf8(b).toLower(); *b = 0; if (auto f = at<int (*)(char*, unsigned)>("nvmlSystemGetDriverVersion")) f(b, 80); driver = QString::fromUtf8(b); return ok = true;
    }
    int limit() {                               // °C at which the card holds itself back, as its driver tells it; 0 = not told
        std::lock_guard g(cs); auto f = at<int (*)(void*, int, unsigned*)>("nvmlDeviceGetTemperatureThreshold"); unsigned v = 0; return ok && f && !f(dev, 7, &v) && v >= 60 && v <= 110 ? int(v) : 0;
    }
    Now read() {
        std::lock_guard g(cs); Now n; if (!ok) return n; unsigned v = 0; unsigned long long r = 0; struct { unsigned gpu, mem; } u = {}; struct { unsigned version, pad; unsigned long long total, reserved, free, used; } m2 = {}; struct { unsigned long long total, free, used; } m1 = {}; m2.version = sizeof m2 | 2u << 24;
        if (auto f = at<int (*)(void*, void*)>("nvmlDeviceGetUtilizationRates")) if (!f(dev, &u)) n.use = u.gpu; if (auto f = at<int (*)(void*, int, unsigned*)>("nvmlDeviceGetTemperature")) if (!f(dev, 0, &v)) n.temp = v;
        if (auto f = at<int (*)(void*, unsigned*)>("nvmlDeviceGetPowerUsage")) if (!f(dev, &v)) n.watt = v / 1000.0; if (auto f = at<int (*)(void*, int, unsigned*)>("nvmlDeviceGetClockInfo")) if (!f(dev, 0, &v)) n.clk = v;
        auto two = at<int (*)(void*, void*)>("nvmlDeviceGetMemoryInfo_v2"), one = at<int (*)(void*, void*)>("nvmlDeviceGetMemoryInfo");
        if (two && !two(dev, &m2) && m2.total) { n.used = m2.used / 1073741824.0; n.total = m2.total / 1073741824.0; } else if (one && !one(dev, &m1) && m1.total) { n.used = m1.used / 1073741824.0; n.total = m1.total / 1073741824.0; }
        if (auto f = at<int (*)(void*, unsigned*)>("nvmlDeviceGetFanSpeed")) if (!f(dev, &v)) n.fan = v;
        struct { unsigned version, fan, speed; } fs; auto num = at<int (*)(void*, unsigned*)>("nvmlDeviceGetNumFans"); auto rpm = at<int (*)(void*, void*)>("nvmlDeviceGetFanSpeedRPM"); if (num && rpm && !num(dev, &v)) for (unsigned i = 0, k = v; i < k && i < 8; ++i) { fs = {0x100000c, i, 0}; if (!rpm(dev, &fs)) n.rpm.push_back(int(fs.speed)); }
        auto why = at<int (*)(void*, unsigned long long*)>("nvmlDeviceGetCurrentClocksEventReasons"); if (!why) why = at<int (*)(void*, unsigned long long*)>("nvmlDeviceGetCurrentClocksThrottleReasons"); if (why && !why(dev, &r)) { n.heat = (r & 0x60) != 0; n.plim = (r & 0x84) != 0; }
        n.hot = spot(); empty = isnan(n.use) && isnan(n.temp) && isnan(n.used) ? empty + 1 : 0; if (empty >= 5) again(); return n;
    }
private:
    typedef int (*F0)(); struct Therm { unsigned version, mask; int reserved[8]; int t[32]; }; std::mutex cs; HMODULE m = 0; void* dev = 0; int empty = 0; double tried = -1e9; int asked = 0; void* api = 0; int (*therm)(void*, Therm*) = 0; unsigned mask = 0;
    template <class F> F at(const char* n) { return m ? (F)(void*)GetProcAddress(m, n) : F(); }
    static unsigned ver() { return sizeof(Therm) | 2u << 16; }
    void again() {                              // the driver was updated or restarted: the old connection never works again
        double now = steady(); if (now - tried < 30) return; tried = now; if (F0 f = at<F0>("nvmlShutdown")) f(); F0 init = at<F0>("nvmlInit_v2"); auto get = at<int (*)(unsigned, void**)>("nvmlDeviceGetHandleByIndex_v2"); void* d = 0; if (init && get && !init() && !get(0, &d)) { dev = d; asked = 0; Log::note("gpu", "connected to the graphics driver again"); }
    }
    bool look() {
        HMODULE a = LoadLibraryExW(L"nvapi64.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32); auto q = a ? (void* (*)(unsigned))(void*)GetProcAddress(a, "nvapi_QueryInterface") : 0; if (!q) return false; F0 init = (F0)q(0x0150E828); auto list = (int (*)(void**, unsigned*))q(0xE5AC921F); therm = (decltype(therm))q(0x65FE3AAD); void* gs[64] = {}; unsigned n = 0;
        if (!init || !list || !therm || init() || list(gs, &n) || !n) return false; api = gs[0]; mask = 0; for (int b = 0; b < 32; ++b) { Therm s = {}; s.version = ver(); s.mask = mask | 1u << b; if (therm(api, &s)) break; mask |= 1u << b; } return mask & 2;
    }
    double spot() { if (!asked) asked = look() ? 1 : 2; if (asked == 2) return NAN; Therm s = {}; s.version = ver(); s.mask = mask; if (therm(api, &s)) return NAN; double v = s.t[1] / 256.0; return v > 0 && v < 150 ? v : NAN; }
};

// ---- the core's programs and signals (lmonitor/core.py)
struct Core {
    static bool dev() { static bool d = qEnvironmentVariableIsSet("LMONITOR_DEV_CTL") && !qEnvironmentVariable("LMONITOR_DEV_CTL").isEmpty(); return d; }
    static QString name(const char* what) { return QString("Local\\Lmonitor") + what + (dev() ? "Dev" : ""); }
    static bool alive() { HANDLE h = OpenMutexW(SYNCHRONIZE, FALSE, dev() ? L"LmonitorCoreDev" : L"LmonitorOverlay"); if (h) CloseHandle(h); return h; }
    static void tell(const char* what) { static std::mutex m; static QHash<QByteArray, HANDLE> kept; std::lock_guard g(m); HANDLE& h = kept[what]; if (!h) h = CreateEventW(0, FALSE, FALSE, W(name(what))); if (h) SetEvent(h); }      // (an event nobody holds is gone before the core looks: they stay open)
    static bool processor(double out[3], double fresh = 6) {      // °C, W, MHz the core read last; false = no core, or nothing new for so long
        static std::mutex m; static HANDLE h = 0; static const volatile double* p = 0; std::lock_guard g(m); if (!p) { if (!h) h = OpenFileMappingW(FILE_MAP_READ, FALSE, W(name("Read"))); if (h) p = (const volatile double*)MapViewOfFile(h, FILE_MAP_READ, 0, 0, 32); if (!p) return false; }
        double t = p[0]; for (int i = 0; i < 3; ++i) { double v = p[i + 1]; out[i] = v > 0 ? v : NAN; } double old = wall() - t; return old >= -1 && old <= fresh;
    }
    static V warnings() { V r = V::list(); for (auto& x : V::parse(readFile(Paths::in("core_alerts.json"))).items()) if (x.isList() && x.items().size() == 2 && x[1].isNum()) r.push(V::list({py::toStr(x[0]), x[1].num()})); return r; }
};

// ---- fans of ASUS laptops through the ASUS ACPI driver (AsusFans); drive temperatures from Windows (DriveTemps)
struct Asus {
    static HANDLE dev() { static HANDLE h = CreateFileW(L"\\\\.\\ATKACPI", GENERIC_READ | GENERIC_WRITE, 3, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0); return h; }
    static int one(unsigned id) { unsigned in[4] = {0x53545344, 8, id, 0}, out[4] = {}; DWORD n = 0; return dev() != INVALID_HANDLE_VALUE && DeviceIoControl(dev(), 0x0022240C, in, 16, out, 16, &n, 0) && out[0] & 0x10000 ? int(out[0] & 0xffff) : -1; }
    struct F { const char* name; unsigned id; }; static const std::vector<F>& fans() { static const std::vector<F> r = [] { std::vector<F> o; for (F f : {F{"CPU", 0x00110013}, F{"GPU", 0x00110014}, F{"Middle", 0x00110031}}) if (one(f.id) >= 0) o.push_back(f); return o; }(); return r; }
    static V read() { V r = V::list(); for (auto& f : fans()) { int v = one(f.id); if (v >= 0 && v <= 200) r.push(V::list({QString(f.name), v * 100})); } return r; }
};
struct DriveHeat {
    static V parse(const QByteArray& b) { short t, warn, crit; unsigned short n; if (b.size() < 28) return V(); memcpy(&crit, b.constData() + 8, 2); memcpy(&warn, b.constData() + 10, 2); memcpy(&n, b.constData() + 12, 2); memcpy(&t, b.constData() + 26, 2); auto in = [](int v) { return v > 0 && v < 150 ? V(double(v)) : V(); }; return n && t > -40 && t < 150 ? V::list({double(t), in(warn), in(crit)}) : V(); }
    V read(const QStringList& disks) {          // {disk number: [°C, warning, critical]}
        double now = steady(); if (at && now - at < 5) return kept; V r = V::map(); for (auto& d : disks) { Handle h(CreateFileW(W("\\\\.\\PhysicalDrive" + d), 0, 3, 0, OPEN_EXISTING, 0, 0)); if (!h.ok()) continue; if (V v = parse(Ask::io(h.h, 0x2D1400, Ask::query(52), 512))) r.set(d, v); } at = now; return kept = r;
    }
private:
    V kept = V::map(); double at = 0;
};

// {drive number: bytes read, bytes written} since Windows started
inline QMap<QString, std::pair<double, double>> diskIo() { QMap<QString, std::pair<double, double>> r; for (int i = 0; i < 32; ++i) { Handle h(CreateFileW(W(QString("\\\\.\\PhysicalDrive%1").arg(i)), 0, 3, 0, OPEN_EXISTING, 0, 0)); if (!h.ok()) continue; DISK_PERFORMANCE p; DWORD n; if (DeviceIoControl(h.h, IOCTL_DISK_PERFORMANCE, 0, 0, &p, sizeof p, &n, 0)) r[QString::number(i)] = {double(p.BytesRead.QuadPart), double(p.BytesWritten.QuadPart)}; } return r; }

// ---- the running programs
struct Programs {
    struct One { QString name; quint64 cpu = 0, ws = 0, io = 0, own = 0; };      // cpu: 100 ns; own: the memory that is only its own (what Task Manager shows)
    static bool each(const std::function<void(DWORD, const QString&)>& f) { Handle h(CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)); if (!h.ok()) return false; PROCESSENTRY32W e; e.dwSize = sizeof e; for (BOOL ok = Process32FirstW(h.h, &e); ok; ok = Process32NextW(h.h, &e)) f(e.th32ProcessID, QString::fromWCharArray(e.szExeFile)); return true; }
    static QMap<DWORD, One> usage() {           // every program in one call: a few milliseconds
        static auto ask = (LONG(WINAPI*)(ULONG, void*, ULONG, ULONG*))(void*)GetProcAddress(GetModuleHandleW(L"ntdll"), "NtQuerySystemInformation"); QMap<DWORD, One> r; QByteArray b(1 << 19, Qt::Uninitialized); ULONG need = 0; LONG st = 0;
        for (int i = 0; i < 6 && (st = ask(5, b.data(), (ULONG)b.size(), &need)); ++i) { if (st != (LONG)0xC0000004) return r; b.resize(std::max<qsizetype>(b.size() * 2, need + 65536)); } if (st) return r;
        const char *d = b.constData(), *end = d + b.size(); for (const char* p = d;;) { auto u8 = [&](int o) { quint64 v; memcpy(&v, p + o, 8); return v; }; quint32 next; memcpy(&next, p, 4); quint16 len; memcpy(&len, p + 56, 2); const char* s = (const char*)u8(64); One o; if (s >= d && len && s + len <= end) o.name = QString::fromUtf16((const char16_t*)s, len / 2);
            o.cpu = u8(40) + u8(48); o.own = u8(8); o.ws = u8(144); o.io = u8(232) + u8(240); r[DWORD(u8(80))] = o; if (!next || p + next >= end) break; p += next; }
        return r;
    }
    static QString path(DWORD pid) { Handle h(pid ? OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid) : 0); if (!h.h) return {}; wchar_t b[1024]; DWORD n = 1024; return QueryFullProcessImageNameW(h.h, 0, b, &n) ? QString::fromWCharArray(b, n) : QString(); }
    static QString base(const QString& p) { return p.mid(std::max(p.lastIndexOf('\\'), p.lastIndexOf('/')) + 1); }
    static bool lives(DWORD pid) { Handle h(OpenProcess(SYNCHRONIZE, FALSE, pid)); if (!h.h) return GetLastError() == ERROR_ACCESS_DENIED; return WaitForSingleObject(h.h, 0) == WAIT_TIMEOUT; }
    // what is no game: Windows' own parts, browsers, Lmonitor itself (FpsMonitor)
    static const QSet<QString>& shell() { static const QSet<QString> s{"lockapp.exe", "logonui.exe", "explorer.exe", "dwm.exe", "shellexperiencehost.exe", "shellhost.exe", "startmenuexperiencehost.exe", "startmenu.exe", "searchhost.exe", "searchapp.exe", "searchui.exe", "textinputhost.exe", "applicationframehost.exe",
        "systemsettings.exe", "sihost.exe", "ctfmon.exe", "widgets.exe", "widgetboard.exe", "widgetservice.exe", "gamebar.exe", "gamebarftserver.exe", "gamebarpresencewriter.exe", "peopleexperiencehost.exe", "screenclippinghost.exe", "snippingtool.exe", "screensketch.exe", "consent.exe", "credentialuibroker.exe",
        "useroobebroker.exe", "lockscreen.exe", "taskmgr.exe", "winlogon.exe", "csrss.exe", "windowsinternal.composableshell.experiences.textinput.inputapp.exe"}; return s; }
    static bool browser(const QString& low) { static const QSet<QString> s{"chrome.exe", "msedge.exe", "firefox.exe", "brave.exe", "opera.exe", "msedgewebview2.exe"}; return s.contains(low); }
    static bool mine(const QString& low) { static const QSet<QString> s{"dwm.exe", "explorer.exe", "lmonitor.exe", "lmonitorcore.exe", "lmonitorwindow.exe", "systemmonitor.exe", "python.exe", "pythonw.exe", "presentmon.exe"}; return s.contains(low); }
    static bool noGame(const QString& low) { return mine(low) || browser(low) || shell().contains(low); }
};

// ---- games with a kernel anti-cheat: beside them the sensor helper is not used (SafeMode)
struct Safe {
    static bool guarded(const QString& name) {
        static const QSet<QString> s{"cod.exe", "codhq.exe", "modernwarfare.exe", "blackopscoldwar.exe", "vanguard.exe", "valorant.exe", "valorant-win64-shipping.exe", "fortniteclient-win64-shipping.exe", "r5apex.exe", "r5apex_dx12.exe", "tslgame.exe", "rainbowsix.exe", "rainbowsix_vulkan.exe", "escapefromtarkov.exe", "destiny2.exe",
            "bf2042.exe", "bf6.exe", "thefinals.exe", "discovery.exe", "rustclient.exe", "dayz_x64.exe", "deltaforceclient-win64-shipping.exe", "marvel-win64-shipping.exe", "cs2.exe", "easyanticheat.exe", "easyanticheat_eos.exe", "beservice.exe", "beservice_x64.exe", "faceit.exe", "esportalclient.exe"};
        QString n = name.toLower(); return s.contains(n) || n.endsWith("-cod.exe");
    }
    static bool running(QString& found) { QString f; if (!Programs::each([&](DWORD, const QString& n) { if (f.isEmpty() && guarded(n)) f = n; })) return false; found = f; return true; }      // false: the list could not be read
};

// ---- a small program whose lines are read by a thread; it ends with this one
struct Child {
    std::function<void(const QByteArray&)> line; std::atomic<bool> over = true;
    ~Child() { stop(); }
    bool running() const { return proc && !over; }
    bool start(const QString& cmd, std::function<void(const QByteArray&)> f, DWORD prio = BELOW_NORMAL_PRIORITY_CLASS) {
        stop(); line = std::move(f); SECURITY_ATTRIBUTES sa = {sizeof sa, 0, TRUE}; HANDLE ri, wo; if (!CreatePipe(&ri, &in, &sa, 0)) return false; if (!CreatePipe(&out, &wo, &sa, 1 << 16)) { CloseHandle(ri); CloseHandle(in); in = 0; return false; } SetHandleInformation(in, HANDLE_FLAG_INHERIT, 0); SetHandleInformation(out, HANDLE_FLAG_INHERIT, 0);
        STARTUPINFOW si = {}; si.cb = sizeof si; si.dwFlags = STARTF_USESTDHANDLES; si.hStdInput = ri; si.hStdOutput = si.hStdError = wo; PROCESS_INFORMATION pi; std::wstring c = cmd.toStdWString(); bool ok = CreateProcessW(0, c.data(), 0, 0, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED | prio, 0, 0, &si, &pi); CloseHandle(ri); CloseHandle(wo);
        if (!ok) { CloseHandle(in); CloseHandle(out); in = out = 0; return false; } AssignProcessToJobObject(job(), pi.hProcess); ResumeThread(pi.hThread); CloseHandle(pi.hThread); proc = pi.hProcess; over = false;
        t = std::thread([this] { QByteArray b; char part[4096]; DWORD n; while (ReadFile(out, part, sizeof part, &n, 0) && n) { b.append(part, n); int from = 0; for (int e; (e = b.indexOf('\n', from)) >= 0; from = e + 1) { QByteArray l = b.mid(from, e - from); if (l.endsWith('\r')) l.chop(1); line(l); } b.remove(0, from); if (b.size() > 1 << 16) b.clear(); } over = true; }); return true;
    }
    void say(const char* s) { DWORD n; if (in) WriteFile(in, s, (DWORD)strlen(s), &n, 0); }
    void stop(bool now = false) { if (!proc) return; if (in) CloseHandle(in); in = 0; if (now || WaitForSingleObject(proc, 1500)) TerminateProcess(proc, 0); if (t.joinable()) t.join(); CloseHandle(proc); CloseHandle(out); proc = out = 0; over = true; }
    static HANDLE job() { static HANDLE j = [] { HANDLE h = CreateJobObjectW(0, 0); JOBOBJECT_EXTENDED_LIMIT_INFORMATION l = {}; l.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; SetInformationJobObject(h, JobObjectExtendedLimitInformation, &l, sizeof l); return h; }(); return j; }
    static QString beside(const char* name, const char* dev) { QString d = QCoreApplication::applicationDirPath(); for (QString p : {d + "/" + name, d + "/_internal/" + name, d + "/" + dev + "/" + name}) if (QFileInfo::exists(p)) return QDir::toNativeSeparators(QDir::cleanPath(p)); return {}; }
private:
    HANDLE proc = 0, in = 0, out = 0; std::thread t;
};

// ---- the sensor library, in a small program of its own (native/helper): cards without NVIDIA's driver, and the board, the drives, the battery and power supplies
// while a page shows them. It ends a minute after nobody wants it, and at once beside a game with anti-cheat.
struct Library {
    enum { GPU = 1, ALL = 2 }; std::atomic<bool> safe = false;
    void want(int parts) { double now = steady(); std::lock_guard g(cs); if (parts & GPU) tGpu = now; if (parts & ALL) tAll = now; }
    void step() {                               // once a second, by the sampler
        int need; { std::lock_guard g(cs); double now = steady(); need = safe || Reader::stopped ? 0 : (tGpu && now - tGpu < 60 ? GPU : 0) | (tAll && now - tAll < 60 ? ALL : 0); } std::lock_guard one(run);
        if (need == has && (!need || c.running())) return; if (need != has) { c.stop(); has = need; tries = 0; std::lock_guard g(cs); rows = V::list(); got = 0; if (!(need & GPU)) card = {}; } if (!need || tries >= 4 || (tries && steady() - began < 20)) return; ++tries; began = steady();
        QString exe = Child::beside("LmonitorSensors.exe", "../../native/helper"), lib = Child::beside("LibreHardwareMonitorLib.dll", "../../third_party"); if (exe.isEmpty() || lib.isEmpty()) { if (tries == 1) Log::error("sensor library", "its files are missing"); tries = 4; return; }
        c.start("\"" + exe + "\" \"" + QFileInfo(lib).path().replace('/', '\\') + "\"" + (need & GPU ? " gpu" : "") + (need & ALL ? " all" : ""), [this](const QByteArray& l) { take(l); });
    }
    void stop() { std::lock_guard one(run); c.stop(true); has = 0; }
    bool loading() { std::lock_guard g(cs); return has && !got && tries < 4; }
    // V rows: [[kind, hardware, type, name, value]]
    V sensors() { std::lock_guard g(cs); return rows; } double when() { std::lock_guard g(cs); return got; } QString board() { std::lock_guard g(cs); return boardName; } int cpuLimit() { std::lock_guard g(cs); return limit; }
    Card::Now gpu() { std::lock_guard g(cs); return steady() - cardAt < 6 ? card : Card::Now(); } QString gpuName() { std::lock_guard g(cs); return cardName; } QString gpuType() { std::lock_guard g(cs); return cardType; }
    void take(const QByteArray& l) {
        auto nums = [&](int from) { std::vector<double> v; for (auto& x : l.mid(from).split(' ')) if (!x.isEmpty()) v.push_back(x == "nan" ? NAN : x.toDouble()); v.resize(8, NAN); return v; };
        std::lock_guard g(cs);
        if (l.startsWith("s|")) { auto p = l.split('|'); if (p.size() == 6) next.push(V::list({QString::fromUtf8(p[1]), QString::fromUtf8(p[2]), QString::fromUtf8(p[3]), QString::fromUtf8(p[4]), p[5].toDouble()})); }
        else if (l == "end") { rows = next; next = V::list(); got = wall(); }
        else if (l.startsWith("gpu ")) { auto v = nums(4); card = {v[0], v[1], v[2], v[3], v[4], v[5], NAN, v[6], -1, -1, {}}; cardAt = steady(); }
        else if (l.startsWith("name gpu ")) cardName = QString::fromUtf8(l.mid(9)).toLower(); else if (l.startsWith("type gpu ")) cardType = QString::fromUtf8(l.mid(9)); else if (l.startsWith("board ")) boardName = QString::fromUtf8(l.mid(6)); else if (l.startsWith("limit ")) limit = l.mid(6).toInt(); else if (l.startsWith("error ")) Log::error("sensor library", QString::fromUtf8(l.mid(6)));
    }
private:
    std::mutex cs, run; Child c; int has = 0, tries = 0, limit = 0; double tGpu = 0, tAll = 0, began = 0, got = 0, cardAt = -1e9; V rows = V::list(), next = V::list(); Card::Now card; QString cardName, cardType, boardName;
};

// ---- the frames of the program in front: what Windows itself tells (native/core/sensors.h), the rules of lmonitor/engine/fps.py
struct Fps {
    static constexpr double ALIVE = 5; struct Cur { DWORD pid = 0; QString name; explicit operator bool() const { return pid; } }; struct Snap { double fps, avg, low, ms; };
    Fps() { f.init(); } ~Fps() { stop(); }
    bool alive() { return f.on; }
    bool start() { std::lock_guard g(cs); return f.on || f.open(); } void stop() { std::lock_guard g(cs); if (f.on) f.close(); }
    Cur current() { DWORD p = core::front(); if (!f.on || !f.draws(p, ALIVE)) return {}; QString n = name(p); return n.isEmpty() || Programs::noGame(n.toLower()) ? Cur() : Cur{p, n}; }
    bool recent(DWORD pid, double within) { return f.draws(pid, within); }
    // the one in front when it draws steadily; when something else is in front for a moment, the game that was there before, while it goes on drawing
    DWORD target() {
        std::lock_guard g(cs); DWORD p = core::front(); auto lives = [&](DWORD x) { return x && f.draws(x, ALIVE); }; if (lives(p) && !Programs::noGame(name(p).toLower())) { bool b = busy(p); if (p != aim && b) { before = aim; aim = p; } if (p == aim) { if (b || !before || before == p || !lives(before) || !busy(before)) return p; aim = before; before = 0; } } return lives(aim) ? aim : 0;
    }
    std::optional<Snap> snapshot() { if (!f.on) return {}; f.flush(); DWORD p = target(); Snap s; if (!p || !f.read(p, s.fps, s.avg, s.low, s.ms)) return {}; return s; }
    std::optional<std::pair<double, double>> stats(double since) { if (!f.on) return {}; f.flush(); DWORD p = target(); Snap s; if (!p || !f.read(p, s.fps, s.avg, s.low, s.ms)) return {}; return std::make_pair(s.fps, f.worst(p, core::secs() - (steady() - since))); }      // FPS, the longest frame since then
    QString name(DWORD pid) { std::lock_guard g(names); auto i = known.find(pid); if (i != known.end() && i->second > steady() - 60) return i->first; if (known.size() > 300) known.clear(); QString n = Programs::base(Programs::path(pid)); known[pid] = {n, steady()}; return n; }
    core::Frames f;
private:
    bool busy(DWORD p) { float w[8]; double t = core::secs() - 2; return f.since(p, t, w, 8) >= 5; }
    std::mutex names; std::recursive_mutex cs; QHash<DWORD, std::pair<QString, double>> known; DWORD aim = 0, before = 0;
};
