# Lmonitor v1.28.2

## English

- **FPS keeps up with the game.**
  - Root cause: the overlay's FPS was the average of the second that ended at *now minus the worst frame delay of the last 4 s* (up to 4.5 s), and a game that stopped presenting kept its last number for 5 s. A sudden drop showed up seconds late.
  - Now FPS is measured over the newest 0.5 s of frames. Each frame carries its exact time from PresentMon (`--qpc_time_ms`).
  - When a game stops presenting, the elapsed time counts as a frame in progress, so the number falls at once.
  - The bar refreshes 5 times a second instead of 3.
  - Simulation with 1 s frame batches: a 144 → 30 FPS drop shows after 1.0 s (was 1.8 s), a freeze after 2.0 s (was 3.2 s).
  - What remains is how Windows' event tracing delivers frames (about once a second).
- **Fan speeds in both overlays.**
  - The overlay bar has a FAN group with every fan the PC reports, e.g. `CPU 2500 · GPU 2700 rpm`.
  - The graph overlay has a *Fans* chart with one line per fan.
  - A fan whose sensor gives nothing shows `--`; no fans reported shows `N/A`.
- **Charts without holes or steps.**
  - A real-time chart or overlay no longer opens with a 1-2 s hole: the data thread is woken at once.
  - Once-a-second values are stored once, when they are new, instead of 4 times in real time.
  - CPU usage is really read 4 times a second in real time.
  - Fan speeds are stored at the time they were read. They are read every second while a fan display is on screen.
- **Lighter animations.**
  - The shared chart clock now ticks only as often as a line moves about 0.6 px, and not at all when no chart is on screen. Before, it ticked 62 times a second always.
  - Graphs page, 1-minute view: 21 % → 10 % of one core, 67 → 28 redraws a second.
  - Real-time graph overlay: 51 → 39 redraws a second.
- **Desktop map.**
  - Every label uses one set of sizes, kept about the same on screen at any window size (before: about 7 px in a small window, 22 px in a big one).
  - Drives and the power supply show a main value too.
  - No letter spacing in Persian.
  - The RAM label no longer runs into the graphics card's slot.
- **The laptop view is unchanged.**

## فارسی

- **FPS که از بازی عقب نمی‌ماند.**
  - علت: عدد FPS میانگین ثانیه‌ای بود که در «حالا منهای بدترین تأخیر رسیدن فریم در ۴ ثانیه‌ی اخیر» (تا ۴٫۵ ثانیه) تمام می‌شد، و بازی‌ای که فریم نمی‌فرستاد ۵ ثانیه عدد قبلی‌اش را نگه می‌داشت. برای همین افت ناگهانی چند ثانیه دیر دیده می‌شد.
  - حالا FPS روی ۰٫۵ ثانیه‌ی تازه‌ترین فریم‌ها حساب می‌شود و هر فریم زمان دقیق خودش را از PresentMon دارد.
  - وقتی بازی فریم نمی‌فرستد، همان زمان به‌عنوان فریمِ در حال کشیدن حساب می‌شود و عدد بی‌درنگ پایین می‌آید.
  - نوار اورلی ۵ بار در ثانیه به‌روز می‌شود، به جای ۳ بار.
  - در شبیه‌سازی: افت ۱۴۴ به ۳۰ بعد از ۱٫۰ ثانیه دیده می‌شود (قبلاً ۱٫۸ ثانیه) و هنگ بعد از ۲٫۰ ثانیه (قبلاً ۳٫۲ ثانیه).
- **دور فن‌ها در هر دو اورلی.**
  - نوار اورلی گروه FAN دارد با همه‌ی فن‌ها، هر کدام با نام و دورش.
  - اورلی نمودار یک نمودار «فن‌ها» دارد که برای هر فن یک خط می‌کشد.
  - فنی که سنسورش چیزی نمی‌دهد «--» نشان می‌دهد.
- **نمودارهای بدون سوراخ و پله:**
  - نمودار لحظه‌ای دیگر با یک جای خالی باز نمی‌شود.
  - هر عدد یک بار و در زمان خوانده‌شدنش ثبت می‌شود.
  - مصرف CPU در حالت لحظه‌ای واقعاً ۴ بار در ثانیه خوانده می‌شود.
- **انیمیشن‌های سبک‌تر.**
  - ساعت مشترک نمودارها فقط به اندازه‌ی حرکت واقعی خط تیک می‌زند و وقتی نموداری روی صفحه نیست کاملاً می‌ایستد.
  - صفحه‌ی نمودارها در حالت ۱ دقیقه از ۲۱٪ به ۱۰٪ یک هسته رسیده است.
- **نقشه‌ی رومیزی:**
  - همه‌ی برچسب‌ها یک دسته اندازه دارند و در هر اندازه‌ی پنجره روی صفحه تقریباً هم‌اندازه می‌مانند.
  - درایوها و منبع تغذیه هم عدد اصلی دارند.
  - فاصله‌ی حروف فارسی دیگر از هم جدا نیست.
- **نمای لپ‌تاپ تغییری نکرده است.**
