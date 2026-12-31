"""The whole program without Python, ready to be installed:  _build_cpp/dist/Lmonitor

    python tools/pack_window.py            (stops nothing that runs; needs LMONITOR_QT, the compiler of the core, third_party)
    then: ISCC /DAppVersion=x /DSourceDir=..\\_build_cpp\\dist\\Lmonitor installer\\Lmonitor.iss

Lmonitor.exe (window) + LmonitorCore.exe (always on) + LmonitorSensors.exe, Qt's files in one place (qt/ and Qt6*.dll), the pages in qml/."""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_window                                                           # noqa: E402
QT, OUT = build_window.QT, os.path.join(ROOT, "_build_cpp")
APP = os.path.join(OUT, "dist", "Lmonitor")
DLLS = ["Qt6%s.dll" % m for m in "Core Gui Network OpenGL Qml QmlMeta QmlModels QmlWorkerScript Quick QuickEffects QuickShapes".split()] + ["libc++.dll", "libunwind.dll"]
PLUGINS = ("platforms/qwindows.dll", "imageformats/qico.dll")
QML = ("QtQml", "QtQuick/qmldir", "QtQuick/qtquick2plugin.dll", "QtQuick/Window", "QtQuick/Effects", "QtQuick/Shapes/qmldir", "QtQuick/Shapes/qmlshapesplugin.dll")
THIRD = ("LibreHardwareMonitorLib.dll", "HidSharp.dll", "System.Memory.dll", "System.Buffers.dll", "System.Numerics.Vectors.dll", "System.Runtime.CompilerServices.Unsafe.dll", "System.Threading.Tasks.Extensions.dll", "PresentMon.exe")


def put(src, dst):
    if os.path.isdir(src):
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.qmltypes", "DesignSupport", "XmlListModel", "*.debug", "__pycache__", "designer"))
    else:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)


def check(names):
    """Every library a file here asks for is either here or part of Windows."""
    tool, bad = os.path.join(QT, "bin", "llvm-objdump.exe"), []
    system = os.path.join(os.environ["SystemRoot"], "System32")
    for f in names:
        for line in subprocess.run([tool, "-p", f], capture_output=True, text=True).stdout.splitlines():
            if "DLL Name:" in line:
                n = line.split(":")[1].strip()
                if not n.lower().startswith("api-ms-") and not os.path.exists(os.path.join(APP, n)) and not os.path.exists(os.path.join(system, n)):
                    bad.append("%s needs %s" % (os.path.basename(f), n))
    return bad


def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)                                                     # (only what this script made)
    os.makedirs(APP)
    py = lambda *a: subprocess.run([sys.executable, *a], cwd=ROOT, check=True)
    py("tools/build_window.py", os.path.join(OUT, "work"), "--release")
    put(os.path.join(OUT, "work", "Lmonitor.exe"), os.path.join(APP, "Lmonitor.exe"))
    put(build_window.start(os.path.join(OUT, "work")), os.path.join(APP, "LmonitorStart.exe"))      # (the installer puts it into Program Files)
    py("tools/build_core.py", APP)
    for f in DLLS:
        put(os.path.join(QT, "bin", f), os.path.join(APP, f))
    for f in PLUGINS:
        put(os.path.join(QT, "plugins", f), os.path.join(APP, "qt", "plugins", f))
    for f in QML:
        put(os.path.join(QT, "qml", f), os.path.join(APP, "qt", "qml", f))
    with open(os.path.join(APP, "qt.conf"), "w", encoding="ascii") as f:
        f.write("[Paths]\nPrefix = .\nPlugins = qt/plugins\nQmlImports = qt/qml\n")
    put(os.path.join(ROOT, "lmonitor", "qt", "qml"), os.path.join(APP, "qml"))
    put(os.path.join(ROOT, "assets", "Lmonitor.ico"), os.path.join(APP, "Lmonitor.ico"))
    for f in THIRD:
        put(os.path.join(ROOT, "third_party", f), os.path.join(APP, f))
    py("tools/build_app.py", "release", "--if-ready", "--out", os.path.join(APP, "Lmonitor.apk"))
    put(os.path.join(ROOT, "docs", "licenses"), os.path.join(APP, "licenses"))
    put(os.path.join(ROOT, "native", "window", "NOTICES.txt"), os.path.join(APP, "licenses", "NOTICES.txt"))
    put(os.path.join(ROOT, "LICENSE"), os.path.join(APP, "licenses", "Lmonitor-LICENSE.txt"))
    put(os.path.join(QT, "LICENSE.TXT"), os.path.join(APP, "licenses", "LLVM-LICENSE.txt"))      # libc++ and libunwind
    bad = check([os.path.join(d, f) for d, _, fs in os.walk(APP) for f in fs if f.endswith((".dll", ".exe")) and f not in THIRD])
    bad += [f for f in ("Lmonitor.apk",) if not os.path.exists(os.path.join(APP, f))]
    if bad:
        raise SystemExit("not complete:\n  " + "\n  ".join(bad))
    n = [os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(APP) for f in fs]
    print("%s: %d files, %.1f MB" % (APP, len(n), sum(n) / 2**20))


if __name__ == "__main__":
    main()
