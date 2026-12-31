<div dir="rtl">

# واژه‌نامه‌ی Lmonitor

هر متنی که در برنامه نوشته می‌شود، حالا یا بعداً، از این واژه‌ها استفاده می‌کند.

## قانون نوشتن

- کسی که از کامپیوتر هیچ نمی‌داند باید هر خط را بار اول بفهمد.
- جمله‌ی کوتاه، هر جمله یک حرف، واژه‌های هر روز.
- ترتیب: چه شد ← یعنی چه ← چه می‌توانی بکنی (اگر لازم است). هل نده؛ انتخاب بده.
- اول معنی برای کاربر، بعد عدد. واحد بعد از عدد می‌آید.
- فارسی و انگلیسی یک حرف را می‌زنند، نه کلمه‌به‌کلمه.
- واژه‌ی فنی تازه: یک خط اینجا، یک خط در `Lmonitor/terms.js` و فارسی‌اش در `fa.js`.

## واژه‌هایی که کنارشان «i» هست

این جدول همان متن‌های `lmonitor/qt/qml/Lmonitor/terms.js` است (آزمون `tests/test_phase98.py` یکی بودنشان را بررسی می‌کند).

| واژه | فارسی | English | توضیح یک‌خطی | One line |
|---|---|---|---|---|
| `fps` | FPS | FPS | تعداد Frameهایی (عکس‌های پشت سر هم) که بازی در هر ثانیه نشان می‌دهد. هرچه بیشتر، حرکت روان‌تر. | How many frames (still pictures, one after another) the game shows in one second. More of them, smoother movement. |
| `frame` | Frame | Frame | یک عکس از بازی. وقتی تعداد زیادی پشت سر هم بیایند، حرکت را می‌بینی. | One still picture of the game. Many of them, one after another, make the movement you see. |
| `low1` | 1% Low | 1% Low | FPS در کندترین لحظه‌ها. هرچه نزدیک‌تر به FPS میانگین، بازی روان‌تر. | The FPS in the slowest moments. The closer it is to the average FPS, the smoother the game. |
| `low01` | 0.1% Low | 0.1% Low | FPS در بدترین لحظه‌ها. عدد خیلی پایین یعنی مکث‌های کوتاه. | The FPS in the very slowest moments. A very low number means short pauses. |
| `ft` | Frame time | Frame time | زمانی که ساختن یک Frame طول می‌کشد، به هزارم ثانیه (ms). هرچه کمتر و یکنواخت‌تر، بازی روان‌تر. | How long one frame takes, in thousandths of a second (ms). Low and steady means smooth. |
| `stutter` | Stutter | Stutter | لحظه‌هایی که تصویر یک آن مکث می‌کند. هرچه کمتر، بهتر. | Moments when the picture stops for an instant. Fewer is better. |
| `hottest` | بیشترین دما | Hottest | بالاترین دما در طول بازی. تا حدود 85 درجه برای کامپیوتر بازی عادی است. | The highest temperature during the game. Up to about 85° is normal for a gaming PC. |
| `cpu` | CPU | CPU | پردازنده: مغز کامپیوتر. محاسبه‌های بازی و برنامه‌ها را انجام می‌دهد. | The processor: the brain of the PC. It does the thinking for games and programs. |
| `gpu` | GPU | GPU | کارت گرافیک: تصویرهایی را که در بازی می‌بینی می‌سازد. | The graphics card: it makes the pictures you see in games. |
| `ram` | RAM | RAM | حافظه‌ی کوتاه‌مدت کامپیوتر. برنامه‌های باز اینجا هستند. وقتی پر شود، کامپیوتر کند می‌شود. | The PC's short-term memory. Open programs live here. When it is full, the PC gets slow. |
| `vram` | VRAM | VRAM | حافظه‌ی خود کارت گرافیک. وقتی پر شود، شاید بازی لحظه‌ای مکث کند. | The graphics card's own memory. When it is full, the game may pause for a moment. |
| `rpm` | rpm | rpm | تعداد چرخش فن در یک دقیقه. عدد بالاتر یعنی هوای بیشتر و صدای بیشتر. | How many times a fan turns in one minute. A higher number means more air and more noise. |
| `w` | W | W | وات: مقدار برقی که یک قطعه الان مصرف می‌کند. مصرف بیشتر یعنی گرمای بیشتر. | Watt: how much electricity a part uses right now. More power means more heat. |
| `mhz` | MHz | MHz | سرعت کار یک قطعه. همیشه خودش کم و زیاد می‌شود. | The working speed of a part. It goes up and down by itself all the time. |
| `hotspot` | داغ‌ترین نقطه (در صفحه‌ی خنکی کامپیوتر و روی گوشی: Hotspot) | Hot spot | داغ‌ترین نقطه‌ی داخل کارت گرافیک. همیشه کمی از بقیه‌ی آن داغ‌تر است. | The hottest point inside the graphics card. It is always a little hotter than the rest. |
| `avgtemp` | میانگین دما | Average temperature | دمای معمول پردازنده، کارت گرافیک و داغ‌ترین نقطه‌ی آن در طول بازی، در یک عدد. | The usual temperature of the processor, the graphics card and its hot spot during the game, put together in one number. |
| `cap` | قفل FPS | FPS lock | عددی که FPS از آن بالاتر نمی‌رود. بازی یا خودت آن را می‌گذاری. کامپیوتر را خنک‌تر و کم‌صداتر نگه می‌دارد. | A number the FPS does not go above. The game or you set it. It keeps the PC cooler and quieter. |
| `vsync` | V-Sync | V-Sync | یک تنظیم بازی: بازی منتظر نمایشگر می‌ماند تا تصویر پاره نشود. FPS را هم قفل می‌کند. | A game setting: the game waits for the screen, so the picture does not tear. It also locks the FPS. |
| `driver` | درایور | Driver | برنامه‌ای که به ویندوز کمک می‌کند با یک قطعه، مثل کارت گرافیک، کار کند. | The program that lets Windows use a part, like the graphics card. |
| `overlay` | اورلی | Overlay | نوار کوچک عددها که Lmonitor روی بازی نشان می‌دهد. | The small bar with numbers that Lmonitor shows on top of your game. |
| `session` | جلسه | Session | یک بار بازی کردن، از باز کردن بازی تا بستنش. | One time you played a game, from opening to closing it. |

## واژه‌های دیگر

| فارسی | English | توضیح |
|---|---|---|
| پردازنده | processor | همان CPU. در جمله‌ها «پردازنده» و در برچسب‌ها CPU. |
| کارت گرافیک | graphics card | همان GPU. در جمله‌ها «کارت گرافیک» و در برچسب‌ها GPU. |
| کامپیوتر | PC | نه «رایانه» و نه «سیستم». اگر لپ‌تاپ باشد: «لپ‌تاپ». |
| سنسور | sensor | قطعه‌ی کوچکی که دما یا سرعت را می‌خواند. نه «حسگر». |
| کلاک | clock | عدد MHz پردازنده و کارت گرافیک (کاربر، ۱.۴۳.۰). نه «سرعت» و نه «فرکانس». |
| سرعت | speed | فقط برای فن، اینترنت، شارژ و RAM. |
| مصرف برق | power use | نه «توان». |
| حالت برق | power mode | تنظیم ویندوز که سرعت و مصرف برق را عوض می‌کند. نه «طرح برق». |
| میزان کار | how busy | اینکه یک قطعه چقدر مشغول است. نه «بار» (load). |
| کامل مشغول / با تمام توان | fully busy / at full power | نه «GPU-bound». |
| از گرما کند شد | slowed down by heat | نه «throttling». |
| لحظه‌ای مکث کرد | paused for a moment | نه «گیر» و نه «لگ». برچسبش Stutter است. |
| اولین آزمون | first test | آزمونی که بقیه با آن مقایسه می‌شوند. نه «مبنا» (baseline). |
| دلیل‌های مختلف | Different reasons | وقتی هیچ بخشی به‌تنهایی FPS را تعیین نکرد. نه «چند دلیل». |
| بازی پشت پنجره‌ی دیگری بود | The game was behind another window | زمانی که پنجره‌ی دیگری جلوی بازی بود. نه «بیرون از بازی». |
| خنکی کامپیوتر | PC cooling | مقایسه‌ی خنک شدن کامپیوتر با هفته‌ی اولش. نام صفحه هم همین است؛ «آزمون خنک‌کننده» فقط خود آزمون است. |
| مکان اورلی | Position | جایی از صفحه که اورلی می‌ایستد. در اورلی «مکان»، نه «جا» (خواست کاربر). |
| پیش‌نمایش با عددهای نمونه | Preview with sample numbers | نوشته‌ی بالای نمونه‌های اورلی. |
| بررسی | check | نه «اسکن». |
| دسترسی مدیر | administrator rights | اجازه‌ی ویندوز برای خواندن بعضی سنسورها. نه «ادمین». |
| کیفیت بافت (Texture) | Texture quality | یک تنظیم بازی که بیشترِ VRAM را پر می‌کند. نام انگلیسی‌اش هم می‌آید تا در بازی پیدا شود. |
| تنظیمات بازی | Game settings | تنظیماتی که خود بازی در فایلش نوشته. |
| ساخت فریم اضافه | Frame generation | فریم‌هایی که بین فریم‌های واقعی گذاشته می‌شوند. در پیشنهادها نام انگلیسی‌اش هم می‌آید، چون در منوی بازی همان نوشته شده. |
| DLSS / FSR / XeSS | DLSS / FSR / XeSS | تصویر کوچک‌تر ساخته و بزرگ می‌شود تا FPS بیشتر شود. |
| هیت‌سینک | Heatsink | قطعه‌ی فلزی که گرمای پردازنده و کارت گرافیک را می‌گیرد. نه «خنک‌کننده‌ی فلزی» و نه metal cooler (خواست کاربر). |
| خمیر سیلیکون | thermal paste | خمیری میان قطعه و خنک‌کننده که گرما را رد می‌کند. |
| ذخیره‌ی RAM روی درایو | RAM reserve on the drive | جایی روی درایو که ویندوز وقت پر شدن RAM از آن کمک می‌گیرد (page file). |
| برنامه‌هایی که با ویندوز باز می‌شوند | programs that open with Windows | نه «برنامه‌های استارتاپ». |
| تغییرهای قبلی | Changes so far | فهرست تغییرهای بهینه‌ساز که می‌شود برگرداند. |
| درایو | drive | جایی که ویندوز، بازی‌ها و فایل‌ها ذخیره می‌شوند (SSD یا هارد). |
| گراف | graph overlay | نمودارهای کوچک متحرک روی بازی، هر کدام در یک کپسول. |
| بتا | Beta | برنامه هنوز در حال کامل شدن است و شاید زود به زود آپدیت شود. |
| داغ است / خیلی افت کرد / تقریباً پر است | hot / dropped a lot / almost full | واژه‌ی کوتاهی که نوار اورلی موقع مشکل نشان می‌دهد. |
| بازی باز نیست | No game is open | در داشبورد به‌جای FPS می‌آید. |
| علامت خودت | Your own mark | لحظه‌ای که بازیکن وسط بازی با کلید علامت زده است. |
| علامت (آزمون خنک‌کننده) | Mark | لحظه‌ای از آزمون که چیزی عوض شده، مثلاً پایه‌ی خنک‌کننده روشن شده. با دست یا خودکار. |
| مکث | Paused | زمانی که بازی نگه داشته شده بود یا پنجره‌ی دیگری جلویش بود؛ در عددها حساب نمی‌شود. |
| معمولِ این بازی | This game's usual | FPS وسطِ چند جلسه‌ی آخر همین بازی. |
| … بسته بود / … ضبط نشد | closed for … / not recorded for … | نشان روی نمودار جلسه: بازی (یا خود Lmonitor) چند لحظه بسته بود و همان جلسه ادامه پیدا کرد. |
| گوشی | Phone | Lmonitor روی گوشی، از راه همان وای‌فای: اپ اندروید یا صفحه‌ی مرورگر آیفون. |
| کد QR (نه «کیوآر») | QR code | مربع سیاه‌وسفیدی که گوشی با دوربین می‌خواند تا وصل شود. یک بار و پنج دقیقه کار می‌کند. |
| قطع دسترسی | Remove access | کلید یک گوشی پس گرفته می‌شود و دیگر چیزی نمی‌بیند. |
| اجازه‌ی کنترل | Allow control | گوشی فقط ضبط و اورلی خود Lmonitor را عوض کند؛ خاموش: فقط ببیند. |
| نمایش برنامه‌ها | Show programs | گوشی اسم پنج برنامه‌ی پرمصرف را ببیند؛ اول خاموش است. |
| باز شدن بدون پرسش | Open without asking | ویندوز برای باز شدن Lmonitor دیگر هر بار اجازه‌ی مدیر نمی‌خواهد. |
| همین الان لگ داشتم | I just had lag | دکمه‌ی گوشی که روی همان لحظه‌ی جلسه علامت می‌گذارد. |
| صفحه‌ی دوم | Second screen | گوشی خوابیده کنار کامپیوتر، با عددهای درشت. |
| اپ | App | برنامه‌ی کوچک Lmonitor روی گوشی اندروید. برنامه‌ی ویندوز همیشه «Lmonitor» است، نه «اپ». |
| کد بزرگ / کد کوچک | Big code / small code | بزرگ: وصل شدن، فقط داخل اپ (آیفون: با دوربین). کوچک: گرفتن خود اپ از کامپیوتر. |
| رکورد تازه | New record | بهترین 1% Low یک بازی تا امروز. |
| امتیاز خنک‌کننده | cooling score | نمره‌ی خنک شدن در آزمون. قدرت خود قطعه را نشان نمی‌دهد. |
| آزمون خنک‌کننده | cooling test | چند دقیقه کار سنگین تا ببینی کامپیوتر چقدر داغ می‌شود. |

</div>
