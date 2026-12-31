"""The window and the core together: what the icon beside the clock asks for, a second start, made small while something still works, the phone's code, the states of an update.
    beside.py          the Python window, or the one LMONITOR_WINDOW names"""
import base64
import ctypes
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, ROOT]
import flows                                                                  # noqa: E402
from lmonitor.engine.qr import Qr                                             # noqa: E402
k = ctypes.WinDLL("kernel32"); k.OpenEventW.restype = ctypes.c_void_p


def tell(what):
    h = k.OpenEventW(2, False, "Local\\Lmonitor%sDev" % what)
    return bool(h and k.SetEvent(ctypes.c_void_p(h)))


def until(f, secs=6):
    t = time.time()
    while time.time() - t < secs:
        try:
            if f():
                return True
        except (RuntimeError, OSError, ValueError):
            pass
        time.sleep(.05)
    return False


def dots(png):
    import io
    from PIL import Image
    i = Image.open(io.BytesIO(png)).convert("1"); return i.size, i.tobytes()


def main():
    out = []; chk = lambda n, ok, w="": (out.append(bool(ok)), print("ok  " if ok else "FAIL", n, "|", w, flush=True))
    d = flows.data("beside", phone_on=True, on=False); f = lambda n: os.path.join(d, "Lmonitor", n); read = lambda n: json.load(open(f(n), encoding="utf-8"))
    env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8", LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt")); cmd = [flows.CORE, "/data", d, "/quiet", "/window", flows.WINDOW]; w = flows.Win(d); label = lambda: w.js("pages[page].label")
    core = subprocess.Popen(cmd, cwd=ROOT, env=env)
    try:
        chk("the window opens", w.ready() is not None)
        for ev, page in (("Slow", "PC check"), ("Last", "Sessions"), ("Pair", "Phone")):
            chk("the icon's entry %s opens %s" % (ev, page), tell(ev) and until(lambda: label() == page), label())
        # the phone's code: the core takes it, and it can be thrown away
        chk("the phone's page is there", until(lambda: json.loads(w.js("JSON.stringify(backend.phone.state)"))["state"] == "on", 12)); w.js("backend.phone.newCode()")
        s = json.loads(w.js("JSON.stringify(backend.phone.state)")); chk("a code for the phone", s["code"].startswith("data:image/png") and 290 < s["left"] <= 300 and s["app"].startswith("data:image/png"), {x: s[x] for x in ("left", "why", "here", "slow")})
        chk("the core takes the code", until(lambda: read("phone_state.json").get("until", 0) > time.time() + 200)); w.js("backend.phone.hideCode()"); chk("a code nobody sees is over", until(lambda: read("phone_state.json").get("until", 0) < time.time()))
        # the overlay's key and an overlay that was dragged come from the core
        w.send("page Your PC"); on = w.js("backend.overlayOn"); tell("Key"); chk("the key switches the overlay", until(lambda: w.js("backend.overlayOn") != on)); tell("Key"); until(lambda: w.js("backend.overlayOn") == on)
        look = w.js("backend.overlayPreset"); w.js("backend.setOverlayOn(true)"); tell("Look"); chk("the key for the next look", until(lambda: w.js("backend.overlayPreset") != look), "%s -> %s" % (look, w.js("backend.overlayPreset")))
        json.dump({"pos": "custom", "x": 321, "y": 123, "monitor": "primary", "language": "fa"}, open(f("core_place.json"), "w")); tell("Place"); chk("a dragged overlay's place is kept, and nothing else", until(lambda: w.settings()["x"] == 321) and w.settings()["pos"] == "custom" and w.settings()["language"] == "en")
        # a second start: the same window comes to the front, no second one
        n = [p.pid for p in flows.windows()]; subprocess.run(cmd, cwd=ROOT, env=env, timeout=10); time.sleep(2); chk("a second start opens no second window", [p.pid for p in flows.windows()] == n and w.js("visible") is True, n)
        # the states of an update
        for st in ({"state": "available", "version": "9.9.9", "notes": ["a"], "mandatory": False}, {"state": "downloading", "version": "9.9.9", "done": 5, "total": 10}, {"state": "error", "version": "9.9.9", "error": "x"}, {"state": "none"}):
            w.send("upd " + json.dumps(st)); chk("update: " + st["state"], json.loads(w.js("JSON.stringify(backend.update)")).get("state") == st["state"])
        # made small while something still works: it waits for the end of it
        w.send("upd " + json.dumps({"state": "downloading", "version": "9.9.9", "done": 5, "total": 10})); w.send("window min"); time.sleep(6); chk("made small during a download: it stays", bool(flows.windows()))
        w.send("upd " + json.dumps({"state": "none"})); chk("and ends after it", until(lambda: not flows.windows(), 9))
        tell("Show") if flows.windows() else subprocess.run(cmd, cwd=ROOT, env=env, timeout=10); chk("opened again on Home", w.ready() is not None and label() == "Your PC", label())
    finally:
        subprocess.run([flows.CORE, "/quit", "/data", d], timeout=10); core.wait(15); chk("the window ends with the core", until(lambda: not flows.windows(), 8))
        for p in flows.windows():
            p.kill()
    # the picture of the code holds the address and the secret (no core here: what the window writes for it stays to be read)
    d = flows.data("beside2", phone_on=True); env.update(APPDATA=d, LMONITOR_DEV_CTL=os.path.join(d, "ctl.txt")); w = flows.Win(d); json.dump({"state": "on", "ip": "192.0.2.7", "port": 47811, "phones": []}, open(os.path.join(d, "Lmonitor", "phone_state.json"), "w"))
    p = subprocess.Popen(flows.smoke.window(), cwd=ROOT, env=env); w.proc = p
    try:
        w.ready(); w.js("backend.phone.newCode()"); a = json.load(open(os.path.join(d, "Lmonitor", "phone_ask.json"))); png = json.loads(w.js("JSON.stringify(backend.phone.state)"))
        chk("the code holds the address and the secret", len(a["pair"]) == 64 and dots(base64.b64decode(png["code"].split(",")[1])) == dots(Qr.png("http://192.0.2.7:47811/#p=" + a["pair"])), png["address"])
        chk("without the core the page says so", png["here"] is False and png["why"], png["why"])
    finally:
        w.stop()
    e = w.errors(); chk("nothing in the error log", not e.strip(), e[-400:]); return int(not all(out))


if __name__ == "__main__":
    sys.exit(main())
