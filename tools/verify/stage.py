"""Lmonitor's real window from the source, on a made-up PC (replay.py), with a fixed clock and a frozen copy of the data: the same picture every time.
It stands outside the screen and takes no focus. Not started by hand: pictures.py and flows.py do it.
   stage.py ROOT PROFILE OUT PC passes=fa-dark-1920,... [only=home,...] [window]      ROOT: which source (this one, or 1.44.0's for the approved pictures)"""
import ctypes
import json
import math
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT, PROFILE, OUT = (os.path.abspath(x) for x in sys.argv[1:4]); PCNAME = sys.argv[4]
ARGS = sys.argv[5:]
opt = lambda k, d="": next((a[len(k) + 1:] for a in ARGS if a.startswith(k + "=")), d)
PASSES, ONLY = opt("passes").split(","), [x for x in opt("only").split(",") if x]
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "log_%s.txt" % PASSES[0]), "w", encoding="utf-8", buffering=1)
sys.stdout = sys.stderr = LOG
sys.path[:0] = [ROOT, HERE]
os.chdir(ROOT)
os.environ.update(APPDATA=PROFILE, LMONITOR_DEV_CTL="unused")
import replay                                                                 # noqa: E402

BASE = json.load(open(os.path.join(PROFILE, "when.json")))["t"]
FAKE = replay.Fake(replay.PCS[PCNAME], stand=0)
E = FAKE.install(BASE)
ctypes.windll.user32.MessageBoxW = lambda *a: print("BOX", a[1]) or 1
from PySide6.QtCore import Slot, QEvent, QObject, QRectF, Qt, QTimer, QMetaObject, Q_ARG      # noqa: E402
from PySide6.QtGui import QImage, QKeyEvent                                                       # noqa: E402
from PySide6.QtQml import QQmlEngine, QQmlExpression                                      # noqa: E402
from PySide6.QtQuick import QQuickWindow                                                  # noqa: E402
E.Autostart.set = classmethod(lambda c, on: "")
E.WinApi.single_instance = staticmethod(lambda *a, **k: True)
import lmonitor.updater as UP                                                 # noqa: E402
UP.latest = lambda *a, **k: None                                              # (the public version is newer than the still copy: its window lay on every picture)
E.WinApi.is_admin = classmethod(lambda c: False)                              # (the approved pictures were taken without administrator rights; the tests may run with them)
E.WinApi.fullscreen_app = classmethod(lambda c, *a, **k: False)
E.NetUsage._load = lambda s: None                                             # (Windows' own records need administrator rights and change every minute)
E.Storage.cache_locations = staticmethod(lambda: [])
E.Storage.scan_caches = lambda s: s.__dict__.update(caches={}, scanned=True, version=s.version + 1)
KEPT = json.load(open(os.path.join(PROFILE, "windows.json"), encoding="utf-8"))      # (pictures.windows_now)
E.PowerManager.plans = classmethod(lambda c: [dict(x) for x in KEPT["plans"]])
E.PowerManager.active = classmethod(lambda c: next(({"guid": x["guid"], "name": x["name"]} for x in KEPT["plans"] if x["active"]), None))
E.PowerManager.saver_at = classmethod(lambda c, guid: KEPT["saver"].get(guid))
E.GameSettings.read = classmethod(lambda c, sid: tuple(KEPT["settings"][sid]))
E.StartupManager.list = classmethod(lambda c: [dict(x) for x in KEPT["startup"]])
E._patch("power_mode", lambda *a: dict(KEPT["mode"]))
import lmonitor.backend as LB                                                 # noqa: E402
LB.interface_table = sys.modules["lmonitor.engine.network"].interface_table
LB.Backend._net_now = lambda s: (FAKE.now()["down"], FAKE.now()["up"])
sys.modules["lmonitor.engine.network"].NetworkReader.since_boot = lambda s: (int(5.1 * 2 ** 30), 2 ** 30)      # ("Since start-up": Windows counts on while the pictures are taken)
_pre = E.Precheck.state
E.Precheck.state = lambda s: dict(_pre(s), apps=[])                            # (which programs are busy on this PC right now is no part of the look)
E.DiagRunner.start = lambda s, *a, **k: None                                  # the last full check of the frozen copy stays
sys.argv = ["lmonitor", "--no-admin"] + (["--window"] if "window" in ARGS else [])
HELD = BASE + 60                                                              # (the pages' own clock stands at the same moment: pictures.still_copy)
import lmonitor.qt.app as A                                                   # noqa: E402
import lmonitor.qt.overlay as OV                                              # noqa: E402
for K in (OV.OverlayHost, OV.HudHost):
    K.wanted = lambda s: False
PHONE = {}                                                                     # what the core would say about the phones; empty: it is not running


def phone_look(s):
    out = dict({"here": False, "why": "", "on": bool(s.b.settings["phone_on"]), "state": "off", "net": "", "address": "", "phones": [], "live": 0, "code": "", "app": "", "left": 0, "slow": False, "came": ""}, **PHONE)
    if out != s._now:
        s._now = out; s.changed.emit()


try:                                                                          # (1.44.0 has no phone page)
    from lmonitor.qt import phonelink as PL
    from lmonitor.engine.qr import Qr
    PL.PhoneLink.look = Slot()(phone_look)
    HOME_ROW = {}                                                              # the same for the row on Home

    def home_row(s):
        s._home = dict({"on": bool(s.b.settings["phone_on"]), "live": 0, "name": "", "seen": "", "ok": False}, **HOME_ROW); s.homeChanged.emit()
    if hasattr(PL.PhoneLink, "lookHome"):                                     # (new in 1.46.0)
        PL.PhoneLink.lookHome = Slot()(home_row)
except ImportError:
    PL = None
PAGES = [("Your PC", "home"), ("Classic", "classic"), ("Hardware", "hardware"), ("Overlay", "overlay"), ("Graphs", "graphs"), ("Sessions", "sessions"), ("PC check", "pccheck"),
         ("Network usage", "netusage"), ("Storage", "storage"), ("Optimizer", "optimizer"), ("Cooling test", "cooling"), ("Settings", "settings"), ("Phone", "phone"), ("About", "about")]


WALK = """(function () {
    var out = [], r = function (v) { return Math.round(v * 10) / 10; };
    function walk(it) {
        if (!it.visible || it.opacity === 0) return;
        if (typeof it.text === "string" && it.text && it.contentWidth !== undefined && it.font !== undefined) {
            var p = it.mapToItem(null, 0, 0);
            if (p.x > -4000 && p.y > -4000 && p.x < win.width && p.y < win.height)
                out.push([it.text, r(p.x), r(p.y), r(it.width), String(it.color), it.font.pixelSize, it.truncated === true]);
        }
        for (var i = 0; i < it.children.length; i++) walk(it.children[i]);
    }
    walk(win.contentItem);
    return JSON.stringify(out);
})()"""


def driver(app, engine, win, _ctl):
    if not hasattr(win, "grabWindow"):
        import shiboken6
        win = shiboken6.wrapInstance(shiboken6.getCppPointer(win)[0], QQuickWindow)
    b = engine.rootContext().contextProperty("backend")._b
    ctx = QQmlEngine.contextForObject(win) or engine.rootContext()
    X0 = ctypes.windll.user32.GetSystemMetrics(78) + ctypes.windll.user32.GetSystemMetrics(76) - 2      # the right edge of all displays
    win.setFlags(win.flags() | Qt.Tool | Qt.WindowDoesNotAcceptFocus | Qt.WindowStaysOnBottomHint); win.setPosition(X0, 0); win.show()

    def js(t):
        ex = QQmlExpression(ctx, win, t); v = ex.evaluate()
        if ex.hasError():
            print("JS ERROR", t[:90], ex.error().toString())
        return v[0] if isinstance(v, tuple) else v

    def key(k):
        for t in (QEvent.KeyPress, QEvent.KeyRelease):
            app.sendEvent(win, QKeyEvent(t, k, Qt.NoModifier))

    class Deaf(QObject):
        def eventFilter(self, o, e):
            return e.spontaneous() and e.type() in (QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseMove, QEvent.Wheel, QEvent.KeyPress, QEvent.KeyRelease)
    app._deaf = Deaf(); win.installEventFilter(app._deaf)

    def snap(name, most=24):
        """The picture once nothing changes any more: two equal ones, 0.25 s apart."""
        if replay.Clock.held:                                                 # with a clock that stands no new line comes by itself
            br = engine.rootContext().contextProperty("backend"); br._live = b.live_view(); br.liveChanged.emit()
        js("leave.stop()"); win.setProperty("away", False)
        old = None
        for _ in range(most):
            yield 250
            im = win.grabWindow().convertToFormat(QImage.Format_RGB32)
            if old is not None and im == old:
                break
            old = im
        else:
            print("STILL MOVING", name)
        im.save(os.path.join(OUT, name + ".png")); print("shot", name, im.width(), im.height())
        # every text with its place, size and colour, and those that do not fit their place (asked in QML: walking the items from Python crashed now and then)
        seen = json.loads(js(WALK)); cut = [t[0][:60] for t in seen if t.pop()]
        json.dump(seen, open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        if cut:
            print("CUT", name, json.dumps(cut, ensure_ascii=False))
    ns = dict(app=app, win=win, b=b, js=js, key=key, snap=snap, X0=X0, FAKE=FAKE, S=lambda k, v: js("backend.setSetting(%s,%s)" % (json.dumps(k), json.dumps(v))),
              page=lambda p: QMetaObject.invokeMethod(win, "goTo", Q_ARG("QVariant", p)))

    def steps():
        br = engine.rootContext().contextProperty("backend")
        yield 1200; key(Qt.Key_Escape)
        for _ in range(60):
            if js("!!(backend.dashboard && backend.dashboard.ready)") and js("!win.introOn"):
                break
            yield 250
        else:
            print("FAILED: the pages got no numbers")
        yield 1500
        hist, one = b.hud_hist, FAKE.now()                                    # five minutes of the same lines in every run, and nothing new after them
        hist.add = lambda *a, **k: None
        replay.Clock.hold(HELD); yield 1200                                   # (a reading on its way has come in by now)
        from collections import deque
        rows = deque()
        wave = lambda k, i: 1 + .12 * math.sin(i / 37 + len(k)) + .05 * math.sin(i / 5)
        src = {"c_temp": "c_temp", "g_temp": "g_temp", "c_use": "c_use", "g_use": "g_use", "r_use": "ram", "net_down": "down", "net_up": "up", "g_pow": "g_pow", "c_pow": "c_pow", "g_hot": "g_hot"}
        for i in range(1200):
            rows.append((HELD - (1199 - i) * .25, {k: one[src[k]] * wave(k, i) if k in src else None for k in hist.KEYS}, {"CPU fan": 4300.0 * wave("a", i), "GPU fan": 4600.0 * wave("bb", i)}))
        hist.data = rows
        js("leave.stop()"); win.setProperty("away", False)                    # (as if the window stood in front: behind another program its lines take no new numbers)
        yield 1500
        S, page = ns["S"], ns["page"]
        js("win.page = win.page; 1")          # until somebody goes to a page, the kind of Home chooses it by itself: Classic came with or without the button back
        for p in PASSES:
            lang, mode, w = p.split("-")
            js("backend.setOverlayPreset('custom'); backend.setOverlayOn(false); 1"); page("Your PC"); yield 500; js("win.hist = []; 1")      # every pass begins the same
            S("language", lang); S("ui_mode", mode); win.showNormal(); win.setGeometry(X0, 0, int(w), 1080 if w == "1920" else 800); yield 700
            for label, n in PAGES:
                if n == "phone" and not PL:
                    continue
                if ONLY and n not in ONLY:
                    continue
                if n in ("home", "classic"):
                    S("home_style", "yourpc" if n == "home" else "classic")
                js("win.hist = []; 1"); page(label); yield 700          # (the button back goes to the page of before, whatever pass came earlier)
                if js("content.status") != 1:
                    yield 1500
                print("page", n, "status", js("content.status"))
                yield from snap("%s_%s" % (p, n))
                if n == "home" and PL and hasattr(PL.PhoneLink, "lookHome"):
                    for q, st in (("live", {"on": True, "ok": True, "live": 1, "name": "Android phone"}), ("away", {"on": True, "ok": True, "name": "Android phone", "seen": b._when(HELD - 86400)}), ("shut", {"on": True})):
                        HOME_ROW.clear(); HOME_ROW.update(st); br.phone.lookHome(); yield 300; yield from snap("%s_home_phone_%s" % (p, q))
                    HOME_ROW.clear(); br.phone.lookHome()
                if n == "phone":
                    import base64
                    two = [{"id": "a1", "name": "Android phone", "live": True, "seen": ""}, {"id": "b2", "name": "iPhone", "live": False, "seen": b._when(HELD - 86400)}]
                    on = {"here": True, "state": "on", "net": "Home", "address": "http://192.168.1.20:47600", "phones": two, "live": 1}
                    png = "data:image/png;base64," + base64.b64encode(Qr.png("http://192.168.1.20:47600/#p=" + "9f3ac07be1d45826" * 4)).decode()
                    on["app"] = "data:image/png;base64," + base64.b64encode(Qr.png("http://192.168.1.20:47600/app")).decode()
                    S("phone_on", True)
                    for q, st in (("on", on), ("code", dict(on, code=png, left=287)), ("iphone", dict(on, code=png, left=287)), ("slow", dict(on, code=png, left=231, slow=True, phones=[], live=0)), ("public", dict(on, state="public", phones=[], live=0)),
                                  ("alone", {"why": "alone"}), ("missing", {"why": "missing"}), ("late", {"here": True, "why": "late"}), ("blocked", {"here": True, "why": "blocked", "state": "on"})):
                        PHONE.clear(); PHONE.update(st); br.phone.look(); js("content.item.iphone = %s; 1" % str(q == "iphone").lower()); yield 500; yield from snap("%s_phone_%s" % (p, q))
                    PHONE.clear(); S("phone_on", False)
                if n == "overlay":
                    for look in ("minimal", "custom", "card", "graph"):
                        js("backend.setOverlayPreset('%s'); backend.setOverlayOn(false); 1" % look); yield 500; yield from snap("%s_overlay_%s" % (p, look))
                if n == "classic":
                    S("home_style", "yourpc")
        print("DONE"); app.quit()
    g = steps()

    def nxt():
        try:
            d = next(g)
        except StopIteration:
            return
        except Exception:
            print(traceback.format_exc(), "FAILED"); app.quit(); return
        QTimer.singleShot(int(d), nxt)
    QTimer.singleShot(0, nxt); QTimer.singleShot(400000, lambda: (print("FAILED: too long"), app.quit()))


A._dev_control = driver
try:
    r = A.main()
except BaseException:
    print(traceback.format_exc()); r = 1
err = os.path.join(PROFILE, "Lmonitor", "error.log")
if os.path.exists(err):
    print("ERRORS", open(err, encoding="utf-8", errors="replace").read()[-1500:])
print("EXIT", r); LOG.flush(); sys.exit(0)
