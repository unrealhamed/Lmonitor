"""1.44.0, light round: the Sessions page. Summaries are read again only when they changed, the usual FPS is worked out once
for a game, only the rows in sight are built."""
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import lmonitor.engine as E  # noqa: E402
from lmonitor.backend import Backend as B  # noqa: E402

bad = 0


def chk(name, ok):
    global bad
    print(("ok   " if ok else "FAIL ") + name)
    bad += not ok


st = E.SessionStore(os.path.join(tempfile.mkdtemp(), "s.db"))
now = time.time()


def smart(fps, main="gpu", fgen=False):
    return {"v": E.SessionSmart.VERSION, "main": main, "fgen": fgen, "play_fps": fps, "play_avg": fps}


def add(n, fps, gpu="G1", **k):
    return st.save({"game": "a.exe", "start": now - 9000 + n * 100, "duration": 90, "avg_fps": fps, "gpu_name": gpu, "smart": smart(fps, **k)}, {"t": [0, 2], "fps": [fps, fps]})


ids = [add(0, 100), add(1, 110), add(2, 60), add(3, 200, gpu="G2"), add(4, 60, main="cap"), add(5, 170, fgen=True)]
real, reads = json.loads, []
E.sessions.json.loads = lambda t, *a, **k: (reads.append(1), real(t, *a, **k))[1]
try:
    st.every(); first = len(reads); st.every(); again = len(reads) - first
    st.annotate(ids[0], "less shadows"); reads.clear(); rows = st.every(); one = len(reads)
finally:
    E.sessions.json.loads = real
chk("every summary read once, then only the one that changed", (first, again, one) == (6, 0, 1))
chk("the change is seen", next(x for x in rows if x["id"] == ids[0])["summary"]["note"] == "less shadows")
rows[0]["summary"]["avg_fps"] = 1
chk("a caller's change stays with the caller", st.every()[0]["summary"]["avg_fps"] == 170)
st.delete([ids[5]])
chk("a deleted session is gone, also from what is kept", len(st.every()) == 5 and ids[5] not in st._read)

b = B.__new__(B); b.session_store, b._smart = st, {}
pairs = [(x["id"], x["summary"]) for x in st.every()]
free = b._uncapped(pairs); of = lambda i: b._uncapped_usual(free, i, dict(pairs)[i])
chk("the usual: the other sessions without a cap, on the same card", of(ids[0]) == {"fps": 110, "n": 2} and of(ids[1]) == {"fps": 100, "n": 2})
chk("another card alone has no usual", of(ids[3]) is None)

se = open(os.path.join(ROOT, "lmonitor", "qt", "qml", "pages", "SessionsPage.qml"), encoding="utf-8").read()
chk("only the rows in sight are built", "active: row.near; sourceComponent" in se and "page.tops[index]" in se)
chk("another session of the same game leaves the list alone", "readonly property int curAt" in se and "groups[curAt]" in se)
chk("the played time fits a small window", "index === 2 ? 24 : 32; fontSizeMode: Text.HorizontalFit" in se)
chk("a tick while comparing works out the comparison only", "onOthersChanged: compare()" in se and "function compare()" in se)
chk("while comparing, the list keeps its room", "page.comparing ? listCol.room" in se)
chk("an empty value of the engine is a dash, never NaN, and never a warning", not any(x in se for x in ("value === null", "better === null", "better !== null")) and "!page.known(modelData.value) ?" in se)
ov = open(os.path.join(ROOT, "lmonitor", "qt", "qml", "pages", "OverlayPage.qml"), encoding="utf-8").read()
i = ov.index("// every game keeps its own overlay")
chk("each look shows the games with settings of their own", "when: true" in ov[i:i + 130] and {"card_size", "ov_design"} <= set(E.Settings.PROFILE_KEYS))
print("ALL OK" if not bad else "%d FAILED" % bad)
sys.exit(1 if bad else 0)
