"""The rare jobs, the QR code and the texts that go to Windows: LmonitorWindow.exe --job against lmonitor/jobs.py, on the same data folder.
    python native/window/compare_jobs.py EXE FOLDER        (FOLDER\\Lmonitor: a copy of somebody's data)"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def differ(a, b, at=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(a.keys() | b.keys()):
            if k not in a or k not in b:
                yield "%s.%s: %s" % (at, k, "only Python" if k in a else "only C++")
            else:
                yield from differ(a[k], b[k], at + "." + k)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            yield "%s: %d against %d" % (at, len(a), len(b))
        for i, (x, y) in enumerate(zip(a, b)):
            yield from differ(x, y, "%s[%d]" % (at, i))
    elif a != b and not (isinstance(a, float) and isinstance(b, (int, float)) and abs(a - b) < 1e-6):
        yield "%s: %r against %r" % (at, str(a)[:80], str(b)[:80])


def main(exe, src):
    bad = 0
    for job, out in (("phone-last", "phone_last.json"), ("phone-map", "phone_map.json")):
        got = []
        for who in ("py", "cpp"):
            d = os.path.join(src, "jobs_" + who)
            shutil.rmtree(d, ignore_errors=True)
            shutil.copytree(os.path.join(src, "Lmonitor"), os.path.join(d, "Lmonitor"))
            env = dict(os.environ, APPDATA=d, PYTHONIOENCODING="utf-8")
            cmd = [sys.executable, "-m", "lmonitor.qt", "--job", job, "--no-admin"] if who == "py" else [os.path.abspath(exe), "--job", job, "--no-admin", "--qml", os.path.join(ROOT, "lmonitor", "qt", "qml")]
            r = subprocess.run(cmd, env=env, cwd=ROOT, timeout=60)
            p = os.path.join(d, "Lmonitor", out)
            got.append(json.load(open(p, encoding="utf-8")) if r.returncode == 0 and os.path.exists(p) else "ended with %d" % r.returncode)
            log = os.path.join(d, "Lmonitor", "error.log")
            if who == "cpp" and os.path.exists(log):
                print(open(log, encoding="utf-8").read()[-600:])
        l = list(differ(*got))
        bad += len(l)
        print("%s: %d bytes, %d differences" % (job, len(json.dumps(got[0])), len(l)), *l[:12], sep="\n  ")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:3]))
