#!/bin/sh
# build.sh   -> LmonitorSensors.exe, with the C# compiler that is part of Windows. The library lies in third_party/ (docs/BUILD.md).
cd "$(dirname "$0")" && MSYS_NO_PATHCONV=1 /c/Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe /nologo /optimize+ /platform:x64 /target:winexe /out:LmonitorSensors.exe /reference:..\\..\\third_party\\LibreHardwareMonitorLib.dll Helper.cs
