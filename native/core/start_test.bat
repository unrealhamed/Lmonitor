@echo off
rem Lmonitor 1.45 in work: the C++ core and the window from the source, on a copy of the settings and sessions (%LOCALAPPDATA% is not touched, nor the real data).
rem Close the installed Lmonitor first (right click on its icon, Exit). Windows asks once for administrator.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_test.ps1" %*
