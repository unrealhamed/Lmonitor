// "I just had lag": why, while the game still runs. The same analysis as after the game (SessionSmart.moments in lmonitor/engine/sessions.py, "Why was it
// like this?"), line by line, because no Python runs beside a game. Not rules of its own: tests/test_phase132.py gives both the same sessions and wants the same answers.
#pragma once
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

struct Keys {                                   // the columns of a session, as SessionRecorder.KEYS
    enum { T, FPS, C_USE, C_TEMP, C_CLK, C_POW, G_USE, G_TEMP, G_CLK, G_POW, VRAM, VRAM_TOTAL, RAM, AVAIL, G_PLIM, G_THERM, CORE, FG, AC, IO, FT_MED, HITCH, FRAMES, SYNC, BG, RFPS, GEN, LAT, JIT, G_HOT, KEYS };
};
struct Causes : Keys {
    enum Kind { WAIT, FELL, STOOD, FINE, BLIND };      // WAIT: not enough readings after the mark yet; BLIND: the FPS was not measured then
    struct Why { int kind = WAIT; const char* why = ""; double low = NAN, ref = NAN; char app[48] = ""; };
    static const char* name(int k) { static const char* w[] = {"wait", "fps", "pause", "none", "blind"}; return w[k]; }
    static constexpr double BACK = 14, ON = 3, FELL_UNDER = .85, TOL = .04;
    const float* rows; const double* at; int n; const char* (*bg)(const void*, int); const void* of;      // bg: ["program", % of the processor, MB/s] of a reading, as JSON
    double *f = 0, *s = 0; char* st = 0;
    Causes(const float* r, const double* a, int k, const char* (*b)(const void*, int), const void* o) : rows(r), at(a), n(k), bg(b), of(o) { f = (double*)malloc(sizeof(double) * (n + 1)); s = (double*)malloc(sizeof(double) * (n + 1)); st = (char*)calloc(1, n + 1); }
    ~Causes() { free(f); free(s); free(st); }
    double v(int i, int k) const { return rows[KEYS * i + k]; }
    double core(int i) const { double c = v(i, CORE); return isfinite(c) ? c : v(i, C_USE); }
    static bool some(double x) { return isfinite(x) && x; }
    static int up(const void* a, const void* b) { double x = *(const double*)a, y = *(const double*)b; return x < y ? -1 : x > y; }
    double pick(int k, double q) { if (!k) return NAN; qsort(s, k, sizeof *s, up); return s[int(k * q)]; }      // the values gathered in s
    int low(double x, int k) const { int a = 0, b = k; while (a < b) { int m = (a + b) / 2; if (s[m] < x) a = m + 1; else b = m; } return a; }      // bisect_left in the sorted s
    int high(double x, int k) const { int a = 0, b = k; while (a < b) { int m = (a + b) / 2; if (x < s[m]) b = m; else a = m + 1; } return a; }

    // what is not play: a pause, a menu, loading (SessionSmart.left_out)
    void leave_out(double usual, double busy) {
        for (int i = 0; i < n; ++i) { bool disk = v(i, IO) >= 40; st[i] = v(i, FG) == 0 ? 1 : !isfinite(f[i]) ? disk ? 2 : 1 : f[i] < 5 || (disk && some(usual) && f[i] < .5 * usual) ? 2 : some(usual) && f[i] > 2.2 * usual && !(v(i, G_USE) >= 90) ? 3 : 0; }
        if (some(usual) && busy >= 40) {
            double top = fmin(35, .4 * busy); auto light = [&](int i) { return !st[i] && f[i] <= .6 * usual && v(i, G_USE) <= top && !some(v(i, G_THERM)); };
            for (int i = 0; i < n;) {
                int j = i, held = 0; double lo = 1e9, hi = 0; while (j < n && light(j) && fmax(hi, f[j]) <= 1.15 * fmin(lo, f[j])) { lo = fmin(lo, f[j]); hi = fmax(hi, f[j]); held += core(j) >= 90; ++j; }
                if (j - i >= 3 && held * 2 < j - i) memset(st + i, 1, j - i); i = j > i + 1 ? j : i + 1;
            }
        }
        char* was = (char*)malloc(n + 1); memcpy(was, st, n);      // the reading in which a pause began or ended is half a pause
        for (int i = 0; i < n; ++i) if (was[i] == 1) for (int k = i - 1; k <= i + 1; k += 2) if (k >= 0 && k < n && st[k] != 1 && isfinite(f[k]) && some(usual) && f[k] < .75 * usual && !(v(k, IO) >= 40)) st[k] = 1;
        free(was);
    }
    double cap(int play) {                      // a level the frame rate sat at and never went over (SessionSmart.find_cap); NAN: none
        int k = 0; for (int i = 0; i < n; ++i) if (!st[i]) s[k++] = f[i]; if (k < 15) return NAN; qsort(s, k, sizeof *s, up); double best = NAN; int bn = 0;
        for (int i = k / 4; i < k; ++i) { int m = high(s[i] * (1 + TOL), k) - low(s[i] * (1 - TOL), k); if (m > bn) { best = s[i]; bn = m; } }
        if (!isfinite(best) || double(bn) / k < .25) return NAN;
        int a = 0; while (a < k && !(fabs(s[a] - best) <= best * TOL)) ++a; int b = a; while (b < k && fabs(s[b] - best) <= best * TOL) ++b; double level = s[a + (b - a) / 2]; int over = 0; for (int i = 0; i < k; ++i) over += s[i] > level * (1 + TOL);
        if (double(over) / k > (double(bn) / k >= .7 ? .2 : .08)) return NAN;
        int m = 0; for (int i = 0; i < n; ++i) if (!st[i] && fabs(f[i] - level) <= level * TOL && isfinite(v(i, G_USE))) s[m++] = v(i, G_USE); double g = pick(m, .5);
        m = 0; for (int i = 0; i < n; ++i) if (!st[i] && fabs(f[i] - level) <= level * TOL && isfinite(core(i))) s[m++] = core(i); double c = pick(m, .5);
        return g >= 95 || c >= 97 ? NAN : nearbyint(level);
    }
    double clocks(bool all) { int k = 0; for (int i = 0; i < n; ++i) if ((all || !st[i]) && isfinite(v(i, C_CLK)) && v(i, C_USE) >= 50) s[k++] = v(i, C_CLK); return k >= 8 ? pick(k, .9) : NAN; }      // what the processor's clock is under load
    bool slowed(int i, double base) const { return v(i, C_TEMP) >= 90 && some(base) && v(i, C_CLK) < base * .85; }
    double usual() {                            // the FPS a drop is measured against (SessionSmart.analyze: ref); fills f
        int gen = 0, shown = 0, k = 0; for (int i = 0; i < n; ++i) { shown += some(v(i, FPS)); gen += v(i, GEN) >= .25 && some(v(i, RFPS)); } bool made = gen >= fmax(5, .3 * shown);
        for (int i = 0; i < n; ++i) f[i] = made && some(v(i, RFPS)) ? v(i, RFPS) : v(i, FPS);
        for (int i = 0; i < n; ++i) if (f[i] >= 5 && v(i, FG) != 0 && isfinite(v(i, G_USE))) s[k++] = v(i, G_USE); double busy = pick(k, .75);
        k = 0; for (int i = 0; i < n; ++i) if (f[i] >= 5 && v(i, FG) != 0) s[k++] = f[i]; leave_out(pick(k, .5), busy);
        int play = 0, at_cap = 0; for (int i = 0; i < n; ++i) play += !st[i]; double top = cap(play), base = clocks(false);
        for (int i = 0; i < n; ++i) if (!st[i] && !some(v(i, G_THERM)) && !slowed(i, base) && v(i, AC) != 0 && !(some(v(i, G_PLIM)) && v(i, G_USE) >= 80)) at_cap += some(top) && fabs(f[i] - top) <= top * TOL;
        double ref = NAN; if (play >= 15) { if (some(top) && double(at_cap) / play >= .5) ref = top; else { k = 0; for (int i = 0; i < n; ++i) if (!st[i]) s[k++] = f[i]; ref = nearbyint(pick(k, .5) * 10) / 10; } }
        if (!some(ref)) { k = 0; for (int i = 0; i < n; ++i) if (some(f[i])) s[k++] = f[i]; ref = pick(k, .5); } return ref;
    }
    static bool windows(const char* x) {        // Windows' own programs (SessionSmart.WIN_APPS)
        static const char* w = "|svchost.exe|tiworker.exe|trustedinstaller.exe|dwm.exe|csrss.exe|services.exe|lsass.exe|wininit.exe|winlogon.exe|explorer.exe|searchindexer.exe|searchhost.exe|searchprotocolhost.exe|searchfilterhost.exe|msmpeng.exe|mpdefendercoreservice.exe|nissrv.exe|"
            "wmiprvse.exe|compattelrunner.exe|taskhostw.exe|runtimebroker.exe|sihost.exe|ntoskrnl.exe|audiodg.exe|wuauclt.exe|usoclient.exe|mousocoreworker.exe|dllhost.exe|conhost.exe|spoolsv.exe|fontdrvhost.exe|";
        char k[64]; snprintf(k, sizeof k, "|%s|", x); for (char* p = k; *p; ++p) if (*p >= 'A' && *p <= 'Z') *p += 32; return strstr(w, k) != 0;
    }
    const char* cause(int a, int b, double base, char* app) {      // the most likely cause of what happened from reading a to b (SessionSmart.cause)
        int w = a > 0 ? a - 1 : 0; auto any = [&](auto&& t) { for (int i = w; i <= b; ++i) if (t(i)) return true; return false; };
        if (any([&](int i) { return some(v(i, G_THERM)); })) return "thermal_drv";
        if (any([&](int i) { return slowed(i, base); })) return "thermal_cpu";
        if (any([&](int i) { return v(i, AC) == 0; })) return "battery";
        if (any([&](int i) { return some(v(i, G_PLIM)); })) return "power_drv";
        if (any([&](int i) { return v(i, RAM) >= 90 || v(i, AVAIL) < 1.5; })) return "ram";
        for (int d = 0, mid2 = a + b; d <= b - a + 8; ++d) for (int side = -1; side <= 1; side += 2) {      // another program: the nearest look at them around the moment (the earlier of two that are as near)
            if ((mid2 + d) & 1 || (!d && side > 0)) continue; int i = (mid2 + side * d) / 2; if (i < 0 || i >= n || i < a - 3 || i > b + 3) continue; const char* t = bg ? bg(of, i) : 0; char x[48] = ""; double c = 0, m = 0;
            if (t && *t == '[' && sscanf(t, "[\"%47[^\"]\", %lf, %lf", x, &c, &m) == 3 && (c >= 15 || m >= 30)) { strcpy(app, x); return windows(x) ? "win" : "bg"; }
        }
        if (any([&](int i) { return v(i, IO) >= 40; })) return "stream";
        if (any([&](int i) { return some(v(i, VRAM_TOTAL)) && v(i, VRAM) / v(i, VRAM_TOTAL) >= .95; })) return "vram";
        double k = NAN, g = NAN; for (int i = w; i <= b; ++i) { if (!(core(i) <= k) && isfinite(core(i))) k = core(i); if (!(v(i, G_USE) >= g) && isfinite(v(i, G_USE))) g = v(i, G_USE); }
        if ((k >= 95 && !(g >= 80)) || (k >= 90 && !(g >= 85))) return "cpu"; return g >= 97 ? "gpu" : "unknown";
    }
    // marks: seconds of the session; done[i] stays as it is when it is known already
    void look(const double* marks, Why* done, int k) {
        bool any = false; for (int i = 0; i < k; ++i) any = any || (done[i].kind == WAIT && n >= 3 && at[n - 1] - at[0] >= marks[i] + ON); if (!any) return; double ref = usual(), base = clocks(true);
        for (int q = 0; q < k; ++q) {
            Why& w = done[q]; double m = marks[q]; if (w.kind != WAIT || at[n - 1] - at[0] < m + ON) continue; int least = -1; auto in = [&](int i) { double d = at[i] - at[0] - m; return d >= -BACK && d <= ON; };
            for (int i = 0; i < n; ++i) if (in(i) && some(f[i]) && (least < 0 || f[i] < f[least])) least = i; if (least < 0) { w.kind = BLIND; continue; }
            bool fell = some(ref) && f[least] < ref * FELL_UNDER; int a = -1, b = -1; for (int i = 0; i < n; ++i) if (in(i) && (fell ? some(f[i]) && f[i] < ref * FELL_UNDER : some(v(i, HITCH)))) { if (a < 0) a = i; b = i; }
            w.low = f[least]; w.ref = ref; if (a < 0) { w.kind = FINE; continue; } w.kind = fell ? FELL : STOOD; w.why = cause(a, b, base, w.app);
        }
    }
};
