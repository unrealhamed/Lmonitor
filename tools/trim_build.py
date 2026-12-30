"""Removes the parts of Qt that Lmonitor never loads from a finished PyInstaller folder.

usage:  python tools/trim_build.py <folder holding _internal>

PyInstaller copies every Qt module, including the web browser engine (about 200 MB).
The list below is what the program really loads while every page is open.
"""
import fnmatch
import glob
import os
import shutil
import subprocess
import sys

KEEP_TOP = ("Qt6Core.dll", "Qt6Gui.dll", "Qt6Network.dll", "Qt6OpenGL.dll", "Qt6Qml.dll",
            "Qt6QmlMeta.dll", "Qt6QmlModels.dll", "Qt6QmlWorkerScript.dll", "Qt6Quick.dll",
            "Qt6QuickEffects.dll",                       # blur behind the What's new box
            "Qt6QuickShapes.dll",                        # the Your PC drawing (QtQuick.Shapes)
            "Qt6Widgets.dll", "QtCore.pyd", "QtGui.pyd",
            "QtNetwork.pyd", "QtOpenGL.pyd",             # never imported by Lmonitor, but QtQml and QtQuick do not load without them
            "QtQml.pyd", "QtQuick.pyd", "QtWidgets.pyd", "msvcp*.dll", "vcruntime*.dll", "concrt*.dll",
            "pyside6*.dll", "shiboken6*.dll", "*.py", "*.pyi", "*.json")
KEEP_PLUGINS = ("platforms/qwindows.dll", "styles/*", "imageformats/qico.dll")
# (only the modules Lmonitor imports; *.qmltypes are for editors, a running program never reads them: DROP_FILES)
KEEP_QML = ("QtQml/*", "QtQuick/qmldir", "QtQuick/qtquick2plugin.dll",
            "QtQuick/Window/*", "QtQuick/Effects/*", "QtQuick/Shapes/qmldir",
            "QtQuick/Shapes/qmlshapesplugin.dll")
DROP_FILES = "*.qmltypes"
DROP_DIRS = ("translations", "resources", "typesystems", "include", "glue", "doc", "metatypes")


def size(path):
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(path) for f in fs)


def wanted(rel, patterns):
    return any(fnmatch.fnmatch(rel, p) for p in patterns)


def prune(base, patterns):
    for d, _, files in os.walk(base, topdown=False):
        for f in files:
            full = os.path.join(d, f)
            if fnmatch.fnmatch(f, DROP_FILES) or not wanted(os.path.relpath(full, base).replace("\\", "/"), patterns):
                os.remove(full)
        if d != base and not os.listdir(d):
            os.rmdir(d)


def trim(folder):
    qt = os.path.join(folder, "_internal", "PySide6")
    if not os.path.isfile(os.path.join(qt, "Qt6Core.dll")):
        raise SystemExit("Qt was not found in " + qt)
    before = size(folder)
    for name in os.listdir(qt):
        full = os.path.join(qt, name)
        if os.path.isfile(full) and not wanted(name, KEEP_TOP):
            os.remove(full)
    for name in DROP_DIRS:
        shutil.rmtree(os.path.join(qt, name), ignore_errors=True)
    prune(os.path.join(qt, "plugins"), KEEP_PLUGINS)
    prune(os.path.join(qt, "qml"), KEEP_QML)
    for f in glob.glob(os.path.join(folder, "_internal", "pythonnet", "runtime", "*.xml")):      # help texts for programmers
        os.remove(f)
    print("trimmed %d MB -> %d MB" % (before / 2**20, size(folder) / 2**20))


CHECK = """
import os, sys
import shiboken6, PySide6
inner = sys.argv[1]
PySide6.__path__[:] = [os.path.join(inner, "PySide6")]
dirs = [os.add_dll_directory(os.path.join(inner, d)) for d in ("PySide6", "shiboken6", "")]
for m in ("QtCore", "QtGui", "QtQml", "QtQuick", "QtWidgets"):
    __import__("PySide6." + m)
"""

# the map for the phone, made with nothing but the Qt that is left in the folder: the first 1.45.0 asked for a part of Qt that was
# taken out, hung without a word, and the phone waited for ever (the tests had the whole Qt)
MAP = CHECK + """
import ctypes
import glob
import json
import psutil
for f in glob.glob(os.path.join(inner, "PySide6", "Qt6Quick*.dll")):        # else Windows finds them in Python's own PySide6
    ctypes.WinDLL(f)
from PySide6 import QtQml
from PySide6.QtCore import QCoreApplication
QCoreApplication.setLibraryPaths([os.path.join(inner, "PySide6", "plugins")])      # (Python's own PySide6 would point back to its whole Qt)
class Engine(QtQml.QQmlEngine):
    def __init__(self):
        super().__init__()
        self.setImportPathList([os.path.join(inner, "PySide6", "qml")])
QtQml.QQmlEngine = Engine
sys.path[:0] = sys.argv[2:4]
os.environ.pop("QT_QPA_PLATFORM", None)
import mapout
from lmonitor.qt import phonemap
for kind in ("laptop", "desktop"):
    m = phonemap.draw(mapout.sample(kind))
    assert len(m["n"]) > 50 and len(m["fans"]) > 1, (kind, len(m["n"]), len(m["fans"]))
other = [x.path for x in psutil.Process().memory_maps() if "pyside6" in x.path.lower() and not os.path.normcase(x.path).startswith(os.path.normcase(inner))]
assert not other, other
"""


def check(folder):
    """Load every Qt module Lmonitor imports from the finished folder. A file too many was taken out of the first
    1.42.0 and the program did not start: such a build must stop here."""
    r = subprocess.run([sys.executable, "-c", CHECK, os.path.join(os.path.abspath(folder), "_internal")], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit("The trimmed program can not load Qt:\n" + r.stderr[-1500:])
    print("Qt loads from the trimmed folder")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        r = subprocess.run([sys.executable, "-c", MAP, os.path.join(os.path.abspath(folder), "_internal"), root, os.path.join(root, "tests", "phone")],
                           capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise SystemExit("The trimmed program hangs while it makes the phone's map")
    if r.returncode:
        raise SystemExit("The trimmed program can not make the phone's map:\n" + r.stderr[-1500:])
    print("the phone's map is made with the trimmed folder")


def strangers(toc, roots):
    """Files PyInstaller took from somewhere else on this PC: it looks for a missing library along the PATH, and a 1.45.0 build got OpenSSL out of Git's folder."""
    import ast
    roots = [os.path.normcase(os.path.abspath(r)) + os.sep for r in roots if r]
    with open(toc, encoding="utf-8") as f:
        rows = ast.literal_eval(f.read())
    flat = [x for part in rows if isinstance(part, (list, tuple)) for x in part if isinstance(x, tuple) and len(x) == 3]
    return [src for _name, src, kind in flat if kind in ("BINARY", "EXTENSION") and os.path.isabs(src) and not os.path.normcase(os.path.abspath(src)).startswith(tuple(roots))]


def origins(folder):
    import site
    toc = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(folder))), "work", "Lmonitor", "COLLECT-00.toc")
    if not os.path.exists(toc):
        raise SystemExit("PyInstaller's list is missing: " + toc)
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    bad = strangers(toc, [sys.base_prefix, sys.prefix, site.getusersitepackages(), root, os.environ.get("SystemRoot")])
    if bad:
        raise SystemExit("Files of other programs on this PC came into the build:\n" + "\n".join(bad))
    print("every library comes from Python, Windows or this folder")


if __name__ == "__main__":
    origins(sys.argv[1])
    trim(sys.argv[1])
    check(sys.argv[1])
