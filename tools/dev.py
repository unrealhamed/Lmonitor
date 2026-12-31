"""Lmonitor developer tool: the everyday steps in one place, so a change goes from idea to a tested,
signed installer quickly and the same way every time.

usage (from the project folder):
  python tools/dev.py test [test_phase79.py ...]   run some tests (or all), with a throw-away settings
                                                   folder - never the real %APPDATA%\\Lmonitor
  python tools/dev.py verify [--quick]             everything a program can check + an HTML report (tools/verify/README.md)
  python tools/dev.py check                        compile every file + look for names an engine part
                                                   uses but does not import (they fail only when run)
  python tools/dev.py run [--fa]                   open Lmonitor from the source, without admin rights,
                                                   on a fresh copy of the user's settings and sessions
                                                   (%TEMP%\\lmonitor_dev; --keep: as it was left)
  python tools/dev.py ui "page Hardware" "shot C:/x/hw.png"
                                                   drive that window: page / shot / click x y / move x y / wheel x y n /
                                                   key Escape / size w h / js <expr> / quit
  python tools/dev.py shot laptop OUT.png [--fa] [--model "HP Victus 15-fa0xxx"] [--hdd]
                                                   picture of the laptop drawing for a model (no window)
  python tools/dev.py smoke                        the real window through every page, setting, the clock
                                                   menu and the overlays (tests/ui_smoke/smoke.py, ~4 min)
  python tools/dev.py release --en "..." --fa "..." --tests "NN NN" | --full [--no-smoke]
                                                (--tests: only the changed parts; --full: the whole app + smoke,
                                                 only when the user asks for it)
                                                   check, tests, the window test (smoke), build the
                                                   installer, sign the mandatory update file with these
                                                   reasons, check it - the files for the GitHub release
                                                   are then in _output
The version number lives in lmonitor/engine/appinfo.py (AppInfo.VERSION); a version with something
new also needs a block in lmonitor/data/whatsnew.json (docs/RELEASE_TEMPLATE.md).
"""
import ast
import base64
import glob
import hashlib
import json
import os
import re
import subprocess
import sys
import shutil
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def _env(appdata):
    return dict(os.environ, APPDATA=appdata, PYTHONIOENCODING="utf-8")


def version():
    src = open(os.path.join(ROOT, "lmonitor", "engine", "appinfo.py"), encoding="utf-8").read()
    return re.search(r'^\s*VERSION\s*=\s*"([^"]+)"', src, re.M).group(1)


# ---------------------------------------------------------------- test
TEST_SECS = 120             # the slowest single test needs far less


def cmd_test(names):
    if not names:
        return subprocess.call([PY, os.path.join(ROOT, "tests", "run_all.py")], cwd=ROOT, env=_env(os.environ.get("APPDATA", "")))
    tmp = tempfile.mkdtemp(prefix="lmonitor_tests_")
    bad = 0
    for n in names:
        path = os.path.join(ROOT, "tests", n if n.endswith(".py") else n + ".py")
        if not os.path.exists(path):
            path = os.path.join(ROOT, "tests", "test_phase%s.py" % n)       # "dev.py test 79"
        for again in (True, False):             # a test that hangs once (seen: Qt while closing) may not hold a build for ever
            try:
                r = subprocess.run([PY, "-u", path], cwd=ROOT, env=_env(tmp), capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=TEST_SECS)
                break
            except subprocess.TimeoutExpired:
                print("HUNG    %s  no end after %d s%s" % (os.path.basename(path), TEST_SECS, ", once more" if again else ""), flush=True)
                r = subprocess.CompletedProcess([], 1, "", "")
        out = r.stdout + r.stderr
        fails = [l for l in out.splitlines() if l.startswith("FAIL") or "Traceback" in l or "Error" in l[:30]]
        summary = (re.findall(r"\d+ passed, \d+ failed", out) or ["exit %d" % r.returncode])[-1]
        failed = r.returncode != 0 or bool(re.search(r"^FAIL ", out, re.M))
        bad += failed
        print(("FAILED  " if failed else "ok      ") + os.path.basename(path) + "  " + summary)
        for l in fails[:15]:
            print("    " + l)
        if failed and "Traceback" in out:
            print("    " + "\n    ".join(out[out.index("Traceback"):].splitlines()[-8:]))
    return 1 if bad else 0


# ---------------------------------------------------------------- check
def undefined_names():
    """Names a function reads that its file never defines or imports: an error only when that line runs, and no import tells it."""
    import builtins, symtable
    bad, known = 0, set(dir(builtins)) | {"__file__", "__name__", "__path__"}

    def walk(t, have, p):
        n = 0
        for s in t.get_symbols():
            if s.is_global() and s.is_referenced() and s.get_name() not in have:
                print("NOT DEFINED  %s, %s (line %d): %s" % (os.path.relpath(p, ROOT), t.get_name(), t.get_lineno(), s.get_name()))
                n += 1
        return n + sum(walk(c, have, p) for c in t.get_children())
    for p in glob.glob(os.path.join(ROOT, "lmonitor", "**", "*.py"), recursive=True):
        src = open(p, encoding="utf-8").read()
        if any(isinstance(x, ast.ImportFrom) and any(a.name == "*" for a in x.names) for x in ast.walk(ast.parse(src))):
            continue
        top = symtable.symtable(src, p, "exec")
        bad += walk(top, known | {s.get_name() for s in top.get_symbols() if s.is_assigned() or s.is_imported() or s.is_namespace()}, p)
    return bad


def broken_qml():
    """QML files Qt cannot read (a missing bracket): such a page stays empty, and the tests that only read its text do not notice."""
    import PySide6
    files = glob.glob(os.path.join(ROOT, "lmonitor", "qt", "qml", "**", "*.qml"), recursive=True)
    r = subprocess.run([os.path.join(os.path.dirname(PySide6.__file__), "qmllint.exe")] + [os.path.relpath(f, ROOT) for f in files],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
    bad = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.rstrip().endswith("[syntax]")]
    print("\n".join("QML  " + ln for ln in bad), end="\n" if bad else "")
    return len(bad)


def twice_in_qml():
    """The same name twice in one QML object (a property and a function): Qt keeps only one of them and says nothing until the other one is called."""
    import collections
    import re
    bad = 0
    for p in glob.glob(os.path.join(ROOT, "lmonitor", "qt", "qml", "**", "*.qml"), recursive=True):
        s = open(p, encoding="utf-8").read()
        s = re.sub(r"/\*.*?\*/", lambda m: re.sub("[^\n]", " ", m[0]), s, flags=re.S)
        s = re.sub(r"\"(?:\\.|[^\"\\\n])*\"|'(?:\\.|[^'\\\n])*'", '""', s)
        s = re.sub(r"//[^\n]*", "", s)
        inside = [collections.Counter()]
        for m in re.finditer(r"[{}]|\bfunction\s+(\w+)\s*\(|\b(?:property\s+(?:list<\w+>|[\w.]+)|signal)\s+(\w+)", s):
            if m[0] == "{":
                inside.append(collections.Counter())
            elif m[0] == "}":
                if len(inside) > 1:
                    inside.pop()
            else:
                n = m[1] or m[2]
                inside[-1][n] += 1
                if inside[-1][n] == 2:
                    print("TWICE  %s:%d  %s" % (os.path.relpath(p, ROOT), s[:m.start()].count("\n") + 1, n))
                    bad += 1
    return bad


def cmd_check():
    import py_compile
    bad = 0
    for p in glob.glob(os.path.join(ROOT, "lmonitor", "**", "*.py"), recursive=True) + glob.glob(os.path.join(ROOT, "tools", "*.py")):
        try:
            py_compile.compile(p, doraise=True)
        except py_compile.PyCompileError as e:
            print("SYNTAX", e.msg)
            bad += 1
    sys.path[:0] = [ROOT, os.path.join(ROOT, "tests", "stubs")]
    import lmonitor.engine as E
    every = set(dir(E)) - {m.__name__.rsplit(".", 1)[-1] for m in E._PARTS} - {"_PARTS", "_patch"}
    for m in E._PARTS:
        t = ast.parse(open(m.__file__, encoding="utf-8").read())
        local = {(a.asname or a.name) for x in ast.walk(t) if isinstance(x, ast.ImportFrom) and x.col_offset > 0 for a in x.names}
        for x in ast.walk(t):
            if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and x.id in every \
                    and x.id not in vars(m) and x.id not in local and not x.id.startswith("__"):
                print("NOT IMPORTED  %s:%d  %s" % (os.path.relpath(m.__file__, ROOT), x.lineno, x.id))
                bad += 1
    bad += undefined_names() + broken_qml() + twice_in_qml()
    print("check: %d problem(s)" % bad)
    return 1 if bad else 0


# ---------------------------------------------------------------- run
def fresh_dev(d, src):
    """The source window starts with a new copy of the user's own settings and sessions (src is only read), so it never shows an
    old state; overlays off and no error offer. A file that cannot be copied now keeps its last copy."""
    if not os.path.exists(os.path.join(src, "settings.json")):
        return
    for f in os.listdir(src):
        if os.path.isfile(os.path.join(src, f)) and not f.endswith((".log", ".tmp")):
            try:
                shutil.copy2(os.path.join(src, f), d)
            except OSError as e:
                print("not refreshed:", f, e)
    p = os.path.join(d, "settings.json")
    st = json.load(open(p, encoding="utf-8"))
    st.update(on=False, hud_on=False, err_offer=False)
    json.dump(st, open(p, "w", encoding="utf-8"), ensure_ascii=False)


def cmd_run(args):
    appdata = os.path.join(tempfile.gettempdir(), "lmonitor_dev")
    os.makedirs(os.path.join(appdata, "Lmonitor"), exist_ok=True)
    if "--keep" not in args:
        fresh_dev(os.path.join(appdata, "Lmonitor"), os.path.join(os.environ.get("APPDATA", ""), "Lmonitor"))
    if "--fa" in args:
        p = os.path.join(appdata, "Lmonitor", "settings.json")
        try:
            st = json.load(open(p, encoding="utf-8"))
        except Exception:
            st = {}
        st["language"] = "fa"
        json.dump(st, open(p, "w", encoding="utf-8"))
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0       # detached, own process group
    env = dict(_env(appdata), LMONITOR_DEV_CTL=os.path.join(appdata, "ctl.txt"))
    p = subprocess.Popen([PY, "-m", "lmonitor.qt", "--no-admin"], cwd=ROOT, env=env, creationflags=flags,
                         stdout=open(os.path.join(appdata, "run.log"), "w"), stderr=subprocess.STDOUT)
    print("Lmonitor (source) started, pid %d; settings in %s; output in run.log there" % (p.pid, appdata))
    return 0


# ---------------------------------------------------------------- ui
def cmd_ui(lines):
    """Send commands to the window started by "run" and print its answers (see qt/app.py _dev_control)."""
    import time
    ctl = os.path.join(tempfile.gettempdir(), "lmonitor_dev", "ctl.txt")
    out = ctl + ".out"
    if os.path.exists(out):
        os.remove(out)
    with open(ctl + ".tmp", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(ctl + ".tmp", ctl)
    t0 = time.time()
    while time.time() - t0 < 20:
        if os.path.exists(out) and not os.path.exists(ctl):
            time.sleep(1.0 if any(l.startswith("shot") for l in lines) else 0.2)
            print(open(out, encoding="utf-8").read().strip())
            return 0
        time.sleep(0.1)
    print("no answer (is the window from 'dev.py run' open?)")
    return 1


# ---------------------------------------------------------------- shot
SHOT = r'''
import os, sys, time
ROOT = sys.argv[1]; sys.path[:0] = [ROOT, os.path.join(ROOT, "tests", "stubs")]
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts"))
from types import SimpleNamespace as NS
from lmonitor.hardware import hardware_layout as H
from PySide6.QtCore import QUrl, QObject, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent
from PySide6.QtQuick import QQuickView
out, lang, model, hdd = sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5] == "1"
app = QGuiApplication(sys.argv[:1])
maker, _, name = model.partition(" ")
inv = {"chassis": [10], "ram": [{"Capacity": 8 << 30, "SMBIOSMemoryType": 26, "FormFactor": 12}] * 2,
       "sys": [{"Manufacturer": maker, "Model": name, "SystemFamily": ""}], "prod": [{"Name": name, "Version": name}],
       "board": [{"Manufacturer": maker, "Product": "0000"}]}
disk = ({"id": "0", "name": "ST1000LM035-1RK172", "bus": "SATA", "media": "HDD", "size": 1e12} if hdd else
        {"id": "0", "name": "Samsung SSD 980 1TB", "bus": "NVMe", "media": "SSD", "size": 1e12})
info = NS(disks=[dict(disk, spindle=None, pnp="")], letter_disk={"C": "0"}, battery_wmi=(70000, 65000),
          gpu_adapters=[{"name": "NVIDIA GeForce RTX 3060 Laptop GPU", "pnp": "PCI\\VEN_10DE"}], cpu_registry="Intel(R) Core(TM) i7-11800H")
L = H.build(inv, info, battery=True)
print("drawing:", L["chassis"]["key"], L["chassis"]["level"], "|", L["system"].get("label"))
class B(QObject):
    @Slot(str)
    def copyText(self, t): pass
Q = os.path.join(ROOT, "lmonitor", "qt", "qml")
v = QQuickView(); v.engine().addImportPath(Q); b = B(); v.rootContext().setContextProperty("backend", b)
if lang == "fa":
    c = QQmlComponent(v.engine()); c.setData(b"import QtQuick\nimport Lmonitor\nQtObject { Component.onCompleted: Tr.lang = 'fa' }", QUrl())
    keep = c.create()
v.setSource(QUrl.fromLocalFile(os.path.join(Q, "yourpc", "LaptopScene.qml")))
for e in v.errors(): print("QML", e.toString())
v.resize(820, 640); v.setPosition(-9000, -9000); v.show()
v.rootObject().setProperty("hw", L)
t0 = time.time()
while time.time() - t0 < 4: app.processEvents()
v.grabWindow().save(out); print("saved", out)
'''


def cmd_shot(args):
    if not args or args[0] != "laptop" or len(args) < 2:
        print(__doc__)
        return 2
    out = os.path.abspath(args[1])
    model = args[args.index("--model") + 1] if "--model" in args else "HP Victus by HP Laptop 16-d0xxx"
    tmp = tempfile.mkdtemp(prefix="lmonitor_shot_")
    script = os.path.join(tmp, "shot.py")
    open(script, "w", encoding="utf-8").write(SHOT)
    return subprocess.call([PY, script, ROOT, out, "fa" if "--fa" in args else "en", model, "1" if "--hdd" in args else "0"],
                           cwd=ROOT, env=_env(tmp))


# ---------------------------------------------------------------- release
def _build_env():
    """A clean PATH for the build: Windows and this Python only. From Git Bash, Git's own folders
    came first - its find.exe broke the installer step and PyInstaller packed Git's OpenSSL DLL."""
    win = os.environ.get("SystemRoot", r"C:\Windows")
    path = [os.path.join(win, "System32"), win, os.path.join(win, "System32", "Wbem"),
            os.path.join(win, "System32", "WindowsPowerShell", "v1.0"), os.path.dirname(PY), os.path.join(os.path.dirname(PY), "Scripts")]
    env = {k: v for k, v in os.environ.items() if k.upper() not in ("PATH", "MSYSTEM", "MINGW_PREFIX", "SHELL")}
    env["PATH"] = ";".join(path)
    return env



def cmd_smoke(args):
    """The UI smoke test (tests/ui_smoke/smoke.py): the real window from source, its own settings folder."""
    import psutil
    if any((p.info["name"] or "").lower() == "cod.exe" for p in psutil.process_iter(["name"])):
        print("smoke: a game (cod.exe) is running - not now")
        return 1
    r = subprocess.run([PY, os.path.join(ROOT, "tests", "ui_smoke", "smoke.py")] + list(args), cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    bad = [ln for ln in r.stdout.splitlines() if ln.startswith(("FAIL", "fail", "!!"))]
    tail = r.stdout.strip().splitlines()[-1:] or [r.stderr.strip()[-500:]]
    print("\n".join(bad + tail))
    return r.returncode


def cmd_release(args):
    if "--en" not in args or "--fa" not in args:
        print("release needs --en \"reason\" --fa \"reason\" (shown in the mandatory update window)")
        return 2
    en, fa = args[args.index("--en") + 1], args[args.index("--fa") + 1]
    ver = version()
    print("== Lmonitor %s" % ver)
    log = os.path.join(ROOT, "CHANGELOG.md")
    if not os.path.exists(log) or not re.search(r"^## %s$" % re.escape(ver), open(log, encoding="utf-8").read(), re.M):
        print("CHANGELOG.md has no \"## %s\" part yet (see docs/RELEASE_TEMPLATE.md)" % ver)
        return 1
    # the user's rule (2026-12-22): a build tests only what the changes can affect (--tests "90 86 ..."); the whole
    # suite and the full window test run only with --full, when the user asks for a test of the whole app
    full = "--full" in args
    picked = args[args.index("--tests") + 1].replace(",", " ").split() if "--tests" in args else []
    if not full and not picked:
        print("release needs --tests \"NN NN\" (the parts that changed) or --full (the whole app, when the user asks)")
        return 2
    if cmd_check() or cmd_test([] if full else picked):
        print("== stopped: fix the failing checks first")
        return 1
    if full and "--no-smoke" not in args:
        print("== the window test (about 4 minutes; keep the PC unlocked)")
        if cmd_smoke([]):
            print("== stopped: the window test failed (or use --no-smoke when it cannot run now)")
            return 1
    running = subprocess.run(["tasklist", "/NH"], capture_output=True, text=True, errors="replace").stdout
    if os.environ.get("LMONITOR_BESIDE") != "1" and ("Lmonitor.exe" in running or "LmonitorCore.exe" in running):
        print("== stopped: Lmonitor.exe is running (the build would close it)")
        return 1
    print("== building (about 4 minutes)")
    r = subprocess.run(["cmd", "/c", os.path.join(ROOT, "scripts", "build_installer.bat")], cwd=ROOT, input="\n", text=True,
                       capture_output=True, env=_build_env())
    exe = os.path.join(ROOT, "_output", "Lmonitor_Setup_%s.exe" % ver)
    if r.returncode != 0 or not os.path.exists(exe):
        print(r.stdout[-3000:], r.stderr[-2000:])
        print("== build failed")
        return 1
    s = subprocess.run([PY, os.path.join(ROOT, "tools", "sign_release.py"), exe, "--mandatory", "--reason-en", en, "--reason-fa", fa],
                       cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", env=_env(os.environ.get("APPDATA", "")))
    if s.returncode != 0:
        print(s.stdout, s.stderr)
        print("== signing failed")
        return 1
    m = json.load(open(os.path.join(ROOT, "_output", "lmonitor-update.json"), encoding="utf-8"))
    p = json.loads(base64.b64decode(m["payload"]))
    data = open(exe, "rb").read()
    ok = p["version"] == ver and p["mandatory"] and p["size"] == len(data) and p["sha256"] == hashlib.sha256(data).hexdigest()
    print("== %s  %s  %d bytes  sha256 %s..." % ("OK" if ok else "MISMATCH", os.path.basename(exe), len(data), p["sha256"][:12]))
    print("   attach to the GitHub release: %s and %s" % (exe, os.path.join(ROOT, "_output", "lmonitor-update.json")))
    return 0 if ok else 1


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd, args = argv[0], argv[1:]
    return {"test": lambda: cmd_test(args), "check": cmd_check, "run": lambda: cmd_run(args),
            "shot": lambda: cmd_shot(args), "ui": lambda: cmd_ui(args), "smoke": lambda: cmd_smoke(args), "release": lambda: cmd_release(args),
            "verify": lambda: subprocess.call([PY, os.path.join(ROOT, "tools", "verify", "run.py")] + args, cwd=ROOT)}.get(cmd, lambda: (print(__doc__), 2)[1])()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
