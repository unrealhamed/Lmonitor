// Drawing of an overlay window: a list of shapes (drawn once), texts (only the changed ones again), lines that slide and rings that glide.
// Shapes and lines come from GDI+, letters from DirectWrite (the same as in the app's window: any weight, any size, cached as small masks).
#pragma once
#include <windows.h>
#include <objidl.h>
#include <gdiplus.h>
#include <dwrite_2.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sensors.h"
using namespace Gdiplus;

static const ARGB WHITE = 0xffffffff, YELLOW = 0xffffd400, RED = 0xffff3b30, DARKRED = 0xffe0163c, WARM = 0xffffb14a;
static inline int rnd(double v) { return (int)floor(v + 0.5); }
static inline ARGB fade(ARGB c, double a) { return (c & 0xffffff) | (ARGB)rnd(255 * a) << 24; }

// ---- letters
struct Face { IDWriteFontFace* f = 0; double px = 0, asc = 0, desc = 0, em = 1; wchar_t fam[64] = L""; int weight = 0; UINT16 digit[10] = {}; };
struct Letters {
    struct Glyph { unsigned key; short x, y, w, h; unsigned char* a; };
    IDWriteFactory2* fac = 0; IDWriteFontCollection* all = 0; Face face[64]; int nf = 0; volatile int turn = 0; CRITICAL_SECTION cs;      // turn: +1 when all fonts were let go (their numbers mean others now)
    struct Hold { CRITICAL_SECTION& c; Hold(CRITICAL_SECTION& x) : c(x) { EnterCriticalSection(&c); } ~Hold() { LeaveCriticalSection(&c); } };
    Glyph* tab = 0; int cap = 0, used = 0; bool whole = false;      // (the worker's) whole: letters stand on whole pixels, as Qt does it on a display without scaling
    bool open() {
        InitializeCriticalSection(&cs);
        auto make = (HRESULT(WINAPI*)(DWRITE_FACTORY_TYPE, REFIID, IUnknown**))GetProcAddress(LoadLibraryExW(L"dwrite.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "DWriteCreateFactory");
        return make && !make(DWRITE_FACTORY_TYPE_SHARED, __uuidof(IDWriteFactory2), (IUnknown**)&fac) && !fac->GetSystemFontCollection(&all, FALSE);
    }
    int font(const wchar_t* fam, double px, int weight) {       // -> its number
        Hold hold(cs);
        for (int i = 0; i < nf; ++i) if (face[i].px == px && face[i].weight == weight && !wcscmp(face[i].fam, fam)) return i;
        if (nf == 64) clear(); Face& t = face[nf]; UINT32 at; BOOL there = FALSE; IDWriteFontFamily* ff = 0; IDWriteFont* fo = 0; t.f = 0;
        const wchar_t* tries[] = {fam, L"Segoe UI", L"Consolas"};
        for (int k = 0; k < 3 && !t.f; ++k) if (!all->FindFamilyName(tries[k], &at, &there) && there && !all->GetFontFamily(at, &ff)) {
            if (!ff->GetFirstMatchingFont((DWRITE_FONT_WEIGHT)weight, DWRITE_FONT_STRETCH_NORMAL, DWRITE_FONT_STYLE_NORMAL, &fo)) { fo->CreateFontFace(&t.f); fo->Release(); } ff->Release();
        }
        if (!t.f) return 0; DWRITE_FONT_METRICS m; t.f->GetMetrics(&m); t.em = m.designUnitsPerEm; t.px = px; t.weight = weight; wcsncpy(t.fam, fam, 63); digits(t); t.asc = m.ascent * px / t.em; t.desc = m.descent * px / t.em; return nf++;
    }
    struct Source : IDWriteTextAnalysisSource, IDWriteTextAnalysisSink {      // DirectWrite asks for the text and tells its script
        DWRITE_SCRIPT_ANALYSIS script = {};
        HRESULT STDMETHODCALLTYPE QueryInterface(REFIID, void** p) override { *p = 0; return E_NOINTERFACE; } ULONG STDMETHODCALLTYPE AddRef() override { return 1; } ULONG STDMETHODCALLTYPE Release() override { return 1; }
        HRESULT STDMETHODCALLTYPE GetTextAtPosition(UINT32 at, const WCHAR** t, UINT32* n) override { *t = at < 10 ? L"0123456789" + at : 0; *n = at < 10 ? 10 - at : 0; return S_OK; } HRESULT STDMETHODCALLTYPE GetTextBeforePosition(UINT32, const WCHAR** t, UINT32* n) override { *t = 0; *n = 0; return S_OK; }
        DWRITE_READING_DIRECTION STDMETHODCALLTYPE GetParagraphReadingDirection() override { return DWRITE_READING_DIRECTION_LEFT_TO_RIGHT; } HRESULT STDMETHODCALLTYPE GetLocaleName(UINT32, UINT32* n, const WCHAR** l) override { *n = 10; *l = L"en-us"; return S_OK; } HRESULT STDMETHODCALLTYPE GetNumberSubstitution(UINT32, UINT32* n, IDWriteNumberSubstitution** s) override { *n = 10; *s = 0; return S_OK; }
        HRESULT STDMETHODCALLTYPE SetScriptAnalysis(UINT32, UINT32, const DWRITE_SCRIPT_ANALYSIS* a) override { script = *a; return S_OK; } HRESULT STDMETHODCALLTYPE SetLineBreakpoints(UINT32, UINT32, const DWRITE_LINE_BREAKPOINT*) override { return S_OK; } HRESULT STDMETHODCALLTYPE SetBidiLevel(UINT32, UINT32, UINT8, UINT8) override { return S_OK; } HRESULT STDMETHODCALLTYPE SetNumberSubstitution(UINT32, UINT32, IDWriteNumberSubstitution*) override { return S_OK; }
    };
    void digits(Face& t) {
        static const WCHAR z[] = L"0123456789"; UINT32 cp[10]; for (int i = 0; i < 10; ++i) cp[i] = z[i]; t.f->GetGlyphIndices(cp, 10, t.digit); IDWriteTextAnalyzer* an = 0; if (fac->CreateTextAnalyzer(&an)) return;
        static Source src; an->AnalyzeScript(&src, 0, 10, &src); DWRITE_FONT_FEATURE one = {DWRITE_FONT_FEATURE_TAG_TABULAR_FIGURES, 1}; DWRITE_TYPOGRAPHIC_FEATURES set = {&one, 1}; const DWRITE_TYPOGRAPHIC_FEATURES* sets = &set; UINT32 len = 10, got = 0; UINT16 map[10], id[40]; DWRITE_SHAPING_TEXT_PROPERTIES tp[10]; DWRITE_SHAPING_GLYPH_PROPERTIES gp[40];
        if (!an->GetGlyphs(z, 10, t.f, FALSE, FALSE, &src.script, L"en-us", 0, &sets, &len, 1, 40, map, tp, id, gp, &got) && got == 10) for (int i = 0; i < 10; ++i) t.digit[i] = id[map[i]]; an->Release();
    }
    void clear() { for (int i = 0; i < cap; ++i) if (tab[i].key) free(tab[i].a); free(tab); tab = 0; cap = used = 0; turn = turn + 1; for (int i = 0; i < nf; ++i) if (face[i].f) face[i].f->Release(); nf = 0; }
    double run(int f, const wchar_t* s, UINT16* id, float* adv, bool whole) {      // glyphs and their widths
        Hold hold(cs);
        Face& t = face[f]; int n = (int)wcslen(s); UINT32 cp[64]; if (n > 63) n = 63; for (int i = 0; i < n; ++i) cp[i] = s[i]; if (!t.f || !n) return 0;
        DWRITE_GLYPH_METRICS m[64]; t.f->GetGlyphIndices(cp, n, id); for (int i = 0; i < n; ++i) if (s[i] >= '0' && s[i] <= '9') id[i] = t.digit[s[i] - '0']; t.f->GetDesignGlyphMetrics(id, n, m, FALSE); double w = 0; for (int i = 0; i < n; ++i) { adv[i] = float(m[i].advanceWidth * t.px / t.em); if (whole) adv[i] = roundf(adv[i]); w += adv[i]; } return w;
    }
    double width(int f, const wchar_t* s) { UINT16 id[64]; float a[64]; return run(f, s, id, a, whole); }
    Glyph* mask(int f, UINT16 id, int sub) {                    // sub: a quarter of a pixel to the right
        Hold hold(cs);
        unsigned key = 1u + (unsigned(f) << 18 | unsigned(id) << 2 | sub);
        if (used * 2 >= cap) { Glyph* o = tab; int n = cap; cap = cap ? cap * 2 : 256; tab = (Glyph*)calloc(cap, sizeof(Glyph)); for (int i = 0; i < n; ++i) if (o[i].key) { unsigned h = o[i].key * 2654435761u; while (tab[h & (cap - 1)].key) ++h; tab[h & (cap - 1)] = o[i]; } free(o); }
        unsigned h = key * 2654435761u; while (tab[h & (cap - 1)].key && tab[h & (cap - 1)].key != key) ++h; Glyph* g = &tab[h & (cap - 1)]; if (g->key) return g;
        g->key = key; ++used; FLOAT adv = 0; DWRITE_GLYPH_RUN r = {}; r.fontFace = face[f].f; r.fontEmSize = (FLOAT)face[f].px; r.glyphCount = 1; r.glyphIndices = &id; r.glyphAdvances = &adv; IDWriteGlyphRunAnalysis* an = 0; RECT b = {};
        if (!fac->CreateGlyphRunAnalysis(&r, 0, DWRITE_RENDERING_MODE_NATURAL_SYMMETRIC, DWRITE_MEASURING_MODE_NATURAL, DWRITE_GRID_FIT_MODE_DISABLED, DWRITE_TEXT_ANTIALIAS_MODE_GRAYSCALE, sub * .25f, 0, &an)) {
            if (!an->GetAlphaTextureBounds(DWRITE_TEXTURE_ALIASED_1x1, &b) && b.right > b.left) { g->x = (short)b.left; g->y = (short)b.top; g->w = short(b.right - b.left); g->h = short(b.bottom - b.top); g->a = (unsigned char*)malloc(g->w * g->h); if (an->CreateAlphaTexture(DWRITE_TEXTURE_ALIASED_1x1, &b, g->a, g->w * g->h)) memset(g->a, 0, g->w * g->h); }
            an->Release();
        }
        return g;
    }
};
static Letters letters;

struct Pixels {
    unsigned* p = 0; int W = 0, H = 0, step = 0;                // premultiplied ARGB
    static unsigned over(unsigned d, unsigned c, unsigned a) {  // c: 0xffRRGGBB, a: 0..255
        unsigned rb = (c & 0xff00ff) * a, g = ((c >> 8) & 0xff) * a, k = 255 - a; rb = ((rb + 0x800080 + ((rb >> 8) & 0xff00ff)) >> 8) & 0xff00ff; g = (g + 128 + (g >> 8)) >> 8;
        unsigned drb = (d & 0xff00ff) * k, dag = ((d >> 8) & 0xff00ff) * k; drb = ((drb + 0x800080 + ((drb >> 8) & 0xff00ff)) >> 8) & 0xff00ff; dag = ((dag + 0x800080 + ((dag >> 8) & 0xff00ff)) >> 8) & 0xff00ff;
        return rb + drb + ((g + dag) << 8 & 0xff00ff00) + (a << 24);
    }
    void text(int f, const wchar_t* s, double x, double base, ARGB c, int right, bool whole) {
        UINT16 id[64]; float adv[64]; if (!*s) return; letters.run(f, s, id, adv, whole); int n = (int)wcslen(s), A = c >> 24, by = rnd(base); if (n > 63) n = 63;
        for (int i = 0; i < n; ++i) {
            double q = floor(x * 4 + .5) / 4; int ix = (int)floor(q); Letters::Glyph* g = letters.mask(f, id[i], int((q - ix) * 4)); x += adv[i]; if (!g->a) continue;
            for (int r = 0; r < g->h; ++r) { int y = by + g->y + r; if (y < 0 || y >= H) continue; unsigned* d = p + y * step; for (int k = 0; k < g->w; ++k) { int X = ix + g->x + k; unsigned a = g->a[r * g->w + k]; if (a && X >= 0 && X < right) d[X] = over(d[X], c, (a * A + 127) / 255); } }
        }
    }
};

// ---- what an overlay is made of
struct Shape { int kind; float x, y, w, h, r; ARGB a, b; float n; };      // kind: see Layer::shape
enum { GLASS, ALARM, SHADOW, BOX, PILL, TRACK, FRAME };
struct Text { wchar_t s[44]; double x, base, w; int font; ARGB c; };      // base: its baseline
struct Ring { float x, y, r, lw, aim; ARGB c; };
struct Line { ARGB c; int from, n; };                           // points from..from+n of the plot
struct Plot { float x, y, w, h; Line line[4]; int nl; double sec, late, room, at; float top, lw, inset, mark; bool soft, tail; };      // sec: the span; late: the right edge is that far behind; at: when it was read
struct Points { double* t = 0; float* v = 0; int n = 0, cap = 0; void add(double a, float b) { if (n == cap) { cap = cap ? cap * 2 : 256; t = (double*)realloc(t, cap * sizeof *t); v = (float*)realloc(v, cap * sizeof *v); } t[n] = a; v[n++] = b; } };
struct Scene {
    int W, H, ns, nt, nr, np, look, rest, turn; float glassW; bool glide, calm; double help; bool whole; Shape s[40]; Text t[64]; Ring r[3]; Plot p[12]; Points pts[12];
    void start(int w) { ns = nt = nr = np = 0; W = H = rest = 0; look = w; turn = letters.turn; glide = calm = false; help = 0; glassW = 0; }
    Shape& shape(int k, double x, double y, double w, double h, double r = 0, ARGB a = 0, ARGB b = 0, double n = 1) { Shape& o = s[ns < 40 ? ns++ : 39]; memset(&o, 0, sizeof o); o.kind = k; o.x = (float)x; o.y = (float)y; o.w = (float)w; o.h = (float)h; o.r = (float)r; o.a = a; o.b = b; o.n = (float)n; return o; }
    double text(int font, const wchar_t* v, double x, double base, ARGB c) { if (nt == 64) return 0; Text& o = t[nt++]; memset(&o, 0, sizeof o); wcsncpy(o.s, v, 43); o.x = x; o.base = base; o.font = font; o.c = c; return o.w = letters.width(font, o.s); }
    double middle(int font, double cy) { Face& f = letters.face[font]; return cy + (f.asc - f.desc) / 2; }      // the baseline of a text whose line box stands around cy
    Plot& plot(double x, double y, double w, double h) { Plot& o = p[np < 12 ? np++ : 11]; memset(&o, 0, sizeof o); o.x = (float)x; o.y = (float)y; o.w = (float)w; o.h = (float)h; pts[np - 1].n = 0; return o; }
};

// ---- one overlay window's picture
struct Layer {
    struct Strip { unsigned* p = 0; int w = 0, h = 0; double at = -1; float top = 0; };
    HDC mem = CreateCompatibleDC(0); HBITMAP dib = 0; Pixels px; unsigned* glass = 0; Scene on = {}; Strip strip[12]; bool stale = true, moving = false; float shown[3] = {}, topNow[12] = {}; double tw = 0, w0 = 0, wt = -1, last = 0; int l, r, t, b; RECT part[24]; int np = 0;      // part: the pieces that changed (25 = everything)
    static void round(GraphicsPath& p, REAL x, REAL y, REAL w, REAL h, REAL r) { if (r > h / 2) r = h / 2; if (r < .5f) { p.AddRectangle(RectF(x, y, w, h)); return; } REAL d = 2 * r; p.AddArc(x, y, d, d, 180, 90); p.AddArc(x + w - d, y, d, d, 270, 90); p.AddArc(x + w - d, y + h - d, d, d, 0, 90); p.AddArc(x, y + h - d, d, d, 90, 90); p.CloseFigure(); }
    static void setup(Graphics& g) { g.SetSmoothingMode(SmoothingModeAntiAlias); g.SetPixelOffsetMode(PixelOffsetModeHalf); }
    static void shape(Graphics& g, const Shape& s) {
        if (s.kind == ALARM || s.kind == SHADOW) {              // a few rings that fade outwards; n: the overlay's size
            int of = s.kind == ALARM ? 7 : 5; for (int n = 1; n <= of; ++n) { REAL o = REAL(10 * s.n * pow(double(n) / of, 1.5)), down = s.kind == SHADOW ? n * .4f * s.n : 0; GraphicsPath p; round(p, s.x - o, s.y - o, s.w + 2 * o, s.h + 2 * o + down, s.r + o); GraphicsPath in; round(in, s.x, s.y, s.w, s.h, s.r); p.AddPath(&in, FALSE); SolidBrush c((Color)s.a); g.FillPath(&c, &p); }
        } else if (s.kind == GLASS) {                           // a: how solid; b: its edge
            GraphicsPath p; round(p, s.x + 1, s.y + 1, s.w - 2, s.h - 2, s.r - 1); LinearGradientBrush lg(PointF(0, s.y - 1), PointF(0, s.y + s.h + 1), Color(s.a, 19, 21, 27), Color(s.a, 11, 12, 16)); g.FillPath(&lg, &p);
            GraphicsPath e; round(e, s.x + .5f, s.y + .5f, s.w - 1, s.h - 1, s.r - .5f); Pen pen((Color)s.b, 1); g.DrawPath(&pen, &e);
        } else if (s.kind == BOX) { SolidBrush c((Color)s.a); g.FillRectangle(&c, s.x, s.y, s.w, s.h); }
        else if (s.kind == PILL || s.kind == FRAME) { GraphicsPath p; round(p, s.x, s.y, s.w, s.h, s.r); if (s.a) { SolidBrush c((Color)s.a); g.FillPath(&c, &p); } if (s.b) { Pen o((Color)s.b, s.n); g.DrawPath(&o, &p); } }
        else if (s.kind == TRACK) { Pen o((Color)s.a, s.w); g.DrawEllipse(&o, s.x - s.r, s.y - s.r, 2 * s.r, 2 * s.r); }
    }
    void touch(int x0, int y0, int x1, int y1) { if (x0 < 0) x0 = 0; if (y0 < 0) y0 = 0; if (x1 > on.W) x1 = on.W; if (y1 > on.H) y1 = on.H; if (x1 <= x0 || y1 <= y0) return; bool in = np > 24; for (int i = 0; i < np && !in; ++i) in = part[i].left <= x0 && part[i].top <= y0 && part[i].right >= x1 && part[i].bottom >= y1; if (!in) { if (np < 24) part[np++] = {x0, y0, x1, y1}; else np = 25; } if (x0 < l) l = x0; if (y0 < t) t = y0; if (x1 > r) r = x1; if (y1 > b) b = y1; }
    void clean(int x0, int y0, int x1, int y1) { if (x0 < 0) x0 = 0; if (y0 < 0) y0 = 0; if (x1 > on.W) x1 = on.W; if (y1 > on.H) y1 = on.H; if (x1 <= x0) return; for (int y = y0; y < y1; ++y) memcpy(px.p + y * px.step + x0, glass + y * px.step + x0, (x1 - x0) * 4); touch(x0, y0, x1, y1); }
    void box(const Text& x, int* o) { Face& f = letters.face[x.font]; o[0] = (int)floor(x.x) - 3; o[1] = (int)floor(x.base - f.asc) - 2; o[2] = (int)ceil(x.x + x.w) + 3; o[3] = (int)ceil(x.base + f.desc) + 3; }
    void write(const Text& x) {
        double h = on.help; int R = on.glassW > 0 ? (int)on.glassW : on.W; static const int at[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
        if (h > 0) {                                            // the clearer the glass, the stronger the dark edge under a text (OverlayText.qml)
            double dy = fmax(1, letters.face[x.font].px * .09), k = (x.c >> 24) / 255.0;
            for (auto& o : at) px.text(x.font, x.s, x.x + o[0], x.base + dy + o[1], fade(0, .3 * h * k), R, on.whole); px.text(x.font, x.s, x.x, x.base + dy, fade(0, .6 * h * k), R, on.whole); for (auto& o : at) px.text(x.font, x.s, x.x + o[0], x.base + o[1], fade(0, .42 * h * k), R, on.whole);
        }
        px.text(x.font, x.s, x.x, x.base, x.c, R, on.whole); if (h > 0) px.text(x.font, x.s, x.x, x.base, x.c, R, on.whole);      // (Qt draws an outlined text twice: a pale one comes out stronger on clear glass)
    }
    // ---- a line: drawn once for a reading, a little wider than its place, then only moved
    void paint(int i) {
        Plot& p = on.p[i]; Points& q = on.pts[i]; Strip& s = strip[i]; int extra = (int)ceil(p.room / p.sec * p.w) + 1, w = (int)ceil(p.w) + extra, h = (int)ceil(p.h); double pps = p.w / p.sec, t0 = p.at - p.late - p.sec;
        if (w != s.w || h != s.h) { free(s.p); s.p = (unsigned*)malloc(w * h * 4); s.w = w; s.h = h; } memset(s.p, 0, w * h * 4); s.at = p.at; s.top = topNow[i];
        Bitmap bm(w, h, w * 4, PixelFormat32bppPARGB, (BYTE*)s.p); Graphics g(&bm); setup(g); double top = topNow[i] > 0 ? topNow[i] : 1, in = p.inset;
        auto Y = [&](double v) { v = v < 0 ? 0 : v > top ? top : v; return REAL(h - in - v / top * (h - 2 * in)); };
        if (p.mark > 0) { REAL y = (REAL)rnd(Y(p.mark)) + .5f; Pen o(Color(77, 255, 255, 255), 1); for (int x = 0; x < w; x += 6) g.DrawLine(&o, (REAL)x, y, (REAL)x + 3, y); }
        static PointF* a = 0; static int cap = 0;
        for (int k = 0; k < p.nl; ++k) {
            Line& ln = p.line[k]; if (cap < ln.n + 4) { cap = ln.n + 260; a = (PointF*)realloc(a, cap * sizeof *a); } int n = 0; Color c((ARGB)ln.c); Pen pen(c, p.lw); pen.SetLineJoin(LineJoinRound); pen.SetLineCap(LineCapRound, LineCapRound, DashCapRound);
            auto flush = [&]() {
                if (n > 1) {
                    if (p.nl == 1 && p.soft) { PointF z = a[n - 1], y = a[0]; a[n] = PointF(z.X, (REAL)h); a[n + 1] = PointF(y.X, (REAL)h); LinearGradientBrush lg(PointF(0, -1), PointF(0, (REAL)h + 1), Color(c.GetA() * 24 / 100, c.GetR(), c.GetG(), c.GetB()), Color(0, c.GetR(), c.GetG(), c.GetB())); g.FillPolygon(&lg, a, n + 2); }
                    g.DrawLines(&pen, a, n);
                } n = 0; };
            for (int j = ln.from; j < ln.from + ln.n; ++j) { if (isnan(q.v[j])) { flush(); continue; } a[n++] = PointF(REAL((q.t[j] - t0) * pps), Y(q.v[j])); }
            if (p.tail && n) { double gap = p.at - q.t[ln.from + ln.n - 1]; a[n] = PointF((REAL)w, Y(fmax(q.v[ln.from + ln.n - 1], gap * 1000 - 250))); ++n; }      // the picture that is still being drawn
            flush();
        }
        g.Flush(FlushIntentionSync);
    }
    bool lay(int i, double now) {                               // -> does it go on moving?
        Plot& p = on.p[i]; Strip& s = strip[i]; if (!s.p) return false; int x0 = rnd(p.x), y0 = rnd(p.y), w = rnd(p.w), h = s.h; clean(x0, y0, x0 + w, y0 + h);
        double room = s.w - p.w - 1, o = on.calm ? (p.late - (p.tail || !on.pts[i].n ? 0 : p.at - on.pts[i].t[on.pts[i].n - 1])) / p.sec * p.w : (now - s.at) / p.sec * p.w; bool more = !on.calm && o < room; if (o > room) o = room; if (o < 0) o = 0; int k = (int)o; unsigned f = unsigned((o - k) * 256), e = 256 - f;
        for (int y = 0; y < h && y0 + y < on.H; ++y) { unsigned* d = px.p + (y0 + y) * px.step + x0; unsigned* q = s.p + y * s.w + k; for (int x = 0; x < w && k + x + 1 < s.w; ++x) {
            unsigned a = q[x], c = q[x + 1]; if (!(a | c)) continue; unsigned rb = ((a & 0xff00ff) * e + (c & 0xff00ff) * f) >> 8 & 0xff00ff, ag = ((a >> 8 & 0xff00ff) * e + (c >> 8 & 0xff00ff) * f) & 0xff00ff00, v = rb | ag, n = 255 - (v >> 24), z = d[x];
            unsigned zr = (z & 0xff00ff) * n, za = (z >> 8 & 0xff00ff) * n; zr = ((zr + 0x800080 + (zr >> 8 & 0xff00ff)) >> 8) & 0xff00ff; za = (za + 0x800080 + (za >> 8 & 0xff00ff)) & 0xff00ff00; d[x] = v + (zr | za); } }
        return more;
    }
    bool rings(double dt, bool all) {
        bool more = false, any = all; for (int i = 0; i < on.nr; ++i) { float a = on.r[i].aim; if (shown[i] == a) continue; any = true; bool jump = on.calm || (!on.glide && fabsf(a - shown[i]) < .015f); shown[i] = jump || fabsf(a - shown[i]) < .006f ? a : shown[i] + (a - shown[i]) * float(1 - exp(-fmin(dt, .1) * 7)); if (shown[i] != a) more = true; }
        if (!any || !on.nr) return more; Ring& z = on.r[0]; int R = (int)ceil(z.r + z.lw); clean(int(z.x) - R, int(z.y) - R, int(z.x) + R + 1, int(z.y) + R + 1);
        Bitmap bm(px.step, px.H, px.step * 4, PixelFormat32bppPARGB, (BYTE*)px.p); Graphics g(&bm); setup(g);
        for (int i = 0; i < on.nr; ++i) if (shown[i] > .004f) { Ring& q = on.r[i]; Pen o((Color)q.c, q.lw); o.SetLineCap(LineCapRound, LineCapRound, DashCapRound); g.DrawArc(&o, q.x - q.r, q.y - q.r, 2 * q.r, 2 * q.r, -90, 360 * shown[i]); }
        g.Flush(FlushIntentionSync); return more;
    }
    // a new scene (or the same one a moment later: s = 0). -> what has to go to the screen is in l, t, r, b
    void draw(const Scene* s, double now) {
        double dt = now - last; last = now; l = t = 1 << 20; r = b = 0; np = 0; moving = false; bool fresh[12] = {}, all = stale; static Scene old; int nold = 0;
        if (s) {
            nold = on.nt; memcpy(old.t, on.t, sizeof on.t); all = all || s->look != on.look || s->W != on.W || s->H != on.H || s->ns != on.ns || memcmp(s->s, on.s, sizeof(Shape) * s->ns) || s->help != on.help || s->np != on.np || s->nr != on.nr;
            bool other = s->look != on.look; Points keep[12]; memcpy(keep, on.pts, sizeof keep); double was = on.glassW; on = *s; memcpy(on.pts, keep, sizeof keep);
            for (int i = 0; i < on.np; ++i) { on.pts[i].n = 0; for (int k = 0; k < s->pts[i].n; ++k) on.pts[i].add(s->pts[i].t[k], s->pts[i].v[k]); fresh[i] = strip[i].at != on.p[i].at || other; if (other || !topNow[i] || on.calm || !on.p[i].tail) topNow[i] = on.p[i].top; }
            if (other) for (int i = 0; i < on.nr; ++i) shown[i] = on.r[i].aim;
            if (on.glassW > 0) { if (other || was <= 0 || on.calm) wt = -1, tw = on.glassW; else if (s->glassW != w0) { wt = now; } if (wt < 0) tw = on.glassW; w0 = s->glassW; }
        }
        if (on.glassW > 0) {                                    // the Simple bar opens for a part that is off: its glass grows in a third of a second
            static double from = 0; if (wt == now) from = tw; double x = wt < 0 ? 1 : (now - wt) / .32; if (x >= 1) { wt = -1; tw = w0; } else { double e = 1 - pow(1 - x, 3); tw = from + (w0 - from) * e; moving = true; all = true; }
            if (fabs(on.s[0].w - (tw - 2 * on.s[0].x)) > .01) all = true; for (int i = 0; i < on.ns; ++i) if (on.s[i].kind == GLASS || on.s[i].kind == ALARM) on.s[i].w = float(tw - 2 * on.s[i].x); on.W = (int)ceil(tw); on.glassW = float(tw - on.s[0].x);
        }
        if (!dib || on.W > px.W || on.H != px.H) {              // the picture only grows, in steps: no new memory with every number
            if (dib) DeleteObject(dib); px.W = px.step = (on.W + 63) / 64 * 64; px.H = on.H; BITMAPINFO bi = {}; bi.bmiHeader.biSize = sizeof bi.bmiHeader; bi.bmiHeader.biWidth = px.W; bi.bmiHeader.biHeight = -px.H; bi.bmiHeader.biPlanes = 1; bi.bmiHeader.biBitCount = 32;
            dib = CreateDIBSection(0, &bi, DIB_RGB_COLORS, (void**)&px.p, 0, 0); SelectObject(mem, dib); glass = (unsigned*)realloc(glass, px.W * px.H * 4); all = true;
        }
        GdiFlush(); stale = false;
        if (all) { Bitmap bm(px.step, px.H, px.step * 4, PixelFormat32bppPARGB, (BYTE*)px.p); Graphics g(&bm); setup(g); g.Clear(0); for (int i = 0; i < on.ns; ++i) shape(g, on.s[i]); g.Flush(FlushIntentionSync); memcpy(glass, px.p, px.step * px.H * 4); touch(0, 0, on.W, on.H); for (int i = 0; i < on.nt; ++i) write(on.t[i]); }
        else if (s) {
            bool redo[64] = {}; int a[4], c[4]; int most = on.nt > nold ? on.nt : nold;
            for (int i = 0; i < most; ++i) if (i >= on.nt || i >= nold || memcmp(&on.t[i], &old.t[i], sizeof(Text))) { if (i < nold) { box(old.t[i], a); clean(a[0], a[1], a[2], a[3]); } if (i < on.nt) { box(on.t[i], a); clean(a[0], a[1], a[2], a[3]); redo[i] = true; } }
            // a text whose place was wiped by a neighbour is written again too
            bool more = true; while (more) { more = false; for (int i = 0; i < on.nt; ++i) if (!redo[i]) { box(on.t[i], a); for (int k = 0; k < most && !redo[i]; ++k) if (k >= on.nt || redo[k]) for (int z = 0; z < 2; ++z) { if (z ? k >= nold : k >= on.nt) continue; box(z ? old.t[k] : on.t[k], c); if (a[0] < c[2] && c[0] < a[2] && a[1] < c[3] && c[1] < a[3]) { redo[i] = more = true; clean(a[0], a[1], a[2], a[3]); break; } } } }
            for (int i = 0; i < on.nt; ++i) if (redo[i]) write(on.t[i]);
        }
        moving |= rings(dt, all);
        for (int i = 0; i < on.np; ++i) {
            if (topNow[i] != on.p[i].top) { float d = on.p[i].top - topNow[i]; topNow[i] = fabsf(d) < .02f * on.p[i].top ? on.p[i].top : topNow[i] + d * float(1 - exp(-fmin(dt, .1) * 14)); fresh[i] = true; moving |= topNow[i] != on.p[i].top; }
            if (fresh[i] || !strip[i].p) paint(i); moving |= lay(i, now);
        }
    }
    void push(HWND win, int x, int y, int alpha) {              // alpha 0..255 for the whole window
        POINT at = {x, y}, o = {0, 0}; SIZE sz = {on.W, on.H}; BLENDFUNCTION bf = {AC_SRC_OVER, 0, (BYTE)alpha, AC_SRC_ALPHA}; RECT d = {l, t, r, b}; bool part = r > l && b > t && (l > 0 || t > 0 || r < on.W || b < on.H);
        UPDATELAYEREDWINDOWINFO u = {sizeof u}; u.pptDst = &at; u.psize = &sz; u.hdcSrc = mem; u.pptSrc = &o; u.pblend = &bf; u.dwFlags = ULW_ALPHA; u.prcDirty = part ? &d : 0; UpdateLayeredWindowIndirect(win, &u);
    }
    void save(const wchar_t* path) { FILE* f = _wfopen(path, L"wb"); if (!f) return; int d[2] = {on.W, on.H}; fwrite(d, 4, 2, f); for (int y = 0; y < on.H; ++y) fwrite(px.p + y * px.step, 4, on.W, f); fclose(f); }
};
