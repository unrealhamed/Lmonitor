# LmonitorCore: the always-on part of Lmonitor 1.45 (C++)

The icon beside the clock, the overlay bar, the sensors, FPS, the recording of every game and the warnings, without Python and Qt. The window
(`Lmonitor.exe --window`, Python + QML) is started by it and leaves the memory completely when it is closed (`lmonitor/core.py`). In work on the branch `v1.45`.

- Both share `%APPDATA%\Lmonitor`: `settings.json` (the window writes it; the core only while no window is open), `sessions.db`, `core_alerts.json`.
- The core writes down raw sessions; `lmonitor/engine/coresessions.py` works them out with the app's own code when the window sees them.
- A window that is made small ends after 3 s and writes `core_back.json`; the core shows an empty minimized window for its button in the taskbar and opens it with `--back` (event `Small`). Why: a window
  that has drawn and waits unseen keeps its Direct3D device, and NVIDIA's driver then keeps the next game at a low clock.
- Named events (`Local\Lmonitor...`): `Key`, `Look`, `Place` (`core_place.json`), `Show`, `Slow`, `Quit` for the window; `Open`, `Forget`, `End` for the core. While the window watches a program for the person: the mutex `Local\LmonitorWatch<pid>`. Mutexes: `LmonitorOverlay` (the core or the app without one), `Local\LmonitorWindow`.
- Mapping `Local\LmonitorRead` (4 doubles: time, °C, W, MHz of the processor): the core writes it after each reading, the window reads it (`lmonitor/core.py processor()`) and opens the sensor library only when a page needs more.

All looks are there (Simple, Custom, the strip, Dashboard, Graph), with a game's own settings, the key of the next look, dragging and the slide in and out. Outside a game lines and rings move with the screen's own beat, 60 pictures a second at most; over a game everything steps together once a second.

`python tools/dev.py verify` checks the core with played-back readings (`/replay`, `/texts`, `/name`; `tools/verify/overlay.py`).

It also counts the internet traffic (`netmeter.db`), warns about a worn battery, rests while the screen is off, and a session goes on when Lmonitor itself was closed for less than five minutes (`core_last.bin`).
Rare jobs are done by the app's own code without a window (`Lmonitor.exe --job`, `lmonitor/jobs.py`): the signed update check, the daily check of the PC, the reminder of the cooling test; the core starts it three minutes after itself and every three hours, never while a game runs or a window is open, and tells what it found (`core_news.json`).
A mandatory update: the overlays go and the window opens; only the window checks the signature and installs.

**Other hardware:** the core reads NVIDIA cards (NVML), Intel processors and ASUS laptops' fans itself. For everything else it starts `LmonitorSensors.exe` (`native/helper`, C#): the
app's own sensor library with the app's own rules, only for the missing parts and only while they are wanted; it ends with the core. Tried here with NVIDIA through it (`/helper`), **not** on an AMD or Intel card or an AMD processor.
**Frames:** FPS is the core's own (Windows' trace). While a game is recorded PresentMon runs beside it for generated frames, the PC latency and how Windows shows the game; where it gets nothing for a minute it is ended.
**To the screen** (`present.h`): DirectComposition with a flip swap chain on Windows' software driver (35 MB; with the card's driver 85 MB: `/hard`); `UpdateLayeredWindow` (`/old`) only where that fails. The way does not matter for a game; **when** the pictures come does: on a display with a variable refresh rate (G-SYNC, FreeSync) a picture now and then shows a frame of the game too early or late (60 even FPS that look laggy). A picture with every beat of the display, a single pixel when nothing changed (`pace`, `BEAT`, `stream` in `core.cpp`), brings that to 0 % with a stand-in game (`screen_test.py`; 4 - 12 % before, 3 - 5 % in 1.44.0), but beside the real God of War it kept Windows' `dwm.exe` at 19 % of a core (1 % without it) and the user saw the game drop frames. So over a game every look, also the dashboard and the graphs, changes all it shows together, once a second, and sends nothing in between (`Scene::calm`); lines and rings slide only outside a game. `/stream` brings the old way back for a test. So over a game the once-a-second picture waits for the display's next frame (`Refresh`, asked from Windows' kernel) and both overlays go out together: of 100 pictures at any moment 14 disturb a frame of the stand-in game, at that moment 1 or 2 (2026-12-30). Those are counted with the moment each frame really came to the screen (`shown()` in `sim_test.py`): Windows' own answer, asked once a frame, called 2 - 5 % of the frames uneven without any overlay, half of them "shown" before they were made.

**On the phone** (`phone.h`): off by default. Off: no thread, no port. On without a phone: one thread that sleeps. The page and its scripts are inside the exe. Everything on `/api` is sealed (XSalsa20-Poly1305)
with a key only that phone and the PC have; the first key travels in the QR code, never over the network. The number of each message only rises, so a copied message does nothing. The address in `Host` must be the PC's own.
**Trade-off, on purpose:** the page itself comes over plain HTTP, because phones accept no certificate of a PC at home without warnings. Somebody inside the same Wi-Fi could change the page on its way. It is meant for a home Wi-Fi and
closes itself on networks Windows calls public. While it starts, `phone_state.json` says `start` and the step it is busy with; the window never waits longer than 25 s for it (`phonelink.py`, `why`). Files shared with the window: `phone_state.json`, `phones.json`, `phone_ask.json` (event `Phone`), `phone_wish.json` (event `Wish`), `phone_map.json`, `phone_last.json`.

| File | What |
|---|---|
| `core.cpp` | the program: icon, key, window, the worker's rhythm, tests' switches |
| `draw.h` | how an overlay is drawn: shapes once, only changed texts, lines that slide, rings that glide |
| `looks.h` | the settings of the overlays and what stands where in each look |
| `change.h` | the keys while no window is open: on / off, the next look, written into `settings.json` |
| `sensors.h` | frames (a Windows trace of its own), graphics card, processor (PawnIO), fans |
| `session.h` | the recording and the warnings |
| `present.h` | the finished picture to the screen |
| `helpers.h` | LmonitorSensors.exe and PresentMon.exe beside the core |
| `store.h` | JSON, zlib, SQLite (the copy in Windows) |
| `menu.h` | the menu of the icon beside the clock, in the app's own look |
| `phone.h`, `phone/`, `nacl/` | "Lmonitor on your phone": a small HTTP server for the home network, the page, TweetNaCl |
| `check.cpp`, `check.py` | the C++ results against Lmonitor's own engine, with made-up readings |
| `compare.py`, `start_test.bat` | the fair test of 2026-12-29 (with the sample of commit d43e6ad) |

`IntelMSR.bin` is not in git: it is the resource `LibreHardwareMonitor.Resources.PawnIo.IntelMSR.bin` of `third_party/LibreHardwareMonitorLib.dll`.
`native/helper/build.sh` builds the helper with the C# compiler that is part of Windows. Build the core with Zig's compiler: `sh build.sh path/to/zig.exe` (the version comes from `AppInfo.VERSION`).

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
