# Lmonitor

**An overlay and system monitor for Windows - with your own PC drawn on the Home page.**

[English](#english) · [فارسی](#فارسی) · [Download](https://github.com/unrealhamed/Lmonitor/releases) · [Report a bug](https://github.com/unrealhamed/Lmonitor/issues/new?template=bug_report.md) · [Request a feature](https://github.com/unrealhamed/Lmonitor/issues/new?template=feature_request.md)

<p align="center"><img src="docs/screenshots/intro-desktop.gif" width="640" alt="The start animation of a desktop PC: the Lmonitor logo, the brand, the case lands, powers on with its RGB, the glass sweeps, the parts come in from apart and it lands on Home with its live numbers"></p>

---

<a id="english"></a>
## English

Lmonitor shows your system over your games and gives you a full window for the details:
- **Overlay:** a small click-through bar over your game with FPS, 1% lows, CPU / GPU / RAM load, temperatures, power, clocks, network speed and **fan speeds** - or the **Card**: one fixed vertical card with FPS, CPU, GPU and RAM.
- **Graph overlay:** live charts in a gaming HUD style.
- **Home:** your own **laptop or desktop PC drawn**, every part with its live numbers.
- **More in the window:** charts, game sessions with reports, a PC check and safe cleanup tools.

It is built to stay out of your game's way.

> **Status: v1.40.3.** Tested by the author on one Windows 11 laptop (NVIDIA RTX 4070 Laptop GPU + Intel Core i7-12700H). The desktop PC pictures use simulated desktop hardware; AMD and Intel graphics, other laptops and desktop PCs were only checked with simulated hardware. Some sensors may show `n/a` on other hardware. Bug reports are welcome.

### What's new

- **A new look (1.40.0):** soft glass panels, a grouped sidebar, a Back button and Ctrl+K page search, Light / Dark / Like Windows, six accent colors with their own character (cobalt, lavender, blush, terracotta, mint, petrol) and *Reduce transparency*. Personalize is now **Settings**.
- **Home (1.40.0):** your laptop's cooler drawn with its fin stacks, plates and heat pipes; every part, the cooler too, opens with a click. The CPU and the graphics card show the speed of their own fan.
- **Your own chart (1.40.0):** on Graphs, add or hide temperature, usage, power, FPS, network and fan lines; each unit gets its own scale; the chart and range are remembered.
- **Hardware, part by part (1.40.0):** every detected part with its live readings; a click opens its facts and shows it on the drawing.
- **Network usage you can read (1.40.0):** a list of days; a day shows its total, its four parts and its programs; a part opens its hours (AM / PM).
- **FPS that keeps up (1.40.0):** the overlay follows every frame, the charts glide, and every real change of FPS, Avg, 1% low and frame time is shown with the next reading (10 a second), then stands for about half a second so you can read it. 1% low is the FPS that 99 % of the newest frames reach. When PresentMon gets no frames from Windows, Lmonitor reads them directly.
- **Overlays (1.40.0):** the preview also works while an overlay is off; what the bar shows is grouped by part; nine places on the screen, or drag it in the preview.
- **Safer (1.40.0):** a damaged settings file no longer loses your settings, updates are checked before they run, readings that stop show `--` instead of the last number, and a drawing that is only an estimate says so.
- **A new overlay design: Card (1.31.0):** *Overlay > Design > Card*: a tile per group - a big FPS number with its frame time and frame-time line, rings for CPU / GPU load and temperature, RAM with its ring. The same live numbers and warning colors as the bar; the classic bar stays the default.
- **GPU hot spot (1.30.0):** the hottest point of the graphics chip next to the GPU temperature in the overlays, Graphs, Your PC and the dashboard, when the card reports it.
- **Why is my PC slow? (1.29.0):** PC check (and the tray menu) watches your PC for a few seconds and says what slows it down right now - busy programs by name, Windows' own background work (virus scan, updates, indexing), heat limits, battery saver - in plain words with what you can do.
- **New logo, signed updates (1.28.1):** every update is checked against a digital signature before it runs. A release can be marked as required.
- Full lists: [1.40.2](docs/RELEASE_NOTES_v1.40.2.md) · [1.40.1](docs/RELEASE_NOTES_v1.40.1.md) · [1.40.0](docs/RELEASE_NOTES_v1.40.0.md) · [1.31.0](docs/RELEASE_NOTES_v1.31.0.md) · [1.30.0](docs/RELEASE_NOTES_v1.30.0.md) · [1.29.0](docs/RELEASE_NOTES_v1.29.0.md) · [1.28.2](docs/RELEASE_NOTES_v1.28.2.md) · [1.28.1](docs/RELEASE_NOTES_v1.28.1.md) · [1.28.0](docs/RELEASE_NOTES_v1.28.0.md).

### Screenshots

| Laptop | A part opened (graphics) |
|---|---|
| ![Home page: the laptop drawn with its two fans, heat pipes, CPU, GPU, memory, NVMe drive and battery, each with its number, and the live panel on the right](docs/screenshots/home-laptop.png) | ![The laptop's graphics chip opened: the cooler and the board apart, each layer with its numbers, the details in the side panel](docs/screenshots/laptop-part-open.png) |

| Desktop PC (simulated hardware) | A part opened (graphics card) |
|---|---|
| ![Home page: a desktop PC built around the motherboard, with the CPU, RAM, NVMe drive, graphics card, case fans, drives and power supply](docs/screenshots/home-desktop.png) | ![The graphics card opened: its fans, heatsink, chip, video memory and power](docs/screenshots/desktop-part-open.png) |

<p align="center"><img src="docs/screenshots/intro-laptop.gif" width="640" alt="The start animation of a laptop: the logo, the brand, the laptop comes in, opens and powers on, then lands on Home"></p>

| Light mode | Settings |
|---|---|
| ![Home in light mode](docs/screenshots/home-laptop-light.png) | ![Settings: language, start page, light or dark, accent colors, transparency, interface size, animations](docs/screenshots/settings.png) |

<p align="center"><img src="docs/screenshots/overlay-bar.png" alt="The overlay bar: FPS, average, 1% low and frame time, GPU, CPU, RAM, network, every fan and the frame-time line"></p>

| The Card | The graph overlay |
|---|---|
| <img src="docs/screenshots/overlay-card.png" width="302" alt="The Card overlay: FPS, frame time and its line; CPU, GPU and RAM with small rings"> | <img src="docs/screenshots/graph-overlay-hud.png" width="200" alt="Graph overlay: FPS, frame time, GPU temperature with the hot spot, CPU usage and the fans"> |

| Graphs (real time) | Hardware |
|---|---|
| ![Graphs: temperatures, usage and FPS, each unit on its own scale](docs/screenshots/graphs.png) | ![Hardware: every part with its live readings, and the warnings you can switch off one by one](docs/screenshots/hardware.png) |

| Network usage (sample data) | Sessions (sample data) |
|---|---|
| ![Network usage: the days, the parts of the chosen day, its hours and its programs](docs/screenshots/network-usage.png) | ![Sessions: the list of games, the report of a session with its chart, what was noticed and what would likely help](docs/screenshots/sessions.png) |

| Overlay | Graph overlay |
|---|---|
| ![Overlay page: the preview, design, density and place on the screen](docs/screenshots/overlay-settings.png) | ![Graph overlay page: the preview, the charts to show, style, color and size](docs/screenshots/graph-overlay.png) |

<p align="center"><img src="docs/screenshots/pc-check.png" width="660" alt="PC check: is something slowing your PC right now, and the full scan"></p>

CPU temperature, CPU power and FPS in these pictures are sample values (they were taken without administrator rights and without a game).

### Download and install

1. Open the [**Releases**](https://github.com/unrealhamed/Lmonitor/releases) page and download `Lmonitor_Setup_x.y.z.exe` from the newest release.
2. Run it and follow the wizard. Keep **Install the PawnIO driver** ticked: it installs the sensor driver that CPU temperature and power need on many CPUs (the box is only shown when PawnIO is not installed yet).
3. Start **Lmonitor**. Windows asks for administrator rights (needed to read the sensors) - choose *Yes*.
4. **Updating:** Lmonitor tells you when a new version is out (*Install now* or *Later*); or download the newest installer and run it over the old version. Your settings and game history are kept.
5. Uninstall from *Settings > Apps*. The uninstaller asks whether to delete your settings and game history (default: keep them).

> The installer is not code-signed, so Windows SmartScreen or your antivirus may show a warning. Choose *More info > Run anyway* only if you trust the download source (this repository's Releases page). Updates downloaded by Lmonitor itself are checked against a digital signature and the installer's SHA-256 before they run.

### Home: "Your PC"

- **Your PC, drawn:**
  - **Laptop:** fans, heat pipes, CPU, GPU, RAM, NVMe drive and battery, laid out like your model's cooling (one, two or three fans; under the drawing it says how sure that is).
  - **Desktop PC:** built around the motherboard - CPU, memory slots, M.2 drives and graphics card on it, the case fans the board reports, the drives and power supply below.
  - Each part shows its live numbers.
- **Click a part** to look inside: its details, a live chart and a plain tip (for example "2 empty slots: you can add RAM later").
  - A drive also lists its **partitions**.
  - The battery shows charge, rate, capacities, health and cycles, as far as the battery reports them - *Not reported* instead of a made-up 0.
- **Live usage** on the right: GPU and CPU cards with a live chart, RAM, storage, disk read / write, network (click it for the usage history) and the last game session.
- **Fans, honestly:** a fan is drawn once its channel has shown a speed; a header that never turned is a dashed mount with "?". The same fan read through two chips counts once. With no channels reported, no fans are drawn.
- **Start animation** (Settings): the Lmonitor logo, your PC's brand and what was detected, then the PC comes in and lands on Home. A click or a key skips it.
- The classic Home (welcome card, Smart insights, performance chart) is still available: the *Classic* tab of Home, or *Settings > Open with*.

### What the overlay can show

| Group | Items |
|---|---|
| **FPS** | FPS, average, 1% low, frametime, live frametime graph |
| **GPU** | usage, temperature, power, clock, VRAM used/total |
| **CPU** | usage, temperature, power, clock |
| **RAM** | usage %, used / total, swap |
| **NET** | download and upload speed (MB/s or Mbps) |
| **FAN** | every fan the PC reports, each with its name and speed (`--` when its sensor gives nothing) |

Every item can be switched on or off; *Density* presets (Compact / Balanced / Detailed) change the whole set with one click. Values turn yellow / red with load and temperature. Horizontal or vertical, drag it anywhere, choose the monitor, **F9 mode** (slides down for a few seconds when you press F9), click-through.

**Two designs** (*Overlay > Design*): the classic **Bar** (one slim line, the default) or the **Card** (a small widget: FPS with frame time and the frame-time line, CPU / GPU load and temperature, RAM in use, with small rings; its size and background are set in *Overlay > Card look*). A sensor without a reading shows `--` and an empty ring - never an old or guessed value.

### Graph overlay

Small **live line charts** over your game - FPS, frame time, GPU / CPU temperature, usage and power, and **fans** (one line per fan), up to 6 per graph, two graphs. *Real time* (last 10 seconds; FPS 8 and everything else 4 readings a second) or *1 minute*, Gaming HUD or Clean style, 7 color themes, drag it by its top edge, **F10** shows and hides it.

### Light on your games

Measured on the author's laptop (RTX 4070 Laptop + Intel Iris Xe, 144 Hz screen):
- The window is drawn on the GPU that drives the screen, not on the game GPU, and stops completely while a full-screen game is in front.
- With the window closed Lmonitor uses about 1 % of one CPU core, 2 - 4 % with the bar on (v1.40.0).
- The window draws its moving parts with every frame of the screen since 1.40.0: on a 144 Hz screen Home takes about 60 - 70 % of one core and the live charts about 45 % (most of it is what any 144 Hz window costs here). Pages without moving parts: about 1 - 5 %. Windows' battery saver brings the movement down to 30 steps a second.
- Nothing of the window is drawn while you play.
- No freeze under full load, RivaTuner gets a *do not hook* profile, PresentMon tracks frame times only.

Not measured yet: the effect on FPS inside real games (please report what you see).

### The window

- **Graphs** and **Hardware:** live charts (including every fan's speed) and every part with its facts; **warnings** when a part gets very hot, memory or a drive is almost full, the battery is worn or the frame rate drops - each can be switched off.
- **Network usage:** live speeds, your connection and downloads / uploads per day, part of the day, hour and program (Windows' own records). If those records cannot be read, Lmonitor's own measurements are shown instead of an empty page.
- **Sessions:** one row per game; each session gets a report (average FPS, 1% / 0.1% lows, temperatures, power), what limited the frame rate, what would likely help, comparison with earlier sessions, *Run a benchmark*, *Save as picture* and *Export for AI analysis*.
- **PC check:** *Is something slowing your PC right now?* - a few seconds of watching that names what slows the PC down at this moment (also in the tray menu as *Why is my PC slow?*) - and a full read-only scan with an explainable health score, *Needs attention* and *Good to know* apart, and HTML / JSON export.
- **Optimizer:** safe, reversible changes (startup programs, power plans, presets, temp files) with **Undo**; no service tweaks, no registry sweeps, no overclocking.
- **Storage:** what takes space; cleanup shows how much it frees before deleting anything.
- **Settings:** light or dark, accent colors, transparency, interface size, animations, **English or Persian** (right-to-left), Home page style, start animation, start with Windows.
- **Updates:**
  - Lmonitor checks GitHub Releases at start and every 3 hours.
  - Before it runs an update, it checks the update's Ed25519 signature and the installer's SHA-256. How to publish one: [docs/RELEASING.md](docs/RELEASING.md).

Everything is saved in `%APPDATA%\Lmonitor\settings.json`.

### Requirements

- Windows 10 (version 1809 or newer) / 11, 64-bit, **administrator rights** (for the hardware sensors).
- **CPU temperature and power** need the [PawnIO](https://pawnio.eu) driver on many CPUs (the installer offers it). **FPS** comes from the bundled [PresentMon](https://github.com/GameTechDev/PresentMon).
- **Games with anti-cheat:** Lmonitor injects nothing and reads no game memory. CPU sensors use a kernel driver; **Anti-cheat safe mode** (on by default) stops using it while a known protected game runs. Use at your own risk.
- No telemetry: Lmonitor only contacts GitHub Releases to look for updates.

### Run from source

You need Windows, 64-bit Python 3 and the sensor files described in [docs/BUILD.md](docs/BUILD.md).

```bat
git clone https://github.com/unrealhamed/Lmonitor.git
cd Lmonitor
python -m pip install -r requirements.txt
python -m lmonitor.qt
```

`run_qt_dev.bat` starts it without administrator rights (CPU temperature will be missing), `run_qt_admin.bat` starts it elevated. Tests: `python tests/run_all.py`.

### Build

See [docs/BUILD.md](docs/BUILD.md): `build_qt.bat` builds the program folder, `build_installer_qt.bat` also builds `Lmonitor_Setup_<version>.exe` (needs [Inno Setup 6.3+](https://jrsoftware.org/isdl.php)). Releasing (signed manifests, required updates): [docs/RELEASING.md](docs/RELEASING.md).

### Project layout

| Path | What it is |
|---|---|
| `lmonitor/engine/` | the data engine, one file per subject: sensors, FPS, settings, history, sessions, PC check, optimizer, storage (see its `__init__.py`) |
| `lmonitor/backend.py` | headless layer between the engine and the interface |
| `lmonitor/hardware_layout.py`, `hw_ident.py`, `partitions.py` | what is inside your PC: chassis, RAM sticks, drives, partitions, fan channels, power supply |
| `lmonitor/updater.py`, `ed25519.py` | update check, signed manifests |
| `lmonitor/qt/` | the Qt (PySide6 + QML) interface |
| `lmonitor/qt/qml/yourpc/`, `intro2d/` | the "Your PC" Home page and the start animation |
| `installer/`, `tools/`, `tests/`, `docs/` | installer script, build and signing helpers, tests, notes, brand files |

### Report a bug / contribute

Open an [issue](https://github.com/unrealhamed/Lmonitor/issues) with your Windows version, GPU / CPU model, the Lmonitor version and, if they exist, `error.log` / `qt_error.log` from `%APPDATA%\Lmonitor`. See [CONTRIBUTING.md](CONTRIBUTING.md).

### Credits

[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (sensors, MPL-2.0), [PresentMon](https://github.com/GameTechDev/PresentMon) (FPS, MIT), [PawnIO](https://pawnio.eu) (driver, GPL-2.0 with an exception), PySide6 / Qt, psutil, pythonnet and nvidia-ml-py. Details: [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).

Made by a new developer named [unrealhamed](https://github.com/unrealhamed).

---

<a id="فارسی"></a>
<div dir="rtl">

## فارسی

Lmonitor وضعیت سیستمت را روی بازی نشان می‌دهد و برای جزئیات یک پنجره‌ی کامل دارد:
- **اورلی:** یک نوار کوچک و بدون مزاحمت روی بازی با FPS، ۱٪ Low، مصرف CPU / GPU / RAM، دما، توان، کلاک، سرعت اینترنت و **دور فن‌ها** - یا **کارت**: یک کارت عمودی ثابت با FPS، CPU، GPU و RAM.
- **اورلی نمودار:** نمودارهای زنده به سبک HUD گیمینگ.
- **خانه:** **لپ‌تاپ یا رایانه‌ی رومیزی خودت** کشیده شده است، هر قطعه با عددهای زنده‌اش.
- **بقیه‌ی پنجره:** نمودارها، جلسه‌های بازی با گزارش، بررسی رایانه و ابزارهای پاک‌سازی امن.

طوری ساخته شده که سربار کمی روی بازی داشته باشد.

> **وضعیت: نسخه‌ی ۱٫۴۰٫۲.** فقط توسط سازنده روی یک لپ‌تاپ ویندوز ۱۱ (RTX 4070 Laptop + Intel Core i7-12700H) آزمایش شده است. تصاویر رایانه‌ی رومیزی با سخت‌افزار شبیه‌سازی‌شده گرفته شده‌اند؛ گرافیک‌های AMD و Intel، لپ‌تاپ‌های دیگر و رایانه‌های رومیزی فقط با سخت‌افزار شبیه‌سازی‌شده بررسی شده‌اند. روی سخت‌افزارهای دیگر ممکن است بعضی سنسورها `n/a` نشان بدهند. گزارش باگ خوش‌آمد است.

### چه چیزی تازه است

- **ظاهر تازه (۱٫۴۰٫۰):** پنل‌های شیشه‌ای، نوار کناری گروه‌بندی‌شده، دکمه‌ی برگشت و جستجوی صفحه‌ها با Ctrl+K، روشن / تیره / مثل ویندوز، شش رنگ خاص (آبی کبالتی، بنفش اسطوخودوسی، گلبهی، آجری مسی، سبز نعنایی، آبی نفتی) و *کاهش شفافیت*. «شخصی‌سازی» حالا **تنظیمات** است.
- **خانه (۱٫۴۰٫۰):** خنک‌کننده‌ی لپ‌تاپ با پره‌ها و لوله‌های حرارتی کشیده شده و همه‌ی قطعه‌ها، خود هیت‌سینک هم، با یک کلیک باز می‌شوند. CPU و کارت گرافیک سرعت فن خودشان را نشان می‌دهند.
- **نمودار خودت (۱٫۴۰٫۰):** در نمودارها خط دما، مصرف، توان، FPS، شبکه و فن را اضافه یا پنهان کن؛ هر واحد مقیاس خودش را دارد.
- **سخت‌افزار، قطعه به قطعه (۱٫۴۰٫۰):** هر قطعه با عددهای زنده‌اش؛ با یک کلیک جزئیاتش باز می‌شود و روی نقشه نشانش می‌دهد.
- **مصرف اینترنت خوانا (۱٫۴۰٫۰):** فهرست روزها؛ هر روز مجموع، چهار بخش و برنامه‌هایش را نشان می‌دهد و هر بخش ساعت‌هایش را.
- **FPS که عقب نمی‌ماند (۱٫۴۰٫۰):** اورلی هر فریم را دنبال می‌کند و نمودارها روان حرکت می‌کنند، و هر تغییر واقعی FPS، میانگین، ۱٪ پایین و زمان فریم با خواندن بعدی (۱۰ بار در ثانیه) نشان داده می‌شود و بعد حدود نیم ثانیه می‌ماند تا خوانا باشد. وقتی PresentMon از ویندوز فریمی نگیرد، Lmonitor خودش مستقیم می‌خواند.
- **اورلی‌ها (۱٫۴۰٫۰):** پیش‌نمایش وقتی اورلی خاموش است هم کار می‌کند؛ موارد نوار دسته‌بندی شده‌اند؛ نُه جای آماده روی صفحه، یا کشیدن در پیش‌نمایش.
- **امن‌تر (۱٫۴۰٫۰):** خراب شدن فایل تنظیمات دیگر تنظیماتت را از بین نمی‌برد، به‌روزرسانی پیش از اجرا بررسی می‌شود و حسگری که قطع شود `--` نشان می‌دهد.
- **طرح تازه‌ی اورلی: کارت (۱٫۳۱٫۰):** *اورلی > طراحی > کارت*: برای هر گروه یک کاشی - عدد بزرگ FPS با فریم‌تایم و خط فریم‌تایم، حلقه‌های بار و دمای CPU / GPU، و RAM با حلقه‌اش. همان عددهای زنده و رنگ‌های هشدار نوار؛ نوار کلاسیک همچنان پیش‌فرض است.
- **نقطه‌ی داغ GPU (۱٫۳۰٫۰):** داغ‌ترین نقطه‌ی تراشه‌ی گرافیک کنار دمای GPU در اورلی‌ها، نمودارها، رایانه‌ی شما و داشبورد، اگر کارت آن را گزارش کند.
- **چرا رایانه‌ام کند است؟ (۱٫۲۹٫۰):** بررسی رایانه (و منوی آیکن کنار ساعت) چند ثانیه رایانه را زیر نظر می‌گیرد و می‌گوید همین حالا چه چیزی آن را کند کرده - برنامه‌های پرمصرف با نام، کارهای پس‌زمینه‌ی ویندوز (اسکن ویروس، به‌روزرسانی، فهرست‌کردن فایل‌ها)، محدودیت دما، صرفه‌جویی باتری - به زبان ساده و همراه با کاری که می‌شود کرد.
- **لوگوی تازه و به‌روزرسانی امضاشده (۱٫۲۸٫۱):** هر به‌روزرسانی پیش از اجرا با امضای دیجیتال بررسی می‌شود و یک نسخه می‌تواند «ضروری» علامت بخورد.
- فهرست کامل: [۱٫۴۰٫۲](docs/RELEASE_NOTES_v1.40.2.md) · [۱٫۴۰٫۱](docs/RELEASE_NOTES_v1.40.1.md) · [۱٫۴۰٫۰](docs/RELEASE_NOTES_v1.40.0.md) · [۱٫۳۱٫۰](docs/RELEASE_NOTES_v1.31.0.md) · [۱٫۳۰٫۰](docs/RELEASE_NOTES_v1.30.0.md) · [۱٫۲۹٫۰](docs/RELEASE_NOTES_v1.29.0.md) · [۱٫۲۸٫۲](docs/RELEASE_NOTES_v1.28.2.md) · [۱٫۲۸٫۱](docs/RELEASE_NOTES_v1.28.1.md) · [۱٫۲۸٫۰](docs/RELEASE_NOTES_v1.28.0.md).

### تصاویر

| لپ‌تاپ | یک قطعه‌ی باز (گرافیک) |
|---|---|
| ![صفحه‌ی خانه: نقشه‌ی لپ‌تاپ با دو فن، لوله‌های حرارتی و عددهای CPU، GPU، NVMe، حافظه و باتری، و پنل مصرف لحظه‌ای](docs/screenshots/home-laptop-fa.png) | ![تراشه‌ی گرافیک لپ‌تاپ باز شده: خنک‌کننده و برد از هم جدا شده‌اند، هر لایه با عددش، مشخصات در پنل کناری](docs/screenshots/laptop-part-open-fa.png) |

| رایانه‌ی رومیزی | یک قطعه‌ی باز (کارت گرافیک) |
|---|---|
| ![صفحه‌ی خانه: رایانه‌ی رومیزی دور مادربرد، با CPU، رم، درایو NVMe، کارت گرافیک، فن‌های کیس، درایوها و منبع تغذیه، هر کدام با عددش](docs/screenshots/home-desktop-fa.png) | ![کارت گرافیک باز شده: فن‌ها، هیت‌سینک، تراشه، حافظه‌ی گرافیک و توان، مشخصات در پنل کناری](docs/screenshots/desktop-part-open-fa.png) |

گیف انیمیشن شروع و تصاویر اورلی‌ها، نمودارها، سخت‌افزار و جلسه‌ها در بخش انگلیسی (بالای همین صفحه) هستند. دما و توان CPU و FPS در تصاویر عددهای نمونه‌اند.

### دانلود و نصب

۱. به صفحه‌ی [**Releases**](https://github.com/unrealhamed/Lmonitor/releases) برو و از جدیدترین نسخه فایل `Lmonitor_Setup_x.y.z.exe` را دانلود کن.<br>
۲. اجرایش کن و مراحل نصب را برو. تیک **Install the PawnIO driver** را نگه دار: درایور سنسوری را نصب می‌کند که دما و توان CPU روی بسیاری از پردازنده‌ها به آن نیاز دارد (این گزینه فقط وقتی دیده می‌شود که PawnIO هنوز نصب نشده باشد).<br>
۳. **Lmonitor** را باز کن. ویندوز دسترسی ادمین می‌خواهد (برای خواندن سنسورها لازم است) - *Yes* را بزن.<br>
۴. **به‌روزرسانی:** وقتی نسخه‌ی تازه بیاید خود Lmonitor خبر می‌دهد (*Install now* یا *Later*)؛ یا جدیدترین فایل نصبی را دانلود کن و روی نسخه‌ی قبلی نصب کن. تنظیمات و تاریخچه‌ی بازی‌ها می‌مانند.<br>
۵. حذف از *Settings > Apps*. هنگام حذف می‌پرسد تنظیمات و تاریخچه‌ی بازی‌ها هم پاک شوند یا نه (پیش‌فرض: نگه داشتن).

> فایل نصبی امضای دیجیتال ندارد؛ پس ممکن است SmartScreen یا آنتی‌ویروس هشدار بدهد. فقط اگر به منبع دانلود (همین صفحه‌ی Releases) اعتماد داری *More info > Run anyway* را بزن. به‌روزرسانی‌هایی که خود Lmonitor دانلود می‌کند پیش از اجرا با امضای دیجیتال و SHA-256 نصب‌کننده بررسی می‌شوند.

### خانه: «رایانه‌ی تو»

- **رایانه‌ی خودت، کشیده‌شده:**
  - **لپ‌تاپ:** فن‌ها، لوله‌های حرارتی، CPU، GPU، رم، درایو NVMe و باتری، با چیدمانی مثل خنک‌کاری مدلت (یک، دو یا سه فن؛ زیر نقشه نوشته می‌شود این چیدمان چقدر مطمئن است).
  - **رایانه‌ی رومیزی:** دور مادربرد - CPU، اسلات‌های رم، درایوهای M.2 و کارت گرافیک روی آن، فن‌های کیسی که مادربرد گزارش می‌دهد، و درایوها و منبع تغذیه در پایین.
  - هر قطعه عددهای زنده‌ی خودش را نشان می‌دهد.
- **روی هر قطعه کلیک کن** تا داخلش را ببینی: مشخصات، نمودار زنده و یک نکته‌ی ساده.
  - برای درایو **پارتیشن‌هایش** هم فهرست می‌شود.
  - باتری شارژ، نرخ، ظرفیت‌ها، سلامت و تعداد چرخه را نشان می‌دهد، تا جایی که خود باتری گزارش می‌دهد.
- **مصرف لحظه‌ای** در سمت دیگر: کارت‌های GPU و CPU با نمودار زنده، رم، ذخیره‌سازی، خواندن/نوشتن دیسک، شبکه (برای تاریخچه‌ی مصرف رویش کلیک کن) و آخرین جلسه‌ی بازی.
- **فن‌ها، صادقانه:**
  - فن وقتی کشیده می‌شود که کانالش دست‌کم یک بار دور نشان داده باشد.
  - کانکتوری که هرگز نچرخیده با «?» نشان داده می‌شود.
  - فنی که از دو تراشه خوانده شود یک بار حساب می‌شود.
- **انیمیشن شروع** (تنظیمات): لوگوی Lmonitor، برند رایانه‌ات و آنچه شناسایی شد، بعد رایانه وارد می‌شود و روی خانه می‌نشیند. یک کلیک یا یک کلید ردش می‌کند.
- خانه‌ی کلاسیک هنوز هست: زبانه‌ی *کلاسیک* در خانه، یا تنظیمات > باز شدن با.

### اورلی چه چیزهایی نشان می‌دهد

| گروه | موارد |
|---|---|
| **FPS** | FPS، میانگین، ۱٪ Low، فریم‌تایم، نمودار زنده‌ی فریم‌تایم |
| **GPU** | مصرف، دما، توان، کلاک، VRAM |
| **CPU** | مصرف، دما، توان، کلاک |
| **RAM** | درصد مصرف، مقدار مصرفی / کل، Swap |
| **NET** | سرعت دانلود و آپلود (MB/s یا Mbps) |
| **FAN** | همه‌ی فن‌هایی که رایانه گزارش می‌دهد، هر کدام با نام و دورش (وقتی سنسورش چیزی نمی‌دهد `--`) |

هر مورد جداگانه روشن یا خاموش می‌شود؛ پیش‌تنظیم‌های *Density* کل مجموعه را با یک کلیک عوض می‌کنند. عددها با بار و دما زرد / قرمز می‌شوند. افقی یا عمودی، هر جای صفحه با کشیدن، انتخاب مانیتور، **حالت F9** و کلیک از رویش رد می‌شود.

**دو طرح** (*اورلی > طراحی*): **نوار** کلاسیک (یک خط باریک، پیش‌فرض) یا **کارت** (یک ویجت کوچک: FPS با فریم‌تایم و خط فریم‌تایم، بار و دمای CPU و GPU، و RAM مصرفی، با حلقه‌های کوچک؛ اندازه و پس‌زمینه‌اش در *اورلی > ظاهر کارت* تنظیم می‌شود). حسگری که عددی ندارد `--` و یک حلقه‌ی خالی نشان می‌دهد - هرگز عدد قدیمی یا حدسی.

<p align="center"><img src="docs/screenshots/overlay-card.png" width="264" alt="اورلی کارت (عددهای نمونه): FPS ۱۲۰ با ۸٫۳ میلی‌ثانیه و خط فریم‌تایم، CPU و GPU با دما و بار، RAM ۴٫۳ گیگابایت"></p>

### اورلی نمودار

**نمودارهای خطی زنده** روی بازی - FPS، فریم‌تایم، دما، مصرف و توان GPU / CPU و **فن‌ها** (یک خط برای هر فن)، تا ۶ تا در هر نمودار و دو نمودار جدا. *لحظه‌ای* (۱۰ ثانیه‌ی آخر؛ FPS هشت بار و بقیه چهار بار در ثانیه) یا *۱ دقیقه*، ظاهر HUD گیمینگ یا ساده، ۷ تم رنگی، جابه‌جایی با کشیدن لبه‌ی بالا، و **F10** برای نمایش / پنهان.

### سبک روی بازی

اندازه‌گیری روی لپ‌تاپ سازنده (RTX 4070 Laptop + Intel Iris Xe، صفحه‌ی ۱۴۴ هرتز):
- پنجره روی کارت گرافیکی کشیده می‌شود که به صفحه وصل است، نه کارت گرافیک بازی، و وقتی بازی تمام‌صفحه جلوست کاملاً متوقف می‌شود.
- وقتی پنجره بسته است حدود ۱٪ یک هسته‌ی CPU مصرف می‌کند و با نوار روشن ۲ تا ۴٪ (نسخه‌ی ۱٫۴۰٫۰).
- از ۱٫۴۰٫۰ بخش‌های متحرک پنجره با هر فریم صفحه کشیده می‌شوند: روی صفحه‌ی ۱۴۴ هرتز، خانه حدود ۶۰ تا ۷۰٪ یک هسته و نمودارهای زنده حدود ۴۵٪ می‌گیرند. صفحه‌های بی‌حرکت حدود ۱ تا ۵٪. ذخیره‌ی باتری ویندوز حرکت‌ها را به ۳۰ گام در ثانیه می‌رساند.
- هنگام بازی هیچ چیزی از پنجره کشیده نمی‌شود.
- زیر بار کامل فریز نمی‌کند، RivaTuner پروفایل «وصل نشو» می‌گیرد و PresentMon فقط فریم‌تایم را دنبال می‌کند.

هنوز اندازه‌گیری نشده: اثر روی FPS در بازی‌های واقعی (لطفاً تجربه‌ات را گزارش کن).

### پنجره‌ی برنامه

- **نمودارها** و **سخت‌افزار:** نمودارهای زنده (با دور همه‌ی فن‌ها) و اطلاعات کامل CPU، GPU، حافظه، ذخیره‌سازی، شبکه و سیستم؛ **هشدار** وقتی قطعه‌ای خیلی داغ می‌شود، از گرما کند می‌شود یا حافظه تقریباً پر است.
- **مصرف اینترنت:** سرعت لحظه‌ای، اتصال تو و دانلود / آپلود هر روز، هر ساعت و هر برنامه (از سوابق خود ویندوز). اگر آن سوابق خوانده نشوند، به جای صفحه‌ی خالی اندازه‌گیری خود Lmonitor نشان داده می‌شود.
- **جلسه‌ها:** یک ردیف برای هر بازی؛ هر جلسه یک گزارش دارد (میانگین FPS، ۱٪ / ۰٫۱٪ Low، دما، توان)، اینکه چه چیزی نرخ فریم را محدود کرد، چه چیزی احتمالاً کمک می‌کند، مقایسه با جلسه‌های قبلی، *اجرای بنچمارک*، *ذخیره به‌صورت عکس* و *خروجی برای تحلیل هوش مصنوعی*.
- **بررسی رایانه:** «آیا چیزی همین حالا رایانه‌ات را کند کرده است؟» - چند ثانیه زیر نظر گرفتن که می‌گوید در این لحظه چه چیزی رایانه را کند کرده (در منوی آیکن کنار ساعت هم هست) - و یک اسکن کامل فقط‌خواندنی با امتیاز سلامت قابل‌توضیح، «نیاز به توجه» و «خوب است بدانی» جدا، و خروجی HTML / JSON.
- **بهینه‌ساز:** تغییرهای امن و برگشت‌پذیر با **Undo**؛ بدون دست‌کاری سرویس‌ها، پاک‌سازی دسته‌جمعی رجیستری یا اورکلاک.
- **ذخیره‌سازی:** چه چیزی فضا گرفته؛ پاک‌سازی قبل از حذف نشان می‌دهد چقدر آزاد می‌شود.
- **تنظیمات:** روشن یا تیره، رنگ اصلی، شفافیت، اندازه‌ی رابط، انیمیشن‌ها، **انگلیسی یا فارسی** (راست‌به‌چپ)، سبک صفحه‌ی خانه، انیمیشن شروع و اجرا با ویندوز.
- **آپدیت:**
  - موقع اجرا و هر ۳ ساعت در GitHub Releases دنبال نسخه‌ی جدید می‌گردد.
  - پیش از اجرای هر به‌روزرسانی، امضای Ed25519 آن و SHA-256 نصب‌کننده را بررسی می‌کند.

همه‌چیز در `%APPDATA%\Lmonitor\settings.json` ذخیره می‌شود.

### نیازمندی‌ها

- ویندوز ۱۰ (نسخه‌ی ۱۸۰۹ یا جدیدتر) / ۱۱، ۶۴ بیتی، با **دسترسی ادمین** (برای سنسورهای سخت‌افزار).
- **دما و توان CPU** روی بسیاری از پردازنده‌ها به درایور [PawnIO](https://pawnio.eu) نیاز دارد (نصب‌کننده پیشنهادش می‌دهد). **FPS** با [PresentMon](https://github.com/GameTechDev/PresentMon) همراه برنامه گرفته می‌شود.
- **بازی‌های دارای ضدتقلب:** Lmonitor چیزی تزریق نمی‌کند و حافظه‌ی بازی را نمی‌خواند. سنسورهای CPU از یک درایور سطح کرنل خوانده می‌شوند؛ **حالت امن ضدتقلب** (پیش‌فرض روشن) تا وقتی یک بازی محافظت‌شده‌ی شناخته‌شده باز است از آن استفاده نمی‌کند. مسئولیت استفاده با خودت است.
- بدون تله‌متری: Lmonitor فقط برای پیدا کردن آپدیت به GitHub Releases وصل می‌شود.

### اجرا از روی سورس

به ویندوز، Python ۳ ۶۴ بیتی و فایل‌های سنسوری که در [docs/BUILD.md](docs/BUILD.md) آمده نیاز داری.

</div>

```bat
git clone https://github.com/unrealhamed/Lmonitor.git
cd Lmonitor
python -m pip install -r requirements.txt
python -m lmonitor.qt
```

<div dir="rtl">

`run_qt_dev.bat` آن را بدون دسترسی ادمین اجرا می‌کند (دمای CPU نمایش داده نمی‌شود) و `run_qt_admin.bat` با ادمین. تست‌ها: `python tests/run_all.py`.

### ساخت

[docs/BUILD.md](docs/BUILD.md) را ببین: `build_qt.bat` پوشه‌ی برنامه را می‌سازد و `build_installer_qt.bat` فایل `Lmonitor_Setup_<version>.exe` را هم می‌سازد (به [Inno Setup 6.3+](https://jrsoftware.org/isdl.php) نیاز دارد). انتشار نسخه (امضای به‌روزرسانی، نسخه‌ی ضروری): [docs/RELEASING.md](docs/RELEASING.md).

### ساختار پروژه

| مسیر | توضیح |
|---|---|
| `lmonitor/engine/` | موتور داده، هر موضوع در یک فایل: سنسورها، FPS، تنظیمات، تاریخچه، جلسه‌ها، بررسی رایانه، بهینه‌ساز، ذخیره‌سازی (فهرست در `__init__.py`) |
| `lmonitor/backend.py` | لایه‌ی بدون رابط بین موتور و رابط کاربری |
| `lmonitor/hardware_layout.py`، `hw_ident.py`، `partitions.py` | داخل رایانه‌ات چه هست: بدنه، ماژول‌های رم، درایوها، پارتیشن‌ها، کانال‌های فن، منبع تغذیه |
| `lmonitor/updater.py`، `ed25519.py` | بررسی آپدیت، فهرست امضاشده |
| `lmonitor/qt/` | رابط Qt (PySide6 + QML) |
| `lmonitor/qt/qml/yourpc/`، `intro2d/` | صفحه‌ی خانه‌ی «رایانه‌ی تو» و انیمیشن شروع |
| `installer/`، `tools/`، `tests/`، `docs/` | اسکریپت نصب، ابزار ساخت و امضا، تست‌ها، یادداشت‌ها، فایل‌های لوگو |

### گزارش باگ و مشارکت

یک [Issue](https://github.com/unrealhamed/Lmonitor/issues) باز کن و نسخه‌ی ویندوز، مدل GPU / CPU، نسخه‌ی Lmonitor و اگر وجود دارند فایل‌های `error.log` / `qt_error.log` از `%APPDATA%\Lmonitor` را بنویس. [CONTRIBUTING.md](CONTRIBUTING.md) را ببین.

### منابع

[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (سنسورها، MPL-2.0)، [PresentMon](https://github.com/GameTechDev/PresentMon) (FPS، MIT)، [PawnIO](https://pawnio.eu) (درایور، GPL-2.0 با یک استثنا)، PySide6 / Qt، psutil، pythonnet و nvidia-ml-py. جزئیات: [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).

ساخته‌شده توسط یک توسعه‌دهنده‌ی تازه‌کار به نام [unrealhamed](https://github.com/unrealhamed).

</div>
