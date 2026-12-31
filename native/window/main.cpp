// The window of Lmonitor without Python: the same QML (lmonitor/qt/qml), its data from C++. Not finished and not in any installer: see README.md here.
//   LmonitorWindow.exe /qml FOLDER [/recorded FILE] [/page NAME] [/shot FILE] [/after MS] [/size WxH]
//   /recorded: values the Python window gave, for every member that has no code here yet (tests only: they are not live). /shot: a picture after /after ms, then the end.
#include <QApplication>
#include <QElapsedTimer>
#include <QFile>
#include <QIcon>
#include <QJsonDocument>
#include <QJsonObject>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQuickWindow>
#include <QScreen>
#include <QTimer>
#include <cstdio>
#include "air.h"
#include "contract.h"
#include "pace.h"

void Missing::say(const char* what) { static QSet<QByteArray> told; if (!told.contains(what)) { told.insert(what); fprintf(stderr, "no code yet: %s\n", what); } }

class Window : public BackendBase {
public:
    using BackendBase::BackendBase;
    void pace(double hz) override { bool saver = settings_().value("motion") == "saver" || settings_().value("ui_solid").toBool(); Pace::set(Pace::step(hz, saver)); }
    void quitApp() override { QCoreApplication::quit(); }
};

int main(int argc, char** argv) {
    QElapsedTimer t; t.start(); Pace::prepare(); QApplication app(argc, argv); app.setApplicationName("Lmonitor"); app.setQuitOnLastWindowClosed(true);
    QHash<QString, QString> o; QStringList a = app.arguments(); for (int i = 1; i + 1 < a.size(); ++i) if (a[i].startsWith('/')) { o[a[i].mid(1)] = a[i + 1]; ++i; }
    Window backend; ToolsBase tools; PhoneBase phone; KeyPickerBase keys;
    if (o.contains("recorded")) {
        QFile f(o["recorded"]); if (!f.open(QIODevice::ReadOnly)) { fprintf(stderr, "no file %s\n", qPrintable(o["recorded"])); return 2; }
        QJsonObject all = QJsonDocument::fromJson(f.readAll()).object(); auto give = [&](const char* k, QHash<QString, QVariant>& v) { QJsonObject m = all[QLatin1String(k)].toObject(); for (auto i = m.begin(); i != m.end(); ++i) v[i.key()] = i.value().toVariant(); };
        give("backend", backend.v); give("tools", tools.v); give("backend.phone", phone.v); give("backend.keyPicker", keys.v);
    }
    backend.v["phone"] = QVariant::fromValue<QObject*>(&phone); backend.v["keyPicker"] = QVariant::fromValue<QObject*>(&keys);
    QQmlApplicationEngine engine; QString qml = o["qml"]; engine.addImportPath(qml); QObject::connect(&engine, &QQmlEngine::warnings, [](const QList<QQmlError>& e) { for (auto& x : e) fprintf(stderr, "qml: %s\n", qPrintable(x.toString())); });
    engine.addImageProvider("air", new AirArt); engine.rootContext()->setContextProperty("backend", &backend); engine.rootContext()->setContextProperty("tools", &tools); engine.load(QUrl::fromLocalFile(qml + "/Main.qml"));
    if (engine.rootObjects().isEmpty()) return 1; auto* win = qobject_cast<QQuickWindow*>(engine.rootObjects()[0]); if (!win) return 1;
    bool drew = false; QObject::connect(win, &QQuickWindow::frameSwapped, &app, [&] { if (!drew) { drew = true; printf("first picture %lld ms\n", t.elapsed()); fflush(stdout); } });
    if (o.contains("size")) win->resize(o["size"].section('x', 0, 0).toInt(), o["size"].section('x', 1).toInt());
    win->show();
    if (o.contains("page")) QTimer::singleShot(300, win, [&] { QMetaObject::invokeMethod(win, "goTo", Q_ARG(QVariant, o["page"])); });
    if (o.contains("shot")) QTimer::singleShot(o.value("after", "2500").toInt(), win, [&] { bool ok = win->grabWindow().save(o["shot"]); printf("shot %d\n", ok); fflush(stdout); app.quit(); });
    return app.exec();
}
