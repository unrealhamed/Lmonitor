"""A whole cooling test in the real window: both loads, until the temperature stands still, the cool-down, the saved result; then one that is stopped by hand.
The graphics card's readings are the real ones. The processor's come made up from the core (89 °C all the time, no administrator here), so Lmonitor keeps its
load on the processor small: at the temperature it aims for it never adds more. Takes about 6 minutes (12 at most) and the graphics card."""
import json
import os
import subprocess
import sys
import time

import psutil

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "native", "core"), HERE]
import flows                                                                  # noqa: E402
import sim_test as S                                                          # noqa: E402
# the window as it is, only its sensor library stays closed: without administrator rights that would answer "no temperature", and the core's readings would not be asked
WINDOW = "import sys, runpy; from lmonitor.engine import LibreHardwareHost as H; H._open_now = lambda s: None; sys.argv[0] = 'lmonitor.qt'; runpy.run_module('lmonitor.qt', run_name='__main__')"


def loads():
    return [p for p in psutil.process_iter(["cmdline"]) if "--gpu-load" in (p.info["cmdline"] or [])]


def state(w):
    return json.loads(w.js("JSON.stringify((function () { var d = tools.cooling; return {state: d.state, phase: d.phase, secs: d.secs, live: d.live, n: d.times ? d.times.length : 0, res: d.result || null, gline: d.gline, line: d.line} })())"))


def run():
    out = []; chk = lambda n, ok, x="": out.append((n, bool(ok), str(x), []))
    d = flows.data("cooling", on=False, hud_on=False); saved = os.path.join(d, "Lmonitor", "cooling_tests.json"); tests = lambda: json.load(open(saved, encoding="utf-8")) if os.path.exists(saved) else []
    rows = os.path.join(d, "rows.txt"); open(rows, "w").write("30 89 45 3100 5 47 52 14 990 1.2 8 44 3100 3300 -\n"); before = len(tests())
    env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8", LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt"))
    core = subprocess.Popen([flows.CORE, "--startup", "/data", d, "/window", "none --window", "/replay", rows], cwd=ROOT, env=env); time.sleep(3)
    subprocess.Popen([sys.executable, "-c", WINDOW, "--window", "--no-admin"], cwd=ROOT, env=env); w = flows.Win(d); card = S.card()
    import pynvml as nv
    heat = lambda: nv.nvmlDeviceGetTemperature(nv.nvmlDeviceGetHandleByIndex(0), 0)
    try:
        chk("the window opens", w.ready() is not None); w.send("page Cooling test"); time.sleep(4)
        w.js("tools.coolingStart('verify', 'both', false, [])"); t0 = time.time(); use, cpu, hot, x, err = [], [], [], None, ""
        psutil.cpu_percent(None)
        while time.time() - t0 < 800:
            time.sleep(2); x = state(w)
            if x["state"] != "running":
                break
            if x["phase"] == "cool":
                continue
            if time.time() - t0 > 15:
                use.append(card()[0]); cpu.append(psutil.cpu_percent(None)); q = (x["live"] or {}).get("g_temp"); n = heat()
                if q is not None:
                    hot.append(abs(q - n))
        took = time.time() - t0; r = (x or {}).get("res") or {}
        chk("the load really works", use and sorted(use)[len(use) // 2] >= 80, "graphics card in use: %s %%" % (sorted(use)[len(use) // 2] if use else "-"))
        chk("the temperature it shows is the card's", len(hot) > 20 and sorted(hot)[int(len(hot) * .9)] <= 3, "%d readings, at most %s degrees apart in 9 of 10" % (len(hot), sorted(hot)[int(len(hot) * .9)] if hot else "-"))
        new = tests(); last = max(new, key=lambda q: q["when"]) if new else {}
        chk("it ends by itself, with a result", x["state"] == "done" and not last.get("reason") and 150 < took < 780, "%s after %.0f s %s" % (x["state"], took, r.get("reason", "")))
        chk("the result is saved, with a score", len(new) == before + 1 and last.get("name") == "verify" and last.get("score") is not None, "score %s, %d saved, %d before" % (last.get("score"), len(new), before))
        ln = last.get("line") or {}; chk("its chart holds the load and the cool-down", len(ln.get("t") or []) >= 40 and ln.get("span", 0) >= ln.get("load", 1e9) + 100, "%d points, load %s s, all %s s" % (len(ln.get("t") or []), ln.get("load"), ln.get("span")))
        chk("it opens again from the list", w.js("!!tools.coolingOpen(%r).result" % last.get("when", 0)) is True)
        chk("no load is left", not loads())
        w.js("tools.coolingStart('stopped', 'both', false, [])"); time.sleep(14); on = len(loads()); w.js("tools.coolingStop()"); t = time.time()
        while loads() and time.time() - t < 8:
            time.sleep(.05)
        gone = time.time() - t; time.sleep(2.5); x = state(w); chk("stopped by hand: the load ends at once", on and gone < 3 and x["state"] == "stopped", "%.1f s, %s" % (gone, x["state"]))
    except Exception as e:
        chk("the window answers", False, repr(e))
    finally:
        try:
            w.js("tools.coolingStop()"); time.sleep(1); w.js("close()")
        except Exception:
            pass
        time.sleep(2); subprocess.run([flows.CORE, "/quit", "/data", d], timeout=10)
        try:
            core.wait(10)
        except subprocess.TimeoutExpired:
            core.kill()
        for p in flows.windows() + loads():
            p.kill()
    e = w.errors(); chk("nothing in the error log", not e.strip(), e[-500:]); return out


if __name__ == "__main__":
    for n, ok, words, _ in run():
        print("ok  " if ok else "FAIL", n, "|", words.replace("\n", " / "), flush=True)
