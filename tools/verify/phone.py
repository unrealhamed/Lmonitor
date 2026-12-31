"""The phone's page in a real browser (tests/phone/pages.mjs) against the built core. python tools/verify/phone.py [--quick | --live] [--out FOLDER] -> exit 0 = all good"""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "tests", "ui_smoke")]
from smoke import window                                         # noqa: E402
import test_phase130 as t                                       # noqa: E402  (how a core is started and ended)


def cycles(pid):
    """The processor cycles a program has used so far."""
    k, n = ctypes.WinDLL("kernel32"), ctypes.c_ulonglong()
    k.OpenProcess.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.OpenProcess(0x1000, False, pid))
    k.QueryProcessCycleTime(h, ctypes.byref(n))
    k.CloseHandle(h)
    return n.value


def cost():
    """What the phone page takes from the PC: off, on without a phone, with a phone that asks once a second; and the memory after thousands of letters."""
    import psutil
    secs, out = 15, []
    both = [t.start({"phone_on": on}, "Cost130%d" % on) for on in (False, True)]       # side by side: the same busy or quiet PC for both
    try:
        time.sleep(6)
        pr = [psutil.Process(x[1].pid) for x in both]
        a, t0 = [cycles(x.pid) for x in pr], time.time()       # (the clock of Windows counts in steps of 16 ms: 0.1 % of these 15 s; cycles are exact)
        time.sleep(secs)
        off, on = [100 * (cycles(y.pid) - x) / (time.time() - t0) / (psutil.cpu_freq().max * 1e6) for x, y in zip(a, pr)]
        thr = [x.num_threads() for x in pr]
        load = lambda s, *m: subprocess.Popen([t.NODE, os.path.join(ROOT, "tests", "phone", "load.mjs"), both[1][0], "Cost1301", sys.executable, os.path.join(ROOT, "tests", "phone", "poke.py"), str(s), *m], stdout=subprocess.PIPE, text=True, creationflags=t.HIDE)
        q = load(secs + 6)
        time.sleep(4)
        a, t0 = [cycles(x.pid) for x in pr], time.time()       # (exact as well: the same code gave 0.2 to 0.8 % with the clock of Windows)
        time.sleep(secs)
        beside, w = [100 * (cycles(y.pid) - x) / (time.time() - t0) / (psutil.cpu_freq().max * 1e6) for x, y in zip(a, pr)]
        q.communicate()
        m0 = pr[1].memory_info().private / 2**20
        n = json.loads(load(8, "fast").communicate()[0])
        m1 = pr[1].memory_info().private / 2**20
        n2 = json.loads(load(8, "fast").communicate()[0])
        m2 = pr[1].memory_info().private / 2**20
        out = [("on without a phone costs nothing", on - off < 0.15, "%.2f %% -> %.2f %% of one core, threads %s" % (off, on, thr)),
               ("a phone costs next to nothing", w - beside < 0.6, "%.2f %% -> %.2f %% of one core" % (beside, w)),
               ("no memory growth with a phone", m2 - m1 < 0.7 and n["ok"] == n["asked"] and n2["ok"] == n2["asked"] and n["ok"] + n2["ok"] > 2000, "%.1f -> %.1f -> %.1f MB after %d letters" % (m0, m1, m2, n["ok"] + n2["ok"]))]
        d = tempfile.mkdtemp(prefix="lm_air_")
        try:                                                     # the map with its warm air in a browser (1.46.0): no more than the air of 1.45.0 took
            for kind in ("laptop", "desktop"):
                f = os.path.join(d, kind + ".json")
                open(f, "w", encoding="utf-8").write(subprocess.run([sys.executable, os.path.join(ROOT, "tests", "phone", "mapout.py"), kind], capture_output=True, text=True, encoding="utf-8", env=dict(os.environ, PYTHONIOENCODING="utf-8"), creationflags=t.HIDE).stdout)
                a = json.loads(subprocess.run([t.NODE, os.path.join(ROOT, "tests", "phone", "aircost.mjs"), f, "-", os.path.join(ROOT, "native", "core", "phone", "map.js")], capture_output=True, text=True, encoding="utf-8", creationflags=t.HIDE).stdout)[0]
                out.append(("the map with its warm air stays light (%s)" % kind, a["fps"] <= 31 and a["air_ms"] <= 1.1 * a["old_ms"], "%s pictures a second, %s %% of a core, the air %s ms a picture, the pictures of the one before %s ms" % (a["fps"], a["main_pct"], a["air_ms"], a["old_ms"])))
        finally:
            shutil.rmtree(d, ignore_errors=True)
    finally:
        for i, x in enumerate(both):
            t.stop(x[0], x[1], "Cost130%d" % i)
    for name, ok, words in out:
        print("%s %s | %s" % ("ok  " if ok else "FAIL", name, words))
    return 0 if out and all(x[1] for x in out) else 1


def one(part, out):
    """One part of the page's checks with a core and a browser of its own -> (part, its lines, what the script said beside them)."""
    name = "Page130" + part
    d, p = t.start({"phone_on": True, "phone_apps": True, "game_names": {"gowr.exe": "God of War Ragnar\u00f6k"}}, name, "/window", subprocess.list2cmdline(window("--window")), rows=t.game_rows())
    env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8")
    try:
        subprocess.run([sys.executable, "-c", CODE], env=env, check=True, creationflags=t.HIDE)
        for job in ("phone-map", "phone-last"):                      # as the core asks for them
            subprocess.run(window("--job", job), env=env, cwd=ROOT, check=True, creationflags=t.HIDE)
        r = subprocess.run([t.NODE, os.path.join(ROOT, "tests", "phone", "pages.mjs"), d, name, sys.executable, os.path.join(ROOT, "tests", "phone", "poke.py"), out, "part=" + part] + [x for x in ("quick", "live") if "--" + x in sys.argv],
                           capture_output=True, text=True, encoding="utf-8", timeout=420, creationflags=t.HIDE)
        got = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
        return part, got if got and not r.returncode else got + [{"name": "the script", "ok": False, "more": r.stderr[-700:]}], r.stderr.strip()[-500:]
    finally:
        t.stop(d, p, name)


CODE = """import json,os,sys;sys.path[:0]=[%r,%r,%r];import mapout;from lmonitor.engine import SessionStore,Paths;from test_phase130 import session
json.dump({'layout':mapout.sample('laptop')},open(os.path.join(Paths.CFG_DIR,'hardware_layout.json'),'w',encoding='utf-8'));f=[60.0]*300;f[100]=f[101]=22.0;f[200]=41.0;st=SessionStore()
for i,a in enumerate((60.0,58.0,61.0,59.0,52.0)):
    st.save({'game':'GoWR.exe','start':%f-86400*(5-i),'duration':600.0,'avg_fps':a,'low1':a-13.0,'c_temp':[78,91],'g_temp':[66,71],'gpu_name':'X','smart':{'main':'gpu','verdict':['The game was smooth the whole time.','\u0628\u0627\u0632\u06cc \u06a9\u0644 \u0645\u062f\u062a \u0631\u0648\u0627\u0646 \u0628\u0648\u062f.']},'marks':[204.0]},session(f))
""" % (ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "tests", "phone"), time.time())


def main():
    if "cost" in sys.argv:
        return cost()
    out, bad, n = os.path.abspath(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else os.path.join(ROOT, "_verify", "phone"), 0, 0
    with ThreadPoolExecutor(3) as pool:                          # side by side: the flow (once), and every page in each language
        for part, got, words in pool.map(lambda q: one(q, out), ["flow"] if "--live" in sys.argv else ["flow", "fa", "en"]):
            n += len(got)
            print(words)
            for g in got:
                if not g["ok"]:
                    bad += 1
                    print("FAIL %s: %s | %s" % (part, g["name"], str(g.get("more"))[:700]))
    print("%s the phone page in a browser | %d checks, %d bad" % ("FAIL" if bad else "ok  ", n, bad))
    print("phone page: %d checks, %d bad -> %s" % (n, bad, out))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
