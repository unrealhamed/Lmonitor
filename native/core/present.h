// How a finished picture reaches the screen. DirectComposition with a flip swap chain, as the app's own overlays (Qt) do it: Windows can go on
// showing the game's picture directly beside it. (UpdateLayeredWindow, the older way, stays as the way back where Direct3D does not answer.)
#pragma once
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>
#include <dcomp.h>
#include <string.h>

struct Gfx {                                    // one device for both overlays, on the card that drives the screen: nothing is copied between two cards
    ID3D11Device* dev = 0; ID3D11DeviceContext* ctx = 0; IDXGIFactory2* fac = 0; IDCompositionDevice* comp = 0; int fails = 0; bool warp = true;      // Windows' own software driver: a card's driver takes 50 MB in every program that uses it, for a picture this small
    HRESULT error = 0;
    template <class T> static void drop(T*& p) { if (p) p->Release(); p = 0; }
    void close() { drop(comp); drop(fac); if (ctx) { ctx->ClearState(); ctx->Flush(); } drop(ctx); drop(dev); }
    bool open(HMONITOR mon) {
        if (dev) return true; if (fails > 3) return false;
        static auto make = (HRESULT(WINAPI*)(REFIID, void**))GetProcAddress(LoadLibraryExW(L"dxgi.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "CreateDXGIFactory1");
        static auto device = (PFN_D3D11_CREATE_DEVICE)GetProcAddress(LoadLibraryExW(L"d3d11.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "D3D11CreateDevice");
        static auto compose = (HRESULT(WINAPI*)(IDXGIDevice*, REFIID, void**))GetProcAddress(LoadLibraryExW(L"dcomp.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "DCompositionCreateDevice");
        IDXGIAdapter1 *a = 0, *use = 0; IDXGIDevice1* x = 0; D3D_FEATURE_LEVEL want[] = {D3D_FEATURE_LEVEL_11_0, D3D_FEATURE_LEVEL_10_0, D3D_FEATURE_LEVEL_9_3}; bool ok = make && device && compose && SUCCEEDED(error = make(__uuidof(IDXGIFactory2), (void**)&fac));
        for (UINT i = 0; ok && !warp && !use && fac->EnumAdapters1(i, &a) == S_OK; ++i) { IDXGIOutput* o = 0; for (UINT k = 0; !use && a->EnumOutputs(k, &o) == S_OK; ++k) { DXGI_OUTPUT_DESC d; if (SUCCEEDED(o->GetDesc(&d)) && d.Monitor == mon) { use = a; use->AddRef(); } o->Release(); } a->Release(); }
        ok = ok && SUCCEEDED(error = device(use, use ? D3D_DRIVER_TYPE_UNKNOWN : warp ? D3D_DRIVER_TYPE_WARP : D3D_DRIVER_TYPE_HARDWARE, 0, D3D11_CREATE_DEVICE_BGRA_SUPPORT | D3D11_CREATE_DEVICE_SINGLETHREADED | D3D11_CREATE_DEVICE_PREVENT_INTERNAL_THREADING_OPTIMIZATIONS, want, 3, D3D11_SDK_VERSION, &dev, 0, &ctx));
        ok = ok && SUCCEEDED(error = dev->QueryInterface(__uuidof(IDXGIDevice1), (void**)&x)) && SUCCEEDED(error = compose(x, __uuidof(IDCompositionDevice), (void**)&comp)); if (ok) x->SetMaximumFrameLatency(1); drop(x); drop(use); if (!ok) { ++fails; close(); } return ok;
    }
};
static Gfx gfx;

struct Refresh {                                // when the screen begins a new picture: asked from Windows' kernel, no graphics driver is loaded for it
    struct Open { HDC dc; UINT card; LUID id; UINT out; } o = {}; struct Wait { UINT card, dev, out; }; HMONITOR on = 0;
    template <class F> static F fn(const char* n) { return (F)GetProcAddress(GetModuleHandleW(L"gdi32.dll"), n); }
    void close() { static auto f = fn<LONG(APIENTRY*)(const UINT*)>("D3DKMTCloseAdapter"); if (o.card && f) f(&o.card); o = {}; on = 0; }
    bool wait(HMONITOR mon) {
        static auto open = fn<LONG(APIENTRY*)(Open*)>("D3DKMTOpenAdapterFromHdc"); static auto next = fn<LONG(APIENTRY*)(const Wait*)>("D3DKMTWaitForVerticalBlankEvent"); if (!open || !next) return false;
        if (on != mon) { close(); MONITORINFOEXW i = {}; i.cbSize = sizeof i; if (!GetMonitorInfoW(mon, &i)) return false; o.dc = CreateDCW(i.szDevice, i.szDevice, 0, 0); bool ok = o.dc && open(&o) >= 0; if (o.dc) DeleteDC(o.dc); if (!ok) { o = {}; return false; } on = mon; }
        Wait w = {o.card, 0, o.out}; if (next(&w) >= 0) return true; close(); return false;
    }
};
static Refresh refresh; static double sentAt = 0;
static double qpc_ms() { static LARGE_INTEGER f; if (!f.QuadPart) QueryPerformanceFrequency(&f); LARGE_INTEGER q; QueryPerformanceCounter(&q); return q.QuadPart * 1000.0 / f.QuadPart; }

struct Screen {                                 // one overlay window's way to the screen
    HWND h = 0; bool direct = false; IDXGISwapChain1* chain = 0; IDCompositionTarget* target = 0; IDCompositionVisual* visual = 0; int W = 0, H = 0; RECT at = {}, box = {}, was[24] = {}; int nw = 0; bool waits = false, whole = false;      // at: the window; box: the picture inside it; W, H: the chain
    void close() { Gfx::drop(visual); Gfx::drop(target); Gfx::drop(chain); W = H = 0; waits = false; }
    bool room(int w, int k, HMONITOR mon) {
        if (!gfx.open(mon)) return false; if (chain && w <= W && k <= H) return true;
        if (chain) { gfx.ctx->ClearState(); W = w > W ? w : W; H = k > H ? k : H; return SUCCEEDED(gfx.error = chain->ResizeBuffers(0, W, H, DXGI_FORMAT_UNKNOWN, 0)); }
        DXGI_SWAP_CHAIN_DESC1 d = {}; d.Width = w; d.Height = k; d.Format = DXGI_FORMAT_B8G8R8A8_UNORM; d.SampleDesc.Count = 1; d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; d.BufferCount = 2; d.Scaling = DXGI_SCALING_STRETCH; d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_SEQUENTIAL; d.AlphaMode = DXGI_ALPHA_MODE_PREMULTIPLIED;
        bool ok = SUCCEEDED(gfx.error = gfx.fac->CreateSwapChainForComposition(gfx.dev, &d, 0, &chain)) && SUCCEEDED(gfx.error = gfx.comp->CreateTargetForHwnd(h, TRUE, &target)) && SUCCEEDED(gfx.error = gfx.comp->CreateVisual(&visual)) && SUCCEEDED(gfx.error = visual->SetContent(chain)) && SUCCEEDED(gfx.error = target->SetRoot(visual)) && SUCCEEDED(gfx.error = gfx.comp->Commit());
        if (ok) { W = w; H = k; } else close(); return ok;
    }
    static void put(ID3D11Texture2D* t, RECT both, const unsigned* px, int step, int w, int k, int ox, int oy, int alpha) {
        int bw = both.right - both.left, bh = both.bottom - both.top; static int cap = 0; static unsigned* b = 0; const unsigned* from; int row; D3D11_BOX to = {(UINT)both.left, (UINT)both.top, 0, (UINT)both.right, (UINT)both.bottom, 1};
        if (alpha == 255 && both.left >= ox && both.top >= oy && both.right <= ox + w && both.bottom <= oy + k) { from = px + (both.top - oy) * step + both.left - ox; row = step; }
        else {
            if (cap < bw * bh) { cap = bw * bh; b = (unsigned*)realloc(b, cap * 4); } from = b; row = bw;
            for (int r = 0; r < bh; ++r) { int sy = both.top + r - oy, sx = both.left - ox; unsigned* o = b + r * bw; if (sy < 0 || sy >= k) { memset(o, 0, bw * 4); continue; } int l = sx < 0 ? -sx : 0, n = w - sx < bw ? w - sx : bw; if (l > bw) l = bw; if (n < l) n = l; memset(o, 0, l * 4); memcpy(o + l, px + sy * step + sx + l, (n - l) * 4); memset(o + n, 0, (bw - n) * 4);
                if (alpha < 255) for (int c = l; c < n; ++c) { unsigned v = o[c], rb = (v & 0xff00ff) * alpha + 0x800080, ag = (v >> 8 & 0xff00ff) * alpha + 0x800080; o[c] = ((rb + (rb >> 8 & 0xff00ff)) >> 8 & 0xff00ff) | ((ag + (ag >> 8 & 0xff00ff)) & 0xff00ff00); }      /* two colours at once: a plain / 255 lets the rest of one run into the other */ }
        }
        gfx.ctx->UpdateSubresource(t, 0, &to, from, row * 4, 0);
    }
    // px: premultiplied pixels of w x k, `step` in a row; d[nd]: the pieces that changed; (x, y): its place on the screen; alpha: 0..255 of the whole; later: it goes out with send(). false: this way does not work any more
    bool show(const unsigned* px, int step, int w, int k, const RECT* d, int nd, int x, int y, int alpha, bool travels, HMONITOR mon, bool later = false) {
        // The window is a little wider than the picture. A picture that grows by a digit then moves inside it, in one piece with its pixels; moving and resizing a window comes a refresh earlier or later than its picture.
        RECT want = {x, y, x + w, y + k}; bool fits = want.left >= at.left && want.right <= at.right && want.top >= at.top && want.bottom <= at.bottom && at.right - at.left <= w + 320 && at.bottom - at.top <= k + 40, fresh = !chain, all = fresh;
        if (travels && box.right - box.left == w && box.bottom - box.top == k && at.right > at.left) { OffsetRect(&at, x - box.left - at.left, y - box.top - at.top); SetWindowPos(h, 0, at.left, at.top, 0, 0, SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER); }
        else if (!fits) { int ww = (w + 48 + 63) / 64 * 64, off = (ww - w) / 2; at = {x - off, y, x - off + ww, y + k}; SetWindowPos(h, 0, at.left, at.top, ww, k, SWP_NOZORDER | SWP_NOACTIVATE | SWP_NOOWNERZORDER); all = true; }
        int ww = at.right - at.left, hh = at.bottom - at.top, ox = x - at.left, oy = y - at.top, cw = W, ch = H; if (!room(ww, hh, mon)) return false; if (cw != W || ch != H) all = true; if (ox != box.left || oy != box.top || w != box.right - box.left || k != box.bottom - box.top) all = true;
        static int last[2] = {-1, -1}; static HWND who[2]; int me = who[0] == h || !who[0] ? 0 : 1; who[me] = h; if (last[me] != alpha) all = true; last[me] = alpha; box = {ox, oy, ox + w, oy + k};
        if (!all && !nd) return true;
        ID3D11Texture2D* t = 0; if (FAILED(gfx.error = chain->GetBuffer(0, __uuidof(ID3D11Texture2D), (void**)&t))) return false;
        // two buffers in turn: the one written now misses the last two changes
        RECT now[24]; int nn = 0; if (all || nd > 24) { now[nn++] = {0, 0, W, H}; all = true; } else for (int i = 0; i < nd; ++i) { RECT q = {d[i].left + ox, d[i].top + oy, d[i].right + ox, d[i].bottom + oy}; if (q.right > W) q.right = W; if (q.bottom > H) q.bottom = H; if (q.left < 0) q.left = 0; if (q.top < 0) q.top = 0; if (q.right > q.left && q.bottom > q.top) now[nn++] = q; }
        for (int i = 0; i < nn; ++i) put(t, now[i], px, step, w, k, ox, oy, alpha); if (!all) for (int i = 0; i < nw; ++i) { bool in = false; for (int j = 0; j < nn; ++j) in = in || (now[j].left <= was[i].left && now[j].top <= was[i].top && now[j].right >= was[i].right && now[j].bottom >= was[i].bottom); if (!in) put(t, was[i], px, step, w, k, ox, oy, alpha); }
        memcpy(was, now, sizeof(RECT) * nn); nw = nn; t->Release(); if (!nn) return true;
        whole = all; waits = true; if (later) { gfx.ctx->Flush(); return true; } return send();
    }
    bool send() {
        if (!waits) return true; waits = false; DXGI_PRESENT_PARAMETERS p = {}; p.DirtyRectsCount = whole ? 0 : nw; p.pDirtyRects = whole ? 0 : was;
        sentAt = qpc_ms(); return SUCCEEDED(gfx.error = chain->Present1(0, 0, &p));
    }
};
