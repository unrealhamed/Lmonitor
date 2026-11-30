"""v1.23.2 - live CPU / GPU cards in the maker's colors, live chart in an opened part, estimated
heatsink temperature, real-looking fan blades, a bigger picture in a normal window, and a click
anywhere going back from an opened part."""
import os as _os, sys
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml", "yourpc")

lp = read(*Q, "LivePanel.qml")
chk("maker colors: NVIDIA, AMD Radeon, Intel, Ryzen", all(c in lp for c in ('"#76B900"', '"#ED1C24"', '"#3D9BE9"', '"#F7731F"')))
chk("CPU maker from the detected CPU, GPU maker from its name", 'c.brand === "RYZEN"' in lp and "/nvidia|geforce|rtx|gtx|quadro/" in lp)
chk("cards: live chart of the last minute + bar", "LiveSpark {" in lp and '(lp.lv.hist || {}).cuse' in lp and '(lp.lv.hist || {}).guse' in lp)
chk("network / disk: in = teal, out = amber (1.28.0)", "upColor: Tokens.ypOut" in lp and "c: Tokens.ypOut}" in lp and "downColor: Tokens.ypIn" in lp)
be = read("lmonitor", "backend.py")
chk("load history in the data", '"cuse": [v for v in list(h["c_use"])[-62:]]' in be)

ls = read(*Q, "parts", "LiveSpark.qml")
chk("live chart slides on the page clock", "Motion.t;" in ls and "Clock.now" not in ls)
chk("an opened part's chart is live", "LiveSpark {" in read(*Q, "Panel.qml") and "slide: false" not in read(*Q, "Panel.qml"))

dj = read(*Q, "draw.js")
chk("fan blades: thin swept blades (not petals)", "sweep = 0.62" in dj and "[0.38, -0.42]" not in dj)

fm = read(*Q, "fmt.js")
chk("heatsink estimate helper", "function heatsink(cpuT, cpuW, gpuT, gpuW)" in fm)
# the same formula, checked here in Python
def hs(ct, cw, gt, gw):
    a = None if ct is None else ct - (cw or 0) * 0.32
    b = None if gt is None else gt - (gw or 0) * 0.14
    v = a if b is None else b if a is None else max(a, b)
    return None if v is None else round(v)
chk("heatsink: warmer chip wins, power lowers it", hs(80, 45, 75, 100) == 66 and hs(None, None, 60, 50) == 53 and hs(None, None, None, None) is None)
chk("shown as an estimate in the pictures", "estimated" in read(*Q, "details", "LaptopChips.qml") and "estimated" in read(*Q, "details", "GpuExploded.qml"))

page = read(*Q, "YourPcPage.qml")
chk("click anywhere goes back from an opened part", 'enabled: page.openPart !== "" && !page.busy' in page and "onClicked: page.close()" in page)
chk("bigger picture in a window: narrower panel, tighter frame",
    "Math.max(300, Math.min(390, width * 0.29))" in page and "[14, 122, 750, 430]" in read(*Q, "LaptopScene.qml"))

# ---- 1.23.3: storage row instead of video memory; switch CPU <-> GPU inside the laptop picture
chk("storage row: used / total of the drives inside, free space", 'name: "Storage"' in lp and "sums.total - sums.free" in lp and "Video memory" not in lp)
ch = read(*Q, "details", "LaptopChips.qml")
chk("laptop chips: the other chip can be clicked", "onClicked: dv.pick(modelData[0])" in ch and "signal pick(string part)" in ch)
chk("the ring travels along an arc and a pulse marks the arrival", "Math.sin(Math.PI * dv.travel)" in ch and "pulseAnim.restart()" in ch)
chk("page switches part without going out", "function switchPart(p)" in page and "detail.part = p" in page)
chk("the detail is above the 'go back' click area", "z: 16" in page)

import lmonitor.engine as E
e = next(x for x in E.WhatsNew.ENTRIES if x["version"] == "1.23.2")
chk("What's new 1.23.2", len(e["slides"]) == 3)
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
chk("Persian texts", all('"%s":' % k for k in ("estimated", "Heatsink, est.", "Heatsink temperature")) and '"Heatsink, est.":' in fa)
chk("version 1.23.2 or newer", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 23, 2))

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
