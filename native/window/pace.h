// How often the window draws, as lmonitor/qt/pace.py (the reasons stand there): at most 60 pictures a second, a whole number of refreshes each.
#pragma once
#include <QtGlobal>
#include <cmath>
#include <windows.h>

namespace Pace {
static constexpr int SAVER = 33;
inline void prepare() { if (!qEnvironmentVariableIsSet("QSG_RENDER_LOOP")) qputenv("QSG_RENDER_LOOP", "basic"); if (!qEnvironmentVariableIsSet("QT_D3D_MAX_FRAME_LATENCY")) qputenv("QT_D3D_MAX_FRAME_LATENCY", "0"); }
inline int step(double hz, bool saver) {
    if (saver) return SAVER; if (!(hz > 20)) hz = 60; if (hz <= 62) return 16; double rate = hz / std::ceil(hz / 60 - .02); if (rate < 45) rate = 60; return qMax(17, (int)std::nearbyint(1000 / rate));
}
inline int quick(double hz, bool saver) { int usual = step(hz, saver); return saver || !hz || hz <= 62 ? usual : qMin(usual, (int)std::nearbyint(1000 * std::ceil(hz / 75 - .02) / hz)); }
inline bool set(int ms) {                       // Qt's own animation timer has no public way in: without it, it keeps its 16 ms
    static int now = 0; if (ms == now) return true; HMODULE q = GetModuleHandleW(L"Qt6Core.dll");
    static auto inst = (void* (*)())GetProcAddress(q, "_ZN13QUnifiedTimer8instanceEv"); static auto put = (void (*)(void*, int))GetProcAddress(q, "_ZN13QUnifiedTimer17setTimingIntervalEi");
    void* t = inst && put ? inst() : 0; if (!t) return false; put(t, ms); now = ms; return true;
}
}
