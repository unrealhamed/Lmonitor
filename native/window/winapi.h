// What the window asks of Windows itself (engine/winapi.py, qt/fullscreen.py, qt/screenpower.py).
#pragma once
#include <QAbstractNativeEventFilter>
#include <QCoreApplication>
#include <dwmapi.h>
#include <psapi.h>
#include "sys.h"

struct Win {
    static DWORD frontPid() { DWORD p = 0; GetWindowThreadProcessId(GetForegroundWindow(), &p); return p; }
    // is another program's window in front and covering the whole screen the window `over` is on (a game, a full-screen video)?
    static bool covered(HWND over) {
        HWND h = GetForegroundWindow(); if (!h || frontPid() == GetCurrentProcessId()) return false; wchar_t c[64] = L""; GetClassNameW(h, c, 64); for (auto s : {L"Progman", L"WorkerW", L"Shell_TrayWnd", L"Shell_SecondaryTrayWnd"}) if (!wcscmp(c, s)) return false;
        RECT r; HMONITOR m = MonitorFromWindow(h, 2); MONITORINFO i = {sizeof i}; if (!GetWindowRect(h, &r) || (over && m != MonitorFromWindow(over, 2)) || !m || !GetMonitorInfoW(m, &i)) return false; const RECT& a = i.rcMonitor; return r.left <= a.left && r.top <= a.top && r.right >= a.right && r.bottom >= a.bottom;
    }
    static void aboveNormal(bool on) { SetPriorityClass(GetCurrentProcess(), on ? ABOVE_NORMAL_PRIORITY_CLASS : NORMAL_PRIORITY_CLASS); }
    static bool powerSaver() { SYSTEM_POWER_STATUS s; return GetSystemPowerStatus(&s) && s.SystemStatusFlag == 1; }
    static bool animations() { BOOL v = TRUE; return !SystemParametersInfoW(0x1042, 0, &v, 0) || v; }
    static double inputAge() { LASTINPUTINFO i = {sizeof i}; return GetLastInputInfo(&i) ? (GetTickCount() - i.dwTime) / 1000.0 : NAN; }
    static double memoryMb() { PROCESS_MEMORY_COUNTERS c; return K32GetProcessMemoryInfo(GetCurrentProcess(), &c, sizeof c) ? c.WorkingSetSize / 1048576.0 : 0; } static void trim() { K32EmptyWorkingSet(GetCurrentProcess()); }
    // With the first Persian letter Qt opens every font of Windows: their pages leave the RAM again (~35 ms, on a thread of its own). They are read-only files; what is used comes back at once
    static void releaseFonts() { MEMORY_BASIC_INFORMATION r; wchar_t n[520]; for (char* at = 0; VirtualQuery(at, &r, sizeof r); at = (char*)r.BaseAddress + r.RegionSize) if (r.State == MEM_COMMIT && r.Type == MEM_MAPPED && r.Protect == PAGE_READONLY && r.RegionSize >= 0x10000 && K32GetMappedFileNameW(GetCurrentProcess(), r.BaseAddress, n, 520)) { QString f = QString::fromWCharArray(n).toLower(); if (f.endsWith(".ttf") || f.endsWith(".ttc") || f.endsWith(".otf")) VirtualUnlock(r.BaseAddress, r.RegionSize); } }
    static void cloak(HWND h, bool on) { BOOL v = on; DwmSetWindowAttribute(h, 13, &v, sizeof v); }      // there, but not shown yet (it is white until Qt has drawn its first picture)
    // [1 = it was maximized, left, top, right, bottom] of a window made small: where Windows would put it back
    static V placement(HWND h) { WINDOWPLACEMENT p = {sizeof p}; if (!GetWindowPlacement(h, &p)) return V(); const RECT& r = p.rcNormalPosition; return V::list({p.flags & 2 ? 1 : 0, (int)r.left, (int)r.top, (int)r.right, (int)r.bottom}); }
    static void place(HWND h, const V& w) { if (w.size() != 5) return; for (auto& x : w.items()) if (!x.isInt()) return; WINDOWPLACEMENT p = {sizeof p}; p.rcNormalPosition = {(LONG)w[1].i, (LONG)w[2].i, (LONG)w[3].i, (LONG)w[4].i}; if (w[3].i - w[1].i > 200 && w[4].i - w[2].i > 200) SetWindowPlacement(h, &p); }
    static bool asAdmin(const QString& more) { QStringList a = QCoreApplication::arguments().mid(1); a.removeAll("--window"); a << "--elevated" << more; QString p; for (auto& x : a) p += "\"" + x + "\" "; wchar_t exe[MAX_PATH]; GetModuleFileNameW(0, exe, MAX_PATH); return (INT_PTR)ShellExecuteW(0, L"runas", exe, W(p.trimmed()), 0, SW_SHOWNORMAL) > 32; }
};

// F11 back to a maximized window: Qt first gives the window its small size. While it leaves full screen that size is refused, so the window goes straight to maximized
struct FullScreen : QAbstractNativeEventFilter {
    HWND h = 0; WINDOWPLACEMENT was = {}; bool has = false, on = false;
    void remember(HWND w) { h = w; was.length = sizeof was; has = w && GetWindowPlacement(w, &was); }
    void hold() { if (has && !on) { on = true; qApp->installNativeEventFilter(this); } }
    void release() { if (!on) return; on = false; qApp->removeNativeEventFilter(this); WINDOWPLACEMENT p = {sizeof p}; if (GetWindowPlacement(h, &p) && IsZoomed(h)) { p.rcNormalPosition = was.rcNormalPosition; SetWindowPlacement(h, &p); } }
    bool nativeEventFilter(const QByteArray&, void* m, qintptr*) override { auto* g = (MSG*)m; if (g->message == WM_WINDOWPOSCHANGING && g->hwnd == h && !IsZoomed(h)) ((WINDOWPOS*)g->lParam)->flags |= SWP_NOSIZE | SWP_NOMOVE; return false; }
};

// Windows says when the screen goes off and comes back (and how it is now, at once); on a thread of Windows
struct ScreenPower {
    std::function<void(bool)> told; void* h = 0; struct Ask { ULONG(CALLBACK* call)(void*, ULONG, void*); void* context; } ask;
    static HMODULE dll() { static HMODULE m = LoadLibraryExW(L"powrprof.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32); return m; }
    void start(std::function<void(bool)> f) {
        told = f; static const GUID state = {0x6FE69556, 0x704A, 0x47A0, {0x8F, 0x24, 0xC2, 0x8D, 0x93, 0x6F, 0xDA, 0x47}}; ask = {[](void* c, ULONG kind, void* s) -> ULONG { if (kind == PBT_POWERSETTINGCHANGE && s) ((ScreenPower*)c)->told(*(DWORD*)((POWERBROADCAST_SETTING*)s)->Data != 0); return 0; }, this};
        auto reg = (DWORD(WINAPI*)(const GUID*, DWORD, void*, void**))(void*)GetProcAddress(dll(), "PowerSettingRegisterNotification"); if (reg) reg(&state, 2, &ask, &h);
    }
    void stop() { auto un = (DWORD(WINAPI*)(void*))(void*)GetProcAddress(dll(), "PowerSettingUnregisterNotification"); if (h && un) un(h); h = 0; }
};
