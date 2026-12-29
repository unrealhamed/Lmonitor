@echo off
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
set PY=python
if exist D:\App\Python312\python.exe set PY=D:\App\Python312\python.exe
%PY% tools\dev.py verify %*
if exist _verify\report\index.html start "" _verify\report\index.html
pause
