"""A short film of the app on the emulator: scan, connect, the tabs, an alert while it is closed, the required update.   python tools/verify/film.py [out.mp4] [two: only the second half again]"""
import os
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from android import OUT, PARTS, TABS, apk, fresh, go_on, tap  # noqa: E402,F401
from droid import APP, HIDE, Droid, Pc, json, qr  # noqa: E402


class Reel:
    """What the screen shows, until stop()."""
    def __init__(self, d, name):
        self.d, self.name = d, name
        self.t = threading.Thread(target=d.sh, args=(f"screenrecord --size 720x1560 --bit-rate 6000000 --time-limit 120 /sdcard/{name}.mp4",), kwargs={"timeout": 150})
        self.t.start()
        time.sleep(1)

    def stop(self):
        time.sleep(1)
        self.d.sh("pkill -INT screenrecord")
        self.t.join()
        f = os.path.join(OUT, self.name + ".mp4")
        self.d.run("pull", f"/sdcard/{self.name}.mp4", f)
        return f


def scan(d, pc):
    d.until("!!document.querySelector('.btn.pri')", 5)
    d.js("document.querySelector('.btn.pri').click()")
    d.until("Shell.torch && !Shell.torch.style.visibility", 12)
    time.sleep(2)
    d.js("LmNative.proof(%s)" % json.dumps(qr(pc.code())))


def main():
    out = next((a for a in sys.argv[1:] if a.endswith(".mp4")), os.path.join(OUT, "film.mp4"))
    d, now, old = Droid(), apk(), apk("1.44.9")
    pc = Pc(full=True, language="fa", ui_mode="dark")
    reels = []
    try:
        if "two" in sys.argv:
            reels.append(os.path.join(OUT, "one.mp4"))
        for ver in (now, old)["two" in sys.argv:]:
            d.run("uninstall", APP)
            d.install(ver)
            fresh(d)
            d.js("store.set('fa', true); location.reload()")
            time.sleep(1)
            d.join()
            d.js("Shell.welcome()")
            d.js("Shell.scan()")                # the camera of the emulator starts slowly the first time: not in the film
            d.until("Shell.torch && !Shell.torch.style.visibility", 20)
            d.js("Shell.back(); Shell.welcome()")
            time.sleep(1.5)
            if ver == now:
                r = Reel(d, "one")
                time.sleep(2)
                scan(d, pc)
                d.until("Shell.screen==='named'", 15)
                time.sleep(2.5)
                go_on(d)
                time.sleep(3)
                for k in TABS[1:] + ("home",):
                    d.js(f"go('{k}')")
                    time.sleep(2.2)
                d.js("Peek.open('ct')")
                time.sleep(2)
                d.js("Peek.close(); openGlance(true)")
                time.sleep(3)
                d.js("closeGlance()")
                d.until("Shell.armed !== ''", 10)
                d.sh("input keyevent 3")
                pc.say("phone_try.txt", {"cpu": 97}, None)
                t = time.time()
                while time.time() - t < 25 and not any("97" in a for a, _b in d.notes()):
                    time.sleep(0.5)
                time.sleep(1)
                d.sh("cmd statusbar expand-notifications")
                time.sleep(3)
                d.sh("cmd statusbar collapse")
                reels.append(r.stop())
                pc.say("phone_try.txt", {"cpu": 60}, None)
            else:
                d.sh(f"appops set {APP} REQUEST_INSTALL_PACKAGES allow")
                shutil.copyfile(now, os.path.join(pc.f, "Lmonitor.apk"))
                r = Reel(d, "two")
                scan(d, pc)
                d.until("Shell.screen==='update'", 15)
                time.sleep(2.5)
                d.js("document.querySelector('.btn.pri').click()")
                time.sleep(3)
                tap(d, ["Update", "Install"])
                time.sleep(5)
                d.wifi()                        # (its made-up Wi-Fi falls away now and then when the PC is busy)
                d.open(True)
                if not d.until("!!now && !!view", 20):
                    raise SystemExit("film: the updated app did not come back to its PC")
                time.sleep(3)
                reels.append(r.stop())
    finally:
        pc.end()
        d.end()
    lst = os.path.join(OUT, "reels.txt")
    with open(lst, "w", encoding="utf-8") as f:
        f.writelines("file '%s'\n" % x.replace("\\", "/") for x in reels)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-vf", "fps=30", "-c:v", "libx264", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", out], check=True, creationflags=HIDE)
    print(out, os.path.getsize(out))


if __name__ == "__main__":
    main()
