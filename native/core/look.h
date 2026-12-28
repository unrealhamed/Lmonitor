// The overlay bar: the app's settings (only read), what stands on the bar, and its picture. Looks: Simple (the smart bar) and Custom.
#pragma once
#include <objidl.h>
#include <gdiplus.h>
#include "session.h"
using namespace Gdiplus;

static const ARGB WHITE = 0xffffffff, YELLOW = 0xffffd400, RED = 0xffff3b30, DARKRED = 0xffe0163c, WARM = 0xffffb14a;
static int rnd(double v) { return (int)floor(v + 0.5); }
struct Item { char key[8]; }; struct Group { char name[8]; Item it[8]; int n; };

// ---- the settings, read again when the file changes
struct Look {
    double K = 1, alpha = .4, adv = 8.2; int PX = 15, MARGIN = 12, PADX = 13, H = 30, x = 0, y = 0, key = VK_F9; char pos[8] = "tc", side[8] = ""; wchar_t font[72] = L"Consolas", monitor[72] = L"primary";
    bool on = true, simple = false, open = false, careful = true, fa = true, fans = false, mine = true; Group g[8]; int n = 0; RECT screen = {0, 0, 1920, 1080};
    static void wide(Json j, wchar_t* out, int n) { if (!j.s || *j.s != '"') return; const char* e = Json::skip(j.s); int k = MultiByteToWideChar(CP_UTF8, 0, j.s + 1, int(e - j.s) - 2, out, n - 1); if (k > 0) out[k] = 0; }
    static void plain(Json j, char* out, int n) { if (!j.s || *j.s != '"') return; int k = int(Json::skip(j.s) - j.s) - 2; if (k > 0 && k < n) { memcpy(out, j.s + 1, k); out[k] = 0; } else if (!k) *out = 0; }
    void place() {                              // the screen it stands on, its scaling, the size of a letter
        struct Find { const wchar_t* want; HMONITOR at; } f = {monitor, 0};
        if (wcscmp(monitor, L"primary")) EnumDisplayMonitors(0, 0, [](HMONITOR m, HDC, RECT*, LPARAM a) -> BOOL {      // Qt's name of a display: its model, or \\.\DISPLAYn
            Find& f = *(Find*)a; MONITORINFOEXW i; i.cbSize = sizeof i; DISPLAY_DEVICEW d = {}; d.cb = sizeof d;
            if (GetMonitorInfoW(m, &i) && (!wcscmp(i.szDevice, f.want) || (EnumDisplayDevicesW(i.szDevice, 0, &d, 0) && !wcscmp(d.DeviceString, f.want)))) { f.at = m; return FALSE; } return TRUE; }, (LPARAM)&f);
        if (!f.at) f.at = MonitorFromPoint({0, 0}, MONITOR_DEFAULTTOPRIMARY);
        MONITORINFO i = {sizeof i}; if (GetMonitorInfoW(f.at, &i)) screen = i.rcMonitor;
        static auto dpi = (HRESULT(WINAPI*)(HMONITOR, int, UINT*, UINT*))GetProcAddress(LoadLibraryW(L"shcore.dll"), "GetDpiForMonitor"); UINT a = 96, b = 96; if (dpi) dpi(f.at, 0, &a, &b);
        double z = a / 96.0, t = K; K = t * z; PX = rnd(rnd(t * 11 * 1.4) * z); MARGIN = rnd(12 * K); PADX = rnd(13 * K); H = rnd(PX * 1.35) + 2 * rnd(5 * K);
        FontFamily fam(font); if (fam.GetLastStatus() != Ok) wcscpy(font, L"Consolas");
        Bitmap bm(8, 8); Graphics gr(&bm); gr.SetTextRenderingHint(TextRenderingHintAntiAlias); Font fo(font, (REAL)PX, FontStyleBold, UnitPixel); RectF box; StringFormat sf(StringFormat::GenericTypographic());
        if (gr.MeasureString(L"00000000000000000000", 20, &fo, PointF(0, 0), &sf, &box) == Ok && box.Width > 0) adv = box.Width / 20;
    }
    void read(const wchar_t* file, Alerts& al) {
        static const char fallback[] = "{\"show\": {\"fps\": true, \"g_use\": true, \"c_use\": true, \"r_use\": true}, \"ov_preset\": \"minimal\", \"on\": false, \"language\": \"en\"}";
        char* text = load(file); Json j{Json::ws(text ? text : fallback)};
        K = j.get("text").num(11) / 11; alpha = j.get("alpha").num(60) / 100; on = j.get("on").yes(false); open = j.get("bar_open").yes(false); careful = !j.get("safe_mode").is("off"); fa = j.get("language").is("fa");
        x = (int)j.get("x").num(0); y = (int)j.get("y").num(0); strcpy(pos, "tl"); plain(j.get("pos"), pos, 8); side[0] = 0; plain(j.get("ov_side"), side, 8); wcscpy(font, L"Consolas"); wide(j.get("font"), font, 64); wcscpy(monitor, L"primary"); wide(j.get("monitor"), monitor, 70);
        Json show = j.get("show"), preset = j.get("ov_preset"), names = j.get("order").get("groups"), items = j.get("order").get("items");
        mine = !j.get("ov_design").is("card") && !j.get("layout").is("v"); al.cpu = j.get("alert_cpu").num(90); al.gpu = j.get("alert_gpu").num(85);
        bool all = j.get("alerts_on").yes(true); for (int i = 0; i < Alerts::N; ++i) al.off[i] = !all;
        j.get("alerts_off").each([&](Json v) { for (int i = 0; i < Alerts::N; ++i) if (v.is(Alerts::rule(i)->group)) al.off[i] = true; });
        Json k = j.get("overlay_key"); key = VK_F9; if (k.s && k.s[1] == 'F' && k.s[2] >= '1' && k.s[2] <= '9') key = VK_F1 + atoi(k.s + 2) - 1;
        static const char* order[][9] = {{"FPS", "fps", "avg", "low", "ft"}, {"GPU", "g_use", "g_temp", "g_pow", "g_clk", "g_mem", "g_hot"}, {"CPU", "c_use", "c_temp", "c_pow", "c_clk"}, {"RAM", "r_use", "r_amt", "r_swap"}, {"FAN", "fans"}};
        n = 0; fans = false; int shown = 0, usual = 0; if (show.s) { for (auto& o : order) for (int i = 1; i < 9 && o[i]; ++i) shown += show.get(o[i]).yes(false); static const char* four[] = {"fps", "g_use", "c_use", "r_use"}; for (const char* q : four) usual += show.get(q).yes(false); }
        simple = preset.is("minimal") || ((!preset.s || preset.is("")) && shown == 4 && usual == 4);
        auto add = [&](int o) {
            Group q = {}; strcpy(q.name, order[o][0]);
            auto one = [&](const char* v) { if (q.n < 8 && (show.get(v).yes(false) || (simple && !strcmp(v, "low")))) { strcpy(q.it[q.n++].key, v); if (!strcmp(v, "fans")) fans = true; } };
            Json own = items.get(q.name); if (own.s) own.each([&](Json v) { for (int i = 1; i < 9 && order[o][i]; ++i) if (v.is(order[o][i])) one(order[o][i]); }); else for (int i = 1; i < 9 && order[o][i]; ++i) one(order[o][i]);
            if (n < 8 && (q.n || (simple && o < 4))) g[n++] = q;      // Simple: a part that is off joins the bar, also when none of its numbers was picked
        };
        if (names.s) names.each([&](Json v) { for (int o = 0; o < 5; ++o) if (v.is(order[o][0])) add(o); }); else for (int o = 0; o < 5; ++o) add(o);
        free(text); place();
    }
};

// ---- what is off right now, for the Simple bar only (lmonitor/engine/overlaywatch.py: the same limits and times)
struct Watch {
    enum { C_TEMP, G_TEMP, G_HOT, C_USE, G_USE, R_USE, G_MEM, N }; double since[N] = {}, until[N] = {}; bool lit[N] = {};
    static const char* key(int i) { static const char* k[] = {"c_temp", "g_temp", "g_hot", "c_use", "g_use", "r_use", "g_mem"}; return k[i]; }
    static char part(int i) { return "CGGCGRG"[i]; }
    void look(const double* v, double now, const Alerts& al) {
        const double limit[N] = {fmin(85, al.cpu), fmin(80, al.gpu), 95, 95, 95, 90, 95}; static const double back[N] = {5, 5, 5, 10, 10, 3, 3};
        for (int i = 0; i < N; ++i) {
            bool on = now < until[i], off = al.off[part(i) == 'C' ? Alerts::CPU_HOT : part(i) == 'G' ? Alerts::GPU_HOT : Alerts::RAM];
            if (off || !(v[i] >= limit[i] - (on ? back[i] : 0))) { since[i] = 0; if (off || (isfinite(v[i]) && i >= R_USE)) until[i] = 0; }
            else { if (!since[i]) since[i] = now; if (on || now - since[i] >= 3) until[i] = now + 3; }
            lit[i] = now < until[i];
        }
    }
};

// ---- what stands on the bar
struct Run { wchar_t s[40]; ARGB c; bool bold; int x; };
struct Bar { Run runs[48]; int n, splits[8], ns, width, glow[8][2], ng, rest; bool alarm; };
struct Now { double fps, avg, low, ms, cpu; MEMORYSTATUSEX m; };
static ARGB tone(double v, double y, double r, double d) { v = rnd(v); return v >= d ? DARKRED : v >= r ? RED : v >= y ? YELLOW : WHITE; }
struct Composer {
    Look& L; Gpu& gpu; Processor& chip; Fans& fans; Watch watch; Bar* B = 0; int X = 0; bool first = true, orange = false; int held[8] = {}; double shorter[8] = {};
    void put(const wchar_t* s, ARGB c, bool bold) { if (B->n == 48) return; Run& r = B->runs[B->n++]; wcsncpy(r.s, s, 39); r.s[39] = 0; r.c = c; r.bold = bold; r.x = X; X += rnd(wcslen(s) * L.adv); }
    void item(const wchar_t* tag, ARGB c, double v, const wchar_t* f, ...) {
        wchar_t b[40]; if (isfinite(v)) { va_list a; va_start(a, f); _vsnwprintf(b, 39, f, a); b[39] = 0; va_end(a); } else wcscpy(b, L"\x2013");
        if (L.simple) c = orange ? WARM : WHITE; if (!first) X += rnd(L.adv); first = false;
        if (tag) { put(tag, (c & 0xffffff & (orange ? 0xffffff : 0xffffff)) | 0xb8000000, false); if (!L.simple) B->runs[B->n - 1].c = 0xb8ffffff; X += rnd(L.adv); }
        put(b, c, true);
    }
    void one(const char* k, const Now& v) {
        auto is = [&](const char* s) { return !strcmp(k, s); }; auto G = [](double x) { return x / 1073741824.0; };
        orange = false; for (int i = 0; i < Watch::N; ++i) if (L.simple && watch.lit[i] && (is(Watch::key(i)) || (i == Watch::R_USE && is("r_amt")))) orange = true;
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
    void compose(const Now& v, const Alerts& al, Bar& next) {
        double t = secs(); memset(&next, 0, sizeof next); B = &next; X = L.MARGIN + L.PADX; double K = L.K;
        if (L.simple) { double now[Watch::N] = {chip.temp, gpu.temp, gpu.hot, v.cpu, gpu.use, (double)v.m.dwMemoryLoad, 100 * gpu.used / gpu.total}; watch.look(now, t, al); }
        bool any = false;
        for (int g = 0; g < L.n; ++g) {
            Group q = L.g[g]; char a = q.name[0], b = q.name[1]; bool off = false;
            for (int i = 0; L.simple && i < Watch::N; ++i) if (watch.lit[i] && Watch::part(i) == a) off = true;
            if (L.simple && a != 'F' && !off && !L.open) continue;
            if (off) {                          // its load and temperature side by side, and what is off itself
                Group full = {}; strcpy(full.name, q.name); static const char* row[] = {"g_use", "g_temp", "g_pow", "g_clk", "g_mem", "g_hot", "c_use", "c_temp", "r_use", "r_amt"};
                for (const char* k : row) {
                    if ((*k == 'g') != (a == 'G') || (*k == 'c') != (a == 'C')) continue; bool in = !strcmp(k + 1, "_use") || !strcmp(k + 1, "_temp");
                    for (int i = 0; i < q.n; ++i) in = in || !strcmp(q.it[i].key, k); for (int i = 0; i < Watch::N; ++i) in = in || (watch.lit[i] && !strcmp(Watch::key(i), k)); if (in) strcpy(full.it[full.n++].key, k);
                }
                q = full; next.alarm = true;
            }
            if (!q.n) continue;
            if (any) { X += rnd(8 * K); B->splits[B->ns++] = X; X += rnd(9 * K); } any = true; int left = X;
            wchar_t nm[8]; for (int i = 0; i < 8; ++i) nm[i] = q.name[i];
            put(nm, a == 'G' ? 0xff76b900 : a == 'C' ? 0xff2a9df4 : a == 'R' ? 0xffb0b0b0 : b == 'A' ? 0xff3fd0c2 : 0xc7ffffff, true); X += rnd(6 * K);
            int x0 = X; first = true; for (int i = 0; i < q.n; ++i) one(q.it[i].key, v);
            int w = X - x0;                     // as wide as its widest text of the last seconds: the bar does not step sideways with every digit
            if (w >= held[g] || held[g] - w > L.PX * 1.3) { held[g] = w; shorter[g] = 0; } else if (!shorter[g]) shorter[g] = t; else if (t - shorter[g] > 10) { held[g] = w; shorter[g] = 0; }
            X = x0 + held[g]; if (off && L.open) { next.glow[next.ng][0] = left; next.glow[next.ng++][1] = X; }
            if (a == 'F' && L.simple && !L.open) next.rest = X + L.PADX + L.MARGIN;
        }
        next.width = X + L.PADX + L.MARGIN; if (!next.rest) next.rest = next.width;
    }
};

// ---- the picture: the glass is drawn once for a width, after that only the texts that changed
struct Painter {
    Look& L; HDC mem = CreateCompatibleDC(0); HBITMAP dib = 0; unsigned *bits = 0, *glass = 0; int dibW = 0, dibH = 0; Bar on = {}; bool stale = true; int left = 0, top = 0;
    static void round(GraphicsPath& p, REAL x, REAL y, REAL w, REAL h, REAL r) { REAL d = 2 * r; p.AddArc(x, y, d, d, 180, 90); p.AddArc(x + w - d, y, d, d, 270, 90); p.AddArc(x + w - d, y + h - d, d, d, 0, 90); p.AddArc(x, y + h - d, d, d, 90, 90); p.CloseFigure(); }
    void back(Graphics& g, const Bar& b, int W) {
        REAL w = REAL(W - 2 * L.MARGIN), m = (REAL)L.MARGIN, H = (REAL)L.H; double edge = fmin(1, L.alpha / .4); int al = rnd(255 * L.alpha); g.Clear(0);      // no shadow: Simple and Custom have none
        if (b.alarm) for (int n = 1; n <= 7; ++n) { REAL o = REAL(10 * L.K * pow(n / 7.0, 1.5)); GraphicsPath p; round(p, m - o, m - o, w + 2 * o, H + 2 * o, H / 2 + o); GraphicsPath in; round(in, m, m, w, H, H / 2); p.AddPath(&in, FALSE); SolidBrush c(Color(22, 255, 177, 74)); g.FillPath(&c, &p); }
        GraphicsPath p; round(p, m, m, w, H, H / 2); LinearGradientBrush lg(PointF(0, m - 1), PointF(0, m + H + 1), Color(al, 19, 21, 27), Color(al, 11, 12, 16)); g.FillPath(&lg, &p);
        GraphicsPath e; round(e, m + .5f, m + .5f, w - 1, H - 1, (H - 1) / 2); Pen pen(b.alarm ? Color(166, 255, 177, 74) : Color(rnd(33 * edge), 255, 255, 255), 1); g.DrawPath(&pen, &e);
        SolidBrush line(Color(51, 255, 255, 255)); for (int i = 0; i < b.ns; ++i) g.FillRectangle(&line, b.splits[i], L.MARGIN + (L.H - L.PX) / 2, 1, L.PX);
        for (int i = 0; i < b.ng; ++i) { GraphicsPath q; REAL k = (REAL)L.K, h = REAL(L.H - 2 * rnd(5 * L.K)) + 2 * k; round(q, b.glow[i][0] - 6 * k, m + (H - h) / 2, b.glow[i][1] - b.glow[i][0] + 12 * k, h, fmin(h / 2, 9 * k)); SolidBrush f(Color(41, 255, 177, 74)); g.FillPath(&f, &q); Pen o(Color(107, 255, 177, 74), 1); g.DrawPath(&o, &q); }
    }
    void draw(HWND win, const Bar& b, bool quiet, const wchar_t* shot) {
        if (!b.n) return; int W = b.width, HH = L.H + 2 * L.MARGIN;
        bool all = stale || !dib || W != on.width || b.n != on.n || b.alarm != on.alarm || b.ns != on.ns || b.ng != on.ng || memcmp(b.splits, on.splits, sizeof b.splits) || memcmp(b.glow, on.glow, sizeof b.glow); stale = false;
        if (!dib || W > dibW || HH != dibH) {   // the picture only grows, in steps: no new memory every second
            if (dib) DeleteObject(dib); dibW = (W + 63) / 64 * 64; dibH = HH; BITMAPINFO bi = {}; bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = dibW; bi.bmiHeader.biHeight = -HH; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32;
            dib = CreateDIBSection(0, &bi, DIB_RGB_COLORS, (void**)&bits, 0, 0); SelectObject(mem, dib); glass = (unsigned*)realloc(glass, dibW * HH * 4); all = true;
        }
        GdiFlush(); int l = W, r = 0;
        {
            Bitmap bm(dibW, HH, dibW * 4, PixelFormat32bppPARGB, (BYTE*)bits); Graphics g(&bm);
            g.SetSmoothingMode(SmoothingModeAntiAlias); g.SetPixelOffsetMode(PixelOffsetModeHalf); g.SetTextRenderingHint(TextRenderingHintAntiAlias);
            if (all) { back(g, b, W); g.Flush(FlushIntentionSync); memcpy(glass, bits, dibW * HH * 4); l = 0; r = W; }
            FontFamily fam(L.font); Font reg(&fam, (REAL)L.PX, FontStyleRegular, UnitPixel), bold(&fam, (REAL)L.PX, FontStyleBold, UnitPixel); StringFormat sf(StringFormat::GenericTypographic());
            REAL y = L.MARGIN + (L.H - fam.GetLineSpacing(FontStyleBold) * (REAL)L.PX / fam.GetEmHeight(FontStyleBold)) / 2; double help = fmax(0, 1 - L.alpha / .5);      // the clearer the glass, the stronger the dark edge under the text
            auto wide = [&](const Run& t) { return rnd(wcslen(t.s) * L.adv) + 2; };
            auto differs = [&](int i) { return all || memcmp(&b.runs[i], &on.runs[i], sizeof(Run)); };
            if (!all) for (int i = 0; i < b.n; ++i) if (differs(i)) for (int o = 0; o < 2; ++o) {      // the clean glass where the old and the new text stand
                const Run* t = o ? &b.runs[i] : &on.runs[i]; int x0 = t->x - 1 < 0 ? 0 : t->x - 1, x1 = t->x + wide(*t); if (x1 > W) x1 = W;
                for (int q = 0; q < HH; ++q) memcpy(bits + q * dibW + x0, glass + q * dibW + x0, (x1 - x0) * 4); if (x0 < l) l = x0; if (x1 > r) r = x1;
            }
            for (int i = 0; i < b.n; ++i) if (differs(i)) {      // (a letter's width lies between two texts: none touches its neighbour)
                const Run& t = b.runs[i]; Font* f = t.bold ? &bold : &reg; SolidBrush dark(Color(rnd(200 * help), 0, 0, 0)), c((Color)t.c); g.SetClip(Rect(t.x - 1, 0, wide(t) + 1, HH));
                if (help > 0) g.DrawString(t.s, -1, f, PointF((REAL)t.x, y + 1), &sf, &dark); g.DrawString(t.s, -1, f, PointF((REAL)t.x, y), &sf, &c);
            }
        }
        on = b; if (r <= l) return;
        // its place: one of nine, or where it was dragged to. A dragged Simple bar was kept with room for two parts beside it: it holds on to its own side of that
        RECT s = L.screen; int sw = s.right - s.left, sh = s.bottom - s.top, x, y;
        if (!strcmp(L.pos, "custom")) { int room = L.simple ? b.rest + 17 * L.PX : W; x = L.x + (!strcmp(L.side, "right") ? room - W : !strcmp(L.side, "center") ? (room - W) / 2 : 0); y = L.y; }
        else { const char* p = !strcmp(L.pos, "left") ? "tl" : !strcmp(L.pos, "center") ? "tc" : !strcmp(L.pos, "right") ? "tr" : L.pos; x = int((sw - W) * (p[1] == 'c' ? .5 : p[1] == 'r' ? 1 : 0)); y = int((sh - HH) * (p[0] == 'm' ? .5 : p[0] == 'b' ? 1 : 0)); }
        x = x > sw - W ? sw - W : x; y = y > sh - HH ? sh - HH : y; if (x < 0) x = 0; if (y < 0) y = 0; left = s.left + x; top = s.top + y;
        POINT at = {left, top}, o = {0, 0}; SIZE sz = {W, HH}; BLENDFUNCTION bf = {AC_SRC_OVER, 0, BYTE(quiet ? 0 : 255), AC_SRC_ALPHA}; RECT dirty = {l, 0, r, HH};
        UPDATELAYEREDWINDOWINFO u = {sizeof u}; u.pptDst = &at; u.psize = &sz; u.hdcSrc = mem; u.pptSrc = &o; u.pblend = &bf; u.dwFlags = ULW_ALPHA; u.prcDirty = all ? 0 : &dirty; UpdateLayeredWindowIndirect(win, &u);
        if (shot) { FILE* f = _wfopen(shot, L"wb"); if (f) { int d[2] = {W, HH}; fwrite(d, 4, 2, f); for (int q = 0; q < HH; ++q) fwrite(bits + q * dibW, 4, W, f); fclose(f); } }
    }
};
