"""The live engine in C++ (test_engine.exe) and the Python program read the same PC at the same moment; what the pages would show is put side by side:
the same fields, the same words, and numbers that lie close together (they are read some milliseconds apart).
  python native/window/compare_engine.py _build/window/test_engine.exe"""
import json, os, subprocess, sys, tempfile, threading, time
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
SECS = 14


def far(k, a, b):
    """Two readings of a live number: too far apart to be the same thing?"""
    k = k.split("/")[-2] if k.split("/")[-1].isdigit() else k.split("/")[-1]
    if k in ("free_gb", "total_gb", "total", "full_wh", "design_wh", "health", "pct", "link", "use_total", "fan_full"):
        return abs(a - b) > max(.3, abs(a) * .01)
    if k in ("temp", "hot", "ram_gb", "used", "used_gb", "vram", "remaining_wh"):
        return abs(a - b) > 6
    return False                                 # loads, speeds and watts jump from one moment to the next


def walk(p, a, b, bad, seen):
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        if a != b:
            bad.append((p, a, b))
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if far(p, a, b):
            bad.append((p, a, b))
    elif isinstance(a, dict) and isinstance(b, dict):
        for k in set(a) ^ set(b):
            bad.append((p + "/" + str(k), "yes" if k in a else "-", "yes" if k in b else "-"))
        for k in set(a) & set(b):
            walk(p + "/" + str(k), a[k], b[k], bad, seen)
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            bad.append((p, "%d entries" % len(a), "%d entries" % len(b)))
        for i, (x, y) in enumerate(zip(a, b)):
            walk(p + "/" + str(i), x, y, bad, seen)
    elif a != b:
        num = lambda s: "".join("0" if c.isdigit() else c for c in str(s)).replace("00", "0").replace("00", "0").replace("00", "0")
        if num(a).replace("0.0", "0") != num(b).replace("0.0", "0"):
            bad.append((p, a, b))
    seen[0] += 1


def main():
    tmp = tempfile.mkdtemp(prefix="lm_engine_")
    two = [os.path.join(tmp, x) for x in ("py", "cpp")]
    for d in two:
        os.makedirs(d)
    # the program beside which the window lives: its own copy, nothing on the screen (it reads the processor for both)
    os.environ["LMONITOR_DEV_CTL"] = os.path.join(tmp, "ctl.txt")
    side = os.path.join(tmp, "core")
    for d in [side] + two:
        os.makedirs(os.path.join(d, "Lmonitor"), exist_ok=True)
        with open(os.path.join(d, "Lmonitor", "settings.json"), "w") as f:
            json.dump({"on": False, "hud_on": False, "onboard": "done", "net_unit": "bytes"}, f)
    CORE = subprocess.Popen([os.path.join(ROOT, "native", "core", "LmonitorCore.exe"), "/data", side, "/quiet", "/for", str(SECS + 12)], creationflags=0x08000000)
    time.sleep(2)
    env = dict(os.environ, APPDATA=two[1], PATH=r"D:\App\Qt\bin;" + os.environ["PATH"])
    os.environ["APPDATA"] = two[0]
    from lmonitor import core
    from lmonitor.engine.readers import BackgroundReader
    core.WINDOW = True
    from lmonitor.backend import Backend
    from lmonitor.engine.winapi import WinApi
    WinApi.setup()
    b = Backend()
    b.settings.data["alerts_on"] = True
    b.yourpc_open = b.graph_fast = b.ram_open = True
    end = time.time() + SECS
    p = subprocess.Popen([os.path.abspath(sys.argv[1]), str(SECS)], env=env, stdout=subprocess.PIPE, creationflags=0x08000000)
    out = []
    t = threading.Thread(target=lambda: out.append(p.communicate()[0]))
    t.start()
    b.hardware_layout()
    due = 0
    while time.time() < end:
        if time.time() >= due:
            due = time.time() + 1
            b.sample()
            d = b.dashboard()
        b.hud_tick()
        time.sleep(.03)
    mine = {"dash": b.dashboard(), "live": b.live_view(), "layout": b.hardware_layout()}
    for i in range(6):
        mine["tab%d" % i] = b.hardware(i)
    t.join(30)
    his = json.loads(out[0])
    mine = json.loads(json.dumps(mine, default=str))
    BackgroundReader.stopped = True
    bad, seen = [], [0]
    for k in mine:
        if mine[k] is not None:
            walk(k, mine[k], his[k], bad, seen)
    for x in bad[:80]:
        print("  %-46s python %-40s c++ %s" % (x[0], str(x[1])[:40], str(x[2])[:60]))
    print("%d values, %d different" % (seen[0], len(bad)))
    sys.stdout.flush()
    CORE.terminate()
    os._exit(0)


main()
