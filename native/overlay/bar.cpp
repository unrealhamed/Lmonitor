// Lmonitor's part that works beside a game, in plain C++ (Win32 + GDI+, no Qt): the overlay bar (Custom look), the sensors, FPS, the
// recording of every game, warnings and the icon beside the clock. An experiment to compare its cost with the Python app. Read only.
// LmonitorBarSample.exe [/log FILE] [/y N] [/quiet] [/for N] [/shot FILE] [/fake]    started again: it closes.
//   /log: every second the readings and what the program itself uses. /y: distance from the top of the screen.
//   /shot FILE: the picture of the bar goes to that file each time it is drawn (width, height, then its pixels).
//   /for N: it closes by itself after N seconds.
//   /quiet: the bar is composed and handed to Windows, but invisible. /fake: made-up frames of the program in front (a test without administrator).
// Sessions go to "data\sessions.db" beside the program, never to the app's own file. The look comes from the app's settings (only read).
#include <windows.h>
#include <objidl.h>
#include <gdiplus.h>
#include <shellapi.h>
#include <stdio.h>
#include "session.h"
#include <psapi.h>
using namespace Gdiplus;

static const ARGB WHITE = 0xffffffff, YELLOW = 0xffffd400, RED = 0xffff3b30, DARKRED = 0xffe0163c;
static int rnd(double v) { return (int)floor(v + 0.5); }
__asm__(".section .rdata,\"dr\"\n.globl msr_bin\nmsr_bin:\n.incbin \"IntelMSR.bin\"\n.globl msr_end\nmsr_end:\n.byte 0\n.text\n");
extern "C" const BYTE msr_bin[], msr_end[];
static Frames frames; static Gpu gpu; static Processor chip; static Fans fans; static Store store; static FILE* logf_ = 0;
static HWND win; static volatile bool shown = true, stop_ = false, markWanted = false; static HANDLE wake, worker; static bool quiet, fake; static wchar_t* shotTo = 0; static int lasts = 0;
static CRITICAL_SECTION view; static Alerts alerts; static volatile int warned = -1; static HANDLE uiThread;
static double spent(HANDLE t) { FILETIME a, b, k, u; return GetThreadTimes(t, &a, &b, &k, &u) ? (ft(k) + ft(u)) / 1e4 : 0; }

// ---- the look: the app's own settings
static double K = 1; static int PX = 15, MARGIN = 12, PADX = 13, H = 30, posY = 0; static double alphaV = .4; static int overlayKey = VK_F9; static bool careful = true;
struct Item { char key[8]; }; struct Group { char name[8]; Item it[8]; int n; }; static Group groups[8]; static int nGroups;
static void settings() {
    wchar_t p[MAX_PATH]; DWORD n = GetEnvironmentVariableW(L"APPDATA", p, MAX_PATH - 40); if (!n) return; wcscat(p, L"\\Lmonitor\\settings.json");
    static const char fallback[] = "{\"show\": {\"fps\": true, \"low\": true, \"g_use\": true, \"g_temp\": true, \"c_use\": true, \"c_temp\": true, \"r_use\": true}}"; char* text = 0;
    if (FILE* f = _wfopen(p, L"rb")) { fseek(f, 0, SEEK_END); long k = ftell(f); rewind(f); text = (char*)calloc(k + 1, 1); if (fread(text, 1, k, f) != (size_t)k) text[0] = 0; fclose(f); }
    Json j{text && *text == '{' ? text : fallback}; double t = j.get("text").num(11);
    K = t / 11; PX = rnd(t * 1.4); MARGIN = rnd(12 * K); PADX = rnd(13 * K); H = rnd(PX * 1.35) + 2 * rnd(5 * K); alphaV = j.get("alpha").num(60) / 100;
    alerts.cpu = j.get("alert_cpu").num(90); alerts.gpu = j.get("alert_gpu").num(85);
    bool on = j.get("alerts_on").yes(true); for (int i = 0; i < Alerts::N; ++i) alerts.off[i] = !on;
    j.get("alerts_off").each([](Json x) { for (int i = 0; i < Alerts::N; ++i) if (x.is(Alerts::rule(i)->group)) alerts.off[i] = true; });
    careful = !j.get("safe_mode").is("off");
    Json key = j.get("overlay_key"); if (key.s && key.s[1] == 'F' && key.s[2] >= '1' && key.s[2] <= '9') overlayKey = VK_F1 + atoi(key.s + 2) - 1;
    static const char* order[][9] = {{"FPS", "fps", "avg", "low", "ft"}, {"GPU", "g_use", "g_temp", "g_pow", "g_clk", "g_mem", "g_hot"}, {"CPU", "c_use", "c_temp", "c_pow", "c_clk"}, {"RAM", "r_use", "r_amt", "r_swap"}, {"FAN", "fans"}};
    Json show = j.get("show"), names = j.get("order").get("groups"), items = j.get("order").get("items");
    auto add = [&](int o) {
        Group g = {}; strcpy(g.name, order[o][0]);
        auto one = [&](const char* k) { if (g.n < 8 && show.get(k).yes(false)) strcpy(g.it[g.n++].key, k); };
        Json mine = items.get(g.name); if (mine.s) mine.each([&](Json x) { for (int i = 1; i < 9 && order[o][i]; ++i) if (x.is(order[o][i])) one(order[o][i]); }); else for (int i = 1; i < 9 && order[o][i]; ++i) one(order[o][i]);
        if (g.n && nGroups < 8) groups[nGroups++] = g;
    };
    if (names.s) names.each([&](Json x) { for (int o = 0; o < 5; ++o) if (x.is(order[o][0])) add(o); }); else for (int o = 0; o < 5; ++o) add(o);
    free(text);
}

// ---- what stands on the bar
struct Run { wchar_t s[40]; ARGB c; bool bold; int x; };
struct Bar { Run runs[48]; int n, splits[8], ns, width; }; static Bar bars[2]; static int now_ = 0;      // written by the worker, drawn by the window
static double adv; static Bar* B; static int X; static bool firstItem;
static ARGB tone(double v, double y, double r, double d) { v = rnd(v); return v >= d ? DARKRED : v >= r ? RED : v >= y ? YELLOW : WHITE; }
static void put(const wchar_t* s, ARGB c, bool bold) { if (B->n == 48) return; Run& r = B->runs[B->n++]; wcsncpy(r.s, s, 39); r.s[39] = 0; r.c = c; r.bold = bold; r.x = X; X += rnd(wcslen(s) * adv); }
static void item(const wchar_t* tag, ARGB c, double v, const wchar_t* f, ...) {
    wchar_t b[40]; if (isfinite(v)) { va_list a; va_start(a, f); _vsnwprintf(b, 39, f, a); b[39] = 0; va_end(a); } else wcscpy(b, L"\x2013");
    if (!firstItem) X += rnd(adv); firstItem = false;
    if (tag) { put(tag, 0xb8ffffff, false); X += rnd(adv); }
    put(b, c, true);
}
struct Now { double fps, avg, low, ms, cpu; MEMORYSTATUSEX m; };
static void compose(const Now& v) {
    static int held[8]; static double shorter[8]; double t = secs(); Bar next; memset(&next, 0, sizeof next); B = &next; X = MARGIN + PADX;
    auto G = [](double x) { return x / 1073741824.0; };
    for (int g = 0; g < nGroups; ++g) {
        Group& q = groups[g]; char a = q.name[0], b = q.name[1];
        if (g) { X += rnd(8 * K); B->splits[B->ns++] = X; X += rnd(9 * K); }
        wchar_t nm[8]; for (int i = 0; i < 8; ++i) nm[i] = q.name[i];
        put(nm, a == 'G' ? 0xff76b900 : a == 'C' ? 0xff2a9df4 : a == 'R' ? 0xffb0b0b0 : b == 'A' ? 0xff3fd0c2 : 0xc7ffffff, true); X += rnd(6 * K);
        int x0 = X; firstItem = true;
        for (int i = 0; i < q.n; ++i) {
            const char* k = q.it[i].key; auto is = [&](const char* s) { return !strcmp(k, s); };
            if (is("fps")) item(0, WHITE, v.fps, L"%d", rnd(v.fps)); else if (is("avg")) item(L"Avg", WHITE, v.avg, L"%d", rnd(v.avg));
            else if (is("low")) item(L"1% Low", WHITE, v.low, L"%d", rnd(v.low)); else if (is("ft")) item(0, WHITE, v.ms, L"%.1fms", v.ms);
            else if (is("g_use")) item(0, tone(gpu.use, 60, 85, 999), gpu.use, L"%d%%", rnd(gpu.use)); else if (is("g_temp")) item(0, tone(gpu.temp, 65, 75, 80), gpu.temp, L"%d\x00b0""C", rnd(gpu.temp));
            else if (is("g_pow")) item(0, WHITE, gpu.watt, L"%dW", rnd(gpu.watt)); else if (is("g_clk")) item(0, WHITE, gpu.clk, L"%dMHz", rnd(gpu.clk));
            else if (is("g_mem")) item(0, tone(100 * gpu.used / gpu.total, 90, 95, 999), gpu.used, L"%.1f/%dGB", gpu.used, rnd(gpu.total)); else if (is("g_hot")) { if (isfinite(gpu.hot)) item(L"hot", tone(gpu.hot, 85, 95, 105), gpu.hot, L"%d\x00b0""C", rnd(gpu.hot)); }
            else if (is("c_use")) item(0, tone(v.cpu, 55, 80, 999), v.cpu, L"%d%%", rnd(v.cpu)); else if (is("c_temp")) item(0, tone(chip.temp, 70, 85, 90), chip.temp, L"%d\x00b0""C", rnd(chip.temp));
            else if (is("c_pow")) item(0, WHITE, chip.watt, L"%dW", rnd(chip.watt)); else if (is("c_clk")) item(0, WHITE, chip.clk, L"%dMHz", rnd(chip.clk));
            else if (is("r_use")) item(0, tone(v.m.dwMemoryLoad, 75, 90, 999), 1, L"%u%%", (unsigned)v.m.dwMemoryLoad); else if (is("r_amt")) item(0, WHITE, 1, L"%.1f/%dGB", G(double(v.m.ullTotalPhys - v.m.ullAvailPhys)), rnd(G((double)v.m.ullTotalPhys)));
            else if (is("r_swap")) { double all = double(v.m.ullTotalPageFile - v.m.ullTotalPhys), used = fmax(0, all - fmax(0, double(v.m.ullAvailPageFile) - double(v.m.ullAvailPhys))); if (all > 0) item(L"Swap", tone(100 * used / all, 75, 90, 999), 1, L"%d%% %.1fGB", rnd(100 * used / all), G(used)); }
            else if (is("fans")) { item(L"CPU", WHITE, fans.cpu, L"%d", rnd(fans.cpu)); item(L"\x00b7 GPU", WHITE, fans.gpu, L"%d rpm", rnd(fans.gpu)); }
        }
        int w = X - x0;                         // as wide as its widest text of the last seconds: the bar does not step sideways with every digit
        if (w >= held[g] || held[g] - w > PX * 1.3) { held[g] = w; shorter[g] = 0; } else if (!shorter[g]) shorter[g] = t; else if (t - shorter[g] > 10) { held[g] = w; shorter[g] = 0; }
        X = x0 + held[g];
    }
    next.width = X + PADX + MARGIN;
    if (memcmp(&next, &bars[now_], sizeof next)) { EnterCriticalSection(&view); bars[now_ ^ 1] = next; now_ ^= 1; LeaveCriticalSection(&view); PostMessageW(win, WM_APP, 0, 0); }      // only when a number changed
}

// ---- the worker: the same rhythm as the app (qt/bridge.py). A game draws and the bar is on: the FPS 10 times a second, the graphics card and the load twice, the rest once.
static DWORD WINAPI work(void*) {
    Recorder rec(frames, gpu, chip, store); Load load, all; Now v = {}; v.fps = v.avg = v.low = v.ms = NAN; load.read(); all.read();
    double tGpu = 0, tCpu = 0, tSys = 0, tRec = 0, tLog = 0, tAlert = 0; wchar_t nm[MAX_PATH]; DWORD follow = 0; bool was = false; double tLook = 0;
    while (!stop_) {
        double t = secs(); DWORD f = front(); bool game = false;
        if (f != follow && t - tLook >= .5) { tLook = t; if (rec.game(f, nm)) follow = f;
            bool ac = careful && exe_of(f, nm, MAX_PATH) && listed(nm, ANTICHEAT); if (ac && !rec.safe) { rec.safe = true; chip.close(); } }      // safe mode, as in the app: the driver is let go, other programs are not looked at
        if (follow && frames.on) { frames.flush(); game = frames.read(follow, v.fps, v.avg, v.low, v.ms); }
        if (!game) v.fps = v.avg = v.low = v.ms = NAN;
        bool busy = game || shown, rest = !busy;
        double slow = rest ? 3.5 : 1.0;
        if (t - tGpu >= (game && shown ? .5 : slow) - .03) { tGpu = t; gpu.poll(); }
        if (t - tCpu >= (game && !shown ? 2.0 : slow) - .03) { tCpu = t; chip.poll(); if (shown) fans.poll(); }
        if (t - tSys >= (game && shown ? .5 : slow) - .03) { tSys = t; v.cpu = load.read(); v.m.dwLength = sizeof v.m; GlobalMemoryStatusEx(&v.m); }
        if (t - tAlert >= slow - .03) { tAlert = t; int w = alerts.check(epoch(), chip.temp, all.read(), gpu, v.m.dwMemoryLoad, game && f == follow ? v.fps : NAN); if (w >= 0) { warned = w; PostMessageW(win, WM_APP + 1, 0, 0); } }
        if (t - tRec >= 1.97) { tRec = t; rec.step(); }
        if (markWanted) { markWanted = false; rec.mark(); }
        if (shown) compose(v);
        if (logf_ && t - tLog >= .97) {
            tLog = t; PROCESS_MEMORY_COUNTERS_EX m = {}; m.cb = sizeof m; GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS*)&m, sizeof m);
            FILETIME x, k, u; GetProcessTimes(GetCurrentProcess(), &x, &x, &k, &u);
            fprintf(logf_, "%.3f fps %.1f low %.1f g_use %.0f g_temp %.0f g_pow %.1f g_mem %.2f g_hot %.0f c_use %.0f c_temp %.0f c_pow %.1f c_clk %.0f ram %u fans %.0f %.0f | private %.1f working %.1f cpu_ms %.1f events %llu etw %u pawn %lx rec %d save_ms %.1f row %lld ui_ms %.0f work_ms %.0f\n", epoch(), v.fps, v.low, gpu.use, gpu.temp, gpu.watt, gpu.used, gpu.hot, v.cpu, chip.temp, chip.watt, chip.clk,
                (unsigned)v.m.dwMemoryLoad, fans.cpu, fans.gpu, m.PrivateUsage / 1048576.0, m.WorkingSetSize / 1048576.0, (ft(k) + ft(u)) / 1e4, frames.events, frames.error, (unsigned long)chip.error, rec.pid ? rec.n : -1, rec.saveMs, rec.id, spent(uiThread), spent(GetCurrentThread())); fflush(logf_);
        }
        was = game; double next = game && shown ? .1 : rest && !was ? 2.0 : 1.0, left = next - (secs() - t);
        WaitForSingleObject(wake, left > .01 ? DWORD(left * 1000) : 10);
    }
    if (rec.pid) rec.finish(epoch());
    return 0;
}
static DWORD WINAPI pretend(void*) {            // /fake: an uneven 100 FPS of the program in front, a slow picture now and then
    double t = secs(); int i = 0; while (!stop_) { double ms = 10 + 2 * sin(i * .11) + (i % 97 == 0 ? 25 : 0); ++i; t += ms / 1000; double w = t - secs(); if (w > 0) Sleep(DWORD(w * 1000)); if (DWORD f = front()) frames.present(f, 1, t, true, 0); } return 0;
}

// ---- the picture: the glass is drawn once for a width, after that only the texts that changed
static HDC mem; static HBITMAP dib; static unsigned *bits, *glass; static int dibW;
static void capsule(GraphicsPath& p, REAL x, REAL y, REAL w, REAL h) { p.AddArc(x, y, h, h, 90, 180); p.AddArc(x + w - h, y, h, h, 270, 180); p.CloseFigure(); }
static void back(Graphics& g, const Bar& b, int W) {
    REAL w = REAL(W - 2 * MARGIN), m = (REAL)MARGIN; double edge = fmin(1, alphaV / .4); int al = rnd(255 * alphaV); g.Clear(0);      // no shadow: Simple and Custom have none
    GraphicsPath p; capsule(p, m, m, w, (REAL)H); LinearGradientBrush lg(PointF(0, m - 1), PointF(0, m + H + 1), Color(al, 19, 21, 27), Color(al, 11, 12, 16)); g.FillPath(&lg, &p);
    GraphicsPath e; capsule(e, m + .5f, m + .5f, w - 1, H - 1.f); Pen pen(Color(rnd(33 * edge), 255, 255, 255), 1); g.DrawPath(&pen, &e);
    SolidBrush line(Color(51, 255, 255, 255)); for (int i = 0; i < b.ns; ++i) g.FillRectangle(&line, b.splits[i], MARGIN + (H - PX) / 2, 1, PX);
}
static void draw() {
    static Bar b, on; EnterCriticalSection(&view); b = bars[now_]; LeaveCriticalSection(&view); if (!b.n) return;
    int W = b.width, HH = H + 2 * MARGIN; bool all = !dib || W != on.width || b.n != on.n || b.ns != on.ns || memcmp(b.splits, on.splits, sizeof b.splits);
    if (!dib || W > dibW) {                     // the picture only grows, in steps: no new memory every second
        if (dib) DeleteObject(dib); dibW = (W + 63) / 64 * 64; BITMAPINFO bi = {}; bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = dibW; bi.bmiHeader.biHeight = -HH; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32;
        dib = CreateDIBSection(0, &bi, DIB_RGB_COLORS, (void**)&bits, 0, 0); SelectObject(mem, dib); glass = (unsigned*)realloc(glass, dibW * HH * 4);
    }
    GdiFlush(); int l = W, r = 0;
    {
        Bitmap bm(dibW, HH, dibW * 4, PixelFormat32bppPARGB, (BYTE*)bits); Graphics g(&bm);
        g.SetSmoothingMode(SmoothingModeAntiAlias); g.SetPixelOffsetMode(PixelOffsetModeHalf); g.SetTextRenderingHint(TextRenderingHintAntiAlias);
        if (all) { back(g, b, W); g.Flush(FlushIntentionSync); memcpy(glass, bits, dibW * HH * 4); l = 0; r = W; }
        static FontFamily fam(L"Consolas"); static Font reg(&fam, (REAL)PX, FontStyleRegular, UnitPixel), bold(&fam, (REAL)PX, FontStyleBold, UnitPixel); static StringFormat sf(StringFormat::GenericTypographic());
        REAL y = MARGIN + (H - fam.GetLineSpacing(FontStyleBold) * (REAL)PX / fam.GetEmHeight(FontStyleBold)) / 2; double help = fmax(0, 1 - alphaV / .5);      // the clearer the glass, the stronger the dark edge under the text
        auto wide = [](const Run& t) { return rnd(wcslen(t.s) * adv) + 2; };
        auto differs = [&](int i) { return all || memcmp(&b.runs[i], &on.runs[i], sizeof(Run)); };
        if (!all) for (int i = 0; i < b.n; ++i) if (differs(i)) for (int o = 0; o < 2; ++o) { const Run* t = o ? &b.runs[i] : &on.runs[i];      // the clean glass where the old and the new text stand
            int x0 = t->x - 1 < 0 ? 0 : t->x - 1, x1 = t->x + wide(*t); if (x1 > W) x1 = W; for (int q = 0; q < HH; ++q) memcpy(bits + q * dibW + x0, glass + q * dibW + x0, (x1 - x0) * 4);
            if (x0 < l) l = x0; if (x1 > r) r = x1;
        }
        for (int i = 0; i < b.n; ++i) {
            Run& t = b.runs[i]; if (!differs(i)) continue;          // (a letter's width lies between two texts: none touches its neighbour)
            Font* f = t.bold ? &bold : &reg; SolidBrush dark(Color(rnd(200 * help), 0, 0, 0)), c((Color)t.c); g.SetClip(Rect(t.x - 1, 0, wide(t) + 1, HH));
            if (help > 0) g.DrawString(t.s, -1, f, PointF((REAL)t.x, y + 1), &sf, &dark);
            g.DrawString(t.s, -1, f, PointF((REAL)t.x, y), &sf, &c);
        }
    }
    on = b; if (r <= l) return;
    POINT at = {(GetSystemMetrics(SM_CXSCREEN) - W) / 2, posY}, o = {0, 0}; SIZE sz = {W, HH}; BLENDFUNCTION bf = {AC_SRC_OVER, 0, BYTE(quiet ? 0 : 255), AC_SRC_ALPHA}; RECT dirty = {l, 0, r, HH};
    UPDATELAYEREDWINDOWINFO u = {sizeof u}; u.pptDst = &at; u.psize = &sz; u.hdcSrc = mem; u.pptSrc = &o; u.pblend = &bf; u.dwFlags = ULW_ALPHA; u.prcDirty = all ? 0 : &dirty; UpdateLayeredWindowIndirect(win, &u);
    if (shotTo) { FILE* f = _wfopen(shotTo, L"wb"); if (f) { int d[2] = {W, HH}; fwrite(d, 4, 2, f); for (int q = 0; q < HH; ++q) fwrite(bits + q * dibW, 4, W, f); fclose(f); } }
}

// ---- the icon beside the clock
static NOTIFYICONDATAW ic = {};
static void show(bool on) { shown = on; ShowWindow(win, on ? SW_SHOWNOACTIVATE : SW_HIDE); SetEvent(wake); }
static void icon(HINSTANCE hi) {
    ic.cbSize = sizeof ic; ic.hWnd = win; ic.uID = 1; ic.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP; ic.uCallbackMessage = WM_APP + 2; ic.hIcon = LoadIconW(hi, MAKEINTRESOURCEW(1)); if (!ic.hIcon) ic.hIcon = LoadIconW(0, (LPCWSTR)IDI_APPLICATION);
    wcscpy(ic.szTip, L"Lmonitor C++ (experiment)"); Shell_NotifyIconW(NIM_ADD, &ic);
}
static void menu() {
    HMENU m = CreatePopupMenu(); AppendMenuW(m, MF_STRING, 1, shown ? L"پنهان کردن اورلی" : L"نشان دادن اورلی"); AppendMenuW(m, MF_SEPARATOR, 0, 0); AppendMenuW(m, MF_STRING, 2, L"خروج");
    POINT p; GetCursorPos(&p); SetForegroundWindow(win); int c = TrackPopupMenu(m, TPM_RETURNCMD | TPM_NONOTIFY | TPM_LAYOUTRTL, p.x, p.y, 0, win, 0); DestroyMenu(m);
    if (c == 1) show(!shown); if (c == 2) DestroyWindow(win);
}
static LONG WINAPI crashed(EXCEPTION_POINTERS* e) {     // the log says why it ended
    if (logf_) { fprintf(logf_, "CRASH %lx at +%llx\n", (unsigned long)e->ExceptionRecord->ExceptionCode, (ULONGLONG)e->ExceptionRecord->ExceptionAddress - (ULONGLONG)GetModuleHandleW(0)); fflush(logf_); }
    return EXCEPTION_EXECUTE_HANDLER;
}
// Above the game, as in the app (qt/overlay.py): a full-screen game that is "always on top" too puts itself over the bar when it starts.
// Looked at 4 times a second; the order of the windows is changed only when something really lies over the bar.
static bool front_hides() {
    HWND f = GetForegroundWindow(); RECT a, b; if (!f || f == win || !(GetWindowLongW(f, GWL_EXSTYLE) & WS_EX_TOPMOST)) return false;
    return GetWindowRect(f, &a) && GetWindowRect(win, &b) && a.left <= b.left && a.top <= b.top && a.right >= b.right && a.bottom >= b.bottom;
}
static bool covered() {
    RECT b, a, x; if (!GetWindowRect(win, &b)) return true; int n = 0;
    for (HWND w = GetWindow(win, GW_HWNDPREV); w && n < 200; w = GetWindow(w, GW_HWNDPREV), ++n) if (IsWindowVisible(w) && GetWindowRect(w, &a) && IntersectRect(&x, &a, &b)) return true;
    return false;
}
static void stay_on_top() {
    static double front_ = 0, top = 0; double t = secs(); if (!shown || t - front_ < .25) return; front_ = t;
    if (t - top < 5 && !front_hides()) return;
    top = t; if (covered()) SetWindowPos(win, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE);
}
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    static bool k0, m0;
    if (m == WM_APP) { if (shown) draw(); return 0; }
    if (m == WM_APP + 1) { int i = warned; if (i >= 0) { ic.uFlags = NIF_INFO; wcsncpy(ic.szInfoTitle, Alerts::rule(i)->title, 63); wcsncpy(ic.szInfo, Alerts::rule(i)->tip, 255); ic.dwInfoFlags = NIIF_WARNING; Shell_NotifyIconW(NIM_MODIFY, &ic); } return 0; }
    if (m == WM_APP + 2) { if (LOWORD(l) == WM_RBUTTONUP) menu(); return 0; }
    if (m == WM_TIMER && w == 2) { DestroyWindow(h); return 0; }
    if (m == WM_TIMER) {                        // the overlay's key and the player's own mark (Ctrl + Shift + M)
        auto d = [](int v) { return (GetAsyncKeyState(v) & 0x8000) != 0; }; bool ctrl = d(VK_CONTROL), shift = d(VK_SHIFT), k = d(overlayKey) && !ctrl && !shift && !d(VK_MENU), mk = ctrl && shift && d('M');
        if (k && !k0) show(!shown); if (mk && !m0) { markWanted = true; } k0 = k; m0 = mk; stay_on_top(); return 0;
    }
    if (m == WM_QUERYENDSESSION) return TRUE;
    if (m == WM_DESTROY || m == WM_ENDSESSION) { if (m == WM_ENDSESSION && !w) return 0; stop_ = true; SetEvent(wake); WaitForSingleObject(worker, 5000); Shell_NotifyIconW(NIM_DELETE, &ic); PostQuitMessage(0); return 0; }
    return DefWindowProcW(h, m, w, l);
}
int WINAPI wWinMain(HINSTANCE hi, HINSTANCE, PWSTR, int) {
    if (HWND old = FindWindowW(L"LmonitorCppSample", 0)) {       // a double click on "run" is not a wish to close it
        FILETIME a, e, k, u, x; DWORD p = 0; GetWindowThreadProcessId(old, &p); HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, p); GetSystemTimeAsFileTime(&x);
        bool young = h && GetProcessTimes(h, &a, &e, &k, &u) && ft(x) - ft(a) < 100000000ull; if (!young) PostMessageW(old, WM_CLOSE, 0, 0);
        return 0;
    }
    int n = 0; wchar_t** arg = CommandLineToArgvW(GetCommandLineW(), &n);
    for (int i = 1; i < n; ++i) { if (!wcscmp(arg[i], L"/log") && i + 1 < n) logf_ = _wfopen(arg[++i], L"w"); else if (!wcscmp(arg[i], L"/y") && i + 1 < n) posY = _wtoi(arg[++i]); else if (!wcscmp(arg[i], L"/shot") && i + 1 < n) shotTo = arg[++i]; else if (!wcscmp(arg[i], L"/for") && i + 1 < n) lasts = _wtoi(arg[++i]); else if (!wcscmp(arg[i], L"/quiet")) quiet = true; else if (!wcscmp(arg[i], L"/fake")) fake = anyGame = true; }
    SetUnhandledExceptionFilter(crashed); SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    GdiplusStartupInput si; ULONG_PTR tok; GdiplusStartup(&tok, &si, 0); InitializeCriticalSection(&view); wake = CreateEventW(0, FALSE, FALSE, 0);
    settings(); adv = PX * 0.5498; gpu.open(); fans.open(); chip.open(msr_bin, msr_end - msr_bin); frames.init(); if (fake) frames.on = true; else frames.open();
    wchar_t db[MAX_PATH]; GetModuleFileNameW(0, db, MAX_PATH - 40); wcscpy(wcsrchr(db, L'\\'), L"\\data"); CreateDirectoryW(db, 0); wcscat(db, fake ? L"\\fake.db" : L"\\sessions.db"); store.init(db);
    WNDCLASSW c = {}; c.lpfnWndProc = proc; c.hInstance = hi; c.lpszClassName = L"LmonitorCppSample"; RegisterClassW(&c);
    win = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST, c.lpszClassName, L"Lmonitor C++ sample", WS_POPUP, 0, 0, 1, 1, 0, 0, hi, 0);
    ChangeWindowMessageFilterEx(win, WM_CLOSE, MSGFLT_ALLOW, 0);      // started again without administrator: that closes it too
    if (lasts) SetTimer(win, 2, lasts * 1000, 0);
    mem = CreateCompatibleDC(0); icon(hi); ShowWindow(win, SW_SHOWNOACTIVATE); SetTimer(win, 1, 50, 0);
    uiThread = OpenThread(THREAD_QUERY_LIMITED_INFORMATION, FALSE, GetCurrentThreadId()); worker = CreateThread(0, 1 << 20, work, 0, STACK_SIZE_PARAM_IS_A_RESERVATION, 0); if (fake) CloseHandle(CreateThread(0, 1 << 18, pretend, 0, STACK_SIZE_PARAM_IS_A_RESERVATION, 0));
    MSG m; while (GetMessageW(&m, 0, 0, 0) > 0) DispatchMessageW(&m);
    if (!fake) frames.close(); if (logf_) { fprintf(logf_, "closed\n"); fclose(logf_); }
    return 0;
}
