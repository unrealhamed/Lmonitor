// Prints what the C++ program works out from made-up readings; check.py asks Lmonitor's own engine the same questions.
#include "change.h"
static unsigned seed = 7; static double rnd01() { seed = seed * 1103515245u + 12345u; return (seed >> 8 & 0xffff) / 65535.0; }
int main(int argc, char** argv) {
    if (argc == 2 && *argv[1] == 'b') { printf("%.3f\n", battery_health()); return 0; }      // check.exe battery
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
