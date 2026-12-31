# Lmonitor architecture

## Layers

| Layer | Where | Contains | UI imports? |
|---|---|---|---|
| Engine | `lmonitor/engine/` (one file per subject, listed in its `__init__.py`) | Paths, Settings, Metrics, Thresholds, WinApi, LibreHardwareHost, CpuReader, GpuReader, MemoryReader, FpsMonitor (PresentMon), DriverManager, SystemInfo, Storage/Network/Battery readers, Telemetry, Recorder, SessionStore/Analyzer/Recorder, Diagnostics (DiagCollector/Analyzer/Runner), Optimizer, Storage (cleanup), Reports, the cooling test | **None** (tested) |
| Hardware detection | `lmonitor/hardware/` | which parts this PC has: drives, partitions, fans, graphics cards, the laptop family (tables in `lmonitor/data/`) | None |
| Backend facade | `lmonitor/backend.py` | `Backend`: builds the engine headless, `sample()` (worker thread), `dashboard()` (plain dict) | None |
| Qt UI | `lmonitor/qt/` | `app.py`, `bridge.py` (properties / slots for QML, the two worker threads), `tools.py` (the tool pages), `overlay.py` (the overlay windows), `displays.py`, `qml/` (pages, components, the Your PC drawing) | PySide6 |

Since 1.47.0 the released program has a window without Python: `native/window` (C++ and Qt) shows the same QML and uses the same files in `%APPDATA%`. The Python window above is still
here: the tests compare the two, and it runs from source without a build. Both work beside `LmonitorCore.exe` (`native/core`), which is always on. How its parts are named after the Python ones: `native/window/README.md`.

Rule: the engine never imports a UI module; the Qt UI talks to it through
`Backend` + `Bridge`.

## Folders

```
lmonitor/       the program: engine, hardware, data, qt (window, pages, overlays)
assets/         the program's icons (made by tools/make_logo.py from docs/brand, the only source of the logo)
scripts/        build the program / the installer, run from source (.bat)
third_party/    sensor DLLs, PresentMon, PawnIO setup (not in the repository, see docs/BUILD.md)
installer/      the Inno Setup script
tests/          test scripts, sample hardware, the window test
tools/          developer tools (dev.py: check, test, run, release)
docs/           guides, pictures, licenses, the website
```

## Data flow in the Qt UI

```
worker thread:  Bridge._loop -> Backend.sample() -> Backend.dashboard() -> Signal(dict)
overlay thread: Bridge._overlay_loop -> the overlays' numbers
UI thread:      Bridge._on_sampled -> property `dashboard` -> QML bindings
```
No hardware call ever runs on the UI thread. Changing the chart range only
re-reads in-memory history.

## Settings
`%APPDATA%\Lmonitor\settings.json` through `Settings` in `engine/base.py`: every value is
checked, unknown keys are dropped, settings of older versions are converted silently, and a
damaged file is put aside (`settings.bad.json`) and replaced by the backup (`settings.bak.json`).
