// Files, the log, colours, the overlay's key and looks, the settings: lmonitor/engine/base.py and hotkey.py in C++. The reasons behind each rule stand there; the fixed tables come from tables.json.
#pragma once
#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QMutex>
#include <QSet>
#include <QThread>
#include <functional>
#include <winsock2.h>
#include <windows.h>
#include <io.h>
#include "val.h"

namespace py {
inline QString cut(const QString& s, int n) { if (s.size() <= n) return s; int c = 0, i = 0; while (i < s.size() && c < n) { i += s[i].isHighSurrogate() && i + 1 < s.size() ? 2 : 1; ++c; } return s.left(i); }      // s[:n], in letters
}
inline const V& table() { static const V t = [] { QFile f(":/tables.json"); (void)f.open(QIODevice::ReadOnly); return V::parse(f.readAll()); }(); return t; }

struct Paths {
    static QString& root() { static QString r = qEnvironmentVariable("APPDATA"); return r; } static QString dir() { return QDir::fromNativeSeparators(root()) + "/Lmonitor"; } static QString in(const char* n) { return dir() + "/" + QString::fromUtf8(n); }
    static QString settings() { return in("settings.json"); } static QString backup() { return in("settings.bak.json"); }
};

struct Log {
    static QMutex& lock() { static QMutex m; return m; } static constexpr int MOST = 200000;
    static void put(const QString& path, const QString& text) { QDir().mkpath(Paths::dir()); QFileInfo i(path); if (i.exists() && i.size() > MOST) { QString old = path.left(path.size() - 4) + ".old.log"; if (!MoveFileExW((LPCWSTR)path.utf16(), (LPCWSTR)old.utf16(), MOVEFILE_REPLACE_EXISTING)) return; } QFile f(path); if (f.open(QIODevice::Append | QIODevice::Text)) f.write(text.toUtf8()); }
    static QString now() { return QDateTime::currentDateTime().toString("yyyy-MM-dd HH:mm:ss"); }
    static void note(const QString& where, const QString& text) { QMutexLocker k(&lock()); put(Paths::in("startup.log"), QString("[%1] %2: %3\n").arg(now(), where, text)); }
    static void error(const QString& where, const QString& text) { QMutexLocker k(&lock()); static QSet<QString> seen; if (seen.contains(text)) return; if (seen.size() >= 500) seen.clear(); seen.insert(text); put(Paths::in("error.log"), QString("[%1] %2\n%3\n").arg(now(), where, text)); }
};

// either the old file or the whole new one, also when the PC loses power
inline bool writeFile(const QString& path, const QByteArray& text) {
    QString tmp = QString("%1.%2.tmp").arg(path).arg((quintptr)QThread::currentThreadId()); bool ok = false;
    { QFile f(tmp); if (!f.open(QIODevice::WriteOnly) || f.write(text) != text.size() || !f.flush()) { f.close(); QFile::remove(tmp); return false; } _commit(f.handle()); }
    for (int i = 0; i < 5 && !ok; ++i) { ok = MoveFileExW((LPCWSTR)tmp.utf16(), (LPCWSTR)path.utf16(), MOVEFILE_REPLACE_EXISTING); if (!ok) { DWORD e = GetLastError(); if ((e != ERROR_ACCESS_DENIED && e != ERROR_SHARING_VIOLATION) || i == 4) break; Sleep(100); } }
    if (!ok) QFile::remove(tmp); return ok;
}
inline QByteArray readFile(const QString& path, bool* ok = 0) { QFile f(path); bool o = f.open(QIODevice::ReadOnly); if (ok) *ok = o; return o ? f.readAll() : QByteArray(); }

struct Theme {
    static const V& T() { return table()["theme"]; }
    static bool windowsLight(const wchar_t* which = L"AppsUseLightTheme") { DWORD v = 1, n = 4; return RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize", which, RRF_RT_REG_DWORD, 0, &v, &n) != ERROR_SUCCESS || v != 0; }
    // (processor, graphics card); i: 0 dark, 1 light, 2 overlay
    static std::pair<QString, QString> brand(const QString& cpu, const QString& gpu, int i) { const V &c = T()["brands"][cpu], &g = T()["brands"][gpu]; return {(c && cpu == gpu ? T()["brands2"][cpu] : c)[i].s(), g[i].s()}; }
    static int hex(const QString& c, int k) { return c.mid(1 + 2 * k, 2).toInt(0, 16); }
    static QString mix(const QString& a, const QString& b, double t) { int c[3]; for (int k = 0; k < 3; ++k) c[k] = int(hex(a, k) + (hex(b, k) - hex(a, k)) * t); return QString::asprintf("#%02x%02x%02x", c[0], c[1], c[2]); }
    static QString onColor(const QString& a) { auto f = [&](int k) { double x = hex(a, k) / 255.0; return x <= .03928 ? x / 12.92 : std::pow((x + .055) / 1.055, 2.4); }; double l = .2126 * f(0) + .7152 * f(1) + .0722 * f(2); return 1.05 / (l + .05) >= 2.8 ? "#FFFFFF" : "#0B1015"; }
    static V colors(QString mode, const QString& accent, bool solid) {
        if (mode == "auto") mode = windowsLight() ? "light" : "dark"; const V& s = T()["surfaces"]; V d = s.has(mode) ? s[mode] : s["dark"]; if (solid) d.update(T()["solid"].has(mode) ? T()["solid"][mode] : T()["solid"]["dark"]);
        V pair = T()["accents"][0]; for (auto& a : T()["accents"].items()) if (a[0] == V(accent)) pair = a; bool light = bool(d["light"]); QString base = pair[light ? 3 : 2].s();
        d.set("accent", base).set("accentHover", mix(base, light ? "#000000" : "#FFFFFF", .14)).set("accentText", onColor(base)); return d;
    }
};

struct Metrics {
    static const V& keys() { return table()["metrics"]["keys"]; } static const V& groups() { return table()["metrics"]["groups"]; }
    static V defaultOrder() { return table()["settings"]["defaults"]["order"]; }
    static V cleanOrder(const V& raw) {
        V out = defaultOrder(); if (!raw.isMap()) return out;
        auto merge = [](const V& saved, const V& usual, bool beside) { V::List keep; auto at = [&](const V& k) { for (size_t i = 0; i < keep.size(); ++i) if (keep[i] == k) return int(i); return -1; };
            for (auto& k : saved.items()) if (usual.contains(k) && at(k) < 0) keep.push_back(k);
            for (int i = 0; i < usual.size(); ++i) if (at(usual[i]) < 0) { int p = beside && i ? at(usual[i - 1]) : -1; keep.insert(p >= 0 ? keep.begin() + p + 1 : keep.end(), usual[i]); } return V::list(keep); };
        out.set("groups", merge(raw["groups"], out["groups"], false)); V its = out["items"]; for (auto& p : out["items"].pairs()) its.set(p.first, merge(raw["items"][p.first], p.second, true)); out.set("items", its); return out;
    }
    // [[group, [[key, label, width]]]] in the user's order
    static V ordered(const V& o) { V order = cleanOrder(o), r = V::list(); for (auto& n : order["groups"].items()) for (auto& g : groups().items()) if (g[0] == n) { V its = V::list(); for (auto& k : order["items"][n.s()].items()) for (auto& it : g[1].items()) if (it[0] == k) its.push(it); r.push(V::list({n, its})); } return r; }
};

struct Hud {
    static const V& T() { return table()["hud"]; }
    static V cleanItems(const V& raw) { V out = V::list(); for (auto& k : raw.items()) if (k.isStr() && T()["items"].has(k.s()) && !out.contains(k)) out.push(k); return out ? out : V::list({"fps", "g_temp"}); }
    static V theme(const V& key) { for (auto& t : T()["themes"].items()) if (t[0] == key) return t; return T()["themes"][0]; }      // [key, name, accent, colours]
};

// The colour of a reading: the first limit it reaches
struct Limits {
    static QString pick(double v, const V& t) { if (std::isfinite(v)) { v = py::round(v); for (auto& x : t.items()) if (v >= x[0].num()) return x[1].s(); } return "#ffffff"; }
    static QString temp(double v, const QString& kind = "cpu") { const V& t = table()["limits"]["temps"]; return pick(v, t.has(kind) ? t[kind] : t["board"]); } static QString use(double v, const QString& kind = "cpu") { return pick(v, table()["limits"]["use"][kind]); }
    static QString mem(double v) { return pick(v, table()["limits"]["mem"]); } static QString vram(double v) { return pick(v, table()["limits"]["vram"]); }
};

struct Hotkey {
    static const V& T() { return table()["keys"]; } struct Key { bool ok = false; int mods = 0, vk = 0; }; static constexpr int NM = 3;      // mods: 1 Ctrl, 2 Alt, 4 Shift
    static const char* mod(int i) { static const char* m[] = {"Ctrl", "Alt", "Shift"}; return m[i]; } static int modVk(int i) { static const int m[] = {0x11, 0x12, 0x10}; return m[i]; }
    static QString name(int vk) { QString r; for (auto& p : T()["vk"].pairs()) if (p.second.whole() == vk) r = p.first; return r; }
    static Key parse(const V& v) {
        Key k; if (!v.isStr() || !v || v.str.toUcs4().size() > 40) return k; QString rest = v.str;
        for (int n = 0; n < NM; ++n) for (int i = 0; i < NM; ++i) { QString p = QString(mod(i)) + "+"; if (rest.startsWith(p) && !(k.mods & 1 << i) && rest.size() > p.size()) { k.mods |= 1 << i; rest = rest.mid(p.size()); } }
        const V& c = T()["vk"][rest]; if (c.none()) return Key(); k.ok = true; k.vk = (int)c.whole(); return k;
    }
    static QString text(int mods, int vk) { QString n = name(vk), r; if (n.isEmpty()) return n; for (int i = 0; i < NM; ++i) if (mods & 1 << i) r += QString(mod(i)) + "+"; return r + n; }
    static bool taken(const QString& t) { return T()["taken"].has(t); } static bool any(const char* set, const QString& t) { const V& s = T()[set]; return s.isMap() ? s.has(t) : s.contains(V(t)); }
    static QString clean(const V& v) { Key k = parse(v); QString t = k.ok ? text(k.mods, k.vk) : ""; return t.isEmpty() || taken(t) ? "F9" : t; }
    static QString cleanMark(const V& v, const QString& overlay) { Key o = parse(overlay), k = parse(v); QString t = k.ok ? text(k.mods, k.vk) : ""; if (!t.isEmpty() && !taken(t) && !(o.ok && k.vk == o.vk)) return t; return o.ok && o.vk == 'M' ? "Ctrl+Shift+J" : "Ctrl+Shift+M"; }
    static QString look(const V& v) {
        Key k = parse(v); static const int order[] = {0, 2, 1}; if (k.ok) for (int m : order) { if (k.mods & 1 << m || (m == 2 && name(k.vk).startsWith("Num "))) continue; QString t = text(k.mods | 1 << m, k.vk); if (!taken(t) && !any("app", t) && !any("known", t)) return t; } return "";
    }
    static bool inUse(int mods, int vk) { if (vk == 5 || vk == 6) return false; UINT f = MOD_NOREPEAT | (mods & 1 ? MOD_CONTROL : 0) | (mods & 2 ? MOD_ALT : 0) | (mods & 4 ? MOD_SHIFT : 0); if (RegisterHotKey(0, 0x4C4D, f, vk)) { UnregisterHotKey(0, 0x4C4D); return false; } return GetLastError() == ERROR_HOTKEY_ALREADY_REGISTERED; }
    static V check(const V& v, const QString& other = "", bool mark = false, int used = -1) {      // used: -1 = ask Windows
        Key p = parse(v); QString t = p.ok ? text(p.mods, p.vk) : ""; auto out = [&](const char* level, const QString& en, const QString& fa) { return V::map({{"key", t}, {"level", level}, {"text", V::list({en, fa})}}); };
        if (t.isEmpty()) return out("no", "Lmonitor cannot use this key. Press another one.", "Lmonitor نمی‌تواند از این کلید استفاده کند. یکی دیگر را بزن.");
        if (T()["taken"][t].is("windows")) return out("no", "Windows itself uses this key. Press another one.", "خود ویندوز از این کلید استفاده می‌کند. یکی دیگر را بزن.");
        if (taken(t)) return out("no", "Lmonitor already uses this key for something else. Press another one.", "Lmonitor از این کلید برای کار دیگری استفاده می‌کند. یکی دیگر را بزن.");
        QString n = name(p.vk); Key o = parse(other);
        if (o.ok && o.vk == p.vk) return out("no", QString("Lmonitor already uses \u2066%1\u2069 for something else in games. Press another key.").arg(other), QString("Lmonitor در بازی از \u2066%1\u2069 برای کار دیگری استفاده می‌کند. یک کلید دیگر بزن.").arg(other));
        if (used < 0 ? inUse(p.mods, p.vk) : used) return out("warn", "Another open program uses this key too. One press would do both things.", "یک برنامه‌ی باز دیگر هم از این کلید استفاده می‌کند. با یک بار زدن، هر دو کار انجام می‌شود.");
        if (any("known", t)) { QString w = T()["known"][t].s(); return out("warn", w + " often uses this key in games. One press could do both things.", w + " هم معمولاً در بازی از این کلید استفاده می‌کند. شاید با یک بار زدن، هر دو کار انجام شود."); }
        if ((!p.mods || p.mods == 4) && (n.size() == 1 || any("play", n) || (n.startsWith("Num ") && !any("calm", n)))) return mark ? out("warn", "You also press this key while playing. Each time would leave a mark on the graph.", "این کلید را موقع بازی هم می‌زنی. هر بار یک علامت روی نمودار می‌ماند.")
            : out("warn", "You also press this key while playing or writing. The overlay would turn on and off each time.", "این کلید را موقع بازی یا نوشتن هم می‌زنی. هر بار اورلی روشن و خاموش می‌شود.");
        return out("ok", "", "");
    }
};

// The four looks of the Overlay page (class OverlayPresets)
struct Presets {
    static bool look(const V& k) { return k.in({"minimal", "custom", "card", "graph"}); } static bool isOn(const V& s) { return bool(s["on"]) || bool(s["hud_on"]); }
    static V simpleShow() { V r = V::map(); for (auto& k : Metrics::keys().items()) r.set(k.s(), k.in({"fps", "g_use", "c_use", "r_use"})); return r; }
    static QString barLook(const V& s) { if (s["ov_preset"].is("custom")) return "custom"; for (auto& p : simpleShow().pairs()) if (bool(s["show"][p.first]) != p.second.b) return "custom"; return "minimal"; }
    static QString current(const V& s) { bool card = s["ov_design"].is("card"), on = bool(s["on"]), hud = bool(s["hud_on"]); if (s["ov_preset"].is("graph") && (hud || !on)) return "graph"; return on || !hud ? card ? "card" : barLook(s) : "graph"; }
    static V parts(const V& s) { bool card = s["ov_design"].is("card"), on = bool(s["on"]); return V::map({{"bar", on && !card}, {"dash", on && card}, {"graph", bool(s["hud_on"])}}); }
    static V cleanPlaces(const V& places, const V& known) {
        V out = V::map(); for (auto& q : places.pairs()) { const V& p = q.second; if (!V(q.first).in({"minimal", "custom", "card"}) || !p.isMap() || !known.contains(p["pos"])) continue; bool whole = p["x"].isInt() && p["y"].isInt(); if (p["pos"].is("custom") && !whole) continue; const V& m = p["monitor"];
            out.set(q.first, V::map({{"pos", p["pos"]}, {"x", whole ? p["x"] : V()}, {"y", whole ? p["y"] : V()}, {"ov_side", p["ov_side"].in({"left", "right", "center"}) ? p["ov_side"] : V("")}, {"monitor", m.isStr() && m && m.size() <= 64 ? m : V("primary")}})); } return out;
    }
    static QString windowLook(const V& s) { return s["ov_design"].is("card") ? "card" : barLook(s); } static V with(V s, const V& o) { return s.update(o); }
    static V place(const V& s, V out) {
        QString old = windowLook(s), now = windowLook(with(s, out)); if (old == now) return out; V places = s["ov_places"].isMap() ? s["ov_places"] : V::map(), mine = V::map(); for (const char* k : {"pos", "x", "y", "ov_side", "monitor"}) mine.set(k, s[k]); places.set(old, mine);
        V back = places[now]; out.update(back); out.set("ov_places", places); return out;
    }
    static V values(const QString& key, const V& s) {      // nothing: not a look
        if (!look(key)) return {}; bool on = isOn(s); QString cur = current(s); V out = V::map({{"ov_preset", key}});
        if (key == "graph") { if (!s["hud_on"]) { out.set("hud_on", on).set("on", false); if (!on) out.set("ov_last", V::list({"hud_on"})); } return out; }
        out.set("ov_design", key == "card" ? "card" : "bar"); if (!s["on"]) { out.set("on", on).set("hud_on", false); if (!on) out.set("ov_last", V::list({"on"})); }
        bool was = cur == "custom" || ((cur == "card" || cur == "graph") && barLook(s) == "custom"); if (key != "custom" && was) out.set("ov_custom", s["show"]);
        if (key == "minimal") out.set("show", simpleShow()); else if (key == "custom" && cur != "custom" && s["ov_custom"]) out.set("show", with(s["show"], s["ov_custom"])); return place(s, out);
    }
    static QString after(const V& s) { QString cur = current(s); if (!isOn(s)) return cur; QStringList k = {"minimal", "custom", "card", "graph"}; if (s["on"] && s["hud_on"]) k.removeLast(); int i = k.indexOf(cur); return i < 0 ? k[0] : k[(i + 1) % k.size()]; }
    static V flip(const V& s, bool on) {      // the one switch
        V out = V::map(); if (on) { for (auto& k : s["ov_last"].items()) if (k.in({"on", "hud_on"})) out.set(k.s(), true); if (!out) out.set(current(s) == "graph" ? "hud_on" : "on", true); return out; }
        out = V::map({{"ov_preset", current(s)}, {"on", false}, {"hud_on", false}}); if (isOn(s)) { V last = V::list(); for (const char* k : {"on", "hud_on"}) if (s[k]) last.push(k); out.set("ov_last", last); } return out;
    }
    static V part(const V& s, const QString& key, bool on) {
        if (key != "bar" && key != "dash" && key != "graph") return {}; const char* n = key == "graph" ? "hud_on" : "on";
        if (on) { V out = V::map({{n, true}}); if (key == "graph") { if (!s["on"]) out.set("ov_preset", "graph"); return out; } out.set("ov_design", key == "dash" ? "card" : "bar").set("ov_preset", key == "dash" ? QString("card") : barLook(s)); return place(s, out); }
        if (!parts(s)[key]) return V::map(); if (!s[key == "graph" ? "on" : "hud_on"]) return flip(s, false); return V::map({{n, false}});
    }
};

struct Settings {
    V data, base = V::map(); QString game; bool existed = false;
    static const V& T() { return table()["settings"]; } static const V& defaults() { return T()["defaults"]; }
    static V num(const V& v, int lo, int hi, int other, int step = 1) { V n = py::toInt(v); if (n.none()) return other; qint64 x = std::clamp<qint64>(n.i, lo, hi); return lo + (int)py::round(double(x - lo) / step) * step; }
    static V clean(V c) {
        auto one = [&](const char* k, std::initializer_list<V> ok, const V& other) { if (!c[k].in(ok)) c.set(k, other); }; auto text = [](const V& v, int most) { return v.isStr() && v && (int)v.str.toUcs4().size() <= most; };
        if (!T()["pos"].contains(c["pos"])) c.set("pos", "left"); one("layout", {"h", "v"}, "h"); one("ov_design", {"bar", "card"}, "bar"); one("onboard", {"pending", "done"}, "done");
        auto yes = [&](const char* k) { c.set(k, c[k].isBool() && c[k].b); }; yes("cool_remind"); yes("phone_on"); yes("phone_apps"); for (const char* k : {"phone_control", "open_free"}) c.set(k, !(c[k].isBool() && !c[k].b)); if (!c["cool_reminded"].isNum() || !(c["cool_reminded"].num() >= 0 || std::isnan(c["cool_reminded"].num()))) c.set("cool_reminded", 0);
        if (!c["err_offer"].isBool()) c.set("err_offer", true); if (!c["err_seen"].isInt() || c["err_seen"].i < -1) c.set("err_seen", -1);
        if (c["ov_preset"].is("full")) c.set("ov_preset", "custom").set("ov_custom", V::map()); if (!c["ov_preset"].is("") && !Presets::look(c["ov_preset"])) c.set("ov_preset", "");
        V last = V::list(); for (const char* k : {"on", "hud_on"}) if (c["ov_last"].contains(k)) last.push(k); c.set("ov_last", last); c.del("f9_on"); V oc = V::map(); for (auto& k : Metrics::keys().items()) if (c["ov_custom"].has(k.s())) oc.set(k.s(), bool(c["ov_custom"][k.s()])); c.set("ov_custom", oc);
        if (!text(c["monitor"], 64)) c.set("monitor", "primary"); one("refresh", {1, 2, 5}, 1); one("language", {"en", "fa"}, "en"); one("net_unit", {"bytes", "bits"}, "bytes"); one("ui_mode", {"dark", "light", "auto"}, "dark");
        bool known = false; for (auto& a : Theme::T()["accents"].items()) known = known || a[0] == c["ui_accent"]; if (!known) c.set("ui_accent", "blue");
        bool font = text(c["font"], 64) && !c["font"].s().trimmed().isEmpty(); for (QChar q : c["font"].s()) font = font && q.unicode() >= 32; if (!font) c.set("font", "Consolas");
        V show = V::map(); for (auto& k : Metrics::keys().items()) { const V* s = c["show"].find(k.s()); show.set(k.s(), s ? bool(*s) : true); } c.set("show", show).set("order", Metrics::cleanOrder(c["order"]));
        for (const char* k : {"x", "y"}) if (!c[k].isInt()) c.set("x", V()).set("y", V()); if (c["pos"].is("custom") && c["x"].none()) c.set("pos", "left"); c.set("ov_places", Presets::cleanPlaces(c["ov_places"], T()["pos"]));
        c.set("text", num(c["text"], 8, 18, 11)).set("graph", num(c["graph"], 50, 200, 100, 10)).set("alpha", num(c["alpha"], 0, 100, 60, 5)).set("card_size", num(c["card_size"], 80, 160, 100, 5)).set("card_alpha", num(c["card_alpha"], 0, 100, 75, 5)); yes("bar_open"); one("ov_side", {"left", "center", "right"}, "");
        if (c["font"].is("Cascadia Mono")) c.set("font", "Consolas"); c.set("on", bool(c["on"])); for (const char* k : {"sessions_on", "driver_asked", "show_mode", "hotkey_secs", "hud_style", "hud_mode", "hud_layout"}) c.del(k);
        c.set("overlay_key", Hotkey::clean(c["overlay_key"])); c.set("mark_key", Hotkey::cleanMark(c["mark_key"], c["overlay_key"].s())); one("home_style", {"yourpc", "classic"}, "yourpc");
        V off = c["graph_off"], lines = V::list(), left = V::list(); c.del("graph_off"); for (auto& x : c["graph_lines"].items()) if (text(x, 80) && !lines.contains(x) && !x.in({"net_down", "net_up"})) lines.push(x); if (lines.size() > 8) lines.own().resize(8); if (off.isList()) { for (auto& x : lines.items()) if (!off.contains(x)) left.push(x); if (left) lines = left; }
        c.set("graph_lines", lines ? lines : V::list({"c_temp", "g_temp"})); if (!c["graph_secs"].in({0, 60})) c.set("graph_secs", c["graph_secs"].in({300, 600}) ? 60 : 0);
        V ao = V::list(); QStringList groups; for (auto& g : table()["alerts"]["groups"].pairs()) groups << g.first; groups.sort(); for (auto& g : groups) if (c["alerts_off"].contains(g)) ao.push(g); c.set("alerts_off", ao);
        auto limit = [&](const char* k, int lo, int hi, int other) { V v = c[k]; c.set(k, v.isNum() && v.num() >= lo && v.num() <= hi ? V(v.whole()) : V(other)); }; limit("alert_cpu", 80, 100, 90); limit("alert_gpu", 75, 95, 85);
        yes("ui_solid"); if (!c["motion"].in({"full", "saver"})) c.set("motion", c["motion"].is("reduced") ? "saver" : "full"); c.del("view3d"); for (const char* k : {"mandatory_manifest", "mandatory_tries"}) if (!c[k].isMap()) c.set(k, V());
        one("intro", {"full", "short", "off"}, "short"); if (!c["intro_version"].isStr()) c.set("intro_version", ""); mergeGraph2(c);
        c.set("hud_on", bool(c["hud_on"])).set("hud_items", Hud::cleanItems(c["hud_items"])); const V& H = Hud::T(); auto pick = [&](const char* k, const V& ok, const V& other) { if (!ok.contains(c[k]) || c[k].isBool()) c.set(k, other); }; V themes = V::list(); for (auto& t : H["themes"].items()) themes.push(t[0]);
        pick("hud_pos", H["pos"], "tr"); pick("hud_size", H["sizes"], "m"); pick("hud_theme", themes, "neon"); pick("hud_window", H["windows"], 0); pick("hud_motion", H["motions"], "smooth"); c.set("hud_alpha", num(c["hud_alpha"], 0, 100, 65, 5)); if (!text(c["hud_monitor"], 64)) c.set("hud_monitor", "primary");
        for (const char* k : {"hud_x", "hud_y"}) if (!c[k].isInt()) c.set("hud_x", V()).set("hud_y", V()); if (c["hud_pos"].is("custom") && c["hud_x"].none()) c.set("hud_pos", "tr");
        one("safe_mode", {"auto", "always", "off"}, "auto"); if (!Theme::T()["scales"].contains(c["ui_scale"]) || c["ui_scale"].isBool()) c.set("ui_scale", 100); for (const char* k : {"seen_version", "scan_ver"}) if (!c[k].isStr() || c[k].size() > 20) c.set(k, "");
        auto names = [&](const V& from, bool nul) { V r = V::map(); auto& a = from.pairs(); for (size_t i = a.size() > 300 ? a.size() - 300 : 0; i < a.size(); ++i) { QString v = py::toStr(a[i].second); if (nul) v = v.section(QChar(0), 0, 0); r.set(py::cut(a[i].first, 120).toLower(), py::cut(py::words(v), 60)); } return r; };
        V titles = names(c["game_titles"], true), keep = V::map(); QSet<QString> scripts; for (auto& p : titles.pairs()) if (p.second.s().toLower() == "python" && !p.first.startsWith("python")) scripts.insert(p.first); for (auto& p : titles.pairs()) if (p.second && !scripts.contains(p.first)) keep.set(p.first, p.second); c.set("game_titles", keep);
        V own = V::map(); for (auto& p : names(c["game_names"], false).pairs()) if (p.second) own.set(p.first, p.second); c.set("game_names", own);
        if (!c["autostart_on"].none() && !c["autostart_on"].in({true, false})) c.set("autostart_on", V()); c.set("alerts_on", bool(c["alerts_on"])).set("profiles_on", bool(c["profiles_on"]));
        V profs = V::map(); auto& a = c["game_profiles"].pairs(); size_t most = T()["max_profiles"].whole(); for (size_t i = a.size() > most ? a.size() - most : 0; i < a.size(); ++i) if (a[i].second.isMap() && !scripts.contains(a[i].first.toLower())) { V p = V::map(); for (auto& q : a[i].second.pairs()) if (T()["profile"].contains(q.first)) p.set(q.first, q.second); profs.set(py::cut(a[i].first, 80).toLower(), p); } c.set("game_profiles", profs); return c;
    }
    static void mergeGraph2(V& c) {
        const QString P2 = "hud2_"; auto starts = [](const V& d, const QString& p) { for (auto& q : d.pairs()) if (q.first.startsWith(p)) return true; return false; }; V profs = c["game_profiles"]; bool any = starts(c, P2); for (auto& p : profs.pairs()) any = any || starts(p.second, P2); if (!any) return;
        auto only = [](const V& d, const QString& p) { V r = V::map(); for (auto& q : d.pairs()) if (q.first.startsWith(p)) r.set(q.first, q.second); return r; }; auto drop = [&](V& d) { for (auto& q : only(d, P2).pairs()) d.del(q.first); }; auto valid = [](const V& d) { V r = V::map(); for (auto& q : d.pairs()) if (defaults().has(q.first)) r.set(q.first, q.second); return r; };
        auto merge = [&](const V& x, const V& b) { if (!b["hud2_on"]) return V::map(); if (!x["hud_on"]) { V r = V::map(); for (auto& q : b.pairs()) r.set("hud_" + q.first.mid(P2.size()), q.second); return r.set("hud_on", true); } V la = x["hud_items"].isList() ? x["hud_items"] : V::list(); V r = la; for (auto& k : b["hud2_items"].items()) if (!la.contains(k)) r.push(k); return V::map({{"hud_items", r}}); };
        V one = only(c, "hud_"), two = only(c, P2);
        for (auto& q : c["game_profiles"].pairs()) { V p = q.second; if (!p.isMap()) continue; if (starts(p, P2) || (two["hud2_on"] && starts(p, "hud_"))) { V now = merge(Presets::with(one, p), Presets::with(two, p)); if (!now && two["hud2_on"]) for (const char* k : {"hud_on", "hud_items"}) if (one.has(k)) now.set(k, p.get(k, one[k])); p.update(valid(now)); } drop(p); profs.set(q.first, p); }
        if (profs.isMap()) c.set("game_profiles", profs); c.update(valid(merge(one, two))); drop(c);
    }
    static V fromRaw(const V& raw) {
        V c = defaults(); static const char* first[] = {"pos", "x", "y", "ov_side", "layout", "ov_design", "card_size", "card_alpha", "bar_open", "text", "graph", "alpha", "on", "monitor", "refresh", "net_unit", "font", "language", "hud_on", "hud_items", "hud_pos", "hud_x", "hud_y", "hud_monitor", "hud_size", "hud_theme", "hud_alpha", "hud_window", "hud_motion"};
        for (auto k : first) if (raw.has(k)) c.set(k, raw[k]); for (auto& k : T()["extra"].items()) if (raw.has(k.s())) c.set(k.s(), raw[k.s()]); if (raw.has("graph_off")) c.set("graph_off", raw["graph_off"]);
        if (raw && raw["alert_v"] != V(2)) { if (c["alert_cpu"] == V(96)) c.set("alert_cpu", defaults()["alert_cpu"]); if (c["alert_gpu"] == V(88)) c.set("alert_gpu", defaults()["alert_gpu"]); c.set("alert_v", 2); }
        if (raw) { V all = V::map(); for (auto& k : Metrics::keys().items()) all.set(k.s(), true); c.set("show", all); } for (auto& p : raw.pairs()) if (p.first.startsWith("hud2_")) c.set(p.first, p.second);
        if (!raw.has("ui_mode") && raw.has("ui_theme")) c.set("ui_mode", Theme::T()["old_light"].contains(raw["ui_theme"]) ? "light" : "dark");
        if (raw.has("ui_accent")) { const V& a = raw["ui_accent"]; if (a.isList() || a.isMap()) return clean(c); if (a.isStr() && Theme::T()["old_accents"].has(a.s())) c.set("ui_accent", Theme::T()["old_accents"][a.s()]); else c.set("ui_accent", a); }
        if (!raw.has("ui_mode") && raw["ui_scale"].in({90, 120})) c.set("ui_scale", raw["ui_scale"] == V(90) ? 100 : 125); V show = c["show"]; for (auto& k : Metrics::keys().items()) if (raw["show"].has(k.s())) show.set(k.s(), bool(raw["show"][k.s()]));
        if (raw["show_graph"].isBool() && !raw["show_graph"].b && !raw["show"].has("graph")) show.set("graph", false); c.set("show", show).set("order", Metrics::cleanOrder(raw["order"])); return clean(c);
    }
    static V readFile_() {
        bool hurt = false; for (const QString& p : {Paths::settings(), Paths::backup()}) for (int i = 0; i < 3; ++i) {
            QFile f(p); if (!f.exists()) break; if (!f.open(QIODevice::ReadOnly)) { hurt = true; Sleep(150); continue; } bool ok; V r = V::parse(f.readAll(), &ok); f.close();
            if (ok && r.isMap()) { if (p == Paths::backup() && hurt) Log::note("settings", "the settings file was damaged - the last good copy is used"); return r; } hurt = true; if (p == Paths::settings()) MoveFileExW((LPCWSTR)p.utf16(), (LPCWSTR)Paths::in("settings.bad.json").utf16(), MOVEFILE_REPLACE_EXISTING); break; } return V::map();
    }
    void load() {
        QString old = QDir::fromNativeSeparators(Paths::root()) + "/SystemMonitor/settings.json"; if (QFile::exists(old) && !QFile::exists(Paths::settings())) { QDir().mkpath(Paths::dir()); QFile::copy(old, Paths::settings()); }
        existed = QFile::exists(Paths::settings()); V raw = readFile_(); data = fromRaw(raw); if (raw) { QByteArray now = raw.json(); if (readFile(Paths::backup()) != now) writeFile(Paths::backup(), now); } if (!existed) data.set("onboard", "pending");
    }
    const V& operator[](const char* k) const { return data[k]; } bool fa() const { return data["language"].is("fa"); }
    // ---- every game keeps its own overlay settings
    bool endGame() { if (game.isEmpty()) return false; data.update(base); game.clear(); base = V::map(); return true; }
    bool beginGame(QString n) { n = n.toLower(); if (n.isEmpty() || n == game) return false; endGame(); base = V::map(); for (auto& k : T()["profile"].items()) base.set(k.s(), data[k.s()]); game = n; V own = data["game_profiles"][n]; if (own) data.update(clean(Presets::with(data, own))); return true; }
    void noteChange(const QStringList& changed) {
        if (game.isEmpty()) return; QStringList k; for (auto& x : changed) if (T()["profile"].contains(x)) k << x; if (k.isEmpty()) return; if (k.contains("x") || k.contains("y") || k.contains("pos")) for (const char* x : {"pos", "x", "y", "monitor", "ov_side"}) if (!k.contains(x)) k << x;
        V& profs = data.at("game_profiles"); V own = profs[game].isMap() ? profs[game] : V::map(); for (auto& x : k) own.set(x, data[x]); data.at("game_profiles").set(game, own); auto& a = data.at("game_profiles").ownMap(); while ((qint64)a.size() > T()["max_profiles"].whole()) a.erase(a.begin());
    }
    void forgetGame(QString n) { n = n.toLower(); data.at("game_profiles").del(n); if (!n.isEmpty() && n == game) data.update(base); }
    QByteArray text() const { return (game.isEmpty() ? data : Presets::with(data, base)).json(); }
    bool save() { static QMutex m; QMutexLocker k(&m); QDir().mkpath(Paths::dir()); if (writeFile(Paths::settings(), text())) return true; Log::error("settings save", "the settings file could not be written"); return false; }
    void take(const V& cfg) { for (auto& p : clean(cfg).pairs()) if (!data.has(p.first) || (data[p.first] != p.second && defaults().has(p.first))) data.set(p.first, p.second); }
    bool setMany(const V& v) { for (auto& p : v.pairs()) if (!defaults().has(p.first)) return false; take(Presets::with(data, v)); QStringList k; for (auto& p : v.pairs()) k << p.first; noteChange(k); return true; }
    bool set(const QString& key, const V& v) { if (!defaults().has(key)) return false; V c = data; c.set(key, v); take(c); noteChange({key}); if (key == "profiles_on" && !v && !game.isEmpty()) endGame(); return true; }
    bool setShow(const QString& key, bool on) {
        if (!Metrics::keys().contains(key)) return false; bool other = false; for (auto& p : data["show"].pairs()) other = other || (p.first != key && p.second); if (!on && !other) return false;
        data.at("show").set(key, on); QStringList k{"show"}; if (Presets::current(data) == "custom") { data.set("ov_custom", data["show"]); k << "ov_custom"; } noteChange(k); return true;
    }
    void setOrder(const V& o) { data.set("order", Metrics::cleanOrder(o)); noteChange({"order"}); }
    void resetOverlay() { V keys = T()["profile"]; keys.push("font").push("ov_custom"); QStringList k; for (auto& x : keys.items()) if (!T()["stay"].contains(x)) { k << x.s(); data.set(x.s(), defaults()[x.s()]); } noteChange(k); }
};
