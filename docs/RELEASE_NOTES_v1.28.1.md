# Lmonitor v1.28.1

## English
- **New logo.** A chip with a live pulse. It is used for the app icon, the taskbar, the desktop shortcut, the installer and the start animation. The source files are in `docs/brand/`.
- **Desktop PCs: your real fans.**
  - The map draws the fan channels your motherboard reports, not a fixed number:
    - a fan that has turned is drawn as a fan;
    - a header that never turned is drawn as a dashed ring with "?";
    - with no channels, no fans are drawn.
  - The same fan read through two chips counts once.
  - Each fan is clicked exactly where it is drawn, and the graphics card and motherboard are no longer covered by the fans' click area.
- **Desktop PCs: the Network row on Home** is aligned inside the panel and fits smaller windows.
- **Network usage history:**
  - Windows' records are now read even when Windows is writing to them (the "-550" error).
  - If they cannot be read at all, the page shows Lmonitor's own measurements, with a note, instead of an empty page.
- **Signed and mandatory updates:**
  - Updates are checked against an Ed25519 signature and the installer's SHA-256 before they run.
  - A release can be marked as required. Lmonitor then explains why and offers "Update now"; closing it exits the app completely.
  - See `docs/RELEASING.md`.
- **The laptop view is unchanged.**

## فارسی
- **لوگوی تازه.** یک تراشه با یک ضربان زنده. در آیکون برنامه، نوار وظیفه، میان‌بر دسکتاپ، نصب‌کننده و انیمیشن شروع دیده می‌شود.
- **رایانه‌ی رومیزی: فن‌های واقعی تو.**
  - نقشه کانال‌های فنی را می‌کشد که مادربرد گزارش می‌دهد، نه یک عدد ثابت:
    - کانالی که چرخیده به شکل فن کشیده می‌شود؛
    - کانکتوری که هرگز نچرخیده با «؟» نشان داده می‌شود؛
    - اگر کانالی نباشد، هیچ فنی کشیده نمی‌شود.
  - فنی که از دو تراشه خوانده شود یک بار حساب می‌شود.
  - هر فن دقیقاً همان جایی کلیک می‌خورد که کشیده شده، و کارت گرافیک و مادربرد دیگر زیر ناحیه‌ی کلیک فن‌ها نمی‌مانند.
- **رایانه‌ی رومیزی: ردیف شبکه در خانه** درست در پنل قرار گرفته و در پنجره‌های کوچک‌تر هم جا می‌شود.
- **تاریخچه‌ی مصرف شبکه:**
  - سوابق ویندوز حالا حتی وقتی ویندوز در حال نوشتنشان است خوانده می‌شود (خطای ‎-550).
  - اگر اصلاً خوانده نشوند، صفحه به جای خالی ماندن، اندازه‌گیری‌های خود Lmonitor را همراه با یک توضیح نشان می‌دهد.
- **به‌روزرسانی امضاشده و ضروری:**
  - هر به‌روزرسانی پیش از اجرا با امضای Ed25519 و SHA-256 نصب‌کننده بررسی می‌شود.
  - یک نسخه می‌تواند «ضروری» باشد. در این صورت Lmonitor دلیلش را می‌گوید و دکمه‌ی «همین حالا به‌روز کن» را نشان می‌دهد؛ اگر کاربر آن را ببندد، برنامه کامل بسته می‌شود.
- **نمای لپ‌تاپ تغییری نکرده است.**
