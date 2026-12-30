// A stand-in for a heavy game, for sim_test.py: full screen, 60 frames a second, about as busy as God of War (graphics card ~60 %, three to four processor cores, some GB of
// video memory), and every 12 s the scene changes: for 0.9 s all cores work, the card has much more to draw and new textures are sent to it. That is where a program beside
// the game costs frames. It ends at once (exit code 5) when somebody touches the mouse or the keyboard: the PC is theirs.
//   sim_game SECONDS OUT [GPU_MS] [VRAM_MB] [CAP]      OUT.shown, OUT.done: when each frame came to the screen and when the card had finished it. OUT: a line for each frame: time, ms, 1 while the scene changes, how Windows shows it, number of this present, number / refresh / time of the newest one shown, the card's ms
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_3.h>
#include <d3d11_4.h>
#include <d3dcompiler.h>
#include <stdio.h>
#include <stdlib.h>
static const char SRC[] = "cbuffer C:register(b0){float t;float n;float2 z;} float4 vs(uint i:SV_VertexID):SV_Position{return float4((i==2)?3:-1,(i==1)?3:-1,0,1);}"
 "float4 ps(float4 p:SV_Position):SV_Target{float2 u=p.xy/1000;float a=0;[loop]for(int i=0;i<(int)n;i++){a+=sin(u.x*3+t+a*.7)*cos(u.y*4-t*.6+i*.01);}a=a/n;return float4(.15+.2*a,.2+.1*a,.35-.2*a+z.x*.2,1);}";
static volatile bool over = false, change = false; static LARGE_INTEGER F;
static double now() { LARGE_INTEGER q; QueryPerformanceCounter(&q); return q.QuadPart * 1000.0 / F.QuadPart; }
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) { if (m == WM_DESTROY) { PostQuitMessage(0); return 0; } if (m == WM_SETCURSOR) { SetCursor(0); return TRUE; } return DefWindowProcW(h, m, w, l); }
static DWORD WINAPI busy(void* p) {              // the first four always work (about 80 % each), the others only while the scene changes. A game's threads stand a little higher than usual
    bool always = (size_t)p < 4; SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_ABOVE_NORMAL); volatile double x = 1;
    while (!over) { if (!always && !change) { Sleep(5); continue; } double a = now(), long_ = change ? 14 : 9; while (now() - a < long_) for (int i = 0; i < 500; ++i) x = x * 1.0000001 + .5; Sleep(change ? 1 : 2); } return 0;
}
// When each frame really came to the screen. Windows gives two things in one answer: the newest frame shown with the number of ITS refresh, and the moment of the newest refresh
// (which may show the same frame again, or already belong to the next). Asked once a frame they do not fit together: half of the "uneven" frames had been "shown" before they were
// made (2026-12-30). So it is asked every millisecond, and a frame's moment is the moment of its own refresh.
struct Seen { UINT frame, its, now; double at; }; static Seen* seen; static volatile LONG nSeen = 0; static const int SEEN = 200000;
static DWORD WINAPI watch(void* p) {
    IDXGISwapChainMedia* med = (IDXGISwapChainMedia*)p; Seen old = {}; SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_TIME_CRITICAL);
    while (!over) { DXGI_FRAME_STATISTICS_MEDIA st = {}; if (SUCCEEDED(med->GetFrameStatisticsMedia(&st)) && nSeen < SEEN) { Seen z = {st.PresentCount, st.PresentRefreshCount, st.SyncRefreshCount, st.SyncQPCTime.QuadPart * 1000.0 / F.QuadPart}; if (z.frame != old.frame || z.its != old.its || z.now != old.now || z.at != old.at) { seen[nSeen] = old = z; InterlockedIncrement(&nSeen); } } Sleep(1); } return 0;
}
struct Done { UINT frame; double at; }; static Done* done; static ID3D11Fence* fence = 0;      // when the card had finished a frame: before that it cannot have been on the screen
static DWORD WINAPI finish(void*) { SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_TIME_CRITICAL); HANDLE e = CreateEventW(0, 0, 0, 0); for (int n = 1; !over && n < SEEN; ++n) { fence->SetEventOnCompletion(n, e); while (!over && WaitForSingleObject(e, 200) != WAIT_OBJECT_0) {} done[n].at = now(); } return 0; }
int main(int c, char** v) {
    if (c < 3) return 1; QueryPerformanceFrequency(&F); double secs = atof(v[1]), want = c > 3 ? atof(v[3]) : 9.5, cap = c > 5 ? atof(v[5]) : 60; int mb = c > 4 ? atoi(v[4]) : 4000; FILE* out = fopen(v[2], "w"); if (!out) return 1;
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2); SYSTEM_INFO si; GetSystemInfo(&si); int nth = (int)si.dwNumberOfProcessors * 2 / 3; if (nth < 4) nth = 4; for (int i = 0; i < nth; ++i) CloseHandle(CreateThread(0, 0, busy, (void*)(size_t)i, 0, 0));
    WNDCLASSW k = {}; k.lpfnWndProc = proc; k.hInstance = GetModuleHandleW(0); k.lpszClassName = L"SimGame"; RegisterClassW(&k); int W = GetSystemMetrics(0), H = GetSystemMetrics(1);
    HWND h = CreateWindowExW(0, L"SimGame", L"Lmonitor test: touch the mouse to stop", WS_POPUP | WS_VISIBLE, 0, 0, W, H, 0, 0, k.hInstance, 0); keybd_event(VK_MENU, 0, 0, 0); SetForegroundWindow(h); keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0);
    DXGI_SWAP_CHAIN_DESC d = {}; d.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM; d.BufferDesc.Width = W; d.BufferDesc.Height = H; d.SampleDesc.Count = 1; d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; d.BufferCount = 3; d.OutputWindow = h; d.Windowed = TRUE; d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD; d.Flags = DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    ID3D11Device* dev; ID3D11DeviceContext* x; IDXGISwapChain* s; if (FAILED(D3D11CreateDeviceAndSwapChain(0, D3D_DRIVER_TYPE_HARDWARE, 0, 0, 0, 0, D3D11_SDK_VERSION, &d, &s, &dev, 0, &x))) return 1;
    auto comp = (pD3DCompile)GetProcAddress(LoadLibraryW(L"d3dcompiler_47.dll"), "D3DCompile"); ID3DBlob *a = 0, *b = 0, *e = 0; comp(SRC, sizeof SRC - 1, 0, 0, 0, "vs", "vs_5_0", 0, 0, &a, &e); comp(SRC, sizeof SRC - 1, 0, 0, 0, "ps", "ps_5_0", 0, 0, &b, &e); if (!a || !b) return 2;
    ID3D11VertexShader* vs; ID3D11PixelShader* ps; dev->CreateVertexShader(a->GetBufferPointer(), a->GetBufferSize(), 0, &vs); dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), 0, &ps); D3D11_BUFFER_DESC bd = {16, D3D11_USAGE_DEFAULT, D3D11_BIND_CONSTANT_BUFFER}; ID3D11Buffer* cb; dev->CreateBuffer(&bd, 0, &cb);
    static ID3D11Texture2D* tx[256]; int nt = mb / 64, at = 0; if (nt > 256) nt = 256; for (int i = 0; i < nt; ++i) { D3D11_TEXTURE2D_DESC t = {}; t.Width = t.Height = 4096; t.MipLevels = t.ArraySize = 1; t.Format = DXGI_FORMAT_R8G8B8A8_UNORM; t.SampleDesc.Count = 1; t.BindFlags = D3D11_BIND_SHADER_RESOURCE; if (FAILED(dev->CreateTexture2D(&t, 0, &tx[i]))) { nt = i; break; } }
    unsigned* fresh = (unsigned*)malloc(4096 * 1024 * 4); for (int i = 0; i < 4096 * 1024; ++i) fresh[i] = i * 2654435761u;
    struct Q { ID3D11Query *dis, *a, *b; bool on; } q[4] = {}; for (auto& z : q) { D3D11_QUERY_DESC w = {D3D11_QUERY_TIMESTAMP_DISJOINT, 0}; dev->CreateQuery(&w, &z.dis); w.Query = D3D11_QUERY_TIMESTAMP; dev->CreateQuery(&w, &z.a); dev->CreateQuery(&w, &z.b); }
    IDXGISwapChainMedia* med = 0; s->QueryInterface(__uuidof(IDXGISwapChainMedia), (void**)&med); double t0 = now(), last = t0, due = t0, gpu = 0; float load = 600; MSG m; timeBeginPeriod(1); seen = (Seen*)malloc(SEEN * sizeof(Seen)); HANDLE eye = med ? CreateThread(0, 0, watch, med, 0, 0) : 0; done = (Done*)calloc(SEEN, sizeof(Done)); ID3D11Device5* dev5 = 0; ID3D11DeviceContext4* x4 = 0; dev->QueryInterface(__uuidof(ID3D11Device5), (void**)&dev5); x->QueryInterface(__uuidof(ID3D11DeviceContext4), (void**)&x4);
    if (!dev5 || !x4 || FAILED(dev5->CreateFence(0, D3D11_FENCE_FLAG_NONE, __uuidof(ID3D11Fence), (void**)&fence))) return 3; CloseHandle(CreateThread(0, 0, finish, 0, 0, 0)); LASTINPUTINFO li = {sizeof li}; DWORD touched = 0; int code = 0;
    for (int f = 0;; ++f) {
        while (PeekMessageW(&m, 0, 0, 0, PM_REMOVE)) { if (m.message == WM_QUIT) goto end; DispatchMessageW(&m); } double t = now(), run = t - t0; if (run > secs * 1000) break;
        GetLastInputInfo(&li); if (run < 1500) touched = li.dwTime; else if (li.dwTime != touched) { code = 5; break; }      // (its own Alt key at the start does not count)
        double in = run > 6000 ? run - 6000 - 12000 * (int)((run - 6000) / 12000) : 1e9; change = in < 900;      // the first 6 s: the load finds its size
        Q& z = q[f % 4]; if (z.on) { D3D11_QUERY_DATA_TIMESTAMP_DISJOINT dj; UINT64 p0, p1; if (x->GetData(z.b, &p1, 8, 0) == S_OK && x->GetData(z.a, &p0, 8, 0) == S_OK && x->GetData(z.dis, &dj, sizeof dj, 0) == S_OK && !dj.Disjoint) { gpu = (p1 - p0) * 1000.0 / dj.Frequency; if (run > 1000 && run < 5500 && gpu > .1) { double r = want / gpu; r = r > 1.3 ? 1.3 : r < .75 ? .75 : r; load = float(load * (1 + (r - 1) * .25)); } } }
        x->Begin(z.dis); x->End(z.a); float cbv[4] = {float(t / 1000 - (int)(t / 6283185) * 6283.185), change ? load * 1.6f : load, float((int)((run - 6000) / 12000) % 2), 0}; x->UpdateSubresource(cb, 0, 0, cbv, 0, 0);
        if (change && nt) for (int i = 0; i < 2; ++i) { D3D11_BOX o = {0, 0, 0, 4096, 1024, 1}; o.top = 1024 * (at % 4); o.bottom = o.top + 1024; x->UpdateSubresource(tx[at / 4 % nt], 0, &o, fresh, 16384, 0); ++at; }      // 32 MB of new textures in a frame
        ID3D11Texture2D* bb; s->GetBuffer(0, __uuidof(ID3D11Texture2D), (void**)&bb); ID3D11RenderTargetView* rt; dev->CreateRenderTargetView(bb, 0, &rt); D3D11_VIEWPORT vp = {0, 0, (float)W, (float)H, 0, 1};
        x->RSSetViewports(1, &vp); x->OMSetRenderTargets(1, &rt, 0); x->VSSetShader(vs, 0, 0); x->PSSetShader(ps, 0, 0); x->PSSetConstantBuffers(0, 1, &cb); x->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); x->Draw(3, 0); rt->Release(); bb->Release(); x->End(z.b); x->End(z.dis); z.on = true;
        due += 1000 / cap; double w = due - now(); if (w > 2) Sleep(DWORD(w - 1.5)); while (now() < due) YieldProcessor(); if (now() - due > 50) due = now();
        x4->Signal(fence, f + 1); s->Present(0, DXGI_PRESENT_ALLOW_TEARING); double p = now(); DXGI_FRAME_STATISTICS_MEDIA st = {}; int mode = -1; if (med && SUCCEEDED(med->GetFrameStatisticsMedia(&st))) mode = st.CompositionMode; UINT mine = 0; s->GetLastPresentCount(&mine); if (f + 1 < SEEN) done[f + 1].frame = mine;
        fprintf(out, "%.3f %.3f %d %d %u %u %u %.3f %.2f\n", p, p - last, (int)change, mode, mine, st.PresentCount, st.PresentRefreshCount, st.SyncQPCTime.QuadPart * 1000.0 / F.QuadPart, gpu); last = p;
    }
end: over = true; if (eye) WaitForSingleObject(eye, 1000); fclose(out);
    { char p[MAX_PATH]; snprintf(p, MAX_PATH, "%s.shown", v[2]); if (FILE* z = fopen(p, "w")) { for (int i = 0; i < nSeen; ++i) fprintf(z, "%u %u %u %.3f\n", seen[i].frame, seen[i].its, seen[i].now, seen[i].at); fclose(z); }
      snprintf(p, MAX_PATH, "%s.done", v[2]); if (FILE* z = fopen(p, "w")) { for (int i = 1; i < SEEN; ++i) if (done[i].frame && done[i].at) fprintf(z, "%u %.3f\n", done[i].frame, done[i].at); fclose(z); } }      // frame, its refresh, the newest refresh, the moment of that one
    return code;
}
