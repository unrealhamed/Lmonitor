"""1.44.0, light round, the Overlay page: only the picked look's cards are built, one background picture for the four previews,
no copy of the settings that asks Qt for the whole map again for every key."""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = os.path.join(ROOT, "lmonitor", "qt", "qml")
rd = lambda *p: open(os.path.join(Q, *p), encoding="utf-8").read()
bad = 0


def chk(name, ok):
    global bad
    print(("ok   " if ok else "FAIL ") + name)
    bad += not ok


op, sp = rd("pages", "OverlayPage.qml"), rd("components", "ScenePreview.qml")
parts = re.findall(r"^ {20}Part \{(.*?)(?=^ {20}\S|^ {16}\})", op, re.S | re.M)
chk("%d cards are built only for their look" % len(parts), len(parts) >= 10 and all("when: " in p for p in parts))
chk("a card that is not of this look is never seen; it is built beside the page's other work and stays (1.44.0: a pick held the window still)",
    "active: (when || built || page.warm > turn) && page.stage > " in op and "asynchronous" not in op and "visible: when;" in op)
chk("the anti-cheat card stands in one column at a time and never moves between them",
    op.count("sourceComponent: antiCheat") == 2 and "when: page.fewSettings;" in op and "when: !page.isGraph && !page.fewSettings;" in op
    and "parent: page.look" not in op)
chk("the first preview paints the picture, the others show it", "shared: index > 0" in op and "sourceItem: root.picture" in sp and "GraphicsInfo.Software" in sp)
slow = [f for d, _, fs in os.walk(Q) for f in fs if f.endswith(".qml") and re.search(r"Object\.assign\([^)]*backend\.", open(os.path.join(d, f), encoding="utf-8").read())]
chk("no Object.assign on a map of the backend (18 ms each): %s" % slow, not slow)
sys.exit(1 if bad else 0)
