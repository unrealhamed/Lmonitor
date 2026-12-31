"""The start of the program, the QR code, the displays' names, the choice of the graphics card: the C++ window against the Python code.
    python native/window/compare_start.py _build/window/test_start.exe"""
import os
import random
import sys
import tempfile

from same import Same

from lmonitor import launcher
from lmonitor.engine import qr, Autostart, RivaTuner
from lmonitor.qt import displays, gpu_pick, gpuload


def main():
    s, r = Same(), random.Random(3)
    texts = ["", "a", "http://192.168.1.20:47811/#p=" + "ab" * 32, "http://10.0.0.7:47811/app", "سلام", "x" * 106] + ["".join(r.choice("abc:/.#0123456789XYZ") for _ in range(r.randrange(1, 107))) for _ in range(60)]
    for t in texts:
        rows = qr.Qr.rows(t)
        s.add("qr", t, ["".join("1" if x else "0" for x in l) for l in rows])
    d = tempfile.mkdtemp()
    for i in range(60):
        now = 1767000000.5
        t = "".join("%s %s\n" % (r.choice([int(now) - r.randrange(0, 200000), "x", int(now) + 50]), r.choice(["1.47.0", "1.47.0", "1.45.0", ""])) for _ in range(r.randrange(0, 25)))
        open(os.path.join(d, "core_crashes.txt"), "w").write(t)
        s.add("crashes", [t, now], launcher.crashed(d, now))
    for t in ("", "[Hooking]\nEnableHooking\t\t= 1\n", "[Hooking]\nX = 1\n", "[Framerate]\nLimit = 5\n\n", "EnableHooking=2\n[A]"):
        f = os.path.join(d, "Profiles", "a.exe.cfg")
        os.makedirs(os.path.dirname(f), exist_ok=True)
        if t:
            open(f, "w", newline="\n").write(t)
        elif os.path.exists(f):
            os.remove(f)
        RivaTuner.exclude("a.exe", d)
        s.add("rtss", t, open(f, encoding="utf-8").read())
    for user, exe in (("PC\\A & B", "D:\\App\\L <x>\\Lmonitor.exe"), ("X\\کاربر", "C:\\Users\\کاربر\\Lmonitor.exe")):
        s.add("task", [user, exe], Autostart.xml(user, exe, "--startup", os.path.dirname(exe)))
    names = ["B156HAN15.H", "\\\\.\\DISPLAY1", "Generic PnP Monitor", "LG ULTRAGEAR", "", "DELL U2720Q", "AUO3Bxx"]
    for i in range(80):
        n = r.randrange(1, 4)
        sc = [[r.choice(names), 1920 * k, 0] for k in range(n)]
        fo = [[1920 * k + r.choice([0, 0, 5]), 0, r.random() < .3, r.choice(["", "LG ULTRAGEAR", "DELL"])] for k in range(n)]
        s.add("labels", [sc, fo], displays.labels([tuple(x) for x in sc], [dict(x=x[0], y=x[1], internal=x[2], name=x[3]) for x in fo]))
    cards = [("NVIDIA GeForce RTX 4070 Laptop GPU", 0x10de, False, 8 << 30), ("Intel(R) Iris(R) Xe Graphics", 0x8086, False, 128 << 20), ("Microsoft Basic Render Driver", 0x1414, True, 0), ("AMD Radeon RX 7600", 0x1002, False, 8 << 30)]
    keep = gpu_pick.adapters, gpu_pick.screen_gpus, gpu_pick.adapter_memory
    for i in range(80):
        l = [[k, *r.choice(cards)] for k in range(r.randrange(0, 4))]
        on = [r.choice(cards)[0] for _ in range(r.randrange(0, 3))]
        want = r.choice(["", "0", "1", "7"])
        gpu_pick.adapters = lambda: [(k, n, v, True, w) for k, n, v, w, m in l]
        gpu_pick.screen_gpus = lambda: on
        gpu_pick.adapter_memory = lambda: {n: m >> 20 for k, n, v, w, m in l}
        os.environ["QT_D3D_ADAPTER_INDEX"] = want
        a, b = gpu_pick.choose(), gpuload.pick_adapter()[0]
        s.add("pick", [l, on, want], [-1 if a is None else a, gpu_pick.real_gpu(), -1 if b is None else b])
    os.environ.pop("QT_D3D_ADAPTER_INDEX", None)
    gpu_pick.adapters, gpu_pick.screen_gpus, gpu_pick.adapter_memory = keep
    return s.run(sys.argv[1])


if __name__ == "__main__":
    sys.exit(main())
