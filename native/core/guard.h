// What the app on the phone is told while it is closed (1.45.0). The rules run here, not on the phone: the phone sends one question and sleeps, and the PC answers
// when something happened (phone.h, "watch"). Nothing runs until a phone is there or waits. Tests feed step() with made-up readings (tests/test_phase133.py).
#pragma once
#include <math.h>
#include <string.h>

struct Guard {
    enum { HEAT = 1, DROP = 2, UNPLUG = 4, DOWN = 8, COOL = 16, BATT = 32, BREAK = 64, END = 128 };      // what a phone may want to hear
    enum { GAME = 1, LOADS = 2, HOT = 4, CHARGE = 8 };                                                      // what is going on, so that waiting makes sense
    struct In { double t = 0; bool game = false, paused = false; double played = 0, fps = NAN, cpu = NAN, gpu = NAN, down = NAN; int pct = -1; bool plugged = false; };      // t: seconds; down: bytes a second; pct -1: no battery
    struct Event { int kind; double a, b; } ev[16]; long long told = 0;      // the last 16; told: how many there ever were
    int live = 0;

    // heat, a drop, the charger: only what lasts, and not again at once (as in Watch, phone/app.js)
    struct Hold { double since = -1, at = -1e9; bool lasts(double t, bool yes, double secs, double again) { if (!yes) { since = -1; return false; } if (since < 0) since = t; if (t - since < secs || t - at < again) return false; at = t; return true; } } hc, hg, hf;
    double good = 0; int plug = -1; bool was = false; double hours = 0;
    // a large download: an even stream for a minute (a film comes in bursts), then next to nothing for 20 seconds
    enum { RING = 64 }; struct S { double t, dt, v; } s[RING]; int ns = 0; double got = 0, best = 0, low = -1; bool loads = false;
    static constexpr double LEAST = 0.8e6, MUCH = 300e6, MINUTE = 60;
    // cooling down after a game or a test
    double peak = NAN, warm = 0, flat = -1, fmin_ = 0, fmax_ = 0, last = -1;

    void tell(int kind, double a = NAN, double b = NAN) { ev[told++ % 16] = {kind, a, b}; }
    void step(const In& n) {
        double dt = last < 0 ? 0 : n.t - last; if (dt < 0 || dt > 30 || last < 0) { dt = 0; ns = 0; got = 0; loads = below = false; flat = -1; warm = 0; peak = NAN; plug = -1; was = n.game; good = 0; hours = floor(n.played / 7200); } last = n.t;      // nobody listened meanwhile: nothing old is told
        if (n.game && !was) { good = 0; hours = floor(n.played / 7200); }
        if (isfinite(n.fps) && n.fps >= 40) good += dt;
        if (hc.lasts(n.t, n.cpu >= 90, 10, 180)) tell(HEAT, 0, n.cpu);
        if (hg.lasts(n.t, n.gpu >= 80, 10, 180)) tell(HEAT, 1, n.gpu);
        if (hf.lasts(n.t, n.game && !n.paused && n.fps < 40 && good >= 10, 5.5, 90)) tell(DROP, n.fps);
        if (n.pct >= 0) { if (plug == 1 && !n.plugged) tell(UNPLUG, n.pct); plug = n.plugged; }
        if (n.game && floor(n.played / 7200) > hours) { hours = floor(n.played / 7200); tell(BREAK, 2 * hours); }
        if (was && !n.game) tell(END); was = n.game;
        load(n, dt); cool(n, dt); charge(n);
        live = (n.game ? GAME : 0) | (loads ? LOADS : 0) | (warm >= 120 && !n.game ? HOT : 0) | (below ? CHARGE : 0);
    }
    bool below = false;
    void charge(const In& n) { if (below && n.plugged && n.pct >= 80) tell(BATT, n.pct); below = n.plugged && n.pct >= 0 && n.pct < 80; }
    void load(const In& n, double dt) {
        if (!isfinite(n.down) || dt <= 0) return; s[ns++ % RING] = {n.t, dt, n.down}; got += n.down * dt; double sum = 0, secs = 0; int k = 0, even = 0;
        for (int i = ns > RING ? ns - RING : 0; i < ns; ++i) { const S& q = s[i % RING]; if (n.t - q.t < MINUTE) { sum += q.v * q.dt; secs += q.dt; ++k; } } double mean = secs > 0 ? sum / secs : 0;
        for (int i = ns > RING ? ns - RING : 0; i < ns; ++i) { const S& q = s[i % RING]; if (n.t - q.t < MINUTE) even += q.v > .4 * mean; }
        if (!loads) { if (secs >= MINUTE * .8 && mean >= LEAST && even >= .85 * k) { if (got >= MUCH) { loads = true; best = mean; low = -1; } } else if (mean < LEAST / 2 || secs < 5) got = n.down * dt; return; }
        best = fmax(best, mean); if (n.down < fmax(1e5, .05 * best)) { if (low < 0) low = n.t; if (n.t - low >= 20) { tell(DOWN, got / 1e9); loads = false; ns = 0; got = 0; } } else low = -1;
    }
    void cool(const In& n, double dt) {
        double T = isfinite(n.cpu) && isfinite(n.gpu) ? fmax(n.cpu, n.gpu) : isfinite(n.cpu) ? n.cpu : n.gpu; if (!isfinite(T)) return;
        if (T >= 70) { warm += dt; if (!(T <= peak)) peak = T; flat = -1; return; } if (warm < 120) { if (T < 60) { warm = 0; peak = NAN; } return; } if (n.game) return;
        if (T > peak - 15 && T > 50) { flat = -1; return; } if (flat < 0) { flat = n.t; fmin_ = fmax_ = T; } fmin_ = fmin(fmin_, T); fmax_ = fmax(fmax_, T); if (fmax_ - fmin_ > 2) { flat = n.t; fmin_ = fmax_ = T; }
        if (T <= 50 || n.t - flat >= 90) { tell(COOL, T, peak); warm = 0; peak = NAN; flat = -1; }      // cool, or as cool as this PC gets when nobody plays
    }
    // is it worth waiting for what this phone wants?
    static bool worth(int live, int want) { return ((live & GAME) && (want & (HEAT | DROP | UNPLUG | BREAK | END | COOL))) || ((live & LOADS) && (want & DOWN)) || ((live & HOT) && (want & COOL)) || ((live & CHARGE) && (want & BATT)); }
    static const char* name(int kind) { switch (kind) { case HEAT: return "heat"; case DROP: return "drop"; case UNPLUG: return "unplug"; case DOWN: return "down"; case COOL: return "cool"; case BATT: return "batt"; case BREAK: return "brk"; default: return "end"; } }
};
