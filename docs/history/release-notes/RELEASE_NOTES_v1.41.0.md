**Title:** Lmonitor 1.41.0 - share your games, test your cooling

---

**Share a game as a picture, test your cooling in five minutes, and know when your PC slowed down from heat.**

⬇ Download `Lmonitor_Setup_1.41.0.exe` below · Windows 10 / 11, 64-bit · installs over the old version, your settings stay.

### New
- **Share a game** - Sessions > Share makes a clean picture of a game with your real FPS, lows, frame-time line and temperatures: story or wide, dark or light, English or Persian. Nothing is uploaded.
- **5-minute cooling test** - Tools > Cooling test puts a full load on the processor, the graphics card or both for five minutes and gives each a score; run it before and after cleaning and see the difference by itself. It only loads and reads: no fan or clock is touched.
- **Slowed down by heat** - game reports now say when the graphics card slowed itself down to stay cool (from the NVIDIA driver), with what helps.
- **What held your game back** - every session now shows, moment by moment, whether an FPS cap, the graphics card, the processor, power or heat set your frame rate; loading screens and menus are left out. Each drop says its likely cause and how sure it is, with a tip.
- **Overlay in one click** - pick Minimal, Full, Dashboard, Graph or Custom (the bar with your own numbers, kept when you try another one) and see it live; everything else is under Advanced settings.
- **F9 on / off** - F9 turns the overlay on and off in a game, and it slides in and out from the nearest screen edge.
- **Every "--" explains itself** - a small i next to a missing reading tells you why, with a fix button when there is one.

### Better
- **First start** - three short screens: which sensors work, pick your overlay, your hotkey.
- **Errors** - when Lmonitor runs into an error, it offers a ready report; you read the whole text first and send it yourself.
- **Laptop drawings** - a guide for adding your laptop's drawing yourself. An ASUS TUF F15 that reports only one of its two fans now keeps its own drawing.
- **Home** - the overlay and Start with Windows sit in one box; click "Overlay" to switch the bar, the dashboard or the graph overlay on and off.
- **Lite mode for older PCs** - Settings > Appearance: solid panels, nothing moves on its own and half the redraws. Animations are now simply Full or Power saver.
- **Cooling over time** - compares your first week with your last week (it needed 6 weeks before), and is on Home too.
- **Cooling test** - select saved tests and delete them, like sessions.
- **Sessions** - each report opens with how the game went in one coloured line, Compare and Share at the top, and the hottest temperatures beside the FPS; the chart marks every sharp drop, the 1% low and where the card slowed from heat. The list groups sessions by day, colours each against the game's usual and shows its FPS as a small line.
- **Overlay page** - the graph overlay's settings are under Advanced; dragging the overlay in the preview no longer scrolls the page.

### Fixed
- A VPN (Surfshark) and other apps that keep redrawing were recorded as games.
- The Persian hint in the cooling test's name field was drawn mirrored.

<details><summary>For developers</summary>

- New engine part `engine/coolingtest.py` (bounded CPU load through ntdll's CRC on every core; stops at 95 / 87 °C, on error and on exit).
- `SessionRecorder` records `g_therm` (NVML clock-throttle reasons, thermal bits); `SessionReport.throttling()` / `throttle_line()`.
- `engine.ErrorReport` (sanitised `error.log` entries, prefilled issue link); settings `err_offer`, `err_seen`.
- `tools/validate_chassis.py`, `docs/CONTRIBUTING_LAPTOP_MAPS.md`, issue + pull request templates.
- `components/HudSettings.qml` replaces `pages/HudPage.qml`; `CoolingTrend` windows 7 / 7 / 8 days; `SessionRecorder.IGNORE` grew; `hardware_layout.chassis` keeps the family when fewer fans are reported.
- Tests `test_phase82` - `test_phase85`; removed `FitBar.qml`, `Gauge.qml`, the hidden 3D slides.
</details>

---

<div dir="rtl">

**یک بازی را به‌صورت عکس به اشتراک بگذار، خنک‌کننده را در پنج دقیقه آزمایش کن و بفهم کی رایانه به خاطر گرما کند شد.**

⬇ فایل `Lmonitor_Setup_1.41.0.exe` را از پایین دانلود کن · ویندوز ۱۰ / ۱۱، ۶۴ بیتی · روی نسخه‌ی قبلی نصب می‌شود و تنظیم‌هایت می‌مانند.

### تازه
- **اشتراک یک بازی** - جلسه‌ها > اشتراک‌گذاری یک عکس تمیز از بازی با FPS واقعی، پایین‌ترین‌ها، خط زمان فریم و دماها می‌سازد: استوری یا عریض، تیره یا روشن، فارسی یا انگلیسی. هیچ چیزی آپلود نمی‌شود.
- **آزمون ۵ دقیقه‌ای خنک‌کننده** - ابزارها > آزمون خنک‌کننده پنج دقیقه پردازنده، کارت گرافیک یا هر دو را زیر بار کامل می‌برد و به هر کدام امتیاز می‌دهد؛ قبل و بعد از سرویس اجرا کن و فرقش را خودش نشان می‌دهد. فقط بار می‌گذارد و می‌خواند: به هیچ فن یا فرکانسی دست نمی‌زند.
- **کند شدن به خاطر گرما** - گزارش بازی‌ها حالا می‌گوید کی کارت گرافیک برای خنک ماندن خودش را کند کرد (از گزارش خود درایور NVIDIA)، همراه با کاری که کمک می‌کند.
- **چه چیزی جلوی بازی‌ات را گرفت** - هر جلسه حالا لحظه‌به‌لحظه نشان می‌دهد سقف FPS، کارت گرافیک، پردازنده، توان یا گرما نرخ فریم را تعیین کرد؛ صفحه‌های بارگذاری و منوها کنار گذاشته می‌شوند. هر افت علت احتمالی و میزان اطمینانش را می‌گوید، همراه با یک توصیه.
- **اورلی با یک کلیک** - یکی از حالت‌های ساده، کامل، داشبورد، نمودار یا دلخواه (نوار با عددهای خودت که با امتحان حالت دیگر هم می‌ماند) را انتخاب کن و زنده ببین؛ بقیه در تنظیمات پیشرفته است.
- **روشن و خاموش با F9** - در بازی F9 اورلی را روشن و خاموش می‌کند و اورلی با حرکت از نزدیک‌ترین لبه‌ی صفحه وارد می‌شود و بیرون می‌رود.
- **هر «--» دلیلش را می‌گوید** - یک i کوچک کنار عددی که نیست دلیلش را می‌گوید و اگر راه‌حلی باشد، دکمه‌اش را هم نشان می‌دهد.

### بهتر
- **اولین اجرا** - سه صفحه‌ی کوتاه: کدام سنسورها کار می‌کنند، انتخاب اورلی، کلید میان‌بُر.
- **خطاها** - وقتی Lmonitor به خطایی بخورد، یک گزارش آماده پیشنهاد می‌دهد؛ اول کل متن را می‌خوانی و خودت می‌فرستی.
- **نقشه‌ی لپ‌تاپ‌ها** - یک راهنما برای اینکه خودت نقشه‌ی لپ‌تاپت را اضافه کنی. ASUS TUF F15 که فقط یکی از دو فنش را گزارش می‌کند حالا نقشه‌ی خودش را می‌گیرد.
- **خانه** - اورلی و اجرا با شروع ویندوز در یک کادرند؛ روی «اورلی» بزن تا نوار، داشبورد یا اورلی نمودار را جدا روشن و خاموش کنی.
- **حالت سبک برای سیستم‌های ضعیف** - تنظیمات > ظاهر: پنل‌های مات، بدون حرکت خودبه‌خودی و با نصف دفعه‌های کشیدن. انیمیشن‌ها حالا فقط «کامل» یا «کم‌مصرف»اند.
- **خنک‌کننده در طول زمان** - هفته‌ی اول را با هفته‌ی آخر مقایسه می‌کند (قبلاً ۶ هفته صبر لازم داشت) و در خانه هم هست.
- **آزمون خنک‌کننده** - آزمون‌های ذخیره‌شده را مثل جلسه‌ها انتخاب و پاک کن.
- **جلسه‌ها** - هر گزارش با یک خط رنگی می‌گوید بازی چطور بود، «مقایسه» و «اشتراک‌گذاری» بالا هستند و داغ‌ترین دماها کنار FPS آمده‌اند؛ روی نمودار هر افت شدید، خط ۱٪ پایین و جایی که کارت از گرما کند شد علامت دارد. فهرست جلسه‌ها را بر اساس روز می‌چیند، هر کدام را با حالت معمول همان بازی رنگ می‌کند و FPS آن را با یک نمودار کوچک نشان می‌دهد.
- **صفحه‌ی اورلی** - تنظیمات اورلی نمودار در بخش پیشرفته است؛ کشیدن اورلی در پیش‌نمایش دیگر صفحه را جابه‌جا نمی‌کند.

### رفع شد
- یک VPN (Surfshark) و برنامه‌های دیگری که مدام صفحه را دوباره می‌کشند به‌عنوان بازی ثبت می‌شدند.
- متن راهنمای فارسی در کادر نام آزمون خنک‌کننده برعکس نشان داده می‌شد.

</div>
