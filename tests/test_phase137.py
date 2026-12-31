"""1.47.0: which programs use the most (on the phone, native/core/top.h) and "Open without asking" (native/start)."""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import test_phase130 as t                                       # noqa: E402  (how a core is started and ended)
START = os.path.join(ROOT, "_build", "window", "test_start.exe")      # python tools/build_window.py --test start


def rd(*p):
    return open(os.path.join(ROOT, *p), encoding="utf-8").read()


class Settings_(unittest.TestCase):
    def test_defaults(self):
        from copy import deepcopy
        from lmonitor.engine import Settings
        c = Settings._clean(dict(deepcopy(Settings.DEFAULTS), phone_apps="yes", open_free=None))
        self.assertEqual((c["phone_apps"], c["open_free"]), (False, True))      # names of programs only when the person says so
        self.assertTrue({"phone_apps", "open_free"} <= set(Settings.EXTRA_KEYS))
        w = json.loads(rd("native", "window", "tables.json"))
        self.assertIn('"phone_apps": false', rd("native", "window", "tables.json"))
        self.assertTrue(w)


@unittest.skipUnless(t.NODE and os.path.exists(t.CORE), "needs node and the built core")
class Tops(unittest.TestCase):
    def test_the_same_as_windows(self):
        import psutil
        sys.path[:0] = [os.path.join(ROOT, "tools", "verify"), os.path.join(ROOT, "tests", "ui_smoke")]
        from phone import CODE, window                           # the map of a made-up laptop, as the page's own checks use it
        d, p = t.start({"phone_on": True}, "Tops137", "/window", subprocess.list2cmdline(window("--window")))
        try:
            env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8")
            subprocess.run([sys.executable, "-c", CODE], env=env, check=True, creationflags=t.HIDE)
            subprocess.run(window("--job", "phone-map"), env=env, cwd=ROOT, check=True, creationflags=t.HIDE)
            time.sleep(1.5)
            sees, stop = {}, threading.Event()

            def watch():                                         # Windows' own numbers at the same time, by program
                old = {}
                while not stop.wait(1):
                    ram, cpu = {}, {}
                    for q in psutil.process_iter(["pid", "name"]):
                        try:
                            n, c = q.info["name"].lower(), sum(q.cpu_times()[:2])
                            ram[n] = ram.get(n, 0) + q.memory_info().private / 2**20
                            if q.pid in old:
                                cpu[n] = cpu.get(n, 0) + (c - old[q.pid]) * 100 / psutil.cpu_count()
                            old[q.pid] = c
                        except psutil.Error:
                            pass
                    sees[time.time()] = (ram, cpu)
            th = threading.Thread(target=watch, daemon=True)
            th.start()
            pr, used = psutil.Process(p.pid), {}

            def cost():
                while not stop.wait(0.1):
                    try:
                        used[time.time()] = (sum(pr.cpu_times()[:2]), pr.memory_info().private / 2**20, pr.num_threads())
                    except psutil.Error:
                        return
            threading.Thread(target=cost, daemon=True).start()
            sim = os.path.join(ROOT, "native", "core", "sim_game.exe")      # on the hidden desktop (tools/desk.py): a real program that draws
            game = subprocess.Popen([sim, "60", os.path.join(d, "f.txt"), "5", "300"]) if os.environ.get("LMONITOR_SIM") else None
            r = subprocess.run([t.NODE, os.path.join(ROOT, "tests", "phone", "tops.mjs"), d, "Tops137", sys.executable, os.path.join(ROOT, "tests", "phone", "poke.py"), os.path.join(ROOT, "_verify", "phone")],
                               capture_output=True, text=True, encoding="utf-8", timeout=120, creationflags=t.HIDE)
            stop.set()
            if game:
                game.kill()
            g = {}
            for x in r.stdout.splitlines():
                if x.startswith("{"):
                    g.update(json.loads(x))
            self.assertEqual(r.returncode, 0, r.stderr[-1500:])
            self.assertTrue(g["off"]["a"].get("off"), g["off"])
            self.assertNotIn("top", g["off"]["a"])               # not one name leaves the PC before the person allows it
            for k in ("ram", "cpu"):
                self.assertTrue(1 <= len(g[k]) <= 5, g[k])
                self.assertEqual([v for _, v in g[k]], sorted((v for _, v in g[k]), reverse=True))
            all_ram = {}
            for ram, _ in sees.values():
                for n, v in ram.items():
                    all_ram[n] = max(all_ram.get(n, 0), v)
            for n, v in g["ram"]:
                if n.lower() not in ("memory compression", "memcompression"):
                    self.assertLessEqual(v, all_ram.get(n.lower(), 0) * 1.1 + 30, n)      # what is really in RAM is never more than what it asked for
            most = sorted(all_ram, key=all_ram.get, reverse=True)[:12]
            self.assertTrue(any(n.lower() in most for n, _ in g["ram"][:2]), (g["ram"], most))
            self.assertLess(sum(v for _, v in g["cpu"]), 101)
            for k in ("gpu", "vram"):
                self.assertTrue("top" in g[k] or g[k].get("none"), g[k])
            if game:
                self.assertIn("sim_game.exe", [n for n, _ in g["gpu"].get("top", [])], g["gpu"])
            self.assertEqual(g["still"][0], g["still"][1])       # nothing above moves when the list comes
            self.assertTrue(g["asks no more"])
            self.assertEqual(g["wrong"], [])
            at = lambda s: used[min(used, key=lambda x: abs(x - s))]
            busy, idle = [100 * (at(g[b])[0] - at(g[a])[0]) / (g[b] - g[a]) for a, b in (("open", "shut"), ("idle", "end"))]
            print("\nprograms open %.2f %% of a core, shut %.2f %%; memory %.1f -> %.1f MB; threads %d -> %d; before %s; %s" % (busy, idle, at(g["shut"])[1], at(g["end"])[1], at(g["shut"])[2], at(g["end"])[2], at(g["off_at"]), json.dumps({k: g[k] for k in ("ram", "cpu", "gpu", "vram")})))
            self.assertLess(busy - idle, 3)
            seen = [x for s, x in used.items() if s < g["off_at"]]
            self.assertLessEqual(at(g["again"])[2], at(g["end"])[2])      # its thread is gone again, each time (Windows keeps one of its own after the first)
            self.assertLess(at(g["end"])[1], max(x[1] for x in seen) + 6)
        finally:
            t.stop(d, p, "Tops137")

    def test_not_in_safe_mode(self):
        self.assertIn("phone.hush = rec.safe", rd("native", "core", "core.cpp"))
        self.assertIn('else if (hush) b.add(", \\"hush\\": true"); else top.write(b, p);', rd("native", "core", "phone.h"))


@unittest.skipUnless(os.path.exists(START), "python tools/build_window.py --test start")
class Quiet(unittest.TestCase):
    """Only a folder that nobody but an administrator can change is started without a question."""
    def said(self, what, given):
        env = dict(os.environ, PATH=os.path.join(os.environ.get("LMONITOR_QT", r"D:\App\Qt"), "bin") + ";" + os.environ["PATH"])
        r = subprocess.run([START], input=json.dumps([what, given]) + "\n", capture_output=True, encoding="utf-8", env=env, creationflags=t.HIDE)
        return json.loads(r.stdout.splitlines()[0])

    @unittest.skipUnless(ctypes.windll.shell32.IsUserAnAdmin(), "needs administrator rights to lock a folder")
    def test_the_folder(self):
        d = tempfile.mkdtemp(prefix="lm_safe_")
        a = os.path.join(d, "Lmonitor")
        os.makedirs(os.path.join(a, "qt"))
        open(os.path.join(a, "Lmonitor.exe"), "w").close()
        open(os.path.join(a, "qt", "x.dll"), "w").close()
        cacls = lambda *x: subprocess.run(["icacls", *x], check=True, capture_output=True, creationflags=t.HIDE)

        def lock(owner=True):                                            # as the installer does it
            cacls(a, "/setowner", "*S-1-5-32-544", "/T", "/C", "/Q")
            cacls(a, "/reset", "/T", "/C", "/Q")
            cacls(a, "/inheritance:r", "/grant:r", "*S-1-5-32-544:(OI)(CI)F", "*S-1-5-18:(OI)(CI)F", "*S-1-5-32-545:(OI)(CI)RX", *(["*S-1-3-4:(OI)(CI)RX"] if owner else []), "/Q")
        look = lambda p=a: self.said("safe", [p])
        try:
            self.assertEqual(look(), [False, False])             # as any program could make it
            lock()
            self.assertEqual(look(), [True, False])              # locked; and while it is looked at nobody can move it away
            cacls(os.path.join(a, "qt", "x.dll"), "/grant", "*S-1-5-32-545:(M)")
            self.assertEqual(look(), [False, False])             # one file that others may change is enough
            lock()
            open(os.path.join(a, "later.txt"), "w").close()      # what the program makes later belongs to the person, who still may not change it
            self.assertEqual(look(), [True, False])
            lock(owner=False)
            cacls(os.path.join(a, "qt"), "/setowner", os.environ["USERNAME"])
            self.assertEqual(look(), [False, False])             # its owner could open it again
            lock()
            subprocess.run(["cmd", "/c", "mklink", "/J", os.path.join(d, "Link"), a], check=True, capture_output=True, creationflags=t.HIDE)
            self.assertEqual(look(os.path.join(d, "Link")), [False, False])
            os.rmdir(os.path.join(d, "Link"))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_windows_takes_the_tasks(self):
        user = os.environ["USERDOMAIN"] + "\\" + os.environ["USERNAME"]
        for by_hand in (False, True):
            x = self.said("task", [user, r"C:\Program Files\Lmonitor\LmonitorStart.exe", by_hand])
            self.assertEqual("LogonTrigger" in x, not by_hand)
            self.assertEqual("--startup" in x, not by_hand)
            f = os.path.join(tempfile.gettempdir(), "lm_task_%d.xml" % by_hand)
            open(f, "w", encoding="utf-16").write(x)
            # 1 = TASK_VALIDATE_ONLY: Windows reads it and registers nothing
            r = subprocess.run(["powershell", "-NoProfile", "-Command", "$s = New-Object -ComObject Schedule.Service; $s.Connect(); $null = $s.GetFolder('\\').RegisterTask('Lmonitor check', [IO.File]::ReadAllText('%s'), 1, $null, $null, 3); 'fine'" % f],
                               capture_output=True, text=True, creationflags=t.HIDE)
            os.remove(f)
            self.assertIn("fine", r.stdout, r.stderr[-600:])
            self.assertEqual(r.stderr.strip(), "")


if __name__ == "__main__":
    unittest.main()
