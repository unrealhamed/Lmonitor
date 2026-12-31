// Warnings about things that really matter (Alerts in lmonitor/engine/sessions.py): a problem must last a while, is told once, and only real readings count.
#pragma once
#include <deque>
#include <mutex>
#include "live.h"

struct Alerts {
    struct Hist { double t, ct, gt, cu, gu; }; std::mutex cs; QMap<QString, double> since, gone, last; QSet<QString> active, off; std::deque<Hist> hist; std::deque<std::pair<double, double>> fpsHist; V recent = V::list(), pending = V::list(); double cpuHot = 90, gpuHot = 85, driveFree = NAN, battHealth = NAN;
    static const V& rules() { return table()["alerts"]["rules"]; }
    static V one(const QString& k, double t) { return V::map({{"key", k}, {"title", rules()[k][1]}, {"tip", rules()[k][2]}, {"t", t}}); }
    void configure(const V& o, const V& cpu, const V& gpu) { off.clear(); for (auto& g : o.items()) if (table()["alerts"]["groups"].has(g.s())) off.insert(g.s()); if (cpu.isNum() && cpu.num() >= 80 && cpu.num() <= 100) cpuHot = cpu.num(); if (gpu.isNum() && gpu.num() >= 75 && gpu.num() <= 95) gpuHot = gpu.num(); }
    void fromCore(const V& w) { std::lock_guard g(cs); auto l = w.items(); for (int i = (int)l.size() - 1; i >= 0; --i) { QString k = l[i][0].s(); double t = l[i][1].num(); if (!rules().has(k)) continue; put(one(k, t)); last[k] = std::max(t, last.value(k, 0)); } }
    static bool fell(const std::deque<std::pair<double, double>>& h, double fps, double now) { std::vector<double> p; for (auto& x : h) if (now - x.first > 5 && now - x.first <= 65) p.push_back(x.second); if (p.size() < 10) return false; std::sort(p.begin(), p.end()); double u = p[p.size() / 2]; return u >= 40 && fps < u * .5; }
    bool jump(double now, double Hist::* temp, double Hist::* use, double end) const { const Hist *a = 0, *b = 0; int n = 0; for (auto& h : hist) if (now - h.t <= 20 && !std::isnan(h.*temp)) { if (!a) a = &h; b = &h; ++n; } return n >= 2 && b->t - a->t >= 3 && b->*temp - a->*temp >= 25 && b->*temp >= end && !std::isnan(a->*use) && !std::isnan(b->*use) && std::fabs(b->*use - a->*use) < 15; }
    QSet<QString> conditions(const V& s, double fps, double now, bool thermal) {
        Hist h{now, s["c_temp"].num(), s["g_temp"].num(), s["c_use"].num(), s["g_use"].num()}; hist.push_back(h); if (hist.size() > 40) hist.pop_front(); QSet<QString> on; if (h.ct >= cpuHot) on << "cpu_hot"; if (h.gt >= gpuHot) on << "gpu_hot"; if (thermal && h.gu >= 50) on << "gpu_throttle"; if (jump(now, &Hist::ct, &Hist::cu, 90)) on << "cpu_jump"; if (jump(now, &Hist::gt, &Hist::gu, 80)) on << "gpu_jump";
        const V& m = s["g_mem"]; if (m && m[1] && m[0].num() / m[1].num() >= .95) on << "vram_full"; if (s["r_use"].num() >= 92) on << "ram_full"; if (driveFree < .10) on << "disk_full"; if (battHealth < 70) on << "batt_worn";
        if (!std::isnan(fps)) { fpsHist.push_back({now, fps}); if (fpsHist.size() > 120) fpsHist.pop_front(); if (fell(fpsHist, fps, now)) on << "fps_drop"; } else fpsHist.clear(); return on;
    }
    V check(const V& snap, double fps, bool thermal, double now = wall()) {
        std::lock_guard g(cs); QSet<QString> on = conditions(snap, fps, now, thermal); for (auto& o : off) for (auto& k : table()["alerts"]["groups"][o].items()) on.remove(k.s()); V fresh = V::list();
        for (auto& r : rules().pairs()) { const QString& k = r.first; if (on.contains(k)) { if (!since.contains(k)) since[k] = now; gone.remove(k); bool day = k == "disk_full" || k == "batt_worn"; if (!active.contains(k) && now - since[k] >= r.second[0].num() && now - last.value(k, -1e12) >= (day ? 86400 : 900)) { active.insert(k); last[k] = now; V a = one(k, now); put(a); fresh.push(a); } }
            else { since.remove(k); if (active.contains(k)) { if (!gone.contains(k)) gone[k] = now; if (now - gone[k] >= 60) { active.remove(k); gone.remove(k); } } } }
        for (auto& x : fresh.items()) pending.push(x); return fresh;
    }
    V take() { std::lock_guard g(cs); V p = pending; pending = V::list(); return p; } V list() { std::lock_guard g(cs); return recent; } QSet<QString> now() { std::lock_guard g(cs); return active; }
private:
    void put(const V& a) { V::List l = recent.items(); l.insert(l.begin(), a); if (l.size() > 20) l.resize(20); recent = V::list(std::move(l)); }
};
