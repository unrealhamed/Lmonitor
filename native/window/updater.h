// New versions from GitHub's releases (lmonitor/updater.py, lmonitor/ed25519.py): only a manifest signed with the release key makes an update required,
// and only a file with the size and SHA-256 that was promised is ever started.
#pragma once
#include "../start/safe.h"
#include <QCryptographicHash>
#include <QUrl>
#include "hub.h"
#include <winhttp.h>

// Is a text signed by the holder of a key? Ed25519 (RFC 8032), only the checking side: nothing here is secret, so it need not take the same time for every number
struct Ed25519 {
    typedef unsigned __int128 W; typedef quint64 F[5]; static constexpr quint64 M = (1ull << 51) - 1; struct P { F x, y, z, t; };      // numbers modulo 2^255 - 19 in five parts of 51 bits
    static void set(F r, quint64 v) { r[0] = v; r[1] = r[2] = r[3] = r[4] = 0; } static void add(F r, const F a, const F b) { for (int i = 0; i < 5; ++i) r[i] = a[i] + b[i]; carry(r); }
    static void sub(F r, const F a, const F b) { static const quint64 k[5] = {0x1FFFFFFFFFFFB4, 0x1FFFFFFFFFFFFC, 0x1FFFFFFFFFFFFC, 0x1FFFFFFFFFFFFC, 0x1FFFFFFFFFFFFC}; for (int i = 0; i < 5; ++i) r[i] = a[i] + k[i] - b[i]; carry(r); }
    static void carry(F r) { for (int n = 0; n < 2; ++n) { for (int i = 0; i < 4; ++i) { r[i + 1] += r[i] >> 51; r[i] &= M; } r[0] += 19 * (r[4] >> 51); r[4] &= M; } }
    static void mul(F r, const F a, const F b) { W t[5] = {}; for (int i = 0; i < 5; ++i) for (int j = 0; j < 5; ++j) t[(i + j) % 5] += (W)a[i] * b[j] * (i + j > 4 ? 19 : 1); F o; W c = 0; for (int i = 0; i < 5; ++i) { t[i] += c; o[i] = (quint64)t[i] & M; c = t[i] >> 51; } W l = (W)o[0] + c * 19; o[0] = (quint64)l & M; o[1] += (quint64)(l >> 51); memcpy(r, o, sizeof o); carry(r); }
    static void pack(quint8 o[32], const F a) { F t; memcpy(t, a, sizeof t); carry(t); quint64 q = (t[0] + 19) >> 51; for (int i = 1; i < 5; ++i) q = (t[i] + q) >> 51; t[0] += 19 * q; for (int i = 0; i < 4; ++i) { t[i + 1] += t[i] >> 51; t[i] &= M; } t[4] &= M; memset(o, 0, 32); for (int i = 0; i < 255; ++i) if (t[i / 51] >> (i % 51) & 1) o[i / 8] |= 1 << (i % 8); }
    static void unpack(F r, const quint8 s[32]) { set(r, 0); for (int i = 0; i < 255; ++i) if (s[i / 8] >> (i % 8) & 1) r[i / 51] |= 1ull << (i % 51); }
    static bool same(const F a, const F b) { quint8 x[32], y[32]; pack(x, a); pack(y, b); return !memcmp(x, y, 32); }
    // a^e, e = 2^n - minus shifted as asked: all three powers needed here are "all ones" but for their last bits
    static void pow(F r, const F a, int bits, unsigned low, int lows) { F o; set(o, 1); for (int i = bits - 1; i >= 0; --i) { mul(o, o, o); if (i >= lows || low >> i & 1) mul(o, o, a); } memcpy(r, o, sizeof o); }
    static void inv(F r, const F a) { pow(r, a, 255, 11, 5); }                                  // p - 2 = 2^255 - 21
    static const F& d() { static F v; static bool ok = [] { F a, b, z; set(a, 121665); set(b, 121666); inv(b, b); mul(v, a, b); set(z, 0); sub(v, z, v); return true; }(); (void)ok; return v; }
    static bool point(P& p, const quint8 s[32]) {
        quint8 c[32]; unpack(p.y, s); pack(c, p.y); quint8 t[32]; memcpy(t, s, 32); t[31] &= 127; if (memcmp(c, t, 32)) return false; F one, u, v, w, x; set(one, 1); mul(w, p.y, p.y); sub(u, w, one); mul(v, w, d()); add(v, v, one); inv(v, v); mul(w, u, v);      // x^2
        pow(x, w, 252, 14, 4); F q; mul(q, x, x);                                                // (p + 3) / 8 = 2^252 - 2
        if (!same(q, w)) { F i, two; set(two, 2); pow(i, two, 253, 27, 5); mul(x, x, i); mul(q, x, x); if (!same(q, w)) return false; }      // the root of -1: 2^((p - 1) / 4), (p - 1) / 4 = 2^253 - 5
        pack(c, x); bool odd = c[0] & 1, want = s[31] >> 7; if (odd != want) { F z; set(z, 0); if (same(x, z)) return false; sub(x, z, x); } memcpy(p.x, x, sizeof x); set(p.z, 1); mul(p.t, p.x, p.y); return true;
    }
    static void add(P& r, const P& p, const P& q) { F a, b, c, e, f, g, h, k, m; sub(a, p.y, p.x); sub(b, q.y, q.x); mul(a, a, b); add(b, p.x, p.y); add(c, q.x, q.y); mul(b, b, c); mul(c, p.t, q.t); mul(c, c, d()); add(c, c, c); mul(e, p.z, q.z); add(e, e, e); sub(f, b, a); sub(g, e, c); add(h, e, c); add(k, b, a); mul(m, f, g); mul(r.y, h, k); mul(r.z, g, h); mul(r.t, f, k); memcpy(r.x, m, sizeof m); }
    static P times(const quint8 s[32], const P& p) { P r; set(r.x, 0); set(r.y, 1); set(r.z, 1); set(r.t, 0); for (int i = 255; i >= 0; --i) { add(r, r, r); if (s[i / 8] >> (i % 8) & 1) add(r, r, p); } return r; }
    static int cmp(const quint64 a[4], const quint64 b[4]) { for (int i = 3; i >= 0; --i) if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1; return 0; }
    static const quint64* order() { static const quint64 q[4] = {0x5812631A5CF5D3ED, 0x14DEF9DEA2F79CD6, 0, 0x1000000000000000}; return q; }
    static bool verify(const QByteArray& key, const QByteArray& text, const QByteArray& sig) {
        if (key.size() != 32 || sig.size() != 64) return false; auto* k = (const quint8*)key.constData(); auto* s = (const quint8*)sig.constData(); P A, R, B; quint64 n[4]; memcpy(n, s + 32, 32); if (cmp(n, order()) >= 0 || !point(A, k) || !point(R, s)) return false;
        quint8 by[32]; memset(by, 0x66, 32); by[0] = 0x58; if (!point(B, by)) return false; QByteArray h = QCryptographicHash::hash(sig.left(32) + key + text, QCryptographicHash::Sha512); quint64 r[4] = {};
        for (int i = 511; i >= 0; --i) { for (int j = 3; j; --j) r[j] = r[j] << 1 | r[j - 1] >> 63; r[0] = r[0] << 1 | ((quint8)h[i / 8] >> (i % 8) & 1); if (cmp(r, order()) >= 0) { quint64 borrow = 0; for (int j = 0; j < 4; ++j) { W t = (W)r[j] - order()[j] - borrow; r[j] = (quint64)t; borrow = t >> 64 ? 1 : 0; } } }
        P left = times(s + 32, B), right; add(right, R, times((quint8*)r, A)); F a, b; mul(a, left.x, right.z); mul(b, right.x, left.z); if (!same(a, b)) return false; mul(a, left.y, right.z); mul(b, right.y, left.z); return same(a, b);
    }
};

struct Updater {
    struct Error { QString text; int status = 0; DWORD net = 0; bool file = false, disk = false, cert = false, bad = false; };      // file: not the right one; disk: Windows did not let it be written; bad: half an answer
    static inline QString API = "https://api.github.com", WEB = "https://github.com"; static inline const char* KEY = "fec67974128841883ae59dbc34b0ea61d49c0b458eb60ad9c56e4972a1d7e768"; static QString page() { return WEB + "/" + REPO + "/releases"; }
    typedef std::vector<int> Ver;
    static Ver ver(const V& v) { Ver r; auto m = rx("^v?(\\d+(?:\\.\\d+)*)", false).match(py::toStr(v).trimmed()); if (m.hasMatch()) for (auto& x : m.captured(1).split('.')) r.push_back(x.toInt()); return r; } static QString text(const Ver& v) { QStringList l; for (int n : v) l << QString::number(n); return l.join('.'); }
    static QString notes(const V& body) {      // the release's own text without Markdown marks, pictures and links
        QStringList out; for (QString l : py::toStr(body).remove('\r').split('\n')) { l = rxSub(l, "!\\[[^\\]]*\\]\\([^)]*\\)", ""); l.replace(QRegularExpression("\\[([^\\]]*)\\]\\([^)]*\\)"), "\\1"); l = rxSub(l, "[*_`]+", "").trimmed(); l = rxSub(l, "^#+\\s*", ""); if (l.startsWith("- ") || l.startsWith("+ ")) l = QString::fromUtf8("•  ") + l.mid(2); if (!l.isEmpty()) out << py::cut(l, 160); if (out.size() >= 14) break; } return out.join('\n');
    }

    // ---- the network
    template <class F> static void get(const QString& url, F got, int secs = 15) {      // got(bytes, n, expected or -1) -> go on?
        struct H { HINTERNET h; ~H() { if (h) WinHttpCloseHandle(h); } }; auto fail = [](DWORD e) { Error x; x.net = e; x.cert = e == ERROR_WINHTTP_SECURE_FAILURE || e == ERROR_WINHTTP_SECURE_INVALID_CA; x.bad = e == ERROR_WINHTTP_INVALID_SERVER_RESPONSE; throw x; }; URL_COMPONENTS u = {sizeof u}; std::wstring w = url.toStdWString(); u.dwHostNameLength = u.dwUrlPathLength = u.dwExtraInfoLength = (DWORD)-1; if (!WinHttpCrackUrl(w.c_str(), 0, 0, &u)) fail(GetLastError());
        H s{WinHttpOpen(L"Lmonitor", WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, 0, 0, 0)}; if (!s.h) fail(GetLastError()); WinHttpSetTimeouts(s.h, secs * 1000, secs * 1000, secs * 1000, secs * 1000); std::wstring host(u.lpszHostName, u.dwHostNameLength), path(u.lpszUrlPath); H c{WinHttpConnect(s.h, host.c_str(), u.nPort, 0)}; if (!c.h) fail(GetLastError());
        H r{WinHttpOpenRequest(c.h, L"GET", path.c_str(), 0, 0, 0, u.nScheme == INTERNET_SCHEME_HTTPS ? WINHTTP_FLAG_SECURE : 0)}; if (!r.h || !WinHttpSendRequest(r.h, 0, 0, 0, 0, 0, 0) || !WinHttpReceiveResponse(r.h, 0)) fail(GetLastError());
        DWORD code = 0, n = 4; WinHttpQueryHeaders(r.h, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, 0, &code, &n, 0); if (code >= 400) { Error x; x.status = (int)code; x.text = QString("HTTP %1").arg(code); throw x; } quint64 size = 0; n = sizeof size; qint64 want = WinHttpQueryHeaders(r.h, WINHTTP_QUERY_CONTENT_LENGTH | WINHTTP_QUERY_FLAG_NUMBER64, 0, &size, &n, 0) ? (qint64)size : -1;
        std::vector<char> b(65536); for (;;) { DWORD k = 0; if (!WinHttpReadData(r.h, b.data(), (DWORD)b.size(), &k)) fail(GetLastError()); if (!k || !got(b.data(), (int)k, want)) break; }
    }
    static QByteArray read(const QString& url, int most) { QByteArray o; get(url, [&](const char* p, int n, qint64) { o.append(p, std::min(n, most - (int)o.size())); return o.size() < most; }); return o; }

    // ---- what a release says
    static V verified(const V& doc) {           // the manifest's own text, or nothing when it is not signed with the release key or is no manifest of Lmonitor
        if (!doc.isMap()) return {}; auto b64 = [](const V& v, QByteArray& o) { if (!v.isStr()) return false; auto r = QByteArray::fromBase64Encoding(v.s().toLatin1(), QByteArray::AbortOnBase64DecodingErrors); o = *r; return bool(r); }; QByteArray raw, sig; if (!b64(doc["payload"], raw) || !b64(doc["signature"], sig) || !Ed25519::verify(QByteArray::fromHex(KEY), raw, sig)) return {};
        bool ok; V m = V::parse(raw, &ok); return ok && m.isMap() && m["product"].is("Lmonitor") && !ver(m["version"]).empty() && rxHas(py::toStr(m["installer"]), "\\ALmonitor_Setup_[\\d.]+\\.exe\\z", false) && m["size"].isInt() && m["size"].i > 0 && rxHas(py::toStr(m["sha256"]), "\\A[0-9a-f]{64}\\z", false) ? m : V();
    }
    static bool required(const V& m, const QString& cur) { Ver n = ver(m["version"]), c = ver(cur), f = ver(m["min_version"] ? m["min_version"] : V("")); if (n.empty() || c.empty() || n <= c) return false; return (m["mandatory"].isBool() && m["mandatory"].b) || (!f.empty() && c < f); }
    static V info(const V& m, const V& tag_) { QString tag = tag_ ? tag_.s() : "v" + m["version"].s(); return V::map({{"version", m["version"]}, {"name", m["installer"]}, {"size", m["size"]}, {"sha256", m["sha256"]}, {"url", page() + "/download/" + tag + "/" + m["installer"].s()}, {"page", page() + "/tag/" + tag}, {"notes", ""}, {"reason_en", m.get("reason_en", "")}, {"reason_fa", m.get("reason_fa", "")}}); }
    static V manifest(const QString& tag, bool sure) { try { bool ok; V d = V::parse(read(page() + "/download/" + tag + "/lmonitor-update.json", 65536), &ok); return ok ? d : V(); } catch (Error& e) { if (sure && e.status != 404) throw; return {}; } }      // sure: a lost connection does not mean that there is none
    static V newest(const V& rels) { V best = V::map(); for (auto& r : rels.items()) { if (r["draft"] || ver(r["tag_name"]).empty()) continue; if (!best || ver(best["tag_name"]) < ver(r["tag_name"])) best = r; } return best; }
    static V latest(const QString& cur) {
        bool listed = true; V rel; try { bool ok; V l = V::parse(read(API + "/repos/" + REPO + "/releases?per_page=20", 8 << 20), &ok); if (!ok || !l.isList()) { Error e; e.bad = true; throw e; } rel = newest(l); } catch (Error& e) {
            if (e.status != 403 && e.status != 429) throw; V l = V::list(); auto i = rx("/releases/tag/([^\"'<>\\s]+)", false).globalMatch(QString::fromUtf8(read(page() + ".atom", 8 << 20))); while (i.hasNext()) { QString t = i.next().captured(1); l.push(V::map({{"tag_name", t}, {"html_url", page() + "/tag/" + t}})); } rel = newest(l); listed = false; }      // GitHub's limit (60 an hour): the page's own feed
        Ver n = ver(rel["tag_name"]), c = ver(cur); if (n.empty() || c.empty() || n <= c) return {}; QString tag = rel["tag_name"].s(); V doc = manifest(tag, !listed), m = verified(doc);
        if (m && ver(m["version"]) == n) { doc.set("tag", tag); V i = info(m, tag); return i.set("page", rel["html_url"] ? rel["html_url"] : i["page"]).set("notes", notes(rel["body"] ? rel["body"] : V(""))).set("mandatory", required(m, cur)).set("manifest", doc).set("signed", true); }
        if (!listed) return {}; QString want = "Lmonitor_Setup_" + text(n) + ".exe";      // no signed manifest: an optional update, only with the installer of this very version
        for (auto& a : rel["assets"].items()) { QString url = a["browser_download_url"].s(), d = a["digest"].s(); if (a["name"].is(want) && QUrl(url).host() == QUrl(WEB).host()) return V::map({{"version", text(n)}, {"url", url}, {"name", want}, {"size", a["size"]}, {"page", rel["html_url"].s()}, {"notes", notes(rel["body"] ? rel["body"] : V(""))}, {"sha256", d.startsWith("sha256:") ? V(d.mid(7)) : V()}, {"mandatory", false}, {"signed", false}}); } return {};
    }

    // ---- the file
    static QString hash(const QString& path) { QFile f(path); QCryptographicHash h(QCryptographicHash::Sha256); return f.open(QIODevice::ReadOnly) && h.addData(&f) ? QString::fromLatin1(h.result().toHex()) : QString(); }
    static bool matches(const QString& path, const V& size, const V& sha) { return (size.none() || QFileInfo(path).size() == size.whole()) && hash(path) == sha.s().toLower(); }
    static QString download(const V& i, const QString& folder, std::function<void(qint64, qint64)> said) {
        auto stop = [](const QString& t, bool file = false) { Error e; e.text = t; e.file = file; throw e; }; if (i["mandatory"] && !(i["signed"] && i["sha256"] && i["size"])) stop("The information of this update is not complete."); QString sha = i["sha256"].s().toLower(); if (!rxHas(sha, "\\A[0-9a-f]{64}\\z", false)) stop("We could not make sure this version is safe. Download it from the release page.");
        QDir().mkpath(folder); QString path = folder + "\\" + i["name"].s(); QFile f(path + ".part"); struct Gone { QFile& f; ~Gone() { f.close(); f.remove(); } }; auto disk = [&] { Error e; e.disk = true; e.net = GetLastError(); e.text = f.errorString(); throw e; }; if (!f.open(QIODevice::WriteOnly)) disk(); qint64 done = 0, total = i["size"].whole(); QCryptographicHash h(QCryptographicHash::Sha256);
        { Gone gone{f}; try { get(i["url"].s(), [&](const char* p, int n, qint64) { if (f.write(p, n) != n) disk(); h.addData(QByteArrayView(p, n)); done += n; if (total && done > total) stop("The downloaded file was not complete. Try again.", true); said(done, total); return true; }, 60); } catch (Error& e) { if (e.status == 404 || e.status == 410) stop(QString("The new version was not found on the download page (error %1).").arg(e.status)); throw; }
          if (total && done < total) { Error e; e.net = ERROR_WINHTTP_CONNECTION_ERROR; throw e; } if (QString::fromLatin1(h.result().toHex()) != sha) stop("The downloaded file was not the right one, so it was not installed.", true); if (!f.flush()) disk(); f.close(); if (!MoveFileExW(W(f.fileName()), W(path), MOVEFILE_REPLACE_EXISTING)) disk(); }
        return path;
    }
    static QString plain(const Error& e) {      // in words for people; its own text goes to error.log
        Log::note("update", QString("net %1, status %2: %3").arg(e.net).arg(e.status).arg(e.text)); if (e.cert) return "Windows could not make a safe connection to GitHub."; if (e.status || e.bad) return "GitHub did not answer. Try again later."; if (e.disk) return e.net == ERROR_DISK_FULL || e.net == ERROR_HANDLE_DISK_FULL ? "There is not enough free space on the drive." : "Windows did not let Lmonitor save the file."; return e.net ? "No internet connection right now. Lmonitor tries again later." : e.text;
    }

    // ---- where it is kept, and how it is installed
    static bool installed() { static const bool b = QFileInfo(QCoreApplication::applicationFilePath()).fileName().compare("Lmonitor.exe", Qt::CaseInsensitive) == 0; return b; } static QString exe() { return QDir::toNativeSeparators(QCoreApplication::applicationFilePath()); }
    static QString oldFolder() { QString d = qEnvironmentVariable("LOCALAPPDATA"); return (d.isEmpty() ? QDir::toNativeSeparators(QDir::tempPath()) : d) + "\\Lmonitor\\updates"; }
    static QString folder() {                   // beside the installed program: under Program Files only administrators can write there, so nobody can swap the checked file
        if (!installed()) return oldFolder(); QString d = QFileInfo(exe()).path(); d = QDir::toNativeSeparators(d) + "\\updates"; QDir().mkpath(d); QFile f(d + "\\.write"); if (!f.open(QIODevice::WriteOnly)) return oldFolder(); f.close(); f.remove(); return d;
    }
    static QString script(QString setup, QString exe, qint64 pid, const QString& version, QString folder) {      // waits until Lmonitor has ended, installs, writes down how it went, starts Lmonitor again
        QDir().mkpath(folder); QString out = folder + "\\install_update.cmd", image = QFileInfo(exe).fileName(), log = folder + "\\install_log.txt", result = folder + "\\install_result.txt", seen = folder + "\\running.txt"; for (QString* p : {&setup, &exe, &image, &log, &result, &seen}) p->replace("%", "%%"); const QString S = "%SystemRoot%\\System32\\";
        QStringList l{"@echo off", S + "chcp.com 65001 >nul", "setlocal DisableDelayedExpansion", "set /a n=0", ":wait", S + QString("tasklist.exe /FI \"PID eq %1\" /NH > \"").arg(pid) + seen + "\" 2>nul", S + "findstr.exe /I /C:\"" + image + "\" \"" + seen + "\" >nul", "if errorlevel 1 goto run", "set /a n+=1", "if %n% geq 60 goto run", S + "ping.exe -n 2 127.0.0.1 >nul", "goto wait", ":run", "set /a n=0", ":core",
            S + "tasklist.exe /FI \"IMAGENAME eq LmonitorCore.exe\" /NH > \"" + seen + "\" 2>nul", S + "findstr.exe /I /C:\"LmonitorCore.exe\" \"" + seen + "\" >nul", "if errorlevel 1 goto setup", "set /a n+=1", "if %n% geq 12 " + S + "taskkill.exe /F /IM LmonitorCore.exe >nul 2>&1", "if %n% geq 15 goto setup", S + "ping.exe -n 2 127.0.0.1 >nul", "goto core", ":setup", "del \"" + seen + "\" >nul 2>&1", S + "ping.exe -n 2 127.0.0.1 >nul",
            "\"" + setup + "\" /SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS /LOG=\"" + log + "\"", "> \"" + result + "\" echo %errorlevel% " + version, "start \"\" \"" + exe + "\""};
        QFile f(out); if (!f.open(QIODevice::WriteOnly) || f.write((l.join("\r\n") + "\r\n").toUtf8()) < 0) { Error e; e.text = f.errorString(); throw e; } return out;
    }
    static void begin(const QString& script) {
        std::wstring cmd = ("\"" + sys32("cmd.exe") + "\" /d /c \"" + script + "\"").toStdWString(); STARTUPINFOW s = {sizeof s}; PROCESS_INFORMATION p; if (!CreateProcessW(W(sys32("cmd.exe")), cmd.data(), 0, 0, FALSE, CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP, 0, 0, &s, &p)) { Error e; e.text = qt_error_string((int)GetLastError()); throw e; } CloseHandle(p.hThread); CloseHandle(p.hProcess);
    }
    static V result(const QString& folder) {      // [setup's code, version] of the last install, once
        QString p = folder + "\\install_result.txt"; bool there; QStringList l = QString::fromLatin1(readFile(p, &there)).split(QRegularExpression("\\s+"), Qt::SkipEmptyParts); if (!there) return {}; QFile::remove(p); bool ok = false; int c = l.isEmpty() ? 0 : l[0].toInt(&ok); return ok ? V::list({c, l.value(1)}) : V();
    }
};

// "Open without asking" (native/start): is it possible here, and the start itself from a Lmonitor.exe without rights
struct Quiet {
    static QString exe() { return QString::fromStdWString(safe::start()); }
    static bool ready() {                       // the installer put the small program there, for this very folder, and nobody else may change a file in it
        static const bool y = [] { QString d = QDir::toNativeSeparators(QCoreApplication::applicationDirPath()); if (!Updater::installed() || exe().isEmpty() || QString::fromStdWString(safe::folder()).compare(d, Qt::CaseInsensitive)) return false; safe::Folder a, b; return QFile::exists(exe()) && a.take(QDir::toNativeSeparators(QFileInfo(exe()).path()).toStdWString()) && b.take(d.toStdWString()); }(); return y;
    }
    static bool open() {                        // -> it opens (or is open already); false: Windows has to ask
        if (!ready()) return false; HANDLE ev[] = {CreateEventW(0, TRUE, FALSE, safe::YES), CreateEventW(0, TRUE, FALSE, safe::NO)}; AllowSetForegroundWindow(ASFW_ANY); bool ok = run(sys32("schtasks.exe"), {"/Run", "/TN", QString::fromWCharArray(safe::TASK)}, 8000).code == 0 && WaitForMultipleObjects(2, ev, FALSE, 8000) == WAIT_OBJECT_0; for (HANDLE h : ev) if (h) CloseHandle(h); return ok;
    }
};
