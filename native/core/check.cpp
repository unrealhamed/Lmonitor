// Prints what the C++ program works out from made-up readings; check.py asks Lmonitor's own engine the same questions.
#include "change.h"
static unsigned seed = 7; static double rnd01() { seed = seed * 1103515245u + 12345u; return (seed >> 8 & 0xffff) / 65535.0; }
static const wchar_t* NAMES[] = {L"CPU Fan", L"Fan #2", L"GPU fan 2", L"Pump Fan", L"Chassis Fan #1", L"AIO Pump", L"Fan", L"Fantasy"};
int main(int argc, char** argv) {
    if (argc == 2 && *argv[1] == 'b') { printf("%.3f\n", battery_health()); return 0; }      // check.exe battery
    if (argc == 2 && *argv[1] == 'f') {         // check.exe fans: the short names
        FanList f; for (const wchar_t* n : NAMES) f.add(n, 1); for (int i = 0; i < f.n; ++i) printf("%ls\n", f.f[i].name); return 0;
    }
    if (argc == 2 && *argv[1] == 'l') {         // check.exe lines: what comes from the two helpers
        static Helper h; static const char* in[] = {"name gpu AMD Radeon RX 7800 XT", "name cpu AMD Ryzen 7 7800X3D", "ready", "cpu 61.5 88.25 4825.5", "gpu 97 63.5 251.3 2430 11.2 15.98 81", "fans|CPU Fan=1210|Pump Fan=nan|GPU fan=1555", "error x"}; char b[400]; for (const char* s : in) { strcpy(b, s); Helper::line(&h, b); }
        Gpu g; Processor p; FanList f; bool a = h.take(g), c = h.take(p), d = h.take(f); printf("%d%d%d [%s] %g %g %g %g %g %g %g | %g %g %g |", a, c, d, g.name, g.use, g.temp, g.watt, g.clk, g.used, g.total, g.hot, p.temp, p.watt, p.clk); for (int i = 0; i < f.n; ++i) printf(" %ls=%g", f.f[i].name, f.f[i].rpm); printf("\n");
        static Kinds k; strcpy(b, "Application,ProcessID,SwapChainAddress,PresentMode,CPUStartQPCTimeInMs,FrameType,MsPCLatency"); Kinds::line(&k, b); for (int i = 0; i < 100; ++i) { snprintf(b, 400, "g.exe,5,0x1,%s,%.3f,%s,%s", i < 90 ? "Hardware Composed: Independent Flip" : "Composed: Flip", 1000 + i * 8.0, i % 2 ? "NVIDIA DLSS-FG" : "Application", i % 2 ? "NA" : "31.5"); Kinds::line(&k, b); }
        double gen, rf, la; static float w[1024]; int n = k.take(gen, rf, la, w); printf("gen %.2f rendered %.1f latency %.1f n %d first %.1f | %s %d, %s %d\n", gen, rf, la, n, w[0], k.mode[0].name, k.mode[0].n, k.mode[1].name, k.mode[1].n); n = k.take(gen, rf, la, w); printf("empty %d %d\n", n, isnan(gen)); return 0;
    }
    if (argc == 2 && *argv[1] == 'w') {         // check.exe wait: 60 FPS, the newest picture 1.2 s old. This program had to wait / Windows' word is late / the game is stuck (another program is heard of) / nobody asks for the frames
        static Frames w; w.init(); double t = secs() - 1.2, f, a, l, m; for (int i = 120; i-- > 0;) w.present(9, 1, t - i / 60.0, true, 0); w.on = true; w.session = 1;
        w.asked = secs(); w.sure = t; w.read(9, f, a, l, m); printf("%.0f ", f); w.sure = secs() - .1; w.read(9, f, a, l, m); printf("%.0f ", f); w.present(5, 2, secs() - .05, true, 0); w.sure = secs() - .1; w.read(9, f, a, l, m); printf("%.0f ", f); w.asked = 0; w.read(9, f, a, l, m); printf("%.0f ", f);
        static Frames q; q.init(); t = secs() - 3.5; for (int i = 120; i-- > 0;) q.present(9, 1, t - i / 60.0, true, 0); q.on = true; q.session = 1; q.asked = secs(); q.sure = secs() - .1; q.read(9, f, a, l, m); printf("%.0f ", f);      // silent for long: the game stands
        // both ways at once for 4 s at 60 FPS. One stray call of the game's own way / it comes steadily from 1 s on and stops at 3 s: never fewer or more than 60, and every picture once
        for (int way = 0; way < 2; ++way) {
            static Frames b[2]; Frames& z = b[way]; z.init(); double low = 999, top = 0; t = secs() - 4; for (int i = 0; i < 240; ++i) {
                double at = t + i / 60.0; if (way ? i >= 60 && i < 180 : i == 100) z.present(9, 1, at - .002, true, 0); z.present(9, 7, at, false, -1);
                if (i > 30) { z.on = false; Frames::Prog* p = z.find(9); double newest = p->ring[(p->head - 1 + Frames::RING) % Frames::RING].t; if (at - newest > top) top = at - newest; }
            }
            Frames::Totals o; z.totals(9, o); printf("%.0f %u ", top * 1000, o.count); (void)low;
        }
        printf("\n"); return 0;
    }
    if (argc > 3) {                             // check.exe flip|next FILE GAME: the settings after the overlay's key
        wchar_t p[MAX_PATH], g[MAX_PATH]; MultiByteToWideChar(CP_UTF8, 0, argv[2], -1, p, MAX_PATH); MultiByteToWideChar(CP_UTF8, 0, argv[3], -1, g, MAX_PATH); FILE* f = _wfopen(p, L"rb"); static char ln[200000]; Buf b;
        while (fgets(ln, sizeof ln, f)) { Change::make(ln, *g == '-' ? L"" : g, *argv[1] == 'n', b); fwrite(b.p, 1, b.n, stdout); if (!b.n || b.p[b.n - 1] != '\n') printf("\n"); } return 0;
    }
    static Frames fr; fr.init(); static float ms[6000]; int n = 6000; double all = 0;
    for (int i = 0; i < n; ++i) { ms[i] = float(7 + 3 * rnd01() + (i % 131 == 0 ? 40 * rnd01() : 0)); all += ms[i]; }
    double t = secs() - all / 1000 - .01; fr.present(9, 1, t, true, 0); for (int i = 0; i < n; ++i) { t += ms[i] / 1000; fr.present(9, 1, t, true, 0); }
    double f, a, l, m; fr.read(9, f, a, l, m); static unsigned h[Frames::BINS]; Frames::Totals o; fr.totals(9, o, h);
    printf("{\"ms\": ["); for (int i = 0; i < n; ++i) printf("%s%.9g", i ? "," : "", ms[i]);
    printf("], \"fps\": %.6f, \"avg\": %.6f, \"low\": %.6f, \"count\": %u, \"total\": %.4f, \"low1\": %.6f, \"low01\": %.6f, \"told\": [", f, a, l, o.count, o.total, lows(h, o.count, .01), lows(h, o.count, .001));
    static Alerts al; al.diskAt = 1e18; static Gpu g; bool first = true; static double in[1500][8];
    for (int i = 0; i < 1500; ++i) {
        double* x = in[i]; x[0] = 60 + 5 * rnd01(); x[1] = 30; x[2] = 60 + 3 * rnd01(); x[3] = 70; x[4] = 5; x[5] = 60; x[6] = 100 + 4 * rnd01(); x[7] = 0;
        if (i > 100 && i < 180) x[0] = 92; if (i > 300 && i < 320) x[0] = 91; if (i > 400 && i < 440) x[2] = 86; if (i > 500 && i < 512) x[6] = 30; if (i > 600 && i < 610) x[7] = 1;
        if (i > 700 && i < 760) x[4] = 7.8; if (i > 800 && i < 850) x[5] = 95; if (i > 1000 && i < 1012) x[0] = 62 + 3 * (i - 1000); if (i > 1200 && i < 1260) x[0] = 93;
        g.temp = x[2]; g.use = x[3]; g.used = x[4]; g.total = 8; g.heat = x[7]; int w = al.check(1e6 + i, x[0], x[1], g, x[5], x[6]); if (w >= 0) { printf("%s[%d,%d]", first ? "" : ",", i, w); first = false; }
    }
    printf("], \"in\": ["); for (int i = 0; i < 1500; ++i) { printf("%s[", i ? "," : ""); for (int k = 0; k < 8; ++k) printf("%s%.9g", k ? "," : "", in[i][k]); printf("]"); } printf("]}\n");
    static char big[300000]; for (int i = 0; i < 300000; ++i) big[i] = i % 5000 < 3000 ? "0123456789, null"[int(rnd01() * 15.9)] : char(i / 700); Buf z; Deflate::run(big, sizeof big, z);
    FILE* p = fopen("data/plain.bin", "wb"); fwrite(big, 1, sizeof big, p); fclose(p); p = fopen("data/packed.bin", "wb"); fwrite(z.p, 1, z.n, p); fclose(p); return 0;
}
