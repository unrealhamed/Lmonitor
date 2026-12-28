@echo off
rem Close Lmonitor first. Windows asks once for administrator. Then play: three beeps say that it is over.
powershell -NoProfile -Command "Start-Process -FilePath D:\App\Python312\python.exe -ArgumentList '\"%~dp0ab_test.py\"' -Verb RunAs"
