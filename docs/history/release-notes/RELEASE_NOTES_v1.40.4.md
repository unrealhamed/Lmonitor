# Lmonitor 1.40.4

Download `Lmonitor_Setup_1.40.4.exe` below. Windows 10 (1809 or newer) / 11, 64-bit, administrator rights.
This is a required update: 1.40.x installs it by itself.

## New
- **Cooling over time** (Hardware): is the cooling still as good as in the PC's first month? Not one
  game decides: every game of 10 minutes or longer is compared with the first month's sessions at about
  the same power (within 12 %) and the same load (within 15 points), from any game - the same watts at a
  higher temperature means the heat leaves worse. The middle of at least 4 such comparisons from the
  last month decides "as before", "a little warmer" or "runs hotter"; at 6° or more Home suggests
  cleaning the fans and new thermal paste. The points are kept in cooling.json (the session list keeps
  only the newest 200).
- **Ask for this drawing**: next to the model of a laptop that is not in the list, one click opens a
  ready-made GitHub issue with its model, processor and graphics card (you see it and send it yourself).
- When the inside of your laptop is not in Lmonitor's list yet, its exact model (maker, model and
  board, as the firmware names them) is written under the drawing, with a Copy button.

## Fixed
- Drive details (NVMe, SATA SSD, hard disk): the read / write bars slide instead of jumping at each
  reading, and read / write are blue / amber like on Home.
- No SSD or hard disk was shown on some slower PCs, neither on Home nor on Hardware: Windows'
  storage list (Get-PhysicalDisk) took longer than Lmonitor waited. The drives are now read from
  the storage drivers themselves, in a few milliseconds: NVMe, SATA SSD and hard disks, their size
  and their drive letters. Windows' health of each drive is added a moment later.
- The first reading of your PC is much faster: one PowerShell instead of seven one after another,
  and no slow processor query (the CPU's name comes from the registry).

## Lighter
- Settings > Animations > **Power saver**: everything still moves, 30 steps a second - about half the
  processor of Full on Home.
- Moving things (fans, air, live lines) step about 60 times a second instead of on every frame of the screen:
  on a 144 Hz screen Home used ~3.7 % of the processor, now ~1.6-1.9 %; Graphs ~1.9 % -> ~0.5-0.95 %.
- While a game is recorded, the Sessions page no longer rebuilds its whole list every second.
- The tool pages (Sessions, Optimizer, Storage, PC check) stop looking for changes while the window is hidden,
  minimized or behind a game.
- The overlay bar's timer runs once a second instead of 25 times when F9 is not used.
- Fixed a binding loop in the start animation.

## Under the hood
- The engine (one 8,500-line file) is now a package with one file per subject (sensors, FPS, network,
  sessions, optimizer, reports ...). Nothing changes for you; fixes and new features can be made faster
  and with less risk.

## Already in 1.40.3
- Every year of a laptop family that shares the same inside is recognised (for example HP Victus 15: 15-fa and 15-fb).

---

<div dir="rtl">

# Lmonitor 1.40.4 (فارسی)

فایل `Lmonitor_Setup_1.40.4.exe` را از پایین همین صفحه دانلود کنید. ویندوز ۱۰ (1809 یا جدیدتر) / ۱۱، ۶۴ بیتی، با دسترسی مدیر (administrator).
این به‌روزرسانی اجباری است: نسخه‌های 1.40.x آن را خودشان نصب می‌کنند.

## تازه‌ها
- **خنک‌کننده در طول زمان** (صفحه‌ی سخت‌افزار): آیا خنک‌کننده هنوز مثل ماه اول رایانه کار می‌کند؟ یک بازی تنها
  تصمیم نمی‌گیرد: هر بازیِ ۱۰ دقیقه یا بیشتر با جلسه‌های ماه اول در توان تقریباً یکسان (تا ۱۲٪ اختلاف) و بار
  تقریباً یکسان (تا ۱۵ واحد) مقایسه می‌شود، از هر بازی‌ای - همان وات در دمای بالاتر یعنی گرما بدتر بیرون می‌رود.
  میانه‌ی دست‌کم ۴ مقایسه از ماه گذشته نتیجه را می‌گوید: «مثل قبل»، «کمی گرم‌تر» یا «داغ‌تر کار می‌کند». از ۶ درجه
  به بالا، صفحه‌ی خانه تمیز کردن فن‌ها و خمیر سیلیکون تازه را پیشنهاد می‌دهد. داده‌ها در `cooling.json` نگه داشته
  می‌شوند (فهرست جلسه‌ها فقط ۲۰۰ تای آخر را نگه می‌دارد).
- **درخواست نقشه‌ی این لپ‌تاپ**: کنار مدل لپ‌تاپی که در فهرست نیست، با یک کلیک یک issue آماده در GitHub باز
  می‌شود با مدل، پردازنده و کارت گرافیک (خودتان آن را می‌بینید و می‌فرستید).
- وقتی داخل لپ‌تاپ شما هنوز در فهرست Lmonitor نیست، مدل دقیقش (سازنده، مدل و برد، همان‌طور که firmware
  می‌نامد) زیر نقشه نوشته می‌شود، با دکمه‌ی کپی.

## اصلاح‌ها
- جزئیات درایوها (NVMe، SSD ساتا، هارد دیسک): نوارهای خواندن / نوشتن به‌جای پرش در هر خواندن، نرم جابه‌جا
  می‌شوند و خواندن / نوشتن مثل صفحه‌ی خانه آبی / زرد هستند.
- روی بعضی رایانه‌های کندتر هیچ SSD یا هارد دیسکی نشان داده نمی‌شد، نه در خانه و نه در سخت‌افزار: فهرست
  ذخیره‌سازی ویندوز (Get-PhysicalDisk) بیشتر از زمان انتظار Lmonitor طول می‌کشید. حالا درایوها در چند میلی‌ثانیه
  مستقیم از درایورهای ذخیره‌سازی خوانده می‌شوند: NVMe، SSD ساتا و هارد دیسک، اندازه و حرف درایوشان. سلامت هر
  درایو از دید ویندوز کمی بعد اضافه می‌شود.
- اولین خواندن اطلاعات رایانه خیلی سریع‌تر است: یک PowerShell به‌جای هفت تا پشت سر هم، و بدون پرس‌وجوی کُند
  پردازنده (نام پردازنده از رجیستری خوانده می‌شود).

## سبک‌تر
- تنظیمات > پویانمایی > **کم‌مصرف**: همه‌چیز هنوز حرکت می‌کند، ۳۰ گام در ثانیه - حدود نصف مصرف پردازنده‌ی حالت
  «کامل» در صفحه‌ی خانه.
- چیزهای متحرک (فن‌ها، جریان هوا، خط‌های زنده) حدود ۶۰ بار در ثانیه گام برمی‌دارند، نه در هر فریم صفحه‌نمایش:
  روی نمایشگر ۱۴۴ هرتز، صفحه‌ی خانه حدود ۳٫۷٪ پردازنده مصرف می‌کرد و حالا حدود ۱٫۶ تا ۱٫۹٪؛ نمودارها از حدود ۱٫۹٪
  به ۰٫۵ تا ۰٫۹۵٪ رسید.
- هنگام ضبط یک بازی، صفحه‌ی جلسه‌ها دیگر هر ثانیه کل فهرستش را از نو نمی‌سازد.
- صفحه‌های ابزار (جلسه‌ها، بهینه‌ساز، فضای ذخیره‌سازی، بررسی رایانه) وقتی پنجره پنهان، کوچک‌شده یا پشت بازی
  است، دنبال تغییرات نمی‌گردند.
- زمان‌سنج نوار overlay وقتی F9 استفاده نمی‌شود، ثانیه‌ای یک بار اجرا می‌شود نه ۲۵ بار.
- یک حلقه‌ی binding در پویانمایی شروع اصلاح شد.

## زیر کاپوت
- موتور برنامه (یک فایل ۸٬۵۰۰ خطی) حالا یک package است با یک فایل برای هر موضوع (حسگرها، FPS، شبکه، جلسه‌ها،
  بهینه‌ساز، گزارش‌ها و ...). برای شما چیزی عوض نمی‌شود؛ اصلاح‌ها و امکانات تازه سریع‌تر و کم‌خطرتر ساخته می‌شوند.

## از قبل در 1.40.3
- همه‌ی سال‌های یک خانواده‌ی لپ‌تاپ که داخلشان یکی است شناخته می‌شوند (مثلاً HP Victus 15: مدل‌های 15-fa و 15-fb).

</div>
