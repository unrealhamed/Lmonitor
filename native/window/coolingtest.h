// The cooling test itself (coolingtest.py): the processor, the graphics card or both are kept busy until their temperature stands still, then two minutes of
// cooling down are recorded. It only reads: no fan, clock, voltage or power limit is ever changed, and the load ends by itself (time, heat, any fault).
#pragma once
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <random>
#include "base.h"
#include "cooling.h"
#include "sys.h"
#include "readers.h"

// The heavy loop: f(loops, data) runs `loops` rounds of 112 256-bit multiply-adds in 14 chains on numbers from `data`, the same 8 KB page as the Python one had
struct FmaKernel {
    static constexpr int CHAINS = 14, ROWS = 8, MUL = 4096, OUT_ = 4160, SIZE = 8192; typedef void (*Fn)(quint64, void*);
    static QByteArray op(int reg, int src, int table, int wide, int pp, int code, int base, int disp) {      // one VEX instruction reg, src, [base + disp32] (base: 2 = rdx, 4 = rsp)
        QByteArray c; c += char(0xC4); c += char((reg >= 8 ? 0 : 0x80) | 0x60 | table); c += char(((~src & 15) << 3) | (wide << 2) | pp); c += char(code); c += char(0x80 | ((reg & 7) << 3) | base); if (base == 4) c += char(0x24); c.append((const char*)&disp, 4); return c;
    }
    static QByteArray code() {
        int room = 0xA8; auto raw = [](std::initializer_list<int> l) { QByteArray b; for (int x : l) b += char(x); return b; }; QByteArray R((const char*)&room, 4), c = raw({0x48, 0x81, 0xEC}) + R; for (int i = 0; i < 10; ++i) c += op(6 + i, 0, 1, 0, 0, 0x11, 4, 16 * i); for (int i = 0; i < CHAINS; ++i) c += op(i, 0, 1, 1, 0, 0x10, 2, 32 * i); c += op(15, 0, 1, 1, 0, 0x10, 2, MUL);
        int top = c.size(); for (int k = 0; k < ROWS * CHAINS; ++k) { int i = k % CHAINS; c += op(i, 15, 2, 1, 1, 0xA8, 2, 32 * (k % 128)); if (k % 4 == 3) c += op(i, 0, 1, 1, 0, 0x11, 2, OUT_ + 32 * ((k / 4) % 64)); }
        c += raw({0x48, 0xFF, 0xC9, 0x0F, 0x85}); int back = top - (int(c.size()) + 4); c.append((const char*)&back, 4); for (int i = 0; i < 10; ++i) c += op(6 + i, 0, 1, 0, 0, 0x10, 4, 16 * i); return c + raw({0x48, 0x81, 0xC4}) + R + raw({0xC5, 0xF8, 0x77, 0xC3});
    }
    static void data(float* f) { std::mt19937 r(1); std::uniform_real_distribution<float> u(-2, 2); memset(f, 0, SIZE); for (int i = 0; i < MUL / 4; ++i) f[i] = u(r); for (int i = 0; i < 8; ++i) f[MUL / 4 + i] = -.97f; }
    static Fn get() {                           // made once; null when the processor has no AVX2
        static Fn fn = [] { if (!IsProcessorFeaturePresent(40)) return Fn(); QByteArray c = code(); void* m = VirtualAlloc(0, 4096, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE); DWORD old; if (!m) return Fn(); memcpy(m, c.constData(), c.size()); if (!VirtualProtect(m, 4096, PAGE_EXECUTE_READ, &old)) return Fn(); FlushInstructionCache(GetCurrentProcess(), m, c.size()); return Fn(m); }(); return fn;
    }
};

struct Load { std::atomic<double> ease = 1; virtual ~Load() {} virtual void start(double limit) = 0; virtual void stop() = 0; virtual bool running() = 0; };

struct CpuWork : Load {                         // one thread per logical processor; never longer than `limit` seconds
    static constexpr double LEAST = .05; struct St { std::atomic<bool> stop = false; std::atomic<int> left = 0; }; std::shared_ptr<St> st; ~CpuWork() { stop(); }
    bool running() override { return st && st->left > 0; }
    void start(double limit) override {
        stop(); st = std::make_shared<St>(); double end = steady() + limit; auto fn = FmaKernel::get(); int n = Pc::threads(); st->left = n;
        for (int i = 0; i < n; ++i) std::thread([this, s = st, end, fn, i] {
            // only processor time nobody else wants, but at full speed: Windows may run quiet threads in its efficiency mode
            ULONG full[3] = {1, 1, 0}; static auto info = (BOOL(WINAPI*)(HANDLE, int, void*, DWORD))(void*)GetProcAddress(GetModuleHandleW(L"kernel32"), "SetThreadInformation"); if (info) info(GetCurrentThread(), 3, full, sizeof full); SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_IDLE); HANDLE nap = CreateWaitableTimerExW(0, 0, 2, TIMER_ALL_ACCESS); std::mt19937 r(i + 7); std::uniform_real_distribution<double> u(.6, 1.4);
            constexpr int BUF = 1 << 24; void* buf = VirtualAlloc(0, fn ? FmaKernel::SIZE : BUF, MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE); if (fn && buf) FmaKernel::data((float*)buf); auto crc = (DWORD(NTAPI*)(DWORD, const void*, DWORD))(void*)GetProcAddress(GetModuleHandleW(L"ntdll"), "RtlComputeCrc32");
            while (buf && !s->stop && steady() < end) {
                double t = steady(), e = ease; if (fn) fn(e >= 1 ? 800000 : 20000, buf); else crc(0, buf, e >= 1 ? BUF : BUF / 40);      // pieces of 1 ms: an even warmth
                if (e < 1) { LARGE_INTEGER w; w.QuadPart = -std::max<qint64>(1, qint64(1e7 * std::min(.1, (steady() - t) * (1 / std::max(LEAST, e) - 1) * u(r)))); if (nap && SetWaitableTimer(nap, &w, 0, 0, 0, FALSE)) WaitForSingleObject(nap, 200); else Sleep(1); }
            }
            if (buf) VirtualFree(buf, 0, MEM_RELEASE); if (nap) CloseHandle(nap); --s->left;
        }).detach();
    }
    void stop() override { if (!st) return; st->stop = true; double end = steady() + 2; while (st->left > 0 && steady() < end) Sleep(2); }      // (`this` lives as long as the program)
};
struct GpuWork : Load {                         // Lmonitor's own small window in a process of its own (--gpu-load); it ends itself after `limit` seconds or when Lmonitor is gone
    HANDLE proc = 0; std::mutex cs; ~GpuWork() { stop(); } bool running() override { std::lock_guard g(cs); return proc && WaitForSingleObject(proc, 0) == WAIT_TIMEOUT; }
    void start(double limit) override {
        stop(); std::lock_guard g(cs); wchar_t exe[MAX_PATH]; GetModuleFileNameW(0, exe, MAX_PATH); std::wstring cmd = L"\"" + std::wstring(exe) + L"\" --gpu-load " + std::to_wstring((int)limit) + L" " + std::to_wstring(GetCurrentProcessId()); STARTUPINFOW si = {sizeof si}; PROCESS_INFORMATION pi;
        if (!CreateProcessW(exe, cmd.data(), 0, 0, FALSE, CREATE_NO_WINDOW | ABOVE_NORMAL_PRIORITY_CLASS, 0, 0, &si, &pi)) throw std::runtime_error("the graphics window did not start"); CloseHandle(pi.hThread); proc = pi.hProcess;
    }
    void stop() override { std::lock_guard g(cs); if (!proc) return; if (WaitForSingleObject(proc, 0) == WAIT_TIMEOUT) { TerminateProcess(proc, 1); WaitForSingleObject(proc, 3000); } CloseHandle(proc); proc = 0; }
};

struct CoolingTest {
    typedef CoolingSmart Sm; typedef CoolingMarks Mk; typedef cool::Row Row; typedef cool::Rows Rows;
    static constexpr double DURATION = 300, ENDLESS = 86400, CPU_STOP = 95, GPU_STOP = 90, TARGET = 89, START = .1, HOT_FOR = 3, CPU_MAX = 100, BURST = 30, SPOT_STOP = 105, SPOT_GAP = 20, LOST = 10, GPU_START = 30, GPU_MIN = 40, GAP = 30; static constexpr int HELD_SCORE = 45, KEEP = 30, LINE = 80;
    QString path; Load &load, &gpuLoad; std::function<double()> when = wall, clock = steady; mutable std::recursive_mutex cs, file;      // cs: the running test; file: the saved ones (read, changed and written back by one at a time)
    QString state = "idle", kind = "cpu", name, phase, reason; double t0 = 0, hotAt = NAN, steady_ = NAN; bool smart = false, cooldown = false, ending = false, endless = false; V cond, tags = V::list(), marks = V::list(), limits = V::map(), result; Rows rows, cooled; double seen[2] = {NAN, NAN}; std::atomic<int> gen = 0;
    typedef std::lock_guard<std::recursive_mutex> Lock;
    CoolingTest(Load& l, Load& g, const QString& p) : path(p), load(l), gpuLoad(g) {}
    bool running() const { Lock g(cs); return state == "running"; }
    std::vector<Load*> loads() { std::vector<Load*> l; if (cool::on(kind, "gpu")) l.push_back(&gpuLoad); if (cool::on(kind, "cpu")) l.push_back(&load); return l; }

    bool start(const QString& name_, const QString& kind_ = "cpu", bool endless_ = false, bool smart_ = false, const V& cond_ = {}, const V& tags_ = V::list(), double now = NAN) {
        {
            Lock g(cs); if (state == "running") return false; kind = QStringList{"cpu", "gpu", "both"}.contains(kind_) ? kind_ : "cpu"; endless = endless_; smart = smart_ && !endless; cond = cond_; cooldown = smart || (endless && !cond.none()); tags = V::list(); for (auto& t : tags_.items()) if (Sm::tags().contains(t.s())) tags.push(t);
            phase = "warm"; cooled.clear(); steady_ = NAN; ending = true; seen[0] = seen[1] = NAN; name = py::cut(name_.trimmed(), 40); t0 = cool::ok(now) ? now : clock(); rows.clear(); marks = V::list(); reason.clear(); result = {}; hotAt = NAN; load.ease = START; state = "running"; ++gen;      // ending: a reading before every load is on must not end the test and leave one behind
        }
        try { for (auto l : loads()) l->start(endless ? ENDLESS : limit() + 5); } catch (const std::exception& e) { Log::error("cooling test load", QString(e.what())); { Lock g(cs); ending = false; } end("error"); return false; } Lock g(cs); ending = false; return true;
    }
    double limit() const { return endless ? ENDLESS : smart ? Sm::MAX : DURATION; }
    double afterMark() const { double t = 0; for (auto& m : marks.items()) if (!m["auto"]) t = std::max(t, m["at"].num() + Mk::AFTER); return t; }
    std::pair<double, bool> left() const {      // (s still to go, true when that is the most it can take); NAN while it has no end
        double s = rows.empty() ? 0 : rows.back()[0]; if (phase == "cool") return {std::max(0.0, Sm::COOL - (cooled.empty() ? 0 : cooled.back()[0] - s)), false}; double after = cooldown ? Sm::COOL : 0; if (endless) return {NAN, false};
        if (smart && phase == "steady") return {std::max(0.0, std::min(limit(), std::max({Sm::MIN, steady_ + Sm::HOLD, afterMark()})) - s) + after, false}; return {std::max(0.0, limit() - s) + after, smart};
    }

    // ---- marks
    static int byHand(const V& marks) { int n = 0; for (auto& m : marks.items()) n += !m["auto"]; return n; } static QString clip(const QString& s) { return py::cut(s.trimmed(), Mk::NAME); }
    double mark(const QString& name_ = "", double at = NAN) {
        Lock g(cs); if (state != "running" || rows.empty() || byHand(marks) >= Mk::MOST) return NAN; double best = cooled.empty() ? rows.back()[0] : cooled.back()[0]; if (cool::ok(at)) { best = rows[0][0]; for (auto* l : {&rows, &cooled}) for (auto& r : *l) if (std::fabs(r[0] - at) < std::fabs(best - at)) best = r[0]; }
        for (auto& m : marks.items()) if (m["at"].num() == best) return best; marks.push(V::map({{"at", best}, {"auto", false}, {"name", clip(name_)}})); Mk::sort(marks); ++gen; return best;
    }
    void markAdd(double w, double at, const QString& nm = "") {
        if (!w && running()) { mark(nm, at); return; }
        marksOf(w, [&](V& x) { V ms = x["marks"].isList() ? x["marks"] : V::list(); if (byHand(ms) >= Mk::MOST) return; for (auto& m : ms.items()) if (std::fabs(m["at"].num() - at) < 1) return; V n = Mk::later(x, CoolingView::rowsOf(x["line"]), py::round(at, 1), clip(nm), ms); ms.push(n); Mk::sort(ms); x.set("marks", ms); });
    }
    void markEdit(double w, double at, const V& nm = {}) {      // names a mark (none: takes it away). w: the saved test; 0: the running or just finished one
        auto edit = [&](const V& ms) { V o = V::list(); for (auto m : ms.items()) if (m["at"].num() != at) o.push(m); else if (!nm.none()) o.push(m.set("name", clip(nm.s()))); return o; }; { Lock g(cs); if (!w && state == "running") { marks = edit(marks); ++gen; return; } } marksOf(w, [&](V& x) { x.set("marks", edit(x["marks"])); });
    }
    void marksOf(double w, const std::function<void(V&)>& change) {
        Lock f(file); { Lock g(cs); if (!w) w = result["when"].num(0); } bool ok; V items = read(ok); if (!ok) { Log::error("cooling test mark", QString("not read or not saved")); return; } auto each = [&](V& x) { if (x["when"].num(NAN) != w) return; change(x); if (x["rel"] && !x["score"].none()) x.set("rel", rel(x)); };
        V::List l = items.items(); for (auto& x : l) each(x); { Lock g(cs); if (result) each(result); ++gen; } write(V::list(std::move(l)), "cooling test mark");
    }
    void stop(const QString& why = "user") {
        bool cooling, full; { Lock g(cs); if (state != "running") return; cooling = phase == "cool"; full = endless && why == "user" && !rows.empty() && rows.back()[0] >= DURATION; } if (cooling) finish(""); else end(full ? "" : why);      // the load is over: the result counts, the cool-down does not
    }
    double secs() const { Lock g(cs); return state == "running" ? std::max(0.0, clock() - t0) : 0; }

    // ---- one reading while the test runs. fans: (name, speed); heat: -1 = not told
    void tick(const V& snap, const std::vector<std::pair<QString, double>>& fans = {}, int heat = -1, double now = NAN) {
        QString why; bool over = false, fin = false; {
            Lock g(cs); if (state != "running" || ending) return; double s = (cool::ok(now) ? now : clock()) - t0; const Row* last = !cooled.empty() ? &cooled.back() : !rows.empty() ? &rows.back() : 0;
            if (last && s - (*last)[0] > GAP) { if (phase == "cool") { cooled.clear(); fin = true; } else { over = true; why = "error"; } }      // the PC slept: the minutes in between were never measured
            else {
                Row r; const char* K[] = {0, "c_temp", "c_clk", "c_pow", "c_use", "g_temp", 0, 0, "g_clk", "g_pow", "g_use", "g_hot"}; for (int i = 0; i < 12; ++i) r[i] = K[i] ? cool::num(snap, K[i]) : NAN; r[0] = py::round(s, 1); r[7] = heat < 0 ? NAN : heat; r[13] = r[14] = NAN; for (auto& [n, v] : fans) { r[6] = std::fmax(r[6], v); if (n.startsWith("CPU")) r[13] = std::fmax(r[13], v); if (n.startsWith("GPU")) r[14] = std::fmax(r[14], v); }
                double ct = r[1], gt = r[5], hot = r[11]; ++gen; if (phase == "cool") { r[12] = 0; cooled.push_back(r); fin = s - rows.back()[0] >= Sm::COOL; }
                else {
                    r[12] = kind == "gpu" ? 1 : load.ease.load(); rows.push_back(r); if (cool::ok(ct)) seen[0] = s; if (cool::ok(gt)) seen[1] = s; bool lost = false; for (int k : {0, 1}) lost = lost || (cool::on(kind, k ? "gpu" : "cpu") && s - (cool::ok(seen[k]) ? seen[k] : 0) >= LOST); if (kind != "gpu") ease(ct);
                    if (rows.size() % 5 == 0) Mk::addAuto(marks, Rows(rows.end() - std::min<size_t>(150, rows.size()), rows.end()), kind); bool h = ct >= CPU_STOP; hotAt = !h ? NAN : cool::ok(hotAt) ? hotAt : s; auto out = [&](const char* w) { over = true; why = w; };
                    if (h && (kind == "gpu" || (ct >= CPU_MAX && s > hotAt) || s - hotAt >= HOT_FOR)) out("cpu_hot"); else if (gt >= GPU_STOP) out("gpu_hot"); else if (kind != "cpu" && hot >= SPOT_STOP) out("spot_hot"); else if (lost) out("no_sensor"); else if (s >= limit() || settled(s)) out(""); else if ([&] { for (auto l : loads()) if (!l->running()) return true; return false; }()) out("error");
                    else if (kind != "cpu" && s >= GPU_START) { int n = 0; double top = -1; for (auto& q : rows) if (q[0] >= s - 10 && cool::ok(q[10])) { ++n; top = std::max(top, q[10]); } if (n >= 5 && top < GPU_MIN) out("gpu_idle"); }      // never a score for a card that was not loaded
                }
            }
        }
        if (over) end(why); else if (fin) finish("");
    }
    void ease(double ct) {                      // a little more every second while the last readings are under TARGET on average, less over it
        cool::Nums l; for (size_t i = rows.size() > 4 ? rows.size() - 4 : 0; i < rows.size(); ++i) if (cool::ok(rows[i][1])) l.push_back(rows[i][1]); double e = load.ease; e += l.empty() ? .03 : std::max(-.06, std::min(.03, (TARGET - xs::avg(l)) * .002));
        if (std::isnan(ct)) e = std::min(e, load.ease.load()); else if (ct >= CPU_STOP) e = std::isnan(hotAt) ? e * .8 : CpuWork::LEAST; load.ease = py::round(std::max(CpuWork::LEAST, std::min(1.0, e)), 3);
    }
    bool settled(double s) {
        std::vector<int> cols; if (cool::on(kind, "cpu")) cols.push_back(1); if (cool::on(kind, "gpu")) cols.push_back(5); double top = NAN; for (int c : cols) { double x = Sm::slope(rows, c, s, 30); if (cool::ok(x)) { x = std::fabs(x) - Sm::noise(rows, c, s, 30); top = std::isnan(top) ? x : std::max(top, x); } }
        if (s >= 45 && top < 3 * Sm::SLOPE) { if (std::isnan(steady_)) steady_ = s; } else if (cool::ok(steady_) && top > 8 * Sm::SLOPE) steady_ = NAN; phase = cool::ok(steady_) ? "steady" : "warm"; return smart && s >= std::max(Sm::MIN, afterMark()) && cool::ok(steady_) && s - steady_ >= Sm::HOLD && Sm::plateau(rows, cols);
    }
    void end(const QString& why) {              // the load ends. A full test then cools down; every other end is the end
        { Lock g(cs); if (ending || state != "running") return; ending = true; } for (Load* l : {&load, &gpuLoad}) l->stop(); { Lock g(cs); if (why.isEmpty() && cooldown && !rows.empty()) { phase = "cool"; ending = false; ++gen; return; } } finish(why);
    }
    void finish(const QString& why) {
        V r; { Lock g(cs); if (state != "running") return; reason = why; r = summarize(name, rows, why, kind, smart, when()); r.set("endless", endless); if (kind != "cpu") r.set("gload", Sm::GPU_LOAD); if (!cond.none()) more(r); result = r; state = why.isEmpty() ? "done" : "stopped"; ++gen; } if (!r["score"].none()) save(r);
    }
    static V cut(const Rows& rows, int k) { V l = V::list(); for (auto& r : rows) l.push(cool::r1(r[k])); return l; }
    static Rows thin(const Rows& rows, size_t most) { size_t step = std::max<size_t>(1, (rows.size() + most - 1) / most); Rows o; for (size_t i = 0; i < rows.size(); i += step) o.push_back(rows[i]); if (!rows.empty() && (rows.size() - 1) % step) o.push_back(rows.back()); return o; }
    void more(V& r) {                           // conditions, tags, limits, fans, recovery, a small chart, its score
        bool g = !strcmp(Sm::main(r).part, "gpu"); bool full = r["reason"].s().isEmpty(); V lim = full ? Sm::limits(rows, kind) : V::list(); r.set("smart", smart).set("cond", cond).set("tags", tags).set("fan", Sm::fans(rows)).set("limits", lim).set("recovery", rows.empty() ? V() : Sm::recovery(rows, cooled, cool::num(cond["idle"], g ? "g" : "c"), g ? 5 : 1));
        if (lim.size()) { bool h = false; for (auto& x : lim.items()) h = h || !x["cause"].is("power"); r.set("throttled", h); } r.set("marks", Mk::done(marks, rows, kind)); Rows all = rows; all.insert(all.end(), cooled.begin(), cooled.end()); r.set("chart", CoolingView::facts(rows, kind, steady_, true, limits)); Rows kept = thin(all, LINE); V none = V::list(); bool c = kind != "gpu", G = kind != "cpu";
        r.set("line", V::map({{"c", c ? cut(kept, 1) : none}, {"g", G ? cut(kept, 5) : none}, {"t", cut(kept, 0)}, {"clk", cut(kept, 2)}, {"pow", cut(kept, 3)}, {"gclk", cut(kept, 8)}, {"gpow", cut(kept, 9)}, {"fan", cut(kept, 6)}, {"cfan", cut(kept, 13)}, {"gfan", cut(kept, 14)}, {"hot", G ? cut(kept, 11) : none}, {"steady", V::opt(steady_)}, {"span", all.empty() ? V(0) : V(all.back()[0])}, {"load", rows.empty() ? V(0) : V(rows.back()[0])}}));
        if (full && !r["score"].none()) r.set("rel", rel(r));
    }
    V rel(const V& r) const {                   // how it stands to this PC's first test like it
        if (Sm::changed(r)) return V::map({{"score", 100}, {"first", false}, {"changed", true}, {"kind", cool::kindOf(r)}, {"base_when", V()}, {"parts", V::list()}}); V every = all(), base; for (auto& x : every.items()) if (x["when"].num(0) < r["when"].num(0) && !x["score"].none() && !x["reason"] && Sm::similar(x, r) && (!base || x["when"].num() < base["when"].num())) base = x;
        V o = Sm::relative(r, base); if (o["first"]) for (auto& x : every.items()) if (x["kind"] == r["kind"] && !x["reason"] && !Sm::sameLoad(x, r)) { o.set("renewed", true); break; } return o;
    }

    // ---- the result
    struct Part { double max, end, c0, c1, pow, powMax, drop = NAN; int score = -1; };
    static Part part(const Rows& rows, double secs, int ti, int ci, int pi, double cool_, double at = 0) {
        Part p; p.max = xs::mx(Sm::col(rows, ti, 0, 1e9)); p.end = Sm::over(rows, ti, secs - 60, 1e9); p.c0 = Sm::over(rows, ci, at + 5, at + 35); p.c1 = Sm::over(rows, ci, secs - 60, 1e9); p.pow = Sm::over(rows, pi, secs - 60, 1e9); p.powMax = xs::mx(Sm::col(rows, pi, 0, 1e9)); if (Mk::nz(p.c0, p.c1)) p.drop = std::max(0.0, (p.c0 - p.c1) / p.c0 * 100);
        if (cool::ok(p.max)) { double hot = cool::ok(p.end) ? p.end : p.max, d = hot >= cool_ + 10 && cool::ok(p.drop) ? p.drop : 0; p.score = cool::whole(std::max(0.0, std::min(100.0, 100 - std::max(0.0, hot - cool_) * 2.5 - d * 1.5))); } return p;      // a clock that falls while the part is cool is the maker's power limit, not the cooling
    }
    static const char* words(int s) { return s >= 80 ? "good" : s >= 60 ? "ok" : s >= 40 ? "hot" : "attention"; }
    static V summarize(const QString& name, const Rows& rows, const QString& reason, const QString& kind, bool full, double when) {
        double secs = rows.empty() ? 0 : rows.back()[0]; Part c = part(rows, secs, 1, 2, 3, 70, Sm::fullFrom(rows)), g = part(rows, secs, 5, 8, 9, 75); double fan = NAN, spot = NAN; bool heat = false; cool::Nums gaps; for (auto& r : rows) { fan = std::fmax(fan, r[6]); spot = std::fmax(spot, r[11]); heat = heat || r[7] == 1; if (cool::ok(r[11]) && cool::ok(r[5]) && r[0] >= secs - 60) gaps.push_back(r[11] - r[5]); } double gap = xs::avg(gaps); if (g.score >= 0 && gap > SPOT_GAP) g.score = cool::whole(std::max(0.0, g.score - (gap - SPOT_GAP) * 2));
        auto o = [](double v) { return V::opt(v); }; V out = V::map({{"name", name}, {"kind", kind}, {"when", when}, {"secs", cool::whole(secs)}, {"reason", reason}, {"cpu_max", o(c.max)}, {"cpu_end", o(c.end)}, {"clk_start", o(c.c0)}, {"clk_end", o(c.c1)}, {"clk_drop", o(c.drop)}, {"pow_avg", o(c.pow)}, {"pow_max", o(c.powMax)}, {"gpu_max", o(g.max)}, {"gpu_end", o(g.end)}, {"gclk_start", o(g.c0)}, {"gclk_end", o(g.c1)}, {"gclk_drop", o(g.drop)}, {"gpow_avg", o(g.pow)}, {"gpow_max", o(g.powMax)}, {"spot_max", o(spot)}, {"spot_gap", o(gap)}, {"fan_max", o(fan)}, {"gpu_heat", heat}, {"throttled", V()}, {"score", V()}, {"cpu_score", V()}, {"gpu_score", V()}, {"verdict", ""}});
        bool cpu = cool::on(kind, "cpu"), gpu = cool::on(kind, "gpu"), held = cpu && !rows.empty() && Sm::held(rows); out.set("held", held); if (held && c.score >= 0) c.score = std::min(c.score, HELD_SCORE); auto say = [&](const char* v) { return out.set("verdict", v); }; auto bad = [&](const char* k, const char* v) { return out.set("score", 0).set(k, 0).set("verdict", v).set("throttled", true); };
        if (rows.empty() || reason == "user" || reason == "closed" || reason == "error") return say(reason == "error" ? "error" : "stopped"); if (reason == "no_sensor") { bool mine = cpu && std::isnan(rows.back()[1]); bool never = std::isnan((mine ? c : g).max); return say(mine ? (never ? "no_temp" : "temp_lost") : never ? "g_no_temp" : "g_temp_lost"); }
        if (cpu && std::isnan(c.max) && (!gpu || std::isnan(g.max))) return say("no_temp"); if (gpu && !cpu && std::isnan(g.max)) return say("g_no_temp"); if (reason == "cpu_hot" && secs < BURST) return say("burst"); if (reason == "cpu_hot") return bad("cpu_score", "too_hot"); if (reason == "spot_hot") return bad("gpu_score", "g_spot_hot"); if (reason == "gpu_hot") return bad("gpu_score", "g_too_hot"); if (reason == "gpu_idle") return say("g_idle"); if (!reason.isEmpty() || (!full && secs < DURATION - 5)) return say("stopped");
        int score = 1000; QString pre; if (cpu && c.score >= 0) { out.set("cpu_score", c.score); score = c.score; } if (gpu && g.score >= 0) { out.set("gpu_score", g.score); if (g.score < score) { score = g.score; pre = "g_"; } } double hot = cool::ok(c.end) ? c.end : c.max; return out.set("throttled", held || (cpu && hot >= 85 && c.drop >= 10) || (gpu && heat)).set("score", score).set("verdict", pre + words(score));
    }

    // ---- the saved tests. ok = false when the file is there but cannot be read: a list that was not read is never written back
    V read(bool& ok) const {
        ok = true; if (!QFileInfo::exists(path)) return V::list(); QFile f(path); ok = f.open(QIODevice::ReadOnly); V v; if (ok) v = V::parse(f.readAll(), &ok); ok = ok && v.isList(); V o = V::list(); if (!ok) return o;
        for (auto x : v.items()) if (x.isMap() && x.has("name")) { if (x["reason"].is("cpu_hot") && x["secs"].num(0) < BURST) x.set("score", V()).set("cpu_score", V()).set("throttled", V()).set("verdict", "burst"); o.push(x); } return o;
    }
    V all() const { Lock f(file); bool ok; return read(ok); } void copy(const char* to) { if (!QFileInfo::exists(path)) return; QString t = QFileInfo(path).path() + "/" + to; QFile::remove(t); if (!QFile::copy(path, t)) Log::error("cooling test copy", QString("not read or not saved")); } void write(const V& l, const char* what) { if (!writeFile(path, l.json())) Log::error(what, QString("not saved")); }
    void save(const V& r) {
        Lock f(file); bool ok; V items = read(ok); if (!ok) { QFile q(path); if (!q.open(QIODevice::ReadOnly)) { Log::error("cooling test save", QString("not read or not saved")); return; } q.close(); copy("cooling_tests.damaged.json"); items = V::list(); } items.push(r); V::List l = items.items(), old, o; size_t n = l.size() > (size_t)KEEP ? l.size() - KEEP : 0; for (size_t i = 0; i < n; ++i) if (l[i]["rel"]["first"]) old.push_back(l[i]); if (old.size() > (size_t)KEEP) old.erase(old.begin(), old.end() - KEEP); old.insert(old.end(), l.begin() + n, l.end()); write(V::list(std::move(old)), "cooling test save");
    }
    void remove(const V& w) { Lock f(file); V gone = w.isList() ? w : V::list({w}); bool ok; V items = read(ok), o = V::list(); if (!ok) { Log::error("cooling test delete", QString("not read or not saved")); return; } for (auto& x : items.items()) { bool g = false; for (auto& y : gone.items()) g = g || (x["when"].isNum() && y.isNum() && x["when"].num() == y.num()); if (!g) o.push(x); } copy("cooling_tests.bak.json"); write(o, "cooling test delete"); ++gen; }
    void tag(double w, const QString& t) {
        if (!Sm::tags().contains(t)) return; Lock f(file); bool ok; V items = read(ok); if (!ok) { Log::error("cooling test tag", QString("not read or not saved")); return; } auto each = [&](V& x) { if (x["when"].num(NAN) != w) return; V l = V::list(); bool had = false; for (auto& y : x["tags"].items()) if (y.is(t)) had = true; else l.push(y); if (!had) l.push(t); x.set("tags", l); }; V::List l = items.items(); for (auto& x : l) each(x); { Lock g(cs); if (result) each(result); ++gen; } write(V::list(std::move(l)), "cooling test tag");
    }
    V find(double w) const { for (auto& x : all().items()) if (x["when"].num(NAN) == w) return x; return {}; }

    // ---- two to four saved tests over each other, all from their start
    static V overlay(const V::List& tests, int points = 180) {
        size_t N = tests.size(); V::List lines; cool::Nums ends; for (auto& x : tests) { V l = x["line"].isMap() ? x["line"] : V::map(); double e = l["t"].size() ? l["t"].items().back().num(0) : 0; if (!e) e = l["span"].num(0); if (!e) e = x["secs"].num(0); lines.push_back(l); ends.push_back(e); } double secs = *std::max_element(ends.begin(), ends.end()); if (*std::min_element(ends.begin(), ends.end()) <= 0) return {};
        auto even = [&](size_t i, const char* key) -> V {
            V vv = lines[i][key]; auto& v = vv.items(); bool any = false; for (auto& y : v) any = any || !y.none(); if (v.size() < 2 || !any) return {}; cool::Nums t; V tv = lines[i]["t"]; for (auto& y : tv.items()) t.push_back(y.num()); if (t.size() != v.size()) { t.clear(); for (size_t k = 0; k < v.size(); ++k) t.push_back(ends[i] * k / (v.size() - 1)); } V o = V::list(); size_t k = 0;
            for (int n = 0; n < points; ++n) { double at = secs * n / (points - 1); while (k + 2 < t.size() && t[k + 1] < at) ++k; double gap = t[k + 1] - t[k]; if (at > t.back() + 1e-6 || v[k].none() || v[k + 1].none() || gap <= 0) o.push(V()); else { double p = v[k].num(), q = v[k + 1].num(); o.push(py::round(p + (q - p) * std::max(0.0, std::min(1.0, (at - t[k]) / gap)), 1)); } } return o;
        };
        QStringList both; for (const char* p : {"cpu", "gpu"}) { bool a = true; for (auto& x : tests) a = a && cool::on(cool::kindOf(x), p); if (a) both << p; } V charts = V::list(); auto add = [&](const char* kind, const QString& part, const char* key) { V l = V::list(); bool any = false; int none = -1; for (size_t i = 0; i < N; ++i) { V e = even(i, key); any = any || e; if (!e && none < 0) none = (int)i; l.push(e ? e : V::list()); } if (any) charts.push(V::map({{"kind", kind}, {"part", part}, {"lines", l}, {"none", none}})); };
        for (auto [p, a, b, c] : {std::tuple("cpu", "c", "clk", "pow"), std::tuple("gpu", "g", "gclk", "gpow")}) if (both.contains(p)) { add("temp", p, a); add("clk", p, b); add("pow", p, c); }
        bool named = true; for (auto& l : lines) for (const char* k : {"cfan", "gfan"}) { bool any = false; for (auto& y : l[k].items()) any = any || !y.none(); named = named && any; } if (both.size() && named) { for (auto [p, k] : {std::pair("cpu", "cfan"), std::pair("gpu", "gfan")}) if (both.contains(p)) add("fan", p, k); } else if (both.size()) add("fan", "any", "fan"); if (!charts.size()) return {};
        V spot = V::list(), parts = V::list(); if (both.contains("gpu")) for (size_t i = 0; i < N; ++i) { V e = even(i, "hot"); spot.push(e ? e : V::list()); } for (auto& p : both) parts.push(p); return V::map({{"spot", spot}, {"secs", secs}, {"parts", parts}, {"charts", charts}});
    }
    V previous(const V& r) const {              // the saved test before it: only like with like
        V out; double w = r["when"].num(0); V every = all(); if (r["cond"]) { for (auto& x : every.items()) if (x["when"].num(0) < w && !x["score"].none() && !x["reason"] && Sm::similar(x, r) && (!out || x["when"].num() > out["when"].num())) out = x; return out; }
        auto kd = [](const V& x) { return x.has("kind") ? x["kind"] : V("cpu"); }; for (auto& x : every.items()) if (!x["reason"] && kd(x) == kd(r) && bool(x["endless"]) == bool(r["endless"]) && Sm::sameLoad(x, r) && !(x["when"] == r["when"]) && x["when"].num(0) < w) out = x; return out;
    }
};

// ---- what the page, Home and the share card show of it (Backend.tools_cooling ... cooling_saved)
struct CoolingPage {
    typedef CoolingSmart Sm; CoolingTest& t; CoolingPage(CoolingTest& c) : t(c) {} std::function<double()> fanFull = [] { return 6000.0; }; std::function<QString()> cpu = [] { return QString(); }, gpu = cpu; std::function<bool()> laptop = [] { return false; };
    static V relOf(const V& x, const V& items) {      // against its baseline by today's rule, with `vs`: how it stands in plain words
        V rel = x["rel"]; if (rel && Sm::changed(x)) rel.set("changed", true); if (!rel || x["reason"]) return {}; V base; if (!rel["first"]) for (auto& i : items.items()) if (i["when"] == rel["base_when"] && !i["reason"]) { base = i; break; } if (!base.none()) rel = Sm::relative(x, base); rel.set("kind", cool::kindOf(x)); rel.set("vs", Sm::standing(rel)); return rel;
    }
    static V item(V x, const V& items) {
        static const QRegularExpression AUTO("^\\d{4}-\\d\\d-\\d\\d \\d\\d:\\d\\d$"); if (!x.has("kind")) x.set("kind", "cpu"); if (AUTO.match(x["name"].s()).hasMatch()) x.set("name", ""); x.set("rel", relOf(x, items)); if (Sm::uneven({x}).size()) { V l = V::list(); for (auto& v : x["limits"].items()) if (!(v["part"].is("gpu") && v["cause"].is("power"))) l.push(v); x.set("limits", l); }
        V l = V::list(); for (auto& v : x["limits"].items()) l.push(Sm::limitText(v)); x.set("limit_texts", l); V m = CoolingMarks::view(x["marks"]); x.set("marks", m); V tp = x["cond"] && !x["score"].none() ? Sm::tips(x) : V::list(); return x.set("tips", tp);
    }
    V saved() { std::lock_guard g(cs); QFileInfo f(t.path); qint64 a = f.exists() ? f.lastModified().toMSecsSinceEpoch() : -1, b = f.size(); if (a < 0 || a != at || b != size) { V every = t.all(), o = V::list(); auto& l = every.items(); for (size_t i = l.size(); i--;) { V x = item(l[i], every); x.del("line"); x.del("chart"); o.push(x); } at = a; size = b; list = o; } return list; }
    V last() {                                  // the newest saved test for Home; none without a test
        std::lock_guard g(cs); QFileInfo f(t.path); if (!f.exists()) return {}; qint64 a = f.lastModified().toMSecsSinceEpoch(); if (a != lastAt) { V every = t.all(), x; for (auto& v : every.items()) if (x.none() || v["when"].num(0) > x["when"].num(0)) x = v; lastV = x.none() ? V() : V::map({{"when", x["when"]}, {"kind", cool::kindOf(x)}, {"vs", relOf(x, every)["vs"]}}); lastAt = a; } return lastV;
    }
    V compare(const std::vector<double>& ws) {
        std::set<double> s(ws.begin(), ws.end()); if (s.size() < 2 || s.size() > 4) return V::map(); V every = t.all(); V::List tests; for (double w : s) { V x; for (auto& i : every.items()) if (i["when"].num(NAN) == w) x = i; if (x.none()) return V::map(); QString k = cool::kindOf(x); if (tests.size() && s.size() > 2 && k != cool::kindOf(tests[0])) return V::map(); tests.push_back(x); }
        for (auto& x : tests) { QString k = cool::kindOf(x); if (k == "gpu") for (const char* q : {"cpu_end", "clk_end", "pow_avg"}) x.set(q, V()); if (k == "cpu") for (const char* q : {"gpu_end", "gclk_end", "spot_max", "gpow_avg"}) x.set(q, V()); }
        V warn = tests.size() > 2 ? Sm::differsMany(tests) : Sm::differs(tests[0], tests[1]); for (auto& u : Sm::uneven(tests).items()) warn.push(u); V chart = CoolingTest::overlay(tests); if (tests.size() > 2) { V l = V::list(); for (auto& x : tests) l.push(item(x, every)); return V::map({{"items", l}, {"warn", warn}, {"chart", CoolingWhy::many(chart, tests)}, {"verdict", Sm::best(tests, !warn)}}); }
        return V::map({{"a", item(tests[0], every)}, {"b", item(tests[1], every)}, {"warn", warn}, {"chart", CoolingWhy::add(chart, tests[0], tests[1])}, {"verdict", Sm::verdict(tests[0], tests[1], !warn)}});
    }
    V card(double w, const QString& pc, const QString& link) { V x = t.find(w); if (x.none()) return V::map(); V v = table()["cooling"][x["verdict"].s()], o = item(x, t.all()); return o.set("title", v ? v[0] : V("")).set("cpu", cpu()).set("gpu", gpu()).set("pc", pc).set("link", link); }
    static V tabs(const V& res, const V& line) {      // an older one: from its kept chart and its result
        V f = res["chart"]; if (!f) {
            auto rows = CoolingView::rowsOf(line); if (rows.size() < 2) return V::map(); f = CoolingView::facts(rows, cool::kindOf(res), NAN, true); f.set("held", bool(res["held"])); V ps = f["parts"]; static const char *A[] = {"max", "avg", "clk0", "clk", "drop", "pow", "pow_max"}, *C[] = {"cpu_max", "cpu_end", "clk_start", "clk_end", "clk_drop", "pow_avg", "pow_max"}, *G[] = {"gpu_max", "gpu_end", "gclk_start", "gclk_end", "gclk_drop", "gpow_avg", "gpow_max"};
            for (const char* k : {"cpu", "gpu"}) if (ps.has(k)) { V p = ps[k]; for (int i = 0; i < 7; ++i) p.set(A[i], res[k[0] == 'c' ? C[i] : G[i]]); ps.set(k, p); } f.set("parts", ps);
        } return CoolingView::tabs(f);
    }
    static QStringList words(const V& r) {      // the two sentences on top of a result
        V w = r ? table()["cooling"][r["verdict"].s()] : V(); if (!w) return {"", ""}; QString a = w[0].s(), b = w[1].s(); double hot = cool::given(r, "cpu_end") ? cool::num(r, "cpu_end") : 99;
        if (!r["cpu_score"].none() && r["clk_drop"].num(0) >= 10 && r["pow_avg"] && hot < 80) { if (r["verdict"].is("good")) b = "The processor stayed cool enough while fully busy."; bool p = false; for (auto& x : r["limits"].items()) p = p || x["cause"].is("power"); if (!p) b += " The PC lets the processor use only about " + dd(py::round(r["pow_avg"].num())) + " W."; } return {a, b};
    }
    V open(double w) {                          // a saved test as its result looked when it ended
        V x = t.find(w); if (x.none()) return V::map(); auto s = words(x); V l = x["line"], none = V::list(); auto c = [&](const char* k) { V v = l[k]; return v ? v : none; };
        return V::map({{"result", item(x, t.all())}, {"title", s[0]}, {"text", s[1]}, {"against", x["cond"] ? Sm::against(x, t.previous(x)) : V()}, {"times", c("t")}, {"line", c("c")}, {"gline", c("g")}, {"clk", c("clk")}, {"gclk", c("gclk")}, {"pow", c("pow")}, {"gpow", c("gpow")}, {"fans", c("fan")}, {"cfan", c("cfan")}, {"gfan", c("gfan")}, {"hots", c("hot")}, {"span", or_(l["span"], 0)}, {"load_secs", or_(l["load"], 0)}, {"steady", l["steady"]}, {"tabs", tabs(x, l)}});
    }
    V page(const V& snap, bool remind) {
        cool::Rows rows, down; QString state, kind, phase; V res, marks, limits; double st, left; bool most, endless; { CoolingTest::Lock g(t.cs); rows = t.rows; down = t.cooled; state = t.state; kind = t.kind; phase = t.phase; res = t.result; marks = t.marks; limits = t.limits; st = t.steady_; endless = t.endless; auto l = t.left(); left = l.first; most = l.second; }
        bool run = state == "running"; const cool::Row* last = !down.empty() ? &down.back() : !rows.empty() ? &rows.back() : 0; auto w = words(res); V tb = run ? CoolingView::tabs(CoolingView::facts(rows, kind, st, !down.empty(), limits)) : res ? tabs(res, res["line"]) : V::map(); double load = rows.empty() ? 0 : rows.back()[0]; V steps = CoolingView::steps(phase, load, st, endless ? CoolingTest::DURATION : t.limit(), down.empty() ? 0 : down.back()[0] - load);
        V prev = res && !res["score"].none() ? t.previous(res) : V(); cool::Rows every = rows; every.insert(every.end(), down.begin(), down.end()); cool::Rows shown = CoolingTest::thin(every, 600); auto cut = [&](int i) { V l = V::list(); for (auto& r : shown) l.push(V::opt(r[i])); return l; }; auto lv = [&](int i) { return V::opt((*last)[i]); }; double span = every.empty() ? 0 : every.back()[0]; V names = V::list(), tg = V::list(); for (auto& n : CoolingMarks::names(laptop())) names.push(n); for (auto& n : Sm::tags()) tg.push(n);
        const cool::Row* r = rows.empty() ? 0 : &rows.back();
        return V::map({{"state", state}, {"kind", kind}, {"secs", cool::whole(t.secs())}, {"endless", endless}, {"axis", !every.empty() && cool::ok(left) && !most ? V(span + left) : V()}, {"fan_full", fanFull()}, {"phase", phase}, {"left", V::opt(left)}, {"left_most", most}, {"steady", V::opt(st)}, {"load_secs", load}, {"tags", tg}, {"remind", remind}, {"has_temp", !snap["c_temp"].none()}, {"has_gpu_temp", !snap["g_temp"].none()}, {"cpu_name", cpu()}, {"gpu_name", gpu()}, {"heavy", FmaKernel::get() != nullptr},
            {"live", !last ? V() : V::map({{"c_temp", lv(1)}, {"c_clk", lv(2)}, {"c_pow", lv(3)}, {"c_use", lv(4)}, {"g_temp", lv(5)}, {"g_clk", lv(8)}, {"g_pow", lv(9)}, {"g_use", lv(10)}, {"g_spot", lv(11)}})}, {"eased", run && down.empty() && kind != "gpu" && rows.size() > 15 && (*r)[12] < .9 && (*r)[1] >= CoolingTest::TARGET - 5}, {"tabs", tb}, {"steps", steps},
            {"times", cut(0)}, {"line", cut(1)}, {"gline", cut(5)}, {"clk", cut(2)}, {"gclk", cut(8)}, {"pow", cut(3)}, {"gpow", cut(9)}, {"fans", cut(6)}, {"cfan", cut(13)}, {"gfan", cut(14)}, {"hots", cut(11)}, {"marks", run ? CoolingMarks::view(CoolingMarks::done(marks, rows, kind), down.empty()) : V::list()}, {"mark_names", names}, {"span", span},
            {"result", res ? item(res, t.all()) : V()}, {"against", res && res["cond"] ? Sm::against(res, prev) : V()}, {"title", w[0]}, {"text", w[1]}, {"saved", saved()}});
    }
private:
    std::mutex cs; qint64 at = -1, size = -1, lastAt = -1; V list = V::list(), lastV;
};
