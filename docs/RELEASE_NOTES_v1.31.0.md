# Lmonitor v1.31.0

A second overlay design (Card) and a real-time / bug audit of the path from the sensors to the overlay. The classic bar is unchanged and stays the default.

## English

### New: the Card design
- *Overlay > Design > Card*: a tile per group.
  - **FPS:** a big FPS number, the frame time at the right, Avg and 1% low, and the live frame-time line.
  - **CPU / GPU:** rings for load and temperature (and the GPU hot spot when the card reports it); power, clock and VRAM in one line under them.
  - **RAM:** a ring for the usage and the used / total amount.
  - **NET / FAN:** their numbers, one per line.
- The same items, order and warning colors as the bar. Horizontal puts the tiles side by side; vertical stacks them.
- Honest: a ring is drawn only from a real reading. A sensor without one shows `--` and an empty ring (a missing power or clock says `-- W` / `-- MHz`). No animation between readings, so nothing made-up and no lag.
- Light: the tiles are made once and only their texts and arcs change with each reading. The rings are drawn by Qt Quick Shapes (no script painting).
- Every game can keep its own design (Settings for each game).

### Real time
- **CPU sensors in a game:** the overlay's CPU temperature, power and clock were read every 2 s while a game ran. Now they are read every 1 s, but only while the overlay shows one of them. With only CPU usage shown, the sensor library is not asked more often.
- **Avg and 1% low** cover the newest 10 s, on every reading (1.30.1). While a game draws, the NVIDIA card and the network are read every 0.5 s (1.30.1).

### Fixes
- **Network speeds froze** when Windows set the clock back (time sync, time zone). Their gap was measured with the wall clock and came out negative until the clock caught up. They now use the steady clock.
- **Old network speeds shown as live:** when Windows' network table could not be read, or the reader stopped, the last speeds stayed on screen. They now show `--` until a new reading comes.
- **"Later" on the update bar did nothing:** it wrote a property that does not exist (error.log: `Cannot assign to non-existent property "laterVersion"`).
- **Sessions:** clicking a closed game rebuilt the list and deleted the clicked row mid-click, so its newest session was not opened (error.log: `page is not defined`, `Cannot read property 'pick' of undefined`).

### Tested
- 32 new automatic checks (`tests/test_phase71.py`). The full test suite is run with `python tests/run_all.py`.
- The card was drawn off-screen with real data from the author's laptop (no game running) and with sample game values.
- Not tested in a real game yet; the desktop PC map is still only tried with simulated hardware.

## فارسی

### تازه: طرح کارت
- *اورلی > طراحی > کارت*: برای هر گروه یک کاشی.
  - **FPS:** عدد بزرگ FPS، فریم‌تایم در سمت راست، میانگین و ۱٪ Low، و خط زنده‌ی فریم‌تایم.
  - **CPU / GPU:** حلقه‌های بار و دما (و نقطه‌ی داغ GPU اگر کارت گزارشش کند)؛ توان، کلاک و VRAM در یک خط زیرشان.
  - **RAM:** یک حلقه برای مصرف و مقدار مصرفی از کل.
  - **NET / FAN:** عددهایشان، هر کدام در یک خط.
- همان موارد، ترتیب و رنگ‌های هشدار نوار. افقی کاشی‌ها را کنار هم می‌گذارد و عمودی روی هم.
- صادق: حلقه فقط از یک خوانش واقعی کشیده می‌شود. حسگر بدون عدد `--` و یک حلقه‌ی خالی نشان می‌دهد (توان یا کلاک گم‌شده `-- W` / `-- MHz` می‌گوید). بین دو خوانش انیمیشنی نیست: نه عدد ساختگی، نه تأخیر.
- سبک: کاشی‌ها یک بار ساخته می‌شوند و با هر خوانش فقط متن‌ها و کمان‌ها عوض می‌شوند. حلقه‌ها با Qt Quick Shapes کشیده می‌شوند (بدون نقاشی با اسکریپت).
- هر بازی می‌تواند طرح خودش را نگه دارد (تنظیمات جدا برای هر بازی).

### لحظه‌ای
- **حسگرهای CPU در بازی:** دما، توان و کلاک CPU در اورلی هنگام بازی هر ۲ ثانیه خوانده می‌شدند. حالا هر ۱ ثانیه خوانده می‌شوند، اما فقط وقتی اورلی یکی از آن‌ها را نشان می‌دهد. اگر فقط مصرف CPU نشان داده شود، کتابخانه‌ی حسگر بیشتر از قبل صدا زده نمی‌شود.
- **میانگین و ۱٪ Low** در هر خوانش روی ۱۰ ثانیه‌ی اخیر حساب می‌شوند (۱٫۳۰٫۱). هنگام بازی کارت NVIDIA و شبکه هر ۰٫۵ ثانیه خوانده می‌شوند (۱٫۳۰٫۱).

### رفع اشکال
- **یخ زدن سرعت شبکه** وقتی ویندوز ساعت را عقب می‌برد (همگام‌سازی زمان، منطقه‌ی زمانی). فاصله‌ی دو خوانش با ساعت دیواری حساب می‌شد و تا رسیدن ساعت منفی بود. حالا ساعت پیوسته استفاده می‌شود.
- **سرعت قدیمی شبکه به‌جای سرعت زنده:** اگر جدول شبکه‌ی ویندوز خوانده نمی‌شد یا خواننده متوقف می‌شد، آخرین سرعت‌ها روی صفحه می‌ماندند. حالا تا خوانش تازه `--` نشان داده می‌شود.
- **دکمه‌ی «بعداً» در نوار به‌روزرسانی کار نمی‌کرد:** ویژگی‌ای را می‌نوشت که وجود نداشت (error.log: `Cannot assign to non-existent property "laterVersion"`).
- **Sessions:** کلیک روی یک بازی بسته فهرست را از نو می‌ساخت و ردیف کلیک‌شده را وسط کلیک پاک می‌کرد، پس جدیدترین جلسه‌اش باز نمی‌شد (error.log: `page is not defined` و `Cannot read property 'pick' of undefined`).

### آزمایش
- ۳۲ بررسی خودکار تازه (`tests/test_phase71.py`). کل مجموعه‌ی تست‌ها با `python tests/run_all.py` اجرا می‌شود.
- کارت خارج از صفحه با داده‌ی واقعی لپ‌تاپ سازنده (بدون بازی) و با عددهای نمونه‌ی بازی رسم شد.
- هنوز در یک بازی واقعی آزمایش نشده است؛ نقشه‌ی رایانه‌ی رومیزی هم هنوز فقط با سخت‌افزار شبیه‌سازی‌شده امتحان شده است.
