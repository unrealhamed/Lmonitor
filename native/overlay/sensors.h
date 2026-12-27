// The two readings that need administrator rights: frames of the game in front, and the processor's temperature and power.
// Read only, and nothing is put into a game: Windows itself says when a program hands over a picture (as in lmonitor/engine/fps.py).
#pragma once
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <string.h>

struct EventIds { BOOLEAN in; UCHAR reserved; USHORT count; USHORT ids[1]; };       // EVENT_FILTER_EVENT_ID, missing in the compiler's headers

// ---- frames: DxgKrnl event 469 = a picture was put in the graphics card's queue, once per frame
struct Frames {
    static const int N = 16384, K = 64;                     // 60 s at 270 FPS; streams of pictures that are told apart
    struct Stream { unsigned pid; unsigned long long chain; int n; long long last; } st[K] = {};
    struct Shot { long long at; float ms; } ring[N]; int head = 0, count = 0;
    unsigned pid = 0; unsigned long long chain = 0; long long last = 0, freq = 1;
    TRACEHANDLE session = 0, trace = 0; CRITICAL_SECTION cs; bool on = false; unsigned error = 0; unsigned long long events = 0;
    struct Props { EVENT_TRACE_PROPERTIES p; wchar_t name[64]; };
    static const wchar_t* name() { return L"LmonitorCppSample"; }
    static void fill(Props& q) {
        memset(&q, 0, sizeof q); q.p.Wnode.BufferSize = sizeof q; q.p.Wnode.ClientContext = 1; q.p.Wnode.Flags = WNODE_FLAG_TRACED_GUID;
        q.p.BufferSize = 64; q.p.MinimumBuffers = 4; q.p.MaximumBuffers = 16; q.p.LogFileMode = EVENT_TRACE_REAL_TIME_MODE; q.p.FlushTimer = 1; q.p.LoggerNameOffset = offsetof(Props, name);
    }
    static void WINAPI event(EVENT_RECORD* r) {
        Frames* f = (Frames*)r->UserContext; ++f->events;
        if (r->EventHeader.EventDescriptor.Id != 469) return;
        unsigned long long c = r->UserDataLength >= 8 ? *(unsigned long long*)r->UserData : 0; unsigned p = r->EventHeader.ProcessId; long long t = r->EventHeader.TimeStamp.QuadPart;
        EnterCriticalSection(&f->cs);
        Stream* s = 0; Stream* old = &f->st[0];
        for (auto& x : f->st) { if (x.pid == p && x.chain == c) { s = &x; break; } if (x.last < old->last) old = &x; }
        if (!s) { s = old; *s = {p, c, 0, 0}; }
        ++s->n; s->last = t;
        if (p == f->pid && c == f->chain) {
            if (f->last && t > f->last) { f->ring[f->head] = {t, float(1000.0 * double(t - f->last) / double(f->freq))}; f->head = (f->head + 1) % N; if (f->count < N) ++f->count; }
            f->last = t;
        }
        LeaveCriticalSection(&f->cs);
    }
    static DWORD WINAPI run(void* a) { TRACEHANDLE t = ((Frames*)a)->trace; ProcessTrace(&t, 1, 0, 0); return 0; }
    bool open() {
        InitializeCriticalSection(&cs); LARGE_INTEGER q; QueryPerformanceFrequency(&q); freq = q.QuadPart;
        static Props p; fill(p); ControlTraceW(0, name(), &p.p, EVENT_TRACE_CONTROL_STOP);      // one that a crash left behind
        fill(p); if ((error = StartTraceW(&session, name(), &p.p))) { session = 0; return false; }
        static const GUID dxg = {0x802ec45a, 0x1e99, 0x4b83, {0x99, 0x20, 0x87, 0xc9, 0x82, 0x77, 0xba, 0x9d}};
        // only event 469 leaves the kernel: the other presents of that keyword would be thrown away here anyway
        EventIds fb = {TRUE, 0, 1, {469}};
        EVENT_FILTER_DESCRIPTOR fd = {}; fd.Ptr = (ULONGLONG)&fb; fd.Size = sizeof fb; fd.Type = 0x80000200;
        ENABLE_TRACE_PARAMETERS ep = {}; ep.Version = ENABLE_TRACE_PARAMETERS_VERSION_2; ep.EnableFilterDesc = &fd; ep.FilterDescCount = 1;
        if ((error = EnableTraceEx2(session, &dxg, EVENT_CONTROL_CODE_ENABLE_PROVIDER, 4, 0x8000000, 0, 0, &ep))) { close(); return false; }
        static EVENT_TRACE_LOGFILEW l = {}; l.LoggerName = (LPWSTR)name(); l.ProcessTraceMode = PROCESS_TRACE_MODE_REAL_TIME | PROCESS_TRACE_MODE_RAW_TIMESTAMP | PROCESS_TRACE_MODE_EVENT_RECORD;
        l.EventRecordCallback = event; l.Context = this; trace = OpenTraceW(&l);
        if (trace == INVALID_PROCESSTRACE_HANDLE) { error = GetLastError(); trace = 0; close(); return false; }
        CloseHandle(CreateThread(0, 64 << 10, run, this, STACK_SIZE_PARAM_IS_A_RESERVATION, 0)); return on = true;
    }
    void close() { Props p; fill(p); if (session) ControlTraceW(session, 0, &p.p, EVENT_TRACE_CONTROL_STOP); if (trace) CloseTrace(trace); session = trace = 0; on = false; }
    // once a second: the program in front, its busiest stream. fps < 0 = nothing to count
    void read(double& fps, double& low) {
        fps = low = -1; if (!on) return;
        DWORD p = 0; GetWindowThreadProcessId(GetForegroundWindow(), &p);
        LARGE_INTEGER q; QueryPerformanceCounter(&q); long long now = q.QuadPart;
        static int bins[4000]; int n = 0, total = 0; double sum = 0;
        EnterCriticalSection(&cs);
        Stream* b = 0; for (auto& x : st) if (x.pid == p && now - x.last < 2 * freq && (!b || x.n > b->n)) b = &x;
        if (b && (b->pid != pid || (b->chain != chain && now - last > freq))) { pid = b->pid; chain = b->chain; last = 0; head = count = 0; }
        for (auto& x : st) x.n = 0;
        if (b && pid == p) {
            memset(bins, 0, sizeof bins);
            for (int i = 0; i < count; ++i) {
                Shot& s = ring[(head - 1 - i + N) % N]; if (now - s.at > 60 * freq) break;
                if (last - s.at < freq) { ++n; sum += s.ms; }
                int k = int(s.ms * 20); ++bins[k < 4000 ? k : 3999]; ++total;       // steps of 0.05 ms
            }
        }
        LeaveCriticalSection(&cs);
        if (n > 3 && sum > 0) fps = 1000.0 * n / sum;
        if (total > 100) { int over = total / 100, k = 3999; for (; k > 0 && (over -= bins[k]) >= 0; --k) {} low = 1000.0 / ((k + .5) / 20); }
    }
};

// ---- the processor (Intel): through the PawnIO driver Lmonitor already uses, with its signed read-only "IntelMSR" part
struct Processor {
    HANDLE h = 0; HRESULT(STDAPICALLTYPE* exec)(HANDLE, PCSTR, const ULONG64*, SIZE_T, PULONG64, SIZE_T, PSIZE_T) = 0;
    int tj = 0; double unit = 0; unsigned e0 = 0; ULONGLONG t0 = 0; HRESULT error = 0;
    bool msr(ULONG64 r, ULONG64& v) { SIZE_T n = 0; v = 0; return h && exec(h, "ioctl_read_msr", &r, 1, &v, 1, &n) == S_OK && n == 1; }
    void open(const BYTE* blob, SIZE_T size) {
        HMODULE m = LoadLibraryExW(L"C:\\Program Files\\PawnIO\\PawnIOLib.dll", 0, LOAD_WITH_ALTERED_SEARCH_PATH); if (!m) { error = GetLastError(); return; }
        auto op = (HRESULT(STDAPICALLTYPE*)(PHANDLE))GetProcAddress(m, "pawnio_open"); auto ld = (HRESULT(STDAPICALLTYPE*)(HANDLE, const UCHAR*, SIZE_T))GetProcAddress(m, "pawnio_load");
        exec = (decltype(exec))GetProcAddress(m, "pawnio_execute");
        if (!op || !ld || !exec || (error = op(&h)) || (error = ld(h, blob, size))) { h = 0; return; }
        ULONG64 v; if (msr(0x1A2, v)) tj = int(v >> 16) & 0xff; if (msr(0x606, v)) unit = 1.0 / (1u << ((v >> 8) & 0x1f));
    }
    void read(double& temp, double& watt) {
        temp = watt = -1; ULONG64 v;
        if (tj && msr(0x1B1, v)) temp = tj - int((v >> 16) & 0x7f);
        if (unit && msr(0x611, v)) { ULONGLONG t = GetTickCount64(); unsigned e = (unsigned)v; if (t0 && t > t0) watt = (e - e0) * unit * 1000.0 / double(t - t0); e0 = e; t0 = t; }
    }
};
