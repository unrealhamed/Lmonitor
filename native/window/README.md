# The window without Python (not finished)

`LmonitorWindow.exe` shows the same QML as `Lmonitor.exe --window` (`lmonitor/qt/qml`), but what QML asks for comes from C++. It is a program of its own and in no
installer until it does everything the Python window does, as smooth and as light.

- `contract.json`: everything QML can ask of the program (properties, signals, slots), taken from the Python window. `contract.py` makes the base classes from it.
- A member without code yet says "no code yet: ..." once. Tests can give it the values the Python window had (`/recorded`): those are **not live**.
- `air.h`, `pace.h`: the same as `lmonitor/qt/airart.py` and `pace.py`.

Build: `python tools/build_window.py` with Qt 6.12 for LLVM-MinGW (`LMONITOR_QT`).

Order: settings and live readings, Overlay and Settings, Sessions and reports, Hardware with cooling test and PC check, Graphs, Network, Tools, phone, updates.
Every part gets the same input as the Python one and has to give the same output before it counts as done.
