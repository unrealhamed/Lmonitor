# LmonitorCore: the always-on part of Lmonitor 1.45 (C++)

The icon beside the clock, the overlay bar, the sensors, FPS, the recording of every game and the warnings, without Python and Qt. The window
(`Lmonitor.exe --window`, Python + QML) is started by it and leaves the memory completely when it is closed (`lmonitor/core.py`). In work on the branch `v1.45`.

- Both share `%APPDATA%\Lmonitor`: `settings.json` (the window writes it; the core only while no window is open), `sessions.db`, `core_alerts.json`.
- The core writes down raw sessions; `lmonitor/engine/coresessions.py` works them out with the app's own code when the window sees them.
- Named events (`Local\Lmonitor...`): `Key`, `Look`, `Place` (`core_place.json`), `Show`, `Slow`, `Quit` for the window; `Open`, `End` for the core. Mutexes: `LmonitorOverlay` (the core or the app without one), `Local\LmonitorWindow`.

All looks are there (Simple, Custom, the strip, Dashboard, Graph), with a game's own settings, the key of the next look, dragging and the slide in and out. Lines and rings move with the screen's own beat, 60 pictures a second at most.

**Not there yet:** the network count, the update check and the other background jobs;
AMD / Intel graphics, AMD processors, fans other than ASUS; generated frames and PC latency; the installer.

| File | What |
|---|---|
| `core.cpp` | the program: icon, key, window, the worker's rhythm, tests' switches |
| `draw.h` | how an overlay is drawn: shapes once, only changed texts, lines that slide, rings that glide |
| `looks.h` | the settings of the overlays and what stands where in each look |
| `change.h` | the keys while no window is open: on / off, the next look, written into `settings.json` |
| `sensors.h` | frames (a Windows trace of its own), graphics card, processor (PawnIO), fans |
| `session.h` | the recording and the warnings |
| `store.h` | JSON, zlib, SQLite (the copy in Windows) |
| `check.cpp`, `check.py` | the C++ results against Lmonitor's own engine, with made-up readings |
| `compare.py`, `start_test.bat` | the fair test of 2026-12-29 (with the sample of commit d43e6ad) |

`IntelMSR.bin` is not in git: it is the resource `LibreHardwareMonitor.Resources.PawnIo.IntelMSR.bin` of `third_party/LibreHardwareMonitorLib.dll`.
Build with Zig's compiler: `sh build.sh path/to/zig.exe`.

## The fair test
Pass marks, set before: private memory at most a quarter of the app's (with its helper PresentMon), processor at most half, the same numbers.
1. Open Lmonitor, then `start_test.bat` (administrator: once). Two bars are on the screen: the upper one is Lmonitor, the lower one C++.
2. Play for 10 minutes or more, close the game, wait 10 seconds.
3. `python compare.py report`

## Result, 2026-12-29 (God of War Ragnarök, 15 minutes, both at the same time, one laptop)
| | Lmonitor 1.44.0 with PresentMon | C++ | Pass mark |
|---|---|---|---|
| private memory | 299 MB | 36 MB (12 %) | at most 25 % |
| processor, of one core | 8.5 % | 0.84 % (10 %) | at most 50 % |

The averages of all 14 compared readings agree within the tolerances of `compare.py` (processor clock: 2.4 % lower in C++). What the C++ program does not do is listed above, so part of the gap is not the language.
Found in this test: the bar went behind the game (it never put itself on top again). Added after the test, not tried in a game yet.
