# Lmonitor v1.29.0

A release of polish rather than size: one new tool that answers a real question, clearer pages, a lighter background and a faster start. The 2D laptop and desktop maps are unchanged.

## English

### New: "Is something slowing my PC right now?"
On the PC check page, and in the tray menu as *Why is my PC slow?*. Lmonitor watches the PC for about 4 seconds and says what slows it down right now, in plain words and with what you can do about it:
- programs keeping the processor busy, named, with copies such as 20 × `chrome.exe` added up;
- memory almost full (including the commit limit), biggest programs first;
- drives busy, and the program reading / writing most;
- Windows' own background work: Defender scans, Windows Update, search indexing, OneDrive, Office updates;
- the processor at its heat limit, or the graphics card held down by heat (the driver's own flag);
- Battery saver on, or running on battery.

It only reads; nothing is closed or changed. All programs are read in one Windows call (about 6 ms), so protected ones such as the virus scanner are seen too.

### Clearer
- **PC check:**
  - *Needs attention* counts only warnings and notices; information is listed apart as *Good to know*.
  - An unexplained *Rebuild* button is gone, and the page scrolls.
- **Hardware > Network:** your real network cards. Windows' virtual / VPN / filter layers - the same traffic shown again and again - are counted in one line.
- **Hardware > Sensors:** every fan Lmonitor can read, the ASUS laptop fan driver included. Before, it said "no readable fan sensor" on laptops where Lmonitor read the fans everywhere else.
- **Hardware > System:** a meaningless "Publisher: Not set" row is gone.
- **Tray menu:** in the window's language (it was English only).
- **Graph overlay page:** the description says how the charts really behave now.

### Lighter and faster
- **NVIDIA card read once.** The board-sensor reader also updated an NVIDIA card through the sensor library every 2 s, which took about 50 ms each time and gave nothing NVML does not. It now reads the card only for AMD / Intel or when NVML lacks a value. The card's fan speeds come from NVML.
  - Background CPU on the author's laptop: about 2.1 % → 1.0 % of one core with a page open, 1.6 % → 0.9 % with the window hidden.
- **Idle mode.** When nothing of Lmonitor is on screen (window closed, overlays off), the CPU sensors follow the background sampler's pace (every 3.5 s instead of every second), and the drive / board sensors are not woken just to fill the fan history. Alerts and game sessions keep working. With administrator rights these reads go through the driver: the closed app measured 3 - 7 % of a core before this change on the author's laptop.
- **Faster start.** The sensor library (.NET, the driver, every CPU / GPU sensor) opens on its own thread. The window appears after about 1.1 s instead of 1.6 s.
- **Memory:** no leak found. After visiting every page 10 times, memory stayed level at about 345 MB.

### Code
- Removed unused code: five interface functions nothing called, and the layout re-detection.
- New tests: `tests/test_phase67.py` (48 checks); 47 test files pass.

## فارسی

### تازه: «آیا چیزی همین حالا رایانه‌ام را کند کرده است؟»
در صفحه‌ی بررسی رایانه، و در منوی آیکن کنار ساعت با عنوان «چرا رایانه‌ام کند است؟». Lmonitor حدود ۴ ثانیه رایانه را زیر نظر می‌گیرد و به زبان ساده می‌گوید همین حالا چه چیزی آن را کند کرده و چه کاری از دستت برمی‌آید:
- برنامه‌هایی که پردازنده را مشغول کرده‌اند، با نام؛
- پر شدن حافظه؛
- مشغول بودن درایوها؛
- کارهای پس‌زمینه‌ی ویندوز (اسکن ویروس، به‌روزرسانی، فهرست‌کردن فایل‌ها، OneDrive)؛
- رسیدن پردازنده یا کارت گرافیک به مرز دمایی؛
- صرفه‌جویی باتری.

فقط می‌خواند و چیزی را نمی‌بندد یا تغییر نمی‌دهد.

### روشن‌تر
- **بررسی رایانه:** فقط هشدارها و تذکرها را «نیاز به توجه» می‌شمارد و اطلاعات را جدا زیر «خوب است بدانی» می‌آورد. دکمه‌ی مبهم «Rebuild» حذف شد.
- **سخت‌افزار:**
  - کارت شبکه‌ی واقعی را به جای همه‌ی لایه‌های مجازی نشان می‌دهد.
  - همه‌ی فن‌هایی را که Lmonitor می‌خواند فهرست می‌کند.
  - ردیف بی‌معنی «Publisher» حذف شد.
- **منوی آیکن کنار ساعت** به زبان برنامه است.

### سبک‌تر و سریع‌تر
- **خواندن یک‌باره‌ی کارت NVIDIA.** کارت گرافیک NVIDIA دیگر هر ۲ ثانیه یک بار اضافه از راه کتابخانه‌ی سنسور خوانده نمی‌شود؛ هر بار حدود ۵۰ میلی‌ثانیه طول می‌کشید.
  - مصرف پس‌زمینه: با یک صفحه‌ی باز از حدود ۲٫۱٪ به ۱٫۰٪ یک هسته، و با پنجره‌ی پنهان از ۱٫۶٪ به ۰٫۹٪.
- **حالت بیکار.** وقتی هیچ چیزی از Lmonitor روی صفحه نیست، سنسورهای CPU هر ۳٫۵ ثانیه خوانده می‌شوند (به جای هر ثانیه) و سنسورهای درایو و مادربرد فقط برای پر کردن تاریخچه‌ی فن بیدار نمی‌شوند. هشدارها و ضبط جلسه‌های بازی کار می‌کنند. با دسترسی مدیر، برنامه‌ی بسته پیش از این تغییر ۳ تا ۷٪ یک هسته مصرف می‌کرد.
- **شروع سریع‌تر.** کتابخانه‌ی سنسور در پس‌زمینه باز می‌شود و پنجره حدود ۱٫۱ ثانیه پس از اجرا دیده می‌شود، به جای ۱٫۶ ثانیه.
- **حافظه:** نشتی پیدا نشد؛ پس از ۱۰ بار گشتن در همه‌ی صفحه‌ها ثابت ماند.
