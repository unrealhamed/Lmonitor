#!/bin/sh
# build.sh ZIG.EXE   -> LmonitorCore.exe
cd "$(dirname "$0")" && V=$(sed -n 's/^ *VERSION *= *"\([^"]*\)".*/\1/p' ../../lmonitor/engine/appinfo.py | head -1) && "$1" c++ "-DCORE_VERSION=\"$V\"" -target x86_64-windows-gnu -O2 -s -fno-exceptions -fno-rtti -municode -Wl,--subsystem,windows core.cpp app.rc -o LmonitorCore.exe -lgdiplus -lgdi32 -luser32 -ladvapi32 -lpsapi -lshell32 -lpowrprof -liphlpapi -lsetupapi
