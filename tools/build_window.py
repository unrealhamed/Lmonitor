"""Builds LmonitorWindow.exe (native/window: the window without Python, not finished) with Qt for LLVM-MinGW.

    python tools/build_window.py [folder]        (default: _build/window)

LMONITOR_QT: the folder of Qt 6.12 llvm-mingw with its compiler (bin/moc.exe, bin/clang++.exe). Nothing is installed or downloaded here."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "native", "window")
QT = os.environ.get("LMONITOR_QT", r"D:\App\Qt")
MODULES = "Core Gui Widgets Qml Quick".split()


def main():
    out = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(ROOT, "_build", "window")
    os.makedirs(out, exist_ok=True)
    tool = lambda n: os.path.join(QT, "bin", n)
    if not os.path.isfile(tool("moc.exe")):
        sys.exit("no Qt in %s (LMONITOR_QT)" % QT)
    subprocess.run([sys.executable, os.path.join(SRC, "contract.py"), os.path.join(SRC, "contract.json"), os.path.join(out, "contract.h")], check=True)
    subprocess.run([tool("moc.exe"), os.path.join(out, "contract.h"), "-o", os.path.join(out, "moc_contract.cpp")], check=True)
    inc = ["-I" + out, "-I" + SRC, "-I" + os.path.join(QT, "include")] + ["-I" + os.path.join(QT, "include", "Qt" + m) for m in MODULES]
    exe = os.path.join(out, "LmonitorWindow.exe")
    subprocess.run([tool("clang++.exe"), "-std=c++20", "-O2", "-s", "-Wall", "-Wno-misleading-indentation", *inc, os.path.join(SRC, "main.cpp"), os.path.join(out, "moc_contract.cpp"),
                    "-o", exe, "-L" + os.path.join(QT, "lib"), *("-lQt6" + m for m in MODULES), "-luser32"], check=True)
    print("LmonitorWindow.exe  %d KB" % (os.path.getsize(exe) // 1024))


if __name__ == "__main__":
    main()
