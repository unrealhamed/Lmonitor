@echo off
rem Close the game and Lmonitor first. Windows asks once for administrator; then hands off until the beep.
powershell -NoProfile -Command "Start-Process -FilePath D:\App\Python312\python.exe -ArgumentList '\"%~dp0starts_test.py\" \"%~1\" \"%~2\"' -Verb RunAs"
