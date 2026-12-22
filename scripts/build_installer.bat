@echo off
setlocal
cd /d "%~dp0.."
title Lmonitor - installer

rem ============================================================
rem  1) builds the Qt program (build_app.bat)   2) builds the installer
rem  3) signs it for the updater (tools\sign_release.py)
rem  Result:  _output\Lmonitor_Setup_<version>.exe  and  _output\lmonitor-update.json
rem  Both belong together: a release always gets the two files of the same build.
rem  The update is mandatory; for an optional one:  set LMONITOR_OPTIONAL=1
rem  Needs Inno Setup 6.3+  (https://jrsoftware.org/isdl.php)
rem ============================================================
for %%I in ("%~dp0..") do set "ROOT=%%~fI\"

set "ISCC="
if defined ISCC_PATH if exist "%ISCC_PATH%" set "ISCC=%ISCC_PATH%"
for %%R in ("%ProgramFiles(x86)%" "%ProgramFiles%" "%LocalAppData%\Programs") do (
    for /d %%D in ("%%~R\Inno Setup*") do (
        if not defined ISCC if exist "%%~D\ISCC.exe" set "ISCC=%%~D\ISCC.exe"
    )
)
if not defined ISCC where ISCC.exe >nul 2>&1 && set "ISCC=ISCC.exe"
rem installed in another folder (for example D:\App\InnoSetup6): ask Windows where
if not defined ISCC (
    for /f "tokens=2,*" %%A in ('reg query "HKLM\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1" /v InstallLocation 2^>nul ^| find "InstallLocation"') do (
        if exist "%%~B\ISCC.exe" set "ISCC=%%~B\ISCC.exe"
    )
)
if not defined ISCC (
    for /f "tokens=2,*" %%A in ('reg query "HKCU\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\Inno Setup 6_is1" /v InstallLocation 2^>nul ^| find "InstallLocation"') do (
        if exist "%%~B\ISCC.exe" set "ISCC=%%~B\ISCC.exe"
    )
)
if not defined ISCC (
    echo Inno Setup 6 was not found.
    echo Install it from https://jrsoftware.org/isdl.php and run this file again.
    echo If it is installed elsewhere, run:  set ISCC_PATH=full\path\to\ISCC.exe
    pause
    exit /b 1
)

call "%~dp0build_app.bat" nopause
if errorlevel 1 (
    echo Program build failed - installer not made.
    pause
    exit /b 1
)

set "PY=python"
%PY% --version >nul 2>&1 || set "PY=py -3"
for /f "usebackq delims=" %%V in (`%PY% tools\make_version.py lmonitor\engine\appinfo.py "%ROOT%_build_qt\version_info.txt"`) do set "VER=%%V"
if not defined VER set "VER=1.0.0"

rem the installer's pictures (Lmonitor's own look, one per display scale)
%PY% tools\make_installer_art.py
if errorlevel 1 (
    echo Installer pictures could not be made - installer not made.
    pause
    exit /b 1
)

rem only the installer of this version is replaced; older ones stay for testing
if exist "%ROOT%_output\Lmonitor_Setup_%VER%.exe" del /f /q "%ROOT%_output\Lmonitor_Setup_%VER%.exe"
"%ISCC%" /Qp "/DAppVersion=%VER%" "/DSourceDir=..\_build_qt\dist\Lmonitor" "%ROOT%installer\Lmonitor.iss"
if errorlevel 1 (
    echo Installer build failed. Send me the last lines above.
    pause
    exit /b 1
)
if not exist "%ROOT%_output\Lmonitor_Setup_%VER%.exe" (
    echo Installer file was not created.
    pause
    exit /b 1
)

rem the signed update file of exactly this installer (one of an older build would be refused by the app)
set "MAND=--mandatory"
if defined LMONITOR_OPTIONAL set "MAND="
%PY% tools\sign_release.py "%ROOT%_output\Lmonitor_Setup_%VER%.exe" %MAND%
if errorlevel 1 (
    if exist "%ROOT%_output\lmonitor-update.json" del /f /q "%ROOT%_output\lmonitor-update.json"
    echo The installer was made, but lmonitor-update.json was not: no release key on this PC?
    echo Do not publish this build without it.
    pause
    exit /b 1
)

echo.
echo Done. Your installer is here:
echo %ROOT%_output\Lmonitor_Setup_%VER%.exe
echo Attach this file to the release too:
echo %ROOT%_output\lmonitor-update.json
pause
exit /b 0
