// Lmonitor.exe: the window (the QML of lmonitor/qt/qml, its data from C++), and what stands around it: the start, the rare jobs, the cooling test's graphics load. Order of a start: lmonitor/qt/app.py.
//   (nothing) / --startup / --again   hand over to LmonitorCore.exe (jobs.h)       --window [--page NAME] [--back]   the window beside the core, started by it
//   --job [phone-map | phone-last]    the core's rare jobs                          --gpu-load SECONDS PID            the load of the cooling test
//   --no-admin [--qml FOLDER]         a run while developing; LMONITOR_DEV_CTL=FILE drives it (tools/dev.py ui)
#include <QGuiApplication>
#include <QIcon>
#include <QMouseEvent>
#include <QQmlApplicationEngine>
#include <QQmlContext>
#include <QQmlExpression>
#include <QQmlIncubationController>
#include <QQuickImageProvider>
#include <QQuickView>
#include <QQuickWindow>
#include "air.h"
#include "gpupick.h"
#include "jobs.h"
#include "keypick.h"
#include "phonelink.h"
#include "toolsobj.h"

void NoCode::say(const char* what) { static QSet<QByteArray> told; if (!told.contains(what)) { told.insert(what); Log::error("no code", what); fprintf(stderr, "no code yet: %s\n", what); } }

static QString qmlDir() { QStringList a = QCoreApplication::arguments(); int i = a.indexOf("--qml"); return i > 0 && !Updater::installed() ? QDir::cleanPath(a.value(i + 1)) : QCoreApplication::applicationDirPath() + "/qml"; }

// One picture for each beat of the window: a request that comes too soon after the last picture is held back; the next beat, or a timer, draws everything that changed meanwhile (qt/gate.py)
struct Gate : QObject {
    QQuickWindow* win; int step = 16; double last = 0; QTimer late; std::function<void()> touched;
    Gate(QQuickWindow* w, std::function<void()> t) : QObject(w), win(w), touched(std::move(t)) { late.setSingleShot(true); late.setTimerType(Qt::PreciseTimer); connect(&late, &QTimer::timeout, w, &QWindow::requestUpdate); w->installEventFilter(this); }
    static int hold(double since, int step) { return since >= .8 * step ? 0 : std::max(1, int(1.15 * step - since) + 1); }
    bool eventFilter(QObject*, QEvent* e) override {
        switch (e->type()) { case QEvent::KeyPress: case QEvent::MouseButtonPress: case QEvent::MouseButtonRelease: case QEvent::Wheel: case QEvent::TouchBegin: touched(); return false; case QEvent::UpdateRequest: break; default: return false; }
        double now = steady(); int ms = hold(1000 * (now - last), step); if (ms) { if (!late.isActive()) late.start(ms); return true; } last = now; late.stop(); return false;
    }
};

struct GameIcons : QQuickImageProvider {        // image://gameicon/<exe>: the icon in the game's own program file; empty when it is not found, then the tile keeps its letter
    GameIcons() : QQuickImageProvider(Image) {} QHash<QString, QImage> known; std::mutex cs;
    QImage requestImage(const QString& id, QSize* size, const QSize&) override {
        QString exe = QUrl::fromPercentEncoding(id.toUtf8()).toLower(); std::lock_guard g(cs); if (!known.contains(exe)) { QImage i; QString p = Names::known(exe); HICON h = 0; UINT n = 0; if (!p.isEmpty() && PrivateExtractIconsW(W(p), 0, 64, 64, &h, &n, 1, 0) == 1 && h) { i = QImage::fromHICON(h); DestroyIcon(h); } if (i.isNull()) { i = QImage(1, 1, QImage::Format_ARGB32); i.fill(Qt::transparent); } known[exe] = i; }
        QImage i = known[exe]; if (size) *size = i.size(); return i;
    }
};

static int gpuLoad(int argc, char** argv, int at) {     // Lmonitor's own small window: it draws on the strongest card, and ends itself after the time or as soon as Lmonitor is gone. No setting of the card is touched
    double secs = at + 1 < argc ? atof(argv[at + 1]) : 300; DWORD parent = at + 2 < argc ? atoi(argv[at + 2]) : 0; double end = steady() + std::clamp(secs, 5.0, 86400.0); auto all = GpuPick::adapters(); auto* best = GpuPick::strongest(all); if (best) qputenv("QT_D3D_ADAPTER_INDEX", QByteArray::number(best->i));
    qunsetenv("QT_QUICK_BACKEND"); qunsetenv("QSG_RENDER_LOOP"); qputenv("QT_D3D_MAX_FRAME_LATENCY", "4"); QQuickWindow::setGraphicsApi(QSGRendererInterface::Direct3D11); QGuiApplication app(argc, argv);      // (four pictures wait in line: with two the card stood still between them. A change here needs a new CoolingSmart::GPU_LOAD)
    QQuickView v; v.setTitle("Lmonitor - cooling test"); v.rootContext()->setContextProperty("gpuName", best && !best->name.isEmpty() ? best->name : QString("graphics card")); v.rootContext()->setContextProperty("fa", V::parse(readFile(Paths::settings()))["language"].is("fa")); v.setFlags(Qt::Tool | Qt::FramelessWindowHint | Qt::WindowStaysOnTopHint | Qt::WindowDoesNotAcceptFocus);
    v.setSource(QUrl::fromLocalFile(qmlDir() + "/GpuLoad.qml")); if (v.status() == QQuickView::Error) return 2; QRect g = app.primaryScreen()->availableGeometry(); v.setPosition(g.right() - v.width() - 24, g.bottom() - v.height() - 24); v.show(); HANDLE p = parent ? OpenProcess(SYNCHRONIZE, FALSE, parent) : 0;
    QTimer t; QObject::connect(&t, &QTimer::timeout, [&] { if (steady() >= end || (parent && (!p || WaitForSingleObject(p, 0) != WAIT_TIMEOUT))) app.quit(); }); t.start(1000); return app.exec();
}

// Runs while developing only: the window follows commands from a file, one per line, and answers in <file>.out (page, shot, move, click, wheel, key, size, js, upd, window, quit)
struct DevControl : QTimer {
    QString path; QQuickWindow* win; Backend& b; QQmlContext* ctx;
    DevControl(const QString& p, QQuickWindow* w, Backend& back) : QTimer(w), path(p), win(w), b(back), ctx(QQmlEngine::contextForObject(w)) { setInterval(250); connect(this, &QTimer::timeout, this, [this] { poll(); }); start(); }
    void poll() { QFile f(path); if (!f.exists() || !f.open(QIODevice::ReadOnly)) return; QStringList l = QString::fromUtf8(f.readAll()).split('\n', Qt::SkipEmptyParts); f.close(); if (!QFile::remove(path)) return; QByteArray o; for (auto& x : l) if (!x.trimmed().isEmpty()) o += (x.trimmed() + " -> " + run(x.trimmed()) + "\n").toUtf8(); QFile r(path + ".out"); if (r.open(QIODevice::Append)) r.write(o); }
    static QString repr(const QVariant& q) { V v = V::from(q); return v.none() ? "None" : v.isBool() ? (v.b ? "True" : "False") : QString::fromUtf8(v.json(false)); }
    QString eval(const QString& js, bool say) { QQmlExpression e(ctx, win, js); QVariant v = e.evaluate(); return e.hasError() ? "error " + e.error().toString() : say ? "ok " + repr(v) : QString("ok"); }
    void mouse(QEvent::Type t, QPointF p, Qt::MouseButton b, Qt::MouseButtons all) { QMouseEvent e(t, p, win->mapToGlobal(p), b, all, Qt::NoModifier); QCoreApplication::sendEvent(win, &e); }
    QString run(const QString& line) {
        QString c = line.section(' ', 0, 0), a = line.section(' ', 1).trimmed(); QStringList n = a.split(' ', Qt::SkipEmptyParts); auto num = [&](int i) { return n.value(i).toDouble(); }; QPointF p(num(0), num(1));
        if (c == "page") { QMetaObject::invokeMethod(win, "goTo", Q_ARG(QVariant, a)); return "ok"; } if (c == "shot") { win->show(); QString f = V(QString(a).replace('\\', '/')).json(false); return eval("contentItem.grabToImage(function (r) { r.saveToFile(" + f + ") })", false); } if (c == "js") return eval(a, true);
        if (c == "move") { mouse(QEvent::MouseMove, p, Qt::NoButton, Qt::NoButton); return "ok"; } if (c == "click") { mouse(QEvent::MouseButtonPress, p, Qt::LeftButton, Qt::LeftButton); mouse(QEvent::MouseButtonRelease, p, Qt::LeftButton, Qt::NoButton); return "ok"; } if (c == "wheel") { QWheelEvent e(p, p, QPoint(), QPoint(0, int(num(2) * 120)), Qt::NoButton, Qt::NoModifier, Qt::NoScrollPhase, false); QCoreApplication::sendEvent(win, &e); return "ok"; }
        if (c == "key") { bool ok; int k = QMetaEnum::fromType<Qt::Key>().keyToValue(("Key_" + a).toLatin1(), &ok); if (!ok) return "error no such key"; for (auto t : {QEvent::KeyPress, QEvent::KeyRelease}) { QKeyEvent e(t, k, Qt::NoModifier); QCoreApplication::sendEvent(win, &e); } return "ok"; } if (c == "size") { win->resize((int)num(0), (int)num(1)); return "ok"; }
        if (c == "upd") { b.setUpdate(V::parse(a.toUtf8())); return "ok"; } if (c == "window") { if (a == "normal") win->showNormal(); else if (a == "min") win->showMinimized(); else if (a == "hide") win->hide(); else { win->showNormal(); win->raise(); } return "ok"; } if (c == "front") { core::pinned = (DWORD)a.toULong(); return "ok"; } if (c == "quit") { QTimer::singleShot(200, qApp, &QCoreApplication::quit); return "ok"; } return "unknown command";
    }
};

// The window beside LmonitorCore (app.py: _beside_core). Closed, it ends completely; the core's icon opens it again
struct Beside : QObject {
    QQuickWindow* win; Backend& b; Tools& t; QTimer later, small; bool ended = false; int pictures = 0; static constexpr int SMALL_MS = 3000; HWND h() { return (HWND)win->winId(); }
    Beside(QQuickWindow* w, Backend& back, Tools& tools) : win(w), b(back), t(tools) {
        later.setInterval(2000); small.setSingleShot(true); connect(&later, &QTimer::timeout, this, [this] { closed(); }); connect(win, &QWindow::visibleChanged, this, [this] { closed(); }); connect(&small, &QTimer::timeout, this, [this] { rest(); }); connect(win, &QWindow::visibilityChanged, this, [this] { if (win->visibility() == QWindow::Minimized) small.start(SMALL_MS); else small.stop(); }); connect(qApp, &QCoreApplication::aboutToQuit, this, [this] { end(); });
        std::thread([this] { static const char* names[] = {"Key", "Look", "Place", "Show", "Slow", "Last", "Pair", "Quit", "Wish"}; HANDLE e[9]; for (int i = 0; i < 9; ++i) if (!(e[i] = CreateEventW(0, FALSE, FALSE, W(Core::name(names[i]))))) return; for (;;) { DWORD i = WaitForMultipleObjects(9, e, FALSE, INFINITE); if (i >= 9) return; QString s = names[i]; QMetaObject::invokeMethod(this, [this, s] { said(s); }, Qt::QueuedConnection); } }).detach();
    }
    void front() { if (win->visibility() == QWindow::Minimized) win->setWindowStates(win->windowStates() & ~Qt::WindowMinimized); else win->show(); win->raise(); win->requestActivate(); }
    void page(const QString& s) { if (s == "Slow") { Q_EMIT b.pageRequested("PC check"); t.pcCheck(); } else if (s == "Last") t.lastGame(); else if (s == "Pair") Q_EMIT b.pageRequested("Phone"); }
    void said(const QString& s) {
        if (s == "Key") b.setOverlayOn(!b.overlayOn_()); else if (s == "Look") b.nextLook(); else if (s == "Place") { V p = dropped(V::parse(readFile(Paths::in("core_place.json")))); if (p && b.S.setMany(p)) b.settingsTouched(); }      // an overlay was dragged: its new place belongs to the settings (or to the game's own)
        else if (s == "Wish") { V w = Phone::wish(); if (w.has("look")) b.setOverlayPreset(w["look"].s()); if (w.has("on")) b.setOverlayOn(bool(w["on"])); } else if (s == "Quit") qApp->quit(); else { front(); page(s); }
    }
    static V dropped(const V& d) { V o = V::map(); for (auto& p : d.pairs()) { QString k = p.first; if (k == "ov_side") { if (p.second.isStr()) o.set(k, p.second); continue; } if (k.startsWith("hud_")) k = k.mid(4); if (((k == "pos" || k == "monitor") && p.second.isStr()) || ((k == "x" || k == "y") && p.second.isInt())) o.set(p.first, p.second); } return o; }
    void end() { if (ended) return; ended = true; b.leave(); TerminateProcess(GetCurrentProcess(), 0); }      // at once: what the person has is saved. Waiting for the threads and Qt took seconds, and until then a click could not open the window again
    void closed() { if (win->isVisible()) later.stop(); else if (b.hub.busy()) later.start(); else end(); }      // something the person started still works: it is brought to its end first
    // Made small, it ends as well, a moment later: a window that has drawn and waits unseen keeps its hold on the graphics card, and the next game ran at a third of its clock. The core keeps the button in the taskbar
    void rest() {
        if (win->visibility() != QWindow::Minimized) return; if (b.hub.busy() || b.hub.rep.busy || V::from(b.update_()["state"]).in({"downloading", "ready"}) || b.blocked || !Core::alive()) return small.start(2000); QVariant r; QMetaObject::invokeMethod(win, "leaving", Q_RETURN_ARG(QVariant, r)); V d = V::parse(r.toString().toUtf8()), w = Win::placement(h()); if (!d.isMap()) d = V::map();
        d.set("window", w); static const char* k[] = {"max", "left", "top", "right", "bottom"}; for (int i = 0; i < w.size() && i < 5; ++i) d.set(k[i], w[i]); d.set("colour", (qint64)(win->color().rgb() & 0xFFFFFF)); if (writeFile(Paths::in("core_back.json"), d.json(false))) { Core::tell("Small"); win->hide(); }
    }
    void begin() {
        if (!b.back.isEmpty()) {                // it comes back: at its old place, and seen only when it has drawn (the second picture: the first one is only on its way to the screen)
            V w = V::from(b.back["window"]); Win::place(h(), w); Win::cloak(h(), true); connect(win, &QQuickWindow::frameSwapped, this, [this] { if (++pictures == 1) win->update(); else if (pictures == 2) Win::cloak(h(), false); }); QTimer::singleShot(3000, this, [this] { Win::cloak(h(), false); }); front(); if (w[0]) win->showMaximized();
        } else front();                         // (started by a task, Windows would open it behind the others)
        QStringList a = QCoreApplication::arguments(); int i = a.indexOf("--page"); QString p = i > 0 ? a.value(i + 1) : QString(), s = p == "PC check" ? "Slow" : p == "Sessions" ? "Last" : p == "Phone" ? "Pair" : ""; if (!s.isEmpty()) QTimer::singleShot(600, this, [this, s] { page(s); });
    }
};

static int window(int argc, char** argv) {
    Win::aboveNormal(true); bool beside = false, bare = false; QStringList raw; for (int i = 1; i < argc; ++i) { raw << argv[i]; beside = beside || !strcmp(argv[i], "--window"); bare = bare || !strcmp(argv[i], "--no-admin"); }
    static HANDLE one = 0; for (int i = 0, n = raw.contains("--elevated") ? 10 : 1; i < n; ++i) { one = CreateMutexW(0, FALSE, Core::dev() ? L"Local\\LmonitorWindowDev" : L"Local\\LmonitorWindow"); if (GetLastError() != ERROR_ALREADY_EXISTS) break; CloseHandle(one); one = 0; Sleep(500); } if (!one) { if (!beside) Core::tell("Show"); return 0; }      // it runs already: that one comes to the front
    GpuPick::apply(); QString cache = QDir::fromNativeSeparators(qEnvironmentVariable("LOCALAPPDATA")) + "/Lmonitor/cache"; if (QDir().mkpath(cache)) { QByteArray f = QDir::toNativeSeparators(cache + "/qsg_pipelines.bin").toLocal8Bit(); if (!qEnvironmentVariableIsSet("QSG_RHI_PIPELINE_CACHE_SAVE")) qputenv("QSG_RHI_PIPELINE_CACHE_SAVE", f); if (!qEnvironmentVariableIsSet("QSG_RHI_PIPELINE_CACHE_LOAD") && QFile::exists(QString::fromLocal8Bit(f))) qputenv("QSG_RHI_PIPELINE_CACHE_LOAD", f); }
    Pace::prepare(); QGuiApplication app(argc, argv); app.setApplicationName("Lmonitor"); app.setQuitOnLastWindowClosed(false); if (Updater::installed()) { RivaTuner::exclude("Lmonitor.exe"); RivaTuner::exclude("LmonitorCore.exe"); }
    static Backend& b = *new Backend; if (app.arguments().contains("--back")) { QString p = Paths::in("core_back.json"); V v = V::parse(readFile(p)); if (v.isMap()) b.back = v.qm(); QFile::remove(p); } b.open(); static Tools& tools = *new Tools(b); static Phone phone(b); static KeyPicker keys(b); b.hasIcons = true; b.v["phone"] = QVariant::fromValue<QObject*>(&phone); b.v["keyPicker"] = QVariant::fromValue<QObject*>(&keys);
    static QQmlApplicationEngine& engine = *new QQmlApplicationEngine; QString qml = qmlDir(); engine.addImportPath(qml); QObject::connect(&engine, &QQmlEngine::warnings, &b, [](const QList<QQmlError>& e) { for (auto& x : e) b.qmlError(x.toString()); }); engine.addImageProvider("air", new AirArt); engine.addImageProvider("gameicon", new GameIcons); engine.rootContext()->setContextProperty("backend", &b); engine.rootContext()->setContextProperty("tools", &tools);
    engine.load(QUrl::fromLocalFile(qml + "/Main.qml")); auto* win = engine.rootObjects().isEmpty() ? 0 : qobject_cast<QQuickWindow*>(engine.rootObjects()[0]); if (!win) { Log::error("start", "the window could not be loaded: " + b.qmlErrors_()); if (!bare) MessageBoxW(0, L"The window of Lmonitor could not be loaded. Installing Lmonitor again usually helps.", L"Lmonitor", MB_ICONERROR); return 1; }
    QIcon icon(qml + "/../Lmonitor.ico"); if (!icon.isNull()) { app.setWindowIcon(icon); win->setIcon(icon); } b.window = (HWND)win->winId(); static ScreenPower power; static std::vector<Gate*> gates; auto touched = [] { Q_EMIT b.touched(); b.hurry(); if (b.dark) b.screenPower(true); };
    gates.push_back(new Gate(win, touched)); b.stepped = [](int ms) { for (auto* g : gates) g->step = ms; }; b.collect = [] { engine.collectGarbage(); }; QObject::connect(&b, &BackendBase::screenBack, win, [win] { win->update(); }); QObject::connect(&app, &QGuiApplication::applicationStateChanged, &b, [](Qt::ApplicationState s) { if (s == Qt::ApplicationActive) b.wake.set(); });
    // the core draws the overlays; here only the picture on the Overlay page asks for their size, a moment later
    auto sizes = [win, qml] { static bool done = false; if (done || !win->property("onOverlay").toBool()) return; done = true; for (auto [file, at] : {std::pair("/OverlayWindow.qml", &b.bar), std::pair("/HudWindow.qml", &b.hud)}) { qsizetype n = engine.rootObjects().size(); engine.load(QUrl::fromLocalFile(qml + file)); if (engine.rootObjects().size() > n) { auto* w = qobject_cast<QQuickWindow*>(engine.rootObjects().last()); if (at == &b.hud) w->setProperty("slot", 0); at->attach(w); } } Q_EMIT b.settingsChanged(); Q_EMIT b.hudStateChanged(); };
    static QTimer page; page.setSingleShot(true); page.setInterval(1000); QObject::connect(&page, &QTimer::timeout, win, sizes); QObject::connect(win, SIGNAL(onOverlayChanged()), &page, SLOT(start())); page.start();
    static QTimer pieces; double began = steady(); QObject::connect(&pieces, &QTimer::timeout, win, [win, began] { auto* c = engine.incubationController(); if (!c || !win->property("building").toBool() || steady() - began > 10) pieces.stop(); else if (win->isVisible()) c->incubateFor(10); }); pieces.start(0);      // the first page of a window that comes back is built in steps of 10 ms, and between two of them the window draws
    static QTimer screens; screens.setSingleShot(true); screens.setInterval(300); QObject::connect(&screens, &QTimer::timeout, &b, [] { Q_EMIT b.screensChanged(); Q_EMIT b.settingsChanged(); }); auto watch = [](QScreen* s) { QObject::connect(s, &QScreen::geometryChanged, &screens, [] { screens.start(); }); }; for (auto* s : app.screens()) watch(s);
    QObject::connect(&app, &QGuiApplication::screenAdded, &screens, [watch](QScreen* s) { watch(s); screens.start(); }); QObject::connect(&app, &QGuiApplication::screenRemoved, &screens, [] { screens.start(); }); QObject::connect(&app, &QGuiApplication::primaryScreenChanged, &screens, [] { screens.start(); });
    power.start([](bool on) { b.post([on] { b.screenPower(on); }); }); static Beside& core = *new Beside(win, b, tools); QObject::connect(&b, &BackendBase::mandatoryShown, win, [] { core.front(); }); if (b.blocked) QTimer::singleShot(0, win, [] { core.front(); }); Log::note("start", QString("Lmonitor %1 started by hand%2").arg(APP_VERSION, isAdmin() ? "" : " (no administrator rights)"));
    core.begin(); if (Core::dev() && bare && !Updater::installed()) new DevControl(qEnvironmentVariable("LMONITOR_DEV_CTL"), win, b); b.start(); return app.exec();
}

int main(int argc, char** argv) {
    auto at = [&](const char* a) { for (int i = 1; i < argc; ++i) if (!strcmp(argv[i], a)) return i; return 0; }; if (int i = at("--gpu-load")) return gpuLoad(argc, argv, i);
    if (at("--job")) { bool map = at("phone-map"); std::unique_ptr<QCoreApplication> app(map ? new QGuiApplication(argc, argv) : new QCoreApplication(argc, argv)); return Jobs::go(app->arguments(), qmlDir()); }      // (only the map needs Qt's drawing part)
    if (!at("--window")) {
        QCoreApplication app(argc, argv); QStringList a = app.arguments(); bool ask = !isAdmin() && !at("--no-admin") && !at("--elevated");
        if (ask && Updater::installed()) { if (at("--again") || !Quiet::open()) Win::asAdmin("--elevated"); return 0; }      // the task that may start it without a question, else Windows asks (No: it stays closed)
        if (Launcher::handOver(a)) return 0; if (ask && Win::asAdmin("--elevated")) return 0;
    }
    return window(argc, argv);
}
