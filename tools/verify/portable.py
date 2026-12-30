"""The test build beside the installed version: _output/Lmonitor <version> test (nothing is installed, its data is a copy of its own).
   portable.py          only when the full suite passed twice in a row with exactly this source (_verify/passes.json, run.py writes it)
   portable.py --try    a build in between; its folder says so"""
import filecmp
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, os.path.join(ROOT, "tools")]
import dev                                                                    # noqa: E402
import run                                                                    # noqa: E402
OUT = os.path.join(os.environ.get("LMONITOR_OUT") or os.path.join(ROOT, "_output"), "Lmonitor %s test" % ".".join(run.version().split(".")[:2]))
INSTALLED = r"D:\App\Lmonitor"


def main():
    p = os.path.join(run.V, "passes.json"); last = [x for x in (json.load(open(p, encoding="utf-8")) if os.path.exists(p) else []) if x["full"]][-2:]; mark = run.source_mark()
    green = len(last) == 2 and all(x["ok"] and x["source"] == mark and x["soak"] >= 30 for x in last) and max(x["soak"] for x in last) >= 120      # (one of the two with the two hours: the user, 2026-12-29)
    if not green and "--try" not in sys.argv:
        print("not built: the full suite has not passed twice in a row with this source"); return 1
    if "lmonitor" in subprocess.run(["tasklist", "/NH"], capture_output=True, text=True, errors="replace").stdout.lower():
        print("not built: Lmonitor is open"); return 1
    env = dict(dev._build_env(), PYTHONIOENCODING="utf-8"); env.pop("LMONITOR_LAGLOG", None)
    r = subprocess.run(["cmd", "/c", os.path.join(ROOT, "scripts", "build_app.bat"), "nopause"], cwd=ROOT, input="\n", text=True, capture_output=True, env=env, encoding="utf-8", errors="replace", creationflags=0x4000)
    if r.returncode:
        print(r.stdout[-1500:], r.stderr[-800:]); return 1
    made, app = os.path.join(ROOT, "_build_qt", "dist", "Lmonitor"), os.path.join(OUT, "app"); os.makedirs(OUT, exist_ok=True)
    c = subprocess.run(["robocopy", made, app, "/MIR", "/XD", "updates", "/NFL", "/NDL", "/NJH", "/NJS", "/NP"]).returncode
    if c >= 8:
        print("not copied", c); return 1
    # the build has to hold this source (rule 7.5)
    bad = []
    for a, b in ((os.path.join(ROOT, "lmonitor", "qt", "qml"), os.path.join(app, "_internal", "lmonitor", "qt", "qml")), (os.path.join(ROOT, "lmonitor", "data"), os.path.join(app, "_internal", "lmonitor", "data"))):
        for d, _, fs in os.walk(a):
            for f in fs:
                x = os.path.join(d, f); y = os.path.join(b, os.path.relpath(x, a))
                if "__pycache__" not in d and not (os.path.exists(y) and filecmp.cmp(x, y, False)):
                    bad.append(os.path.relpath(x, ROOT))
    if not os.path.exists(os.path.join(app, "Lmonitor.apk")):
        bad.append("Lmonitor.apk (the app for the phone)")
    if not filecmp.cmp(os.path.join(ROOT, "native", "core", "LmonitorCore.exe"), os.path.join(app, "LmonitorCore.exe"), False):
        bad.append("LmonitorCore.exe")
    if bad:
        print("the build does not hold this source:", bad[:8]); return 1
    tests = os.path.join(OUT, "test"); os.makedirs(tests, exist_ok=True); [shutil.copy2(os.path.join(ROOT, "native", "core", f), tests) for f in ("real_game.py", "real_frames.exe")]      # (the exe: see the first lines of real_frames.cpp)
    open(os.path.join(OUT, "Real game check.cmd"), "w", encoding="ascii", newline="\r\n").write("""@echo off
rem Close Lmonitor first, say Yes to Windows, open a game and stand still. Two beeps = over; the comparison opens by itself.
net session >nul 2>&1 || (powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs" & exit /b)
set PYTHONIOENCODING=utf-8
set P=python
if exist {0} set P={0}
"%P%" "%~dp0test\\real_game.py" "%~dp0app" "{1}" "%~dp0test\\result"
""".format(sys.executable, INSTALLED))
    json.dump({"when": time.strftime("%Y-%m-%d %H:%M"), "source": mark, "passed twice": green}, open(os.path.join(OUT, "test", "build.json"), "w"), indent=1)
    print("built:", OUT, "- the full suite passed twice with it" if green else "- A TRY, not passed yet"); return 0


if __name__ == "__main__":
    sys.exit(main())
