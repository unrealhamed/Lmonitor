# Building Lmonitor (program and installer)

Everything here is for **Windows 10 / 11, 64-bit**. The author builds every release with these scripts on one PC (see "Status" at the end).

## 1. What you need

| Thing | Where from |
|---|---|
| Python 3, 64-bit, added to PATH | https://www.python.org/downloads/ |
| Python libraries | the build scripts install them (`pip`) |
| **Inno Setup 6.7+** (only for the installer) | https://jrsoftware.org/isdl.php |
| **Sensor files** (below) | put them in the `third_party` folder |

### Sensor files (not stored in this repository)
These third-party files are **not** in the repository (see `docs/THIRD_PARTY.md`). Make a folder named `third_party` in the project's main folder and put them there:

```
LibreHardwareMonitorLib.dll
HidSharp.dll
System.Memory.dll
System.Buffers.dll
System.Numerics.Vectors.dll
System.Runtime.CompilerServices.Unsafe.dll
System.Threading.Tasks.Extensions.dll
PresentMon.exe
PawnIO_setup.exe        <- the build script downloads this one for you
```

- `LibreHardwareMonitorLib.dll` and its companion DLLs come from [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (the library is also published as the *LibreHardwareMonitorLib* NuGet package). The releases are built with version 0.9.6; keep the version you tested with.
- `PresentMon.exe` comes from [PresentMon](https://github.com/GameTechDev/PresentMon) (releases page). **Unverified:** the exact release file name and version the author used.
- `PawnIO_setup.exe` is the official installer from `https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe`; the scripts download it if it is missing.

These files are listed in `.gitignore`, so Git never uploads them by mistake.

### The C++ part (since 1.45.0)
`tools/build_core.py` builds `LmonitorCore.exe` (`native/core`) and `LmonitorSensors.exe` (`native/helper`); `scripts/build_app.bat` calls it. It needs Zig's compiler (`python -m pip install ziglang`, or the path of `zig.exe` in `LMONITOR_ZIG`) and `native/core/IntelMSR.bin` (see `native/core/README.md`). The helper is built with the C# compiler that is part of Windows.

### The app for Android (since 1.45.0)
`tools/build_app.py` builds `Lmonitor.apk` from `android/` (Kotlin) and `native/core/phone` (its screens, the same files as the page in the browser), always with the version of the desktop app; `scripts/build_app.bat` puts it beside `LmonitorCore.exe`, which gives it to the phone.
It needs one folder with `jdk` (17), `gradle` (8.13) and `sdk` (platform 36, build-tools 36) in it, named by `LMONITOR_ANDROID`, and a signing key: `lmonitor-android.jks` + `lmonitor-android.properties` (`file`, `alias`, `password`) in `%USERPROFILE%\.lmonitor`. The key never goes into the repository. An app signed with another key cannot update the released one: Android refuses it.
Without the tools or the key the build goes on and has no app for the phone in it.

## 2. Run from source (no build)

```bat
python -m pip install -r requirements.txt
python -m lmonitor.qt          :: Qt interface (open the prompt as Administrator for CPU temperature)
```

## 3. Build the program

Double-click `scripts/build_app.bat`. It checks the files, installs the exact library versions of `requirements-build.txt`, and builds with PyInstaller into:

```
_build_qt\dist\Lmonitor\Lmonitor.exe
```

Keep the **whole** `Lmonitor` folder; the exe needs the files next to it. If an old copy of Lmonitor is still running (or its `PresentMon.exe`), the script tries to close it; if Windows refuses, exit Lmonitor from its tray icon or run the prompt as Administrator.

### The program without Python (released since 1.47.0)

`python tools/pack_window.py` builds the whole program with the window in C++ (`native/window`) into `_build_cpp/dist/Lmonitor`. It needs Qt 6.12 for LLVM-MinGW with its compiler (the folder in `LMONITOR_QT`), and Zig and `third_party` as above; Python only runs the build. Its installer:

```bat
ISCC /DNative /DAppVersion=<version> /DSourceDir=..\_build_cpp\dist\Lmonitor installer\Lmonitor.iss
```

## 4. Build the installer

Install Inno Setup 6.7+, then double-click `scripts/build_installer.bat`. It runs `scripts/build_app.bat`, reads the version from `lmonitor/engine/appinfo.py` (`AppInfo.VERSION`) and creates:

```
_output\Lmonitor_Setup_<version>.exe
_output\lmonitor-update.json      <- the signed update file of exactly this installer
_output\Lmonitor <version>\       <- both, the app for Android and the release text together (tools/gather.py)
```

The update file needs the release key, which only the author has. Without it the installer is still made, but the script says that the update file is missing.

Upload both files to **GitHub Releases** (see `docs/RELEASING.md`), not to the repository.

The installer keeps the same `AppId` as older versions, so it updates an existing installation. It never writes to `%APPDATA%\Lmonitor`; on uninstall it asks whether to delete your settings (default: keep).

## Status
- 1.47.0 was built with `tools/pack_window.py` and the installer command below it (Qt 6.12, Zig), then signed with `tools/sign_release.py`. 1.45.0 was built with the scripts of sections 3 and 4 (Python 3.12, PySide6 6.12.0, PyInstaller 6.22.3).
- They were built on one PC only; a build on another PC is not verified.
- The build scripts do not run the tests. `python tools/dev.py release` runs the chosen tests first, then builds and signs.
