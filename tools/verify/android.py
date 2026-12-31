"""The app for Android on an emulator without a window.   python tools/verify/android.py [flow alerts update looks off cost] [--shots DIR]
flow: scan (a picture in place of the camera), connect, every tab, the list of PCs, night, a number's last minute; alerts: they come while the app is closed, and the
connection ends by itself; update: the PC is newer (the app gets the new version from it and Android installs it) and older; off: access taken away, a public network;
looks: every screen, fa / en, dark / light, a small and a large phone; cost: what the app costs the PC, and the phone in the background."""
import os
import re
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from droid import APP, ROOT, Droid, Pc, json, qr, vpn_apk  # noqa: E402
import build_app  # noqa: E402

OUT = os.path.join(ROOT, "_verify", "android")
TABS = ("home", "map", "sess", "ovl", "chart")
bad = []


def say(name, ok, more=""):
    print(("ok  " if ok else "FAIL") + " " + name + ("" if ok else " | " + str(more).replace("\n", " ")[:600]), flush=True)
    if not ok:
        bad.append(name)


def apk(ver=None):
    """The app for the tests; another version of it for the lock. Built again when its source is newer."""
    f = os.path.join(ROOT, "_verify", "apk", f"proof-{ver or build_app.version()}.apk")
    newest = max(os.path.getmtime(os.path.join(d, n)) for top in ("android/app/src", "native/core/phone") for d, _s, fs in os.walk(os.path.join(ROOT, top)) for n in fs)
    if not os.path.exists(f) or os.path.getmtime(f) < newest:
        build_app.build("proof", ver, f)
    return f


def fresh(d):
    """The app as new, with the permissions a person gives."""
    d.sh(f"pm clear {APP}")
    for p in ("CAMERA", "POST_NOTIFICATIONS"):
        d.sh(f"pm grant {APP} android.permission.{p}")
    d.open()


def pair(d, pc, shots=None):
    d.js("Shell.scan()")
    time.sleep(1)
    if shots:
        d.shot(shots)
    text = pc.code()
    for turn in (0, 4, -7):                     # ZXing cannot read about 1 of 60 still pictures (5 of 300 measured); a camera gives it new ones all the time, from a hand that moves
        d.js("LmNative.proof(%s)" % json.dumps(qr(text, turn)))
        if d.until("Shell.screen!=='scan'", 3):
            break
    if d.until("Shell.screen==='named'", 15):
        return True
    print("      not paired:", d.js("Shell.screen + ' | ' + document.body.innerText.slice(0, 300)").replace("\n", " / "), "|", {k: d.js(k) for k in ("Shell.base", "location.href")}, flush=True)
    return False


def go_on(d):
    d.js("[...document.querySelectorAll('.btn.pri')].at(-1).click()")
    return d.until("!!now && !!view && !Shell.screen", 12)


def flow(d, out):
    d.install(apk())
    fresh(d)
    say("the first start: three screens, then the welcome", d.js("Shell.screen") == "intro")
    for _ in range(3):
        d.js("document.querySelector('.btn.pri').click()")
        time.sleep(0.3)
    say("welcome", d.js("Shell.screen") == "welcome")
    pc = Pc()
    try:
        d.js("Shell.scan()")
        d.js("LmNative.proof(%s)" % json.dumps(qr("https://example.com")))
        time.sleep(1.2)
        say("a code of somebody else is refused in words", d.js("Shell.tip.textContent === T('scanOther') && Shell.screen === 'scan'"))
        d.js("LmNative.proof(%s)" % json.dumps(qr(pc.code().split("/#")[0] + "/app")))
        time.sleep(0.8)
        say("the small code is explained", d.js("Shell.tip.textContent === T('scanSmall')"))
        d.js("Shell.back()")
        say("pairing by the QR code", pair(d, pc))
        d.js("document.querySelector('.field').value='Gaming room'; document.querySelectorAll('.emo button')[1].click()")
        say("home, with live readings", go_on(d) and d.until("now && known(now.fps.now)", 12))
        say("its own name is kept", d.js("Shell.called(Shell.pc)") == "Gaming room" and d.js("Shell.pc.emoji") == "🔥")
        for k in TABS:
            d.js(f"go('{k}')")
            time.sleep(0.7)
            say("tab " + k, d.js(f"tab === '{k}' && P.{k}.children.length > 1 && P.{k}.scrollWidth <= innerWidth"))
        d.js("go('home')")
        time.sleep(0.6)
        d.js("Peek.open('fps')")
        say("the last minute of a number", d.js("!!document.querySelector('.peek canvas')"))
        d.sh("input keyevent 4")
        say("the back key closes it", d.until("!Peek.e", 3))
        d.js("document.querySelector('.gear').click()")
        time.sleep(0.5)
        say("settings: alerts, the timer and the small things", d.js("document.querySelectorAll('.over .li[role=switch]').length") >= 10)
        d.js("setOpt('night', true)")
        time.sleep(0.5)
        say("night: pure black, low light", d.js("css('--bg0')") in ("#000", "#000000") and "0.04" in d.sh("dumpsys window windows | grep sbrt"))
        d.js("setOpt('night', false)")
        time.sleep(0.6)
        say("behind the settings nothing is drawn", d.js("""(async()=>{const d = CanvasRenderingContext2D.prototype.clearRect; let n = 0; CanvasRenderingContext2D.prototype.clearRect = function (...a) { ++n; return d.apply(this, a) }; await new Promise(r => setTimeout(r, 1000)); CanvasRenderingContext2D.prototype.clearRect = d; return n})()""") == 0)
        d.js("More.close(); openGlance(true)")
        time.sleep(0.8)
        say("the second screen stays on, with the clock", "KEEP_SCREEN_ON" in d.sh("dumpsys window windows | grep -A12 lmonitor/ | grep fl=") and not d.js("glance.e.querySelector('.hour').hidden"))
        d.js("closeGlance(); picture({game:'Test.exe',avg:60,low:50,vs:3,top:70,secs:600,chart:[[0,60],[300,55],[600,61]],usual:58,marks:[300]})")
        t = time.time()
        ok = d.until("!!document.querySelector('.toast') && document.querySelector('.toast').textContent.includes(T('savedT'))", 8)
        print("      %.1f s" % (time.time() - t), flush=True)
        say("a picture goes to the gallery", ok, d.js("app.innerText.slice(-200)") + d.sh("logcat -d -t 400 | grep -i -E 'MediaProvider|lmonitor|AndroidRuntime' | tail -12"))
        d.js("Shell.list()")
        say("the list: the PC, its game and FPS", d.until("/FPS/.test(document.querySelector('.pcb small').textContent)", 12), d.js("document.querySelector('.pcb').textContent"))
        d.js("document.querySelector('.pcb').click()")
        say("back into the PC", d.until("!!now && !!view", 10))
        time.sleep(2)
        d.js("window.asked = 0; window.seen_ = Shell.seen; Shell.seen = (...a) => { ++asked; return seen_.apply(Shell, a) }; 1")
        time.sleep(7)
        say("the list is closed: the PCs are not asked any more", d.js("asked") == 0, d.js("asked"))
        d.js("Shell.seen = seen_; 1")
        d.open(True)
        say("closed and opened: it connects by itself", d.until("!!now && !!view", 12))
        d.js("Shell.list(); 1")
        d.js("Shell.scan()")
        time.sleep(1)
        for turn in (0, 4, -7):
            d.js("LmNative.proof(%s)" % json.dumps(qr(pc.code(), turn)))
            if d.until("Shell.screen !== 'scan'", 4):
                break
        say("the same PC scanned again: its name and emoji stay, nothing is asked", d.until("!!now && !!view && !Shell.screen", 12) and d.js("Shell.called(Shell.pc) + Shell.pc.emoji + Shell.pcs.length") == "Gaming room🔥1", d.js("Shell.screen + JSON.stringify(Shell.pcs.map(p => [p.name, p.emoji, p.pc]))"))
        say("... and the PC has one phone, not two", len(pc.state()["phones"]) == 1, pc.state()["phones"])
    finally:
        pc.end()


def off(d, out):
    d.install(apk())
    fresh(d)
    pc = Pc()
    try:
        d.js("Shell.welcome()")
        say("paired", pair(d, pc) and go_on(d))
        pc.say("phone_net.txt", {"net": "public"})
        say("a public network: nothing answers, the page says so", d.until("app.classList.contains('offline')", 15))
        pc.say("phone_net.txt", {"net": "private"})
        say("home again: it goes on by itself", d.until("!app.classList.contains('offline') && !bad", 15))
        pc.say("phone_net.txt", {"net": "public"})      # as with a VPN on the PC that closes the home network, for longer
        say("it does not answer for long: the page says what may be in the way, the VPN too", d.until("app.textContent.includes(T('ask3'))", 90))
        d.shot(os.path.join(out, "lost.png"))
        say("... and the search for its new address ends, in words", d.until("document.querySelector('.full .note').textContent === T('lostN')", 40))
        pc.say("phone_net.txt", {"net": "private"})
        say("the way is open again: it goes on by itself", d.until("!!now && !!view && !bad", 20))
        pc.say("phone_ask.json", {"revoke": pc.state()["phones"][0]["id"]})
        say("access taken away: said, and gone from the list", d.until("Shell.screen === 'failed' && !Shell.pcs.length && app.textContent.includes(T('removed'))", 12))
    finally:
        pc.end()


def vpn(d, out):
    """A VPN on the phone. Android lets no app choose the Wi-Fi itself then; most VPNs still leave the home network alone, and the browser gets through there. So must the app."""
    d.install(apk())
    print("     ", d.run("install", "-r", vpn_apk()).strip()[-60:], flush=True)
    d.sh("appops set test.vpn ACTIVATE_VPN allow")
    pc = Pc()

    def turn(how):
        d.sh(f"am start -W -n test.vpn/.Go {how}")
        time.sleep(2)
        return "10.77.0.2" in d.sh("ip addr")
    try:
        fresh(d)
        say("the test's VPN is on, the home network left alone", turn("--ez lan true"))
        d.open()
        d.js("Shell.welcome()")
        say("VPN on: it pairs all the same", pair(d, pc))
        d.shot(os.path.join(out, "vpn-pairs.png"))
        say("VPN on: the numbers come", go_on(d) and d.until("!!now && !!view", 15))
        d.sh("input keyevent 3")
        say("VPN on: the light connection while the app is closed", (time.sleep(4), d.watching())[1])
        say("the VPN is off in between", not turn("--ez off true"))        # (both have the same address: without this the second one was taken for on while the first still was)
        say("a VPN that takes everything is on", turn(""))
        fresh(d)
        d.js("Shell.welcome()")
        say("... then nothing goes into the VPN, and the page says it is the VPN", not pair(d, pc) and "VPN" in d.js("document.querySelector('h1').innerText"))
        d.shot(os.path.join(out, "vpn-blocks.png"))
        turn("--ez off true")
        d.open()
        d.js("Shell.welcome()")
        say("VPN off again: it pairs", pair(d, pc))
    finally:
        turn("--ez off true")
        d.run("uninstall", "test.vpn")
        pc.end()


def hotspot(d, out):
    """The PC is on the phone's own hotspot: Android does not list that as a network. A pair of cables inside the emulator stands for it (ap0), the PC behind it is the real one at 10.0.2.2."""
    d.install(apk())
    d.run("root")
    time.sleep(3)
    d.run("wait-for-device")
    pc = Pc()
    code, spot = pc.code, "192.168.43.50"
    pc.code = lambda: code().replace("10.0.2.2", spot)
    say("without the hotspot: another Wi-Fi", (fresh(d), d.open(), d.js("Shell.welcome()"), not pair(d, pc) and d.js("Shell.why") == "away")[-1], d.js("Shell.why"))
    up = ["svc wifi disable", "ip link add ap0 type veth peer name ap1", "ip addr add 192.168.43.1/24 dev ap0", "ip link set ap0 up", "ip link set ap1 up", "ip neigh replace %s lladdr 02:00:00:00:00:50 dev ap0 nud permanent" % spot,
          "ip route add 192.168.43.0/24 dev ap0 table local_network", "iptables -t nat -I OUTPUT -d %s -p tcp -j DNAT --to-destination 127.0.0.1" % spot]
    try:
        print("     ", d.sh("; ".join(up)).strip()[:300], flush=True)
        time.sleep(4)
        d.js("Shell.welcome()")
        say("the PC on the phone's hotspot: it pairs", pair(d, pc), d.js("Shell.why"))
        d.shot(os.path.join(out, "hotspot-pairs.png"))
        say("the PC on the phone's hotspot: the numbers come", go_on(d) and d.until("!!now && !!view", 15))
        d.js("Shell.pcs[0].ip = '192.168.77.9'; Shell.keep(); Shell.lookedAt = 0; Shell.enter(Shell.pcs[0])")
        say("it knew the PC from another Wi-Fi: it is found on the hotspot", d.until("Shell.pcs[0].ip === '%s' && !!now && !!view" % spot, 45), d.js("Shell.pcs[0].ip"))
    finally:
        d.sh("iptables -t nat -D OUTPUT -d %s -p tcp -j DNAT --to-destination 127.0.0.1; ip link del ap0; svc wifi enable" % spot)
        d.wifi()
        pc.end()


def alerts(d, out):
    d.install(apk())
    fresh(d)
    pc = Pc()
    try:
        d.js("Shell.welcome()")
        on = pair(d, pc) and go_on(d)
        say("paired", on and d.until("Shell.armed !== ''", 15), on and d.js("[Shell.screen, Shell.armed, JSON.stringify(now && [now.game, now.rec, now.live]), document.body.innerText.slice(0, 200)]"))
        d.sh("cmd notification cancel_all; input keyevent 3")
        time.sleep(2.5)
        say("closed during a game: the light connection is there", d.watching())
        pc.say("phone_try.txt", {"cpu": 97}, None)
        t, got = time.time(), []
        while time.time() - t < 25 and not any("97" in a for a, _b in got):
            time.sleep(1)
            got = d.notes()
        say("very hot: a notification while the app is closed", any("97" in a for a, _b in got), got)
        pc.say("phone_try.txt", {"cpu": 60}, None)
        d.open()
        say("opened: the connection of the background ends", d.until("!!now", 12) and not d.watching())
        d.js("Shell.timerAt = Date.now() + 4000; LmNative.timer(Shell.timerAt)")
        d.sh("input keyevent 3")
        time.sleep(7)
        say("the game timer rings without the PC", any("timer" in b.lower() for _a, b in d.notes()), d.notes())
        d.open()
        d.until("!!now", 12)
        for k in ("heat", "drop", "unplug"):
            d.js(f"alerts.{k} = false")
        d.js("NEWS.batt = true; NEWS.down = NEWS.cool = NEWS.brk = false; Opt.record = false; Shell.alerts()")
        d.sh("input keyevent 3")
        time.sleep(3)
        say("nothing wanted is going on: no connection at all", not d.watching())
        pc.say("phone_try.txt", {"pct": 79, "plugged": True}, None)
        d.open()
        say("a laptop that charges", d.until("!!now && (now.live & 8) > 0 && Shell.armed !== ''", 15))
        d.sh("input keyevent 3")
        time.sleep(3)
        pc.say("phone_try.txt", {"pct": 80, "plugged": True}, None)
        t = time.time()
        while time.time() - t < 15 and not any("80%" in a for a, _b in d.notes()):
            time.sleep(1)
        say("80 %: told", any("80%" in a for a, _b in d.notes()), d.notes())
        time.sleep(6)
        say("then nothing is left to wait for: it ends by itself", not d.watching())
    finally:
        pc.end()


def tap(d, words, secs=15):
    """Touches a button of Android's own windows by its text."""
    t = time.time()
    while time.time() - t < secs:
        d.sh("uiautomator dump /sdcard/u.xml")
        x = d.sh("cat /sdcard/u.xml")
        for w in words:
            m = re.search(r'text="%s"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"' % w, x, re.I)
            if m:
                a, b, c, e = map(int, m.groups())
                d.sh(f"input tap {(a + c) // 2} {(b + e) // 2}")
                return True
        time.sleep(0.5)
    return False


def update(d, out):
    here, old, new = apk(), apk("1.44.9"), apk("9.9.9")
    d.run("uninstall", APP)
    d.install(old)
    fresh(d)
    d.sh(f"appops set {APP} REQUEST_INSTALL_PACKAGES deny")
    pc = Pc()
    try:
        d.js("Shell.welcome(); Shell.scan()")
        time.sleep(1)
        d.js("LmNative.proof(%s)" % json.dumps(qr(pc.code())))
        say("the PC is newer: the update is required, nothing else opens", d.until("Shell.screen === 'update'", 15))
        d.shot(os.path.join(out, "update-1.png"))
        d.js("document.querySelector('.btn.pri').click()")
        say("the PC has no file: said in words, with a way on", d.until("Shell.up.say.textContent.includes(T('upFile'))", 10))
        shutil.copyfile(old, os.path.join(pc.f, "Lmonitor.apk"))
        d.js("Shell.up.go.click()")
        say("a file of another version: not installed", d.until("Shell.up.say.textContent.includes(T('upFile'))", 15), d.js("Shell.up.say.textContent"))
        shutil.copyfile(here, os.path.join(pc.f, "Lmonitor.apk"))
        d.js("Shell.up.go.click()")
        say("Android's switch for new apps is explained", d.until("Shell.up.say.textContent.includes(T('upAllow'))", 15), d.js("Shell.up.say.textContent"))
        d.shot(os.path.join(out, "update-2.png"))
        d.sh(f"appops set {APP} REQUEST_INSTALL_PACKAGES allow")
        time.sleep(0.5)
        if not d.sh(f"pidof {APP}").strip():
            d.open()
            d.until("Shell.screen === 'update'", 12)
            d.js("Shell.up.go.click()")
        else:
            d.js("LmNative.install()")
        time.sleep(2)
        d.shot(os.path.join(out, "update-3.png"))
        say("Android asks its one question", tap(d, ["Update", "Install"]))
        t = time.time()
        while time.time() - t < 40 and "versionName=" + build_app.version() not in d.sh(f"dumpsys package {APP} | grep versionName"):
            time.sleep(1)
        say("the new version is installed", "versionName=" + build_app.version() in d.sh(f"dumpsys package {APP} | grep versionName"))
        time.sleep(1.5)
        d.open(True)
        say("the PCs are still there, and it connects", d.until("Shell.pcs.length === 1 && !!now && !!view", 15), d.js("app.innerText")[:200])
        d.install(new)
        d.open(True)
        say("the PC is older: which PC to update", d.until("Shell.screen === 'older' && app.textContent.includes(Shell.called(Shell.pc))", 15))
        d.shot(os.path.join(out, "older.png"))
    finally:
        pc.end()
        d.run("uninstall", APP)


def looks(d, out):
    """Pictures of every screen; and in each: nothing wider than the phone, no button too small, no text cut."""
    d.install(apk())
    check = """(()=>{const o=[],w=innerWidth;for(const e of document.querySelectorAll('#app *')){const r=e.getBoundingClientRect();if(!r.width||!r.height||e.closest('[hidden],.cam,.amb,canvas,svg,.conf'))continue;const p=e.closest('.page');if(p&&p.hidden)continue;
      if((r.right>w+1||r.left<-1)&&getComputedStyle(e).position!=='absolute')o.push('wide '+e.tagName+'.'+e.className+' '+e.textContent.slice(0,30));if(e.tagName==='BUTTON'&&(r.height<35||r.width<35))o.push('small '+e.className+' '+Math.round(r.width)+'x'+Math.round(r.height));
      if(e.children.length===0&&e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).overflow==='hidden'&&!e.classList.contains('cut'))o.push('cut '+e.textContent.slice(0,30))}return [...new Set(o)].slice(0,6).join(' | ')})()"""
    for size, dens, kind in (("720x1280", 320, "small"), ("1080x2340", 420, "large")):
        d.sh(f"wm size {size}; wm density {dens}")
        for fa, dark in ((True, True), (False, False)) if kind == "small" else ((True, True), (True, False), (False, True), (False, False)):
            pc = Pc(full=True, language="fa" if fa else "en", ui_mode="dark" if dark else "light")
            tag = f"{kind}-{'fa' if fa else 'en'}-{'dark' if dark else 'light'}"
            try:
                fresh(d)
                d.js("store.set('fa', %s); store.set('light', %s); location.reload()" % (("true" if fa else "false"), ("false" if dark else "true")))
                time.sleep(1)
                d.join()
                wrong = {}

                def look(name, wait=0.7):
                    time.sleep(wait)
                    d.shot(os.path.join(out, f"{tag}-{name}.png"))
                    w = d.js(check)
                    if w:
                        wrong[name] = w
                look("intro")
                d.js("Shell.welcome()")
                look("welcome")
                d.js("Shell.scan()")
                d.until("!Shell.torch.style.visibility", 12)          # the first start of the camera takes the emulator some seconds
                look("scan")
                d.js("LmNative.proof(%s)" % json.dumps(qr(pc.code())))
                d.until("Shell.screen==='named'", 15)
                look("named", 1.2)
                go_on(d)
                say("the map is there " + tag, d.until("!!mapData", 12))
                d.until("now && known(now.fps.now)", 12)
                time.sleep(2)
                for k in TABS:
                    d.js(f"go('{k}')")
                    look(k, 1)
                d.js("More.open()")
                look("settings")
                d.js("document.querySelector('.obody').scrollTop = 9999")
                look("settings2", 0.4)
                d.js("More.close(); Peek.open('ct')")
                look("peek")
                if kind == "large" and fa == dark:                      # the phone lies on its side
                    d.js("Peek.close(); go('home')")
                    d.sh("settings put system accelerometer_rotation 0; settings put system user_rotation 1")
                    say("turned on its side: the big numbers come by themselves " + tag, d.until("innerWidth > innerHeight && !!glance", 12))
                    look("side-glance", 1.5)
                    d.js("closeGlance()")
                    for k in TABS:
                        d.js(f"go('{k}')")
                        look("side-" + k, 1)
                    d.js("More.open()")
                    look("side-settings")
                    d.js("More.close(); Shell.list()")
                    look("side-list")
                    for s in ("welcome()", "intro(0)", "named(Shell.pcs[0], true)", "scan()"):
                        d.js("Shell." + s)
                        look("side-" + s.split("(")[0], 1.5)
                    d.js("Shell.back()")
                    d.sh("settings put system user_rotation 0")
                    d.until("innerWidth < innerHeight", 12)
                    d.js("Shell.enter(Shell.pcs[0])")
                    d.until("!!now && !!view", 12)
                    d.js("Peek.open('ct')")
                d.js("Peek.close(); openGlance(true)")
                look("glance")
                d.js("closeGlance(); Shell.list()")
                d.until("/FPS/.test(document.querySelector('.pcb small').textContent)", 8)
                look("list")
                d.js("Shell.at = Shell.pcs[0].k; Shell.update('1.46.0')")
                look("update")
                d.js("Shell.older('1.44.0')")
                look("older")
                say("looks " + tag, not wrong and d.js("fa") == fa and d.js("!!root.dataset.light") != dark, wrong or d.js("JSON.stringify([fa, light])"))
            finally:
                pc.end()
    d.sh("wm size reset; wm density reset")


def cpu(p):
    """Processor time of the core so far, in seconds."""
    import ctypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = ctypes.c_void_p(k.OpenProcess(0x1000, False, p.p.pid))
    t = [ctypes.c_ulonglong() for _ in range(4)]
    k.GetProcessTimes(h, *(ctypes.byref(x) for x in t))
    k.CloseHandle(h)
    return (t[2].value + t[3].value) / 1e7


def cost(d, out, secs=20):
    """Two cores side by side, so that a busy PC touches both alike: one with the app, one without a phone."""
    d.install(apk())
    fresh(d)
    pc, alone = Pc(), Pc("DroidAlone")
    try:
        d.js("Shell.welcome()")
        say("paired", pair(d, pc) and go_on(d) and d.until("Shell.armed !== ''", 15))

        def more():
            time.sleep(3)
            a, b, t = cpu(pc), cpu(alone), time.time()
            time.sleep(secs)
            t = time.time() - t
            a, b = 100 * (cpu(pc) - a) / t, 100 * (cpu(alone) - b) / t
            return a - b, f"{a:.2f} % of one processor core, {b:.2f} % without a phone"
        m, words = more()
        print("      open: " + words, flush=True)
        say("the PC's cost with the app open: at most 0.6 % of one core more", m <= 0.6, words)
        d.sh("input keyevent 3")
        m, words = more()
        print("      in the background: " + words, flush=True)
        say("... with the app in the background: at most 0.3 % more", d.watching() and m <= 0.3, words)
    finally:
        pc.end()
        alone.end()


def battery(d, out, secs=300):
    """What the light connection takes from the phone (asked for by name; no part of the suite): processor time, letters, time awake."""
    d.install(apk())
    fresh(d)
    pc = Pc()
    try:
        d.js("Shell.welcome()")
        say("paired", pair(d, pc) and go_on(d) and d.until("Shell.armed !== ''", 15))

        def now():
            st = d.sh("cat /proc/$(pidof %s)/stat" % APP).rsplit(") ", 1)[1].split()
            w = d.sh("cat /proc/net/dev | grep wlan0").split()                      # (the whole phone: nothing else uses this Wi-Fi)
            net = int(w[1]) + int(w[9])
            return (int(st[11]) + int(st[12])) / 100, net
        for name, secs_ in (("open on the home page", 60), ("closed during a game", secs)):
            if name.startswith("closed"):
                d.sh("dumpsys battery unplug; dumpsys batterystats --reset")
                d.sh("input keyevent 3; input keyevent 223")
                time.sleep(5)
            (a, n), t = now(), time.time()
            time.sleep(secs_)
            (b, m), t = now(), time.time() - t
            print(f"      {name}: processor {b - a:.2f} s in {t:.0f} s ({100 * (b - a) / t:.2f} % of one core), {(m - n) / 1024:.1f} KB", flush=True)
        w = [ln.strip() for ln in d.sh(f"dumpsys batterystats --charged {APP}").splitlines() if re.search(r"Wake lock .*realtime|Wake lock lmonitor", ln)]
        print("      " + "\n      ".join(w[:12]), flush=True)
        say("the connection is still there", d.watching())
    finally:
        d.sh("dumpsys battery reset; input keyevent 224; wm dismiss-keyguard")
        pc.end()


PARTS = {"flow": flow, "off": off, "vpn": vpn, "hotspot": hotspot, "alerts": alerts, "update": update, "looks": looks, "cost": cost, "battery": battery}


def main():
    a = [x for x in sys.argv[1:] if x in PARTS] or [k for k in PARTS if k != "battery"]
    out = sys.argv[sys.argv.index("--shots") + 1] if "--shots" in sys.argv else OUT
    os.makedirs(out, exist_ok=True)
    d = Droid()
    try:
        d.sh("settings put global window_animation_scale 0; settings put secure immersive_mode_confirmations confirmed; settings put global stay_on_while_plugged_in 3; input keyevent 224; wm dismiss-keyguard")
        for k in a:
            t = time.time()
            try:
                PARTS[k](d, out)
            except Exception as e:                                              # noqa: BLE001 - one part must not hide the others
                say(k, False, repr(e)[:500])
                d.shot(os.path.join(out, f"error-{k}.png"))
            print(f"      {k}: {time.time() - t:.0f} s", flush=True)
    finally:
        d.end()
    print(f"{len(bad)} wrong" if bad else "all ok")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
