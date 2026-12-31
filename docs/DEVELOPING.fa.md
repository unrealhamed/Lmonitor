<div dir="rtl">

# راهنمای نگه‌داری Lmonitor (برای تازه‌کارها)

با این راهنما می‌توانی Lmonitor را خودت تغییر بدهی، اجرا کنی، بسازی و منتشر کنی. مسیرها و دستورها با کد نسخه‌ی 1.44.0 روی ویندوز 11 مقایسه شده‌اند. نصب روی یک ویندوز کاملاً تازه و انتشار یک شماره‌ی تازه از اول تا آخر هنوز با این راهنما امتحان نشده است.

**دستورها کجا نوشته می‌شوند؟** در PowerShell، داخل پوشه‌ی پروژه. برای بخش 1.1 از منوی Start، **PowerShell** را باز کن. از بخش 1.3 به بعد، پروژه را در VS Code باز کن (**File › Open Folder**) و از منوی **Terminal** گزینه‌ی **New Terminal** را بزن.

**سه قانون ایمنی**
1. قبل از هر تغییر، کارهای تمام‌شده را Commit کن (بخش 7). آن‌وقت همیشه راه برگشت داری.
2. کلید انتشار (`%USERPROFILE%\.lmonitor\release_ed25519.key`) را هیچ‌وقت داخل پروژه نگذار و به کسی نده. از آن روی یک فلش پشتیبان بگیر. اگر گم شود، به کسانی که نسخه‌های فعلی را دارند دیگر نمی‌توانی به‌روزرسانی اجباری بدهی (بخش 6 می‌گوید آن‌وقت چه کنی).
3. آزمون‌ها را فقط با `tools/dev.py test` اجرا کن. این دستور پوشه‌ی تنظیمات موقت می‌سازد؛ اجرای مستقیم یک آزمون ممکن است تنظیمات واقعی خودت را پاک کند.

---

## 1. آماده کردن یک ویندوز تازه

### 1.1 نصب برنامه‌های لازم
هر خط را جدا اجرا کن:

<div dir="ltr">

```powershell
winget install -e --id Python.Python.3.12
```

</div>
<div dir="ltr">

```powershell
winget install -e --id Git.Git
```

</div>
<div dir="ltr">

```powershell
winget install -e --id Microsoft.VisualStudioCode
```

</div>
<div dir="ltr">

```powershell
winget install -e --id GitHub.GitHubDesktop
```

</div>
<div dir="ltr">

```powershell
winget install -e --id JRSoftware.InnoSetup
```

</div>

- پایتون باید **3.12 و 64 بیتی** باشد. Lmonitor با 3.12.10 ساخته می‌شود.
- Inno Setup فقط برای ساختن نصب‌کننده لازم است و باید **6.7 یا تازه‌تر** باشد.
- بعد از نصب، پنجره‌ی PowerShell را ببند و دوباره باز کن. اگر VS Code باز است، آن را هم کامل ببند و باز کن. بعد امتحان کن:

<div dir="ltr">

```powershell
python --version
```

</div>

باید `Python 3.12` و یک عدد بعدش را ببینی. اگر Microsoft Store باز شد، بخش 6 را ببین.

### 1.2 گرفتن پروژه
در GitHub Desktop: **File › Clone repository › URL** و این نشانی:

<div dir="ltr">

```
https://github.com/unrealhamed/Lmonitor
```

</div>

### 1.3 نصب کتابخانه‌ها

<div dir="ltr">

```powershell
python -m pip install -r requirements.txt
```

</div>

### 1.4 فایل‌های حسگر (پوشه‌ی `third_party`)
این فایل‌ها روی GitHub نیستند. بدون آن‌ها برنامه از کد باز می‌شود، ولی بخشی از دماها و FPS را ندارد، و ساختن نصب‌کننده هم متوقف می‌شود.

ساده‌ترین راه: Lmonitor را از صفحه‌ی انتشار نصب کن و در پوشه‌ی اصلی پروژه یک پوشه به نام `third_party` بساز. بعد این فایل‌ها را از پوشه‌ی نصب، داخل `_internal` (معمولاً `C:\Program Files\Lmonitor\_internal`)، در پوشه‌ی `third_party` پروژه کپی کن:

<div dir="ltr">

```
LibreHardwareMonitorLib.dll
HidSharp.dll
System.Memory.dll
System.Buffers.dll
System.Numerics.Vectors.dll
System.Runtime.CompilerServices.Unsafe.dll
System.Threading.Tasks.Extensions.dll
PresentMon.exe
```

</div>

`PawnIO_setup.exe` را اسکریپت ساخت خودش از سایت رسمی می‌گیرد. منبع اصلی همه‌ی فایل‌ها در `docs/BUILD.md` نوشته شده است.

### 1.5 اجرای برنامه از روی کد

<div dir="ltr">

```powershell
python tools/dev.py run --fa
```

</div>

- این دستور برنامه را **بدون دسترسی مدیر** و روی یک **کپی** از تنظیمات و جلسه‌هایت باز می‌کند؛ اصل آن‌ها دست نمی‌خورد. **ولی** دکمه‌های بهینه‌ساز و پاک‌سازی ذخیره‌سازی واقعی‌اند و روی ویندوز خودت کار می‌کنند.
- با `--fa` همیشه فارسی باز می‌شود؛ بدون آن، با زبانی که خودت در تنظیمات انتخاب کرده‌ای (اگر هنوز تنظیماتی نداری: انگلیسی).
- در این حالت دمای CPU و FPS دیده نمی‌شوند؛ این طبیعی است. برای دیدن آن‌ها روی `scripts/run_admin.bat` راست‌کلیک کن و **Run as administrator** را بزن. **حواست باشد:** این یکی با تنظیمات واقعی خودت کار می‌کند.
- برای `run_admin.bat` اول Lmonitor نصب‌شده را ببند (راست‌کلیک کنار ساعت › خروج)؛ دو نسخه با هم باز نمی‌شوند. `dev.py run` این مشکل را ندارد و کنار آن هم باز می‌شود.

---

## 2. نقشه‌ی پروژه

برنامه سه لایه دارد: **موتور** (خواندن کامپیوتر، پایتون) ← **واسط** (رساندن عددها) ← **پنجره** (چیزی که می‌بینی، زبان QML).

| چه چیزی | کجا |
|---|---|
| شماره‌ی نسخه و لینک‌ها | `lmonitor/engine/appinfo.py` |
| تنظیمات و مقدارهای اولیه | `lmonitor/engine/base.py` (کلاس `Settings`، بخش `DEFAULTS`) |
| خواندن CPU، GPU و RAM | `lmonitor/engine/readers.py` |
| دمای درایو، فن‌های ASUS، باتری | `lmonitor/engine/sensors.py` |
| FPS | `lmonitor/engine/fps.py` |
| جلسه‌های بازی | `lmonitor/engine/sessions.py` |
| آزمون خنکی | `lmonitor/engine/coolingtest.py` |
| شبکه | `lmonitor/engine/network.py` |
| شناختن قطعه‌ها و مدل لپ‌تاپ | `lmonitor/hardware/` و `lmonitor/data/chassis.json` |
| جمع کردن عددها برای پنجره | `lmonitor/backend.py` (تابع `dashboard`) |
| رساندن عددها به QML | `lmonitor/qt/bridge.py` |
| به‌روزرسانی | `lmonitor/updater.py` و `lmonitor/qt/bridge.py`؛ ظاهرش: `components/MandatoryUpdate.qml` و `components/UpdateProgress.qml` |
| تازه‌ها و راهنمای شروع | `lmonitor/data/whatsnew.json` و `lmonitor/data/tour.json` |
| آزمون‌ها | `tests/` |
| سایت | سازنده: `tools/site/build_site.py`، خروجی: `docs/` |

فایل‌های پنجره همه در `lmonitor/qt/qml/` هستند:

| بخش برنامه | فایل |
|---|---|
| پنجره‌ی اصلی و فهرست صفحه‌ها | `Main.qml` (بخش `pages`) |
| منوی کناری | `components/NavMenu.qml` |
| خانه (نقشه‌ی کامپیوتر) | `yourpc/YourPcPage.qml`؛ لپ‌تاپ: `yourpc/LaptopScene.qml`؛ دسکتاپ: `yourpc/DesktopScene.qml` |
| قطعه‌های نقشه | `yourpc/parts/` (فن: `Fan.qml`، هوای گرم: `Wind.qml`) |
| قطعه‌ی بازشده | `yourpc/details/` |
| خانه‌ی کلاسیک | `pages/Dashboard.qml` |
| جلسه‌ها | `pages/SessionsPage.qml` |
| تنظیمات اورلی | `pages/OverlayPage.qml` |
| خود اورلی روی بازی | `components/OverlayBar.qml` (ساده و دلخواه)، `OverlayCard.qml` (داشبورد)، `GraphHud.qml` (نمودار) |
| سخت‌افزار | `pages/HardwarePage.qml` |
| خنکی کامپیوتر | `pages/CoolingTestPage.qml` |
| بررسی کامپیوتر | `pages/ReportsPage.qml` |
| نمودارها | `pages/GraphsPage.qml` |
| مصرف اینترنت | `pages/NetUsagePage.qml` |
| بهینه‌ساز و ذخیره‌سازی | `pages/OptimizerPage.qml` و `pages/StoragePage.qml` |
| تنظیمات و درباره | `pages/PersonalizePage.qml` و `pages/About.qml` |
| اندازه‌ها، فونت و رنگ‌های نقشه | `Lmonitor/Tokens.qml` |
| ترجمه‌ی فارسی | `Lmonitor/fa.js` |
| توضیح واژه‌ها (نقطه‌ی «i») | `Lmonitor/terms.js` |

---

## 3. چطور عوض کنم؟

بعد از هر تغییر این دو کار را بکن: اول بررسی سریع، بعد باز کردن برنامه.

<div dir="ltr">

```powershell
python tools/dev.py check
```

</div>
<div dir="ltr">

```powershell
python tools/dev.py run --fa
```

</div>

`check` باید در آخر بگوید `0 problem(s)`. این دستور خطای نوشتاری فایل‌های پایتون برنامه، پوشه‌ی `tools` و فایل‌های QML (مثل یک `}` جاافتاده) را پیدا می‌کند. آزمون‌ها و سازنده‌ی سایت را نمی‌بیند. بقیه‌ی خطاهای QML را هنگام اجرا می‌بینی (بخش 6).

### 3.1 یک متن فارسی
1. در VS Code کلیدهای `Ctrl+Shift+F` را بزن و همان متن فارسی را جست‌وجو کن.
2. معمولاً در `lmonitor/qt/qml/Lmonitor/fa.js` پیدا می‌شود. هر خط این شکل را دارد:

<div dir="ltr">

```js
"Download failed: ": "دانلود نشد: ",
```

</div>

3. فقط سمت راست دونقطه (فارسی) را عوض کن. سمت چپ (انگلیسی) کلید است و دست نمی‌خورد.
4. واژه‌ها را با `docs/GLOSSARY.md` یکدست نگه دار.

### 3.2 یک متن انگلیسی، یا یک متن تازه
1. متن انگلیسی داخل فایل صفحه است، به شکل `Tr.t("...")`. آن را عوض کن.
2. **همان متن** را در `fa.js` هم به‌عنوان کلید عوض کن. اگر یک حرف فرق کند، نسخه‌ی فارسی متن انگلیسی نشان می‌دهد.
3. متن تازه هم یک خط تازه در `fa.js` می‌خواهد.

### 3.3 رنگ و اندازه
- **رنگ‌های اصلی پنجره** (زمینه، متن، هشدار): `lmonitor/engine/base.py`، بخش `UI_SURFACES`. یک گروه برای `dark` و یکی برای `light`.
- **رنگ‌های انتخابی کاربر:** همان فایل، `UI_ACCENTS`. در هر ردیف، رنگ اول برای حالت تیره و دومی برای روشن است.
- **رنگ نقشه‌ی خانه، رنگ نمودارها و گردی گوشه‌ها:** `Lmonitor/Tokens.qml`. در `light ? "A" : "B"` اولی روشن و دومی تیره است.
- **تله:** چند رنگ اول `Tokens.qml` (مثل `bg0` و `text`) هنگام اجرا با مقدارهای `base.py` عوض می‌شوند. آن‌ها را در `base.py` تغییر بده، وگرنه اثری نمی‌بینی.
- **اندازه‌ی یک متن:** در فایل همان صفحه، `font.pointSize`.
- رنگ را مستقیم داخل صفحه ننویس؛ همیشه از `Tokens` بگیر تا حالت روشن هم درست بماند.

### 3.4 مقدار اولیه‌ی یک تنظیم
1. `lmonitor/engine/base.py` را باز کن و `DEFAULTS = {` را پیدا کن.
2. مثلاً کلید اورلی: `"overlay_key": "F9"`.
3. این مقدار فقط برای نصب تازه است. کسی که قبلاً برنامه را داشته، انتخاب خودش را نگه می‌دارد. `dev.py run` هم تنظیمات خودت را کپی می‌کند، پس مقدار تازه را آن‌جا نمی‌بینی.
4. مقدار تازه باید از نظر تابع `_clean` در همان فایل مجاز باشد، وگرنه به مقدار مجاز برمی‌گردد.

### 3.5 افزودن یک عدد به یک صفحه (نمونه‌ی امتحان‌شده)
نمونه: نشان دادن اینکه کامپیوتر چند ساعت است روشن است، در صفحه‌ی سخت‌افزار. این فقط تمرین است (برنامه این عدد را از قبل در ردیف اول همان بخش دارد)؛ آخرش با **Discard changes** برش گردان. راه عدد این است: `backend.py` ← `Clock.dash` ← صفحه.

**قدم 1.** در `lmonitor/backend.py`، تابع `dashboard`، زیر خط `"pc_info": self.pc_info(),` بنویس:

<div dir="ltr">

```python
            "up_hours": (time.time() - psutil.boot_time()) / 3600,
```

</div>

**قدم 2.** در `lmonitor/qt/qml/pages/HardwarePage.qml`، درست بالای خطی که با `HwItem { icon: "monitor"; title: Tr.t("Display")` شروع می‌شود:

<div dir="ltr">

```qml
HwItem { icon: "clock"; title: Tr.t("On since the last start"); metrics: [page.n0(Clock.dash.up_hours, " h")] }
```

</div>

**قدم 3.** در `lmonitor/qt/qml/Lmonitor/fa.js`، زیر `var strings = {`:

<div dir="ltr">

```js
    "On since the last start": "روشن از آخرین شروع",
```

</div>

**قدم 4.** `check` و بعد `run --fa`. در «سخت‌افزار»، بخش «این کامپیوتر»، ردیف تازه را می‌بینی.

سه نکته:
- `dashboard` هر ثانیه یک بار اجرا می‌شود. کار کند (خواندن فایل، دستور ویندوز) را آن‌جا نگذار.
- اگر عدد خوانده نشد، `None` بده. صفحه خودش «—» نشان می‌دهد. هیچ‌وقت عدد ساختگی نگذار.
- نام آیکون‌ها در `Lmonitor/icons.js` است.

---

## 4. ساختن نصب‌کننده و انتشار

### 4.1 شماره‌ی نسخه (فقط برای نسخه‌ی تازه)
نسخه‌ای را که قبلاً منتشر شده دوباره نساز؛ شماره را بالا ببر.

| کجا | چه کار |
|---|---|
| `lmonitor/engine/appinfo.py` | `VERSION = "1.47.0"` را عوض کن. **منبع اصلی همین است** |
| `CHANGELOG.md` | یک بخش تازه `## X.Y.Z` بالای فایل |
| `lmonitor/data/whatsnew.json` | یک بلوک تازه بالای فهرست، 3 تا 6 مورد کوتاه، انگلیسی و فارسی |
| `.github/ISSUE_TEMPLATE/bug_report.yml` و `docs/BUILD.md` | شماره‌ی داخل نمونه‌ها |

شماره‌ی داخل برنامه و نصب‌کننده خودکار از `appinfo.py` خوانده می‌شود. صفحه‌های سایت را باید یک بار دوباره بسازی، وگرنه آزمون 114 رد می‌شود و ساخت می‌ایستد:

<div dir="ltr">

```powershell
python tools/site/build_site.py
```

</div>

### 4.2 آزمون

<div dir="ltr">

```powershell
python tools/dev.py test 103 114
```

</div>

شماره‌ها نام فایل‌های `tests/test_phaseNN.py` هستند. 103 تازه‌ها و راهنما را می‌بیند و 114 سایت را. برای بخشی که عوض کرده‌ای، نام فایلش را در پوشه‌ی `tests` جست‌وجو کن تا شماره‌اش را پیدا کنی. همه‌ی آزمون‌ها، بدون شماره: `python tools/dev.py test`. جلوی هر خط باید `ok` باشد.

### 4.3 ساخت
Lmonitor را ببند (راست‌کلیک کنار ساعت › خروج)، بعد این دستور را با متن خودت اجرا کن:

<div dir="ltr">

```powershell
python tools/dev.py release --en "fixes ..." --fa "... را درست می‌کند" --tests "103 114"
```

</div>

دستور آزمون می‌گیرد، می‌سازد (چند دقیقه)، امضا می‌کند و نتیجه را بررسی می‌کند. متن `--en` و `--fa` را کاربر در پنجره‌ی به‌روزرسانی می‌بیند.

**حواست باشد:** به‌روزرسانی **اجباری** ساخته می‌شود. یعنی هر کسی نسخه‌ی قدیمی‌تر دارد، تا به‌روز نکند نمی‌تواند از برنامه استفاده کند. پس فقط نسخه‌ای را منتشر کن که خودت امتحانش کرده‌ای.

راه دیگر: `scripts/build_installer.bat`. این یکی آزمون نمی‌گیرد. اگر می‌خواهی به‌روزرسانی اختیاری باشد، آن را این‌طور اجرا کن:

<div dir="ltr">

```powershell
$env:LMONITOR_OPTIONAL=1; scripts\build_installer.bat
```

</div>

نتیجه در پوشه‌ی `_output` است و **هر دو فایل باید مال یک ساخت باشند**:
- `Lmonitor_Setup_X.Y.Z.exe`
- `lmonitor-update.json`

### 4.4 قبل از انتشار
نصب‌کننده را روی کامپیوتر خودت نصب کن. ببین برنامه باز می‌شود، آیکون کنار ساعت هست، و اورلی در یک بازی کار می‌کند.

### 4.5 انتشار در GitHub
1. همه‌چیز را، همراه با صفحه‌های تازه‌ی سایت در `docs/`، Commit و Push کن (بخش 7). انتشار را بلافاصله بعدش انجام بده، تا سایت نسخه‌ای را نگوید که هنوز نیست.
2. در مرورگر: صفحه‌ی پروژه › **Releases** › **Draft a new release**.
3. **Choose a tag:** فقط شماره را بنویس، مثل `1.45.1` (بدون `v`)، و **Create new tag on publish** را بزن. Target باید `main` باشد.
4. عنوان و متن را از روی `docs/RELEASE_TEMPLATE.md` بنویس. در عنوان بگو که beta است.
5. **هر دو فایل** `_output` را در کادر پایین بینداز و صبر کن کامل آپلود شوند.
6. **Set as a pre-release خاموش** و **Set as the latest release روشن**. وگرنه دکمه‌ی دانلود سایت نسخه‌ی قبلی را می‌دهد.
7. **Publish release**.
8. یک پنجره‌ی ناشناس مرورگر باز کن و امتحان کن که دانلود کار می‌کند.

جزئیات کلید و به‌روزرسانی اجباری در `docs/RELEASING.md` است.

---

## 5. به‌روز کردن سایت

سایت همان پوشه‌ی `docs/` است و GitHub Pages آن را نشان می‌دهد.

1. متن‌ها را **فقط** در `tools/site/build_site.py` عوض کن. `docs/index.html` و `docs/fa/index.html` را دستی تغییر نده؛ دفعه‌ی بعد پاک می‌شود.
2. در آن فایل معمولاً هر متن دو بار آمده: اول انگلیسی، بعد فارسی.
3. صفحه‌ها را بساز:

<div dir="ltr">

```powershell
python tools/site/build_site.py
```

</div>

4. نتیجه را ببین:

<div dir="ltr">

```powershell
start docs/fa/index.html
```

</div>

5. Commit و Push کن. سایت معمولاً چند دقیقه بعد تازه می‌شود.

ظاهر سایت در `docs/assets/` است. عکس‌ها در `docs/screenshots/` هستند. اگر عکسی را عوض کردی، `--images` را به دستور بالا اضافه کن. این حالت کتابخانه‌ی Pillow و مرورگر Chrome می‌خواهد (در نوشتن این راهنما دوباره امتحان نشد).

---

## 6. خطاها و لاگ‌ها

### لاگ‌ها کجا هستند؟
پوشه‌ی تنظیمات را باز کن:

<div dir="ltr">

```powershell
explorer "$env:APPDATA\Lmonitor"
```

</div>

| فایل | چه می‌گوید |
|---|---|
| `error.log` | خطاهای برنامه. تازه‌ترین خطا در **آخر** فایل است |
| `startup.log` | باز و بسته شدن برنامه و وضع FPS |
| `settings.json` | تنظیمات. دستی عوض نکن؛ `settings.bak.json` پشتیبان آن است |

اگر برنامه را با `dev.py run` باز کرده‌ای، لاگ آن جای دیگری است:

<div dir="ltr">

```powershell
explorer "$env:TEMP\lmonitor_dev\Lmonitor"
```

</div>

### یک خطا را چطور بخوانم؟
- هر خطا با تاریخ شروع می‌شود، مثل `[2026-12-27 15:10:33] qml`.
- خطای QML نام فایل و شماره‌ی خط را می‌گوید: `OverlayPage.qml:297` یعنی خط 297 همان فایل. در VS Code با `Ctrl+P` نام فایل را بنویس، بعد با `Ctrl+G` به آن خط برو.
- در خطای پایتون، **خط آخر** می‌گوید چه شده و خط‌های بالاتر می‌گویند کجا.

### مشکل‌های رایج

| چه می‌بینی | چه کار کنی |
|---|---|
| با نوشتن `python` فروشگاه ویندوز باز می‌شود | در تنظیمات ویندوز «App execution aliases» را جست‌وجو کن و `python.exe` را خاموش کن. یا به‌جای `python` بنویس `py -3` |
| `No module named 'PySide6'` | `python -m pip install -r requirements.txt` |
| پنجره خالی است یا یک صفحه باز نمی‌شود | آخر `error.log` را بخوان؛ معمولاً یک `}` یا `,` در QML جا مانده |
| متن در نسخه‌ی فارسی انگلیسی مانده | کلید در `fa.js` با متن داخل `Tr.t` حرف‌به‌حرف یکی نیست |
| رنگ را عوض کردم و چیزی نشد | آن رنگ از `base.py` می‌آید (بخش 3.3) |
| دمای CPU «—» است | برنامه بدون دسترسی مدیر باز شده، یا درایور PawnIO نصب نیست |
| FPS «—» است | بدون دسترسی مدیر FPS خوانده نمی‌شود. وگرنه `startup.log` را ببین |
| `Missing file: third_party\...` | فایل‌های بخش 1.4 را کپی کن |
| `Could not delete the old build folder` | Lmonitor هنوز باز است؛ از کنار ساعت ببندش |
| `lmonitor-update.json was not` ... | کلید انتشار روی این کامپیوتر نیست. پشتیبانش را در `%USERPROFILE%\.lmonitor` بگذار. بدون این فایل منتشر نکن. اگر کلید واقعاً گم شده: `python tools/sign_release.py --new-key` یک کلید تازه می‌سازد و باید کلید عمومی‌اش را در `PUBLIC_KEY` فایل `lmonitor/updater.py` بگذاری. نسخه‌های قبلی آن به‌روزرسانی را اختیاری می‌بینند |
| چیزی خراب شد و نمی‌دانم چه | در GitHub Desktop روی فایل راست‌کلیک کن و **Discard changes** را بزن؛ به آخرین Commit برمی‌گردد |

---

## 7. کار با VS Code و GitHub Desktop

**چهار واژه:** *Repository* یعنی پوشه‌ی پروژه با همه‌ی تاریخچه‌اش. *Commit* یعنی یک نقطه‌ی ذخیره روی کامپیوتر خودت. *Push* یعنی فرستادن نقطه‌های ذخیره به GitHub؛ از آن لحظه همه می‌بینند. *Pull* یعنی گرفتن تغییرهای GitHub.

1. **فقط بار اول:** در GitHub Desktop از **File › Options › Accounts** وارد حسابت شو؛ بدون آن Push کار نمی‌کند. در بخش **Git** همان صفحه، نام و ایمیل را ببین: هر دو با هر Commit برای همه دیده می‌شوند، پس ایمیل عمومی‌ات را بگذار.
2. **باز کردن:** GitHub Desktop › **Current repository** › Lmonitor. اگر پوشه از قبل روی کامپیوتر است: **File › Add local repository**. بعد دکمه‌ی **Open in Visual Studio Code**.
3. **گرفتن تغییرها:** قبل از شروع، **Fetch origin** را بزن. اگر **Pull origin** آمد، آن را هم بزن.
4. **ویرایش:** `Ctrl+P` فایل را با نام پیدا می‌کند، `Ctrl+Shift+F` در همه‌ی پروژه می‌گردد و `Ctrl+S` ذخیره می‌کند. دو افزونه‌ی کمکی در بخش Extensions: **Python** و **Qt Qml** (لازم نیستند، فقط رنگ و کمک می‌دهند).
5. **اجرا:** ترمینال VS Code و دستورهای بخش 3.
6. **Commit:** در GitHub Desktop، سمت چپ فایل‌های عوض‌شده را می‌بینی.
   - روی هر فایل بزن: سبز اضافه شده و قرمز برداشته شده. تیک فایلی را که نمی‌خواهی بردار.
   - در کادر **Summary** یک جمله‌ی کوتاه انگلیسی بنویس، مثل `Fix a typo on the Storage page`.
   - **Commit to main** را بزن.
7. **Push:** **Push origin** را بزن. قبلش فهرست فایل‌ها را نگاه کن. فایل نصب‌کننده، کلید، یادداشت شخصی و `settings.json` نباید آن‌جا باشند (`.gitignore` بیشترشان را خودش کنار می‌گذارد).
8. **برگشت:** قبل از Commit با **Discard changes**. بعد از Commit از زبانه‌ی **History**، راست‌کلیک روی آن، **Revert changes in commit**. این کار یک Commit تازه می‌سازد و چیزی از تاریخچه پاک نمی‌شود.

گزینه‌ی **Force push** را نزن؛ ممکن است تاریخچه‌ی روی GitHub پاک شود.

---

## فهرست کوتاه برای هر تغییر

1. **Pull origin**
2. تغییر در VS Code
3. `python tools/dev.py check`
4. `python tools/dev.py run --fa` و نگاه کردن با چشم خودت: فارسی و انگلیسی، روشن و تیره (در تنظیمات همان پنجره عوضشان کن)
5. `python tools/dev.py test NN` برای بخشی که عوض شد
6. Commit و بعد Push

</div>
