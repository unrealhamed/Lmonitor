"""Writes the website (docs/index.html, docs/fa/index.html, the guides, 404, sitemap, robots, manifest) from this file and guides.py.

    python tools/site/build_site.py              the pages (after a new version: run it again, the version comes from AppInfo.VERSION)
    python tools/site/build_site.py --images     also the WebP pictures, the share cards and GitHub's social preview (the icons: tools/make_logo.py) (needs Pillow and Chrome)
"""
import datetime, html, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOCS = os.path.join(ROOT, "docs")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from guides import GUIDES                             # noqa: E402
REPO = "https://github.com/unrealhamed/Lmonitor"
MAIL = "unrealhamed@gmail.com"
_INFO = open(os.path.join(ROOT, "lmonitor", "engine", "appinfo.py"), encoding="utf-8").read()
VERSION = re.search(r'VERSION = "([\d.]+)"', _INFO).group(1)
SITE = re.search(r'SITE = "([^"]+)"', _INFO).group(1)
SHORT = ".".join(VERSION.split(".")[:2])
FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
WIDTHS = (640, 960, 1280)

META = {
    "en": {"title": "FPS Overlay & GPU Temperature Monitor for Windows | Lmonitor",
           "desc": "Free, open-source FPS counter for Windows 10 and 11. See FPS, GPU and CPU temperature while gaming, then read in plain words why a game slowed down.",
           "og": "See how your PC really feels while you play", "alt": "Lmonitor: a laptop drawn with live temperatures and fan speeds"},
    "fa": {"title": "نمایش FPS در بازی و دمای کارت گرافیک در ویندوز | Lmonitor",
           "desc": "برنامه‌ی رایگان و متن‌باز برای نمایش FPS در بازی و دیدن دمای کارت گرافیک و پردازنده موقع بازی، با گزارشی ساده که می‌گوید بازی چرا کند شد. ویندوز ۱۰ و ۱۱.",
           "og": "ببین کامپیوترت موقع بازی چه حالی دارد", "alt": "Lmonitor: نقشه‌ی یک لپ‌تاپ با دما و سرعت فن‌ها به‌صورت زنده"}}

ICON = {
    "gh": '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>',
    "down": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg>'}
svg = lambda inner: '<svg viewBox="0 0 24 24" aria-hidden="true">%s</svg>' % inner

TRUST = [('<path d="M12 3 5 6v5c0 4.5 3 8 7 10 4-2 7-5.5 7-10V6z"/><path d="m9 12 2 2 4-4"/>', "Never changes fans or voltages", "به فن و ولتاژ دست نمی‌زند"),
         ('<path d="M4 4l16 16M9.9 4.2A10 10 0 0 1 22 12a10.4 10.4 0 0 1-2.6 3.6M6.1 6.1A10.4 10.4 0 0 0 2 12s3.6 7 10 7a9.7 9.7 0 0 0 4.4-1"/>', "Sends nothing about you", "هیچ اطلاعاتی از تو نمی‌فرستد"),
         ('<rect x="3" y="4" width="18" height="14" rx="2"/><path d="m9 9 6 6M15 9l-6 6"/>', "Never touches your game", "به بازی دست نمی‌زند"),
         ('<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>', "A Lite mode for older PCs", "حالت سبک برای کامپیوترهای ضعیف")]
# picture, kicker, title, text, points, what the picture shows - each (English, Persian)
FEATURES = [
    ("overlay-settings", ("Overlay", "اورلی"), ("Live numbers, right on your game", "عددهای زنده، روی خود بازی"),
     ("Pick one of four looks: a tiny FPS capsule, your own bar, a dashboard or live graphs. Hide it any time with F9.",
      "یکی از چهار ظاهر را انتخاب کن: یک کپسول کوچک FPS، نوار دلخواه، داشبورد یا نمودارهای زنده. با F9 هر وقت خواستی پنهانش کن."),
     [("FPS, 1% Low and Frame time", "FPS، 1% Low و Frame time"), ("GPU and CPU temperature and load, RAM in use", "دما و کار کارت گرافیک و پردازنده، و RAM در حال استفاده"),
      ("Clicks go to the game, not the overlay", "کلیک‌ها به بازی می‌رسند، نه به اورلی")],
     ("Lmonitor's Overlay page: four looks of the FPS overlay with sample numbers", "صفحه‌ی اورلی Lmonitor: چهار ظاهر نمایش FPS روی بازی، با عددهای نمونه")),
    ("phone", ("On your phone", "روی گوشی"), ("Your PC, beside you while you play", "کامپیوترت، کنار دستت وقتی بازی می‌کنی"),
     ("See FPS, temperatures and the live map on your phone, without Alt+Tab. Scan one QR code: a small app for Android, a page in the browser for iPhone.",
      "FPS، دماها و نقشه‌ی زنده را روی گوشی ببین، بدون Alt+Tab. یک کد QR اسکن کن: اپ کوچک برای اندروید، صفحه‌ی مرورگر برای آیفون."),
     [("One tap marks a lag; the report says what happened", "با یک لمس لگ را علامت بزن؛ گزارش می‌گوید چه شد"), ("The Android app warns you about heat, also while it is closed", "اپ اندروید موقع داغ شدن خبر می‌دهد، حتی وقتی بسته است"),
      ("Only your own Wi-Fi: no account, no internet", "فقط وای‌فای خودت: بدون حساب، بدون اینترنت")],
     ("Lmonitor on a phone: FPS and temperatures, the laptop's map, a game session and the second screen, with sample numbers", "Lmonitor روی گوشی: FPS و دماها، نقشه‌ی لپ‌تاپ، جلسه‌ی بازی و صفحه‌ی دوم، با عددهای نمونه")),
    ("sessions", ("Sessions", "جلسه‌ها"), ("After every game, know why it slowed down", "بعد از هر بازی، بفهم چرا کند شد"),
     ("Every game is recorded by itself. Lmonitor tells you plainly how it ran, which part held the FPS back, and what will help.",
      "هر بازی خودکار ضبط می‌شود. Lmonitor ساده می‌گوید بازی چطور اجرا شد، کدام قطعه جلوی FPS بیشتر را گرفت و چه کاری کمک می‌کند."),
     [("Compare several sessions side by side", "مقایسه‌ی چند جلسه کنار هم"), ("Loading and menus are left out", "زمان بارگذاری و منو حساب نمی‌شود")],
     ("A game session report in Lmonitor: average FPS, lows, temperatures and what limited the frame rate", "گزارش یک جلسه‌ی بازی در Lmonitor: میانگین FPS، دماها و چیزی که جلوی FPS بیشتر را گرفته")),
    ("part-gpu", ("Hardware map", "نقشه‌ی سخت‌افزار"), ("See your laptop or PC from the inside", "لپ‌تاپ یا کامپیوترت را از داخل ببین"),
     ("Your parts are drawn with live numbers. Click one and it opens in layers, with a plain tip.",
      "قطعه‌ها با عددهای زنده کشیده می‌شوند. روی هر قطعه بزن تا لایه‌به‌لایه باز شود و یک توضیح ساده ببینی."), [],
     ("The graphics card opened in layers, with its live temperature and load", "کارت گرافیک، لایه‌به‌لایه باز شده، با دما و کار زنده‌اش"))]
CARDS = [
    ('<path d="M14 14.8V4a2 2 0 0 0-4 0v10.8a4 4 0 1 0 4 0z"/>', ("Cooling test", "آزمون خنک‌کننده"),
     ("See if your PC still cools as well as in your first test, or if the fans need a clean.", "ببین کامپیوترت هنوز مثل اولین آزمونت خنک می‌شود یا وقت تمیز کردن فن‌هاست.")),
    ('<path d="M9 11l3 3 8-8"/><path d="M20 12v6a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h9"/>', ("PC check", "بررسی کامپیوتر"),
     ("Every part gets a grade, with the reason, in plain words.", "هر قطعه یک نمره می‌گیرد، با دلیلش، به زبان ساده.")),
    ('<path d="M3 3v18h18"/><path d="m7 15 4-5 3 3 5-6"/>', ("Graphs and network use", "نمودارها و مصرف اینترنت"),
     ("Add the lines you want; see which program used your internet.", "هر خطی که می‌خواهی اضافه کن؛ ببین کدام برنامه اینترنت را خورد."))]
FAQ = [
    (("Is it really free?", "واقعاً رایگان است؟"),
     ("Yes. Free and open source, no ads, no account. The code is open on GitHub for everyone.", "بله. رایگان و متن‌باز است، بدون تبلیغ و بدون حساب کاربری. کدش در GitHub برای همه باز است.")),
    (("Is it safe with anti-cheat games?", "با بازی‌های دارای ضد تقلب مشکل ندارد؟"),
     ("Lmonitor never touches a game; it only reads sensors. It also has a Safe mode for games like Valorant. Still, no program can promise what every anti-cheat will accept.",
      "Lmonitor هیچ‌وقت به بازی دست نمی‌زند و فقط سنسورها را می‌خواند. برای بازی‌هایی مثل Valorant یک «حالت امن» هم دارد. با این حال هیچ برنامه‌ای نمی‌تواند قول قطعی بدهد که هر ضد تقلبی چه چیزی را قبول می‌کند.")),
    (("Does it work with my graphics card and on a laptop?", "با کارت گرافیک من و روی لپ‌تاپ کار می‌کند؟"),
     ("It works with NVIDIA, AMD and Intel graphics, on laptops and desktops. Not every PC reports every temperature or fan; where a number is missing, Lmonitor says why.",
      "با کارت گرافیک‌های NVIDIA، AMD و Intel کار می‌کند، هم روی لپ‌تاپ و هم کامپیوتر رومیزی. همه‌ی کامپیوترها همه‌ی دماها و فن‌ها را گزارش نمی‌کنند؛ هر جا عددی نباشد، Lmonitor دلیلش را می‌گوید.")),
    (("Can I see my FPS on my phone?", "می‌توانم FPS را روی گوشی ببینم؟"),
     ("Yes. Turn it on in Settings > Phone and scan the QR code. Phone and PC must be on the same network. Android 8 or newer gets a small app straight from your own PC, not from a store, so Android asks you once; iPhone opens a page in the browser.",
      "بله. در «تنظیمات > گوشی» روشنش کن و کد QR را اسکن کن. گوشی و کامپیوتر باید روی یک شبکه باشند. اندروید ۸ یا جدیدتر یک اپ کوچک را مستقیم از کامپیوتر خودت می‌گیرد، نه از فروشگاه، پس اندروید یک بار اجازه می‌خواهد؛ آیفون یک صفحه را در مرورگر باز می‌کند.")),
    (("How is it different from MSI Afterburner?", "فرقش با MSI Afterburner چیست؟"),
     ("Afterburner is made for changing your graphics card: speed, voltage, fans. Lmonitor changes nothing. It shows the numbers and explains them in plain words, with a report after every game.",
      "Afterburner برای تغییر دادن کارت گرافیک ساخته شده: سرعت، ولتاژ و فن. Lmonitor چیزی را تغییر نمی‌دهد؛ عددها را نشان می‌دهد و ساده توضیح می‌دهد، با یک گزارش بعد از هر بازی.")),
    (("Why does Windows warn me on install?", "چرا ویندوز موقع نصب هشدار می‌دهد؟"),
     ("Because the app isn't digitally signed yet. This is normal for new apps; Lmonitor's full code is on GitHub for anyone to check.",
      "چون برنامه هنوز امضای دیجیتال ندارد. این هشدار برای برنامه‌های تازه عادی است؛ کد Lmonitor کامل در GitHub است و هر کسی می‌تواند بررسی‌اش کند.")),
    (('What does "beta" mean?', "«بتا» یعنی چه؟"),
     ("It means the app is still growing and updates may come often and without much notice. Your settings and game history are kept with every update.",
      "یعنی برنامه هنوز در حال کامل شدن است و ممکن است آپدیت‌های زیاد و ناگهانی برایش بیاید. تنظیمات و تاریخچه‌ی بازی‌هایت با هر آپدیت حفظ می‌شود."))]


with open(os.path.join(ROOT, "tools", "site", "story.json"), encoding="utf-8") as f:       # why Hamed made Lmonitor, in Hamed's own words: the title, then the paragraphs; also put into both READMEs
    STORY = json.load(f)


def where(lang, g=None):
    """The address of a page: the home page or a guide."""
    return SITE + ("fa/" if lang == "fa" else "") + ("guides/%s/" % g["slug"] if g else "")


def head(lang, up, g=None):
    m, url = META[lang], where(lang, g)
    if g:
        x = g[lang]
        m = {"title": x["title"], "desc": x["desc"], "og": x["h1"], "alt": m["alt"]}
        data = {"@context": "https://schema.org", "@graph": [
            {"@type": "Article", "@id": url + "#article", "headline": x["h1"], "description": x["desc"], "inLanguage": lang, "datePublished": g["day"], "dateModified": g.get("changed", g["day"]),
             "mainEntityOfPage": url, "image": SITE + "assets/og-%s.png" % lang, "author": {"@type": "Person", "name": "Hamed", "url": "https://github.com/unrealhamed"},
             "publisher": {"@type": "Organization", "name": "Lmonitor", "url": SITE, "logo": SITE + "assets/icon-512.png"}},
            {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": 1, "name": "Lmonitor", "item": where(lang)}, {"@type": "ListItem", "position": 2, "name": x["h1"], "item": url}]}]}
    else:
        data = {"@context": "https://schema.org", "@graph": [
            {"@type": "WebSite", "@id": SITE + "#website", "url": SITE, "name": "Lmonitor", "inLanguage": ["en", "fa"], "publisher": {"@id": SITE + "#hamed"}},
            {"@type": "Person", "@id": SITE + "#hamed", "name": "Hamed", "email": "mailto:" + MAIL, "url": "https://github.com/unrealhamed"},
            {"@type": "SoftwareApplication", "@id": SITE + "#app", "name": "Lmonitor", "url": url, "description": m["desc"], "inLanguage": ["en", "fa"],
             "applicationCategory": "UtilitiesApplication", "applicationSubCategory": "FPS overlay and hardware monitor", "operatingSystem": "Windows 10, Windows 11",
             "softwareVersion": VERSION, "downloadUrl": REPO + "/releases/latest", "releaseNotes": REPO + "/releases/latest", "license": "https://opensource.org/license/mit",
             "featureList": [f[2][lang == "fa"] for f in FEATURES] + [c[1][lang == "fa"] for c in CARDS], "isAccessibleForFree": True, "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "author": {"@id": SITE + "#hamed"},
             "image": SITE + "assets/og-%s.png" % lang, "screenshot": [SITE + "screenshots/%s-%s.png" % (n, lang) for n in ("home", "overlay-settings", "sessions")],
             "sameAs": REPO}]}
    e = lambda s: s.replace("&", "&amp;").replace('"', "&quot;")
    first = "" if g else '<link rel="preload" href="%sassets/img/home-%s-1280.webp" as="image" type="image/webp" fetchpriority="high">\n' % (up, lang)
    font = '<link rel="preload" href="%sassets/fonts/vazirmatn-arabic.woff2" as="font" type="font/woff2" crossorigin>\n' % up if lang == "fa" else ""
    return f"""<!DOCTYPE html>
<html lang="{lang}" dir="{'rtl' if lang == 'fa' else 'ltr'}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(m['title'])}</title>
<meta name="description" content="{e(m['desc'])}">
<link rel="canonical" href="{url}">
<link rel="alternate" hreflang="en" href="{where('en', g)}">
<link rel="alternate" hreflang="fa" href="{where('fa', g)}">
<link rel="alternate" hreflang="x-default" href="{where('en', g)}">
<meta name="robots" content="index,follow,max-image-preview:large">
<meta name="author" content="Hamed">
<meta name="theme-color" content="#0B0F14">
<meta name="color-scheme" content="dark">
<meta property="og:type" content="{'article' if g else 'website'}">
<meta property="og:site_name" content="Lmonitor">
<meta property="og:title" content="{e(m['og'])}">
<meta property="og:description" content="{e(m['desc'])}">
<meta property="og:url" content="{url}">
<meta property="og:locale" content="{'fa_IR' if lang == 'fa' else 'en_US'}">
<meta property="og:locale:alternate" content="{'en_US' if lang == 'fa' else 'fa_IR'}">
<meta property="og:image" content="{SITE}assets/og-{lang}.png">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(m['alt'])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(m['og'])}">
<meta name="twitter:description" content="{e(m['desc'])}">
<meta name="twitter:image" content="{SITE}assets/og-{lang}.png">
<meta name="twitter:image:alt" content="{e(m['alt'])}">
<link rel="icon" href="{up}favicon.ico" sizes="48x48">
<link rel="icon" href="{up}brand/lmonitor-logo-small.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="{up}assets/apple-touch-icon.png">
<link rel="manifest" href="{up}site.webmanifest">
{font}{first}<link rel="stylesheet" href="{up}assets/site.css">
<script src="{up}assets/site.js" defer></script>
<script type="application/ld+json">{json.dumps(data, ensure_ascii=False, separators=(",", ":"))}</script>
</head>
"""


def rich(text, lang, g=None):
    """A text of guides.py as HTML: **bold**, [words](link); English pieces inside Persian keep their own direction."""
    x = html.escape(text, quote=False)
    if lang == "fa":
        x = re.sub(r"((?:0\.)?1% Low)", r'<bdi dir="ltr">\1</bdi>', x)
    x = re.sub(r"\*\*(.+?)\*\*", lambda m: "<strong%s>%s</strong>" % (' dir="ltr"' if lang == "fa" and not re.search("[\u0600-\u06ff]", m[1]) and "<" not in m[1] else "", m[1]), x)

    def link(m):
        kind, _, rest = m[2].partition(":")
        return '<a href="%s">%s</a>' % ({"guide": "../%s/" % rest, "home": "../../", "download": REPO + "/releases/latest"}[kind], m[1])
    return re.sub(r"\[(.+?)\]\(([^)]+)\)", link, x)


def top(lang, up, g=None):
    fa = lang == "fa"
    t = lambda en, per: per if fa else en
    cur = ' aria-current="page"'
    home = "../../" if g else "./"                        # both guides/x/ and fa/guides/x/ lie two folders under their home page
    here = home if g else ""
    to_en, to_fa = ("../../../guides/%s/" % g["slug"] if fa else "./", "./" if fa else "../../fa/guides/%s/" % g["slug"]) if g else ("../" if fa else "./", "./" if fa else "fa/")
    return f"""<body>
<a class="skip" href="#main">{t("Skip to the page", "رفتن به متن صفحه")}</a>
<div class="bgfx"></div>
<nav aria-label="{t("Main", "اصلی")}"><div class="wrap">
 <a class="brand" href="{home}"><img src="{up}brand/lmonitor-logo.svg" width="32" height="32" alt="">Lmonitor <span class="beta">{t("Beta", "بتا")}</span></a>
 <div class="links"><a href="{here}#features">{t("Features", "امکانات")}</a><a href="{here}#trust">{t("Safety", "امنیت")}</a><a href="{here}#guides">{t("Guides", "راهنماها")}</a><a href="{here}#faq">{t("FAQ", "سؤال‌ها")}</a></div>
 <div class="lang"><a href="{to_fa}" lang="fa" hreflang="fa" aria-label="فا، فارسی"{cur if fa else ''}>فا</a><a href="{to_en}" lang="en" hreflang="en" aria-label="EN, English"{'' if fa else cur}>EN</a></div>
 <a class="gh" href="{REPO}" aria-label="{t("Lmonitor on GitHub", "Lmonitor در GitHub")}">{ICON['gh']}<span>GitHub</span></a>
</div></nav>
"""


def bottom(lang, g):
    fa = lang == "fa"
    t = lambda en, per: per if fa else en
    more = " · ".join('<a href="%s">%s</a>' % (("../%s/" if g else "guides/%s/") % x["slug"], rich(x[lang]["h1"], lang)) for x in GUIDES if x is not g)
    return f"""<footer><div class="wrap">
 <p class="more">{more}</p>
 <p>{t("Made by Hamed, with help from Claude AI · Open source under the MIT license", "ساخته‌شده توسط حامد، با کمک هوش مصنوعی Claude · متن‌باز با لایسنس MIT")} · <a href="mailto:{MAIL}">{MAIL}</a></p>
 <p><a href="{REPO}">GitHub</a> · <a href="{REPO}/issues">{t("Report a problem", "گزارش مشکل")}</a></p>
</div></footer>
</body>
</html>
"""


def page(lang):
    fa = lang == "fa"
    up = "../" if fa else ""
    t = lambda en, per: per if fa else en
    p = lambda pair: pair[1 if fa else 0]
    short = SHORT.translate(FA_DIGITS) if fa else SHORT

    def picture(name, alt):
        base = up + "assets/img/%s-%s-" % (name, lang)
        return ('<img src="%s960.webp" srcset="%s" sizes="(max-width:860px) calc(100vw - 50px), 590px" width="1280" height="800" alt="%s" loading="lazy" decoding="async">'
                % (base, ", ".join("%s%d.webp %dw" % (base, w, w) for w in WIDTHS), p(alt)))

    def feature(i, f):
        name, kick, title, text, points, alt = f
        ul = "\n   <ul>%s</ul>" % "".join("<li>%s</li>" % p(x) for x in points) if points else ""
        return f"""
 <article class="feat{' rev' if i % 2 else ''} rv">
  <div class="txt"><div class="kicker">{p(kick)}</div>
   <h3>{p(title)}</h3>
   <p>{p(text)}</p>{ul}</div>
  <div class="frame">{picture(name, alt)}</div>
 </article>
"""
    trust = "\n".join("  <li>%s%s</li>" % (svg(i), t(en, per)) for i, en, per in TRUST)
    cards = "\n".join('  <article class="card rv"><div class="ic">%s</div><h3>%s</h3><p>%s</p></article>' % (svg(i), p(h), p(x)) for i, h, x in CARDS)
    faq = "\n".join('  <details class="rv"><summary>%s</summary><p>%s</p></details>' % (p(q), p(a)) for q, a in FAQ)
    guides = "\n".join(guide_card(g, lang, "guides/") for g in GUIDES)
    return head(lang, up) + top(lang, up) + f"""<main id="main">
<header class="hero"><div class="wrap">
 <p class="pill"><b>{t("New", "تازه")}</b><span>{t(f"Version {short} · free and open source", f"نسخه‌ی {short} · رایگان و متن‌باز")}</span></p>
 <h1>{t("See how your PC <em>really feels</em> while you play", "ببین کامپیوترت موقع بازی <em>چه حالی دارد</em>")}</h1>
 <p class="lead">{t("FPS, temperatures and every part's load on top of your game — and after you play, a plain report that tells you why it slowed down. In words anyone understands.",
                    "FPS، دما و کار هر قطعه روی صفحه‌ی بازی؛ و بعد از بازی، یک گزارش ساده که می‌گوید اگر کند شد، چرا. به زبانی که همه می‌فهمند.")}</p>
 <div class="cta">
  <a class="btn main" href="{REPO}/releases/latest">{ICON['down']}<span>{t("Free download for Windows", "دانلود رایگان برای ویندوز")}</span></a>
  <a class="btn ghost" href="#features">{t("See what it does", "ببین چه کار می‌کند")}</a>
 </div>
 <p class="meta"><span>{t("Windows 10 and 11", "ویندوز ۱۰ و ۱۱")}</span><span>{t("English and Persian", "فارسی و انگلیسی")}</span><span>{t("No ads", "بدون تبلیغ")}</span></p>
 <div class="shot"><video src="{up}screenshots/hero-intro.mp4" poster="{up}assets/img/home-{lang}-1280.webp" width="1280" height="800" autoplay muted loop playsinline preload="metadata" aria-label="{t("Lmonitor opening: the laptop's cooling is drawn with live numbers", "باز شدن Lmonitor: خنک‌کننده‌ی لپ‌تاپ با عددهای زنده کشیده می‌شود")}"></video></div>
 <ul class="trust" id="trust">
{trust}
 </ul>
</div></header>

<section id="features"><div class="wrap">
 <div class="sh rv"><div class="kicker">{t("Features", "امکانات")}</div>
  <h2>{t("Everything you need, nothing you don't", "همه‌ی چیزی که لازم داری، بدون شلوغی")}</h2></div>
{"".join(feature(i, f) for i, f in enumerate(FEATURES))}
 <div class="cards">
{cards}
 </div>
</div></section>

<section id="guides"><div class="wrap">
 <div class="sh rv"><div class="kicker">{t("Guides", "راهنماها")}</div>
  <h2>{t("Better games, explained simply", "بازی روان‌تر، به زبان ساده")}</h2>
  <p>{t("Short answers to what players ask most. You don't need Lmonitor to use them.", "جواب کوتاه به چیزهایی که گیمرها بیشتر از همه می‌پرسند. برای استفاده از آن‌ها لازم نیست Lmonitor داشته باشی.")}</p></div>
 <div class="cards two">
{guides}
 </div>
</div></section>

<section id="story"><div class="wrap">
 <div class="sh rv"><div class="kicker">{t("The story", "داستان")}</div><h2>{p(STORY[0])}</h2></div>
 <div class="story rv">
{"".join("  <p>%s</p>" % p(x) + chr(10) for x in STORY[1:])}  <p class="by">{t("Hamed", "حامد")}</p>
 </div>
</div></section>

<section id="faq"><div class="wrap">
 <div class="sh rv"><div class="kicker">{t("FAQ", "سؤال‌ها")}</div><h2>{t("A few common questions", "چند سؤال رایج")}</h2></div>
 <div class="faq">
{faq}
 </div>

 <div class="final rv">
  <h2>{t("Ready to see what your PC is doing?", "آماده‌ای ببینی کامپیوترت چه می‌کند؟")}</h2>
  <div class="cta"><a class="btn main" href="{REPO}/releases/latest">{ICON['down']}<span>{t("Free download", "دانلود رایگان")}</span></a></div>
 </div>
</div></section>
</main>

""" + bottom(lang, g=None)


def guide(lang, g):
    fa = lang == "fa"
    up = "../../../" if fa else "../../"
    t = lambda en, per: per if fa else en
    x, out = g[lang], []
    for b in x["body"]:
        kind, rest = ("p", b) if isinstance(b, str) else (b[0], b[1])
        if kind in ("p", "tip"):
            out.append("<p%s>%s</p>" % (' class="tip"' if kind == "tip" else "", rich(rest, lang)))
        elif kind == "h":
            out.append("<h2>%s</h2>" % rich(rest, lang))
        elif kind in ("ul", "ol"):
            out.append("<%s>\n%s\n</%s>" % (kind, "\n".join(" <li>%s</li>" % rich(i, lang) for i in rest), kind))
        elif kind == "table":
            row = lambda r, c: "<tr>%s</tr>" % "".join("<%s>%s</%s>" % (c, rich(i, lang), c) for i in r)
            out.append('<div class="scroll" tabindex="0"><table>\n<thead>%s</thead>\n<tbody>%s</tbody>\n</table></div>' % (row(rest[0], "th"), "\n".join(row(r, "td") for r in rest[1:])))
        elif kind == "pic":
            base = up + "assets/img/%s-%s-" % (rest, lang)
            out.append('<div class="frame"><img src="%s960.webp" srcset="%s" sizes="(max-width:800px) calc(100vw - 50px), 740px" width="1280" height="800" alt="%s" loading="lazy" decoding="async"></div>'
                       % (base, ", ".join("%s%d.webp %dw" % (base, w, w) for w in WIDTHS), b[2]))
    day = datetime.date.fromisoformat(g.get("changed", g["day"]))
    more = "\n".join(guide_card(y, lang, "../") for y in GUIDES if y is not g)
    body = "\n".join(out)
    return head(lang, up, g) + top(lang, up, g) + f"""<main id="main">
<article class="guide"><div class="wrap">
 <p class="crumb"><a href="../../">Lmonitor</a> <span aria-hidden="true">/</span> <a href="../../#guides">{t("Guides", "راهنماها")}</a></p>
 <h1>{rich(x["h1"], lang)}</h1>
 <p class="lead">{rich(x["lead"], lang)}</p>
 <p class="meta">{t("Updated", "به‌روز شده در")} <time datetime="{day}" dir="ltr">{day}</time></p>
{body}
 <div class="final">
  <h2>{t("See it on your own PC", "روی کامپیوتر خودت ببین")}</h2>
  <p>{t("Lmonitor is free and open source, for Windows 10 and 11.", "Lmonitor رایگان و متن‌باز است، برای ویندوز ۱۰ و ۱۱.")}</p>
  <div class="cta"><a class="btn main" href="{REPO}/releases/latest">{ICON['down']}<span>{t("Free download", "دانلود رایگان")}</span></a><a class="btn ghost" href="../../">{t("See what it does", "ببین چه کار می‌کند")}</a></div>
 </div>
 <h2>{t("More guides", "راهنماهای دیگر")}</h2>
 <div class="cards">
{more}
 </div>
</div></article>
</main>

""" + bottom(lang, g)


def guide_card(g, lang, to):
    return '  <a class="card" href="%s%s/"><div class="ic">%s</div><h3>%s</h3><p>%s</p></a>' % (to, g["slug"], svg(g["icon"]), rich(g[lang]["h1"], lang), rich(g[lang]["card"], lang))


def lost():                                      # GitHub shows it at any address, so its links start at the root
    b = "/Lmonitor/"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Page not found | Lmonitor</title>
<meta name="robots" content="noindex">
<meta name="theme-color" content="#0B0F14">
<link rel="icon" href="{b}brand/lmonitor-logo-small.svg" type="image/svg+xml">
<link rel="stylesheet" href="{b}assets/site.css">
</head>
<body>
<div class="bgfx"></div>
<main class="lost">
 <h1>This page is not here</h1>
 <p class="lead">The link may be old. The home page has everything.</p>
 <div class="cta"><a class="btn main" href="{b}">Go to the home page</a></div>
 <p class="lead" lang="fa" dir="rtl">این صفحه پیدا نشد؛ شاید لینک قدیمی باشد. <a class="kicker" href="{b}fa/">رفتن به صفحه‌ی اصلی</a></p>
</main>
</body>
</html>
"""


def write(name, text):
    p = os.path.join(DOCS, name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("wrote docs/" + name)


def readme(name, i):
    """The same story in README, between its two marks."""
    with open(os.path.join(ROOT, name), encoding="utf-8", newline="") as f:
        old = f.read()
    nl = "\r\n" if "\r\n" in old else "\n"
    text = "\n\n".join(["## " + STORY[0][i]] + [x[i] for x in STORY[1:]] + ["**%s**" % ("Hamed", "حامد")[i]])
    new = re.sub(r"(?s)(<!-- story -->).*?(<!-- /story -->)", lambda m: (m[1] + "\n" + text + "\n" + m[2]).replace("\n", nl), old)
    with open(os.path.join(ROOT, name), "w", encoding="utf-8", newline="") as f:
        f.write(new)


def pages():
    """Every text file of the site: {name in docs: text}."""
    day = datetime.date.today().isoformat()
    entry = lambda lang, g=None: "  <url>\n    <loc>%s</loc>\n    <lastmod>%s</lastmod>%s\n  </url>\n" % (where(lang, g), g.get("changed", g["day"]) if g else day, "".join(
        '\n    <xhtml:link rel="alternate" hreflang="%s" href="%s"/>' % (h, where(l, g)) for h, l in (("en", "en"), ("fa", "fa"), ("x-default", "en"))))
    return {"index.html": page("en"), "fa/index.html": page("fa"), **{"%sguides/%s/index.html" % ("fa/" if l == "fa" else "", g["slug"]): guide(l, g) for g in GUIDES for l in ("en", "fa")}, "404.html": lost(), ".nojekyll": "",
            "robots.txt": "User-agent: *\nAllow: /\n\nSitemap: %ssitemap.xml\n" % SITE,
            "sitemap.xml": '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
                           + "".join(entry(l, g) for g in [None] + GUIDES for l in ("en", "fa")) + "</urlset>\n",
            "site.webmanifest": json.dumps({"name": "Lmonitor", "short_name": "Lmonitor", "description": META["en"]["desc"], "start_url": "./", "scope": "./", "display": "browser",
                                            "background_color": "#0B0F14", "theme_color": "#0B0F14",
                                            "icons": [{"src": "assets/icon-%d.png" % s, "sizes": "%dx%d" % (s, s), "type": "image/png"} for s in (192, 512)] + [{"src": "assets/mask-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}, indent=2) + "\n"}


CARD = """<!DOCTYPE html><html lang="{lang}"><meta charset="utf-8"><link rel="stylesheet" href="{docs}/assets/site.css"><style>
body{{margin:0}} .c{{width:1200px;height:630px;overflow:hidden;position:relative}} .bgfx{{position:absolute;z-index:0}}
.l{{position:absolute;z-index:2;inset-inline-start:64px;top:0;bottom:0;width:470px;display:flex;flex-direction:column;justify-content:center;gap:22px}}
.l .brand{{font-size:30px;gap:14px}} .l .brand img{{width:52px;height:52px}} .l .beta{{font-size:16px;padding:2px 12px}}
.l h1{{font-size:{size}px;margin:0;line-height:1.22}} .l p{{color:var(--sub);font-size:23px;line-height:1.6}}
.shot{{position:absolute;z-index:1;margin:0;max-width:none;width:860px;top:96px;inset-inline-start:580px}}</style>
<body><div class="c" dir="{dir}"><div class="bgfx"></div><div class="l"><div class="brand"><img src="{docs}/brand/lmonitor-logo.svg" alt="">Lmonitor <span class="beta">{beta}</span></div><h1>{h1}</h1><p>{sub}</p></div>
<div class="shot"><img src="{docs}/screenshots/home-{lang}.png" alt=""></div></div></body></html>"""


SOCIAL = """<!DOCTYPE html><html lang="en"><meta charset="utf-8"><link rel="stylesheet" href="{docs}/assets/site.css"><style>
body{{margin:0}} .c{{width:1280px;height:640px;overflow:hidden;position:relative}} .bgfx{{position:absolute;z-index:0}}
.l{{position:absolute;z-index:2;left:64px;top:0;bottom:0;width:450px;display:flex;flex-direction:column;justify-content:center;gap:24px}}
.n{{display:flex;align-items:center;gap:20px;font-size:52px;font-weight:700;letter-spacing:-.8px}} .n img{{width:84px;height:84px}}
.l p{{margin:0;font-size:29px;line-height:1.45}} .l ul{{margin:0;padding:0;list-style:none;color:var(--sub);font-size:21px;line-height:1.85}}
.shot{{position:absolute;z-index:1;margin:0;max-width:none;width:900px;top:78px;left:560px}}</style>
<body><div class="c"><div class="bgfx"></div><div class="l"><div class="n"><img src="{docs}/brand/lmonitor-logo.svg" alt="">Lmonitor</div>
<p>Your gaming laptop or PC, drawn part by part with live numbers, and over your games.</p>
<ul><li>FPS overlay, 1% Low, frame time</li><li>Why is my PC slow?</li><li>Game reports and cooling over time</li><li>Free and open source, Windows 10 and 11</li></ul></div>
<div class="shot"><img src="{docs}/screenshots/home-en.png" alt=""></div></div></body></html>"""


def images():
    from PIL import Image
    out = os.path.join(DOCS, "assets", "img")
    os.makedirs(out, exist_ok=True)
    for name in ("overlay-settings", "phone", "sessions", "part-gpu", "home"):
        for lang in ("en", "fa"):
            im = Image.open(os.path.join(DOCS, "screenshots", "%s-%s.png" % (name, lang))).convert("RGB")
            for w in ((1280,) if name == "home" else WIDTHS):
                im.resize((w, im.height * w // im.width), Image.LANCZOS).save(os.path.join(out, "%s-%s-%d.webp" % (name, lang, w)), quality=80, method=6)
    chrome = next(p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p))
    docs = "file:///" + DOCS.replace("\\", "/")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        def shoot(html, png, w, h):
            f = os.path.join(tmp, "card.html")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(html)
            subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files", "--default-background-color=00000000", "--user-data-dir=" + os.path.join(tmp, "p"),
                            "--window-size=%d,%d" % (w, h), "--virtual-time-budget=3000", "--screenshot=" + png, "file:///" + f.replace("\\", "/")], check=True, capture_output=True, timeout=60)
        for lang in ("en", "fa"):
            fa = lang == "fa"
            png = os.path.join(DOCS, "assets", "og-%s.png" % lang)
            shoot(CARD.format(lang=lang, dir="rtl" if fa else "ltr", docs=docs, size=50 if fa else 54, beta="بتا" if fa else "Beta",
                              h1="ببین کامپیوترت موقع بازی <em>چه حالی دارد</em>" if fa else "See how your PC <em>really feels</em> while you play",
                              sub="FPS و دما روی خود بازی · رایگان برای ویندوز" if fa else "FPS and temperatures on your game. Free for Windows."), png, 1200, 630)
            Image.open(png).convert("RGB").save(png, optimize=True)
        png = os.path.join(DOCS, "brand", "social-preview.png")       # GitHub: Settings > General > Social preview (by hand)
        shoot(SOCIAL.format(docs=docs), png, 1280, 640)
        Image.open(png).convert("RGB").save(png, optimize=True)
    print("pictures and share cards made")


if __name__ == "__main__":
    if "--images" in sys.argv:
        images()
    for n, t in pages().items():
        write(n, t)
    readme("README.md", 0)
    readme("README.fa.md", 1)
