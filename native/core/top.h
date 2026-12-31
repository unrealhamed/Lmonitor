// "What uses the most" on the phone (1.47.0): the five busiest programs of the processor, RAM, the graphics card and VRAM. Only while a phone
// looks at that part and the person allowed it (phone_apps, off by default); never in safe mode. Nothing is opened or asked of the programs
// themselves: one call of Windows lists them all, and Windows' own counters (those of the Task Manager) tell the graphics card's share.
// A thread of its own that ends, and gives everything back, a few seconds after the last question.
#pragma once
#include "session.h"
#include <pdh.h>
#include <pdhmsg.h>

struct Top {
    enum { MOST = 5 }; struct One { wchar_t name[64]; double cpu, ram, gpu, vram; };
    struct Old { unsigned pid; unsigned long long t; }; CRITICAL_SECTION cs; HANDLE thread = 0; volatile double asked = -1e9; bool ready = false, gpuOk = false; One* a = 0; int n = 0;
    void init() { InitializeCriticalSection(&cs); }
    One* of(One* l, int& k, const wchar_t* name) { for (int i = 0; i < k; ++i) if (!_wcsicmp(l[i].name, name)) return l + i; if (k == 512) return 0; memset(l + k, 0, sizeof(One)); wcscpy(l[k].name, name); return l + k++; }

    // the graphics card with the most memory of its own: a laptop's second one must not be mixed in (asked of the driver's list, no device is opened)
    static bool card(unsigned long long& luid) {
        struct Info { UINT h; LUID luid; ULONG src; BOOL b; } in[16]; struct List { ULONG n; Info* p; } l = {16, in}; struct Ask { UINT h; int type; void* p; UINT size; }; struct Shut { UINT h; }; typedef LONG(WINAPI* F)(void*);
        HMODULE g = GetModuleHandleW(L"gdi32.dll"); F list = (F)GetProcAddress(g, "D3DKMTEnumAdapters2"), ask = (F)GetProcAddress(g, "D3DKMTQueryAdapterInfo"), shut = (F)GetProcAddress(g, "D3DKMTCloseAdapter"); if (!list || !ask || !shut || list(&l)) return false;
        unsigned long long best = 0; for (ULONG i = 0; i < l.n && i < 16; ++i) { unsigned long long m[3] = {}; Ask q = {in[i].h, 3, m, sizeof m}; if (!ask(&q) && m[0] > best) { best = m[0]; luid = (unsigned long long)(ULONG)in[i].luid.HighPart << 32 | in[i].luid.LowPart; } Shut s = {in[i].h}; shut(&s); } return best > 0;
    }
    struct Pid { unsigned pid; double gpu, vram; };
    // "pid_1234_luid_0x00000000_0x0000ABCD_phys_0_eng_3_engtype_3D"
    static bool parts(const wchar_t* s, unsigned& pid, unsigned long long& luid, int& eng) { unsigned hi = 0, lo = 0; eng = -1; if (swscanf(s, L"pid_%u_luid_0x%x_0x%x", &pid, &hi, &lo) != 3) return false; luid = (unsigned long long)hi << 32 | lo; if (const wchar_t* e = wcsstr(s, L"_eng_")) eng = _wtoi(e + 5); return true; }

    void run() {
        PDH_HQUERY q = 0; PDH_HCOUNTER use = 0, mem = 0; bool g = !PdhOpenQueryW(0, 0, &q) && !PdhAddEnglishCounterW(q, L"\\GPU Engine(*)\\Utilization Percentage", 0, &use) && !PdhAddEnglishCounterW(q, L"\\GPU Process Memory(*)\\Dedicated Usage", 0, &mem); unsigned long long luid = 0; bool one = card(luid);
        SYSTEM_INFO si; GetSystemInfo(&si); BYTE* buf = 0; ULONG size = 1 << 19; Old *old = 0; int nOld = 0; double at = 0; One* l = (One*)malloc(sizeof(One) * 512); Pid* pids = (Pid*)malloc(sizeof(Pid) * 1024); BYTE* arr = 0; DWORD room = 0;
        for (int round = 0; secs() - asked < 6; ++round) {
            int np = 0; bool has = g && !PdhCollectQueryData(q) && round;
            auto pid_of = [&](unsigned p) -> Pid* { for (int i = 0; i < np; ++i) if (pids[i].pid == p) return pids + i; if (np == 1024) return 0; pids[np] = {p, 0, 0}; return pids + np++; };
            for (int w = 0; w < 2 && has; ++w) {
                DWORD z = room, c = 0; PDH_STATUS s = PdhGetFormattedCounterArrayW(w ? mem : use, PDH_FMT_DOUBLE | PDH_FMT_NOCAP100, &z, &c, (PDH_FMT_COUNTERVALUE_ITEM_W*)arr);
                if (s == (PDH_STATUS)PDH_MORE_DATA) { free(arr); room = z + 65536; arr = (BYTE*)malloc(room); z = room; s = PdhGetFormattedCounterArrayW(w ? mem : use, PDH_FMT_DOUBLE | PDH_FMT_NOCAP100, &z, &c, (PDH_FMT_COUNTERVALUE_ITEM_W*)arr); } if (s) { has = w > 0; break; }
                auto* it = (PDH_FMT_COUNTERVALUE_ITEM_W*)arr; for (DWORD i = 0; i < c; ++i) { unsigned p; unsigned long long u; int e; double v = it[i].FmtValue.doubleValue; if (it[i].FmtValue.CStatus > 1 || !(v > 0) || !parts(it[i].szName, p, u, e) || (one && u != luid)) continue; if (Pid* d = pid_of(p)) { if (w) d->vram += v; else d->gpu = fmax(d->gpu, v); } }      // (a program's busiest engine, as in the Task Manager)
            }
            LONG st = 0; ULONG need = 0; for (int i = 0; i < 6; ++i) { if (!buf) buf = (BYTE*)malloc(size); if ((st = ntq()(5, buf, size, &need)) != (LONG)0xC0000004) break; free(buf); buf = 0; size = need + 65536 > size * 2 ? need + 65536 : size * 2; } if (st || !buf) break;
            double now = secs(), dt = now - at; bool first = !round; at = now; Old* fresh = (Old*)malloc(sizeof(Old) * 4096); int m = 0, k = 0;
            for (BYTE* p = buf;; p += *(ULONG*)p) {
                unsigned pid = (unsigned)*(ULONG64*)(p + 80); unsigned long long t = *(ULONG64*)(p + 40) + *(ULONG64*)(p + 48); int ln = *(USHORT*)(p + 56) / 2; wchar_t* s = *(wchar_t**)(p + 64); if (m < 4096) fresh[m++] = {pid, t};
                if (pid && s && ln) { wchar_t name[64]; if (ln > 63) ln = 63; memcpy(name, s, ln * 2); name[ln] = 0; if (listed(name, L"|memory compression|memcompression|registry|secure system|")) { if (!*(ULONG*)p) break; continue; } if (One* e = of(l, k, name)) { e->ram += *(ULONG64*)(p + 8) / 1048576.0; if (!first) for (int i = 0; i < nOld; ++i) if (old[i].pid == pid) { if (t >= old[i].t) e->cpu += (t - old[i].t) / 1e5 / dt / si.dwNumberOfProcessors; break; } if (has) for (int i = 0; i < np; ++i) if (pids[i].pid == pid) { e->gpu += pids[i].gpu; e->vram += pids[i].vram / 1048576; break; } } }      // (RAM: what belongs to it alone, as in the Task Manager)
                if (!*(ULONG*)p) break;
            }
            free(old); old = fresh; nOld = m;
            if (!first) { EnterCriticalSection(&cs); if (!a) a = (One*)malloc(sizeof(One) * 512); memcpy(a, l, sizeof(One) * k); n = k; ready = true; gpuOk = has; LeaveCriticalSection(&cs); }
            for (int i = 0; i < (first ? 10 : 20) && secs() - asked < 6; ++i) Sleep(100);
        }
        if (q) PdhCloseQuery(q); free(buf); free(old); free(l); free(pids); free(arr); EnterCriticalSection(&cs); free(a); a = 0; n = 0; ready = false; LeaveCriticalSection(&cs);
    }
    static DWORD WINAPI main_(void* p) { ((Top*)p)->run(); return 0; }

    // the answer for one part: "wait" until the first reading is there (a second), then the programs as [name, amount]: % or MB
    void write(Buf& b, const char* part) {
        asked = secs(); if (thread && WaitForSingleObject(thread, 0) == WAIT_OBJECT_0) { CloseHandle(thread); thread = 0; } if (!thread) thread = CreateThread(0, 1 << 18, main_, this, STACK_SIZE_PARAM_IS_A_RESERVATION, 0);
        int w = !strcmp(part, "cpu") ? 0 : !strcmp(part, "ram") ? 1 : !strcmp(part, "gpu") ? 2 : !strcmp(part, "vram") ? 3 : -1; EnterCriticalSection(&cs); const double least[] = {.1, 20, .5, 10};
        if (w < 0 || (ready && w > 1 && !gpuOk)) b.add(", \"none\": true"); else if (!ready) b.add(", \"wait\": true");
        else {
            auto v = [&](int i) { return w == 0 ? a[i].cpu : w == 1 ? a[i].ram : w == 2 ? fmin(100, a[i].gpu) : a[i].vram; }; bool used[512] = {}; b.add(", \"top\": [");
            for (int k = 0; k < MOST; ++k) { int best = -1; for (int i = 0; i < n; ++i) if (!used[i] && v(i) >= least[w] && (best < 0 || v(i) > v(best))) best = i; if (best < 0) break; used[best] = true; char u[200]; utf8(a[best].name, u, sizeof u); b.add(k ? ", [" : "["); b.str(u); b.f(", %.1f]", v(best)); } b.add("]");
        }
        LeaveCriticalSection(&cs);
    }
};
