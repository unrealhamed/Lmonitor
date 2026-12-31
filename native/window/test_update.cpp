#include "updater.h"
#include "test.h"
int main(int c, char** v) {
    return answer(c, v, [](const QString& w, const V& a) -> V {
        auto b = [](const V& x) { return QByteArray::fromHex(x.s().toLatin1()); };
        if (w == "key") { static QByteArray k; k = a.s().toLatin1(); Updater::KEY = k.constData(); return true; } if (w == "web") { Updater::API = a[0].s(); Updater::WEB = a[1].s(); return true; }
        if (w == "sig") return Ed25519::verify(b(a[0]), b(a[1]), b(a[2])); if (w == "ver") { auto r = Updater::ver(a); V l = V::list(); for (int n : r) l.push(n); return l; } if (w == "notes") return Updater::notes(a); if (w == "doc") return Updater::verified(a); if (w == "must") return Updater::required(a[0], a[1].s()); if (w == "info") return Updater::info(a[0], a[1]);
        if (w == "latest") try { return Updater::latest(a.s()); } catch (Updater::Error& e) { return V::list({"error", Updater::plain(e)}); }
        if (w == "download") { V l = V::list(); try { QString p = Updater::download(a[0], a[1].s(), [&](qint64 d, qint64 t) { l = V::list({d, t}); }); return V::list({QFileInfo(p).fileName(), l, Updater::matches(p, a[0]["size"], a[0]["sha256"])}); } catch (Updater::Error& e) { return V::list({"error", e.file, Updater::plain(e), QDir(a[1].s()).entryList(QDir::Files).size()}); } }
        if (w == "script") return QString::fromUtf8(readFile(Updater::script(a[0].s(), a[1].s(), a[2].whole(), a[3].s(), a[4].s()))); if (w == "result") return Updater::result(a.s()); return "?";
    });
}
