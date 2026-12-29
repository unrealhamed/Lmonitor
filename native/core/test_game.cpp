// A stand-in for a game: full screen, flip model, a pixel shader that keeps the graphics card busy. Writes: time (QPC ms), frame ms, composition mode, number of this present, and of the newest one that was shown: its number, the refresh it was shown at, that refresh's time.
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_3.h>
#include <d3dcompiler.h>
#include <stdio.h>
#include <stdlib.h>
static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) { if (m == WM_DESTROY || (m == WM_KEYDOWN && w == VK_ESCAPE)) { PostQuitMessage(0); return 0; } if (m == WM_SETCURSOR) { SetCursor(0); return TRUE; } return DefWindowProcW(h, m, w, l); }
static const char SRC[] = "cbuffer C:register(b0){float t;float n;float2 z;} float4 vs(uint i:SV_VertexID):SV_Position{return float4((i==2)?3:-1,(i==1)?3:-1,0,1);}"
 "float4 ps(float4 p:SV_Position):SV_Target{float2 u=p.xy/1000;float a=0;[loop]for(int i=0;i<(int)n;i++){a+=sin(u.x*3+t+a*.7)*cos(u.y*4-t*.6+i*.01);}a=a/n;return float4(.15+.2*a,.2+.1*a,.35-.2*a,1);}";
static volatile bool over = false;
static DWORD WINAPI busy(void*) { LARGE_INTEGER f, a, b; QueryPerformanceFrequency(&f); volatile double x = 1; while (!over) { QueryPerformanceCounter(&a); do { for (int i = 0; i < 500; ++i) x = x * 1.0000001 + .5; QueryPerformanceCounter(&b); } while ((b.QuadPart - a.QuadPart) * 1000 < 9 * f.QuadPart); Sleep(3); } return 0; }
int main(int c, char** v) {      // SECONDS LOAD OUT CAP THREADS TOP VRAM: the threads keep the processor busy as a game does; TOP 1: always on top, 2: it says so again every second; VRAM: MB of textures that are used in turn
    for (int i = 0; c > 5 && i < atoi(v[5]); ++i) CloseHandle(CreateThread(0, 0, busy, 0, 0, 0));
    double secs = atof(v[1]); float load = (float)atof(v[2]); FILE* out = fopen(v[3], "w"); double cap = c > 4 ? atof(v[4]) : 0; SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    WNDCLASSW k = {}; k.lpfnWndProc = proc; k.hInstance = GetModuleHandleW(0); k.lpszClassName = L"TestGame"; RegisterClassW(&k); int W = GetSystemMetrics(0), H = GetSystemMetrics(1);
    HWND h = CreateWindowExW(c > 6 && atoi(v[6]) ? WS_EX_TOPMOST : 0, L"TestGame", L"Test game (Esc closes it)", WS_POPUP | WS_VISIBLE, 0, 0, W, H, 0, 0, k.hInstance, 0); keybd_event(VK_MENU, 0, 0, 0); SetForegroundWindow(h); keybd_event(VK_MENU, 0, KEYEVENTF_KEYUP, 0);
    DXGI_SWAP_CHAIN_DESC d = {}; d.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM; d.BufferDesc.Width = W; d.BufferDesc.Height = H; d.SampleDesc.Count = 1; d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT; d.BufferCount = 3; d.OutputWindow = h; d.Windowed = TRUE; d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD; d.Flags = DXGI_SWAP_CHAIN_FLAG_ALLOW_TEARING;
    ID3D11Device* dev; ID3D11DeviceContext* x; IDXGISwapChain* s; if (FAILED(D3D11CreateDeviceAndSwapChain(0, D3D_DRIVER_TYPE_HARDWARE, 0, 0, 0, 0, D3D11_SDK_VERSION, &d, &s, &dev, 0, &x))) return 1;
    auto comp = (pD3DCompile)GetProcAddress(LoadLibraryW(L"d3dcompiler_47.dll"), "D3DCompile"); ID3DBlob *a = 0, *b = 0, *e = 0; comp(SRC, sizeof SRC - 1, 0, 0, 0, "vs", "vs_5_0", 0, 0, &a, &e); comp(SRC, sizeof SRC - 1, 0, 0, 0, "ps", "ps_5_0", 0, 0, &b, &e); if (!a || !b) return 2;
    ID3D11VertexShader* vs; ID3D11PixelShader* ps; dev->CreateVertexShader(a->GetBufferPointer(), a->GetBufferSize(), 0, &vs); dev->CreatePixelShader(b->GetBufferPointer(), b->GetBufferSize(), 0, &ps); D3D11_BUFFER_DESC bd = {16, D3D11_USAGE_DEFAULT, D3D11_BIND_CONSTANT_BUFFER}; ID3D11Buffer* cb; dev->CreateBuffer(&bd, 0, &cb);
    int nt = c > 7 ? atoi(v[7]) / 64 : 0, at = 0, top = c > 6 ? atoi(v[6]) : 0; double said = 0; static ID3D11Texture2D* tx[256]; static ID3D11RenderTargetView* tv[256]; if (nt > 256) nt = 256;
    for (int i = 0; i < nt; ++i) { D3D11_TEXTURE2D_DESC td = {}; td.Width = td.Height = 4096; td.MipLevels = td.ArraySize = 1; td.Format = DXGI_FORMAT_R8G8B8A8_UNORM; td.SampleDesc.Count = 1; td.BindFlags = D3D11_BIND_RENDER_TARGET; if (FAILED(dev->CreateTexture2D(&td, 0, &tx[i])) || FAILED(dev->CreateRenderTargetView(tx[i], 0, &tv[i]))) { nt = i; break; } float q[4] = {i / 256.f, 0, 0, 1}; x->ClearRenderTargetView(tv[i], q); if (i % 8 == 7) x->Flush(); }
    IDXGISwapChainMedia* med = 0; s->QueryInterface(__uuidof(IDXGISwapChainMedia), (void**)&med); LARGE_INTEGER f, q; QueryPerformanceFrequency(&f); auto now = [&] { QueryPerformanceCounter(&q); return q.QuadPart * 1000.0 / f.QuadPart; }; double t0 = now(), last = t0, due = t0; MSG m; timeBeginPeriod(1);
    for (;;) {
        while (PeekMessageW(&m, 0, 0, 0, PM_REMOVE)) { if (m.message == WM_QUIT) goto end; DispatchMessageW(&m); } double t = now(); if (t - t0 > secs * 1000) break;
        float cbv[4] = {float(t / 1000 - (int)(t / 6283185) * 6283.185), load, 0, 0}; x->UpdateSubresource(cb, 0, 0, cbv, 0, 0); ID3D11Texture2D* bb; s->GetBuffer(0, __uuidof(ID3D11Texture2D), (void**)&bb); ID3D11RenderTargetView* rt; dev->CreateRenderTargetView(bb, 0, &rt); D3D11_VIEWPORT vp = {0, 0, (float)W, (float)H, 0, 1};
        if (nt) { float q[4] = {.1f, 0, 0, 1}; D3D11_BOX b1 = {0, 0, 0, 1024, 1024, 1}; for (int i = 0; i < 6; ++i, ++at) x->CopySubresourceRegion(tx[at % nt], 0, 0, 0, 0, tx[(at + 7) % nt], 0, &b1); }
        if (top == 2 && t - said > 1000) { said = t; SetWindowPos(h, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE); }
        x->RSSetViewports(1, &vp); x->OMSetRenderTargets(1, &rt, 0); x->VSSetShader(vs, 0, 0); x->PSSetShader(ps, 0, 0); x->PSSetConstantBuffers(0, 1, &cb); x->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST); x->Draw(3, 0); rt->Release(); bb->Release();
        if (cap > 0) { due += 1000 / cap; double w = due - now(); if (w > 2) Sleep(DWORD(w - 1.5)); while (now() < due) YieldProcessor(); if (now() - due > 50) due = now(); }
        s->Present(0, DXGI_PRESENT_ALLOW_TEARING); double p = now(); DXGI_FRAME_STATISTICS_MEDIA st = {}; int mode = -1; if (med && SUCCEEDED(med->GetFrameStatisticsMedia(&st))) mode = st.CompositionMode; UINT mine = 0; s->GetLastPresentCount(&mine); fprintf(out, "%.3f %.3f %d %u %u %u %.3f\n", p, p - last, mode, mine, st.PresentCount, st.PresentRefreshCount, st.SyncQPCTime.QuadPart * 1000.0 / f.QuadPart); last = p;
    }
end: over = true; fclose(out); return 0;
}
