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

> **Status: v1.31.5.** Tested by the author on one Windows 11 laptop (NVIDIA RTX 4070 Laptop GPU + Intel Core i7-12700H). The desktop PC pictures use simulated desktop hardware; the desktop map has not been tried on a real desktop PC yet. Some sensors may show `n/a` on other hardware. Bug reports are welcome.

### What's new

- **A smooth, true frame-time line (1.31.5):** the Card's line shows the last 2 seconds of real frames on a fixed time scale and glides along instead of jumping; its height scale stays steady and the rings move smoothly to each reading.
- **The Card, redrawn (1.31.4):** a small, quiet widget (176 x 104 px): the FPS number and frame-time line on top, CPU / GPU load and RAM side by side with small rings, the temperatures next to their names; calm colors and fixed-width digits. In Persian the required-update title no longer runs out of its box.
- **A smaller Card (1.31.3):** the Card is much smaller and simpler (200 x 158 px). *Overlay > Card look* sets its size (80-160 %) and its background (0-100 %, down to no background).
- **The Card, final look (1.31.2):** one fixed vertical card, the same for everyone: FPS with its frame time and frame-time line, CPU and GPU temperature and load, RAM in use - each with a ring (temperature yellow, load green, red when high). No options of its own for now.
- **A clearer update (1.31.2):** the download bar shows the real percent, megabytes, speed and time left; the required-update window says plainly what happens and that settings and game history are kept.
- **The card, redesigned (1.31.1):** one calm look - one typeface, white numbers, blue rings for load, mint rings for temperature (amber / red only when really warm / hot). The overlay is always in English.
- **A new overlay design: Card (1.31.0):** *Overlay > Design > Card*: a tile per group - a big FPS number with its frame time and frame-time line, rings for CPU / GPU load and temperature, RAM with its ring. The same live numbers and warning colors as the bar; the classic bar stays the default.
- **Steadier, more honest numbers (1.31.0):** in a game the overlay's CPU temperature, power and clock are read every second (were every two); Avg and 1% low cover the newest 10 s on every reading (1.30.1); network speeds no longer freeze when Windows sets the clock back and show `--` instead of old speeds when they can't be read. "Later" on the update bar and opening a game in Sessions work again.
- **FPS in real time (1.30.0):** the overlay's FPS and frame time follow the game within about 0.2 s. Windows handed the frames over once a second; Lmonitor now asks for them every tenth of a second while an overlay shows them.
- **GPU hot spot (1.30.0):** the hottest point of the graphics chip next to the GPU temperature in the overlays, Graphs, Your PC and the dashboard, when the card reports it.
- **A cleaner overlay (1.30.0):** big, bold group names and values, quieter units, thin separators - no longer than before. Your chosen font is now applied to the bar.
- **Sensible temperature colors (1.30.0):** white normal, yellow warm, red hot, dark red at the limit - with limits for each part (CPU, GPU, hot spot, drive, board).
- **Why is my PC slow? (1.29.0):** PC check (and the tray menu) watches your PC for a few seconds and says what slows it down right now - busy programs by name, Windows' own background work (virus scan, updates, indexing), heat limits, battery saver - in plain words with what you can do.
- **Lighter and quicker (1.29.0):** an NVIDIA card is read once instead of twice (background CPU about halved), and the window appears about half a second sooner.
- **FPS that keeps up (1.28.2):** the overlay's FPS follows the newest frames, so a sudden drop shows up about as fast as Windows hands the frames over. A game that freezes shows it at once instead of keeping its old number.
- **Fan speeds in both overlays (1.28.2):** every fan your PC reports, each with its name and speed, in the bar and as a chart with one line per fan.
- **Smoother, lighter charts (1.28.2):** no holes when a chart opens, no steps from repeated values, and charts redraw only as often as their line moves.
- **Your real fans (1.28.1):** the desktop map draws the fans your motherboard actually reports turning, not a fixed number. Every part is clicked exactly where it is drawn.
- **New logo, signed updates (1.28.1):** every update is checked against a digital signature before it runs. A release can be marked as required.
- **2D only (1.28.0):** the 3D view is gone. The desktop map was redesigned around the motherboard, the laptop drawing follows your model's cooling layout, and the power supply is shown only as far as it can really be read.
- Full lists: [1.31.0](docs/RELEASE_NOTES_v1.31.0.md) · [1.30.0](docs/RELEASE_NOTES_v1.30.0.md) · [1.29.0](docs/RELEASE_NOTES_v1.29.0.md) · [1.28.2](docs/RELEASE_NOTES_v1.28.2.md) · [1.28.1](docs/RELEASE_NOTES_v1.28.1.md) · [1.28.0](docs/RELEASE_NOTES_v1.28.0.md).

### Screenshots

| Laptop | A part opened (graphics) |
|---|---|
| ![Home page: a drawing of the laptop with its two fans, heat pipes, CPU, GPU, NVMe drive, memory and battery numbers, the live usage panel on the right](docs/screenshots/home-laptop.png) | ![The laptop's graphics chip opened: the cooler and the board apart, each layer with its numbers, the details in the side panel](docs/screenshots/laptop-part-open.png) |

| Desktop PC | A part opened (graphics card) |
|---|---|
| ![Home page: a desktop PC built around the motherboard, with the CPU, RAM, NVMe drive, graphics card, case fans, drives and power supply, each with its value](docs/screenshots/home-desktop.png) | ![The graphics card opened: its fans, heatsink, chip, video memory and power, the details in the side panel](docs/screenshots/desktop-part-open.png) |

<p align="center"><img src="docs/screenshots/intro-laptop.gif" width="640" alt="The start animation of a laptop: the logo, then the laptop comes in, opens and powers on, then lands on Home"></p>

| The overlay bar (with fan speeds) | The graph overlay (with the fan chart) |
|---|---|
| ![The overlay bar: FPS, GPU, CPU, RAM, network and the FAN group with every fan's speed](docs/screenshots/overlay-bar.png) | ![Graph overlay: FPS, frame time, GPU temperature, CPU usage and the fans chart with one line per fan](docs/screenshots/graph-overlay-hud.png) |

<p align="center"><img src="docs/screenshots/overlay-card.png" width="264" alt="The Card overlay (sample values): FPS 120, 8.3 ms and the frame-time line; CPU 88% and 67°; GPU 69% and 63°; RAM 4.3 GB, with small rings"></p>

| Sessions (sample data) | Graphs (real time) |
|---|---|
| ![Sessions page: games grouped with their sessions, the report of a session with its main numbers, comparison with earlier sessions, what was noticed and what would likely help](docs/screenshots/sessions.png) | ![Graphs page: CPU and GPU temperature, RAM, CPU and GPU usage, download and every fan's speed in real time](docs/screenshots/graphs.png) |

| PC check: "Is something slowing your PC right now?" and the full scan | Overlay settings |
|---|---|
| ![PC check: the right-now check with the processor, memory, drives, CPU temperature and GPU numbers and "Nothing is slowing your PC right now", the health score 100, the full scan with what needs attention and what is good to know](docs/screenshots/pc-check.png) | ![Overlay page: live preview of the bar, density, position, appearance and the metrics it shows, including the fan speeds](docs/screenshots/overlay-settings.png) |

| Graph overlay settings | |
|---|---|
| ![Graph overlay page: live preview, chart picker, time span, motion, color themes, size and layout](docs/screenshots/graph-overlay.png) | |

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
- **Start animation** (Personalize): the Lmonitor logo, your PC's brand and what was detected, then the PC comes in and lands on Home. A click or a key skips it.
- The classic Home (welcome card, Smart insights, performance chart) is still available: Personalize > Home page.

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

Small **live line charts** over your game - FPS, frame time, GPU / CPU temperature, usage and power, and **fans** (one line per fan), up to 6 per graph, two graphs. *Real time* (last 10 seconds, 4 readings a second) or *1 minute*, Gaming HUD or Clean style, 7 color themes, drag it by its top edge, **F10** shows and hides it.

### Light on your games

Measured on the author's laptop (RTX 4070 Laptop + Intel Iris Xe, 144 Hz screen):
- The window is drawn on the GPU that drives the screen, not on the game GPU, and stops completely while a full-screen game is in front.
- With the window closed Lmonitor uses about 0.5 - 0.9 % of one CPU core (v1.29.0; an NVIDIA card is read once, not also through the sensor library). The window appears about 1.1 s after start.
- The window (as % of one CPU core):
  - Home: about 15 - 19 %.
  - Graphs page: about 10 % in the 1-minute view, about 20 % in real time.
  - Pages without moving parts: about 1 %.
  - Charts redraw only as often as their line moves. Nothing on Home is drawn while you play.
- No freeze under full load, RivaTuner gets a *do not hook* profile, PresentMon tracks frame times only.

Not measured yet: the effect on FPS inside real games (please report what you see).

### The window

- **Graphs** and **Hardware:** live charts (including every fan's speed) and detailed CPU, GPU, memory, storage, network and system information; **warnings** when a part gets very hot, slows down from heat or memory is almost full.
- **Network usage:** live speeds, your connection and downloads / uploads per day, hour and program (Windows' own records). If those records cannot be read, Lmonitor's own measurements are shown instead of an empty page.
- **Sessions:** one row per game; each session gets a report (average FPS, 1% / 0.1% lows, temperatures, power), what limited the frame rate, what would likely help, comparison with earlier sessions, *Run a benchmark*, *Save as picture* and *Export for AI analysis*.
- **PC check:** *Is something slowing your PC right now?* - a few seconds of watching that names what slows the PC down at this moment (also in the tray menu as *Why is my PC slow?*) - and a full read-only scan with an explainable health score, *Needs attention* and *Good to know* apart, and HTML / JSON export.
- **Optimizer:** safe, reversible changes (startup programs, power plans, presets, temp files) with **Undo**; no service tweaks, no registry sweeps, no overclocking.
- **Storage:** what takes space; cleanup shows how much it frees before deleting anything.
- **Personalize:** light or dark, accent colors, interface size, **English or Persian** (right-to-left), Home page style, start animation, start with Windows.
- **Updates:**
  - Lmonitor checks GitHub Releases at start and every 3 hours.
  - Before it runs an update, it checks the update's Ed25519 signature and the installer's SHA-256. How to publish one: [docs/RELEASING.md](docs/RELEASING.md).

Everything is saved in `%APPDATA%\Lmonitor\settings.json`.

### Requirements

- Windows 10 / 11, 64-bit, **administrator rights** (for the hardware sensors).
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
| `lmonitor/engine.py` | the data engine: sensors, FPS, settings, history, sessions, PC check, optimizer, storage |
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

> **وضعیت: نسخه‌ی ۱٫۳۱٫۵.** فقط توسط سازنده روی یک لپ‌تاپ ویندوز ۱۱ (RTX 4070 Laptop + Intel Core i7-12700H) آزمایش شده است. تصاویر رایانه‌ی رومیزی با سخت‌افزار شبیه‌سازی‌شده گرفته شده‌اند و نقشه‌ی رومیزی هنوز روی یک رایانه‌ی رومیزی واقعی امتحان نشده است. روی سخت‌افزارهای دیگر ممکن است بعضی سنسورها `n/a` نشان بدهند. گزارش باگ خوش‌آمد است.

### چه چیزی تازه است

- **خط فریم‌تایم روان و واقعی (۱٫۳۱٫۵):** خط کارت دو ثانیه‌ی آخرِ فریم‌های واقعی را با مقیاس زمانی ثابت نشان می‌دهد و به جای پرش، نرم حرکت می‌کند؛ مقیاس ارتفاعش ثابت می‌ماند و حلقه‌ها نرم به عدد تازه می‌رسند.
- **کارت، از نو (۱٫۳۱٫۴):** یک ویجت کوچک و آرام (۱۷۶ × ۱۰۴ پیکسل): عدد FPS و خط فریم‌تایم بالا، بار CPU / GPU و RAM کنار هم با حلقه‌های کوچک، و دماها کنار اسمشان؛ با رنگ‌های آرام. عنوان پنجره‌ی به‌روزرسانی اجباری در فارسی دیگر از کادرش بیرون نمی‌زند.
- **کارت کوچک‌تر (۱٫۳۱٫۳):** کارت خیلی کوچک‌تر و ساده‌تر شد (۲۰۰ × ۱۵۸ پیکسل). در *اورلی > ظاهر کارت* اندازه‌اش (۸۰ تا ۱۶۰٪) و پس‌زمینه‌اش (۰ تا ۱۰۰٪، تا بدون پس‌زمینه) را تنظیم کن.
- **کارت، ظاهر نهایی (۱٫۳۱٫۲):** یک کارت عمودی ثابت و یکسان برای همه: FPS با فریم‌تایم و خط فریم‌تایم، دما و بار CPU و GPU، و RAM مصرفی - هر کدام با یک حلقه (دما زرد، بار سبز، قرمز وقتی بالاست). فعلاً تنظیم جداگانه‌ای ندارد.
- **به‌روزرسانی روشن‌تر (۱٫۳۱٫۲):** نوار دانلود درصد، مگابایت، سرعت و زمان باقی‌مانده‌ی واقعی را نشان می‌دهد؛ پنجره‌ی به‌روزرسانی اجباری ساده می‌گوید چه می‌شود و تنظیمات و تاریخچه‌ی بازی‌ها حفظ می‌شوند.
- **کارت، از نو طراحی شد (۱٫۳۱٫۱):** یک ظاهر یکدست - یک فونت، عددهای سفید، حلقه‌های آبی برای بار و نعنایی برای دما (زرد / قرمز فقط وقتی واقعاً گرم / داغ است). اورلی همیشه انگلیسی است.
- **طرح تازه‌ی اورلی: کارت (۱٫۳۱٫۰):** *اورلی > طراحی > کارت*: برای هر گروه یک کاشی - عدد بزرگ FPS با فریم‌تایم و خط فریم‌تایم، حلقه‌های بار و دمای CPU / GPU، و RAM با حلقه‌اش. همان عددهای زنده و رنگ‌های هشدار نوار؛ نوار کلاسیک همچنان پیش‌فرض است.
- **عددهای پایدارتر و صادق‌تر (۱٫۳۱٫۰):** در بازی دما، توان و کلاک CPU در اورلی هر ثانیه خوانده می‌شوند (قبلاً هر دو ثانیه)؛ میانگین و ۱٪ Low در هر خوانش روی ۱۰ ثانیه‌ی اخیر حساب می‌شوند (۱٫۳۰٫۱)؛ سرعت شبکه با عقب رفتن ساعت ویندوز یخ نمی‌زند و وقتی خوانده نشود `--` نشان می‌دهد نه سرعت قدیمی. دکمه‌ی «بعداً» در نوار به‌روزرسانی و باز کردن یک بازی در Sessions دوباره درست کار می‌کنند.
- **FPS لحظه‌ای (۱٫۳۰٫۰):** FPS و زمان فریم اورلی در حدود ۰٫۲ ثانیه بازی را دنبال می‌کنند. ویندوز فریم‌ها را ثانیه‌ای یک بار می‌داد؛ حالا Lmonitor تا وقتی اورلی آن‌ها را نشان می‌دهد هر یک‌دهم ثانیه آن‌ها را می‌گیرد.
- **نقطه‌ی داغ GPU (۱٫۳۰٫۰):** داغ‌ترین نقطه‌ی تراشه‌ی گرافیک کنار دمای GPU در اورلی‌ها، نمودارها، رایانه‌ی شما و داشبورد، اگر کارت آن را گزارش کند.
- **اورلی تمیزتر (۱٫۳۰٫۰):** نام گروه‌ها و عددها درشت و پررنگ، واحدها کم‌رنگ‌تر، جداکننده‌های نازک - و نه بلندتر از قبل. فونت انتخابی شما حالا روی نوار اعمال می‌شود.
- **رنگ منطقی دما (۱٫۳۰٫۰):** سفید عادی، زرد گرم، قرمز داغ، قرمز تیره در مرز تحمل - با مرز جدا برای هر قطعه (CPU، GPU، نقطه‌ی داغ، درایو، برد).
- **چرا رایانه‌ام کند است؟ (۱٫۲۹٫۰):** بررسی رایانه (و منوی آیکن کنار ساعت) چند ثانیه رایانه را زیر نظر می‌گیرد و می‌گوید همین حالا چه چیزی آن را کند کرده - برنامه‌های پرمصرف با نام، کارهای پس‌زمینه‌ی ویندوز (اسکن ویروس، به‌روزرسانی، فهرست‌کردن فایل‌ها)، محدودیت دما، صرفه‌جویی باتری - به زبان ساده و همراه با کاری که می‌شود کرد.
- **سبک‌تر و سریع‌تر (۱٫۲۹٫۰):** کارت NVIDIA یک بار خوانده می‌شود نه دو بار (مصرف پس‌زمینه تقریباً نصف شد) و پنجره حدود نیم ثانیه زودتر باز می‌شود.
- **FPS که عقب نمی‌ماند (۱٫۲۸٫۲):** عدد FPS اورلی تازه‌ترین فریم‌ها را دنبال می‌کند، پس افت ناگهانی تقریباً به همان سرعتی دیده می‌شود که ویندوز فریم‌ها را می‌رساند. بازی‌ای که هنگ کند همان لحظه نشان داده می‌شود، نه با عدد قبلی‌اش.
- **دور فن‌ها در هر دو اورلی (۱٫۲۸٫۲):** همه‌ی فن‌هایی که رایانه گزارش می‌دهد، هر کدام با نام و دورش، در نوار و به‌صورت نموداری با یک خط برای هر فن.
- **نمودارهای روان‌تر و سبک‌تر (۱٫۲۸٫۲):** بدون جای خالی هنگام باز شدن و بدون پله‌ی عددهای تکراری، و نمودارها فقط به اندازه‌ی حرکت خطشان دوباره کشیده می‌شوند.
- **فن‌های واقعی تو (۱٫۲۸٫۱):** نقشه‌ی رومیزی فن‌هایی را می‌کشد که مادربرد واقعاً در حال چرخش گزارش می‌دهد، نه یک عدد ثابت. هر قطعه دقیقاً همان جایی کلیک می‌خورد که کشیده شده.
- **لوگوی تازه و به‌روزرسانی امضاشده (۱٫۲۸٫۱):** هر به‌روزرسانی پیش از اجرا با امضای دیجیتال بررسی می‌شود و یک نسخه می‌تواند «ضروری» علامت بخورد.
- **فقط دوبعدی (۱٫۲۸٫۰):** نمای سه‌بعدی حذف شد. نقشه‌ی رومیزی دور مادربرد از نو طراحی شد، نقشه‌ی لپ‌تاپ از چیدمان خنک‌کاری مدلت پیروی می‌کند، و منبع تغذیه فقط تا جایی نشان داده می‌شود که واقعاً خواندنی است.
- فهرست کامل: [۱٫۳۱٫۰](docs/RELEASE_NOTES_v1.31.0.md) · [۱٫۳۰٫۰](docs/RELEASE_NOTES_v1.30.0.md) · [۱٫۲۹٫۰](docs/RELEASE_NOTES_v1.29.0.md) · [۱٫۲۸٫۲](docs/RELEASE_NOTES_v1.28.2.md) · [۱٫۲۸٫۱](docs/RELEASE_NOTES_v1.28.1.md) · [۱٫۲۸٫۰](docs/RELEASE_NOTES_v1.28.0.md).

### تصاویر

| لپ‌تاپ | یک قطعه‌ی باز (گرافیک) |
|---|---|
| ![صفحه‌ی خانه: نقشه‌ی لپ‌تاپ با دو فن، لوله‌های حرارتی و عددهای CPU، GPU، NVMe، حافظه و باتری، و پنل مصرف لحظه‌ای](docs/screenshots/home-laptop-fa.png) | ![تراشه‌ی گرافیک لپ‌تاپ باز شده: خنک‌کننده و برد از هم جدا شده‌اند، هر لایه با عددش، مشخصات در پنل کناری](docs/screenshots/laptop-part-open-fa.png) |

| رایانه‌ی رومیزی | یک قطعه‌ی باز (کارت گرافیک) |
|---|---|
| ![صفحه‌ی خانه: رایانه‌ی رومیزی دور مادربرد، با CPU، رم، درایو NVMe، کارت گرافیک، فن‌های کیس، درایوها و منبع تغذیه، هر کدام با عددش](docs/screenshots/home-desktop-fa.png) | ![کارت گرافیک باز شده: فن‌ها، هیت‌سینک، تراشه، حافظه‌ی گرافیک و توان، مشخصات در پنل کناری](docs/screenshots/desktop-part-open-fa.png) |

گیف انیمیشن شروع و تصاویر اورلی‌ها، نمودارها و جلسه‌ها در بخش انگلیسی (بالای همین صفحه) هستند.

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
- **انیمیشن شروع** (شخصی‌سازی): لوگوی Lmonitor، برند رایانه‌ات و آنچه شناسایی شد، بعد رایانه وارد می‌شود و روی خانه می‌نشیند. یک کلیک یا یک کلید ردش می‌کند.
- خانه‌ی کلاسیک هنوز هست: شخصی‌سازی > صفحه‌ی خانه.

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

**نمودارهای خطی زنده** روی بازی - FPS، فریم‌تایم، دما، مصرف و توان GPU / CPU و **فن‌ها** (یک خط برای هر فن)، تا ۶ تا در هر نمودار و دو نمودار جدا. *لحظه‌ای* (۱۰ ثانیه‌ی آخر، ۴ خواندن در ثانیه) یا *۱ دقیقه*، ظاهر HUD گیمینگ یا ساده، ۷ تم رنگی، جابه‌جایی با کشیدن لبه‌ی بالا، و **F10** برای نمایش / پنهان.

### سبک روی بازی

اندازه‌گیری روی لپ‌تاپ سازنده (RTX 4070 Laptop + Intel Iris Xe، صفحه‌ی ۱۴۴ هرتز):
- پنجره روی کارت گرافیکی کشیده می‌شود که به صفحه وصل است، نه کارت گرافیک بازی، و وقتی بازی تمام‌صفحه جلوست کاملاً متوقف می‌شود.
- وقتی پنجره بسته است حدود ۰٫۵ تا ۰٫۹٪ یک هسته‌ی CPU مصرف می‌کند (نسخه‌ی ۱٫۲۹٫۰). پنجره حدود ۱٫۱ ثانیه پس از اجرا دیده می‌شود.
- پنجره (درصد یک هسته‌ی CPU):
  - خانه: حدود ۱۵ تا ۱۹٪.
  - صفحه‌ی نمودارها: حدود ۱۰٪ در نمای یک‌دقیقه‌ای و حدود ۲۰٪ در حالت لحظه‌ای.
  - صفحه‌های بی‌حرکت: حدود ۱٪.
  - نمودارها فقط به اندازه‌ی حرکت خطشان دوباره کشیده می‌شوند و هنگام بازی هیچ چیزی از خانه کشیده نمی‌شود.
- زیر بار کامل فریز نمی‌کند، RivaTuner پروفایل «وصل نشو» می‌گیرد و PresentMon فقط فریم‌تایم را دنبال می‌کند.

هنوز اندازه‌گیری نشده: اثر روی FPS در بازی‌های واقعی (لطفاً تجربه‌ات را گزارش کن).

### پنجره‌ی برنامه

- **نمودارها** و **سخت‌افزار:** نمودارهای زنده (با دور همه‌ی فن‌ها) و اطلاعات کامل CPU، GPU، حافظه، ذخیره‌سازی، شبکه و سیستم؛ **هشدار** وقتی قطعه‌ای خیلی داغ می‌شود، از گرما کند می‌شود یا حافظه تقریباً پر است.
- **مصرف اینترنت:** سرعت لحظه‌ای، اتصال تو و دانلود / آپلود هر روز، هر ساعت و هر برنامه (از سوابق خود ویندوز). اگر آن سوابق خوانده نشوند، به جای صفحه‌ی خالی اندازه‌گیری خود Lmonitor نشان داده می‌شود.
- **جلسه‌ها:** یک ردیف برای هر بازی؛ هر جلسه یک گزارش دارد (میانگین FPS، ۱٪ / ۰٫۱٪ Low، دما، توان)، اینکه چه چیزی نرخ فریم را محدود کرد، چه چیزی احتمالاً کمک می‌کند، مقایسه با جلسه‌های قبلی، *اجرای بنچمارک*، *ذخیره به‌صورت عکس* و *خروجی برای تحلیل هوش مصنوعی*.
- **بررسی رایانه:** «آیا چیزی همین حالا رایانه‌ات را کند کرده است؟» - چند ثانیه زیر نظر گرفتن که می‌گوید در این لحظه چه چیزی رایانه را کند کرده (در منوی آیکن کنار ساعت هم هست) - و یک اسکن کامل فقط‌خواندنی با امتیاز سلامت قابل‌توضیح، «نیاز به توجه» و «خوب است بدانی» جدا، و خروجی HTML / JSON.
- **بهینه‌ساز:** تغییرهای امن و برگشت‌پذیر با **Undo**؛ بدون دست‌کاری سرویس‌ها، پاک‌سازی دسته‌جمعی رجیستری یا اورکلاک.
- **ذخیره‌سازی:** چه چیزی فضا گرفته؛ پاک‌سازی قبل از حذف نشان می‌دهد چقدر آزاد می‌شود.
- **شخصی‌سازی:** روشن یا تیره، رنگ اصلی، اندازه‌ی رابط، **انگلیسی یا فارسی** (راست‌به‌چپ)، سبک صفحه‌ی خانه، انیمیشن شروع و اجرا با ویندوز.
- **آپدیت:**
  - موقع اجرا و هر ۳ ساعت در GitHub Releases دنبال نسخه‌ی جدید می‌گردد.
  - پیش از اجرای هر به‌روزرسانی، امضای Ed25519 آن و SHA-256 نصب‌کننده را بررسی می‌کند.

همه‌چیز در `%APPDATA%\Lmonitor\settings.json` ذخیره می‌شود.

### نیازمندی‌ها

- ویندوز ۱۰ / ۱۱، ۶۴ بیتی، با **دسترسی ادمین** (برای سنسورهای سخت‌افزار).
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
| `lmonitor/engine.py` | موتور داده: سنسورها، FPS، تنظیمات، تاریخچه، جلسه‌ها، بررسی رایانه، بهینه‌ساز، ذخیره‌سازی |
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
