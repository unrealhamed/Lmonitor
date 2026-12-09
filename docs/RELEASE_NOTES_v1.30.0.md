# Lmonitor v1.30.0

Four focused changes: FPS in real time, the GPU hot spot, a cleaner overlay and sensible temperature colors. Nothing else was changed.

## English

### FPS in real time
- **Root cause:** PresentMon writes every frame at once, but Windows' event session hands the frames over in batches of about one second (64 KB buffers, no flush timer). The overlay's FPS was therefore up to a second late.
- **Fix:** while an overlay shows FPS or frame time, Lmonitor asks Windows to flush that session every 0.1 s. The FPS window is 0.25 s instead of 0.5 s. The overlay now follows the game within about 0.2 s.
- A program that draws to two windows (two swap chains) no longer shows double the FPS: only its busiest swap chain is counted.
- The flush needs administrator rights, like the FPS reading itself.

### GPU hot spot
- The hottest point of the graphics chip, read through the NVIDIA driver (NVAPI), next to the GPU temperature in the overlay bar, the graph overlay, the Graphs page, Your PC (stats, overview and map labels) and the dashboard.
- Shown only when the card reports it; otherwise it is hidden, never guessed.
- In a saved overlay order, the new item appears right after the GPU temperature, not at the end.

### A cleaner overlay
- Group names (CPU, GPU, FPS, RAM, FAN ...) are full size and bold in their group color.
- Values are bold and colored; units and short labels are full size but quieter.
- Thin 1 px lines replace the separators; one space between items. The bar is no longer than in 1.29.
- The font chosen in Personalize is now really used by the overlay bar.

### Sensible temperature colors
- White is normal, yellow warm, red hot, dark red at the limit.
- Each part has its own limits (°C, yellow / red / dark red):
  - CPU 75 / 88 / 95
  - GPU 72 / 81 / 87
  - GPU hot spot 85 / 95 / 105
  - Drive 55 / 65 / 75
  - Board 70 / 85 / 95
- Used everywhere temperatures are shown.

### Code and tests
- New `lmonitor/nvhot.py` (NVAPI hot spot), `FpsMonitor` flush thread and main swap chain choice in `engine.py`.
- New `tests/test_phase69.py` (43 checks); all 49 test files pass.
- Not verified on other hardware: the hot spot needs an NVIDIA card that reports it.

## فارسی

### FPS لحظه‌ای
- **علت اصلی:** PresentMon هر فریم را فوراً می‌نویسد، ولی جلسه‌ی رویداد ویندوز فریم‌ها را دسته‌ای و تقریباً هر یک ثانیه یک بار تحویل می‌داد. برای همین FPS اورلی تا یک ثانیه عقب بود.
- **راه حل:** تا وقتی اورلی FPS یا زمان فریم را نشان می‌دهد، Lmonitor هر ۰٫۱ ثانیه از ویندوز می‌خواهد آن جلسه را خالی کند. بازه‌ی FPS هم ۰٫۲۵ ثانیه شد. حالا اورلی در حدود ۰٫۲ ثانیه بازی را دنبال می‌کند.
- برنامه‌ای که در دو پنجره رسم می‌کند دیگر FPS دو برابر نشان نمی‌دهد.
- این کار مثل خود خواندن FPS به دسترسی مدیر (Administrator) نیاز دارد.

### نقطه‌ی داغ GPU
- داغ‌ترین نقطه‌ی تراشه‌ی گرافیک (از راه درایور NVIDIA) کنار دمای GPU در اورلی، اورلی نموداری، صفحه‌ی نمودارها، «رایانه‌ی شما» و داشبورد.
- فقط وقتی کارت آن را گزارش کند نشان داده می‌شود؛ حدس زده نمی‌شود.

### اورلی تمیزتر
- نام گروه‌ها (CPU، GPU، FPS، RAM، FAN و ...) درشت و پررنگ با رنگ گروه.
- عددها پررنگ و رنگی؛ واحدها و برچسب‌ها هم‌اندازه ولی کم‌رنگ‌تر.
- خط‌های نازک به جای جداکننده‌ها؛ نوار از نسخه‌ی ۱٫۲۹ بلندتر نیست.
- فونتی که در شخصی‌سازی انتخاب می‌کنید حالا واقعاً روی نوار اورلی اعمال می‌شود.

### رنگ منطقی دما
- سفید عادی، زرد گرم، قرمز داغ، قرمز تیره در مرز تحمل.
- هر قطعه مرز خودش را دارد: CPU ۷۵/۸۸/۹۵، GPU ۷۲/۸۱/۸۷، نقطه‌ی داغ ۸۵/۹۵/۱۰۵، درایو ۵۵/۶۵/۷۵، برد ۷۰/۸۵/۹۵ درجه.

### کد و تست
- تست تازه‌ی `tests/test_phase69.py` (۴۳ بررسی)؛ هر ۴۹ فایل تست قبول شدند.
