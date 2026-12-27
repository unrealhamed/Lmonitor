# Overlay bar in C++ (experiment, branch `cpp-overlay`)

A small program that shows the Simple bar with real readings, to compare its cost with the Python overlay. Not part of any release.

- `bar.cpp`: the bar, graphics card (NVIDIA), fans (ASUS), memory. `sensors.h`: FPS (a Windows trace session of its own) and the processor (PawnIO).
- `IntelMSR.bin` is not in git: it is the resource `LibreHardwareMonitor.Resources.PawnIo.IntelMSR.bin` of `third_party/LibreHardwareMonitorLib.dll`.
- Build (Zig's compiler): `zig c++ -target x86_64-windows-gnu -Oz -s -fno-exceptions -fno-rtti -municode bar.cpp -o LmonitorBarSample.exe -lgdiplus -lgdi32 -luser32 -ladvapi32 -lpsapi`
- Start = show, start again = close. `/log FILE` writes the readings and its own cost every second.
