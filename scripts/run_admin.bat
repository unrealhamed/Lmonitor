@echo off
rem Same as run_dev.bat but as administrator (needed for CPU temperature).
cd /d "%~dp0"
call run_dev.bat admin
