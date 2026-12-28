// Records every game as lmonitor/engine/sessions.py does: a reading every 2 s, the busiest other programs every 6 s, saved every 30 s
// while it runs. The same columns under the same names, so Lmonitor's own analysis can read the result (tools: compare.py).
#pragma once
#include "sensors.h"
#include "store.h"

static bool listed(const wchar_t* name, const wchar_t* list) {      // list: "|a.exe|b.exe|"
    wchar_t k[140]; _snwprintf(k, 139, L"|%ls|", name); k[139] = 0; return wcsstr(list, k) != 0;
}
static const wchar_t* NEVER = L"|lmonitor.exe|python.exe|pythonw.exe|lmonitorbarsample.exe|presentmon.exe|systemmonitor.exe|chrome.exe|msedge.exe|firefox.exe|brave.exe|opera.exe|vivaldi.exe|vlc.exe|mpv.exe|wmplayer.exe|"
    L"spotify.exe|discord.exe|steamwebhelper.exe|steam.exe|obs64.exe|obs32.exe|teams.exe|ms-teams.exe|slack.exe|code.exe|devenv.exe|notepad.exe|mspaint.exe|surfshark.exe|nordvpn.exe|expressvpn.exe|protonvpn.exe|protonvpn.client.exe|"
    L"windscribe.exe|hotspotshield.exe|cyberghost.exe|openvpn-gui.exe|warp.exe|cloudflare warp.exe|telegram.exe|whatsapp.exe|signal.exe|zoom.exe|skype.exe|potplayermini64.exe|potplayermini.exe|mpc-hc64.exe|mpc-hc.exe|mpc-be64.exe|"
    L"kmplayer.exe|gom.exe|streamlabs obs.exe|medal.exe|nvidia app.exe|nvidia share.exe|nvcontainer.exe|nvidia overlay.exe|msiafterburner.exe|rtss.exe|epicgameslauncher.exe|eadesktop.exe|battle.net.exe|galaxyclient.exe|"
    L"ubisoftconnect.exe|upc.exe|riotclientservices.exe|riotclientux.exe|photoshop.exe|premiere pro.exe|afterfx.exe|resolve.exe|blender.exe|idman.exe|winrar.exe|7zfm.exe|photos.exe|microsoft.photos.exe|video.ui.exe|msedgewebview2.exe|"
    L"claude.exe|windowsterminal.exe|lockapp.exe|logonui.exe|explorer.exe|dwm.exe|shellexperiencehost.exe|shellhost.exe|startmenuexperiencehost.exe|startmenu.exe|searchhost.exe|searchapp.exe|searchui.exe|textinputhost.exe|"
    L"applicationframehost.exe|systemsettings.exe|sihost.exe|ctfmon.exe|widgets.exe|widgetboard.exe|widgetservice.exe|gamebar.exe|gamebarftserver.exe|gamebarpresencewriter.exe|peopleexperiencehost.exe|screenclippinghost.exe|"
    L"snippingtool.exe|screensketch.exe|consent.exe|credentialuibroker.exe|useroobebroker.exe|lockscreen.exe|taskmgr.exe|winlogon.exe|csrss.exe|windowsinternal.composableshell.experiences.textinput.inputapp.exe|";
static const wchar_t* SKIP = L"|system idle process|system|registry|memcompression|memory compression|secure system|presentmon.exe|lmonitor.exe|lmonitorbarsample.exe|python.exe|pythonw.exe|searchindexer.exe|msmpeng.exe|";
static const wchar_t* ANTICHEAT = L"|cod.exe|codhq.exe|modernwarfare.exe|blackopscoldwar.exe|vanguard.exe|valorant.exe|valorant-win64-shipping.exe|fortniteclient-win64-shipping.exe|r5apex.exe|r5apex_dx12.exe|tslgame.exe|rainbowsix.exe|";

typedef LONG(NTAPI* NtQuery)(ULONG, void*, ULONG, ULONG*);
static NtQuery ntq() { static NtQuery q = (NtQuery)GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "NtQuerySystemInformation"); return q; }

// ---- the other programs: one Windows call for all of them
struct Apps {
    struct App { wchar_t name[48]; double cpu, disk, sum_cpu, sum_disk; unsigned long long ws, top_ws; };
    struct Old { unsigned pid; unsigned long long cpu, io; };
    App a[400]; int n = 0; Old* old = 0; int nOld = 0; double at = 0; int scans = 0; BYTE* buf = 0; ULONG size = 1 << 19; int cpus = 1;
    void reset() { n = nOld = scans = 0; at = 0; }
    App* of(const wchar_t* name) { for (int i = 0; i < n; ++i) if (!wcscmp(a[i].name, name)) return a + i; if (n == 400) return 0; memset(a + n, 0, sizeof *a); wcscpy(a[n].name, name); return a + n++; }
    // top: the busiest one right now as JSON; "" = none was busy; null = the first look, nothing to compare with
    void scan(DWORD game, char* top, int k) {
        strcpy(top, "null"); LONG st = 0; ULONG need = 0; if (!cpus || cpus == 1) { SYSTEM_INFO s; GetSystemInfo(&s); cpus = s.dwNumberOfProcessors; }
        for (int i = 0; i < 6; ++i) { if (!buf) buf = (BYTE*)malloc(size); if ((st = ntq()(5, buf, size, &need)) != (LONG)0xC0000004) break; free(buf); buf = 0; size = need + 65536 > size * 2 ? need + 65536 : size * 2; }
        if (st || !buf) return;
        double now = secs(), dt = now - at; Old* fresh = (Old*)malloc(sizeof(Old) * 4096); int m = 0; bool first = !at; at = now;
        for (int i = 0; i < n; ++i) { a[i].cpu = a[i].disk = 0; a[i].ws = 0; }
        for (BYTE* p = buf;; p += *(ULONG*)p) {
            unsigned pid = (unsigned)*(ULONG64*)(p + 80); unsigned long long cpu = *(ULONG64*)(p + 40) + *(ULONG64*)(p + 48), io = *(ULONG64*)(p + 232) + *(ULONG64*)(p + 240); int ln = *(USHORT*)(p + 56) / 2; wchar_t* s = *(wchar_t**)(p + 64);
            if (m < 4096) fresh[m++] = {pid, cpu, io};
            if (pid && pid != game && s && ln) {
                wchar_t name[48]; if (ln > 47) ln = 47; memcpy(name, s, ln * 2); name[ln] = 0; _wcslwr(name);
                App* e = listed(name, SKIP) ? 0 : of(name);
                if (e) { e->ws += *(ULONG64*)(p + 144); for (int i = 0; i < nOld; ++i) if (old[i].pid == pid) { if (cpu >= old[i].cpu) e->cpu += (cpu - old[i].cpu) / 1e7 / dt * 100 / cpus; if (io >= old[i].io) e->disk += (io - old[i].io) / dt / 1048576; break; } }
            }
            if (!*(ULONG*)p) break;
        }
        free(old); old = fresh; nOld = m; if (first) return;
        ++scans; App* b = 0; double best = 0;
        for (int i = 0; i < n; ++i) {
            App& e = a[i]; e.sum_cpu += e.cpu; e.sum_disk += e.disk; if (e.ws > e.top_ws) e.top_ws = e.ws;
            double w = fmax(e.cpu / 15, e.disk / 30); if ((e.cpu >= 5 || e.disk >= 10) && w > best) { best = w; b = &e; }
        }
        if (!b) { strcpy(top, "\"\""); return; }
        char u[160]; utf8(b->name, u, sizeof u); snprintf(top, k, "[\"%s\", %.1f, %.1f]", u, b->cpu, b->disk);
    }
};

// ---- the busiest processor core since the last look
struct Cores {
    ULONGLONG idle[256] = {}, all[256] = {}; bool primed = false;
    double read() {
        struct P { LONGLONG idle, kernel, user, dpc, irq; ULONG n, pad; }; static P p[256]; ULONG got = 0; if (ntq()(8, p, sizeof p, &got)) return NAN;
        double top = NAN; for (ULONG i = 0; i < got / sizeof(P); ++i) { ULONGLONG a = p[i].kernel + p[i].user, d = a - all[i]; if (primed && d) { double v = 100.0 * (1 - double(p[i].idle - idle[i]) / double(d)); if (!(v <= top)) top = v; } idle[i] = p[i].idle; all[i] = a; }
        primed = true; return top;
    }
};

static bool anyGame = false;                  // a test with made-up frames: whatever is in front counts as a game
struct Recorder {
    enum { T, FPS, C_USE, C_TEMP, C_CLK, C_POW, G_USE, G_TEMP, G_CLK, G_POW, VRAM, VRAM_TOTAL, RAM, AVAIL, G_PLIM, G_THERM, CORE, FG, AC, IO, FT_MED, HITCH, FRAMES, SYNC, BG, RFPS, GEN, LAT, JIT, G_HOT, KEYS };
    static const char* key(int i) { static const char* k[] = {"t","fps","c_use","c_temp","c_clk","c_pow","g_use","g_temp","g_clk","g_pow","vram","vram_total","ram","avail","g_plim","g_therm","core","fg","ac","io","ft_med","hitch","frames","sync","bg","rfps","gen","lat","jit","g_hot"}; return k[i]; }
    Frames& fr; Gpu& gpu; Processor& chip; Store& store; Load load; Cores cores; Apps apps;
    double* rows = 0; int n = 0, cap = 0; Buf bg; int* bgAt = 0;              // one row per reading; the busy programs as text
    DWORD pid = 0, cand = 0; double since = 0, start = 0, lastFrame = 0, win = 0, io0 = 0, ioT = 0; Frames::Totals base = {}, last = {}; unsigned hist[Frames::BINS], hist0[Frames::BINS];
    wchar_t name[MAX_PATH] = L""; long long id = 0; double marks[50]; int nMarks = 0; bool safe = false; double saveMs = 0; HANDLE proc = 0; char cpuName[80] = "";
    Recorder(Frames& f, Gpu& g, Processor& c, Store& s) : fr(f), gpu(g), chip(c), store(s) {
        DWORD k = sizeof cpuName; RegGetValueA(HKEY_LOCAL_MACHINE, "HARDWARE\\DESCRIPTION\\System\\CentralProcessor\\0", "ProcessorNameString", RRF_RT_REG_SZ, 0, cpuName, &k); _strlwr(cpuName);
    }
    bool game(DWORD p, wchar_t* nm) { return p && fr.draws(p, 5) && exe_of(p, nm, MAX_PATH) && (anyGame || !listed(nm, NEVER)); }
    void begin(DWORD p, double now) {
        pid = p; start = now; lastFrame = now; n = 0; id = 0; nMarks = 0; bg.n = 0; apps.reset(); win = secs(); ioT = 0; load.read(); cores.read(); fr.totals(p, base, hist0); last = base; memcpy(hist, hist0, sizeof hist);
        proc = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE, FALSE, p);
    }
    void mark() { if (pid && nMarks < 50) marks[nMarks++] = epoch() - start; }
    bool alive() { return proc && WaitForSingleObject(proc, 0) == WAIT_TIMEOUT; }
    void step() {                              // every 2 s
        double now = epoch();
        if (!pid) {
            DWORD p = front(); wchar_t nm[MAX_PATH];
            if (!game(p, nm)) { cand = 0; return; }
            if (cand != p) { cand = p; since = now; return; }
            if (now - since >= 6) { wcscpy(name, nm); cand = 0; begin(p, now); }
            return;
        }
        if (!alive() && !fr.draws(pid, 4)) { finish(lastFrame); return; }
        if (!fr.draws(pid, 20)) { if (!alive() || now - lastFrame > 1800) finish(lastFrame); return; }      // minimized: it goes on when the game draws again
        if (n == cap) { cap = cap ? cap * 2 : 512; rows = (double*)realloc(rows, sizeof(double) * KEYS * cap); bgAt = (int*)realloc(bgAt, sizeof(int) * cap); }
        double* r = rows + KEYS * n; for (int i = 0; i < KEYS; ++i) r[i] = NAN;
        r[T] = now; Frames::Totals t = last;
        if (fr.totals(pid, t, hist)) {
            if (t.count < last.count) { base = last = {}; memset(hist0, 0, sizeof hist0); }      // forgotten and counted from 0 again
            if (t.count > last.count && t.total > last.total) { r[FPS] = 1000.0 * (t.count - last.count) / (t.total - last.total); lastFrame = now; }
            if (t.sync_n > last.sync_n) r[SYNC] = double(t.sync_on - last.sync_on) / (t.sync_n - last.sync_n);
            last = t;
        }
        MEMORYSTATUSEX m = {sizeof m}; GlobalMemoryStatusEx(&m); SYSTEM_POWER_STATUS pw = {}; GetSystemPowerStatus(&pw);
        r[C_USE] = load.read(); r[C_TEMP] = chip.temp; r[C_CLK] = chip.clk; r[C_POW] = chip.watt; r[G_USE] = gpu.use; r[G_TEMP] = gpu.temp; r[G_CLK] = gpu.clk; r[G_POW] = gpu.watt; r[VRAM] = gpu.used; r[VRAM_TOTAL] = gpu.total;
        r[RAM] = 100.0 * (m.ullTotalPhys - m.ullAvailPhys) / m.ullTotalPhys; r[AVAIL] = m.ullAvailPhys / 1073741824.0; r[G_PLIM] = gpu.plim; r[G_THERM] = gpu.heat; r[G_HOT] = gpu.hot;
        r[CORE] = cores.read(); r[FG] = front() == pid; r[AC] = pw.ACLineStatus > 1 ? NAN : pw.ACLineStatus;
        IO_COUNTERS io; if (proc && GetProcessIoCounters(proc, &io)) { if (ioT) r[IO] = fmax(0, io.ReadTransferCount - io0) / fmax(.5, now - ioT) / 1048576; io0 = (double)io.ReadTransferCount; ioT = now; }
        static float w[Frames::RING]; int k = fr.since(pid, win, w, Frames::RING); r[FRAMES] = k;
        if (k >= 10) {
            qsort(w, k, sizeof w[0], [](const void* a, const void* b) { float x = *(float*)a, y = *(float*)b; return x < y ? -1 : x > y; });
            float med = w[k / 2]; int h = 0; for (int i = 0; i < k; ++i) h += w[i] > 2 * med; r[FT_MED] = med; r[HITCH] = h;
            if (med > 0) { int i = k / 2, j = k / 2; double d = 0; for (int c = 0; c <= k / 2; ++c) { double lo = i > 0 ? med - w[i - 1] : 1e9, hi = j < k - 1 ? w[j + 1] - med : 1e9; if (c == k / 2) break; if (lo < hi) { d = lo; --i; } else { d = hi; ++j; } } r[JIT] = d / med; }      // the middle distance from the median
        }
        char top[256] = "null"; if (n % 3 == 0 && !safe) apps.scan(pid, top, sizeof top);
        bgAt[n] = (int)bg.n; bg.add(top, strlen(top) + 1); ++n;
        if (n % 15 == 0 && now - start >= 60) save(now, true);
    }
    void pair(Buf& o, const char* nm, int c) { double sum = 0, top = NAN; int k = 0; for (int i = 0; i < n; ++i) { double v = rows[KEYS * i + c]; if (isfinite(v)) { sum += v; ++k; if (!(v <= top)) top = v; } } o.f(", \"%s\": [", nm); o.num(k ? sum / k : NAN); o.add(", "); o.num(top); o.add("]"); }
    void save(double end, bool live) {
        double t0 = secs(); Buf j, z, s; char u[MAX_PATH * 3];
        j.add("{"); for (int c = 0; c < KEYS; ++c) {
            j.f("%s\"%s\": [", c ? ", " : "", key(c));
            for (int i = 0; i < n; ++i) {
                double v = rows[KEYS * i + c]; if (i) j.add(", ");
                if (c == BG) j.add(bg.p + bgAt[i]); else if (c == T) j.f("%.3f", v); else if (!isfinite(v)) j.add("null");
                else if (c == G_PLIM || c == G_THERM || c == FG || c == AC) j.add(v ? "true" : "false"); else j.num(v, 6);
            }
            j.add("]");
        }
        j.add("}"); Deflate::run(j.p, j.n, z);
        unsigned count = last.count - base.count; double total = last.total - base.total; static unsigned d[Frames::BINS]; for (int i = 0; i < Frames::BINS; ++i) d[i] = hist[i] - hist0[i];
        double avg = total > 0 ? 1000 * count / total : NAN, l1 = count >= 1000 ? lows(d, count, .01) : NAN, l01 = count >= 10000 ? lows(d, count, .001) : NAN;
        char game8[MAX_PATH * 3]; utf8(name, game8, sizeof game8); strcpy(u, game8); s.add("{\"game\": "); s.str(u); s.f(", \"start\": %.3f, \"end\": %.3f, \"duration\": %.3f, \"samples\": %d, \"live\": %s, \"cpu_name\": ", start, end, end - start, n, live ? "true" : "false"); s.str(cpuName); s.add(", \"gpu_name\": "); s.str(gpu.name);
        s.add(", \"avg_fps\": "); s.num(avg); s.add(", \"low1\": "); s.num(l1); s.add(", \"low01\": "); s.num(l01); s.f(", \"frames\": %u, \"total_ms\": %.3f, \"ft\": [", count, total); s.num(1000 / avg); s.add(", "); s.num(1000 / l1); s.add(", "); s.num(1000 / l01); s.add("]");
        static const int two[] = {C_POW, G_POW, C_USE, G_USE, RAM, C_TEMP, G_TEMP, G_HOT, C_CLK, G_CLK, VRAM}; for (int c : two) pair(s, key(c), c);
        s.f(", \"scans\": %d, \"apps\": {", apps.scans); bool first = true;
        for (int i = 0; i < apps.n; ++i) { Apps::App& e = apps.a[i]; if (e.sum_cpu < .5 * apps.scans && e.top_ws < 300ull << 20 && e.sum_disk < apps.scans) continue; utf8(e.name, u, sizeof u); if (!first) s.add(", "); first = false; s.str(u); s.f(": [%.2f, %llu, %.2f]", e.sum_cpu, e.top_ws, e.sum_disk); }
        s.add("}, \"marks\": ["); for (int i = 0; i < nMarks; ++i) s.f("%s%.1f", i ? ", " : "", marks[i]); s.add("]}");
        id = store.save(id, game8, start, end - start, s, z); j.free_(); z.free_(); s.free_(); saveMs = (secs() - t0) * 1000;
    }
    void finish(double end) {
        if (end - start >= 60 && n >= 5) save(end, false);
        if (proc) CloseHandle(proc); proc = 0; pid = 0;
    }
};

// ---- warnings beside the clock: the rules of lmonitor/engine/sessions.py (class Alerts)
struct Alerts {
    enum { CPU_HOT, GPU_HOT, THROTTLE, CPU_JUMP, GPU_JUMP, VRAM, RAM, DISK, DROP, N };
    struct Rule { double hold; const char* group; const wchar_t *title, *tip; };
    static const Rule* rule(int i) {
        static const wchar_t* vents = L"شاید یک فن ایستاده یا جلوی دریچه‌ی هوا بسته است. ببین فن‌ها می‌چرخند یا نه.";
        static const Rule r[N] = {
            {30, "cpu", L"پردازنده خیلی داغ شده است.", L"ببین جلوی دریچه‌های هوا باز و فن‌ها تمیز باشند. لپ‌تاپ روی سطح سفت خنک‌تر می‌ماند."},
            {30, "gpu", L"کارت گرافیک خیلی داغ شده است.", L"ببین جلوی دریچه‌های هوا باز و فن‌ها تمیز باشند. می‌توانی تنظیمات گرافیک بازی را هم کمی پایین بیاوری."},
            {5, "gpu", L"کارت گرافیک داغ شد و خودش را کند کرد.", L"تا خنک شود شاید بازی‌ها کندتر باشند. فن‌ها و دریچه‌ها را تمیز کن و برای هوا جا بگذار."},
            {0, "cpu", L"پردازنده خیلی سریع داغ شد، بدون اینکه کارش بیشتر شود.", vents}, {0, "gpu", L"کارت گرافیک خیلی سریع داغ شد، بدون اینکه کارش بیشتر شود.", vents},
            {30, "gpu", L"حافظه‌ی خود کارت گرافیک (VRAM) تقریباً پر است.", L"شاید بازی گاهی لحظه‌ای مکث کند. در تنظیمات بازی، «کیفیت بافت» (Texture) را پایین بیاور."},
            {30, "ram", L"RAM تقریباً پر است.", L"برنامه‌هایی را که لازم نداری ببند، مثلاً مرورگری با تب‌های زیاد."},
            {0, "disk", L"یک درایو تقریباً پر است.", L"کمتر از یک‌دهم آن خالی است. «ذخیره‌سازی» را باز کن تا ببینی چه چیزی را می‌شود پاک کرد."},
            {3, "fps", L"FPS خیلی پایین آمد.", L"چیزی بازی را کند کرد. بعد از بازی، «جلسه‌ها» را باز کن تا ببینی چه بود."}};
        return r + i;
    }
    struct H { double t, v[4]; } h[40]; int nh = 0; struct F { double t, fps; } f[120]; int nf = 0;
    double since[N], gone[N], told[N]; bool active[N] = {}, off[N] = {}; double cpu = 90, gpu = 85, diskFree = 1, diskAt = -1e9;
    Alerts() { for (int i = 0; i < N; ++i) { since[i] = gone[i] = -1; told[i] = -1e12; } }
    bool jump(double now, int k, double end) {
        const H* a = 0; const H* b = 0; for (int i = nh > 40 ? nh - 40 : 0; i < nh; ++i) { const H& x = h[i % 40]; if (now - x.t <= 20 && isfinite(x.v[k])) { if (!a) a = &x; b = &x; } }
        return a && b->t - a->t >= 3 && b->v[k] - a->v[k] >= 25 && b->v[k] >= end && fabs(b->v[k + 2] - a->v[k + 2]) < 15;
    }
    bool fell(double now, double fps) {
        double p[120]; int n = 0; for (int i = nf > 120 ? nf - 120 : 0; i < nf; ++i) { const F& x = f[i % 120]; if (now - x.t > 5 && now - x.t <= 65) p[n++] = x.fps; }
        if (n < 10) return false; qsort(p, n, sizeof p[0], [](const void* a, const void* b) { double x = *(double*)a, y = *(double*)b; return x < y ? -1 : x > y ? 1 : 0; });
        return p[n / 2] >= 40 && fps < p[n / 2] * .5;
    }
    int check(double now, double ct, double cu, const Gpu& g, double ram, double fps) {      // -> the new warning or -1
        if (now - diskAt > 600) { diskAt = now; diskFree = 1; wchar_t d[] = L"C:\\"; for (DWORD m = GetLogicalDrives(), i = 0; i < 26; ++i) { d[0] = L'A' + i; ULARGE_INTEGER fr, all; if ((m >> i & 1) && GetDriveTypeW(d) == DRIVE_FIXED && GetDiskFreeSpaceExW(d, &fr, &all, 0) && all.QuadPart > 8ull << 30) diskFree = fmin(diskFree, double(fr.QuadPart) / all.QuadPart); } }
        h[nh++ % 40] = {now, {ct, g.temp, cu, g.use}}; bool on[N] = {}; if (isfinite(fps)) f[nf++ % 120] = {now, fps}; else nf = 0;
        on[CPU_HOT] = ct >= cpu; on[GPU_HOT] = g.temp >= gpu; on[THROTTLE] = g.heat == 1 && g.use >= 50; on[CPU_JUMP] = jump(now, 0, 90); on[GPU_JUMP] = jump(now, 1, 80);
        on[VRAM] = g.used / g.total >= .95; on[RAM] = ram >= 92; on[DISK] = diskFree < .1; on[DROP] = isfinite(fps) && fell(now, fps);
        int out = -1;
        for (int i = 0; i < N; ++i) {
            if (on[i] && !off[i]) {
                if (since[i] < 0) since[i] = now; gone[i] = -1;
                if (!active[i] && now - since[i] >= rule(i)->hold && now - told[i] >= (i == DISK ? 86400 : 900) && out < 0) { active[i] = true; told[i] = now; out = i; }
            } else { since[i] = -1; if (active[i]) { if (gone[i] < 0) gone[i] = now; if (now - gone[i] >= 60) { active[i] = false; gone[i] = -1; } } }
        }
        return out;
    }
};
