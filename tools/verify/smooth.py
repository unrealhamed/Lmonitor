"""Two gates of the user (2026-12-29): the window never stutters, and nothing works while nothing is seen.
   smooth.py ui      every page opened twice in the real window: the longest time without a new picture, 1.45 against 1.44.0
   smooth.py idle    the core alone (no overlay, no window, no game): processor time, pictures drawn, helpers"""
import json
import os
import statistics as st
import subprocess
import sys
import time

import psutil

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import flows                                                                  # noqa: E402
STUTTER = 100                     # ms: what a person still takes for "at once"
IDLE = 0.35                       # % of a core: the clock-tray icon, warnings and the watch for a game are all that is left (measured 0.21 on 2026-12-29)
BEAT = """(function(){ var o = null, c = win.contentItem.data; for (var i = 0; i < c.length; i++) if (c[i] && c[i].objectName === "verifyBeat") o = c[i];
if (!o) { o = Qt.createQmlObject('import QtQuick; Item { id: o; objectName: "verifyBeat"; property var ms: []; FrameAnimation { running: true; onTriggered: o.ms.push(Math.round(frameTime * 10000) / 10) } }', win.contentItem); }
var r = JSON.stringify(o.ms); o.ms = []; return r; })()""".replace("\n", " ")


def opened(root, new, name):
    """-> {page: longest gap between two pictures, ms, the second time it is opened}"""
    d = flows.data(name, on=False); env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8", LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt"))
    p = subprocess.Popen(flows.smoke.window() if root == ROOT else [sys.executable, "-m", "lmonitor.qt", "--no-admin"], cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); w = flows.Win(d); w.proc = p; out = {}
    try:
        w.ready(); time.sleep(7)
        for turn in range(3):
            for page in flows.PAGES:
                w.js(BEAT); w.send("page " + page); time.sleep(.9); ms = json.loads(w.js(BEAT))
                out.setdefault(page, []).append(max(ms[1:] or [999]))
    finally:
        w.stop()
    return out


def idle(secs=60):
    """The core as it is nearly all day: no overlay, no window, no game."""
    d = flows.data("idle", on=False, hud_on=False); log = os.path.join(d, "core.log")
    p = psutil.Popen([flows.CORE, "--startup", "/data", d, "/window", "none --window", "/log", log], cwd=ROOT)
    try:
        time.sleep(12); c = p.cpu_times(); x = p.num_ctx_switches(); t = time.time(); time.sleep(secs); e = p.cpu_times(); y = p.num_ctx_switches(); dt = time.time() - t
        kids = [q.name() for q in p.children(recursive=True)]; mb = p.memory_info().private / 1048576; pics = sum(int(ln.rsplit("pics ", 1)[1]) for ln in open(log, errors="replace").read().splitlines()[-40:] if " pics " in ln)
    finally:
        subprocess.run([flows.CORE, "/quit", "/data", d], timeout=10); p.wait(10)
    return sum(e[:2]) / dt * 100 - sum(c[:2]) / dt * 100, (y.voluntary - x.voluntary) / dt, kids, mb, pics


def ui():
    a, b = opened(flows.OLD, False, "ui44"), opened(ROOT, True, "ui45"); mid = lambda v: st.median(v); out = []
    for q in flows.PAGES:                                                     # (the middle of three: one gap may be Windows' own)
        out.append(("no stutter, opening " + q, mid(b[q]) <= STUTTER, "longest time without a new picture %.0f ms, 1.44.0 %.0f (at most %d)" % (mid(b[q]), mid(a[q]), STUTTER), []))
    x, y = sum(map(mid, b.values())), sum(map(mid, a.values())); out.append(("all pages together: not slower than 1.44.0", x <= y * 1.1, "%.0f ms, 1.44.0 %.0f" % (x, y), [])); return out


def nothing_seen():
    cpu, wakes, kids, mb, pics = idle()
    return [("nothing seen: no picture is drawn, no helper runs", pics == 0 and not kids, "%d pictures, helpers %s" % (pics, kids), []),
            ("nothing seen: the processor rests", cpu <= IDLE, "%.2f %% of one core (at most %.2f), %d wake-ups a second, %.0f MB" % (cpu, IDLE, wakes, mb), [])]


if __name__ == "__main__":
    for n, ok, w, _ in {"idle": nothing_seen, "ui": ui}[sys.argv[1]]():
        print("ok  " if ok else "FAIL", n, "|", w)
