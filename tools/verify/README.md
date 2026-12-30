# verify: one command that checks everything a program can check

    python tools/dev.py verify --quick     while working (about 2 minutes, never takes the screen)
    python tools/dev.py verify             before every report and every build (about 90 minutes, then two hours of soak)
    scripts\verify.bat                     the same with a double click; opens the report at the end

While somebody plays: `python tools/desk.py <program>` runs a test on a desktop of its own that is never shown (smoke, flows, upgrade, idle, phone cost); it takes neither the mouse nor the screen.

The report is `_verify/report/index.html`. Everything in `_verify/` stays on this PC (it holds a frozen copy of the user's own data).
The end is 0 only when every part ran and passed. Never make a limit softer to get there.

| Part | What it proves | File |
|---|---|---|
| build, core, unit | the core is built from this source; C++ and Python work out the same numbers; `tests/` | `run.py`, `native/core/check.py` |
| hardware | what sensors say is what comes out: NVIDIA, AMD, Intel, laptop, desktop, no sensors, fans at 0, very hot, a card that disappears (all SYNTHETIC) and a real game of this PC played back | `replay.py`, `hardware.py` |
| numbers, records, screen | the overlay says what went in, no old FPS; a session holds it; the bar really is on the display | `overlay.py` (`LmonitorCore.exe /replay /texts`) |
| phone, phonecost | the page on the phone in a browser (fa / en, dark / light, sizes, pairing, sealed messages, lost connection); what a connected phone costs this PC | `phone.py`, `tests/phone/` |
| android | the app on an emulator without a window: install, pair by QR (a picture in place of the camera), tabs, alerts while closed, the required update, "PC older", access taken away, public network, a VPN on the phone (`verify/vpn`, a tiny one made for this), looks, the cost for the PC. Needs the tools of `docs/BUILD.md`; `android.py battery` and `film.py` only by name | `android.py`, `droid.py`, `film.py` |
| pictures | every page, fa / en, light / dark, 1920 / 1280, against the approved pictures: every text with its place, size and colour exactly, the rest pixel by pixel (at most 20; the comparison tests itself) | `stage.py`, `pictures.py` |
| settings, flows | every setting; open, look change, made small, back to the same page, dragging | `tests/ui_smoke/smoke.py`, `flows.py` |
| clock, window | the card's clock after the window; what opening the window costs, against 1.44.0 | `perf.py` |
| smooth, idle | no page of the window stutters; nothing works while nothing is seen | `smooth.py` |
| cooling | a whole cooling test in the real window: load, standstill, cool-down, saved result; stopped by hand (the card's readings real, the processor's made up) | `cooling.py` |
| beside, full | **zero effect on the game**: average FPS, 1% low, frame times and evenness stay inside what they differ by without Lmonitor; every look, recording on / off, the window left open behind the game; the card with room (60 FPS) and full. Also Windows' work, clock and memory against 1.44.0 | `effect.py`, `native/core/sim_test.py` |
| upgrade | settings, sessions and history of 1.44.0 survive, forwards and back; slow, lost and wrong downloads | `upgrade.py` |
| soak | two hours: no growth of memory or handles, no crash, clean logs | `soak.py` |

First time on a PC: `pictures.py freeze` (copies this PC's Lmonitor data once), then `pictures.py base FOLDER` with the source whose look is approved.
After an approved change of the look: `pictures.py base .` - only then.
