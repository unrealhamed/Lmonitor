// Picking a key that works in games (lmonitor/qt/hotkey.py): the next key pressed is read as the overlay reads it while a game is open. Nothing is saved before it was checked.
#pragma once
#include "backend.h"

class KeyPicker : public KeyPickerBase {
public:
    explicit KeyPicker(Backend& back, QObject* p = nullptr) : KeyPickerBase(p), b(back) { timer.setInterval(25); QObject::connect(&timer, &QTimer::timeout, this, [this] { poll(); }); v["what"] = "overlay_key"; say(""); }
    QString normalOf(const QString& w) override { return w == "mark_key" ? Hotkey::cleanMark("", b.S["overlay_key"].s()) : "F9"; } QString lookOf(const QString& k) override { return Hotkey::look(k); }
    void start(const QString& w) override { if (w != "overlay_key" && w != "mark_key") return; v["what"] = w; say("wait"); } void start() override { start("overlay_key"); } void cancel() override { if (!state_().isEmpty()) say(""); } void accept() override { if (state_() == "ask") keep(key_()); }
    void reset(const QString& w) override { if (w != "overlay_key" && w != "mark_key") return; v["what"] = w; keep(normalOf(w)); } void reset() override { reset("overlay_key"); }
private:
    Backend& b; QTimer timer; bool free = false; int n = 0; static bool down(int k) { return GetAsyncKeyState(k) & 0x8000; }
    void say(const QString& s, const QString& k = {}, const V& t = {}) { v["state"] = s; v["key"] = k; v["text"] = QVariantList{t[0].s(), t[1].s()}; if (s == "wait") { free = false; n = 0; timer.start(); } else timer.stop(); Q_EMIT changed(); }      // everything has to be let go once before the next press counts
    void poll() {
        if (QGuiApplication::applicationState() != Qt::ApplicationActive || down(VK_ESCAPE)) return say(""); int vk = 0, mods = 0; for (auto& p : Hotkey::T()["vk"].pairs()) if (down((int)p.second.whole())) { vk = (int)p.second.whole(); break; } for (int i = 0; i < Hotkey::NM; ++i) if (down(Hotkey::modVk(i))) mods |= 1 << i;
        if (!free) { free = !vk; return; } if (!vk) { if (++n > 600) say(""); return; } bool mark = what_() == "mark_key"; V r = Hotkey::check(Hotkey::text(mods, vk), b.S[mark ? "overlay_key" : "mark_key"].s(), mark); if (r["level"].is("ok")) keep(r["key"].s()); else say(r["level"].is("warn") ? "ask" : "wait", r["key"].s(), r["text"]);
    }
    void keep(const QString& k) { b.S.set(what_(), k); say(""); b.settingsTouched(); }
};
