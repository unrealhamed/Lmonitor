# Add your laptop to the "Your PC" drawing

[English](#english) · [فارسی](#فارسی)

---

## English

Lmonitor draws the inside of your laptop on Home ("Your PC") with live numbers on each part.
It knows about 30 laptop families. Any other model gets a plain drawing of its parts until somebody
adds its family. You can do that, with or without writing code.

### Without code: ask for it

1. Open Lmonitor > Home. If your laptop is not in the list, the drawing says so and shows your model
   name with **Copy** and **Ask for this drawing**.
2. **Ask for this drawing** opens a new GitHub issue with your model, processor and graphics card
   already filled in. You see everything before you send it; nothing is sent by itself.
3. Add what helps most: a photo of the inside with the bottom cover off, or a link to a teardown
   video or article of the same model. Leave out serial numbers and anything personal.

### With code: add the family yourself

Everything lives in one file: `lmonitor/data/chassis.json`.

**1. Find a source.** Use a public teardown of the same family (a repair guide, a review with the
cover off, a video). The drawing follows that source; it is not a measurement of your machine.

**2. Add a layout** under `"laptop"`. The key is lowercase words joined by `-`, for example
`"acer-swift-3-sf314-43"`. Copy a family that looks similar and move the parts. The units are the
drawing's: the case is always `[20, 40, 560, 380, radius]`, seen **from below with the cover off**
(so the side with the hinge is at the top).

| Key | What it is | Form |
|---|---|---|
| `name` | The family as people know it | `"Acer Swift 3 (SF314-43)"` |
| `case` | The frame (never change the first four numbers) | `[20, 40, 560, 380, 26]` |
| `fans` | Each fan: centre and radius | `[[x, y, r], ...]` |
| `fins` / `side_fins` | Heat-sink fins at the vents | `[[x, y, w, h], ...]` |
| `vents` | Where air leaves, as x positions | `[70, 550]` |
| `board` | The motherboard outline | `[[x, y], [x, y], ...]` (3 points or more) |
| `cpu` / `gpu` | The chips | `[x, y, w, h]` |
| `pipes` / `pipes_igpu` | Heat pipes (with / without a graphics card) | path strings: `"M168,120 C210,120 ... L432,120"` |
| `ram` / `m2` | Memory slots / the M.2 drive | `[x, y]` |
| `battery` / `cells` | The battery and its cell count | `[x, y, w, h]` / `4` |
| `feet` | Rubber feet | `[[x, y, w, h], ...]` |
| `air` | The air flow lines | path strings |
| `even` | Optional: only the **left** half of the cooling is written (fans, fins, pipes, air); the right half is made as its mirror image and the chips are centred. Pipes start in the middle (x = 300) or at a chip and run outwards | `true` |
| `_pipes` | **Your source**, in one or two sentences | `"iFixit teardown of the SF314-43: ..."` |

**3. Add a model rule** under `"models" > "list"`. Lmonitor joins the maker, product name, version,
SKU and board name that Windows reports, in lowercase, and takes the first rule that fits:

```json
{"all": ["acer", "swift"], "any": ["sf314-43"], "layout": "acer-swift-3-sf314-43", "name": "Acer Swift 3 (SF314-43)"}
```

- `all`: every word must be in it; `any`: at least one; `none`: none of them (optional).
- Words are lowercase. Put a narrow rule above a wide one of the same maker.

**4. Check it.**

```
python tools/validate_chassis.py
python tools/dev.py shot laptop out.png --model "Acer Swift SF314-43"
```

The first command lists any problem (a part outside the case, a rule pointing at a missing layout,
no source). The second draws the laptop as Lmonitor would; open `out.png` and compare it with your
source. The tests run the same check.

**5. Open a pull request.** The template asks for the source link and a picture of the drawing.
One family per pull request makes it quick to review.

### Rules

- Only what a source shows: no guessed coolers. When in doubt, leave a part where the similar family has it and say so in `_pipes`.
- No photos of other people's machines without their permission; link to public teardowns instead.
- No personal data (serial numbers, user names) in issues, pictures or the file.

---

## فارسی

<div dir="rtl">

Lmonitor داخل لپ‌تاپ را در «خانه» («رایانه‌ی تو») می‌کشد و روی هر قطعه عددهای زنده را نشان می‌دهد.
حدود ۳۰ خانواده‌ی لپ‌تاپ را می‌شناسد. مدل‌های دیگر فقط یک طرح ساده از قطعه‌هایشان می‌گیرند، تا وقتی کسی
خانواده‌ی آن‌ها را اضافه کند. این کار را می‌توانی بکنی، با کدنویسی یا بدون آن.

### بدون کد: درخواست بده

۱. Lmonitor را باز کن و برو به «خانه». اگر لپ‌تاپت در فهرست نباشد، طرح همین را می‌گوید و نام مدلت را
   با دکمه‌های **کپی** و **درخواست نقشه** نشان می‌دهد.

۲. **درخواست نقشه** یک issue تازه در GitHub باز می‌کند که مدل، پردازنده و کارت گرافیکت در آن نوشته شده.
   پیش از فرستادن همه را می‌بینی؛ هیچ چیزی خودبه‌خود فرستاده نمی‌شود.

۳. بیشترین کمک: یک عکس از داخل لپ‌تاپ با درِ پشتِ باز، یا لینک یک ویدیو یا مقاله‌ی باز کردن همان مدل.
   شماره سریال و هر چیز شخصی را ننویس.

### با کد: خودت خانواده را اضافه کن

همه چیز در یک فایل است: `lmonitor/data/chassis.json`.

**۱. یک منبع پیدا کن.** از یک باز کردنِ عمومیِ همان خانواده استفاده کن (راهنمای تعمیر، نقد و بررسی با درِ باز، ویدیو).
طرح از همان منبع پیروی می‌کند و اندازه‌گیریِ دستگاه تو نیست.

**۲. یک چیدمان اضافه کن** زیر `"laptop"`. کلید، کلمه‌های کوچک است که با `-` به هم وصل شده‌اند؛ مثلاً
`"acer-swift-3-sf314-43"`. یک خانواده‌ی شبیه را کپی کن و قطعه‌ها را جابه‌جا کن. واحدها مال خود طرح‌اند: بدنه همیشه
`[20, 40, 560, 380, radius]` است و **از زیر با درِ باز** دیده می‌شود (لولا بالاست).
معنای هر کلید در جدول بخش انگلیسی آمده است. مهم‌ترین آن‌ها `_pipes` است: **منبعت** را در یکی دو جمله بنویس.

**۳. یک قاعده‌ی مدل اضافه کن** زیر `"models" > "list"`. Lmonitor نام سازنده، نام محصول، نسخه، SKU و نام مادربرد را
که ویندوز گزارش می‌دهد با حروف کوچک کنار هم می‌گذارد و اولین قاعده‌ای را که جور باشد برمی‌دارد.
`all`: همه‌ی کلمه‌ها باید باشند؛ `any`: دست‌کم یکی؛ `none`: هیچ‌کدام (اختیاری). قاعده‌ی دقیق‌تر را بالاتر از قاعده‌ی کلی‌ترِ
همان سازنده بگذار.

**۴. بررسی کن.**

</div>

```
python tools/validate_chassis.py
python tools/dev.py shot laptop out.png --model "Acer Swift SF314-43"
```

<div dir="rtl">

دستور اول هر مشکلی را فهرست می‌کند (قطعه‌ای بیرون از بدنه، قاعده‌ای که به چیدمانِ ناموجود اشاره می‌کند، نبودنِ منبع).
دستور دوم لپ‌تاپ را همان‌طور که Lmonitor می‌کشد رسم می‌کند؛ `out.png` را باز کن و با منبعت مقایسه کن. آزمون‌ها هم همین بررسی را اجرا می‌کنند.

**۵. یک pull request باز کن.** قالبش لینک منبع و یک عکس از طرح را می‌خواهد. هر pull request فقط یک خانواده، تا بررسی‌اش سریع باشد.

### قاعده‌ها

- فقط چیزی که منبع نشان می‌دهد: خنک‌کننده‌ی حدسی نه. اگر مطمئن نیستی، قطعه را همان‌جا بگذار که در خانواده‌ی شبیه است و در `_pipes` بگو.
- عکس دستگاه دیگران را بدون اجازه‌شان نگذار؛ به‌جایش به باز کردن‌های عمومی لینک بده.
- هیچ داده‌ی شخصی (شماره سریال، نام کاربری) در issue، عکس یا فایل نباشد.

</div>
