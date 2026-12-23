"""Phase 98 (1.42.0): the plain-language round.
- the words with an "i" (terms.js), their Persian (fa.js) and docs/GLOSSARY.md say the same
- the verdict answers "was it smooth?" first; saved checks speak plainly, also in older sessions
- hints and menus stay inside the window; a cooling-test file that cannot be read is never written over"""
import io, json, os as _os, re, sys, tempfile
ROOT = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.stdout.reconfigure(encoding="utf-8")
ok = bad = 0
def chk(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    print(("ok   " if cond else "FAIL ") + name)
def read(*p):
    return io.open(_os.path.join(ROOT, *p), encoding="utf-8").read()
Q = ("lmonitor", "qt", "qml")
fa, tj, gl = read(*Q, "Lmonitor", "fa.js"), read(*Q, "Lmonitor", "terms.js"), read("docs", "GLOSSARY.md")
terms = {k: json.loads("[" + v + "]") for k, v in re.findall(r"^    (\w+): \[(.*)\],?$", tj, re.M)}
chk("terms found", len(terms) >= 15)
need = {"fps", "low1", "low01", "ft", "stutter", "cpu", "gpu", "ram", "vram", "rpm", "w", "mhz"}
chk("every technical word the texts keep has its line", need <= set(terms))
tr = dict((json.loads(a), json.loads(b)) for a, b in re.findall(r'("(?:[^"\\]|\\.)*")\s*:\s*("(?:[^"\\]|\\.)*")', fa[:fa.index("var patterns")]))
chk("each has its Persian line", all(v[1] in tr and re.search("[\u0600-\u06ff]", tr[v[1]]) for v in terms.values()))
chk("GLOSSARY.md has the same lines", all(v[1] in gl and tr.get(v[1], "?") in gl for v in terms.values()))
chk("every label points to a real term", set(re.findall(r': "(\w+)"[,}]', tj[tj.index("var labels"):])) <= set(terms))

import lmonitor.engine as E
S, V = E.SessionSmart, E.SessionView
hard = re.compile("VRR|headroom|GPU-bound|power limit|baseline|throttl", re.I)
base = {"main": "cap", "cap": {"fps": 60, "kind": "limit"}, "share": {"cap": 1.0}, "hitches_pm": 0.2, "drops": []}
v = S.verdict(base)
chk("smooth: said first", v[0].startswith("The game was smooth") and v[1].startswith("بازی کل مدت روان بود."))
v = S.verdict(dict(base, drops=[{"cause": "thermal_cpu"}] * 3 + [{"cause": "gpu"}]))
chk("drops: how often and mostly why", v[0].startswith("Mostly smooth, but the game slowed down 4 times, mostly because of the processor's heat.") and "بیشتر به‌خاطر گرمای پردازنده" in v[1])
allt = [x for d in (S.T, S.TIPS, S.LEAD, S.SRC, S.CONF, S.SHORT) for x in d.values()]
chk("no jargon in the sentences of a session", not any(hard.search(x[1]) for x in allt))
S.LAPTOP = True
t = S.cap_tips(dict(base, hz=144, head={"lo": 110, "hi": 120, "basis": "sessions", "n": 1, "best": 119}, gain={"g_temp": 6}))
S.LAPTOP = False
chk("the user's own example: can do / in return / two choices", [x[1].replace("\u00a0", " ") for x in t][:2] == [
    "لپ‌تاپت در این بازی می‌تواند حدود 115 FPS بدهد. در جلسه‌های دیگرت به آن رسیده‌ای.", "با این قفل FPS، کارت گرافیک 6 درجه خنک‌تر ماند."]
    and "115" in t[2][1] and "همین 60 خوب است" in t[2][1])
old = {"gpu_status": "possible", "g_temp": [80, 91], "ram": [50, 62], "findings": [
    {"title": "GPU temperature / clock", "sev": "warn", "text": "Possible thermal throttling: GPU clock fell under 1500 MHz"},
    {"title": "RAM", "sev": "ok", "text": "RAM was fine (peak 62% used)"}]}
f = V.findings(old)
chk("an older session's checks in today's words", f[0]["text"] == "It got hot and slowed itself down. Hottest: 91 °C." and f[1]["text"] == "There was enough RAM. Fullest: 62%." and not hard.search(f[0]["text"]))

sr = read("lmonitor", "engine", "sessions.py")
chk("compare: every row has its Persian name", all('"%s": "' % n in fa for n in re.findall(r'"(average [CG]PU [a-z ]+)"', sr)) and '"average CPU power use"' in sr)

# ---- the line under the verdict: what it means, never a raw number (those are in the "i")
S.LAPTOP = True
c = dict(base, hz=144)
L = {"key": "cap", "g": 52, "k": 48, "conf": "high"}
chk("half the graphics card used at an FPS lock: room for more", S.limiter_text(L, c) == ["The graphics card used only about half of its power, so your laptop has room for more FPS.",
    "کارت گرافیک فقط حدود نصف توانش را به کار گرفت، پس لپ‌تاپت جا برای FPS بیشتر دارد."])
chk("no room is said when a part was almost full", "much higher" in S.limiter_text(dict(L, g=93), c)[0] and S.limiter_text(dict(L, k=92), c)[0].startswith("The processor"))
chk("at the screen's own rate: easy, no promise", "easily" in S.limiter_text(L, dict(c, hz=60))[0] and "do not know" in S.limiter_text(dict(L, g=None), c)[0])
chk("the other sessions were no faster: said, not contradicted", "not much faster" in S.limiter_text(L, dict(c, head={"lo": 60, "hi": 65, "basis": "sessions"}))[0])
S.LAPTOP = False
lims = [dict(L, key=k, app="x.exe", cpu=20, c=95) for k in ("cap", "gpu", "cpu", "power", "thermal", "battery", "bg", "other")]
chk("no digit in any meaning, the numbers are in the facts", not any(re.search(r"\d", x) for l in lims for x in S.limiter_text(l, c)) and all("52%" in x for l in lims for x in S.limiter_facts(l, c)))
chk("one name for the FPS lock", "سقف FPS" not in fa + sr + gl and not re.search("FPS (limit|cap)[^a-z]", tj + gl + read(*Q, "pages", "SessionsPage.qml")))
pg = E.PartGrades
sc = lambda i, sev, ev=(): {"id": i, "area": "Settings", "sev": sev, "title": "x", "evidence": list(ev)}
ex = pg.split_scan([sc("services", "info"), sc("win_settings", "info"), sc("ev_other", "info"), sc("power", "info"), sc("win_settings", "notice", ["Noticed: Game Mode is off"]), sc("power", "notice")])[1]
chk("Good to know: only what needs a look", [(x["id"], x["sev"]) for x in ex] == [("win_settings", "notice"), ("power", "notice")] and "Game Mode is off" in ex[0]["plain"][0] and "less FPS" in ex[1]["plain"][0])

# ---- popups inside the window
hb, ri, sp, yp = read(*Q, "components", "HintBox.qml"), read(*Q, "components", "RefreshIcon.qml"), read(*Q, "pages", "SessionsPage.qml"), read(*Q, "yourpc", "YourPcPage.qml")
chk("one hint box, clamped to the window", "root.width - width - 12" in hb and "root.height - 12" in hb and "WordWrap" in hb and "HintArea" in ri and "tipT" not in ri + sp)
chk("the Home overlay menu fits, with a dashboard icon", 'icon: "dash"' in yp and '"dash":' in read(*Q, "Lmonitor", "icons.js").replace("dash:", '"dash":'))
chk("the intro can be closed and stays closed", 'backend.setSetting("ses_intro", false)' in sp and E.Settings.DEFAULTS["ses_intro"] is True
    and E.Settings._clean(dict(E.Settings.DEFAULTS, ses_intro=False))["ses_intro"] is False and E.Settings._clean(dict(E.Settings.DEFAULTS, ses_intro=5))["ses_intro"] is True)

# ---- the saved cooling tests are never lost to a failed read
d = tempfile.mkdtemp(); p = _os.path.join(d, "cooling_tests.json")
ct = E.CoolingTest.__new__(E.CoolingTest); ct.path = p
io.open(p, "w", encoding="utf-8").write('[{"name": "a", "when": 1}, {"name": "b", "when": 2}]')
chk("saved tests read", len(ct.load_all()) == 2)
ct.delete(1)
chk("deleting keeps a copy first", len(ct.load_all()) == 1 and len(json.load(io.open(_os.path.join(d, "cooling_tests.bak.json"), encoding="utf-8"))) == 2)
io.open(p, "w", encoding="utf-8").write("{broken")
ct.tag(2, "After service")
chk("a file that cannot be read is not written over", io.open(p, encoding="utf-8").read() == "{broken")

# ---- two sessions that were not played under the same conditions
R = E.SessionReport
def se(start, fps, **sm):
    return {"game": "g.exe", "start": start, "duration": 900, "avg_fps": fps, "low1": fps * .8, "g_temp": [70, 75],
            "smart": dict({"play_fps": fps, "main": "gpu", "fgen": False, "cap": None, "batt": False}, **sm)}
lock = lambda n: {"main": "cap", "cap": {"fps": n, "kind": "limit"}}
fair = R.compare(se(1, 60), se(5000, 80))
chk("same conditions: no warning, better is said", fair["unfair"] == [] and fair["rows"][0]["better"] is True)
for name, x, y, word in (("another lock", se(1, 60, **lock(60)), se(5000, 120, **lock(120)), "60 before, 120 after"),
                         ("a lock in one only", se(1, 60, **lock(60)), se(5000, 90), "Only the earlier one"),
                         ("frame generation in one only", se(1, 60), se(5000, 110, fgen=True), "only in the later one"),
                         ("battery and charger", se(1, 60, batt=True), se(5000, 80), "on the battery")):
    r = R.compare(x, y)
    chk("not fair: " + name, len(r["unfair"]) == 1 and word in r["unfair"][0][0] and re.search("[\u0600-\u06ff]", r["unfair"][0][1]) and r["ok"]
        and len(r["rows"]) == 3 and all(q["better"] is None for q in r["rows"]))
chk("the order picked does not matter", R.compare(se(5000, 90), se(1, 60, **lock(60)))["unfair"][0][0].startswith("Only the earlier"))
chk("the same lock is fair", R.compare(se(1, 60, **lock(60)), se(5000, 60, **lock(60)))["unfair"] == [])
chk("not known: nothing is claimed", R.compare(dict(se(1, 60), smart=None), se(5000, 80, fgen=True, batt=True, **lock(80)))["unfair"] == []
    and R.compare(se(1, 60, batt=None), se(5000, 80, batt=True))["unfair"] == [])
n = 60
smp = {"t": [i * 5 for i in range(n)], "fps": [60 + i % 3 for i in range(n)], "g_use": [80] * n, "c_use": [40] * n}
chk("on the battery: worked out from the samples", S.analyze(dict(smp, ac=[False] * n))["batt"] is True
    and S.analyze(dict(smp, ac=[True] * n))["batt"] is False and S.analyze(smp)["batt"] is None)

# ---- a preset names the steps that did not work
O = E.Optimizer.__new__(E.Optimizer)
O.preset_steps = lambda name: [("p", "power", ("x",)), ("s", "setting", ("game_mode",))]
def preset(p, g):
    O.set_power = lambda *a, **k: {"ok": p}; O.set_setting = lambda *a, **k: {"ok": g}
    return O.apply_preset("gaming")
r = preset(True, False)
chk("partly done: the failed step by name", not r["ok"] and r["after"] == "only partly done" and "did not accept: Game Mode. The rest is done" in r["message"])
r = preset(False, False)
chk("nothing worked: said so", r["after"] == "nothing was changed" and "Power mode · Game Mode. Everything is as it was" in r["message"])
chk("all worked", preset(True, True)["after"] == "applied")

# ---- the frame counter does not run: the Sessions page says so, not too early and not flickering
from types import SimpleNamespace as NS
import lmonitor.backend as BK
class W(BK.Backend):
    def __init__(self): self.fps = NS(alive=False); self.settings = {"sessions_on": True}
adm, pm = BK.WinApi.admin, BK.Paths.PRESENTMON
try:
    BK.WinApi.admin, BK.Paths.PRESENTMON = False, __file__
    w = W(); w._fps_watch(True, 100)
    chk("starting: nothing said yet", w.fps_notice(110) == "")
    chk("not as administrator", w.fps_notice(116) == "admin")
    BK.WinApi.admin = True
    chk("PresentMon does not run / is missing", w.fps_notice(116) == "presentmon" and (setattr(BK.Paths, "PRESENTMON", "?:none") or w.fps_notice(116) == "presentmon_file"))
    w.fps.alive = True; w._fps_watch(True, 117); w.fps.alive = False; w._fps_watch(True, 118)
    chk("one that ends at once does not count as running", w.fps_notice(119) != "")
    w.fps.alive = True; w._fps_watch(True, 120); w._fps_watch(True, 126)
    chk("it runs again: gone", w.fps_notice(200) == "")
    w.fps.alive = False; w._fps_watch(True, 200); w.settings["sessions_on"] = False
    chk("recording switched off: its own notice, not this one", w.fps_notice(300) == "")
finally:
    BK.WinApi.admin, BK.Paths.PRESENTMON = adm, pm

# ---- Back: the same place of the page, an opened part first, one key once; and the keyboard on the shared buttons
import os
Q = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lmonitor", "qt", "qml")
rd = lambda *p: open(os.path.join(Q, *p), encoding="utf-8").read()
mq = rd("Main.qml")
chk("Alt+Left is there once (twice: Qt runs neither)", mq.count('"Alt+Left"') == 2 and "StandardKey.Back]" not in mq)     # the comment + the key
chk("Back closes what is open first", mq.index("if (partOpen && !partDirect) return closeTop()") < mq.index("if (!hist.length) return closeTop()"))
chk("every scrolling page says what scrolls", all("property Item scroller:" in rd("pages", f) for f in os.listdir(os.path.join(Q, "pages")) if f.endswith(".qml")))
chk("the shared buttons work with Tab", all("activeFocusOnTab:" in rd("components", f + ".qml") and "Keys.on" in rd("components", f + ".qml")
    for f in ("Pill", "SideButton", "ToggleSwitch", "Check", "Segmented", "ListRow", "SliderRow")))

# ---- Sessions: only sessions played the same way are set against each other, a suggestion, a note, drops by reason
R = E.SessionReport
ses = lambda t, main="cap", cap=60, d=600, **k: dict({"start": t, "duration": d, "gpu_name": "g", "smart": dict({"main": main, "cap": {"fps": cap} if main == "cap" else None, "fgen": k.pop("fgen", False), "batt": k.pop("batt", False)})}, **k)
chk("alike: the same lock", R.alike(ses(1), ses(2)) and not R.alike(ses(1), ses(2, cap=120)) and not R.alike(ses(1), ses(2, main="gpu")))
chk("alike: not known, frame generation, battery, another card", not any(R.alike(ses(1, batt=False), x) for x in
    (dict(ses(2), smart=None), ses(2, fgen=True), ses(2, batt=True), ses(2, gpu_name="h"), ses(2, benchmark=True))) and not R.alike(ses(1), ses(2, batt=None)) and R.alike(ses(1), ses(2, batt=None), strict=False))
chk("suggested: the last one before it, else the first after it, never a short, live or unlike one",
    R.suggest(ses(5), [(1, ses(1)), (2, ses(3)), (3, ses(4, cap=120)), (4, ses(4, d=60)), (5, ses(4, live=True)), (6, ses(9))]) == 2
    and R.suggest(ses(5), [(6, ses(9)), (7, ses(7))]) == 7 and R.suggest(ses(5), [(3, ses(4, main="gpu"))]) is None and R.suggest(ses(5, d=60), [(1, ses(1))]) is None)
dr = lambda t, s, tip=None: {"text": [t, t], "conf": "medium", "secs": s, "at": s, "ref": 60, "low": 20, "tip": tip}
gr = R.drop_groups([dr("a", 2, ["T", "T"]), dr("b", 9), dr("a", 4, ["T", "T"])], [["T", "T"]])
chk("drops by reason, the longest first, no tip twice", [(g["text"][0], g["secs"], len(g["items"]), g["tip"]) for g in gr] == [("b", 9, 1, None), ("a", 6, 2, None)])
_sp = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lmonitor", "qt", "qml", "pages", "SessionsPage.qml"), encoding="utf-8").read()
chk("the sentence against earlier sessions has a line of its own, also at a lock with a known usual FPS", 'objectName: "trendLine"' in _sp and '!(page.sm.main === "cap" || !page.sm.usual) ? null' in _sp)
chk("green / yellow = faster / slower only: the reasons and parts have colours of their own, and an arrow says it without colour",
    "gpu: gpuTone, cpu: cpuTone, power: Tokens.hot" in _sp and "Tokens.gpu" not in _sp and "Tokens.cpu" not in _sp and "page.fpsMark(row.se.tone)" in _sp)
chk("no text under 8 points; the intro closes with the keyboard", not __import__("re").search(r"pointSize: 7", _sp) and _sp.count('backend.setSetting("ses_intro", false)') == 3)
import tempfile
st = E.SessionStore(os.path.join(tempfile.mkdtemp(), "s.db"))
one = {"game": "a.exe", "start": 1.0, "duration": 100.0}
sid = st.save(one, {})
st.annotate(sid, "  after   lowering shadows " + "x" * 200)
st.update(sid, one, {})
got = st.list()[0]["summary"].get("note")
st.annotate(sid, " ")
chk("a note: kept while the session is still being saved, short, empty removes it", got.startswith("after lowering shadows") and len(got) == 120 and "note" not in st.list()[0]["summary"])

# ---- what is still missing for a grade
P = E.PartGrades
g = lambda t, m=50: {"c_temp": [60, t] if t else None, "ram": [m, m] if m else None}
line = lambda c: c["lines"][0]
chk("how many more games", "Play 2 more games, or run" in line(P.chip("cpu", [g(80)], {}, [], {}))[0] and "Play 1 more game," in line(P.chip("cpu", [g(80)] * 2, {}, [], {}))[0]
    and line(P.ram([g(80)]))[0] == "Not enough data yet. Play 2 more games.")
chk("the temperature was not read: more games are not asked for", "as administrator" in line(P.chip("cpu", [g(None)] * 4, {}, [], {}))[0]
    and "last 4 games" in line(P.chip("gpu", [g(None)] * 4, {}, [], {}))[0])
print("\n%d passed, %d failed" % (ok, bad))
sys.exit(1 if bad else 0)
