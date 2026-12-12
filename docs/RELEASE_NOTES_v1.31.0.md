# Lmonitor v1.31.0 - v1.31.5

**1.31.5:** the Card's frame-time line was the newest 300 frames drawn evenly and redrawn 5 times a second: at 144 FPS every redraw jumped about a tenth of its width, its time span changed with the FPS and its height scale jumped with every reading. Now it holds every frame of the last 2 seconds (on the frames' own clock), each at its real place in time; between readings it slides at the speed of time, and the height snaps to fixed steps. The rings move smoothly to each new reading (the numbers stay the measured ones). The main bar is unchanged.

**۱٫۳۱٫۵:** خط فریم‌تایم کارت ۳۰۰ فریم آخر را با فاصله‌ی برابر می‌کشید و پنج بار در ثانیه از نو رسم می‌شد: در ۱۴۴ FPS هر بار حدود یک‌دهم عرضش می‌پرید، بازه‌ی زمانی‌اش با FPS عوض می‌شد و مقیاس ارتفاعش با هر خوانش می‌پرید. حالا همه‌ی فریم‌های دو ثانیه‌ی آخر را هر کدام سر جای واقعی‌اش در زمان نشان می‌دهد، بین دو خوانش با سرعت واقعی زمان سُر می‌خورد و مقیاس ارتفاعش روی پله‌های ثابت می‌ماند. حلقه‌ها هم نرم به عدد تازه می‌رسند (خود عددها همان عدد اندازه‌گیری‌شده‌اند). نوار اصلی تغییری نکرده است.

**1.31.4:** the Card redrawn as design "B - Widget", picked from three mockups: a dark see-through panel with a hairline light edge, the FPS number with its frame time and frame-time line on top, CPU / GPU load and RAM side by side with small rings, the temperatures next to their names (green / yellow / orange / red); calm system colors, Segoe UI Variable, fixed-width digits. 176 x 104 px at 100 %; size and background as in 1.31.3. The Persian title of the required-update window now stays inside its box (it wraps if needed, and is shorter).

**۱٫۳۱٫۴:** کارت با طرح «B - ویجت» از نو کشیده شد که از بین سه طرح انتخاب شد: پنل تیره‌ی نیمه‌شفاف با لبه‌ی روشن خیلی نازک، عدد FPS با فریم‌تایم و خط فریم‌تایم بالا، بار CPU / GPU و RAM کنار هم با حلقه‌های کوچک، و دماها کنار اسمشان؛ با رنگ‌های آرام. ۱۷۶ × ۱۰۴ پیکسل در اندازه‌ی ۱۰۰٪. عنوان فارسی پنجره‌ی به‌روزرسانی اجباری حالا داخل کادرش می‌ماند.

**1.31.3:** the Card is much smaller and minimal: 200 x 158 px at 100% (was 330 x 309). *Overlay > Card look* has two sliders: size 80-160 % and background 0-100 % (a see-through card outlines its text so it stays readable). The overlay also shows for the card when every bar item is switched off.

**۱٫۳۱٫۳:** کارت خیلی کوچک‌تر و مینیمال شد: ۲۰۰ × ۱۵۸ پیکسل در اندازه‌ی ۱۰۰٪ (قبلاً ۳۳۰ × ۳۰۹). در *اورلی > ظاهر کارت* دو اسلایدر هست: اندازه ۸۰ تا ۱۶۰٪ و پس‌زمینه ۰ تا ۱۰۰٪ (کارت شفاف دور نوشته‌هایش سایه می‌گیرد تا خوانا بماند).

**1.31.2:** the Card is now one fixed vertical card (330 x 309 px) drawn after a reference picture: FPS with its frame time and frame-time line, CPU and GPU temperature and load, RAM in use, each with a ring (temperature yellow, load green, red when high). It shows only these, whatever the bar is set to show, and has no options of its own for now (Settings hides density, opacity, contents, orientation and text size for it). The horizontal card is gone. The update download bar shows the real percent, MB done / total, speed and time left (the first speed sample was also counted); the required-update window got plain, meaningful text.

**۱٫۳۱٫۲:** کارت حالا یک کارت عمودی ثابت (۳۳۰ × ۳۰۹ پیکسل) است که از روی یک عکس نمونه کشیده شده: FPS با فریم‌تایم و خط فریم‌تایم، دما و بار CPU و GPU، و RAM مصرفی، هر کدام با یک حلقه (دما زرد، بار سبز، قرمز وقتی بالاست). فقط همین‌ها را نشان می‌دهد و فعلاً تنظیم جداگانه‌ای ندارد. کارت افقی حذف شد. نوار دانلود به‌روزرسانی درصد، مگابایت، سرعت و زمان باقی‌مانده‌ی واقعی را نشان می‌دهد و متن پنجره‌ی به‌روزرسانی اجباری ساده و روشن شد.

**1.31.1:** the Card design was redrawn after feedback ("no harmony"): one typeface (Bahnschrift), white numbers, the same small grey name in every tile, blue rings for load and mint rings for temperature - amber / red only when a part is really warm / hot (usage is never painted as a warning). The overlay is always in English: Persian captions broke under letter spacing.

**۱٫۳۱٫۱:** طرح کارت پس از بازخورد («هارمونی ندارد») از نو کشیده شد: یک فونت (Bahnschrift)، عددهای سفید، همان نام کوچک خاکستری در همه‌ی کاشی‌ها، حلقه‌های آبی برای بار و نعنایی برای دما - زرد / قرمز فقط وقتی قطعه واقعاً گرم / داغ است (مصرف هیچ‌وقت هشدار رنگی نمی‌گیرد). اورلی همیشه انگلیسی است: زیرنویس‌های فارسی با فاصله‌ی حروف به‌هم می‌ریختند.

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
