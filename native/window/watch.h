// Watching a program the person picked (watch.py: Sessions > "..." > Watch a program). It does not have to be a game, it is asked for each time, and it is saved as a
// session with what the program itself used. The readings are taken by the core's own recorder (native/core/session.h), worked out by History::finish.
#pragma once
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include "engine.h"
#include "history.h"
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wunused-function"
#pragma clang diagnostic ignored "-Wunused-variable"
#pragma clang diagnostic ignored "-Wunused-but-set-variable"
namespace core {
#include "../core/helpers.h"
struct WatchStore {                             // the finished row goes to the window's own analysis instead of the file
    std::function<long long(long long, const Buf&, const Buf&)> keep; std::function<void(long long)> gone;
    long long save(long long id, const char*, double, double, const Buf& s, const Buf& z) { return keep(id, s, z); } void drop(long long id) { gone(id); }
};
#define Store WatchStore
#include "../core/session.h"
#undef Store
}
#pragma clang diagnostic pop

struct ProgramWatch {
    struct Want { DWORD pid = 0; QString exe, name; double since = 0; }; Engine& e; History& h; std::mutex cs; Want want; bool ending = false, looking = false, ready = false; V programs = V::list(); int result = -1; std::atomic<int> gen = 0; std::atomic<bool> busy = false;
    core::Gpu gpu; core::Processor chip; core::WatchStore store; core::Recorder rec; HANDLE held = 0; std::vector<std::pair<double, double>> own; double oldT = 0; QHash<DWORD, quint64> old;
    ProgramWatch(Engine& e_, History& h_) : e(e_), h(h_), rec(e_.fps.f, gpu, chip, store) { rec.look = true; rec.least = 10; store.keep = [this](long long id, const core::Buf& s, const core::Buf& z) { return keep(id, s, z); }; store.gone = [this](long long id) { h.remove({id}); }; }

    // ---- the list to pick from: the process behind every window a person can see, without Windows' own parts and Lmonitor
    static std::vector<DWORD> windows() {
        std::vector<DWORD> out; typedef HRESULT(WINAPI * F)(HWND, DWORD, void*, DWORD); static F ask = (F)(void*)GetProcAddress(LoadLibraryExW(L"dwmapi.dll", 0, LOAD_LIBRARY_SEARCH_SYSTEM32), "DwmGetWindowAttribute");
        EnumWindows([](HWND w, LPARAM p) -> BOOL {
            if (!IsWindowVisible(w) || !GetWindowTextLengthW(w) || GetWindow(w, GW_OWNER) || GetWindowLongW(w, GWL_EXSTYLE) & WS_EX_TOOLWINDOW) return TRUE; int cloaked = 0; if (ask) ask(w, 14, &cloaked, 4); if (cloaked) return TRUE; wchar_t c[64] = L""; GetClassNameW(w, c, 64);
            if (!wcscmp(c, L"ApplicationFrameWindow")) if (HWND in = FindWindowExW(w, 0, L"Windows.UI.Core.CoreWindow", 0)) w = in; DWORD pid = 0; GetWindowThreadProcessId(w, &pid); auto& o = *(std::vector<DWORD>*)p; if (std::find(o.begin(), o.end(), pid) == o.end()) o.push_back(pid); return TRUE; }, (LPARAM)&out); return out;
    }
    static V open(const QSet<DWORD>& skip = {}) {
        V::List out; QSet<QString> seen; for (DWORD pid : windows()) { if (skip.contains(pid) || pid == GetCurrentProcessId()) continue; QString path = Programs::path(pid), exe = Programs::base(path), low = exe.toLower(); if (path.isEmpty() || seen.contains(low) || Programs::shell().contains(low) || low.startsWith("lmonitor") || low == "presentmon.exe") continue; seen.insert(low); Names::learn(low, path); out.push_back(V::map({{"pid", (qint64)pid}, {"exe", exe}, {"name", Names::program(path)}})); }
        std::stable_sort(out.begin(), out.end(), [](const V& a, const V& b) { return a["name"].s().toLower() < b["name"].s().toLower(); }); return V::list(std::move(out));
    }
    void look() { { std::lock_guard g(cs); if (looking) return; looking = true; } ++gen; V l = e.safeActive ? V::list() : open(); std::lock_guard g(cs); programs = l; looking = false; ready = true; ++gen; }      // (on a thread of its own: file names are read)
    bool start(DWORD pid) {
        std::lock_guard g(cs); if (want.pid || e.safeActive) return false; for (auto& x : programs.items()) if (x["pid"].whole() == (qint64)pid) { result = -1; ending = false; old.clear(); oldT = 0; own.clear(); want = {pid, x["exe"].s(), x["name"].s(), wall()}; hold(pid); busy = true; ++gen; return true; } return false;
    }
    void stop() { std::lock_guard g(cs); if (want.pid) { ending = true; ++gen; } }      // the next step (at most 2 s later) saves it
    V view() {
        std::lock_guard g(cs); bool on = want.pid; return V::map({{"on", on}, {"name", want.name}, {"exe", want.exe}, {"ending", ending}, {"since", on ? QDateTime::fromSecsSinceEpoch((qint64)want.since).toString("HH:mm") : QString()}, {"looking", looking}, {"ready", ready}, {"programs", programs}, {"safe", e.safeActive.load()}, {"done", result}});
    }
    void step() {                               // every 2 s
        Want w; bool end; { std::lock_guard g(cs); w = want; end = ending; } if (!w.pid) return; double now = core::epoch();
        if (!rec.pid) { if (end) { over(0); return; } if (e.safeActive) return; wcsncpy(rec.name, W(w.exe), MAX_PATH - 1); wcsncpy(rec.apps.mine, W(w.exe.toLower().left(47)), 47); rec.leftEnd = 0; rec.since = now; rec.begin(w.pid, now); used(w.exe.toLower()); saved = 0; return; }
        if (end || !rec.alive()) { finish(end ? now : rec.lastFrame); return; } if (e.safeActive) return;      // beside a game with anti-cheat nothing is looked at: a hole in the line
        auto n = e.gpu(); auto z = [](int v) { return v < 0 ? NAN : v; }; gpu.use = n.use; gpu.temp = n.temp; gpu.watt = n.watt; gpu.clk = n.clk; gpu.used = n.used; gpu.total = n.total; gpu.hot = n.hot; gpu.heat = z(n.heat); gpu.plim = z(n.plim); snprintf(gpu.name, sizeof gpu.name, "%s", qPrintable(e.gpuName())); double c[3]; if (e.cpu(c)) { chip.temp = c[0]; chip.watt = c[1]; chip.clk = c[2]; } else chip.temp = chip.watt = chip.clk = NAN;
        while ((int)own.size() < rec.n) own.push_back({NAN, NAN}); own.push_back(used(w.exe.toLower())); rec.step();
    }
    void finish(double at) { rec.finish(at); over(saved); }
    // (% of the whole processor, GB of RAM) of the program, all its processes together, as in Task Manager
    std::pair<double, double> used(const QString& exe) {
        double t = steady(), gb = 0, spent = 0, dt = t - oldT; auto all = Programs::usage(); QHash<DWORD, quint64> now; for (auto i = all.begin(); i != all.end(); ++i) if (i->name.toLower() == exe) { now[i.key()] = i->cpu; gb += i->own; auto o = old.find(i.key()); quint64 b = o == old.end() ? 0 : *o; if (i->cpu > b) spent += i->cpu - b; }
        bool first = !oldT; old = now; oldT = t; if (now.isEmpty()) return {NAN, NAN}; gb = py::round(gb / 1073741824.0, 3); if (first || dt < .5) return {NAN, gb}; return {py::round(std::min(100.0, spent / 1e7 / dt / Pc::threads() * 100), 1), gb};
    }
private:
    qint64 saved = 0;
    void hold(DWORD pid) { if (held) CloseHandle(held); held = pid ? CreateMutexW(0, FALSE, W(QString("Local\\LmonitorWatch%1").arg(pid))) : 0; }      // the core must not record it as a game too
    void over(qint64 sid) { std::lock_guard g(cs); want = {}; ending = false; result = (int)sid; hold(0); busy = false; ++gen; }
    long long keep(long long id, const core::Buf& s, const core::Buf& z) {
        bool ok, ok2; V raw = V::parse(QByteArray(s.p, s.n), &ok), c = V::parse(unzipped(QByteArray(z.p, z.n)), &ok2); if (!ok || !ok2) return 0; size_t n = c["t"].size(); V p = V::list(), r = V::list(); xs::C a, b; for (size_t i = 0; i < n; ++i) { auto x = i < own.size() ? own[i] : std::make_pair(double(NAN), double(NAN)); p.push(V::opt(x.first)); r.push(V::opt(x.second)); a.push_back(x.first); b.push_back(x.second); } c.set("p_use", p).set("p_ram", r);
        auto pair = [](const xs::C& v) { double m = xs::avg(v); return V::list({std::isnan(m) ? V() : V(py::round(m, 2)), V::opt(xs::mx(v))}); }; QString name; { std::lock_guard g(cs); name = want.name; } h.learned(raw["game"].s(), name);
        V about = V::map({{"watch", true}, {"prog", V::map({{"cpu", pair(a)}, {"ram", pair(b)}, {"total", py::round(Pc::mem().ullTotalPhys / 1073741824.0, 1)}})}}); V o = h.finish(raw, c, h.every(), false, about); if (!o) return 0; V k = History::clean(c, {"p_use", "p_ram"}); if (o["avg_fps"].none()) for (const char* q : {"fps", "ft_med", "hitch", "frames", "sync", "rfps", "gen", "lat", "jit"}) k.set(q, V::list(V::List(n))); qint64 sid = h.save(id, o, k); saved = sid; ++gen; return sid;
    }
};
