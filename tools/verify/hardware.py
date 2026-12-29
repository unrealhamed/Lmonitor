"""Lmonitor's readers and pages' data on made-up PCs (replay.py): what goes in has to come out, what a PC does not have is None and has a reason, never 0 or an old number.
   hardware.py PC        -> one JSON: {"checks": [[name, passed, words]]}   (one process for each PC: the readers keep things for the whole program)"""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [ROOT, HERE]
import replay

NAMES = {"c_use": "c_use", "c_temp": "c_temp", "c_pow": "c_pow", "g_use": "g_use", "g_temp": "g_temp", "g_hot": "g_hot", "g_pow": "g_pow", "g_clk": "g_clk", "c_clk": "c_clk"}


def main(name):
    os.environ["APPDATA"] = tempfile.mkdtemp(prefix="lmonitor_hw_")
    d = replay.PCS[name] if name != "mine" else replay.mine(os.environ["LMONITOR_TRACE"])
    f = replay.Fake(d, stand=0)
    E = f.install()
    from lmonitor.backend import Backend
    out = []

    def chk(what, ok, words=""):
        out.append([what, bool(ok), str(words)])
    b = Backend()
    want = d["trace"][0]

    def sample(n=2):
        for _ in range(n):                       # the background readers' own work, now and here instead of within a second
            b.gpu._poll(); b.cpu._update(); b.telemetry.sensors._read(); b._fl_t = 0
            b.sample()
        return b.telemetry.snap
    b.host.enable_extras()
    sample(); time.sleep(.3); s = sample()

    def same(row, snap):
        bad = []
        for k, q in NAMES.items():
            w, g = row.get(k), snap.get(q)
            if w is None and k == "c_clk":
                continue                                  # (without a sensor Windows' own number may stand in)
            if (w is None) != (g is None) or (w is not None and abs(w - g) > max(.6, abs(w) * .002)):
                bad.append("%s: in %s, out %s" % (k, w, g))
        w, g = row.get("vram"), (snap.get("g_mem") or (None,))[0]
        if (w is None) != (g is None) or (w is not None and abs(w - g) > .01):
            bad.append("vram: in %s, out %s" % (w, g))
        return bad
    bad = same(want, s)
    chk("every reading comes out as it went in, a missing one as missing", not bad, "; ".join(bad))
    chk("maker of the graphics card", b.gpu.vendor() == ({"nvidia": "nvidia", "amd": "amd"}.get(d["kind"], "other")), b.gpu.vendor())
    fans = b.fan_list()
    if name == "mine" or (d["asus"] and d["kind"] != "none"):
        chk("fans of the laptop", [r for _, r in fans] == [want["fan1"], want["fan2"]], fans)
    elif d["board"]:
        chk("every fan of the case and the card once", len(fans) == len(d["board"]) + d["gpu_fans"] and all(r in (want["fan1"], want["fan2"]) for _, r in fans), fans)
    elif not d["asus"]:
        chk("no fan is made up", fans == [], fans)
    dash = b.dashboard()
    chk("the pages get their data", dash.get("ready") and json.dumps(dash, default=str), len(json.dumps(dash, default=str)))
    from lmonitor.hardware import hardware_layout as hl
    b.telemetry.info._collect()
    lay = hl.build(hl.inventory(), b.telemetry.info, b.host, b.gpu)
    chk("laptop or desktop", lay["kind"] == ("laptop" if d["laptop"] else "desktop"), lay["kind"])
    chk("processor and card by name", d["cpu"].split("(")[0].split()[-1].lower() in json.dumps(lay["cpu"]).lower() and (d["gpu"].split()[-1] in json.dumps(lay["gpu"]) if d["gpu"] else True), (lay["cpu"].get("name"), (lay.get("gpu") or {}).get("name")))
    chk("the drawing's numbers", b.missing_why() is not None)
    if name == "very_hot":
        a = b.alerts; now = time.time()
        for i in range(60):
            a.check(s, 60.0, now=now + i, thermal=True)
        got = {x["key"] for x in a.recent}
        chk("very hot: warnings", {"cpu_hot", "gpu_hot"} <= got, got)
        chk("very hot: the card says it holds back", b.gpu.thermal is True, b.gpu.thermal)
    if name in ("gpu_lost", "cpu_lost", "mine"):
        stops = (0, 25, 45) if name != "mine" else tuple(range(0, len(d["trace"]), max(1, len(d["trace"]) // 40)))
        for t in stops:
            f.stand = t; bad = same(d["trace"][min(t, len(d["trace"]) - 1)], sample())
            if bad or name != "mine":
                chk("second %d of the recording" % t, not bad, "; ".join(bad))
        if name == "mine":
            chk("a real game played back, %d moments" % len(stops), not any(not o[1] for o in out if o[0].startswith("second")))
    log = os.path.join(os.environ["APPDATA"], "Lmonitor", "error.log")
    err = open(log, encoding="utf-8", errors="replace").read() if os.path.exists(log) else ""
    chk("nothing in the error log", not err.strip(), err.strip()[-600:])
    print("RESULT" + json.dumps(out), flush=True)
    os._exit(0)


if __name__ == "__main__":
    main(sys.argv[1])
