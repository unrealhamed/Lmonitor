// real_frames.exe PID SECONDS OUT.csv: the moments at which one program handed its frames over, for real_game.py. Administrator. Nothing touches the program.
// The same two events the core listens to (sensors.h): the game's own call (DXGI Present, id 42) and the graphics kernel's queue (id 469). PresentMon needs more of them
// and gets nothing at all when Windows is in the state in which those are not sent; the kernel's event still comes then.
// OUT.csv: source (42 / 469), swap chain, moment in ms. Prints: how many of each, how many Windows lost, the error.
// zig c++ -target x86_64-windows-gnu -O2 -s -static real_frames.cpp -o real_frames.exe -ladvapi32
#define INITGUID
#include <windows.h>
#include <evntrace.h>
#include <evntcons.h>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cwchar>
#include <vector>

struct Row { unsigned long long chain; double ms; int id; };
struct Props { EVENT_TRACE_PROPERTIES p; wchar_t name[64]; };
struct Ids { BOOLEAN in; UCHAR reserved; USHORT count; USHORT id[1]; };
static std::vector<Row> rows; static DWORD pid; static double freq; static unsigned long long all;
static const wchar_t* NAME = L"LmonitorRealGameFrames";

static void fill(Props& q) {
    memset(&q, 0, sizeof q); q.p.Wnode.BufferSize = sizeof q; q.p.Wnode.ClientContext = 1; q.p.Wnode.Flags = WNODE_FLAG_TRACED_GUID;
    q.p.BufferSize = 64; q.p.MinimumBuffers = 16; q.p.MaximumBuffers = 64; q.p.LogFileMode = EVENT_TRACE_REAL_TIME_MODE; q.p.FlushTimer = 1; q.p.LoggerNameOffset = offsetof(Props, name);
}
static void WINAPI event(EVENT_RECORD* r) {
    ++all; if (r->EventHeader.ProcessId != pid) return;
    const BYTE* d = (const BYTE*)r->UserData; USHORT id = r->EventHeader.EventDescriptor.Id; double t = r->EventHeader.TimeStamp.QuadPart * 1000.0 / freq;
    if (id == 469) rows.push_back({r->UserDataLength >= 8 ? *(unsigned long long*)d : 0, t, 469});
    else if (id == 42 && r->UserDataLength >= 16 && !(*(unsigned*)(d + 8) & 1)) rows.push_back({*(unsigned long long*)d, t, 42});      // (flag 1: only a question, no picture)
}
static DWORD WINAPI run(void* t) { ProcessTrace((TRACEHANDLE*)t, 1, 0, 0); return 0; }
static ULONG enable(TRACEHANDLE s, const GUID& g, unsigned long long keyword, USHORT id) {
    Ids fb = {TRUE, 0, 1, {id}}; EVENT_FILTER_DESCRIPTOR fd = {}; fd.Ptr = (ULONGLONG)&fb; fd.Size = sizeof fb; fd.Type = 0x80000200;
    ENABLE_TRACE_PARAMETERS ep = {}; ep.Version = ENABLE_TRACE_PARAMETERS_VERSION_2; ep.EnableFilterDesc = &fd; ep.FilterDescCount = 1;
    return EnableTraceEx2(s, &g, EVENT_CONTROL_CODE_ENABLE_PROVIDER, 4, keyword, 0, 0, &ep);
}
int main(int n, char** a) {
    if (n < 4) return 2;
    pid = atoi(a[1]); LARGE_INTEGER q; QueryPerformanceFrequency(&q); freq = (double)q.QuadPart; rows.reserve(1 << 16);
    static Props p; fill(p); ControlTraceW(0, NAME, &p.p, EVENT_TRACE_CONTROL_STOP); fill(p); TRACEHANDLE s = 0, t; ULONG e = StartTraceW(&s, NAME, &p.p);
    if (e) { printf("StartTrace error %lu\n", e); return 1; }
    static const GUID kernel = {0x802ec45a, 0x1e99, 0x4b83, {0x99, 0x20, 0x87, 0xc9, 0x82, 0x77, 0xba, 0x9d}}, dxgi = {0xca11c036, 0x0102, 0x4a2d, {0xa6, 0xad, 0xf0, 0x3c, 0xfe, 0xd5, 0xd3, 0xc9}};
    ULONG e1 = enable(s, kernel, 0x8000000, 469), e2 = enable(s, dxgi, 0, 42);
    EVENT_TRACE_LOGFILEW l = {}; l.LoggerName = (LPWSTR)NAME; l.ProcessTraceMode = PROCESS_TRACE_MODE_REAL_TIME | PROCESS_TRACE_MODE_RAW_TIMESTAMP | PROCESS_TRACE_MODE_EVENT_RECORD; l.EventRecordCallback = event;
    t = OpenTraceW(&l); HANDLE h = t == INVALID_PROCESSTRACE_HANDLE ? 0 : CreateThread(0, 0, run, &t, 0, 0);
    if (h) Sleep((DWORD)(atof(a[2]) * 1000));
    fill(p); ControlTraceW(s, 0, &p.p, EVENT_TRACE_CONTROL_STOP); if (h) { WaitForSingleObject(h, 5000); CloseTrace(t); }
    int k = 0, x = 0; FILE* f = fopen(a[3], "w"); if (!f) { printf("cannot write\n"); return 1; }
    fprintf(f, "source,chain,ms\n"); for (auto& r : rows) { fprintf(f, "%d,%llu,%.4f\n", r.id, r.chain, r.ms); ++(r.id == 469 ? k : x); } fclose(f);
    printf("kernel %d, dxgi %d, events %llu, lost %lu, errors %lu %lu%s\n", k, x, all, p.p.EventsLost, e1, e2, h ? "" : ", not opened"); return 0;
}
