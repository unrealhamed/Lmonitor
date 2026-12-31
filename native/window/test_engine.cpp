// Reads this PC for some seconds and prints what the pages would show (compare_engine.py puts it beside the Python program's answer).
#include "engine.h"
#include <QCoreApplication>
int main(int c, char** v) {
    QCoreApplication a(c, v); static Engine e; e.version = "test"; e.open(); e.yourpcOpen = true; e.graphFast = true; e.ramOpen = true; double end = steady() + (c > 1 ? atof(v[1]) : 12); (void)e.layout(); int n = 0; double next = 0; while (steady() < end) { if (steady() >= next) { next = steady() + 1; e.ensureFps(); e.safeTick(); e.sample(); (void)e.dashboard(); ++n; } e.tick(); Sleep(30); }
    V o = V::map({{"dash", e.dashboard()}, {"live", e.liveView()}, {"layout", e.layout()}, {"n", n}, {"notice", e.fpsNotice()}, {"vendors", V::list({e.vendors().first, e.vendors().second})}, {"limit", V::list({e.cardLimit(), e.cpuLimit()})}}); for (int i = 0; i < 6; ++i) o.set("tab" + QString::number(i), e.hardware(i)); QFile f; if (f.open(stdout, QIODevice::WriteOnly)) f.write(o.json()); f.close(); e.close(); fflush(stdout); TerminateProcess(GetCurrentProcess(), 0);
}
