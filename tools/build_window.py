"""Builds LmonitorWindow.exe (native/window: the window without Python, not finished) with Qt for LLVM-MinGW.

    python tools/build_window.py [folder] [--test base]        (default: _build/window; --test: the small program that compares one part with the Python code)

LMONITOR_QT: the folder of Qt 6.12 llvm-mingw with its compiler (bin/moc.exe, bin/clang++.exe). Nothing is installed or downloaded here."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "native", "window")
QT = os.environ.get("LMONITOR_QT", r"D:\App\Qt")
MODULES = "Core Gui Qml Quick".split()
LIBS = ["-lQt6" + m for m in MODULES] + ["-luser32", "-ladvapi32", "-lsetupapi", "-lole32", "-lshell32", "-liphlpapi", "-lws2_32", "-lpowrprof", "-lversion", "-ltdh", "-lwinhttp", "-ldwmapi", "-ldxgi", "-ld3d11"]
DATA = {"tables.json": "native/window/tables.json", **{n: "lmonitor/data/" + n for n in ("chassis.json", "gpu_looks.json", "gpu_specs.json", "tour.json", "whatsnew.json")}}      # inside the exe


def main():
    args = sys.argv[1:]
    test = args.pop(args.index("--test") + 1) if "--test" in args else ""
    args = [a for a in args if a != "--test"]
    out = os.path.abspath(args[0]) if args else os.path.join(ROOT, "_build", "window")
    os.makedirs(out, exist_ok=True)
    tool = lambda n: os.path.join(QT, "bin", n)
    if not os.path.isfile(tool("moc.exe")):
        sys.exit("no Qt in %s (LMONITOR_QT)" % QT)
    subprocess.run([sys.executable, os.path.join(SRC, "contract.py"), os.path.join(SRC, "contract.json"), os.path.join(out, "contract.h")], check=True)
    subprocess.run([tool("moc.exe"), os.path.join(out, "contract.h"), "-o", os.path.join(out, "moc_contract.cpp")], check=True)
    inc = ["-I" + out, "-I" + SRC, "-I" + os.path.join(QT, "include")] + ["-I" + os.path.join(QT, "include", "Qt" + m) for m in MODULES]
    with open(os.path.join(out, "data.qrc"), "w") as f:            # the fixed tables of the program
        f.write('<RCC><qresource prefix="/">%s</qresource></RCC>' % "".join('<file alias="%s">%s</file>' % (n, os.path.join(ROOT, p).replace("\\", "/")) for n, p in DATA.items()))
    subprocess.run([tool("rcc.exe"), os.path.join(out, "data.qrc"), "-o", os.path.join(out, "data.cpp")], check=True)
    if test:
        exe = os.path.join(out, "test_%s.exe" % test)
        subprocess.run([tool("clang++.exe"), "-std=c++20", "-O1", "-Wall", "-Wno-misleading-indentation", "-DQT_NO_KEYWORDS", *inc, os.path.join(SRC, "test_%s.cpp" % test), os.path.join(out, "data.cpp"), "-o", exe, "-L" + os.path.join(QT, "lib"), *LIBS], check=True)
        return print(exe)
    exe = os.path.join(out, "LmonitorWindow.exe")
    subprocess.run([tool("clang++.exe"), "-std=c++20", "-O2", "-s", "-Wall", "-Wno-misleading-indentation", "-DQT_NO_KEYWORDS", *inc, os.path.join(SRC, "main.cpp"), os.path.join(out, "moc_contract.cpp"), os.path.join(out, "data.cpp"),
                    "-o", exe, "-L" + os.path.join(QT, "lib"), *LIBS], check=True)
    print("LmonitorWindow.exe  %d KB" % (os.path.getsize(exe) // 1024))


if __name__ == "__main__":
    main()
