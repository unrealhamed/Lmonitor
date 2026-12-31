"""1.45.0: "Lmonitor on your phone": the talk with the core, the QR code, the map, the marks, the settings; the menu beside the clock."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
CORE = os.path.join(ROOT, "native", "core", "LmonitorCore.exe")
PAGE = os.path.join(ROOT, "native", "core", "phone")
NODE = shutil.which("node")
HIDE = 0x08000000
rd = lambda *p: open(os.path.join(ROOT, *p), encoding="utf-8").read()


def game_rows(hot=()):
    """Readings of a game, a line a second: even, now and then a drop with a busy processor; hot: the seconds in which the processor gets very hot."""
    out = []
    for i in range(1200):
        drop, warm = i % 47 in (20, 21), 14 * (i in hot)
        fps = (31 if drop else 60) + 1.2 * math.sin(i * 1.7)
        out.append("%d %d %d 3600 %d %d %d %d 2400 3.2 8 44 %d %d %.2f" % (97 if drop else 30 + 8 * math.sin(i / 9), 74 + 4 * math.sin(i / 23) + warm, 41 + 6 * math.sin(i / 7) + warm, 52 if drop else 71 + 5 * math.sin(i / 11), 63 + 3 * math.sin(i / 31),
                                                                                70 + 3 * math.sin(i / 31), 88 + 6 * math.sin(i / 13), 3100 + 300 * math.sin(i / 40) + 60 * warm, 3300 + 60 * warm, 1000 / fps))
    return out


def start(settings, name, *more, game=True, rows=("30 78 45 3100 60 67 72 90 2400 3.2 8 44 3100 3300 16.7",)):
    """The built core on a folder of its own, without icon and overlay -> (folder, process)."""
    d = tempfile.mkdtemp(prefix="lm_phone_")
    os.makedirs(os.path.join(d, "Lmonitor"))
    with open(os.path.join(d, "Lmonitor", "settings.json"), "w", encoding="utf-8") as f:
        json.dump(dict({"on": False, "hud_on": False, "language": "en", "err_offer": False, "safe_mode": "off"}, **settings), f)
    path = os.path.join(d, "rows.txt")              # made-up readings: the game is then this program itself, whatever window is in front
    with open(path, "w") as f:
        f.write("\n".join(rows) + "\n")
    return d, subprocess.Popen([CORE, "--startup", "/quiet", "/data", d, "/name", name, *(["/fake", "/replay", path] if game else []), *more], creationflags=HIDE)


def stop(d, p, name):
    subprocess.run([CORE, "/quit", "/data", d, "/name", name], creationflags=HIDE, timeout=15)
    try:
        p.wait(8)
    except subprocess.TimeoutExpired:
        p.kill()
    shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(NODE and os.path.exists(CORE), "needs node and the built core")
class Talk(unittest.TestCase):
    def test_talk(self):
        d, p = start({}, "Talk130")
        try:
            time.sleep(1.5)
            r = subprocess.run([NODE, os.path.join(ROOT, "tests", "phone", "talk.mjs"), d, "Talk130", sys.executable, os.path.join(ROOT, "tests", "phone", "poke.py")],
                               capture_output=True, text=True, encoding="utf-8", timeout=120, creationflags=HIDE)
            got = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
            for g in got:
                with self.subTest(g["name"]):
                    self.assertTrue(g["ok"], g.get("more"))
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            self.assertGreater(len(got), 45)
            # the core ends and starts again: the phone is still known (its keys come back from the file)
            subprocess.run([CORE, "/quit", "/data", d, "/name", "Talk130"], creationflags=HIDE, timeout=15)
            p.wait(10)
            keys = json.loads(open(os.path.join(d, "Lmonitor", "phones.json"), encoding="utf-8").read())["phones"]
            self.assertEqual([k["name"] for k in keys], ["Second"])
            s = os.path.join(d, "Lmonitor", "settings.json")
            c = dict(json.load(open(s, encoding="utf-8")), phone_on=True)
            json.dump(c, open(s, "w", encoding="utf-8"))
            p = subprocess.Popen(p.args, creationflags=HIDE)
            t, st = time.time(), {}
            while time.time() - t < 8 and st.get("state") != "on":
                time.sleep(0.2)
                try:
                    st = json.load(open(os.path.join(d, "Lmonitor", "phone_state.json"), encoding="utf-8"))
                except (OSError, ValueError):
                    pass
            self.assertEqual([x["name"] for x in st.get("phones", [])], ["Second"])
        finally:
            stop(d, p, "Talk130")


@unittest.skipUnless(NODE and os.path.exists(CORE), "needs node and the built core")
class Stuck(unittest.TestCase):
    """A job that hangs or fails: the first 1.45.0 left the phone at "The map is being made" for ever, the summary too."""
    def test_the_phone_is_told(self):
        job = os.path.join(tempfile.mkdtemp(prefix="lm_job_"), "job.py")
        with open(job, "w") as f:
            f.write("import sys, time\ntime.sleep(300 if 'phone-map' in sys.argv else 0)\nsys.exit(1)\n")
        d, p = start({"phone_on": True}, "Stuck130", "/window", '"%s" "%s" --window' % (sys.executable, job), game=False)       # (beside a game no job is started at all)
        try:
            with open(os.path.join(d, "Lmonitor", "hardware_layout.json"), "w") as f:
                f.write("{}")
            r = subprocess.run([NODE, os.path.join(ROOT, "tests", "phone", "stuck.mjs"), d, "Stuck130", sys.executable, os.path.join(ROOT, "tests", "phone", "poke.py")],
                               capture_output=True, text=True, encoding="utf-8", timeout=90, creationflags=HIDE)
            got = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
            self.assertEqual([g for g in got if not g["ok"]], [], r.stderr[-1500:])
            self.assertEqual(len(got), 4, r.stderr[-1500:])
        finally:
            stop(d, p, "Stuck130")
            shutil.rmtree(os.path.dirname(job), ignore_errors=True)

    def test_every_answer_has_its_words(self):
        app, words = rd("native", "core", "phone", "app.js"), rd("native", "core", "phone", "words.js")
        for k in ("failed", "later"):
            self.assertIn("a.%s" % k, app)
            self.assertRegex(words, r"\b%s: \[\"" % k)

    def test_the_map_needs_no_part_of_qt_that_is_not_installed(self):
        self.assertNotIn("offscreen", rd("lmonitor", "qt", "phonemap.py"))
        self.assertIn("phonemap.draw", rd("tools", "trim_build.py"))          # each build makes the map with what is left in its folder

    def test_no_library_of_another_program_comes_into_the_build(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import trim_build
        with tempfile.TemporaryDirectory() as d:
            toc, git, own = os.path.join(d, "COLLECT-00.toc"), r"D:\App\Git\bin\libssl-3-x64.dll", os.path.join(sys.base_prefix, "DLLs", "libssl-3.dll")
            with open(toc, "w", encoding="utf-8") as f:
                f.write(repr(([("a.dll", git, "BINARY"), ("b.dll", own, "BINARY"), ("c.json", git, "DATA")], "x", True)))
            self.assertEqual(trim_build.strangers(toc, [sys.base_prefix]), [git])
        self.assertIn("PATHKEEP", rd("scripts", "build_app.bat"))


class Waiting(unittest.TestCase):
    """1.45.0 left the Phone page at "One moment..." for ever on PCs where the core did not run: Lmonitor then runs as one program and holds the core's name itself."""
    def page(self, code, *switch):
        d = tempfile.mkdtemp(prefix="lm_wait_")
        try:
            env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8", PYTHONPATH=ROOT, LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt"))
            pre = """
import ctypes, json, os, sys, time
sys.argv += %r
from types import SimpleNamespace as NS
from lmonitor import core
from lmonitor.engine import Paths
from lmonitor.qt import phonelink
os.makedirs(Paths.CFG_DIR, exist_ok=True)
name = ctypes.WinDLL("kernel32").CreateMutexW(None, False, "LmonitorCoreDev")      # held, by the core or by Lmonitor as one program
link = phonelink.PhoneLink(NS(settings={"phone_on": True}, _when=str))
def tell(**d): json.dump(dict({"ip": "", "port": 0, "net": "", "phones": []}, **d), open(os.path.join(Paths.CFG_DIR, "phone_state.json"), "w"))
""" % (list(switch),)
            r = subprocess.run([sys.executable, "-c", pre + code], cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=60, creationflags=HIDE)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr[-1500:])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_as_one_program_it_says_that_the_core_is_missing(self):
        self.page("link.look(); assert not link.state['here'] and link.state['why'] == 'alone', link.state")

    def test_a_core_that_does_not_answer_is_not_waited_for_for_ever(self):
        self.page("""
link.look(); assert link.state["here"] and link.state["why"] == "", link.state
link.WAIT = 0.3; time.sleep(.4); link.look(); assert link.state["why"] == "late", link.state
assert "no answer" in open(os.path.join(Paths.CFG_DIR, "startup.log"), encoding="utf-8").read()
tell(state="start", step="firewall"); link.look(); assert link.state["why"] == "late", link.state
tell(state="on", ip="10.0.0.2", port=47600); link.look(); assert link.state["why"] == "" and link.state["state"] == "on", link.state
tell(state="start", step="network"); link.look(); assert link.state["why"] == "", link.state       # a new wait counts from its own beginning
""", "--window")

    def test_the_row_on_home(self):
        """Home says whether a phone is there: from the core's file alone, and never "connected" from an old file after the core has ended."""
        self.page("""
a, b = {"id": "a", "name": "Old", "live": False, "seen": 50}, {"id": "b", "name": "Mine", "live": True, "seen": 40}
tell(state="on", phones=[a, b]); link.lookHome(); h = link.home; assert (h["on"], h["live"], h["name"], h["ok"]) == (True, 1, "Mine", True), h
tell(state="on", phones=[a, dict(b, live=False)]); link.lookHome(); h = link.home; assert (h["live"], h["name"], h["seen"], h["ok"]) == (0, "Old", "50", True), h
tell(state="public"); link.lookHome(); assert link.home["ok"] is False and link.home["live"] == 0, link.home
tell(state="on", phones=[b]); link.b.settings["phone_on"] = False; link.lookHome(); assert link.home["on"] is False and link.home["live"] == 0, link.home
link.b.settings["phone_on"] = True; core.alive = lambda: False; link.lookHome(); assert link.home["live"] == 0 and link.home["ok"] is False, link.home
""", "--window")

    def test_a_vpn_that_closes_the_home_network_is_named(self):
        """A VPN that does not allow LAN traffic kept the phone away, and both sides only said "does not answer"."""
        self.page("""
assert phonelink.closed("127.0.0.1") is False and phonelink.closed("10.255.255.9") is False
phonelink.closed = lambda ip: True; tell(state="on", ip="192.168.1.7", port=47600)
link.look(); time.sleep(.2); link.look(); assert link.state["why"] == "blocked", link.state
tell(state="on", ip="192.168.1.7", port=47600, phones=[{"id": "1", "live": True}]); link.look(); assert link.state["why"] == "", link.state      # a phone is there: nothing is in the way
phonelink.closed = lambda ip: False; tell(state="on", ip="192.168.1.7", port=47600); link.look(); time.sleep(.2); link.look(); assert link.state["why"] == "", link.state
""", "--window")
        self.assertIn("Allow LAN traffic", rd("native", "core", "phone", "words.js"))

    def test_a_name_cut_in_the_middle_of_a_letter(self):
        self.page("""
open(os.path.join(Paths.CFG_DIR, "phone_state.json"), "wb").write(b'{"state": "on", "ip": "10.0.0.2", "port": 47600, "net": "\\xda\\xaf\\xd9", "phones": []}')
link.look(); assert link.state["state"] == "on", link.state
""", "--window")

    @unittest.skipUnless(os.path.exists(CORE), "needs the built core")
    def test_the_core_says_at_once_that_it_starts(self):
        """Windows' answer about the network never comes: the window still learns that it starts, and with what it is busy."""
        d, p = start({}, "Wait130", game=False)
        f, st = os.path.join(d, "Lmonitor"), {}
        try:
            with open(os.path.join(f, "phone_net.txt"), "w") as x:
                x.write('{"net": "hangs"}')
            time.sleep(1)
            c = json.load(open(os.path.join(f, "settings.json"), encoding="utf-8"))
            json.dump(dict(c, phone_on=True), open(os.path.join(f, "settings.json"), "w", encoding="utf-8"))
            t = time.time()
            while time.time() - t < 5 and st.get("state") != "start":
                time.sleep(0.1)
                try:
                    st = json.load(open(os.path.join(f, "phone_state.json"), encoding="utf-8"))
                except (OSError, ValueError):
                    pass
            self.assertEqual((st.get("state"), st.get("step")), ("start", "network"))
        finally:
            p.kill()                                     # (its thread sleeps on purpose)
            p.wait(5)
            shutil.rmtree(d, ignore_errors=True)

    def test_start_again_waits_for_the_old_one(self):
        import ctypes
        import threading
        from lmonitor import launcher
        k, name = ctypes.WinDLL("kernel32"), "LmonitorTest130"
        k.CreateMutexW.restype = ctypes.c_void_p
        h = ctypes.c_void_p(k.CreateMutexW(None, False, name))
        self.assertFalse(launcher.wait_free(name, most=0.5, kill_after=99))
        threading.Timer(0.5, k.CloseHandle, (h,)).start()
        t = time.monotonic()
        self.assertTrue(launcher.wait_free(name, most=5, kill_after=99))
        self.assertGreater(time.monotonic() - t, 0.3)
        self.assertIn('relaunch_as_admin("--again")', rd("lmonitor", "qt", "phonelink.py"))
        self.assertIn('relaunch_as_admin("--again")', rd("lmonitor", "qt", "bridge.py"))


class Code(unittest.TestCase):
    def test_a_real_reader_reads_it(self):
        try:
            import cv2
            import numpy as np
        except ImportError:
            self.skipTest("no OpenCV")
        from lmonitor.engine.qr import Qr
        for url in ("http://10.0.0.2:47600/#p=" + "9f3ac07be1d45826" * 4, "http://192.168.100.100:47609/#p=" + "04c1b7e2a95d3f68" * 4):
            a = cv2.imdecode(np.frombuffer(Qr.png(url), np.uint8), 0)
            self.assertIn(url, [cv2.QRCodeDetector().detectAndDecode(np.kron(a, np.ones((z, z), np.uint8)))[0] for z in (4, 5, 7)])
        with self.assertRaises(ValueError):
            Qr.rows("x" * 107)


def session(fps, **more):
    """Samples every 2 s with these FPS."""
    n = len(fps)
    c = {"t": [2.0 * i for i in range(n)], "fps": list(fps), "g_use": [70] * n, "c_use": [30] * n, "fg": [True] * n, "ac": [True] * n, "g_temp": [60] * n, "c_temp": [70] * n}
    return dict(c, **more)


class Marks(unittest.TestCase):
    def test_what_happened_at_a_mark(self):
        from lmonitor.engine import SessionSmart
        fps, bg = [60.0] * 120, [None] * 120
        fps[50] = fps[51] = 24.0
        bg[50] = ["OneDrive.exe", 45, 3]
        got = SessionSmart.moments(session(fps, bg=bg), [106.0, 200.0])
        self.assertEqual([m["kind"] for m in got], ["fps", "none"])
        self.assertEqual((got[0]["low"], got[0]["ref"]), (24, 60))
        self.assertIn("OneDrive.exe", got[0]["text"][0])
        self.assertIn("OneDrive.exe", got[0]["text"][1])
        self.assertIn("internet", got[1]["text"][0])

    def test_a_short_pause_and_no_fps(self):
        from lmonitor.engine import SessionSmart
        hitch = [0] * 60
        hitch[30] = 2
        self.assertEqual(SessionSmart.moments(session([60.0] * 60, hitch=hitch), [64.0])[0]["kind"], "pause")
        self.assertEqual(SessionSmart.moments(session([None] * 60), [64.0])[0]["kind"], "none")
        self.assertEqual(SessionSmart.moments(session([60.0] * 60), []), [])

    def test_the_players_own_pause(self):
        from lmonitor.engine import SessionRecorder
        en, fa = SessionRecorder.gap_text({"secs": 30, "who": "you"})
        self.assertEqual(en, "You paused the recording for 30 s")
        self.assertIn("ضبط را مکث کردی", fa)

    def test_the_summary_for_the_phone(self):
        from lmonitor.engine import SessionStore
        from lmonitor.jobs import last_session
        d = tempfile.mkdtemp()
        st = SessionStore(os.path.join(d, "s.db"))
        self.assertNotIn("game", last_session(st, {}))
        fps = [60.0] * 120
        fps[50] = 24.0
        for i, avg in enumerate((60, 62, 58, 50)):
            s = {"game": "Game.exe", "start": 1e9 + 1e4 * i, "duration": 240.0, "avg_fps": avg, "low1": 41.4, "c_temp": [70, 88.6], "g_temp": [60, 71], "gpu_name": "X", "smart": {"main": "gpu"}}
            if i == 3:
                s["smart"]["verdict"] = ["The game was smooth the whole time. X.", "بازی کل مدت روان بود. ی."]
            st.save(dict(s, marks=[102.0]) if i == 3 else s, session(fps))
        x = last_session(st, {"game_titles": {"game.exe": "The Game"}})
        self.assertEqual((x["game"], x["avg"], x["low"], x["top"], x["topKind"], x["marks"], x["usual"]), ("Game.exe", 50, 41, 89, "cpu", [102.0], 60))
        self.assertEqual((x["vs"], x["names"]["game.exe"], x["usuals"]["game.exe"]), (-17, "The Game", 60))
        self.assertTrue(x["why"][0]["en"].startswith("FPS fell from 60 to 24"))
        self.assertEqual((x["why"][1]["en"], x["why"][1]["fa"]), ("Apart from that, the game was smooth. X.", "جز این، بازی روان بود. ی."))      # not "the whole time" under a drop
        self.assertLessEqual(len(x["chart"]), 200)
        self.assertEqual([(y["avg"], y["low"], y["secs"]) for y in x["recent"]], [(50, 41, 240), (58, 41, 240), (62, 41, 240), (60, 41, 240)])      # the list of the earlier ones, newest first
        shutil.rmtree(d, ignore_errors=True)


@unittest.skipUnless(NODE, "needs node")
class Map(unittest.TestCase):
    """The phone draws the same map: the shapes come from the app's own QML, the rules are those of fmt.js and Tokens.qml."""
    def test_every_part_is_there(self):
        for name in ("laptop", "desktop"):
            r = subprocess.run([sys.executable, os.path.join(ROOT, "tests", "phone", "mapout.py"), name], capture_output=True, text=True, encoding="utf-8", timeout=60, creationflags=HIDE,
                               env=dict({k: v for k, v in os.environ.items() if k != "QT_QPA_PLATFORM"}, PYTHONIOENCODING="utf-8"))      # as the installed program
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            m = json.loads(r.stdout)
            self.assertGreater(len(m["n"]), 50)
            self.assertGreaterEqual(len(m["fans"]), 2)
            self.assertTrue(all(any(x.get("r") for x in f["n"]) for f in m["fans"]), "a fan without turning blades")
            self.assertTrue({"cpu", "gpu", "ram"} <= set(m["can"]))
            self.assertTrue(m["glows"])
            self.assertTrue(m["vents"])
            self.assertGreaterEqual(len(m["fans"]), 2 if name == "laptop" else 6)      # a desktop: the case fans the core reads are drawn, too
            right = max(x["m"][4] + x["w"] for x in m["n"] if x["k"] == "r" and x["w"] > 400)
            self.assertEqual([x for x in m["n"] if "m" in x and x["m"][4] > right + 25], [], "a line or word of the window's own column beside the map")      # 1.46.0: lines to nowhere on a desktop
            drawn = {x.get("p") for x in m["n"]}
            self.assertLessEqual(set(m["can"]) - drawn, {"cpu"} if name == "desktop" else set())      # a desktop's processor lies under its cooler: choosing it lights the cooler
            self.assertTrue(all(f.get("p") for f in m["fans"]), "a fan that belongs to no part turns with the wrong speed")
            if name == "desktop":
                self.assertTrue({"gpu", "pipes", "fans"} <= {f["p"] for f in m["fans"]})
            for x in m["n"] + [y for f in m["fans"] for y in f["n"]]:
                for k in ("f", "s"):
                    for c in str(x.get(k) or "").split("|"):
                        self.assertRegex(c, r"^$|^(@|#[0-9a-f]{6})([0-9a-f]{2})?$")

    def test_the_same_rules(self):
        js = r"""const fs=require("fs"),vm=require("vm");const a={Math,isFinite,isNaN,parseFloat,String,RegExp};vm.createContext(a);vm.runInContext(fs.readFileSync(process.argv[1],"utf8").replace(/^\.pragma.*$|^\.import.*$/mg,""),a);
const b=vm.runInNewContext(fs.readFileSync(process.argv[2],"utf8")+";({Rules,Air})",{Math,isNaN});const bad=[];
for(const [r,f] of [[0,6000],[900,6000],[3000,6000],[9000,6000],[1500,0],[null,6000]]) if(Math.abs(a.fanRps(r,f)-b.Rules.fanRps(r,f))>1e-9) bad.push(["fan",r,f,a.fanRps(r,f),b.Rules.fanRps(r,f)]);
for(const v of [[80,60,70,100],[80,null,null,null],[null,null,70,90],[null,null,null,null]]) if(a.heatsink(...v)!==b.Rules.heatsink(...v)) bad.push(["sink",v,a.heatsink(...v),b.Rules.heatsink(...v)]);
console.log(JSON.stringify(bad))"""
        r = subprocess.run([NODE, "-e", js, os.path.join(ROOT, "lmonitor", "qt", "qml", "yourpc", "fmt.js"), os.path.join(PAGE, "map.js")], capture_output=True, text=True, encoding="utf-8", timeout=20)
        self.assertEqual(r.stdout.strip(), "[]", r.stderr[-800:])
        from lmonitor.engine import Thresholds
        for k, want in (("cpu", (90, 85, 70)), ("gpu", (80, 75, 65)), ("hot", (105, 95, 85))):
            self.assertIn("%s: [%d, %d, %d]" % ((k,) + want), rd("native", "core", "phone", "map.js"))
            self.assertIn("%s: [%d, %d, %d]" % ((k,) + want), rd("lmonitor", "qt", "qml", "Lmonitor", "Tokens.qml"))
        self.assertTrue(Thresholds)

    def test_colours_and_words(self):
        from lmonitor.engine import Theme
        app, menu = rd("native", "core", "phone", "app.js"), rd("native", "core", "menu.h")
        for key, _n, dark, light in Theme.UI_ACCENTS:
            self.assertIn('%s: ["%s", "%s"]' % (key, dark, light), app)
            self.assertIn('{"%s", 0xff%s, 0xff%s}' % (key, dark[1:], light[1:]), menu)
        words = dict(re.findall(r'(\w+): \["((?:[^"\\]|\\.)*)", "(?:[^"\\]|\\.)*"\]', rd("native", "core", "phone", "words.js")))
        used = set(re.findall(r'\bT\("(\w+)"', app))
        self.assertGreater(len(used), 60)
        self.assertEqual(used - set(words), set())
        for f in ("index.html", "app.css", "app.js", "map.js", "chart.js", "words.js"):
            self.assertNotRegex(rd("native", "core", "phone", f), r"https?://(?!www\.w3\.org)", f)     # nothing from the internet


class ClockMenu(unittest.TestCase):
    """The menu beside the clock (user, 2026-12-30): only what is useful there; the overlay has its key."""
    def test_what_is_in_it(self):
        core, app = rd("native", "core", "core.cpp"), rd("lmonitor", "qt", "app.py")
        words = core[core.index("static int menuWords"):core.index("static void menuSub")]
        for fa, en in (("باز کردن Lmonitor", "Open Lmonitor"), ("مکث ضبط", "Pause recording"), ("ادامه‌ی ضبط", "Go on recording"), ("گزارش آخرین بازی", "Last game's report"),
                       ("چرا کامپیوترم کند است؟", "Why is my PC slow?"), ("دیدن روی گوشی", "See it on your phone"), ("خروج", "Exit")):
            self.assertIn('fa ? L"%s" : L"%s"' % (fa, en), words)
        self.assertIn("if (rec) all[n++] = {M_PAUSE", words)                # nothing to pause without a game
        for text in ("اورلی", "overlay"):
            self.assertNotIn(text, words)
        self.assertNotIn("a_ovl", app)

    def test_each_one_opens_its_page(self):
        from lmonitor import core
        src, app, main = rd("native", "core", "core.cpp"), rd("lmonitor", "qt", "app.py"), rd("lmonitor", "qt", "qml", "Main.qml")
        for event, page in (("Slow", "PC check"), ("Last", "Sessions"), ("Pair", "Phone")):
            self.assertIn(event, core.Calls.NAMES)
            self.assertIn('named(L"%s")' % event, src)
            self.assertIn('open_window(L"%s")' % page, src)
            self.assertIn('"%s": "%s"' % (page, event), app)
            self.assertIn('{label: "%s"' % page, main)

    def test_the_last_game(self):
        from lmonitor.engine import SessionStore
        self.assertIn("self.session_store = SessionStore()", rd("lmonitor", "backend.py"))      # the stand-in below has the name the real one has
        self.assertTrue(callable(SessionStore.list))
        from types import SimpleNamespace as N
        from lmonitor.qt.app import _last_game
        for games, want in (([{"id": 9}, {"id": 12}], [("want", 9), "asked", ("page", "Sessions")]), ([], [("page", "Sessions")])):      # by its start, not by its number
            did = []
            _last_game(N(_b=N(session_store=N(list=lambda: games)), pageRequested=N(emit=lambda p: did.append(("page", p))),
                         tools=N(sessionWanted=lambda i: did.append(("want", i)), sessionAsked=N(emit=lambda: did.append("asked")))))
            self.assertEqual(did, want)


class Window(unittest.TestCase):
    def test_settings(self):
        from copy import deepcopy
        from lmonitor.engine import Settings
        self.assertFalse(Settings.DEFAULTS["phone_on"])
        c = Settings._clean(dict(deepcopy(Settings.DEFAULTS), phone_on="yes", phone_control=None))
        self.assertEqual((c["phone_on"], c["phone_control"]), (False, True))
        self.assertTrue({"phone_on", "phone_control"} <= set(Settings.EXTRA_KEYS))

    def test_a_wish_of_the_phone(self):
        from lmonitor.engine import Paths
        from lmonitor.qt import phonelink
        os.makedirs(Paths.CFG_DIR, exist_ok=True)
        p = os.path.join(Paths.CFG_DIR, "phone_wish.json")
        for text, want in (('{"look": "card"}', {"look": "card"}), ('{"on": false}', {"on": False}), ('{"look": "../x", "on": 1}', {}), ("[", {})):
            with open(p, "w") as f:
                f.write(text)
            self.assertEqual(phonelink.wish(), want)
            self.assertFalse(os.path.exists(p))


if __name__ == "__main__":
    unittest.main()
