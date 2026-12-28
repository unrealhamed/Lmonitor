#!/bin/sh
# build.sh ZIG.EXE   -> LmonitorBarSample.exe
cd "$(dirname "$0")" && "$1" c++ -target x86_64-windows-gnu -O2 -s -fno-exceptions -fno-rtti -municode -Wl,--subsystem,windows bar.cpp app.rc -o LmonitorBarSample.exe -lgdiplus -lgdi32 -luser32 -ladvapi32 -lpsapi -lshell32
