// LmonitorCore: the part of Lmonitor that is always on, in plain C++ (Win32 + GDI+, no Qt): the icon beside the clock, the overlay bar,
// the sensors, FPS, the recording of every game and the warnings. The window (Lmonitor.exe --window) is a program of its own: it is
// started from here and leaves the memory completely when it is closed. Both share the files in %APPDATA%\Lmonitor. Read only: nothing of
// the PC or of a game is changed.
//   LmonitorCore.exe [--startup] [/data DIR] [/window "COMMAND"] [/log FILE] [/quiet] [/for N] [/shot FILE] [/fake] [/quit]
//   started again: the window opens. --startup: started by Windows, no window. The rest is for tests:
//   /data: that folder instead of %APPDATA%. /window: the command that opens the window. /log: the readings and the program's own cost, once a second.
//   /quiet: the bar is made and handed to Windows, but invisible. /for: ends after N seconds. /shot: the bar's picture (width, height, pixels).
//   /fake: made-up frames of the program in front (without administrator). /quit: ends the one that runs.
#include <windows.h>
#include <shellapi.h>
#include <stdio.h>
#include "look.h"
#include <psapi.h>

__asm__(".section .rdata,\"dr\"\n.globl msr_bin\nmsr_bin:\n.incbin \"IntelMSR.bin\"\n.globl msr_end\nmsr_end:\n.byte 0\n.text\n");
extern "C" const BYTE msr_bin[], msr_end[];
static Frames frames; static Gpu gpu; static Processor chip; static Fans fans; static Store store; static Alerts alerts; static Look look; static FILE* logf_ = 0;
static HWND win; static HANDLE wake, worker, uiThread, evKey, evShow, evSlow, evQuit, evOpen, evBye; static CRITICAL_SECTION view;      // view: the look and the bar that is drawn
static volatile bool shown = false, stop_ = false, markWanted = false; static volatile int warned = -1; static bool quiet, fake, tests; static wchar_t* shotTo = 0; static int lasts = 0;
static wchar_t dir[MAX_PATH], cfg[MAX_PATH], command[2 * MAX_PATH]; static Bar bars[2]; static int now_ = 0;
enum { DRAW = WM_APP, WARN, TRAY, SHOW };
static double spent(HANDLE t) { FILETIME a, b, k, u; return GetThreadTimes(t, &a, &b, &k, &u) ? (ft(k) + ft(u)) / 1e4 : 0; }
static const wchar_t* named(const wchar_t* what) { static wchar_t b[4][64]; static int i; wchar_t* s = b[i++ & 3]; _snwprintf(s, 63, L"Local\\Lmonitor%ls%ls", what, tests ? L"Dev" : L""); return s; }
static bool window_open() { HANDLE m = OpenMutexW(SYNCHRONIZE, FALSE, named(L"Window")); if (m) CloseHandle(m); return m != 0; }

// ---- the settings file: read again when it changed; written here only while no window is open (then the window does it)
static void take_settings(bool first) {
    static FILETIME was = {}; WIN32_FILE_ATTRIBUTE_DATA a = {}; GetFileAttributesExW(cfg, GetFileExInfoStandard, &a);
    if (!first && !CompareFileTime(&a.ftLastWriteTime, &was)) return; was = a.ftLastWriteTime;
    Look n; n.read(cfg, alerts); EnterCriticalSection(&view); look = n; bars[now_].n = 0; LeaveCriticalSection(&view);
    if (win) PostMessageW(win, SHOW, n.on && n.mine, 0);
}
static void flip_overlay() {                    // as OverlayPresets.switch: off remembers what was on
    if (window_open()) { SetEvent(evKey); return; }
    char* t = load(cfg); if (!t) return; Json j{Json::ws(t)}; bool bar = j.get("on").yes(false), hud = j.get("hud_on").yes(false); Buf a, b;
    if (bar || hud) { put_top(t, "ov_last", bar && hud ? "[\"on\", \"hud_on\"]" : bar ? "[\"on\"]" : "[\"hud_on\"]", a); put_top(a.p, "on", "false", b); put_top(b.p, "hud_on", "false", a); }
    else { bool lb = false, lh = false; j.get("ov_last").each([&](Json x) { lb = lb || x.is("on"); lh = lh || x.is("hud_on"); }); if (!lb && !lh) { lh = j.get("ov_preset").is("graph"); lb = !lh; } put_top(t, "on", lb ? "true" : "false", b); put_top(b.p, "hud_on", lh ? "true" : "false", a); }
    write_whole(cfg, a); a.free_(); b.free_(); free(t); SetEvent(wake);
}

// ---- the warnings are kept for the window (the Hardware page shows the last ones)
static void keep_warning(int i) {
    static const char* key[] = {"cpu_hot", "gpu_hot", "gpu_throttle", "cpu_jump", "gpu_jump", "vram_full", "ram_full", "disk_full", "fps_drop"}; static struct { int i; double t; } last[20]; static int n = 0;
    memmove(last + 1, last, sizeof last - sizeof *last); last[0] = {i, epoch()}; if (n < 20) ++n;
    Buf b; b.add("["); for (int k = 0; k < n; ++k) b.f("%s[\"%s\", %.1f]", k ? ", " : "", key[last[k].i], last[k].t); b.add("]"); wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\core_alerts.json", dir); write_whole(p, b); b.free_();
}

// ---- the worker: the same rhythm as the app had (qt/bridge.py). A game draws and the bar is on: FPS 10 times a second, the graphics card and the load twice, the rest once.
static DWORD WINAPI work(void*) {
    Recorder rec(frames, gpu, chip, store); Composer comp{look, gpu, chip, fans}; Load load_, all; Now v = {}; v.fps = v.avg = v.low = v.ms = NAN; load_.read(); all.read();
    double tGpu = 0, tCpu = 0, tSys = 0, tRec = 0, tLog = 0, tAlert = 0, tLook = 0, tCfg = 0; wchar_t nm[MAX_PATH]; DWORD follow = 0; static Bar next;
    while (!stop_) {
        double t = secs(); DWORD f = front(); bool game = false;
        if (t - tCfg >= .45) { tCfg = t; take_settings(false); rec.overlay = look.on; }
        if (f != follow && t - tLook >= .5) {
            tLook = t; if (rec.game(f, nm)) follow = f;
            bool ac = look.careful && exe_of(f, nm, MAX_PATH) && listed(nm, ANTICHEAT); if (ac && !rec.safe) { rec.safe = true; chip.close(); }      // safe mode, as in the app: the driver is let go, other programs are not looked at
        }
        if (follow && frames.on) { if (shown) frames.flush(); game = frames.read(follow, v.fps, v.avg, v.low, v.ms); }
        if (!game) v.fps = v.avg = v.low = v.ms = NAN;
        bool busy = game || shown; double slow = busy ? 1.0 : 3.5;
        if (t - tGpu >= (game && shown ? .5 : slow) - .03) { tGpu = t; gpu.poll(); }
        if (t - tCpu >= (game && !shown ? 2.0 : slow) - .03) { tCpu = t; chip.poll(); if (shown && look.fans) fans.poll(); }
        if (t - tSys >= (game && shown ? .5 : slow) - .03) { tSys = t; v.cpu = load_.read(); v.m.dwLength = sizeof v.m; GlobalMemoryStatusEx(&v.m); }
        if (t - tAlert >= slow - .03) { tAlert = t; int w = alerts.check(epoch(), chip.temp, all.read(), gpu, v.m.dwMemoryLoad, game && f == follow ? v.fps : NAN); if (w >= 0) { warned = w; keep_warning(w); PostMessageW(win, WARN, 0, 0); } }
        if (t - tRec >= 1.97) { tRec = t; rec.step(); }
        if (markWanted) { markWanted = false; rec.mark(); }
        if (shown) { comp.compose(v, alerts, next); if (memcmp(&next, &bars[now_], sizeof next)) { EnterCriticalSection(&view); bars[now_ ^ 1] = next; now_ ^= 1; LeaveCriticalSection(&view); PostMessageW(win, DRAW, 0, 0); } }      // only when a number changed
        if (logf_ && t - tLog >= .97) {
            tLog = t; PROCESS_MEMORY_COUNTERS_EX m = {}; m.cb = sizeof m; GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS*)&m, sizeof m); FILETIME x, k, u; GetProcessTimes(GetCurrentProcess(), &x, &x, &k, &u);
            fprintf(logf_, "%.3f fps %.1f low %.1f g_use %.0f g_temp %.0f c_use %.0f c_temp %.0f c_pow %.1f c_clk %.0f ram %u | shown %d private %.1f working %.1f cpu_ms %.1f events %llu etw %u pawn %lx rec %d save_ms %.1f db %d row %lld ui_ms %.0f work_ms %.0f\n", epoch(), v.fps, v.low, gpu.use, gpu.temp, v.cpu, chip.temp, chip.watt, chip.clk,
                (unsigned)v.m.dwMemoryLoad, shown, m.PrivateUsage / 1048576.0, m.WorkingSetSize / 1048576.0, (ft(k) + ft(u)) / 1e4, frames.events, frames.error, (unsigned long)chip.error, rec.pid ? rec.n : -1, rec.saveMs, store.error, rec.id, spent(uiThread), spent(GetCurrentThread())); fflush(logf_);
        }
        double left = (game && shown ? .1 : shown ? 1.0 : rec.pid ? 2.0 : .5 * slow) - (secs() - t); WaitForSingleObject(wake, left > .01 ? DWORD(left * 1000) : 10);
    }
    if (rec.pid) rec.finish(epoch());
    return 0;
}
static DWORD WINAPI pretend(void*) {            // /fake: an uneven 100 FPS of the program in front, a slow picture now and then
    double t = secs(); int i = 0; while (!stop_) { double ms = 10 + 2 * sin(i * .11) + (i % 97 == 0 ? 25 : 0); ++i; t += ms / 1000; double w = t - secs(); if (w > 0) Sleep(DWORD(w * 1000)); if (DWORD f = front()) frames.present(f, 1, t, true, 0); } return 0;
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

// ---- the window
static void open_window(const wchar_t* page = 0) {
    if (window_open()) { AllowSetForegroundWindow(ASFW_ANY); SetEvent(page ? evSlow : evShow); return; }
    static double last = -1e9; if (secs() - last < 4) return; last = secs();      // it is starting: a second click does not start another one
    wchar_t c[3 * MAX_PATH]; _snwprintf(c, 3 * MAX_PATH - 1, L"%ls%ls%ls%ls", command, page ? L" --page \"" : L"", page ? page : L"", page ? L"\"" : L""); c[3 * MAX_PATH - 1] = 0;
    STARTUPINFOW si = {}; si.cb = sizeof si; PROCESS_INFORMATION pi; if (CreateProcessW(0, c, 0, 0, FALSE, CREATE_NO_WINDOW, 0, 0, &si, &pi)) { AllowSetForegroundWindow(pi.dwProcessId); CloseHandle(pi.hThread); CloseHandle(pi.hProcess); }
    else if (logf_) fprintf(logf_, "window: error %lu\n", (unsigned long)GetLastError());
}
// ---- the icon beside the clock
static NOTIFYICONDATAW ic = {}; static UINT taskbar;
static void icon() { ic.uFlags = NIF_ICON | NIF_MESSAGE | NIF_TIP; Shell_NotifyIconW(NIM_ADD, &ic); }
static void balloon(const wchar_t* title, const wchar_t* text, DWORD kind) { ic.uFlags = NIF_INFO; wcsncpy(ic.szInfoTitle, title, 63); wcsncpy(ic.szInfo, text, 255); ic.dwInfoFlags = kind; Shell_NotifyIconW(NIM_MODIFY, &ic); }
static void menu() {
    bool fa = look.fa; HMENU m = CreatePopupMenu(); AppendMenuW(m, MF_STRING, 1, fa ? L"باز کردن Lmonitor" : L"Open Lmonitor"); AppendMenuW(m, MF_STRING | (look.on ? MF_CHECKED : 0), 2, fa ? L"نمایش اورلی" : L"Show overlay");
    AppendMenuW(m, MF_STRING, 3, fa ? L"چرا کامپیوترم کند است؟" : L"Why is my PC slow?"); AppendMenuW(m, MF_SEPARATOR, 0, 0); AppendMenuW(m, MF_STRING, 4, fa ? L"خروج" : L"Exit"); SetMenuDefaultItem(m, 1, FALSE);
    POINT p; GetCursorPos(&p); SetForegroundWindow(win); int c = TrackPopupMenu(m, TPM_RETURNCMD | TPM_NONOTIFY | (fa ? TPM_LAYOUTRTL : 0), p.x, p.y, 0, win, 0); DestroyMenu(m);
    if (c == 1) open_window(); if (c == 2) flip_overlay(); if (c == 3) open_window(L"PC check"); if (c == 4) DestroyWindow(win);
}
static LONG WINAPI crashed(EXCEPTION_POINTERS* e) {     // the reason goes into the app's own error file
    wchar_t p[MAX_PATH]; _snwprintf(p, MAX_PATH - 1, L"%ls\\error.log", dir); if (FILE* f = _wfopen(p, L"a")) { fprintf(f, "core: crash %lx at +%llx\n", (unsigned long)e->ExceptionRecord->ExceptionCode, (ULONGLONG)e->ExceptionRecord->ExceptionAddress - (ULONGLONG)GetModuleHandleW(0)); fclose(f); }
    ic.uFlags = 0; Shell_NotifyIconW(NIM_DELETE, &ic); return EXCEPTION_EXECUTE_HANDLER;
}
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    static bool k0, m0, was, told; static Painter paint{look};
    if (m == DRAW) { if (shown) { EnterCriticalSection(&view); paint.draw(h, bars[now_], quiet, shotTo); LeaveCriticalSection(&view); } return 0; }
    if (m == SHOW) { paint.stale = true; if (shown != (w != 0)) { shown = w != 0; ShowWindow(h, w ? SW_SHOWNOACTIVATE : SW_HIDE); SetEvent(wake); } return 0; }
    if (m == WARN) { int i = warned; if (i >= 0) balloon(look.fa ? Alerts::rule(i)->title : Alerts::rule(i)->entitle, look.fa ? Alerts::rule(i)->tip : Alerts::rule(i)->entip, NIIF_WARNING); return 0; }
    if (m == TRAY) { if (LOWORD(l) == WM_RBUTTONUP) menu(); else if (LOWORD(l) == WM_LBUTTONUP) open_window(); return 0; }
    if (m == taskbar && taskbar) { icon(); return 0; }      // Explorer was started again
    if (m == WM_DISPLAYCHANGE || m == WM_DPICHANGED) { SetTimer(h, 3, 400, 0); return 0; }
    if (m == WM_TIMER && w == 3) { KillTimer(h, 3); Look n; n.read(cfg, alerts); EnterCriticalSection(&view); look = n; bars[now_].n = 0; LeaveCriticalSection(&view); paint.stale = true; SetEvent(wake); return 0; }
    if (m == WM_TIMER && w == 2) { DestroyWindow(h); return 0; }
    if (m == WM_TIMER) {                        // the overlay's key and the player's own mark (Ctrl + Shift + M)
        auto d = [](int v) { return (GetAsyncKeyState(v) & 0x8000) != 0; }; bool ctrl = d(VK_CONTROL), shift = d(VK_SHIFT), k = d(look.key) && !ctrl && !shift && !d(VK_MENU), mk = ctrl && shift && d('M');
        if (k && !k0) flip_overlay(); if (mk && !m0) { markWanted = true; } k0 = k; m0 = mk; stay_on_top();
        static int beat = 0; if (++beat % 10 == 0) {      // twice a second: someone asked from outside, or the window was just closed
            if (WaitForSingleObject(evQuit, 0) == WAIT_OBJECT_0) { DestroyWindow(h); return 0; }
            if (WaitForSingleObject(evOpen, 0) == WAIT_OBJECT_0) open_window();
            bool open = window_open(); if (was && !open && !told) { told = true; balloon(L"Lmonitor", look.fa ? L"Lmonitor همین‌جا روشن است. برای باز کردن روی آیکون بزن و برای خروج راست‌کلیک کن." : L"Lmonitor is still on, here. Click the icon to open it. Right-click to exit.", NIIF_INFO); } was = open;
        }
        return 0;
    }
    if (m == WM_QUERYENDSESSION) return TRUE;
    if (m == WM_DESTROY || m == WM_ENDSESSION) { if (m == WM_ENDSESSION && !w) return 0; if (window_open()) SetEvent(evBye); stop_ = true; SetEvent(wake); WaitForSingleObject(worker, 5000); ic.uFlags = 0; Shell_NotifyIconW(NIM_DELETE, &ic); PostQuitMessage(0); return 0; }
    return DefWindowProcW(h, m, w, l);
}
int WINAPI wWinMain(HINSTANCE hi, HINSTANCE, PWSTR, int) {
    int n = 0; wchar_t** arg = CommandLineToArgvW(GetCommandLineW(), &n); bool startup = false, quit = false; wchar_t here[MAX_PATH]; GetModuleFileNameW(0, here, MAX_PATH); *wcsrchr(here, L'\\') = 0;
    _snwprintf(command, 2 * MAX_PATH - 1, L"\"%ls\\Lmonitor.exe\" --window", here); DWORD k = GetEnvironmentVariableW(L"APPDATA", dir, MAX_PATH - 40); if (!k) return 1;
    for (int i = 1; i < n; ++i) {
        auto is = [&](const wchar_t* s) { return !wcscmp(arg[i], s); }; bool more = i + 1 < n;
        if (is(L"--startup")) startup = true; else if (is(L"/quit")) quit = true; else if (is(L"/quiet")) quiet = true; else if (is(L"/fake")) fake = anyGame = true;
        else if (is(L"/data") && more) { wcsncpy(dir, arg[++i], MAX_PATH - 40); tests = true; SetEnvironmentVariableW(L"APPDATA", dir); } else if (is(L"/window") && more) wcsncpy(command, arg[++i], 2 * MAX_PATH - 1);
        else if (is(L"/log") && more) logf_ = _wfopen(arg[++i], L"w"); else if (is(L"/for") && more) lasts = _wtoi(arg[++i]); else if (is(L"/shot") && more) shotTo = arg[++i];
    }
    if (fake && !tests) return 2;               // made-up numbers never go into the real sessions
    wcscat(dir, L"\\Lmonitor"); CreateDirectoryW(dir, 0); _snwprintf(cfg, MAX_PATH - 1, L"%ls\\settings.json", dir);
    evKey = CreateEventW(0, FALSE, FALSE, named(L"Key")); evShow = CreateEventW(0, FALSE, FALSE, named(L"Show")); evSlow = CreateEventW(0, FALSE, FALSE, named(L"Slow")); evQuit = CreateEventW(0, FALSE, FALSE, named(L"End")); evOpen = CreateEventW(0, FALSE, FALSE, named(L"Open")); evBye = CreateEventW(0, FALSE, FALSE, named(L"Quit"));
    CreateMutexW(0, FALSE, tests ? L"LmonitorCoreDev" : L"LmonitorOverlay");      // the name the app without a core uses: only one of them records and draws
    if (GetLastError() == ERROR_ALREADY_EXISTS) { if (quit) SetEvent(evQuit); else if (!startup) SetEvent(evOpen); return 0; }
    if (quit) return 0;
    SetUnhandledExceptionFilter(crashed); SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    GdiplusStartupInput si; ULONG_PTR tok; GdiplusStartup(&tok, &si, 0); InitializeCriticalSection(&view); wake = CreateEventW(0, FALSE, FALSE, 0);
    gpu.open(); fans.open(); chip.open(msr_bin, msr_end - msr_bin); frames.init(); if (fake) frames.on = true; else frames.open();
    wchar_t db[MAX_PATH]; _snwprintf(db, MAX_PATH - 1, L"%ls\\sessions.db", dir); store.init(db); if (GetFileAttributesW(db) != INVALID_FILE_ATTRIBUTES) store.clear_live();
    WNDCLASSW c = {}; c.lpfnWndProc = proc; c.hInstance = hi; c.lpszClassName = L"LmonitorCore"; RegisterClassW(&c); taskbar = RegisterWindowMessageW(L"TaskbarCreated");
    win = CreateWindowExW(WS_EX_LAYERED | WS_EX_TRANSPARENT | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW | WS_EX_TOPMOST, c.lpszClassName, L"Lmonitor overlay", WS_POPUP, 0, 0, 1, 1, 0, 0, hi, 0);
    if (taskbar) ChangeWindowMessageFilterEx(win, taskbar, MSGFLT_ALLOW, 0);
    if (lasts) SetTimer(win, 2, lasts * 1000, 0);
    ic.cbSize = sizeof ic; ic.hWnd = win; ic.uID = 1; ic.uCallbackMessage = TRAY; ic.hIcon = LoadIconW(hi, MAKEINTRESOURCEW(1)); wcscpy(ic.szTip, L"Lmonitor"); icon(); SetTimer(win, 1, 50, 0); take_settings(true);
    uiThread = OpenThread(THREAD_QUERY_LIMITED_INFORMATION, FALSE, GetCurrentThreadId()); worker = CreateThread(0, 1 << 20, work, 0, STACK_SIZE_PARAM_IS_A_RESERVATION, 0); if (fake) CloseHandle(CreateThread(0, 1 << 18, pretend, 0, STACK_SIZE_PARAM_IS_A_RESERVATION, 0));
    if (!startup && !lasts) open_window();
    MSG m; while (GetMessageW(&m, 0, 0, 0) > 0) DispatchMessageW(&m);
    if (!fake) frames.close(); if (logf_) { fprintf(logf_, "closed\n"); fclose(logf_); }
    return 0;
}
