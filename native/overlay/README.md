# Lmonitor beside a game, in C++ (experiment, branch `cpp-overlay`)

The part of Lmonitor that works while you play, without Python and Qt, to measure what a rewrite would really save. Not part of any release.

**Does the same work as the app:** the overlay bar in the Custom look with the user's own numbers, order, size and background (read from the app's settings, never written); FPS over 0.25 s
and 1% Low over 3 s, 10 times a second; processor (temperature, power, clock, load, busiest core), NVIDIA card (with hot spot and "slowed by heat / power"), RAM, ASUS fans; every game recorded
every 2 s and saved every 30 s in the form of the app's `sessions.db`; the busiest other programs every 6 s; warnings beside the clock; the overlay's key, the player's mark; safe mode; the icon beside the clock.

**Does not do it (so the comparison is not complete):** the window; Simple, Dashboard and Graph looks, network speed and frame-time line on the bar; network use per program; the analysis of a session
(about 60 ms every 30 s after 4.5 hours of play, measured in the app); generated frames, PC latency and how Windows showed the frames (PresentMon); joining a session after a crash; an overlay of its own per game;
AMD / Intel graphics, AMD processors, other fans; the updater.

| File | What |
|---|---|
| `bar.cpp` | the window of the bar, the icon, the worker's rhythm, the settings |
| `sensors.h` | frames (a Windows trace of its own), graphics card, processor (PawnIO), fans |
| `session.h` | the recording and the warnings |
| `store.h` | JSON, zlib, SQLite (the copy in Windows) |
| `compare.py`, `start_test.bat` | the fair test |
| `check.cpp`, `check.py` | the C++ results against Lmonitor's own engine, with made-up readings |

`IntelMSR.bin` is not in git: it is the resource `LibreHardwareMonitor.Resources.PawnIo.IntelMSR.bin` of `third_party/LibreHardwareMonitorLib.dll`.
Build with Zig's compiler: `sh build.sh path/to/zig.exe`. Its own sessions and logs go to `data/` (not in git).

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
