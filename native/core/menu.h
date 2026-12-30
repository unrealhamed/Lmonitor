// The menu of the icon beside the clock, drawn in the app's own look (1.45.0; Windows' plain menu was grey and did not fit): the colours of
// Theme.UI_SURFACES and the person's accent, light or dark, Persian from the right. It exists only while it is open: one picture, drawn again
// when the pointer moves to another row. Keys: arrows, Enter / Space, Home / End, Esc.
#pragma once
#include "draw.h"
#include "looks.h"
#include "logo.h"

struct Menu {
    struct Item { int id; const wchar_t* text; const char* icon; bool line, sw, on; };      // line: a thin line above it; sw: a switch, `on` its state
    enum { ROW = 36, PAD = 6, GAP = 9, WIDE = 252, HEAD = 46 };
    HWND h = 0; const Item* it = 0; int n = 0, sel = -1, chosen = 0; bool fa = false, dark = true, keys = false, over = false; ARGB accent = 0; double k = 1; const wchar_t *sub = L"", *keepAt = 0;
    static ARGB accent_of(const char* a, bool dark) {
        static const struct { const char* k; ARGB d, l; } all[] = {{"blue", 0xff5B8DEF, 0xff2C5FDB}, {"violet", 0xffA594F0, 0xff7B68CF}, {"pink", 0xffF0879C, 0xffD65A75}, {"orange", 0xffE8946B, 0xffC7663F}, {"mint", 0xff4FD1B0, 0xff17A084}, {"slate", 0xff5FAFC0, 0xff256F82}};
        for (auto& x : all) if (!strcmp(x.k, a)) return dark ? x.d : x.l; return dark ? all[0].d : all[0].l;
    }
    int top(int i) const { int y = HEAD + PAD; for (int q = 0; q <= i && q < n; ++q) { if (it[q].line) y += GAP; if (q < i) y += ROW; } return y; }
    int tall() const { return top(n - 1) + ROW + PAD; }
    int hit(double y) const { for (int i = 0; i < n; ++i) if (y >= top(i) && y < top(i) + ROW) return i; return -1; }
    static void rounded(GraphicsPath& p, REAL x, REAL y, REAL w, REAL hh, REAL r) { p.AddArc(x, y, 2 * r, 2 * r, 180, 90); p.AddArc(x + w - 2 * r, y, 2 * r, 2 * r, 270, 90); p.AddArc(x + w - 2 * r, y + hh - 2 * r, 2 * r, 2 * r, 0, 90); p.AddArc(x, y + hh - 2 * r, 2 * r, 2 * r, 90, 90); p.CloseFigure(); }
    static void box(Graphics& g, REAL x, REAL y, REAL w, REAL hh, REAL r, ARGB fill, ARGB edge) { GraphicsPath p; rounded(p, x, y, w, hh, r); if (fill) { SolidBrush b((Color)fill); g.FillPath(&b, &p); } if (edge) { Pen e((Color)edge, 1); g.DrawPath(&e, &p); } }
    // the line icons of Lmonitor/icons.js on their 24 x 24 field, as pairs of points; -1 lifts the pen
    static void glyph(Graphics& g, const char* name, float x, float y, float z, ARGB c) {
        static const float open[] = {4, 11, 12, 4, 20, 11, -1, 6, 9.5f, 6, 20, 18, 20, 18, 9.5f, -1, 10, 20, 10, 14, 14, 14, 14, 20, -2}, show[] = {3, 5, 21, 5, 21, 19, 3, 19, 3, 5, -1, 6, 8.5f, 12.5f, 8.5f, -2}, why[] = {3, 12, 7, 12, 9.5f, 6, 14, 18, 16.5f, 12, 21, 12, -2}, bye[] = {10, 4, 5, 4, 5, 20, 10, 20, -1, 10, 12, 20, 12, -1, 16.5f, 8.5f, 20, 12, 16.5f, 15.5f, -2};
        const float* p = !strcmp(name, "open") ? open : !strcmp(name, "show") ? show : !strcmp(name, "why") ? why : bye; Pen e((Color)c, z / 24 * 1.7f); e.SetLineCap(LineCapRound, LineCapRound, DashCapRound); e.SetLineJoin(LineJoinRound);
        GraphicsPath q; bool on = false; float a = 0, b = 0; while (*p != -2) { if (*p == -1) { ++p; on = false; q.StartFigure(); continue; } float u = x + p[0] * z / 24, v = y + p[1] * z / 24; if (on) q.AddLine(a, b, u, v); a = u; b = v; on = true; p += 2; } g.DrawPath(&e, &q);
    }
    void words(HDC dc, const wchar_t* s, double x, double y, double w, double hh, double pt, int weight, ARGB c) {      // through GDI: Persian letters joined and ordered by Windows itself; drawn as cover, then coloured
        HFONT f = CreateFontW(-int(pt * k + .5), 0, 0, 0, weight, 0, 0, 0, DEFAULT_CHARSET, 0, 0, ANTIALIASED_QUALITY, 0, L"Segoe UI"); HGDIOBJ was = SelectObject(dc, f); SetBkMode(dc, TRANSPARENT); SetTextColor(dc, RGB(c >> 16 & 255, c >> 8 & 255, c & 255));
        RECT r = {LONG(x * k), LONG(y * k), LONG((x + w) * k), LONG((y + hh) * k)}; DrawTextW(dc, s, -1, &r, DT_SINGLELINE | DT_VCENTER | DT_NOPREFIX | DT_END_ELLIPSIS | (fa ? DT_RIGHT | DT_RTLREADING : DT_LEFT)); SelectObject(dc, was); DeleteObject(f);
    }
    void draw() {
        int W = int(WIDE * k), H = int(tall() * k); HDC s = GetDC(0), dc = CreateCompatibleDC(s); BITMAPINFO bi = {}; bi.bmiHeader = {sizeof(BITMAPINFOHEADER), W, -H, 1, 32, BI_RGB, 0, 0, 0, 0, 0}; DWORD* px = 0; HBITMAP bm = CreateDIBSection(dc, &bi, DIB_RGB_COLORS, (void**)&px, 0, 0); HGDIOBJ was = SelectObject(dc, bm);
        ARGB back = dark ? 0xff1E2025 : 0xffF8F9FB, edge = dark ? 0xff35383F : 0xffCDD3DC, text = dark ? 0xffF2F2F5 : 0xff1D1D1F, sub_ = dark ? 0xffA7A7AE : 0xff5F5F66, line = dark ? 0xff2D3036 : 0xffE0E4EA, hot = dark ? 0xff2B2E35 : 0xffE9EDF3; float q = float(k);
        { Graphics g(dc); g.SetSmoothingMode(SmoothingModeAntiAlias); g.SetPixelOffsetMode(PixelOffsetModeHalf); g.Clear(Color(0, 0, 0, 0)); box(g, .5f, .5f, W - 1.f, H - 1.f, 12 * q, back, edge);
        auto side = [&](double x, double w) { return float((fa ? WIDE - x - w : x) * k); };
        { PointF a(side(13, 24), 11 * q), z(a.X + 24 * q, 35 * q); LinearGradientBrush b(a, z, Color(Logo::from), Color(Logo::to)); b.SetWrapMode(WrapModeTileFlipXY); GraphicsPath p; rounded(p, a.X, a.Y, 24 * q, 24 * q, 24 * Logo::corner * q); g.FillPath(&b, &p);      // the logo; small, its mark is a little larger and ends on whole pixels, as in the sidebar
          float u = q < 1.9f ? 8 * q / (Logo::R + Logo::W / 2) : q * Logo::size, x = a.X + 12 * q, y = a.Y + 12 * q, R = Logo::R * u, r = Logo::r * u, d = Logo::dot * u; Pen e(Color(Logo::ink), Logo::W * u), f(Color(Logo::ink & 0xffffff | Logo::inner << 24), Logo::w * u); e.SetLineJoin(LineJoinRound); f.SetLineCap(LineCapRound, LineCapRound, DashCapRound);
          GraphicsPath o; o.AddArc(x - R, y - R, 2 * R, 2 * R, 180, 270); o.AddLine(x, y + R, x - R, y + R); o.CloseFigure(); g.DrawPath(&e, &o); g.DrawArc(&f, x - r, y - r, 2 * r, 2 * r, 270, 270); SolidBrush k2((Color)Logo::ink); g.FillEllipse(&k2, x - d, y - d, 2 * d, 2 * d); }
        SolidBrush lb((Color)line); float thin = float(fmax(1, floor(k))); g.FillRectangle(&lb, 1.f, HEAD * q, W - 2.f, thin); for (int i = 0; i < n; ++i) if (it[i].line) g.FillRectangle(&lb, 14 * q, (top(i) - GAP / 2.f) * q, W - 28 * q, thin);
        for (int i = 0; i < n; ++i) {
            float y = top(i) * q; if (i == sel) box(g, PAD * q, y, W - 2 * PAD * q, ROW * q, 8 * q, hot, keys ? accent : 0); glyph(g, it[i].icon, side(18, 17), y + (ROW - 17) / 2.f * q, 17 * q, i == sel ? accent : sub_);
            if (it[i].sw) { float x = side(WIDE - 16 - 32, 32), t = y + (ROW - 18) / 2.f * q; box(g, x, t, 32 * q, 18 * q, 9 * q, it[i].on ? accent : dark ? 0xff4A4D55 : 0xffC3C9D2, 0); bool right = it[i].on != fa; box(g, x + (right ? 16 : 2) * q, t + 2 * q, 14 * q, 14 * q, 7 * q, 0xffffffff, 0); }
        } }
        GdiFlush(); words(dc, L"Lmonitor", fa ? 16 : 44, 0, WIDE - 60, *sub ? 28 : HEAD, 13.5, 600, text); if (*sub) words(dc, sub, fa ? 16 : 44, 21, WIDE - 60, 20, 11, 400, sub_);
        for (int i = 0; i < n; ++i) words(dc, it[i].text, fa ? (it[i].sw ? 58 : 16) : 46, top(i), WIDE - 46 - (it[i].sw ? 58 : 16), ROW, 13, i == 0 ? 600 : 400, text); GdiFlush();
        for (int i = 0; i < W * H; ++i) if (!(px[i] >> 24) && px[i]) px[i] |= 0xff000000;                       // GDI wrote its letters without cover: they lie on the solid box only
        { int R = int(14 * k); for (int y = 0; y < H; ++y) for (int x = 0; x < W; ++x) if (x >= R && x < W - R) px[y * W + x] |= 0xff000000; else if (y >= R && y < H - R) px[y * W + x] |= 0xff000000; }
        if (keepAt) { if (FILE* f = _wfopen(keepAt, L"wb")) { int d[2] = {W, H}; fwrite(d, 4, 2, f); fwrite(px, 4, W * H, f); fclose(f); } }      // /menu FILE: a picture for the tests, no window
        else { RECT at; GetWindowRect(h, &at); POINT p = {at.left, at.top}, o = {0, 0}; SIZE z = {W, H}; BLENDFUNCTION bf = {AC_SRC_OVER, 0, 255, AC_SRC_ALPHA}; UpdateLayeredWindow(h, s, &p, &z, dc, &o, 0, &bf, ULW_ALPHA); }
        SelectObject(dc, was); DeleteObject(bm); DeleteDC(dc); ReleaseDC(0, s);
    }
    void to(int i, bool by) { if (i == sel && by == keys) return; sel = i; keys = by; draw(); if (by && i >= 0) NotifyWinEvent(EVENT_OBJECT_FOCUS, h, OBJID_CLIENT, i + 1); }
    void done(int id) { if (over) return; chosen = id; over = true; ReleaseCapture(); }
    static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
        Menu* me = (Menu*)GetWindowLongPtrW(h, GWLP_USERDATA); if (!me) return DefWindowProcW(h, m, w, l); double x = short(LOWORD(l)) / me->k, y = short(HIWORD(l)) / me->k; bool in = x >= 0 && x < WIDE && y >= 0 && y < me->tall();
        if (m == WM_MOUSEMOVE) { static LPARAM was = -1; if (l != was) { was = l; int i = in ? me->hit(y) : -1; if (i >= 0 || !me->keys) me->to(i, false); } return 0; }
        if (m == WM_LBUTTONDOWN || m == WM_RBUTTONDOWN) { if (!in) me->done(0); return 0; }
        if (m == WM_LBUTTONUP || m == WM_RBUTTONUP) { int i = in ? me->hit(y) : -1; if (i >= 0) me->done(me->it[i].id); return 0; }
        if (m == WM_KEYDOWN) { int i = me->sel, n = me->n; if (w == VK_ESCAPE) me->done(0); if (w == VK_DOWN || w == VK_TAB) me->to((i + 1) % n, true); if (w == VK_UP) me->to(i <= 0 ? n - 1 : i - 1, true); if (w == VK_HOME) me->to(0, true); if (w == VK_END) me->to(n - 1, true); if ((w == VK_RETURN || w == VK_SPACE) && i >= 0) me->done(me->it[i].id); return 0; }
        if ((m == WM_ACTIVATE && LOWORD(w) == WA_INACTIVE) || m == WM_CAPTURECHANGED || m == WM_CLOSE) { me->done(0); return 0; }
        if (m == WM_SETCURSOR) { SetCursor(LoadCursorW(0, IDC_ARROW)); return TRUE; }
        return DefWindowProcW(h, m, w, l);
    }
    // shown at p until something is chosen -> its id, 0 = nothing. The overlay goes on: it is drawn on the worker's thread and this loop passes every message on
    int run(HINSTANCE inst, HWND owner, POINT p, bool wait = true) {
        static bool made = false; if (!made) { WNDCLASSW c = {}; c.lpfnWndProc = proc; c.hInstance = inst; c.lpszClassName = L"LmonitorMenu"; RegisterClassW(&c); made = true; }
        HMONITOR m = MonitorFromPoint(p, MONITOR_DEFAULTTONEAREST); MONITORINFO mi = {sizeof mi}; GetMonitorInfoW(m, &mi); k = Screens::scale(m); int W = int(WIDE * k), H = int(tall() * k); RECT& a = mi.rcWork; int x = fa ? p.x - W : p.x, y = p.y - H; if (x < a.left + 4) x = a.left + 4; if (x + W > a.right - 4) x = a.right - 4 - W; if (y < a.top + 4) y = p.y; if (y + H > a.bottom - 4) y = a.bottom - 4 - H;
        h = CreateWindowExW(WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW, L"LmonitorMenu", L"Lmonitor", WS_POPUP, x, y, W, H, owner, 0, inst, 0); SetWindowLongPtrW(h, GWLP_USERDATA, (LONG_PTR)this); draw(); ShowWindow(h, SW_SHOW); if (!wait) return 0; SetForegroundWindow(h); SetFocus(h); SetCapture(h);
        MSG g; while (!over && GetMessageW(&g, 0, 0, 0) > 0) { TranslateMessage(&g); DispatchMessageW(&g); } if (g.message == WM_QUIT) PostQuitMessage(int(g.wParam)); SetWindowLongPtrW(h, GWLP_USERDATA, 0); DestroyWindow(h); h = 0; return chosen;
    }
};
