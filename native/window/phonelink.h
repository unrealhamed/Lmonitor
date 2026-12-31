// Settings > Phone (lmonitor/qt/phonelink.py): what the core says about "Lmonitor on your phone" (phone_state.json), the one-time secret of the QR code, "take this phone's access away".
#pragma once
#include <QRandomGenerator>
#include "backend.h"
#include "qr.h"

class Phone : public PhoneBase {
public:
    explicit Phone(Backend& back, QObject* p = nullptr) : PhoneBase(p), b(back) { v["state"] = QVariantMap(); v["home"] = QVariantMap(); }
    static V file(const char* n) { V d = V::parse(readFile(Paths::in(n))); return d.isMap() ? d : V::map(); }
    static V wish() { V d = file("phone_wish.json"), o = V::map(); QFile::remove(Paths::in("phone_wish.json")); if (d["on"].isBool()) o.set("on", d["on"]); if (Presets::look(d["look"])) o.set("look", d["look"]); return o; }      // what a phone changed while this window holds the settings, once
    void lookHome() override {                  // every two seconds while Home is on the screen: one small file, nothing while it is off
        bool on = bool(b.S["phone_on"]); V s = on && Core::alive() ? file("phone_state.json") : V::map(), p = phones(s); auto& l = p.own(); std::stable_sort(l.begin(), l.end(), [](const V& x, const V& y) { return std::pair(bool(x["live"]), x["seen"].num(0)) > std::pair(bool(y["live"]), y["seen"].num(0)); }); int live = 0; for (auto& x : l) live += bool(x["live"]); V last = l.empty() ? V::map() : l[0];
        say("home", V::map({{"on", on}, {"live", live}, {"name", last["name"].s()}, {"ok", s["state"].in({"on", "start"})}, {"seen", last["seen"] ? History::when(last["seen"].num()) : QString()}}));
    }
    void look() override {                      // once a second while the page is on the screen
        V s = file("phone_state.json"), p = phones(s); double now = wall(); bool on = bool(b.S["phone_on"]); QString url = s["state"].is("on") && s["port"] ? QString("http://%1:%2/#p=").arg(s["ip"].s()).arg(s["port"].whole()) : QString();
        if (!secret.isEmpty()) { const V* in = 0; for (auto& x : p.items()) if (!known.contains(x["id"].s())) { in = &x; break; } if (in) { came = (*in)["name"].s(); secret.clear(); } else if (now >= until || url.isEmpty() || !on) secret.clear(); else if (codeUrl != url) { codeUrl = url; code = Qr::url(url + secret); } }      // (another address: the same secret, a new picture)
        QString a = !url.isEmpty() && on ? url.chopped(3) + "app" : QString(); if (a != appUrl) { appUrl = a; app = a.isEmpty() ? QString() : Qr::url(a); } bool here = Core::alive(), up = !secret.isEmpty(); int live = 0; V l = V::list(); for (auto& x : p.items()) { live += bool(x["live"]); l.push(V::map({{"id", x["id"]}, {"name", x["name"] ? x["name"] : V("Phone")}, {"live", bool(x["live"])}, {"seen", x["seen"] ? History::when(x["seen"].num()) : QString()}})); }
        say("state", V::map({{"here", here}, {"why", why(here, s)}, {"on", on}, {"state", s["state"] ? s["state"] : V("off")}, {"net", s["net"].s()}, {"address", url.isEmpty() ? QString() : url.mid(7).chopped(4)}, {"phones", l}, {"live", live}, {"code", up ? code : QString()}, {"app", app}, {"left", up ? std::max<qint64>(0, qint64(until - now)) : 0}, {"slow", up && now - since > SLOW && !s["reached"]}, {"came", came}}));
    }
    void startAgain() override { QFile::remove(Paths::in("core_crashes.txt")); if (Win::asAdmin("--again")) b.quitApp(); } void openDownload() override { QDesktopServices::openUrl(QUrl(Updater::page())); } void openNetwork() override { Shell::target("ms-settings:network-status"); }
    void newCode() override { came.clear(); known.clear(); V now = file("phone_state.json"); for (auto& x : now["phones"].items()) known << x["id"].s(); secret = key(); since = wall(); until = since + LIFE; codeUrl.clear(); code.clear(); ask(V::map({{"pair", secret}, {"until", until}})); look(); }      // one use, five minutes; only the core and the picture on the screen know it
    void hideCode() override { if (secret.isEmpty()) return; secret.clear(); ask(V::map({{"pair", key()}, {"until", 1}})); look(); } void revoke(const QString& id) override { ask(V::map({{"revoke", id}})); }      // (a code nobody sees must not work any more)
private:
    static constexpr double LIFE = 300, SLOW = 45, WAIT = 25; Backend& b; QString secret, code, codeUrl, app, appUrl, came; QStringList known; double until = 0, since = 0, waits = 0, looked = -1e9; std::atomic<bool> shut{false}, asking{false};
    static QString key() { quint32 k[8]; QRandomGenerator::system()->fillRange(k); return QString::fromLatin1(QByteArray((char*)k, 32).toHex()); } static void ask(const V& d) { writeFile(Paths::in("phone_ask.json"), d.json()); Core::tell("Phone"); }
    static V phones(const V& s) { V l = V::list(); for (auto& x : s["phones"].items()) if (x.isMap() && x["id"]) l.push(x); return l; }
    void say(const char* n, const V& x) { QVariantMap m = x.qm(); if (m == v[n].toMap()) return; v[n] = m; if (*n == 'h') Q_EMIT homeChanged(); else Q_EMIT changed(); }
    QString why(bool here, const V& s) {        // what keeps the page from starting: "One moment..." must never stay for ever
        if (!here) return hasArg("--window") ? "gone" : "alone"; if (!b.S["phone_on"] || !(s["state"].none() || s["state"].in({"off", "start"}))) { waits = 0; return b.S["phone_on"] && closed(s) ? "blocked" : ""; } double now = steady(); if (!waits) waits = now; if (now - waits < WAIT) return "";
        if (v["state"].toMap()["why"].toString() != "late") Log::note("phone", QString("no answer from the core for %1 s (%2 %3)").arg(WAIT).arg(s["state"] ? s["state"].s() : "nothing written", s["step"].s())); return "late";
    }
    bool closed(const V& s) {                   // does a program on this PC (most often a VPN) close the home network? Asked every five seconds while no phone is there, away from the window's thread
        bool live = false; for (auto& p : s["phones"].items()) live = live || p["live"]; if (!s["state"].is("on") || !s["ip"] || live) { shut = false; looked = -1e9; return false; }
        if (!asking && steady() - looked > 5) { asking = true; looked = steady(); QString ip = s["ip"].s(); std::thread([this, ip] { shut = refused(ip); asking = false; }).detach(); } return shut;
    }
    static bool refused(const QString& ip) {    // Windows refuses a connection to a neighbour's address at once ("access denied"); an answer or silence means that the way is open
        QString net = ip.section('.', 0, 2), other = net + (ip.section('.', 3) == "1" ? ".2" : ".1"); WSADATA w; WSAStartup(0x202, &w); SOCKET k = socket(AF_INET, SOCK_STREAM, 0); u_long on = 1; ioctlsocket(k, FIONBIO, &on); sockaddr_in a = {}; a.sin_family = AF_INET; a.sin_addr.s_addr = inet_addr(ip.toLatin1()); int e = 0; if (bind(k, (sockaddr*)&a, sizeof a)) e = WSAGetLastError(); else {
            a.sin_addr.s_addr = inet_addr(other.toLatin1()); a.sin_port = htons(9); if (::connect(k, (sockaddr*)&a, sizeof a)) e = WSAGetLastError(); if (e == WSAEWOULDBLOCK) { fd_set f; FD_ZERO(&f); FD_SET(k, &f); timeval t = {0, 300000}; int n = sizeof e; e = 0; if (select(0, 0, 0, &f, &t) > 0) getsockopt(k, SOL_SOCKET, SO_ERROR, (char*)&e, &n); } } closesocket(k); return e == WSAEACCES;
    }
};
