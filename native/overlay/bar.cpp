// Lmonitor: a sample of the overlay bar in plain C++ (Win32 + GDI+), to compare its cost with the Python one.
// Read only. FPS and the processor's temperature / power need administrator rights; without them they are a dash.
// /log FILE: every second the readings and what the program itself uses (private MB, CPU ms) go to that file.
// Start it once: the bar appears. Start it again: it closes.
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <objidl.h>
#include <gdiplus.h>
#include <wchar.h>
#include <math.h>
#include <stdio.h>
#include "sensors.h"
#include <psapi.h>
using namespace Gdiplus;

static const ARGB WHITE = 0xffffffff, YELLOW = 0xffffd400, RED = 0xffff3b30, DARKRED = 0xffe0163c;
static const int PX = 15, MARGIN = 12, PAD = 13, H = 30;
static int rnd(double v) { return (int)floor(v + 0.5); }

// ---- NVIDIA (nvml.dll and nvapi64.dll of the driver)
typedef int (*F0)(); typedef int (*FH)(unsigned, void**);
struct Util { unsigned gpu, mem; }; struct Mem { unsigned long long total, free, used; };
struct Therm { unsigned version, mask; int reserved[8]; int t[32]; };
static struct Gpu {
    void* dev = 0; int (*util)(void*, Util*) = 0; int (*temp)(void*, int, unsigned*) = 0;
    int (*power)(void*, unsigned*) = 0; int (*memory)(void*, Mem*) = 0;
    void* api = 0; int (*therm)(void*, Therm*) = 0; unsigned mask = 0;
    static unsigned ver() { return sizeof(Therm) | (2u << 16); }
    void open() {
        if (HMODULE m = LoadLibraryExW(L"nvml.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32)) {
            F0 init = (F0)GetProcAddress(m, "nvmlInit_v2"); FH get = (FH)GetProcAddress(m, "nvmlDeviceGetHandleByIndex_v2");
            util = (decltype(util))GetProcAddress(m, "nvmlDeviceGetUtilizationRates");
            temp = (decltype(temp))GetProcAddress(m, "nvmlDeviceGetTemperature");
            power = (decltype(power))GetProcAddress(m, "nvmlDeviceGetPowerUsage");
            memory = (decltype(memory))GetProcAddress(m, "nvmlDeviceGetMemoryInfo");
            if (!init || !get || !util || !temp || !power || !memory || init() != 0 || get(0, &dev) != 0) dev = 0;
        }
        if (HMODULE m = LoadLibraryExW(L"nvapi64.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32)) {
            auto q = (void* (*)(unsigned))GetProcAddress(m, "nvapi_QueryInterface");
            if (!q) return;
            F0 init = (F0)q(0x0150E828); auto list = (int (*)(void**, unsigned*))q(0xE5AC921F);
            therm = (decltype(therm))q(0x65FE3AAD);
            void* g[64] = {}; unsigned n = 0;
            if (!init || !list || !therm || init() != 0 || list(g, &n) != 0 || !n) { therm = 0; return; }
            api = g[0];
            for (int b = 0; b < 32; ++b) { Therm s = {}; s.version = ver(); s.mask = mask | (1u << b); if (therm(api, &s)) break; mask |= 1u << b; }
        }
    }
    double hot() {
        if (!therm || !(mask & 2)) return -1;
        Therm s = {}; s.version = ver(); s.mask = mask;
        return therm(api, &s) ? -1 : s.t[1] / 256.0;
    }
} gpu;

// ---- fans of an ASUS laptop (the same question Lmonitor asks)
static HANDLE asus = INVALID_HANDLE_VALUE;
static int fan(unsigned id) {
    if (asus == INVALID_HANDLE_VALUE) return -1;
    unsigned in[4] = {0x53545344, 8, id, 0}, out[4] = {}; DWORD n = 0;
    if (!DeviceIoControl(asus, 0x0022240C, in, 16, out, 16, &n, 0) || !(out[0] & 0x10000)) return -1;
    return (int)(out[0] & 0xffff) * 100;
}

__asm__(".section .rdata,\"dr\"\n.globl msr_bin\nmsr_bin:\n.incbin \"IntelMSR.bin\"\n.globl msr_end\nmsr_end:\n.byte 0\n.text\n");
extern "C" const BYTE msr_bin[], msr_end[];
static Frames frames; static Processor chip; static FILE* logf_ = 0;
static ULONGLONG ft(const FILETIME& f) { return ((ULONGLONG)f.dwHighDateTime << 32) | f.dwLowDateTime; }
static double cpu() {
    static ULONGLONG i0 = 0, t0 = 0; FILETIME i, k, u; GetSystemTimes(&i, &k, &u);
    ULONGLONG i1 = ft(i), t1 = ft(k) + ft(u); double v = t0 && t1 > t0 ? 100.0 * (1 - double(i1 - i0) / double(t1 - t0)) : -1;
    i0 = i1; t0 = t1; return v;
}
static ARGB tone(double v, double y, double r, double d) { v = rnd(v); return v >= d ? DARKRED : v >= r ? RED : v >= y ? YELLOW : WHITE; }

// ---- the bar
struct Run { wchar_t s[40]; ARGB c; bool bold; int x; };
static Run runs[40]; static int nRuns, X, splits[8], nSplits;
static double adv; static HWND win; static HDC mem; static HBITMAP dib; static void* bits; static int dibW, posY = 64;
static void put(const wchar_t* s, ARGB c, bool bold) {
    if (nRuns == 40) return;
    Run& r = runs[nRuns++]; wcsncpy(r.s, s, 39); r.s[39] = 0; r.c = c; r.bold = bold; r.x = X; X += rnd(wcslen(s) * adv);
}
static void group(const wchar_t* name, ARGB c) {
    if (nRuns) { X += 8; splits[nSplits++] = X; X += 9; }
    put(name, c, true); X += 6;
}
static bool firstItem;
static void item(const wchar_t* tag, ARGB c, const wchar_t* f, ...) {
    wchar_t b[40]; va_list a; va_start(a, f); _vsnwprintf(b, 39, f, a); b[39] = 0; va_end(a);
    if (!firstItem) X += rnd(adv);
    firstItem = false;
    if (tag) { put(tag, 0xb8ffffff, false); X += rnd(adv); }
    put(b, c, true);
}
static void read() {
    nRuns = nSplits = 0; X = MARGIN + PAD;
    group(L"FPS", 0xc7ffffff); firstItem = true; 
    double fps, low, ct, cw; frames.read(fps, low); chip.read(ct, cw);
    if (fps >= 0) item(0, WHITE, L"%d", rnd(fps)); else item(0, WHITE, L"\x2013");
    if (low >= 0) item(L"1% Low", WHITE, L"%d", rnd(low)); else item(L"1% Low", WHITE, L"\x2013");
    if (gpu.dev) {
        Util u = {}; unsigned t = 0, w = 0; Mem m = {};
        group(L"GPU", 0xff76b900); firstItem = true;
        if (!gpu.util(gpu.dev, &u)) item(0, tone(u.gpu, 60, 85, 999), L"%u%%", u.gpu);
        if (!gpu.temp(gpu.dev, 0, &t)) item(0, tone(t, 65, 75, 80), L"%u\x00b0""C", t);
        if (!gpu.power(gpu.dev, &w)) item(0, WHITE, L"%dW", rnd(w / 1000.0));
        if (!gpu.memory(gpu.dev, &m) && m.total) item(0, tone(100.0 * m.used / m.total, 90, 95, 999), L"%.1f/%dGB", m.used / 1073741824.0, rnd(m.total / 1073741824.0));
        double h = gpu.hot(); if (h > 0) item(L"hot", tone(h, 85, 95, 105), L"%d\x00b0""C", rnd(h));
    }
    double c = cpu(); group(L"CPU", 0xff2a9df4); firstItem = true;
    if (c >= 0) item(0, tone(c, 55, 80, 999), L"%d%%", rnd(c)); else item(0, WHITE, L"\x2013");
    if (ct >= 0) item(0, tone(ct, 70, 85, 90), L"%d\x00b0""C", rnd(ct)); else item(0, WHITE, L"\x2013\x00b0""C");
    if (cw >= 0) item(0, WHITE, L"%dW", rnd(cw));
    MEMORYSTATUSEX s = {sizeof s}; GlobalMemoryStatusEx(&s);
    group(L"RAM", 0xffb0b0b0); firstItem = true; item(0, tone(s.dwMemoryLoad, 75, 90, 999), L"%u%%", (unsigned)s.dwMemoryLoad);
    if (logf_) {
        PROCESS_MEMORY_COUNTERS_EX m = {}; m.cb = sizeof m; GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS*)&m, sizeof m);
        FILETIME x, k, u; GetProcessTimes(GetCurrentProcess(), &x, &x, &k, &u);
        fprintf(logf_, "%llu fps %.1f low %.1f cpu %.0f temp %.0f watt %.1f | private %.1f MB working %.1f MB cpu_ms %.1f events %llu etw %u pawn %lx\n", GetTickCount64(), fps, low, c, ct, cw, m.PrivateUsage / 1048576.0, m.WorkingSetSize / 1048576.0, (ft(k) + ft(u)) / 1e4, frames.events, frames.error, (unsigned long)chip.error);
        fflush(logf_);
    }
    int a = fan(0x00110013), b = fan(0x00110014);
    if (a >= 0 || b >= 0) {
        group(L"FAN", 0xff3fd0c2); firstItem = true;
        if (a >= 0) item(L"CPU", WHITE, L"%d", a);
        if (b >= 0) item(a >= 0 ? L"\x00b7 GPU" : L"GPU", WHITE, L"%d rpm", b);
    }
}
static void capsule(GraphicsPath& p, REAL x, REAL y, REAL w, REAL h) {
    p.AddArc(x, y, h, h, 90, 180); p.AddArc(x + w - h, y, h, h, 270, 180); p.CloseFigure();
}
static void draw() {
    int W = X + PAD + MARGIN, HH = H + 2 * MARGIN;
    if (!dib || W > dibW) {                     // the picture only grows, in steps: no new memory every second
        if (dib) DeleteObject(dib);
        dibW = (W + 63) / 64 * 64;
        BITMAPINFO bi = {}; bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = dibW; bi.bmiHeader.biHeight = -HH;
        bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32;
        dib = CreateDIBSection(0, &bi, DIB_RGB_COLORS, &bits, 0, 0); SelectObject(mem, dib);
    }
    GdiFlush();
    {
        Bitmap bm(dibW, HH, dibW * 4, PixelFormat32bppPARGB, (BYTE*)bits); Graphics g(&bm); g.Clear(0);
        g.SetSmoothingMode(SmoothingModeAntiAlias); g.SetPixelOffsetMode(PixelOffsetModeHalf); g.SetTextRenderingHint(TextRenderingHintAntiAlias);
        REAL w = REAL(W - 2 * MARGIN), m = MARGIN;
        for (int n = 1; n <= 5; ++n) {          // the soft shadow
            REAL o = REAL(10 * pow(n / 5.0, 1.5)); GraphicsPath p; capsule(p, m - o, m - o, w + 2 * o, H + 2 * o + n * 0.4f);
            GraphicsPath in; capsule(in, m, m, w, H); p.AddPath(&in, FALSE); SolidBrush b(Color(13, 0, 0, 0)); g.FillPath(&b, &p);
        }
        GraphicsPath p; capsule(p, m, m, w, H);
        LinearGradientBrush lg(PointF(0, m - 1), PointF(0, m + H + 1), Color(102, 19, 21, 27), Color(102, 11, 12, 16)); g.FillPath(&lg, &p);
        GraphicsPath e; capsule(e, m + .5f, m + .5f, w - 1, H - 1); Pen pen(Color(33, 255, 255, 255), 1); g.DrawPath(&pen, &e);
        SolidBrush line(Color(51, 255, 255, 255));
        for (int i = 0; i < nSplits; ++i) g.FillRectangle(&line, splits[i], MARGIN + (H - PX) / 2, 1, PX);
        FontFamily fam(L"Consolas"); Font reg(&fam, (REAL)PX, FontStyleRegular, UnitPixel), bold(&fam, (REAL)PX, FontStyleBold, UnitPixel);
        StringFormat sf(StringFormat::GenericTypographic()); REAL y = m + (H - fam.GetLineSpacing(FontStyleBold) * (REAL)PX / fam.GetEmHeight(FontStyleBold)) / 2;
        // the background is only 40 % solid: a soft dark edge under the text, as in the app
        for (int i = 0; i < nRuns; ++i) {
            Run& r = runs[i]; Font* f = r.bold ? &bold : &reg; SolidBrush d(Color(40, 0, 0, 0)), b((Color)r.c);
            g.DrawString(r.s, -1, f, PointF((REAL)r.x, y + 1), &sf, &d); g.DrawString(r.s, -1, f, PointF((REAL)r.x, y), &sf, &b);
        }
    }
    int sw = GetSystemMetrics(SM_CXSCREEN); POINT at = {(sw - W) / 2, posY}, o = {0, 0}; SIZE sz = {W, HH};
    BLENDFUNCTION bf = {AC_SRC_OVER, 0, 255, AC_SRC_ALPHA};
    UpdateLayeredWindow(win, 0, &at, &sz, mem, &o, 0, &bf, ULW_ALPHA);
}
static LONG WINAPI crashed(EXCEPTION_POINTERS* e) {     // the log says why it ended
    if (logf_) { fprintf(logf_, "CRASH %lx at +%llx\n", (unsigned long)e->ExceptionRecord->ExceptionCode, (ULONGLONG)e->ExceptionRecord->ExceptionAddress - (ULONGLONG)GetModuleHandleW(0)); fflush(logf_); }
    return EXCEPTION_EXECUTE_HANDLER;
}
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == WM_TIMER) { read(); draw(); return 0; }
    if (m == WM_DESTROY) { PostQuitMessage(0); return 0; }
    return DefWindowProcW(h, m, w, l);
}
int WINAPI wWinMain(HINSTANCE hi, HINSTANCE, PWSTR args, int) {
    if (HWND old = FindWindowW(L"LmonitorCppSample", 0)) {       // a double click on "run" is not a wish to close it
        FILETIME a, x; DWORD p = 0; GetWindowThreadProcessId(old, &p); HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, p); GetSystemTimeAsFileTime(&x);
        FILETIME e, k, u; bool young = h && GetProcessTimes(h, &a, &e, &k, &u) && ft(x) - ft(a) < 100000000ull;
        if (!young) PostMessageW(old, WM_CLOSE, 0, 0);
        return 0;
    }
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    GdiplusStartupInput si; ULONG_PTR tok; GdiplusStartup(&tok, &si, 0);
    { FontFamily fam(L"Consolas"); adv = PX * 0.5498; }
    gpu.open(); asus = CreateFileW(L"\\\\.\\ATKACPI", GENERIC_READ | GENERIC_WRITE, 3, 0, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, 0);
    if (!wcsncmp(args, L"/log ", 5)) { logf_ = _wfopen(args + 5, L"w"); SetUnhandledExceptionFilter(crashed); }
    frames.open(); chip.open(msr_bin, msr_end - msr_bin);
    WNDCLASSW c = {}; c.lpfnWndProc = proc; c.hInstance = hi; c.lpszClassName = L"LmonitorCppSample"; RegisterClassW(&c);
    win = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST, c.lpszClassName, L"Lmonitor C++ sample", WS_POPUP, 0, 0, 1, 1, 0, 0, hi, 0);
    mem = CreateCompatibleDC(0); cpu(); read(); draw(); ShowWindow(win, SW_SHOWNOACTIVATE); SetTimer(win, 1, 1000, 0);
    MSG m; while (GetMessageW(&m, 0, 0, 0) > 0) DispatchMessageW(&m);
    if (logf_) { fprintf(logf_, "closed by the user\n"); fclose(logf_); }
    frames.close();
    return 0;
}
