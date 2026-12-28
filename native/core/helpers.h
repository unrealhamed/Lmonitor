// Two small programs beside the core, each only where it is needed:
//   LmonitorSensors.exe (native/helper): graphics cards without NVIDIA's NVML, processors without Intel's registers, the fans of a mainboard.
//   PresentMon.exe, while a game is recorded: generated frames, the PC latency the game reports, how Windows shows it. (FPS is the core's own.)
#pragma once
#include "store.h"

static bool beside(const wchar_t* name, const wchar_t* dev, wchar_t* out) {      // in the program's folder; from the source: in the folder `dev`
    wchar_t here[MAX_PATH]; GetModuleFileNameW(0, here, MAX_PATH); *wcsrchr(here, L'\\') = 0; _snwprintf(out, MAX_PATH - 1, L"%ls\\%ls", here, name); if (GetFileAttributesW(out) != INVALID_FILE_ATTRIBUTES) return true;
    _snwprintf(out, MAX_PATH - 1, L"%ls\\_internal\\%ls", here, name); if (GetFileAttributesW(out) != INVALID_FILE_ATTRIBUTES) return true; _snwprintf(out, MAX_PATH - 1, L"%ls\\%ls\\%ls", here, dev, name); return GetFileAttributesW(out) != INVALID_FILE_ATTRIBUTES;
}
struct Child {                                  // a program without a window whose lines are read by a thread; it ends with the core (job)
    HANDLE proc = 0, in = 0, out = 0, thread = 0; volatile bool over = true; void (*line)(void*, char*) = 0; void* who = 0;
    static HANDLE job() { static HANDLE j = 0; if (!j) { j = CreateJobObjectW(0, 0); JOBOBJECT_EXTENDED_LIMIT_INFORMATION l = {}; l.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE; SetInformationJobObject(j, JobObjectExtendedLimitInformation, &l, sizeof l); } return j; }
    static DWORD WINAPI run(void* a) {
        Child& c = *(Child*)a; static const int N = 8192; char* b = (char*)malloc(N + 1); int n = 0; DWORD got;
        while (ReadFile(c.out, b + n, N - n, &got, 0) && got) { n += got; b[n] = 0; char* s = b; for (char* e; (e = strchr(s, '\n')); s = e + 1) { *e = 0; if (e > s && e[-1] == '\r') e[-1] = 0; c.line(c.who, s); } n = int(b + n - s); memmove(b, s, n); if (n == N) n = 0; }
        free(b); c.over = true; return 0;
    }
    bool start(wchar_t* cmd, void (*f)(void*, char*), void* w, DWORD prio) {
        stop(); line = f; who = w; SECURITY_ATTRIBUTES sa = {sizeof sa, 0, TRUE}; HANDLE ri, wo; if (!CreatePipe(&ri, &in, &sa, 0)) return false; if (!CreatePipe(&out, &wo, &sa, 1 << 16)) { CloseHandle(ri); CloseHandle(in); in = 0; return false; } SetHandleInformation(in, HANDLE_FLAG_INHERIT, 0); SetHandleInformation(out, HANDLE_FLAG_INHERIT, 0);
        STARTUPINFOW si = {}; si.cb = sizeof si; si.dwFlags = STARTF_USESTDHANDLES; si.hStdInput = ri; si.hStdOutput = si.hStdError = wo; PROCESS_INFORMATION pi; bool ok = CreateProcessW(0, cmd, 0, 0, TRUE, CREATE_NO_WINDOW | CREATE_SUSPENDED | prio, 0, 0, &si, &pi); CloseHandle(ri); CloseHandle(wo);
        if (!ok) { CloseHandle(in); CloseHandle(out); in = out = 0; return false; } AssignProcessToJobObject(job(), pi.hProcess); ResumeThread(pi.hThread); CloseHandle(pi.hThread); proc = pi.hProcess; over = false; thread = CreateThread(0, 1 << 16, run, this, STACK_SIZE_PARAM_IS_A_RESERVATION, 0); return true;
    }
    void say(const char* s) { DWORD n; if (in) WriteFile(in, s, (DWORD)strlen(s), &n, 0); }
    void stop(bool kill = false) { if (!proc) return; if (in) CloseHandle(in); in = 0; if (kill || WaitForSingleObject(proc, 1500)) TerminateProcess(proc, 0); if (thread) { WaitForSingleObject(thread, 2000); CloseHandle(thread); } CloseHandle(proc); if (out) CloseHandle(out); proc = out = thread = 0; over = true; }
};

struct Helper {
    enum { CPU = 1, GPU = 2, FANS = 4 }; Child c; CRITICAL_SECTION cs; int has = 0, tries = 0; double began = 0, period = 1, tCpu = -1e9, tGpu = -1e9, tFans = -1e9; volatile bool named = false; char cpuName[96] = "", gpuName[96] = "";
    double cpu[3], gpu[7]; FanList fans;
    Helper() { InitializeCriticalSection(&cs); }
    static double num(char*& s) { while (*s == ' ') ++s; double v = strncmp(s, "nan", 3) ? strtod(s, 0) : NAN; while (*s && *s != ' ') ++s; return v; }
    static void line(void* a, char* s) {
        Helper& h = *(Helper*)a; double t = secs(); EnterCriticalSection(&h.cs);
        if (!strncmp(s, "cpu ", 4)) { s += 4; for (double& v : h.cpu) v = num(s); h.tCpu = t; } else if (!strncmp(s, "gpu ", 4)) { s += 4; for (double& v : h.gpu) v = num(s); h.tGpu = t; }
        else if (!strncmp(s, "name gpu ", 9)) { strncpy(h.gpuName, s + 9, 95); _strlwr(h.gpuName); h.named = true; } else if (!strncmp(s, "name cpu ", 9)) { strncpy(h.cpuName, s + 9, 95); _strlwr(h.cpuName); }
        else if (!strncmp(s, "fans", 4)) { FanList f; for (char* p = strchr(s, '|'); p; ) { char* e = strchr(p + 1, '|'); if (e) *e = 0; char* q = strrchr(p + 1, '='); if (q) { *q = 0; char* v = q + 1; wchar_t w[40]; MultiByteToWideChar(CP_UTF8, 0, p + 1, -1, w, 40); w[39] = 0; f.add(w, num(v)); } p = e; } h.fans = f; h.tFans = t; }
        LeaveCriticalSection(&h.cs);
    }
    // which parts are wanted now. Started anew when that changes; at most a few times when it does not live
    void want(int parts, double every) {
        if (parts != has) { c.stop(); has = parts; tries = 0; tCpu = tGpu = tFans = -1e9; } else if (!parts || (!c.over && c.proc)) { if (parts && every != period) { period = every; char b[24]; snprintf(b, sizeof b, "p %.2f\n", every); c.say(b); } return; }
        if (!parts || tries >= 4 || (tries && secs() - began < 20)) return; ++tries; began = secs(); wchar_t exe[MAX_PATH], lib[MAX_PATH], cmd[3 * MAX_PATH]; if (!beside(L"LmonitorSensors.exe", L"..\\helper", exe) || !beside(L"LibreHardwareMonitorLib.dll", L"..\\..\\third_party", lib)) { tries = 4; return; }
        *wcsrchr(lib, L'\\') = 0; _snwprintf(cmd, 3 * MAX_PATH - 1, L"\"%ls\" \"%ls\"%ls%ls%ls", exe, lib, parts & CPU ? L" cpu" : L"", parts & GPU ? L" gpu" : L"", parts & FANS ? L" fans" : L""); period = 1; c.start(cmd, line, this, BELOW_NORMAL_PRIORITY_CLASS);
    }
    bool take(Gpu& g) { EnterCriticalSection(&cs); bool ok = secs() - tGpu < 6; double* d[] = {&g.use, &g.temp, &g.watt, &g.clk, &g.used, &g.total, &g.hot}; for (int i = 0; i < 7; ++i) *d[i] = ok ? gpu[i] : NAN; if (*gpuName) strcpy(g.name, gpuName); LeaveCriticalSection(&cs); return ok; }
    bool take(Processor& p) { EnterCriticalSection(&cs); bool ok = secs() - tCpu < 6; p.temp = ok ? cpu[0] : NAN; p.watt = ok ? cpu[1] : NAN; p.clk = ok ? cpu[2] : NAN; LeaveCriticalSection(&cs); return ok; }
    bool take(FanList& f) { EnterCriticalSection(&cs); bool ok = secs() - tFans < 6; if (ok) f = fans; else f.n = 0; LeaveCriticalSection(&cs); return ok && f.n; }
};

struct Kinds {                                  // what PresentMon knows more about the frames of the game that is recorded
    Child c; CRITICAL_SECTION cs; int iType = -1, iLat = -1, iMode = -1, iQpc = -1, lines = 0, all = 0, own = 0, nLat = 0, nr = 0; double sumLat = 0, last = 0, began = 0; float r[1024]; struct Mode { char name[44]; int n; } mode[8]; int nm = 0;
    Kinds() { InitializeCriticalSection(&cs); }
    static void line(void* a, char* s) {
        Kinds& k = *(Kinds*)a; char* f[64]; int n = 0; for (char* p = s; p && n < 64; ) { f[n++] = p; p = strchr(p, ','); if (p) *p++ = 0; } auto at = [&](int i) { return i >= 0 && i < n ? f[i] : (char*)""; };
        if (!k.lines) { if (n < 5) return; for (int i = 0; i < n; ++i) { if (!_stricmp(f[i], "FrameType")) k.iType = i; else if (!_stricmp(f[i], "MsPCLatency") || (k.iLat < 0 && (!_stricmp(f[i], "MsClickToPhotonLatency") || !_stricmp(f[i], "MsAllInputToPhotonLatency")))) k.iLat = i; else if (!_stricmp(f[i], "PresentMode")) k.iMode = i; else if (!_strnicmp(f[i], "CPUStartQPCTime", 15)) k.iQpc = i; } k.lines = 1; return; }
        EnterCriticalSection(&k.cs); ++k.lines; const char* ty = at(k.iType); bool rep = !_stricmp(ty, "Repeated"), mine = !*ty || !_stricmp(ty, "Application") || !_stricmp(ty, "NotSet") || !_stricmp(ty, "Unspecified") || !_stricmp(ty, "NA") || !_stricmp(ty, "Unknown"); ++k.all;
        if (mine && !rep) { double t = atof(at(k.iQpc)); if (k.last > 0 && t > k.last && t - k.last < 5000 && k.nr < 1024) k.r[k.nr++] = float(t - k.last); k.last = t; ++k.own; } char* e; double v = strtod(at(k.iLat), &e); if (e != at(k.iLat) && v > 0) { k.sumLat += v; ++k.nLat; }
        const char* m = at(k.iMode); if (*m) { int i = 0; while (i < k.nm && strncmp(k.mode[i].name, m, 40)) ++i; if (i < 8) { if (i == k.nm) { strncpy(k.mode[i].name, m, 40); k.mode[i].name[40] = 0; k.mode[i].n = 0; ++k.nm; } ++k.mode[i].n; } } LeaveCriticalSection(&k.cs);
    }
    void start(DWORD pid, bool again) {
        c.stop(true); lines = all = own = nLat = nr = 0; sumLat = last = 0; if (!again) nm = 0; began = secs(); wchar_t exe[MAX_PATH], cmd[2 * MAX_PATH]; if (!beside(L"PresentMon.exe", L"..\\..\\third_party", exe)) return;
        _snwprintf(cmd, 2 * MAX_PATH - 1, L"\"%ls\" --output_stdout --no_console_stats --qpc_time_ms --session_name LmonitorCoreKinds --stop_existing_session --no_track_gpu --no_track_input --track_frame_type --track_pc_latency --process_id %lu", exe, (unsigned long)pid); c.start(cmd, line, this, BELOW_NORMAL_PRIORITY_CLASS);
    }
    void stop() { c.stop(true); }
    // every 2 s: the share of generated frames, the rendered FPS and its intervals (when a quarter or more is generated), the latency. n: rendered intervals in w
    int take(double& gen, double& rfps, double& lat, float* w) {
        gen = rfps = lat = NAN; if (c.proc && lines <= 1 && secs() - began > 60) { stop(); return 0; }      // Windows gives it no frames on this PC: it need not run
        EnterCriticalSection(&cs); int n = 0; if (all >= 10 && iType >= 0) gen = fmax(0, 1 - double(own) / all); if (nLat) lat = sumLat / nLat; if (gen >= .25 && nr >= 5) { double s = 0; for (n = 0; n < nr; ++n) { w[n] = r[n]; s += r[n]; } rfps = 1000 * n / s; } all = own = nLat = nr = 0; sumLat = 0; LeaveCriticalSection(&cs); return n;
    }
};
