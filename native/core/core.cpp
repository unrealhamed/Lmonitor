// LmonitorCore: the part of Lmonitor that is always on, in plain C++ (Win32 + GDI+, no Qt): the icon beside the clock, the overlay bar,
// the sensors, FPS, the recording of every game and the warnings. The window (Lmonitor.exe --window) is a program of its own: it is
// started from here and leaves the memory completely when it is closed. Both share the files in %APPDATA%\Lmonitor. Read only: nothing of
// the PC or of a game is changed.
//   LmonitorCore.exe [--startup] [/data DIR] [/window "COMMAND"] [/log FILE] [/quiet] [/for N] [/shot FILE] [/fake] [/sample] [/old] [/hard] [/helper] [/parts] [/quit]
//   started again: the window opens. --startup: started by Windows, no window. The rest is for tests:
//   /data: that folder instead of %APPDATA%. /window: the command that opens the window. /log: the readings and the program's own cost, once a second.
//   /quiet: the bar is made and handed to Windows, but invisible. /for: ends after N seconds. /shot: FILE.0 / FILE.1 = the picture of the bar and of the graphs (width, height, pixels).
//   /sample: always the same readings (the Overlay page's own sample numbers), to compare the pictures with the app's.
//   /old: the older way to the screen (UpdateLayeredWindow). /hard: with the graphics card's own driver (50 MB more) instead of Windows' software one.
//   /helper: everything through LmonitorSensors.exe, as on a PC with other hardware.
//   /rate MS: how often the bar is read while a game draws. /stream: the older way over a game: lines slide and a picture goes out with every beat of the display (/nostream: slides, no extra pictures). /only60: the stream at 60 a second at most. /steady: /fake with even 60 FPS.
//   /parts: every 30 s another part of the program rests, in a shuffled order: 0 none, 1 the overlay, 2 the sensors, 3 both, 4 also the recording. With /log: which one costs a game frames? /phase N: only that one, all the time.
//   /fans N: the sample with N fans. /replay FILE: readings from a file instead of the hardware (struct Replay); The game is then always this program, whatever window is in front. /name X: several of them side by side. /texts FILE: writes what each picture of an overlay says (tools/verify).
//   /fake: made-up frames of the program in front (without administrator). /quit: ends the one that runs.
#include <winsock2.h>
#include <windows.h>
#include <shellapi.h>
#include <initializer_list>
#include <stdio.h>
#include "change.h"
#include "present.h"
#include "phone.h"
#include "menu.h"
#include <psapi.h>

__asm__(".section .rdata,\"dr\"\n.globl msr_bin\nmsr_bin:\n.incbin \"IntelMSR.bin\"\n.globl msr_end\nmsr_end:\n.byte 0\n.text\n");
extern "C" const BYTE msr_bin[], msr_end[];
static Frames frames; static Gpu gpu; static Processor chip; static Fans fans; static Net net; static Helper helper; static Store store; static bool helperAll = false; static Alerts alerts; static Look look; static FILE* logf_ = 0; static char cpuName[80] = ""; static bool laptop;
static HWND win; static HANDLE wake, worker, pacer, uiThread, moving, evKey, evLook, evPlace, evShow, evSlow, evLast, evPair, evQuit, evOpen, evBye, evForget, evChanged, evSmall, evPhone, evWish; static CRITICAL_SECTION view;      // win: takes the messages, never seen; view: the look and the scenes that wait to be drawn
static volatile bool stop_ = false, markWanted = false, dark = false, resting = false, blocked = false, playing = false, recPaused = false, drawing = false;      // dark: the screen is off; drawing: the program in front draws as a game does; resting: and until 1.5 s after it is back; blocked: a mandatory update waits
#ifndef CORE_VERSION
#define CORE_VERSION "0"
#endif
 static volatile int warned = -1; static volatile LONG beatWaits = 0; static bool quiet, fake, tests, sample, parts; static int only = -1, sampleFans = 2, rate = 0; static bool steady, stream = true, full = true, always = false; static volatile bool lines = false;      /* lines: a look with a sliding line is on */ static volatile LONG pictures = 0; /* rate: ms between two readings of the bar in a game; pictures: sent to the screen since the last line of /log */ static wchar_t* shotTo = 0; static int lasts = 0;
static wchar_t devName[24] = L"Dev"; static wchar_t dir[MAX_PATH], cfg[MAX_PATH], command[2 * MAX_PATH], gameNow[MAX_PATH] = L"";
enum { DRAW = WM_APP, WARN, TRAY, BEAT, BLOCK, STEER };
static Phone phone; static volatile double warnedAt = 0;
// /replay FILE: made-up or recorded readings instead of the hardware's, a line a second, the last one stays ("-" = that sensor gives nothing). Only for tests (/data).
struct Replay {
    enum { C_USE, C_TEMP, C_POW, C_CLK, G_USE, G_TEMP, G_HOT, G_POW, G_CLK, VRAM, VRAM_TOTAL, RAM, FAN1, FAN2, MS, N }; float (*row)[N] = 0; int n = 0; double t0 = 0;
    bool open(const wchar_t* path) { FILE* f = _wfopen(path, L"r"); if (!f) return false; char ln[600]; row = (float(*)[N])calloc(20000, sizeof *row); while (n < 20000 && fgets(ln, sizeof ln, f)) { char* p = strtok(ln, " \r\n"); int i = 0; for (; p && i < N; ++i, p = strtok(0, " \r\n")) row[n][i] = *p == '-' ? NAN : (float)atof(p); if (i == N) ++n; } fclose(f); t0 = secs(); return n > 0; }
    const float* now() const { int i = int(secs() - t0); return row[i < n ? i : n - 1]; }
    void take(Gpu& g) const { const float* q = now(); g.use = q[G_USE]; g.temp = q[G_TEMP]; g.hot = q[G_HOT]; g.watt = q[G_POW]; g.clk = q[G_CLK]; g.used = q[VRAM]; g.total = q[VRAM_TOTAL]; }
    void take(Processor& c) const { const float* q = now(); c.temp = q[C_TEMP]; c.watt = q[C_POW]; c.clk = q[C_CLK]; }
    void take(FanList& f) const { const float* q = now(); f.n = 0; if (isfinite(q[FAN1])) f.add(L"CPU fan", q[FAN1]); if (isfinite(q[FAN2])) f.add(L"GPU fan", q[FAN2]); }
    void take(MEMORYSTATUSEX& m) const { m.dwMemoryLoad = DWORD(now()[RAM] + .5); m.ullAvailPhys = ULONG64(m.ullTotalPhys * (1 - now()[RAM] / 100.0)); }
} static replay; static bool norec = false;      // /norec: no recording, to measure what it costs
static FILE* textsTo = 0;      // /texts FILE: what each new picture of an overlay says
static const wchar_t* named(const wchar_t* what) { static wchar_t b[4][64]; static int i; wchar_t* s = b[i++ & 3]; _snwprintf(s, 63, L"Local\\Lmonitor%ls%ls", what, tests ? devName : L""); return s; }
// the processor's readings for the window (lmonitor/core.py processor()): it need not open the sensor library before its first picture
static void publish(const Processor& c) {
    static double* p = 0; static bool tried = false;
    if (!tried) { tried = true; if (HANDLE m = CreateFileMappingW(INVALID_HANDLE_VALUE, 0, PAGE_READWRITE, 0, 32, named(L"Read"))) p = (double*)MapViewOfFile(m, FILE_MAP_WRITE, 0, 0, 32); }
    if (p) { p[1] = c.temp; p[2] = c.watt; p[3] = c.clk; p[0] = epoch(); }
}
static double spent(HANDLE t) { FILETIME a, b, k, u; return GetThreadTimes(t, &a, &b, &k, &u) ? (ft(k) + ft(u)) / 1e4 : 0; }
static bool window_open() { HANDLE m = OpenMutexW(SYNCHRONIZE, FALSE, named(L"Window")); if (m) CloseHandle(m); return m != 0; }

// ---- the settings file: read again when it changed; written here only while no window is open (then the window does it)
static volatile bool newLook = false;           // the overlays are made again at once, not with their next reading
static void take_settings(bool now) {
    static FILETIME was = {}; WIN32_FILE_ATTRIBUTE_DATA a = {}; GetFileAttributesExW(cfg, GetFileExInfoStandard, &a);
    if (!now && !CompareFileTime(&a.ftLastWriteTime, &was)) return; was = a.ftLastWriteTime; char* t = load(cfg); if (!t && a.ftLastWriteTime.dwHighDateTime) { Sleep(50); t = load(cfg); }
    Look n; n.read(t, gameNow, alerts, cpuName, gpu.name); bool wait = t && update_waits(Json{Json::ws(t)}.get("mandatory_manifest"), CORE_VERSION); free(t); if (wait != blocked) { blocked = wait; if (wait) PostMessageW(win, BLOCK, 0, 0); } EnterCriticalSection(&view); look = n; LeaveCriticalSection(&view); newLook = true; SetEvent(wake);
}
static void change(int what) {                  // the overlay's key, the key of the next look, or a wish of the phone
    if (window_open()) {                        // the window keeps the settings
        if (what > Change::NEXT) { Buf b; if (what >= Change::WEAR) b.f("{\"look\": \"%s\"}", Phone::look_key(what - Change::WEAR)); else b.f("{\"on\": %s}", what == Change::ON ? "true" : "false"); wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\phone_wish.json", dir); write_whole(p, b); b.free_(); }
        SetEvent(what > Change::NEXT ? evWish : what == Change::NEXT ? evLook : evKey); return;
    }
    char* t = load(cfg); Buf b; if (t && Change::make(t, gameNow, what, b)) write_whole(cfg, b); free(t); b.free_(); SetEvent(wake);
}

// ---- the warnings are kept for the window (the Hardware page shows the last ones)
static void keep_warning(int i) {
    static const char* key[] = {"cpu_hot", "gpu_hot", "gpu_throttle", "cpu_jump", "gpu_jump", "vram_full", "ram_full", "disk_full", "batt_worn", "fps_drop"}; static struct { int i; double t; } last[20]; static int n = 0;
    memmove(last + 1, last, sizeof last - sizeof *last); last[0] = {i, epoch()}; if (n < 20) ++n;
    Buf b; b.add("["); for (int k = 0; k < n; ++k) b.f("%s[\"%s\", %.1f]", k ? ", " : "", key[last[k].i], last[k].t); b.add("]"); wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\core_alerts.json", dir); write_whole(p, b); b.free_();
}

static volatile LONG beats; static volatile double gapMost;
// ---- an overlay on the screen: the bar (Simple, Custom, Dashboard) or the graphs
struct Over {
    HWND h = 0; Layer lay; Screen out; Scene *next = 0, *spare = 0; volatile bool want = false, fresh = false; int state = 0, edge = 0; double r = 0, t = 0, born = -1; POINT rest = {}; bool grab = false, drag = false; POINT hold = {}; SIZE size = {1, 1}; int room = 1; Place place; int look = 0, wait = 0; bool swap = false;      // wait: beats until its first picture is on the screen; swap: it leaves so that another look can come in its place; state: 0 hidden, 1 comes in, 2 stands, 3 goes out
};
static Over over[2]; static bool oldWay = false;      // /old: UpdateLayeredWindow
static LRESULT CALLBACK shape(HWND, UINT, WPARAM, LPARAM);
static void make_window(Over& o, bool direct) {
    int i = &o == &over[1]; HWND was = o.h; o.out.close(); o.out.h = o.h = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST | (direct ? WS_EX_NOREDIRECTIONBITMAP : 0), L"LmonitorOverlay", i ? L"Lmonitor graph overlay" : L"Lmonitor overlay", WS_POPUP, 0, 0, 1, 1, 0, 0, GetModuleHandleW(0), 0);
    o.out.direct = direct; o.out.at = o.out.box = {}; o.out.nw = 0; if (direct) SetLayeredWindowAttributes(o.h, 0, 255, LWA_ALPHA); if (was) DestroyWindow(was);
}
static bool picture_rect(Over& o, RECT* r) { *r = {o.rest.x, o.rest.y, o.rest.x + o.size.cx, o.rest.y + o.size.cy}; return true; }      // (the window itself is a little wider)

// ---- the worker: the same rhythm as the app had (qt/bridge.py). A game draws: the bar's FPS 10 times a second, the graphs 8 times; the graphics card 2 - 4 times, the rest once.
static bool same(const Scene& a, const Scene& b) { return !a.np && !b.np && a.look == b.look && a.turn == b.turn && a.W == b.W && a.H == b.H && a.nt == b.nt && a.ns == b.ns && a.nr == b.nr && a.help == b.help && !memcmp(a.s, b.s, sizeof(Shape) * a.ns) && !memcmp(a.t, b.t, sizeof(Text) * a.nt) && !memcmp(a.r, b.r, sizeof(Ring) * a.nr); }
static void hand_over(Over& o, const Place& p) {      // the finished scene goes to the window's thread
    static Scene* sent[2] = {}; int i = &o == &over[1]; if (sent[i] && o.look == o.spare->look && !o.fresh && o.state == 2 && same(*o.spare, *sent[i]) && !memcmp(&p, &o.place, sizeof p)) return;
    if (textsTo) { const Scene& z = *o.spare; fprintf(textsTo, "%.3f %d %d", replay.row ? secs() - replay.t0 : secs(), i, z.look); for (int k = 0; k < z.nt; ++k) { char b[180]; b[WideCharToMultiByte(CP_UTF8, 0, z.t[k].s, -1, b, 179, 0, 0)] = 0; fprintf(textsTo, "|%s", b); } fprintf(textsTo, "\n"); fflush(textsTo); }
    EnterCriticalSection(&view); Scene* s = o.next; o.next = o.spare; o.spare = s; o.look = o.next->look; o.place = p; o.fresh = true; sent[i] = o.next; LeaveCriticalSection(&view);
    if (WaitForSingleObject(moving, 0) != WAIT_OBJECT_0) PostMessageW(win, DRAW, 0, 0);      // something moves: the next beat takes it
}
static double wave(double t, double sh) { return .5 * sin(6.3 * (1.3 * t + sh)) + .28 * sin(6.3 * (3.4 * t + 2.1 * sh)) + .14 * sin(6.3 * (8.7 * t + .7 * sh)) + .08 * sin(6.3 * (19.1 * t + sh)); }
// ---- what a phone sees (phone.h), once a second while one is there: the readings that are taken anyway, as text
struct Disks {                                  // free room and temperature of every drive, twice a minute
    struct D { int id; double free, temp; } d[12]; int n = 0; double at = -1e9;
    void poll(double now) {
        if (now - at < 30) return; at = now; n = 0; wchar_t p[] = L"C:\\", v[24];
        for (DWORD m = GetLogicalDrives(), i = 0; i < 26; ++i) {
            p[0] = wchar_t(L'A' + i); if (!(m >> i & 1) || GetDriveTypeW(p) != DRIVE_FIXED) continue; _snwprintf(v, 23, L"\\\\.\\%c:", p[0]); HANDLE h = CreateFileW(v, 0, 3, 0, OPEN_EXISTING, 0, 0); if (h == INVALID_HANDLE_VALUE) continue;
            STORAGE_DEVICE_NUMBER s = {}; DWORD k = 0; bool ok = DeviceIoControl(h, IOCTL_STORAGE_GET_DEVICE_NUMBER, 0, 0, &s, sizeof s, &k, 0); CloseHandle(h); ULARGE_INTEGER f; if (!ok || !GetDiskFreeSpaceExW(p, 0, 0, &f)) continue;
            int q = 0; while (q < n && d[q].id != int(s.DeviceNumber)) ++q; if (q == n) { if (n == 12) continue; d[n++] = {int(s.DeviceNumber), 0, heat(s.DeviceNumber)}; } d[q].free += f.QuadPart / 1073741824.0;
        }
    }
    static double heat(DWORD id) {              // Windows' own reading of the drive (DriveTemps in lmonitor/engine/sensors.py)
        wchar_t p[40]; _snwprintf(p, 39, L"\\\\.\\PhysicalDrive%lu", (unsigned long)id); HANDLE h = CreateFileW(p, 0, 3, 0, OPEN_EXISTING, 0, 0); if (h == INVALID_HANDLE_VALUE) return NAN; DWORD q[3] = {52, 0, 0}, k = 0; BYTE o[512] = {}; bool ok = DeviceIoControl(h, 0x2D1400, q, sizeof q, o, sizeof o, &k, 0); CloseHandle(h); if (!ok || k < 28) return NAN; short t = *(short*)(o + 26); return *(WORD*)(o + 12) && t > 0 && t < 120 ? t : NAN;
    }
};
static void phone_now(Recorder& rec, const Now& v, bool batt, const Look& L) {
    static Disks disks; static Buf b; disks.poll(secs()); b.n = 0; char u[MAX_PATH * 3]; double e = epoch(); auto one = [&](const char* k, double x, int d = 1) { b.f(", \"%s\": ", k); if (isfinite(x)) b.f("%.*f", d, x); else b.add("null"); };
    static char pc[64] = ""; if (!*pc) { wchar_t w[32] = L""; DWORD n = 32; GetComputerNameW(w, &n); utf8(w, pc, sizeof pc); } b.add("{\"pc\": "); b.str(pc); b.f(", \"t\": %.3f, \"fa\": %s, \"dark\": %s, \"accent\": \"%s\", \"ctl\": %s, \"calm\": %s", e, L.fa ? "true" : "false", L.darkUi ? "true" : "false", L.accent, L.phoneCtl ? "true" : "false", L.calm ? "true" : "false");
    const char* lk = L.graph || (L.hudOn && !L.on) ? "graph" : L.card ? "card" : L.simple ? "minimal" : "custom"; b.f(", \"overlay\": {\"on\": %s, \"look\": \"%s\", \"items\": [", L.on || L.hudOn ? "true" : "false", lk); { bool one_ = true; for (int i = 0; i < L.n; ++i) for (int q = 0; q < L.g[i].n; ++q) { b.f("%s\"%s\"", one_ ? "" : ", ", L.g[i].it[q]); one_ = false; } } b.add("]}, \"fps\": ");
    b.f("{\"reads\": %s", v.reads ? "true" : "false"); one("now", v.fps); one("avg", v.avg); one("low", v.low); one("ms", v.ms, 2); b.add("}, \"game\": ");
    if (rec.pid) { utf8(rec.name, u, sizeof u); b.str(u); b.f(", \"rec\": {\"secs\": %.1f, \"paused\": %s", fmax(0, (rec.paused ? rec.paused : e) - rec.start - rec.shift), rec.paused ? "true" : "false");
        static double of = 0, top = NAN; static int seen = 0; static bool card = false; if (of != rec.start || seen > rec.n) { of = rec.start; seen = 0; top = NAN; } for (; seen < rec.n; ++seen) { const float* r = rec.rows + Recorder::KEYS * seen; double c = r[Recorder::C_TEMP], g = r[Recorder::G_TEMP]; if (isfinite(c) && !(c <= top)) { top = c; card = false; } if (isfinite(g) && !(g <= top)) { top = g; card = true; } }
        one("top", top, 0); b.f(", \"topKind\": \"%s\", \"marks\": [", card ? "gpu" : "cpu"); for (int i = 0; i < rec.nMarks; ++i) { const Causes::Why& w = rec.whys[i]; b.f("%s{\"at\": %.1f, \"e\": %.1f, \"kind\": \"%s\", \"why\": \"%s\"", i ? ", " : "", rec.marks[i], rec.told[i], Causes::name(w.kind), w.why); one("low", w.low, 0); one("ref", w.ref, 0); int at = rec.n - 1; while (at > 0 && rec.at[at] - rec.start > rec.marks[i]) --at; one("cpu", at >= 0 ? rec.rows[Recorder::KEYS * at + Recorder::C_TEMP] : NAN, 0); b.add(", \"app\": "); b.str(w.app); b.add("}"); } b.add("]}"); }
    else { if (rec.stopped()) { DWORD n = MAX_PATH; wchar_t w[MAX_PATH]; if (exe_of(rec.skip, w, n)) { utf8(w, u, sizeof u); b.str(u); } else b.add("null"); b.add(", \"stopped\": true"); } else b.add("null"); b.add(", \"rec\": null"); }
    b.add(", \"cpu\": {\"_\": 0"); one("use", v.cpu, 0); one("temp", chip.temp, 0); one("clk", chip.clk, 0); one("pow", chip.watt); b.add("}, \"gpu\": {\"_\": 0"); one("use", gpu.use, 0); one("temp", gpu.temp, 0); one("hot", gpu.hot, 0); one("clk", gpu.clk, 0); one("pow", gpu.watt); one("used", gpu.used); one("total", gpu.total); b.add("}, \"ram\": {\"_\": 0");
    one("used", (v.m.ullTotalPhys - v.m.ullAvailPhys) / 1073741824.0); one("total", v.m.ullTotalPhys / 1073741824.0); b.add("}, \"fans\": ["); for (int i = 0; i < fans.n; ++i) { utf8(fans.f[i].name, u, sizeof u); b.add(i ? ", [" : "["); b.str(u); b.f(", %.0f]", isfinite(fans.f[i].rpm) ? fans.f[i].rpm : 0.0); }
    b.add("], \"drives\": {"); for (int i = 0; i < disks.n; ++i) { b.f("%s\"%d\": {\"_\": 0", i ? ", " : "", disks.d[i].id); one("free", disks.d[i].free, 0); one("temp", disks.d[i].temp, 0); b.add("}"); } b.add("}, \"battery\": ");
    SYSTEM_POWER_STATUS pw = {}; if (GetSystemPowerStatus(&pw) && !(pw.BatteryFlag & 128) && pw.BatteryLifePercent <= 100) { b.f("{\"pct\": %d, \"plugged\": %s}", pw.BatteryLifePercent, pw.ACLineStatus == 1 ? "true" : "false"); } else b.add("null");
    b.f(", \"warn\": [%d, %.1f], \"ver\": \"%s\", \"live\": %d, \"es\": %lld}", warned, warnedAt, CORE_VERSION, phone.guard.live, phone.guard.told); (void)batt; EnterCriticalSection(&phone.cs); phone.now.n = 0; phone.now.add(b.p, b.n); phone.madeAt = secs(); LeaveCriticalSection(&phone.cs);
}
static void phone_past(Recorder& rec, const Now& v, bool turning) {      // one reading more for the lines on the phone: nothing is read for it
    double fan = NAN; for (int i = 0; turning && i < fans.n; ++i) if (!(fans.f[i].rpm <= fan)) fan = fans.f[i].rpm; bool on = rec.pid && !rec.paused, plays = rec.pid || rec.stopped(); double e = epoch();
    double x[Past::COLS] = {plays ? v.fps : NAN, plays ? v.low : NAN, plays ? v.ms : NAN, chip.temp, v.cpu, chip.watt, gpu.temp, gpu.hot, gpu.use, gpu.watt, fan, on ? e - rec.start - rec.shift : NAN}; EnterCriticalSection(&phone.cs); phone.past.add(e, x); LeaveCriticalSection(&phone.cs);
}
static void phone_guard(Recorder& rec, const Now& v) {      // what a closed app is told (guard.h): from what is read anyway, and how much comes in over the network
    Guard::In n; n.t = secs(); n.game = rec.pid != 0; n.paused = rec.pid && rec.paused; if (rec.pid) n.played = fmax(0, (rec.paused ? rec.paused : epoch()) - rec.start - rec.shift); n.fps = v.fps; n.cpu = chip.temp; n.gpu = gpu.temp;
    net.poll(); n.down = net.down; SYSTEM_POWER_STATUS p = {}; if (GetSystemPowerStatus(&p) && !(p.BatteryFlag & 128) && p.BatteryLifePercent <= 100) { n.pct = p.BatteryLifePercent; n.plugged = p.ACLineStatus == 1; }
    if (tests) { wchar_t w[MAX_PATH]; if (char* t = load(phone.file(L"phone_try.txt", w))) { Json j{Json::ws(t)}; n.down = j.get("down").num(n.down); n.pct = int(j.get("pct").num(n.pct)); n.plugged = j.get("plugged").yes(n.plugged); n.cpu = j.get("cpu").num(n.cpu); free(t); } }
    EnterCriticalSection(&phone.cs); phone.guard.step(n); LeaveCriticalSection(&phone.cs);
}
static DWORD WINAPI work(void*) {
    static Meter meter; { wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\netmeter.db", dir); meter.init(p); } double tNet = 0, tBatt = 0;
    Recorder& rec = *new Recorder(frames, gpu, chip, store); Looks& looks = *new Looks(look, gpu, chip, fans); Load load_, all, fast; Now v = {}; v.fps = v.avg = v.low = v.ms = v.down = v.up = NAN; load_.read(); all.read(); fast.read(); Calm calm; Points trail; double raw = NAN, fastWas = NAN; bool batt = laptop;
    _snwprintf(rec.keepAt, MAX_PATH - 1, L"%ls\\core_last.bin", dir); rec.keep(false); { HANDLE tk = 0; TOKEN_ELEVATION el = {}; DWORD z = 0; if (OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &tk)) { GetTokenInformation(tk, TokenElevation, &el, sizeof el, &z); CloseHandle(tk); } rec.more = el.TokenIsElevated && !fake && !sample; }
    double tPhone = 0, tPast = 0, tGuard = 0, tGpu = 0, tCpu = 0, tSys = 0, tRec = 0, tLog = 0, tAlert = 0, tLook = 0, tCfg = 0, tBar = 0, tHud = 0, tFast = 0, tFan = 0, tHudWas = 0; wchar_t nm[MAX_PATH]; DWORD follow = 0, calmOf = 0;
    for (auto& o : over) { o.next = (Scene*)calloc(1, sizeof(Scene)); o.spare = (Scene*)calloc(1, sizeof(Scene)); }
    while (!stop_) {
        double t = secs(); DWORD f = front(); bool game = false, rt;
        if (t - tCfg >= .45) { tCfg = t; const wchar_t* g = rec.pid ? rec.name : L""; bool other = wcscmp(g, gameNow); if (other) wcscpy(gameNow, g); take_settings(other && look.profiles); }
        static bool newHud = true; if (newLook) { newLook = false; newHud = true; tBar = tHud = -1e9; }
        if (WaitForSingleObject(evForget, 0) == WAIT_OBJECT_0) { rec.forget(); meter.nw = 0; }
        if (t - tNet >= 60 || !tNet) { tNet = t; meter.tick(epoch(), window_open() ? 60 : 300); }      // (the window reads the file: a minute old at most)
        if (laptop && (t - tBatt >= 6 * 3600 || !tBatt)) { tBatt = t; alerts.health = battery_health(); }
        phone.hush = rec.safe; playing = phone.playing = rec.pid != 0 || rec.stopped(); recPaused = rec.pid && rec.paused; bool tel = phone.active(), guards = phone.want && (tel || phone.watched()); if (resting && !rec.pid && !guards) { over[0].want = over[1].want = false; WaitForSingleObject(wake, 2000); continue; }      // a dark screen and no game: nothing is read
        static int phase = 0; static double turn = 0; if (parts && playing && t >= turn) { static int bag[5], left = 0; static unsigned seed = GetTickCount(); if (!left) { for (int i = 0; i < 5; ++i) bag[i] = i; left = 5; } seed = seed * 1103515245u + 12345u; int i = (seed >> 16) % left; phase = bag[i]; bag[i] = bag[--left]; turn = t + 30; } if (!playing) phase = 0; if (only >= 0) phase = only;
        bool rests = phase >= 2;      // (/parts: the sensors)
        Look& L = look; bool may = !blocked && !resting && phase != 1 && phase < 3, bar = L.on && may, hud = L.hudOn && may, shown = bar || hud; rt = hud && !L.hudSecs; rec.overlay = shown;
        // Another overlay on: what is read for it is kept for the graphs too, so their lines go on when they come back (they came back in pieces, user 2026-12-31). Nothing more is
        // read for that. What was not read for a while (no overlay at all, the fans) begins anew: a line never stands there with a hole in it.
        static bool hudWas = false; if (hud && !hudWas && !sample) { for (auto& H : looks.hist) if (H.n && t - H.at(H.n - 1).t > (L.hudSecs ? 3.5 : 2.5)) H.n = 0; fastWas = NAN; if (t - tHudWas > 2) tHudWas = t - .2; } hudWas = hud;
        if (f != follow && t - tLook >= .5) {
            tLook = t; if (rec.game(f, nm)) follow = f;
            bool ac = L.careful && exe_of(f, nm, MAX_PATH) && listed(nm, ANTICHEAT); if (ac && !rec.safe) { rec.safe = true; chip.close(); helper.want(0, 1); }      // safe mode, as in the app: the driver is let go, other programs are not looked at
        }
        if (follow && frames.on) { if (shown || tel) frames.flush(); double q[4], ms; game = frames.read(follow, q[0], q[2], q[3], ms); if (game) { q[1] = q[0]; if (follow != calmOf) { calm = Calm{}; calmOf = follow; } calm.read(q, t); raw = q[0]; v.fps = calm.shown[0]; v.avg = calm.shown[2]; v.low = calm.shown[3]; v.ms = 1000 / calm.shown[1]; } }
        if (!game) { v.fps = v.avg = v.low = v.ms = raw = NAN; calmOf = 0; } v.game = game; v.reads = frames.on; if (game && !drawing) SetEvent(moving); drawing = game;
        bool page = !game && window_open(); double slow = shown || page || tel ? 1.0 : game ? 2.0 : 3.5, quick = rt ? .25 : game && bar ? .5 : slow;
        // the parts the core cannot read itself: the helper, only for those and only while they are wanted
        bool fansOn = tel || (bar && L.shows("fans") && !L.card) || (hud && L.draws("fans")); static double asked = 0; if (t - asked >= .9) { asked = t; int w = 0; if (!rec.safe && !sample && !replay.row) { if (!gpu.dev || helperAll) w |= Helper::GPU; if ((chip.foreign && rec.more) || helperAll) w |= Helper::CPU; if (fansOn && (!(fans.asus && laptop) || helperAll)) w |= Helper::FANS; } helper.want(w, quick); if (helper.named) { helper.named = false; helper.take(gpu); take_settings(true); } }
        if (!rests && t - tGpu >= quick - .03) { tGpu = t; if (replay.row) replay.take(gpu); else if (helper.has & Helper::GPU) helper.take(gpu); else gpu.poll(); if (shown) { looks.hist[Looks::G_TEMP].add(t, gpu.temp); looks.hist[Looks::G_USE].add(t, gpu.use); looks.hist[Looks::G_POW].add(t, gpu.watt); } }
        if (!rests && t - tCpu >= slow - .03) { tCpu = t; if (replay.row) replay.take(chip); else if (helper.has & Helper::CPU) helper.take(chip); else chip.poll(); publish(chip); if (shown) { looks.hist[Looks::C_TEMP].add(t, chip.temp); looks.hist[Looks::C_POW].add(t, chip.watt); } }
        if (fansOn && !rests && t - tFan >= .97) { tFan = t; if (replay.row) replay.take((FanList&)fans); else if (!(helper.has & Helper::FANS) || (!helper.take((FanList&)fans) && t - helper.began > 10)) fans.poll(); if (shown) for (int i = 0; i < fans.n; ++i) looks.hist[Looks::FAN1 + i].add(t, fans.f[i].rpm); }
        if (t - tSys >= (game && shown ? .5 : slow) - .03) { tSys = t; v.cpu = load_.read(); v.m.dwLength = sizeof v.m; GlobalMemoryStatusEx(&v.m); if (replay.row) { v.cpu = replay.now()[Replay::C_USE]; replay.take(v.m); } if (bar && !hud) { looks.hist[Looks::C_USE].add(t, v.cpu); looks.hist[Looks::R_USE].add(t, Looks::memUse(v)); if (game && !sample) { looks.hist[Looks::FPS].add(t, raw); looks.hist[Looks::FT].add(t, frames.worst(follow, tHudWas)); tHudWas = t; } } if (bar && !L.card && (L.shows("n_down") || L.shows("n_up"))) { net.poll(); v.down = net.down; v.up = net.up; } }
        if (hud && t - tFast >= (rt ? .22 : .97)) { tFast = t; double x = fast.read(); if (replay.row) x = replay.now()[Replay::C_USE]; looks.hist[Looks::C_USE].add(t, isfinite(fastWas) && rt ? (x + fastWas) / 2 : x); fastWas = x; MEMORYSTATUSEX m = {sizeof m}; GlobalMemoryStatusEx(&m); if (replay.row) replay.take(m); looks.hist[Looks::R_USE].add(t, 100.0 * (m.ullTotalPhys - m.ullAvailPhys) / m.ullTotalPhys); }
        if (t - tAlert >= (shown ? 1.0 : slow) - .03) { tAlert = t; int w = alerts.check(epoch(), chip.temp, replay.row ? replay.now()[Replay::C_USE] : all.read(), gpu, v.m.dwMemoryLoad, game && f == follow ? raw : NAN); if (w >= 0) { warned = w; warnedAt = epoch(); keep_warning(w); PostMessageW(win, WARN, 0, 0); } }
        if (t - tRec >= 1.97 && !sample && !norec && (phase != 4 || !rec.pid)) { tRec = t; rec.step(); }
        if (markWanted) { markWanted = false; rec.mark(); }
        if (LONG q = phone.todo ? InterlockedExchange(&phone.todo, 0) : 0) { if (q & Phone::MARK) rec.mark(); if (q & Phone::PAUSE) rec.pause(); if (q & Phone::RESUME) rec.resume(); if (q & Phone::STOP) rec.stop(); tPhone = -1e9; }
        if (phone.want && t - tPast >= .97) { tPast = t; phone_past(rec, v, fansOn); if (tel) tPhone = -1e9; }
        if (guards && t - tGuard >= .97) { tGuard = t; phone_guard(rec, v); }
        if (tel && t - tPhone >= .97) { tPhone = t; phone_now(rec, v, batt, L); }
        // Each new picture of an overlay makes a display with a variable refresh rate (G-SYNC, FreeSync) show a frame of the game too early or too late: the game says
        // 60 even FPS and looks laggy (measured, screen_test.py; seen in God of War). A picture now and then does it; an even stream with the display's beat does not.
        // But every such picture makes Windows put the game and the overlay together anew: 20 % of a processor core in dwm.exe beside God of War, and the game drops
        // frames where a scene changes (2026-12-29; without the stream 0.3 %, as without an overlay). So over a game every look changes all it shows together, once a second,
        // and sends nothing in between: the lines and rings of the dashboard and the graphs are read as finely as before, but step instead of slide (Scene::calm).
        bool beside = game || (follow && f == follow);      // also while the game stands on one picture (loading): that is no reason for more pictures
        bool slides = !beside || sample || always; lines = game && always && ((bar && (L.card || L.graph)) || hud); double every = beside ? rate ? rate / 1000.0 : always && !oldWay ? .1 : 1.0 : fmax(.5, L.refresh);
        if (sample) {                           // OverlaySample: one moment of a game, always the same
            v.game = v.reads = true; v.fps = 144; v.avg = 139; v.low = 118; v.ms = 6.9; v.cpu = 35; v.down = 1.2 * 1048576; v.up = 180 * 1024; gpu.use = 62; gpu.temp = 68; gpu.hot = 79; gpu.watt = 115; gpu.clk = 2310; gpu.used = 5.9; gpu.total = 12; chip.temp = 71; chip.watt = 58; chip.clk = 4200; fans.n = 0; fans.add(L"CPU fan", 2400); fans.add(L"GPU fan", 2700); for (int i = 2; i < sampleFans; ++i) { wchar_t nm[24]; _snwprintf(nm, 23, L"Fan #%d", i); fans.add(nm, 900 + 150 * i); } if (sampleFans == 1) fans.n = 1;
            v.m.ullTotalPhys = 32ull << 30; v.m.ullAvailPhys = ULONG64(22.2 * 1073741824.0); double all_ = 0; static float ms[600]; int n = 0; while (all_ < 2400) { double q = all_ / 2400, x = 6.9 + 1.4 * wave(q * 1.6, .3) + (n % 3 == 0 ? .35 : -.15) + (n == 96 || n == 97 || n == 214 ? 4.2 : 0); ms[n++] = (float)x; all_ += x; } trail.n = 0; double at = t - all_ / 1000; for (int i = 0; i < n; ++i) { at += ms[i] / 1000; trail.add(at, ms[i]); }
            static const float mid[] = {144, 6.9f, 68, 71, 62, 35, 31, 115, 58, 2400, 2700}, sw[] = {13, 1.1f, 4, 8, 12, 12, 2, 14, 10, 160, 190}, ord[] = {0, 0, 2, 4, 5, 6, 7, 8, 9, 10, 11}; for (int k = 11; k < Looks::SERIES; ++k) { looks.hist[k].n = 0; if (k - Looks::FAN1 < fans.n) for (int i = 0; i < 48; ++i) looks.hist[k].add(t - (47 - i) * .125 - 1.35, fans.f[k - Looks::FAN1].rpm + 60 * wave(i / 47.0, k * .1)); }
            for (int k = 0; k < 11; ++k) { looks.hist[k].n = 0; double sh = .17 * (1 + ord[k]), end = wave(1, sh); for (int i = 0; i < 48; ++i) { double q = i / 47.0, w = wave(q, sh) - end; if (k < 2) w -= 1.6 * exp(-pow((q - .58) / .018, 2)); looks.hist[k].add(t - (47 - i) * .125 - (k == Looks::C_TEMP || k == Looks::C_POW || k >= Looks::FAN1 ? 1.35 : .25), mid[k] + sw[k] * (k == 1 ? -w : w)); } }
        } else if (game && bar && (L.card || L.graph)) frames.trail(follow, 2.6, trail); else trail.n = 0;
        if (bar && t - tBar >= every - .02) { tBar = t; if (L.card) looks.card(v, trail, t, *over[0].spare); else looks.bar(v, alerts, trail, t, *over[0].spare); if (!slides) over[0].spare->calm = true; hand_over(over[0], L.bar); }
        double hp = rt ? game ? .125 : .25 : 1;
        if (hud && (t - tHud >= hp - .02 || (game && tBar == t))) { if (game && !sample) { looks.hist[Looks::FPS].add(t, raw); looks.hist[Looks::FT].add(t, frames.worst(follow, tHudWas)); } tHudWas = t; tHud = t; static double drawn = 0; if (slides || newHud || tBar == t || (!bar && t - drawn >= every - .02)) { newHud = false; drawn = t; looks.hud(v, t, batt, game, *over[1].spare); if (!slides) over[1].spare->calm = true; hand_over(over[1], L.hud); } }      // (with the bar on: in the same moment as its numbers)
        if (over[0].want != bar || over[1].want != hud) { over[0].want = bar; over[1].want = hud; PostMessageW(win, DRAW, 0, 0); }
#ifdef LAG_LOG                                  // a build for finding out what costs a real game frames (tools/build_core.py): core.log beside the settings, only while a game is recorded
        if (!tests && rec.pid && !logf_) { wchar_t p[MAX_PATH], q[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\core.log", dir); _snwprintf(q, MAX_PATH - 1, L"%ls\\core_before.log", dir); WIN32_FILE_ATTRIBUTE_DATA a = {}; if (GetFileAttributesExW(p, GetFileExInfoStandard, &a) && a.nFileSizeLow > 8000000) MoveFileExW(p, q, MOVEFILE_REPLACE_EXISTING); logf_ = _wfopen(p, L"a"); if (logf_) setvbuf(logf_, 0, _IOFBF, 1 << 15); }
        if (!tests && !rec.pid && logf_) { fclose(logf_); logf_ = 0; }
#endif
        if (logf_ && t - tLog >= .97) {
            tLog = t; PROCESS_MEMORY_COUNTERS_EX m = {}; m.cb = sizeof m; GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS*)&m, sizeof m); FILETIME x, k, u; GetProcessTimes(GetCurrentProcess(), &x, &x, &k, &u);
            static double seen = 0; static float w[Frames::RING]; int nw = follow ? frames.since(follow, seen, w, Frames::RING) : 0, late = 0; float slowest = 0; if (nw > 10) { static float o[Frames::RING]; memcpy(o, w, nw * sizeof *w); qsort(o, nw, sizeof *o, [](const void* a, const void* b) { float x = *(float*)a, y = *(float*)b; return x < y ? -1 : x > y; }); for (int i = 0; i < nw; ++i) late += w[i] > 1.5f * o[nw / 2]; slowest = o[nw - 1]; }
            fprintf(logf_, "phase %d late %d of %d slowest %.1f ", phase, late, nw, slowest);
            fprintf(logf_, "%.3f fps %.1f low %.1f g_use %.0f g_temp %.0f c_use %.0f c_temp %.0f c_pow %.1f c_clk %.0f ram %u | bar %d hud %d look %d game %ls private %.1f working %.1f cpu_ms %.1f events %llu etw %u pawn %lx rec %d save_ms %.1f db %d row %lld ui_ms %.0f work_ms %.0f beats %ld gap_ms %.0f way %d gfx %lx sent %.3f pics %ld\n", epoch(), v.fps, v.low, gpu.use, gpu.temp, v.cpu, chip.temp, chip.watt, chip.clk,
                (unsigned)v.m.dwMemoryLoad, over[0].state, over[1].state, over[0].look, *gameNow ? gameNow : L"-", m.PrivateUsage / 1048576.0, m.WorkingSetSize / 1048576.0, (ft(k) + ft(u)) / 1e4, frames.events, frames.error, (unsigned long)chip.error, rec.pid ? rec.n : -1, rec.saveMs, store.error, rec.id, spent(uiThread), spent(GetCurrentThread()), (long)InterlockedExchange(&beats, 0), gapMost * 1000, over[0].out.direct, (unsigned long)gfx.error, sentAt, (long)InterlockedExchange(&pictures, 0)); gapMost = 0; if (tests) fflush(logf_);
        }
        double due = t + (shown ? .5 : tel ? 1.0 : rec.pid ? 2.0 : .5 * slow); if (bar) due = fmin(due, game && every > .9 ? t + .25 : tBar + every);      // (the FPS is still read 4 times a second: the number is their average)
        if (hud) due = fmin(due, tHud + hp); double left = due - secs(); HANDLE both[2] = {wake, evChanged}; if (WaitForMultipleObjects(2, both, FALSE, left > .005 ? DWORD(left * 1000) : 5) == WAIT_OBJECT_0 + 1) tCfg = -1e9;      // (the window has written new settings)
    }
    helper.want(0, 1); if (rec.pid) rec.finish(epoch()); meter.tick(epoch(), 0);
    return 0;
}
// ---- the beat: while something moves, a picture with every refresh of the screen, 60 a second at most (qt/pace.py)
static volatile bool sliding = false;           // a slide is short and the eye follows it: 48 pictures a second (every third of a 144 Hz screen) looked like steps (user 2026-12-31), so it takes every second one
static DWORD WINAPI pace(void*) {
    static auto flush = (HRESULT(WINAPI*)())GetProcAddress(LoadLibraryExW(L"dwmapi.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "DwmFlush"); double last = 0;
    while (!stop_) { WaitForSingleObject(moving, INFINITE); if (stop_) break; if (!flush || flush()) Sleep(15); double t = secs(); bool light = t - last < (sliding ? .0118 : .0145); if (light && !(stream && full && drawing && (lines || always))) continue; if (!light) last = t; if (!InterlockedExchange(&beatWaits, 1)) PostMessageW(win, BEAT, light, 0); }      // light: a beat of a faster game: nothing is drawn, only the stream goes on
    return 0;
}
static DWORD WINAPI pretend(void*) {            // /fake: an uneven 100 FPS of the program in front, a slow picture now and then
    double t = secs(); int i = 0; while (!stop_) { if (replay.row && !(replay.now()[Replay::MS] > 0)) { Sleep(20); t = secs(); continue; } double ms = replay.row ? replay.now()[Replay::MS] : steady ? 16.667 : 10 + 2 * sin(i * .11) + (i % 97 == 0 ? 25 : 0); ++i; t += ms / 1000; double w = t - secs(); if (w > 0) Sleep(DWORD(w * 1000)); if (DWORD f = front()) frames.present(f, 1, t, true, 0); } return 0;
}

// Above the game, as in the app (qt/overlay.py): a full-screen game that is "always on top" too puts itself over the bar when it starts.
// Looked at 4 times a second; the order of the windows is changed only when something really lies over the bar.
static bool front_hides(Over& o) {
    HWND h = o.h, f = GetForegroundWindow(); RECT a, b; if (!f || f == h || !(GetWindowLongW(f, GWL_EXSTYLE) & WS_EX_TOPMOST)) return false;
    return GetWindowRect(f, &a) && picture_rect(o, &b) && a.left <= b.left && a.top <= b.top && a.right >= b.right && a.bottom >= b.bottom;
}
static bool covered(Over& o) {
    HWND h = o.h; RECT b, a, x; picture_rect(o, &b); int n = 0;
    for (HWND w = GetWindow(h, GW_HWNDPREV); w && n < 200; w = GetWindow(w, GW_HWNDPREV), ++n) if (w != over[0].h && w != over[1].h && IsWindowVisible(w) && GetWindowRect(w, &a) && IntersectRect(&x, &a, &b)) return true;
    return false;
}
static void raise_(HWND h) { SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE); }
static void stay_on_top() {
    static double front_ = 0, top[2] = {}; double t = secs(); if (t - front_ < .25) return; front_ = t;
    for (int i = 0; i < 2; ++i) if (over[i].state) { if (t - top[i] < 5 && !front_hides(over[i])) continue; top[i] = t; if (covered(over[i])) raise_(over[i].h); }
}

// ---- drawing and moving the overlays
static const double SLIDE = .42, SLIDE_OUT = .28;
static int family(int look) { return look == 5 ? 4 : look; }      // the dashboard with and without a game is one look
static POINT stands(Over& o) {                  // where it is right now: it comes in from the nearest edge of its screen, and leaves there
    POINT a = o.rest; if (o.r >= 1) return a; RECT s = o.place.scr; int w = o.size.cx, h = o.size.cy, d[4] = {int(a.x - s.left), int(s.right - a.x - w), int(a.y - s.top), int(s.bottom - a.y - h)}, m = 0; for (int i = 1; i < 4; ++i) if (d[i] < d[m]) m = i;
    POINT e = a; if (m == 0) e.x = s.left - w - 6; else if (m == 1) e.x = s.right + 6; else if (m == 2) e.y = s.top - h - 6; else e.y = s.bottom + 6; double q = 1 - pow(1 - (o.r < 0 ? 0 : o.r), o.state == 3 ? 2 : 3); return {LONG(e.x + (a.x - e.x) * q), LONG(e.y + (a.y - e.y) * q)};
}
static void frame_of(Over& o, Scene& s) {       // while the mouse can take it: an outline, and the whole window answers the mouse
    if (!o.grab) return; float x0 = 1e9f, y0 = 1e9f, x1 = 0, y1 = 0; for (int i = 0; i < s.ns; ++i) if (s.s[i].kind == GLASS) { x0 = fminf(x0, s.s[i].x); y0 = fminf(y0, s.s[i].y); x1 = fmaxf(x1, s.s[i].x + s.s[i].w); y1 = fmaxf(y1, s.s[i].y + s.s[i].h); }
    s.shape(BOX, 0, 0, s.W, s.H, 0, 0x01000000); double h = y1 - y0 + 6; s.shape(FRAME, x0 - 3, y0 - 3, x1 - x0 + 6, h, fmin(h / 2, 20), 0, 0xff4CC0DB, 2);
}
// for /log: pictures a second, the longest wait between two while something moved
static void lost() {                            // the graphics driver was started again, or there is none: once more, then the older way
    for (auto& q : over) q.out.close(); gfx.close(); if (logf_) fprintf(logf_, "present: %lx\n", (unsigned long)gfx.error); if (++gfx.fails > 3) { for (auto& q : over) make_window(q, false); } for (auto& q : over) { q.lay.stale = true; q.out.at = q.out.box = {}; }
}
static void step(bool beat) {
    double t = secs(); bool more = false; HMONITOR held = 0; static double lastBeat = 0; static bool went = false; if (beat) { ++beats; if (went && t - lastBeat > gapMost) gapMost = t - lastBeat; lastBeat = t; }
    for (int i = 0; i < 2; ++i) {
        Over& o = over[i]; Over& z = over[1 - i]; bool take = false; static Scene got[2];
        EnterCriticalSection(&view); if (o.fresh && o.next && !look.calm && (o.state == 1 || o.state == 2) && !o.drag && o.want && o.lay.on.nt && family(o.next->look) != family(o.lay.on.look)) { o.swap = true; o.state = 3; o.t = t; }
        if (o.fresh && o.next && !o.swap && (o.state || o.want)) { Points keep[12]; memcpy(keep, got[i].pts, sizeof keep); int np = o.next->np; memcpy(&got[i], o.next, sizeof(Scene)); memcpy(got[i].pts, keep, sizeof keep); for (int k = 0; k < np; ++k) { got[i].pts[k].n = 0; for (int q = 0; q < o.next->pts[k].n; ++q) got[i].pts[k].add(o.next->pts[k].t[q], o.next->pts[k].v[q]); } o.fresh = false; take = true; } bool calm = look.calm; Place pl = o.place; LeaveCriticalSection(&view);
        bool want = o.want && !stop_; RECT x;
        if (want && take) frame_of(o, got[i]);
        if (want && !o.swap && (o.state == 0 || o.state == 3) && (take || o.lay.on.nt)) {      // another overlay still leaves this place: one after the other
            RECT a = {o.rest.x, o.rest.y, o.rest.x + o.size.cx, o.rest.y + o.size.cy}, b = {z.rest.x, z.rest.y, z.rest.x + z.size.cx, z.rest.y + z.size.cy}; if (o.state == 0 && z.state == 3 && IntersectRect(&x, &a, &b)) { if (take) o.fresh = true; more = true; } else { o.state = calm ? 2 : 1; if (calm) o.r = 1; if (o.r <= 0) o.wait = 2; o.t = t; o.born = -1; }
        } else if (!want && (o.state == 1 || o.state == 2)) { o.state = 3; o.t = t; if (calm) o.r = 0; }
        if (!o.state) continue; double dt = fmin(.034, t - o.t); o.t = t;
        if (o.state == 1 && o.wait) { if (beat) --o.wait; more = true; } else if (o.state == 1) { o.r += dt / SLIDE; if (o.r >= 1) { o.r = 1; o.state = 2; } else more = true; } else if (o.state == 3) { o.r -= dt / SLIDE_OUT; if (o.r <= 0) { o.r = 0; o.state = 0; o.swap = false; ShowWindow(o.h, SW_HIDE); more = more || (want && o.fresh); continue; } more = true; }
        static double slow[2] = {}; bool creeps = o.lay.on.look == 6 && o.lay.on.np && o.lay.on.p[0].sec > 30 && !take && o.state == 2; if (creeps && t - slow[i] < .1) { more = true; continue; } slow[i] = t;      // a minute in a small plot moves 1.5 px a second: 10 pictures show the same as 60
        if ((take ? got[i].turn : o.lay.on.turn) != letters.turn) { o.lay.stale = true; more = true; continue; }      // its fonts are gone: the next scene has new ones
        if (!take && !beat && o.state == 2 && !o.lay.stale && !o.drag) continue;
        int was = o.lay.on.look; o.lay.draw(take ? &got[i] : 0, t); if (o.lay.on.look != was && o.state == 2) o.born = t; int A = o.state == 2 ? 255 : rnd(255 * fmin(1, o.r * 2.5)); if (o.born > 0 && !calm) { double q = (t - o.born) / .18; if (q < 1) { A = rnd(255 * (1 - pow(1 - q, 3))); more = true; } else o.born = -1; }
        o.size = {o.lay.on.W, o.lay.on.H}; o.room = o.lay.on.glassW > 0 || look.simple ? o.lay.on.rest + int(17 * rnd(rnd(look.text * 1.4) * pl.z)) : o.lay.on.W; if (i) o.room = o.lay.on.W;
        if (!o.drag && !o.swap) o.rest = pl.at(o.size.cx, o.size.cy, o.room, i ? rnd(4 * pl.z) : 0); POINT at = stands(o); int alpha = quiet ? 0 : A; if (stream && (lines || always) && drawing && !quiet && o.out.direct && o.state == 2) {      // over a game, beside a sliding line: a picture with every beat of the display, one pixel when nothing changed (see `every` above)
            more = true; if (!o.lay.np) { o.lay.part[0] = {0, 0, 1, 1}; o.lay.np = 1; }
        }
        if (o.lay.np) InterlockedIncrement(&pictures);
        if (o.out.direct) {
            Layer& y = o.lay; HMONITOR mon = MonitorFromRect(&pl.scr, 2);
            bool later = drawing && y.on.calm && o.state == 2 && !o.drag; if (later) held = mon;
            if (!o.out.show(y.px.p, y.px.step, y.on.W, y.on.H, y.part, y.np, at.x, at.y, alpha, o.state != 2 || o.drag, mon, later)) { lost(); more = true;
            } else if (gfx.fails && t - o.t < 1 && o.state == 2) gfx.fails = 0;
        } else o.lay.push(o.h, at.x, at.y, alpha); more = more || o.lay.moving;
        if (!IsWindowVisible(o.h)) { ShowWindow(o.h, SW_SHOWNOACTIVATE); raise_(o.h); }
        if (shotTo && o.state == 2) { wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls.%d", shotTo, i); o.lay.save(p); }
    }
    // Over a game both pictures go out together, at the moment the screen begins a frame of the game: there is room for them until its next one. At any other moment they
    // take that frame's place on a G-SYNC / FreeSync display (2026-12-30, a stand-in game at 60 FPS: at any moment 14 of 100 pictures disturb a frame, so 1 or 2; bench: tools/verify/effect.py)
    if (held && (over[0].out.waits || over[1].out.waits)) { refresh.wait(held); for (auto& o : over) if (!o.out.send()) { lost(); more = true; break; } }
    sliding = over[0].state == 1 || over[0].state == 3 || over[1].state == 1 || over[1].state == 3; went = more; if (more) SetEvent(moving); else ResetEvent(moving);
}
// ---- dragging: only while Lmonitor's own window is in front. In a game the mouse always goes through.
static POINT testAt = {-9999, -9999};           // tests on a desktop that is not shown (tools/desk.py): there is no mouse, a message brings the place
static void pointer(POINT* p) { if (!GetCursorPos(p)) *p = testAt; }
static void grab_check() {
    HWND f = GetForegroundWindow(); wchar_t b[24] = L"", c[8] = L""; bool own = f && GetWindowTextW(f, b, 24) && !wcscmp(b, L"Lmonitor") && GetClassNameW(f, c, 8) && !wcsncmp(c, L"Qt", 2) && window_open(); POINT p; if (!GetCursorPos(&p)) { p = testAt; own = tests && window_open(); } bool down = Key::held(VK_LBUTTON) || Key::held(VK_RBUTTON);
    for (auto& o : over) {
        RECT r; picture_rect(o, &r); bool in = o.state == 2 && PtInRect(&r, p), g = o.drag || (own && in && (o.grab || !down)); if (g == o.grab) continue; o.grab = g; LONG x = GetWindowLongW(o.h, GWL_EXSTYLE); SetWindowLongW(o.h, GWL_EXSTYLE, g ? x & ~WS_EX_TRANSPARENT : x | WS_EX_TRANSPARENT); if (g) raise_(o.h);
        o.lay.stale = true; EnterCriticalSection(&view); if (o.next && o.next->nt) o.fresh = true; LeaveCriticalSection(&view); step(true);
    }
}
static void dropped(Over& o) {                  // the new place goes to the window, which keeps the settings
    bool hud = &o == &over[1]; HMONITOR m = MonitorFromPoint({o.rest.x + o.size.cx / 2, o.rest.y + o.size.cy / 2}, 2); MONITORINFO i = {sizeof i}; GetMonitorInfoW(m, &i); wchar_t w[72] = L"primary"; if (!(i.dwFlags & MONITORINFOF_PRIMARY)) Screens::label(m, w, 72); char u[220]; utf8(w, u, sizeof u);
    int x = o.rest.x - i.rcMonitor.left, y = o.rest.y - i.rcMonitor.top, sw = i.rcMonitor.right - i.rcMonitor.left; double mid = (x + o.size.cx / 2.0) / sw; const char* side = mid < 1 / 3.0 ? "left" : mid > 2 / 3.0 ? "right" : "center"; if (!hud) x = *side == 'l' ? x : *side == 'r' ? x + o.size.cx - o.room : x + (o.size.cx - o.room) / 2; Buf b; const char* pre = hud ? "hud_" : "";
    // it stays where it was dropped, also until the window has written it down
    EnterCriticalSection(&view); Place& p2 = hud ? look.hud : look.bar; strcpy(p2.pos, "custom"); if (!hud) strcpy(p2.side, side); p2.x = x; p2.y = y; wcscpy(p2.monitor, w); p2.scr = i.rcMonitor; p2.z = Screens::scale(m); o.place = p2; LeaveCriticalSection(&view);
    b.f("{\"%smonitor\": ", pre); b.str(u); b.f(", \"%sx\": %d, \"%sy\": %d, \"%spos\": \"custom\"", pre, x, pre, y, pre); if (!hud) b.f(", \"ov_side\": \"%s\"", side); b.add("}"); wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\core_place.json", dir); write_whole(p, b); b.free_(); SetEvent(evPlace);
}
static LRESULT CALLBACK shape(HWND h, UINT m, WPARAM w, LPARAM l) {      // the overlay windows themselves
    Over& o = h == over[1].h ? over[1] : over[0]; POINT p;
    if (m == WM_SETCURSOR) { SetCursor(LoadCursorW(0, (LPCWSTR)IDC_SIZEALL)); return TRUE; } if (m == WM_MOUSEACTIVATE) return MA_NOACTIVATE;
    if (tests && (m == WM_MOUSEMOVE || m == WM_LBUTTONDOWN)) { testAt = {(short)LOWORD(l), (short)HIWORD(l)}; ClientToScreen(h, &testAt); }
    if (m == WM_LBUTTONDOWN && o.grab) { pointer(&p); o.hold = {p.x - o.rest.x, p.y - o.rest.y}; o.drag = true; SetCapture(h); return 0; }
    if (m == WM_MOUSEMOVE && o.drag) { pointer(&p); MONITORINFO i = {sizeof i}; GetMonitorInfoW(MonitorFromPoint(p, 2), &i); RECT a = i.rcMonitor; int e = &o == &over[1] ? 4 : 0, x = p.x - o.hold.x, y = p.y - o.hold.y; if (x > a.right - o.size.cx - e) x = a.right - o.size.cx - e; if (y > a.bottom - o.size.cy - e) y = a.bottom - o.size.cy - e; if (x < a.left + e) x = a.left + e; if (y < a.top + e) y = a.top + e; o.rest = {x, y}; if (o.out.direct) { int ox = o.out.box.left, oy = o.out.box.top; OffsetRect(&o.out.at, x - ox - o.out.at.left, y - oy - o.out.at.top); SetWindowPos(h, 0, x - ox, y - oy, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE); } else SetWindowPos(h, 0, x, y, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE); return 0; }
    if ((m == WM_LBUTTONUP || m == WM_CAPTURECHANGED) && o.drag) { o.drag = false; if (m == WM_LBUTTONUP) ReleaseCapture(); dropped(o); return 0; }
    return DefWindowProcW(h, m, w, l);
}

// ---- the window
// Made small, it ends too (lmonitor/qt/app.py): a window that has drawn and then waits unseen keeps its hold on the graphics card, and NVIDIA's driver
// then left the next game at a third of its clock (780 instead of 2355 MHz in God of War). An empty window of the core keeps its button in the taskbar.
static HWND small_ = 0; static COLORREF smallBack = RGB(14, 16, 20); static double opening = 0, drawn = 0; static bool wantBack = false;      // opening: the real one was started for the button and is not on the screen yet
static void said(const char* what) { if (logf_) { fprintf(logf_, "window %.2f %s\n", secs(), what); fflush(logf_); } }      // the log of a test
static void small_gone() { HWND h = small_; small_ = 0; opening = drawn = 0; wantBack = false; if (h) DestroyWindow(h); }
static void open_window(const wchar_t* page = 0) {
    if (small_ && !opening && window_open()) { said("asked, the old one still ends"); wantBack = true; return; }      // the old one is still on its way out
    bool back = small_ && !page;
    if (window_open()) { AllowSetForegroundWindow(ASFW_ANY); SetEvent(!page ? evShow : !wcscmp(page, L"Sessions") ? evLast : !wcscmp(page, L"Phone") ? evPair : evSlow); return; }
    static double last = -1e9; if (small_ ? opening != 0 : secs() - last < 4) return; last = secs(); if (small_) opening = last; said("asked");      // it is starting: a second click does not start another one
    wchar_t c[3 * MAX_PATH]; _snwprintf(c, 3 * MAX_PATH - 1, L"%ls%ls%ls%ls", command, back ? L" --back" : page ? L" --page \"" : L"", page ? page : L"", page ? L"\"" : L""); c[3 * MAX_PATH - 1] = 0;
    STARTUPINFOW si = {}; si.cb = sizeof si; if (back) si.dwFlags = STARTF_FORCEONFEEDBACK; PROCESS_INFORMATION pi; if (CreateProcessW(0, c, 0, 0, FALSE, CREATE_NO_WINDOW, 0, 0, &si, &pi)) { said("started"); AllowSetForegroundWindow(pi.dwProcessId); CloseHandle(pi.hThread); CloseHandle(pi.hProcess); }
    else if (logf_) fprintf(logf_, "window: error %lu\n", (unsigned long)GetLastError());
}
static LRESULT CALLBACK button(HWND h, UINT m, WPARAM w, LPARAM l) {      // the window that is only a button
    // clicked: it stands there at once, in the window's place and colour with the icon in the middle, until the real one has drawn over it (2 - 4 s)
    if (m == WM_QUERYOPEN) { PostMessageW(h, WM_APP, 0, 0); return TRUE; }
    if (m == WM_APP) { open_window(); return 0; }
    if (m == WM_SYSCOMMAND && (w & 0xfff0) == SC_MINIMIZE && opening) return 0;
    if (m == WM_CLOSE) { if (!opening && !wantBack) small_gone(); return 0; }
    if (m == WM_ERASEBKGND) return 1;
    if (m == WM_PAINT) { PAINTSTRUCT p; HDC d = BeginPaint(h, &p); RECT r; GetClientRect(h, &r); HBRUSH b = CreateSolidBrush(smallBack); FillRect(d, &r, b); DeleteObject(b); int k = MulDiv(64, GetDpiForWindow(h), 96);
        HICON i = (HICON)LoadImageW(GetModuleHandleW(0), MAKEINTRESOURCEW(1), IMAGE_ICON, k, k, 0); if (i) { DrawIconEx(d, (r.right - k) / 2, (r.bottom - k) / 2, i, k, k, 0, 0, DI_NORMAL); DestroyIcon(i); } EndPaint(h, &p); return 0; }
    return DefWindowProcW(h, m, w, l);
}
static HRESULT(WINAPI* dwm_get)(HWND, DWORD, LPVOID, DWORD) = 0;      // is it still cloaked (it has not drawn yet)?
static void make_small() {
    static bool made = false; HINSTANCE hi = GetModuleHandleW(0); if (small_) return;
    if (!made) { WNDCLASSW c = {}; c.lpfnWndProc = button; c.hInstance = hi; c.lpszClassName = L"LmonitorSmall"; c.hIcon = LoadIconW(hi, MAKEINTRESOURCEW(1)); made = RegisterClassW(&c) != 0; }
    small_ = CreateWindowExW(WS_EX_APPWINDOW, L"LmonitorSmall", L"Lmonitor", WS_OVERLAPPEDWINDOW, CW_USEDEFAULT, 0, 400, 300, 0, 0, hi, 0); if (!small_) return;
    WINDOWPLACEMENT pl = {sizeof pl}; GetWindowPlacement(small_, &pl); pl.showCmd = SW_SHOWMINNOACTIVE; wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\core_back.json", dir);      // its place and colour
    if (char* t = load(p)) { Json j{Json::ws(t)}; RECT r = {int(j.get("left").num(0)), int(j.get("top").num(0)), int(j.get("right").num(0)), int(j.get("bottom").num(0))}; if (r.right - r.left > 200 && r.bottom - r.top > 200) pl.rcNormalPosition = r;
        if (j.get("max").num(0) > 0) pl.flags = WPF_RESTORETOMAXIMIZED; int c = int(j.get("colour").num(0x0e1014)); smallBack = RGB(c >> 16 & 255, c >> 8 & 255, c & 255); free(t); }
    BOOL dark_ = GetRValue(smallBack) + GetGValue(smallBack) + GetBValue(smallBack) < 384;      // the title bar follows
    if (HMODULE m = LoadLibraryW(L"dwmapi.dll")) { if (auto f = (HRESULT(WINAPI*)(HWND, DWORD, LPCVOID, DWORD))(void*)GetProcAddress(m, "DwmSetWindowAttribute")) f(small_, 20, &dark_, 4); dwm_get = (decltype(dwm_get))(void*)GetProcAddress(m, "DwmGetWindowAttribute"); }
    SetWindowPlacement(small_, &pl);
}
static BOOL CALLBACK seen(HWND h, LPARAM l) { wchar_t b[24] = L"", c[8] = L""; if (IsWindowVisible(h) && GetWindowTextW(h, b, 24) && !wcscmp(b, L"Lmonitor") && GetClassNameW(h, c, 8) && !wcsncmp(c, L"Qt", 2)) { DWORD hid = 0; if (dwm_get) dwm_get(h, 14, &hid, 4); *(bool*)l = !hid; return FALSE; } return TRUE; }
static void small_check() {                     // 20 times a second
    if (WaitForSingleObject(evSmall, 0) == WAIT_OBJECT_0) make_small(); if (!small_) return;
    if (wantBack && !window_open()) { wantBack = false; open_window(); }
    if (opening) { bool on = false; if (window_open()) EnumWindows(seen, (LPARAM)&on); if (on && !drawn) { said("on the screen"); drawn = secs(); } if (drawn) { if (secs() - drawn > .4) small_gone(); } else if (secs() - opening > 20) opening = 0; }      // it did not come: the button can be used again
}
// ---- rare jobs: the app's own code does them (lmonitor/jobs.py), without a window, for a few seconds: is there a new version, the daily check of the PC,
// the reminder of the cooling test. Three minutes after the start and then every three hours; never while a game runs or a window is open (it does them itself).
static HANDLE job = 0;
static void balloon(const wchar_t* title, const wchar_t* text, DWORD kind);
static void news() {                            // what the job found out
    wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\core_news.json", dir); char* t = load(p); if (!t) return; DeleteFileW(p); Json j{Json::ws(t)}; wchar_t v[24] = L"", b[200]; static wchar_t told[24] = L""; wide(j.get("update"), v, 24); bool fa = look.fa;
    if (j.get("cool").yes(false)) balloon(fa ? L"وقت آزمون خنک‌کننده است" : L"Time for a cooling test", fa ? L"سه ماه گذشته است. یک آزمون تازه نشان می‌دهد کامپیوترت هنوز به همان خنکی می‌ماند یا نه." : L"Three months have passed. A new test shows whether this PC still stays as cool.", NIIF_INFO);
    if (*v && wcscmp(v, told)) { wcscpy(told, v); _snwprintf(b, 199, fa ? L"نسخه‌ی جدید %ls آماده است. برای نصب، Lmonitor را باز کن." : L"The new version %ls is ready. Open Lmonitor to install it.", v); balloon(L"Lmonitor", b, NIIF_INFO); } free(t);
}
static void jobs() {                            // twice a second
    static double due = secs() + (tests ? 8 : 180); static double began = 0; if (job) { if (WaitForSingleObject(job, 0) != WAIT_OBJECT_0) { if (secs() - began > 900) TerminateProcess(job, 9); return; } CloseHandle(job); job = 0; news(); return; }
    if (secs() < due || playing || dark || window_open()) return; due = secs() + 3 * 3600; wchar_t c[2 * MAX_PATH]; const wchar_t* at = wcsstr(command, L"--window"); if (!at) return; int k = int(at - command); wcsncpy(c, command, k); wcscpy(c + k, L"--job"); wcscat(c, at + 8);
    STARTUPINFOW si = {}; si.cb = sizeof si; PROCESS_INFORMATION pi; if (CreateProcessW(0, c, 0, 0, FALSE, CREATE_NO_WINDOW | BELOW_NORMAL_PRIORITY_CLASS, 0, 0, &si, &pi)) { CloseHandle(pi.hThread); job = pi.hProcess; began = secs(); }
}
// ---- the icon beside the clock
static NOTIFYICONDATAW ic = {}; static UINT taskbar;
static bool dressed() {                         // the mark in white on a dark taskbar, dark on a light one (Windows' own switch, apart from the one for apps), at the size this screen's scale asks for
    static int had = -1; DWORD light = 0, n = sizeof light; RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize", L"SystemUsesLightTheme", RRF_RT_REG_DWORD, 0, &light, &n);
    HWND bar = FindWindowW(L"Shell_TrayWnd", 0); int k = MulDiv(16, bar ? int(GetDpiForWindow(bar)) : int(GetDpiForSystem()), 96), now = k * 2 + (light ? 1 : 0); if (now == had) return false;
    HICON i = (HICON)LoadImageW(GetModuleHandleW(0), MAKEINTRESOURCEW(light ? 3 : 2), IMAGE_ICON, k, k, 0); if (!i) return false; if (ic.hIcon) DestroyIcon(ic.hIcon); ic.hIcon = i; had = now; return true;
}
static void redress() { if (dressed()) { ic.uFlags = NIF_ICON; Shell_NotifyIconW(NIM_MODIFY, &ic); } }
static void icon() { ic.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP; Shell_NotifyIconW(NIM_ADD, &ic); }
static void balloon(const wchar_t* title, const wchar_t* text, DWORD kind) { ic.uFlags = NIF_INFO; wcsncpy(ic.szInfoTitle, title, 63); wcsncpy(ic.szInfo, text, 255); ic.dwInfoFlags = kind; Shell_NotifyIconW(NIM_MODIFY, &ic); }
// What is there and why: things that are wanted from outside the window. No overlay switch (it has its key), and the recording's pause only while a game is recorded.
enum { M_OPEN = 1, M_PAUSE, M_LAST, M_SLOW, M_PHONE, M_EXIT, M_MOST = 6 };
static int menuWords(Menu::Item* all, bool fa, int rec, bool phoned) {      // rec: 0 no game, 1 recorded, 2 paused
    int n = 0; all[n++] = {M_OPEN, fa ? L"باز کردن Lmonitor" : L"Open Lmonitor", "open", false};
    if (rec) all[n++] = {M_PAUSE, rec == 2 ? fa ? L"ادامه‌ی ضبط" : L"Go on recording" : fa ? L"مکث ضبط" : L"Pause recording", rec == 2 ? "go" : "pause", false};
    all[n++] = {M_LAST, fa ? L"گزارش آخرین بازی" : L"Last game's report", "last", false}; all[n++] = {M_SLOW, fa ? L"چرا کامپیوترم کند است؟" : L"Why is my PC slow?", "why", false};
    all[n++] = {M_PHONE, phoned ? fa ? L"گوشی (وصل است)" : L"Phone (connected)" : fa ? L"دیدن روی گوشی" : L"See it on your phone", "phone", false}; all[n++] = {M_EXIT, fa ? L"خروج" : L"Exit", "bye", true}; return n;
}
static void menuSub(wchar_t* o, size_t n, bool fa, int rec, double c, double g) {      // under the name: the recording and the two temperatures of this moment
    wcsncpy(o, rec == 2 ? fa ? L"ضبط مکث شده" : L"Paused" : rec ? fa ? L"در حال ضبط" : L"Recording" : L"", n - 1); o[n - 1] = 0;
    for (int i = 0; i < 2; ++i) if (double v = i ? g : c; isfinite(v)) { size_t k = wcslen(o); _snwprintf(o + k, n - 1 - k, L"%ls%ls %.0f°", k ? L"  ·  " : L"", i ? L"GPU" : L"CPU", v); }
}
static wchar_t* menuTo = 0;
static void menuPictures(const wchar_t* to) {        // /menu FILE: FILE.0 - FILE.3, dark en (recorded), dark fa (paused), light en, light fa (a phone)
    for (int i = 0; i < 4; ++i) { Menu::Item all[M_MOST]; Menu m; wchar_t sub[80]; int rec = i < 2 ? i + 1 : 0; m.fa = i & 1; m.dark = i < 2; m.n = menuWords(all, m.fa, rec, i == 3); m.it = all; m.k = 2; m.sel = i; m.keys = i == 1; m.accent = Menu::accent_of(i < 2 ? "blue" : "mint", m.dark); menuSub(sub, 80, m.fa, rec, i == 2 ? NAN : 71, 58); m.sub = sub; wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls.%d", to, i); m.keepAt = p; m.draw(); }
}
static void menu() {
    static bool open = false; if (open) return; open = true; bool fa = look.fa; int rec = !*gameNow ? 0 : recPaused ? 2 : 1; wchar_t sub[80]; menuSub(sub, 80, fa, rec, chip.temp, gpu.temp); Menu::Item all[M_MOST];
    Menu m; m.it = all; m.n = menuWords(all, fa, rec, phone.live() > 0); m.fa = fa; m.dark = look.darkUi; m.accent = Menu::accent_of(look.accent, look.darkUi); m.sub = sub; POINT p; GetCursorPos(&p); SetForegroundWindow(win); int c = m.run(GetModuleHandleW(0), win, p); open = false;
    if (c == M_OPEN) open_window(); if (c == M_LAST) open_window(L"Sessions"); if (c == M_SLOW) open_window(L"PC check"); if (c == M_PHONE) open_window(L"Phone"); if (c == M_EXIT) DestroyWindow(win);
    if (c == M_PAUSE) { InterlockedOr(&phone.todo, rec == 2 ? Phone::RESUME : Phone::PAUSE); SetEvent(wake); }
}
static HANDLE oneMutex = 0; static ULONGLONG bornAt = GetTickCount64();
static LONG WINAPI crashed(EXCEPTION_POINTERS* e) {     // the reason goes into the app's own error file
    wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\error.log", dir); if (FILE* f = _wfopen(p, L"a")) { fprintf(f, "core: crash %lx at +%llx\n", (unsigned long)e->ExceptionRecord->ExceptionCode, (ULONGLONG)e->ExceptionRecord->ExceptionAddress - (ULONGLONG)GetModuleHandleW(0)); fclose(f); }
    _snwprintf(p, MAX_PATH - 1, L"%ls\\core_crashes.txt", dir); if (FILE* f = _wfopen(p, L"a")) { fprintf(f, "%.0f " CORE_VERSION "\n", epoch()); fclose(f); }      // lmonitor/launcher.py: twice in a day = without the core
    ic.uFlags = 0; Shell_NotifyIconW(NIM_DELETE, &ic);
    if (!tests && GetTickCount64() - bornAt > 60000) {      // it ran a while: once more (a game that is recorded goes on, core_last.bin). The name has to be free first
        if (oneMutex) CloseHandle(oneMutex); wchar_t me[MAX_PATH], c[MAX_PATH + 16]; GetModuleFileNameW(0, me, MAX_PATH); _snwprintf(c, MAX_PATH + 15, L"\"%ls\" --startup", me); STARTUPINFOW si = {}; si.cb = sizeof si; PROCESS_INFORMATION pi; CreateProcessW(0, c, 0, 0, FALSE, 0, 0, 0, &si, &pi);
    }
    return EXCEPTION_EXECUTE_HANDLER;
}
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    static bool k0, m0, was, told;
    if (m == DRAW) { step(false); return 0; }
    if (m == BEAT) {
        InterlockedExchange(&beatWaits, 0); if (!w) { step(true); return 0; } const RECT one = {0, 0, 1, 1};
        for (auto& o : over) if (o.state == 2 && o.out.direct && !quiet && !o.drag && o.lay.px.p) { InterlockedIncrement(&pictures); Layer& y = o.lay; RECT& b = o.out.box; o.out.show(y.px.p, y.px.step, b.right - b.left, b.bottom - b.top, &one, 1, o.out.at.left + b.left, o.out.at.top + b.top, 255, false, MonitorFromRect(&o.place.scr, 2)); }
        return 0;
    }
    if (m == BLOCK) { for (auto& o : over) o.want = false; step(true); open_window(); return 0; }
    if (m == WM_POWERBROADCAST) {               // the screen went off or on again (qt/screenpower.py)
        auto* p = (POWERBROADCAST_SETTING*)l; static const GUID screen = {0x6fe69556, 0x704a, 0x47a0, {0x8f, 0x24, 0xc2, 0x8d, 0x93, 0x6f, 0xda, 0x47}};
        if (w == PBT_POWERSETTINGCHANGE && p && !memcmp(&p->PowerSetting, &screen, sizeof screen)) { bool off = *(DWORD*)p->Data == 0; if (off != dark) { dark = off; if (off) { KillTimer(h, 4); resting = true; for (auto& o : over) { o.want = o.swap = false; o.state = 0; o.r = 0; ShowWindow(o.h, SW_HIDE); } } else SetTimer(h, 4, 1500, 0); SetEvent(wake); } }
        return TRUE;
    }
    if (m == WM_TIMER && w == 4) { KillTimer(h, 4); resting = false; for (auto& o : over) o.lay.stale = true; SetEvent(wake); return 0; }
    if (m == WARN) { int i = warned; if (i >= 0) balloon(look.fa ? Alerts::rule(i)->title : Alerts::rule(i)->entitle, look.fa ? Alerts::rule(i)->tip : Alerts::rule(i)->entip, NIIF_WARNING); return 0; }
    if (m == STEER) { change(w ? Change::WEAR + int(l) : l ? Change::ON : Change::OFF); return 0; }
    if (m == TRAY) { if (LOWORD(l) == WM_RBUTTONUP) menu(); else if (LOWORD(l) == WM_LBUTTONUP) open_window(); return 0; }
    if (m == taskbar && taskbar) { dressed(); icon(); return 0; }      // Explorer was started again
    if (m == WM_SETTINGCHANGE && l && !wcscmp((const wchar_t*)l, L"ImmersiveColorSet")) { redress(); return 0; }
    if (m == WM_DISPLAYCHANGE || m == WM_DPICHANGED) { SetTimer(h, 3, 400, 0); return 0; }
    if (m == WM_TIMER && w == 3) { KillTimer(h, 3); redress(); take_settings(true); for (auto& o : over) o.lay.stale = true; return 0; }
    if (m == WM_TIMER && w == 2) { DestroyWindow(h); return 0; }
    if (m == WM_TIMER) {                        // the overlay's key (with Ctrl: the next look) and the player's own mark
        bool k = look.key.down(), mk = look.mark.down(); if (k && !k0 && !look.key.foreign() && !blocked && !dark) change(look.look.vk && look.look.down() ? Change::NEXT : Change::FLIP); if (mk && !m0 && !look.mark.foreign()) markWanted = true; k0 = k; m0 = mk; stay_on_top(); grab_check(); small_check();
        static int beat = 0; if (++beat % 10 == 0) {      // twice a second: someone asked from outside, or the window was just closed
            if (WaitForSingleObject(evQuit, 0) == WAIT_OBJECT_0) { DestroyWindow(h); return 0; }
            phone.set(look.phoneOn && !blocked, look.phoneCtl, look.phoneApps); if (phone.want && WaitForSingleObject(evPhone, 0) == WAIT_OBJECT_0) SetEvent(phone.poke);
            jobs(); if (WaitForSingleObject(evOpen, 0) == WAIT_OBJECT_0) open_window();
            bool open = window_open(); if (was && !open && !told && !small_) { told = true; balloon(L"Lmonitor", look.fa ? L"Lmonitor همین‌جا روشن است. برای باز کردن روی آیکون بزن و برای خروج راست‌کلیک کن." : L"Lmonitor is still on, here. Click the icon to open it. Right-click to exit.", NIIF_INFO); } was = open;
        }
        return 0;
    }
    if (m == WM_QUERYENDSESSION) return TRUE;
    if (m == WM_DESTROY || m == WM_ENDSESSION) { if (m == WM_ENDSESSION && !w) return 0; if (window_open()) SetEvent(evBye); stop_ = true; SetEvent(wake); SetEvent(moving); WaitForSingleObject(worker, 5000); phone.end(); ic.uFlags = 0; Shell_NotifyIconW(NIM_DELETE, &ic); PostQuitMessage(0); return 0; }
    return DefWindowProcW(h, m, w, l);
}
int WINAPI wWinMain(HINSTANCE hi, HINSTANCE, PWSTR, int) {
    int n = 0; wchar_t** arg = CommandLineToArgvW(GetCommandLineW(), &n); bool startup = false, quit = false; wchar_t here[MAX_PATH]; GetModuleFileNameW(0, here, MAX_PATH); *wcsrchr(here, L'\\') = 0;
    _snwprintf(command, 2 * MAX_PATH - 1, L"\"%ls\\Lmonitor.exe\" --window", here); DWORD k = GetEnvironmentVariableW(L"APPDATA", dir, MAX_PATH - 40); if (!k) return 1;
    for (int i = 1; i < n; ++i) {
        auto is = [&](const wchar_t* s) { return !wcscmp(arg[i], s); }; bool more = i + 1 < n;
        if (is(L"--startup")) startup = true; else if (is(L"/quit")) quit = true; else if (is(L"/quiet")) quiet = true; else if (is(L"/fake")) fake = anyGame = true; else if (is(L"/sample")) sample = true; else if (is(L"/fans") && more) sampleFans = _wtoi(arg[++i]); else if (is(L"/old")) oldWay = true; else if (is(L"/steady")) steady = true; else if (is(L"/norec")) norec = true; else if (is(L"/nostream")) { stream = false; always = true; } else if (is(L"/stream")) always = true; else if (is(L"/only60")) full = false; else if (is(L"/rate") && more) rate = _wtoi(arg[++i]); else if (is(L"/helper")) helperAll = true; else if (is(L"/hard")) gfx.warp = false; else if (is(L"/parts")) parts = true; else if (is(L"/phase") && more) only = _wtoi(arg[++i]);
        else if (is(L"/data") && more) { wcsncpy(dir, arg[++i], MAX_PATH - 40); tests = true; SetEnvironmentVariableW(L"APPDATA", dir); wchar_t ctl[MAX_PATH]; _snwprintf(ctl, MAX_PATH - 1, L"%ls\\ctl.txt", dir); if (!GetEnvironmentVariableW(L"LMONITOR_DEV_CTL", 0, 0)) SetEnvironmentVariableW(L"LMONITOR_DEV_CTL", ctl); } else if (is(L"/window") && more) wcsncpy(command, arg[++i], 2 * MAX_PATH - 1);
        else if (is(L"/replay") && more) { if (!replay.open(arg[++i])) return 3; pinned = GetCurrentProcessId(); } else if (is(L"/name") && more) wcsncpy(devName, arg[++i], 23); else if (is(L"/texts") && more) textsTo = _wfopen(arg[++i], L"w");
        else if (is(L"/log") && more) logf_ = _wfopen(arg[++i], L"w"); else if (is(L"/for") && more) lasts = _wtoi(arg[++i]); else if (is(L"/shot") && more) shotTo = arg[++i]; else if (is(L"/menu") && more) menuTo = arg[++i];
    }
    if (menuTo) { GdiplusStartupInput si; ULONG_PTR tok; GdiplusStartup(&tok, &si, 0); menuPictures(menuTo); return 0; }
    if ((fake || sample || replay.row) && !tests) return 2;               // made-up numbers never go into the real sessions
    wcscat(dir, L"\\Lmonitor"); CreateDirectoryW(dir, 0); _snwprintf(cfg, MAX_PATH - 1, L"%ls\\settings.json", dir);
    evKey = CreateEventW(0, FALSE, FALSE, named(L"Key")); evSmall = CreateEventW(0, FALSE, FALSE, named(L"Small")); evShow = CreateEventW(0, FALSE, FALSE, named(L"Show")); evLook = CreateEventW(0, FALSE, FALSE, named(L"Look")); evPlace = CreateEventW(0, FALSE, FALSE, named(L"Place")); evSlow = CreateEventW(0, FALSE, FALSE, named(L"Slow")); evLast = CreateEventW(0, FALSE, FALSE, named(L"Last")); evPair = CreateEventW(0, FALSE, FALSE, named(L"Pair")); evQuit = CreateEventW(0, FALSE, FALSE, named(L"End")); evOpen = CreateEventW(0, FALSE, FALSE, named(L"Open")); evForget = CreateEventW(0, FALSE, FALSE, named(L"Forget")); evChanged = CreateEventW(0, FALSE, FALSE, named(L"Changed")); evBye = CreateEventW(0, FALSE, FALSE, named(L"Quit")); evPhone = CreateEventW(0, FALSE, FALSE, named(L"Phone")); evWish = CreateEventW(0, FALSE, FALSE, named(L"Wish"));
    wchar_t one[48]; _snwprintf(one, 47, L"LmonitorCore%ls", devName); oneMutex = CreateMutexW(0, FALSE, tests ? one : L"LmonitorOverlay");      // the name the app without a core uses: only one of them records and draws
    if (GetLastError() == ERROR_ALREADY_EXISTS) { if (quit) SetEvent(evQuit); else if (!startup) SetEvent(evOpen); return 0; }
    if (!tests && !quit) {                      // opened by hand without administrator: Lmonitor.exe asks for it and starts this again
        HANDLE tk = 0; TOKEN_ELEVATION el = {}; DWORD z = 0; if (OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &tk)) { GetTokenInformation(tk, TokenElevation, &el, sizeof el, &z); CloseHandle(tk); }
        wchar_t app[MAX_PATH]; _snwprintf(app, MAX_PATH - 1, L"%ls\\Lmonitor.exe", here); if (!el.TokenIsElevated && GetFileAttributesW(app) != INVALID_FILE_ATTRIBUTES) { CloseHandle(oneMutex); ShellExecuteW(0, L"open", app, startup ? L"--startup" : 0, here, SW_SHOWNORMAL); return 0; }
    }
    if (quit) return 0;
    SetUnhandledExceptionFilter(crashed); SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    GdiplusStartupInput si; ULONG_PTR tok; GdiplusStartup(&tok, &si, 0); InitializeCriticalSection(&view); wake = CreateEventW(0, FALSE, FALSE, 0); moving = CreateEventW(0, TRUE, FALSE, 0); letters.open(); phone.init(dir, command, tests, wake, [](int what, int arg) { PostMessageW(win, STEER, what, arg); });
    { DWORD z = sizeof cpuName; RegGetValueA(HKEY_LOCAL_MACHINE, "HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0", "ProcessorNameString", RRF_RT_REG_SZ, 0, cpuName, &z); _strlwr(cpuName); SYSTEM_POWER_STATUS pw = {}; laptop = GetSystemPowerStatus(&pw) && !(pw.BatteryFlag & 128) && pw.BatteryFlag != 255; }
    gpu.open(); fans.open(); chip.open(msr_bin, msr_end - msr_bin); frames.init(); if (fake) frames.on = true; else frames.open();
    wchar_t db[MAX_PATH]; _snwprintf(db, MAX_PATH - 1, L"%ls\\sessions.db", dir); store.init(db); if (GetFileAttributesW(db) != INVALID_FILE_ATTRIBUTES) store.clear_live();
    WNDCLASSW c = {}; c.lpfnWndProc = proc; c.hInstance = hi; c.lpszClassName = L"LmonitorCore"; RegisterClassW(&c); taskbar = RegisterWindowMessageW(L"TaskbarCreated");
    win = CreateWindowExW(WS_EX_TOOLWINDOW, c.lpszClassName, L"Lmonitor core", WS_POPUP, 0, 0, 0, 0, 0, 0, hi, 0);
    WNDCLASSW k2 = {}; k2.lpfnWndProc = shape; k2.hInstance = hi; k2.lpszClassName = L"LmonitorOverlay"; RegisterClassW(&k2);
    for (auto& o : over) make_window(o, !oldWay);
    if (taskbar) ChangeWindowMessageFilterEx(win, taskbar, MSGFLT_ALLOW, 0);
    if (lasts) SetTimer(win, 2, lasts * 1000, 0);
    ic.cbSize = sizeof ic; ic.hWnd = win; ic.uID = 1; ic.uCallbackMessage = TRAY; dressed(); wcscpy(ic.szTip, L"Lmonitor"); icon(); SetTimer(win, 1, 50, 0); { static const GUID screen = {0x6fe69556, 0x704a, 0x47a0, {0x8f, 0x24, 0xc2, 0x8d, 0x93, 0x6f, 0xda, 0x47}}; RegisterPowerSettingNotification(win, &screen, DEVICE_NOTIFY_WINDOW_HANDLE); } take_settings(true);
    pacer = CreateThread(0, 1 << 16, pace, 0, STACK_SIZE_PARAM_IS_A_RESERVATION, 0);
    uiThread = OpenThread(THREAD_QUERY_LIMITED_INFORMATION, FALSE, GetCurrentThreadId()); worker = CreateThread(0, 1 << 20, work, 0, STACK_SIZE_PARAM_IS_A_RESERVATION, 0); if (fake) CloseHandle(CreateThread(0, 1 << 18, pretend, 0, STACK_SIZE_PARAM_IS_A_RESERVATION, 0));
    if (!startup && !lasts) open_window();
    MSG m; while (GetMessageW(&m, 0, 0, 0) > 0) DispatchMessageW(&m);
    if (!fake) frames.close(); if (logf_) { fprintf(logf_, "closed\n"); fclose(logf_); }
    return 0;
}
