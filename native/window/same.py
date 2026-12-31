"""One part of the C++ window against the Python code: the same questions, the same answers.
    PATH must hold Qt's bin folder. Each compare_*.py makes the questions and Python's answers; the program test_*.exe answers line by line."""
import json
import math
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

REAL = os.environ.get("APPDATA", "")            # the person's own folder: only for reading a copy of the sessions
if os.path.normcase(REAL) == os.path.normcase(os.path.join(os.path.expanduser("~"), "AppData", "Roaming")):
    os.environ["APPDATA"] = tempfile.mkdtemp(prefix="lm_same_")       # everything the two programs write (startup.log too) goes here


def plain(x):
    """As a JSON file would hold it (a tuple is a list, a key is a text, nan is nothing)."""
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, set)):
        return [plain(v) for v in x]
    return None if isinstance(x, float) and not math.isfinite(x) else x


def first(a, b, path=""):
    """Where two answers part for the first time."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in {**a, **b}:
            if (k in a) != (k in b):
                return "%s.%s: %s / %s" % (path, k, "there" if k in a else "missing", "there" if k in b else "missing")
            d = first(a[k], b[k], path + "." + k)
            if d:
                return d
        return ""
    if isinstance(a, list) and isinstance(b, list):
        for i, (x, y) in enumerate(zip(a, b)):
            d = first(x, y, "%s[%d]" % (path, i))
            if d:
                return d
        return "" if len(a) == len(b) else "%s: %d / %d long  (%s / %s)" % (path, len(a), len(b), str(a[len(b):])[:200], str(b[len(a):])[:200])
    num = lambda v: isinstance(v, (int, float))
    if num(a) and num(b):
        return "" if a == b or abs(a - b) <= 1e-9 * max(abs(a), abs(b)) else "%s: %r / %r" % (path, a, b)
    if isinstance(a, str) and isinstance(b, str) and min(len(a), len(b)) > 300 and a != b:
        at = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
        a, b = a[max(0, at - 60):at + 90], b[max(0, at - 60):at + 90]
    return "" if type(a) is type(b) and a == b else "%s: %s / %s" % (path, repr(a)[:300], repr(b)[:300])


class Same:
    def __init__(self):
        self.ask, self.want = [], []

    def add(self, what, given, answer):
        self.ask.append([what, plain(given)])
        self.want.append(plain(answer))

    def run(self, exe, most=12, env=None):
        out = subprocess.run([os.path.abspath(exe)], input="\n".join(json.dumps(q) for q in self.ask) + "\n", capture_output=True, encoding="utf-8", env={**os.environ, **(env or {})})
        got, bad, kinds = out.stdout.splitlines(), 0, {}
        for q, a, g in zip(self.ask, self.want, got):
            d = first(a, json.loads(g))
            if d:
                bad += 1
                kinds[q[0]] = kinds.get(q[0], 0) + 1
                if kinds[q[0]] <= max(2, most // 4) and bad <= 60:
                    print("NOT THE SAME", json.dumps(q)[:260], "\n   python / C++:", d)
        print("%d questions, %d answers, %d not the same %s%s" % (len(self.ask), len(got), bad, kinds or "", "" if not out.returncode else ", the program ended with %d %s" % (out.returncode, out.stderr[-600:])))
        return int(bool(bad or len(got) != len(self.ask) or out.returncode))
