// What the program reads. Read only, and nothing is put into a game: Windows itself says when a program hands over a picture.
// Frames and the processor's temperature / power / clock need administrator rights; without them they stay unknown (NAN).
#pragma once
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

static inline double secs() { static LARGE_INTEGER f; LARGE_INTEGER q; if (!f.QuadPart) QueryPerformanceFrequency(&f); QueryPerformanceCounter(&q); return double(q.QuadPart) / double(f.QuadPart); }
static inline ULONGLONG ft(const FILETIME& f) { return ((ULONGLONG)f.dwHighDateTime << 32) | f.dwLowDateTime; }
static inline double epoch() { FILETIME f; GetSystemTimePreciseAsFileTime(&f); return ft(f) / 1e7 - 11644473600.0; }
static DWORD pinned = 0;      // (tests: always this program)
static inline DWORD front() { if (pinned) return pinned; DWORD p = 0; GetWindowThreadProcessId(GetForegroundWindow(), &p); return p; }
static inline bool exe_of(DWORD pid, wchar_t* name, int n) {             // "Game.exe", as the file is written
    wchar_t path[MAX_PATH]; DWORD k = MAX_PATH; name[0] = 0;
    HANDLE h = pid ? OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid) : 0; if (!h) return false;
    bool ok = QueryFullProcessImageNameW(h, 0, path, &k); CloseHandle(h); if (!ok) return false;
    const wchar_t* s = wcsrchr(path, L'\\'); wcsncpy(name, s ? s + 1 : path, n - 1); name[n - 1] = 0; return true;
}

// ---- frames. The numbers follow lmonitor/engine/fps.py: FPS over the newest 0.25 s, 1% Low = the 99th percentile frame time of
// the newest 3 s, one frame-time histogram (steps of 0.25 ms) for the whole session.
struct EventIds { BOOLEAN in; UCHAR reserved; USHORT count; USHORT ids[1]; };       // EVENT_FILTER_EVENT_ID, missing in the compiler's headers
#ifndef LMONITOR_FRAMES
#define LMONITOR_FRAMES L"LmonitorCoreFrames"      // the name of its own listening session (the window beside the core has another one)
#endif
struct Frames {
    static const int RING = 4096, BINS = 4001, PROGS = 12, CHAINS = 6;
    struct Shot { double t; float ms; };
    struct Chain { unsigned long long id; double last; int n; bool dxgi; };
    struct Prog {
        DWORD pid; double last, second; Chain ch[CHAINS]; unsigned long long main; bool has, own;      // own: the counted chain is the game's own call
        Shot ring[RING]; int head, kept; unsigned count, sync_on, sync_n; double total; unsigned hist[BINS];
    } prog[PROGS] = {};
    CRITICAL_SECTION cs; double freq = 1; TRACEHANDLE session = 0, trace = 0; bool on = false; unsigned error = 0; unsigned long long events = 0; double heard = 0;      // heard: the newest moment Windows told anything about, of any program
    DWORD target = 0;                           // the program whose frames the bar shows
    struct Props { EVENT_TRACE_PROPERTIES p; wchar_t name[64]; };
    static const wchar_t* name() { return LMONITOR_FRAMES; }

    Prog* find(DWORD pid) { for (auto& p : prog) if (p.pid == pid && pid) return &p; return 0; }
    // one picture was handed over. dxgi: the game's own call (what PresentMon measures); else the graphics kernel's queue (Vulkan, OpenGL ...)
    void present(DWORD pid, unsigned long long id, double t, bool dxgi, int sync) {
        EnterCriticalSection(&cs); if (t > heard) heard = t;
        Prog* p = find(pid);
        if (!p) {
            p = &prog[0]; for (auto& x : prog) if (x.last < p->last) p = &x;
            memset(p, 0, sizeof *p); p->pid = pid;
        }
        // Windows may tell of the same picture twice, by both ways: each is a chain of its own and only one is counted. The game's own call is taken as soon as it comes
        // steadily: a single one of it once made the core deaf to the other way for two seconds (20, 8, 5 FPS on the bar in a game that drew 60, 2026-12-30).
        Chain* c = 0; Chain* old = &p->ch[0];
        for (auto& x : p->ch) { if (x.last && x.id == id && x.dxgi == dxgi) { c = &x; break; } if (x.last < old->last) old = &x; }
        if (!c) { c = old; c->id = id; c->last = 0; c->n = 0; c->dxgi = dxgi; }
        double ms = c->last ? (t - c->last) * 1000 : -1; c->last = t; p->last = t;
        if (t - p->second >= 1) {               // the numbers follow the chain with the most pictures in the last second
            Chain *b = 0, *g = 0; for (auto& x : p->ch) if (x.n) { if (!b || x.n > b->n) b = &x; if (x.dxgi && (!g || x.n > g->n)) g = &x; }
            if (g && g->n >= 5 && g->n * 5 >= b->n && t - g->last < .3) b = g;
            if (b) { p->main = b->id; p->own = b->dxgi; p->has = true; }
            for (auto& x : p->ch) x.n = 0;
            p->second = t;
        }
        ++c->n; if (!p->has) { p->main = id; p->own = dxgi; p->has = true; }
        else if (c->n >= 3 && (id != p->main || dxgi != p->own)) {      // the counted chain fell silent and this one goes on: not a whole second is waited
            Chain* m = 0; for (auto& x : p->ch) if (x.last && x.id == p->main && x.dxgi == p->own) m = &x; if (!m || t - m->last > .15 + 3 * ms / 1000) { p->main = id; p->own = dxgi; }
        }
        if (id == p->main && dxgi == p->own && ms > 0 && !(p->count == 0 && ms > 250)) {
            if (ms > 5000) p->kept = 0;         // it did not draw for seconds: a pause, no frame time
            else { p->ring[p->head] = {t, (float)ms}; p->head = (p->head + 1) % RING; if (p->kept < RING) ++p->kept; }
            ++p->hist[ms * 4 < BINS - 1 ? int(ms * 4) : BINS - 1]; ++p->count; p->total += ms;
            if (sync >= 0) { ++p->sync_n; p->sync_on += sync > 0; }
        }
        LeaveCriticalSection(&cs);
    }
    static void WINAPI event(EVENT_RECORD* r) {
        Frames* f = (Frames*)r->UserContext; ++f->events;
        const BYTE* d = (const BYTE*)r->UserData; double t = r->EventHeader.TimeStamp.QuadPart / f->freq; USHORT id = r->EventHeader.EventDescriptor.Id;
        if (id == 469) f->present(r->EventHeader.ProcessId, r->UserDataLength >= 8 ? *(unsigned long long*)d : 0, t, false, -1);
        else if (id == 42 && r->UserDataLength >= 16 && !(*(unsigned*)(d + 8) & 1))      // (flag 1: only a question, no picture)
            f->present(r->EventHeader.ProcessId, *(unsigned long long*)d, t, true, *(int*)(d + 12));
    }
    static void fill(Props& q) {
        memset(&q, 0, sizeof q); q.p.Wnode.BufferSize = sizeof q; q.p.Wnode.ClientContext = 1; q.p.Wnode.Flags = WNODE_FLAG_TRACED_GUID;
        q.p.BufferSize = 64; q.p.MinimumBuffers = 4; q.p.MaximumBuffers = 16; q.p.LogFileMode = EVENT_TRACE_REAL_TIME_MODE; q.p.FlushTimer = 1; q.p.LoggerNameOffset = offsetof(Props, name);
    }
    static DWORD WINAPI run(void* a) { TRACEHANDLE t = ((Frames*)a)->trace; ProcessTrace(&t, 1, 0, 0); return 0; }
    unsigned enable(const GUID& g, unsigned long long keyword, USHORT id) {      // only this one event leaves its source
        EventIds fb = {TRUE, 0, 1, {id}}; EVENT_FILTER_DESCRIPTOR fd = {}; fd.Ptr = (ULONGLONG)&fb; fd.Size = sizeof fb; fd.Type = 0x80000200;
        ENABLE_TRACE_PARAMETERS ep = {}; ep.Version = ENABLE_TRACE_PARAMETERS_VERSION_2; ep.EnableFilterDesc = &fd; ep.FilterDescCount = 1;
        return EnableTraceEx2(session, &g, EVENT_CONTROL_CODE_ENABLE_PROVIDER, 4, keyword, 0, 0, &ep);
    }
    void init() { InitializeCriticalSection(&cs); LARGE_INTEGER q; QueryPerformanceFrequency(&q); freq = (double)q.QuadPart; }
    bool open() {
        static Props p; fill(p); ControlTraceW(0, name(), &p.p, EVENT_TRACE_CONTROL_STOP);      // one that a crash left behind
        fill(p); if ((error = StartTraceW(&session, name(), &p.p))) { session = 0; return false; }
        static const GUID kernel = {0x802ec45a, 0x1e99, 0x4b83, {0x99, 0x20, 0x87, 0xc9, 0x82, 0x77, 0xba, 0x9d}};
        static const GUID dxgi = {0xca11c036, 0x0102, 0x4a2d, {0xa6, 0xad, 0xf0, 0x3c, 0xfe, 0xd5, 0xd3, 0xc9}};
        if ((error = enable(kernel, 0x8000000, 469))) { close(); return false; }
        enable(dxgi, 0, 42);                    // (without it the kernel's event is enough)
        static EVENT_TRACE_LOGFILEW l = {}; l.LoggerName = (LPWSTR)name(); l.ProcessTraceMode = PROCESS_TRACE_MODE_REAL_TIME | PROCESS_TRACE_MODE_RAW_TIMESTAMP | PROCESS_TRACE_MODE_EVENT_RECORD;
        l.EventRecordCallback = event; l.Context = this; trace = OpenTraceW(&l);
        if (trace == INVALID_PROCESSTRACE_HANDLE) { error = GetLastError(); trace = 0; close(); return false; }
        CloseHandle(CreateThread(0, 1 << 20, run, this, STACK_SIZE_PARAM_IS_A_RESERVATION, 0)); return on = true;
    }
    void close() { Props p; fill(p); if (session) ControlTraceW(session, 0, &p.p, EVENT_TRACE_CONTROL_STOP); if (trace) CloseTrace(trace); session = trace = 0; on = false; }
    double asked = 0, sure = 0;                 // when Windows was asked for its frames: now, and the time before. What was drawn before `sure` has arrived
    void flush() { sure = asked; asked = secs(); Props p; fill(p); if (session) ControlTraceW(session, 0, &p.p, EVENT_TRACE_CONTROL_FLUSH); }      // Windows hands over what it has: the number is not a second late

    bool draws(DWORD pid, double within) { EnterCriticalSection(&cs); Prog* p = find(pid); bool ok = p && secs() - p->last <= within; LeaveCriticalSection(&cs); return ok; }
    // the bar's numbers of one program: false = it draws nothing. low / avg may be NAN
    bool read(DWORD pid, double& fps, double& avg, double& low, double& ms) {
        fps = avg = low = ms = NAN; double now = secs(); static float top[64];
        EnterCriticalSection(&cs);
        Prog* p = find(pid); bool ok = p && p->kept && now - p->last <= 5;
        if (ok) {
            double newest = p->ring[(p->head - 1 + RING) % RING].t, sum = 0, all = 0; int n = 0, m = 0; static float w[RING];
            for (int i = 0; i < p->kept; ++i) {
                Shot& s = p->ring[(p->head - 1 - i + RING) % RING];
                if (newest - s.t < 0.25 || !n) { ++n; sum += s.ms; }
                if (newest - s.t > 3 || all >= 3000) break;
                w[m++] = s.ms; all += s.ms;
            }
            // stuck on a picture: the number falls at once. Only as far as Windows' word reaches: when this program itself had to wait, or nothing asks for
            // the frames (they come once a second then), the newest one is old without the game being slow - the bar said 8 FPS in a game that drew 60.
            // Asked is not answered: Windows' word itself can come late (right after the start, a busy moment of the game; 2026-12-30: 20 FPS in a game that drew 60).
            // So the word reaches as far as the newest picture of ANY program, or, when nobody at all is heard of, to 1.5 s ago.
            double known = on && session ? fmax(asked && now - asked < 1 ? fmin(sure, heard) : 0, now - 1.5) : now; if (known - newest > 0.5) sum += (known - newest) * 1000;
            fps = 1000.0 * n / sum; ms = sum / n; if (all > 0) avg = 1000.0 * m / all;
            if (m >= 30) {                                                // the slowest 1 % are above it
                int k = m / 100 + 1; if (k > 63) k = 63; int have = 0;
                for (int i = 0; i < m; ++i) {
                    if (have == k && w[i] <= top[k - 1]) continue;
                    int j = have < k ? have++ : k - 1; for (; j > 0 && top[j - 1] < w[i]; --j) top[j] = top[j - 1]; top[j] = w[i];
                }
                low = 1000.0 / top[k - 1];
            }
        }
        LeaveCriticalSection(&cs); return ok;
    }
    template <class P> void trail(DWORD pid, double span, P& out) {       // the frames of the last `span` seconds, oldest first
        EnterCriticalSection(&cs); Prog* p = find(pid); out.n = 0; double now = secs(); if (p) { int k = 0; while (k < p->kept && now - p->ring[(p->head - 1 - k + RING) % RING].t <= span) ++k; if (k < p->kept) ++k; for (int i = k; i-- > 0;) { Shot& s = p->ring[(p->head - 1 - i + RING) % RING]; out.add(s.t, s.ms); } } LeaveCriticalSection(&cs);
    }
    double worst(DWORD pid, double since) { EnterCriticalSection(&cs); Prog* p = find(pid); double w = NAN; if (p && p->kept) for (int i = 0; i < p->kept; ++i) { Shot& s = p->ring[(p->head - 1 - i + RING) % RING]; if (i && s.t < since) break; if (!(s.ms <= w)) w = s.ms; } LeaveCriticalSection(&cs); return w; }
    struct Totals { unsigned count, sync_on, sync_n; double total; };
    bool totals(DWORD pid, Totals& o, unsigned* hist = 0) {
        EnterCriticalSection(&cs); Prog* p = find(pid);
        if (p) { o = {p->count, p->sync_on, p->sync_n, p->total}; if (hist) memcpy(hist, p->hist, sizeof p->hist); }
        LeaveCriticalSection(&cs); return p != 0;
    }
    int since(DWORD pid, double& t, float* out, int most) {               // the frame times after t; t = the newest one's time
        EnterCriticalSection(&cs); Prog* p = find(pid); int n = 0; double last = t;
        if (p) for (int i = 0; i < p->kept && n < most; ++i) { Shot& s = p->ring[(p->head - 1 - i + RING) % RING]; if (s.t <= t) break; if (!n) last = s.t; out[n++] = s.ms; }
        LeaveCriticalSection(&cs); t = last; return n;
    }
};
static double lows(const unsigned* hist, unsigned n, double frac) {        // the average of the slowest 1 % / 0.1 % (a finished session)
    unsigned k = unsigned(n * frac), taken = 0; if (!k) k = 1; double tot = 0;
    for (int b = Frames::BINS - 1; b >= 0 && taken < k; --b) if (hist[b]) { unsigned use = hist[b] < k - taken ? hist[b] : k - taken; tot += use * (b + .5) / 4; taken += use; }
    return tot > 0 ? 1000.0 * taken / tot : NAN;
}

// ---- NVIDIA (nvml.dll and nvapi64.dll of the driver)
struct Gpu {
    typedef int (*F0)(); typedef int (*FH)(unsigned, void**);
    struct Util { unsigned gpu, mem; }; struct Mem { unsigned version, pad; unsigned long long total, reserved, free, used; };
    struct Therm { unsigned version, mask; int reserved[8]; int t[32]; };
    void* dev = 0; char name[96] = "";
    int (*util)(void*, Util*) = 0; int (*temp_)(void*, int, unsigned*) = 0; int (*power)(void*, unsigned*) = 0; int (*memory)(void*, Mem*) = 0;
    int (*clock_)(void*, int, unsigned*) = 0; int (*why)(void*, unsigned long long*) = 0;
    void* api = 0; int (*therm)(void*, Therm*) = 0; unsigned mask = 0;
    double use = NAN, temp = NAN, watt = NAN, clk = NAN, used = NAN, total = NAN, hot = NAN, heat = NAN, plim = NAN;      // heat / plim: 0 / 1
    static unsigned ver() { return sizeof(Therm) | (2u << 16); }
    void open() {
        if (HMODULE m = LoadLibraryExW(L"nvml.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32)) {
            F0 init = (F0)GetProcAddress(m, "nvmlInit_v2"); FH get = (FH)GetProcAddress(m, "nvmlDeviceGetHandleByIndex_v2");
            util = (decltype(util))GetProcAddress(m, "nvmlDeviceGetUtilizationRates");
            temp_ = (decltype(temp_))GetProcAddress(m, "nvmlDeviceGetTemperature");
            power = (decltype(power))GetProcAddress(m, "nvmlDeviceGetPowerUsage");
            memory = (decltype(memory))GetProcAddress(m, "nvmlDeviceGetMemoryInfo_v2");
            clock_ = (decltype(clock_))GetProcAddress(m, "nvmlDeviceGetClockInfo");
            why = (decltype(why))GetProcAddress(m, "nvmlDeviceGetCurrentClocksThrottleReasons");
            auto nm = (int (*)(void*, char*, unsigned))GetProcAddress(m, "nvmlDeviceGetName");
            if (!init || !get || !util || !temp_ || !power || !memory || !clock_ || !why || init() != 0 || get(0, &dev) != 0) dev = 0;
            if (dev && nm) { nm(dev, name, sizeof name); _strlwr(name); }
        }
        if (HMODULE m = LoadLibraryExW(L"nvapi64.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32)) {
            auto q = (void* (*)(unsigned))GetProcAddress(m, "nvapi_QueryInterface"); if (!q) return;
            F0 init = (F0)q(0x0150E828); auto list = (int (*)(void**, unsigned*))q(0xE5AC921F); therm = (decltype(therm))q(0x65FE3AAD);
            void* g[64] = {}; unsigned n = 0;
            if (!init || !list || !therm || init() != 0 || list(g, &n) != 0 || !n) { therm = 0; return; }
            api = g[0];
            for (int b = 0; b < 32; ++b) { Therm s = {}; s.version = ver(); s.mask = mask | (1u << b); if (therm(api, &s)) break; mask |= 1u << b; }
        }
    }
    void poll() {
        if (!dev) return;
        Util u = {}; unsigned v = 0; unsigned long long r = 0; Mem m = {}; m.version = sizeof(Mem) | (2u << 24);
        use = util(dev, &u) ? NAN : u.gpu; temp = temp_(dev, 0, &v) ? NAN : v; watt = power(dev, &v) ? NAN : v / 1000.0; clk = clock_(dev, 0, &v) ? NAN : v;
        bool ok = !memory(dev, &m) && m.total; used = ok ? m.used / 1073741824.0 : NAN; total = ok ? m.total / 1073741824.0 : NAN;
        if (why(dev, &r)) heat = plim = NAN; else { heat = (r & 0x60) != 0; plim = (r & 0x84) != 0; }
        hot = NAN; if (therm && (mask & 2)) { Therm s = {}; s.version = ver(); s.mask = mask; if (!therm(api, &s) && s.t[1] > 0) hot = s.t[1] / 256.0; }
    }
};

// ---- the processor (Intel): through the PawnIO driver Lmonitor already uses, with its signed read-only "IntelMSR" part
struct Processor {
    HANDLE h = 0; HRESULT(STDAPICALLTYPE* exec)(HANDLE, PCSTR, const ULONG64*, SIZE_T, PULONG64, SIZE_T, PSIZE_T) = 0;
    int tj = 0, base = 0, cores = 0; DWORD_PTR first[64]; double unit = 0, q0 = 0, t0 = 0; unsigned e0 = 0; ULONGLONG c0 = 0; HRESULT error = 0;
    double temp = NAN, watt = NAN, clk = NAN; bool foreign = false;      // foreign: not from Intel, these registers do not exist
    // The clock is read on every core in turn, so its thread has to run there. A game's threads stand above a normal one: tied to a core the game works on, it
    // waited up to 4 s (measured beside God of War: 150 ms a round, now and then more than a second) and the bar's FPS stood still that long. So it has a
    // thread of its own, which goes first for the few microseconds it needs: 16 ms a round.
    HANDLE go = 0; SRWLOCK lock = SRWLOCK_INIT;
    static DWORD WINAPI clocks(void* a) {
        Processor& p = *(Processor*)a; SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_TIME_CRITICAL);
        while (WaitForSingleObject(p.go, INFINITE) == WAIT_OBJECT_0) { AcquireSRWLockExclusive(&p.lock); if (p.h) p.clock_(); ReleaseSRWLockExclusive(&p.lock); }
        return 0;
    }
    void clock_() {                             // each core's own multiplier times the bus clock, as the sensor library does it
        ULONG64 v; double bus = (__rdtsc() - c0) / (secs() - q0) / 1e6 / base, sum = 0; int n = 0; DWORD_PTR was = 0;
        for (int i = 0; i < cores; ++i) { DWORD_PTR o = SetThreadAffinityMask(GetCurrentThread(), first[i]); if (!o) continue; if (!was) was = o; if (msr(0x198, v)) { sum += ((v >> 8) & 0xff) * bus; ++n; } }
        if (was) SetThreadAffinityMask(GetCurrentThread(), was);
        clk = n ? sum / n : NAN;
    }
    bool msr(ULONG64 r, ULONG64& v) { SIZE_T n = 0; v = 0; return h && exec(h, "ioctl_read_msr", &r, 1, &v, 1, &n) == S_OK && n == 1; }
    void open(const BYTE* blob, SIZE_T size) {
        int id[4]; __cpuid(id, 0); foreign = id[1] != 0x756e6547; if (foreign) return;
        HMODULE m = LoadLibraryExW(L"C:\\Program Files\\PawnIO\\PawnIOLib.dll", 0, LOAD_WITH_ALTERED_SEARCH_PATH); if (!m) { error = GetLastError(); return; }
        auto op = (HRESULT(STDAPICALLTYPE*)(PHANDLE))GetProcAddress(m, "pawnio_open"); auto ld = (HRESULT(STDAPICALLTYPE*)(HANDLE, const UCHAR*, SIZE_T))GetProcAddress(m, "pawnio_load");
        exec = (decltype(exec))GetProcAddress(m, "pawnio_execute");
        if (!op || !ld || !exec || (error = op(&h)) || (error = ld(h, blob, size))) { h = 0; return; }
        ULONG64 v; if (msr(0x1A2, v)) tj = int(v >> 16) & 0xff; if (msr(0x606, v)) unit = 1.0 / (1u << ((v >> 8) & 0x1f)); if (msr(0xCE, v)) base = int(v >> 8) & 0xff;
        static SYSTEM_LOGICAL_PROCESSOR_INFORMATION li[256]; DWORD n = sizeof li;
        if (GetLogicalProcessorInformation(li, &n)) for (DWORD i = 0; i < n / sizeof li[0]; ++i)
            if (li[i].Relationship == RelationProcessorCore && cores < 64) first[cores++] = li[i].ProcessorMask & (~li[i].ProcessorMask + 1);
        c0 = __rdtsc(); q0 = secs();
        if (base && cores && (go = CreateEventW(0, FALSE, FALSE, 0))) CloseHandle(CreateThread(0, 1 << 16, clocks, this, STACK_SIZE_PARAM_IS_A_RESERVATION, 0));
    }
    void close() { AcquireSRWLockExclusive(&lock); if (h) if (HMODULE m = GetModuleHandleW(L"PawnIOLib.dll")) if (auto c = (HRESULT(STDAPICALLTYPE*)(HANDLE))GetProcAddress(m, "pawnio_close")) c(h); h = 0; temp = watt = clk = NAN; ReleaseSRWLockExclusive(&lock); }
    void poll() {
        ULONG64 v; double t = secs(); if (!h) return;
        temp = tj && msr(0x1B1, v) ? tj - int((v >> 16) & 0x7f) : NAN;
        if (unit && msr(0x611, v)) { unsigned e = (unsigned)v; if (t0 && t > t0) watt = (e - e0) * unit / (t - t0); e0 = e; t0 = t; }
        if (go && t - q0 > 0.5) SetEvent(go);
    }
};

// ---- the load of the whole PC since this object's last reading
struct Load {
    ULONGLONG i0 = 0, t0 = 0; double last = NAN;
    double read() {
        FILETIME i, k, u; GetSystemTimes(&i, &k, &u); ULONGLONG i1 = ft(i), t1 = ft(k) + ft(u);
        if (t0 && t1 > t0) last = 100.0 * (1 - double(i1 - i0) / double(t1 - t0));
        i0 = i1; t0 = t1; return last;
    }
};

// ---- fans of an ASUS laptop (the same question Lmonitor asks)
struct FanList {
    struct F { wchar_t name[24]; double rpm; } f[8]; int n = 0;
    // "CPU Fan" -> "CPU", "Fan #2" -> "#2", "GPU fan 2" -> "GPU 2": short, still telling (OverlayModel.fan_label)
    void add(const wchar_t* name, double rpm) {
        if (n == 8) return; wchar_t o[48]; int k = 0; auto word = [](wchar_t c) { return iswalnum(c) || c == '_'; }; for (const wchar_t* p = name; *p && k < 40; ) { if ((p == name || !word(p[-1])) && !_wcsnicmp(p, L"fan", 3)) { int l = (p[3] | 32) == 's' ? 4 : 3; if (!word(p[l])) { p += l; continue; } } if (!(*p == ' ' && (!k || o[k - 1] == ' '))) o[k++] = *p; ++p; }
        while (k && wcschr(L" :-_", o[k - 1])) --k; o[k] = 0; wchar_t* q = o; while (*q && wcschr(L" :-_", *q)) ++q; F& x = f[n++]; memset(&x, 0, sizeof x); wcsncpy(x.name, *q ? q : name, 23); x.rpm = rpm;
    }
};
struct Fans : FanList {
    HANDLE h = INVALID_HANDLE_VALUE; bool asus = false;
    void open() { h = CreateFileW(L"\\\\.\\ATKACPI", GENERIC_READ | GENERIC_WRITE, 3, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0); asus = isfinite(one(0x00110013)) || isfinite(one(0x00110014)); }
    double one(unsigned id) {
        unsigned in[4] = {0x53545344, 8, id, 0}, out[4] = {}; DWORD n = 0;
        if (h == INVALID_HANDLE_VALUE || !DeviceIoControl(h, 0x0022240C, in, 16, out, 16, &n, 0) || !(out[0] & 0x10000)) return NAN;
        return (out[0] & 0xffff) * 100;
    }
    void poll() { double c = one(0x00110013), g = one(0x00110014); n = 0; if (isfinite(c)) add(L"CPU fan", c); if (isfinite(g)) add(L"GPU fan", g); }
};

// ---- the internet speed of the PC: every real adapter that is up (NetworkReader in lmonitor/engine/network.py; a VPN's traffic passes a real adapter too)
struct Net {
    struct A { wchar_t name[40]; ULONG64 in, out; bool up, real; }; A was[64]; int n = 0; double t = 0, down = NAN, up = NAN;
    static int table(A* a) {                    // every adapter once (interface_table there), without the loopback
        MIB_IF_TABLE2* m = 0; if (GetIfTable2(&m)) return -1; int k = 0;
        for (ULONG i = 0; i < m->NumEntries; ++i) {
            MIB_IF_ROW2& r = m->Table[i]; if (!*r.Alias) continue; wchar_t nm[40]; wcsncpy(nm, r.Alias, 39); nm[39] = 0; wchar_t lo[40]; wcscpy(lo, nm); _wcslwr(lo); if ((!wcsncmp(lo, L"lo", 2) && wcslen(lo) <= 3) || wcsstr(lo, L"loopback")) continue;
            int j = 0; while (j < k && wcscmp(a[j].name, nm)) ++j; bool real = r.InterfaceAndOperStatusFlags.HardwareInterface; if (j == k) { if (k == 64) continue; ++k; } else if (!((real && !a[j].real) || r.InOctets > a[j].in)) continue; wcscpy(a[j].name, nm); a[j].in = r.InOctets; a[j].out = r.OutOctets; a[j].up = r.OperStatus == IfOperStatusUp; a[j].real = real; }
        FreeMibTable(m); return k;
    }
    void poll() {
        double now = secs(); if (now - t < .2 && n) return; static A a[64]; int k = table(a); if (k < 0) { down = up = NAN; n = 0; return; } double dt = now - t; bool some = false; for (int i = 0; i < k; ++i) some = some || (a[i].up && a[i].real); double d = 0, u = 0;
        for (int i = 0; i < k; ++i) if (a[i].up && (a[i].real || !some)) for (int j = 0; j < n; ++j) if (!wcscmp(a[i].name, was[j].name)) { if (a[i].in > was[j].in) d += (a[i].in - was[j].in) / dt; if (a[i].out > was[j].out) u += (a[i].out - was[j].out) / dt; }
        if (n) { down = d; up = u; } memcpy(was, a, sizeof(A) * k); n = k; t = now;
    }
};

// ---- the battery's charge now against its first one, in % (NAN: none, or it does not say)
static double battery_health() {
    static const GUID kind = {0x72631e54, 0x78a4, 0x11d0, {0xbc, 0xf7, 0x00, 0xaa, 0x00, 0xb7, 0xb3, 0x2a}}; HDEVINFO d = SetupDiGetClassDevsW(&kind, 0, 0, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE); if (d == INVALID_HANDLE_VALUE) return NAN; double out = NAN;
    for (DWORD i = 0; i < 4 && !isfinite(out); ++i) {
        SP_DEVICE_INTERFACE_DATA f = {}; f.cbSize = sizeof f; if (!SetupDiEnumDeviceInterfaces(d, 0, &kind, i, &f)) break; alignas(8) BYTE b[1024]; auto* p = (SP_DEVICE_INTERFACE_DETAIL_DATA_W*)b; p->cbSize = sizeof *p; if (!SetupDiGetDeviceInterfaceDetailW(d, &f, p, sizeof b, 0, 0)) continue;
        HANDLE h = CreateFileW(p->DevicePath, GENERIC_READ | GENERIC_WRITE, 3, 0, OPEN_EXISTING, 0, 0); if (h == INVALID_HANDLE_VALUE) continue; BATTERY_QUERY_INFORMATION q = {}; DWORD n = 0, wait = 0; BATTERY_INFORMATION v = {};
        if (DeviceIoControl(h, IOCTL_BATTERY_QUERY_TAG, &wait, sizeof wait, &q.BatteryTag, 4, &n, 0) && q.BatteryTag) { q.InformationLevel = BatteryInformation; if (DeviceIoControl(h, IOCTL_BATTERY_QUERY_INFORMATION, &q, sizeof q, &v, sizeof v, &n, 0) && (v.Capabilities & BATTERY_SYSTEM_BATTERY) && v.DesignedCapacity > 0 && v.DesignedCapacity != 0xffffffff && v.FullChargedCapacity != 0xffffffff && v.FullChargedCapacity > 0) out = 100.0 * v.FullChargedCapacity / v.DesignedCapacity; }
        CloseHandle(h);
    }
    SetupDiDestroyDeviceInfoList(d); return out;
}
