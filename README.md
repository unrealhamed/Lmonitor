# Lmonitor

**A gaming overlay and system monitor for Windows - with your own PC on the Home page, in 2D or live 3D.**

[English](#english) · [فارسی](#فارسی) · [Download](https://github.com/unrealhamed/Lmonitor/releases) · [Report a bug](https://github.com/unrealhamed/Lmonitor/issues/new?template=bug_report.md) · [Request a feature](https://github.com/unrealhamed/Lmonitor/issues/new?template=feature_request.md)

<p align="center"><img src="docs/screenshots/intro-desktop.gif" width="640" alt="The 3D intro of a desktop PC: the case lands, powers on with its RGB, the glass door swings open, the parts come apart and it lands on Home with its live numbers"></p>

---

<a id="english"></a>
## English

Lmonitor puts a small click-through bar over your game (FPS, 1% lows, CPU / GPU / RAM load, temperatures, power, clocks, network speed), can add a **graph overlay** with live charts in a gaming HUD style, and gives you a full window with **your own laptop or desktop PC drawn on Home** - every part with its live numbers, in 2D or as a live 3D model you can turn and open. It also has charts, game sessions with reports, a PC check and safe cleanup tools, and it is built to stay out of your game's way.

> **Status: v1.27.0.** Tested by the author on one Windows 11 laptop (NVIDIA RTX 4070 Laptop GPU + Intel Core i7-12700H). The desktop 3D view was tested with simulated desktop hardware, not yet on a real desktop PC. Some sensors may show `n/a` on other hardware. Bug reports are welcome.

### What's new in 1.27

- **"Your PC" Home:** your laptop or desktop drawn with its live numbers next to each part; click a part to look inside it. A live usage panel next to it (GPU, CPU, RAM, storage, disk, network, last game session).
- **3D view** (Personalize > 3D view, off by default): a real-time 3D model of your PC. Drag to turn it, wheel to zoom, double-click to reset; click a part and it comes out, stays lit and shows its facts.
- **3D intro** when you turn the 3D view on: the PC lands, powers on, opens up and lands on Home. A short 2D intro at every start (Personalize > Start animation).
- **Drive partitions**, **battery health and capacities**, a continuous fan graph.
- Full list: [docs/RELEASE_NOTES_v1.27.0.md](docs/RELEASE_NOTES_v1.27.0.md).

### Screenshots

| Desktop PC in 3D | A part opened (graphics card) |
|---|---|
| ![Home page in 3D: a desktop PC with RGB fans, its live numbers next to the CPU, graphics card, RAM, NVMe drive and fans, the live usage panel on the right](docs/screenshots/home-desktop-3d.png) | ![The graphics card opened: it slid out and turned its three fans to the camera, the rest of the case is dimmed, its details are in the side panel](docs/screenshots/desktop-part-open.png) |

| Laptop in 3D | Laptop part opened |
|---|---|
| ![Home page in 3D: the inside of a gaming laptop with heat pipes, two fans, RAM, NVMe drive and battery, each with its live numbers](docs/screenshots/home-laptop-3d.png) | ![The laptop's graphics chip opened: the cooler hinged off, the chip glows, the details are in the side panel](docs/screenshots/laptop-part-open.png) |

| Laptop in 2D (the default) | Desktop PC in 2D |
|---|---|
| ![Home page in 2D: a drawing of the laptop with fans, CPU, GPU, NVMe, memory and battery numbers](docs/screenshots/home-laptop-2d.png) | ![Home page in 2D: a drawing of a desktop PC with its parts and numbers](docs/screenshots/home-desktop-2d.png) |

<p align="center"><img src="docs/screenshots/intro-laptop.gif" width="640" alt="The 3D intro of a laptop: it flies in, opens, the screen boots, the keys lift away and the inside powers on, then it lands on Home"></p>

| Sessions (one row per game) | The overlay bar |
|---|---|
| ![Sessions page: games grouped with their sessions, the report of a session with its main numbers, comparison with earlier sessions, what was noticed and what would likely help](docs/screenshots/sessions.png) | ![The overlay bar: FPS, GPU and CPU usage, temperatures and power, RAM](docs/screenshots/overlay-bar.png) |

| Graph overlay (gaming HUD) | Graph overlay settings |
|---|---|
| ![Graph overlay: four live charts - FPS, frame time, GPU temperature and CPU temperature - in the Neon gaming HUD style](docs/screenshots/graph-overlay-hud.png) | ![Graph overlay page: live preview, chart picker, time span, position, color themes, size and layout](docs/screenshots/graph-overlay.png) |

| Graphs (real time) | Overlay settings |
|---|---|
| ![Graphs page: CPU and GPU temperature, RAM, CPU and GPU usage, download and fan speed in real time](docs/screenshots/graphs.png) | ![Overlay page: live preview of the bar, density, position, appearance and the metrics it shows](docs/screenshots/overlay-settings.png) |

### Download and install

1. Open the [**Releases**](https://github.com/unrealhamed/Lmonitor/releases) page and download `Lmonitor_Setup_x.y.z.exe` from the newest release.
2. Run it and follow the wizard. Keep **Install the PawnIO driver** ticked: it installs the sensor driver that CPU temperature and power need on many CPUs.
3. Start **Lmonitor**. Windows asks for administrator rights (needed to read the sensors) - choose *Yes*.
4. Uninstall from *Settings > Apps*. The uninstaller asks whether to delete your settings (default: keep them).

> The installer is not code-signed, so Windows SmartScreen or your antivirus may show a warning. Choose *More info > Run anyway* only if you trust the download source (this repository's Releases page).

### Home: "Your PC"

- **Your PC, drawn:** a laptop (fans, heat pipes, CPU, GPU, RAM, NVMe drive, battery) or a desktop PC (case fans, cooler, motherboard, graphics card, RAM, drives, power supply), laid out like your model family or your motherboard size, with each part's live numbers next to it.
- **Click a part** to look inside: its details, a live chart and a plain tip (for example "2 empty slots: you can add RAM later"). A drive also lists its **partitions**; the battery shows charge, rate, capacities, health and cycles (what the battery reports - *Not reported* instead of a made-up 0).
- **Live usage** on the right: GPU and CPU cards with a live chart of the last minute, RAM, storage, disk read / write, network with today's total and the last game session.
- **3D view** (Personalize > 3D view, off by default; it needs a graphics card): the same PC as a real-time 3D model. Chips glow with their temperature, fans turn at their real speed. **Drag** to turn it, **wheel** to zoom, **double-click** to reset. **Click a part** (on the model or its label): it comes out and stays lit, the rest dims and the camera closes in - the laptop's cooler hinges off its chip, RAM tilts out, the M.2 drive springs up, the battery shows its cells; the desktop's graphics card turns its fans to you, the cooler and the RAM slide out. Every start is 2D; turning 3D on plays the 3D intro, turning it off plays the 2D intro and frees the 3D scene.
- **Start animation** (Personalize): a short intro at start - the Lmonitor mark, your PC's brand and what was detected ("Detected: Desktop · board · CPU · GPU"), then it lands on Home. A click or a key skips it.
- The classic Home (welcome card, Smart insights, performance chart) is still available: Personalize > Home page.

### What the overlay can show

| Group | Items |
|---|---|
| **FPS** | FPS, average, 1% low, frametime, live frametime graph |
| **GPU** | usage, temperature, power, clock, VRAM used/total |
| **CPU** | usage, temperature, power, clock |
| **RAM** | usage %, used / total, swap |
| **NET** | download and upload speed (MB/s or Mbps) |

Every item can be switched on or off; *Density* presets (Compact / Balanced / Detailed) change the whole set with one click. Values turn yellow / red with load and temperature. Horizontal or vertical, drag it anywhere, choose the monitor, **F9 mode** (slides down for a few seconds when you press F9), click-through.

### Graph overlay

Small **live line charts** over your game - FPS, frame time, GPU / CPU temperature, usage and power, up to 6 per graph, two graphs. *Real time* (last 10 seconds) or *1 minute*, Gaming HUD or Clean style, 7 color themes, drag it by its top edge, **F10** shows and hides it. Checked against nvidia-smi and Windows counters (GPU temperature within 0.3 °C on average).

### Light on your games

Measured on the author's laptop (RTX 4070 Laptop + Intel Iris Xe, 144 Hz screen):
- The window is drawn on the GPU that drives the screen, not on the game GPU, and stops completely while a full-screen game is in front.
- With only the tray icon Lmonitor uses about 0.55 % of one CPU core, with the overlay bar about 0.9 %.
- Home uses one clock for everything that moves: 2D Home about 21 % of one core, 3D Home about 35 - 39 % (62 fps), other pages 2 - 6 %. Nothing on Home is drawn while you play.
- No freeze under full load, RivaTuner gets a *do not hook* profile, PresentMon tracks frame times only.

Not measured yet: the effect on FPS inside real games (please report what you see).

### The window

- **Graphs** and **Hardware:** live charts and detailed CPU, GPU, memory, storage, network and system information; **warnings** when a part gets very hot, slows down from heat or memory is almost full.
- **Network usage:** downloads and uploads per day, hour and program (Windows' own records).
- **Sessions:** one row per game; each session gets a report (average FPS, 1% / 0.1% lows, temperatures, power), what limited the frame rate, what would likely help, comparison with earlier sessions, *Run a benchmark*, *Save as picture* and *Export for AI analysis*.
- **PC check:** a read-only scan with an explainable health score and HTML / JSON export.
- **Optimizer:** safe, reversible changes (startup programs, power plans, presets, temp files) with **Undo**; no service tweaks, no registry sweeps, no overclocking.
- **Storage:** what takes space; cleanup shows how much it frees before deleting anything.
- **Personalize:** light or dark, accent colors, interface size, **English or Persian** (right-to-left), Home page style, 3D view, start animation, start with Windows.
- **Updates:** checks GitHub Releases at start and every 3 hours.

Everything is saved in `%APPDATA%\Lmonitor\settings.json`.

### Requirements

- Windows 10 / 11, 64-bit, **administrator rights** (for the hardware sensors).
- **CPU temperature and power** need the [PawnIO](https://pawnio.eu) driver on many CPUs (the installer offers it). **FPS** comes from the bundled [PresentMon](https://github.com/GameTechDev/PresentMon).
- The **3D view** needs a real graphics card (DirectX 11); without one, Lmonitor stays in 2D.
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

See [docs/BUILD.md](docs/BUILD.md): `build_qt.bat` builds the program folder, `build_installer_qt.bat` also builds `Lmonitor_Setup_<version>.exe` (needs [Inno Setup 6.3+](https://jrsoftware.org/isdl.php)).

### Project layout

| Path | What it is |
|---|---|
| `lmonitor/engine.py` | the data engine: sensors, settings, history, sessions, PC check, optimizer, storage |
| `lmonitor/backend.py` | headless layer between the engine and the interface |
| `lmonitor/hardware_layout.py`, `hw_ident.py`, `partitions.py` | what is inside your PC: chassis, RAM sticks, drives, partitions, fans |
| `lmonitor/qt/` | the Qt (PySide6 + QML) interface |
| `lmonitor/qt/qml/yourpc/` | the "Your PC" Home page (2D) |
| `lmonitor/qt/qml/intro3d/`, `lmonitor/qt/intro3d*.py` | the 3D intro and the live 3D model (Qt Quick 3D) |
| `installer/`, `tools/`, `tests/`, `docs/` | installer script, build helpers, tests, notes |

### Report a bug / contribute

Open an [issue](https://github.com/unrealhamed/Lmonitor/issues) with your Windows version, GPU / CPU model, the Lmonitor version and, if they exist, `error.log` / `qt_error.log` from `%APPDATA%\Lmonitor`. See [CONTRIBUTING.md](CONTRIBUTING.md).

### Credits

[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (sensors, MPL-2.0), [PresentMon](https://github.com/GameTechDev/PresentMon) (FPS, MIT), [PawnIO](https://pawnio.eu) (driver, GPL-2.0 with an exception), PySide6 / Qt (including Qt Quick 3D), psutil, pythonnet and nvidia-ml-py. Details: [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).

Made by a new developer named [unrealhamed](https://github.com/unrealhamed).

---

<a id="فارسی"></a>
<div dir="rtl">

## فارسی

Lmonitor یک نوار کوچک و بدون مزاحمت روی بازی می‌گذارد (FPS، ۱٪ Low، مصرف CPU / GPU / RAM، دما، توان، کلاک، سرعت اینترنت)، می‌تواند یک **اورلی نمودار** با نمودارهای زنده به سبک HUD گیمینگ اضافه کند، و یک پنجره‌ی کامل دارد که در صفحه‌ی خانه‌اش **لپ‌تاپ یا رایانه‌ی رومیزی خودت** کشیده شده است - هر قطعه با عددهای زنده‌اش، به‌صورت دوبعدی یا یک مدل سه‌بعدی زنده که می‌شود چرخاندش و قطعه‌هایش را باز کرد. نمودارها، جلسه‌های بازی با گزارش، بررسی رایانه و ابزارهای پاک‌سازی امن هم دارد و طوری ساخته شده که سربار کمی روی بازی داشته باشد.

> **وضعیت: نسخه‌ی ۱٫۲۷٫۰.** فقط توسط سازنده روی یک لپ‌تاپ ویندوز ۱۱ (RTX 4070 Laptop + Intel Core i7-12700H) آزمایش شده است. نمای سه‌بعدی دسکتاپ با سخت‌افزار شبیه‌سازی‌شده‌ی دسکتاپ آزمایش شده و هنوز روی یک رایانه‌ی رومیزی واقعی امتحان نشده است. روی سخت‌افزارهای دیگر ممکن است بعضی سنسورها `n/a` نشان بدهند. گزارش باگ خوش‌آمد است.

### چه چیزی در ۱٫۲۷ تازه است

- **خانه‌ی «رایانه‌ی تو»:** لپ‌تاپ یا دسکتاپ تو با عددهای زنده کنار هر قطعه؛ روی هر قطعه کلیک کن تا داخلش را ببینی. کنارش پنل مصرف لحظه‌ای (GPU، CPU، رم، ذخیره‌سازی، دیسک، شبکه، آخرین جلسه‌ی بازی).
- **نمای سه‌بعدی** (شخصی‌سازی > نمای سه‌بعدی، پیش‌فرض خاموش): مدل سه‌بعدی زنده‌ی رایانه‌ات. با کشیدن بچرخانش، با چرخ ماوس زوم کن، با دابل‌کلیک برگردان؛ روی یک قطعه کلیک کن تا بیرون بیاید، روشن بماند و مشخصاتش را ببینی.
- **اینتروی سه‌بعدی** وقتی نمای سه‌بعدی را روشن می‌کنی: رایانه فرود می‌آید، روشن می‌شود، باز می‌شود و روی خانه می‌نشیند. یک اینتروی کوتاه دوبعدی هم در هر بار اجرا (شخصی‌سازی > انیمیشن شروع).
- **پارتیشن‌های هر درایو**، **سلامت و ظرفیت باتری**، نمودار پیوسته‌ی فن‌ها.
- فهرست کامل (انگلیسی): [docs/RELEASE_NOTES_v1.27.0.md](docs/RELEASE_NOTES_v1.27.0.md).

### تصاویر

| دسکتاپ به‌صورت سه‌بعدی | یک قطعه‌ی باز (کارت گرافیک) |
|---|---|
| ![خانه به‌صورت سه‌بعدی: رایانه‌ی رومیزی با فن‌های RGB و عددهای زنده کنار پردازنده، کارت گرافیک، رم، درایو NVMe و فن‌ها](docs/screenshots/home-desktop-3d-fa.png) | ![کارت گرافیک باز شده: بیرون آمده و فن‌هایش را به سمت دوربین چرخانده، بقیه‌ی کیس کم‌نور شده و مشخصاتش در پنل کناری است](docs/screenshots/desktop-part-open-fa.png) |

| لپ‌تاپ به‌صورت سه‌بعدی | قطعه‌ی باز لپ‌تاپ |
|---|---|
| ![خانه به‌صورت سه‌بعدی: داخل یک لپ‌تاپ گیمینگ با لوله‌های حرارتی، دو فن، رم، درایو NVMe و باتری، هر کدام با عددهای زنده](docs/screenshots/home-laptop-3d-fa.png) | ![تراشه‌ی گرافیک لپ‌تاپ باز شده: خنک‌کننده کنار رفته، تراشه می‌درخشد و مشخصات در پنل کناری است](docs/screenshots/laptop-part-open-fa.png) |

| لپ‌تاپ دوبعدی (پیش‌فرض) | دسکتاپ دوبعدی |
|---|---|
| ![خانه به‌صورت دوبعدی: نقشه‌ی لپ‌تاپ با عددهای فن، CPU، GPU، NVMe، حافظه و باتری](docs/screenshots/home-laptop-2d-fa.png) | ![خانه به‌صورت دوبعدی: نقشه‌ی رایانه‌ی رومیزی با قطعه‌ها و عددهایشان](docs/screenshots/home-desktop-2d-fa.png) |

اینتروی سه‌بعدی دسکتاپ و لپ‌تاپ در گیف‌های بخش انگلیسی (بالای همین صفحه و بخش Screenshots) دیده می‌شود.

### دانلود و نصب

۱. به صفحه‌ی [**Releases**](https://github.com/unrealhamed/Lmonitor/releases) برو و از جدیدترین نسخه فایل `Lmonitor_Setup_x.y.z.exe` را دانلود کن.<br>
۲. اجرایش کن و مراحل نصب را برو. تیک **Install the PawnIO driver** را نگه دار: درایور سنسوری را نصب می‌کند که دما و توان CPU روی بسیاری از پردازنده‌ها به آن نیاز دارد.<br>
۳. **Lmonitor** را باز کن. ویندوز دسترسی ادمین می‌خواهد (برای خواندن سنسورها لازم است) - *Yes* را بزن.<br>
۴. حذف از *Settings > Apps*. هنگام حذف می‌پرسد تنظیمات هم پاک شود یا نه (پیش‌فرض: نگه داشتن).

> فایل نصبی امضای دیجیتال ندارد؛ پس ممکن است SmartScreen یا آنتی‌ویروس هشدار بدهد. فقط اگر به منبع دانلود (همین صفحه‌ی Releases) اعتماد داری *More info > Run anyway* را بزن.

### خانه: «رایانه‌ی تو»

- **رایانه‌ی خودت، کشیده‌شده:** لپ‌تاپ (فن‌ها، لوله‌های حرارتی، CPU، GPU، رم، درایو NVMe، باتری) یا رایانه‌ی رومیزی (فن‌های کیس، خنک‌کننده، مادربرد، کارت گرافیک، رم، درایوها، منبع تغذیه)، با چیدمانی مثل خانواده‌ی مدل یا اندازه‌ی مادربردت، و عددهای زنده‌ی هر قطعه کنارش.
- **روی هر قطعه کلیک کن** تا داخلش را ببینی: مشخصات، نمودار زنده و یک نکته‌ی ساده (مثلاً «۲ اسلات خالی است؛ بعداً می‌توانی رم اضافه کنی»). برای درایو **پارتیشن‌هایش** هم فهرست می‌شود؛ باتری شارژ، نرخ شارژ/دشارژ، ظرفیت‌ها، سلامت و تعداد چرخه را نشان می‌دهد (همان چیزی که خود باتری گزارش می‌دهد - به‌جای ۰ ساختگی «گزارش نشده» نوشته می‌شود).
- **مصرف لحظه‌ای** در سمت دیگر: کارت‌های GPU و CPU با نمودار زنده‌ی یک دقیقه‌ی آخر، رم، ذخیره‌سازی، خواندن/نوشتن دیسک، شبکه با مصرف امروز و آخرین جلسه‌ی بازی.
- **نمای سه‌بعدی** (شخصی‌سازی > نمای سه‌بعدی، پیش‌فرض خاموش؛ کارت گرافیک لازم دارد): همان رایانه به‌صورت مدل سه‌بعدی زنده. تراشه‌ها با دمایشان می‌درخشند و فن‌ها با دور واقعی‌شان می‌چرخند. **بکش** تا بچرخد، با **چرخ ماوس** زوم کن، با **دابل‌کلیک** برگردان. **روی یک قطعه کلیک کن** (روی مدل یا برچسبش): بیرون می‌آید و روشن می‌ماند، بقیه کم‌نور می‌شوند و دوربین نزدیک می‌شود - در لپ‌تاپ خنک‌کننده از روی تراشه کنار می‌رود، رم کج و بیرون می‌آید، درایو M.2 بالا می‌پرد و باتری سلول‌هایش را نشان می‌دهد؛ در دسکتاپ کارت گرافیک فن‌هایش را به سمت تو می‌چرخاند و خنک‌کننده و رم بیرون می‌آیند. هر بار اجرا با نمای دوبعدی شروع می‌شود؛ روشن کردن سه‌بعدی اینتروی سه‌بعدی را پخش می‌کند و خاموش کردنش اینتروی دوبعدی را پخش می‌کند و صحنه‌ی سه‌بعدی را از حافظه آزاد می‌کند.
- **انیمیشن شروع** (شخصی‌سازی): یک اینتروی کوتاه موقع اجرا - نشان Lmonitor، برند رایانه‌ات و آنچه شناسایی شد («شناسایی شد: دسکتاپ · مادربرد · CPU · GPU»)، بعد روی خانه می‌نشیند. یک کلیک یا یک کلید ردش می‌کند.
- خانه‌ی کلاسیک (کارت خوش‌آمد، نکته‌های هوشمند، نمودار عملکرد) هنوز هست: شخصی‌سازی > صفحه‌ی خانه.

### اورلی چه چیزهایی نشان می‌دهد

| گروه | موارد |
|---|---|
| **FPS** | FPS، میانگین، ۱٪ Low، فریم‌تایم، نمودار زنده‌ی فریم‌تایم |
| **GPU** | مصرف، دما، توان، کلاک، VRAM |
| **CPU** | مصرف، دما، توان، کلاک |
| **RAM** | درصد مصرف، مقدار مصرفی / کل، Swap |
| **NET** | سرعت دانلود و آپلود (MB/s یا Mbps) |

هر مورد جداگانه روشن یا خاموش می‌شود؛ پیش‌تنظیم‌های *Density* (Compact / Balanced / Detailed) کل مجموعه را با یک کلیک عوض می‌کنند. عددها با بار و دما زرد / قرمز می‌شوند. افقی یا عمودی، هر جای صفحه با کشیدن، انتخاب مانیتور، **حالت F9** (با زدن F9 چند ثانیه پایین می‌آید)، و کلیک از رویش رد می‌شود.

### اورلی نمودار

**نمودارهای خطی زنده** روی بازی - FPS، فریم‌تایم، دما، مصرف و توان GPU / CPU، تا ۶ تا در هر نمودار و دو نمودار جدا. *لحظه‌ای* (۱۰ ثانیه‌ی آخر) یا *۱ دقیقه*، ظاهر HUD گیمینگ یا ساده، ۷ تم رنگی، جابه‌جایی با کشیدن لبه‌ی بالا، و **F10** برای نمایش / پنهان. با nvidia-smi و شمارنده‌های ویندوز مقایسه شده (میانگین اختلاف دمای GPU ۰٫۳ درجه).

### سبک روی بازی

اندازه‌گیری روی لپ‌تاپ سازنده (RTX 4070 Laptop + Intel Iris Xe، صفحه‌ی ۱۴۴ هرتز):
- پنجره روی کارت گرافیکی کشیده می‌شود که به صفحه وصل است، نه کارت گرافیک بازی، و وقتی بازی تمام‌صفحه جلوست کاملاً متوقف می‌شود.
- وقتی فقط آیکن کنار ساعت باز است حدود ۰٫۵۵٪ یک هسته‌ی CPU و با نوار اورلی حدود ۰٫۹٪ مصرف می‌کند.
- خانه برای هر چیزی که حرکت می‌کند فقط یک ساعت دارد: خانه‌ی دوبعدی حدود ۲۱٪ یک هسته، خانه‌ی سه‌بعدی حدود ۳۵ تا ۳۹٪ (۶۲ فریم در ثانیه)، صفحه‌های دیگر ۲ تا ۶٪. هنگام بازی هیچ چیزی از خانه کشیده نمی‌شود.
- زیر بار کامل فریز نمی‌کند، RivaTuner پروفایل «وصل نشو» می‌گیرد و PresentMon فقط فریم‌تایم را دنبال می‌کند.

هنوز اندازه‌گیری نشده: اثر روی FPS در بازی‌های واقعی (لطفاً تجربه‌ات را گزارش کن).

### پنجره‌ی برنامه

- **نمودارها** و **سخت‌افزار:** نمودارهای زنده و اطلاعات کامل CPU، GPU، حافظه، ذخیره‌سازی، شبکه و سیستم؛ **هشدار** وقتی قطعه‌ای خیلی داغ می‌شود، از گرما کند می‌شود یا حافظه تقریباً پر است.
- **مصرف اینترنت:** دانلود و آپلود هر روز، هر ساعت و هر برنامه (از سوابق خود ویندوز).
- **جلسه‌ها:** یک ردیف برای هر بازی؛ هر جلسه یک گزارش دارد (میانگین FPS، ۱٪ / ۰٫۱٪ Low، دما، توان)، اینکه چه چیزی نرخ فریم را محدود کرد، چه چیزی احتمالاً کمک می‌کند، مقایسه با جلسه‌های قبلی، *اجرای بنچمارک*، *ذخیره به‌صورت عکس* و *خروجی برای تحلیل هوش مصنوعی*.
- **بررسی رایانه:** اسکن فقط‌خواندنی با امتیاز سلامت قابل‌توضیح و خروجی HTML / JSON.
- **بهینه‌ساز:** تغییرهای امن و برگشت‌پذیر (برنامه‌های استارتاپ، طرح برق، پیش‌تنظیم‌ها، فایل‌های موقت) با **Undo**؛ بدون دست‌کاری سرویس‌ها، پاک‌سازی دسته‌جمعی رجیستری یا اورکلاک.
- **ذخیره‌سازی:** چه چیزی فضا گرفته؛ پاک‌سازی قبل از حذف نشان می‌دهد چقدر آزاد می‌شود.
- **شخصی‌سازی:** روشن یا تیره، رنگ اصلی، اندازه‌ی رابط، **انگلیسی یا فارسی** (راست‌به‌چپ)، سبک صفحه‌ی خانه، نمای سه‌بعدی، انیمیشن شروع و اجرا با ویندوز.
- **آپدیت:** موقع اجرا و هر ۳ ساعت در GitHub Releases دنبال نسخه‌ی جدید می‌گردد.

همه‌چیز در `%APPDATA%\Lmonitor\settings.json` ذخیره می‌شود.

### نیازمندی‌ها

- ویندوز ۱۰ / ۱۱، ۶۴ بیتی، با **دسترسی ادمین** (برای سنسورهای سخت‌افزار).
- **دما و توان CPU** روی بسیاری از پردازنده‌ها به درایور [PawnIO](https://pawnio.eu) نیاز دارد (نصب‌کننده پیشنهادش می‌دهد). **FPS** با [PresentMon](https://github.com/GameTechDev/PresentMon) همراه برنامه گرفته می‌شود.
- **نمای سه‌بعدی** یک کارت گرافیک واقعی (DirectX 11) لازم دارد؛ بدون آن Lmonitor دوبعدی می‌ماند.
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

[docs/BUILD.md](docs/BUILD.md) را ببین: `build_qt.bat` پوشه‌ی برنامه را می‌سازد و `build_installer_qt.bat` فایل `Lmonitor_Setup_<version>.exe` را هم می‌سازد (به [Inno Setup 6.3+](https://jrsoftware.org/isdl.php) نیاز دارد).

### ساختار پروژه

| مسیر | توضیح |
|---|---|
| `lmonitor/engine.py` | موتور داده: سنسورها، تنظیمات، تاریخچه، جلسه‌ها، بررسی رایانه، بهینه‌ساز، ذخیره‌سازی |
| `lmonitor/backend.py` | لایه‌ی بدون رابط بین موتور و رابط کاربری |
| `lmonitor/hardware_layout.py`، `hw_ident.py`، `partitions.py` | داخل رایانه‌ات چه هست: بدنه، ماژول‌های رم، درایوها، پارتیشن‌ها، فن‌ها |
| `lmonitor/qt/` | رابط Qt (PySide6 + QML) |
| `lmonitor/qt/qml/yourpc/` | صفحه‌ی خانه‌ی «رایانه‌ی تو» (دوبعدی) |
| `lmonitor/qt/qml/intro3d/`، `lmonitor/qt/intro3d*.py` | اینتروی سه‌بعدی و مدل سه‌بعدی زنده (Qt Quick 3D) |
| `installer/`، `tools/`، `tests/`، `docs/` | اسکریپت نصب، ابزار ساخت، تست‌ها، یادداشت‌ها |

### گزارش باگ و مشارکت

یک [Issue](https://github.com/unrealhamed/Lmonitor/issues) باز کن و نسخه‌ی ویندوز، مدل GPU / CPU، نسخه‌ی Lmonitor و اگر وجود دارند فایل‌های `error.log` / `qt_error.log` از `%APPDATA%\Lmonitor` را بنویس. [CONTRIBUTING.md](CONTRIBUTING.md) را ببین.

### منابع

[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) (سنسورها، MPL-2.0)، [PresentMon](https://github.com/GameTechDev/PresentMon) (FPS، MIT)، [PawnIO](https://pawnio.eu) (درایور، GPL-2.0 با یک استثنا)، PySide6 / Qt (همراه با Qt Quick 3D)، psutil، pythonnet و nvidia-ml-py. جزئیات: [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).

ساخته‌شده توسط یک توسعه‌دهنده‌ی تازه‌کار به نام [unrealhamed](https://github.com/unrealhamed).

</div>
