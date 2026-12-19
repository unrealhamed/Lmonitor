"""Check lmonitor/data/chassis.json (the laptop maps of the Your PC drawing) before a change goes in.

    python tools/validate_chassis.py [path]       -> prints the problems, exit 1 when there is one

Run by the tests (tests/test_phase84.py) and meant for anyone who adds a laptop family
(docs/CONTRIBUTING_LAPTOP_MAPS.md): every layout has the parts the drawing needs, in the drawing's
units and inside the case, every model rule points at a layout that exists, and a family drawing
names its source (a public teardown)."""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT = os.path.join(ROOT, "lmonitor", "data", "chassis.json")

CASE = (20, 40, 560, 380)           # x, y, w, h of the laptop case in the drawing's units
SLACK = 30                          # a part may reach a little past the case edge (fins at the vents)
GENERIC = {"two-fan", "three-fan", "one-fan", "one-fan-left", "neutral"}    # no teardown behind these
PATH_RE = re.compile(r"^[MLCQSHVZmlcqshvz0-9 ,.\-]+$")
NUM = (int, float)


def _nums(v, n):
    return isinstance(v, list) and len(v) == n and all(isinstance(x, NUM) and not isinstance(x, bool) for x in v)


def _inside(x, y, w=0, h=0):
    cx, cy, cw, ch = CASE
    return (x >= cx - SLACK and y >= cy - SLACK and x + w <= cx + cw + SLACK and y + h <= cy + ch + SLACK)


def check_layout(key, t, all_keys):
    p = []
    say = lambda s: p.append("laptop/%s: %s" % (key, s))
    if not isinstance(t, dict):
        return ["laptop/%s: not an object" % key]
    if "mirror" in t:
        m = t["mirror"]
        if m not in all_keys or "mirror" in all_keys.get(m, {}):
            say("mirror points at '%s', which is not a drawn layout" % m)
        return p
    if not isinstance(t.get("name"), str) or not t["name"].strip():
        say("needs a name")
    if not _nums(t.get("case"), 5):
        say("case must be [x, y, w, h, corner radius]")
    elif list(t["case"][:4]) != list(CASE):
        say("case must stay %s (the drawing's frame)" % list(CASE))
    fans = t.get("fans")
    if not isinstance(fans, list) or (key != "neutral" and not fans):
        say("fans must be a list of [x, y, radius]" + ("" if key == "neutral" else " (at least one)"))
    else:
        for f in fans:
            if not _nums(f, 3) or f[2] <= 0:
                say("fan %s must be [x, y, radius]" % f)
            elif not _inside(f[0] - f[2], f[1] - f[2], 2 * f[2], 2 * f[2]):
                say("fan %s is outside the case" % f)
    for k in ("fins", "side_fins", "feet"):
        v = t.get(k)
        if not isinstance(v, list):
            say("%s must be a list of [x, y, w, h]" % k)
            continue
        for r in v:
            if not _nums(r, 4) or r[2] <= 0 or r[3] <= 0:
                say("%s %s must be [x, y, w, h]" % (k, r))
            elif not _inside(*r):
                say("%s %s is outside the case" % (k, r))
    for k in ("cpu", "gpu", "battery"):
        r = t.get(k)
        if not _nums(r, 4) or r[2] <= 0 or r[3] <= 0:
            say("%s must be [x, y, w, h]" % k)
        elif not _inside(*r):
            say("%s %s is outside the case" % (k, r))
    for k in ("ram", "m2"):
        if not _nums(t.get(k), 2):
            say("%s must be [x, y]" % k)
        elif not _inside(*t[k]):
            say("%s %s is outside the case" % (k, t[k]))
    if not isinstance(t.get("vents"), list) or not all(isinstance(x, NUM) for x in t["vents"]):
        say("vents must be a list of x positions")
    b = t.get("board")
    if not isinstance(b, list) or len(b) < 3 or not all(_nums(q, 2) for q in b):
        say("board must be a polygon: a list of at least three [x, y] points")
    elif not all(_inside(*q) for q in b):
        say("a board point is outside the case")
    if not isinstance(t.get("cells"), int) or not 1 <= t["cells"] <= 8:
        say("cells must be the battery's cell count (1-8)")
    for k in ("pipes", "pipes_igpu", "air"):
        v = t.get(k)
        if not isinstance(v, list) or not all(isinstance(s, str) and s.strip() and PATH_RE.match(s) for s in v):
            say("%s must be a list of path strings (M x,y L x,y C ...)" % k)
    if "bay" in t and not (t["bay"] is None or _nums(t["bay"], 4) or isinstance(t["bay"], (dict, list))):
        say("bay has an unknown form")
    if key not in GENERIC and not (isinstance(t.get("_pipes"), str) and len(t["_pipes"].strip()) >= 20):
        say("a family drawing names its source in _pipes (which public teardown it follows)")
    return p


def check(data):
    """-> list of problems (empty = fine)."""
    p = []
    if not isinstance(data, dict):
        return ["the file must hold one object"]
    for k in ("laptop", "desktop", "models"):
        if not isinstance(data.get(k), dict):
            p.append("missing the '%s' part" % k)
    if p:
        return p
    lap = {k: v for k, v in data["laptop"].items() if not k.startswith("_")}
    for g in GENERIC - {"one-fan-left"}:
        if g not in lap:
            p.append("laptop/%s is missing (the drawing falls back to it)" % g)
    for k, t in lap.items():
        if not re.match(r"^[a-z0-9]+(-[a-z0-9]+)*$", k):
            p.append("laptop/%s: a key is lowercase words joined by '-'" % k)
        p += check_layout(k, t, lap)
    rules = data["models"].get("list")
    if not isinstance(rules, list):
        return p + ["models.list must be a list"]
    seen = {}
    for i, m in enumerate(rules):
        at = "models.list[%d]" % i
        if not isinstance(m, dict):
            p.append("%s: not an object" % at)
            continue
        extra = set(m) - {"all", "any", "none", "layout", "name"}
        if extra:
            p.append("%s: unknown keys %s" % (at, sorted(extra)))
        if m.get("layout") not in lap:
            p.append("%s: layout '%s' does not exist" % (at, m.get("layout")))
        elif m["layout"] in GENERIC:
            p.append("%s: a model rule points at a family drawing, not '%s'" % (at, m["layout"]))
        if not isinstance(m.get("name"), str) or not m["name"].strip():
            p.append("%s: needs a name" % at)
        for k in ("all", "any", "none"):
            v = m.get(k, [])
            if not isinstance(v, list) or not all(isinstance(w, str) and w and w == w.lower() and w == w.strip() for w in v):
                p.append("%s: %s must be a list of lowercase words" % (at, k))
        if not m.get("all") and not m.get("any"):
            p.append("%s: needs 'all' or 'any' words (it would match every laptop)" % at)
        sig = (tuple(m.get("all", [])), tuple(sorted(m.get("any", []))), tuple(sorted(m.get("none", []))))
        if sig in seen:
            p.append("%s: the same words as models.list[%d]" % (at, seen[sig]))
        seen[sig] = i
    desk = {k: v for k, v in data["desktop"].items() if not k.startswith("_")}
    for k, t in desk.items():
        if not (isinstance(t, dict) and _nums(t.get("case"), 5) and _nums(t.get("board"), 4)
                and isinstance(t.get("front_fans"), int) and isinstance(t.get("name"), str)):
            p.append("desktop/%s: needs name, case [x,y,w,h,r], board [x,y,w,h], front_fans" % k)
    return p


def main(argv):
    path = argv[1] if len(argv) > 1 else DEFAULT
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        print("cannot read %s: %s" % (path, e))
        return 1
    probs = check(data)
    for s in probs:
        print("- " + s)
    n = len([k for k in data.get("laptop", {}) if not k.startswith("_")])
    print("%s: %d layouts, %d model rules, %d problem(s)" % (os.path.basename(path), n,
          len((data.get("models") or {}).get("list") or []), len(probs)))
    return 1 if probs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
