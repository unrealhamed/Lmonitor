// The overlay's keys while no window is open: on / off and the next look, written into settings.json by the same rules as the app's
// (OverlayPresets.switch / values / after / place in lmonitor/engine/base.py). A game with settings of its own gets the change there.
#pragma once
#include "looks.h"

struct Change {
    static const int KEYS = 21; static const char* metric(int i) { static const char* k[] = {"fps", "avg", "low", "ft", "graph", "g_use", "g_temp", "g_pow", "g_clk", "g_mem", "g_hot", "c_use", "c_temp", "c_pow", "c_clk", "r_use", "r_amt", "r_swap", "n_down", "n_up", "fans"}; return k[i]; }
    struct Pair { const char* k; char* v; } out[16]; int n = 0; Conf s; char game[MAX_PATH * 3] = "";
    static char* copy(const char* a, size_t k) { char* p = (char*)malloc(k + 1); memcpy(p, a, k); p[k] = 0; return p; }
    static char* raw(Json j, const char* d) { return j.s ? copy(j.s, Json::skip(j.s) - j.s) : copy(d, strlen(d)); }
    void take(const char* k, char* v) { for (int i = 0; i < n; ++i) if (!strcmp(out[i].k, k)) { free(out[i].v); out[i].v = v; return; } if (n < 16) out[n++] = {k, v}; else free(v); }
    void set(const char* k, const char* v) { take(k, copy(v, strlen(v))); }
    void flag(const char* k, bool v) { set(k, v ? "true" : "false"); }
    bool on(const char* k) { return s.get(k).yes(false); }
    static bool four(Json show) { for (int i = 0; i < KEYS; ++i) { const char* k = metric(i); bool want = !strcmp(k, "fps") || !strcmp(k, "g_use") || !strcmp(k, "c_use") || !strcmp(k, "r_use"); if (show.get(k).yes(false) != want) return false; } return true; }
    const char* bar_look() { return s.get("ov_preset").is("custom") ? "custom" : four(s.get("show")) ? "minimal" : "custom"; }
    const char* current() { bool g = on("hud_on"), b = on("on"), c = s.get("ov_design").is("card"); if (s.get("ov_preset").is("graph") && (g || !b)) return "graph"; if (b || !g) return c ? "card" : bar_look(); return "graph"; }
    void flip() {
        if (on("on") || on("hud_on")) { set("ov_last", on("on") && on("hud_on") ? "[\"on\", \"hud_on\"]" : on("on") ? "[\"on\"]" : "[\"hud_on\"]"); Buf b; b.f("\"%s\"", current()); set("ov_preset", b.p); b.free_(); flag("on", false); flag("hud_on", false); return; }
        bool b = false, h = false; s.get("ov_last").each([&](Json x) { b = b || x.is("on"); h = h || x.is("hud_on"); }); if (!b && !h) { h = !strcmp(current(), "graph"); b = !h; } if (b) flag("on", true); if (h) flag("hud_on", true);
    }
    void look(const char* key) {
        bool any = on("on") || on("hud_on"); const char* cur = current(); Buf b; b.f("\"%s\"", key); set("ov_preset", b.p); b.free_();
        if (!strcmp(key, "graph")) { if (!on("hud_on")) { flag("hud_on", any); flag("on", false); if (!any) set("ov_last", "[\"hud_on\"]"); } return; }
        const char* old = s.get("ov_design").is("card") ? "card" : bar_look(); set("ov_design", !strcmp(key, "card") ? "\"card\"" : "\"bar\"");
        if (!on("on")) { flag("on", any); flag("hud_on", false); if (!any) set("ov_last", "[\"on\"]"); }
        bool custom = !strcmp(cur, "custom") || ((!strcmp(cur, "card") || !strcmp(cur, "graph")) && !strcmp(bar_look(), "custom")); Json show = s.get("show"), own = s.get("ov_custom"); bool some = own.s && *Json::ws(own.s + 1) == '"';
        if (strcmp(key, "custom") && custom) take("ov_custom", raw(show, "{}"));
        if (!strcmp(key, "minimal") || (!strcmp(key, "custom") && strcmp(cur, "custom") && some)) { bool mini = *key == 'm'; b.add("{"); for (int i = 0; i < KEYS; ++i) { const char* k = metric(i); bool v = mini ? !strcmp(k, "fps") || !strcmp(k, "g_use") || !strcmp(k, "c_use") || !strcmp(k, "r_use") : own.get(k).yes(show.get(k).yes(false)); b.f("%s\"%s\": %s", i ? ", " : "", k, v ? "true" : "false"); } b.add("}"); set("show", b.p); b.free_(); }
        // each look keeps its own place on the screen
        const char* now = !strcmp(key, "card") ? "card" : !strcmp(key, "custom") ? "custom" : "minimal"; if (*key == 'c' && key[1] == 'a') now = "card"; if (!strcmp(old, now)) return;
        static const char* part[] = {"pos", "x", "y", "ov_side", "monitor"}; static const char* none[] = {"\"left\"", "null", "null", "\"\"", "\"primary\""}; Json places = s.get("ov_places"); b.add("{"); bool first = true;
        for (const char* q : LOOKS) { if (!strcmp(q, old)) { b.f("%s\"%s\": {", first ? "" : ", ", q); for (int i = 0; i < 5; ++i) { char* v = raw(s.get(part[i]), none[i]); b.f("%s\"%s\": ", i ? ", " : "", part[i]); b.add(v); free(v); } b.add("}"); first = false; } else if (places.get(q).s) { char* v = raw(places.get(q), "{}"); b.f("%s\"%s\": ", first ? "" : ", ", q); b.add(v); free(v); first = false; } }
        b.add("}"); set("ov_places", b.p); b.free_(); Json mine = places.get(now); if (mine.s) for (int i = 0; i < 5; ++i) if (mine.get(part[i]).s) take(part[i], raw(mine.get(part[i]), none[i]));
    }
    static constexpr const char* LOOKS[3] = {"minimal", "custom", "card"};
    void next() {
        if (!on("on") && !on("hud_on")) { flip(); return; } const char* cur = current(); static const char* all[] = {"minimal", "custom", "card", "graph"}; int m = on("on") && on("hud_on") ? 3 : 4, i = 0; while (i < m && strcmp(all[i], cur)) ++i; look(all[i < m ? (i + 1) % m : 0]);
    }
    void turn(bool yes) { if (yes != (on("on") || on("hud_on"))) flip(); }
    void wear(int i) { static const char* all[] = {"minimal", "custom", "card", "graph"}; look(all[i & 3]); if (!on("on") && !on("hud_on")) { flag("on", i != 3); flag("hud_on", i == 3); } }
    // text: the whole settings file; -> the new one in `to`
    enum { FLIP, NEXT, ON, OFF, WEAR };         // WEAR + 0..3: that look, and shown (the phone asks for it)
    static bool make(const char* text, const wchar_t* game, int what, Buf& to) {
        Json all{Json::ws(text)}; if (!all.s || *all.s != '{') return false; Change c; c.s.base = all; bool mine = false; if (*game && all.get("profiles_on").yes(true)) { wchar_t low[MAX_PATH]; wcsncpy(low, game, MAX_PATH - 1); low[MAX_PATH - 1] = 0; _wcslwr(low); utf8(low, c.game, sizeof c.game); c.s.own = all.get("game_profiles").get(c.game); mine = true; }
        what == FLIP ? c.flip() : what == NEXT ? c.next() : what == ON || what == OFF ? c.turn(what == ON) : c.wear(what - WEAR); Buf a, b; char* o = mine ? raw(c.s.own, "{}") : 0; a.add(mine ? o : text); free(o);
        for (int i = 0; i < c.n; ++i) { put_top(a.p, c.out[i].k, c.out[i].v, b); Buf t = a; a = b; b = t; free(c.out[i].v); }
        if (mine) { char* p = raw(all.get("game_profiles"), "{}"); put_top(p, c.game, a.p, b); free(p); put_top(text, "game_profiles", b.p, to); } else { to.n = 0; to.add(a.p); }
        a.free_(); b.free_(); return true;
    }
};
constexpr const char* Change::LOOKS[3];
