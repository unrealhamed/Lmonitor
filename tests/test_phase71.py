"""v1.31.0 - the "Card" overlay design and a real-time / bug audit.

- Overlay > Design: "bar" (the classic bar, unchanged, the default) or "card" (OverlayCard.qml: a tile
  per group, rings for load / temperature, the FPS number with its frame-time line). Same data as the bar.
- CPU temperature / power / clock in the bar were read every 2 s in a game: now every 1 s while shown.
- Network speeds: the steady clock (a clock set back froze them), no old speeds after a failed reading,
  none while the reader is stale.
- Main.qml: "Later" on the update bar wrote win.laterVersion, which does not exist (the property is
  on stage): error.log 'Cannot assign to non-existent property "laterVersion"' and the bar stayed.
- SessionsPage.qml: opening a game rebuilt the list and deleted the clicked row mid-click:
  error.log "page is not defined" / "Cannot read property 'pick' of undefined"."""
import os as _os, sys, types, hashlib, json
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from srcread import engine_source
sys.path.insert(0, _os.path.join(ROOT, "tests", "stubs"))
ok = bad = 0
def chk(name, cond):
    global ok, bad
    if cond: ok += 1; print("PASS", name)
    else: bad += 1; print("FAIL", name)
def read(*p): return open(_os.path.join(ROOT, *p), encoding="utf-8").read()
def sha(*p): return hashlib.sha256(open(_os.path.join(ROOT, *p), "rb").read().replace(b"\r\n", b"\n")).hexdigest()
import lmonitor.engine as E

# ---- 1. the design setting
S = E.Settings
chk("design: bar by default", S.DEFAULTS["ov_design"] == "bar" and S.DESIGNS == ("bar", "card"))
cfg = dict(S.DEFAULTS, ov_design="neon", show=dict(S.DEFAULTS["show"]))
chk("an unknown design becomes the bar", S._clean(cfg)["ov_design"] == "bar")
cfg = dict(S.DEFAULTS, ov_design="card", show=dict(S.DEFAULTS["show"]))
chk("card is kept", S._clean(cfg)["ov_design"] == "card")
chk("every game can keep its own design", "ov_design" in S.PROFILE_KEYS)
src = engine_source()
chk("the design is loaded from settings.json", 'for k in ("pos", "x", "y", "layout", "ov_design"' in src)

# ---- 2. the classic bar is unchanged
chk("OverlayBar.qml unchanged (1.40.0: its frame graph is new, its groups keep their width for 10 s; 1.41.0: a late check skips a bar that is gone; 1.41.1: `still` for the fixed previews; 1.42.0: the graph under the lines too)",
    sha("lmonitor", "qt", "qml", "components", "OverlayBar.qml") == "6a752feea1ad0bc48484396847058e23bfe80ee9ced59b0fd517aededfbb8d74")
ow = read("lmonitor", "qt", "qml", "OverlayWindow.qml")
chk("overlay window: one design at a time (Loader: bar or card)",
    'sourceComponent: w.card ? cardDesign : barDesign' in ow and 'backend.settings.ov_design === "card"' in ow)
op = read("lmonitor", "qt", "qml", "pages", "OverlayPage.qml")
chk("settings: the design comes from the preset (1.41.0), and the preview of the chosen design",
    "backend.setOverlayPreset(" in op and 'backend.setSetting("ov_design"' not in op and "OverlayCard {" in op and "OverlayBar {" in op and "ScenePreview {" in op)

# ---- 3. CPU sensors in a game while the bar shows them
class Reader:
    def __init__(self): self.pokes = []
    def poke(self, fast=None): self.pokes.append(fast)
gr, nr, cr = Reader(), Reader(), Reader()
gpu = types.SimpleNamespace(available=True, _lhm=False, _reader=lambda: gr,
                            read=lambda show, nvml_only=False: (50, 60, 100, 2000, (2.0, 8.0)), hot=lambda: 70)
net = types.SimpleNamespace(_bg=nr, read=lambda: None, total=lambda: (1000.0, 500.0))
class St(dict):
    show = {k: True for k in E.Metrics.KEYS}
st = St(net_unit="bytes")
cpu = types.SimpleNamespace(available=True, _bg=cr, usage=lambda: 10.0, read=lambda a, b, c: (50, 20, 3000, False))
mem = types.SimpleNamespace(ram=lambda: types.SimpleNamespace(percent=40, used=4 * 1024 ** 3, total=16 * 1024 ** 3),
                            swap=lambda: types.SimpleNamespace(total=0, percent=0, used=0))
om = E.OverlayModel(st, cpu, gpu, mem, None)
om.network = net
om.system(fast=False)
chk("not in a game: CPU sensors at their own pace", cr.pokes == [])
om.system(fast=True)
chk("in a game with CPU temp shown: CPU sensors every 1 s", cr.pokes == [1.0] and E.OverlayModel.CPU_FAST == 1.0)
cr.pokes.clear()
for k in ("c_temp", "c_pow", "c_clk"):
    st.show[k] = False
om.system(fast=True)
chk("only usage shown: the sensor library is not asked more often", cr.pokes == [])
st.show.update(c_temp=True)
cpu.available = False
om.system(fast=True)
chk("no CPU sensors at all: nothing started", cr.pokes == [])

# ---- 4. network speeds
nw = E.NetworkReader()
seq = []
T = types.SimpleNamespace(recv=0, sent=0, up=True, speed=1000, hardware=True, kind="ethernet")
def table():
    if seq and seq[0] == "fail":
        seq.pop(0); raise OSError("busy")
    T.recv += 1000000; T.sent += 500000
    return {"eth": T}
real_table, real_time = E.interface_table, E.time
E._patch("interface_table", table)
clock = {"mono": 100.0, "wall": 5000.0}
fake = types.SimpleNamespace(**{k: getattr(real_time, k) for k in dir(real_time) if not k.startswith("_")})
fake.monotonic = lambda: clock["mono"]
fake.time = lambda: clock["wall"]
E._patch("time", fake)
try:
    nw._read()
    clock["mono"] += 1.0; clock["wall"] += 1.0; nw._read()
    d1 = nw.total()[0]
    chk("speed measured (%s B/s)" % d1, d1 is not None and abs(d1 - 1000000) < 1)
    clock["mono"] += 1.0; clock["wall"] -= 3600.0          # Windows sets the clock back an hour
    nw._read()
    d2 = nw.total()[0]
    chk("clock set back: speeds keep coming (%s)" % d2, d2 is not None and abs(d2 - 1000000) < 1)
    seq.append("fail")
    clock["mono"] += 1.0; nw._read()
    chk("a failed reading: no old speeds shown as live", nw.total() == (None, None))
    clock["mono"] += 1.0; nw._read()
    clock["mono"] += 1.0; nw._read()
    chk("and speeds come back after it", nw.total()[0] is not None)
finally:
    E._patch("interface_table", real_table); E._patch("time", real_time)
nw2 = E.NetworkReader()
nw2.speeds = {"eth": (5.0, 5.0)}; nw2.info = {"eth": (True, 1000)}
nw2._bg.stale = lambda now=None: True
chk("a stuck reader: speeds shown as -- (not its last ones)", nw2.total() == (None, None))

# ---- 5. the two QML errors from error.log
mq = read("lmonitor", "qt", "qml", "Main.qml")
chk('"Later": writes the property where it is (stage), not win', "win.laterVersion" not in mq
    and "stage.laterVersion = backend.update.version" in mq)
sp = read("lmonitor", "qt", "qml", "pages", "SessionsPage.qml")
chk("Sessions: a click picks the session (opening a game does not rebuild the rows)",
    "page.pick(row.se.id)" in sp)

# ---- 6. the card itself is drawn and checked in test_phase72 (1.31.2: redrawn after the user's picture)

# ---- 7. version and What's new
fa = read("lmonitor", "qt", "qml", "Lmonitor", "fa.js")
wn = [e for e in E.WhatsNew.ENTRIES if e["version"] == "1.31.0"][0]
chk("version 1.31.0 with What's new in Persian too", tuple(map(int, E.AppInfo.VERSION.split("."))) >= (1, 31, 0)
    and all(json.dumps(x["title"])[1:-1] in fa and json.dumps(x["text"], ensure_ascii=False)[1:-1] in fa for x in wn["slides"]))
art = read("lmonitor", "qt", "qml", "components", "WhatsNewArt.qml")
chk("its own animation (card)", wn["slides"][0]["art"] == "card" and 'visible: art.kind === "card"' in art)
for k in ("Bar", "Card", "Design"):
    if '"%s":' % k not in fa:
        chk("Persian for %s" % k, False)

print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
