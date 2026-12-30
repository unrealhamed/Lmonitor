# Third-party software

Lmonitor uses the following projects. **Their files are not stored in this repository.** The build scripts expect some of them in the `third_party` folder (see `docs/BUILD.md`), and the installer and the program bundle them. Licenses below were read from each project's GitHub page when this package was prepared; always check the project's own `LICENSE` before you redistribute.

| Project | Used for | License | Status |
|---|---|---|---|
| [LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (`LibreHardwareMonitorLib.dll`) | hardware sensors | MPL-2.0 (stated on its GitHub page) | verified on the project page |
| [PresentMon](https://github.com/GameTechDev/PresentMon) (`PresentMon.exe`) | FPS capture | MIT, "Copyright (C) 2017-2024 Intel Corporation" (stated on its GitHub page); the MIT notice must be included when redistributing | verified on the project page |
| [PawnIO](https://github.com/namazso/PawnIO) driver and [PawnIO.Setup](https://github.com/namazso/PawnIO.Setup) installer (`PawnIO_setup.exe`) | driver for CPU temperature / power | The driver repository states GPL-2.0 (or later) with a special exception for programs that talk to it only through its device IO control interface. The PawnIO.Setup repository has no license file; its author allows redistributing the setup file as long as it is **unmodified** ([answer of 2026-11-30](https://github.com/namazso/PawnIO.Setup/issues/13)), also inside another program's public installer. | verified: the bundled file is the official 2.2.0 release (SHA-256 `1F519A22E47187F70A1379A48CA604981C4FCF694F4E65B734AAA74A9FBA3032`, signed by namazso). Never change it. The build script checks this SHA-256 and stops when it differs. It downloads the file from the official repository instead of storing it in git |
| [HidSharp](https://github.com/IntergatedCircuits/HidSharp) (`HidSharp.dll`) | companion of LibreHardwareMonitorLib | Apache-2.0 | verified in its License.txt; the text is installed |
| System.Memory, System.Buffers, System.Numerics.Vectors, System.Runtime.CompilerServices.Unsafe, System.Threading.Tasks.Extensions (DLLs) | companions of LibreHardwareMonitorLib | MIT ([.NET](https://github.com/dotnet/runtime)) | the text is installed |
| PySide6, Shiboken6 and Qt 6.12.0 | Qt interface | LGPL-3.0 (used under it; also offered as GPL / commercial) | stated in the package; unchanged, separate and replaceable DLL files, LGPL and GPL texts installed, source links in `docs/licenses/NOTICES.txt`. Only LGPL modules are in the build (no Qt Quick 3D or Qt Shader Tools, which are GPL only) |
| psutil, nvidia-ml-py (BSD), pythonnet, clr_loader, cffi (MIT), pycparser (BSD), certifi (MPL-2.0), PyInstaller's starter (GPL with an exception for built programs), Python (PSF) | Python and its libraries | see the left column | the texts come from the installed packages and are installed |
| [Vazirmatn](https://github.com/rastikerdar/vazirmatn) (two woff2 subsets) | the Persian page of the website | OFL-1.1 | text in `docs/assets/fonts/OFL.txt`; not in the installer |
| [TweetNaCl](https://tweetnacl.cr.yp.to/) (`native/core/nacl`) and [TweetNaCl.js](https://github.com/dchest/tweetnacl-js) (`native/core/phone/nacl.js`) | encryption between the PC and the phone page (XSalsa20-Poly1305) | public domain / Unlicense | unchanged copies; inside `LmonitorCore.exe` |
| [ZXing](https://github.com/zxing/zxing) core, [CameraX](https://developer.android.com/jetpack/androidx/releases/camera) and the other AndroidX libraries, the Kotlin standard library | only in the app for Android (`Lmonitor.apk`): the camera and reading the QR code | Apache-2.0 | unchanged, fetched by Gradle; the text is installed |
| Pillow | only to make the logo files and the website's pictures | MIT-CMU | not in the installer |

## What this means for you (the project owner)
- Keep this file and a `LICENSE` file in the repository.
- When you publish an installer that contains these files, include their license texts (for example in a `licenses` folder inside the installer) and mention them in the release notes. From 1.40.0 the build puts them in the `licenses` folder (`tools/collect_licenses.py`, `docs/licenses/NOTICES.txt`).
- If you are unsure about a file, remove it from the release and let users download it from the original project.
