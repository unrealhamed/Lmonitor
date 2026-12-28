@echo off
rem Nobody has to play. Close Lmonitor and games first, say Yes to Windows, then leave the mouse and the keyboard alone for about 5 minutes. One beep = over.
powershell -NoProfile -Command "Start-Process -FilePath D:\App\Python312\python.exe -ArgumentList '\"%~dp0lag_test.py\"' -Verb RunAs"
