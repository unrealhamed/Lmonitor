@echo off
rem The fair test: open Lmonitor first, then this file, then play. Windows asks once for administrator (the C++ program needs it, as Lmonitor does).
cd /d "%~dp0"
if not exist data mkdir data
powershell -NoProfile -Command "Start-Process -FilePath '%~dp0LmonitorBarSample.exe' -ArgumentList '/y 60 /log \"%~dp0data\cpp.log\"' -Verb RunAs"
D:\App\Python312\python.exe compare.py watch
