// Which graphics card draws (lmonitor/qt/gpu_pick.py): the window on the one that drives the screen, not on the game's; the cooling test's load on the strongest one.
#pragma once
#include <d3d11.h>
#include <dxgi.h>
#include "sys.h"

struct GpuPick {
    struct One { int i; QString name; unsigned vendor; bool software; quint64 memory; bool real() const { return !software && vendor != 0x1414; } };      // 0x1414: Microsoft's software adapter
    static std::vector<One> adapters() {
        std::vector<One> o; IDXGIFactory1* f = 0; if (FAILED(CreateDXGIFactory1(__uuidof(IDXGIFactory1), (void**)&f))) return o; IDXGIAdapter1* a = 0; for (UINT i = 0; i < 16 && SUCCEEDED(f->EnumAdapters1(i, &a)); ++i) { DXGI_ADAPTER_DESC1 d = {}; a->GetDesc1(&d); o.push_back({(int)i, QString::fromWCharArray(d.Description).trimmed(), d.VendorId, (d.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) != 0, d.DedicatedVideoMemory}); a->Release(); } f->Release(); return o;
    }
    // the cards that really drive a screen, the main screen's first (DXGI cannot tell on a laptop with two)
    static QStringList screens() { QStringList o; DISPLAY_DEVICEW d = {}; d.cb = sizeof d; for (DWORD i = 0; i < 32 && EnumDisplayDevicesW(0, i, &d, 0); ++i) if (d.StateFlags & DISPLAY_DEVICE_ATTACHED_TO_DESKTOP) { QString n = QString::fromWCharArray(d.DeviceString).trimmed(); if (d.StateFlags & DISPLAY_DEVICE_PRIMARY_DEVICE) o.prepend(n); else o << n; } return o; }
    static int choose(const std::vector<One>& all, const QStringList& screens) { int real = 0; for (auto& a : all) real += !a.software; if (real < 2) return -1; for (auto& s : screens) for (auto& a : all) if (!a.software && !a.name.compare(s, Qt::CaseInsensitive)) return a.i; return -1; }
    static const One* strongest(const std::vector<One>& all) { const One* b = 0; for (auto& a : all) if (a.real() && (!b || a.memory > b->memory)) b = &a; return b; }
    static bool isReal(const std::vector<One>& all, const QByteArray& want) { if (all.empty()) return true; bool ok; int i = want.toInt(&ok); if (ok) for (auto& a : all) if (a.i == i) return a.real(); for (auto& a : all) if (a.real()) return true; return false; }
    static void ready(int i) {                  // the graphics driver takes 0.2 to 0.5 s to load: it does so while the window is being built. The hold on the card is let go of at once
        IDXGIFactory1* f = 0; IDXGIAdapter1* a = 0; ID3D11Device* d = 0; ID3D11DeviceContext* c = 0; if (FAILED(CreateDXGIFactory1(__uuidof(IDXGIFactory1), (void**)&f))) return; if (SUCCEEDED(f->EnumAdapters1(i, &a))) { D3D11CreateDevice(a, D3D_DRIVER_TYPE_UNKNOWN, 0, D3D11_CREATE_DEVICE_BGRA_SUPPORT, 0, 0, D3D11_SDK_VERSION, &d, 0, &c); if (c) c->Release(); if (d) d->Release(); a->Release(); } f->Release();
    }
    static void apply() {                       // before the QGuiApplication exists. No real card: Qt's own software drawing, which draws only what changed
        auto all = adapters(); if (!qEnvironmentVariableIsSet("QT_D3D_ADAPTER_INDEX")) { int i = choose(all, screens()); if (i >= 0) qputenv("QT_D3D_ADAPTER_INDEX", QByteArray::number(i)); } if (!qEnvironmentVariableIsSet("QT_QUICK_BACKEND") && !isReal(all, qgetenv("QT_D3D_ADAPTER_INDEX"))) qputenv("QT_QUICK_BACKEND", "software");
        bool ok; int i = qgetenv("QT_D3D_ADAPTER_INDEX").toInt(&ok); if (ok && qgetenv("QT_QUICK_BACKEND") != "software") std::thread([i] { ready(i); }).detach();
    }
};
