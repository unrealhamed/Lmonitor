// Names people know: of programs and games (from their files), of processors, graphics cards and PCs; and what is surely no game.
// file_texts ... known_program_path in lmonitor/engine/sessions.py, clean_* in lmonitor/backend.py.
#pragma once
#include "readers.h"
#include <winver.h>

struct Names {
    static const QSet<QString>& ignore() { static const QSet<QString> s{"7zfm.exe", "afterfx.exe", "applicationframehost.exe", "battle.net.exe", "blender.exe", "brave.exe", "chrome.exe", "cloudflare warp.exe", "code.exe", "consent.exe", "credentialuibroker.exe", "csrss.exe", "ctfmon.exe", "cyberghost.exe", "devenv.exe", "discord.exe", "dwm.exe", "eadesktop.exe", "epicgameslauncher.exe", "explorer.exe", "expressvpn.exe", "firefox.exe", "galaxyclient.exe", "gamebar.exe", "gamebarftserver.exe", "gamebarpresencewriter.exe", "gom.exe", "hotspotshield.exe", "idman.exe", "kmplayer.exe", "lmonitor.exe", "lmonitorcore.exe", "lmonitorwindow.exe", "lockapp.exe", "lockscreen.exe", "logonui.exe", "medal.exe", "microsoft.photos.exe", "mpc-be64.exe", "mpc-hc.exe", "mpc-hc64.exe", "mpv.exe", "ms-teams.exe", "msedge.exe", "msedgewebview2.exe", "msiafterburner.exe", "mspaint.exe", "nordvpn.exe", "notepad.exe", "nvcontainer.exe", "nvidia app.exe", "nvidia overlay.exe", "nvidia share.exe", "obs32.exe", "obs64.exe", "openvpn-gui.exe", "opera.exe", "peopleexperiencehost.exe", "photos.exe", "photoshop.exe", "potplayermini.exe", "potplayermini64.exe", "premiere pro.exe", "protonvpn.client.exe", "protonvpn.exe", "python.exe", "pythonw.exe", "resolve.exe", "riotclientservices.exe", "riotclientux.exe", "rtss.exe", "screenclippinghost.exe", "screensketch.exe", "searchapp.exe", "searchhost.exe", "searchui.exe", "shellexperiencehost.exe", "shellhost.exe", "signal.exe", "sihost.exe", "skype.exe", "slack.exe", "snippingtool.exe", "spotify.exe", "startmenu.exe", "startmenuexperiencehost.exe", "steam.exe", "steamwebhelper.exe", "streamlabs obs.exe", "surfshark.exe", "systemsettings.exe", "taskmgr.exe", "teams.exe", "telegram.exe", "textinputhost.exe", "ubisoftconnect.exe", "upc.exe", "useroobebroker.exe", "video.ui.exe", "vivaldi.exe", "vlc.exe", "warp.exe", "whatsapp.exe", "widgetboard.exe", "widgets.exe", "widgetservice.exe", "windowsinternal.composableshell.experiences.textinput.inputapp.exe", "windscribe.exe", "winlogon.exe", "winrar.exe", "wmplayer.exe", "zoom.exe"}; return s; }
    static const QSet<QString>& skipApps() { static const QSet<QString> s{"lmonitor.exe", "lmonitorcore.exe", "lmonitorsensors.exe", "lmonitorwindow.exe", "memcompression", "memory compression", "msmpeng.exe", "presentmon.exe", "python.exe", "pythonw.exe", "registry", "searchindexer.exe", "secure system", "system", "system idle process"}; return s; }
    struct File { QString about, product, version; qint64 size = -1; };      // what the program's file says about itself
    static File file(const QString& path) {
        File f; QFileInfo i(path); if (i.isFile()) f.size = i.size(); DWORD n = GetFileVersionInfoSizeW(W(path), 0); if (!n) return f; QByteArray b(n, 0); if (!GetFileVersionInfoW(W(path), 0, n, b.data())) return f; void* p; UINT k; QStringList langs;
        if (VerQueryValueW(b.data(), L"\\VarFileInfo\\Translation", &p, &k) && k >= 4) for (UINT j = 0; j + 1 < k / 2; j += 2) langs << QString::asprintf("%04x%04x", ((WORD*)p)[j], ((WORD*)p)[j + 1]); langs << "040904b0" << "040904e4" << "000004b0"; bool a = false, c = false;
        for (auto& l : langs) for (int w = 0; w < 2; ++w) { bool& has = w ? c : a; if (has || !VerQueryValueW(b.data(), W("\\StringFileInfo\\" + l + (w ? "\\ProductName" : "\\FileDescription")), &p, &k) || !k) continue; has = true; (w ? f.product : f.about) = QString::fromWCharArray((wchar_t*)p, k).section(QChar(0), 0, 0); }      // (some files say it is longer than it is)
        if (VerQueryValueW(b.data(), L"\\", &p, &k) && k >= 16) { auto* v = (VS_FIXEDFILEINFO*)p; f.version = QString("%1.%2.%3.%4").arg(v->dwFileVersionMS >> 16).arg(v->dwFileVersionMS & 0xffff).arg(v->dwFileVersionLS >> 16).arg(v->dwFileVersionLS & 0xffff); } return f;
    }
    static QString stem(const QString& base) { int i = base.lastIndexOf('.'); return i > 0 ? base.left(i) : base; }
    static QString program(const QString& path) { File f = file(path); for (auto& t : {f.about, f.product}) { QString n = py::words(t); if (!n.isEmpty() && n.toUcs4().size() <= 60) return n; } return stem(Programs::base(path)); }      // what a person calls the program
    static QString norm(const QString& s) { QString r; for (QChar q : s.toLower()) if (q.isLetterOrNumber()) r += q; return r; }
    // the game's own name from its file ("God of War Ragnarök" for GoWR.exe), else its folder; "" when none is a real name
    static QString title(const QString& path) {
        if (path.isEmpty() || !QFileInfo(path).isFile()) return {}; QString p = QDir::fromNativeSeparators(path), own = norm(stem(Programs::base(path))); static const QSet<QString> generic{"client", "launcher", "executable", "application", "bootstrap", "shipping", "win64", "win32", "x64", "binaries", "bin", "game"};
        auto good = [&](const QString& t) { QString s = py::words(t), n = norm(s); if (s.isEmpty() || s.toUcs4().size() > 60 || n == own || n.isEmpty()) return QString(); bool all = true; for (auto& w : s.toLower().replace('-', ' ').split(' ', Qt::SkipEmptyParts)) all = all && generic.contains(w); return all ? QString() : s; };
        File f = file(path); QString d = good(f.about), pr = good(f.product); QStringList w = d.toLower().split(' '); if (!d.isEmpty() && (w.contains("client") || w.contains("launcher")) && !pr.isEmpty()) d.clear(); QString dir = p.section('/', 0, -2), folder = dir.section('/', -1);
        if (QStringList{"win64", "win32", "x64", "x86", "bin", "binaries", "retail", "game"}.contains(norm(folder))) folder = dir.section('/', 0, -2).section('/', -1); folder = good(folder); QString best = d.isEmpty() ? pr : d; if (!best.isEmpty() && !best.contains(' ') && !folder.isEmpty() && norm(folder) == norm(best)) return folder; return best.isEmpty() ? folder : best;
    }
    // surely no game: by its file name, or Python under another file name
    static bool never(DWORD pid, const QString& name) {
        QString low = name.toLower(); if (ignore().contains(low)) return true; static std::mutex m; static QHash<QPair<DWORD, QString>, bool> known; std::lock_guard g(m); auto key = qMakePair(pid, low); auto i = known.find(key); if (i != known.end()) return *i; QString p = Programs::path(pid); if (p.isEmpty()) return false; if (known.size() > 200) known.clear(); return known[key] = title(p).toLower() == "python";
    }
    // the path of a program Windows has run (two lists it keeps in the user's registry); "" without one
    static QHash<QString, QString>& ran() {
        static QHash<QString, QString> r = [] { QHash<QString, QString> o; for (const char* k : {"Software\\Classes\\Local Settings\\Software\\Microsoft\\Windows\\Shell\\MuiCache", "Software\\Microsoft\\Windows NT\\CurrentVersion\\AppCompatFlags\\Compatibility Assistant\\Store"}) for (QString n : Reg::names(HKEY_CURRENT_USER, k)) { if (n.endsWith(".FriendlyAppName")) n.chop(16); QString b = Programs::base(n).toLower(); if (b.endsWith(".exe") && n.contains(':')) o[b] = n; } return o; }(); return r;
    }
    static std::recursive_mutex& ranLock() { static std::recursive_mutex m; return m; }
    static QString known(const QString& exe) { std::lock_guard g(ranLock()); QString p = ran().value(exe.toLower()); return !p.isEmpty() && QFileInfo(p).isFile() ? p : QString(); }
    static void learn(const QString& exe, const QString& path) { std::lock_guard g(ranLock()); if (!ran().contains(exe.toLower())) ran()[exe.toLower()] = path; }
    static QString fileName(const QString& exe) { return exe.toLower().endsWith(".exe") ? exe.left(exe.size() - 4) : exe; }

    static QString word(const QString& w) {
        static const QHash<QString, QString> k{{"core", "Core"}, {"ryzen", "Ryzen"}, {"radeon", "Radeon"}, {"geforce", "GeForce"}, {"rtx", "RTX"}, {"gtx", "GTX"}, {"rx", "RX"}, {"arc", "Arc"}, {"iris", "Iris"}, {"xe", "Xe"}, {"uhd", "UHD"}, {"laptop", "Laptop"}, {"ti", "Ti"}, {"super", "Super"}, {"xt", "XT"}, {"xtx", "XTX"}, {"ultra", "Ultra"}, {"pro", "Pro"}, {"max", "Max"}, {"graphics", "Graphics"}};
        QString l = w.toLower(); if (k.contains(l)) return k[l]; for (QChar q : l) if (q.isDigit()) { QString u = l.toUpper(); return QStringList{"i3", "i5", "i7", "i9"}.contains(l.left(2)) ? u.left(1).toLower() + u.mid(1) : u; } return w.left(1).toUpper() + w.mid(1);
    }
    static QString words(const QStringList& l, const QString& raw) { QStringList r; for (auto& w : l) r << word(w); QString s = r.join(' ').left(40); return s.isEmpty() ? raw : s; }
    static QString cpu(const QString& raw) { QString s = rxSub(raw, "\\((r|tm)\\)|®|™", ""); s = rxSub(s, "@.*$|\\bwith\\b.*$|\\b\\d+(st|nd|rd|th)\\s+gen\\b|\\b(intel|amd|cpu|processor|\\d+-core)\\b", " "); return words(s.split(QRegularExpression("\\s+"), Qt::SkipEmptyParts), raw); }
    static QString gpu(const QString& raw) { QString s = rxSub(raw, "\\((r|tm)\\)|®|™", ""); s = rxSub(s, "\\b(nvidia|amd|intel\\(?r?\\)?|corporation|gpu)\\b", " "); QStringList w = s.split(QRegularExpression("\\s+"), Qt::SkipEmptyParts); if (w.size() > 2 && w[0].toLower() == "geforce") w.removeFirst(); return words(w, raw); }
    static QString pc(const V& y) {
        auto t = [&](const char* k) { return y[k].s().trimmed(); }; QString fam = t("family"); if (!fam.isEmpty()) return fam.left(48); QString model = t("model"), maker = t("maker"), brand = py::words(maker).section(' ', 0, 0).toLower(); while (brand.endsWith(',') || brand.endsWith('.')) brand.chop(1);
        if (!model.isEmpty() && !brand.isEmpty() && model.toLower().startsWith(brand.left(4))) return model.left(48); return (model.isEmpty() ? y["label"].s() : (maker + " " + model).trimmed()).left(48);
    }
    static QString build() { const QString k = "SOFTWARE\\Microsoft\\Windows NT\\CurrentVersion"; V b = Reg::get(HKEY_LOCAL_MACHINE, k, "CurrentBuild"), u = Reg::get(HKEY_LOCAL_MACHINE, k, "UBR"); return b.none() ? QString() : py::toStr(b) + (u.none() ? QString() : "." + py::toStr(u)); }
};
