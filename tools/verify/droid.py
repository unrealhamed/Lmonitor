"""Drives the app for Android on an emulator that has no window: adb, and the page through the debugger of its WebView (only the "proof" build lets anyone in). Used by android.py."""
import base64
import json
import os
import re
import secrets
import socket
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools"), os.path.join(ROOT, "tests")]
import build_app  # noqa: E402

HIDE, APP = 0x08000000, "io.github.unrealhamed.lmonitor"
ADB = os.path.join(build_app.HOME, "sdk", "platform-tools", "adb.exe")


class Web:
    """The page inside the app, by the debugger's protocol (a web socket, as small as it gets)."""
    def __init__(self, port):
        page = next(p for p in json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=5)) if p["url"].startswith("https://app.lmonitor.local"))
        self.s, self.n = socket.create_connection(("127.0.0.1", port), 20), 0
        self.s.sendall((f"GET {page['webSocketDebuggerUrl'].split(str(port), 1)[1]} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {base64.b64encode(os.urandom(16)).decode()}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        b = b""
        while b"\r\n\r\n" not in b:
            b += self.s.recv(1)

    def read(self, n):
        b = b""
        while len(b) < n:
            k = self.s.recv(n - len(b))
            if not k:
                raise OSError("the page is gone")
            b += k
        return b

    def js(self, code):
        self.n += 1
        d = json.dumps({"id": self.n, "method": "Runtime.evaluate", "params": {"expression": code, "awaitPromise": True, "returnByValue": True}}).encode()
        m = os.urandom(4)
        self.s.sendall(b"\x81" + (struct.pack(">BH", 254, len(d)) if len(d) < 65536 else struct.pack(">BQ", 255, len(d))) + m + bytes(c ^ m[i % 4] for i, c in enumerate(d)))
        while True:
            text = b""
            while True:
                a, k = self.read(2)
                k = struct.unpack(">H", self.read(2))[0] if k == 126 else struct.unpack(">Q", self.read(8))[0] if k == 127 else k
                text += self.read(k)
                if a & 128:
                    break
            r = json.loads(text)
            if r.get("id") == self.n:
                r = r["result"]
                if "exceptionDetails" in r:
                    raise RuntimeError(code[:80] + ": " + json.dumps(r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]["text"]))[:400])
                return r["result"].get("value")


class Droid:
    """One emulator, started without a window if it is not there yet."""
    def __init__(self, avd="lm35", port=5554):
        self.serial, self.avd, self.web, self.mine = f"emulator-{port}", avd, None, None
        if self.serial not in self.run("devices", s=False):
            exe = os.path.join(build_app.HOME, "sdk", "emulator", "emulator.exe")
            self.mine = subprocess.Popen([exe, "-avd", avd, "-no-window", "-no-audio", "-no-boot-anim", "-no-snapshot", "-no-metrics", "-gpu", "host", "-port", str(port)], env=build_app.env(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=HIDE | 0x4000)
        t = time.time()
        while self.sh("getprop sys.boot_completed").strip() != "1":
            if time.time() - t > 240:
                raise SystemExit("The emulator did not start")
            time.sleep(2)
        self.wifi()
        self.line()

    def line(self, port=47700):
        """10.0.2.2 (this PC, seen from the emulator) goes over adb's cable: the emulator's own way is closed on some networks (2026-12-31: with the PC on a phone's hotspot every connection was refused)."""
        self.run("root")
        time.sleep(3)
        self.run("wait-for-device")
        self.run("reverse", "tcp:%d" % port, "tcp:%d" % port)
        if "10.0.2.2" not in self.sh("iptables -t nat -S OUTPUT"):
            self.sh("echo 1 > /proc/sys/net/ipv4/conf/all/route_localnet; iptables -t nat -I OUTPUT -d 10.0.2.2 -p tcp --dport %d -j DNAT --to-destination 127.0.0.1; "
                    "iptables -t nat -I POSTROUTING -d 127.0.0.1 -p tcp --dport %d -j SNAT --to-source 127.0.0.1" % (port, port))

    def wifi(self):
        """The made-up Wi-Fi of the emulator; after a start it needs a while, or a push."""
        for i in range(30):
            if "10.0.2." in self.sh("ip addr show wlan0"):
                return
            if i % 10 == 3:
                self.sh("svc wifi disable; sleep 1; svc wifi enable; cmd wifi connect-network AndroidWifi open")
            time.sleep(1)
        raise SystemExit("The emulator has no Wi-Fi")

    def run(self, *a, s=True, raw=False, timeout=90):
        r = subprocess.run([ADB, *(["-s", self.serial] if s else []), *a], capture_output=True, timeout=timeout, creationflags=HIDE)
        return r.stdout if raw else (r.stdout + r.stderr).decode("utf-8", "replace")

    def sh(self, c, **k):
        return self.run("shell", c, **k)

    def install(self, apk, fresh=False):
        if fresh:
            self.run("uninstall", APP)
        out = self.run("install", "-r", "-d", apk)
        if "Success" not in out:
            raise RuntimeError(out[-300:])

    def open(self, clear=False):
        """The app in front, and a line to its page."""
        if clear:
            self.sh(f"am force-stop {APP}")
        self.sh(f"am start -W -n {APP}/.MainActivity")
        self.join()

    def join(self):
        for _ in range(40):
            try:
                pid = self.sh(f"pidof {APP}").strip()
                if pid:
                    self.run("forward", "tcp:9333", f"localabstract:webview_devtools_remote_{pid}")
                    self.web = Web(9333)
                    if self.web.js("!!window.Shell && !!document.querySelector('#app > *')"):
                        return
            except (OSError, StopIteration, RuntimeError, ValueError):
                pass
            time.sleep(0.3)
        raise RuntimeError("the page did not come: " + self.sh("logcat -d -t 60 *:E")[-800:])

    def js(self, code):
        return self.web.js(code)

    def until(self, code, secs=10):
        t = time.time()
        while time.time() - t < secs:
            if self.js(code):
                return True
            time.sleep(0.15)
        return False

    def shot(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(self.run("exec-out", "screencap", "-p", raw=True))
        return path

    def notes(self):
        """The notifications of the app: [(title, text)]."""
        d = self.sh("dumpsys notification --noredact")
        out = []
        for b in d.split("NotificationRecord(")[1:]:
            if f"pkg={APP}" in b[:200]:
                t, x = re.search(r"android\.title=\w+ \((.*?)\)\s*$", b, re.M), re.search(r"android\.text=\w+ \((.*?)\)\s*$", b, re.M)
                if t:
                    out.append(tuple(re.sub("[\u2066-\u2069]", "", m.group(1)) if m else "" for m in (t, x)))
        return out

    def watching(self):
        return "WatchService" in self.sh(f"dumpsys activity services {APP}")

    def end(self):
        if self.mine:
            self.run("emu", "kill")


def vpn_apk():
    """The small VPN for the tests (tools/verify/vpn), made with the SDK's own tools."""
    src, out = os.path.join(ROOT, "tools", "verify", "vpn"), os.path.join(ROOT, "_verify", "apk", "vpn")
    apk = os.path.join(out, "vpn.apk")
    if os.path.exists(apk) and os.path.getmtime(apk) > max(os.path.getmtime(os.path.join(src, f)) for f in os.listdir(src)):
        return apk
    os.makedirs(out, exist_ok=True)
    bt, jar = os.path.join(build_app.HOME, "sdk", "build-tools", "36.0.0"), os.path.join(build_app.HOME, "sdk", "platforms", "android-36", "android.jar")
    java, key = os.path.join(build_app.HOME, "jdk", "bin"), os.path.join(out, "test.jks")
    if not os.path.exists(key):
        subprocess.run([os.path.join(java, "keytool.exe"), "-genkeypair", "-keystore", key, "-storepass", "testtest", "-alias", "t", "-keyalg", "RSA", "-validity", "9999", "-dname", "CN=Test"], check=True, capture_output=True, creationflags=HIDE)
    raw = os.path.join(out, "raw.apk")
    for c in ([os.path.join(java, "javac.exe"), "-source", "11", "-target", "11", "-cp", jar, "-d", out, os.path.join(src, "Vpn.java"), os.path.join(src, "Go.java")],
              [os.path.join(java, "java.exe"), "-cp", os.path.join(bt, "lib", "d8.jar"), "com.android.tools.r8.D8", "--lib", jar, "--min-api", "33", "--output", out, os.path.join(out, "test", "vpn", "Vpn.class"), os.path.join(out, "test", "vpn", "Go.class")],
              [os.path.join(bt, "aapt2.exe"), "link", "-I", jar, "--manifest", os.path.join(src, "AndroidManifest.xml"), "-o", raw]):
        r = subprocess.run(c, capture_output=True, text=True, creationflags=HIDE)
        if r.returncode:
            raise RuntimeError((r.stdout + r.stderr)[-600:])
    with zipfile.ZipFile(raw, "a") as z:
        z.write(os.path.join(out, "classes.dex"), "classes.dex")
    subprocess.run([os.path.join(bt, "zipalign.exe"), "-f", "4", raw, apk], check=True, creationflags=HIDE)
    subprocess.run([os.path.join(java, "java.exe"), "-jar", os.path.join(bt, "lib", "apksigner.jar"), "sign", "--ks", key, "--ks-pass", "pass:testtest", apk], check=True, creationflags=HIDE)
    return apk


class Pc:
    """The core with a made-up game on a folder of its own; the emulator sees it as 10.0.2.2."""
    def __init__(self, name="Droid", game=True, full=False, **settings):
        import test_phase130 as t
        self.t, self.name = t, name
        self.d, self.p = t.start(dict({"phone_on": True}, **settings), name, game=game, rows=t.game_rows())
        self.f = os.path.join(self.d, "Lmonitor")
        if full:                                # the map of a sample laptop and an earlier session, made as the core has them made
            import phone
            env = dict(os.environ, APPDATA=self.d, PYTHONIOENCODING="utf-8")
            subprocess.run([sys.executable, "-c", phone.CODE], env=env, check=True, creationflags=HIDE)
            for job in ("phone-map", "phone-last"):
                subprocess.run([sys.executable, "-m", "lmonitor.qt", "--job", job, "--no-admin"], env=env, cwd=ROOT, check=True, creationflags=HIDE)
        t0 = time.time()
        while time.time() - t0 < 15 and self.state().get("state") != "on":
            time.sleep(0.1)

    def state(self):
        try:
            with open(os.path.join(self.f, "phone_state.json"), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def say(self, name, d, event="Phone"):
        """A file the core reads, written whole."""
        p = os.path.join(self.f, name)
        with open(p + "~", "w", encoding="utf-8") as f:
            json.dump(d, f)
        os.replace(p + "~", p)
        if event:
            subprocess.run([sys.executable, os.path.join(ROOT, "tests", "phone", "poke.py"), "Lmonitor" + event + self.name], creationflags=HIDE)

    def setting(self, **k):
        with open(os.path.join(self.f, "settings.json"), encoding="utf-8") as f:
            s = json.load(f)
        self.say("settings.json", dict(s, **k), "Changed")

    def code(self):
        """The address in the QR code, as the phone page of the window makes it."""
        s, until = secrets.token_hex(32), int(time.time()) + 300 + secrets.randbelow(100)
        self.say("phone_ask.json", {"pair": s, "until": until})
        t = time.time()
        while abs((self.state().get("until") or 0) - until) > 0.6 and time.time() - t < 5:
            time.sleep(0.05)
        return f"http://10.0.2.2:{self.state()['port']}/#p={s}"

    def end(self):
        self.t.stop(self.d, self.p, self.name)


def qr(text, turn=0):
    """A picture of the code, like the one on the screen, enlarged as a camera sees it; turn: the hand moved by so many degrees."""
    from lmonitor.engine.qr import Qr
    from PIL import Image
    import io
    i = Image.open(io.BytesIO(Qr.png(text))).convert("RGB")
    i = i.resize((i.width * 8, i.height * 8), Image.NEAREST).rotate(turn, resample=Image.BICUBIC, expand=True, fillcolor="white")
    out = io.BytesIO()
    i.save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()
