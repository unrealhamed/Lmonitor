@echo off
setlocal
cd /d "%~dp0.."
title Lmonitor (Qt) - build

rem ============================================================
rem  Builds the Qt version (folder version) into  _build_qt\dist\Lmonitor\
rem  Everything generated goes into _build_qt\ - the source stays clean.
rem  Needs the sensor DLLs, PresentMon and PawnIO in third_party\.
rem ============================================================
for %%I in ("%~dp0..") do set "ROOT=%%~fI\"
set "BUILD=%ROOT%_build_qt"

set "PY=python"
%PY% --version >nul 2>&1
if errorlevel 1 (
    set "PY=py -3"
    %PY% --version >nul 2>&1
    if errorlevel 1 (
        echo Python was not found. Install Python 64-bit and tick "Add to PATH".
        pause
        exit /b 1
    )
)

rem --- PawnIO installer: downloaded once here, then bundled with the program
if not exist "third_party\PawnIO_setup.exe" (
    if not exist "third_party" mkdir "third_party"
    echo Downloading the official PawnIO installer...
    powershell -NoProfile -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri 'https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe' -OutFile 'third_party\PawnIO_setup.exe'"
)
if not exist "third_party\PawnIO_setup.exe" (
    echo.
    echo Could not download PawnIO_setup.exe.
    echo Download it by hand from this link and put it in the third_party folder:
    echo https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe
    if not "%1"=="nopause" pause
    exit /b 1
)

rem only the official, unmodified file may go into the installer (its author's condition, docs\THIRD_PARTY.md)
set "PAWNIO_SHA=1F519A22E47187F70A1379A48CA604981C4FCF694F4E65B734AAA74A9FBA3032"
powershell -NoProfile -Command "if ((Get-FileHash -LiteralPath 'third_party\PawnIO_setup.exe' -Algorithm SHA256).Hash -ne '%PAWNIO_SHA%') { exit 1 }"
if errorlevel 1 (
    echo.
    echo third_party\PawnIO_setup.exe is not the official 2.2.0 file. Delete it and run again to download it.
    if not "%1"=="nopause" pause
    exit /b 1
)

set "MISSING="
for %%F in (lmonitor\engine\__init__.py lmonitor\engine\appinfo.py lmonitor\qt\__main__.py lmonitor\qt\qml\Main.qml tools\make_version.py assets\Lmonitor.ico third_party\LibreHardwareMonitorLib.dll third_party\HidSharp.dll third_party\System.Memory.dll third_party\System.Buffers.dll third_party\System.Numerics.Vectors.dll third_party\System.Runtime.CompilerServices.Unsafe.dll third_party\System.Threading.Tasks.Extensions.dll third_party\PresentMon.exe third_party\PawnIO_setup.exe) do (
    if not exist "%%F" (
        echo Missing file: %%F
        set "MISSING=1"
    )
)
if defined MISSING (
    echo.
    echo Put the files listed above in their folders and run again. See docs\BUILD.md
    if not "%1"=="nopause" pause
    exit /b 1
)

echo Checking Python libraries...
rem PySide6-Essentials holds every Qt part Lmonitor uses (the full PySide6 adds ~200 MB
rem of add-ons it never loads). Already installed = no download.
rem the exact versions Lmonitor was tested with (requirements-build.txt): the same source gives the same program
%PY% -m pip install --quiet -r requirements-build.txt
if errorlevel 1 (
    echo pip failed - check your internet connection.
    if not "%1"=="nopause" pause
    exit /b 1
)

rem a running copy (or its PresentMon helper) locks the old build folder
rem (LMONITOR_BESIDE=1: the installed copy, in a folder of its own, stays open)
if not "%LMONITOR_BESIDE%"=="1" taskkill /F /IM LmonitorCore.exe >nul 2>&1
if not "%LMONITOR_BESIDE%"=="1" taskkill /F /IM Lmonitor.exe >nul 2>&1
if not "%LMONITOR_BESIDE%"=="1" taskkill /F /IM PresentMon.exe >nul 2>&1
timeout /t 2 /nobreak >nul
if exist "%BUILD%" rmdir /s /q "%BUILD%"
if exist "%BUILD%" (
    echo.
    echo Could not delete the old build folder: %BUILD%
    echo Lmonitor or PresentMon is still running. Exit it from the tray icon,
    echo or open this window as Administrator ^(right-click, Run as administrator^), then run again.
    if not "%1"=="nopause" pause
    exit /b 1
)
mkdir "%BUILD%"
%PY% tools\make_version.py lmonitor\engine\appinfo.py "%BUILD%\version_info.txt"
if errorlevel 1 (
    echo Could not create the version info.
    if not "%1"=="nopause" pause
    exit /b 1
)

echo Building. This takes a few minutes...
rem PyInstaller looks for missing libraries along the PATH: only Python's own and Windows' folders, so no file of another program comes in
set "PATHKEEP=%PATH%"
for /f "delims=" %%P in ('%PY% -c "import sys; print(sys.base_prefix)"') do set "PYHOME=%%P"
set "PATH=%PYHOME%;%PYHOME%\Scripts;%SystemRoot%\System32;%SystemRoot%;%LocalAppData%\Programs\Python\Launcher"
%PY% -m PyInstaller --noconfirm --clean --onedir --noconsole --uac-admin ^
 --name Lmonitor --icon "%ROOT%assets\Lmonitor.ico" --version-file "%BUILD%\version_info.txt" ^
 --distpath "%BUILD%\dist" --workpath "%BUILD%\work" --specpath "%BUILD%" ^
 --paths "%ROOT%." ^
 --hidden-import PySide6.QtWidgets --hidden-import PySide6.QtQml --hidden-import PySide6.QtQuick --exclude-module tkinter --exclude-module setuptools --exclude-module _distutils_hack --exclude-module packaging ^
 --add-data "%ROOT%lmonitor\qt\qml;lmonitor\qt\qml" --add-data "%ROOT%assets\Lmonitor.ico;." --add-data "%ROOT%assets\tray_dark.ico;." --add-data "%ROOT%assets\tray_light.ico;." --add-data "%ROOT%lmonitor\data;lmonitor\data" --hidden-import lmonitor.hardware.hardware_layout --hidden-import certifi --collect-data certifi --hidden-import lmonitor.launcher --hidden-import lmonitor.jobs ^
 --add-binary "%ROOT%third_party\LibreHardwareMonitorLib.dll;." --add-binary "%ROOT%third_party\HidSharp.dll;." ^
 --add-binary "%ROOT%third_party\System.Memory.dll;." --add-binary "%ROOT%third_party\System.Buffers.dll;." ^
 --add-binary "%ROOT%third_party\System.Numerics.Vectors.dll;." --add-binary "%ROOT%third_party\System.Runtime.CompilerServices.Unsafe.dll;." ^
 --add-binary "%ROOT%third_party\System.Threading.Tasks.Extensions.dll;." ^
 --add-binary "%ROOT%third_party\PresentMon.exe;." ^
 "%ROOT%lmonitor\qt\__main__.py"
if errorlevel 1 goto :failed
set "PATH=%PATHKEEP%"
if not exist "%BUILD%\dist\Lmonitor\Lmonitor.exe" goto :failed
%PY% tools\trim_build.py "%BUILD%\dist\Lmonitor"
if errorlevel 1 goto :failed
rem the part that is always on (C++) and its sensor helper, beside Lmonitor.exe
%PY% tools\build_core.py "%BUILD%\dist\Lmonitor"
if errorlevel 1 goto :failed
rem the app for Android, which the PC gives to the phone itself. Without the Android tools or the key of the app: a build without it
%PY% tools\build_app.py release --if-ready --out "%BUILD%\dist\Lmonitor\Lmonitor.apk"
if errorlevel 1 goto :failed
rem the license texts of the projects inside
%PY% tools\collect_licenses.py "%BUILD%\dist\Lmonitor\licenses"
if errorlevel 1 goto :failed

echo.
echo Done. Your program is here:
echo %BUILD%\dist\Lmonitor\Lmonitor.exe
echo Test it: double-click it (it asks for administrator rights).
if not "%1"=="nopause" pause
exit /b 0

:failed
echo.
echo Build failed. Send me the last lines above.
if not "%1"=="nopause" pause
exit /b 1
