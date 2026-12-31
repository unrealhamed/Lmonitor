// The four looks of the overlay (Simple, Custom, Dashboard, Graph): the settings they need, what stands where. The measures are those of
// components/OverlayBar.qml, OverlayCard.qml and GraphHud.qml; the pictures were compared side by side (tests: /sample).
#pragma once
#include "draw.h"
#include "session.h"

// ---- a value of the settings: a game's own one first (Settings.PROFILE_KEYS), else the normal one
struct Conf { Json own, base; Json get(const char* k) const { Json v = own.get(k); return v.s ? v : base.get(k); } };
static void wide(Json j, wchar_t* out, int n) { if (!j.s || *j.s != '"') return; const char* e = Json::skip(j.s); int k = MultiByteToWideChar(CP_UTF8, 0, j.s + 1, int(e - j.s) - 2, out, n - 1); if (k > 0) out[k] = 0; }
static void plain(Json j, char* out, int n) { if (!j.s || *j.s != '"') return; int k = int(Json::skip(j.s) - j.s) - 2; if (k > 0 && k < n) { memcpy(out, j.s + 1, k); out[k] = 0; } else if (!k) *out = 0; }

// ---- keys as the app writes them: "F9", "Ctrl+Shift+M", "Mouse 4" (lmonitor/engine/hotkey.py)
struct Key {
    int vk = 0; bool ctrl = false, alt = false, shift = false;
    static int code(const char* s) {
        size_t n = strlen(s); if (n == 1) { if ((*s >= 'A' && *s <= 'Z') || (*s >= '0' && *s <= '9')) return *s; static const char* sign = ";=,-./`[\\]'"; static const unsigned char at[] = {0xBA, 0xBB, 0xBC, 0xBD, 0xBE, 0xBF, 0xC0, 0xDB, 0xDC, 0xDD, 0xDE}; const char* p = strchr(sign, *s); return p && *p ? at[p - sign] : 0; }
        if (*s == 'F' && s[1] >= '1' && s[1] <= '9') return 0x6F + atoi(s + 1);
        if (!strncmp(s, "Num ", 4) && n == 5) { if (s[4] >= '0' && s[4] <= '9') return 0x60 + s[4] - '0'; return s[4] == '*' ? 0x6A : s[4] == '+' ? 0x6B : s[4] == '-' ? 0x6D : s[4] == '.' ? 0x6E : s[4] == '/' ? 0x6F : 0; }
        static const struct { const char* n; int v; } t[] = {{"Num Lock", 0x90}, {"Insert", 0x2D}, {"Delete", 0x2E}, {"Home", 0x24}, {"End", 0x23}, {"Page Up", 0x21}, {"Page Down", 0x22}, {"Pause", 0x13}, {"Scroll Lock", 0x91}, {"Caps Lock", 0x14}, {"Print Screen", 0x2C}, {"Tab", 9}, {"Space", 0x20}, {"Enter", 0x0D},
            {"Backspace", 8}, {"Left", 0x25}, {"Up", 0x26}, {"Right", 0x27}, {"Down", 0x28}, {"Mouse 4", 5}, {"Mouse 5", 6}, {"Volume Mute", 0xAD}, {"Volume Down", 0xAE}, {"Volume Up", 0xAF}, {"Next Track", 0xB0}, {"Previous Track", 0xB1}, {"Play / Pause", 0xB3}};
        for (auto& x : t) if (!strcmp(x.n, s)) return x.v; return 0;
    }
    static Key of(Json j, const char* dflt) {
        char b[48]; strcpy(b, dflt); plain(j, b, 48); if (strchr(b, '\\') && b[1] == '\\') b[1] = 0; Key k; const char* s = b;
        for (;;) { if (!strncmp(s, "Ctrl+", 5) && s[5]) { k.ctrl = true; s += 5; } else if (!strncmp(s, "Alt+", 4) && s[4]) { k.alt = true; s += 4; } else if (!strncmp(s, "Shift+", 6) && s[6]) { k.shift = true; s += 6; } else break; } k.vk = code(s); return k;
    }
    static bool held(int v) { return (GetAsyncKeyState(v) & 0x8000) != 0; }
    bool down() const { return vk && held(vk) && (!ctrl || held(VK_CONTROL)) && (!alt || held(VK_MENU)) && (!shift || held(VK_SHIFT)); }
    bool foreign() const {                      // what is held is another program's key (Hotkey.KNOWN / TAKEN), not this one
        bool c = held(VK_CONTROL), a = held(VK_MENU), s = held(VK_SHIFT); if (c == ctrl && a == alt && s == shift) return false;
        if (a && !c && !s) return vk == 'Z' || vk == 'R' || vk == VK_F1 || vk == VK_F9 || vk == VK_F10 || vk == VK_TAB || vk == VK_F4 || vk == VK_SPACE || vk == VK_LEFT || vk == VK_RIGHT; if (s && !c && !a) return vk == VK_TAB; if (c && a && !s) return vk == VK_DELETE; if (c && !a && !s) return vk == 'K'; return !c && !a && !s && vk == VK_F12;
    }
    Key next() const {                          // the key of the next look: this one with Ctrl, else Shift, else Alt (Hotkey.look)
        for (int m = 0; m < 3; ++m) { Key k = *this; if (m == 0 ? ctrl : m == 1 ? shift || (vk >= 0x60 && vk <= 0x6F) : alt) continue; (m == 0 ? k.ctrl : m == 1 ? k.shift : k.alt) = true;
            bool c = k.ctrl, a = k.alt, s = k.shift; if ((c && !a && !s && (vk == 'K' || vk == 'F' || vk == '0' || vk == 0xBD || vk == 0xBB || vk == 0x60 || vk == 0x6B || vk == 0x6D)) || (c && s && !a && vk == 0xBB) || (s && !c && !a && vk == VK_TAB) || (c && a && vk == VK_DELETE)
                || (a && !c && !s && (vk == 'Z' || vk == 'R' || vk == VK_F1 || vk == VK_F9 || vk == VK_F10 || vk == VK_TAB || vk == VK_F4 || vk == VK_SPACE || vk == VK_LEFT || vk == VK_RIGHT))) continue; return k; } return Key{};
    }
};

// ---- a display by the name the window (Qt) knows it by: the monitor's own name, else \\.\DISPLAYn
struct Screens {
    static bool name(const wchar_t* device, wchar_t* out, int n) {
        UINT32 np = 0, nm = 0; static DISPLAYCONFIG_PATH_INFO p[32]; static DISPLAYCONFIG_MODE_INFO m[64]; if (GetDisplayConfigBufferSizes(QDC_ONLY_ACTIVE_PATHS, &np, &nm) || np > 32 || nm > 64 || QueryDisplayConfig(QDC_ONLY_ACTIVE_PATHS, &np, p, &nm, m, 0)) return false;
        for (UINT32 i = 0; i < np; ++i) {
            DISPLAYCONFIG_SOURCE_DEVICE_NAME s = {}; s.header = {DISPLAYCONFIG_DEVICE_INFO_GET_SOURCE_NAME, sizeof s, p[i].sourceInfo.adapterId, p[i].sourceInfo.id}; if (DisplayConfigGetDeviceInfo(&s.header) || wcscmp(s.viewGdiDeviceName, device)) continue;
            DISPLAYCONFIG_TARGET_DEVICE_NAME t = {}; t.header = {DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME, sizeof t, p[i].targetInfo.adapterId, p[i].targetInfo.id}; if (DisplayConfigGetDeviceInfo(&t.header) || !*t.monitorFriendlyDeviceName) return false; wcsncpy(out, t.monitorFriendlyDeviceName, n - 1); out[n - 1] = 0; return true;
        }
        return false;
    }
    static void label(HMONITOR m, wchar_t* out, int n) { MONITORINFOEXW i; i.cbSize = sizeof i; out[0] = 0; if (GetMonitorInfoW(m, &i) && !name(i.szDevice, out, n)) wcsncpy(out, i.szDevice, n - 1); }
    static HMONITOR find(const wchar_t* want) {
        struct F { const wchar_t* w; HMONITOR at; } f = {want, 0};
        if (wcscmp(want, L"primary")) EnumDisplayMonitors(0, 0, [](HMONITOR m, HDC, RECT*, LPARAM a) -> BOOL { F& f = *(F*)a; wchar_t b[72]; label(m, b, 72); MONITORINFOEXW i; i.cbSize = sizeof i; if (!wcscmp(b, f.w) || (GetMonitorInfoW(m, &i) && !wcscmp(i.szDevice, f.w))) { f.at = m; return FALSE; } return TRUE; }, (LPARAM)&f);
        return f.at ? f.at : MonitorFromPoint({0, 0}, MONITOR_DEFAULTTOPRIMARY);
    }
    static double scale(HMONITOR m) { static auto f = (HRESULT(WINAPI*)(HMONITOR, int, UINT*, UINT*))GetProcAddress(LoadLibraryW(L"shcore.dll"), "GetDpiForMonitor"); UINT a = 96, b = 96; if (f) f(m, 0, &a, &b); return a / 96.0; }
};
struct Place { char pos[8] = "tl", side[8] = ""; int x = 0, y = 0; wchar_t monitor[72] = L"primary"; RECT scr = {0, 0, 1920, 1080}; double z = 1;
    void read(const Conf& j, const char* pre) {
        char k[24]; auto key = [&](const char* s) { snprintf(k, sizeof k, "%s%s", pre, s); return j.get(k); }; plain(key("pos"), pos, 8); x = (int)key("x").num(0); y = (int)key("y").num(0); if (!*pre) plain(j.get("ov_side"), side, 8); wide(key("monitor"), monitor, 70);
        HMONITOR m = Screens::find(monitor); MONITORINFO i = {sizeof i}; if (GetMonitorInfoW(m, &i)) scr = i.rcMonitor; z = Screens::scale(m);
    }
    POINT at(int w, int h, int room, int edge) const {      // room: the width of the window the place was saved for; edge: how far it stays away from the screen's edge
        int sw = scr.right - scr.left, sh = scr.bottom - scr.top, X, Y; const char* p = !strcmp(pos, "left") ? "tl" : !strcmp(pos, "center") ? "tc" : !strcmp(pos, "right") ? "tr" : pos;
        if (!strcmp(pos, "custom")) { X = x + (!strcmp(side, "right") ? room - w : !strcmp(side, "center") ? (room - w) / 2 : 0); Y = y; }
        else { X = edge + int((sw - w - 2 * edge) * (p[1] == 'c' ? .5 : p[1] == 'r' ? 1 : 0)); Y = edge + int((sh - h - 2 * edge) * (p[0] == 'm' ? .5 : p[0] == 'b' ? 1 : 0)); }
        if (X > sw - w - edge) X = sw - w - edge; if (Y > sh - h - edge) Y = sh - h - edge; if (X < edge) X = edge; if (Y < edge) Y = edge; return {scr.left + X, scr.top + Y};
    }
};

struct Look {
    struct Group { char name[8]; char it[8][8]; int n; }; Group g[8]; int n = 0; Place bar, hud; Key key, look, mark; wchar_t font[72] = L"Consolas"; ARGB cpu = 0xff5fb0ff, gpu = 0xff7ee36a;
    bool on = false, hudOn = false, card = false, simple = false, open = false, vertical = false, graph = false, careful = true, fa = false, calm = false, bits = false, profiles = true, hudSmooth = true, phoneOn = false, phoneCtl = true, phoneApps = false, darkUi = false; char accent[8] = "blue";
    double text = 11, alpha = .6, cardK = 1, cardA = .75, hudK = 1, hudA = .65, refresh = 1; int hudSecs = 0, nh = 0, theme = 0; char hi[10][8];
    bool shows(const char* k) const { for (int i = 0; i < n; ++i) for (int q = 0; q < g[i].n; ++q) if (!strcmp(g[i].it[q], k)) return true; return false; }
    bool draws(const char* k) const { for (int i = 0; i < nh; ++i) if (!strcmp(hi[i], k)) return true; return false; }
    static ARGB brand(bool intel, bool amd, bool nv, bool second, ARGB d) { return nv ? second ? 0xffB6E45E : 0xff76B900 : amd ? second ? 0xffFFA3A6 : 0xffFF5C62 : intel ? second ? 0xff9BD0F8 : 0xff2A9DF4 : d; }
    void read(const char* text_, const wchar_t* game, Alerts& al, const char* cpuName, const char* gpuName) {
        static const char fallback[] = "{\"show\": {\"fps\": true, \"g_use\": true, \"c_use\": true, \"r_use\": true}, \"ov_preset\": \"minimal\", \"on\": false, \"language\": \"en\"}";
        Json all{Json::ws(text_ ? text_ : fallback)}; Conf j{{}, all}; profiles = all.get("profiles_on").yes(true);
        if (profiles && *game) { char u[MAX_PATH * 3]; wchar_t low[MAX_PATH]; wcscpy(low, game); _wcslwr(low); utf8(low, u, sizeof u); j.own = all.get("game_profiles").get(u); }
        on = j.get("on").yes(false); hudOn = j.get("hud_on").yes(false); card = j.get("ov_design").is("card"); vertical = j.get("layout").is("v"); text = j.get("text").num(11); alpha = j.get("alpha").num(60) / 100; open = j.get("bar_open").yes(false); careful = !j.get("safe_mode").is("off"); fa = j.get("language").is("fa"); phoneOn = all.get("phone_on").yes(false); phoneCtl = all.get("phone_control").yes(true); phoneApps = all.get("phone_apps").yes(false); darkUi = all.get("ui_mode").is("dark"); if (all.get("ui_mode").is("auto")) { DWORD v = 1, z = sizeof v; RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize", L"AppsUseLightTheme", RRF_RT_REG_DWORD, 0, &v, &z); darkUi = !v; } strcpy(accent, "blue"); for (const char* a : {"violet", "pink", "orange", "mint", "slate"}) if (all.get("ui_accent").is(a)) strcpy(accent, a);
        cardK = fmax(.8, fmin(1.6, j.get("card_size").num(100) / 100)); cardA = j.get("card_alpha").num(75) / 100; bits = j.get("net_unit").is("bits"); refresh = fmax(.5, j.get("refresh").num(1)); wide(j.get("font"), font, 64); bar.read(j, ""); hud.read(j, "hud_"); if (!j.get("hud_pos").s) strcpy(hud.pos, "tl");
        hudK = j.get("hud_size").is("s") ? .88 : j.get("hud_size").is("l") ? 1.3 : 1; hudA = j.get("hud_alpha").num(65) / 100; hudSecs = (int)j.get("hud_window").num(0); hudSmooth = !j.get("hud_motion").is("saver"); static const char* th[] = {"neon", "toxic", "crimson", "violet", "ice", "gold", "mono"}; theme = 0; for (int i = 0; i < 7; ++i) if (j.get("hud_theme").is(th[i])) theme = i;
        nh = 0; static const char* known[] = {"fps", "ft", "g_temp", "c_temp", "g_use", "c_use", "r_use", "g_pow", "c_pow", "fans"}; j.get("hud_items").each([&](Json v) { for (const char* k : known) if (v.is(k) && nh < 10 && !draws(k)) strcpy(hi[nh++], k); }); if (!nh) { strcpy(hi[0], "fps"); strcpy(hi[1], "g_temp"); nh = 2; }
        BOOL anim = TRUE; SystemParametersInfoW(0x1042, 0, &anim, 0); calm = j.get("ui_solid").yes(false) || j.get("motion").is("saver") || !anim;
        al.cpu = j.get("alert_cpu").num(90); al.gpu = j.get("alert_gpu").num(85); bool warn = j.get("alerts_on").yes(true); for (int i = 0; i < Alerts::N; ++i) al.off[i] = !warn; j.get("alerts_off").each([&](Json v) { for (int i = 0; i < Alerts::N; ++i) if (v.is(Alerts::rule(i)->group)) al.off[i] = true; });
        key = Key::of(j.get("overlay_key"), "F9"); if (!key.vk) key.vk = VK_F9; mark = Key::of(j.get("mark_key"), "Ctrl+Shift+M"); look = key.next();
        bool cn = strstr(cpuName, "nvidia"), ca = strstr(cpuName, "amd") || strstr(cpuName, "ryzen"), ci = strstr(cpuName, "intel"), gn = *gpuName && (strstr(gpuName, "nvidia") || strstr(gpuName, "geforce")), ga = strstr(gpuName, "amd") || strstr(gpuName, "radeon"), gi = strstr(gpuName, "intel"); gpu = brand(gi, ga, gn, false, 0xff7ee36a); cpu = brand(ci, ca, cn, (ci && gi) || (ca && ga), 0xff5fb0ff);
        static const char* order[][9] = {{"FPS", "fps", "avg", "low", "ft", "graph"}, {"GPU", "g_use", "g_temp", "g_hot", "g_pow", "g_clk", "g_mem"}, {"CPU", "c_use", "c_temp", "c_pow", "c_clk"}, {"RAM", "r_use", "r_amt", "r_swap"}, {"NET", "n_down", "n_up"}, {"FAN", "fans"}};
        Json show = j.get("show"), preset = j.get("ov_preset"), names = j.get("order").get("groups"), items = j.get("order").get("items"); int shown = 0, usual = 0;
        for (auto& o : order) for (int i = 1; i < 9 && o[i]; ++i) shown += show.get(o[i]).yes(false); static const char* four[] = {"fps", "g_use", "c_use", "r_use"}; for (const char* q : four) usual += show.get(q).yes(false);
        simple = !preset.is("custom") && shown == 4 && usual == 4 && !card; graph = !simple && show.get("graph").yes(false); if (simple) vertical = false; n = 0;      // OverlayPresets._bar_look
        auto add = [&](int o) {
            Group q = {}; strcpy(q.name, order[o][0]); auto one = [&](const char* v) { if (q.n < 8 && strcmp(v, "graph") && (show.get(v).yes(false) || (simple && !strcmp(v, "low")))) strcpy(q.it[q.n++], v); };
            Json own = items.get(q.name); if (own.s) own.each([&](Json v) { for (int i = 1; i < 9 && order[o][i]; ++i) if (v.is(order[o][i])) one(order[o][i]); }); else for (int i = 1; i < 9 && order[o][i]; ++i) one(order[o][i]);
            if (n < 8 && (q.n || (graph && !o) || (simple && o < 4))) g[n++] = q;
        };
        if (names.s) names.each([&](Json v) { for (int o = 0; o < 6; ++o) if (v.is(order[o][0])) add(o); }); else for (int o = 0; o < 6; ++o) add(o);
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
// ---- numbers that follow the game at once and can still be read (CalmNumbers in lmonitor/engine/telemetry.py). 0 FPS, 1 FPS again for the frame time, 2 average, 3 1% Low
struct Calm {
    double shown[4] = {NAN, NAN, NAN, NAN}, sum[4] = {}, newest[4] = {}, t = -1e9, turn = -1e9; int n[4] = {}, off_[4] = {};
    void read(const double* v, double now) {
        static const double step[4] = {1, 0, 1, 1}; bool moved = false, big = false;
        for (int k = 0; k < 4; ++k) {
            double old = shown[k]; if (!isfinite(v[k]) || !isfinite(old)) { shown[k] = v[k]; n[k] = isfinite(v[k]); sum[k] = newest[k] = v[k]; off_[k] = 0; continue; }
            if (!n[k]) sum[k] = 0; sum[k] += v[k]; newest[k] = v[k]; ++n[k]; double f = fmax(.03 * old, fmin(step[k], .06 * old)); int way = fabs(v[k] - old) <= f ? 0 : v[k] > old ? 1 : -1;
            if (way && fabs(v[k] - old) > .15 * old) big = true; else if (way && way == off_[k]) moved = true; off_[k] = way;
        }
        double stood = now - t; moved = (moved || big) && !(stood < (big ? .2 : .5) - .02); bool due = !(stood < .48) && !(now - turn < .48); if (!moved && !due) return; bool changed = false;
        for (int k = 0; k < 4; ++k) { double old = shown[k]; if (!n[k] || !isfinite(old)) continue; double x = moved || k > 1 ? newest[k] : sum[k] / n[k]; if (moved || fabs(x - old) >= fmin(step[k], .05 * old)) { changed = changed || x != old; shown[k] = x; } n[k] = 0; }
        turn = now; if (changed) t = now;
    }
};

struct Now { bool game, reads; double fps, avg, low, ms, cpu, down, up; MEMORYSTATUSEX m; };
struct History { struct P { double t; float v; }; static const int N = 640; P p[N]; int n = 0; void add(double t, double v) { if (isfinite(v)) p[n++ % N] = {t, (float)v}; } const P& at(int i) const { return p[i % N]; } int first() const { return n > N ? n - N : 0; } };
static ARGB tone(double v, double y, double r, double d) { if (!isfinite(v)) return WHITE; v = rnd(v); return v >= d ? DARKRED : v >= r ? RED : v >= y ? YELLOW : WHITE; }

struct Looks {
    enum { FPS, FT, G_TEMP, C_TEMP, G_USE, C_USE, R_USE, G_POW, C_POW, FAN1, SERIES = FAN1 + 8 };
    Look& L; Gpu& gpu; Processor& chip; Fans& fans; Watch watch; History hist[SERIES]; Scene* S = 0; double X = 0, base = 0; bool first = true, orange = false; int fb = 0, fr = 0; double held[8] = {}, shorter[8] = {}, K = 1; double calmAt = -1e9; wchar_t calm[SERIES][16] = {};
    Looks(Look& l, Gpu& g, Processor& c, Fans& f) : L(l), gpu(g), chip(c), fans(f) {}
    static double memUse(const Now& v) { return 100.0 * (double)(v.m.ullTotalPhys - v.m.ullAvailPhys) / fmax(1, (double)v.m.ullTotalPhys); }

    // ================ the bar
    double put(const wchar_t* s, ARGB c, bool bold) { double w = S->text(bold ? fb : fr, s, X, base, c); X += w; return w; }
    void item(const wchar_t* tag, ARGB c, double v, const wchar_t* f, ...) {
        wchar_t b[44]; if (isfinite(v)) { va_list a; va_start(a, f); _vsnwprintf(b, 43, f, a); b[43] = 0; va_end(a); } else wcscpy(b, L"\x2014");
        if (L.simple) c = orange ? WARM : WHITE; double sp = letters.width(fr, L" "); if (!first) X += sp; first = false;
        if (tag) { put(tag, fade(L.simple ? c : WHITE, .72), false); X += sp; } put(b, c, true);
    }
    static void speed(double v, bool bits, wchar_t* b) { if (!isfinite(v)) wcscpy(b, L"\x2014"); else if (bits) v * 8 >= 1e6 ? swprintf(b, 20, L"%.1fMbps", v * 8 / 1e6) : swprintf(b, 20, L"%.0fKbps", v * 8 / 1e3); else v >= 1048576 ? swprintf(b, 20, L"%.1fMB/s", v / 1048576) : swprintf(b, 20, L"%.0fKB/s", v / 1024); }
    void one(const char* k, const Now& v) {
        auto is = [&](const char* s) { return !strcmp(k, s); }; auto G = [](double x) { return x / 1073741824.0; }; double ram = memUse(v);
        orange = false; for (int i = 0; i < Watch::N; ++i) if (L.simple && watch.lit[i] && (is(Watch::key(i)) || (i == Watch::R_USE && is("r_amt")))) orange = true;
        if (is("fps")) item(0, WHITE, v.fps, L"%d", rnd(v.fps)); else if (is("avg")) item(L"avg", WHITE, v.avg, L"%d", rnd(v.avg)); else if (is("low")) item(L"1% Low", WHITE, v.low, L"%d", rnd(v.low)); else if (is("ft")) item(0, WHITE, v.ms, L"%.1fms", v.ms);
        else if (is("g_use")) item(0, tone(gpu.use, 60, 85, 999), gpu.use, L"%d%%", rnd(gpu.use)); else if (is("g_temp")) item(0, tone(gpu.temp, 65, 75, 80), gpu.temp, L"%d\x00b0""C", rnd(gpu.temp));
        else if (is("g_pow")) item(0, WHITE, gpu.watt, L"%dW", rnd(gpu.watt)); else if (is("g_clk")) item(0, WHITE, gpu.clk, L"%dMHz", rnd(gpu.clk));
        else if (is("g_mem")) item(0, tone(100 * gpu.used / gpu.total, 90, 95, 999), gpu.used, L"%.1f/%dGB", gpu.used, rnd(gpu.total)); else if (is("g_hot")) { if (isfinite(gpu.hot)) item(L"hot", tone(gpu.hot, 85, 95, 105), gpu.hot, L"%d\x00b0""C", rnd(gpu.hot)); }
        else if (is("c_use")) item(0, tone(v.cpu, 55, 80, 999), v.cpu, L"%d%%", rnd(v.cpu)); else if (is("c_temp")) item(0, tone(chip.temp, 70, 85, 90), chip.temp, L"%d\x00b0""C", rnd(chip.temp));
        else if (is("c_pow")) item(0, WHITE, chip.watt, L"%dW", rnd(chip.watt)); else if (is("c_clk")) item(0, WHITE, chip.clk, L"%dMHz", rnd(chip.clk));
        else if (is("r_use")) item(0, tone(ram, 75, 90, 999), ram, L"%d%%", rnd(ram)); else if (is("r_amt")) item(0, WHITE, 1, L"%.1f/%dGB", G(double(v.m.ullTotalPhys - v.m.ullAvailPhys)), rnd(G((double)v.m.ullTotalPhys)));
        else if (is("r_swap")) { double all = double(v.m.ullTotalPageFile) - double(v.m.ullTotalPhys), used = fmax(0, all - fmax(0, double(v.m.ullAvailPageFile) - double(v.m.ullAvailPhys))); if (all > 0) item(L"swap", tone(100 * used / all, 75, 90, 999), 1, L"%d%% %.1fGB", rnd(100 * used / all), G(used)); else item(0, WHITE, 1, L"Swap off"); }
        else if (is("n_down") || is("n_up")) { wchar_t b[24]; speed(is("n_down") ? v.down : v.up, L.bits, b); item(is("n_down") ? L"\x2193" : L"\x2191", WHITE, 1, L"%ls", b); }
        else if (is("fans")) { if (!fans.n) item(0, WHITE, NAN, L""); else { wchar_t b[44]; int k2 = 0; b[0] = 0; for (int i = 0; i < fans.n && k2 < 36; ++i) { int q = isfinite(fans.f[i].rpm) ? _snwprintf(b + k2, 43 - k2, L"%ls%ls %.0f", i ? L" \x00b7 " : L"", fans.f[i].name, fans.f[i].rpm) : _snwprintf(b + k2, 43 - k2, L"%ls%ls \x2014", i ? L" \x00b7 " : L"", fans.f[i].name); k2 = q < 0 ? 43 : k2 + q; } b[43] = 0; if (k2 < 39) wcscat(b, L" rpm"); item(0, WHITE, 1, L"%ls", b); } }
    }
    ARGB color(const char* n) { return *n == 'G' ? L.gpu : *n == 'C' ? L.cpu : *n == 'R' ? 0xffb0b0b0 : *n == 'N' ? 0xff5ac8fa : n[1] == 'A' ? 0xff3fd0c2 : WHITE; }
    void line(Plot& p, const Points& f, double at, double mark, bool soft, double lw, ARGB c) {      // the frame time of the last two seconds (FrameGraph.qml)
        p.sec = 2; p.late = .2; p.room = .2; p.at = at; p.inset = 1; p.lw = (float)lw; p.mark = (float)mark; p.soft = soft; p.tail = true; p.nl = 1; p.line[0] = {c, 0, f.n}; Points& q = S->pts[S->np - 1]; static float* o = 0; static int cap = 0; if (cap < f.n) { cap = f.n + 200; o = (float*)realloc(o, cap * sizeof *o); }
        for (int i = 0; i < f.n; ++i) { q.add(f.t[i], f.v[i]); o[i] = f.v[i]; } qsort(o, f.n, sizeof *o, [](const void* a, const void* b) { float x = *(float*)a, y = *(float*)b; return x < y ? -1 : x > y; });
        double want = fmax(fmax(4, mark * 1.4), f.n ? o[f.n / 2] * 2.2 : 0); static const float st[] = {10, 16.7f, 25, 33.3f, 50, 75, 100, 150, 250, 500, 1000}; p.top = 1000; for (float s : st) if (s >= want) { p.top = s; break; }
    }
    void bar(const Now& v, const Alerts& al, const Points& f, double at, Scene& s) {
        double t = secs(), z = L.bar.z; K = L.text / 11 * z; int px = rnd(rnd(L.text * 1.4) * z), m = rnd(12 * K), pad = rnd(13 * K); bool vert = L.vertical; S = &s; s.start(L.simple ? 1 : vert ? 3 : 2); s.whole = letters.whole = z == 1; s.calm = L.calm; s.help = fmax(0, 1 - L.alpha / .5); fb = letters.font(L.font, px, 700); fr = letters.font(L.font, px, 400);
        int GH = rnd(px * 1.35) + 2 * rnd(5 * K); ARGB edge = fade(WHITE, .13 * fmin(1, L.alpha / .4)); bool alarm = false, any = false; Shape* gl = &s.shape(GLASS, m, m, 0, GH, GH / 2.0, rnd(255 * L.alpha), edge); X = m + (vert ? 0 : pad); double wide = 0;
        if (L.simple) { double now[Watch::N] = {chip.temp, gpu.temp, gpu.hot, v.cpu, gpu.use, memUse(v), 100 * gpu.used / gpu.total}; watch.look(now, t, al); }
        struct G2 { double x0, x1; } glow[8]; int ng = 0; double row = rnd(27 * K), y = m; bool plot = L.graph && f.n > 1; int count = 0; for (int g = 0; g < L.n; ++g) count += L.g[g].n > 0; int at_ = 0;
        for (int g = 0; g < L.n; ++g) {
            Look::Group q = L.g[g]; char a = q.name[0]; bool off = false; for (int i = 0; L.simple && i < Watch::N; ++i) if (watch.lit[i] && Watch::part(i) == a) off = true; if (L.simple && a != 'F' && !off && !L.open) continue;
            if (off) {                          // its load and temperature side by side, and what is off itself
                Look::Group full = {}; strcpy(full.name, q.name); static const char* row_[] = {"g_use", "g_temp", "g_hot", "g_pow", "g_clk", "g_mem", "c_use", "c_temp", "r_use", "r_amt"};
                for (const char* k : row_) { if ((*k == 'g') != (a == 'G') || (*k == 'c') != (a == 'C')) continue; bool in = !strcmp(k + 1, "_use") || !strcmp(k + 1, "_temp"); for (int i = 0; i < q.n; ++i) in = in || !strcmp(q.it[i], k); for (int i = 0; i < Watch::N; ++i) in = in || (watch.lit[i] && !strcmp(Watch::key(i), k)); if (in) strcpy(full.it[full.n++], k); }
                q = full; alarm = true;
            }
            if (!q.n) continue; wchar_t nm[8]; for (int i = 0; i < 8; ++i) nm[i] = q.name[i]; first = true;
            if (vert) {
                bool one_ = at_ == 0, end = ++at_ == count && !plot; if (!one_) s.shape(BOX, m + 1, y, 0, 1, 0, fade(WHITE, .09 * fmin(1, L.alpha / .2)), 1); double by = y + (one_ ? rnd(6 * K) : 1); s.shape(BOX, m + 1, by, 2, row - (by - y) - (end ? rnd(6 * K) : 0), 0, fade(color(q.name), .9));
                base = s.middle(fb, y + row / 2 + (one_ ? rnd(K) : 0)); X = m + rnd(10 * K); put(nm, color(q.name), true); X = m + rnd(18 * K) + rnd(34 * K); double x0 = X; for (int i = 0; i < q.n; ++i) one(q.it[i], v); wide = fmax(wide, X - x0 + rnd(10 * K) + rnd(34 * K) + rnd(8 * K) + rnd(12 * K)); y += row; continue;
            }
            base = s.middle(fb, m + GH / 2.0); if (any) { s.shape(BOX, X + rnd(8 * K), m + rnd((GH - px) / 2.0), 1, px, 0, fade(WHITE, .2)); X += rnd(17 * K); } any = true; double left = X;
            put(nm, a == 'F' && q.name[1] == 'P' ? fade(WHITE, .78) : color(q.name), true); X += rnd(6 * K); double x0 = X; for (int i = 0; i < q.n; ++i) one(q.it[i], v); double w = X - x0;
            if (w >= held[g] || held[g] - w > px * 1.3) { held[g] = w; shorter[g] = 0; } else if (!shorter[g]) shorter[g] = t; else if (t - shorter[g] > 10) { held[g] = w; shorter[g] = 0; }      // as wide as its widest text of the last seconds: no step sideways with every digit
            X = x0 + held[g]; if (off && L.open) glow[ng++] = {left, X}; if (a == 'F' && L.simple && !L.open) s.rest = (int)ceil(X + pad + m);
        }
        if (vert) {
            if (plot) { wide = fmax(wide, rnd(120 * K)); Plot& p = s.plot(m + rnd(10 * K), y + rnd(4 * K), wide - 20 * K, rnd(20 * K)); line(p, f, at, 0, false, 1.3 * K, WHITE); y += rnd(30 * K); }
            gl->w = (float)ceil(wide); gl->h = float(y - m); gl->r = (float)rnd(12 * K); for (int i = 0; i < s.ns; ++i) if (s.s[i].kind == BOX && s.s[i].w == 0) s.s[i].w = gl->w - 2; s.W = (int)ceil(gl->w) + 2 * m; s.H = (int)ceil(y) + m; s.rest = s.W; return;
        }
        if (plot) { s.shape(BOX, X + rnd(8 * K), m + rnd((GH - px) / 2.0), 1, px, 0, fade(WHITE, .2)); X += rnd(17 * K); double h = rnd(18 * K); Plot& p = s.plot(X, m + rnd((GH - h) / 2), rnd(78 * K), h); line(p, f, at, 0, false, 1.3 * K, WHITE); X += rnd(78 * K); }
        gl->w = float(X + pad - m); s.W = (int)ceil(X + pad) + m; s.H = GH + 2 * m; if (!s.rest) s.rest = s.W;
        if (alarm) { gl->b = fade(WARM, .65); Shape a = s.shape(ALARM, m, m, gl->w, GH, GH / 2.0, fade(WARM, .085), 0, K); memmove(s.s + 1, s.s, (s.ns - 1) * sizeof(Shape)); s.s[0] = a; }
        for (int i = 0; i < ng; ++i) { double h = GH - 2 * rnd(5 * K) + 2 * K; s.shape(PILL, glow[i].x0 - 6 * K, m + (GH - h) / 2, glow[i].x1 - glow[i].x0 + 12 * K, h, fmin(h / 2, 9 * K), fade(WARM, .16), fade(WARM, .42)); }
        if (L.simple) s.glassW = (float)s.W;
    }

    // ================ the Dashboard
    void card(const Now& v, const Points& f, double at, Scene& s) {
        double k = L.cardK * L.bar.z; auto P = [&](double x) { return rnd(x * k); }; S = &s; s.start(4 + v.game); s.whole = letters.whole = L.bar.z == 1; s.calm = L.calm; s.glide = v.game; s.help = fmax(0, 1 - L.cardA / .5); int m = P(12), w = P(228), h = P(v.game ? 150 : 104); s.W = s.rest = w + 2 * m; s.H = h + 2 * m;
        double edge = fmin(1, L.cardA / .4); s.shape(SHADOW, m, m, w, h, P(20), fade(0, .05 * edge), 0, k); s.shape(GLASS, m, m, w, h, P(20), rnd(255 * L.cardA), fade(WHITE, .13 * edge));
        const wchar_t* fam = L"Segoe UI Variable Small"; int f26 = letters.font(fam, P(26), 600), f11b = letters.font(fam, P(11), 700), f11 = letters.font(fam, P(11), 400), f10b = letters.font(fam, P(10), 700), f10 = letters.font(fam, P(10), 400), f10s = letters.font(fam, P(10), 600), f13s = letters.font(fam, P(13), 600), f13 = letters.font(fam, P(13), 400);
        struct Part { const wchar_t* n; ARGB c, tu, tt; double use, temp; int r; } part[] = {{L"GPU", L.gpu, tone(gpu.use, 60, 85, 999), tone(gpu.temp, 65, 75, 80), gpu.use, gpu.temp, 36}, {L"CPU", L.cpu, tone(v.cpu, 55, 80, 999), tone(chip.temp, 70, 85, 90), v.cpu, chip.temp, 27}, {L"RAM", 0xffb0b0b0, tone(memUse(v), 75, 90, 999), WHITE, memUse(v), NAN, 18}};
        double cx = m + P(12) + P(80) / 2.0, cy = cx; wchar_t b[24]; for (int i = 0; i < 3; ++i) { s.shape(TRACK, cx, cy, 6 * k, 0, part[i].r * k, fade(WHITE, .12)); float aim = isfinite(part[i].use) ? (float)fmax(0, fmin(1, part[i].use / 100)) : 0; s.r[s.nr++] = {(float)cx, (float)cy, float(part[i].r * k), float(6 * k), aim, part[i].tu == WHITE ? part[i].c : part[i].tu}; }
        double sx = m + P(106), sw = w - P(106) - P(12), sy = m + P(11); Face& big = letters.face[f26];
        if (v.game) { swprintf(b, 24, isfinite(v.fps) ? L"%.0f" : L"\x2014", v.fps); double bl = sy - P(3) + big.asc, tw = s.text(f26, b, sx, bl, WHITE); s.text(f11b, L"FPS", sx + tw + P(5), bl, fade(WHITE, .65)); }
        else if (v.reads) s.text(f11, L"No game is open", sx, s.middle(f11, sy + P(26) / 2.0), fade(WHITE, .72)); else s.text(f11, L"FPS cannot be read", sx, s.middle(f11, sy + P(26) / 2.0), fade(WHITE, .72));
        for (int i = 0; i < 3; ++i) {
            double y = sy + P(33) + i * (P(15) + P(2)), c = y + P(15) / 2.0, d = P(7); s.shape(PILL, sx, y + rnd((P(15) - d) / 2), d, d, d / 2, part[i].c); s.text(f10b, part[i].n, sx + P(13), s.middle(f10b, c), fade(WHITE, .72)); auto right = [&](int fo, double edge_, ARGB col) { s.text(fo, b, edge_ - letters.width(fo, b), s.middle(fo, c), col); };
            swprintf(b, 24, isfinite(part[i].use) ? L"%.0f%%" : L"\x2014", part[i].use); right(f13s, sx + sw - P(38), part[i].tu); if (i < 2) { swprintf(b, 24, isfinite(part[i].temp) ? L"%.0f\x00b0""C" : L"\x2014", part[i].temp); right(f13, sx + sw, part[i].tt); }
        }
        if (!v.game) return; double gx = m + P(13), gy = m + P(98), gw = w - 2 * P(13); s.text(f10, L"Frame time", gx, s.middle(f10, gy + P(13) / 2.0), fade(WHITE, .65)); swprintf(b, 24, isfinite(v.ms) ? L"%.1f ms" : L"\x2014", v.ms); s.text(f10s, b, gx + gw - letters.width(f10s, b), s.middle(f10s, gy + P(13) / 2.0), WHITE);
        if (f.n > 1) { Plot& p = s.plot(gx, gy + P(16), gw, P(26)); line(p, f, at, 16.7, true, 1.3 * k, fade(WHITE, .75)); }
    }

    // ================ the graphs
    static float nice(double top, double floor_) { double m = fmax(floor_, top * 1.08), p = pow(10, floor(log10(m))); static const double q[] = {1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10}; for (double f : q) if (m <= f * p + 1e-9) return float(f * p); return float(10 * p); }
    static int series(const char* k) { static const char* n[] = {"fps", "ft", "g_temp", "c_temp", "g_use", "c_use", "r_use", "g_pow", "c_pow", "fans"}; for (int i = 0; i < 10; ++i) if (!strcmp(n[i], k)) return i; return 0; }
    void hud(const Now& v, double at, bool laptop, bool busy, Scene& s) {
        double k = L.hudK * L.hud.z; auto P = [&](double x) { return rnd(x * k); }; S = &s; s.start(6); s.whole = letters.whole = L.hud.z == 1; s.calm = L.calm || !L.hudSmooth; s.help = fmax(0, 1 - L.hudA / .5); int m = P(12), w = P(290), row = P(25), pad = P(6), gap = P(5); double edge = fmin(1, L.hudA / .4), y = m;
        static const ARGB col[7][6] = {{0x35d6ff, 0xff4fd8, 0x39ff88, 0xffe14d, 0x9b7bff, 0xff8a3d}, {0x7dff3a, 0xd4ff3a, 0x3affb0, 0x3ad7ff, 0xfffb3a, 0xa3ff8a}, {0xff3a4f, 0xff8a3d, 0xffd23a, 0xff5ca8, 0xff6f6f, 0xffb38a}, {0xb06bff, 0xff6bd5, 0x6b8cff, 0x6bf0ff, 0xe0a3ff, 0x8a6bff}, {0x8fd8ff, 0xc8ecff, 0x7fffe0, 0xa8b8ff, 0xe6f6ff, 0x6fc0ff}, {0xffc83a, 0xff9a3a, 0xfff07a, 0xffdf9a, 0xffb35c, 0xe8d27a}, {0xffffff, 0xd0d0d8, 0xa8a8b4, 0xffffff, 0xd0d0d8, 0xa8a8b4}};
        static const wchar_t* title[] = {L"FPS", L"Frame time", L"GPU temp", L"CPU temp", L"GPU usage", L"CPU usage", L"RAM usage", L"GPU power", L"CPU power", L"Fans"}; static const wchar_t* unit[] = {L"", L"ms", L"\x00b0""C", L"\x00b0""C", L"%", L"%", L"%", L"W", L"W", L"rpm"};
        int ft = letters.font(L"Segoe UI Variable Text", P(12), 700), fnum = letters.font(L"Bahnschrift", P(19), 700), fu = letters.font(L"Bahnschrift", P(12), 400); double sec = L.hudSecs ? L.hudSecs : 6, period = L.hudSecs ? 1 : v.game ? .125 : .25;
        double now[SERIES] = {v.fps, v.ms, gpu.temp, chip.temp, gpu.use, v.cpu, memUse(v), gpu.watt, chip.watt}; for (int i = 0; i < 8; ++i) now[FAN1 + i] = i < fans.n ? fans.f[i].rpm : NAN; bool turn = at - calmAt >= .95; if (turn) calmAt = at;      // the numbers once a second, all together; FPS and frame time are the bar's
        for (int i = 0; i < SERIES; ++i) if (turn || i < 2 || !*calm[i] || !isfinite(now[i])) swprintf(calm[i], 16, !isfinite(now[i]) ? L"\x2014" : i == FT ? L"%.1f" : L"%.0f", now[i]);
        char part[6] = {}; int np = 0; auto kind = [](const char* q) { return !strcmp(q, "fps") || !strcmp(q, "ft") ? 'f' : !strcmp(q, "fans") ? 'x' : *q; }; for (int i = 0; i < L.nh; ++i) if (!strchr(part, kind(L.hi[i]))) part[np++] = kind(L.hi[i]);
        for (int q = 0; q < np; ++q) {
            int rows = 0; for (int i = 0; i < L.nh; ++i) rows += kind(L.hi[i]) == part[q]; if (part[q] == 'x') rows = 2; double h = rows * row + 2 * pad, r = fmin(h / 2, P(18)); s.shape(SHADOW, m, y, w, h, r, fade(0, .05 * edge), 0, k); s.shape(GLASS, m, y, w, h, r, rnd(255 * L.hudA), fade(WHITE, .13 * edge)); double ry = y + pad;
            for (int i = 0; i < L.nh; ++i) if (kind(L.hi[i]) == part[q]) {
                int id = series(L.hi[i]); bool each = id == FAN1 && fans.n > 1 && fans.n < 4; int lines = each ? fans.n : 1; double tall = id == FAN1 ? 2.0 * row / lines : row;
                for (int j = 0; j < lines; ++j) {
                    int e = id + j; ARGB c = 0xff000000 | col[L.theme][(i + j) % 6]; double cy = ry + tall / 2.0; wchar_t fanTitle[32]; if (each) _snwprintf(fanTitle, 31, L"Fan %ls", fans.f[j].name), fanTitle[31] = 0; s.text(ft, each ? fanTitle : title[id], m + P(14), s.middle(ft, cy), fade(WHITE, .62));
                    const wchar_t* num = calm[e]; if (id == FAN1 && !each) for (int z = 1; z < fans.n; ++z) if (isfinite(fans.f[z].rpm) && !(fans.f[z].rpm <= (isfinite(fans.f[e - FAN1].rpm) ? fans.f[e - FAN1].rpm : -1))) num = calm[e = FAN1 + z];      // many fans: one chart with all of them, the fastest one's speed
                    bool none = *num == 0x2014; wchar_t un[8]; swprintf(un, 8, none || !*unit[id] ? L"" : id >= 2 && id <= 6 ? L"%ls" : L" %ls", unit[id]); double ue = m + w - P(14), uw = letters.width(fu, un), nb = s.middle(fnum, cy); s.text(fu, un, ue - uw, nb, c); s.text(fnum, num, ue - uw - letters.width(fnum, num), nb, none ? fade(WHITE, .5) : WHITE);
                    double ph = fmin(P(20), tall - P(4)); Plot& p = s.plot(m + P(102), cy - ph / 2, P(94), ph); Points& pt = s.pts[s.np - 1]; bool slow = e == C_TEMP || e == C_POW || e >= FAN1; p.sec = sec; p.at = at; p.room = period * 2.5; p.late = L.hudSecs ? 2.5 : period * 1.5 + .06 + (slow ? busy && 0 ? 2.4 : 1.1 : 0); p.inset = 1.5; p.lw = float(1.6 * k); p.soft = true; p.nl = 1; int many = id == FAN1 && !each ? fans.n < 4 ? fans.n : 4 : 1;
                    double top = 0, from = at - sec - p.late - 1.5, joint = L.hudSecs ? 3.5 : 2.5; p.nl = 0;
                    for (int m2 = 0; m2 < (many ? many : 1); ++m2) { History& H = hist[many > 1 ? FAN1 + m2 : e]; int f0 = pt.n; double before = -1; for (int z = H.first(); z < H.n; ++z) { const History::P& a = H.at(z); if (a.t < from) continue; if (before > 0 && a.t - before > joint) pt.add(a.t, NAN); pt.add(a.t, a.v); before = a.t; if (a.t > at - sec && a.v > top) top = a.v; } p.line[p.nl++] = {many > 1 ? 0xff000000 | col[L.theme][(i + m2) % 6] : c, f0, pt.n - f0}; }
                    p.top = id == FAN1 ? (float)fmax(laptop ? 6000 : 3000, ceil(top / 1000) * 1000) : id >= G_TEMP && id <= R_USE ? 100 : nice(top, id == FPS ? 60 : id == FT ? 20 : id == G_POW ? 40 : 30); ry += tall;
                }
            }
            y += h + gap;
        }
        s.W = s.rest = w + 2 * m; s.H = int(y - gap) + m;
    }
};
