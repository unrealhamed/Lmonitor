# The window without Python

`Lmonitor.exe` in C++: the same QML as the Python window (`lmonitor/qt/qml`), but everything QML asks for comes from C++. It works beside `LmonitorCore.exe`
(always on: icon, overlay, recording), which starts it and which it hands over to. If the core could not stay open twice in a day, only the window opens: no overlay, no recording.

- `main.cpp`: the start, the window beside the core, the rare jobs (`--job`), the cooling test's graphics load.
- `contract.json`: everything QML can ask of the program (properties, signals, slots), taken from the Python window. `contract.py` makes the base classes from it.
- `backend.h`, `toolsobj.h`, `phonelink.h`, `keypick.h`: these classes with their code. `hub.h` holds the parts behind them; every other `.h` is the C++ of one part of `lmonitor/`.
- `val.h`: one value as JSON and QML know it (`V`), written and read like Python does it, so both versions share the same files.
- `tables.json`: fixed texts and tables; `NOTICES.txt`: the licenses of what this version brings.

Build: `python tools/build_window.py` (a test program without administrator rights), `python tools/pack_window.py` (the whole program, `_build_cpp/dist/Lmonitor`),
with Qt 6.12 for LLVM-MinGW (`LMONITOR_QT`).

Tests: `compare_*.py` ask the C++ code (`test_*.cpp`) and the Python code the same questions. `tools/verify/acts.py`, `tools/verify/flows.py` and `tests/ui_smoke/smoke.py` use
the real window; with `LMONITOR_WINDOW=<the exe>` they take this one instead of the Python window.
